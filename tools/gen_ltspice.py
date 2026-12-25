"""Writes the LTspice schematics simulation/ltspice/*.asc. Run it again after a change here.
Changes made in LTspice itself are lost then: save such a file under another name."""
import pathlib

OUT = pathlib.Path(__file__).resolve().parents[1] / "simulation" / "ltspice"
ROT = {"d": ("R0", lambda x, y: (x, y)), "l": ("R90", lambda x, y: (-y, x)), "u": ("R180", lambda x, y: (-x, -y)),
       "r": ("R270", lambda x, y: (y, -x))}
FIRST = {"res": (16, 16, 80), "voltage": (0, 16, 80), "bv": (0, 16, 80), "sw": (0, 16, 80), "current": (0, 0, 80)}
ORDER = {"cap": (16, 0, 64), "diode": (16, 0, 64), "LED": (16, 0, 64), "schottky": (16, 0, 64)}


class Sheet:
    def __init__(self, name, title, notes):
        self.name, self.n, self.b = name, 0, ["Version 4", "SHEET 1 2400 1400"]
        self.w, self.s = [], []
        self.text(48, -208, title, 4)
        for i, l in enumerate(notes):
            self.text(48, -160 + 32 * i, l)

    def text(self, x, y, t, size=2):
        self.s.append(f"TEXT {x} {y} Left {size} ;{t}")

    def cmd(self, x, y, *lines):
        self.s.append(f"TEXT {x} {y} Left 2 !" + "\\n".join(lines))

    def wire(self, *p):
        for a, b in zip(p, p[1:]):
            assert a[0] == b[0] or a[1] == b[1], (a, b)
            if a != b:
                self.w.append(f"WIRE {b[0]} {b[1]} {a[0]} {a[1]}")

    def net(self, p, name):
        self.w.append(f"FLAG {p[0]} {p[1]} {name}")

    def gnd(self, p):
        self.net(p, "0")

    def sym(self, kind, ref, val, x, y, rot="R0", win=(), **attr):
        self.s.append(f"SYMBOL {kind} {x} {y} {rot}")
        self.s += [f"WINDOW {w}" for w in win]
        self.s.append(f"SYMATTR InstName {ref}")
        if val:
            self.s.append(f"SYMATTR Value {val}")
        self.s += [f"SYMATTR {k} {v}" for k, v in attr.items()]

    def two(self, kind, ref, val, at, d="d", v=None):
        """two-pin part: pin 1 at 'at', direction d, r, l, u. v = position of the value text.
        Returns the position of pin 2."""
        ax, ay, n = {**FIRST, **ORDER}[kind]
        rot, t = ROT[d]
        o = t(ax, ay)
        big = kind in FIRST
        win = {"r": (("0 32 56 VTop 2", "3 0 56 VBottom 2") if big else ("0 32 32 VTop 2", "3 0 32 VBottom 2")),
               "l": (("0 0 56 VBottom 2", "3 32 56 VTop 2") if big else ("0 0 32 VBottom 2", "3 32 32 VTop 2")),
               "u": ("0 24 80 Left 2", "3 24 40 Left 2") if big else ("0 24 64 Left 2", "3 24 8 Left 2")}.get(d, ())
        if v:
            win = [w for w in win if w[0] == "0"] + [f"3 {v[0]} {v[1]} Left 2"]
        self.sym(kind, ref, val, at[0] - o[0], at[1] - o[1], rot, win)
        e = t(0, n)
        return at[0] + e[0], at[1] + e[1]

    def save(self):
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / f"{self.name}.asc").write_text("\n".join(self.b + self.w + self.s) + "\n", encoding="utf-8", newline="\r\n")


