#include "gate_sched.h"

/* A firing time closer than this (us) cannot be met any more: use the next half cycle */
#define MIN_LEAD_US 20

static uint16_t deg_x10_us(const phase_sync_t *s, uint32_t deg_x10)
{
    return (uint16_t)((uint32_t)s->period * deg_x10 / 3600u);
}

static uint16_t next_on(const gate_sched_t *g, const phase_sync_t *s, int phase, uint16_t now)
{
    uint16_t half = (uint16_t)(s->period / 2u);
    uint16_t t = (uint16_t)(s->ph[phase].next_zc + deg_x10_us(s, g->alpha_x10));
    int n;
    /* next_zc may lie up to one period in the past or slightly in the future */
    for (n = 0; n < 4 && (int16_t)(uint16_t)(t - now) < MIN_LEAD_US; n++)
        t = (uint16_t)(t + half);
    return t;
}

/* Window width: 65 degrees, but the window lasts at least until GS_HOLD_X10 */
static uint32_t window_x10(const gate_sched_t *g)
{
    uint32_t a = g->alpha_x10;
    return a + GS_WINDOW_X10 < GS_HOLD_X10 ? GS_HOLD_X10 - a : GS_WINDOW_X10;
}

void gs_set(gate_sched_t *g, uint16_t alpha_x10, int full)
{
    if (alpha_x10 < GS_ALPHA_MIN_X10) alpha_x10 = GS_ALPHA_MIN_X10;
    if (alpha_x10 > GS_ALPHA_MAX_X10) alpha_x10 = GS_ALPHA_MAX_X10;
    g->alpha_x10 = alpha_x10;
    g->full = (uint8_t)(full || alpha_x10 <= GS_FULL_X10);
}

void gs_begin(gate_sched_t *g, const phase_sync_t *s, uint16_t now)
{
    int i;
    for (i = 0; i < 3; i++) {
        g->on[i] = 0;
        g->next[i] = next_on(g, s, i, now);
    }
}

/* Called at each scheduled time. Gate was off: switch on, next event = end of the window.
 * Gate was on: switch off, next event = next firing angle. In full conduction it stays on. */
int gs_event(gate_sched_t *g, const phase_sync_t *s, int phase, uint16_t now)
{
    if (!g->on[phase]) {
        g->on[phase] = 1;
        g->next[phase] = (uint16_t)(g->next[phase] + deg_x10_us(s, window_x10(g)));
    } else if (g->full) {
        g->next[phase] = (uint16_t)(g->next[phase] + s->period / 2u);
    } else {
        g->on[phase] = 0;
        g->next[phase] = next_on(g, s, phase, now);
    }
    return g->on[phase];
}
