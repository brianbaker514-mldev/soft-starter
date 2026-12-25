#include "ctrl_app.h"
#include "ramp.h"
#include <string.h>

#define CFG_LAYOUT 1u
#define CFG_BYTES (4u * P_COUNT + 18u)
#define THERMAL_TRIP 1.2656f    /* (1.125 In)^2, never trips below 112.5 % */
#define THERMAL_BOOT 0.6f       /* unknown history after reset: assume a warm motor */
#define THERMAL_START_MAX 0.7f  /* fraction of the trip level above which a start is refused */

/* ---- configuration ------------------------------------------------------- */

static uint16_t cfg_pack(const ctrl_config_t *c, uint8_t *b)
{
    uint8_t *p = b;
    int i;
    for (i = 0; i < P_COUNT; i++) p = put_u32(p, (uint32_t)c->value[i]);
    p = put_u32(p, c->set_mask);
    p = put_u32(p, c->starts);
    p = put_u32(p, c->run_minutes);
    p = put_u16(p, c->session);
    memcpy(p, c->last_fault, 4);
    return (uint16_t)(p + 4 - b);
}

static void cfg_unpack(ctrl_config_t *c, const uint8_t *p)
{
    int i;
    for (i = 0; i < P_COUNT; i++, p += 4) c->value[i] = (int32_t)get_u32(p);
    c->set_mask = get_u32(p);
    c->starts = get_u32(p + 4);
    c->run_minutes = get_u32(p + 8);
    c->session = get_u16(p + 12);
    memcpy(c->last_fault, p + 14, 4);
}

static int cfg_save(ctrl_app_t *a)
{
    uint8_t b[CFG_BYTES];
    int ok = nvm_save(a->nvm, CFG_LAYOUT, b, cfg_pack(&a->cfg, b));
    a->nvm_failed = (uint8_t)!ok;
    a->save_pending = 0;
    return ok;
}

static int commissioned(const ctrl_config_t *c)
{
    int i;
    for (i = 1; i < P_COUNT; i++)
        if ((g_param_info[i].flags & PF_REQUIRED) && !(c->set_mask & (1uL << i))) return 0;
    return 1;
}

/* Combinations that single-value limits cannot catch */
static int consistent(const ctrl_config_t *c)
{
    int i;
    for (i = 1; i < P_COUNT; i++)
        if (!param_in_range((uint8_t)i, c->value[i])) return 0;
    return c->value[P_INITIAL_ANGLE] > c->value[P_END_ANGLE] &&
           c->value[P_MAX_START] * 10 > c->value[P_RAMP_TIME] &&
           c->value[P_START_DONE] < c->value[P_OVERCURRENT];
}

static void meas_cfg(ctrl_app_t *a, meas_cfg_t *m, uint8_t *b)
{
    const int32_t *v = a->cfg.value;
    m->rated_i_x10 = (uint16_t)v[P_RATED_CURRENT];
    m->oc_pct = (uint16_t)v[P_OVERCURRENT];
    m->ct_x10 = (uint16_t)v[P_CT_RATIO];
    m->cal_i = (uint16_t)v[P_CAL_CURRENT];
    m->cal_u = (uint16_t)v[P_CAL_VOLTAGE];
    m->rc_x10ms = (uint16_t)v[P_FILTER_RC];
    m->rated_freq = (uint8_t)v[P_RATED_FREQ];
    /* The revision is a hash of the content, so data scaled with other settings
     * can never look current, not even across resets. */
    m->cfg_rev = 0;
    meas_cfg_put(b, m);
    m->cfg_rev = proto_crc16(b, MEAS_CFG_LEN);
    if (m->cfg_rev == 0) m->cfg_rev = 1;
    meas_cfg_put(b, m);
}

static void refresh_rev(ctrl_app_t *a)
{
    uint8_t b[MEAS_CFG_LEN];
    meas_cfg_t m;
    meas_cfg(a, &m, b);
    a->cfg_rev = m.cfg_rev;
}

/* ---- helpers ------------------------------------------------------------- */

int ctrl_is_active(const ctrl_app_t *a)
{
    return a->state == ST_STARTING || a->state == ST_RAMP_DONE || a->state == ST_RUNNING;
}

