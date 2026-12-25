/* All three applications on a simulated shared bus with a simulated motor.
 * The operator acts only through key presses; the LCD is dumped to PBM files. */
#include "check.h"
#include "ctrl_app.h"
#include "gate_sched.h"
#include "meas_app.h"
#include "ui.h"
#include <math.h>
#include <string.h>

/* ---- nodes ---- */
static ctrl_app_t ctrl;
static meas_app_t meas;
static hmi_link_t lnk;
static ui_t ui;
static keys_t keys;
static proto_parser_t rx_ctrl, rx_meas, rx_hmi;
static ctrl_in_t cin;
static meas_in_t min_;
static uint32_t now;
static uint8_t raw_keys;

/* ---- flash ---- */
static uint8_t flash[NVM_PAGES * NVM_PAGE_SIZE];
static int er(uint32_t p)
{
    CHECK(!ctrl.gate.enable); /* flash is never touched while firing */
    memset(flash + p * NVM_PAGE_SIZE, 0xFF, NVM_PAGE_SIZE);
    return 0;
}
static int wr(uint32_t o, uint16_t v)
{
    CHECK(!ctrl.gate.enable);
    flash[o] = (uint8_t)v;
    flash[o + 1] = (uint8_t)(v >> 8);
    return 0;
}
static const nvm_dev_t nvm = {flash, er, wr};

/* ---- plant ---- */
static double speed, i_scale[3], u_scale[3], supply = 380, leak, load = 1;
static double v_rc[CH_COUNT], t_sim;
static int cut_ctrl, cut_meas, corrupt, hmi_down;
static double peak_i;

static void plant(void)
{
    double fire = 0, amp, x[CH_COUNT], ct = 120;
    float raw[CH_COUNT];
    int i, k;
    if (ctrl.gate.enable) fire = ctrl.gate.full ? 1 : 1 - ctrl.gate.alpha_x10 / 1500.0;
    if (!ctrl.gate.enable) speed *= 0.9995;
    speed += load * fire * fire * 0.0005 * (speed < 1);
    if (speed > 1) speed = 1;
    amp = 73.8 * (fire * (5.5 * (1 - pow(speed, 8)) + 0.7) + leak);
    if (amp > peak_i) peak_i = amp;
    for (k = 0; k < 4; k++) { /* 4 kHz */
        t_sim += 0.00025;
        for (i = 0; i < 3; i++) {
            double s = sin(2 * 3.14159265 * (50 * t_sim - i / 3.0));
            x[CH_IA + i] = fabs(s) * amp * i_scale[i] * sqrt(2) / ct;
            x[CH_UA + i] = fabs(s) * supply / sqrt(3) * u_scale[i] * sqrt(2) / 450;
        }
        x[CH_UAB] = x[CH_UBC] = fire * supply * sqrt(2) / 350 * fabs(sin(2 * 3.14159265 * 50 * t_sim));
        for (i = 0; i < CH_COUNT; i++) {
            /* 1 k // 10 uF at 4 kHz, exact inverse of the bilinear reconstruction */
            double nv = (x[i] + v_rc[i] * 39.5) / 40.5;
            v_rc[i] = nv > 0 ? nv : 0;
            raw[i] = (float)floor(v_rc[i] / 3.3 * 4096 + 0.5);
            if (raw[i] > 4095) raw[i] = 4095;
        }
        meas_sample(&meas, raw, now);
    }
    for (i = 0; i < 3; i++) cin.blocking_pct[i] = ctrl.gate.enable || leak > 0 ? 0 : 60;
}

/* ---- bus: 57600 baud, 0.174 ms per byte ---- */
typedef struct { uint8_t b[PROTO_MAX_FRAME]; int n, from; uint32_t end; } tx_t;
static tx_t line[2]; /* 0: HMI -> slaves, 1: slaves -> HMI */
static unsigned frames;

