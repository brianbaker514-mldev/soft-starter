"""Checks hardware/altium: connections against a list read separately from the photos, and CPU
pins against the pin numbers in the firmware."""
import pathlib
import re
import sys
from schdoc import netlist, records

ROOT = pathlib.Path(__file__).resolve().parents[1]
D = ROOT / "hardware/altium"
bad = []
checks = 0


def ok(cond, msg):
    global checks
    checks += 1
    if not cond:
        bad.append(msg)


def exp(text):
    """'NAME: R1.1 R2.2' per line; '-' = unnamed net"""
    out = []
    for l in text.strip().splitlines():
        n, p = l.split(":")
        out.append((n.strip(), set(p.split())))
    return out


E = {}
ledger = lambda s, **k: exp(s.format(**k) if k else s)
# transistor pins B C E; optocoupler 1 A, 2 K, 3 E, 4 C; diodes 1 A, 2 K
E["Detecting"] = []
for p, a, b, r, rk, q, rb, rc, c, u, z, ra in (("A", "U20", "U21", "R62", "R63", "QA1", "R49", "R50", "C14", "UA1", "D9", "RA1"),
                                               ("B", "U25", "U26", "R77", "R78", "QA2", "R64", "R65", "C18", "UA2", "D13", "RA2"),
                                               ("C", "U30", "U31", "R92", "R93", "QA3", "R79", "R80", "C22", "UA3", "D17", "RA3")):
    E["Detecting"] += exp(f"""Sig_{p}: {r}.2 {a}.4 {b}.4
K{p}-: {a}.2 {b}.1 {ra}.2
K{p}+: {rk}.2
-: {a}.1 {b}.2 {rk}.1
Sync_{p}: {q}.C {rc}.1 {c}.1
-: {q}.B {rb}.1
-: {rb}.2 {u}.4
-: {u}.1 {z}.2 {ra}.1""")
E["Detecting"] += exp("""N: UA1.2 UA2.2 UA3.2 D9.1 D13.1 D17.1
GND: U20.3 U21.3 U25.3 U26.3 U30.3 U31.3 UA1.3 UA2.3 UA3.3 R50.2 C14.2 R65.2 C18.2 R80.2 C22.2
VBB(+3.3V): R62.1 R77.1 R92.1 QA1.E QA2.E QA3.E""")

E["Analog_Input"] = []
g = []
for p, r1, r2, r3, t, d, r, c in (("C", "R205", "R204", "R94", "PT1", "DR1", "R95", "Cp8"), ("B", "R203", "R202", "R96", "PT2", "DR2", "R97", "Cp9"),
                                  ("A", "R201", "R200", "R98", "PT3", "DR3", "R99", "Cp10")):
    E["Analog_Input"] += exp(f"-: {r1}.2 {r2}.1\n-: {r2}.2 {r3}.1\n-: {r3}.2 {t}.1\n-: {t}.3 {d}.2\n-: {t}.4 {d}.1\nAI_U{p}: {d}.4 {r}.1 {c}.1")
    g += [d + ".3", r + ".2", c + ".2"]
for p, t, d, r, c in (("A", "CT1", "DR4", "R100", "Cp11"), ("B", "CT2", "DR5", "R102", "Cp12"), ("C", "CT3", "DR8", "R106", "Cp15")):
    E["Analog_Input"] += exp(f"-: {t}.1 {d}.1\n-: {t}.2 {d}.2\nAI_I{p}: {d}.4 {r}.1 {c}.1")
    g += [d + ".3", r + ".2", c + ".2"]
for n, r1, r2, r3, t, d, r, c in (("AI_AB", "R209", "R208", "R101", "PT4", "DR6", "R103", "Cp13"), ("AI_BC", "R207", "R206", "R104", "PT5", "DR7", "R105", "Cp14")):
    E["Analog_Input"] += exp(f"-: {r1}.2 {r2}.1\n-: {r2}.2 {r3}.1\n-: {r3}.2 {t}.1\n-: {t}.3 {d}.1\n-: {t}.4 {d}.2\n{n}: {d}.4 {r}.1 {c}.1")
    g += [d + ".3", r + ".2", c + ".2"]
