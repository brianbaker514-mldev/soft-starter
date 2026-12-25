"""Draws all figures of the thesis. Usage: figures.py <simulation result folder> <figure folder>"""
import math, pathlib, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import FancyBboxPatch, Rectangle

S, F = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
F.mkdir(exist_ok=True, parents=True)
B, R, G, O, K, P = "#1f4e8c", "#b3372b", "#2f7d4a", "#c77a12", "#333333", "#6b4a9b"
plt.rcParams.update({"font.family": "Arial", "font.size": 9, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
                     "grid.color": "#dddddd", "grid.linewidth": .6, "lines.linewidth": 1.3, "legend.frameon": False, "svg.fonttype": "none", "axes.titlesize": 9.5})
W = 6.6
D2R = math.pi / 180


def load(n): return np.genfromtxt(S / f"{n}.csv", delimiter=",", names=True)
def save(n): plt.savefig(F / f"{n}.png", dpi=190, bbox_inches="tight"); plt.close()


def canvas(h, xmax=100, ymax=None):
    f, a = plt.subplots(figsize=(W, h)); a.set_xlim(0, xmax); a.set_ylim(0, ymax or 100 * h / W); a.axis("off"); return a


def box(a, x, y, w, h, t, c=B, fs=8.5, fill=None):
    a.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1", fc=fill or c + "18", ec=c, lw=1.1))
    a.text(x + w / 2, y + h / 2, t, ha="center", va="center", fontsize=fs, color=K)


def arr(a, p, q, t="", c=K, off=(0, 1.2), st="-|>", fs=7.5, cs=None):
    a.annotate("", q, p, arrowprops=dict(arrowstyle=st, color=c, lw=1.1, shrinkA=0, shrinkB=0, connectionstyle=cs or "arc3"))
    if t: a.text((p[0] + q[0]) / 2 + off[0], (p[1] + q[1]) / 2 + off[1], t, ha="center", va="center", fontsize=fs, color=c)


# ------------------------------------------------------------------ diagrams
def power():
    a = canvas(3.0)
    def scr(x, y, d):
        s = 1.6
        a.plot([x - s * d, x + s * d, x - s * d, x - s * d], [y + s, y, y - s, y + s], c=K, lw=1); a.plot([x + s * d] * 2, [y - s, y + s], c=K, lw=1)
    for i, (n, c) in enumerate(zip("ABC", (B, O, G))):
        y = 36 - 11 * i
        a.plot([5, 40], [y] * 2, c=c); a.text(1, y, "L%d" % (i + 1), va="center", fontsize=9, color=c)
        a.add_patch(Rectangle((8, y - 1), 5, 2, fc="w", ec=K)); a.plot([18, 22], [y, y + 2], c=K, lw=1.4); a.plot([18.2, 21.8], [y, y], c="w", lw=2)
        a.plot([40, 40], [y - 3, y + 3], c=c); a.plot([52, 52], [y - 3, y + 3], c=c); a.plot([40, 52], [y + 3] * 2, c=c); a.plot([40, 52], [y - 3] * 2, c=c)
        scr(46, y + 3, 1); scr(46, y - 3, -1); a.plot([52, 77.2 if i != 1 else 76.5], [y] * 2, c=c); a.add_patch(plt.Circle((66, y), 1.8, fc="none", ec=K))
        a.text(46, y, f"V{2 * i + 1} / V{2 * i + 2}", ha="center", va="center", fontsize=7); a.text(31, y + 1.3, f"K{n}-", fontsize=7.5); a.text(55, y + 1.3, f"K{n}+", fontsize=7.5)
    a.add_patch(plt.Circle((89, 25), 9.5, fc="#fff", ec=K, zorder=3)); [a.plot([77, 89], [36 - 11 * i, 25 + (1 - i) * 7], c=c, zorder=1) for i, c in enumerate((B, O, G))]; a.text(89, 25, zorder=4, s= "M\n3 ~", ha="center", va="center", fontsize=12)
    for x, t in ((9, "fuses"), (22, "main contactor\n(DO1)"), (46, "3 antiparallel\nSCR pairs"), (66, "current\ntransformers")): a.text(x, 6.3, t, ha="center", va="center", fontsize=8)
    a.plot([4, 28], [1.5, 1.5], c=K, ls="--"); a.text(1.5, 1.5, "N", va="center"); a.text(29.5, 1.5, "neutral: reference for synchronisation only, not connected to the motor", va="center", fontsize=7.5)
    save("power")


