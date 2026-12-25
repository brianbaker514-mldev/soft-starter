"""thesis.md + figures -> docs/FSD_Technical_Thesis.pdf. Tables of the appendices come from the source code.
Needs: pip install markdown latex2mathml pymupdf, and Microsoft Edge."""
import base64, html, pathlib, re, shutil, subprocess, sys, tempfile
import latex2mathml.converter as l2m, markdown, pymupdf

H = pathlib.Path(__file__).resolve().parent; R = H.parents[1]; OUT = R / "docs/FSD_Technical_Thesis.pdf"
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
rd = lambda p: (R / p).read_text(encoding="utf8")
STR = dict(l.split(" = ", 1) for l in rd("tools/ui_strings.txt").splitlines() if l.startswith("S_"))
tab = lambda h, rows: "\n".join(["| " + " | ".join(h) + " |", "|" + "---|" * len(h)] + ["| " + " | ".join(map(str, r)) + " |" for r in rows])
EN = dict(RATED_CURRENT="Rated current", RATED_VOLTAGE="Rated voltage", RATED_FREQ="Rated frequency", RATED_POWER="Rated power (information only)", INITIAL_ANGLE="Initial angle", END_ANGLE="End angle", RAMP_TIME="Ramp time",
          RAMP_PROFILE="Profile, 0 linear, 1 S-curve", MAX_START="Longest start", RESTART_DELAY="Restart delay", START_DONE="Current that ends the start", OVERCURRENT="Overcurrent limit", OVERLOAD_CLASS="Overload class", OVERVOLT="Overvoltage limit",
          UNDERVOLT="Undervoltage limit", UNBALANCE="Unbalance limit", SEQ_CHECK="Phase sequence check, 1 on", SCR_CHECK="Voltage check at the SCRs, 1 on", INTERLOCK="External interlock, 1 on", CT_RATIO="CT ratio", CAL_CURRENT="Current calibration",
          CAL_VOLTAGE="Voltage calibration", FILTER_RC="Filter time constant", SYNC_OFFSET="Sync offset", ACCESS_CODE="Access code")


def params():
    u = re.findall(r'"([^"]*)"', re.search(r"units\[P_COUNT\] = \{(.*?)\};", rd("hmi/core/ui.c"), re.S)[1]); rows = []
    for i, (n, a, b, d, f, dec) in enumerate(re.findall(r"/\* (\w+)\s*\*/ \{(-?\d+), (-?\d+), (-?\d+), ([^,]+), (\d)\}", re.sub(r"\bDEF_CT_RATIO\b, ", "1200, ", re.sub(r"\bDEF_FILTER_RC\b, ", "100, ", rd("common/fsd_params.c"))))):
        if n == "NONE": continue
        q = lambda v: ("%.1f" % (int(v) / 10)) if dec == "1" else v
        rows.append((i, STR["S_P_" + n], EN[n], q(a), q(b), q(d) if n != "ACCESS_CODE" else "0000", u[i], "yes" if "REQUIRED" in f else "", "yes" if "PROTECTED" in f else ""))
    assert len(rows) == 25; return tab(("No.", "Display", "Meaning", "Min.", "Max.", "Offered", "Unit", "Confirm", "Code"), rows)


def faults():
    s = rd("docs/REQUIREMENTS.md").split("## Protection")[1]; rows = [[c.strip() for c in l.strip("|").split("|")] for l in s.splitlines() if l.startswith("| E")]
    f = [k for k in STR if k.startswith("S_F_")][1:]
    for r in rows: r.insert(2, ", ".join(STR[f[int(x) - 1]] for x in re.findall(r"E(\d+)", r[0])))
    return tab(("Code", "Fault", "Display", "Condition", "Delay"), rows)


