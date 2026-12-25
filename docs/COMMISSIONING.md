# Commissioning

This is the short version. `GUIDE.md` has every step with its expected result, and the
troubleshooting tables.

As delivered the firmware refuses every start and generates no firing pulses:
`BOARD_HW_CONFIRMED` is 0 in `board_ctrl.h` and `board_meas.h`, and the LCD shows
硬件未确认.

**This lock does not protect against a wrong gate polarity.** The gate pins are driven
to the "off" level (high) from power-up. If the drive circuit on your board differs from
the sheet, that level could turn the SCRs on. Do step 2 and disconnect the gate leads
before the first power-up with mains connected.

Qualified personnel only. Steps 1–3 need no mains.

1. Check every pin in `HARDWARE.md` against the original schematics. The
   check lists are at the top of the three `board_*.h` files. Measurement board:
   correct the pins in `board_meas.h`. Control and display boards: the pins are in
   `target/main.c`; search for `PIN CHECK`.
2. Check the gate drive: U19 must be a 74HCT04 or 74HC04, and its pins 4, 8 and 12 must be
   high at rest (`GUIDE.md`, stage 5). The firmware is set to pin low = SCR on.
3. Build with `BOARD_HW_CONFIRMED` = 1. **Disconnect the gate leads.** With a scope,
   confirm that all three gate lines stay inactive at power-up, in reset and during
   programming.
4. Feed the sensing inputs with the real mains voltage through 1 A fuses, gate leads and
   motor disconnected. A low test voltage cannot drive the sync optocouplers through
   their 120 kOhm resistors, and the undervoltage limit would block the start. Check
   polarity, 120° spacing, firing angle error (target 1°), the ramp, and that pulses
   stop when a sync input is removed. Correct a constant error with 同步偏移.
5. Calibrate current and voltage against a true-RMS meter (电流校准, 电压校准). Enter
   互感变比 as primary amperes per milliampere through the 1 kΩ burden:
   for 300 A/5 A followed by 5 A/2.5 mA it is 120.0.
6. In the menu, confirm every parameter shown as 未确认. The values offered are
   editor pre-fills, not recommendations. The factory access code is 0000; set your
   own first. The start stays blocked until all of them are confirmed.
7. Only then start staged tests with a small motor, with an independent emergency
   stop and short-circuit protection fitted.

A debugger that halts the control MCU does not stop conduction. Do not set
breakpoints with power applied.

## Notes for operation

- DO1 closes the main contactor as soon as the device is healthy, before START.
- Connect the sensing wires before the main contactor. Behind it, a fault removes the
  sync, and faults such as E01 cannot be reset without a power cycle.
- Stop is a coast stop. The STOP key is not an emergency stop.
- After power-up, a trip or a stop, the restart delay must run out before the next
  start. The thermal model assumes a warm motor after a reset.
- 完成电流: the start counts as finished when the current falls below this share of
  rated current. Otherwise it trips at 最长启动.
