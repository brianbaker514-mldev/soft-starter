/* Measurement MCU.
 * TIM3 triggers a scan of eight ADC channels at 16 kHz; DMA stores the scans and
 * every four are averaged into one 4 kHz sample for the application. */
#include "board_meas.h"
#include "bsp.h"
#include "bus_uart.h"
#include "meas_app.h"

#define OVERSAMPLE 4u
#define SCANS (OVERSAMPLE * 16u) /* DMA ring: two halves of 2 ms */

static meas_app_t app;
static bus_uart_t bus;
static proto_parser_t parser;
static volatile uint16_t adc_buf[SCANS][CH_COUNT];
static volatile uint32_t g_ms;

void SysTick_Handler(void) { g_ms++; }
#ifndef SIM_PROTEUS
void USART3_IRQHandler(void) { bus_irq(&bus); }
#else
void USART1_IRQHandler(void) { bus_irq(&bus); }
#endif
void NMI_Handler(void)
{
    RCC->CIR |= RCC_CIR_CSSC;
    NVIC_SystemReset();
}
void HardFault_Handler(void) { NVIC_SystemReset(); } /* relays drop out during reset */

/* Analog inputs. The channel numbers come from board_meas.h; the pins are set to analog
 * mode automatically, so nothing has to be changed here when a signal moves. */
static void adc_init(void)
{
    /* Conversion order. It must match the CH_xx list in meas_app.h: do not reorder. */
    static const uint8_t seq[CH_COUNT] = {ADC_IA, ADC_IB, ADC_IC, ADC_UA, ADC_UB, ADC_UC, ADC_UAB, ADC_UBC};
    unsigned i;
    for (i = 0; i < CH_COUNT; i++) {
        if (seq[i] < 8u) bsp_pin(GPIOA, seq[i], PIN_ANALOG);
        else if (seq[i] < 10u) bsp_pin(GPIOB, seq[i] - 8u, PIN_ANALOG);
        else bsp_pin(GPIOC, seq[i] - 10u, PIN_ANALOG);
    }
    RCC->AHBENR |= RCC_AHBENR_DMA1EN;
    RCC->APB2ENR |= RCC_APB2ENR_ADC1EN;
    RCC->APB1ENR |= RCC_APB1ENR_TIM3EN;

    /* 41.5 + 12.5 cycles at 12 MHz = 4.5 us per channel, 36 us per scan */
    ADC1->SMPR1 = ADC1->SMPR2 = 0;
    for (i = 0; i < CH_COUNT; i++) {
        if (seq[i] < 10u) ADC1->SMPR2 |= 4uL << (3u * seq[i]);
        else ADC1->SMPR1 |= 4uL << (3u * (seq[i] - 10u));
    }
    ADC1->SQR1 = (CH_COUNT - 1u) << 20;
    ADC1->SQR3 = seq[0] | (seq[1] << 5) | (seq[2] << 10) | (seq[3] << 15) | (seq[4] << 20) | ((uint32_t)seq[5] << 25);
    ADC1->SQR2 = seq[6] | (seq[7] << 5);
    ADC1->CR1 = ADC_CR1_SCAN;
    ADC1->CR2 = ADC_CR2_ADON;
    bsp_delay_us(10);
    ADC1->CR2 |= ADC_CR2_RSTCAL;
    while (ADC1->CR2 & ADC_CR2_RSTCAL) {}
    ADC1->CR2 |= ADC_CR2_CAL;
    while (ADC1->CR2 & ADC_CR2_CAL) {}

    DMA1_Channel1->CPAR = (uint32_t)&ADC1->DR;
    DMA1_Channel1->CMAR = (uint32_t)adc_buf;
    DMA1_Channel1->CNDTR = SCANS * CH_COUNT;
    DMA1_Channel1->CCR = DMA_CCR_MINC | DMA_CCR_CIRC | DMA_CCR_PSIZE_0 | DMA_CCR_MSIZE_0 | DMA_CCR_PL_1 | DMA_CCR_EN;
    ADC1->CR2 |= ADC_CR2_DMA | ADC_CR2_EXTTRIG | ADC_CR2_EXTSEL_2; /* TIM3 TRGO */

    /* Sampling clock: 4000 Hz x 4 = 16000 scans per second */
    TIM3->ARR = 72000000u / (MEAS_FS_HZ * OVERSAMPLE) - 1u;
    TIM3->CR2 = TIM_CR2_MMS_1; /* update event as trigger */
    TIM3->EGR = TIM_EGR_UG;
    TIM3->CR1 = TIM_CR1_CEN;
}