E["Analog_Input"] += exp(f"""GND: {' '.join(g)}
UC: R205.1 COM_Voltage1.4
UB: R203.1 COM_Voltage1.3
UA: R201.1 COM_Voltage1.2 P_AC.1
N: COM_Voltage1.1 P_AC.2 P_AC2.2
N2: PT1.2 PT2.2 PT3.2
-: P_AC2.1
KA+: R209.1
KB+: PT4.2 R207.1
KC+: PT5.2
IA+: COM_I1.6 COM_I_Small1.6
IA-: COM_I1.5 COM_I_Small1.5
IB+: COM_I1.4 COM_I_Small1.4
IB-: COM_I1.3 COM_I_Small1.3
IC+: COM_I1.2 COM_I_Small1.2
IC-: COM_I1.1 COM_I_Small1.1""")

V, G, V12 = [], ["U15.3", "J1.1", "J2.1", "J3.1", "P3.8", "CON_Fan1.2", "U50A.4", "R131.2", "C70.2"], ["P3.6", "RLY4.2"]
E["Input_Output"] = []
for i, (u, a, b) in enumerate((("U7", "R20", "R21"), ("U8", "R24", "R25"), ("U10", "R28", "R29"), ("U11", "R32", "R33"), ("U13", "R40", "R41")), 1):
    E["Input_Output"] += exp(f"P_IN{i}: P3.{i} {a}.1\n-: {a}.2 {u}.1\nDI_{i}: {u}.4 {b}.1 R{i + 34}.2\n-: LED{i}.2 R{i + 34}.1")
    V += [b + ".2", f"LED{i}.1"]; G += [u + ".2", u + ".3"]
for n, u, ld, rl, ro, rc, rb, d, q, k in (("DO1", "U6", "LD1", "R18", "R17", "R16", "R19", "D5", "Q1", "RLY1"), ("DO2", "U9", "LD2", "R26", "R23", "R22", "R27", "D6", "Q2", "RLY2"),
                                          ("DO3", "U12", "LD3", "R34", "R31", "R30", "R42", "D7", "Q3", "RLY3"), ("DO_FAN", "U14", "LD4", "R45", "R44", "R43", "R46", "D8", "Q4", "RLY4")):
    E["Input_Output"] += exp(f"{n}: {rl}.2 {u}.2\n-: {ld}.2 {rl}.1\n-: {ro}.2 {u}.1\n-: {rc}.2 {u}.4\n-: {u}.3 {rb}.1 {q}.B\n-: {q}.C {d}.1 {k}.1")
    V += [ld + ".1", ro + ".1"]; V12 += [rc + ".1", d + ".2", k + ".5"]; G += [rb + ".2", q + ".E"]
E["Input_Output"] += exp(f"""VAA(+3.3V): {' '.join(V)} R48.1
GND: {' '.join(G)}
+12V: {' '.join(V12)}
+5V: R47.1 U50A.8
-: R47.2 U15.2
PI_Heat: U15.1 J1.2 J2.2 J3.2
Temp_Relay_IN: R48.2 U15.4
K11: RLY1.3
K14: RLY1.4
K12: RLY1.2
K24: RLY2.4
K22: RLY2.2
K34: RLY3.4
K32: RLY3.2
P_FAN: RLY4.4 CON_Fan1.1
AI+: P3.7 R130.1 R131.1
-: R130.2 C70.1 U50A.3
AI_Input: U50A.1 U50A.2""")
E["Input_Output"] += [("-", {f"P2.{i}"}) for i in range(1, 9)] + [("-", {f"RLY{i}.3"}) for i in (2, 3, 4)]

