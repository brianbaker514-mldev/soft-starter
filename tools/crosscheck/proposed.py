"""Tests the code that is switched off with // (PROPOSED 1 to 8): copies the project to
build/proposed, removes the //, compiles every block alone and all together, and runs the result
on an emulated CPU. The project itself is not changed.
Needs: pip install ziglang unicorn pyelftools."""
import concurrent.futures as cf
import pathlib
import re
import shutil
import struct
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "build/proposed"
FILES = ["common/fsd_params.c", "control/target/main.c", "measure/target/main.c", "measure/target/board_meas.h"]
START, END = re.compile(r"/\* >>> PROPOSED (\d)"), re.compile(r"/\* <<< PROPOSED (\d) \*/")
NAMES = {1: "gate enable", 2: "hardware trip", 3: "contactor feedback", 4: "closed thermostats", 5: "470 Ohm burden",
         6: "temperature sensor", 7: "RS-485", 8: "fan alarm"}
CPU = {1: ["control"], 2: ["control", "measure"], 5: ["control"]}  # default: measure
count = {}


def activate(text, which):
    out, cur, code = [], 0, False
    for l in text.splitlines():
        if m := START.search(l):
            assert not cur, l
            cur = int(m[1]); count[cur] = count.get(cur, 0) + 1
        if m := END.search(l):
            assert cur == int(m[1]) and code, l
            cur, code = 0, False
        elif cur and l.startswith("//"):
            code = True
            if cur in which:
                l = l[2:]
        elif cur:
            assert not code, "line without // inside a block: " + l
        out.append(l)
    assert not cur
    return "\n".join(out) + "\n"


def variant(name, which):
    d = OUT / name
    shutil.rmtree(d, ignore_errors=True)
    for x in ("common", "control", "measure", "hmi", "drivers", "tools/crosscheck"):
        shutil.copytree(ROOT / x, d / x, ignore=shutil.ignore_patterns("__pycache__"))
    for f in FILES:
        (d / f).write_text(activate((ROOT / f).read_text("utf-8"), which), "utf-8")
    r = subprocess.run([sys.executable, str(d / "tools/crosscheck/build.py"), *(CPU.get(min(which), ["measure"]) if len(which) == 1 else ["control", "measure", "hmi"])], capture_output=True, text=True)
    t = r.stdout + r.stderr
    return name, r.returncode == 0 and "warning: unused" not in t and "error:" not in t, t


fails = 0


def check(ok, what):
    global fails
    print(("ok    " if ok else "FAIL  ") + what)
    fails += not ok


GPIO = {p: 0x40010800 + 0x400 * i for i, p in enumerate("ABCDE")}
RCC, TIM1, TIM2, ADC1, ADC2 = 0x40021000, 0x40012C00, 0x40000000, 0x40012400, 0x40012800


