"""Redraws the photographed schematics as Altium files in hardware/altium.
RED = not legible, cut off or guessed. GREEN = use by the firmware. PURPLE = proposed change.

The sheets Proposed_* show circuits that are NOT on the board (docs/IMPROVEMENTS.md). They are in
their own project, so that FSD_MainBoard still describes the real board."""
import pathlib
from schdoc import BLACK, GREEN, NAVY, PURPLE, RED, Sheet

OUT = pathlib.Path(__file__).resolve().parents[1] / "hardware/altium"
VAA, VBB = "VAA(+3.3V)", "VBB(+3.3V)"


def seq(names, nums):
    return list(zip(nums, names))


PA = [f"PA{i}" for i in range(16)]
PA[0], PA[13], PA[14], PA[15] = "PA0-WKUP", "PA13/JTMS/SWDIO", "PA14/JTCK/SWCLK", "PA15/JTDI"
PB = [f"PB{i}" for i in range(16)]
PB[2], PB[3], PB[4] = "PB2/BOOT1", "PB3/JTDO", "PB4/JNTRST"
PC = [f"PC{i}" for i in range(16)]
PC[13], PC[14], PC[15] = "PC13-TAMPER-RTC", "PC14-OSC32_IN", "PC15-OSC32_OUT"
R = lambda a, b: list(range(a, b + 1))
pa = seq(PA, R(23, 26) + R(29, 32) + R(67, 72) + [76, 77])
pb = seq(PB, [35, 36, 37] + R(89, 93) + [95, 96, 47, 48] + R(51, 54))
pc = seq(PC, R(15, 18) + [33, 34] + R(63, 66) + R(78, 80) + [7, 8, 9])
pd = seq([f"PD{i}" for i in range(16)], R(81, 88) + R(55, 62))
pe = seq([f"PE{i}" for i in range(16)], [97, 98] + R(1, 5) + R(38, 46))
vdd = [(50, "VDD_1"), (75, "VDD_2"), (100, "VDD_3"), (28, "VDD_4"), (11, "VDD_5"), None, (22, "VDDA")]
vss = [(49, "VSS_1"), (74, "VSS_2"), (99, "VSS_3"), (27, "VSS_4"), (10, "VSS_5"), None, (19, "VSSA")]
LEFT = (pa[:8] + [None] + pa[8:] + [None] + pb[:8] + [None] + pb[8:] + [None, (12, "OSC_IN"), (13, "OSC_OUT"), None, None, None,
        (94, "BOOT0"), None, (14, "NRST"), None, None, (20, "VREF-"), (21, "VREF+"), None, (73, "NC"), None, (6, "VBAT"), None] + vdd)
RIGHT = (pc[:8] + [None] + pc[8:] + [None] + pd[:8] + [None] + pd[8:] + [None] + pe[:8] + [None] + pe[8:] + [None, None] + vss)
assert sorted(p[0] for p in LEFT + RIGHT if p) == R(1, 100)


def mcu(s, ref, x, y, nets, fw, wired=(), col=None):
    """nets/fw: port name -> label / firmware note. A label starting with ? is drawn red."""
    L = [(str(p[0]), p[1], 10 + 10 * i, 7 if p[1][0] == "V" else 1) for i, p in enumerate(LEFT) if p]
    Q = [(str(p[0]), p[1], 10 + 10 * i, 7 if p[1][0] == "V" else 1) for i, p in enumerate(RIGHT) if p]
    P = s.box("STM32F103VBT6", ref, "STM32F103VBT6", x, y, 240, 10 * max(len(LEFT), len(RIGHT)) + 10, L, Q, plen=30, col=col)
    at = {}
    for side, pins in ((-1, L), (1, Q)):
        for num, name, *_ in pins:
            px, py = P[num]
            key = name.split("/")[0].split("-")[0] if name[0] == "P" else name
            at[key] = (px, py)
            if name[0] != "P" and key not in nets:
                continue
            if key in wired:
                continue
            n = nets.get(key)
            if n is None:
                s.wire((px, py), (px + side * 20, py))
                continue
            bad = n[0] == "?"
            s.wire((px, py), (px + side * 110, py))
            s.net(px - 108 if side < 0 else px + 35, py, n.lstrip("?"), *([RED] if bad else []))
            if key in fw:
                s.text(px + side * 116, py - 5, fw[key], RED if bad else GREEN, just=2 if side < 0 else 0)
    return at


def rail_vss(s, at):
    x0, y1 = at["VSS_1"]
    x = x0 + 90
    for k in ("VSS_1", "VSS_2", "VSS_3", "VSS_4", "VSS_5", "VSSA"):
        s.wire(at[k], (x, at[k][1]))
    s.wire((x, y1), (x, at["VSSA"][1]))
    s.wire((x, y1), (x + 30, y1))
    s.arrow(x + 30, y1, 0)


def rail_vdd(s, at, name):
    x0, y1 = at["VDD_1"]
    x = x0 - 50
    for k in ("VDD_1", "VDD_2", "VDD_3", "VDD_4", "VDD_5", "VDDA"):
        s.wire(at[k], (x, at[k][1]))
    s.wire((x, y1), (x, at["VDDA"][1]))
    s.wire((x, y1), (x - 20, y1))
    s.pw(x - 20, y1, name, 2)


def clock_reset(s, at, pre, supply, r):
    """r: c1, c2, xtal, rosc, rrst, crst as (ref, val, colour)"""
    x, y = at["OSC_IN"]
    xo = x - 130
    s.wire((x, y), (xo, y), (xo, y + 30), (x - 290, y + 30))
    s.wire((x, y - 10), (xo, y - 10), (xo, y - 50), (x - 290, y - 50))
    s.net(x - 100, y, pre + "OSC_IN"); s.net(x - 100, y - 10, pre + "OSC_OUT")
    s.two("RES", r["rosc"][0], r["rosc"][1], x - 170, y - 10, "v", r["rosc"][2])
    s.two("XTAL", r["xtal"][0], r["xtal"][1], x - 220, y - 10, "v", r["xtal"][2])
    for cx in (x - 170, x - 220):
        s.wire((cx, y + 30), (cx, y + 10)); s.wire((cx, y - 30), (cx, y - 50))
    s.two("CAP", r["c1"][0], r["c1"][1], x - 310, y + 30, "l", r["c1"][2])
    s.two("CAP", r["c2"][0], r["c2"][1], x - 310, y - 50, "l", r["c2"][2])
    s.wire((x - 330, y + 30), (x - 350, y + 30), (x - 350, y - 50), (x - 330, y - 50))
    s.wire((x - 350, y - 10), (x - 370, y - 10)); s.arrow(x - 370, y - 10, 2)
    for k in ("BOOT0", "VREF-"):
        px, py = at[k]
        s.wire((px, py), (px - 70, py)); s.arrow(px - 70, py, 2)
    px, py = at["VREF+"]
    s.wire((px, py), (px - 70, py)); s.pw(px - 70, py, supply, 2)
    px, py = at["NRST"]
    s.wire((px, py), (px - 150, py), (px - 150, py - 60)); s.net(px - 100, py, pre + "NRST")
    s.two("CAP", r["crst"][0], r["crst"][1], px - 150, py - 80, "v", r["crst"][2]); s.arrow(px - 150, py - 100)
    s.wire((px - 150, py - 30), (px - 170, py - 30))
    s.two("RES", r["rrst"][0], r["rrst"][1], px - 190, py - 30, "h", r["rrst"][2])
    s.wire((px - 210, py - 30), (px - 230, py - 30), (px - 230, py - 10)); s.pw(px - 230, py - 10, supply)
    for k, t in (("NC", pre + "NC"), ("VBAT", pre + "VBAT")):
        px, py = at[k]
        s.wire((px, py), (px - 70, py)); s.net(px - 68, py, t)


def pin_led(s, at, side, r, d, shift=0):
    x, y = at
    if shift:
        s.wire((x, y), (x + side * shift, y)); x += side * shift
    f = lambda u: x + side * u
    s.wire((x, y), (f(120), y))
    s.two("RES", *r[:2], f(140), y, "h" if side > 0 else "l", r[2])
    s.wire((f(160), y), (f(180), y))
    s.two("LED", *d[:2], f(200), y, "h" if side > 0 else "l", d[2])
    s.wire((f(220), y), (f(240), y)); s.arrow(f(240), y, 0 if side > 0 else 2)


