#include "check.h"
#include "fsd_proto.h"
#include <string.h>

static int feed_all(proto_parser_t *p, const uint8_t *b, int n, proto_frame_t *f)
{
    int got = 0, i;
    for (i = 0; i < n; i++) got += proto_feed(p, b[i], 0, f);
    return got;
}

int main(void)
{
    proto_parser_t p;
    proto_frame_t f;
    uint8_t b[PROTO_MAX_FRAME + 8], pl[PROTO_MAX_PAYLOAD], c[PROTO_MAX_FRAME];
    int i, bit, n;
    uint8_t len;

    CHECK(proto_crc16((const uint8_t *)"123456789", 9) == 0x29B1); /* published check value */
    for (i = 0; i < (int)sizeof pl; i++) pl[i] = (uint8_t)(i * 37 + 0xA5);
    for (n = 0; n <= (int)PROTO_MAX_PAYLOAD; n++) {
        proto_parser_init(&p);
        len = proto_build(b, NODE_CTRL, NODE_HMI, 0x55, 0xBEEF, pl, (uint8_t)n);
        CHECK(feed_all(&p, b, len, &f) == 1 && f.len == n && f.seq == 0xBEEF && !memcmp(f.payload, pl, (size_t)n));
    }
    CHECK(proto_build(b, 1, 2, 3, 4, pl, PROTO_MAX_PAYLOAD + 1) == 0);

    /* every single-bit error is rejected */
    len = proto_build(b, NODE_CTRL, NODE_HMI, MSG_CTRL_CMD, 7, pl, 7);
    for (i = 0; i < len * 8; i++) {
        memcpy(c, b, len);
        bit = i & 7;
        c[i / 8] ^= (uint8_t)(1 << bit);
        proto_parser_init(&p);
        CHECK(feed_all(&p, c, len, &f) == 0);
    }
    /* noise containing SOF bytes directly in front does not hide a good frame */
    proto_parser_init(&p);
    {
        static const uint8_t noise[] = {0x00, 0xA5, 0xA5, 0x01, 0xA5, 0x01, 0x02, 0x01, 0x10, 0x00, 0x00, 0x02, 0x11};
        uint8_t all[sizeof noise + PROTO_MAX_FRAME];
        memcpy(all, noise, sizeof noise);
        memcpy(all + sizeof noise, b, len);
        CHECK(feed_all(&p, all, (int)sizeof noise + len, &f) == 1 && f.seq == 7);
    }
    /* truncated frame, silence, then a good frame */
    proto_parser_init(&p);
    for (i = 0; i < 6; i++) CHECK(!proto_feed(&p, b[i], 0, &f));
    n = 0;
    for (i = 0; i < len; i++) n += proto_feed(&p, b[i], 100, &f);
    CHECK(n == 1);

    /* payload codecs */
    {
        ctrl_status_t s, s2;
        meas_data_t m, m2;
        param_value_t v = {9, 3, 1, -100, -2147483647, 2147483647}, v2;
        meas_cfg_t g = {1, 2, 3, 4, 5, 6, 7, 60}, g2;
        memset(&s, 0, sizeof s);
        memset(&s2, 0, sizeof s2);
        s.tick = 0x12345678; s.session = 9; s.state = 3; s.fault = 4; s.inhibit = 0x3FFF; s.alpha_x10 = 1234;
        s.progress = 50; s.thermal = 60; s.flags = 7; s.reset_cause = 0x24; s.freq_x100 = 5001; s.cfg_rev = 77;
        s.fw = 0x100; s.starts = 100000; s.run_minutes = 1234567; s.last_fault[3] = 9; s.restart_s = 3600;
        CHECK(ctrl_status_put(pl, &s) == CTRL_STATUS_LEN && CTRL_STATUS_LEN <= PROTO_MAX_PAYLOAD);
        CHECK(ctrl_status_get(pl, CTRL_STATUS_LEN, &s2) && !memcmp(&s, &s2, sizeof s));
        CHECK(!ctrl_status_get(pl, CTRL_STATUS_LEN - 1, &s2));
        memset(&m, 0, sizeof m);
        memset(&m2, 0, sizeof m2);
        m.flags = 0x55; m.i_x10[2] = 999; m.u_x10[1] = 2201; m.uo_x10[1] = 3800; m.i_fast_x10 = 4000;
        m.freq_x100 = 5000; m.cfg_rev = 3; m.age_ms = 44; m.fw = 1; m.di = 0x15;
        CHECK(meas_data_put(pl, &m) == MEAS_DATA_LEN && meas_data_get(pl, MEAS_DATA_LEN, &m2) && !memcmp(&m, &m2, sizeof m));
        CHECK(param_value_put(pl, &v) == PARAM_VALUE_LEN && param_value_get(pl, PARAM_VALUE_LEN, &v2));
        CHECK(v2.id == 9 && v2.value == -100 && v2.min == v.min && v2.max == v.max);
        CHECK(meas_cfg_put(pl, &g) == MEAS_CFG_LEN && meas_cfg_get(pl, MEAS_CFG_LEN, &g2) && g2.rated_freq == 60 && g2.rc_x10ms == 7);
    }
    DONE();
}