class Cpu:
    def __init__(self, elf, idle):
        from elftools.elf.elffile import ELFFile
        from unicorn import UC_ARCH_ARM, UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE, UC_MODE_MCLASS, UC_MODE_THUMB, Uc
        from unicorn import arm_const as A
        self.A, self.elf = A, ELFFile(open(elf, "rb"))
        self.sym = {s.name: s["st_value"] for s in self.elf.get_section_by_name(".symtab").iter_symbols()}
        self.mu = mu = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
        for b, s in ((0x08000000, 0x20000), (0x20000000, 0x5000), (0x40000000, 0x30000), (0xE0000000, 0x100000)):
            mu.mem_map(b, s)
        mu.mem_write(0x08000000, b"\xff" * 0x20000)
        for g in self.elf.iter_segments():
            if g["p_type"] == "PT_LOAD" and g["p_filesz"]:
                mu.mem_write(g["p_paddr"], g.data())
        for b in GPIO.values():
            self.wr(b, 0x44444444); self.wr(b + 4, 0x44444444)
        for (p, n) in idle:
            self.pin(p, n, 1)
        self.cyc, self.odr = 0, {p: 0 for p in GPIO}
        mu.hook_add(UC_HOOK_MEM_READ, self.on_read, begin=0x40000000, end=0xE00FFFFF)
        mu.hook_add(UC_HOOK_MEM_WRITE, self.on_write, begin=0x40010800, end=0x40011BFF)
        sp, pc = struct.unpack("<II", mu.mem_read(0x08000000, 8))
        mu.reg_write(A.UC_ARM_REG_SP, sp)
        mu.emu_start(pc | 1, 0, count=1500000)

    def rd(self, a): return struct.unpack("<I", self.mu.mem_read(a, 4))[0]
    def wr(self, a, v): self.mu.mem_write(a, struct.pack("<I", v & 0xFFFFFFFF))

    def on_read(self, uc, acc, a, size, v, d):
        if a == RCC:
            x = self.rd(a); self.wr(a, x | (x & 1 << 16) << 1 | (x & 1 << 24) << 1)
        elif a == RCC + 4:
            x = self.rd(a); self.wr(a, x & ~0xC | (x & 3) << 2)
        elif a == 0xE0001004:
            self.cyc += 7200; self.wr(a, self.cyc)
        elif a in (ADC1 + 8, ADC2 + 8):
            self.wr(a, self.rd(a) & ~0xC)

    def on_write(self, uc, acc, a, size, v, d):
        for p, b in GPIO.items():
            if a == b + 0x10: self.odr[p] = self.odr[p] & ~(v >> 16) & 0xFFFF | v & 0xFFFF
            if a == b + 0x14: self.odr[p] &= ~v & 0xFFFF

    def pin(self, p, n, level):
        x = self.rd(GPIO[p] + 8); self.wr(GPIO[p] + 8, x | 1 << n if level else x & ~(1 << n))

    def out(self, p, n): return self.odr[p] >> n & 1
    def mode(self, p, n): return self.rd(GPIO[p] + (4 if n > 7 else 0)) >> 4 * (n % 8) & 15

    def field(self, path):
        """address of a variable, or of a member of a structure, from the debug information"""
        var, *rest = path.split(".")
        for cu in self.elf.get_dwarf_info().iter_CUs():
            for die in cu.iter_DIEs():
                if die.tag == "DW_TAG_variable" and die.attributes.get("DW_AT_name") and die.attributes["DW_AT_name"].value == var.encode():
                    a, t = self.sym[var], die.get_DIE_from_attribute("DW_AT_type")
                    for m in rest:
                        while t.tag in ("DW_TAG_typedef", "DW_TAG_volatile_type"): t = t.get_DIE_from_attribute("DW_AT_type")
                        c = next(c for c in t.iter_children() if c.attributes["DW_AT_name"].value == m.encode())
                        a += c.attributes["DW_AT_data_member_location"].value; t = c.get_DIE_from_attribute("DW_AT_type")
                    return a
        raise KeyError(path)

    def stub(self, f):  # replaces a function by an immediate return
        self.mu.ctl_remove_cache(self.sym[f] & ~1, (self.sym[f] & ~1) + 4)
        self.mu.mem_write(self.sym[f] & ~1, b"\x70\x47")

    def ms(self, n, tick=None):
        """the main loop for n milliseconds"""
        for _ in range(n):
            self.now = self.rd(self.sym["g_ms"]) + 1
            if tick: tick(self)
            self.wr(self.sym["g_ms"], self.now)
            self.mu.emu_start(self.mu.reg_read(self.A.UC_ARM_REG_PC) | 1, 0, count=6000)

    def call(self, f):
        ctx = self.mu.context_save(); ret = 0x0801E000
        self.mu.reg_write(self.A.UC_ARM_REG_LR, ret | 1)
        self.mu.emu_start(self.sym[f] | 1, ret, count=20000)
        self.mu.context_restore(ctx)