static void set_state(ctrl_app_t *a, uint8_t s, uint32_t now)
{
    a->state = s;
    a->state_ms = now;
}

static void gates_off(ctrl_app_t *a)
{
    a->gate.enable = 0;
    a->gate.full = 0;
}

/* FAULT: gates off at once, then store the fault. The state FAULT is only left by a
 * reset from the operator, never automatically. */
static void trip(ctrl_app_t *a, uint8_t fault, uint32_t now)
{
    gates_off(a);
    a->fault = fault;
    a->restart_active = 1;
    a->restart_from_ms = now;
    memmove(a->cfg.last_fault + 1, a->cfg.last_fault, 3);
    a->cfg.last_fault[0] = fault;
    a->save_pending = 1;
    set_state(a, ST_FAULT, now);
}

/* 1 when cond has been continuously true for hold_ms */
static int held(ctrl_app_t *a, int id, int cond, uint32_t hold_ms, uint32_t now)
{
    if (!cond) {
        a->timer_on[id] = 0;
        return 0;
    }
    if (!a->timer_on[id]) {
        a->timer_on[id] = 1;
        a->timer[id] = now;
    }
    return (uint32_t)(now - a->timer[id]) >= hold_ms;
}

static int meas_ok(const ctrl_app_t *a, uint32_t now)
{
    return a->meas_seen && (uint32_t)(now - a->meas_ms) <= CTRL_MEAS_MAX_AGE_MS &&
           (a->meas.flags & MF_VALID) && a->meas.cfg_rev == a->cfg_rev;
}

static void i_minmax(const ctrl_app_t *a, uint32_t *lo, uint32_t *hi)
{
    int i;
    *lo = *hi = a->meas.i_x10[0];
    for (i = 1; i < 3; i++) {
        if (a->meas.i_x10[i] < *lo) *lo = a->meas.i_x10[i];
        if (a->meas.i_x10[i] > *hi) *hi = a->meas.i_x10[i];
    }
}

static uint32_t pct_in(const ctrl_app_t *a, uint32_t i_x10)
{
    return i_x10 * 100u / (uint32_t)a->cfg.value[P_RATED_CURRENT];
}

/* Lowest and highest supply phase voltage in % of rated */
static void u_minmax(const ctrl_app_t *a, uint32_t *lo, uint32_t *hi)
{
    uint32_t rated = (uint32_t)a->cfg.value[P_RATED_VOLTAGE] * 57735u / 10000u; /* 0.1 V, phase */
    int i;
    *lo = 0xFFFFu;
    *hi = 0;
    for (i = 0; i < 3; i++) {
        uint32_t p = a->meas.u_x10[i] * 100u / rated;
        if (p < *lo) *lo = p;
        if (p > *hi) *hi = p;
    }
}

static int freq_bad(const ctrl_app_t *a)
{
    int32_t rated = a->cfg.value[P_RATED_FREQ] * 100;
    int32_t d = (int32_t)a->freq_x100 - rated;
    return d > rated / 20 || d < -rated / 20;
}

/* ---- permissives and protection ------------------------------------------ */

/* START CONDITIONS. Each INH_xxx bit is one reason to refuse a start; the display shows
 * them. A start is possible only when the result is 0. */