E["Driver_Circuit"] = []
five, vbb, gnd = [], [], []
for p, u, a, b, r, c, d, j in (("A", (16, 17, 18), "U19A.1 U19A.2", "U19B.3 U19B.4", (57, 55, 58, 59, 52, 54, 56, 61, 60, 51, 53), (17, 15, 16), (12, 11, 10), "J4"),
                               ("B", (22, 23, 24), "U19C.5 U19C.6", "U19D.9 U19D.8", (72, 70, 73, 74, 67, 69, 71, 76, 75, 66, 68), (21, 19, 20), (16, 15, 14), "J5"),
                               ("C", (27, 28, 29), "U19E.11 U19E.10", "U19F.13 U19F.12", (87, 85, 88, 89, 82, 84, 86, 91, 90, 81, 83), (25, 23, 24), (20, 19, 18), "J6")):
    (ai, ao), (bi, bo) = a.split(), b.split()
    E["Driver_Circuit"] += exp(f"""Dri_signal_{p}: R{r[0]}.1
-: R{r[0]}.2 R{r[1]}.2 {ai}
-: {ao} R{r[2]}.1 D{d[0]}.1
-: R{r[2]}.2 D{d[0]}.2 C{c[0]}.2 {bi}
-: {bo} R{r[3]}.1
-: R{r[3]}.2 C{c[1]}.2 U{u[2]}.2
-: U{u[0]}.2 U{u[1]}.1
-: U{u[1]}.2 U{u[2]}.1
-: U{u[0]}.4 U{u[1]}.6 R{r[4]}.2 R{r[5]}.1
-: U{u[1]}.4 U{u[2]}.6 R{r[5]}.2 R{r[6]}.1
-: U{u[2]}.4 R{r[6]}.2 R{r[7]}.1
G{p}-: U{u[0]}.6 R{r[4]}.1 D{d[2]}.2 R{r[9]}.1 {j}.2
K{p}-: D{d[2]}.1 R{r[9]}.2 R{r[10]}.1 {j}.1
G{p}+: R{r[7]}.2 D{d[1]}.2 R{r[8]}.1 {j}.4
K{p}+: D{d[1]}.1 R{r[8]}.2 C{c[2]}.2 {j}.3
-: R{r[10]}.2 C{c[2]}.1""")
    five += [f"U{u[0]}.1", f"C{c[1]}.1"]; vbb.append(f"R{r[1]}.1"); gnd.append(f"C{c[0]}.1")
E["Driver_Circuit"] += [("+5V", set(five)), ("VBB(+3.3V)", set(vbb)), ("GND", set(gnd))]

