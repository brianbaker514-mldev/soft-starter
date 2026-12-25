#include "hmi_link.h"
#include <string.h>

#define REPLY_TIMEOUT_MS 30u
#define SAVE_TIMEOUT_MS 250u /* the control MCU may be erasing flash */
#define GAP_MS 2u

void link_init(hmi_link_t *l) { memset(l, 0, sizeof *l); }

int link_ctrl_fresh(const hmi_link_t *l, uint32_t now)
{
    return l->st_seen && (uint32_t)(now - l->st_ms) <= LINK_FRESH_MS;
}

int link_meas_valid(const hmi_link_t *l, uint32_t now)
{
    return l->meas_seen && (uint32_t)(now - l->meas_ms) + l->meas.age_ms <= LINK_MEAS_FRESH_MS &&
           (l->meas.flags & MF_VALID) && l->meas.cfg_rev == l->st.cfg_rev;
}

int link_active(const hmi_link_t *l)
{
    return l->st.state == ST_STARTING || l->st.state == ST_RAMP_DONE || l->st.state == ST_RUNNING;
}

void link_stop(hmi_link_t *l, uint32_t now)
{
    l->stop = 1;
    l->stop_ms = now;
    /* stop outranks a start that is still waiting for transmission */
    if (l->tx == TX_QUEUED && l->tx_type == MSG_CTRL_CMD) l->tx = TX_IDLE;
}

int link_cmd(hmi_link_t *l, uint8_t cmd, uint32_t now)
{
    if (l->tx == TX_QUEUED || l->tx == TX_WAIT || l->stop || !link_ctrl_fresh(l, now)) return 0;
    l->tx = TX_QUEUED;
    l->tx_type = MSG_CTRL_CMD;
    l->tx_id = cmd;
    l->tx_tries = 1; /* start and reset are never repeated automatically (COM-02) */
    return 1;
}

int link_param_set(hmi_link_t *l, uint8_t id, int32_t value, uint16_t code)
{
    if (l->tx == TX_QUEUED || l->tx == TX_WAIT) return 0;
    l->tx = TX_QUEUED;
    l->tx_type = MSG_PARAM_SET;
    l->tx_id = id;
    l->tx_value = value;
    l->tx_code = code;
    l->tx_tries = 3; /* same request ID each time, executed at most once */
    l->tx_seq = 0;
    return 1;
}

static uint8_t send(hmi_link_t *l, uint32_t now, uint8_t *out, uint8_t dst, uint8_t type, const uint8_t *p, uint8_t len,
                    uint16_t seq)
{
    l->busy = 1;
    l->busy_type = type;
    l->busy_seq = seq;
    l->busy_ms = now;
    /* request transmission takes about 0.18 ms per byte */
    l->busy_limit = (type == MSG_PARAM_SET ? SAVE_TIMEOUT_MS : REPLY_TIMEOUT_MS) + len / 5u;
    return proto_build(out, dst, NODE_HMI, type, seq, p, len);
}

static uint16_t new_seq(hmi_link_t *l)
{
    if (++l->seq == 0) l->seq = 1;
    return l->seq;
}

static uint8_t send_tx(hmi_link_t *l, uint32_t now, uint8_t *out)
{
    uint8_t p[7];
    if (l->tx_type == MSG_CTRL_CMD) {
        l->tx_seq = new_seq(l);
        p[0] = l->tx_id;
        put_u16(p + 1, l->st.session);
        put_u32(p + 3, l->st.tick); /* proves the operator saw a current state */
    } else {
        if (l->tx_seq == 0) l->tx_seq = new_seq(l);
        p[0] = l->tx_id;
        put_u32(p + 1, (uint32_t)l->tx_value);
        put_u16(p + 5, l->tx_code);
    }
    l->tx = TX_WAIT;
    l->tx_tries--;
    return send(l, now, out, NODE_CTRL, l->tx_type, p, 7, l->tx_seq);
}

static uint8_t send_ctrl_poll(hmi_link_t *l, uint32_t now, uint8_t *out)
{
    uint8_t p[3 + MEAS_DATA_LEN];
    uint32_t age = now - l->meas_ms;
    p[0] = l->stop ? POLL_STOP : 0u;
    if (!l->meas_seen || age > 5000u) {
        put_u16(p + 1, AGE_INVALID);
        return send(l, now, out, NODE_CTRL, MSG_CTRL_POLL, p, 3, new_seq(l));
    }
    put_u16(p + 1, (uint16_t)age);
    memcpy(p + 3, l->meas_raw, MEAS_DATA_LEN);
    return send(l, now, out, NODE_CTRL, MSG_CTRL_POLL, p, sizeof p, new_seq(l));
}