def arch():
    a = canvas(3.7)
    box(a, 3, 34, 25, 17, "HMI CPU\nSTM32F103VB\nLCD, six keys\nbus master", G); box(a, 38, 34, 25, 17, "Control CPU\nSTM32F103VB\nsync, firing, states\nprotection, settings", B)
    box(a, 73, 34, 25, 17, "Measurement CPU\nSTM32F103VB\ntrue RMS, fast trip\nrelays, fan", O)
    box(a, 38, 10, 25, 12, "3 SCR pairs\nwith gate drive", R); box(a, 73, 10, 25, 12, "main contactor", R); box(a, 3, 10, 25, 12, "mains 3 ~", K)
    a.plot([15, 86], [29, 29], c=P, lw=2.4); a.text(16, 26.8, "UART bus, 57 600 baud, polled", ha="center", fontsize=7.5, color=P)
    for x in (15, 50, 86): arr(a, (x, 34), (x, 29), c=P, st="<|-|>")
    arr(a, (63, 40), (68, 40), c=B, st="-"); a.plot([68, 68], [40, 16], c=B, lw=1.1); arr(a, (68, 16), (63, 16), c=B); a.text(67, 24.8, "3 gate lines", fontsize=7.5, color=B, ha="right")
    arr(a, (95, 34), (95, 22), c=O); a.text(94, 24.2, "DO1", fontsize=7.5, color=O, ha="right")
    a.plot([33, 33], [16, 40], c=K, lw=1); arr(a, (28, 16), (38, 16)); arr(a, (33, 40), (38, 40)); a.text(34, 24, "sync", fontsize=7.5, ha="left")
    a.plot([50, 50], [10, 5], c=K); a.plot([50, 71], [5, 5], c=K); a.text(60, 2.8, "motor current and voltages (CT, PT)", ha="center", fontsize=7.5); a.plot([71, 71], [5, 44], c=K); arr(a, (71, 44), (73, 44))
    save("arch")


def firing():
    f, ax = plt.subplots(4, 1, figsize=(W, 4.2), sharex=True, gridspec_kw=dict(height_ratios=[2.2, .7, .7, 2.0], hspace=.18))
    t = np.linspace(0, 540, 5401); v = np.sin(t * D2R); al = 90
    sy = ((t % 360) > 12) & ((t % 360) < 168); g = (((t % 180) >= al) & ((t % 180) <= al + 65))
    ax[0].plot(t, v, c=B); ax[0].fill_between(t, v, where=g, color=R, alpha=.18, lw=0); ax[0].set_ylabel("$u_A$"); ax[0].set_yticks([]); ax[0].set_ylim(-1.25, 1.35)
    ax[0].annotate("", (0, -1.1), (90, -1.1), arrowprops=dict(arrowstyle="<->", color=R)); ax[0].text(45, -.93, "α", color=R, ha="center"); ax[0].text(90, 1.08, "pulse centre = 90°", ha="center", fontsize=8, color=K); ax[0].axvline(90, c="#999", lw=.8, ls=":")
    ax[1].fill_between(t, sy, step="mid", color=G, alpha=.5, lw=0); ax[1].set_ylabel("Sync"); ax[1].text(90, .5, "about 156° wide", ha="center", va="center", fontsize=7.5)
    ax[2].fill_between(t, g, step="mid", color=R, alpha=.6, lw=0); ax[2].set_ylabel("Gate")
    for q in ax[1:3]: q.set_yticks([]); q.set_ylim(0, 1.15)
    aa = np.linspace(30, 140, 271); e = np.maximum(aa + 65, 105); a0 = np.array([5, 30])
    ax[3].remove(); q = f.add_axes([.125, .02, .775, .24])
    q.plot(aa, aa, c=R, label="window opens at α"); q.plot(aa, e, c=B, label="window closes"); q.plot(aa, aa + 180, c=K, ls="--", label="opposite SCR is due"); q.fill_between(aa, aa, e, color=R, alpha=.12, lw=0); q.fill_between(a0, 0, a0 + 180, color=R, alpha=.12, lw=0); q.text(17, 100, "gates on\ncontinuously", ha="center", va="center", fontsize=7.5); q.plot([90, 140], [90, 90], c=G, lw=.9, ls=":"); q.plot([30, 90], [90, 90], c=G, lw=.9, ls=":"); q.text(141, 90, "90°: largest\ncurrent lag", fontsize=7, color=G, va="center"); q.set_xlabel("firing angle α in degrees"); q.set_ylabel("electrical degrees"); q.legend(fontsize=7.5, ncol=3, loc="upper left", bbox_to_anchor=(0, 1.22)); q.set_xlim(0, 160); q.set_ylim(0, 330)
    ax[2].set_xticks(range(0, 541, 90)); ax[2].tick_params(labelbottom=True)
    f.subplots_adjust(top=.98, bottom=.12); save("firing")