VSS = "49 74 99 27 10 19".split()
VDD = "50 75 100 28 11 22".split()
U = lambda r, ps: " ".join(f"{r}.{p}" for p in ps)
caps = lambda a, b, k: " ".join(f"C{i}.{k}" for i in range(a, b + 1))
E["Driver"] = exp(f"""VBB(+3.3V): {U('U32', VDD)} U32.21 R109.1 P7.1 VR2.2 VR2.4 Cp16.1 Cp17.1 Rp2.1 {caps(26, 32, 1)}
GND: {U('U32', VSS)} U32.94 U32.20 C33.2 C34.2 C35.2 D21.2 P7.2 VR2.1 Cp16.2 Cp17.2 P_LED2.2 {caps(26, 32, 2)}
+5V: VR2.3
-: Rp2.2 P_LED2.1
AX_OSC_IN: U32.12 Y2.1 R107.1 C33.1
AX_OSC_OUT: U32.13 Y2.2 R107.2 C34.1
AX_NRST: U32.14 R109.2 C35.1
AX_SWDIO: U32.72 P7.3
AX_SWCLK: U32.76 P7.4
AX_NC: U32.73
AX_VBAT: U32.6
-: U32.51 R108.1
-: R108.2 D21.1
Sig_A: U32.47
Sync_A: U32.48
Sig_B: U32.24
Sync_B: U32.25
Sig_C: U32.26
Sync_C: U32.29
LCD_TX: U32.68
LCD_RX: U32.69
Dri_signal_C: U32.41
Dri_signal_B: U32.43
Dri_signal_A: U32.45""")
E["Display"] = exp(f"""VAA(+3.3V): {U('U1', VDD)} U1.21 R14.1 P1.1 VR1.2 VR1.4 Cp3.1 Cp4.1 Cp5.1 UM1.8 R5.2 R6.2 {caps(2, 5, 1)} {' '.join(f'R{i}.1' for i in range(7, 13))}
GND: {U('U1', VSS)} U1.94 U1.20 C11.2 C13.2 C14.2 D1.2 P1.2 P2.4 VR1.1 Cp1.2 Cp2.2 Cp3.2 Cp4.2 Cp5.2 UM1.1 UM1.2 UM1.3 UM1.4 UM1.7 {caps(2, 5, 2)} LCD1.1 C1.2 R4.3 C6.2 C7.2 C8.2 C9.2 C10.2 C12.2 {' '.join(f'B{i}.2' for i in range(1, 7))}
+5V: P2.1 VR1.3 Cp1.1 Cp2.1 LCD1.2 LCD1.19 R1.1 R2.1 R4.1
-10V: LCD1.18 R1.3
V0: LCD1.3 R1.2
-: LCD1.20 R4.2
-: LCD1.17 R2.2 C1.1
OSC_IN: U1.12 Y2.1 R13.1 C11.1
OSC_OUT: U1.13 Y2.2 R13.2 C13.1
NRST: U1.14 R14.2 C14.1
NC: U1.73
VBAT: U1.6
SWDIO: U1.72 P1.3
SWCLK: U1.76 P1.4
TX: U1.68 P2.2
RX: U1.69 P2.3
-: U1.63 R3.1
-: R3.2 D1.1
I2C_SCL: U1.1 UM1.6 R6.1
I2C_SDA: U1.2 UM1.5 R5.1
LCD_RS: U1.93 LCD1.4
LCD_RW: U1.92 LCD1.5
LCD_EN: U1.91 LCD1.6
LCD_CS1: U1.79 LCD1.15
LCD_CS2: U1.78 LCD1.16
BT1: U1.46 R7.2 C8.1 B1.1
BT2: U1.42 R8.2 C7.1 B2.1
BT3: U1.30 R9.2 C6.1 B3.1
BT4: U1.44 R10.2 C9.1 B4.1
BT5: U1.40 R11.2 C10.1 B5.1
BT6: U1.32 R12.2 C12.1 B6.1""") + [(f"LCD_D{i}", {f"U1.{88 - i}", f"LCD1.{7 + i}"}) for i in range(8)]
E["Main_CPU"] = exp(f"""GND: {U('U1', VSS)} D4.2 CON_LCD1.4 U2.3 U4.3 U5.3 U3.5 C1.2 R8.1 PR1.1 PR2.1 P_Power1.1 Cp1.2 Cp4.2 M1.2 M1.4 Cp2.2 Cp5.2 VR1.1 Cp3.2 Cp6.2 Cp7.2 P_LED1.2 {caps(5, 11, 2)} UM1.1 UM1.2 UM1.3 UM1.4 UM1.7 P1.2
VAA(+3.3V): R4.1 D2.1 D3.1 U4.1 U5.1 L1.2 Cp7.1 Rp1.1 {caps(5, 11, 1)} UM1.8 R1.2 R2.2 P1.1
+5V: CON_LCD1.1 U2.1 R7.1 R11.1 U3.8 C1.1 R10.2 M1.3 Cp2.1 Cp5.1 VR1.3
+3.3V: VR1.2 VR1.4 Cp3.1 Cp6.1 L1.1
+12V: D_Power1.2 Cp1.1 Cp4.1 M1.1
-: P_Power1.2 D_Power1.1
-: Rp1.2 P_LED1.1
-: U1.1 R14.1
-: R14.2 D4.1
485_RX: U1.69 U2.4 R4.2 R5.2
485_TX: U1.68 R12.1 R6.2
485_DIR: U1.67 R9.1
-: D2.2 R5.1
-: D3.2 R6.1
-: U2.2 R3.1
-: R3.2 U3.1
-: R9.2 U4.2
-: R12.2 U5.2
-: U4.4 R7.2 U3.2 U3.3
-: U5.4 R11.2 U3.4
MOD-: U3.7 R8.2 PR1.2 C2.1 T1.2
MOD+: U3.6 R10.1 PR2.2 C2.2 T1.1
I2C_SCL: U1.92 UM1.6 R2.1
I2C_SDA: U1.93 UM1.5 R1.1
SWDIO: U1.72 P1.3
SWCLK: U1.76 P1.4
LCD_TX: U1.78 CON_LCD1.2
LCD_RX: U1.79 CON_LCD1.3
AI_IA: U1.15
AI_IB: U1.16
AI_IC: U1.17
AI_UC: U1.18
AI_UB: U1.23
AI_UA: U1.24
AI_BC: U1.25
AI_AB: U1.35
DI_4: U1.70
DI_5: U1.71
DI_2: U1.63
DI_3: U1.65
DI_1: U1.62
DO1: U1.81
DO2: U1.83
DO3: U1.85
DO_FAN: U1.57
Temp_Relay_IN: U1.55
NC: U1.73
VBAT: U1.6""")