static uint8_t send_meas_poll(hmi_link_t *l, uint32_t now, uint8_t *out)
{
    uint8_t p[MEAS_CFG_LEN + 2];
    memset(p, 0, sizeof p);
    if (l->cfg_rev) memcpy(p, l->cfg, MEAS_CFG_LEN);
    p[MEAS_CFG_LEN] = l->st.state;
    p[MEAS_CFG_LEN + 1] = (uint8_t)link_ctrl_fresh(l, now);
    return send(l, now, out, NODE_MEAS, MSG_MEAS_POLL, p, sizeof p, new_seq(l));
}

uint8_t link_tick(hmi_link_t *l, uint32_t now, uint8_t *out)
{
    if (l->busy) {
        if ((uint32_t)(now - l->busy_ms) < l->busy_limit) return 0;
        l->busy = 0;
        l->idle_ms = now;
        l->timeouts++;
        if (l->tx == TX_WAIT && l->busy_seq == l->tx_seq) l->tx = l->tx_tries ? TX_QUEUED : TX_TIMEOUT;
    }
    if ((uint32_t)(now - l->idle_ms) < GAP_MS) return 0;

    /* hold the stop request until the control MCU reports that it has stopped */
    if (l->stop && link_ctrl_fresh(l, now) && !link_active(l) && (uint32_t)(now - l->stop_ms) > 300u) l->stop = 0;
    if (l->stop && l->slot != 1u) {
        l->slot = 1;
        return send_ctrl_poll(l, now, out);
    }
    if (l->tx == TX_QUEUED && !(l->tx_type == MSG_CTRL_CMD && l->stop)) return send_tx(l, now, out);

    switch (l->slot) {
    case 0:
        l->slot = 1;
        return send_ctrl_poll(l, now, out);
    case 1:
        l->slot = 2;
        return send_meas_poll(l, now, out);
    default:
        l->slot = 0;
        if (l->st_seen && l->st.cfg_rev != l->cfg_rev)
            return send(l, now, out, NODE_CTRL, MSG_MEAS_CFG_GET, 0, 0, new_seq(l));
        if (l->want != P_NONE && l->want < P_COUNT) {
            uint8_t id = l->want;
            l->want = P_NONE;
            return send(l, now, out, NODE_CTRL, MSG_PARAM_GET, &id, 1, new_seq(l));
        }
        l->slot = 1;
        return send_ctrl_poll(l, now, out);
    }
}

void link_rx(hmi_link_t *l, const proto_frame_t *f, uint32_t now)
{
    param_value_t v;
    if (f->dst != NODE_HMI || !l->busy || f->seq != l->busy_seq) return; /* late or foreign */

    switch (f->type) {
    case MSG_CTRL_STATUS: {
        ctrl_status_t s;
        if (l->busy_type != MSG_CTRL_POLL || !ctrl_status_get(f->payload, f->len, &s)) return;
        if (!l->st_seen || s.session != l->st.session) { /* control MCU restarted */
            memset(l->pv_ok, 0, sizeof l->pv_ok);
            l->cfg_rev = 0;
        }
        l->st = s;
        l->st_ms = now;
        l->st_seen = 1;
        break;
    }
    case MSG_MEAS_DATA:
        if (l->busy_type != MSG_MEAS_POLL || !meas_data_get(f->payload, f->len, &l->meas)) return;
        memcpy(l->meas_raw, f->payload, MEAS_DATA_LEN);
        l->meas_ms = now;
        l->meas_seen = 1;
        break;
    case MSG_MEAS_CFG:
        if (l->busy_type != MSG_MEAS_CFG_GET || f->len != MEAS_CFG_LEN) return;
        memcpy(l->cfg, f->payload, MEAS_CFG_LEN);
        l->cfg_rev = get_u16(f->payload);
        break;
    case MSG_PARAM_VALUE:
        if (!param_value_get(f->payload, f->len, &v)) return;
        if (l->busy_type == MSG_PARAM_SET) {
            if (v.id != l->tx_id) return;
            l->tx_result = v.result;
            /* success only if the stored value is the requested one */
            if (v.result == RES_OK && !(g_param_info[v.id].flags & PF_SECRET) && v.value != l->tx_value)
                l->tx_result = RES_NVM;
            l->tx = TX_DONE;
        } else if (l->busy_type != MSG_PARAM_GET) {
            return;
        }
        if (v.id < P_COUNT && v.id != P_NONE) {
            l->pv[v.id] = v;
            l->pv_ok[v.id] = 1;
        }
        break;
    case MSG_CTRL_ACK:
        if (l->busy_type != MSG_CTRL_CMD || f->len != 2u || f->payload[0] != l->tx_id) return;
        l->tx_result = f->payload[1];
        l->tx = TX_DONE;
        break;
    default:
        return;
    }
    l->busy = 0;
    l->idle_ms = now;
}
