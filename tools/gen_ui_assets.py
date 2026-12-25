"""Generate hmi/core/ui_assets.[ch] from ui_strings.txt and a 12 px BDF font.

Usage: python tools/gen_ui_assets.py path/to/fusion-pixel-12px-monospaced-zh_hans.bdf
Font:  https://github.com/TakWolf/fusion-pixel-font (SIL OFL 1.1, 12px monospaced BDF)

Only the characters that are used are embedded. Glyphs are stored column by column,
two bytes per column, bit 0 = top, matching the KS0108 page layout."""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent


def load_bdf(path, wanted):
    glyphs, ascent = {}, None
    code = bbx = rows = None
    for line in open(path, encoding="utf-8"):
        if line.startswith("FONT_ASCENT"):
            ascent = int(line.split()[1])
        elif line.startswith("ENCODING"):
            code = int(line.split()[1])
        elif line.startswith("DWIDTH"):
            adv = int(line.split()[1])
        elif line.startswith("BBX"):
            bbx = tuple(map(int, line.split()[1:5]))
        elif line.startswith("BITMAP"):
            rows = []
        elif line.startswith("ENDCHAR"):
            if code in wanted:
                glyphs[code] = (adv, bbx, rows)
            rows = None
        elif rows is not None:
            rows.append(line.strip())
    return glyphs, ascent


def columns(glyph, ascent, width):
    adv, (w, h, ox, oy), rows = glyph
    if adv != width:
        raise SystemExit(f"unexpected advance {adv}, need {width}")
    cols = [0] * width
    top = ascent - oy - h
    for r, bits in enumerate(rows):
        value, n = int(bits, 16), len(bits) * 4
        for c in range(w):
            if value >> (n - 1 - c) & 1:
                x, y = ox + c, top + r
                if not (0 <= x < width and 0 <= y < 12):
                    raise SystemExit("glyph exceeds its 12 px cell")
                cols[x] |= 1 << y
    return cols


def main():
    strings = []
    for line in (ROOT / "tools/ui_strings.txt").read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            key, text = re.match(r"(\w+) = (.*)", line).groups()
            strings.append((key, text))
    ascii_codes = list(range(0x20, 0x7F))
    wide = sorted({ord(c) for _, t in strings for c in t if ord(c) > 0x7F})
    glyphs, ascent = load_bdf(sys.argv[1], set(wide) | set(ascii_codes))
    missing = [chr(c) for c in wide + ascii_codes if c not in glyphs]
    if missing:
        raise SystemExit(f"font lacks: {missing}")

    note = ("/* Texts and characters of the display. Glyphs: Fusion Pixel Font, SIL OFL 1.1.\n"
            " * Change them with tools/letter_editor.html (docs/GUIDE.md, \"Change characters and texts\").\n"
            " * Running tools/gen_ui_assets.py writes this file new and removes such changes. */\n")
    h = [note, "#ifndef UI_ASSETS_H\n#define UI_ASSETS_H\n#include <stdint.h>\n\ntypedef enum {\n"]
    h += [f"    {k},\n" for k, _ in strings]
    h += ["    S_COUNT\n} str_id_t;\n\n",
          f"#define UI_WIDE_COUNT {len(wide)}u\n",
          "extern const uint16_t g_wide_code[UI_WIDE_COUNT];      /* sorted, for binary search */\n",
          "extern const uint16_t g_wide_glyph[UI_WIDE_COUNT][12]; /* 12 columns */\n",
          "extern const uint16_t g_ascii_glyph[95][6];            /* 0x20..0x7E */\n",
          "extern const uint16_t *const g_str[S_COUNT];           /* zero-terminated Unicode */\n\n#endif\n"]
    c = [note, '#include "ui_assets.h"\n\n']
    for k, t in strings:
        px = sum(12 if ord(x) > 0x7F else 6 for x in t)
        if px > 128:
            raise SystemExit(f"{k} is {px} px wide")
        c.append(f"static const uint16_t {k.lower()}[] = {{" + ", ".join(f"0x{ord(x):04X}" for x in t) + ", 0};\n")
    c.append("\nconst uint16_t *const g_str[S_COUNT] = {\n" + "".join(f"    {k.lower()},\n" for k, _ in strings) + "};\n")
    c.append("\nconst uint16_t g_wide_code[UI_WIDE_COUNT] = {" + ", ".join(f"0x{x:04X}" for x in wide) + "};\n")
    fmt = lambda cols: "{" + ", ".join(f"0x{v:03X}" for v in cols) + "}"
    c.append("\nconst uint16_t g_wide_glyph[UI_WIDE_COUNT][12] = {\n" +
             "".join(f"    {fmt(columns(glyphs[x], ascent, 12))},\n" for x in wide) + "};\n")
    c.append("\nconst uint16_t g_ascii_glyph[95][6] = {\n" +
             "".join(f"    {fmt(columns(glyphs[x], ascent, 6))},\n" for x in ascii_codes) + "};\n")
    (ROOT / "hmi/core/ui_assets.h").write_text("".join(h), encoding="ascii", newline="\n")
    (ROOT / "hmi/core/ui_assets.c").write_text("".join(c), encoding="ascii", newline="\n")
    print(f"{len(strings)} strings, {len(wide)} Chinese glyphs")


main()
