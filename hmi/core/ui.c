#include "ui.h"
#include <string.h>

#define ROWS 4
#define ROW_Y(r) (13 + 13 * (r))
#define UNLOCK_MS 300000u
#define MSG_MS 2500u

/* ---- menu definition (SW-02: data driven) --------------------------------- */

typedef enum { K_PARAM, K_VALUE, K_RESET } kind_t;

typedef enum {
    V_STATE, V_IA, V_IB, V_IC, V_UA, V_UB, V_UC, V_UOAB, V_UOBC, V_FREQ, V_ANGLE, V_PROGRESS, V_THERMAL,
    V_STOPMODE, V_CTRLMODE, V_FAULT, V_LAST1, V_LAST2, V_LAST3, V_LAST4, V_STARTS, V_HOURS,
    V_FWHMI, V_FWCTRL, V_FWMEAS, V_RESET
} value_id_t;

typedef struct {
    uint16_t name; /* str_id_t */
    uint8_t kind, arg;
} item_t;

#define PARAM(n) {S_P_##n, K_PARAM, P_##n}
#define VALUE(n) {S_V_##n, K_VALUE, V_##n}

static const item_t quick[] = {PARAM(RATED_CURRENT), PARAM(INITIAL_ANGLE), PARAM(RAMP_TIME)};
static const item_t monitor[] = {{S_STATE, K_VALUE, V_STATE}, VALUE(IA), VALUE(IB), VALUE(IC), VALUE(UA), VALUE(UB),
                                 VALUE(UC), VALUE(UOAB), VALUE(UOBC), VALUE(FREQ), VALUE(ANGLE), VALUE(PROGRESS),
                                 VALUE(THERMAL)};
static const item_t motor[] = {PARAM(RATED_POWER), PARAM(RATED_VOLTAGE), PARAM(RATED_CURRENT), PARAM(RATED_FREQ)};
static const item_t start[] = {PARAM(INITIAL_ANGLE), PARAM(END_ANGLE), PARAM(RAMP_TIME), PARAM(RAMP_PROFILE),
                               PARAM(START_DONE), PARAM(MAX_START), PARAM(RESTART_DELAY)};
static const item_t stop[] = {VALUE(STOPMODE)};
static const item_t protect[] = {PARAM(OVERCURRENT), PARAM(OVERLOAD_CLASS), PARAM(OVERVOLT), PARAM(UNDERVOLT),
                                 PARAM(UNBALANCE), PARAM(SEQ_CHECK), PARAM(SCR_CHECK), PARAM(INTERLOCK)};
static const item_t control[] = {VALUE(CTRLMODE), PARAM(CT_RATIO), PARAM(CAL_CURRENT), PARAM(CAL_VOLTAGE),
                                 PARAM(FILTER_RC), PARAM(SYNC_OFFSET), PARAM(ACCESS_CODE)};
static const item_t faults[] = {VALUE(FAULT), {S_A_RESET, K_RESET, 0}, VALUE(LAST1), VALUE(LAST2), VALUE(LAST3),
                                VALUE(LAST4)};
static const item_t record[] = {VALUE(STARTS), VALUE(HOURS)};
static const item_t info[] = {VALUE(FWHMI), VALUE(FWCTRL), VALUE(FWMEAS), VALUE(RESET)};

typedef struct {
    uint16_t name;
    uint8_t count;
    const item_t *items;
} group_t;

#define GROUP(n, t) {n, (uint8_t)(sizeof t / sizeof t[0]), t}
static const group_t groups[] = {
    GROUP(S_G_QUICK, quick),     GROUP(S_G_MONITOR, monitor), GROUP(S_G_MOTOR, motor),   GROUP(S_G_START, start),
    GROUP(S_G_STOP, stop),       GROUP(S_G_PROTECT, protect), GROUP(S_G_CONTROL, control), GROUP(S_G_FAULT, faults),
    GROUP(S_G_LOG, record),      GROUP(S_G_INFO, info)};
#define GROUPS ((uint8_t)(sizeof groups / sizeof groups[0]))

static const char *const units[P_COUNT] = {"",  "A", "V", "Hz", "kW", "deg", "deg", "s", "",     "s", "s", "%",  "%",
                                           "s", "%", "%", "%",  "",   "",    "",    "A/mA", "%", "%", "ms", "deg", ""};

