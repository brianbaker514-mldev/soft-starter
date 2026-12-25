/* Synchronisation, ramp and firing schedule against a simulated supply, 1 us steps. */
#include "check.h"
#include "gate_sched.h"
#include "phase_sync.h"
#include "ramp.h"
#include <math.h>
#include <string.h>

static double worst;

static double wrap360(double a) { a = fmod(a, 360.0); return a < 0 ? a + 360.0 : a; }

/* opto_deg: conduction threshold of the sync opto, as an angle at each end */
static void run(double hz, int seq, double opto_deg, double alpha_deg)
{
    phase_sync_t s;
    gate_sched_t g;
    double w = 360.0 * hz * 1e-6, lag[3];
    int lvl[3] = {0, 0, 0}, gate[3] = {0, 0, 0}, begun = 0, on_count[3] = {0, 0, 0};
    double on_at[3] = {0, 0, 0};
    long t, t_begin = 0, t_end;
    int p;
    memset(&s, 0, sizeof s);
    ps_init(&s);
    memset(&g, 0, sizeof g);
    gs_set(&g, (uint16_t)(alpha_deg * 10 + 0.5), 0);
    lag[0] = 0; lag[1] = seq > 0 ? 120 : 240; lag[2] = seq > 0 ? 240 : 120;
    t_end = (long)(14e6 / hz);
    for (t = 0; t < t_end; t++) {
        uint16_t us = (uint16_t)(t + 60000);
        uint32_t ms = (uint32_t)(t / 1000);
        for (p = 0; p < 3; p++) {
            double a = wrap360(t * w - lag[p] + 77);
            int l = a > opto_deg && a < 180 - opto_deg;
            if (l != lvl[p]) { lvl[p] = l; ps_edge(&s, p, l, us, ms); }
            if (begun && us == g.next[p]) {
                int now_on = gs_event(&g, &s, p, us);
                if (alpha_deg <= 30) { /* gates must stay on without a gap */
                    CHECK(now_on);
                    on_count[p]++;
                    continue;
                }
                if (now_on && !gate[p]) {
                    double half = fmod(a, 180.0), err = fabs(half - alpha_deg);
                    if (err > worst) worst = err;
                    CHECK(err <= 1.0);
                    on_at[p] = a;
                    on_count[p]++;
                } else if (!now_on) {
                    /* the shared gate must be off before the opposite SCR is due */
                    double width = wrap360(a - on_at[p]);
                    double want = alpha_deg < 40 ? 105 - alpha_deg : 65;
                    CHECK(fabs(width - want) < 1.0);
                    /* and on until any motor current (lag up to 90 deg) has crossed zero */
                    CHECK(fmod(on_at[p], 180.0) + width > 100.0);
                    CHECK(fmod(on_at[p], 180.0) + width < 180.0 + alpha_deg - 1.0);
                }
                gate[p] = now_on;
            }
        }
        if (t % 1000 == 0) ps_poll(&s, ms);
        if (!begun && s.valid && t > (long)(8e6 / hz)) { gs_begin(&g, &s, us); begun = 1; t_begin = t; }
    }
    CHECK(begun && s.valid && s.seq == seq);
    CHECK(abs((int)s.period - (int)(1e6 / hz)) <= 2);
    for (p = 0; p < 3; p++) /* two firings per cycle on every phase: six events */
        CHECK(fabs(on_count[p] - (t_end - t_begin) * hz * 2e-6) <= 1.01);
}

static void sync_faults(void)
{
    phase_sync_t s;
    long t, dead = -1;
    int p, lvl[3] = {0, 0, 0};
    memset(&s, 0, sizeof s);
    ps_init(&s);
    for (t = 0; t < 600000; t++) {
        for (p = 0; p < 3; p++) {
            double a = wrap360(t * 0.018 - 120.0 * p);
            int l = a > 3 && a < 177;
            if (t > 300000 && p == 1) l = lvl[p]; /* phase B sync disappears */
            if (l != lvl[p]) { lvl[p] = l; ps_edge(&s, p, l, (uint16_t)t, (uint32_t)(t / 1000)); }
        }
        if (t % 1000 == 0) ps_poll(&s, (uint32_t)(t / 1000));
        if (t == 299999) CHECK(s.valid);
        if (t > 300000 && dead < 0 && !s.valid) dead = t;
    }
    CHECK(dead > 0 && dead - 300000 <= 55000);
    /* extra pulse in the middle of a half wave: immediately invalid */
    memset(&s, 0, sizeof s);
    memset(lvl, 0, sizeof lvl);
    for (t = 0; t < 305000; t++)
        for (p = 0; p < 3; p++) {
            double a = wrap360(t * 0.018 - 120.0 * p);
            int l = a > 3 && a < 177;
            if (p == 0 && t > 304000 - 2000 && t < 304000 - 1500) l = !l;
            if (l != lvl[p]) { lvl[p] = l; ps_edge(&s, p, l, (uint16_t)t, (uint32_t)(t / 1000)); }
            if (t == 300000 && p == 2) CHECK(s.valid);
        }
    CHECK(!s.valid);
}

int main(void)
{
    static const double hz[] = {45.5, 50.0, 60.0, 65.0}, opto[] = {0.5, 5.0, 14.0}, al[] = {5, 30, 31, 45, 90, 120, 140};
    unsigned i, j, k;
    int sq;
    uint32_t t;
    for (i = 0; i < 4; i++)
        for (j = 0; j < 3; j++)
            for (k = 0; k < 7; k++)
                for (sq = -1; sq <= 1; sq += 2) run(hz[i], sq, opto[j], al[k]);
    printf("worst simulated firing error %.3f deg\n", worst);
    sync_faults();

    for (sq = 0; sq <= 1; sq++) {
        uint16_t prev = 1200;
        for (t = 0; t <= 10000; t++) {
            uint16_t a = ramp_angle_x10(1200, 100, 10000, (uint8_t)sq, t);
            CHECK(a <= prev && prev - a <= 1 && a >= 100);
            prev = a;
        }
        CHECK(prev == 100);
        CHECK(abs((int)ramp_angle_x10(1200, 100, 10000, (uint8_t)sq, 5000) - 650) <= 1);
    }
    DONE();
}