static uint16_t eval_inhibit(ctrl_app_t *a, const ctrl_in_t *in, uint32_t now)
{
    uint16_t r = 0;
    const int32_t *v = a->cfg.value;
    int scr;

    if (!commissioned(&a->cfg)) r |= INH_NOT_COMMISSIONED;
    if (!consistent(&a->cfg) || a->nvm_failed) r |= INH_CONFIG;
    if (!in->hw_confirmed) r |= INH_HW_UNCONFIRMED;
    if (!in->sync_valid) {
        r |= INH_SYNC;
    } else {
        if (v[P_SEQ_CHECK] && in->seq != 1) r |= INH_PHASE_SEQ;
        if (freq_bad(a)) r |= INH_FREQUENCY;
    }
    if (!a->poll_seen || (uint32_t)(now - a->poll_ms) > CTRL_COMM_TIMEOUT_MS) r |= INH_COMM;
    if (a->meas_seen && (a->meas.flags & MF_UNCONFIRMED)) r |= INH_HW_UNCONFIRMED;
    if (!meas_ok(a, now)) {
        r |= INH_MEAS;
    } else {
        uint32_t lo, hi;
        u_minmax(a, &lo, &hi);
        if (lo < (uint32_t)v[P_UNDERVOLT] || hi > (uint32_t)v[P_OVERVOLT]) r |= INH_VOLTAGE;
        if (a->meas.flags & (MF_SENSOR | MF_CLIP | MF_OC_TRIP)) r |= INH_MEAS;
        if (a->meas.flags & MF_OVERTEMP) r |= INH_OVERTEMP;
        if (a->meas.flags & MF_CONTACTOR) r |= INH_CONTACTOR;
        if (v[P_INTERLOCK] && !(a->meas.flags & MF_INTERLOCK)) r |= INH_INTERLOCK;
    }
    /* With gates off each SCR pair must block mains voltage. If none is seen the
     * pair is shorted or the motor is not connected. */
    scr = v[P_SCR_CHECK] && in->sync_valid && !ctrl_is_active(a) &&
          (in->blocking_pct[0] < 5u || in->blocking_pct[1] < 5u || in->blocking_pct[2] < 5u);
    if (held(a, TM_SCR, scr, 300u, now)) r |= INH_SCR;
    if (a->thermal > THERMAL_TRIP * THERMAL_START_MAX) r |= INH_THERMAL;
    if (a->restart_active) r |= INH_RESTART;
    if (in->hw_trip) r |= INH_HW_TRIP;
    return r;
}

/* Conditions that end a start or run. Returns the fault, or FLT_NONE. */
static uint8_t eval_active(ctrl_app_t *a, const ctrl_in_t *in, uint32_t now)
{
    const int32_t *v = a->cfg.value;
    uint32_t lo, hi, ulo, uhi, pct;

    if (in->hw_trip) return FLT_HW_TRIP; /* the timer has already switched the gates off */
    if (!in->sync_valid) return FLT_SYNC_LOSS;
    if (v[P_SEQ_CHECK] && in->seq != 1) return FLT_PHASE_SEQ;
    if ((uint32_t)(now - a->poll_ms) > CTRL_COMM_TIMEOUT_MS) return FLT_COMM_LOST;
    if (a->meas_seen && (a->meas.flags & MF_OC_TRIP)) return FLT_OVERCURRENT;
    if (a->meas_seen && (a->meas.flags & MF_SENSOR)) return FLT_SENSOR;
    if (!meas_ok(a, now)) return FLT_MEAS_LOST;
    if (a->meas.flags & MF_OVERTEMP) return FLT_OVERTEMP;
    if (a->meas.flags & MF_CONTACTOR) return FLT_CONTACTOR;
    if (v[P_INTERLOCK] && !(a->meas.flags & MF_INTERLOCK)) return FLT_INTERLOCK;
    /* held(..., time, now): the condition must last this many ms before it trips */
    if (held(a, TM_FREQ, freq_bad(a), 200u, now)) return FLT_FREQUENCY;

    i_minmax(a, &lo, &hi);
    pct = pct_in(a, hi);
    if (held(a, TM_OC, pct > (uint32_t)v[P_OVERCURRENT], 50u, now)) return FLT_OVERCURRENT;
    /* a clipped input means the true current is unknown and above range */
    if (held(a, TM_CLIP, (a->meas.flags & MF_CLIP) != 0, 150u, now)) return FLT_SENSOR;
    if (a->thermal >= THERMAL_TRIP) return FLT_OVERLOAD;

    u_minmax(a, &ulo, &uhi);
    if (held(a, TM_OVERVOLT, uhi > (uint32_t)v[P_OVERVOLT], 200u, now)) return FLT_OVERVOLT;
    if (held(a, TM_UNDERVOLT, ulo < (uint32_t)v[P_UNDERVOLT], 500u, now))
        return ulo < 50u && uhi > 70u ? FLT_PHASE_LOSS : FLT_UNDERVOLT;
    if (held(a, TM_UNBAL, pct >= 20u && (hi - lo) * 100u > hi * (uint32_t)v[P_UNBALANCE], 1000u, now))
        return pct_in(a, lo) < 5u ? FLT_PHASE_LOSS : FLT_UNBALANCE;

    if (a->state != ST_STARTING && held(a, TM_NOCUR, pct < 5u, 1000u, now)) return FLT_NO_CURRENT;
    if (a->state != ST_RUNNING && (uint32_t)(now - a->start_ms) >= (uint32_t)v[P_MAX_START] * 1000u)
        return FLT_START_TIMEOUT;
    return FLT_NONE;
}

