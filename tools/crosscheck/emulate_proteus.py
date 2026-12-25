"""Runs the three programs of the Proteus simulation together on three emulated Cortex-M3 CPUs, wired as
in simulation/proteus/README.md: bus, sync signals, buttons, LCD and the simple current model (PNP transistor).
It opens no Proteus file: it checks the programs and the wiring table, not Proteus itself.
Needs: pip install unicorn pyelftools, and build.py run first. Takes about a minute:
two parts (normal start and stop, faults) run at the same time.
Usage: python tools/crosscheck/emulate_proteus.py [folder for the LCD pictures]"""
import pathlib
import struct
import subprocess
import sys

from elftools.elf.elffile import ELFFile
from unicorn import UC_ARCH_ARM, UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE, UC_MODE_MCLASS, UC_MODE_THUMB, Uc
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_PRIMASK, UC_ARM_REG_SP

ROOT = pathlib.Path(__file__).resolve().parents[2]
PORT = {"A": 0x40010800, "B": 0x40010C00, "C": 0x40011000}
RCC, TIM1, TIM2, USART1, ADC1, DMA1 = 0x40021000, 0x40012C00, 0x40000000, 0x40013800, 0x40012400, 0x40020000
RET = 0x08007F00
if "--part" not in sys.argv:
    parts = [subprocess.Popen([sys.executable, __file__, *sys.argv[1:], "--part", p]) for p in ("normal", "faults")]
    sys.exit(any([p.wait() for p in parts]))
PART = sys.argv[-1]
FOLDER = sys.argv[1] if len(sys.argv) > 3 else None
OFF_STATE, OFF_FAULT, OFF_INHIBIT = 132, 133, 136  # in ctrl_app_t
OFF_RESTART = 160


def check(ok, what):
    print(("ok    " if ok else "FAIL  ") + f"{PART}: {what}", flush=True)
    if not ok:
        sys.exit("stopped at the first failure")


