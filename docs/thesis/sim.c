/* Software-in-the-loop simulation for the technical thesis.
 *
 * The firmware modules phase_sync, gate_sched, ramp, ctrl_app, meas_app and hmi_link are the
 * unchanged sources of the product. This file replaces the board (timers, ADC, UART) and adds
 * the plant: ideal supply, three antiparallel SCR pairs, induction motor, analogue front end.
 * Step 1 us. The plant is a MODEL with assumed motor data. It is not a measurement.
 *
 * Usage: sim key=value ...   (see the table in main) */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "ctrl_app.h"
#include "gate_sched.h"
#include "hmi_link.h"
#include "meas_app.h"

#define PI 3.14159265358979323846
#define DT 1e-6

/* ---- arguments ---- */
static double mode = 0;            /* 0 = firmware start, 1 = direct on line, 2 = fixed angle on R-L load */
static double vll = 400, hz = 50, init_a = 120, end_a = 10, ramp = 10, prof = 0, tend = 16;
static double J = 2.0, load = 1.0, quad = 1; /* load torque / rated torque, 1 = square law */
static double alpha = 90, Rl = 1, Ll = 0, opto = 5, cap = 0, oc = 450, lat = 0;
static double fault = 0, tf = 1e9, raw0 = 1e9, raw1 = 1e9, done = 110, thbase = 0;
static double goff = 0; /* delay of the gate drive when switching off, us */
static const char *out = "sim";
/* illustrative 4-pole 40 kW machine, star equivalent */
static double Rs = 0.100, Rr = 0.070, Lls = 0.75e-3, Llr = 0.75e-3, Lm = 25e-3, pp = 2, Tn = 261, Tf = 6;

/* ---- firmware ---- */
static ctrl_app_t ctrl;
static meas_app_t meas;
static hmi_link_t lnk;
static proto_parser_t rxc, rxm, rxh;
static phase_sync_t sy;
static gate_sched_t gs;
static ctrl_in_t cin;
static meas_in_t mi;
static int running, gate[3], cmd[3]; /* cmd = CPU pin, gate = behind the gate drive */
static long tgate[3] = {-1000000, -1000000, -1000000};
static uint32_t ms;
static uint8_t flash[NVM_PAGES * NVM_PAGE_SIZE];
static int er(uint32_t p) { memset(flash + p * NVM_PAGE_SIZE, 0xFF, NVM_PAGE_SIZE); return 0; }
static int wr(uint32_t o, uint16_t v) { put_u16(flash + o, v); return 0; }
static const nvm_dev_t nvm = {flash, er, wr};

typedef struct { uint8_t b[PROTO_MAX_FRAME]; int n; double end; } tx_t;
static tx_t ln[2];
static double now_s;
static int cut;
static void put(int w, const uint8_t *b, int n) { memcpy(ln[w].b, b, (size_t)n); ln[w].n = n; ln[w].end = now_s + n * 10.0 / 57600; }
static void bus(void)
{
    uint8_t o[PROTO_MAX_FRAME];
    proto_frame_t f;
    int i, n;
    if (ln[1].n && now_s >= ln[1].end) { n = ln[1].n; ln[1].n = 0; for (i = 0; i < n; i++) if (proto_feed(&rxh, ln[1].b[i], ms, &f)) link_rx(&lnk, &f, ms); }
    if (ln[0].n && now_s >= ln[0].end) {
        n = ln[0].n; ln[0].n = 0;
        for (i = 0; i < n; i++) {
            int k;
            if (proto_feed(&rxc, ln[0].b[i], ms, &f) && (k = ctrl_rx(&ctrl, &f, ms, o)) > 0) put(1, o, k);
            if (!cut && proto_feed(&rxm, ln[0].b[i], ms, &f) && (k = meas_rx(&meas, &f, ms, o)) > 0) put(1, o, k);
        }
    }
    if (!ln[0].n && (n = link_tick(&lnk, ms, o)) > 0) put(0, o, n);
}

/* ---- plant ---- */
static double i3[3], psa, psb, wm, vs[3], vt[3], vn, te, vscr[3];
static int on3[3], open_phase = -1, contactor = 1, short_mask = 0;

