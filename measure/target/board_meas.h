/* Measurement board ("Main CPU" sheet, STM32F103VBT6).
 *
 * ============================ PIN CHECK LIST ============================
 * Compare every line with your schematic BEFORE programming the MCU.
 * "UNVERIFIED" = not confirmed yet. Still open: DI_2 and DI_3.
 * "confirmed"  = pin number given by the hardware owner on 2026-12-25.
 * "pin" is the number on the chip package (LQFP100).
 *
 * Pins defined in THIS file (change them here only): analog inputs, digital inputs,
 * heatsink switch, relays, fan.
 * Pins fixed in measure/target/main.c (search for "PIN CHECK"):
 *   LCD_TX   PC10  USART3 TX, reply to the display board
 *   LCD_RX   PC11  USART3 RX, from the display board
 *   LED      PE2   blinks while the program runs
 *   485_DIR  PA8   pin 67, held low = RS-485 chip only receives (confirmed)
 * Known, but not used by the program (all confirmed):
 *   485_TX   PA9   pin 68, USART1 TX
 *   485_RX   PA10  pin 69, USART1 RX
 *   I2C_SCL  PB6   pin 92, I2C1 SCL (EEPROM)
 *   I2C_SDA  PB7   pin 93, I2C1 SDA (EEPROM)
 *
 * PROPOSED, not used yet (code switched off with //, list in control/target/main.c):
 *   TRIP_N   PB12  pin 51, output, high = measurement healthy
 *   AI_NTC   PC4   pin 33, heatsink temperature sensor. The CPU pin of AI_Input was cut off in
 *                  the photo and could be the same: check the board first.
 * ======================================================================== */
#ifndef BOARD_MEAS_H
#define BOARD_MEAS_H

/* SAFETY LOCK.
 *   0 = as delivered: the data is marked "unconfirmed", the contactor relay DO1 stays
 *       off and the control board refuses to start.
 *   1 = you have checked every pin in this file.
 * The control board has its own lock in board_ctrl.h. BOTH must be 1. */
#ifndef BOARD_HW_CONFIRMED
#define BOARD_HW_CONFIRMED 0
#endif

/* ---- Analog inputs ----
 * The number is the ADC1 CHANNEL, not the pin number:
 *   PA0..PA7 = 0..7     PB0, PB1 = 8, 9     PC0..PC5 = 10..15
 * To move a signal, change only the number: adc_init() sets up the matching pin.
 * Every signal needs its own channel; do not use one number twice.
 *
 * If a voltage number is wrong, the program cannot reliably notice it: the
 * display shows a wrong voltage, and the undervoltage, overvoltage and phase-loss
 * protection work with the wrong signal. Compare each value with a multimeter. */
#define ADC_IA 10  /* PC0  AI_IA  motor current, phase A */
#define ADC_IB 11  /* PC1  AI_IB  motor current, phase B */
#define ADC_IC 12  /* PC2  AI_IC  motor current, phase C */
#define ADC_UA 1   /* PA1  AI_UA  supply voltage A to N, pin 24, confirmed; also gives the frequency */
#define ADC_UB 0   /* PA0  AI_UB  supply voltage B to N, pin 23, confirmed */
#define ADC_UC 13  /* PC3  AI_UC  supply voltage C to N, pin 18, confirmed */
#define ADC_UAB 8  /* PB0  AI_AB  motor-side voltage A to B, pin 35, confirmed; display only */
#define ADC_UBC 2  /* PA2  AI_BC  motor-side voltage B to C, pin 25, confirmed; display only */

/* ---- Digital inputs ----
 * PORT is the GPIO port, PIN the number on it: GPIOD + 15 = PD15.
 * All are optocoupled: pin LOW = input active (contact closed). */
#define DI1_PORT GPIOD /* PD15 DI_1: external interlock. Open = no start, and a running motor stops */
#define DI1_PIN 15     /*      (only if the interlock parameter is switched on) */
/* DI_2 to DI_5 are only sent to the display CPU. They have no function and no screen yet. */
#define DI2_PORT GPIOC /* PC6  DI_2, pin 63. UNVERIFIED */
#define DI2_PIN 6
#define DI3_PORT GPIOC /* PC8  DI_3, pin 65. UNVERIFIED */
#define DI3_PIN 8
#define DI4_PORT GPIOA /* PA11 DI_4, pin 70, confirmed */
#define DI4_PIN 11
#define DI5_PORT GPIOA /* PA12 DI_5, pin 71, confirmed */
#define DI5_PIN 12

/* Heatsink temperature switches.
 * The three switches are drawn in parallel to GND, which only works with
 * NORMALLY-OPEN switches: hot = contact closes = pin low.
 * WARNING: a broken wire looks the same as "cool", so it is NOT detected.
 * Set TEMP_HOT_LEVEL to 1 if a hot heatsink gives a high pin on your board. */
#define TEMP_PORT GPIOD /* PD8 Temp_Relay_IN */
#define TEMP_PIN 8
#define TEMP_HOT_LEVEL 0
/* >>> PROPOSED 4: normally CLOSED thermostats in series, LED of U15 turned round, R47 = 680 Ohm.
 * Too hot, a broken wire and an open plug then all give a high pin.
 * Remove the // only after the change: with the old circuit it reports "too hot" all the time */
//#undef TEMP_HOT_LEVEL
//#define TEMP_HOT_LEVEL 1
/* <<< PROPOSED 4 */

/* ---- Relay outputs ----
 * Pin numbers on port D (the port is fixed in relay() in main.c).
 * Pin LOW = relay energised. If your driver stage is the other way round, the relays
 * would be ON after a reset: correct relay() in main.c. */
#define DO1_PIN 0  /* PD0  main contactor enable: energised only while healthy, drops on any fault.
                    *      A shorted SCR cannot be switched off by its gate; only this relay can. */
#define DO2_PIN 2  /* PD2  "start complete" signal. NOT a bypass contactor command */
#define DO3_PIN 4  /* PD4  fault signal */
#define FAN_PIN 10 /* PD10 heatsink fan */
#define RELAY_PORT GPIOD
#define LED_PORT GPIOE /* PE2 */
#define LED_PIN 2

/* ---- Proteus simulation only (Keil target "Proteus", STM32F103R6) ----
 * Proteus has no STM32F103VB. The R6 has no port E, only three pins of port D and no USART3,
 * so these pins move. The analog inputs stay the same. See simulation/proteus/README.md.
 * NEVER program a Proteus build into the real board: its safety lock is open. */
#ifdef SIM_PROTEUS
#undef DI1_PORT
#undef DI1_PIN
#undef TEMP_PORT
#undef TEMP_PIN
#undef DO1_PIN
#undef DO2_PIN
#undef DO3_PIN
#undef FAN_PIN
#undef RELAY_PORT
#undef LED_PORT
#undef LED_PIN
#define DI1_PORT GPIOC /* PC7 */
#define DI1_PIN 7
#define TEMP_PORT GPIOC /* PC9 */
#define TEMP_PIN 9
#define RELAY_PORT GPIOB
#define DO1_PIN 12 /* PB12 */
#define DO2_PIN 13 /* PB13 */
#define DO3_PIN 14 /* PB14 */
#define FAN_PIN 15 /* PB15 */
#define LED_PORT GPIOB /* PB5 */
#define LED_PIN 5
/* bus: USART1, TX = PA9, RX = PA10 instead of PC10 and PC11 */
#endif

#endif