static void put(int which, int from, const uint8_t *b, int n)
{
    tx_t *l = &line[which];
    CHECK(l->n == 0); /* two slaves must never drive the shared line together */
    memcpy(l->b, b, (size_t)n);
    l->n = n;
    l->from = from;
    l->end = now + (uint32_t)(n * 174 / 1000) + 1;
    if (corrupt && frames % 5 == 0) l->b[frames % (unsigned)n] ^= 0x10;
    frames++;
}

static void bus(void)
{
    uint8_t out[PROTO_MAX_FRAME];
    proto_frame_t f;
    int i, n;
    tx_t t;
    if (line[1].n && now >= line[1].end) {
        t = line[1];
        line[1].n = 0;
        for (i = 0; i < t.n; i++)
            if (proto_feed(&rx_hmi, t.b[i], now, &f)) link_rx(&lnk, &f, now);
    }
    if (line[0].n && now >= line[0].end) {
        t = line[0];
        line[0].n = 0;
        for (i = 0; i < t.n; i++) {
            if (!cut_ctrl && proto_feed(&rx_ctrl, t.b[i], now, &f) && (n = ctrl_rx(&ctrl, &f, now, out)) > 0) put(1, 1, out, n);
            if (!cut_meas && proto_feed(&rx_meas, t.b[i], now, &f) && (n = meas_rx(&meas, &f, now, out)) > 0) put(1, 2, out, n);
        }
    }
    if (!hmi_down && line[0].n == 0 && (n = link_tick(&lnk, now, out)) > 0) put(0, 0, out, n);
}

static void step(void)
{
    now++;
    plant();
    meas_tick(&meas, &min_, now);
    ctrl_tick(&ctrl, &cin, now);
    bus();
    if (now % 5 == 0) ui_keys(&ui, &lnk, keys_scan(&keys, raw_keys), &keys, now);
    if (now % 80 == 0) ui_draw(&ui, &lnk, now);
    if (ctrl.state == ST_FAULT) CHECK(!ctrl.gate.enable);
}
static void run(uint32_t ms) { while (ms--) step(); }
static void press(uint8_t k) { raw_keys = k; run(50); raw_keys = 0; run(50); }

static void shot(const char *name)
{
    char fn[64];
    FILE *f;
    int x, y;
    ui_draw(&ui, &lnk, now);
    snprintf(fn, sizeof fn, "lcd_%s.pbm", name);
    f = fopen(fn, "w");
    if (!f) return;
    fprintf(f, "P1\n128 64\n");
    for (y = 0; y < 64; y++)
        for (x = 0; x < 128; x++) fprintf(f, "%d\n", (g_fb[(y >> 3) * 128 + x] >> (y & 7)) & 1);
    fclose(f);
}

static void home(void) { int i; for (i = 0; i < 6 && ui.scr != SCR_HOME; i++) press(KEY_BACK); CHECK(ui.scr == SCR_HOME); }
static void open_item(int group, int item)
{
    home();
    press(KEY_OK);
    while (ui.group > group) press(KEY_UP);
    while (ui.group < group) press(KEY_DOWN);
    press(KEY_OK);
    while (item--) press(KEY_DOWN);
    run(1200); /* let the values load */
    press(KEY_OK);
}
static void enter_code(const char *c)
{
    int i, n;
    CHECK(ui.scr == SCR_CODE);
    for (i = 0; i < 4; i++) {
        for (n = c[i] - '0'; n > 0; n--) press(KEY_UP);
        press(KEY_OK);
    }
}
/* confirm the shown value; returns the message that follows */
static str_id_t confirm(void)
{
    CHECK(ui.scr == SCR_EDIT);
    press(KEY_OK);
    run(400);
    CHECK(ui.scr == SCR_MSG);
    return ui.msg;
}

static void power_ctrl(uint8_t cause) { ctrl_init(&ctrl, &nvm, cause, now); proto_parser_init(&rx_ctrl); }