class Cpu:
    def __init__(self, name):
        elf = ELFFile(open(ROOT / f"build/target/{name}_proteus.elf", "rb"))
        self.name = name
        self.sym = {s.name: s["st_value"] for s in elf.get_section_by_name(".symtab").iter_symbols()}
        self.odr = {"A": 0, "B": 0, "C": 0}
        self.rx, self.cyc = [], 0
        mu = self.mu = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
        # exactly the memory of an STM32F103R6: an access outside stops the test
        for base, size in ((0x08000000, 0x8000), (0x20000000, 0x2800 + 0x800 & ~0xFFF), (0x40000000, 0x30000), (0xE0000000, 0x100000)):
            mu.mem_map(base, max(size, 0x1000))
        for seg in elf.iter_segments():
            if seg["p_type"] == "PT_LOAD" and seg["p_filesz"]:
                mu.mem_write(seg["p_paddr"], seg.data())
        for p in PORT.values():
            self.wr(p + 8, 0xFFFF)
        mu.hook_add(UC_HOOK_MEM_READ, self.on_read, begin=RCC, end=RCC + 7)
        mu.hook_add(UC_HOOK_MEM_READ, self.on_adc, begin=ADC1 + 8, end=ADC1 + 11)
        mu.hook_add(UC_HOOK_MEM_WRITE, self.on_dma, begin=DMA1 + 4, end=DMA1 + 7)
        for k, p in PORT.items():
            mu.hook_add(UC_HOOK_MEM_WRITE, self.on_bsrr, k, begin=p + 0x10, end=p + 0x13)
        sp, self.pc = struct.unpack("<II", mu.mem_read(0x08000000, 8))
        mu.reg_write(UC_ARM_REG_SP, sp)

    def rd(self, a): return struct.unpack("<I", self.mu.mem_read(a, 4))[0]
    def wr(self, a, v): self.mu.mem_write(a, struct.pack("<I", v & 0xFFFFFFFF))

    def on_read(self, uc, acc, addr, size, v, d):
        cr, cfgr = self.rd(RCC), self.rd(RCC + 4)
        self.wr(RCC, cr | (cr & 1 << 16) << 1 | (cr & 1 << 24) << 1)
        self.wr(RCC + 4, cfgr & ~0xC | (cfgr & 3) << 2)

    def on_adc(self, uc, acc, addr, size, v, d): self.wr(ADC1 + 8, self.rd(ADC1 + 8) & ~0xC)
    def on_dma(self, uc, acc, addr, size, v, d): self.wr(DMA1, self.rd(DMA1) & ~(0xF if v & 1 else v))

    def on_bsrr(self, uc, acc, addr, size, v, port):
        old = self.odr[port]
        self.odr[port] = old & ~(v >> 16) & 0xFFFF | v & 0xFFFF
        if self.name == "hmi" and port == "B" and old >> 5 & 1 and not self.odr["B"] >> 5 & 1:
            lcd_latch(self.odr["B"], self.odr["C"])

    def run(self, count):
        self.mu.emu_start(self.pc | 1, 0, count=count)
        self.pc = self.mu.reg_read(UC_ARM_REG_PC)

    def irq(self, handler):
        while self.mu.reg_read(UC_ARM_REG_PRIMASK) & 1:
            self.run(5)
        ctx = self.mu.context_save()
        self.mu.reg_write(UC_ARM_REG_SP, (self.mu.reg_read(UC_ARM_REG_SP) - 64) & ~7)
        self.mu.reg_write(UC_ARM_REG_LR, RET | 1)
        self.mu.emu_start(self.sym[handler] | 1, RET, count=100000)
        assert self.mu.reg_read(UC_ARM_REG_PC) == RET, handler
        self.mu.context_restore(ctx)

    def pin(self, port, n, level):
        a = PORT[port] + 8
        self.wr(a, self.rd(a) & ~(1 << n) | level << n)

    def mode(self, port, n): return self.rd(PORT[port] + (4 if n > 7 else 0)) >> 4 * (n & 7) & 15

    def uart_ms(self):
        """One millisecond of the bus at 57600 baud: at most 6 bytes each way."""
        out = []
        for c in self.rx[:6]:
            self.wr(USART1, 0x20); self.wr(USART1 + 4, c); self.irq("USART1_IRQHandler")
        del self.rx[:6]
        for _ in range(6):
            cr1 = self.rd(USART1 + 12)
            if cr1 & 0x80:
                self.wr(USART1, 0x80); self.irq("USART1_IRQHandler")
                assert self.mode("A", 9) == 0xB, "sends without driving the line"
                out.append(self.rd(USART1 + 4) & 0xFF)
            elif cr1 & 0x40:
                self.wr(USART1, 0xC0); self.irq("USART1_IRQHandler")
        return out


# ---- KS0108 display, chip selects active low (Proteus part AMPIRE128X64) ----
pic = [[0] * 128 for _ in range(8)]
lcd = {"page": [0, 0], "col": [0, 0], "on": [0, 0]}


def lcd_latch(b, c):
    v = int(f"{b >> 8 & 0xFF:08b}"[::-1], 2)  # PB8 = D7 ... PB15 = D0
    assert not b >> 6 & 1, "R/W must stay low"
    for h, cs in ((0, 11), (1, 10)):
        if c >> cs & 1:
            continue
        if b >> 7 & 1:
            pic[lcd["page"][h]][64 * h + lcd["col"][h]] = v
            lcd["col"][h] = lcd["col"][h] + 1 & 63
        elif v & 0xFE == 0x3E:
            lcd["on"][h] = v & 1
        elif v & 0xF8 == 0xB8:
            lcd["page"][h] = v & 7
        elif v & 0xC0 == 0x40:
            lcd["col"][h] = v & 63