SCR = [".subckt SCRM A G K", "* simple SCR: turns on with about 60 mA gate current, stays on above about 0.2 A, turns off at current zero",
       "S1 A 1 c 0 SWS", "Vi 1 2 0", "D1 2 K DS", "Rg G 3 5", "Dg 3 K DG", "Rk G K 100", "Rl A K 1Meg",
       "B1 b 0 V=limit(limit(I(Dg)/60m-0.5,0,1)+limit(I(Vi)/0.2-0.5,0,1),0,1)", "Rb b c 1k", "Cb c 0 1n",
       ".model SWS SW(Ron=2m Roff=1Meg Vt=0.5 Vh=-0.3)", ".model DS D(Ron=1.5m Vfwd=0.9 Epsilon=0.2 Roff=1Meg)",
       ".model DG D(Is=1e-12 N=1.3 Rs=2)", ".ends SCRM"]
LED = ".model IRLED D(Is=3.7e-16 N=1.5 Rs=3)"


def gate_drive():
    s = Sheet("1_gate_drive", "1. Gate drive of phase A: how late does it switch off?",
              ["Present circuit: Driver CPU PE14 -> U19A -> R58 with D12, C17 -> U19B -> R59 -> LEDs of three MOC3052.",
               "CPU pin LOW = SCR on. The capacitor value is not printed on the sheet: three values are tried.",
               "Look at V(cpu) and I(D1). Results: View > SPICE Output Log (t_on, t_off = delay of the LED current)."])
    y = 160
    s.net((48, y), "cpu"); s.wire((48, y), (160, y))
    s.gnd(s.two("voltage", "V1", "PULSE(3.3 0 1m 100n 100n 3.61m 10m)", (48, y), v=(-16, 124)))
    s.sym("Digital\\inv", "A1", "Vhigh=5 Vlow=0 Ref=1.4 Trise=20n Rhigh=60 Rlow=30", 160, y - 64, win=("3 -24 200 Left 1",))
    s.text(168, y + 40, "U19A")
    s.wire((224, y), (288, y)); e = s.two("res", "R58", "10k", (288, y), "r"); s.wire((256, y), (256, y - 80), (288, y - 80))
    f = s.two("diode", "D12", "1N4148", (288, y - 80), "r"); s.wire(f, (400, y - 80), (400, y)); s.wire(e, (480, y)); s.net((448, y), "c17")
    s.wire((400, y), (400, y + 32)); s.gnd(s.two("cap", "C17", "{C}", (400, y + 32)))
    s.sym("Digital\\inv", "A2", "Vhigh=5 Vlow=0 Ref=1.4 Trise=20n Rhigh=60 Rlow=30", 480, y - 64, win=("3 -160 222 Left 1",))
    s.text(488, y + 40, "U19B")
    s.wire((544, y), (576, y)); e = s.two("res", "R59", "100", (576, y), "r"); s.wire(e, (752, y), (752, 288))
    for i in (1, 2, 3):
        q = s.two("LED", f"D{i}", "IRLED", (880, -32 + 80 * (i - 1)), v=(-72, 32))
        s.wire(q, (880, -32 + 80 * i)) if i < 3 else s.wire(q, (880, 288), (752, 288))
    s.wire((880, -32), (880, -64), (1040, -64)); s.two("voltage", "V2", "5", (1040, -64)); s.gnd((1040, 16))
    s.text(976, 64, "LEDs of U16, U17, U18")
    s.cmd(48, 368, ".tran 0 10m 0 1u", ".step param C list 10n 33n 100n", LED,
          ".meas t_on TRIG V(cpu) VAL=1.65 FALL=1 TARG I(D1) VAL=5m RISE=1", ".meas t_off TRIG V(cpu) VAL=1.65 RISE=1 TARG I(D1) VAL=5m FALL=1",
          ".meas i_led FIND I(D1) AT 3m")
    s.save()


