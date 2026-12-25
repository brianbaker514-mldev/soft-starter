#include "rms.h"
#include <math.h>

float rms_add(rms_ch_t *c, float raw, float rc_samples)
{
    float x;
    if (!c->primed) {
        c->prev = raw;
        c->primed = 1;
    }
    x = 0.5f * (raw + c->prev) + rc_samples * (raw - c->prev); /* bilinear, evaluated mid-sample */
    c->prev = raw;
    c->sum_win += x * x;
    c->sum_fast += x * x;
    return x;
}

void rms_close_window(rms_ch_t *c, uint32_t n)
{
    c->rms_win = n ? sqrtf(c->sum_win / (float)n) : 0.0f;
    c->sum_win = 0.0f;
}

void rms_close_fast(rms_ch_t *c, uint32_t n)
{
    c->rms_fast = n ? sqrtf(c->sum_fast / (float)n) : 0.0f;
    c->sum_fast = 0.0f;
}