def pins():
    o = []
    for t, p in (("Control processor", "control/target/board_ctrl.h"), ("HMI processor", "hmi/target/board_hmi.h"), ("Measurement processor", "measure/target/board_meas.h")):
        s = rd(p); rows = []
        if "ctrl" in p: rows = [(a, b, d.strip()) for a, b, c, d in re.findall(r"^ \*   (\w+)\s+(P\w\d+)\s+(input|output)\s+(.*?)(?:\s{2,}.*)?$", s, re.M)]
        elif "hmi" in p:
            rows = [("LCD D7 to D0", "PD0 to PD7", "data bus in reversed order")] + [(a.strip(), b, d.strip()) for a, b, d in re.findall(r"^ \*   ([\w/ ()]+?)\s{2,}(P\w\d+)\s{2,}(.*)$", s, re.M)]
        else:
            rows = [("LCD_TX", "PC10", "USART3 TX to the display"), ("LCD_RX", "PC11", "USART3 RX from the display"), ("LED", "PE2", "blinks while the program runs"), ("DI_1", "PD15", "external interlock, low = closed"), ("DI_2, DI_3", "PC6, PC8", "no function. **Unverified**"), ("DI_4, DI_5", "PA11, PA12", "no function"), ("485_DIR", "PA8", "held low: RS-485 receives only"), ("485_TX, 485_RX", "PA9, PA10", "not used"), ("I2C_SCL, I2C_SDA", "PB6, PB7", "EEPROM, not used"), ("Temp_Relay_IN", "PD8", "heatsink switch, low = hot")]
            rows += [(n, c, d.strip().replace("UNVERIFIED", "**Unverified**").split("(could")[0]) for c, n, d in re.findall(r"^#define ADC_\w+ \d+\s+/\* (P\w\d+)\s+(AI_\w+)\s+(.*?)\*/", s, re.M)]
            rows += [("DO1", "PD0", "main contactor enable, low = on"), ("DO2", "PD2", "start complete, low = on"), ("DO3", "PD4", "fault, low = on"), ("DO_FAN", "PD10", "heatsink fan, low = on")]
        assert len(rows) >= 12, (p, len(rows)); o += [f"**{t}**", "", tab(("Signal", "Pin", "Function"), rows), ""]
    return "\n".join(o)


def layouts():
    s = rd("common/fsd_proto.h"); o = []
    for n, l, t in (("ctrl_status_t", 36, "Status of the control processor"), ("meas_data_t", 29, "Measured data"), ("meas_cfg_t", 15, "Scaling block")):
        i = s.index("} " + n); b = s[s.rindex("typedef struct {", 0, i) + 16:i]; rows = []; k = 0
        for ty, v, c in re.findall(r"^\s*(uint\d+_t)\s+([^;]+);[ \t]*(?:/\*(.*?)\*/)?", b, re.M):
            for q in v.split(","):
                q = q.strip(); z = int(re.search(r"\d+", ty)[0]) // 8 * int((re.search(r"\[(\d)\]", q) or [0, 1])[1]); rows.append((k, z, f"`{q}`", c.strip() or "–")); k += z
        assert k == l, (n, k); o += [f"**{t}, {l} bytes**", "", tab(("Offset", "Bytes", "Field", "Note"), rows), ""]
    return "\n".join(o)


def msgs(): return "\n".join(l for l in rd("docs/PROTOCOL.md").splitlines() if l.startswith("|"))


def inhibits():
    m = {"HW": "one of the two hardware locks is still 0", "COMMISSION": "a required value was never confirmed", "CONFIG": "values contradict each other, or the flash failed", "COMM": "no poll for 500 ms", "MEAS": "no valid or current measured data", "SYNC": "synchronisation invalid",
         "SEQ": "phase sequence is not A-B-C", "FREQ": "more than 5 % from the rated frequency", "VOLTAGE": "a phase voltage outside the limits", "TEMP": "heatsink switch closed", "INTERLOCK": "external interlock open", "SCR": "no voltage across a thyristor pair for 0.3 s", "THERMAL": "motor model above 70 % of the trip level", "RESTART": "restart delay not over", "CONTACTOR": "contactor does not follow DO1 (proposed circuit)", "HW_TRIP": "hardware trip line active (proposed circuit)"}
    s = rd("common/fsd_codes.h"); return tab(("Bit", "Display", "Meaning"), [(re.search(r"#define %s\s+0x(\w+)u" % a, s)[1], STR[b], m[b[4:]]) for a, b in re.findall(r"\{(INH_\w+), (S_I_\w+)\}", rd("hmi/core/ui.c"))])