def driver(d):
    c = Cpu(d / "build/target/control.elf", [("E", 15)])
    b8 = lambda a, v=None: c.mu.mem_read(a, 1)[0] if v is None else c.mu.mem_write(a, bytes([v]))
    check(c.rd(TIM1 + 0x44) & 0x3400 == 0x1400, "2: break input on, active low, outputs go to the idle level")
    check(c.mode("E", 15) == 8 and not c.out("E", 15), "2: PE15 is an input with pull-down")
    check(c.mode("B", 13) == 2 and not c.out("B", 13), "1: PB13 is an output and low after the start")
    enable, req, trip, state = c.field("app.gate.enable"), c.sym["req_enable"], c.sym["hw_trip"], c.field("sync_st.valid")
    c.stub("ctrl_tick"); c.stub("ps_poll")
    seen = []
    log = lambda c: seen.append(c.out("B", 13))
    c.ms(20, log); check(not any(seen), "1: no pump signal while no firing is requested")
    b8(enable, 1); c.ms(2); seen.clear(); c.ms(40, log)
    check(b8(req) == 1 and all(a != b for a, b in zip(seen, seen[1:])), "1: PB13 changes every millisecond while firing is requested")
    b8(state, 1); c.wr(TIM2 + 0x10, 16); c.call("TIM2_IRQHandler")
    check(c.rd(TIM1 + 0x44) & 0x8000 and b8(c.sym["gates_running"]), "2: gates can be switched on while the line is high")
    c.pin("E", 15, 0); c.wr(TIM1 + 0x10, 0x80); c.wr(TIM2 + 0x10, 16); c.call("TIM2_IRQHandler")
    check(not c.rd(TIM1 + 0x44) & 0x8000 and not b8(req) and b8(trip), "2: line low: gates off, request cancelled, trip stored")
    c.ms(1); check(not b8(req), "2: the main loop cannot switch the firing on again")
    seen.clear(); c.ms(10, log); check(not any(seen[1:]), "1: pump signal stops after a trip")
    c.pin("E", 15, 1); n = 0
    while b8(trip) and n < 200: c.wr(TIM2 + 0x10, 16); c.call("TIM2_IRQHandler"); n += 1
    check(n in (99, 100, 101), f"2: trip message ends {n} ms after the line is healthy again")


def main_cpu(d):
    di = [("A", 11), ("A", 12), ("C", 6), ("C", 8), ("D", 15), ("D", 8)]  # inputs open: high
    new = lambda: Cpu(d / "build/target/measure.elf", di)
    b8 = lambda a, v: c.mu.mem_write(a, bytes([v]))
    c = new()
    check(c.mode("A", 8) == 2 and c.out("A", 8), "7: 485_DIR is high = receive")
    check(c.mode("B", 12) == 2 and not c.out("B", 12), "2: PB12 is an output and low after the start")
    check(c.mode("C", 4) == 0 and c.rd(ADC2 + 0x34) == 14 and c.rd(ADC2 + 8) & 3 == 3, "6: ADC2 converts PC4 continuously")
    check(c.rd(ADC1 + 0x2C) >> 20 & 15 == 7, "6: ADC1 still scans its eight signals")
    F = {k: c.field("app." + k) for k in ("out.healthy", "out.fan", "oc_trip")}
    G = GPIO["C"]
    seen = {}

    def begin():
        """a fresh start with replaced decision function; the parameter copy shows what it receives"""
        nonlocal c
        c = new(); c.wr(ADC2 + 0x4C, 2048); c.pin("D", 8, 0); c.stub("meas_tick")
    relay = lambda: not c.out("D", 0)  # DO1: low = on
    begin(); b8(F["out.healthy"], 1); c.ms(300)
    check(not relay(), "3: DO1 stays off during the first 0.5 s")
    def want(c): b8(F["out.healthy"], 1)
    c.ms(250, want); check(relay(), "3: then DO1 switches on")
    # the decision function itself: run it for real, look at what it was given
    def real(prep, ms, tick=None):
        nonlocal c
        c = new(); c.wr(ADC2 + 0x4C, 2048); c.pin("D", 8, 0); prep(); c.ms(ms, tick)
        return {k: c.mu.mem_read(c.field("app.in." + k), 1)[0] for k in ("contactor", "overtemp")}
    r = real(lambda: None, 400); check(r == {"contactor": 0, "overtemp": 0}, f"3, 4, 6: everything normal {r}")
    r = real(lambda: c.pin("C", 6, 0), 150); check(r["contactor"] == 0, "3: contact closed for 0.15 s: no message yet")
    r = real(lambda: c.pin("C", 6, 0), 260); check(r["contactor"] == 2, "3: relay off, contact closed: WELDED")
    c.pin("C", 6, 1); c.ms(300); check(c.mu.mem_read(c.field("app.in.contactor"), 1)[0] == 2, "3: WELDED stays stored")
    r = real(lambda: c.pin("D", 8, 1), 200); check(r["overtemp"] == 1, "4: PD8 high (contact open or wire broken) = too hot")
    for v, hot, t in ((600, 0, "72 C"), (450, 0, "82 C, rising"), (400, 1, "86 C"), (4095, 1, "wire broken"), (0, 1, "short circuit")):
        r = real(lambda: c.wr(ADC2 + 0x4C, v), 200); check(r["overtemp"] == hot, f"6: sensor value {v} ({t}): too hot = {r['overtemp']}")
    c.wr(ADC2 + 0x4C, 400); c.ms(150); c.wr(ADC2 + 0x4C, 500); c.ms(150); r1 = c.mu.mem_read(c.field("app.in.overtemp"), 1)[0]
    c.wr(ADC2 + 0x4C, 560); c.ms(10); r2 = c.mu.mem_read(c.field("app.in.overtemp"), 1)[0]
    check((r1, r2) == (1, 0), "6: after a trip ready again only below 75 C")

    # overtemp is a register variable of main(): watch it through a stub that copies it
    def fan(contact):
        nonlocal c
        begin()
        a, base = c.mu, c.sym["meas_tick"] & ~1
        got = []
        from unicorn import UC_HOOK_CODE
        a.hook_add(UC_HOOK_CODE, lambda uc, ad, sz, u: got.append((a.mem_read(uc.reg_read(c.A.UC_ARM_REG_R1), 7), c.now)), begin=base, end=base + 1)
        b8(F["out.fan"], 1); c.pin("A", 11, contact); c.ms(5200)
        return next((t for m, t in got if m[0]), 0)
    check(fan(0) == 0, "8: fan contact closed: no message")
    t = fan(1); check(4900 < t < 5100, f"8: fan contact open: too hot after {t} ms")
    # contactor does not close, and the "healthy" line, both through the arguments of the stub
    begin(); got = []
    from unicorn import UC_HOOK_CODE
    c.mu.hook_add(UC_HOOK_CODE, lambda uc, ad, sz, u: got.append((c.mu.mem_read(uc.reg_read(c.A.UC_ARM_REG_R1), 7)[5], c.now)),
                  begin=c.sym["meas_tick"] & ~1, end=(c.sym["meas_tick"] & ~1) + 1)
    c.ms(1300, want); t = next((t for m, t in got if m == 1), 0)
    check(990 < t < 1010, f"3: relay on, contact open: NOT CLOSED {t - 500} ms after switching on")
    c.pin("C", 6, 0); c.ms(5, want); check(got[-1][0] == 0, "3: message ends when the contact closes")

    def adc_ok(c): c.wr(0x40020000, 2 if c.now % 4 == 0 else 4 if c.now % 4 == 2 else 0); want(c)  # DMA half / full
    c.ms(40, adc_ok); a = c.out("B", 12); b8(F["oc_trip"], 1); c.ms(3, adc_ok); b = c.out("B", 12)
    b8(F["oc_trip"], 0); c.ms(8, adc_ok); a2 = c.out("B", 12); c.wr(0x40020000, 0); c.ms(30, want)
    check((a, b, a2, c.out("B", 12)) == (1, 0, 1, 0), "2: PB12 high = healthy, low after overcurrent, low when the ADC stops")