/* Hands finished half buffers to the application. Returns 0 on overrun. */
static int adc_service(void)
{
    uint32_t isr = DMA1->ISR;
    unsigned half, s, i, k;
    if ((isr & DMA_ISR_HTIF1) && (isr & DMA_ISR_TCIF1)) {
        DMA1->IFCR = DMA_IFCR_CGIF1;
        return 0;
    }
    if (isr & DMA_ISR_HTIF1) half = 0;
    else if (isr & DMA_ISR_TCIF1) half = 1;
    else return -1;
    DMA1->IFCR = half ? DMA_IFCR_CTCIF1 : DMA_IFCR_CHTIF1;
    for (s = half * SCANS / 2u; s < (half + 1u) * SCANS / 2u; s += OVERSAMPLE) {
        float x[CH_COUNT];
        for (i = 0; i < CH_COUNT; i++) {
            uint32_t sum = 0;
            for (k = 0; k < OVERSAMPLE; k++) sum += adc_buf[s + k][i];
            x[i] = (float)sum / (float)OVERSAMPLE;
        }
        meas_sample(&app, x, g_ms);
    }
    return 1;
}

/* Digital input: 1 = active. The inputs are optocoupled, so active = pin LOW. */
static int di_active(GPIO_TypeDef *port, unsigned pin) { return !((port->IDR >> pin) & 1u); }

/* PIN CHECK: all relays are on port D (RELAY_PORT), and pin LOW = relay energised. If your driver
 * stage needs a HIGH pin, exchange the two values after the "?". Writing
 * 1 << (pin + 16) to BSRR sets the pin low, 1 << pin sets it high. */
static void relay(unsigned pin, int on) { RELAY_PORT->BSRR = on ? 1uL << (pin + 16u) : 1uL << pin; }

/* >>> PROPOSED 6: heatsink temperature sensor, part 1 of 3.
 * NTC 10 kOhm (B 3950) from PC4 (pin 33) to GND, 10 kOhm from PC4 to 3.3 V.
 * ADC2 is used, so the current and voltage measurement of ADC1 does not change.
 * ADC value = 4096 x R / (R + 10 kOhm): 75 C = 531, 85 C = 405, wire broken = 4095, short = 0 */
//#define NTC_HOT 405u   /* 85 C: trip */
//#define NTC_COOL 531u  /* 75 C: ready again */
//#define NTC_OPEN 4000u /* wire broken */
//static void ntc_init(void)
//{
//    bsp_pin(GPIOC, 4, PIN_ANALOG);
//    RCC->APB2ENR |= RCC_APB2ENR_ADC2EN;
//    ADC2->SMPR1 = 7uL << 12; /* channel 14, longest sampling time */
//    ADC2->SQR3 = 14;
//    ADC2->CR2 = ADC_CR2_ADON | ADC_CR2_CONT;
//    bsp_delay_us(10);
//    ADC2->CR2 |= ADC_CR2_RSTCAL;
//    while (ADC2->CR2 & ADC_CR2_RSTCAL) {}
//    ADC2->CR2 |= ADC_CR2_CAL;
//    while (ADC2->CR2 & ADC_CR2_CAL) {}
//    ADC2->CR2 |= ADC_CR2_ADON; /* second write starts the continuous conversion */
//}
///* 1 = too hot, or the sensor is broken. The value must be bad for 100 ms. */
//static int ntc_hot(uint32_t now)
//{
//    static uint32_t good_ms;
//    static uint8_t bad;
//    uint32_t raw = ADC2->DR & 0xFFFu;
//    if (raw > NTC_OPEN || raw < (bad ? NTC_COOL : NTC_HOT)) {
//        if (now - good_ms > 100u) bad = 1;
//    } else {
//        bad = 0;
//        good_ms = now;
//    }
//    return bad;
//}
/* <<< PROPOSED 6 */