static str_id_t fault_str(uint8_t f) { return f < FLT_COUNT ? (str_id_t)(S_F_NONE + f) : S_DASH; }
static str_id_t state_str(uint8_t s) { return s < ST_COUNT ? (str_id_t)(S_ST_INIT + s) : S_DASH; }

/* ---- navigation ------------------------------------------------------------ */

void ui_init(ui_t *u) { memset(u, 0, sizeof *u); }

static void show_msg(ui_t *u, str_id_t m, screen_t back, uint32_t now)
{
    u->msg = m;
    u->msg_ms = now;
    u->back = back;
    u->scr = SCR_MSG;
}

static void open_edit(ui_t *u, const hmi_link_t *l, uint8_t id, uint32_t now)
{
    if (link_active(l)) {
        show_msg(u, S_R_BAD_STATE, SCR_LIST, now);
        return;
    }
    if (!l->pv_ok[id] || !link_ctrl_fresh(l, now)) return;
    u->edit_id = id;
    u->edit_value = l->pv[id].value;
    if ((g_param_info[id].flags & PF_PROTECTED) && !u->unlocked) {
        u->code_is_new = 0;
        u->scr = SCR_CODE;
    } else if (id == P_ACCESS_CODE) {
        u->code_is_new = 1;
        u->scr = SCR_CODE;
    } else {
        u->scr = SCR_EDIT;
    }
    u->digit = 0;
    u->code_entry = 0;
}

static void submit(ui_t *u, hmi_link_t *l, int32_t v)
{
    if (link_param_set(l, u->edit_id, v, u->code)) {
        u->back = SCR_LIST;
        u->scr = SCR_WAIT;
    }
}

static void send_cmd(ui_t *u, hmi_link_t *l, uint8_t cmd, uint32_t now)
{
    screen_t from = u->scr;
    if (link_cmd(l, cmd, now)) {
        u->back = from == SCR_FAULT ? SCR_HOME : from;
        u->scr = SCR_WAIT;
    } else {
        show_msg(u, S_NOLINK, from, now);
    }
}

static void move(uint8_t *pos, uint8_t *top, uint8_t count, uint8_t ev)
{
    if ((ev & KEY_UP) && *pos > 0) (*pos)--;
    if ((ev & KEY_DOWN) && *pos + 1 < count) (*pos)++;
    if (*pos < *top) *top = *pos;
    if (*pos >= *top + ROWS) *top = (uint8_t)(*pos - ROWS + 1);
}

static void edit_keys(ui_t *u, hmi_link_t *l, uint8_t ev, const keys_t *k)
{
    const param_value_t *p = &l->pv[u->edit_id];
    int32_t step = k->repeats > 40u ? 100 : k->repeats > 12u ? 10 : 1;
    if (u->edit_id == P_RATED_FREQ) step = 10;
    if (ev & KEY_UP) u->edit_value += step;
    if (ev & KEY_DOWN) u->edit_value -= step;
    if (u->edit_value > p->max) u->edit_value = p->max;
    if (u->edit_value < p->min) u->edit_value = p->min;
    if (ev & KEY_BACK)
        u->scr = SCR_LIST; /* temporary value discarded */
    else if (ev & KEY_OK)
        submit(u, l, u->edit_value);
}

static void code_keys(ui_t *u, hmi_link_t *l, uint8_t ev, uint32_t now)
{
    static const uint16_t weight[4] = {1000, 100, 10, 1};
    uint16_t w = weight[u->digit];
    uint16_t d = (uint16_t)(u->code_entry / w % 10u);
    if (ev & KEY_UP) u->code_entry = (uint16_t)(d == 9u ? u->code_entry - 9u * w : u->code_entry + w);
    if (ev & KEY_DOWN) u->code_entry = (uint16_t)(d == 0u ? u->code_entry + 9u * w : u->code_entry - w);
    if (ev & KEY_BACK) {
        if (u->digit)
            u->digit--;
        else
            u->scr = SCR_LIST;
    } else if (ev & KEY_OK) {
        if (u->digit < 3u) {
            u->digit++;
        } else if (u->code_is_new) {
            submit(u, l, u->code_entry);
        } else {
            /* the control MCU checks the code when a value is submitted */
            u->code = u->code_entry;
            u->unlocked = 1;
            u->unlock_ms = now;
            open_edit(u, l, u->edit_id, now);
        }
    }
}