static void plant(double t)
{
    double Lr = Llr + Lm, Ls = Lls + Lm, R, L, e[3] = {0, 0, 0}, di[3] = {0, 0, 0}, m = 0, ia, ib;
    int k, n = 0;
    for (k = 0; k < 3; k++) vs[k] = k == open_phase ? 0 : vll * sqrt(2.0 / 3) * sin(2 * PI * (hz * t - k / 3.0));
    if (mode == 2) {
        R = Rl; L = Ll > 2e-5 ? Ll : 2e-5; /* 20 uH keeps "resistive" solvable */
    } else {
        double Tr = Lr / Rr, kr = Lm / Lr, w = pp * wm, ea, eb;
        R = Rs + kr * Lm / Tr; L = Ls - Lm * kr;
        ea = kr * (-psa / Tr - w * psb); eb = kr * (-psb / Tr + w * psa);
        e[0] = ea; e[1] = -0.5 * ea + 0.8660254 * eb; e[2] = -0.5 * ea - 0.8660254 * eb;
        ia = i3[0]; ib = (i3[1] - i3[2]) / sqrt(3);
        te = 1.5 * pp * kr * (psa * ib - psb * ia);
        psa += DT * (Lm / Tr * ia - psa / Tr - w * psb);
        psb += DT * (Lm / Tr * ib - psb / Tr + w * psa);
        {
            double r = wm / (2 * PI * hz / pp), tl = load * Tn * (quad ? r * r : 1) + Tf;
            if (wm <= 0 && te < tl) wm = 0; else wm += DT * (te - tl) / J;
            if (wm < 0) wm = 0;
        }
    }
    for (k = 0; k < 3; k++) {
        on3[k] = contactor && k != open_phase && (gate[k] || i3[k] != 0 || (short_mask >> k & 1));
        n += on3[k];
    }
    /* one closed switch carries no current, but it ties its terminal to the mains */
    if (n < 2) { for (k = 0; k < 3; k++) { i3[k] = 0; if (!n) on3[k] = 0; } }
    for (k = 0; k < 3; k++) if (on3[k] || !n) m += (vs[k] - e[k]) / (n ? n : 3);
    vn = m;
    for (k = 0; k < 3; k++) {
        if (on3[k]) {
            double d;
            di[k] = (vs[k] - vn - e[k] - R * i3[k]) / L;
            d = i3[k] + DT * di[k];
            if (!gate[k] && !(short_mask >> k & 1) && i3[k] * d <= 0) d = 0; /* natural commutation */
            i3[k] = d; vt[k] = vs[k]; vscr[k] = 0;
        } else {
            i3[k] = 0; vt[k] = vn + e[k]; vscr[k] = vs[k] - vt[k];
        }
    }
    { /* keep the sum at zero after a phase has been switched off */
        double s = i3[0] + i3[1] + i3[2]; int c = 0;
        for (k = 0; k < 3; k++) c += i3[k] != 0;
        if (c > 1) { for (k = 0; k < 3; k++) if (i3[k] != 0) i3[k] -= s / c; } else for (k = 0; k < 3; k++) i3[k] = 0;
    }
}

static double fold(double a) { a = fmod(a, 360); return a < 0 ? a + 360 : a; }