def optotriac():
    s = Sheet("2_optotriac_current", "2. Current through the optotriacs at the moment of firing",
              ["One SCR pair at the worst case: 490 V over the pair, firing at the peak. R61 = 150 Ohm (present) and 510 Ohm (proposed).",
               "The MOC3052 is rated for 1 A peak. S1 stands for the three optotriacs in series.",
               "Results in the SPICE Output Log: i_opto = peak in the optotriacs, i_snub = peak in the snubber."])
    k, a = 144, 400                                          # K+ rail and K- rail (y)
    s.net((48, k), "kp"); s.wire((48, k), (1040, k)); s.two("voltage", "V1", "SINE(0 490 50)", (48, k + 32), v=(-40, 124)); s.wire((48, k), (48, k + 32))
    s.gnd((48, k + 112))
    # path: K+ -> D11 -> R61 -> optotriacs -> gate of the SCR to K-
    s.wire((160, k), (160, k + 16)); e = s.two("diode", "D11", "D4007", (160, k + 16)); s.wire(e, (160, k + 112), (208, k + 112))
    s.wire((272, k), (272, k + 16)); e = s.two("res", "R60", "1k", (272, k + 16)); s.wire(e, (272, k + 112), (208, k + 112))
    s.wire((208, k + 112), (208, k + 128)); e = s.two("res", "R61", "{R}", (208, k + 128)); s.net(e, "m1")
    s.wire(e, (208, 384), (304, 384), (304, 176), (400, 176)); s.two("sw", "S1", "OPTO", (400, 176), "d")
    s.net((352, 240), "led"); s.gnd((352, 192))
    s.wire((400, 256), (400, 272), (544, 272), (544, 304))
    s.net((544, 272), "gm"); s.wire((544, 304), (608, 304))
    e = s.two("res", "R51", "1k", (608, 304)); s.wire(e, (608, a))
    e = s.two("diode", "D10", "D4007", (544, 368), "u"); s.wire((544, 368), (544, a))
    # SCR from K+ to K-
    s.sym("Misc\\SCR", "X1", "SCRM", 720, 208); s.wire((736, k), (736, 208)); s.wire((736, 272), (736, a)); s.wire((688, 272), (640, 272), (544, 272))
    # snubber
    s.wire((896, k), (896, k + 16)); e = s.two("res", "R52", "100", (896, k + 16)); s.wire(e, (896, 272)); e = s.two("cap", "C16", "0.1u", (896, 272)); s.wire(e, (896, a))
    s.wire((544, a), (1040, a)); s.net((1040, a), "km")
    e = s.two("res", "Rload", "1", (976, a))
    s.sym("ind", "L1", "1.5m", 960, e[1] - 16); s.gnd((976, e[1] + 80))
    v = s.two("voltage", "V2", "PULSE(0 1 5m 20n 20n 3m 20m)", (48, 416)); s.gnd(v); s.net((48, 416), "led")
    s.cmd(48, 624, ".tran 0 8m 4.9m 50n", ".step param R list 150 510", ".model OPTO SW(Ron=10 Roff=100Meg Vt=0.5 Vh=0)",
          ".model D4007 D(Ron=0.05 Vfwd=0.75 Epsilon=0.2 Roff=100Meg)", ".meas i_opto MAX I(R61)", ".meas i_snub MAX -I(C16)",
          ".meas t_scr TRIG V(led) VAL=0.5 RISE=1 TARG V(kp,km) VAL=50 FALL=1")
    s.cmd(720, 624, *SCR)
    s.save()


