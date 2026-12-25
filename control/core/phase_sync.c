#include "phase_sync.h"
#include <string.h>

void ps_init(phase_sync_t *s)
{
    int16_t off = s->offset_x10;
    memset(s, 0, sizeof *s);
    s->offset_x10 = off;
}

/* Displacement of phase q behind phase p in degrees 0..359 */
static int lag_deg(const phase_sync_t *s, int p, int q)
{
    int32_t d = (int16_t)(uint16_t)(s->ph[q].zc - s->ph[p].zc);
    int32_t t = s->period;
    while (d < 0) d += t;
    while (d >= t) d -= t;
    return (int)(d * 360 / t);
}

static int near_deg(int v, int target) { return v > target - 15 && v < target + 15; }

static void evaluate(phase_sync_t *s)
{
    int i, ab, ac;
    uint32_t sum = 0;

    for (i = 0; i < 3; i++) {
        if (s->ph[i].good < PS_GOOD_CYCLES) {
            s->valid = 0;
            s->seq = 0;
            return;
        }
        sum += s->ph[i].period;
    }
    s->period = (uint16_t)(sum / 3u);
    ab = lag_deg(s, 0, 1);
    ac = lag_deg(s, 0, 2);
    /* B 120 and C 240 degrees behind A = ABC (+1). The reverse = ACB (-1). Else invalid. */
    if (near_deg(ab, 120) && near_deg(ac, 240))
        s->seq = 1;
    else if (near_deg(ab, 240) && near_deg(ac, 120))
        s->seq = -1;
    else
        s->seq = 0;
    s->valid = (uint8_t)(s->seq != 0);
}

void ps_edge(phase_sync_t *s, int phase, int level, uint16_t t_us, uint32_t now_ms)
{
    ps_phase_t *p = &s->ph[phase];

    level = level ? 1 : 0;
    if (level == p->level) return; /* pulse shorter than the interrupt latency */
    p->level = (uint8_t)level;

    if (level) {
        if (p->have_rise && (uint32_t)(now_ms - p->rise_ms) < PS_STALE_MS) {
            uint16_t t = (uint16_t)(t_us - p->rise);
            int32_t dev = (int32_t)t - p->period;
            if (t < PS_PERIOD_MIN || t > PS_PERIOD_MAX) {
                p->good = 0;
                p->period = 0;
            } else if (p->period == 0) {
                p->period = t;
            /* A jump of more than 5 % is not mains: start counting good cycles again */
            } else if (dev > p->period / 20 || dev < -(int32_t)p->period / 20) {
                p->good = 0;
                p->period = t;
            } else {
                p->period = (uint16_t)(p->period + dev / 4);
            }
        } else {
            p->good = 0;
            p->period = 0;
        }
        p->rise = t_us;
        p->rise_ms = now_ms;
        p->have_rise = 1;
    } else if (p->have_rise && p->period) {
        uint16_t width = (uint16_t)(t_us - p->rise);
        uint32_t pct = (uint32_t)width * 100u / p->period;
        if ((uint32_t)(now_ms - p->rise_ms) < PS_STALE_MS && pct >= 30u && pct <= 55u) {
            int32_t trim = (int32_t)p->period * s->offset_x10 / 3600;
            /* Pulse centre = voltage peak (90 deg); a quarter period earlier = zero crossing */
            p->zc = (uint16_t)(p->rise + width / 2u - p->period / 4u + trim);
            p->next_zc = (uint16_t)(p->zc + p->period / 2u);
            p->last_ms = now_ms;
            if (p->good < PS_GOOD_CYCLES) p->good++;
        } else {
            p->good = 0;
        }
    }
    evaluate(s);
}

void ps_poll(phase_sync_t *s, uint32_t now_ms)
{
    int i, lost = 0;
    for (i = 0; i < 3; i++) {
        if (s->ph[i].good && (uint32_t)(now_ms - s->ph[i].last_ms) > PS_STALE_MS) {
            s->ph[i].good = 0;
            s->ph[i].have_rise = 0;
            lost = 1;
        }
    }
    if (lost) evaluate(s);
}