if __name__ == "__main__":
    if len(sys.argv) > 1:  # one part, started by the call below
        {"driver": driver, "main_cpu": main_cpu}[sys.argv[1]](OUT / "all")
        sys.exit(bool(fails))
    OUT.mkdir(parents=True, exist_ok=True)
    jobs = [("all", set(NAMES))] + [(f"only{n}", {n}) for n in NAMES]
    with cf.ThreadPoolExecutor(3) as ex:
        res = list(ex.map(lambda j: variant(*j), jobs))
    for (name, ok, text), (_, w) in zip(res, jobs):
        check(ok, f"compiles: {'all blocks together' if len(w) > 1 else 'only %d, %s' % (min(w), NAMES[min(w)])}")
        if not ok: print(text[-2500:])
    check({n: count[n] // len(jobs) for n in NAMES} == {1: 2, 2: 7, 3: 1, 4: 1, 5: 1, 6: 3, 7: 1, 8: 1}, "number of blocks as listed in control/target/main.c")
    if not fails:
        d = OUT / "all"
        run = lambda *a: subprocess.run([sys.executable, *map(str, a)], capture_output=True, text=True)
        with cf.ThreadPoolExecutor(3) as ex:
            parts = [ex.submit(run, __file__, p) for p in ("driver", "main_cpu")]
            old = ex.submit(run, d / "tools/crosscheck/emulate.py").result()
            for p in parts:
                r = p.result(); print(r.stdout, end=""); fails += r.returncode != 0
                if r.returncode: print(r.stderr[-1500:])
        check(old.returncode == 0, "all checks of emulate.py also pass with the new code")
        if old.returncode: print(old.stdout[-1500:])
    print(f"{fails} failed")
    sys.exit(bool(fails))