# proposed circuits, from the tables in docs/IMPROVEMENTS.md
E["Proposed_Gate"] = exp("""GATE_PUMP: C901.1
-: C901.2 D901A.3 D901B.3
-: D901B.2 C902.1 R901.1 R902.1
-: R902.2 Q901.B
-: Q901.C R903.1
-: R903.2 R904.2 Q902.1
-: R904.1 Q902.2 K901A.1
GATE_V: Q902.3 R905.1
+5V: K901A.2 U901E.3 C915.1
-: R911.2 C911.1 U901A.4
-: R912.2 C912.1 U901B.6
-: R913.2 C913.1 U901C.8
I_LIM: U901A.5 U901B.7 U901C.9 U901D.10 R916.2 R917.1 C914.1
TRIP_N: U901A.2 U901B.1 U901C.14 R914.2 R915.1
-: U901D.13
HEALTHY: R914.1
AI_IA: R911.1 R921.1
AI_IB: R912.1 R922.1
AI_IC: R913.1 R923.1
ADC_IA: R921.2 D921A.3 D921B.3
ADC_IB: R922.2 D922A.3 D922B.3
ADC_IC: R923.2 D923A.3 D923B.3
VAA(+3.3V): R916.1 D921B.2 D922B.2 D923B.2
GND: D901A.1 C902.2 R901.2 Q901.E R905.2 C911.2 C912.2 C913.2 R915.2 R917.2 C914.2 U901D.11 U901E.12 C915.2 D921A.1 D922A.1 D923A.1 R932.2 R935.2 R938.2 Q931.E Q932.E Q933.E""")
for a, b, u, q, v in ((2, 931, "U18", "Q931", 0), (6, 934, "U24", "Q932", 0), (10, 937, "U29", "Q933", 0)):
    E["Proposed_Gate"] += exp(f"U19_{a}: R{b}.1\n-: R{b}.2 R{b + 1}.1 {q}.B\n-: {q}.C R{b + 2}.1\n{u}_2: R{b + 2}.2")
