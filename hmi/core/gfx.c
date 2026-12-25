#include "gfx.h"
#include <string.h>

uint8_t g_fb[LCD_W * LCD_H / 8];

void gfx_clear(void) { memset(g_fb, 0, sizeof g_fb); }

static void column(int x, int y, uint16_t bits)
{
    int i;
    if (x < 0 || x >= LCD_W) return;
    for (i = 0; bits; i++, bits >>= 1) {
        int yy = y + i;
        if ((bits & 1u) && yy >= 0 && yy < LCD_H) g_fb[(yy >> 3) * LCD_W + x] |= (uint8_t)(1u << (yy & 7));
    }
}

void gfx_invert(int x, int y, int w, int h)
{
    int i, j;
    for (j = y; j < y + h && j < LCD_H; j++)
        for (i = x; i < x + w && i < LCD_W; i++) g_fb[(j >> 3) * LCD_W + i] ^= (uint8_t)(1u << (j & 7));
}

static int glyph(int x, int y, uint16_t code)
{
    int i, lo = 0, hi = (int)UI_WIDE_COUNT - 1;
    if (code >= 0x20u && code < 0x7Fu) {
        for (i = 0; i < 6; i++) column(x + i, y, g_ascii_glyph[code - 0x20u][i]);
        return x + 6;
    }
    while (lo <= hi) {
        int mid = (lo + hi) / 2;
        if (g_wide_code[mid] == code) {
            for (i = 0; i < 12; i++) column(x + i, y, g_wide_glyph[mid][i]);
            break;
        }
        if (g_wide_code[mid] < code)
            lo = mid + 1;
        else
            hi = mid - 1;
    }
    return x + 12;
}

int gfx_str(int x, int y, str_id_t id)
{
    const uint16_t *s = g_str[id];
    while (*s) x = glyph(x, y, *s++);
    return x;
}

int gfx_ascii(int x, int y, const char *s)
{
    while (*s) x = glyph(x, y, (uint16_t)(uint8_t)*s++);
    return x;
}

int gfx_str_width(str_id_t id)
{
    const uint16_t *s = g_str[id];
    int w = 0;
    for (; *s; s++) w += *s > 0x7Fu ? 12 : 6;
    return w;
}

char *fmt_num(char *buf, int32_t v, int decimals)
{
    char tmp[14];
    int n = 0, i = 0;
    uint32_t u = v < 0 ? 0u - (uint32_t)v : (uint32_t)v;
    do {
        if (n && n == decimals) {
            tmp[n++] = '.';
            decimals = -1;
        }
        tmp[n++] = (char)('0' + u % 10u);
        u /= 10u;
    } while (u || (decimals > 0 && n <= decimals));
    if (v < 0) buf[i++] = '-';
    while (n) buf[i++] = tmp[--n];
    buf[i] = 0;
    return buf;
}