static void check_reply(ui_t *u, hmi_link_t *l, uint32_t now)
{
    int cmd = l->tx_type == MSG_CTRL_CMD;
    if (l->tx == TX_QUEUED || l->tx == TX_WAIT) return;
    if (l->tx == TX_IDLE) { /* start cancelled by a stop */
        u->scr = u->back;
        return;
    }
    if (l->tx == TX_TIMEOUT) {
        show_msg(u, S_R_TIMEOUT, u->back, now);
    } else if (l->tx_result == RES_OK) {
        if (!cmd && l->tx_id == P_ACCESS_CODE) u->code = (uint16_t)l->tx_value;
        if (!cmd) u->unlock_ms = now;
        if (cmd && l->tx_id == CMD_START)
            u->scr = SCR_HOME; /* the state line shows the result */
        else
            show_msg(u, cmd ? S_R_DONE : S_R_OK, u->back, now);
    } else {
        if (l->tx_result == RES_ACCESS) u->unlocked = 0;
        show_msg(u, l->tx_result < RES_COUNT ? (str_id_t)(S_R_BAD_STATE + l->tx_result - RES_BAD_STATE) : S_DASH,
                 u->back, now);
    }
    l->tx = TX_IDLE;
}

void ui_keys(ui_t *u, hmi_link_t *l, uint8_t ev, const keys_t *k, uint32_t now)
{
    const group_t *g = &groups[u->group];

    /* Stop has priority on every screen and while held. Not an emergency stop. */
    if (k->down & ev & KEY_STOP || (k->down & KEY_STOP && link_active(l))) {
        link_stop(l, now);
        if (ev & KEY_STOP) u->scr = SCR_HOME;
    }
    if (u->unlocked && (uint32_t)(now - u->unlock_ms) > UNLOCK_MS) u->unlocked = 0;

    if (l->st.state == ST_FAULT && u->last_state != ST_FAULT && link_ctrl_fresh(l, now)) u->scr = SCR_FAULT;
    if (l->st.state != ST_FAULT && u->scr == SCR_FAULT) u->scr = SCR_HOME;
    if (l->st_seen) u->last_state = l->st.state;

    if (k->down & KEY_STOP) return;
    switch (u->scr) {
    case SCR_HOME:
        if ((ev & KEY_START) && link_ctrl_fresh(l, now)) {
            if (l->st.state == ST_READY)
                send_cmd(u, l, CMD_START, now);
            else
                show_msg(u, l->st.state == ST_INHIBITED ? S_R_INHIBITED : S_R_BAD_STATE, SCR_HOME, now);
        } else if (ev & KEY_OK) {
            u->scr = l->st.state == ST_FAULT ? SCR_FAULT : SCR_MENU;
        } else if (ev & (KEY_UP | KEY_DOWN)) {
            u->scr = SCR_MENU;
        }
        break;
    case SCR_MENU:
        move(&u->group, &u->group_top, GROUPS, ev);
        if (ev & KEY_BACK) {
            u->scr = SCR_HOME;
        } else if (ev & KEY_OK) {
            u->item = u->item_top = 0;
            u->scr = SCR_LIST;
        }
        break;
    case SCR_LIST:
        move(&u->item, &u->item_top, g->count, ev);
        if (ev & KEY_BACK)
            u->scr = SCR_MENU;
        else if ((ev & KEY_OK) && g->items[u->item].kind == K_PARAM)
            open_edit(u, l, g->items[u->item].arg, now);
        else if ((ev & KEY_OK) && g->items[u->item].kind == K_RESET)
            send_cmd(u, l, CMD_FAULT_RESET, now);
        break;
    case SCR_EDIT:
        edit_keys(u, l, ev, k);
        break;
    case SCR_CODE:
        code_keys(u, l, ev, now);
        break;
    case SCR_WAIT:
        check_reply(u, l, now);
        break;
    case SCR_MSG:
        if ((ev & (KEY_BACK | KEY_OK)) || (uint32_t)(now - u->msg_ms) > MSG_MS) u->scr = u->back;
        break;
    case SCR_FAULT:
        if (ev & KEY_OK) send_cmd(u, l, CMD_FAULT_RESET, now);
        if (ev & KEY_BACK) u->scr = SCR_HOME;
        break;
    }
}

/* ---- drawing ---------------------------------------------------------------- */

static void header(str_id_t t)
{
    gfx_str((LCD_W - gfx_str_width(t)) / 2, 0, t);
    gfx_invert(0, 0, LCD_W, 12);
}