def pattern():
    f, ax = plt.subplots(3, 1, figsize=(W, 2.3), sharex=True, gridspec_kw=dict(hspace=.12)); t = np.linspace(0, 720, 7201)
    for k, (q, c, n) in enumerate(zip(ax, (B, O, G), "ABC")):
        h = (t - 120 * k) % 180; g = (h >= 90) & (h <= 155); q.plot(t, .5 + .45 * np.sin((t - 120 * k) * D2R), c=c, lw=.9, alpha=.55); q.fill_between(t, g, step="mid", color=c, alpha=.45, lw=0); q.set_yticks([]); q.set_ylabel(n, rotation=0, labelpad=9, va="center")
    ax[-1].set_xticks(range(0, 721, 60)); ax[-1].set_xlabel("electrical degrees"); save("pattern")


def ana(a):
    r = a * D2R; s, c = math.sin, math.cos
    if a < 60: x = math.pi / 6 - r / 4 + s(2 * r) / 8
    elif a < 90: x = math.pi / 12 + 3 * s(2 * r) / 16 + math.sqrt(3) * c(2 * r) / 16
    else: x = 5 * math.pi / 24 - r / 4 + s(2 * r) / 16 + math.sqrt(3) * c(2 * r) / 16
    return math.sqrt(max(0, 6 / math.pi * x))


AL = (5, 15, 30, 45, 60, 75, 90, 105, 120, 130, 140); V1 = 400 / 3 ** .5


def vchar():
    f, (q, h) = plt.subplots(1, 2, figsize=(W, 2.9)); aa = np.linspace(0, 150, 301); q.plot(aa, [ana(x) for x in aa], c=K, label="R, formula"); worst = 0
    for p, c, m in (("r", K, "o"), ("l30_", B, "s"), ("l60_", O, "^"), ("l75_", R, "v")):
        y = [math.sqrt(np.mean(load(f"{p}{a}_raw")["ia"][:4000] ** 2)) / V1 for a in AL]
        q.plot(AL, y, m if p == "r" else m + "-", c=c, ms=3.5, lw=1, label="R, simulated" if p == "r" else f"R-L, φ = {p[1:-1]}°")
        print("VCHAR", p, " ".join("%.3f" % v for v in y))
        if p == "r": worst = max(abs(v - ana(a)) for v, a in zip(y, AL) if a > 30)
    print("VCHAR analytic", " ".join("%.3f" % ana(a) for a in AL), "worst diff %.4f" % worst)
    q.set_xlabel("firing angle α in degrees"); q.set_ylabel("current, relative to full voltage"); q.legend(fontsize=7); q.set_xticks(range(0, 151, 30))
    H = (5, 7, 11, 13); rows = []
    for a in AL:
        i = load(f"l60_{a}_raw")["ia"][:4000]; X = np.abs(np.fft.rfft(i)) / 2000; rows.append([X[4 * n] / X[4] * 100 for n in (1,) + H + (2, 3)])
    rows = np.array(rows); print("HARM alpha, 5,7,11,13,2,3 % of fundamental"); [print(a, np.round(r[1:], 1)) for a, r in zip(AL, rows)]; (F / "harm.txt").write_text("\n".join(" ".join([str(a)] + ["%.1f" % x for x in r[1:5]]) for a, r in zip(AL, rows)))
    for j, (n, c) in enumerate(zip(H, (B, O, G, R))): h.plot(AL, rows[:, j + 1], "o-", c=c, ms=3, lw=1, label=f"{n}th")
    h.set_xlabel("firing angle α in degrees"); h.set_ylabel("% of fundamental (φ = 60°)"); h.legend(fontsize=7.5); h.set_xticks(range(0, 151, 30)); f.tight_layout(); save("vchar")