/* First-order I2t model, trip time = class at 7.2 x In from cold */
static void thermal_step(ctrl_app_t *a, float dt_s, uint32_t now)
{
    float target = 0.0f;
    float tau = 40.0f * (float)a->cfg.value[P_OVERLOAD_CLASS];
    if (meas_ok(a, now)) {
        uint32_t lo, hi;
        float r;
        i_minmax(a, &lo, &hi);
        r = (float)hi / (float)a->cfg.value[P_RATED_CURRENT];
        target = r * r;
    } else if (ctrl_is_active(a)) {
        return; /* unknown current: hold, the lost-measurement fault acts first */
    }
    a->thermal += (target - a->thermal) * dt_s / tau;
}

/* ---- state machine -------------------------------------------------------- */

void ctrl_init(ctrl_app_t *a, const nvm_dev_t *nvm, uint8_t reset_cause, uint32_t now)
{
    uint8_t b[CFG_BYTES];
    int i, ok;

    memset(a, 0, sizeof *a);
    a->nvm = nvm;
    a->reset_cause = reset_cause;
    a->boot_ms = a->state_ms = a->tick_ms = now;
    ok = nvm_load(nvm, CFG_LAYOUT, b, CFG_BYTES);
    if (ok) {
        cfg_unpack(&a->cfg, b);
        for (i = 1; i < P_COUNT; i++) ok &= param_in_range((uint8_t)i, a->cfg.value[i]);
    }
    if (!ok) { /* blank, corrupted or incompatible: editor defaults, not commissioned */
        memset(&a->cfg, 0, sizeof a->cfg);
        for (i = 0; i < P_COUNT; i++) a->cfg.value[i] = g_param_info[i].def;
    }
    a->cfg.session++;
    cfg_save(a);
    refresh_rev(a);
    a->thermal = THERMAL_BOOT * THERMAL_TRIP;
    a->gate.alpha_x10 = (uint16_t)(a->cfg.value[P_INITIAL_ANGLE] * 10);
    a->restart_active = 1; /* the time since the last start is unknown */
    a->restart_from_ms = now;
}

static void active_step(ctrl_app_t *a, const ctrl_in_t *in, uint32_t now)
{
    const int32_t *v = a->cfg.value;
    uint32_t t = now - a->start_ms, lo, hi;
    uint8_t f = eval_active(a, in, now);

    /* SAFETY: protection is checked first, before any new firing angle is set */
    if (f != FLT_NONE) {
        trip(a, f, now);
        return;
    }
    if (a->state == ST_STARTING) {
        uint32_t ramp_ms = (uint32_t)v[P_RAMP_TIME] * 100u;
        a->gate.alpha_x10 = ramp_angle_x10((uint16_t)(v[P_INITIAL_ANGLE] * 10), (uint16_t)(v[P_END_ANGLE] * 10),
                                           ramp_ms, (uint8_t)v[P_RAMP_PROFILE], t);
        if (t >= ramp_ms) set_state(a, ST_RAMP_DONE, now);
    } else if (a->state == ST_RAMP_DONE) {
        i_minmax(a, &lo, &hi);
        hi = pct_in(a, hi);
        /* Full voltage reached. When the current has fallen below the "start done" limit for
         * 0.5 s the motor is up to speed: switch to full conduction. */
        if (held(a, TM_DONE, hi >= 5u && hi < (uint32_t)v[P_START_DONE], 500u, now)) {
            a->gate.full = 1;
            a->run_ms = 0;
            set_state(a, ST_RUNNING, now);
        }
    }
    a->gate.enable = 1;
}

