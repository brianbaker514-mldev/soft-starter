/* Parameter identifiers and limits. The control MCU owns the values (COM-02);
 * IDs are stored in flash and used on the bus: append, never renumber. */
#ifndef FSD_PARAMS_H
#define FSD_PARAMS_H

#include <stdint.h>

typedef enum {
    P_NONE = 0,
    P_RATED_CURRENT,  /* 0.1 A */
    P_RATED_VOLTAGE,  /* V line-line */
    P_RATED_FREQ,     /* Hz, 50 or 60 */
    P_RATED_POWER,    /* 0.1 kW, information only */
    P_INITIAL_ANGLE,  /* degrees */
    P_END_ANGLE,      /* degrees */
    P_RAMP_TIME,      /* 0.1 s */
    P_RAMP_PROFILE,   /* 0 linear, 1 S-curve */
    P_MAX_START,      /* s */
    P_RESTART_DELAY,  /* s */
    P_START_DONE,     /* % of rated current */
    P_OVERCURRENT,    /* % of rated current */
    P_OVERLOAD_CLASS, /* s, trip time at 7.2 x rated from cold */
    P_OVERVOLT,       /* % */
    P_UNDERVOLT,      /* % */
    P_UNBALANCE,      /* % */
    P_SEQ_CHECK,      /* 0/1 */
    P_SCR_CHECK,      /* 0/1 */
    P_INTERLOCK,      /* 0/1 external interlock input required */
    P_CT_RATIO,       /* 0.1 primary A per mA burden current */
    P_CAL_CURRENT,    /* 0.1 % */
    P_CAL_VOLTAGE,    /* 0.1 % */
    P_FILTER_RC,      /* 0.1 ms */
    P_SYNC_OFFSET,    /* 0.1 degree, signed */
    P_ACCESS_CODE,    /* write only */
    P_COUNT
} param_id_t;

#define PF_REQUIRED 0x01u  /* must be confirmed on this machine before starting */
#define PF_PROTECTED 0x02u /* access code needed to change */
#define PF_SECRET 0x04u    /* never reported */

typedef struct {
    int32_t min, max, def;
    uint8_t flags;
    uint8_t decimals; /* 0 or 1 */
} param_info_t;

extern const param_info_t g_param_info[P_COUNT];

int param_in_range(uint8_t id, int32_t v);

#endif