def waves():
    f, ax = plt.subplots(3, 1, figsize=(W, 3.5), sharex=True)
    for q, a in zip(ax, (60, 90, 120)):
        d = load(f"l30_{a}_raw")[:2000]; t = np.arange(2000) * .02 + .0
        q.plot(t, d["va"] / (V1 * 2 ** .5), c="#aaaaaa", lw=.9, label="$u_A$ (supply)"); q.plot(t, d["vta"] / (V1 * 2 ** .5), c=B, lw=1.1, label="voltage at load"); q.plot(t, d["ia"] / (V1 * 2 ** .5), c=R, label="current"); q.set_ylabel(f"α = {a}°"); q.set_ylim(-1.1, 1.1)
    ax[0].legend(ncol=3, fontsize=7.5, loc="upper center", bbox_to_anchor=(.5, 1.32)); ax[-1].set_xlabel("time in ms"); f.tight_layout(h_pad=.4); save("waves")


def defect():
    f, ax = plt.subplots(2, 2, figsize=(W, 3.6), sharex="col")
    for r, (s, m, n) in enumerate((("old", "old_nl", "first version"), ("new", "nl", "corrected"))):
        d = load(m + "2_raw")[:3000]; t = np.arange(3000) * .02
        ax[r, 0].plot(t, d["ia"], c=B); ax[r, 0].plot(t, d["ib"], c=O); ax[r, 0].plot(t, d["ic"], c=G); ax[r, 0].set_ylabel("A"); ax[r, 0].set_title(f"{n}: no load, α = 15°", fontsize=8); ax[r, 0].set_ylim(-190, 190)
        print("DEFECT", s, [round(float(d[k][:3000].mean()), 1) for k in ("ia", "ib", "ic")])
        d = load(m); w = d["t"] < 12; ax[r, 1].plot(d["t"][w], d["ia"][w], c=B, label="$I_A$"); ax[r, 1].plot(d["t"][w], d["ib"][w], c=O, label="$I_B$"); ax[r, 1].plot(d["t"][w], d["tepk"][w], c=R, lw=.9, label="peak torque"); ax[r, 1].set_ylabel("A, N·m"); ax[r, 1].set_title(f"{n}: whole start without load", fontsize=8)
    ax[0, 1].legend(fontsize=7); ax[1, 0].set_xlabel("time in ms"); ax[1, 1].set_xlabel("time in s"); f.tight_layout(); save("defect")


# ------------------------------------------------------------------ motor
Rs, Rr, Xls, Xlr, Xm = .1, .07, .75e-3 * 314.159, .75e-3 * 314.159, 25e-3 * 314.159


def eq(s, k=1.0):
    zr = complex(Rr / s, Xlr); zm = 1j * Xm; z = complex(Rs, Xls) + zr * zm / (zr + zm); i = k * V1 / z; ir = i * zm / (zr + zm); return abs(i), 3 * abs(ir) ** 2 * Rr / s / (2 * math.pi * 25), math.cos(math.atan2(z.imag, z.real)), math.degrees(math.atan2(z.imag, z.real)), i