static void right(int y, const char *num, const char *unit)
{
    int w = 6 * (int)(strlen(num) + strlen(unit));
    gfx_ascii(gfx_ascii(LCD_W - w, y, num), y, unit);
}

static void right_str(int y, str_id_t s) { gfx_str(LCD_W - gfx_str_width(s), y, s); }

static void draw_param(int y, const param_value_t *p, int32_t v, int as_edit)
{
    char b[14];
    if (!as_edit && !p->is_set && (g_param_info[p->id].flags & PF_REQUIRED)) {
        right_str(y, S_UNSET); /* never show an unconfirmed default as if it were a setting */
        return;
    }
    switch (p->id) {
    case P_RAMP_PROFILE:
        right_str(y, v ? S_SCURVE : S_LINEAR);
        break;
    case P_SEQ_CHECK:
    case P_SCR_CHECK:
    case P_INTERLOCK:
        right_str(y, v ? S_ON : S_OFF);
        break;
    case P_ACCESS_CODE:
        right(y, "****", "");
        break;
    default:
        right(y, fmt_num(b, v, g_param_info[p->id].decimals), units[p->id]);
        break;
    }
}

static void version(int y, uint16_t v)
{
    char b[14], *e;
    fmt_num(b, v >> 8, 0);
    e = b + strlen(b);
    *e++ = '.';
    fmt_num(e, v & 0xFFu, 0);
    right(y, b, "");
}

static void draw_value(int y, uint8_t id, const hmi_link_t *l, uint32_t now)
{
    char b[14];
    const ctrl_status_t *s = &l->st;
    const meas_data_t *m = &l->meas;
    int from_meas = id >= V_IA && id <= V_UOBC;
    int from_ctrl = !from_meas && id != V_FWHMI && id != V_FWMEAS && id != V_STOPMODE && id != V_CTRLMODE;

    if ((from_meas && !link_meas_valid(l, now)) || (from_ctrl && !link_ctrl_fresh(l, now)) ||
        (id == V_FWMEAS && !l->meas_seen)) {
        right_str(y, S_DASH);
        return;
    }
    switch (id) {
    case V_STATE: right_str(y, state_str(s->state)); break;
    case V_IA:
    case V_IB:
    case V_IC: right(y, fmt_num(b, m->i_x10[id - V_IA], 1), "A"); break;
    case V_UA:
    case V_UB:
    case V_UC: right(y, fmt_num(b, m->u_x10[id - V_UA], 1), "V"); break;
    case V_UOAB:
    case V_UOBC: right(y, fmt_num(b, m->uo_x10[id - V_UOAB], 1), "V"); break;
    case V_FREQ:
        if (s->freq_x100)
            right(y, fmt_num(b, s->freq_x100, 2), "Hz");
        else
            right_str(y, S_DASH);
        break;
    case V_ANGLE: right(y, fmt_num(b, s->alpha_x10, 1), "deg"); break;
    case V_PROGRESS: right(y, fmt_num(b, s->progress, 0), "%"); break;
    case V_THERMAL: right(y, fmt_num(b, s->thermal, 0), "%"); break;
    case V_STOPMODE: right_str(y, S_COAST); break;
    case V_CTRLMODE: right_str(y, S_LOCAL); break;
    case V_FAULT: right_str(y, fault_str(s->fault)); break;
    case V_LAST1:
    case V_LAST2:
    case V_LAST3:
    case V_LAST4: {
        uint8_t f = s->last_fault[id - V_LAST1];
        right_str(y, f ? fault_str(f) : S_NONE);
        break;
    }
    case V_STARTS: right(y, fmt_num(b, (int32_t)s->starts, 0), ""); break;
    case V_HOURS: right(y, fmt_num(b, (int32_t)(s->run_minutes / 6u), 1), "h"); break;
    case V_FWHMI: version(y, FSD_FW_VERSION); break;
    case V_FWCTRL: version(y, s->fw); break;
    case V_FWMEAS: version(y, m->fw); break;
    case V_RESET:
        right(y, s->reset_cause & RST_IWDG   ? "WDG"
                 : s->reset_cause & RST_SOFT ? "SOFT"
                 : s->reset_cause & RST_POR  ? "POWER"
                                             : "PIN", "");
        break;
    default: break;
    }
}