void ctrl_tick(ctrl_app_t *a, const ctrl_in_t *in, uint32_t now)
{
    uint32_t dt = now - a->tick_ms;

    a->freq_x100 = in->sync_valid && in->period_us ? (uint16_t)(100000000uL / in->period_us) : 0;
    if (ctrl_is_active(a)) active_step(a, in, now); /* every call: fastest fault reaction */
    if (!ctrl_is_active(a)) gates_off(a);

    if (dt < 10u) return;
    a->tick_ms = now;
    if (dt > 100u) dt = 100u;
    thermal_step(a, (float)dt * 0.001f, now);
    if (a->state == ST_RUNNING) {
        a->run_ms += dt;
        if (a->run_ms >= 60000u) {
            a->run_ms -= 60000u;
            a->cfg.run_minutes++;
        }
    }
    if (a->restart_active && (uint32_t)(now - a->restart_from_ms) >= (uint32_t)a->cfg.value[P_RESTART_DELAY] * 1000u)
        a->restart_active = 0;
    a->inhibit = eval_inhibit(a, in, now);

    if (!ctrl_is_active(a) && a->state != ST_INIT) {
        uint32_t lo = 0, hi = 0;
        int leak;
        if (meas_ok(a, now)) i_minmax(a, &lo, &hi);
        leak = pct_in(a, hi) > 10u;
        /* current with the gates off: a shorted SCR. Pulse suppression cannot stop
         * it; the measurement MCU opens the contactor permissive on any fault. */
        if (a->state != ST_FAULT && a->meas_seen && (a->meas.flags & MF_OC_TRIP))
            trip(a, FLT_OVERCURRENT, now); /* the trip latch over there clears once it sees ST_FAULT */
        else if (held(a, TM_LEAK, leak, a->state == ST_STOPPING ? 3000u : 1000u, now) && a->state != ST_FAULT)
            trip(a, FLT_SCR_SHORT, now);
        else if (a->state == ST_STOPPING && !leak && (uint32_t)(now - a->state_ms) >= 1000u) {
            a->save_pending = 1;
            set_state(a, ST_INHIBITED, now);
        }
    }
    if (a->state == ST_INIT && (uint32_t)(now - a->boot_ms) >= 500u) set_state(a, ST_INHIBITED, now);
    if (a->state == ST_INHIBITED && a->inhibit == 0) set_state(a, ST_READY, now);
    if (a->state == ST_READY && a->inhibit != 0) set_state(a, ST_INHIBITED, now);

    /* flash erase stalls the CPU: only with the gates off */
    if (a->save_pending && !ctrl_is_active(a) && (uint32_t)(now - a->state_ms) >= 100u) cfg_save(a);
}

/* ---- bus slave ------------------------------------------------------------ */

static void do_stop(ctrl_app_t *a, uint32_t now)
{
    a->stop_seen = 1;
    a->stop_ms = now;
    if (!ctrl_is_active(a)) return;
    gates_off(a);
    a->restart_active = 1;
    a->restart_from_ms = now;
    set_state(a, ST_STOPPING, now);
}

static uint8_t do_start(ctrl_app_t *a, uint16_t session, uint32_t echo, uint32_t now)
{
    /* SAFETY: refuses a start that is old or was meant for the time before a reset, and any
     * start within 0.5 s after STOP */
    if (session != a->cfg.session || (uint32_t)(now - echo) > CTRL_START_ECHO_MS) return RES_STALE;
    if (a->stop_seen && (uint32_t)(now - a->stop_ms) < 500u) return RES_BAD_STATE;
    if (a->state == ST_INHIBITED) return RES_INHIBITED;
    if (a->state != ST_READY) return RES_BAD_STATE;
    if (a->inhibit) return RES_INHIBITED;
    memset(a->timer_on, 0, sizeof a->timer_on);
    a->cfg.starts++;
    a->start_ms = now;
    a->gate.alpha_x10 = (uint16_t)(a->cfg.value[P_INITIAL_ANGLE] * 10);
    a->gate.full = 0;
    set_state(a, ST_STARTING, now); /* gates follow on the next tick, after its checks */
    return RES_OK;
}