def motor():
    n = np.linspace(0, .999, 400); f, (q, h) = plt.subplots(1, 2, figsize=(W, 2.7))
    for k, c in ((1, B), (.7, O), (.5, G)):
        v = [eq(1 - x, k) for x in n]; q.plot(n, [x[1] for x in v], c=c, label=f"{int(k * 100)} % voltage"); h.plot(n, [x[0] for x in v], c=c)
    q.plot(n, 261 * n ** 2 + 6, c=R, ls="--", label="load, square law"); q.set_ylabel("torque in N·m"); h.set_ylabel("current in A"); q.set_xlabel("speed / synchronous speed"); h.set_xlabel("speed / synchronous speed"); q.legend(fontsize=7); f.tight_layout(); save("motor")
    I, T, c, p, i = eq(1); print("MOTOR locked I=%.1f T=%.1f cos=%.3f phi=%.1f" % (I, T, c, p))
    for s in (.02, .0004): print("MOTOR s=%.4f I=%.1f T=%.1f cos=%.3f phi=%.1f eta(el-mech gap)=%.3f" % ((s,) + eq(s)[:4] + (eq(s)[1] * 2 * math.pi * 25 * (1 - s) / (3 * V1 * eq(s)[0] * eq(s)[2]),)))
    ss = np.linspace(.01, 1, 2000); T = [eq(x)[1] for x in ss]; print("MOTOR pullout T=%.0f at s=%.3f" % (max(T), ss[int(np.argmax(T))]))


def start():
    f, ax = plt.subplots(3, 1, figsize=(W, 4.4), sharex=True)
    for n, c, l in (("dol", R, "direct on line"), ("soft", B, "soft start, 120° to 10° in 10 s"), ("scurve", O, "same, S-curve")):
        d = load(n); w = d["t"] < 12
        ax[0].plot(d["t"][w], d["ia"][w], c=c, label=l); ax[1].plot(d["t"][w], d["tepk"][w], c=c); ax[2].plot(d["t"][w], d["speed"][w], c=c)
    for q, l in zip(ax, ("current RMS in A", "peak torque in N·m", "speed (p.u.)")): q.set_ylabel(l)
    ax[0].axhline(73.8 * 4.5, c=K, lw=.8, ls=":"); ax[0].text(12.4, 345, "trip limit 450 %", fontsize=7.5, ha="right"); ax[0].legend(fontsize=7.5, ncol=3, loc="lower center", bbox_to_anchor=(.5, 1)); ax[-1].set_xlabel("time in s"); f.tight_layout(h_pad=.4); save("start")
    for n in ("dol", "soft", "scurve", "init100", "init140", "light"):
        d = load(n); i = int(np.argmax(d["ia"][2:])) + 2; print("START", n, "Imax %.0f at t=%.2f alpha=%.0f speed=%.2f Tpk=%.0f ssI=%.1f" % (d["ia"][i], d["t"][i], d["alpha"][i], d["speed"][i], d["tepk"].max(), d["ia"][-5:].mean()))
    d = load("soft_raw")[:2500]; f, ax = plt.subplots(2, 1, figsize=(W, 2.7), sharex=True); t = (d["t"] - d["t"][0]) * 1e3
    for k, c in zip(("ia", "ib", "ic"), (B, O, G)): ax[0].plot(t, d[k], c=c, label="$i_%s$" % k[1].upper())
    ax[0].legend(ncol=3, fontsize=7.5, loc="lower center", bbox_to_anchor=(.5, 1)); ax[0].set_ylabel("current in A"); ax[1].plot(t, d["te"], c=R); ax[1].set_ylabel("torque in N·m"); ax[1].set_xlabel("time in ms (2 s after START, α about 98°)"); f.tight_layout(h_pad=.4); save("startwave"); print("WAVE torque", d["te"].min(), d["te"].max())


def rmap():
    RT, JT = (2, 5, 10, 20, 30), (1, 2, 4, 8); f, (q, h) = plt.subplots(1, 2, figsize=(W, 2.7))
    for j, c in zip(JT, (G, B, O, R)):
        I, H = [], []
        for r in RT:
            d = load(f"m{r}_{j}"); w = d["t"] > .1; I.append(d["ia"][w].max() / 73.8); up = np.nonzero(d["speed"] > .95)[0]; tu = d["t"][up[0]] if len(up) else float("nan")
            w = d["t"] < (tu if tu == tu else 1e9); H.append((d["ia"][w] ** 2).sum() * .02 / 1000); print("MAP ramp %d J %d Imax %.2f In tup %.2f I2t %.0f kA2s lastfault %d" % (r, j, I[-1], tu, H[-1], d["fault"][-1]))
        q.plot(RT, I, "o-", c=c, ms=3.5, label=f"J = {j} kg·m²"); h.plot(RT, H, "o-", c=c, ms=3.5)
    q.axhline(4.5, c=K, ls=":", lw=.9); q.text(30, 4.55, "450 %", ha="right", fontsize=7.5); q.set_ylabel("highest current / rated current"); h.set_ylabel("I²t up to speed in kA²s"); q.legend(fontsize=7.5)
    for x in (q, h): x.set_xlabel("ramp time in s"); x.set_ylim(0)
    f.tight_layout(); save("rmap")


