"""Run the compiled control firmware's interrupt layer on an emulated Cortex-M3 and
check the gate timer registers against a simulated three-phase supply.
Needs: pip install unicorn pyelftools, and build.py run first."""
import pathlib
import struct
import sys

from elftools.elf.elffile import ELFFile
from unicorn import UC_ARCH_ARM, UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE, UC_MODE_MCLASS, UC_MODE_THUMB, Uc, UcError
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_SP

ELF = pathlib.Path(__file__).resolve().parents[2] / "build/target/control.elf"
RCC, GPIOA, GPIOB, GPIOE = 0x40021000, 0x40010800, 0x40010C00, 0x40011800
TIM1, TIM2, FLASH = 0x40012C00, 0x40000000, 0x40022000
RET = 0x0801E000

elf = ELFFile(open(ELF, "rb"))
sym = {s.name: s["st_value"] for s in elf.get_section_by_name(".symtab").iter_symbols()}
mu = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
for base, size in ((0x08000000, 0x20000), (0x20000000, 0x5000), (0x40000000, 0x30000), (0xE0000000, 0x100000)):
    mu.mem_map(base, size)
mu.mem_write(0x08000000, b"\xff" * 0x20000)
for seg in elf.iter_segments():
    if seg["p_type"] == "PT_LOAD" and seg["p_filesz"]:
        mu.mem_write(seg["p_paddr"], seg.data())
rd = lambda a: struct.unpack("<I", mu.mem_read(a, 4))[0]
wr = lambda a, v: mu.mem_write(a, struct.pack("<I", v & 0xFFFFFFFF))
cyc = [0]


def on_read(uc, access, addr, size, value, data):
    if addr == RCC:                      # oscillator and PLL report ready
        v = rd(RCC)
        wr(RCC, v | (v & 1 << 16) << 1 | (v & 1 << 24) << 1)
    elif addr == RCC + 4:                # clock switch follows the request
        v = rd(RCC + 4)
        wr(RCC + 4, v & ~0xC | (v & 3) << 2)
    elif addr == 0xE0001004:             # DWT cycle counter
        cyc[0] += 7200
        wr(addr, cyc[0])


mu.hook_add(UC_HOOK_MEM_READ, on_read, begin=0x40000000, end=0xE00FFFFF)
bsrr = []
mu.hook_add(UC_HOOK_MEM_WRITE, lambda uc, acc, addr, size, v, d: bsrr.append(v), begin=GPIOE + 0x10, end=GPIOE + 0x13)
fails = []


def check(ok, what):
    print(("ok    " if ok else "FAIL  ") + what)
    if not ok:
        fails.append(what)


def gate_levels():
    """Decode TIM1: is the pulse train enabled on phase A (CH4), B (CH3N), C (CH2N)?"""
    if not rd(TIM1 + 0x44) & 0x8000:
        return (0, 0, 0)
    c1, c2, ccer = rd(TIM1 + 0x18), rd(TIM1 + 0x1C), rd(TIM1 + 0x20)
    on = lambda m: m & 7 in (5, 6)  # steady level or pulse train
    return (int(on(c2 >> 12) and ccer >> 12 & 1), int(on(c2 >> 4) and ccer >> 10 & 1), int(on(c1 >> 12) and ccer >> 6 & 1))


wr(GPIOE + 8, 1 << 15)  # trip line healthy; read only by the code of PROPOSED 2
# boot: run into the main loop
sp, pc = struct.unpack("<II", mu.mem_read(0x08000000, 8))
mu.reg_write(UC_ARM_REG_SP, sp)
try:
    mu.emu_start(pc | 1, 0, count=1500000)
except UcError as e:
    sys.exit(f"crash during start-up at {mu.reg_read(UC_ARM_REG_PC):#x}: {e}")
