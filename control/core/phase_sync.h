/* Mains synchronisation from the three opto "Sync" square waves (CTL-02).
 *
 * Sync_x is high while phase x is positive with respect to N. The opto needs some
 * forward current before it switches, so the pulse is narrower than 180 degrees at
 * BOTH ends. Using the pulse centre (the voltage peak) cancels that error:
 * zero crossing = centre - T/4.
 *
 * Times are free-running 16-bit microseconds. Call every function from one
 * interrupt priority level only. */
#ifndef PHASE_SYNC_H
#define PHASE_SYNC_H

#include <stdint.h>

/* Accepted mains period in microseconds. Outside this range there is no valid sync
 * and therefore no firing. */
#define PS_PERIOD_MIN 15100u /* 66.2 Hz */
#define PS_PERIOD_MAX 22300u /* 44.8 Hz */
/* Good cycles needed in a row before the sync counts as valid */
#define PS_GOOD_CYCLES 5u
/* No complete pulse for this time (ms) = sync lost, gates off */
#define PS_STALE_MS 30u

typedef struct {
    uint16_t rise, zc;       /* last rising edge; last positive zero crossing */
    uint32_t rise_ms, last_ms;
    uint16_t period;
    uint16_t next_zc;        /* upcoming negative-going zero crossing (180 deg) */
    uint8_t have_rise, level, good;
} ps_phase_t;

typedef struct {
    ps_phase_t ph[3];
    int16_t offset_x10;      /* user trim, 0.1 degree */
    uint16_t period;         /* mean of three phases, us */
    int8_t seq;              /* +1 ABC, -1 ACB, 0 unknown */
    uint8_t valid;
} phase_sync_t;

void ps_init(phase_sync_t *s);
void ps_edge(phase_sync_t *s, int phase, int level, uint16_t t_us, uint32_t now_ms);
void ps_poll(phase_sync_t *s, uint32_t now_ms); /* once per ms */

#endif