def ramps():
    x = np.linspace(0, 1, 200); f, (q, h) = plt.subplots(1, 2, figsize=(W, 2.3)); l, s = 120 - 110 * x, 120 - 110 * (3 * x ** 2 - 2 * x ** 3)
    q.plot(x, l, c=B, label="linear"); q.plot(x, s, c=O, label="S-curve"); q.set_ylabel("α in degrees"); q.legend(fontsize=8); h.plot(x, [ana(v) for v in l], c=B); h.plot(x, [ana(v) for v in s], c=O); h.set_ylabel("voltage (resistive load)")
    for a in (q, h): a.set_xlabel("time / ramp time")
    f.tight_layout(); save("ramps")


# ------------------------------------------------------------------ measurement
def front():
    dt = 1e-6; n = 200000; t = np.arange(n) * dt; h = (t * 18000) % 180; sg = np.where((t * 18000) % 360 < 180, 1, -1); al = 100; x = h - al; x = np.where(x < 0, x + 180, x)
    i = np.where(x < 45, np.sin(x / 45 * np.pi), np.where((x > 60) & (x < 105), np.sin((x - 60) / 45 * np.pi), 0)); v = np.zeros(n); y = 0; ii = i.tolist(); o = []
    for q in ii: y += (q - y) * dt / .01; o.append(y)
    v = np.array(o); k = 250; vs = v[::k]; rec = .5 * (vs[1:] + vs[:-1]) + 40 * (vs[1:] - vs[:-1]); ts = t[::k][1:] - 125e-6; w = t > .16
    f, ax = plt.subplots(2, 1, figsize=(W, 3.0), sharex=True); ax[0].plot((t[w] - .16) * 1e3, i[w], c="#999", label="rectified current"); ax[0].plot((t[w] - .16) * 1e3, v[w], c=R, label="ADC voltage behind 1 kΩ, 10 µF"); ax[0].legend(fontsize=7.5, ncol=2, loc="upper center", bbox_to_anchor=(.5, 1.25))
    ax[1].plot((t[w] - .16) * 1e3, i[w], c="#999"); m = ts > .16; ax[1].plot((ts[m] - .16) * 1e3, rec[m], ".-", c=B, ms=3, lw=.8, label="reconstructed at 4 kHz"); ax[1].legend(fontsize=7.5, loc="upper center", bbox_to_anchor=(.5, 1.2)); ax[1].set_xlabel("time in ms"); f.tight_layout(h_pad=.5); save("front")
    tr = math.sqrt(np.mean(i[w] ** 2)); print("FRONT true %.4f capvoltage rms %.4f (x1.11 %.4f) rec %.4f" % (tr, math.sqrt(np.mean(v[w] ** 2)), 1.1107 * math.sqrt(np.mean(v[w] ** 2)), math.sqrt(np.mean(rec[m] ** 2))))


def thermal():
    r = np.logspace(math.log10(1.15), math.log10(8), 300); f, q = plt.subplots(figsize=(W, 3.0))
    for c, k in ((5, G), (10, B), (20, O), (30, R)):
        q.loglog(r, -40 * c * np.log(1 - 1.2656 / r ** 2), c=k, label=f"class {c}, cold"); q.loglog(r, -40 * c * np.log((r ** 2 - 1.2656) / (r ** 2 - 1)), c=k, ls=":", lw=1)
        print("THERM class", c, [(x, round(-40 * c * math.log(1 - 1.2656 / x ** 2), 1), round(-40 * c * math.log((x * x - 1.2656) / (x * x - 1)), 1)) for x in (1.5, 3, 4, 7.2)])
    q.set_xlabel("current / rated current"); q.set_ylabel("trip time in s"); q.set_xticks([1.2, 1.5, 2, 3, 4, 6, 8]); q.set_xticklabels(["1.2", "1.5", "2", "3", "4", "6", "8"]); q.minorticks_off(); q.legend(fontsize=7.5); q.text(1.17, 1.0, "solid: from cold\ndotted: after running\nat rated current", fontsize=7); save("thermal")


