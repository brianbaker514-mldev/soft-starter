/* Register-level support shared by the three STM32F103VB boards.
 * All boards: 8 MHz crystal, 72 MHz core, APB1 36 MHz, APB2 72 MHz. */
#ifndef BSP_H
#define BSP_H

#include "stm32f1xx.h"
#include <stdint.h>

/* CRL/CRH nibble values */
#define PIN_ANALOG 0x0u
#define PIN_IN_FLOAT 0x4u
#define PIN_IN_PULL 0x8u  /* direction from ODR */
#define PIN_OUT_2M 0x2u
#define PIN_OUT_50M 0x3u
#define PIN_AF_50M 0xBu

/* Returns 1 if running from the crystal, 0 if it failed (core stays on 8 MHz HSI). */
int bsp_clock_init(void);
uint8_t bsp_reset_cause(void); /* RST_* bits; clears the hardware flags */
void bsp_pin(GPIO_TypeDef *port, unsigned pin, unsigned mode);
void bsp_watchdog_start(void); /* about 400 ms */
void bsp_watchdog_feed(void);
void bsp_delay_us(uint32_t us); /* busy wait, only for LCD timing and start-up */

#endif
