/* 128 x 64 framebuffer in KS0108 page order: fb[page * 128 + x], bit 0 = top. */
#ifndef GFX_H
#define GFX_H
#include <stdint.h>
#include "ui_assets.h"

#define LCD_W 128
#define LCD_H 64

extern uint8_t g_fb[LCD_W * LCD_H / 8];

void gfx_clear(void);
void gfx_invert(int x, int y, int w, int h);
int gfx_str(int x, int y, str_id_t id);            /* returns the next x */
int gfx_ascii(int x, int y, const char *s);
int gfx_str_width(str_id_t id);
/* Fixed-point number, decimals 0..2; returns buf. buf needs 14 bytes. */
char *fmt_num(char *buf, int32_t v, int decimals);
#endif