# ------------------------------------------------------------------ software
def states():
    a = canvas(3.5); a.set_xlim(-1, 100)
    Pn = {"INIT": (0, 40), "INHIBITED": (22, 40), "READY": (50, 40), "STARTING": (78, 40), "RAMP_DONE": (78, 22), "RUNNING": (50, 22), "STOPPING": (22, 22), "FAULT": (50, 4)}
    for n, (x, y) in Pn.items(): box(a, x, y, 18 if n != "INIT" else 14, 8, n, R if n == "FAULT" else G if n in ("STARTING", "RAMP_DONE", "RUNNING") else B, 8)
    arr(a, (14, 44), (22, 44), "0.5 s", off=(0, 1.6)); arr(a, (40, 46), (50, 46), "permits", off=(0, 1.6)); arr(a, (50, 42), (40, 42), "lost", off=(0, -1.8)); arr(a, (68, 44), (78, 44), "START", off=(0, 1.6))
    arr(a, (87, 40), (87, 30), "ramp time\nover", off=(-7, 0)); arr(a, (78, 26), (68, 26), "current\nlow 0.5 s", off=(0, -3.6)); arr(a, (50, 26), (40, 26), "STOP", off=(0, 1.6)); arr(a, (31, 30), (31, 40), "1 s and\nno current", off=(7, 0)); arr(a, (59, 22), (59, 12), "any trip", off=(5.5, 0), c=R)
    arr(a, (87, 22), (68, 8), "any trip", off=(6, -1), c=R); a.plot([50, 8, 8, 25], [8, 8, 35, 35], c=K, lw=1.1); arr(a, (25, 35), (25, 40)); a.text(27, 5.6, "reset by the operator, cause gone", fontsize=7.5, ha="center"); arr(a, (34, 22), (50, 11), "current with\ngates off", off=(-10, -.5), c=R)
    a.text(56, 34.5, "green: gates enabled", fontsize=7.5, color=G, ha="center"); save("states")


def layers():
    a = canvas(3.4)
    box(a, 1, 40, 98, 9, "", R); a.text(50, 46.4, "Interrupts, priority 0 (never interrupt each other)", ha="center", fontsize=8, color=R); a.text(50, 42.6, "sync edges  |  timer compare 1 to 3: gate events  |  compare 4: 1 ms tick", ha="center", va="center", fontsize=8)
    box(a, 36, 27, 28, 8, "Interrupt, priority 5\nUART ring buffer", O, 7.8)
    box(a, 1, 4, 98, 19, "", B); a.text(3, 19.6, "Main loop, every 1 ms", fontsize=8)
    for i, s in enumerate(("answer bus\nframes", "copy sync\nresult", "state machine\nand protection", "hand over angle\nand enable", "watchdog\nand LED")): box(a, 3 + 19.2 * i, 7, 17.3, 10, s, B, 7.3, "#fff"); (i < 4) and arr(a, (20.3 + 19.2 * i, 12), (22.2 + 19.2 * i, 12))
    arr(a, (31, 40), (31, 17), "sync valid,\nperiod", off=(-7, 2.6)); arr(a, (69, 17), (69, 40), "enable,\nα, full", off=(6.5, 2.6)); save("layers")


def bus():
    f, q = plt.subplots(figsize=(W, 1.7)); x = 0; B1 = 10 / 57.6
    for r in range(2):
        for n, l, y, c in (("CTRL_\nPOLL", 42, 1, G), ("STATUS", 46, 0, B), ("MEAS_\nPOLL", 27, 1, G), ("DATA", 39, 0, O)):
            w = l * B1; q.barh(y, w, left=x, height=.62, color=c, alpha=.75); q.text(x + w / 2, y, n, ha="center", va="center", fontsize=6.2, color="k"); x += w + (2.5 if y == 0 else .5)
    print("BUS cycle ms", x / 2); q.set_yticks([0, 1]); q.set_yticklabels(["slaves to HMI", "HMI to slaves"]); q.set_xlabel("time in ms"); q.grid(axis="y", visible=False); save("bus")


