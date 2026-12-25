#include "fsd_params.h"

/* Pre-filled values for the PRESENT board: burden 1 kOhm with 10 uF.
 * CT ratio in 0.1 A per mA, filter constant in 0.1 ms. */
#define DEF_CT_RATIO 1200
#define DEF_FILTER_RC 100
/* >>> PROPOSED 5: new current burden. Use it ONLY after R100, R102, R106 = 470 Ohm AND Cp8 to Cp15 = 10 nF.
 * Remove the // from the lines below. A device that already has stored settings keeps them: then
 * also enter 255.3 and 0 in the menu */
//#undef DEF_CT_RATIO
//#undef DEF_FILTER_RC
//#define DEF_CT_RATIO 2553 /* 120 A/mA / 0.47 kOhm = 255.3 */
//#define DEF_FILTER_RC 0   /* no reconstruction: the waveform is no longer smoothed */
/* <<< PROPOSED 5 */

/* Defaults only pre-fill the editor. Every PF_REQUIRED value must be confirmed
 * by an operator before the control MCU permits a start (SAFE-04). */
const param_info_t g_param_info[P_COUNT] = {
    /*                      min    max    def   flags                      dec */
    /* NONE           */ {0, 0, 0, 0, 0},
    /* RATED_CURRENT  */ {50, 2000, 738, PF_REQUIRED, 1},
    /* RATED_VOLTAGE  */ {200, 480, 380, PF_REQUIRED, 0},
    /* RATED_FREQ     */ {50, 60, 50, PF_REQUIRED, 0},
    /* RATED_POWER    */ {10, 750, 400, 0, 1},
    /* 120 is a SAFETY limit: the gate drive switches off late, see board_ctrl.h */
    /* INITIAL_ANGLE  */ {60, 120, 120, PF_REQUIRED, 0},
    /* END_ANGLE      */ {5, 50, 10, 0, 0},
    /* RAMP_TIME      */ {10, 600, 100, PF_REQUIRED, 1},
    /* RAMP_PROFILE   */ {0, 1, 0, 0, 0},
    /* MAX_START      */ {2, 120, 30, PF_REQUIRED | PF_PROTECTED, 0},
    /* RESTART_DELAY  */ {5, 3600, 300, PF_REQUIRED | PF_PROTECTED, 0},
    /* START_DONE     */ {50, 200, 110, PF_REQUIRED, 0},
    /* OVERCURRENT    */ {150, 600, 450, PF_REQUIRED | PF_PROTECTED, 0},
    /* OVERLOAD_CLASS */ {5, 30, 10, PF_REQUIRED | PF_PROTECTED, 0},
    /* OVERVOLT       */ {105, 130, 115, PF_REQUIRED | PF_PROTECTED, 0},
    /* UNDERVOLT      */ {70, 95, 80, PF_REQUIRED | PF_PROTECTED, 0},
    /* UNBALANCE      */ {5, 50, 20, PF_REQUIRED | PF_PROTECTED, 0},
    /* SEQ_CHECK      */ {0, 1, 1, PF_PROTECTED, 0},
    /* SCR_CHECK      */ {0, 1, 1, PF_PROTECTED, 0},
    /* INTERLOCK      */ {0, 1, 0, PF_REQUIRED | PF_PROTECTED, 0},
    /* CT_RATIO       */ {10, 10000, DEF_CT_RATIO, PF_REQUIRED | PF_PROTECTED, 1},
    /* CAL_CURRENT    */ {800, 1200, 1000, PF_PROTECTED, 1},
    /* CAL_VOLTAGE    */ {800, 1200, 1000, PF_PROTECTED, 1},
    /* FILTER_RC      */ {0, 200, DEF_FILTER_RC, PF_PROTECTED, 1},
    /* SYNC_OFFSET    */ {-100, 100, 0, PF_PROTECTED, 1},
    /* ACCESS_CODE    */ {0, 9999, 0, PF_REQUIRED | PF_PROTECTED | PF_SECRET, 0},
};

int param_in_range(uint8_t id, int32_t v)
{
    if (id == P_NONE || id >= P_COUNT) return 0;
    if (id == P_RATED_FREQ) return v == 50 || v == 60;
    return v >= g_param_info[id].min && v <= g_param_info[id].max;
}