static uint16_t cause_of(uint8_t fault)
{
    switch (fault) {
    case FLT_SYNC_LOSS: return INH_SYNC;
    case FLT_PHASE_SEQ: return INH_PHASE_SEQ;
    case FLT_FREQUENCY: return INH_FREQUENCY;
    case FLT_MEAS_LOST:
    case FLT_SENSOR:
    case FLT_OVERCURRENT: return INH_MEAS;
    case FLT_OVERLOAD: return INH_THERMAL;
    case FLT_PHASE_LOSS:
    case FLT_OVERVOLT:
    case FLT_UNDERVOLT: return INH_VOLTAGE;
    case FLT_OVERTEMP: return INH_OVERTEMP;
    case FLT_INTERLOCK: return INH_INTERLOCK;
    case FLT_SCR_SHORT: return INH_SCR | INH_MEAS;
    case FLT_CONTACTOR: return INH_CONTACTOR;
    case FLT_HW_TRIP: return INH_HW_TRIP;
    default: return 0;
    }
}

static uint8_t do_reset(ctrl_app_t *a, uint16_t session, uint32_t echo, uint32_t now)
{
    if (session != a->cfg.session || (uint32_t)(now - echo) > CTRL_START_ECHO_MS) return RES_STALE;
    if (a->state != ST_FAULT) return RES_BAD_STATE;
    if ((a->inhibit & cause_of(a->fault)) || a->timer_on[TM_LEAK]) return RES_INHIBITED;
    a->fault = FLT_NONE;
    set_state(a, ST_INHIBITED, now);
    return RES_OK;
}

static uint8_t param_set(ctrl_app_t *a, uint8_t id, int32_t v, uint16_t code)
{
    int32_t old;
    uint32_t old_mask = a->cfg.set_mask;
    if (id == P_NONE || id >= P_COUNT) return RES_BAD_ID;
    if (a->state != ST_READY && a->state != ST_INHIBITED && a->state != ST_FAULT) return RES_BAD_STATE;
    if ((g_param_info[id].flags & PF_PROTECTED) && (int32_t)code != a->cfg.value[P_ACCESS_CODE]) return RES_ACCESS;
    if (!param_in_range(id, v)) return RES_RANGE;
    old = a->cfg.value[id];
    a->cfg.value[id] = v;
    a->cfg.set_mask |= 1uL << id;
    if (!cfg_save(a)) {
        a->cfg.value[id] = old;
        a->cfg.set_mask = old_mask;
        return RES_NVM;
    }
    refresh_rev(a);
    /* the permissives are re-evaluated before any start with the new value */
    if (a->state == ST_READY) a->state = ST_INHIBITED;
    return RES_OK;
}

static uint8_t reply_param(const ctrl_app_t *a, uint8_t id, uint8_t result, uint8_t *p)
{
    param_value_t v;
    memset(&v, 0, sizeof v);
    v.id = id;
    v.result = result;
    if (id == P_NONE || id >= P_COUNT) {
        v.result = RES_BAD_ID;
    } else {
        v.is_set = (uint8_t)((a->cfg.set_mask >> id) & 1u);
        v.value = (g_param_info[id].flags & PF_SECRET) ? 0 : a->cfg.value[id];
        v.min = g_param_info[id].min;
        v.max = g_param_info[id].max;
    }
    return param_value_put(p, &v);
}

static uint8_t reply_status(const ctrl_app_t *a, uint32_t now, uint8_t *p)
{
    ctrl_status_t s;
    uint32_t th = (uint32_t)(a->thermal * 100.0f / THERMAL_TRIP);
    memset(&s, 0, sizeof s);
    s.tick = now;
    s.session = a->cfg.session;
    s.state = a->state;
    s.fault = a->fault;
    s.inhibit = a->inhibit;
    s.alpha_x10 = a->gate.alpha_x10;
    if (a->state == ST_STARTING) {
        uint32_t pr = (now - a->start_ms) / (uint32_t)a->cfg.value[P_RAMP_TIME];
        s.progress = (uint8_t)(pr > 100u ? 100u : pr);
    } else if (ctrl_is_active(a)) {
        s.progress = 100;
    }
    s.thermal = (uint8_t)(th > 255u ? 255u : th);
    if (commissioned(&a->cfg)) s.flags |= CF_COMMISSIONED;
    if (a->freq_x100) s.flags |= CF_SYNC_OK;
    if (a->freq_x100 && !(a->inhibit & INH_PHASE_SEQ)) s.flags |= CF_SEQ_ABC;
    if (a->gate.enable) s.flags |= CF_GATE_ON;
    if (a->nvm_failed) s.flags |= CF_NVM_FAILED;
    s.reset_cause = a->reset_cause;
    s.freq_x100 = a->freq_x100;
    s.cfg_rev = a->cfg_rev;
    s.fw = FSD_FW_VERSION;
    s.starts = a->cfg.starts;
    s.run_minutes = a->cfg.run_minutes;
    memcpy(s.last_fault, a->cfg.last_fault, 4);
    if (a->restart_active) {
        uint32_t left = (uint32_t)a->cfg.value[P_RESTART_DELAY] - (now - a->restart_from_ms) / 1000u;
        s.restart_s = (uint16_t)(left > 3600u ? 0u : left);
    }
    return ctrl_status_put(p, &s);
}