def nvmf():
    a = canvas(1.9)
    for p in range(4):
        for s in range(4):
            i = p * 4 + s; x = 3 + 24 * p + 5.4 * s; c = B if i < 6 else "#999999"; a.add_patch(Rectangle((x, 14), 5, 7, fc=(R if i == 5 else c) + "33", ec=R if i == 5 else c)); a.text(x + 2.5, 17.5, str(i + 1) if i < 6 else "", ha="center", va="center", fontsize=7.5)
        a.text(3 + 24 * p + 10.6, 23, f"page {p} (1 KB)", ha="center", fontsize=7.5)
    a.text(32.5, 11.3, "newest valid record", fontsize=7.5, color=R, ha="center"); x = 3
    for t, w in (("magic 2\nwritten last", 14), ("layout 2", 11), ("length 2", 11), ("CRC 2", 10), ("sequence 4", 13), ("data 122", 36)): a.add_patch(Rectangle((x, 1), w, 7, fc="#fff", ec=B)); a.text(x + w / 2, 4.5, t, ha="center", va="center", fontsize=7.2); x += w
    save("nvm")


def sil():
    a = canvas(2.7)
    box(a, 2, 8, 46, 28, "", B); a.text(25, 33.5, "unchanged product source code", ha="center", fontsize=8, color=B)
    for x, y, t in ((4, 21, "phase_sync\ngate_sched"), (26, 21, "ctrl_app, ramp\nnvm"), (4, 10, "meas_app, rms"), (26, 10, "hmi_link, fsd_proto")): box(a, x, y, 20, 9, t, B, 7.8, "#fff")
    box(a, 56, 8, 42, 28, "", O); a.text(77, 33.5, "model, 1 µs step", ha="center", fontsize=8, color=O)
    for x, y, t in ((58, 21, "supply, 3 SCR\npairs, contactor"), (79, 21, "induction motor\nand load"), (58, 10, "1 kΩ, 10 µF, ADC\n12 bit, 4 samples"), (79, 10, "sync optocoupler\nthreshold 5°")): box(a, x, y, 17.5, 9, t, O, 7.3, "#fff")
    arr(a, (48, 27), (56, 27), "gates", c=R); arr(a, (56, 14), (48, 14), "sync,\nADC", off=(0, 3)); a.text(50, 3, "bus with real frame lengths at 57 600 baud between the modules", ha="center", fontsize=7.5, color=P); save("sil")


def faults():
    f, ax = plt.subplots(3, 1, figsize=(W, 4.0))
    for q, (n, t, a, b) in zip(ax, (("stop", "STOP command at 0", -.03, .06), ("jam", "sudden blocking of the rotor at 0", -.03, .14), ("short2", "two SCR pairs shorted and STOP at 0", -.03, .14))):
        d = load(n + "_raw"); x = d["t"] - 12; w = (x > a) & (x < b)
        for k, c in zip(("ia", "ib", "ic"), (B, O, G)): q.plot(x[w] * 1e3, d[k][w], c=c, lw=1)
        g = d["ga"][w] > 0; q.fill_between(x[w] * 1e3, 0, .05, where=g, color=R, alpha=.7, lw=0, transform=q.get_xaxis_transform()); q.set_title(t + "  (red bar: gate A on)", fontsize=8); q.set_ylabel("A"); q.axvline(0, c=K, lw=.8, ls=":")
        off = x[(np.abs(d["ia"]) + np.abs(d["ib"]) + np.abs(d["ic"]) > 0) & (x > 0)]; go = x[(d["ga"] > 0) & (x > 0)]; print("FAULT", n, "last current ms %.1f last gate ms %.1f peak %.0f" % (off.max() * 1e3 if len(off) else -1, go.max() * 1e3 if len(go) else -1, np.abs(d["ia"]).max()))
    ax[-1].set_xlabel("time in ms"); f.tight_layout(h_pad=.4); save("faults")


only = sys.argv[3:]
for fn in (power, arch, firing, pattern, vchar, waves, defect, motor, start, rmap, ramps, front, thermal, states, layers, bus, nvmf, sil, faults):
    if not only or fn.__name__ in only: fn()