def three_phase():
    s = Sheet("3_three_phase", "3. Three phases with a motor at standstill",
              ["Antiparallel SCR pairs, star point not connected. Load: assumed 40 kW motor at standstill, 0.17 Ohm + 1.48 mH.",
               "Four firing angles, same gate rule as the program. Look at I(L1), I(L2), I(L3) and V(ua,star).",
               "Results in the SPICE Output Log: i_rms, u_rms, i_pk. The file simulation/ltspice/README.md has the results to compare with."])
    for i, p in enumerate("ABC"):
        y = 96 + 224 * i
        q = p.lower()
        s.net((144, y), "l" + q); s.wire((64, y), (560, y)); s.two("voltage", f"V{p}", f"SINE(0 326.6 50 0 0 {-120 * i})", (64, y)); s.gnd((64, y + 80))
        # SCR to the right: anode left
        s.sym("Misc\\SCR", f"X{p}1", "SCRM", 560, y + 16, "R270", ("0 48 32 VTop 2", "3 -8 32 VBottom 2"))
        s.sym("Misc\\SCR", f"X{p}2", "SCRM", 624, y + 80, "R90", ("0 -8 32 VBottom 2", "3 48 32 VTop 2"))
        s.wire((624, y), (752, y)); s.net((704, y), "u" + q)
        s.wire((528, y), (528, y + 96), (560, y + 96)); s.wire((624, y + 96), (656, y + 96), (656, y))
        # gate signals between gate and cathode
        s.net((624, y + 48), f"g{q}1"); s.net((560, y + 48), f"g{q}2")
        e = s.two("res", f"R{i + 1}", "0.17", (752, y), "r")
        s.sym("ind", f"L{i + 1}", "1.48m", e[0] - 16, y + 16, "R270", ("0 32 56 VTop 2", "3 5 56 VBottom 2"))
        s.wire((e[0] + 80, y), (1008, y))
        x = 1136 + 224 * i
        s.net((x, 96), f"g{q}1"); s.net((x, 176), "u" + q); s.two("bv", f"B{p}1", f"V=5*V(f{q})", (x, 96))
        s.net((x, 240), f"g{q}2"); s.net((x, 320), "l" + q); s.two("bv", f"B{p}2", f"V=5*V(f{q})", (x, 240))
        s.net((x, 384), "f" + q); s.gnd(s.two("voltage", f"VF{p}", f"PULSE(0 1 {{(alpha+{120 * i})/18k}} 1u 1u {{win/18k}} 10m)", (x, 384), v=(-24, 120 + 28 * i)))
    s.wire((1008, 96), (1008, 544)); s.net((1008, 544), "star")
    s.cmd(64, 768, ".tran 0 0.2 0 20u", ".step param alpha list 60 90 105 120", ".param win=max(65,105-alpha)", ".options method=gear reltol=0.003",
          ".meas i_rms RMS I(L1) FROM 0.16 TO 0.2", ".meas u_rms RMS V(ua,star) FROM 0.16 TO 0.2", ".meas i_pk MAX I(L1) FROM 0.16 TO 0.2")
    s.cmd(720, 768, *SCR)
    s.save()


def current_input():
    s = Sheet("4_current_input", "4. Current measurement: present and proposed burden",
              ["The source is the rectified current of the transformer: 120 A in the motor give 1 mA. Motor current 300 A peak, fired at 90 degrees.",
               "Present: 1 kOhm with 10 uF smooths the signal; the program calculates the original curve back (filter constant 10.0 ms).",
               "Proposed: 470 Ohm with 10 nF shows the real curve. Then CT ratio 255.3 and filter constant 0 are necessary."])
    y = 128
    for x, k, (r, rv, c, cv), t in ((96, "present", ("R100", "1k", "Cp11", "10u"), "present"), (656, "proposed", ("R100n", "470", "Cp11n", "10n"), "proposed")):
        s.text(x, 64, t.upper(), 3)
        s.net((x + 256, y), k); s.wire((x, y), (x + 288, y))
        s.gnd((x, y + 80)); s.sym("bi", "B" + ("1" if x < 200 else "2"), "I=V(mot)/120k", x, y + 80, "R180", ("0 24 80 Left 2", "3 -40 -28 Left 2"))
        s.wire((x + 176, y), (x + 176, y + 16)); s.gnd(s.two("res", r, rv, (x + 176, y + 16)))
        s.wire((x + 288, y), (x + 288, y + 16)); s.gnd(s.two("cap", c, cv, (x + 288, y + 16)))
    s.net((96, 320), "mot"); s.gnd(s.two("bv", "B3", "V=abs(300*sin(2*pi*50*time))*u(sin(2*pi*50*time)*-cos(2*pi*50*time))", (96, 320)))
    s.text(368, 344, "V(mot): rectified motor current, 1 V = 1 A")
    s.cmd(96, 464, ".tran 0 0.2 0.1 5u", ".meas i_true RMS V(mot)", ".meas i_prop PARAM 255.3*u_prop*1000", ".meas u_prop RMS V(proposed)", ".meas u_pres RMS V(present)",
          ".meas i_wrong PARAM 120*u_pres*1000/1000", ".meas pk_pres MAX V(present)", ".meas pk_prop MAX V(proposed)")
    s.text(96, 720, "i_prop is right. i_wrong = the present circuit WITHOUT the correction in the program: much too low.")
    s.save()


