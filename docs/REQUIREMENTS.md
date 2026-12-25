# Requirement status

**Sim** = passes in host simulation or CPU emulation. Nothing here has been tested on
hardware, and no requirement is closed until its test in section 7 has been done.

| ID | Status | Where / what is missing |
|---|---|---|
| HW-01…04 | Not software | See `HARDWARE.md`, findings 1, 2 and 10 |
| HW-05 | Partly | Pin maps written; unverified pins listed |
| CTL-01 | Sim | `ctrl_app.c`, `test_system.c` |
| CTL-02 | Sim | Three shared gate lines instead of six. 45–65 Hz, both sequences, opto thresholds to 14°: worst error 0.04° in the algorithm. Interrupt latency adds microseconds: measure on the board |
| CTL-03 | Sim | Linear and S-curve, monotonic |
| CTL-04 | Sim | Start complete only after the current has dropped |
| CTL-05 | Sim | Stop, maximum duration, restart delay, explicit reset |
| MEA-01 | Sim | Needs calibration |
| MEA-02 | Sim | Depends on the 10 µF capacitors, `HARDWARE.md` finding 3 |
| MEA-03 | Sim | ≤1.1 % simulated with nominal parts, update every 100 ms |
| HMI-01…03 | Sim | `ui.c`; key functions as in `board_hmi.h` |
| SW-01 | Partly | Keil projects generated but **not yet opened or built in µVision** |
| SW-02 | Sim | Data-driven menu, 1,024-byte framebuffer |
| SW-03 | Partly | Clang -Os: flash 9/6/14 %, static RAM 4/8/10 %, plus 2 KB stack. Worst-case stack and timing to be measured |
| COM-01, 02 | Sim | `PROTOCOL.md`, `test_proto.c` |
| SAFE-01 | Not software | Risk assessment. DO1 offers a contactor permissive |
| SAFE-02 | Sim | Protection table below. Short circuit needs fuses |
| SAFE-03 | Sim | Reset, bus loss, stuck START key |
| SAFE-04 | Partly | Every protection value must be confirmed on site; values to be calculated |
| SAFE-05 | Sim | Power cut at every flash operation tested. Reset cause and last four faults shown |
| SAFE-06 | Not software | |

## Protection

| Code | Fault | Condition | Delay |
|---|---|---|---|
| E01 | Sync loss | Any phase missing or irregular | gates at once |
| E02 | Phase sequence | Not A-B-C (can be switched off) | at once |
| E03 | Frequency | ±5 % of rated | 200 ms |
| E04 | Measurement lost | Data older than 350 ms or wrong scaling | |
| E05 | Bus lost | No poll for 500 ms | |
| E06 | Overcurrent | Above limit; also trips locally in the measurement MCU after two cycles | 40–90 ms |
| E07 | Overload | I²t, trip class at 7.2 × rated | |
| E08 | Phase loss | Current below 5 % or voltage below 50 % in one phase | 1 s / 0.5 s |
| E09, E10 | Over-/undervoltage | Limits | 200 / 500 ms |
| E11 | Heatsink too hot | Switch closed | 100 ms |
| E12 | Start timeout | Maximum start duration | |
| E13 | SCR shorted | Over 10 % current with gates off | 1–3 s |
| E14 | Sensor | ADC stalled, overrun or clipped | 0–150 ms |
| E16 | Interlock | DI1 open, if enabled | |
| E17 | Unbalance | Limit, above 20 % current | 1 s |
| E18 | No current | Below 5 % after the ramp | 1 s |
| E19 | Contactor | Feedback contact differs from DO1 (code PROPOSED 3, switched off) | 0.2 / 0.5 s |
| E20 | Hardware trip | Trip line low (code PROPOSED 2, switched off) | |

Every fault turns the gates off, opens DO1 and needs a manual reset, which is refused
while the cause is still present.

Not implemented (optional in the specification): soft stop, remote control, bypass
control. Analogue heatsink temperature: code PROPOSED 6, switched off.
