/* Display board ("Display" sheet, STM32F103VBT6).
 *
 * ============================ PIN CHECK LIST ============================
 * Compare every row with your schematic BEFORE programming the MCU.
 * The pins are NOT defined in this file: they are fixed in hmi/target/main.c.
 * Search main.c for "PIN CHECK" to find every place that uses them.
 *
 * LCD12864, KS0108 type (two chip selects, no built-in font):
 *   D7..D0   PD0..PD7   data bus in REVERSED order: PD0 = D7, PD1 = D6 ... PD7 = D0
 *   E        PB5        enable: the LCD takes the data on the falling edge
 *   R/W      PB6        always low (write only)
 *   RS (D/I) PB7        low = command, high = picture data
 *   CS1      PC11       selects the left half
 *   CS2      PC10       selects the right half
 *   RST      -          RC network on the board, not connected to the MCU
 *
 * Keys, pressed = LOW:
 *   Key  Pin   Printed name  Function in the program
 *   BT1  PE15  YES           OK / confirm
 *   BT2  PE11  UP            up, value +
 *   BT3  PA5   DOWN          down, value -
 *   BT4  PE13  START         start the motor
 *   BT5  PE9   STOP          stop the motor (normal stop, NOT an emergency stop)
 *   BT6  PA7   SET           back
 * The printed names are those of the schematic. Proposed panel labels, front view:
 *      top row:     BACK    UP      OK
 *      bottom row:  START   DOWN    STOP
 * The position of each button on the panel is NOT known to the program and was not
 * checked. To give a button another function, exchange the KEY_xxx names in key_raw()
 * in main.c; the steps are described there.
 * If START and STOP are exchanged, STOP starts the motor: check these two first.
 *
 * Other:
 *   TX   PA9   USART1 TX, goes to LCD_RX of the other two boards
 *   RX   PA10  USART1 RX, comes from LCD_TX of the other two boards
 *              (the cable must CROSS connector pins 2 and 3)
 *   LED  PC6   blinks while the program runs
 * ======================================================================== */
#ifndef BOARD_HMI_H
#define BOARD_HMI_H

/* 1 = chip select is active high, 0 = active low (some LCD modules).
 * Wrong value: the display stays empty or shows the halves mixed up. */
#ifndef SIM_PROTEUS
#define LCD_CS_ACTIVE_HIGH 1
#else /* The LCD part in Proteus uses low = selected. Empty picture: try 1 */
#define LCD_CS_ACTIVE_HIGH 0
#endif

/* 1 = exchange the left and right half of the picture, if they appear swapped. */
#define LCD_SWAP_HALVES 0

/* ---- Proteus simulation only (Keil target "Proteus", STM32F103R6) ----
 * Proteus has no STM32F103VB, and the R6 has no port E and only three pins of port D:
 *   LCD D7..D0   PB8..PB15 instead of PD0..PD7 (PB8 = D7 ... PB15 = D0)
 *   BT1 YES PC0, BT2 UP PC1, BT4 START PC2, BT5 STOP PC3 instead of port E
 * All other pins are the same. See simulation/proteus/README.md. */

#endif
