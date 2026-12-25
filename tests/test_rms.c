/* Measurement accuracy through a model of the bridge + 1k // 10 uF front end. */
#include "check.h"
#include "meas_app.h"
#include <math.h>
#include <string.h>

#define PI 3.14159265358979323846
#define ADC_FS 16000

static double gauss(void) { double s = 0; int i; for (i = 0; i < 12; i++) s += rand() / (double)RAND_MAX; return s - 6.0; }

/* wave 0: sine, 1: single hump chopped, 2: six-pulse double hump */
static double wave(int kind, double deg, double alpha)
{
    double h = fmod(deg, 180.0), sg = fmod(deg, 360.0) < 180.0 ? 1 : -1;
    if (kind == 0) return sg * sin(h * PI / 180);
    if (kind == 1) return h < alpha ? 0 : sg * sin((h - alpha) / (180 - alpha) * PI);
    h -= alpha;
    if (h < 0) h += 180, sg = -sg;
    if (h < 45) return sg * sin(h / 45 * PI);
    if (h > 60 && h < 105) return sg * sin((h - 60) / 45 * PI);
    return 0;
}

/* returns the reading error in % */
static double run(int kind, double alpha, double hz, double amps, double cap_error, double *naive, double *freq)
{
    meas_app_t a;
    proto_frame_t f;
    uint8_t reply[PROTO_MAX_FRAME];
    meas_cfg_t c = {1, 738, 450, 1200, 1000, 1000, 100, 50};
    meas_in_t in = {0, 1, 0, 1, 1, 0};
    meas_data_t m;
    double v[CH_COUNT] = {0}, sq = 0, ma, dc = 0, k = 0, rc = 0.01 * (1 + cap_error);
    long n, total = ADC_FS * 7 / 10, cnt = 0;
    int i, j, sub;
    float acc[CH_COUNT] = {0};

    c.rated_freq = (uint8_t)(hz > 55 ? 60 : 50);
    for (n = 0; n < 36000; n++) { double w = wave(kind, n * 0.01, alpha); sq += w * w; }
    k = amps / sqrt(sq / 36000) / 120.0; /* peak mA on the burden */
    srand(1);
    meas_init(&a);
    memset(&f, 0, sizeof f);
    f.dst = NODE_MEAS; f.src = NODE_HMI; f.type = MSG_MEAS_POLL; f.len = MEAS_CFG_LEN + 2;
    meas_cfg_put(f.payload, &c);
    meas_rx(&a, &f, 0, reply);
    for (n = 0; n < total; n++) {
        for (i = 0; i < CH_COUNT; i++) {
            double raw;
            for (sub = 0; sub < 4; sub++) {
                double t = (n + sub / 4.0) / ADC_FS, dt = 1.0 / ADC_FS / 4;
                ma = i < 3 ? k * wave(kind, 360 * hz * t + 120 * i, alpha)
                           : 220 * sqrt(2) / 450 * sin(2 * PI * hz * t + 2 * PI / 3 * i);
                v[i] += (fabs(ma) - v[i]) * dt / rc;
            }
            raw = floor(v[i] / 3.3 * 4096 + gauss() * 0.7 + 0.5);
            if (raw < 0) raw = 0;
            if (raw > 4095) raw = 4095;
            acc[i] += (float)raw;
            if (i == 0 && n > total / 2) dc += raw * raw, cnt++;
        }
        if (n % 4 == 3) {
            for (j = 0; j < CH_COUNT; j++) acc[j] /= 4.0f;
            meas_sample(&a, acc, (uint32_t)(n * 1000 / ADC_FS));
            memset(acc, 0, sizeof acc);
        }
    }
    meas_tick(&a, &in, 700);
    f.seq = 2;
    meas_rx(&a, &f, 700, reply);
    CHECK(meas_data_get(reply + PROTO_HEADER, MEAS_DATA_LEN, &m) && (m.flags & MF_VALID) && !(m.flags & MF_CLIP));
    if (cap_error == 0) CHECK(fabs(m.u_x10[0] - 2200.0) < 44.0);
    if (naive) *naive = 100 * (sqrt(dc / cnt) * 3.3 / 4096 * 120 * 1.1107 / amps - 1); /* scaled for a sine */
    if (freq) *freq = m.freq_x100 / 100.0;
    return 100 * (m.i_x10[0] / 10.0 / amps - 1);
}

int main(void)
{
    static const double in[] = {0.2, 1.0, 3.0};
    static const char *name[] = {"sine", "one hump", "two hump"};
    int k, j, h;
    double worst = 0, e, nv, fr;
    for (k = 0; k < 3; k++)
        for (h = 50; h <= 60; h += 10)
            for (j = 0; j < 3; j++) {
                e = run(k, k == 1 ? 110 : 100, h, in[j] * 73.8, 0, &nv, &fr);
                printf("%-8s %d Hz %3.0f%% In: error %+5.2f %%   (without reconstruction %+6.1f %%)  f=%.2f\n", name[k], h,
                       in[j] * 100, e, nv, fr);
                if (fabs(e) > worst) worst = fabs(e);
                CHECK(fabs(e) <= 2.0);
                CHECK(fabs(fr - h) < 0.1);
            }
    printf("worst error %.2f %%\n", worst);
    printf("capacitor -20 %%: %+.1f %%, +20 %%: %+.1f %% (two hump, rated current)\n", run(2, 100, 50, 73.8, -0.2, 0, 0),
           run(2, 100, 50, 73.8, 0.2, 0, 0));
    DONE();
}
