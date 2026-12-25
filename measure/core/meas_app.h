/* Measurement MCU application: RMS, frequency, local overcurrent trip, relay
 * logic and bus slave. Hardware independent. */
#ifndef MEAS_APP_H
#define MEAS_APP_H

#include <stdint.h>
#include "fsd_codes.h"
#include "fsd_proto.h"
#include "rms.h"

enum { CH_IA, CH_IB, CH_IC, CH_UA, CH_UB, CH_UC, CH_UAB, CH_UBC, CH_COUNT };

#define MEAS_FS_HZ 4000u        /* processing rate, after averaging in the target layer */
#define MEAS_WINDOW 400u        /* 100 ms = 5 cycles at 50 Hz, 6 cycles at 60 Hz */
#define MEAS_CLIP_COUNTS 4080.0f
#define MEAS_LINK_TIMEOUT_MS 500u
#define MEAS_FAN_RUNON_MS 120000u

/* contactor compared with DO1; always CONTACTOR_OK without PROPOSED 3 */
enum { CONTACTOR_OK, CONTACTOR_NOT_CLOSED, CONTACTOR_WELDED };

typedef struct {
    uint8_t overtemp;     /* 1 = a heatsink switch has operated */
    uint8_t interlock_ok; /* 1 = external interlock closed */
    uint8_t di;           /* raw input bits for display */
    uint8_t sensor_ok;    /* ADC running and reference plausible */
    uint8_t hw_confirmed;
    uint8_t contactor;    /* CONTACTOR_x */
} meas_in_t;

typedef struct {
    uint8_t healthy;      /* DO1: contactor permissive, energised only when healthy */
    uint8_t ramp_done;    /* DO2: signal only, NOT a bypass command (HW-04) */
    uint8_t fault;        /* DO3 */
    uint8_t fan;
} meas_out_t;

typedef struct {
    rms_ch_t ch[CH_COUNT];
    meas_cfg_t cfg;
    meas_in_t in;
    meas_out_t out;
    uint32_t n_win, n_fast;
    uint8_t clip_now, clip, cfg_ok, window_ok, skip_windows;
    uint8_t oc_count, oc_trip;
    float fast_max_win, fast_max;
    uint32_t window_ms;
    /* frequency from the rectified phase A voltage */
    float f_prev, f_first, f_last, f_time;
    uint8_t f_armed;
    uint32_t f_count;
    uint16_t freq_x100;
    /* control MCU state as relayed by the HMI */
    uint8_t ctrl_state, ctrl_fresh, link_seen;
    uint32_t link_ms, fan_ms;
    uint8_t fan_on;
} meas_app_t;

void meas_init(meas_app_t *a);
void meas_sample(meas_app_t *a, const float raw[CH_COUNT], uint32_t now); /* at MEAS_FS_HZ */
void meas_tick(meas_app_t *a, const meas_in_t *in, uint32_t now);         /* every 1..10 ms */
uint8_t meas_rx(meas_app_t *a, const proto_frame_t *f, uint32_t now, uint8_t *reply);

#endif