/* everything commissioned and ready; skips the long delays */
static void make_ready(void)
{
    int i;
    ctrl.thermal = 0;
    ctrl.restart_active = 0;
    speed = 0;
    leak = 0;
    load = 1;
    supply = 380;
    for (i = 0; i < 3; i++) i_scale[i] = u_scale[i] = 1;
    cin.sync_valid = 1; cin.seq = 1; cin.period_us = 20000; cin.hw_confirmed = 1;
    min_.overtemp = 0; min_.interlock_ok = 1; min_.sensor_ok = 1; min_.hw_confirmed = 1;
    cut_ctrl = cut_meas = corrupt = 0;
    run(1500);
    if (ctrl.state == ST_FAULT) {
        if (ui.scr != SCR_FAULT) { home(); press(KEY_OK); }
        press(KEY_OK);
        run(300);
    }
    ctrl.restart_active = 0;
    ctrl.thermal = 0;
    run(1500);
    home();
    CHECK(ctrl.state == ST_READY);
    if (ctrl.state != ST_READY) printf("  not ready: state %d fault %d inhibit %04x\n", ctrl.state, ctrl.fault, ctrl.inhibit);
}
static void start_to(uint8_t state, uint32_t limit)
{
    press(KEY_START);
    while (limit-- && ctrl.state != state && ctrl.state != ST_FAULT) step();
    CHECK(ctrl.state == state);
    if (ctrl.state != state) printf("  wanted state %d, is %d fault %d\n", state, ctrl.state, ctrl.fault);
}
/* run until a fault appears; returns the reaction time */
static uint32_t expect_fault(uint8_t fault, uint32_t limit)
{
    uint32_t t = 0;
    while (t < limit && ctrl.state != ST_FAULT) { step(); t++; }
    CHECK(ctrl.state == ST_FAULT && ctrl.fault == fault && !ctrl.gate.enable);
    if (ctrl.fault != fault) printf("  wanted fault %d, is %d state %d\n", fault, ctrl.fault, ctrl.state);
    printf("  fault %2d after %4u ms\n", fault, (unsigned)t);
    run(300);
    CHECK(ui.scr == SCR_FAULT && !meas.out.healthy && meas.out.fault);
    return t;
}

