/* Control MCU application: state machine, permissives, protection, configuration
 * and bus slave. Hardware independent; the target and the host tests supply
 * ctrl_in_t and apply ctrl_gate_t. */
#ifndef CTRL_APP_H
#define CTRL_APP_H

#include <stdint.h>
#include "fsd_codes.h"
#include "fsd_params.h"
#include "fsd_proto.h"
#include "nvm.h"

/* Communication limits in ms. Raising them makes the protection slower.
 * MEAS_MAX_AGE: oldest measurement accepted. COMM_TIMEOUT: silence of the display board
 * that causes a trip. START_ECHO: a start command older than this is refused. */
#define CTRL_MEAS_MAX_AGE_MS 350u
#define CTRL_COMM_TIMEOUT_MS 500u
#define CTRL_START_ECHO_MS 400u

typedef struct {
    uint8_t sync_valid;
    int8_t seq;               /* +1 ABC, -1 ACB */
    uint16_t period_us;
    uint8_t blocking_pct[3];  /* share of time a voltage was seen across each SCR pair */
    uint8_t hw_confirmed;     /* BOARD_HW_CONFIRMED */
    uint8_t hw_trip;          /* hardware trip line active; always 0 without PROPOSED 2 */
} ctrl_in_t;

typedef struct {
    uint8_t enable, full;
    uint16_t alpha_x10;
} ctrl_gate_t;

typedef struct {
    int32_t value[P_COUNT];
    uint32_t set_mask;
    uint32_t starts, run_minutes;
    uint16_t session;
    uint8_t last_fault[4];
} ctrl_config_t;

enum { TM_FREQ, TM_OVERVOLT, TM_UNDERVOLT, TM_UNBAL, TM_OC, TM_CLIP, TM_NOCUR, TM_DONE, TM_LEAK, TM_SCR, TM_COUNT };

typedef struct {
    const nvm_dev_t *nvm;
    ctrl_config_t cfg;
    ctrl_gate_t gate;
    uint8_t state, fault, reset_cause, nvm_failed;
    uint16_t inhibit, cfg_rev;
    uint32_t boot_ms, state_ms, start_ms, tick_ms, run_ms;
    uint32_t restart_from_ms;
    uint8_t restart_active;
    uint8_t stop_seen;
    uint32_t stop_ms;
    /* measurement */
    meas_data_t meas;
    uint32_t meas_ms, poll_ms;
    uint8_t meas_seen, poll_seen;
    float thermal; /* (I/In)^2 filtered */
    uint32_t timer[TM_COUNT];
    uint8_t timer_on[TM_COUNT];
    uint16_t freq_x100;
    uint8_t save_pending;
    /* duplicate suppression */
    uint16_t dup_seq, dup_crc;
    uint32_t dup_ms;
    uint8_t dup_len, dup_type;
    uint8_t dup_reply[PROTO_MAX_FRAME];
} ctrl_app_t;

void ctrl_init(ctrl_app_t *a, const nvm_dev_t *nvm, uint8_t reset_cause, uint32_t now);
void ctrl_tick(ctrl_app_t *a, const ctrl_in_t *in, uint32_t now); /* every 1 ms */
/* Handle a frame; returns the length of the reply written to `reply`, or 0. */
uint8_t ctrl_rx(ctrl_app_t *a, const proto_frame_t *f, uint32_t now, uint8_t *reply);

int ctrl_is_active(const ctrl_app_t *a); /* gates may be enabled */

#endif