def gate_enable():
    s = Sheet("5_proposed_gate_enable", "5. PROPOSED 1: gate enable with a charge pump",
              ["Driver CPU PB13 sends 500 Hz while firing is requested. If the CPU stops (here at 100 ms, pin stuck HIGH), GATE_V must disappear.",
               "Load: the LEDs of three phases, all on (worst case). Results in the SPICE Output Log: t_on, t_off, v_on.",
               "Q901 = S8050, Q902 = AO3401A: simple models, not from the manufacturer."])
    y = 208
    s.net((64, y), "pb13"); s.gnd(s.two("voltage", "V1", "PULSE(0 3.3 1m 1u 1u 1m 2m 50)", (64, y), v=(-24, 124))); s.wire((64, y), (112, y))
    s.gnd(s.two("voltage", "V3", "PULSE(0 1 101m 1u)", (64, 384), v=(-24, 124))); s.net((64, 384), "stuck")
    s.sym("sw", "S1", "SWI", 176, 384); s.wire((176, 400), (176, 384), (224, 384)); s.net((224, 384), "pb13"); s.net((176, 480), "v33"); s.net((128, 464), "stuck"); s.gnd((128, 416))
    s.gnd(s.two("voltage", "V4", "3.3", (320, 384))); s.net((320, 384), "v33")
    e = s.two("cap", "C901", "220n", (112, y), "r"); s.wire(e, (240, y))
    s.gnd((224, y + 80)); s.two("schottky", "D901A", "BAT54", (224, y + 80), "u"); s.wire((224, y + 16), (224, y))
    e = s.two("schottky", "D901B", "BAT54", (240, y), "r"); s.wire(e, (496, y)); s.net((336, y), "pump")
    s.wire((352, y), (352, y + 16)); s.gnd(s.two("cap", "C902", "470n", (352, y + 16)))
    s.wire((448, y), (448, y + 16)); s.gnd(s.two("res", "R901", "100k", (448, y + 16)))
    e = s.two("res", "R902", "47k", (496, y), "r"); s.wire(e, (592, y)); s.sym("npn", "Q901", "S8050", 592, y - 48); s.gnd((656, y + 48))
    s.wire((656, y - 48), (656, y - 80), (672, y - 80)); e = s.two("res", "R903", "10k", (672, y - 80), "r")
    s.wire(e, (800, y - 80)); s.wire((768, y - 80), (768, y - 96)); s.two("res", "R904", "10k", (768, y - 176)); s.wire((768, y - 176), (768, y - 208), (1040, y - 208))
    s.sym("pmos", "Q902", "AO3401A", 800, y, "M180"); s.wire((848, y - 96), (848, y - 208)); s.wire((848, y), (848, y + 32), (1040, y + 32)); s.net((864, y + 32), "GATE_V")
    s.gnd(s.two("voltage", "V2", "5", (1040, y - 208)))
    s.wire((880, y + 32), (880, y + 48)); s.gnd(s.two("res", "R905", "4.7k", (880, y + 48)))
    e = (1040, y + 32)
    for i in (1, 2, 3):
        f = s.two("LED", f"D{i}", "IRLED3", e, v=(-80, 32)); e = (e[0], f[1] + 16); s.wire(f, e)
    s.gnd(s.two("res", "R59", "33", e)); s.text(1112, y + 112, "three phases together:"); s.text(1112, y + 144, "3 x 100 Ohm = 33 Ohm")
    s.cmd(64, 592, ".tran 0 200m 0 5u", ".model IRLED3 D(Is=1.1e-15 N=1.5 Rs=1)", ".model S8050 NPN(Is=1e-14 Bf=200 Vaf=80 Cje=20p Cjc=10p Tf=1n)",
          ".model AO3401A VDMOS(pchan Vto=-0.9 Kp=12 Rd=25m Rs=15m Cgdmax=200p Cgdmin=50p Cgs=600p)", ".model SWI SW(Ron=1 Roff=1G Vt=0.5 Vh=0)",
          ".meas v_on FIND V(GATE_V) AT 95m", ".meas i_led FIND I(R59) AT 95m", ".meas t_on WHEN V(GATE_V)=3.5 RISE=1",
          ".meas t_off TRIG V(stuck) VAL=0.5 RISE=1 TARG I(R59) VAL=3m FALL=LAST", ".meas i_late MAX I(R59) FROM 160m TO 200m")
    s.save()