def files():
    d = {"common/fsd_codes.h": "states, faults, reasons, result codes", "common/fsd_params.c": "parameter table with limits", "common/fsd_proto.c": "frames, CRC, data layouts", "control/core/phase_sync.c": "synchronisation", "control/core/gate_sched.c": "gate windows", "control/core/ramp.c": "ramp", "control/core/ctrl_app.c": "state machine, protection, thermal model", "control/core/nvm.c": "storage of the settings",
         "control/target/main.c": "interrupts, timers, gate outputs", "measure/core/rms.c": "reconstruction, RMS", "measure/core/meas_app.c": "scaling, frequency, fast trip, relays", "measure/target/main.c": "ADC, DMA, inputs, relays", "hmi/core/hmi_link.c": "bus master", "hmi/core/ui.c": "screens and menus", "hmi/core/keys.c": "debouncing", "hmi/core/gfx.c": "drawing",
         "hmi/target/main.c": "LCD, keys", "drivers/fsd/bsp.c": "clock, pins, watchdog", "drivers/fsd/bus_uart.c": "UART", "docs/thesis/sim.c": "simulation of this work"}
    return tab(("File", "Lines", "Content"), [(f"`{p}`", len(rd(p).splitlines()), t) for p, t in d.items()])


def harm(): return tab(("α", "5th", "7th", "11th", "13th"), [[l.split()[0] + "°"] + l.split()[1:] for l in (H / "fig/harm.txt").read_text().splitlines()])


md = (H / "thesis.md").read_text(encoding="utf8")
for n in ("params", "faults", "pins", "msgs", "layouts", "inhibits", "files", "harm"): md = md.replace("{{%s}}" % n, globals()[n]())
assert "{{" not in md
shutil.copy(R / "docs/display_screens.png", H / "fig/display.png")
ref, keep, toc = {}, [], []
def hold(s): keep.append(s); return f"\ue000{len(keep) - 1}\ue001"
def mm(t, d): return l2m.convert(t.strip(), display="block" if d else "inline")
code = lambda m: hold("<code>" + html.escape(m[1]) + "</code>")
md = re.sub(r"`([^`\n]+)`", code, md)
for i, k in enumerate(re.findall(r"\$\$ \{(eq:\w+)\}", md), 1): ref[k] = f"({i})"
for i, k in enumerate(re.findall(r"^!\[.*?\]\((\w+)\)", md, re.M), 1): ref["fig:" + k] = f"Figure {i}"
for i, k in enumerate(re.findall(r"^Table: .*\{(tab:\w+)\}", md, re.M), 1): ref[k] = f"Table {i}"
md = re.sub(r"^\$\$(.+?)\$\$ \{(eq:\w+)\}", lambda m: "\n" + hold(f'<div class=eq><span>{mm(m[1], 1)}</span><i>{ref[m[2]]}</i></div>') + "\n", md, flags=re.M)
md = re.sub(r"\$([^$\n]+)\$", lambda m: hold(mm(m[1], 0)), md)
md = re.sub(r"^!\[(.*?)\]\((\w+)\)", lambda m: "\n" + hold('<figure><img src="data:image/png;base64,%s">' % base64.b64encode((H / f"fig/{m[2]}.png").read_bytes()).decode()) + f"<figcaption><b>{ref['fig:' + m[2]]}.</b> {m[1]}</figcaption></figure>\n", md, flags=re.M)
md = re.sub(r"^Table: (.*?) \{(tab:\w+)\}", lambda m: f"<p class=tc><b>{ref[m[2]]}.</b> {m[1]}</p>", md, flags=re.M)
md = re.sub(r"\{((?:eq|fig|tab):\w+)\}", lambda m: ref[m[1]], md)
c = [0, 0]
def head(m):
    t = m[2]; lv = len(m[1])
    if t.endswith("{-}"): t = t[:-3].strip()
    elif lv == 1: c[0] += 1; c[1] = 0; t = f"{c[0]} {t}"
    else: c[1] += 1; t = f"{c[0]}.{c[1]} {t}"
    toc.append((lv, t)); return f"{m[1]} {t}"