check(rd(sym["SystemCoreClock"]) == 72000000, "boots to the main loop at 72 MHz")
check(rd(TIM1 + 0x44) & 0x8000 == 0, "master gate enable off after boot")
check(rd(TIM1 + 0x44) & 0x400 != 0, "gate pins driven to idle level while disabled (OSSI)")
crh = rd(GPIOE + 4)
check(all(crh >> 4 * (p - 8) & 15 == 0xB for p in (10, 12, 14)), "PE10, PE12, PE14 are timer outputs")
# This board: pin LOW = SCR on. Everything at rest must be HIGH.
check(sorted(bsrr) == [1 << 10, 1 << 12, 1 << 14], "gate pins only ever set HIGH before the timer takes over")
check(rd(TIM1 + 0x20) & 0x2880 == 0x2880, "gate outputs inverted: active = low")
check(rd(TIM1 + 4) & 0x6800 == 0x6800, "idle level of the gate outputs is high (SCR off)")
check(rd(0x40010004) & 0xC0 == 0xC0, "TIM1 full remap selected")
check(rd(TIM2 + 0x28) == 71 and rd(TIM2 + 0xC) & 0x1E == 0x1E, "TIM2 1 MHz with compare interrupts")
# hardware clears UIF/PR; emulated registers are plain memory
mu.reg_write(UC_ARM_REG_SP, 0x20005000 - 0x400)


def call(name):
    mu.reg_write(UC_ARM_REG_LR, RET | 1)
    mu.emu_start(sym[name] | 1, RET, count=20000)


def simulate(ms, enable, alpha, sync=True, start=0):
    """Event-driven: sync edges, compare matches and the 1 ms tick."""
    fired, trace = [], (0, 0, 0)
    wr(TIM2 + 0x24, 0)
    for t in range(start, start + ms * 1000, 10):       # 10 us grid
        for p, lag, port, bit, isr in ((0, 0, GPIOB, 11, "EXTI15_10_IRQHandler"), (1, 120, GPIOA, 2, "EXTI2_IRQHandler"),
                                       (2, 240, GPIOA, 4, "EXTI4_IRQHandler")):
            a = (t * 0.018 - lag) % 360
            level = int(3 < a < 177) if sync else 0
            if level != state[p]:
                state[p] = level
                v = rd(port + 8)
                wr(port + 8, v | 1 << bit if level else v & ~(1 << bit))
                wr(TIM2 + 0x24, t & 0xFFFF)
                call(isr)
        mu.mem_write(sym["req_enable"], bytes([enable]))
        mu.mem_write(sym["req_alpha"], struct.pack("<H", alpha))
        sr = 0
        for i in range(3):
            if (t - rd(TIM2 + 0x34 + 4 * i)) & 0xFFFF < 10:
                sr |= 2 << i
        if t % 1000 == 0:
            sr |= 16
        if sr:
            wr(TIM2 + 0x10, sr)
            wr(TIM2 + 0x24, t & 0xFFFF)
            call("TIM2_IRQHandler")
        g = gate_levels()
        for i, lag in enumerate((0, 120, 240)):
            if g[i] and not trace[i]:
                fired.append((i, (t * 0.018 - lag) % 360, t))
        trace = g
    return fired


state = [0, 0, 0]
f = simulate(200, 0, 900)
check(not f, "synchronised but not requested: no gate output")
f = simulate(200, 1, 900, start=200000)
err = max(abs(a % 180 - 90) for _, a, _ in f) if f else 999
order = [(p, int(a > 180)) for p, a, _ in f][6:12]
check(len(f) in range(57, 62), f"{len(f)} firings in 200 ms (six per cycle)")
check(err < 0.5, f"firing at 90 deg, worst deviation {err:.2f} deg on a 0.18 deg grid")
check(sorted(order) == [(p, h) for p in range(3) for h in (0, 1)], "each phase fires once per half cycle")
f = simulate(60, 1, 900, sync=False, start=400000)
check(not rd(TIM1 + 0x44) & 0x8000 and all(t < 435000 for *_, t in f), "gates off within 35 ms after sync loss")
sys.exit(bool(fails))
