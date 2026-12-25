#include "meas_app.h"
#include <string.h>

/* HARDWARE CHECK: these three follow from the resistors on the board.
 * MA_PER_COUNT: ADC reference 3.3 V, 12 bits, 1 kOhm load resistor, so 1 V = 1 mA.
 * KOHM_xxx: resistors in series with the voltage transformer (1:1 current type):
 *           volts = milliamps x kOhm.
 * If your board has other values, change them here; use the calibration parameters only
 * for the last few percent. */
#define MA_PER_COUNT (3.3f / 4096.0f) /* 1 kOhm burden: volts = milliamps */
#define KOHM_PHASE 450.0f             /* 3 x 150 k in series with PT1..PT3 */
#define KOHM_LINE 350.0f              /* 2 x 150 k + 50 k in series with PT4, PT5 */

void meas_init(meas_app_t *a)
{
    memset(a, 0, sizeof *a);
    a->skip_windows = 2;
}

static uint16_t sat_u16(float v)
{
    if (v < 0.0f) return 0;
    return v > 65000.0f ? 65000u : (uint16_t)(v + 0.5f);
}

/* ADC counts to amperes: mA x CT ratio (A per mA) x calibration.
 * ct_x10 is in 0.1 steps, cal_i in 0.1 percent. */
static float amps(const meas_app_t *a, float counts)
{
    return counts * MA_PER_COUNT * (float)a->cfg.ct_x10 * 0.1f * (float)a->cfg.cal_i * 0.001f;
}

/* ADC counts to volts: mA x kOhm x calibration (cal_u in 0.1 percent) */
static float volts(const meas_app_t *a, float counts, float kohm)
{
    return counts * MA_PER_COUNT * kohm * (float)a->cfg.cal_u * 0.001f;
}

/* Time the falling edges of |ua| through 40 % of its RMS: one per half cycle */
static void freq_sample(meas_app_t *a, float x)
{
    float rms = a->ch[CH_UA].rms_win, th = 0.4f * rms;
    a->f_time += 1.0f;
    if (rms < 100.0f) { /* about 36 V: no usable supply */
        a->f_count = 0;
        a->f_armed = 0;
    } else if (x > rms) {
        a->f_armed = 1;
    } else if (a->f_armed && x < th && a->f_prev > x) {
        float t = a->f_time - (th - x) / (a->f_prev - x);
        a->f_armed = 0;
        if (a->f_count == 0) a->f_first = t;
        a->f_last = t;
        a->f_count++;
    }
    a->f_prev = x;
}

static void freq_close(meas_app_t *a)
{
    a->freq_x100 = 0;
    if (a->f_count >= 5u) {
        float half = (a->f_last - a->f_first) / (float)(a->f_count - 1u);
        a->freq_x100 = sat_u16(100.0f * (float)MEAS_FS_HZ / (2.0f * half));
        a->f_first = a->f_last - a->f_time;
        a->f_last = a->f_first;
        a->f_count = 1;
    } else {
        a->f_first -= a->f_time;
        a->f_last -= a->f_time;
    }
    a->f_time = 0.0f;
}

static void close_fast(meas_app_t *a)
{
    int i;
    float m = 0.0f;
    for (i = 0; i < CH_COUNT; i++) rms_close_fast(&a->ch[i], a->n_fast);
    a->n_fast = 0;
    for (i = CH_IA; i <= CH_IC; i++)
        if (a->ch[i].rms_fast > m) m = a->ch[i].rms_fast;
    if (m > a->fast_max_win) a->fast_max_win = m;
    /* OVERCURRENT TRIP. amps() x 1000 is compared with rated current (0.1 A) x limit (%):
     * both sides are in the same unit. */
    /* Independent of the bus: two consecutive cycles above the limit */
    if (a->cfg_ok && a->skip_windows == 0 &&
        amps(a, m) * 1000.0f > (float)a->cfg.rated_i_x10 * (float)a->cfg.oc_pct) {
        if (a->oc_count < 255u) a->oc_count++;
        if (a->oc_count >= 2u) a->oc_trip = 1;
    } else {
        a->oc_count = 0;
    }
}

void meas_sample(meas_app_t *a, const float raw[CH_COUNT], uint32_t now)
{
    float rc = (float)a->cfg.rc_x10ms * 0.0001f * (float)MEAS_FS_HZ;
    uint32_t cycle = a->cfg.rated_freq == 60u ? 67u : MEAS_FS_HZ / 50u;
    int i;

    for (i = 0; i < CH_COUNT; i++) {
        float x = rms_add(&a->ch[i], raw[i], rc);
        if (raw[i] >= MEAS_CLIP_COUNTS) a->clip_now = 1;
        if (i == CH_UA) freq_sample(a, x);
    }
    if (++a->n_fast >= cycle) close_fast(a);
    if (++a->n_win >= MEAS_WINDOW) {
        for (i = 0; i < CH_COUNT; i++) rms_close_window(&a->ch[i], a->n_win);
        a->n_win = 0;
        freq_close(a);
        a->clip = a->clip_now;
        a->clip_now = 0;
        a->fast_max = a->fast_max_win;
        a->fast_max_win = 0.0f;
        a->window_ms = now;
        if (a->skip_windows) a->skip_windows--;
        a->window_ok = (uint8_t)(a->skip_windows == 0);
    }
}

