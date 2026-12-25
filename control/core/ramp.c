#include "ramp.h"

/* Firing angle at time elapsed_ms of the ramp. Large angle = low motor voltage, so the
 * angle falls from init (soft) to end (nearly full voltage). Values in 0.1 degree.
 * Open loop: the ramp follows the time only, the current is not controlled. */
uint16_t ramp_angle_x10(uint16_t init_x10, uint16_t end_x10, uint32_t ramp_ms, uint8_t profile,
                        uint32_t elapsed_ms)
{
    uint32_t x, span;
    if (elapsed_ms >= ramp_ms || init_x10 <= end_x10) return end_x10;
    span = (uint32_t)(init_x10 - end_x10);
    x = elapsed_ms * 32768u / ramp_ms; /* ramp_ms <= 60000, no overflow */
    if (profile == RAMP_S_CURVE)       /* 3x^2 - 2x^3; early rounding would break monotonicity */
        x = (uint32_t)(((uint64_t)x * x * (3u * 32768u - 2u * x)) >> 30);
    return (uint16_t)(init_x10 - ((span * x) >> 15));
}