int main(void)
{
    static const int req[][3] = {/* group, item, param */
        {2, 1, P_RATED_VOLTAGE}, {2, 2, P_RATED_CURRENT}, {2, 3, P_RATED_FREQ}, {3, 0, P_INITIAL_ANGLE},
        {3, 2, P_RAMP_TIME}, {3, 4, P_START_DONE}, {3, 5, P_MAX_START}, {3, 6, P_RESTART_DELAY},
        {5, 0, P_OVERCURRENT}, {5, 1, P_OVERLOAD_CLASS}, {5, 2, P_OVERVOLT}, {5, 3, P_UNDERVOLT},
        {5, 4, P_UNBALANCE}, {5, 7, P_INTERLOCK}, {6, 1, P_CT_RATIO}};
    unsigned i;
    uint32_t s0;
    uint16_t sess;

    memset(flash, 0xFF, sizeof flash);
    for (i = 0; i < 3; i++) i_scale[i] = u_scale[i] = 1;
    min_.interlock_ok = min_.sensor_ok = 1;
    meas_init(&meas);
    link_init(&lnk);
    ui_init(&ui);
    raw_keys = KEY_START; /* START stuck while powering up */
    keys_init(&keys);
    power_ctrl(RST_POR);
    run(3000);
    CHECK(ctrl.state == ST_INHIBITED && ctrl.cfg.starts == 0);
    raw_keys = 0;
    CHECK(ctrl.inhibit & INH_HW_UNCONFIRMED); /* shipped default */
    CHECK(ctrl.inhibit & INH_NOT_COMMISSIONED);
    CHECK(ctrl.inhibit & INH_SYNC);
    CHECK(!meas.out.healthy);
    shot("home_unconfirmed");
    cin.sync_valid = 1; cin.seq = 1; cin.period_us = 20000; cin.hw_confirmed = 1; min_.hw_confirmed = 1;
    ctrl.restart_active = 0;
    ctrl.thermal = 0;
    run(1500);
    CHECK(ctrl.inhibit == INH_NOT_COMMISSIONED);
    press(KEY_START);
    CHECK(ui.scr == SCR_MSG && ui.msg == S_R_INHIBITED && ctrl.cfg.starts == 0);

    /* commissioning through the menus; set the access code first */
    open_item(6, 6);
    shot("code");
    enter_code("0000");
    enter_code("1203");
    run(400);
    CHECK(ui.scr == SCR_MSG && ui.msg == S_R_OK && ctrl.cfg.value[P_ACCESS_CODE] == 1203);
    for (i = 0; i < sizeof req / sizeof req[0]; i++) {
        CHECK(!(ctrl.cfg.set_mask >> req[i][2] & 1));
        open_item(req[i][0], req[i][1]);
        CHECK(ui.edit_id == req[i][2]);
        if (i == 1) shot("edit");
        CHECK(confirm() == S_R_OK);
        CHECK(ctrl.cfg.set_mask >> req[i][2] & 1);
        if (i + 1 < sizeof req / sizeof req[0]) CHECK(ctrl.inhibit & INH_NOT_COMMISSIONED);
    }
    home();
    run(1500);
    CHECK(ctrl.state == ST_READY && ctrl.inhibit == 0 && meas.out.healthy);
    shot("home_ready");
    press(KEY_OK);
    shot("menu");
    press(KEY_OK);
    run(1500);
    shot("list");

    /* editing: BACK discards, a wrong code is refused */
    open_item(3, 2);
    press(KEY_UP); press(KEY_UP);
    press(KEY_BACK);
    CHECK(ctrl.cfg.value[P_RAMP_TIME] == 100 && ui.scr == SCR_LIST);
    open_item(3, 2);
    press(KEY_UP); press(KEY_UP);
    CHECK(confirm() == S_R_OK && ctrl.cfg.value[P_RAMP_TIME] == 102);
    ui.unlocked = 0;
    open_item(5, 0);
    enter_code("1111");
    press(KEY_UP);
    CHECK(confirm() == S_R_ACCESS && ctrl.cfg.value[P_OVERCURRENT] == 450);
    run(3000);

    /* START elsewhere than on the home screen does nothing */
    press(KEY_START);
    CHECK(ui.scr != SCR_HOME && ctrl.state == ST_READY);
    home();

    /* normal start and stop */
    puts("normal start");
    peak_i = 0;
    s0 = now;
    start_to(ST_STARTING, 300);
    run(5000);
    CHECK(ctrl.gate.enable && !ctrl.gate.full && ctrl.gate.alpha_x10 < 1200 && ctrl.gate.alpha_x10 > 100);
    shot("home_starting");
    open_item(0, 1); /* locked while running */
    CHECK(ui.scr == SCR_MSG && ui.msg == S_R_BAD_STATE);
    run(3000);
    while (ctrl.state == ST_STARTING || ctrl.state == ST_RAMP_DONE) step();
    CHECK(ctrl.state == ST_RUNNING && ctrl.gate.full && ctrl.cfg.starts == 1);
    printf("  running after %.1f s, peak %.0f A\n", (now - s0) / 1000.0, peak_i);
    run(1000);
    CHECK(meas.out.ramp_done && meas.out.fan && meas.out.healthy);
    CHECK(abs((int)meas.freq_x100 - 5000) < 10);
    open_item(1, 0);
    run(300);
    shot("monitor");
    raw_keys = KEY_STOP; /* from a menu screen */
    for (i = 0; ctrl.gate.enable && i < 500; i++) step();
    printf("  stop key to gates off: %u ms\n", i);
    CHECK(i < 120);
    raw_keys = 0;
    run(1500);
    CHECK(ctrl.state == ST_INHIBITED && (ctrl.inhibit & INH_RESTART) && !meas.out.ramp_done);
    shot("home_restart");
    press(KEY_START);
    CHECK(ctrl.cfg.starts == 1);

    /* START and STOP together: stop wins */
    make_ready();
    press(KEY_START | KEY_STOP);
    run(500);
    CHECK(ctrl.state == ST_READY && !ctrl.gate.enable);

    puts("fault injection while running");
    make_ready(); start_to(ST_RUNNING, 40000); cin.sync_valid = 0; CHECK(expect_fault(FLT_SYNC_LOSS, 50) <= 2);
    shot("fault");
    press(KEY_OK); run(300);
    CHECK(ctrl.state == ST_FAULT); /* cause still present: reset refused */
    make_ready(); start_to(ST_STARTING, 300); run(1000); cut_meas = 1; CHECK(expect_fault(FLT_MEAS_LOST, 1000) <= 400);
    make_ready(); start_to(ST_STARTING, 300); run(1000); cut_ctrl = 1; { uint32_t t = 0; while (t < 1000 && ctrl.state != ST_FAULT) { step(); t++; }
        CHECK(ctrl.state == ST_FAULT && (ctrl.fault == FLT_COMM_LOST || ctrl.fault == FLT_MEAS_LOST) && t <= 550);
        run(600); CHECK(!meas.out.healthy); printf("  bus cut after %u ms\n", (unsigned)t); shot("nolink"); }
    make_ready(); start_to(ST_STARTING, 300); run(500); min_.overtemp = 1; expect_fault(FLT_OVERTEMP, 300);
    make_ready(); start_to(ST_STARTING, 300); run(500); min_.sensor_ok = 0; expect_fault(FLT_SENSOR, 300);
    make_ready(); start_to(ST_RUNNING, 40000); i_scale[1] = 0; expect_fault(FLT_PHASE_LOSS, 2000);
    make_ready(); start_to(ST_RUNNING, 40000); i_scale[1] = 0.6; expect_fault(FLT_UNBALANCE, 2000);
    make_ready(); start_to(ST_RUNNING, 40000); supply = 270; expect_fault(FLT_UNDERVOLT, 2000);
    make_ready(); start_to(ST_RUNNING, 40000); supply = 450; expect_fault(FLT_OVERVOLT, 2000);
    make_ready(); start_to(ST_RUNNING, 40000); cin.period_us = 18000; expect_fault(FLT_FREQUENCY, 300);
    make_ready(); start_to(ST_RUNNING, 40000); cin.seq = -1; expect_fault(FLT_PHASE_SEQ, 10);
    make_ready(); start_to(ST_STARTING, 300); i_scale[0] = i_scale[1] = i_scale[2] = 0; expect_fault(FLT_NO_CURRENT, 20000);
    make_ready(); load = 0.05; i_scale[0] = i_scale[1] = i_scale[2] = 0.65; press(KEY_START); expect_fault(FLT_START_TIMEOUT, 40000);
    CHECK(now - ctrl.start_ms < 31000);
    /* local overcurrent trip opens the contactor permissive before the bus reacts */
    make_ready(); start_to(ST_RUNNING, 40000); leak = 4.6;
    for (i = 0; i < 300 && meas.out.healthy; i++) step();
    printf("  contactor permissive opened %u ms after overcurrent\n", i);
    CHECK(i <= 100);
    expect_fault(FLT_OVERCURRENT, 300);
    leak = 0;
    make_ready(); start_to(ST_RUNNING, 40000); leak = 1.6; expect_fault(FLT_OVERLOAD, 400000);
    leak = 0;
    make_ready(); leak = 0.5; run(200); expect_fault(FLT_SCR_SHORT, 3000);
    leak = 0;
    CHECK(ctrl.cfg.last_fault[0] == FLT_SCR_SHORT && ctrl.cfg.last_fault[1] == FLT_OVERLOAD);

    puts("inputs of the proposed circuits");
    make_ready(); start_to(ST_STARTING, 300); run(500); cin.hw_trip = 1; CHECK(expect_fault(FLT_HW_TRIP, 50) <= 1);
    press(KEY_OK); run(300); CHECK(ctrl.state == ST_FAULT && (ctrl.inhibit & INH_HW_TRIP)); /* still active: no reset */
    cin.hw_trip = 0;
    make_ready(); cin.hw_trip = 1; run(300); CHECK(ctrl.state == ST_INHIBITED); cin.hw_trip = 0;
    make_ready(); start_to(ST_RUNNING, 40000); min_.contactor = CONTACTOR_NOT_CLOSED; expect_fault(FLT_CONTACTOR, 400);
    min_.contactor = CONTACTOR_OK;
    make_ready(); min_.contactor = CONTACTOR_WELDED; run(400);
    CHECK(ctrl.state == ST_INHIBITED && (ctrl.inhibit & INH_CONTACTOR) && !meas.out.healthy && meas.out.fault);
    press(KEY_START); run(300); CHECK(!ctrl.gate.enable);
    min_.contactor = CONTACTOR_OK;

    puts("resets");
    make_ready(); start_to(ST_RUNNING, 40000);
    sess = ctrl.cfg.session;
    power_ctrl(RST_IWDG);
    CHECK(ctrl.cfg.session == (uint16_t)(sess + 1) && ctrl.cfg.value[P_RAMP_TIME] == 102);
    run(5000);
    CHECK(!ctrl.gate.enable && ctrl.state == ST_INHIBITED && (ctrl.inhibit & INH_RESTART));
    make_ready(); start_to(ST_RUNNING, 40000);
    link_init(&lnk); ui_init(&ui); raw_keys = KEY_START; keys_init(&keys); /* HMI restarts with START held */
    hmi_down = 1; run(110); hmi_down = 0; /* its boot time */
    run(1000);
    printf("  after HMI restart: state %d fault %d\n", ctrl.state, ctrl.fault);
    raw_keys = 0;
    CHECK(ctrl.state == ST_RUNNING);
    raw_keys = KEY_STOP; run(200); raw_keys = 0;
    CHECK(!ctrl.gate.enable);

    puts("noisy bus");
    make_ready();
    corrupt = 1;
    start_to(ST_RUNNING, 40000);
    raw_keys = KEY_STOP; run(300); raw_keys = 0;
    CHECK(!ctrl.gate.enable);
    corrupt = 0;

    /* stale and duplicate commands straight at the control MCU */
    make_ready();
    {
        uint8_t p[7], b[PROTO_MAX_FRAME], r[PROTO_MAX_FRAME];
        proto_frame_t f;
        proto_parser_t q;
        uint32_t n = ctrl.cfg.starts;
        int k, len;
        p[0] = CMD_START;
        put_u16(p + 1, ctrl.cfg.session);
        put_u32(p + 3, now - 2000);
        proto_parser_init(&q);
        len = proto_build(b, NODE_CTRL, NODE_HMI, MSG_CTRL_CMD, 0x7001, p, 7);
        for (k = 0; k < len; k++) if (proto_feed(&q, b[k], now, &f)) ctrl_rx(&ctrl, &f, now, r);
        CHECK(r[PROTO_HEADER + 1] == RES_STALE && ctrl.state == ST_READY);
        put_u16(p + 1, (uint16_t)(ctrl.cfg.session - 1)); /* from before a reset */
        put_u32(p + 3, now);
        len = proto_build(b, NODE_CTRL, NODE_HMI, MSG_CTRL_CMD, 0x7002, p, 7);
        for (k = 0; k < len; k++) if (proto_feed(&q, b[k], now, &f)) ctrl_rx(&ctrl, &f, now, r);
        CHECK(r[PROTO_HEADER + 1] == RES_STALE && ctrl.state == ST_READY);
        put_u16(p + 1, ctrl.cfg.session);
        len = proto_build(b, NODE_CTRL, NODE_HMI, MSG_CTRL_CMD, 0x7003, p, 7);
        for (k = 0; k < len; k++) if (proto_feed(&q, b[k], now, &f)) ctrl_rx(&ctrl, &f, now, r);
        CHECK(r[PROTO_HEADER + 1] == RES_OK && ctrl.state == ST_STARTING);
        for (k = 0; k < 3; k++) { CHECK(ctrl_rx(&ctrl, &f, now, r) && r[PROTO_HEADER + 1] == RES_OK); }
        CHECK(ctrl.cfg.starts == n + 1);
    }
    printf("simulated %.0f s, %u frames\n", now / 1000.0, frames);
    DONE();
}
