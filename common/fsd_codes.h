/* Shared enumerations: states, faults, inhibits and result codes.
 * These values travel on the bus and are stored in flash: append, never renumber. */
#ifndef FSD_CODES_H
#define FSD_CODES_H

#define FSD_FW_VERSION 0x0100u /* major.minor, BCD-style */

typedef enum {
    ST_INIT = 0,
    ST_INHIBITED, /* a start permissive is missing, see INH_* */
    ST_READY,
    ST_STARTING,  /* firing angle ramp in progress */
    ST_RAMP_DONE, /* ramp finished, acceleration NOT yet proven (CTL-04) */
    ST_RUNNING,   /* current fell below the start-complete threshold */
    ST_STOPPING,
    ST_FAULT,
    ST_COUNT
} fsd_state_t;

typedef enum {
    FLT_NONE = 0,
    FLT_SYNC_LOSS,
    FLT_PHASE_SEQ,
    FLT_FREQUENCY,
    FLT_MEAS_LOST,
    FLT_COMM_LOST,
    FLT_OVERCURRENT,
    FLT_OVERLOAD,
    FLT_PHASE_LOSS,
    FLT_OVERVOLT,
    FLT_UNDERVOLT,
    FLT_OVERTEMP,
    FLT_START_TIMEOUT,
    FLT_SCR_SHORT,
    FLT_SENSOR,
    FLT_CONFIG,
    FLT_INTERLOCK,
    FLT_UNBALANCE,
    FLT_NO_CURRENT,
    FLT_CONTACTOR, /* only with PROPOSED 3 */
    FLT_HW_TRIP,   /* only with PROPOSED 2 */
    FLT_COUNT
} fsd_fault_t;

/* Reasons why a start is not permitted. */
#define INH_NOT_COMMISSIONED 0x0001u /* a required parameter was never confirmed */
#define INH_CONFIG           0x0002u /* inconsistent or unreadable configuration */
#define INH_HW_UNCONFIRMED   0x0004u /* board header still marked unverified */
#define INH_SYNC             0x0008u
#define INH_PHASE_SEQ        0x0010u
#define INH_COMM             0x0020u
#define INH_MEAS             0x0040u
#define INH_VOLTAGE          0x0080u
#define INH_OVERTEMP         0x0100u
#define INH_INTERLOCK        0x0200u
#define INH_SCR              0x0400u /* no blocking voltage seen across an SCR pair */
#define INH_THERMAL          0x0800u /* motor thermal model still hot */
#define INH_RESTART          0x1000u
#define INH_FREQUENCY        0x2000u
#define INH_CONTACTOR        0x4000u /* only with PROPOSED 3 */
#define INH_HW_TRIP          0x8000u /* only with PROPOSED 2 */

typedef enum {
    RES_OK = 0,
    RES_BAD_STATE,
    RES_INHIBITED,
    RES_STALE,
    RES_BAD_ID,
    RES_RANGE,
    RES_ACCESS,
    RES_NVM,
    RES_COUNT
} fsd_result_t;

/* Measurement flags */
#define MF_VALID       0x0001u /* scaling loaded and a complete window available */
#define MF_CLIP        0x0002u /* an ADC input reached full scale */
#define MF_SENSOR      0x0004u /* ADC stalled or reference out of range */
#define MF_OC_TRIP     0x0008u /* latched local overcurrent trip */
#define MF_OVERTEMP    0x0010u
#define MF_INTERLOCK   0x0020u /* external interlock input is healthy */
#define MF_UNCONFIRMED 0x0040u /* measurement pin map still marked unverified */

#define MF_CONTACTOR   0x0080u /* contactor does not follow DO1, only with PROPOSED 3 */

/* Control status flags */
#define CF_COMMISSIONED 0x01u
#define CF_SYNC_OK      0x02u
#define CF_SEQ_ABC      0x04u
#define CF_GATE_ON      0x08u
#define CF_NVM_FAILED   0x10u

/* Reset cause bits (same layout as the top byte of RCC_CSR) */
#define RST_PIN  0x04u
#define RST_POR  0x08u
#define RST_SOFT 0x10u
#define RST_IWDG 0x20u
#define RST_WWDG 0x40u

#endif
