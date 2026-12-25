/* Firing scheduler. The board has ONE gate line per phase, shared by the two
 * antiparallel SCRs, so the six firing events per cycle are produced as two gate
 * windows per phase. The SCR that is forward biased turns on.
 *
 * Window: [alpha, alpha + 60 deg + margin] after each zero crossing of the phase
 * voltage. The extra 60 degrees re-gates the phase while the next phase fires,
 * which a three-wire load needs in order to have a return path, and also covers a
 * lagging motor current that has not reached zero at alpha.
 *
 * At small angles the window is made longer: it never closes before GS_HOLD_X10. The
 * current of a motor without load crosses zero up to 90 degrees after the voltage. If
 * the gate were already off at that moment, the opposite SCR would not take over: each
 * pair would conduct in one direction only and feed direct current into the motor.
 * At GS_FULL_X10 and below the gates stay on continuously. The voltage is practically full
 * there, and with continuous gating a disturbed motor current returned to symmetry in
 * every simulated case (docs/FSD_Technical_Thesis.pdf, section 5.5).
 * The gate drive may switch off late (RC element on the board). alpha + window + delay must stay
 * below 210 degrees, where the line voltage reverses while two phases are gated. The menu limits
 * the initial angle to 120 degrees for this reason.
 * With GS_ALPHA_MAX the window closes long before the opposite SCR's own window. */
#ifndef GATE_SCHED_H
#define GATE_SCHED_H

#include <stdint.h>
#include "phase_sync.h"

/* Firing angle limits and window width, in 0.1 degree.
 * SAFETY: maximum angle + window must stay clearly below 180 + minimum usable angle of
 * the opposite SCR, because both SCRs of a pair share one gate line. Do not raise
 * GS_ALPHA_MAX_X10 or GS_WINDOW_X10 without checking this again. */
#define GS_ALPHA_MIN_X10 50u
#define GS_ALPHA_MAX_X10 1400u
#define GS_WINDOW_X10 650u
/* Earliest end of a window: 90 degrees (largest possible lag) + 15 degrees margin */
#ifndef GS_HOLD_X10 /* the simulation in docs/thesis overrides these two */
#define GS_HOLD_X10 1050u
#endif
/* At this firing angle and below: gates on without interruption */
#ifndef GS_FULL_X10
#define GS_FULL_X10 300u
#endif

typedef struct {
    uint16_t next[3]; /* time of the next event, us: load into the compare register */
    uint8_t on[3];
    uint8_t full;     /* 1 = gates stay on continuously */
    uint16_t alpha_x10;
} gate_sched_t;

void gs_set(gate_sched_t *g, uint16_t alpha_x10, int full);
void gs_begin(gate_sched_t *g, const phase_sync_t *s, uint16_t now);
/* Handle the compare event of one phase; returns the new gate level. */
int gs_event(gate_sched_t *g, const phase_sync_t *s, int phase, uint16_t now);

#endif
