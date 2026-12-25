#include "bsp.h"

uint32_t SystemCoreClock = 8000000u;
const uint8_t AHBPrescTable[16] = {0, 0, 0, 0, 0, 0, 0, 0, 1, 2, 3, 4, 6, 7, 8, 9};
const uint8_t APBPrescTable[8] = {0, 0, 0, 0, 1, 2, 3, 4};

/* Called by the start-up file before main; the clock is set up in main where a
 * crystal failure can be handled. */
void SystemInit(void) { SCB->VTOR = FLASH_BASE; }
void SystemCoreClockUpdate(void) {}

/* 8 MHz crystal x 9 = 72 MHz. HARDWARE CHECK: all three boards need an 8 MHz crystal.
 * With another value every time is wrong (firing angle, baud rate, protection delays):
 * adjust RCC_CFGR_PLLMULL9 so that the result is 72 MHz again. */
int bsp_clock_init(void)
{
    uint32_t n;
    RCC->CR |= RCC_CR_HSEON;
    for (n = 0; n < 200000u && !(RCC->CR & RCC_CR_HSERDY); n++) {}
    if (!(RCC->CR & RCC_CR_HSERDY)) return 0;
    FLASH->ACR = FLASH_ACR_PRFTBE | FLASH_ACR_LATENCY_1; /* two wait states */
    /* APB1 = 36 MHz (its maximum), APB2 = 72 MHz, ADC = 72 / 6 = 12 MHz (maximum 14) */
    RCC->CFGR = RCC_CFGR_PPRE1_DIV2 | RCC_CFGR_ADCPRE_DIV6 | RCC_CFGR_PLLSRC | RCC_CFGR_PLLMULL9;
    RCC->CR |= RCC_CR_PLLON;
    for (n = 0; n < 200000u && !(RCC->CR & RCC_CR_PLLRDY); n++) {}
    if (!(RCC->CR & RCC_CR_PLLRDY)) return 0;
    RCC->CFGR |= RCC_CFGR_SW_PLL;
    while ((RCC->CFGR & RCC_CFGR_SWS) != RCC_CFGR_SWS_PLL) {}
#ifndef SIM_PROTEUS
    RCC->CR |= RCC_CR_CSSON; /* a later crystal failure raises NMI */
#endif
    SystemCoreClock = 72000000u;
    return 1;
}

uint8_t bsp_reset_cause(void)
{
    uint8_t r = (uint8_t)(RCC->CSR >> 24);
    RCC->CSR |= RCC_CSR_RMVF;
    return r;
}

/* Sets the mode of one pin. port: GPIOA..GPIOE, pin: 0..15, mode: PIN_xxx from bsp.h.
 * Pins 0..7 are in register CRL, 8..15 in CRH, four bits each. */
void bsp_pin(GPIO_TypeDef *port, unsigned pin, unsigned mode)
{
    volatile uint32_t *cr = pin < 8u ? &port->CRL : &port->CRH;
    unsigned sh = (pin & 7u) * 4u;
    *cr = (*cr & ~(0xFuL << sh)) | ((uint32_t)mode << sh);
}

void bsp_watchdog_start(void)
{
#ifndef SIM_PROTEUS /* a slow simulation must not reset the CPU */
    IWDG->KR = 0x5555u;
    IWDG->PR = 2u;    /* 40 kHz / 16 */
    IWDG->RLR = 1000u; /* 400 ms nominal, 270..530 ms over the LSI tolerance */
    IWDG->KR = 0xAAAAu;
    IWDG->KR = 0xCCCCu;
#endif
}

void bsp_watchdog_feed(void) { IWDG->KR = 0xAAAAu; }

void bsp_delay_us(uint32_t us)
{
#ifdef SIM_PROTEUS
    /* Proteus may not have the DWT cycle counter: simple loop, 8 cycles or more per step */
    volatile uint32_t k = us * (SystemCoreClock / 8000000u);
    while (k) k--;
#else
    /* DWT cycle counter */
    uint32_t t0, n = us * (SystemCoreClock / 1000000u);
    CoreDebug->DEMCR |= CoreDebug_DEMCR_TRCENA_Msk;
    DWT->CTRL |= DWT_CTRL_CYCCNTENA_Msk;
    t0 = DWT->CYCCNT;
    while ((uint32_t)(DWT->CYCCNT - t0) < n) {}
#endif
}