/* Reasons in the order in which an operator should deal with them */
static const struct { uint16_t bit, str; } reasons[] = {
    {INH_HW_UNCONFIRMED, S_I_HW}, {INH_NOT_COMMISSIONED, S_I_COMMISSION}, {INH_CONFIG, S_I_CONFIG},
    {INH_COMM, S_I_COMM},         {INH_MEAS, S_I_MEAS},                   {INH_SYNC, S_I_SYNC},
    {INH_PHASE_SEQ, S_I_SEQ},     {INH_FREQUENCY, S_I_FREQ},              {INH_VOLTAGE, S_I_VOLTAGE},
    {INH_OVERTEMP, S_I_TEMP},     {INH_INTERLOCK, S_I_INTERLOCK},         {INH_SCR, S_I_SCR},
    {INH_CONTACTOR, S_I_CONTACTOR}, {INH_HW_TRIP, S_I_HW_TRIP},
    {INH_THERMAL, S_I_THERMAL},   {INH_RESTART, S_I_RESTART}};

static void draw_reason(const hmi_link_t *l, int y, uint32_t now)
{
    char b[14];
    unsigned i, n = 0, pick;
    for (i = 0; i < sizeof reasons / sizeof reasons[0]; i++) n += (l->st.inhibit & reasons[i].bit) != 0;
    if (!n) return;
    pick = now / 2000u % n; /* cycle through all of them */
    for (i = 0; i < sizeof reasons / sizeof reasons[0]; i++) {
        if (!(l->st.inhibit & reasons[i].bit)) continue;
        if (pick-- == 0) {
            gfx_str(0, y, (str_id_t)reasons[i].str);
            if (reasons[i].bit == INH_RESTART) right(y, fmt_num(b, l->st.restart_s, 0), "s");
            return;
        }
    }
}

static void draw_home(const hmi_link_t *l, uint32_t now)
{
    char b[14];
    int i, x;
    uint32_t imax = 0, usum = 0;
    header(S_TITLE);
    gfx_str(0, ROW_Y(0), S_STATE);
    gfx_str(0, ROW_Y(1), S_CURRENT);
    gfx_str(0, ROW_Y(2), S_VOLTAGE);
    if (link_meas_valid(l, now)) {
        for (i = 0; i < 3; i++) {
            if (l->meas.i_x10[i] > imax) imax = l->meas.i_x10[i];
            usum += l->meas.u_x10[i];
        }
        right(ROW_Y(1), fmt_num(b, (int32_t)imax, 1), "A");
        right(ROW_Y(2), fmt_num(b, (int32_t)(usum * 1732u / 30000u), 0), "V"); /* mean phase x sqrt 3 */
    } else {
        right_str(ROW_Y(1), S_DASH);
        right_str(ROW_Y(2), S_DASH);
    }
    if (!link_ctrl_fresh(l, now)) {
        right_str(ROW_Y(0), S_NOLINK);
        return;
    }
    right_str(ROW_Y(0), state_str(l->st.state));
    if (link_active(l)) {
        x = gfx_str(0, ROW_Y(3), S_ANGLE);
        x = gfx_ascii(x + 6, ROW_Y(3), fmt_num(b, l->st.alpha_x10, 1));
        gfx_ascii(x, ROW_Y(3), "deg");
        right(ROW_Y(3), fmt_num(b, l->st.progress, 0), "%");
    } else if (l->st.state == ST_FAULT) {
        gfx_str(0, ROW_Y(3), fault_str(l->st.fault));
    } else if (l->st.state == ST_INHIBITED) {
        draw_reason(l, ROW_Y(3), now);
    }
}

static void draw_list(ui_t *u, hmi_link_t *l, uint32_t now)
{
    const group_t *g = &groups[u->group];
    int r;
    header((str_id_t)g->name);
    for (r = 0; r < ROWS && u->item_top + r < g->count; r++) {
        const item_t *it = &g->items[u->item_top + r];
        gfx_str(0, ROW_Y(r), (str_id_t)it->name);
        if (it->kind == K_VALUE)
            draw_value(ROW_Y(r), it->arg, l, now);
        else if (it->kind == K_PARAM && l->pv_ok[it->arg] && link_ctrl_fresh(l, now))
            draw_param(ROW_Y(r), &l->pv[it->arg], l->pv[it->arg].value, 0);
        else if (it->kind == K_PARAM)
            right_str(ROW_Y(r), S_DASH);
        if (u->item_top + r == u->item) gfx_invert(0, ROW_Y(r) - 1, LCD_W, 13);
    }
    /* keep the visible parameters fresh, one request at a time */
    if (l->want == P_NONE) {
        const item_t *it = &g->items[(u->item_top + u->want_next % ROWS) % g->count];
        u->want_next++;
        if (it->kind == K_PARAM) l->want = it->arg;
    }
}