md = re.sub(r"^(#{1,2}) (.+)$", head, md, flags=re.M)
body = markdown.markdown(md, extensions=["tables"])
# Short tables stay on one page; long ones may break and repeat their heading.
body = re.sub(r"<table>.*?</table>", lambda m: m[0] if m[0].count("<tr>") > 17 else m[0].replace("<table>", "<table style=break-inside:avoid>", 1), body, flags=re.S)
for _ in range(3): body = re.sub("\ue000(\\d+)\ue001", lambda m: keep[int(m[1])], body)
body = re.sub(r"<p>(<div|<figure)", r"\1", body).replace("</div></p>", "</div>").replace("</figure></p>", "</figure>"); assert "\ue000" not in body
CSS = """@page{size:A4;margin:24mm 22mm 22mm 25mm;@bottom-center{content:counter(page);font:9pt Cambria}}@page:first{@bottom-center{content:""}}
body{font:10.7pt/1.42 Cambria,"Microsoft YaHei",serif;color:#111;margin:0;hyphens:manual}h1,h2{font-family:Calibri,"Microsoft YaHei",sans-serif;color:#17365d;break-after:avoid}h1{font-size:19pt;break-before:page;margin:0 0 12pt}h2{font-size:13.5pt;margin:15pt 0 5pt}
p{margin:0 0 7pt;text-align:left;orphans:3;widows:3}li{margin:2pt 0}ul,ol{margin:2pt 0 8pt;padding-left:18pt}figure{margin:10pt 0 12pt;break-inside:avoid;text-align:center}figure img{max-width:100%;max-height:205mm}figcaption{font-size:9.3pt;text-align:left;margin-top:4pt}
table{border-collapse:collapse;width:100%;font-size:9.1pt;line-height:1.28;margin:2pt 0 12pt}th{text-align:left;border-top:1.2pt solid #17365d;border-bottom:.8pt solid #17365d;padding:3pt 5pt}td{border-bottom:.4pt solid #bbb;padding:2.6pt 5pt;vertical-align:top}thead{display:table-header-group}tr{break-inside:avoid}
p:has(+table){break-after:avoid}.tc{font-size:9.3pt;margin:9pt 0 3pt;break-after:avoid}.eq{display:flex;align-items:center;margin:7pt 0 9pt;break-inside:avoid}.eq span{flex:1;text-align:center}.eq i{font-style:normal}code{font:9pt Consolas,monospace;}td:first-child code{white-space:nowrap}pre{background:#f3f5f8;padding:7pt;font-size:8.6pt;break-inside:avoid}
.title{height:235mm;display:flex;flex-direction:column;justify-content:center}.title h1{break-before:auto;font-size:27pt;line-height:1.2}.title p{font-size:12.5pt}.toc div{display:flex;font-size:10pt;margin:1.2pt 0}.toc .a{font-weight:bold;margin-top:6pt}.toc .b{padding-left:14pt}.toc span{flex:1;border-bottom:.5pt dotted #999;margin:0 5pt 3pt}"""


def render(pages, name):
    t = "".join(f'<div class={"a" if l == 1 else "b"}>{html.escape(x)}<span></span>{pages.get(x, "")}</div>' for l, x in toc)
    doc = f"""<!DOCTYPE html><html lang=en><meta charset=utf-8><title>Flexible starting device for a 40 kW induction motor</title><style>{CSS}</style><div class=title><p>Technical documentation in the form of a thesis</p><h1>Flexible Starting Device for a 40 kW Three-Phase Induction Motor</h1><p>Theory, design, implementation and simulated verification of a thyristor soft starter with three STM32F103 microcontrollers</p><p>Firmware version 1.0 · Specification FSD-REQ-001 rev. 0.1<br>December 2026</p><p><b>All results are calculated or simulated. No measurement on hardware is included.</b></p></div><h1>Contents</h1><div class=toc>{t}</div>{body}</html>"""
    h, p = T / (name + ".html"), T / (name + ".pdf"); h.write_text(doc, encoding="utf8")
    subprocess.run([EDGE, "--headless", "--disable-gpu", f"--user-data-dir={T / 'edge'}", "--no-pdf-header-footer", f"--print-to-pdf={p}", h.as_uri()], check=True, capture_output=True, timeout=100); return p


T = pathlib.Path(tempfile.mkdtemp())
norm = lambda s: re.sub(r"\W+", "", s)
def find(p):
    d = pymupdf.open(p); r = {}; start = 0
    lines = [[(norm("".join(s["text"] for s in l["spans"])), max((s["size"] for s in l["spans"]), default=0)) for b in g.get_text("dict")["blocks"] for l in b.get("lines", [])] for g in d]
    for lv, t in toc:
        for i in range(start, len(d)):
            if any(z > 12.5 and len(x) > 3 and norm(t).startswith(x) for x, z in lines[i]) and i > 1: r[t] = i + 1; start = i; break
    return r, d
pg, _ = find(render({}, "one")); miss = [t for _, t in toc if t not in pg]; assert not miss, miss
f = render(pg, "two"); p2, d = find(f); assert p2 == pg, "page numbers moved"
d.set_toc([[l, t, pg[t]] for l, t in toc]); d.save(OUT, garbage=3, deflate=True); print(OUT, len(d), "pages", OUT.stat().st_size // 1024, "KB"); d.close(); shutil.rmtree(T, ignore_errors=True)