int main(void)
{
    uint8_t reply[PROTO_MAX_FRAME], hot = 0;
    uint32_t last = 0, adc_ms = 0, overrun_ms = 0, hot_ms = 0;
    uint8_t overrun = 0;
    static const uint8_t relays[4] = {DO1_PIN, DO2_PIN, DO3_PIN, FAN_PIN};
    proto_frame_t f;
    meas_in_t in = {0};
    int c, r;
    unsigned i;

    RCC->APB2ENR |= RCC_APB2ENR_AFIOEN | RCC_APB2ENR_IOPAEN | RCC_APB2ENR_IOPBEN | RCC_APB2ENR_IOPCEN |
                    RCC_APB2ENR_IOPDEN | RCC_APB2ENR_IOPEEN;
    for (i = 0; i < 4u; i++) {
        /* SAFETY: set the "relay off" level first, then make the pin an output: no click at power-up */
        relay(relays[i], 0);
        bsp_pin(RELAY_PORT, relays[i], PIN_OUT_2M);
    }
    (void)bsp_reset_cause();
    if (!bsp_clock_init()) {
        bsp_delay_us(500000);
        NVIC_SystemReset();
    }
    SysTick_Config(72000u);
    bsp_watchdog_start();
    /* PIN CHECK: 485_DIR on PA8. RS-485 is not used. Low = optocoupler U4 on = the RS-485
     * chip receives. An open pin would leave it transmitting and block a connected line. */
    GPIOA->BSRR = 1uL << (8 + 16);
    /* >>> PROPOSED 7: RS-485 with U4 as emitter follower and R7 to GND: the meaning of 485_DIR is
     * reversed, HIGH = receive */
//    GPIOA->BSRR = 1uL << 8;
    /* <<< PROPOSED 7 */
    bsp_pin(GPIOA, 8, PIN_OUT_2M);
    /* PIN CHECK: LED on PE2 (also at the end of the main loop) */
    bsp_pin(LED_PORT, LED_PIN, PIN_OUT_2M);
    /* >>> PROPOSED 2: hardware trip, Main CPU part 1 of 2. PB12 (pin 51), low until everything is healthy */
//    GPIOB->BSRR = 1uL << 28;
//    bsp_pin(GPIOB, 12, PIN_OUT_2M);
    /* <<< PROPOSED 2 */

#ifndef SIM_PROTEUS
    RCC->APB1ENR |= RCC_APB1ENR_USART3EN;
    /* PIN CHECK: bus TX = PC10, RX = PC11. USART3 can only be on PB10/PB11 (no remap),
     * PC10/PC11 (partial remap, used here) or PD8/PD9 (full remap; PD8 is taken by the
     * heatsink switch).
     * JTAG is off, SWD stays on: program and debug with SWD (PA13, PA14) only. */
    AFIO->MAPR = (AFIO->MAPR & ~(AFIO_MAPR_USART3_REMAP | AFIO_MAPR_SWJ_CFG)) | AFIO_MAPR_USART3_REMAP_PARTIALREMAP |
                 AFIO_MAPR_SWJ_CFG_JTAGDISABLE; /* USART3 on PC10/PC11 */
    GPIOC->BSRR = 1u << 11;
    bsp_pin(GPIOC, 11, PIN_IN_PULL);
    bus_init(&bus, USART3, 36000000u, GPIOC, 10, 1);
    proto_parser_init(&parser);
    NVIC_SetPriority(USART3_IRQn, 5);
    NVIC_EnableIRQ(USART3_IRQn);
#else /* the STM32F103R6 in Proteus has no USART3: USART1 on PA9 and PA10 */
    RCC->APB2ENR |= RCC_APB2ENR_USART1EN;
    GPIOA->BSRR = 1u << 10;
    bsp_pin(GPIOA, 10, PIN_IN_PULL);
    bus_init(&bus, USART1, 72000000u, GPIOA, 9, 1);
    proto_parser_init(&parser);
    NVIC_SetPriority(USART1_IRQn, 5);
    NVIC_EnableIRQ(USART1_IRQn);
#endif
    meas_init(&app);
    adc_init();
    /* >>> PROPOSED 6: heatsink temperature sensor, part 2 of 3 */
//    ntc_init();
    /* <<< PROPOSED 6 */

    for (;;) {
        uint32_t now;
        while ((c = bus_getc(&bus)) >= 0) {
            if (proto_feed(&parser, (uint8_t)c, g_ms, &f)) {
                uint8_t n = meas_rx(&app, &f, g_ms, reply);
                if (n) bus_send(&bus, reply, n);
            }
        }
        /* r > 0: new samples, r = 0: samples lost, r < 0: nothing new */
        r = adc_service();
        now = g_ms;
        if (r > 0) adc_ms = now;
        if (r == 0) {
            overrun = 1;
            overrun_ms = now;
        }
        if (now == last) continue;
        last = now;
        if (overrun && now - overrun_ms > 500u) overrun = 0;
        if (di_active(TEMP_PORT, TEMP_PIN) == (TEMP_HOT_LEVEL == 0)) {
            if (now - hot_ms > 100u) hot = 1; /* 100 ms debounce, reset only when it opens */
        } else {
            hot = 0;
            hot_ms = now;
        }
        in.overtemp = hot;
        /* >>> PROPOSED 6: heatsink temperature sensor, part 3 of 3. Shown as "heatsink too hot" */
//        if (ntc_hot(now)) in.overtemp = 1;
        /* <<< PROPOSED 6 */
        /* >>> PROPOSED 8: fan with alarm contact on DI_4 (closed = fan turns). If the contact stays open for 5 s
         * while the fan is switched on, the device reports "heatsink too hot" */
//        {
//            static uint32_t fan_ok_ms;
//            if (!app.out.fan || di_active(DI4_PORT, DI4_PIN)) fan_ok_ms = now;
//            if (now - fan_ok_ms > 5000u) in.overtemp = 1;
//        }
        /* <<< PROPOSED 8 */
        in.interlock_ok = (uint8_t)di_active(DI1_PORT, DI1_PIN);
        in.di = (uint8_t)(in.interlock_ok | (di_active(DI2_PORT, DI2_PIN) << 1) | (di_active(DI3_PORT, DI3_PIN) << 2) |
                          (di_active(DI4_PORT, DI4_PIN) << 3) | (di_active(DI5_PORT, DI5_PIN) << 4));
        /* SAFETY: 0 if the ADC has stopped or lost samples; the control board then trips */
        in.sensor_ok = (uint8_t)(!overrun && now - adc_ms < 20u);
        in.hw_confirmed = BOARD_HW_CONFIRMED;
        meas_tick(&app, &in, now);
        /* >>> PROPOSED 3: contactor feedback. Auxiliary contact between P3 pin 6 (+12 V) and P3 pin 2 (DI_2),
         * closed = contactor closed. FIRST confirm that DI_2 really is PC6 (pin 63).
         * Relay off but contact closed for 0.2 s = welded: DO1 stays off until the power is switched
         * off. Relay on but contact open for 0.5 s = not closed (also with the emergency stop pressed).
         * Both give fault E19 or refuse the start */
//        {
//            static uint32_t agree_ms; /* last time when relay and contact agreed */
//            int closed = di_active(DI2_PORT, DI2_PIN);
//            if (now < 500u) app.out.healthy = 0; /* time to find a welded contactor after power-up */
//            if (in.contactor != CONTACTOR_WELDED) {
//                if (closed == app.out.healthy) {
//                    agree_ms = now;
//                    in.contactor = CONTACTOR_OK;
//                } else if (app.out.healthy && now - agree_ms > 500u) {
//                    in.contactor = CONTACTOR_NOT_CLOSED;
//                } else if (!app.out.healthy && now - agree_ms > 200u) {
//                    in.contactor = CONTACTOR_WELDED;
//                }
//            }
//        }
        /* <<< PROPOSED 3 */
        /* >>> PROPOSED 2: hardware trip, Main CPU part 2 of 2. PB12 high = healthy. If this CPU resets, the
         * pull-down resistor makes the line low and the gates go off */
//        GPIOB->BSRR = (in.sensor_ok && in.hw_confirmed && !app.oc_trip) ? 1uL << 12 : 1uL << 28;
        /* <<< PROPOSED 2 */
        /* Relay decisions are made in meas_tick(), measure/core/meas_app.c */
        relay(DO1_PIN, app.out.healthy);
        relay(DO2_PIN, app.out.ramp_done);
        relay(DO3_PIN, app.out.fault);
        relay(FAN_PIN, app.out.fan);
        LED_PORT->BSRR = (now & 512u) ? 1uL << LED_PIN : 1uL << (LED_PIN + 16);
        bsp_watchdog_feed();
    }
}