E["Proposed_IO"] = exp("""L1: F901.1
L2: F902.1
L3: F903.1
-: F901.2 KM1A.1
-: F902.2 KM1B.1
-: F903.2 KM1C.1
-: KM1A.2 F904.1
-: KM1B.2 F905.1
-: KM1C.2 F906.1
KA-: F904.2 RV901.1 RV903.1
KB-: F905.2 RV901.2 RV902.1
KC-: F906.2 RV902.2 RV903.2
L_CTRL: F907.1
K12: F907.2
K14: K901B.1
-: K901B.2 KM1.A1 R941.1
-: R941.2 C941.1
N_CTRL: KM1.A2 C941.2
P_IN2: KM1D.2
-: R47.2 U15.1
-: U15.2 S901.1
-: S901.2 S902.1
-: S902.2 S903.1
Temp_Relay_IN: U15.4
AI_NTC: R942.2 RT901.1 C942.1
-: K902.2 K903.1
-: K903.2 K904.1
P_IN1: K904.2
P_IN4: K905.2
N2: JP901.1
N: JP901.2
DI_1: C951.1
DI_2: C952.1
DI_3: C953.1
DI_4: C954.1
DI_5: C955.1
PWR_IN: F908.1
-: F908.2 D_Power1.1
+12V: D_Power1.2 D941.K Cp941.1 KM1D.1 K902.1 K905.1
+5V: R47.1 D942.K U4.4
NRST: U902.2
AX_NRST: U903.2
VBB(+3.3V): U903.3
485_DIR: R9.1
-: R9.2 U4.2
RE_DE: U4.3 R7.1
MOD+: R951.1 D943.1
MOD-: R951.2 D943.2
LCD_TX: R952.1
LCD_RX: R953.1
CON_LCD1_2: R952.2 D944.2
CON_LCD1_3: R953.2 D945.2
AI+: R131.1
AI_Input: R954.1
ADC_AI: R954.2 D946A.3 D946B.3
VAA(+3.3V): R942.1 U902.3 U4.1 D946B.2
GND: S903.2 U15.3 RT901.2 C942.2 C951.2 C952.2 C953.2 C954.2 C955.2 D941.A Cp941.2 D942.A U902.1 U903.1 R7.2 D943.3 D944.1 D945.1 R131.2 D946A.1""")

port, owner = {}, {}
for name, want in E.items():
    recs = records(D / f"{name}.SchDoc")
    got = netlist(recs)
    cpu = {"Main_CPU": "U1", "Driver": "U32", "Display": "U1"}.get(name)
    refs = [r["TEXT"] for r in recs if r["RECORD"] == "34"]
    ok(len(refs) == len(set(refs)), f"{name}: duplicate reference")
    EXISTING = {"R47", "U15", "D_Power1", "U4", "R9", "R7", "R131"}  # drawn again on a proposed sheet with a new value or connection
    for r in refs if name != "Display" else ():  # the display is a separate board
        if "Proposed" in name and r in EXISTING:
            ok(r in owner, f"{r} on {name} is not an existing part"); continue
        ok(r not in owner, f"{r} is used on {name} and on {owner.get(r)}"); owner[r] = name
    used = set()
    for n, pins in want:
        ok(not (pins & used), f"{name}: list error {pins & used}")
        used |= pins
        hit = [g for g in got if g[1] & pins]
        ok(len(hit) == 1 and hit[0][1] == pins, f"{name} {n}: expected {sorted(pins)}, drawing has {[sorted(h[1]) for h in hit]}")
        if hit and n != "-":
            ok(hit[0][0] == {n}, f"{name} {n}: named {hit[0][0]}")
        if hit and n == "-":
            ok(not hit[0][0], f"{name} {sorted(pins)}: unexpected name {hit[0][0]}")
    for names, pins in got:  # everything else must be a single unused CPU pin
        if not pins & used:
            ok(len(pins) == 1 and next(iter(pins)).startswith(f"{cpu}.") and not names, f"{name}: not in the list: {names} {sorted(pins)}")
    if cpu:
        num = {r["DESIGNATOR"]: re.split(r"[-/]", r["NAME"])[0] for r in recs if r["RECORD"] == "2" and len(r["NAME"]) > 1 and r["NAME"][0] == "P" and r["NAME"][1] in "ABCDE"}
        port[name] = {num[q.split(".")[1]]: next(iter(n), "") for n, ps in got for q in ps if q.startswith(cpu + ".") and q.split(".")[1] in num}

# firmware: "PXn" next to the net name in the headers' check lists
src = {n: (ROOT / p).read_text() for n, p in (("Driver", "control/target/board_ctrl.h"), ("Main_CPU", "measure/target/board_meas.h"), ("Display", "hmi/target/board_hmi.h"))}
for net, pin in re.findall(r"^ \*   ((?:Sync|Sig|Dri|LCD)_\w+)\s+(P[A-E]\d+)", src["Driver"], re.M):
    ok(port["Driver"][pin] == net.replace("Dri_", "Dri_signal_"), f"Driver {pin}: firmware {net}, drawing {port['Driver'][pin]}")
