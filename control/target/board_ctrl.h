/* SCR control board ("Driver" sheet, U32, STM32F103VBT6).
 *
 * ============================ PIN CHECK LIST ============================
 * Compare every row with your schematic BEFORE programming the MCU.
 * The pins are NOT defined in this file: they are fixed in control/target/main.c.
 * Search main.c for "PIN CHECK" to find every place that uses them.
 *
 *   Net      Pin   Direction  Meaning                                  In main.c
 *   ------   ----  ---------  ---------------------------------------  ----------------
 *   Sync_A   PB11  input      high while phase A is positive vs. N     EXTI15_10, timebase_init
 *   Sync_B   PA2   input      high while phase B is positive vs. N     EXTI2, timebase_init
 *   Sync_C   PA4   input      high while phase C is positive vs. N     EXTI4, timebase_init
 *   Sig_A    PB10  input      low while voltage is across SCR pair A   tick_1ms
 *   Sig_B    PA1   input      low while voltage is across SCR pair B   tick_1ms
 *   Sig_C    PA3   input      low while voltage is across SCR pair C   tick_1ms
 *   Dri_A    PE14  output     gate of SCR pair A, LOW = on              gate_init, gate_out
 *   Dri_B    PE12  output     gate of SCR pair B, LOW = on              gate_init, gate_out
 *   Dri_C    PE10  output     gate of SCR pair C, LOW = on              gate_init, gate_out
 *   LCD_TX   PA9   output     USART1 TX, reply to the display board    main
 *   LCD_RX   PA10  input      USART1 RX, from the display board        main
 *   LED      PB12  output     blinks slowly = running, fast = fault    main
 *
 * PROPOSED, not used yet (code switched off with // in main.c):
 *   GATE_PUMP  PB13  output   500 Hz while firing is requested
 *   TRIP_N     PE15  input    low = hardware trip, gates off (TIM1_BKIN)
 *
 * DANGER: Sync_x, Sig_x and Dri_x of one letter must belong to the SAME phase. If two
 * phases are exchanged, the SCRs fire at a wrong angle (120 degrees off) and the
 * current is uncontrolled.
 * ======================================================================== */
#ifndef BOARD_CTRL_H
#define BOARD_CTRL_H

/* SAFETY LOCK.
 *   0 = as delivered: every start is refused and no firing pulses are generated.
 *       The pins are still driven to the "SCR off" level set by BOARD_GATE_ACTIVE_HIGH.
 *       If that setting is wrong, this level means ON: the lock does NOT protect
 *       against a wrong gate polarity.
 *   1 = you have checked all pins above AND the three gate settings below.
 * The measurement board has its own lock in board_meas.h. BOTH must be 1 before
 * the motor can start. Follow docs/COMMISSIONING.md, first test with the gate
 * leads disconnected. */
#ifndef BOARD_HW_CONFIRMED
#define BOARD_HW_CONFIRMED 0
#endif

/* ---- Gate drive, from the "Driving circuit" sheet ----
 *
 * CPU pin -> U19 inverter -> 10k / C17 -> U19 inverter -> 100R -> LEDs of three MOC3052 in
 * series, supplied from +5V. The LEDs light when the last inverter is LOW, and two inverters
 * keep the level: CPU pin LOW = SCR on, CPU pin HIGH = SCR off. In reset the pin is open and
 * the 5.1k pull-up keeps the SCRs off. */

/* Level on the MCU pin that turns the SCR ON: 0 = pin low fires (this board), 1 = pin high.
 * DANGER: with the wrong value the SCRs receive gate drive while the motor should
 * be OFF, as soon as the outputs are set up at power-up. Before you connect the gate leads,
 * check that U19 pins 4, 8 and 12 are HIGH at rest (docs/GUIDE.md, stage 5). */
#define BOARD_GATE_ACTIVE_HIGH 0

/* 0 = steady level for the whole firing window: right for the optotriacs of this board.
 * Only a drive with pulse transformers needs a pulse train; then enter its frequency in Hz
 * (1100 and above) and the on-time in percent. */
#define BOARD_GATE_CARRIER_HZ 0
#define BOARD_GATE_DUTY_PCT 30

/* SAFETY: 10k and C17 (C21, C25) switch the gate off LATE. The value of C17 is not printed on
 * the sheet. In the simulation a delay of 1 ms at a firing angle of 130 to 140 degrees gave
 * FULL voltage at once instead of a soft start. Therefore the initial angle is limited to
 * 120 degrees in common/fsd_params.c. Do not raise that limit before the delay is measured. */

/* ---- Input polarity ---- */

/* 1 = Sync pin is high in the positive half-wave of its phase. 0 = inverted.
 * With a wrong value the sync is rejected (no start) or the reference is 180 degrees
 * off. Check with a scope against the phase voltage. */
#define BOARD_SYNC_ACTIVE_HIGH 1

/* Level of Sig_x while the SCR pair blocks (mains voltage across it). Used to find a
 * shorted SCR or an open motor lead before a start. */
#define BOARD_SIG_BLOCKING_LEVEL 0

/* ---- Proteus simulation only (Keil target "Proteus", STM32F103R6) ----
 * Proteus has no STM32F103VB, and the R6 has no port E. Only the three gate pins move.
 * All other pins are the same. See simulation/proteus/README.md.
 *   Dri_A PA11 (TIM1_CH4)   Dri_B PB15 (TIM1_CH3N)   Dri_C PB14 (TIM1_CH2N)
 * NEVER program a Proteus build into the real board: its safety lock is open and the
 * example motor data are marked as confirmed. */

#endif