def trip():
    s = Sheet("6_proposed_hardware_trip", "6. PROPOSED 2: hardware overcurrent trip",
              ["The motor current (one phase) rises slowly to 900 A. Above I_LIM the comparator pulls TRIP_N low: the timer of the Driver CPU switches the gates off.",
               "Needs the 470 Ohm burden. S1 stands for one LM339 (open collector). Results in the SPICE Output Log: i_trip, t_trip."])
    y = 160
    s.net((224, y), "ai_ia"); s.gnd((64, y + 80)); s.sym("bi", "B1", "I=abs(V(mot))/120k", 64, y + 80, "R180", ("0 24 80 Left 2", "3 -40 -28 Left 2")); s.wire((64, y), (352, y))
    s.wire((240, y), (240, y + 16)); s.gnd(s.two("res", "R100", "470", (240, y + 16))); s.wire((320, y), (320, y + 16)); s.gnd(s.two("cap", "Cp11", "10n", (320, y + 16)))
    e = s.two("res", "R911", "1k", (352, y), "r"); s.wire(e, (560, y)); s.net((528, y), "cmp"); s.wire((480, y), (480, y + 16)); s.gnd(s.two("cap", "C911", "1n", (480, y + 16)))
    s.sym("sw", "S1", "LM339", 720, 128); s.wire((560, y), (560, 208), (672, 208)); s.net((672, 160), "i_lim"); s.gnd((720, 224))
    s.wire((720, 144), (720, 96), (992, 96)); s.net((832, 96), "TRIP_N"); s.two("res", "R914", "1k", (992, 96), "r"); s.wire((1072, 96), (1120, 96)); s.gnd(s.two("voltage", "V2", "3.3", (1120, 96)))
    s.net((1120, 96), "healthy"); s.wire((912, 96), (912, 112)); s.gnd(s.two("res", "R915", "10k", (912, 112)))
    s.net((624, 352), "v33"); s.gnd(s.two("voltage", "V3", "3.3", (624, 352))); s.net((784, 320), "v33"); e = s.two("res", "R916", "3.3k", (784, 320)); s.wire(e, (784, 416))
    s.net((784, 416), "i_lim"); s.wire((784, 416), (880, 416)); s.gnd(s.two("res", "R917", "10k", (784, 416))); s.gnd(s.two("cap", "C914", "10n", (880, 416)))
    s.net((64, 352), "mot"); s.gnd(s.two("bv", "B2", "V=900*time/0.2*sin(2*pi*50*time)", (64, 352))); s.text(64, 464, "V(mot): motor current, 1 V = 1 A")
    s.cmd(64, 560, ".tran 0 200m 0 2u", ".model LM339 SW(Ron=60 Roff=10Meg Vt=0 Vh=2m)", ".meas v_lim FIND V(i_lim) AT 10m",
          ".meas t_trip WHEN V(TRIP_N)=1 FALL=1", ".meas i_trip FIND abs(V(mot)) WHEN V(TRIP_N)=1 FALL=1", ".meas v_low MIN V(TRIP_N)")
    s.save()


for f in (gate_drive, optotriac, three_phase, current_input, gate_enable, trip):
    f()