ch = lambda c: f"PA{c}" if c < 8 else f"PB{c - 8}" if c < 10 else f"PC{c - 10}"
for k, net in (("IA", "AI_IA"), ("IB", "AI_IB"), ("IC", "AI_IC"), ("UA", "AI_UA"), ("UB", "AI_UB"), ("UC", "AI_UC"), ("UAB", "AI_AB"), ("UBC", "AI_BC")):
    pin = ch(int(re.search(rf"#define ADC_{k} (\d+)", src["Main_CPU"])[1]))
    ok(port["Main_CPU"][pin] == net, f"Main CPU {pin}: firmware {net}, drawing {port['Main_CPU'][pin]}")
for k, net in (("DO1", "DO1"), ("DO2", "DO2"), ("DO3", "DO3"), ("FAN", "DO_FAN"), ("TEMP", "Temp_Relay_IN"), ("DI1", "DI_1"), ("DI2", "DI_2"), ("DI3", "DI_3"), ("DI4", "DI_4"), ("DI5", "DI_5")):
    m = re.search(rf"#define {k}_PORT GPIO(\w)", src["Main_CPU"])
    pin = f"P{m[1] if m else 'D'}{re.search(rf'#define {k}_PIN ([0-9]+)', src['Main_CPU'])[1]}"
    ok(port["Main_CPU"][pin] == net, f"Main CPU {pin}: firmware {net}, drawing {port['Main_CPU'][pin]}")
for net, pin in re.findall(r"^ \*   (BT\d)\s+(P[A-E]\d+)", src["Display"], re.M) + [("LCD_EN", "PB5"), ("LCD_RW", "PB6"), ("LCD_RS", "PB7"), ("LCD_CS1", "PC11"), ("LCD_CS2", "PC10"), ("TX", "PA9"), ("RX", "PA10")]:
    ok(port["Display"][pin] == net, f"Display {pin}: firmware {net}, drawing {port['Display'][pin]}")
# marks on the present sheets, and the CPU pins that the switched-off code uses: must be free
marks = {(n, c["TEXT"]): r["TEXT"] for n in E for rs in [records(D / f"{n}.SchDoc")] for r in rs if r.get("NAME") == "Proposed" for c in rs if c["RECORD"] == "34" and c["OWNERINDEX"] == r["OWNERINDEX"]}
for refs, v in (("C17 C21 C25", "10n"), ("R61 R76 R91", "510R/3W pulse-proof"), ("R53 R68 R83", "100R/5W pulse-proof"), ("U19A U19B U19C U19D U19E U19F", "74HCT04"), ("R47", "680R"), ("U15", "turn LED round"),
                ("R131", "150R"), ("R20 R24 R28 R32 R40", "2.2k"), ("R62 R77 R92", "10k"), ("R63 R78 R93", "2 x 110k/1W in series"), ("R100 R102 R106", "470R 1%"), (" ".join(f"Cp{i}" for i in range(8, 16)), "10n"), ("R7", "to GND, see sheet Proposed_IO")):
    for q in refs.split():
        ok([t for (n, c), t in marks.items() if c == q] == ["PROPOSED: " + v], f"{q}: proposed value {[t for (n, c), t in marks.items() if c == q]}")
ok(len(marks) == 41, f"{len(marks)} proposed marks")
for n, pins in (("Driver", ("PB13", "PE15")), ("Main_CPU", ("PB12", "PC4"))):
    for q in pins:
        ok(not port[n].get(q), f"{n} {q} is not free: {port[n].get(q)}")
names = {r["NAME"] for r in records(D / "Main_CPU.SchDoc") if r["RECORD"] == "2" and "NAME" in r}
ok("R\\E\\" in names and "RE" not in names, "MAX485 pin 2 must be RE with a bar (active low)")
for i in range(8):
    ok(port["Display"][f"PD{i}"] == f"LCD_D{7 - i}", f"Display PD{i}")

print(f"schematics: {checks} checks, {len(bad)} failed")
print("\n".join(bad))
sys.exit(bool(bad))