def cap_bank(s, x, y, refs, supply, col=None):
    n = len(refs)
    s.wire((x, y), (x + 50 * (n - 1), y)); s.wire((x, y - 60), (x + 50 * (n - 1), y - 60))
    for i, r in enumerate(refs):
        cx = x + 50 * i
        s.wire((cx, y), (cx, y - 10)); s.two("CAP", r, "0.1u", cx, y - 30, "v", col); s.wire((cx, y - 50), (cx, y - 60))
    s.wire((x, y), (x, y + 20)); s.pw(x, y + 20, supply)
    m = x + 50 * (n // 2)
    s.wire((m, y - 60), (m, y - 70)); s.arrow(m, y - 70)


def cap_down(s, kind, ref, val, x, y, col=None):
    """y = rail"""
    s.wire((x, y), (x, y - 10)); s.two(kind, ref, val, x, y - 30, "v", col); s.arrow(x, y - 50)


def ams1117(s, ref, x, y, col=None):
    """returns y of the output rail; Vin wire end = (x-20, rail), out = (x+110, rail)"""
    s.box("AMS1117", ref, "AMS1117", x, y, 90, 60, [("3", "Vin", 40)], [("2", "Vout", 20), ("4", "Vout", 40)], [("1", "GND", 45)], col=col)
    s.wire((x + 110, y - 20), (x + 130, y - 20), (x + 130, y - 40)); s.wire((x + 110, y - 40), (x + 130, y - 40))
    s.arrow(x + 45, y - 80)
    return y - 40


def power_led(s, x, y, r, d):
    s.wire((x, y), (x, y - 10)); s.two("RES", *r, x, y - 30, "v")
    s.two("LED", *d, x, y - 70, "v"); s.arrow(x, y - 90)


def eeprom(s, x, y, r1, r2, supply, col=None):
    P = s.box("AT24C08", "UM1", "AT24C08", x, y, 100, 90, [("1", "A0", 15), ("2", "A1", 35), ("3", "A2", 55), ("4", "VSS", 75)],
              [("8", "VCC", 15), ("7", "WP", 35), ("6", "SCL", 55), ("5", "SDA", 75)], col=col)
    gx = x - 40
    for k in "1234":
        s.wire(P[k], (gx, P[k][1]))
    s.wire((gx, P["1"][1]), (gx, y - 130)); s.gnd(gx, y - 130)
    s.wire(P["8"], (x + 140, y - 15), (x + 140, y + 20)); s.pw(x + 140, y + 20, supply)
    s.wire(P["7"], (x + 210, y - 35), (x + 210, y + 20)); s.gnd(x + 210, y + 20, 1)
    s.wire(P["6"], (x + 250, y - 55), (x + 250, y - 90)); s.net(x + 150, y - 55, "I2C_SCL")
    s.wire(P["5"], (x + 200, y - 75), (x + 200, y - 90)); s.net(x + 132, y - 75, "I2C_SDA")
    s.two("RES", r1, "4.7K", x + 200, y - 110, "v", col); s.two("RES", r2, "4.7K", x + 250, y - 110, "v", col)
    s.wire((x + 200, y - 130), (x + 200, y - 150)); s.wire((x + 250, y - 130), (x + 250, y - 140), (x + 200, y - 140))
    s.pw(x + 200, y - 150, supply, 3)


def swd(s, ref, x, y, nets, col=None):
    P = s.header(ref, "Header 4", x, y, 4, col=col)
    for k, t in zip("1234", nets):
        s.wire(P[k], (P[k][0] + 70, P[k][1])); s.net(P[k][0] + 5, P[k][1], t)


def title(s, x, y, t, sub=()):
    s.text(x, y, t, BLACK, 3)
    s.note(x, y - 22, ["RED = not readable, cut off or guessed: check on the real board.   GREEN = use by the firmware."] + list(sub), RED)
    s.text(x, y - 36, "PURPLE = PROPOSED value, not on the board yet. See the sheets Proposed and docs/IMPROVEMENTS.md.", PURPLE, 2)


def free_pin(s, at, key, side, t):
    """marks a free CPU pin that a proposed circuit uses"""
    s.text(at[key][0] + side * 26, at[key][1] - 5, "PROPOSED: " + t, PURPLE, just=2 if side < 0 else 0)


# ================================================================== Driver
def driver():
    s = Sheet("Driver - SCR control CPU", "A2", "2")
    title(s, 60, 1520, "Driver (SCR control CPU)")
    nets = {"PA1": "Sig_B", "PA2": "Sync_B", "PA3": "Sig_C", "PA4": "Sync_C", "PA9": "LCD_TX", "PA10": "LCD_RX", "PA13": "AX_SWDIO",
            "PA14": "AX_SWCLK", "PB10": "Sig_A", "PB11": "Sync_A", "PE10": "Dri_signal_C", "PE12": "Dri_signal_B", "PE14": "Dri_signal_A"}
    fw = {"PA1": "blocking voltage B, low = present", "PA2": "mains sync B (EXTI2)", "PA3": "blocking voltage C, low = present",
          "PA4": "mains sync C (EXTI4)", "PA9": "bus transmit (USART1_TX)", "PA10": "bus receive (USART1_RX)",
          "PB10": "blocking voltage A, low = present", "PB11": "mains sync A (EXTI11)",
          "PE10": "gate C (TIM1_CH2N), low = on", "PE12": "gate B (TIM1_CH3N), low = on", "PE14": "gate A (TIM1_CH4), low = on"}
    at = mcu(s, "U32", 760, 1400, nets, fw, ("PB12",))
    free_pin(s, at, "PB13", -1, "GATE_PUMP, gate enable"); free_pin(s, at, "PE15", 1, "TRIP_N, hardware trip (TIM1_BKIN)")
    pin_led(s, at["PB12"], -1, ("R108", "1K", RED), ("D21", "LED", RED), 260)
    s.text(220, at["PB12"][1] - 5, "status LED", GREEN, just=2)
    clock_reset(s, at, "AX_", VBB, dict(c1=("C33", "22p", RED), c2=("C34", "22p", RED), xtal=("Y2", "8M", None), rosc=("R107", "1M", RED),
                                        rrst=("R109", "4.7K", None), crst=("C35", "0.1u", RED)))
    rail_vdd(s, at, VBB); rail_vss(s, at)
    swd(s, "P7", 120, 1300, [VBB, "GND", "AX_SWDIO", "AX_SWCLK"], RED)
    y = ams1117(s, "VR2", 1500, 1300)
    s.wire((1480, y), (1450, y), (1450, y + 20)); s.pw(1450, y + 20, "+5V")
    s.wire((1630, y), (1800, y)); s.wire((1660, y), (1660, y + 30)); s.pw(1660, y + 30, VBB)
    cap_down(s, "CAPP", "Cp16", "10u", 1640, y, RED); cap_down(s, "CAP", "Cp17", "0.1u", 1710, y, RED)
    power_led(s, 1800, y, ("Rp2", "1K"), ("P_LED2", ""))
    cap_bank(s, 1450, 1080, [f"C{i}" for i in range(26, 33)], VBB)
    s.note(1450, 900, ["CHECK ON THE REAL BOARD", "1. Dri_signal_A/B/C go to the Driver_Circuit sheet: LOW = SCR on.",
                       "2. Only three gate lines, one per SCR pair.",
                       "3. Sync, Sig and Dri_signal of one letter must be the same phase.",
                       "4. The small arrows are GND; the print does not show their name.",
                       "5. Reference numbers in red are blurred in the photo."])
    return s


# ================================================================== Main CPU
def main_cpu():
    s = Sheet("Main CPU - measurement", "A2", "1")
    s.proposed = {"R7": "to GND, see sheet Proposed_IO"}
    title(s, 60, 1520, "Main CPU (measurement)")
    nets = {"PC0": "AI_IA", "PC1": "AI_IB", "PC2": "AI_IC", "PC3": "AI_UC", "PC6": "?DI_2", "PC8": "?DI_3", "PC10": "LCD_TX", "PC11": "LCD_RX",
            "PD0": "DO1", "PD2": "DO2", "PD4": "DO3", "PD8": "Temp_Relay_IN", "PD10": "DO_FAN", "PD15": "DI_1",
            "PA0": "AI_UB", "PA1": "AI_UA", "PA2": "AI_BC", "PB0": "AI_AB", "PA8": "485_DIR", "PA9": "485_TX", "PA10": "485_RX",
            "PA11": "DI_4", "PA12": "DI_5", "PB6": "I2C_SCL", "PB7": "I2C_SDA", "PA13": "?SWDIO", "PA14": "?SWCLK"}
    fw = {"PC0": "motor current A", "PC1": "motor current B", "PC2": "motor current C", "PC3": "supply voltage C",
          "PC6": "number not readable, no function", "PC8": "number not readable, no function", "PC10": "bus transmit (USART3_TX)",
          "PC11": "bus receive (USART3_RX)", "PD0": "main contactor enable, low = on", "PD2": "start complete, low = on",
          "PD4": "fault, low = on", "PD8": "heatsink switch, low = too hot", "PD10": "fan, low = on", "PD15": "external interlock, low = closed",
          "PA0": "supply voltage B", "PA1": "supply voltage A, frequency", "PA2": "motor voltage B-C", "PB0": "motor voltage A-B",
          "PA8": "MAX485 direction, held low: receive only", "PA9": "to MAX485; no software function yet", "PA10": "from MAX485; no software function yet", "PA11": "no function", "PA12": "no function", "PB6": "to EEPROM AT24C08; no software function yet", "PB7": "to EEPROM AT24C08; no software function yet",
          "PA13": "label cut off, fixed by the chip", "PA14": "label cut off, fixed by the chip"}
    at = mcu(s, "U1", 420, 1400, nets, fw, ("PE2",), None)
    free_pin(s, at, "PB12", -1, "HEALTHY, hardware trip"); free_pin(s, at, "PC4", 1, "AI_NTC, heatsink temperature")
    pin_led(s, at["PE2"], 1, ("R14", "1K", None), ("D4", "LED", None)); s.text(at["PE2"][0] + 262, at["PE2"][1] - 5, "status LED", GREEN)
    for k in ("OSC_IN", "OSC_OUT", "BOOT0", "NRST", "VREF-", "VREF+", "VDD_1", "VDD_2", "VDD_3", "VDD_4", "VDD_5", "VDDA"):
        x, y = at[k]; s.wire((x, y), (x - 70, y))
    for k in ("NC", "VBAT"):
        x, y = at[k]; s.wire((x, y), (x - 70, y)); s.net(x - 68, y, k)
    s.note(60, at["OSC_IN"][1] + 10, ["Crystal circuit cut off in the photo.", "Expected: 8 MHz, as on the other boards"])
    s.note(60, at["NRST"][1] + 20, ["Boot, reset and VREF circuits cut off"]); s.note(60, at["VDD_1"][1], ["Supply connections cut off,", "expected " + VAA])
    s.note(60, 1190, ["AI_Input: its CPU pin is cut off", "in the photo. The firmware", "does not use it."])
    rail_vss(s, at)
    # display connector
    P = s.header("CON_LCD1", "Header 4", 1330, 1420, 4, "L")
    s.wire(P["1"], (1240, P["1"][1]), (1240, 1430)); s.pw(1240, 1430, "+5V")
    for k, t in (("2", "LCD_TX"), ("3", "LCD_RX")):
        s.wire(P[k], (1240, P[k][1])); s.net(1245, P[k][1], t)
    s.wire(P["4"], (1240, P["4"][1]), (1240, 1335)); s.gnd(1240, 1335)
    s.note(1380, 1410, ["Display cable: pin 2 is TX on BOTH boards.", "Pins 2 and 3 must be crossed in the cable."])
    # 485 LEDs
    s.wire((1080, 1200), (1130, 1200)); s.wire((1080, 1200), (1080, 1215)); s.pw(1080, 1215, VAA)
    for x, d, r, t in ((1080, "D2", "R5", "485_RX"), (1130, "D3", "R6", "485_TX")):
        s.wire((x, 1200), (x, 1190)); s.two("LED", d, "", x, 1170, "v", RED); s.wire((x, 1150), (x, 1140))
        s.two("RES", r, "1K", x, 1120, "v"); s.wire((x, 1100), (x, 1040)); s.net(x, 1045, t, o=1)
    # RS-485
    # "R\\E\\" is Altium's notation for RE with a bar: active low. Low on RE and DE together = receive.
    s.box("MAX485", "U3", "MAX485", 1700, 1220, 100, 150, [("1", "RO", 20), ("2", "R\\E\\", 60), ("3", "DE", 90), ("4", "DI", 130)],
          [("8", "VCC", 20), ("7", "B", 60), ("6", "A", 90), ("5", "GND", 130)])
    P = s.opto("U2", "", 1460, 1250, led="R", ledup=True, eup=True)      # C 485_RX, E GND
    s.wire(P["E"], (1400, 1260), (1400, 1275)); s.gnd(1400, 1275, 1)
    s.wire(P["C"], (1240, 1240)); s.net(1245, 1240, "485_RX")
    s.two("RES", "R4", "4.7K", 1330, 1280, "v"); s.wire((1330, 1260), (1330, 1240)); s.pw(1330, 1300, VAA)
    s.two("RES", "R3", "510", 1550, 1260); s.wire(P["K"] if P["K"][1] == 1260 else P["A"], (1530, 1260))
    s.wire((1570, 1260), (1640, 1260), (1640, 1200), (1680, 1200))
    s.wire(P["A"] if P["A"][1] == 1240 else P["K"], (1560, 1240)); s.pw(1560, 1240, "+5V", 0)
    for ref, y, r, net, sup in (("U4", 1150, "R9", "485_DIR", "R7"), ("U5", 1050, "R12", "485_TX", "R11")):
        P = s.opto(ref, "", 1460, y)
        s.wire(P["A"], (1390, y + 10)); s.pw(1390, y + 10, VAA, 2)
        s.two("RES", r, "510", 1330, y - 10); s.wire(P["K"], (1350, y - 10)); s.wire((1310, y - 10), (1240, y - 10)); s.net(1245, y - 10, net)
        s.wire(P["E"], (1520, y - 10), (1520, y - 20)); s.gnd(1520, y - 20)
        s.two("RES", sup, "4.7K", 1540, y + 40, "v"); s.wire((1540, y + 20), (1540, y + 10)); s.pw(1540, y + 60, "+5V", 2 if ref == "U4" else 1)
        if ref == "U4":
            s.wire(P["C"], (1680, y + 10)); s.wire((1660, 1160), (1660, 1130), (1680, 1130))
        else:
            s.wire(P["C"], (1640, y + 10), (1640, 1090), (1680, 1090))
    s.wire((1820, 1200), (1840, 1200), (1840, 1290)); s.pw(1840, 1290, "+5V")
    s.wire((1840, 1270), (1860, 1270)); s.two("CAP", "C1", "0.1u", 1880, 1270); s.wire((1900, 1270), (1920, 1270), (1920, 1240))
    s.wire((1920, 1250), (2000, 1250)); s.wire((2000, 1250), (2000, 1270)); s.gnd(2000, 1270, 1)
    s.two("RES", "R8", "360", 1920, 1220, "v"); s.wire((1920, 1200), (1920, 1160))
    s.two("TVS", "PR1", "", 2000, 1210, "v"); s.wire((2000, 1250), (2000, 1230)); s.wire((2000, 1190), (2000, 1160))
    s.wire((1820, 1160), (2070, 1160)); s.net(2035, 1160, "MOD-"); s.wire((1820, 1130), (1860, 1130), (1860, 1100), (2070, 1100)); s.net(2035, 1100, "MOD+")
    s.two("CAP", "C2", "300p", 1960, 1130, "v", RED); s.wire((1960, 1160), (1960, 1150)); s.wire((1960, 1110), (1960, 1100))
    s.two("RES", "R10", "360", 1920, 1070, "v"); s.wire((1920, 1100), (1920, 1090)); s.pw(1920, 1050, "+5V", 3)
    s.two("TVS", "PR2", "", 2000, 1070, "u", RED); s.wire((2000, 1100), (2000, 1090)); s.gnd(2000, 1050)
    s.wire((1820, 1090), (1840, 1090), (1840, 1060)); s.gnd(1840, 1060)
    P = s.header("T1", "Terminal 2", 2130, 980, 2, "L")
    for k, t in (("1", "MOD+"), ("2", "MOD-")):
        s.wire(P[k], (2060, P[k][1])); s.net(2062, P[k][1], t)
    # power
    P = s.header("P_Power1", "Terminal 2", 1000, 820, 2)
    s.wire(P["1"], (1070, 810), (1070, 830)); s.arrow(1070, 830, 1)
    s.wire(P["2"], (1090, 790)); s.two("DIODE", "D_Power1", "", 1110, 790); s.wire((1130, 790), (1300, 790))
    cap_down(s, "CAPP", "Cp1", "470u", 1160, 790); cap_down(s, "CAP", "Cp4", "0.1u", 1220, 790)
    s.wire((1220, 790), (1220, 810)); s.pw(1220, 810, "+12V")
    s.box("LM2596", "M1", "DC-DC LM2596", 1320, 810, 110, 70, [("1", "IN+", 20), ("2", "IN-", 50)], [("3", "OUT+", 20), ("4", "OUT-", 50)])
    s.wire((1300, 760), (1285, 760), (1285, 750)); s.arrow(1285, 750); s.wire((1450, 760), (1465, 760), (1465, 750)); s.arrow(1465, 750)
    y = ams1117(s, "VR1", 1680, 830); assert y == 790
    s.wire((1450, 790), (1660, 790)); s.wire((1530, 790), (1530, 810)); s.pw(1530, 810, "+5V")
    cap_down(s, "CAPP", "Cp2", "10u", 1530, 790); cap_down(s, "CAP", "Cp5", "0.1u", 1590, 790)
    s.wire((1810, 790), (1910, 790)); s.wire((1830, 790), (1830, 810)); s.pw(1830, 810, "+3.3V")
    cap_down(s, "CAPP", "Cp3", "10u", 1820, 790); cap_down(s, "CAP", "Cp6", "0.1u", 1880, 790)
    s.two("IND", "L1", "100u", 1930, 790, "h", RED); s.wire((1950, 790), (2070, 790)); s.wire((2010, 790), (2010, 810)); s.pw(2010, 810, VAA)
    cap_down(s, "CAP", "Cp7", "0.1u", 1980, 790); power_led(s, 2070, 790, ("Rp1", "1K"), ("P_LED1", ""))
    cap_bank(s, 1000, 600, [f"C{i}" for i in range(5, 12)], VAA)
    eeprom(s, 1440, 610, "R1", "R2", VAA)
    swd(s, "P1", 1850, 600, [VAA, "GND", "SWDIO", "SWCLK"])
    s.note(1000, 400, ["CHECK ON THE REAL BOARD", "1. All voltage inputs are confirmed by the hardware owner.", "2. DI numbers on PC6 and PC8.",
                       "3. The original has sheet symbols (screen, driver_circuit, Process CPU): left out here, nets connect by name.",
                       "4. Pin numbers of the optocouplers and of M1 are not printed; those in this file are only symbolic.",
                       "5. PC5, PC7 and PC9 have longer wires in the photo but no readable label."])
    return s


# ================================================================== Driving circuit
def moc(s, ref, x, y):
    """MOC3052: 1 anode, 2 cathode, 6 and 4 triac"""
    s.begin("MOC3052", x, y); s.rect(x - 30, y - 20, x + 30, y + 20)
    s.line((x - 30, y + 10), (x - 14, y + 10), (x - 14, y - 10), (x - 30, y - 10))
    s.poly((x - 20, y + 4), (x - 8, y + 4), (x - 14, y - 4)); s.line((x - 20, y - 4), (x - 8, y - 4), w=2)
    for d in (0, 5):
        s.line((x - 5, y - 3 + d), (x + 2, y + 1 + d)); s.line((x - 1, y + 1 + d), (x + 2, y + 1 + d), (x + 1, y - 2 + d))
    s.line((x + 7, y + 5), (x + 25, y + 5), w=2); s.line((x + 7, y - 5), (x + 25, y - 5), w=2)
    s.poly((x + 7, y + 5), (x + 15, y + 5), (x + 11, y - 5)); s.poly((x + 17, y - 5), (x + 25, y - 5), (x + 21, y + 5))
    s.line((x + 16, y + 5), (x + 16, y + 10), (x + 30, y + 10)); s.line((x + 16, y - 5), (x + 16, y - 10), (x + 30, y - 10))
    P = {"1": s.pin(x - 30, y + 10, 2, 10, "1", "A", show=2), "2": s.pin(x - 30, y - 10, 2, 10, "2", "K", show=2),
         "6": s.pin(x + 30, y + 10, 0, 10, "6", "MT1", show=2), "4": s.pin(x + 30, y - 10, 0, 10, "4", "MT2", show=2)}
    s.end(ref, "MOC3052", x - 30, y + 23, x - 30, y - 32)
    return P


def inverter(s, ref, x, y, a, b):
    s.begin("7404", x, y); s.line((x - 15, y - 12), (x - 15, y + 12), (x + 9, y), (x - 15, y - 12)); s.circle(x + 12, y, 3)
    s.pin(x - 15, y, 2, 15, a, "A", show=2); s.pin(x + 15, y, 0, 15, b, "Y", show=2)
    s.end(ref, "7404", x - 15, y + 16, x - 15, y - 26)


def driver_circuit():
    s = Sheet("Driving circuit", "A2", "6")
    s.proposed = {**{c: "10n" for c in ("C17", "C21", "C25")}, **{x: "510R/3W pulse-proof" for x in ("R61", "R76", "R91")},
                  **{x: "100R/5W pulse-proof" for x in ("R53", "R68", "R83")}, **{"U19" + k: ("74HCT04", -40, -14) if k in "ACE" else "74HCT04" for k in "ABCDEF"}}
    title(s, 60, 1520, "Driving circuit (gate drive)")
    n = lambda *a: [str(v) for v in a]
    for i, (p, u, inv, r, c, d, j) in enumerate((
            ("A", n(16, 17, 18), ("A", "1", "2", "B", "3", "4"), n(57, 55, 58, 59, 52, 54, 56, 61, 60, 51, 53), n(17, 15, 16), n(12, 11, 10), "J4"),
            ("B", n(22, 23, 24), ("C", "5", "6", "D", "9", "8"), n(72, 70, 73, 74, 67, 69, 71, 76, 75, 66, 68), n(21, 19, 20), n(16, 15, 14), "J5"),
            ("C", n(27, 28, 29), ("E", "11", "10", "F", "13", "12"), n(87, 85, 88, 89, 82, 84, 86, 91, 90, 81, 83), n(25, 23, 24), n(20, 19, 18), "J6"))):
        y = 1370 - 440 * i; z = y - 230; b = y - 270; R = ["R" + k for k in r]
        # logic
        s.wire((90, z), (180, z)); s.net(92, z, "Dri_signal_" + p); s.text(92, z - 14, "LOW = SCR on", GREEN)
        s.two("RES", R[0], "220", 200, z); s.wire((220, z), (260, z))
        s.wire((240, z), (240, z + 30)); s.two("RES", R[1], "5.1k", 240, z + 50, "v"); s.pw(240, z + 70, VBB)
        inverter(s, "U19" + inv[0], 290, z, inv[1], inv[2]); s.wire((320, z), (350, z)); s.two("RES", R[2], "10k", 370, z); s.wire((390, z), (420, z))
        s.wire((340, z), (340, z - 40), (350, z - 40)); s.two("DIODE", "D" + d[0], "", 370, z - 40); s.wire((390, z - 40), (400, z - 40), (400, z))
        s.wire((400, z), (400, z + 30)); s.two("CAP", "C" + c[0], "value ?", 400, z + 50, "v", RED); s.gnd(400, z + 70, 1)
        inverter(s, "U19" + inv[3], 450, z, inv[4], inv[5]); s.wire((480, z), (490, z)); s.two("RES", R[3], "100", 510, z); s.wire((530, z), (760, z))
        # three optotriacs: LEDs in series from +5V
        s.wire((620, y + 10), (760, y + 10)); s.pw(620, y + 10, "+5V", 2)
        s.wire((680, y + 10), (680, y - 90)); s.two("CAP", "C" + c[1], "222", 680, y - 110, "v"); s.wire((680, y - 130), (680, z))
        for k in range(3):
            moc(s, "U" + u[k], 800, y - 110 * k)
            q = y - 110 * k
            if k:
                s.wire((760, q + 100), (740, q + 100), (740, q + 10), (760, q + 10))
                s.wire((840, q + 10), (900, q + 10)); s.wire((900, q + 60), (900, q))
            else:
                s.wire((840, q + 10), (900, q + 10), (900, q))
            s.two("RES", R[4 + k], "1M", 900, q - 20, "v"); s.wire((900, q - 40), (900, q - 50))
            s.wire((840, q - 10), (860, q - 10), (860, q - 50), (900, q - 50))
        # gate and cathode of the SCR whose cathode is Kx+
        s.wire((900, b), (930, b)); s.two("RES", R[7], "150/2-3W", 950, b); s.wire((970, b), (1030, b)); s.two("RES", R[8], "1k", 1050, b); s.wire((1070, b), (1420, b))
        s.wire((1000, b), (1000, b + 40), (1030, b + 40)); s.two("DIODE", "D" + d[1], "1N4007", 1050, b + 40, "l"); s.wire((1070, b + 40), (1100, b + 40), (1100, b))
        s.wire((1000, b + 40), (1000, b + 80), (1440, b + 80), (1440, y - 160), (1480, y - 160)); s.net(1150, b + 80, f"G{p}+")
        s.wire((1420, b), (1420, y - 140), (1480, y - 140)); s.net(1150, b, f"K{p}+")
        # gate and cathode of the SCR whose cathode is Kx-
        s.wire((900, y + 10), (1030, y + 10)); s.two("DIODE", "D" + d[2], "1N4007", 1050, y + 10, "l"); s.wire((1070, y + 10), (1440, y + 10), (1440, y - 100), (1480, y - 100))
        s.wire((1000, y + 10), (1000, y - 30), (1030, y - 30)); s.two("RES", R[9], "1k/1W", 1050, y - 30); s.wire((1070, y - 30), (1100, y - 30), (1100, y + 10))
        s.wire((1000, y - 30), (1000, y - 70), (1420, y - 70), (1420, y - 120), (1480, y - 120)); s.net(1150, y - 70, f"G{p}-"); s.net(1150, y + 10, f"K{p}-")
        # snubber
        s.wire((1250, y + 10), (1250, y - 90)); s.two("RES", R[10], "100/2W", 1250, y - 110, "v"); s.wire((1250, y - 130), (1250, y - 140))
        s.two("CAP", "C" + c[2], "104/1.6KV", 1250, y - 160, "v"); s.wire((1250, y - 180), (1250, b))
        s.header(j, "Header 4", 1500, y - 90, 4, "L")
    s.note(1600, 1400, ["HOW IT WORKS",
                        "1. CPU pin LOW: U19 pin 4 (8, 12) goes low, the three LEDs light, the optotriacs", "    connect the two gates. The SCR with forward voltage turns on.",
                        "2. CPU pin high, or open during reset: LEDs dark, SCRs off (pull-up 5.1k).",
                        "3. Firmware setting: BOARD_GATE_ACTIVE_HIGH 0, BOARD_GATE_CARRIER_HZ 0."], GREEN)
    s.note(1600, 1300, ["CHECK ON THE REAL BOARD",
                        "1. Value of C17, C21, C25: not printed. Together with 10k it delays the switching off.",
                        "    100 nF gives about 1 ms = 18 degrees. Measure it: guide, stage 5.",
                        "2. Type of U19: it must be CMOS (74HCT04 or 74HC04). A TTL type (74LS04, 7404) may not be", "    pulled low through 10k: the gates would stay ON. It must also sink about 10 mA.",
                        "3. Peak current of the MOC3052 through 150 Ohm: compare with the data sheet.",
                        "4. The supply pins of U19 (7 and 14) are not drawn on the sheet.",
                        "5. KA, GA, KB, GB, KC, GC and the header pins are at MAINS voltage."])
    return s


# ================================================================== Input / output
def io():
    s = Sheet("Input-output circuit", "A2", "3")
    s.proposed = {"R47": ("680R", -100, 12), "U15": ("turn LED round", -70, 0), "R131": "150R", **{x: ("2.2k", 0, -9) for x in ("R20", "R24", "R28", "R32", "R40")}}
    title(s, 60, 1520, "Input-output circuit")
    # heatsink switches
    P = s.opto("U15", "PC817", 240, 1330, ledup=True, col=RED)
    s.wire(P["K"], (140, 1340), (140, 1350)); s.two("RES", "R47", "4.7K", 140, 1370, "v", RED); s.pw(140, 1390, "+5V", col=RED)
    s.wire(P["A"], (80, 1320)); s.net(85, 1320, "PI_Heat")
    s.wire(P["C"], (320, 1340), (320, 1370)); s.two("RES", "R48", "3K", 320, 1390, "v"); s.pw(320, 1410, VAA, col=RED)
    s.wire((320, 1355), (420, 1355)); s.net(330, 1355, "Temp_Relay_IN")
    s.wire(P["E"], (320, 1320), (320, 1290)); s.gnd(320, 1290)
    s.text(425, 1350, "PD8: low = too hot", GREEN)
    s.note(60, 1245, ["IMPORTANT: the photo shows the LED of this optocoupler with its anode at PI_Heat.",
                      "The switches connect PI_Heat to GND. If the board is really built like this, a closed",
                      "switch cannot light the LED and overheating is NEVER detected.",
                      "TEST: close one switch. PD8 must go low and the display must show \"heatsink too hot\"."])
    for i, y in enumerate((1150, 1080, 1010)):
        P = s.header(f"J{i + 1}", "Temper_switch", 560, y, 2, "L", col=RED if i == 0 else None)
        s.wire(P["1"], (460, P["1"][1])); s.gnd(460, P["1"][1], 2); s.wire(P["2"], (470, P["2"][1])); s.net(475, P["2"][1], "PI_Heat")
    s.wire((80, 1155), (280, 1155)); s.wire((80, 1155), (80, 1165)); s.pw(80, 1165, VAA)
    for i in range(5):
        x = 80 + 50 * i
        s.wire((x, 1155), (x, 1140)); s.two("LED", f"LED{i + 1}", "", x, 1120, "v"); s.two("RES", f"R{i + 35}", "3K", x, 1080, "v")
        s.wire((x, 1060), (x, 1010)); s.net(x, 1015, f"DI_{i + 1}", o=1)
    inp = [("U7", "R20", "R21", 0), ("U8", "R24", "R25", 0), ("U10", "R28", "R29", 1), ("U11", "R32", "R33", 1), ("U13", "R40", "R41", 0)]
    for i, (u, r1, r2, bad) in enumerate(inp):
        y, c = 930 - 100 * i, RED if bad else None
        P = s.opto(u, "PC817", 260, y, col=c)
        s.two("RES", r1, "10K", 160, y + 10, col=c); s.wire((180, y + 10), P["A"]); s.wire((140, y + 10), (70, y + 10)); s.net(72, y + 10, f"P_IN{i + 1}")
        s.wire(P["K"], (190, y - 10)); s.arrow(190, y - 10, 2)
        s.wire(P["C"], (420, y + 10)); s.net(340, y + 10, f"DI_{i + 1}"); s.two("RES", r2, "4.7K", 440, y + 10, col=c)
        s.wire((460, y + 10), (480, y + 10)); s.pw(480, y + 10, VAA, 0)
        s.wire(P["E"], (320, y - 10), (320, y - 30)); s.arrow(320, y - 30)
    s.text(590, 935, "DI_1 = external interlock (PD15), low = closed", GREEN)
    # relays
    ch = [("DO1", "U6", "LD1", "R18", "R17", "R16", "R19", "D5", "Q1", "RLY1", ("K12", "K14", "K11"), 1, "main contactor enable"),
          ("DO2", "U9", "LD2", "R26", "R23", "R22", "R27", "D6", "Q2", "RLY2", ("K22", "K24", None), 0, "start complete"),
          ("DO3", "U12", "LD3", "R34", "R31", "R30", "R42", "D7", "Q3", "RLY3", ("K32", "K34", None), 0, "fault"),
          ("DO_FAN", "U14", "LD4", "R45", "R44", "R43", "R46", "D8", "Q4", "RLY4", (None, "P_FAN", None), 0, "fan")]
    x = 840
    for i, (do, u, ld, rl, ro, rc, rb, d, q, k, con, bad, use) in enumerate(ch):
        y, c = 1310 - 270 * i, RED if bad else None
        s.wire((x - 20, y), (x + 150, y)); s.net(x - 18, y, do); s.text(x - 25, y - 5, use + ", low = on", GREEN, just=2)
        s.wire((x + 40, y + 130), (x + 40, y + 110)); s.pw(x + 40, y + 130, VAA)
        s.two("LED", ld, "", x + 40, y + 90, "v", c); s.wire((x + 40, y + 70), (x + 40, y + 60))
        s.two("RES", rl, "510", x + 40, y + 40, "v", c); s.wire((x + 40, y + 20), (x + 40, y))
        s.wire((x + 110, y + 130), (x + 110, y + 110)); s.pw(x + 110, y + 130, VAA)
        s.two("RES", ro, "510", x + 110, y + 90, "v", c); s.wire((x + 110, y + 70), (x + 110, y + 20), (x + 150, y + 20))
        P = s.opto(u, "", x + 190, y + 10, col=c)
        s.wire(P["C"], (x + 270, y + 20), (x + 270, y + 60)); s.two("RES", rc, "10k", x + 270, y + 80, "v", c)
        s.wire((x + 270, y + 100), (x + 270, y + 140)); s.pw(x + 270, y + 140, "+12V")
        s.wire((x + 270, y + 130), (x + 370, y + 130), (x + 370, y + 80))
        s.two("DIODE", d, "", x + 320, y + 60, "u"); s.wire((x + 320, y + 80), (x + 370, y + 80)); s.wire((x + 320, y + 40), (x + 370, y + 40))
        s.wire(P["E"], (x + 270, y), (x + 270, y - 30)); s.wire((x + 270, y - 20), (x + 340, y - 20))
        s.two("RES", rb, "10k", x + 270, y - 50, "v", RED if rb == "R42" else c); s.arrow(x + 270, y - 70)
        s.bjt(q, "S8050", x + 360, y - 20); s.wire((x + 370, y + 40), (x + 370, y)); s.arrow(x + 370, y - 40)
        # relay
        cx, cy = x + 370, y + 60
        s.begin("RELAY", cx, cy)
        s.rect(cx - 8, cy - 8, cx + 8, cy + 8)
        s.line((cx, cy + 8), (cx, cy + 10)); s.line((cx, cy - 8), (cx, cy - 10))
        s.pin(cx, cy + 10, 1, 10, "5", show=0); s.pin(cx, cy - 10, 3, 10, "1", show=0)
        s.pin(cx + 40, cy + 20, 1, 10, "3", show=2); s.pin(cx + 70, cy + 20, 1, 10, "4", show=2); s.pin(cx + 60, cy - 20, 3, 10, "2", show=2)
        s.line((cx + 60, cy - 20), (cx + 60, cy - 10), (cx + 42, cy + 17)); s.circle(cx + 40, cy + 18, 2); s.circle(cx + 70, cy + 18, 2)
        s.end(k, "RLY12", cx + 80, cy + 4, cx + 80, cy - 8, c)
        com, no, nc = con
        s.wire((cx + 70, cy + 30), (cx + 70, cy + 40), (cx + 180, cy + 40)); s.net(cx + 140, cy + 40, no)
        s.wire((cx + 60, cy - 30), (cx + 60, cy - 40), (cx + 180, cy - 40))
        if com:
            s.net(cx + 140, cy - 40, com)
        else:
            s.wire((cx + 120, cy - 40), (cx + 120, cy - 30)); s.pw(cx + 120, cy - 30, "+12V")
        if nc:
            s.wire((cx + 40, cy + 30), (cx + 40, cy + 60), (cx + 180, cy + 60)); s.net(cx + 140, cy + 60, nc)
    s.note(840, 330, ["Relay contacts: 2 = common, 4 = closes when the relay is on, 3 = open when the relay is on.",
                      "Wire the main contactor to K12 and K14 (closed only while DO1 is on), not to K11.",
                      "Relay coil pin numbers (1, 5) are not readable. Names in the DO1 channel are partly guessed."])
    # connectors
    P = s.header("P2", "Header 8", 1680, 1420, 8, "L", col=RED)
    for k in "12345678":
        s.wire(P[k], (1580, P[k][1]))
    s.note(1740, 1400, ["Relay terminals: the eight labels are", "NOT readable. Expected: K11, K12, K14,", "K22, K24, K32, K34 and one more.", "Measure which terminal is which."])
    P = s.header("P3", "Header 8", 1680, 1180, 8, "L")
    for k, t in zip("123457", ("P_IN1", "P_IN2", "P_IN3", "P_IN4", "P_IN5", "AI+")):
        s.wire(P[k], (1590, P[k][1])); s.net(1595, P[k][1], t)
    s.wire(P["6"], (1590, P["6"][1])); s.pw(1590, P["6"][1], "+12V", 2); s.wire(P["8"], (1590, P["8"][1])); s.gnd(1590, P["8"][1], 2)
    P = s.header("CON_Fan1", "Header 2", 1680, 930, 2, "L")
    s.wire(P["1"], (1590, P["1"][1])); s.net(1595, P["1"][1], "P_FAN"); s.wire(P["2"], (1640, P["2"][1]), (1640, 890)); s.arrow(1640, 890)
    # analog input buffer (drawn left to right)
    s.begin("OPAMP", 1800, 700)
    s.line((1780, 725), (1780, 675), (1820, 700), (1780, 725))
    for t, yy in (("+", 712), ("-", 692)):
        s.text(1783, yy - 5, t, NAVY)
    s.pin(1780, 710, 2, 20, "3", show=2); s.pin(1780, 690, 2, 20, "2", show=2); s.pin(1820, 700, 0, 20, "1", show=2)
    s.line((1800, 710), (1800, 713)); s.pin(1800, 713, 1, 17, "8", show=2); s.pin(1800, 687, 3, 17, "4", show=2)
    s.end("U50A", "LM358", 1815, 722, 1815, 666)
    s.pw(1800, 730, "+5V", col=RED); s.gnd(1800, 670)
    s.wire((1840, 700), (1950, 700)); s.net(1890, 700, "AI_Input"); s.wire((1860, 700), (1860, 620), (1740, 620), (1740, 690), (1760, 690))
    s.two("RES", "R130", "1K", 1660, 710, "h"); s.wire((1680, 710), (1760, 710)); s.wire((1640, 710), (1560, 710)); s.net(1562, 710, "AI+")
    s.two("CAPP", "C70", "100uF", 1710, 670, "v"); s.wire((1710, 710), (1710, 690)); s.wire((1710, 650), (1710, 640), (1610, 640))
    s.two("RES", "R131", "250", 1610, 670, "v"); s.wire((1610, 710), (1610, 690)); s.wire((1610, 650), (1610, 630)); s.gnd(1610, 630)
    s.note(1560, 580, ["No software function yet. The supply of U50A is blurred.", "Original is drawn right to left; pin numbers of the op amp are symbolic."])
    return s


# ================================================================== Detecting
def detecting():
    s = Sheet("Detecting circuit", "A3", "4")
    s.proposed = {**{x: "10k" for x in ("R62", "R77", "R92")}, **{x: "2 x 110k/1W in series" for x in ("R63", "R78", "R93")}}
    title(s, 50, 1070, "Detecting circuit")
    for i, (p, a, b, r, rk) in enumerate((("A", "U20", "U21", "R62", "R63"), ("B", "U25", "U26", "R77", "R78"), ("C", "U30", "U31", "R92", "R93"))):
        y = 900 - 270 * i
        P = s.opto(a, "P181", 340, y, led="R", ledup=True, eup=True); Q = s.opto(b, "P181", 340, y - 90, led="R", ledup=True, eup=True)
        s.wire(P["E"], (210, y + 10)); s.gnd(210, y + 10, 2); s.wire((250, y + 10), (250, y - 80), Q["E"])
        s.wire(P["C"], (180, y - 10)); s.two("RES", r, "3k", 160, y - 10); s.wire((140, y - 10), (130, y - 10)); s.pw(130, y - 10, VBB, 2, col=RED)
        s.wire((200, y - 10), (200, y - 100)); s.wire(Q["C"], (90, y - 100)); s.net(92, y - 100, f"Sig_{p}")
        s.wire(P["K"], (660, y + 10)); s.net(620, y + 10, f"K{p}-")
        s.wire(P["A"], (540, y - 10)); s.two("RES", rk, "220k/2W", 560, y - 10); s.wire((580, y - 10), (660, y - 10)); s.net(620, y - 10, f"K{p}+")
        s.wire(Q["K"], (420, y - 80), (420, y - 10)); s.wire(Q["A"], (460, y - 100), (460, y + 10))
    for i, (p, r1, r2, c, u, d) in enumerate((("A", "R49", "R50", "C14", "UA1", "D9"), ("B", "R64", "R65", "C18", "UA2", "D13"), ("C", "R79", "R80", "C22", "UA3", "D17"))):
        y = 930 - 270 * i
        s.bjt(f"QA{i + 1}", "PNP", 900, y, pnp=True); s.wire((890, y + 20), (890, y + 40)); s.pw(890, y + 40, VBB, col=RED if i == 0 else 0x80)
        s.wire((890, y - 20), (890, y - 60)); s.wire((890, y - 40), (780, y - 40)); s.net(785, y - 40, f"Sync_{p}")
        s.wire((870, y - 60), (930, y - 60)); s.two("RES", r2, "1k", 870, y - 80, "v"); s.two("CAP", c, "103", 930, y - 80, "v")
        s.wire((870, y - 100), (930, y - 100)); s.wire((890, y - 100), (890, y - 110)); s.gnd(890, y - 110)
        P = s.opto(u, "P521", 1180, y - 40, led="R", ledup=True, eup=True)
        s.wire((920, y), (1020, y), (1020, y - 50), (1050, y - 50)); s.two("RES", r1, "5.1k", 1070, y - 50); s.wire((1090, y - 50), P["C"])
        s.wire(P["E"], (1120, y - 30), (1120, y - 10)); s.gnd(1120, y - 10, 1)
        s.wire(P["K"], (1450, y - 30)); s.net(1420, y - 30, "N"); s.wire((1270, y - 30), (1270, y - 40))
        s.two("ZENER", d, "D Zener", 1270, y - 60, "v"); s.wire(P["A"], (1240, y - 50), (1240, y - 80), (1330, y - 80))
        s.two("RES", f"RA{i + 1}", "120k/2W", 1350, y - 80); s.wire((1370, y - 80), (1450, y - 80)); s.net(1420, y - 80, f"K{p}-")
    s.note(690, 1010, ["Sync_x: high while the phase is positive against N"], GREEN); s.note(60, 960, ["Sig_x: low while voltage is across the SCR pair"], GREEN)
    s.note(60, 170, ["CHECK ON THE REAL BOARD", "1. The supply of R62, R77, R92 and of QA1 is cut off in the photo; " + VBB + " assumed.",
                     "2. Sig_x: only about 1.4 mA through 220k. Measure that Sig_x really goes low with mains present.",
                     "3. N must be connected, otherwise there is no sync and no start.", "4. Optocoupler pin numbers are not printed; here 1 = anode, 2 = cathode, 3 = emitter, 4 = collector."])
    return s


# ================================================================== Analog input
def analog():
    s = Sheet("Analog input", "A2", "5")
    s.proposed = {**{x: ("470R 1%", 0, -46) for x in ("R100", "R102", "R106")}, **{f"Cp{i}": "10n" for i in range(8, 16)}}
    title(s, 60, 1520, "Analog input")

    def tail(x, y, dr, r, c, net, bad=None):
        """bridge: pins 1, 2 end at x-20"""
        s.box("MB10F", dr, "MB10F", x, y + 10, 50, 40, [("1", "~", 10), ("2", "~", 30)], [("4", "+", 10), ("3", "-", 30)], col=bad)
        s.wire((x + 70, y - 20), (x + 90, y - 20), (x + 90, y - 30)); s.gnd(x + 90, y - 30)
        s.wire((x + 70, y), (x + 260, y)); s.net(x + 215, y, net)
        for dx, k, ref, val in ((140, "RES", r, "1K"), (200, "CAPP", c, "10u")):
            s.wire((x + dx, y), (x + dx, y - 10)); s.two(k, ref, val, x + dx, y - 30, "v", bad); s.gnd(x + dx, y - 50)
    for i, (p, rs, pt, dr, r, c) in enumerate((("C", ("R205", "R204", "R94"), "PT1", "DR1", "R95", "Cp8"), ("B", ("R203", "R202", "R96"), "PT2", "DR2", "R97", "Cp9"),
                                               ("A", ("R201", "R200", "R98"), "PT3", "DR3", "R99", "Cp10"))):
        y = 1420 - 130 * i
        s.wire((330, y), (370, y)); s.net(332, y, "U" + p)
        for k, ref in enumerate(rs):
            s.two("RES", ref, "150K", 390 + 70 * k, y); s.wire((410 + 70 * k, y), (440 + 70 * k, y) if k < 2 else (570, y))
        P = s.box("PT", pt, "0.002/0.002", 590, y + 20, 70, 80, [("1", "1", 20), ("2", "2", 60)], [("3", "3", 20), ("4", "4", 60)])
        s.wire(P["2"], (520, y - 40)); s.net(525, y - 40, "N2")
        s.wire(P["3"], (700, y), (700, y - 20), (740, y - 20)); s.wire(P["4"], (720, y - 40), (720, y), (740, y))
        tail(760, y, dr, r, c, "AI_U" + p)
    for i, (p, ct, dr, r, c) in enumerate((("A", "CT1", "DR4", "R100", "Cp11"), ("B", "CT2", "DR5", "R102", "Cp12"), ("C", "CT3", "DR8", "R106", "Cp15"))):
        y = 980 - 130 * i
        P = s.header(ct, "current transformer", 330, y + 10, 2, step=40)
        s.wire(P["1"], (510, y)); s.wire(P["2"], (400, y - 40), (400, y - 20), (510, y - 20)); tail(530, y, dr, r, c, "AI_I" + p)
    for i, (a, b, rs, pt, dr, r, c, n) in enumerate((("KA+", "KB+", ("R209", "R208", "R101"), "PT4", "DR6", "R103", "Cp13", "AI_AB"),
                                                     ("KB+", "KC+", ("R207", "R206", "R104"), "PT5", "DR7", "R105", "Cp14", "AI_BC"))):
        y = 980 - 130 * i
        s.wire((1050, y), (1090, y)); s.net(1052, y, a)
        for k, ref in enumerate(rs):
            s.two("RES", ref, "50K" if k == 2 else "150K", 1110 + 70 * k, y); s.wire((1130 + 70 * k, y), (1160 + 70 * k, y) if k < 2 else (1290, y))
        P = s.box("PT", pt, "0.002/0.002", 1310, y + 20, 70, 80, [("1", "1", 20), ("2", "2", 60)], [("3", "3", 20), ("4", "4", 60)])
        s.wire(P["2"], (1050, y - 40)); s.net(1052, y - 40, b)
        s.wire(P["3"], (1460, y)); s.wire(P["4"], (1430, y - 40), (1430, y - 20), (1460, y - 20)); tail(1480, y, dr, r, c, n)
    def conn(ref, val, x, y, nets, rev, col=None):
        P = s.header(ref, val, x, y, len(nets), rev=rev, col=col)
        for k, t in nets.items():
            s.wire(P[k], (P[k][0] + 70, P[k][1]))
            if t:
                s.net(P[k][0] + 40, P[k][1], t)
    conn("COM_Voltage1", "Header 4", 100, 1430, {"4": "UC", "3": "UB", "2": "UA", "1": "N"}, True)
    I = {"6": "IA+", "5": "IA-", "4": "IB+", "3": "IB-", "2": "IC+", "1": "IC-"}
    conn("COM_I1", "Terminal 6", 100, 1190, I, True); conn("COM_I_Small1", "Header 6", 100, 940, I, True)
    conn("P_AC", "Terminal 2", 1250, 1430, {"1": "UA", "2": "N"}, False); conn("P_AC2", "Terminal 2", 1250, 1330, {"1": "", "2": "N"}, False)
    # hand-drawn power stage: graphics only, not part of the netlist
    s.text(1560, 1460, "Power stage (hand-drawn in the photo, no electrical objects here)", BLACK, 2)
    for i, p in enumerate("UVW"):
        y = 1400 - 80 * i
        s.text(1560, y - 5, p, BLACK, 4); s.line((1580, y), (1640, y), col=BLACK)
        s.line((1640, y + 20), (1640, y - 20), col=BLACK); s.line((1760, y + 20), (1760, y - 20), col=BLACK)
        for yy, d in ((y + 20, 1), (y - 20, -1)):
            s.line((1640, yy), (1700 - 8, yy), col=BLACK); s.line((1708, yy), (1760, yy), col=BLACK)
            s.poly((1700 - 8 * d, yy + 8), (1700 - 8 * d, yy - 8), (1700 + 8 * d, yy), col=BLACK)
            s.line((1700 + 8 * d, yy + 8), (1700 + 8 * d, yy - 8), w=2, col=BLACK); s.line((1700 + 8 * d, yy), (1700 + 14 * d, yy - 10), col=BLACK)
        s.line((1760, y), (1850, y), (1885, 1320 + (1 - i) * 14), col=BLACK)
    s.circle(1910, 1320, 30, BLACK); s.text(1910, 1312, "M", BLACK, 3, 1)
    s.text(1960, 1330, "M: 40 kW asynchronous motor", BLACK, 4); s.text(1960, 1310, "SCR: MTC300A", BLACK, 4)
    s.note(60, 560, ["CHECK ON THE REAL BOARD",
                     "1. PT1, PT2, PT3 pin 2 is labelled N2, but the terminals are labelled N. In this file N2 is NOT connected to N.",
                     "    Without that link N2 is an artificial neutral: correct only while the three mains voltages are equal.",
                     "2. Cp8 to Cp15 (10u) smooth the waveform. Better: 10 nF AND R100, R102, R106 = 470 Ohm,",
                     "    then filter constant 0 and CT ratio 255.3. Never the capacitors alone: see docs/IMPROVEMENTS.md.",
                     "3. CT1, CT2, CT3: the print does not show how they connect to IA+/IA-, IB+/IB-, IC+/IC-.",
                     "4. P_AC2 pin 1 has no label in the photo.",
                     "5. The CPU pins of the voltage inputs are confirmed, see the Main CPU sheet."])
    return s


# ================================================================== Display
def display():
    s = Sheet("Display board", "A2", "1")
    title(s, 60, 1520, "Display board")
    nets = {"PA5": "BT3", "PA7": "BT6", "PA9": "TX", "PA10": "RX", "PA13": "SWDIO", "PA14": "SWCLK", "PB5": "LCD_EN", "PB6": "LCD_RW", "PB7": "LCD_RS",
            "PC10": "LCD_CS2", "PC11": "LCD_CS1", "PE2": "I2C_SCL", "PE3": "I2C_SDA", "PE9": "BT5", "PE11": "BT2", "PE13": "BT4", "PE15": "BT1"}
    nets.update({f"PD{i}": f"LCD_D{7 - i}" for i in range(8)})
    fw = {"PA5": "key DOWN", "PA7": "key SET = back", "PA9": "bus transmit (USART1_TX)", "PA10": "bus receive (USART1_RX)", "PB5": "LCD enable",
          "PB6": "LCD read/write, always low", "PB7": "LCD command/data", "PC10": "right half", "PC11": "left half", "PE2": "not used", "PE3": "not used",
          "PE9": "key STOP", "PE11": "key UP", "PE13": "key START", "PE15": "key YES = OK", "PD0": "LCD data, reversed order"}
    at = mcu(s, "U1", 700, 1400, nets, fw, ("PC6",), RED)
    pin_led(s, at["PC6"], 1, ("R3", "1K", None), ("D1", "LED", None)); s.text(at["PC6"][0] + 262, at["PC6"][1] - 5, "status LED", GREEN)
    clock_reset(s, at, "", VAA, dict(c1=("C11", "22p", None), c2=("C13", "22p", None), xtal=("Y2", "8M", None), rosc=("R13", "1M", RED),
                                     rrst=("R14", "4.7K", RED), crst=("C14", "0.1u", RED)))
    rail_vdd(s, at, VAA); rail_vss(s, at)
    P = s.header("LCD1", "Header 20", 1330, 1400, 20, w=40)
    e = P["1"][0]
    Y = lambda k: P[str(k)][1]
    s.wire(P["1"], (e + 20, Y(1)), (e + 20, Y(1) + 15)); s.arrow(e + 20, Y(1) + 15, 1)
    s.wire(P["2"], (e + 50, Y(2))); s.pw(e + 50, Y(2), "+5V", 0)
    s.wire(P["3"], (e + 200, Y(3))); s.net(e + 80, Y(3), "V0"); s.pot("R1", "", e + 220, Y(3)); s.pw(e + 220, Y(3) + 20, "+5V"); s.pw(e + 220, Y(3) - 20, "-10V", 3)
    for k, t in zip(range(4, 17), ["LCD_RS", "LCD_RW", "LCD_EN"] + [f"LCD_D{i}" for i in range(8)] + ["LCD_CS1", "LCD_CS2"]):
        s.wire(P[str(k)], (e + 90, Y(k))); s.net(e + 20, Y(k), t)
    s.wire(P["17"], (e + 160, Y(17))); s.wire((e + 160, Y(17) + 20), (e + 160, Y(17) - 20))
    s.two("RES", "R2", "47K", e + 160, Y(17) + 40, "v", RED); s.pw(e + 160, Y(17) + 60, "+5V", col=RED); s.two("CAP", "C1", "0.1u", e + 160, Y(17) - 40, "v"); s.gnd(e + 160, Y(17) - 60)
    s.wire(P["18"], (e + 50, Y(18))); s.pw(e + 50, Y(18), "-10V", 0)
    s.wire(P["19"], (e + 90, Y(19))); s.pw(e + 90, Y(19), "+5V", 0); s.pot("R4", "", e + 70, Y(19) - 50); s.wire((e + 70, Y(19)), (e + 70, Y(19) - 30))
    s.wire(P["20"], (e + 20, Y(20)), (e + 20, Y(19) - 50), (e + 50, Y(19) - 50)); s.arrow(e + 70, Y(19) - 70)
    s.text(e + 10, Y(17) + 3, "reset", GREEN)
    # keys
    for i, (r, c, b, n, use) in enumerate((("R7", "C8", "B1", "YES", "OK"), ("R8", "C7", "B2", "UP", "up"), ("R9", "C6", "B3", "DOWN", "down"), ("R10", "C9", "B4", "START", "start the motor"),
                                           ("R11", "C10", "B5", "STOP", "stop the motor"), ("R12", "C12", "B6", "SET", "back"))):
        y, bad = 1400 - 70 * i, RED if i in (0, 1, 2, 3) else None
        s.pw(1760, y, VAA, 2); s.wire((1760, y), (1770, y)); s.two("RES", r, "4.7K", 1790, y); s.wire((1810, y), (1870, y)); s.two("CAP", c, "0.1u", 1890, y, col=bad, lay="above")
        s.wire((1910, y), (1930, y), (1930, y - 30)); s.wire((1840, y), (1840, y - 30)); s.wire((1770, y - 30), (1870, y - 30)); s.net(1772, y - 30, f"BT{i + 1}")
        s.two("SW-PB", b, "", 1890, y - 30, lay="below"); s.wire((1910, y - 30), (1940, y - 30)); s.arrow(1940, y - 30, 0)
        s.text(1970, y - 20, n, BLACK, 2); s.text(2030, y - 20, "= " + use, GREEN)
    swd(s, "P1", 1760, 930, [VAA, "GND", "SWDIO", "SWCLK"])
    P = s.header("P2", "Header 4", 1950, 930, 4)
    s.wire(P["1"], (2050, P["1"][1])); s.pw(2050, P["1"][1], "+5V", 0); s.wire(P["4"], (2050, P["4"][1])); s.gnd(2050, P["4"][1], 0)
    for k, t in (("2", "TX"), ("3", "RX")):
        s.wire(P[k], (2050, P[k][1])); s.net(2010, P[k][1], t)
    s.note(1760, 810, ["Cable to CON_LCD1 of the main board: cross pins 2 and 3 (TX is on pin 2 at both ends)."])
    eeprom(s, 1390, 700, "R5", "R6", VAA, RED)
    y = ams1117(s, "VR1", 1870, 700, RED)
    s.wire((1850, y), (1760, y)); s.wire((1760, y), (1760, y + 20)); s.pw(1760, y + 20, "+5V")
    cap_down(s, "CAPP", "Cp1", "10u", 1760, y, RED); cap_down(s, "CAP", "Cp2", "0.1u", 1810, y, RED)
    s.wire((2000, y), (2120, y)); s.wire((2090, y), (2090, y + 20)); s.pw(2090, y + 20, VAA)
    for x, k, r, v in ((2010, "CAPP", "Cp3", "10u"), (2070, "CAP", "Cp4", "0.1u"), (2120, "CAP", "Cp5", "0.1u")):
        cap_down(s, k, r, v, x, y, RED)
    cap_bank(s, 1390, 470, ["C2", "C3", "C4", "C5"], VAA)
    s.note(700, 330, ["CHECK ON THE REAL BOARD", "1. START (PE13) and STOP (PE9): make sure they are not exchanged.", "2. LCD data order: PD0 = D7 ... PD7 = D0.",
                      "3. The top of the sheet is cut off (PA0, PA1, PC0 to PC2).", "4. Names of the capacitors at VR1 and at the keys are partly blurred."])
    return s


# ================================================================== proposed circuits (NOT on the board)
class New:
    """short forms for the proposed sheets; new parts have purple names, existing parts blue ones"""
    def __init__(self, s): self.s = s

    def two(self, kind, ref, val, x, y, o="h", old=False, **k): self.s.two(kind, ref, val, x, y, o, None if old else PURPLE, **k)

    def left(self, x, y, t, to):  # net name at the left end of a wire
        self.s.wire((x, y), (to, y)); self.s.net(x + 2, y, t)

    def right(self, x, y, t, to):
        self.s.wire((x, y), (to, y)); self.s.net(x + 8, y, t)

    def down(self, kind, ref, val, x, y, end="gnd", old=False, **k):
        """part hanging on a wire at (x, y), other end to ground or a supply"""
        self.s.wire((x, y), (x, y - 10)); self.two(kind, ref, val, x, y - 30, "v", old, **k)
        self.s.arrow(x, y - 50) if end == "gnd" else self.s.pw(x, y - 50, end, 3)

    def bat54s(self, ref, x, y, up):
        """clamp at (x, y): 1 to ground, 2 to the supply, 3 = signal"""
        self.s.wire((x, y), (x, y - 10)); self.two("DIODE", ref + "A", "BAT54S 1-3", x, y - 30, "u", nums=("1", "3")); self.s.arrow(x, y - 50)
        self.s.wire((x, y), (x, y + 10)); self.two("DIODE", ref + "B", "BAT54S 3-2", x, y + 30, "u", nums=("3", "2")); self.s.pw(x, y + 50, up)

    def head(self, x, y, t, sub=()):
        self.s.text(x, y, t, PURPLE, 2)
        for i, l in enumerate(sub): self.s.text(x, y - 15 - 14 * i, l, BLACK, 4)


def new_sheet(name, num):
    s = Sheet(name, "A2", num)
    s.text(60, 1520, "PROPOSED - NOT ON THE PRESENT BOARD", PURPLE, 3)
    s.text(60, 1500, "Calculated, not built and not tested on hardware. Purple names: new parts. Blue names: existing parts with a new value or connection. Details: docs/IMPROVEMENTS.md.", PURPLE, 2)
    return s, New(s)


def proposed_gate():
    s, n = new_sheet("PROPOSED - gate enable, trip, gate drive", "P1")
    # ---- 1 gate enable
    n.head(60, 1460, "1. INDEPENDENT GATE ENABLE   (code: PROPOSED 1)", ["The optotriacs get supply only while the Driver CPU sends a square wave AND the emergency stop is closed."])
    y = 1290
    n.left(70, y, "GATE_PUMP", 170); s.text(70, y - 34, "Driver CPU U32 pin 52, PB13", GREEN)
    n.two("CAP", "C901", "220n", 190, y); s.wire((210, y), (290, y)); s.wire((260, y), (260, y - 10))
    n.two("DIODE", "D901A", "BAT54S 1-3", 260, y - 30, "u", nums=("1", "3")); s.arrow(260, y - 50)
    n.two("DIODE", "D901B", "BAT54S 3-2", 310, y, nums=("3", "2")); s.wire((330, y), (510, y))
    n.down("CAP", "C902", "470n", 380, y); n.down("RES", "R901", "100k", 450, y); n.two("RES", "R902", "47k", 530, y)
    s.wire((550, y), (580, y)); s.bjt("Q901", "S8050", 600, y, col=PURPLE); s.arrow(610, y - 20)
    s.wire((610, y + 20), (610, y + 60), (630, y + 60)); n.two("RES", "R903", "10k", 650, y + 60); s.wire((670, y + 60), (740, y + 60))
    s.pmos("Q902", "AO3401A", 760, y + 60, PURPLE); s.wire((700, y + 60), (700, y + 70)); n.two("RES", "R904", "10k", 700, y + 90, "v")
    s.wire((700, y + 110), (700, y + 120)); s.wire((770, y + 80), (770, y + 120)); s.wire((700, y + 120), (840, y + 120))
    n.two("NO", "K901A", "E-stop relay, contact 1", 860, y + 120); s.wire((880, y + 120), (960, y + 120)); s.pw(960, y + 120, "+5V", 0)
    s.text(985, y + 92, "+12V together with circuit 3", BLACK, 4)
    s.wire((770, y + 40), (770, y + 10), (960, y + 10)); s.net(890, y + 10, "GATE_V"); n.down("RES", "R905", "4.7k", 830, y + 10)
    s.text(890, y - 8, "to U16.1, U22.1, U27.1 and C15, C19, C23", BLACK, 4); s.text(890, y - 22, "REMOVE their direct connection to +5V", PURPLE, 4)
    # ---- 2 hardware trip
    n.head(60, 1150, "2. HARDWARE OVERCURRENT TRIP   (code: PROPOSED 2)", ["Switches the gates off without program and without the display bus, at about 640 A peak.", "Needs R100, R102, R106 = 470 Ohm and Cp11, Cp12, Cp15 = 10n (code: PROPOSED 5)."])
    for i, (p, a, b, c, pin) in enumerate((("A", "5", "4", "2", "15, PC0"), ("B", "7", "6", "1", "16, PC1"), ("C", "9", "8", "14", "17, PC2"))):
        y = 1050 - 110 * i
        n.left(70, y, "AI_I" + p, 180); n.two("RES", f"R{911 + i}", "1k", 200, y); s.wire((220, y), (350, y)); n.down("CAP", f"C{911 + i}", "1n", 270, y)
        s.wire((320, y + 20), (350, y + 20)); s.net(320, y + 20, "I_LIM"); s.comparator("U901" + p, "LM339", 390, y + 10, a, b, c, PURPLE); s.wire((430, y + 10), (480, y + 10))
    s.wire((480, 1060), (480, 750)); s.wire((480, 750), (620, 750)); s.net(560, 750, "TRIP_N"); s.text(625, 745, "Driver CPU U32 pin 46, PE15", GREEN)
    n.left(70, 750, "HEALTHY", 360); s.text(70, 734, "Main CPU U1 pin 51, PB12", GREEN); n.two("RES", "R914", "1k", 380, 750); s.wire((400, 750), (480, 750)); n.down("RES", "R915", "10k", 480, 750)
    s.wire((600, 1050), (600, 1060)); s.pw(600, 1060, VAA); n.two("RES", "R916", "3.3k", 600, 1030, "v"); s.wire((600, 1010), (600, 990)); s.wire((600, 1000), (740, 1000)); s.net(690, 1000, "I_LIM")
    n.two("RES", "R917", "10k", 600, 970, "v"); s.arrow(600, 950); n.down("CAP", "C914", "10n", 670, 1000); s.text(745, 995, "2.48 V", BLACK, 4)
    s.comparator("U901D", "LM339", 660, 890, "11", "10", "13", PURPLE); s.wire((620, 900), (600, 900)); s.arrow(600, 900, 2); s.wire((620, 880), (560, 880)); s.net(562, 880, "I_LIM"); s.text(710, 885, "not used", BLACK, 4)
    s.box("LM339", "U901E", "LM339 supply", 840, 1050, 60, 60, [("3", "V+", 15), ("12", "GND", 45)], col=PURPLE)
    s.wire((820, 1035), (790, 1035), (790, 1050)); s.pw(790, 1050, "+5V"); s.wire((820, 1005), (790, 1005), (790, 995)); s.arrow(790, 995)
    s.pw(960, 1050, "+5V"); s.wire((960, 1050), (960, 1040)); n.two("CAP", "C915", "100n", 960, 1020, "v"); s.arrow(960, 1000)
    # ---- ADC clamps
    n.head(60, 660, "2b. PROTECTION OF THE ADC PINS", ["Cut the track between the filter capacitor and the CPU pin and insert this."])
    for i, (net, r, d, pin) in enumerate((("AI_IA", "R921", "D921", "U1 pin 15, PC0"), ("AI_IB", "R922", "D922", "U1 pin 16, PC1"), ("AI_IC", "R923", "D923", "U1 pin 17, PC2"))):
        x = 70 + 330 * i; y = 540
        n.left(x, y, net, x + 60); n.two("RES", r, "1k", x + 80, y); s.wire((x + 100, y), (x + 230, y)); n.bat54s(d, x + 140, y, VAA)
        s.net(x + 180, y, "ADC_" + net[-2:]); s.text(x + 180, y - 16, pin, GREEN)
    # ---- 3 gate drive
    n.head(1160, 1460, "3. NEW GATE DRIVE, next board revision   (no new code, pin LOW = SCR on)", ["16 mA instead of about 10 mA for the optotriacs, no switch-off delay. GATE_V is then +12V.", "REMOVE: U19B, U19D, U19F, R58, R73, R88, D12, D16, D20, C17, C21, C25, R59, R74, R89.", "Connect the unused inputs U19 pins 3, 9, 13 to GND."])
    for i, (p, pin, k) in enumerate((("A", "2", "U18"), ("B", "6", "U24"), ("C", "10", "U29"))):
        y = 1260 - 170 * i
        n.left(1170, y, f"U19_{pin}", 1260); s.text(1170, y - 16, f"U19 pin {pin}", BLACK, 4); n.two("RES", f"R{931 + 3 * i}", "2.2k", 1280, y); s.wire((1300, y), (1390, y))
        n.down("RES", f"R{932 + 3 * i}", "10k", 1340, y); s.bjt(f"Q{931 + i}", "S8050", 1410, y, col=PURPLE); s.arrow(1420, y - 20)
        s.wire((1420, y + 20), (1420, y + 40), (1450, y + 40)); n.two("RES", f"R{933 + 3 * i}", "510R", 1470, y + 40); s.wire((1490, y + 40), (1600, y + 40)); s.net(1545, y + 40, f"{k}_2")
        s.text(1605, y + 35, f"{k} pin 2, cathode of the last LED, phase {p}", BLACK, 4)
    s.note(1160, 780, ["BEFORE YOU USE THESE CIRCUITS", "1. Build and test them with 12 V only, gate leads disconnected (guide, stage 5).", "2. Then remove the // of the blocks with the same number in the program.",
                       "3. Circuit 2 without its hardware blocks every start (PE15 low). That is intended.", "4. The pin numbers of new parts are the usual ones. Compare them with the data sheet of your part.",
                       "5. R903 and R904 divide the gate voltage: -2.5 V with +5V, -6 V with +12V. Both are right for the AO3401A."], PURPLE)
    return s


def proposed_io():
    s, n = new_sheet("PROPOSED - power, contactor, inputs", "P2")
    # ---- 4 power side
    n.head(60, 1460, "4. FUSES AND VARISTORS   (no code)", ["aR fuse: I2t below the SCR module, but it must carry the start current. Choose after the SCR type is known. Use 1600 V SCRs."])
    for i, (l, k) in enumerate((("L1", "KA-"), ("L2", "KB-"), ("L3", "KC-"))):
        y = 1390 - 60 * i
        n.left(70, y, l, 120); n.two("FUSE", f"F{901 + i}", "gG, cable", 140, y); s.wire((160, y), (220, y)); n.two("NO", "KM1" + "ABC"[i], "contactor", 240, y)
        s.wire((260, y), (320, y)); n.two("FUSE", f"F{904 + i}", "aR, SCR", 340, y); s.wire((360, y), (660, y)); s.net(600, y, k); s.text(665, y - 5, "to the SCR pair", BLACK, 4)
    for x, ref, a, b in ((430, "RV901", 1390, 1330), (490, "RV902", 1330, 1270)):
        s.wire((x, a), (x, a - 10)); n.two("MOV", ref, "S20K510", x, a - 30, "v"); s.wire((x, b + 10), (x, b))
    # L3-L1 passes over L2 without contact
    s.wire((560, 1390), (560, 1360)); n.two("MOV", "RV903", "S20K510", 560, 1300, "v"); s.wire((560, 1360), (560, 1320)); s.wire((560, 1280), (560, 1270))
    # ---- 5 contactor
    n.head(60, 1200, "5. EMERGENCY STOP AND CONTACTOR FEEDBACK   (code: PROPOSED 3)", ["The motor stops without any CPU. A welded contactor is detected. For more safety: a second contactor in series."])
    y = 1110
    n.left(70, y, "L_CTRL", 130); n.two("FUSE", "F907", "2A", 150, y); n.right(170, y, "K12", 230); s.text(236, y - 5, "relay DO1", BLACK, 4)
    n.left(310, y, "K14", 350); n.two("NO", "K901B", "E-stop, contact 2", 370, y); s.wire((390, y), (500, y))
    s.box("COIL", "KM1", "contactor coil", 520, y + 10, 60, 40, [("A1", "A1", 10)], [("A2", "A2", 10)], col=PURPLE); s.wire((600, y), (720, y)); s.net(670, y, "N_CTRL")
    s.wire((490, y), (490, y - 70), (500, y - 70)); n.two("RES", "R941", "100R/2W", 520, y - 70); s.wire((540, y - 70), (560, y - 70)); n.two("CAP", "C941", "0.1u X2", 580, y - 70); s.wire((600, y - 70), (630, y - 70), (630, y))
    y = 980
    s.wire((130, y), (150, y)); s.pw(130, y, "+12V", 2); n.two("NO", "KM1D", "auxiliary contact", 170, y); n.right(190, y, "P_IN2", 280); s.text(286, y - 5, "P3 pin 2 (DI_2). +12V: P3 pin 6", BLACK, 4)
    # ---- 6 temperature
    n.head(60, 920, "6. HEATSINK TEMPERATURE", ["Thermostats that OPEN at 80 C, in series (code: PROPOSED 4). J2 and J3 stay empty. A broken wire is detected.", "Sensor (code: PROPOSED 6). First check that U1 pin 33 is not AI_Input."])
    P = s.opto("U15", "PC817", 270, 810)
    s.wire((150, 820), P["A"]) ; s.wire((110, 820), (90, 820)); s.pw(90, 820, "+5V", 2); n.two("RES", "R47", "680R", 130, 820, old=True)
    s.wire(P["K"], (230, 750)); s.wire((230, 750), (250, 750))
    for i in range(3):
        n.two("NC", f"S{901 + i}", "80 C", 270 + 70 * i, 750); s.wire((290 + 70 * i, 750), (320 + 70 * i, 750))
    s.arrow(460, 750, 0); s.text(236, 722, "outside the board, connected to J1", BLACK, 4)
    s.wire(P["C"], (400, 820)); s.net(312, 820, "Temp_Relay_IN"); s.text(405, 815, "PD8 (R48 unchanged)", GREEN); s.wire(P["E"], (320, 800), (320, 790)); s.arrow(320, 790)
    s.pw(600, 830, VAA); s.wire((600, 830), (600, 820)); n.two("RES", "R942", "10k 1%", 600, 800, "v"); s.wire((600, 780), (600, 760)); s.wire((600, 770), (740, 770)); s.net(690, 770, "AI_NTC")
    n.two("NTC", "RT901", "10k B3950", 600, 740, "v"); s.arrow(600, 720); n.down("CAP", "C942", "100n", 670, 770); s.text(690, 752, "Main CPU U1 pin 33, PC4", GREEN)
    # ---- 7 interlock and fan
    n.head(60, 670, "7. EARTH FAULT, MOTOR TEMPERATURE, FAN", ["The healthy contacts are in series with the external interlock: shown as E16 (no new code). Fan alarm: PROPOSED 8."])
    y = 600; s.wire((130, y), (150, y)); s.pw(130, y, "+12V", 2)
    for i, (ref, t) in enumerate((("K902", "earth-leakage relay"), ("K903", "motor PTC relay"), ("K904", "external interlock"))):
        n.two("NO", ref, t, 170 + 130 * i, y); s.wire((190 + 130 * i, y), (280 + 130 * i, y))
    s.net(490, y, "P_IN1"); s.text(546, y - 5, "P3 pin 1", BLACK, 4)
    y = 540; s.wire((130, y), (150, y)); s.pw(130, y, "+12V", 2); n.two("NO", "K905", "fan alarm, closed = fan turns", 170, y); s.wire((190, y), (410, y)); s.net(360, y, "P_IN4"); s.text(416, y - 5, "P3 pin 4", BLACK, 4)
    s.text(560, 535, "Phase voltages: connect", BLACK, 4); n.left(560, 510, "N2", 620); s.wire((620, 510), (640, 510)); n.two("FUSE", "JP901", "link, 0R", 660, 510); n.right(680, 510, "N", 720)
    for i in range(5):
        x = 80 + 120 * i; s.wire((x, 440), (x + 50, 440)); s.net(x, 440, f"DI_{i + 1}"); n.down("CAP", f"C{951 + i}", "100n", x + 50, 440)
    s.text(70, 465, "Input filters, for long wires:", BLACK, 4)
    # ---- 8 supply
    n.head(1000, 1460, "8. SUPPLY AND RESET   (no code)")
    y = 1400; s.wire((1020, y), (1060, y)); s.net(1022, y, "PWR_IN"); s.text(1022, y - 34, "P_Power1 pin 2", BLACK, 4); n.two("FUSE", "F908", "1A slow", 1080, y); s.wire((1100, y), (1140, y))
    n.two("DIODE", "D_Power1", "", 1160, y, old=True); s.wire((1180, y), (1400, y)); s.pw(1400, y, "+12V", 0)
    s.wire((1230, y), (1230, y - 10)); n.two("TVS", "D941", "SMBJ15A", 1230, y - 30, "u", nums=("A", "K")); s.arrow(1230, y - 50); n.down("CAPP", "Cp941", "470u/25V", 1320, y)
    s.pw(1520, y, "+5V"); s.wire((1520, y), (1520, y - 10)); n.two("TVS", "D942", "SMBJ5.0A", 1520, y - 30, "u", nums=("A", "K")); s.arrow(1520, y - 50)
    for i, (sup, net, t) in enumerate(((VAA, "NRST", "Main CPU U1 pin 14"), (VBB, "AX_NRST", "Driver CPU U32 pin 14"))):
        x = 1680 + 250 * i
        s.box("TLV803S", f"U{902 + i}", "TLV803S 2.93V", x, 1410, 70, 60, [("3", "VDD", 15), ("1", "GND", 45)], [("2", "RST", 15)], col=PURPLE)
        s.wire((x - 20, 1395), (x - 30, 1395), (x - 30, 1420)); s.pw(x - 30, 1420, sup); s.wire((x - 20, 1365), (x - 30, 1365), (x - 30, 1355)); s.arrow(x - 30, 1355)
        s.wire((x + 90, 1395), (x + 150, 1395)); s.net(x + 95, 1395, net); s.text(x + 60, 1422, t, GREEN)
    # ---- 9 RS-485
    n.head(1000, 1270, "9. RS-485   (code: PROPOSED 7)", ["The bus stays free during reset. For long cables also an isolated supply (B0505S) for the MAX485."])
    P = s.opto("U4", "", 1220, 1170); s.wire((1140, 1180), P["A"]); s.pw(1140, 1180, VAA, 2); s.wire(P["K"], (1170, 1160)); n.two("RES", "R9", "510", 1150, 1160, old=True); n.left(1040, 1160, "485_DIR", 1130)
    s.wire(P["C"], (1300, 1180), (1300, 1200)); s.pw(1300, 1200, "+5V"); s.wire(P["E"], (1420, 1160)); s.net(1340, 1160, "RE_DE"); n.down("RES", "R7", "4.7K", 1320, 1160, old=True); s.text(1425, 1155, "MAX485 U3 pins 2 and 3", BLACK, 4)
    s.text(1040, 1124, "HIGH = receive (reversed)", GREEN)
    n.left(1640, 1190, "MOD+", 1860); n.left(1640, 1110, "MOD-", 1860); s.wire((1720, 1190), (1720, 1180)); n.two("RES", "R951", "120R", 1720, 1160, "v"); s.wire((1720, 1140), (1720, 1110))
    s.box("SM712", "D943", "SM712", 1880, 1200, 60, 100, [("1", "A", 10), ("2", "B", 90)], [("3", "GND", 50)], col=PURPLE); s.wire((1960, 1150), (1980, 1150)); s.arrow(1980, 1150, 0)
    s.text(1640, 1066, "R951 with a jumper: fit it only at the two ends of the cable", BLACK, 4)
    # ---- 10 display cable
    n.head(1000, 1050, "10. DISPLAY CABLE   (no code)", ["Shielded, below 2 m. The same parts are needed at the display board."])
    for i, (net, pin, r, d) in enumerate((("LCD_TX", "2", "R952", "D944"), ("LCD_RX", "3", "R953", "D945"))):
        x = 1020 + 420 * i; y = 970
        n.left(x, y, net, x + 80); n.two("RES", r, "100R", x + 100, y); s.wire((x + 120, y), (x + 300, y)); s.net(x + 220, y, "CON_LCD1_" + pin)
        s.wire((x + 170, y), (x + 170, y - 10)); n.two("TVS", d, "PESD5V0S1BA", x + 170, y - 30, "u"); s.arrow(x + 170, y - 50)
    # ---- 11 analog input
    n.head(1000, 870, "11. ANALOG INPUT AI+   (no code, the input has no function yet)")
    n.left(1020, 790, "AI+", 1080); n.down("RES", "R131", "150R 1%", 1080, 790, old=True); s.text(1020, 712, "20 mA = 3.0 V", BLACK, 4)
    n.left(1240, 790, "AI_Input", 1310); n.two("RES", "R954", "1k", 1330, 790); s.wire((1350, 790), (1500, 790)); n.bat54s("D946", 1400, 790, VAA); s.net(1440, 790, "ADC_AI"); s.text(1505, 785, "CPU pin of AI_Input", BLACK, 4)
    s.note(1000, 660, ["NOT DRAWN", "Bypass contactor: possible with DO2 and a feedback contact at DI_3, but there is NO code for it yet.", "Changed values of existing parts (C17, R61, R53, R20, R62, R100, Cp8 to Cp15 and others) are",
                       "marked PROPOSED directly on the sheets of the present board."], PURPLE)
    s.note(1000, 580, ["DANGER", "Circuits 4 and 5, and everything at the SCRs, are at MAINS voltage. A qualified person must design and check them.", "An open current transformer makes a dangerous voltage: short it before you unplug it."], RED)
    return s


SHEETS = {"Main_CPU": main_cpu, "Driver": driver, "Driver_Circuit": driver_circuit, "Input_Output": io, "Detecting": detecting, "Analog_Input": analog, "Display": display,
          "Proposed_Gate": proposed_gate, "Proposed_IO": proposed_io}


def project(path, docs):
    t = "[Design]\nVersion=1.0\nHierarchyMode=0\nOutputPath=\n\n"
    for i, d in enumerate(docs, 1):
        t += f"[Document{i}]\nDocumentPath={d}.SchDoc\nAnnotationEnabled=1\nAnnotateStartValue=1\nDoLibraryUpdate=1\nDoDatabaseUpdate=1\n\n"
    path.write_bytes(t.replace("\n", "\r\n").encode())


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for n, f in SHEETS.items():
        sheet = f()
        assert sheet.marked == set(sheet.proposed), set(sheet.proposed) - sheet.marked
        sheet.save(OUT / f"{n}.SchDoc")
    project(OUT / "FSD_MainBoard.PrjPcb", [n for n in SHEETS if n != "Display" and "Proposed" not in n])
    project(OUT / "FSD_Display.PrjPcb", ["Display"])
    project(OUT / "FSD_Proposed.PrjPcb", [n for n in SHEETS if "Proposed" in n])
    print("written to", OUT)
