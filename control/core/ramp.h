/* Open-loop firing-angle trajectory (CTL-03): monotonic, integer only. */
#ifndef RAMP_H
#define RAMP_H
#include <stdint.h>
enum { RAMP_LINEAR = 0, RAMP_S_CURVE = 1 };
uint16_t ramp_angle_x10(uint16_t init_x10, uint16_t end_x10, uint32_t ramp_ms, uint8_t profile,
                        uint32_t elapsed_ms);
#endif