static void draw_edit(const ui_t *u, const hmi_link_t *l)
{
    char b[14];
    const param_value_t *p = &l->pv[u->edit_id];
    int x, dec = g_param_info[u->edit_id].decimals;
    str_id_t name = S_EDIT;
    unsigned g, i;
    for (g = 0; g < GROUPS; g++)
        for (i = 0; i < groups[g].count; i++)
            if (groups[g].items[i].kind == K_PARAM && groups[g].items[i].arg == u->edit_id)
                name = (str_id_t)groups[g].items[i].name;
    header(S_EDIT);
    gfx_str(0, ROW_Y(0), name);
    draw_param(ROW_Y(1), p, u->edit_value, 1);
    gfx_invert(0, ROW_Y(1) - 1, LCD_W, 13);
    x = gfx_str(0, ROW_Y(2), S_RANGE);
    x = gfx_ascii(x + 6, ROW_Y(2), fmt_num(b, p->min, dec));
    x = gfx_ascii(x, ROW_Y(2), "~");
    gfx_ascii(x, ROW_Y(2), fmt_num(b, p->max, dec));
    gfx_str(0, ROW_Y(3), S_CONFIRM);
}

static void draw_code(const ui_t *u)
{
    int i;
    uint16_t w = 1000;
    char d[2] = {0, 0};
    header(u->code_is_new ? S_P_ACCESS_CODE : S_CODE);
    for (i = 0; i < 4; i++, w /= 10u) {
        d[0] = (char)('0' + u->code_entry / w % 10u);
        gfx_ascii(40 + 12 * i, ROW_Y(1), i == u->digit || u->code_is_new ? d : "*");
        if (i == u->digit) gfx_invert(39 + 12 * i, ROW_Y(1) - 1, 8, 13);
    }
}

void ui_draw(ui_t *u, hmi_link_t *l, uint32_t now)
{
    char b[14];
    int r, x;
    gfx_clear();
    switch (u->scr) {
    case SCR_HOME: draw_home(l, now); break;
    case SCR_MENU:
        header(S_MENU);
        for (r = 0; r < ROWS && u->group_top + r < GROUPS; r++) {
            x = gfx_ascii(0, ROW_Y(r), fmt_num(b, u->group_top + r + 1, 0));
            gfx_str(x < 18 ? 18 : x, ROW_Y(r), (str_id_t)groups[u->group_top + r].name);
            if (u->group_top + r == u->group) gfx_invert(0, ROW_Y(r) - 1, LCD_W, 13);
        }
        break;
    case SCR_LIST: draw_list(u, l, now); break;
    case SCR_EDIT: draw_edit(u, l); break;
    case SCR_CODE: draw_code(u); break;
    case SCR_WAIT:
        header(S_TITLE);
        gfx_str((LCD_W - gfx_str_width(S_WAIT)) / 2, ROW_Y(1), S_WAIT);
        break;
    case SCR_MSG:
        header(S_TITLE);
        gfx_str((LCD_W - gfx_str_width(u->msg)) / 2, ROW_Y(1), u->msg);
        break;
    case SCR_FAULT:
        header(S_ST_FAULT);
        x = gfx_ascii(0, ROW_Y(0), "E");
        if (l->st.fault < 10u) x = gfx_ascii(x, ROW_Y(0), "0");
        gfx_ascii(x, ROW_Y(0), fmt_num(b, l->st.fault, 0));
        gfx_str(0, ROW_Y(1), fault_str(l->st.fault));
        if (!link_ctrl_fresh(l, now)) gfx_str(0, ROW_Y(2), S_NOLINK);
        gfx_str(0, ROW_Y(3), S_FAULT_HINT);
        break;
    }
}

/* The string table must follow the enumerations it is indexed with. */
typedef char assert_states[(S_ST_FAULT - S_ST_INIT == ST_FAULT - ST_INIT) ? 1 : -1];
typedef char assert_faults[(S_F_HW_TRIP - S_F_NONE == FLT_HW_TRIP) ? 1 : -1];
typedef char assert_results[(S_R_NVM - S_R_BAD_STATE == RES_NVM - RES_BAD_STATE) ? 1 : -1];
