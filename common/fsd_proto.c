#include "fsd_proto.h"
#include <string.h>

uint16_t proto_crc16(const uint8_t *p, uint32_t n)
{
    uint16_t crc = 0xFFFFu; /* CRC-16/CCITT-FALSE */
    while (n--) {
        int i;
        crc = (uint16_t)(crc ^ ((uint16_t)*p++ << 8));
        for (i = 0; i < 8; i++)
            crc = (uint16_t)((crc & 0x8000u) ? ((crc << 1) ^ 0x1021u) : (crc << 1));
    }
    return crc;
}

uint8_t *put_u16(uint8_t *p, uint16_t v)
{
    p[0] = (uint8_t)v;
    p[1] = (uint8_t)(v >> 8);
    return p + 2;
}

uint8_t *put_u32(uint8_t *p, uint32_t v)
{
    return put_u16(put_u16(p, (uint16_t)v), (uint16_t)(v >> 16));
}

uint16_t get_u16(const uint8_t *p) { return (uint16_t)(p[0] | ((uint16_t)p[1] << 8)); }
uint32_t get_u32(const uint8_t *p) { return get_u16(p) | ((uint32_t)get_u16(p + 2) << 16); }

uint8_t proto_build(uint8_t *out, uint8_t dst, uint8_t src, uint8_t type, uint16_t seq,
                    const uint8_t *payload, uint8_t len)
{
    if (len > PROTO_MAX_PAYLOAD) return 0;
    out[0] = PROTO_SOF;
    out[1] = PROTO_VERSION;
    out[2] = dst;
    out[3] = src;
    out[4] = type;
    put_u16(out + 5, seq);
    out[7] = len;
    if (len) memcpy(out + PROTO_HEADER, payload, len);
    put_u16(out + PROTO_HEADER + len, proto_crc16(out + 1, PROTO_HEADER - 1u + len));
    return (uint8_t)(PROTO_HEADER + len + 2u);
}

void proto_parser_init(proto_parser_t *p) { memset(p, 0, sizeof *p); }

/* Drop the leading byte and restart at the next SOF already buffered, so that a
 * false SOF in noise cannot swallow the genuine frame behind it. */
static void resync(proto_parser_t *p)
{
    uint8_t i = 1;
    while (i < p->pos && p->buf[i] != PROTO_SOF) i++;
    p->pos = (uint8_t)(p->pos - i);
    memmove(p->buf, p->buf + i, p->pos);
    p->errors++;
}

int proto_feed(proto_parser_t *p, uint8_t byte, uint32_t now_ms, proto_frame_t *f)
{
    if (p->pos && (uint32_t)(now_ms - p->last_ms) > PROTO_BYTE_GAP_MS) {
        p->pos = 0;
        p->errors++;
    }
    p->last_ms = now_ms;
    if (p->pos == 0 && byte != PROTO_SOF) return 0;
    p->buf[p->pos++] = byte;

    while (p->pos) {
        uint8_t len, total;
        if (p->buf[0] != PROTO_SOF || (p->pos >= 2 && p->buf[1] != PROTO_VERSION) ||
            (p->pos >= 8 && p->buf[7] > PROTO_MAX_PAYLOAD)) {
            resync(p);
            continue;
        }
        if (p->pos < PROTO_HEADER) return 0;
        len = p->buf[7];
        total = (uint8_t)(PROTO_HEADER + len + 2u);
        if (p->pos < total) return 0;
        if (proto_crc16(p->buf + 1, PROTO_HEADER - 1u + len) != get_u16(p->buf + PROTO_HEADER + len)) {
            resync(p);
            continue;
        }
        f->dst = p->buf[2];
        f->src = p->buf[3];
        f->type = p->buf[4];
        f->seq = get_u16(p->buf + 5);
        f->len = len;
        memcpy(f->payload, p->buf + PROTO_HEADER, len);
        p->pos = (uint8_t)(p->pos - total);
        memmove(p->buf, p->buf + total, p->pos);
        return 1;
    }
    return 0;
}

uint8_t ctrl_status_put(uint8_t *p, const ctrl_status_t *s)
{
    p = put_u32(p, s->tick);
    p = put_u16(p, s->session);
    *p++ = s->state;
    *p++ = s->fault;
    p = put_u16(p, s->inhibit);
    p = put_u16(p, s->alpha_x10);
    *p++ = s->progress;
    *p++ = s->thermal;
    *p++ = s->flags;
    *p++ = s->reset_cause;
    p = put_u16(p, s->freq_x100);
    p = put_u16(p, s->cfg_rev);
    p = put_u16(p, s->fw);
    p = put_u32(p, s->starts);
    p = put_u32(p, s->run_minutes);
    memcpy(p, s->last_fault, 4);
    put_u16(p + 4, s->restart_s);
    return CTRL_STATUS_LEN;
}

