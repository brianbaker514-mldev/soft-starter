/* RMS of a rectified, RC-smoothed sense signal (MEA-02).
 *
 * The board feeds each CT/PT secondary through a bridge rectifier into 1 kOhm in
 * parallel with 10 uF. The ADC therefore sees a heavily smoothed voltage, and its
 * RMS is NOT the RMS of the current: for chopped waveforms the error is tens of
 * percent. Since the secondary is a current source, the rectified current can be
 * recovered from i*R = v + RC*dv/dt, and the true RMS taken from that.
 *
 * rc_samples = RC * sample rate. Set RC to 0 if the capacitor has been removed:
 * the same code then is a plain true-RMS meter. */
#ifndef RMS_H
#define RMS_H

#include <stdint.h>

typedef struct {
    float prev;
    float sum_win, sum_fast;
    float rms_win;           /* last complete 100 ms window, ADC counts */
    float rms_fast;          /* last complete mains cycle */
    uint8_t primed;
} rms_ch_t;

/* Returns the reconstructed instantaneous |x| in counts. */
float rms_add(rms_ch_t *c, float raw, float rc_samples);
void rms_close_window(rms_ch_t *c, uint32_t n);
void rms_close_fast(rms_ch_t *c, uint32_t n);

#endif