uint8_t ctrl_rx(ctrl_app_t *a, const proto_frame_t *f, uint32_t now, uint8_t *reply)
{
    uint8_t p[PROTO_MAX_PAYLOAD];
    uint8_t len = 0, type = 0, once = 0;
    uint16_t crc = 0;

    if (f->dst != NODE_CTRL || f->src != NODE_HMI) return 0;
    if (f->type == MSG_CTRL_CMD || f->type == MSG_PARAM_SET) {
        /* a retransmission gets the stored answer, it is never executed twice */
        once = 1;
        crc = proto_crc16(f->payload, f->len);
        if (a->dup_len && f->seq == a->dup_seq && f->type == a->dup_type && crc == a->dup_crc &&
            (uint32_t)(now - a->dup_ms) < 1000u) {
            memcpy(reply, a->dup_reply, a->dup_len);
            return a->dup_len;
        }
    }

    switch (f->type) {
    case MSG_CTRL_POLL:
        if (f->len != 3u && f->len != 3u + MEAS_DATA_LEN) return 0;
        a->poll_seen = 1;
        a->poll_ms = now;
        if (f->payload[0] & POLL_STOP) do_stop(a, now);
        if (f->len > 3u) {
            meas_data_t m;
            uint32_t age = get_u16(f->payload + 1);
            if (age != AGE_INVALID && meas_data_get(f->payload + 3, MEAS_DATA_LEN, &m)) {
                age += m.age_ms;
                /* keep only data that is newer than what we already have */
                if (!a->meas_seen || (int32_t)((now - age) - a->meas_ms) >= -5) {
                    a->meas = m;
                    a->meas_ms = now - age;
                    a->meas_seen = 1;
                }
            }
        }
        type = MSG_CTRL_STATUS;
        len = reply_status(a, now, p);
        break;
    case MSG_CTRL_CMD:
        if (f->len != 7u) return 0;
        type = MSG_CTRL_ACK;
        p[0] = f->payload[0];
        if (f->payload[0] == CMD_START)
            p[1] = do_start(a, get_u16(f->payload + 1), get_u32(f->payload + 3), now);
        else if (f->payload[0] == CMD_FAULT_RESET)
            p[1] = do_reset(a, get_u16(f->payload + 1), get_u32(f->payload + 3), now);
        else
            p[1] = RES_BAD_ID;
        len = 2;
        break;
    case MSG_PARAM_GET:
        if (f->len != 1u) return 0;
        type = MSG_PARAM_VALUE;
        len = reply_param(a, f->payload[0], RES_OK, p);
        break;
    case MSG_PARAM_SET:
        if (f->len != 7u) return 0;
        type = MSG_PARAM_VALUE;
        len = reply_param(a, f->payload[0],
                          param_set(a, f->payload[0], (int32_t)get_u32(f->payload + 1), get_u16(f->payload + 5)), p);
        break;
    case MSG_MEAS_CFG_GET: {
        meas_cfg_t m;
        type = MSG_MEAS_CFG;
        meas_cfg(a, &m, p);
        len = MEAS_CFG_LEN;
        break;
    }
    default:
        return 0;
    }
    len = proto_build(reply, NODE_HMI, NODE_CTRL, type, f->seq, p, len);
    if (once) {
        a->dup_seq = f->seq;
        a->dup_type = f->type;
        a->dup_crc = crc;
        a->dup_ms = now;
        a->dup_len = len;
        memcpy(a->dup_reply, reply, len);
    }
    return len;
}