int main(int argc, char **argv)
{
    static const struct { const char *n; double *v; } A[] = {{"mode", &mode}, {"vll", &vll}, {"hz", &hz}, {"init", &init_a}, {"end", &end_a}, {"ramp", &ramp},
        {"prof", &prof}, {"tend", &tend}, {"J", &J}, {"load", &load}, {"quad", &quad}, {"alpha", &alpha}, {"R", &Rl}, {"L", &Ll}, {"opto", &opto}, {"cap", &cap},
        {"oc", &oc}, {"lat", &lat}, {"fault", &fault}, {"tf", &tf}, {"raw0", &raw0}, {"raw1", &raw1}, {"done", &done}, {"thermal", &thbase}, {"goff", &goff}};
    int i, k, lvl[3] = {0, 0, 0}, begun = 0, started = 0, acc = 0, sub = 0, stopped = 0;
    long n, nend, t0 = -1;
    double vrc[CH_COUNT] = {0}, av[CH_COUNT] = {0}, sq[3] = {0}, sv = 0, st = 0, tp = 0, ipk = 0, blk[3] = {0};
    double Ipk = 0, Tpk = 0, tup = -1, heat = 0, irmsmax = 0, tstop = 0, toff = -1, tzero = -1;
    uint8_t lastst = 255;
    char fn[256];
    FILE *fc, *fr;
    for (i = 1; i < argc; i++) {
        char *q = strchr(argv[i], '=');
        if (!q) return 2;
        *q = 0;
        if (!strcmp(argv[i], "out")) { out = q + 1; continue; }
        for (k = 0; k < (int)(sizeof A / sizeof A[0]) && strcmp(A[k].n, argv[i]); k++) {}
        if (k == (int)(sizeof A / sizeof A[0])) { fprintf(stderr, "unknown %s\n", argv[i]); return 2; }
        *A[k].v = atof(q + 1);
    }
    snprintf(fn, sizeof fn, "%s.csv", out); fc = fopen(fn, "w");
    snprintf(fn, sizeof fn, "%s_raw.csv", out); fr = fopen(fn, "w");
    if (!fc || !fr) return 3;
    fprintf(fc, "t,speed,ia,ib,ic,imeas,te,tepk,vm,alpha,state,thermal,fault\n");
    fprintf(fr, "t,va,ia,ib,ic,vta,vab,te,ga,gb,gc,vsa,vb,vc\n");
    ps_init(&sy);
    memset(flash, 0xFF, sizeof flash);
    meas_init(&meas); link_init(&lnk); ctrl_init(&ctrl, &nvm, RST_POR, 0);
    ctrl.cfg.value[P_RATED_VOLTAGE] = (int)vll; ctrl.cfg.value[P_INITIAL_ANGLE] = (int)init_a; ctrl.cfg.value[P_END_ANGLE] = (int)end_a;
    ctrl.cfg.value[P_RAMP_TIME] = (int)(ramp * 10 + 0.5); ctrl.cfg.value[P_RAMP_PROFILE] = (int)prof; ctrl.cfg.value[P_OVERCURRENT] = (int)oc;
    ctrl.cfg.value[P_START_DONE] = (int)done; ctrl.cfg.value[P_RATED_FREQ] = (int)hz; ctrl.cfg.value[P_MAX_START] = 60;
    ctrl.cfg.set_mask = 0xFFFFFFFFu;
    { proto_frame_t f; uint8_t r[PROTO_MAX_FRAME]; /* a parameter write refreshes the scaling revision */
      uint8_t p[7], b[PROTO_MAX_FRAME]; int l; proto_parser_t q; proto_parser_init(&q);
      p[0] = P_RATED_CURRENT; put_u32(p + 1, 738); put_u16(p + 5, 0); l = proto_build(b, NODE_CTRL, NODE_HMI, MSG_PARAM_SET, 9, p, 7);
      ctrl.state = ST_INHIBITED;
      for (i = 0; i < l; i++) if (proto_feed(&q, b[i], 0, &f)) ctrl_rx(&ctrl, &f, 0, r); }
    ctrl.restart_active = 0; ctrl.thermal = (float)thbase;
    cin.hw_confirmed = 1; mi.interlock_ok = mi.sensor_ok = mi.hw_confirmed = 1;
    if (mode == 1) { gate[0] = gate[1] = gate[2] = 1; }
    if (mode == 2) { gs_set(&gs, (uint16_t)(alpha * 10 + 0.5), 0); }
    nend = (long)(tend * 1e6);
    for (n = 0; n < nend; n++) {
        double t = n * DT, ts = t0 >= 0 ? (n - t0) * DT : mode ? t : -1;
        uint16_t us = (uint16_t)n;
        now_s = t;
        if (mode != 1) for (k = 0; k < 3; k++) { /* sync optocouplers and their interrupts */
            double a = fold(360 * (hz * (t - lat * 1e-6) - k / 3.0));
            int l = a > opto && a < 180 - opto && k != open_phase;
            if (l != lvl[k]) { lvl[k] = l; ps_edge(&sy, k, l, us, ms); if (!sy.valid) running = 0; }
        }
        if (mode != 1 && running) for (k = 0; k < 3; k++) if (us == gs.next[k]) cmd[k] = gs_event(&gs, &sy, k, us);
        if (mode != 1 && !running) cmd[0] = cmd[1] = cmd[2] = 0;
        if (mode != 1) for (k = 0; k < 3; k++) { if (cmd[k]) tgate[k] = n; gate[k] = cmd[k] || n - tgate[k] < (long)goff; }
        if (fault == 7 && stopped && t - tstop < 0.01) gate[0] = 0; /* one missed firing in phase A */
        plant(t);
        for (k = 0; k < 3; k++) blk[k] += fabs(vscr[k]) > 60;
        /* analogue front end: burden current into 1 k // 10 uF */
        for (k = 0; k < CH_COUNT; k++) {
            double x = k < 3 ? fabs(i3[k]) / 120 : k < 6 ? fabs(vs[k - 3]) / 450 : k == 6 ? fabs(vt[0] - vt[1]) / 350 : fabs(vt[1] - vt[2]) / 350;
            vrc[k] += (x - vrc[k]) * DT / (0.01 * (1 + cap));
        }
        if (n % 62 == 0 && acc < 4) { for (k = 0; k < CH_COUNT; k++) { double r = floor(vrc[k] / 3.3 * 4096 + 0.5); av[k] += r > 4095 ? 4095 : r; } acc++; }
        if (++sub == 250) { float raw[CH_COUNT]; for (k = 0; k < CH_COUNT; k++) { raw[k] = (float)(av[k] / acc); av[k] = 0; } acc = 0; sub = 0; meas_sample(&meas, raw, ms); }
        if (n % 1000 == 999) {
            ms++;
            ps_poll(&sy, ms);
            if (mode == 0) {
                cin.sync_valid = sy.valid; cin.seq = sy.seq; cin.period_us = sy.period;
                if (ms % 200 == 0) for (k = 0; k < 3; k++) { cin.blocking_pct[k] = (uint8_t)(blk[k] / 2000); blk[k] = 0; }
                meas_tick(&meas, &mi, ms);
                ctrl_tick(&ctrl, &cin, ms);
                bus();
                if (!started && ctrl.state == ST_READY && ms > 1500) { if (link_cmd(&lnk, CMD_START, ms)) started = 1; }
                if (t0 < 0 && ctrl.state == ST_STARTING) t0 = n;
                if (ctrl.state != lastst) { printf("state %d at %.3f fault %d inhibit %04x\n", ctrl.state, t0 < 0 ? t - 1e3 : (n - t0) * DT, ctrl.fault, ctrl.inhibit); lastst = ctrl.state; }
                if (stopped) contactor = meas.out.healthy; /* DO1, contactor delay not modelled */
                if (!sy.valid || !ctrl.gate.enable) running = 0;
                else if (!running) { gs_set(&gs, ctrl.gate.alpha_x10, ctrl.gate.full); gs_begin(&gs, &sy, us); running = 1; }
                else gs_set(&gs, ctrl.gate.alpha_x10, ctrl.gate.full);
            } else if (mode == 2 && !begun && sy.valid && ms > 200) { gs_begin(&gs, &sy, us); running = begun = 1; }
            if (ts >= tf && !stopped) {
                stopped = 1; tstop = t;
                if (fault == 1) link_stop(&lnk, ms);
                if (fault == 2) open_phase = 1;
                if (fault == 3) cut = 1;
                if (fault == 4) load = 40; /* sudden jam */
                if (fault == 5) { short_mask = 1; link_stop(&lnk, ms); } /* one pair fails, then stop */
                if (fault == 6) { short_mask = 3; link_stop(&lnk, ms); } /* two pairs */
            }
        }
        if (stopped && toff < 0 && !running) toff = t - tstop;
        if (toff >= 0 && tzero < 0 && i3[0] == 0 && i3[1] == 0 && i3[2] == 0) tzero = t - tstop;
        for (k = 0; k < 3; k++) { sq[k] += i3[k] * i3[k]; if (fabs(i3[k]) > ipk) ipk = fabs(i3[k]); }
        sv += (vt[0] - vn) * (vt[0] - vn); st += te; if (fabs(te) > tp) tp = fabs(te);
        if (ts >= raw0 && ts < raw1 && n % 20 == 0)
            fprintf(fr, "%.6f,%.2f,%.3f,%.3f,%.3f,%.2f,%.2f,%.2f,%d,%d,%d,%.2f,%.2f,%.2f\n", ts, vs[0], i3[0], i3[1], i3[2], vt[0] - vn, vt[0] - vt[1], te, gate[0], gate[1], gate[2], vscr[0], vs[1], vs[2]);
        if (n % (long)(1e6 / hz) == (long)(1e6 / hz) - 1) {
            double N = 1e6 / hz, r = wm / (2 * PI * hz / pp), I = sqrt(sq[0] / N);
            if (ts >= 0) {
                fprintf(fc, "%.3f,%.5f,%.2f,%.2f,%.2f,%.1f,%.2f,%.2f,%.2f,%.1f,%d,%.4f,%d\n", ts, r, I, sqrt(sq[1] / N), sqrt(sq[2] / N),
                        meas.ch[0].rms_win * 3.3 / 4096 * 120, st / N, tp, sqrt(sv / N), ctrl.gate.alpha_x10 / 10.0, ctrl.state, ctrl.thermal / 1.2656, ctrl.fault);
                if (ipk > Ipk) Ipk = ipk;
                if (tp > Tpk) Tpk = tp;
                if (I > irmsmax) irmsmax = I;
                heat += I * I / hz;
                if (tup < 0 && r > 0.95) tup = ts;
            }
            sq[0] = sq[1] = sq[2] = sv = st = 0; tp = ipk = 0;
        }
    }
    printf("RESULT ipk=%.1f irms=%.1f tpk=%.1f tup=%.2f i2t=%.0f speed=%.4f state=%d fault=%d toff=%.4f tzero=%.4f\n", Ipk, irmsmax, Tpk, tup, heat,
           wm / (2 * PI * hz / pp), ctrl.state, ctrl.fault, toff, tzero);
    fclose(fc); fclose(fr);
    return 0;
}
