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
 *   Ctr_A    PE14  output     gate of SCR pair A (TIM1_CH4)            gate_init, gate_out
 *   Ctr_B    PE12  output     gate of SCR pair B (TIM1_CH3N)           gate_init, gate_out
 *   Ctr_C    PE10  output     gate of SCR pair C (TIM1_CH2N)           gate_init, gate_out
 *   LCD_TX   PA9   output     USART1 TX, reply to the display board    main
 *   LCD_RX   PA10  input      USART1 RX, from the display board        main
 *   LED      PB12  output     blinks slowly = running, fast = fault    main
 *
 * DANGER: Sync_x, Sig_x and Ctr_x of one letter must belong to the SAME phase. If two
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

/* ---- Gate drive: take these three from driver_circuit.SchDoc (UNVERIFIED) ---- */

/* Level on the MCU pin that turns the SCR ON.
 *   1 = pin high fires,  0 = pin low fires (for example an inverting transistor).
 * DANGER: with the wrong value the SCRs receive gate drive while the motor should
 * be OFF, as soon as the outputs are set up at power-up. Check with a scope first. */
#define BOARD_GATE_ACTIVE_HIGH 1

/* Pulse train frequency in Hz inside each firing window.
 *   Pulse transformer: needs a pulse train; a steady level saturates the core.
 *                      Use the frequency the transformer is made for.
 *   Optocoupler/direct drive: 0 = steady level for the whole window.
 * Valid: 0, or 1100 and above (16-bit timer clocked at 72 MHz). */
#define BOARD_GATE_CARRIER_HZ 10000

/* On-time of each pulse in percent. 30 % of 100 us = 30 us per pulse. The pulse must
 * be long enough for the SCR to latch, the pause long enough for the transformer
 * core to reset. Not used when BOARD_GATE_CARRIER_HZ is 0. */
#define BOARD_GATE_DUTY_PCT 30

/* ---- Input polarity ---- */

/* 1 = Sync pin is high in the positive half-wave of its phase. 0 = inverted.
 * With a wrong value the sync is rejected (no start) or the reference is 180 degrees
 * off. Check with a scope against the phase voltage. */
#define BOARD_SYNC_ACTIVE_HIGH 1

/* Level of Sig_x while the SCR pair blocks (mains voltage across it). Used to find a
 * shorted SCR or an open motor lead before a start. */
#define BOARD_SIG_BLOCKING_LEVEL 0

#endif
