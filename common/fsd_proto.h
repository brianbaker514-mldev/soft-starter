/* Inter-MCU protocol. See docs/PROTOCOL.md.
 * Multi-byte fields are little-endian and serialised explicitly (COM-01). */
#ifndef FSD_PROTO_H
#define FSD_PROTO_H

#include <stdint.h>

#define PROTO_SOF 0xA5u
#define PROTO_VERSION 1u
#define PROTO_HEADER 8u /* SOF VER DST SRC TYPE SEQ_L SEQ_H LEN */
#define PROTO_MAX_PAYLOAD 48u
#define PROTO_MAX_FRAME (PROTO_HEADER + PROTO_MAX_PAYLOAD + 2u)
#define PROTO_BAUD 57600u
#define PROTO_BYTE_GAP_MS 5u /* silence after which a partial frame is dropped */

enum { NODE_HMI = 1, NODE_CTRL = 2, NODE_MEAS = 3 };

enum {
    MSG_CTRL_POLL = 0x10,   /* HMI -> control: stop flag + relayed measurement */
    MSG_CTRL_STATUS = 0x11,
    MSG_CTRL_CMD = 0x12,    /* start / fault reset */
    MSG_CTRL_ACK = 0x13,
    MSG_PARAM_GET = 0x14,
    MSG_PARAM_SET = 0x15,
    MSG_PARAM_VALUE = 0x16,
    MSG_MEAS_CFG_GET = 0x17, /* HMI -> control */
    MSG_MEAS_CFG = 0x18,
    MSG_MEAS_POLL = 0x20,   /* HMI -> measurement: scaling + control state */
    MSG_MEAS_DATA = 0x21
};

enum { CMD_START = 1, CMD_FAULT_RESET = 2 };

#define POLL_STOP 0x01u
#define AGE_INVALID 0xFFFFu

typedef struct {
    uint8_t dst, src, type, len;
    uint16_t seq;
    uint8_t payload[PROTO_MAX_PAYLOAD];
} proto_frame_t;

typedef struct {
    uint8_t buf[PROTO_MAX_FRAME];
    uint8_t pos;
    uint32_t last_ms;
    uint16_t errors;
} proto_parser_t;

typedef struct {
    uint32_t tick;
    uint16_t session;
    uint8_t state, fault;
    uint16_t inhibit;
    uint16_t alpha_x10;
    uint8_t progress;     /* % of ramp */
    uint8_t thermal;      /* % of overload trip level */
    uint8_t flags;        /* CF_* */
    uint8_t reset_cause;  /* RST_* */
    uint16_t freq_x100;
    uint16_t cfg_rev;
    uint16_t fw;
    uint32_t starts;
    uint32_t run_minutes;
    uint8_t last_fault[4];
    uint16_t restart_s;
} ctrl_status_t;
#define CTRL_STATUS_LEN 36u

typedef struct {
    uint16_t flags;       /* MF_* */
    uint16_t i_x10[3];    /* A */
    uint16_t u_x10[3];    /* supply phase to neutral, V */
    uint16_t uo_x10[2];   /* motor side AB, BC, V */
    uint16_t i_fast_x10;  /* highest single-cycle RMS in the window, A */
    uint16_t freq_x100;
    uint16_t cfg_rev;     /* scaling revision used for this data */
    uint16_t age_ms;      /* time since the window closed */
    uint16_t fw;
    uint8_t di;
} meas_data_t;
#define MEAS_DATA_LEN 29u

typedef struct {
    uint16_t cfg_rev;     /* 0 = no usable configuration */
    uint16_t rated_i_x10;
    uint16_t oc_pct;
    uint16_t ct_x10;      /* primary A per mA of burden current */
    uint16_t cal_i;       /* 0.1 % */
    uint16_t cal_u;
    uint16_t rc_x10ms;    /* burden R*C, 0.1 ms */
    uint8_t rated_freq;
} meas_cfg_t;
#define MEAS_CFG_LEN 15u

typedef struct {
    uint8_t id, result, is_set;
    int32_t value, min, max;
} param_value_t;
#define PARAM_VALUE_LEN 15u

uint16_t proto_crc16(const uint8_t *p, uint32_t n);
uint8_t proto_build(uint8_t *out, uint8_t dst, uint8_t src, uint8_t type, uint16_t seq,
                    const uint8_t *payload, uint8_t len);
void proto_parser_init(proto_parser_t *p);
/* Returns 1 when a complete, CRC-checked frame was written to *f. */
int proto_feed(proto_parser_t *p, uint8_t byte, uint32_t now_ms, proto_frame_t *f);

uint8_t *put_u16(uint8_t *p, uint16_t v);
uint8_t *put_u32(uint8_t *p, uint32_t v);
uint16_t get_u16(const uint8_t *p);
uint32_t get_u32(const uint8_t *p);

/* Encoders return the payload length; decoders return 1 on success. */
uint8_t ctrl_status_put(uint8_t *p, const ctrl_status_t *s);
int ctrl_status_get(const uint8_t *p, uint8_t len, ctrl_status_t *s);
uint8_t meas_data_put(uint8_t *p, const meas_data_t *m);
int meas_data_get(const uint8_t *p, uint8_t len, meas_data_t *m);
uint8_t meas_cfg_put(uint8_t *p, const meas_cfg_t *c);
int meas_cfg_get(const uint8_t *p, uint8_t len, meas_cfg_t *c);
uint8_t param_value_put(uint8_t *p, const param_value_t *v);
int param_value_get(const uint8_t *p, uint8_t len, param_value_t *v);

#endif