def picture(name):
    if FOLDER:
        rows = [[255 * (not pic[y // 8 // 4][x // 4] >> (y // 4 & 7) & 1) for x in range(512)] for y in range(256)]
        (pathlib.Path(FOLDER) / f"{name}.pgm").write_bytes(b"P5 512 256 255\n" + b"".join(map(bytes, rows)))


ctrl, meas, hmi = Cpu("control"), Cpu("measure"), Cpu("hmi")
GATES = (("A", 11), ("B", 15), ("B", 14))
load_r = [5100.0] * 3          # R from the collector of the PNP to the 1 kOhm burden
cap = [0.0] * 3                # voltage on the 10 uF
usup = [0.4875] * 3            # DC in place of the rectified supply voltage: 380 V
sync_on, now, level, fired = True, 0, [0, 0, 0], []
for p, n in (("B", 10), ("A", 1), ("A", 3)):
    ctrl.pin(p, n, 0)  # Sig_A, Sig_B, Sig_C to GND: "voltage across the SCR"
for c, n in ((ctrl, 400000), (meas, 400000), (hmi, 9000000)):
    c.run(n)
check(all(ctrl.mode(p, n) == 0xB for p, n in GATES), "gate pins PA11, PB15, PB14 are timer outputs")
check(all(ctrl.odr[p] >> n & 1 for p, n in GATES), "gate pins were HIGH (SCR off) before the timer took over")
check(ctrl.rd(0x40010004) & 0xC0 == 0, "TIM1 without remap")
check(all(meas.mode("B", n) == 2 and meas.odr["B"] >> n & 1 for n in range(12, 16)), "relay outputs PB12 to PB15, all off")


def gates():
    """SCR pair on? From the TIM1 registers: MOE, channel enabled, output active."""
    if not ctrl.rd(TIM1 + 0x44) & 0x8000:
        return [0, 0, 0]
    c1, c2, en = ctrl.rd(TIM1 + 0x18), ctrl.rd(TIM1 + 0x1C), ctrl.rd(TIM1 + 0x20)
    return [int(c2 >> 12 & 7 == 5 and en >> 12 & 1), int(c2 >> 4 & 7 == 5 and en >> 10 & 1), int(c1 >> 12 & 7 == 5 and en >> 6 & 1)]


def step_ms():
    global now
    g_old = gates()
    for q in range(20):  # 50 us grid for sync, gates and currents
        t = now * 1000 + q * 50
        for p in range(3):
            lv = int(sync_on and (t - p * 20000 / 3) % 20000 < 10000)
            if lv != level[p]:
                level[p] = lv
                ctrl.pin(*(("B", 11), ("A", 2), ("A", 4))[p], lv)
                ctrl.wr(TIM2 + 0x24, t & 0xFFFF)
                ctrl.irq(("EXTI15_10_IRQHandler", "EXTI2_IRQHandler", "EXTI4_IRQHandler")[p])
        sr = 16 if q == 0 else 0
        for i in range(3):
            if (t - ctrl.rd(TIM2 + 0x34 + 4 * i)) & 0xFFFF < 50:
                sr |= 2 << i
        if sr:
            ctrl.wr(TIM2 + 0x10, sr); ctrl.wr(TIM2 + 0x24, t & 0xFFFF)
            ctrl.irq("TIM2_IRQHandler")
        g = gates()
        for i in range(3):
            if g[i] and not g_old[i]:
                fired.append((i, (t * 0.018 - 120 * i) % 180, now))
            i_in = (3.15 - cap[i]) / load_r[i] if g[i] else 0.0
            cap[i] += (i_in - cap[i] / 1000) * 50e-6 / 10e-6
        g_old = g
        if q % 5 == 0:  # one 4 kHz sample = 4 scans of 8 channels
            row = struct.pack("<8H", *[min(4095, int(v / 3.3 * 4096)) for v in (*cap, *usup, 0, 0)])
            meas.mu.mem_write(meas.sym["adc_buf"] + (now * 4 + q // 5) % 16 * 64, row * 4)
    if now % 2 == 1:
        meas.wr(DMA1, meas.rd(DMA1) | (4 if now % 4 == 1 else 2))
    for c in (meas, hmi):
        c.irq("SysTick_Handler")
    out = {c.name: c.uart_ms() for c in (ctrl, meas, hmi)}
    assert not (out["control"] and out["measure"]), "both boards drive the shared bus line"
    ctrl.rx += out["hmi"]; meas.rx += out["hmi"]; hmi.rx += out["control"] + out["measure"]
    ctrl.run(9000); meas.run(50000 if now % 2 else 8000)  # below the 72000 cycles per ms of the CPU
    hmi.run(26000 if now % 80 < 6 else 14000)
    now += 1


def until(cond, limit):
    end = now + limit
    while now < end and not cond():
        step_ms()
    return cond()


state = lambda: ctrl.mu.mem_read(ctrl.sym["app"] + OFF_STATE, 1)[0]
press = lambda pin, ms=150, port="C": (hmi.pin(port, pin, 0), until(lambda: 0, ms), hmi.pin(port, pin, 1))
relays = lambda: [int(not meas.odr["B"] >> n & 1) for n in range(12, 16)]
fault = lambda: ctrl.mu.mem_read(ctrl.sym["app"] + OFF_FAULT, 1)[0]
inhibit = lambda: struct.unpack("<H", ctrl.mu.mem_read(ctrl.sym["app"] + OFF_INHIBIT, 2))[0]


def ready():
    """Waits for READY. The 5 s restart delay is shortened to 1 s to save time."""
    a = ctrl.sym["app"] + OFF_RESTART
    ctrl.wr(a, ctrl.rd(a) - 4000)
    return until(lambda: state() == READY, 9000)


READY, STARTING, RUNNING, FAULT, OVERCURRENT, SYNC_LOSS = 2, 3, 5, 7, 6, 1
START, STOP, OK = 2, 3, 0

ok = ready()
check(ok, f"ready to start after {now / 1000:.1f} s (state {state()}, inhibit {inhibit():#06x})")
check(lcd["on"] == [1, 1], "both halves of the LCD are switched on")
until(lambda: 0, 200)
fb = hmi.mu.mem_read(hmi.sym["g_fb"], 1024)
check(bytes(sum(pic, [])) == bytes(fb) and any(fb), "LCD shows exactly the picture in the memory of the display CPU")
picture("ready")
check(not fired and relays()[0] == 1, "no firing before START, contactor relay on")
press(START)
picture("start")
if state() != STARTING:
    press(OK)
ok = until(lambda: state() == STARTING, 400)
check(ok, "START button starts the ramp")
if PART == "normal":
    first = [a for _, a, _ in fired[:6]]
    until(lambda: state() != STARTING, 1200)
    picture("ramp")
    check(first and all(118 < a < 122 for a in first), f"first firing angles {[round(a) for a in first]} degrees (setting 120)")
    last = [a for _, a, ms in fired if ms > now - 100]
    check(last and max(last) < 80, f"angle after 1.2 s of the 2 s ramp: {max(last, default=0):.0f} degrees")
    ok = until(lambda: state() == RUNNING, 4000)
    until(lambda: 0, 400)
    picture("running")
    amps = [120 * v for v in cap]
    check(ok and gates() == [1, 1, 1], f"running, all gates steadily on, {amps[0]:.0f} A shown by the current model")
    check(relays() == [1, 1, 0, 1], "relays: contactor, start complete and fan on, fault off")
    t0 = now
    press(STOP, 60)
    check(gates() == [0, 0, 0], "STOP button switches the gates off")
    ready()
    check(state() == READY, "ready again after the restart delay")
    print(f"normal: {now / 1000:.1f} s simulated, all ok")
    sys.exit(0)

until(lambda: state() == RUNNING, 5000)
load_r = [100.0, 5100.0, 5100.0]
t0 = now
ok = until(lambda: state() == FAULT, 1000)
check(ok and fault() == OVERCURRENT and gates() == [0, 0, 0], f"100 Ohm in phase A: overcurrent trip after {now - t0} ms (fault {fault()})")
until(lambda: 0, 200)
check(relays()[0] == 0 and relays()[2] == 1, "contactor relay off, fault relay on")
picture("fault")
load_r = [5100.0] * 3
until(lambda: 0, 1500)
press(OK)
ok = ready()
check(ok, "fault reset with the OK button")
press(7, port="A")  # SET (back) closes the message "done", which stays for 2.5 s
press(START)
until(lambda: state() == STARTING, 400)
check(state() == STARTING, "starts again after the fault")
until(lambda: 0, 300)
sync_on = False
t0 = now
until(lambda: gates() == [0, 0, 0] and state() == FAULT, 300)
check(state() == FAULT and fault() == SYNC_LOSS, f"sync signals removed: gates off, sync fault after {now - t0} ms (fault {fault()})")
print(f"faults: {now / 1000:.1f} s simulated, all ok")
