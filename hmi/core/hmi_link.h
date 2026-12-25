/* Bus master. The HMI polls both other MCUs, relays the measurement to the
 * control MCU and runs one operator transaction at a time. */
#ifndef HMI_LINK_H
#define HMI_LINK_H

#include <stdint.h>
#include "fsd_codes.h"
#include "fsd_params.h"
#include "fsd_proto.h"

#define LINK_FRESH_MS 500u
#define LINK_MEAS_FRESH_MS 1000u

typedef enum { TX_IDLE = 0, TX_QUEUED, TX_WAIT, TX_DONE, TX_TIMEOUT } tx_state_t;

typedef struct {
    ctrl_status_t st;
    uint32_t st_ms;
    uint8_t st_seen;
    meas_data_t meas;
    uint8_t meas_raw[MEAS_DATA_LEN];
    uint32_t meas_ms;
    uint8_t meas_seen;
    uint8_t cfg[MEAS_CFG_LEN]; /* opaque scaling block, control -> measurement */
    uint16_t cfg_rev;          /* 0 = none */
    /* parameter cache */
    param_value_t pv[P_COUNT];
    uint8_t pv_ok[P_COUNT];
    uint8_t want;              /* parameter the UI would like refreshed */
    /* operator transaction */
    tx_state_t tx;
    uint8_t tx_type, tx_id, tx_result, tx_tries;
    int32_t tx_value;
    uint16_t tx_code, tx_seq;
    uint8_t stop;              /* stop request latch */
    uint32_t stop_ms;
    /* outstanding request */
    uint8_t busy, busy_type, slot;
    uint16_t seq, busy_seq;
    uint32_t busy_ms, idle_ms, busy_limit;
    uint32_t timeouts;
} hmi_link_t;

void link_init(hmi_link_t *l);
/* Call often; returns the length of a frame to transmit (written to out), or 0. */
uint8_t link_tick(hmi_link_t *l, uint32_t now, uint8_t *out);
void link_rx(hmi_link_t *l, const proto_frame_t *f, uint32_t now);

int link_ctrl_fresh(const hmi_link_t *l, uint32_t now);
int link_meas_valid(const hmi_link_t *l, uint32_t now);
int link_active(const hmi_link_t *l); /* starting or running, by last status */

void link_stop(hmi_link_t *l, uint32_t now);
int link_cmd(hmi_link_t *l, uint8_t cmd, uint32_t now);
int link_param_set(hmi_link_t *l, uint8_t id, int32_t value, uint16_t code);
#endif