int ctrl_status_get(const uint8_t *p, uint8_t len, ctrl_status_t *s)
{
    if (len != CTRL_STATUS_LEN || p[6] >= 8u) return 0;
    s->tick = get_u32(p);
    s->session = get_u16(p + 4);
    s->state = p[6];
    s->fault = p[7];
    s->inhibit = get_u16(p + 8);
    s->alpha_x10 = get_u16(p + 10);
    s->progress = p[12];
    s->thermal = p[13];
    s->flags = p[14];
    s->reset_cause = p[15];
    s->freq_x100 = get_u16(p + 16);
    s->cfg_rev = get_u16(p + 18);
    s->fw = get_u16(p + 20);
    s->starts = get_u32(p + 22);
    s->run_minutes = get_u32(p + 26);
    memcpy(s->last_fault, p + 30, 4);
    s->restart_s = get_u16(p + 34);
    return 1;
}

uint8_t meas_data_put(uint8_t *p, const meas_data_t *m)
{
    int i;
    p = put_u16(p, m->flags);
    for (i = 0; i < 3; i++) p = put_u16(p, m->i_x10[i]);
    for (i = 0; i < 3; i++) p = put_u16(p, m->u_x10[i]);
    for (i = 0; i < 2; i++) p = put_u16(p, m->uo_x10[i]);
    p = put_u16(p, m->i_fast_x10);
    p = put_u16(p, m->freq_x100);
    p = put_u16(p, m->cfg_rev);
    p = put_u16(p, m->age_ms);
    p = put_u16(p, m->fw);
    *p = m->di;
    return MEAS_DATA_LEN;
}

int meas_data_get(const uint8_t *p, uint8_t len, meas_data_t *m)
{
    int i;
    if (len != MEAS_DATA_LEN) return 0;
    m->flags = get_u16(p);
    for (i = 0; i < 3; i++) m->i_x10[i] = get_u16(p + 2 + 2 * i);
    for (i = 0; i < 3; i++) m->u_x10[i] = get_u16(p + 8 + 2 * i);
    for (i = 0; i < 2; i++) m->uo_x10[i] = get_u16(p + 14 + 2 * i);
    m->i_fast_x10 = get_u16(p + 18);
    m->freq_x100 = get_u16(p + 20);
    m->cfg_rev = get_u16(p + 22);
    m->age_ms = get_u16(p + 24);
    m->fw = get_u16(p + 26);
    m->di = p[28];
    return 1;
}

uint8_t meas_cfg_put(uint8_t *p, const meas_cfg_t *c)
{
    p = put_u16(p, c->cfg_rev);
    p = put_u16(p, c->rated_i_x10);
    p = put_u16(p, c->oc_pct);
    p = put_u16(p, c->ct_x10);
    p = put_u16(p, c->cal_i);
    p = put_u16(p, c->cal_u);
    p = put_u16(p, c->rc_x10ms);
    *p = c->rated_freq;
    return MEAS_CFG_LEN;
}

int meas_cfg_get(const uint8_t *p, uint8_t len, meas_cfg_t *c)
{
    if (len != MEAS_CFG_LEN) return 0;
    c->cfg_rev = get_u16(p);
    c->rated_i_x10 = get_u16(p + 2);
    c->oc_pct = get_u16(p + 4);
    c->ct_x10 = get_u16(p + 6);
    c->cal_i = get_u16(p + 8);
    c->cal_u = get_u16(p + 10);
    c->rc_x10ms = get_u16(p + 12);
    c->rated_freq = p[14];
    return 1;
}

uint8_t param_value_put(uint8_t *p, const param_value_t *v)
{
    *p++ = v->id;
    *p++ = v->result;
    *p++ = v->is_set;
    p = put_u32(p, (uint32_t)v->value);
    p = put_u32(p, (uint32_t)v->min);
    put_u32(p, (uint32_t)v->max);
    return PARAM_VALUE_LEN;
}

int param_value_get(const uint8_t *p, uint8_t len, param_value_t *v)
{
    if (len != PARAM_VALUE_LEN) return 0;
    v->id = p[0];
    v->result = p[1];
    v->is_set = p[2];
    v->value = (int32_t)get_u32(p + 3);
    v->min = (int32_t)get_u32(p + 7);
    v->max = (int32_t)get_u32(p + 11);
    return 1;
}