void meas_tick(meas_app_t *a, const meas_in_t *in, uint32_t now)
{
    int fresh = a->link_seen && (uint32_t)(now - a->link_ms) <= MEAS_LINK_TIMEOUT_MS && a->ctrl_fresh;
    int st = a->ctrl_state;
    int active = fresh && (st == ST_STARTING || st == ST_RAMP_DONE || st == ST_RUNNING);

    a->in = *in;
    /* release the latch only after the control MCU has latched the fault itself */
    if (a->oc_trip && a->oc_count == 0 && fresh && st == ST_FAULT) a->oc_trip = 0;

    /* DO1, main contactor enable. EVERY condition must be true, otherwise the relay drops:
     * fresh link, valid settings, ADC working, board checked, no overcurrent, not too hot,
     * and the control board neither in fault nor still starting up. */
    a->out.healthy = (uint8_t)(fresh && a->cfg_ok && in->sensor_ok && in->hw_confirmed && !a->oc_trip &&
                               !in->overtemp && in->contactor != CONTACTOR_WELDED && st != ST_FAULT && st != ST_INIT);
    a->out.ramp_done = (uint8_t)(active && st == ST_RUNNING && a->out.healthy);
    /* DO3, fault relay: also set when the communication is lost */
    a->out.fault = (uint8_t)(!fresh || st == ST_FAULT || a->oc_trip || in->overtemp || !in->sensor_ok ||
                             in->contactor != CONTACTOR_OK);
    if (active || in->overtemp) {
        a->fan_on = 1;
        a->fan_ms = now;
    } else if (a->fan_on && (uint32_t)(now - a->fan_ms) > MEAS_FAN_RUNON_MS) {
        a->fan_on = 0;
    }
    a->out.fan = a->fan_on;
}

static void fill(const meas_app_t *a, uint32_t now, meas_data_t *m)
{
    int i;
    uint32_t age = now - a->window_ms;
    memset(m, 0, sizeof *m);
    m->cfg_rev = a->cfg.cfg_rev;
    m->fw = FSD_FW_VERSION;
    m->di = a->in.di;
    m->age_ms = (uint16_t)(age > 60000u ? 60000u : age);
    if (a->in.overtemp) m->flags |= MF_OVERTEMP;
    if (a->in.interlock_ok) m->flags |= MF_INTERLOCK;
    if (a->in.contactor != CONTACTOR_OK) m->flags |= MF_CONTACTOR;
    if (!a->in.sensor_ok) m->flags |= MF_SENSOR;
    if (!a->in.hw_confirmed) m->flags |= MF_UNCONFIRMED;
    if (a->oc_trip) m->flags |= MF_OC_TRIP;
    if (a->clip || a->clip_now) m->flags |= MF_CLIP;
    if (!a->cfg_ok || !a->window_ok || !a->in.sensor_ok) return; /* values stay zero and invalid */
    m->flags |= MF_VALID;
    for (i = 0; i < 3; i++) {
        m->i_x10[i] = sat_u16(10.0f * amps(a, a->ch[CH_IA + i].rms_win));
        m->u_x10[i] = sat_u16(10.0f * volts(a, a->ch[CH_UA + i].rms_win, KOHM_PHASE));
    }
    for (i = 0; i < 2; i++) m->uo_x10[i] = sat_u16(10.0f * volts(a, a->ch[CH_UAB + i].rms_win, KOHM_LINE));
    m->i_fast_x10 = sat_u16(10.0f * amps(a, a->fast_max));
    m->freq_x100 = a->freq_x100;
}

uint8_t meas_rx(meas_app_t *a, const proto_frame_t *f, uint32_t now, uint8_t *reply)
{
    uint8_t p[PROTO_MAX_PAYLOAD];
    meas_cfg_t c;
    meas_data_t m;

    if (f->dst != NODE_MEAS || f->src != NODE_HMI || f->type != MSG_MEAS_POLL) return 0;
    if (f->len != MEAS_CFG_LEN + 2u || !meas_cfg_get(f->payload, MEAS_CFG_LEN, &c)) return 0;
    a->link_seen = 1;
    a->link_ms = now;
    a->ctrl_state = f->payload[MEAS_CFG_LEN];
    a->ctrl_fresh = f->payload[MEAS_CFG_LEN + 1u];
    /* an HMI that has just restarted sends revision 0: keep the last good scaling */
    if (c.cfg_rev != 0 && c.cfg_rev != a->cfg.cfg_rev && c.rated_i_x10 && c.ct_x10 && c.oc_pct &&
        (c.rated_freq == 50u || c.rated_freq == 60u)) {
        a->cfg = c;
        a->cfg_ok = 1;
        a->window_ok = 0;
        a->skip_windows = 2; /* results so far used the old scaling */
        a->oc_count = 0;
    }
    fill(a, now, &m);
    return proto_build(reply, NODE_HMI, NODE_MEAS, MSG_MEAS_DATA, f->seq, p, meas_data_put(p, &m));
}
