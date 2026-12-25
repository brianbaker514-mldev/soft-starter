"""PDF of the generated .SchDoc files, drawn from the files themselves (pip install reportlab)."""
import math
import pathlib
import sys
from reportlab.pdfgen import canvas
from schdoc import DIRS, records

SIZE = {"1": (1550, 1110), "2": (2230, 1570)}


def draw(c, recs):
    W, H = SIZE[recs[0]["SHEETSTYLE"]]
    k = 0.72 * (1 if W < 2000 else 1)
    c.setPageSize((W * k, H * k)); c.scale(k, k)
    fonts = {i: (int(recs[0][f"SIZE{i}"]), "Times-Bold" if recs[0].get(f"BOLD{i}") == "T" else "Times-Roman") for i in range(1, 5)}
    I = lambda r, n, d=0: int(r.get(n, d))
    def col(r, n="COLOR"):
        v = I(r, n); return (v & 255) / 255, (v >> 8 & 255) / 255, (v >> 16) / 255
    def txt(x, y, t, f, o=0, j=0, color=(0, 0, 0)):
        c.saveState(); c.setFillColorRGB(*color); c.translate(x, y); c.rotate(90 * (o % 4)); s, n = fonts[f]; c.setFont(n, s)
        if "\\" in t:  # Altium notation for an overlined (active low) name: a backslash after each letter
            t = t.replace("\\", ""); w = c.stringWidth(t, n, s); x0 = -w * j / 2; c.setStrokeColorRGB(*color); c.setLineWidth(.6); c.line(x0, s * .78, x0 + w, s * .78)
        w = c.stringWidth(t, n, s); c.drawString(-w * (j % 3) / 2, 1.5, t); c.restoreState()
    c.setLineWidth(1); c.rect(20, 20, W - 40, H - 40)
    for r in recs:
        t = r["RECORD"]; x, y = I(r, "LOCATION.X"), I(r, "LOCATION.Y")
        if t in ("6", "7", "27"):
            p = [(I(r, f"X{i}"), I(r, f"Y{i}")) for i in range(1, I(r, "LOCATIONCOUNT") + 1)]
            c.setStrokeColorRGB(*col(r)); c.setLineWidth({0: .5, 1: .9, 2: 1.8}[I(r, "LINEWIDTH")]); q = c.beginPath(); q.moveTo(*p[0])
            for a in p[1:]: q.lineTo(*a)
            if t == "7": q.close(); c.setFillColorRGB(*col(r, "AREACOLOR")); c.drawPath(q, 1, 1)
            else: c.drawPath(q)
        elif t == "14":
            c.setStrokeColorRGB(*col(r)); c.setFillColorRGB(*col(r, "AREACOLOR")); c.setLineWidth(.9)
            c.rect(x, y, I(r, "CORNER.X") - x, I(r, "CORNER.Y") - y, 1, 1)
        elif t == "12":
            c.setStrokeColorRGB(*col(r)); c.circle(x, y, I(r, "RADIUS"))
        elif t == "29":
            c.setFillColorRGB(*col(r)); c.circle(x, y, 2.2, 0, 1)
        elif t == "2":
            g = I(r, "PINCONGLOMERATE"); d = DIRS[g & 3]; n = I(r, "PINLENGTH"); c.setStrokeColorRGB(0, 0, 0); c.setLineWidth(.7)
            c.line(x, y, x + d[0] * n, y + d[1] * n)
            if g & 8: txt(x - d[0] * 7 if d[0] else x, y - 4.5 if d[0] else y + 7, r["NAME"], 1, 0, {1: 2, -1: 0, 0: 1}[d[0]])
            if g & 16: txt(x + d[0] * 9 + (0 if d[0] else 4), y if d[0] else y + d[1] * 8 - 4, r["DESIGNATOR"], 1, 0, 2 if d[0] < 0 else 0)
        elif t in ("4", "25"): txt(x, y, r["TEXT"], I(r, "FONTID"), I(r, "ORIENTATION"), I(r, "JUSTIFICATION"), col(r))
        elif t in ("34", "41") and r.get("ISHIDDEN") != "T": txt(x, y, r["TEXT"], 1, 0, 0, col(r))
        elif t == "17":
            o = I(r, "ORIENTATION"); c.saveState(); c.setStrokeColorRGB(*col(r)); c.setLineWidth(1); c.translate(x, y); c.rotate(90 * o); s = I(r, "STYLE")
            if s == 2: c.line(0, 0, 10, 0); c.line(10, -5, 10, 5); e = 13
            elif s == 1: c.line(0, 0, 4, 0); c.line(4, -4, 4, 4); c.line(4, -4, 11, 0); c.line(4, 4, 11, 0); e = 13
            else:
                c.line(0, 0, 10, 0); e = 22
                for i, h in enumerate((10, 7, 4, 1.5)): c.line(10 + 3 * i, -h, 10 + 3 * i, h)
            c.restoreState()
            if r.get("SHOWNETNAME") == "T":
                d = DIRS[o]; txt(x + d[0] * e, y + d[1] * e - (4 if d[0] else 9 if d[1] < 0 else 0), r["TEXT"], 1, 0, {1: 0, -1: 2, 0: 1}[d[0]], col(r))
    x0, y0 = W - 370, 20
    c.setLineWidth(.8); c.setStrokeColorRGB(0, 0, 0); c.setFillColorRGB(1, 1, 1); c.rect(x0, y0, 350, 80, 1, 1)
    P = {r["NAME"]: r["TEXT"] for r in recs if r["RECORD"] == "41" and "OWNERINDEX" not in r}
    txt(x0 + 10, y0 + 50, P["Title"], 4); txt(x0 + 10, y0 + 20, P["Revision"] + ". Not a manufacturing document.", 1)
    c.showPage()


if __name__ == "__main__":
    d = pathlib.Path(__file__).resolve().parents[1] / "hardware/altium"
    c = canvas.Canvas(str(d.parent / "FSD_schematics.pdf"), invariant=1); c.setTitle("Soft starter schematics, redrawn from photographs")
    for n in ("Main_CPU", "Driver", "Driver_Circuit", "Input_Output", "Detecting", "Analog_Input", "Display", "Proposed_Gate", "Proposed_IO"):
        draw(c, records(d / f"{n}.SchDoc"))
    c.save()
