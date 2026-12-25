/* HMI MCU: LCD, keys and bus master. */
#include "board_hmi.h"
#include "bsp.h"
#include "bus_uart.h"
#include "ui.h"

static hmi_link_t link_st;
static ui_t ui;
static keys_t keys;
static bus_uart_t bus;
static proto_parser_t parser;
static volatile uint32_t g_ms;

void SysTick_Handler(void) { g_ms++; }
void USART1_IRQHandler(void) { bus_irq(&bus); }
void NMI_Handler(void)
{
    RCC->CIR |= RCC_CIR_CSSC;
    NVIC_SystemReset();
}
void HardFault_Handler(void) { NVIC_SystemReset(); }

/* ---- LCD (write only: R/W stays low, fixed delays instead of the busy flag) ---- */

/* PIN CHECK: LCD control lines on port B: E = PB5, R/W = PB6, RS = PB7.
 * BSRR: 1 << n sets pin n high, 1 << (n + 16) sets it low (21 = pin 5, 23 = pin 7). */
#define E_HI() (GPIOB->BSRR = 1u << 5)
#define E_LO() (GPIOB->BSRR = 1uL << 21)
#define RS_DATA() (GPIOB->BSRR = 1u << 7)
#define RS_CMD() (GPIOB->BSRR = 1uL << 23)

static void lcd_select(int left, int right)
{
    uint32_t set = 0, clr = 0;
    int a = LCD_SWAP_HALVES ? right : left, b = LCD_SWAP_HALVES ? left : right;
    /* PIN CHECK: CS1 (left half) = PC11, CS2 (right half) = PC10 */
    if (a == LCD_CS_ACTIVE_HIGH) set |= 1u << 11; else clr |= 1u << 11; /* CS1 */
    if (b == LCD_CS_ACTIVE_HIGH) set |= 1u << 10; else clr |= 1u << 10; /* CS2 */
    GPIOC->BSRR = set | (clr << 16);
}

static void lcd_write(uint8_t v)
{
    /* PIN CHECK: data bus on PD0..PD7 in reversed order (PD0 = D7 ... PD7 = D0).
     * If your board has PD0 = D0, use "r = v" instead. */
    uint32_t r = __RBIT(v) >> 24; /* D7 is on PD0 */
#ifndef SIM_PROTEUS
    GPIOD->BSRR = r | ((~r & 0xFFu) << 16);
#else
    GPIOB->BSRR = (r << 8) | ((~r & 0xFFu) << 24); /* PB8 = D7 ... PB15 = D0 */
#endif
    bsp_delay_us(1);
    E_HI();
    bsp_delay_us(1);
    E_LO();
    bsp_delay_us(3);
}

static void lcd_init(void)
{
    unsigned i;
    /* PIN CHECK: all LCD pins become outputs: PD0..PD7, PB5..PB7, PC10, PC11 */
#ifndef SIM_PROTEUS
    for (i = 0; i < 8u; i++) bsp_pin(GPIOD, i, PIN_OUT_2M);
#else
    for (i = 8; i < 16u; i++) bsp_pin(GPIOB, i, PIN_OUT_2M);
#endif
    for (i = 5; i < 8u; i++) bsp_pin(GPIOB, i, PIN_OUT_2M);
    bsp_pin(GPIOC, 10, PIN_OUT_2M);
    bsp_pin(GPIOC, 11, PIN_OUT_2M);
    /* R/W (PB6) must stay low. High would make the LCD drive the data pins against
     * the MCU outputs. */
    GPIOB->BSRR = 1uL << 22; /* R/W low */
    E_LO();
    RS_CMD();
    lcd_select(1, 1);
    lcd_write(0xC0); /* start line 0 */
    lcd_write(0x3F); /* display on */
}

/* Transfers one page of one half (64 bytes, about 0.4 ms) per call. */
static void lcd_flush_step(void)
{
    static uint8_t step;
    unsigned page = step & 7u, half = step >> 3, i;
    if (step == 0) { /* repeat the setup so that a disturbed controller recovers */
        RS_CMD();
        lcd_select(1, 1);
        lcd_write(0xC0);
        lcd_write(0x3F);
    }
    lcd_select(half == 0, half == 1);
    RS_CMD();
    lcd_write((uint8_t)(0xB8u | page));
    lcd_write(0x40);
    RS_DATA();
    for (i = 0; i < 64u; i++) lcd_write(g_fb[page * LCD_W + half * 64u + i]);
    step = (uint8_t)((step + 1u) & 15u);
}

/* ---- keys ------------------------------------------------------------------------ */

/* PIN CHECK: key inputs PE15, PE13, PE11, PE9, PA5, PA7. The function of each key is
 * assigned in key_raw() below; change both places together. */
static void key_pins(void)
{
    /* 4.7 k pull-ups are fitted; the internal ones guard against a broken joint */
#ifndef SIM_PROTEUS
    static const uint8_t e[4] = {15, 13, 11, 9};
#endif
    unsigned i;
    for (i = 0; i < 4u; i++) {
#ifndef SIM_PROTEUS
        GPIOE->BSRR = 1u << e[i];
        bsp_pin(GPIOE, e[i], PIN_IN_PULL);
#else
        GPIOC->BSRR = 1u << i;
        bsp_pin(GPIOC, i, PIN_IN_PULL);
#endif
    }
    GPIOA->BSRR = (1u << 5) | (1u << 7);
    bsp_pin(GPIOA, 5, PIN_IN_PULL);
    bsp_pin(GPIOA, 7, PIN_IN_PULL);
}

/* Reads the keys. A pressed key pulls its pin LOW, so the port value is inverted.
 *
 * PIN CHECK / ADJUST HERE: this table alone decides what each button does.
 *
 * Panel layout the program was designed for, seen from the front:
 *
 *        left                 middle              right
 *   +------------------+-----------------+------------------+
 *   | BACK    KEY_BACK | UP      KEY_UP  | OK      KEY_OK   |   top row
 *   +------------------+-----------------+------------------+
 *   | START  KEY_START | DOWN  KEY_DOWN  | STOP   KEY_STOP  |   bottom row
 *   +------------------+-----------------+------------------+
 *
 * The program does not know where a button is on the panel. The pins below follow the
 * names in the schematic (BT1 YES ... BT6 SET), NOT checked positions on your board.
 *
 * How to adjust it to your panel:
 *   1. Find the CPU pin of each position: power off, continuity test from the button to
 *      the CPU, or press the button and see which function reacts.
 *   2. In each line below keep the pin and exchange only the KEY_xxx name.
 *      Example: the button at the top left is on PE15 and shall be BACK:
 *          if (e & (1u << 15)) k |= KEY_BACK;
 *      The line that had KEY_BACK before must then get another name.
 *   3. Each of the six KEY_xxx names must appear exactly once. A missing KEY_STOP means
 *      that the motor cannot be stopped from the panel.
 *   4. Reading the table: e = port E, a = port A, (1u << 15) = pin 15 of that port.
 *      If you use a pin that is not in the list, also add it in key_pins() above, and
 *      enable the clock of its port (RCC_APB2ENR_IOPxEN) in main().
 *   5. Correct the key list in board_hmi.h, so that the documentation stays true.
 *
 * SAFETY: test with 12 V only, motor supply off. Check START and STOP first: if they are
 * exchanged, the STOP button starts the motor. Then check that holding STOP blocks START.
 * Print the labels only after this test. */
static uint8_t key_raw(void)
{
    uint32_t e = ~GPIOE->IDR, a = ~GPIOA->IDR;
    uint8_t k = 0;
#ifdef SIM_PROTEUS /* PC0 YES, PC1 UP, PC2 START, PC3 STOP */
    uint32_t c = ~GPIOC->IDR;
    e = ((c & 1u) << 15) | ((c & 2u) << 10) | ((c & 4u) << 11) | ((c & 8u) << 6);
#endif
    if (e & (1u << 15)) k |= KEY_OK;    /* BT1 YES   PE15 */
    if (e & (1u << 11)) k |= KEY_UP;    /* BT2 UP    PE11 */
    if (a & (1u << 5)) k |= KEY_DOWN;   /* BT3 DOWN  PA5  */
    if (e & (1u << 13)) k |= KEY_START; /* BT4 START PE13 */
    if (e & (1u << 9)) k |= KEY_STOP;   /* BT5 STOP  PE9  */
    if (a & (1u << 7)) k |= KEY_BACK;   /* BT6 SET   PA7  */
    return k;
}

int main(void)
{
    uint8_t out[PROTO_MAX_FRAME], n;
    uint32_t last = 0;
    proto_frame_t f;
    int c;

    RCC->APB2ENR |= RCC_APB2ENR_AFIOEN | RCC_APB2ENR_IOPAEN | RCC_APB2ENR_IOPBEN | RCC_APB2ENR_IOPCEN |
                    RCC_APB2ENR_IOPDEN | RCC_APB2ENR_IOPEEN | RCC_APB2ENR_USART1EN;
    (void)bsp_reset_cause();
    if (!bsp_clock_init()) {
        bsp_delay_us(500000);
        NVIC_SystemReset();
    }
    /* JTAG off, SWD stays on: program and debug with SWD (PA13, PA14) only */
    AFIO->MAPR = AFIO_MAPR_SWJ_CFG_JTAGDISABLE;
    SysTick_Config(72000u);
    bsp_delay_us(100000); /* LCD reset network */
    bsp_watchdog_start();
    /* PIN CHECK: LED on PC6 (also at the end of the main loop) */
    bsp_pin(GPIOC, 6, PIN_OUT_2M); /* LED */
    key_pins();
    lcd_init();
    /* PIN CHECK: bus RX = PA10, TX = PA9 (USART1, no remap). TX must reach LCD_RX of the
     * other boards and RX their LCD_TX: cross connector pins 2 and 3 in the cable. */
    GPIOA->BSRR = 1u << 10;
    bsp_pin(GPIOA, 10, PIN_IN_PULL); /* keeps the shared line idle when no slave drives it */
    bus_init(&bus, USART1, 72000000u, GPIOA, 9, 0);
    proto_parser_init(&parser);
    NVIC_SetPriority(USART1_IRQn, 5);
    NVIC_EnableIRQ(USART1_IRQn);
    link_init(&link_st);
    ui_init(&ui);
    keys_init(&keys);

    for (;;) {
        uint32_t now;
        while ((c = bus_getc(&bus)) >= 0)
            if (proto_feed(&parser, (uint8_t)c, g_ms, &f)) link_rx(&link_st, &f, g_ms);
        now = g_ms;
        if (now == last) continue;
        last = now;
        /* Bus master: only this board starts a transfer, the other two only answer */
        if (!bus.busy) {
            n = link_tick(&link_st, now, out);
            if (n) bus_send(&bus, out, n);
        }
        /* Every 5 ms: keys, and 1/16 of the LCD picture (whole picture in 80 ms) */
        if (now % 5u == 0) {
            uint8_t ev = keys_scan(&keys, key_raw());
            ui_keys(&ui, &link_st, ev, &keys, now);
            lcd_flush_step();
        }
        if (now % 80u == 0) ui_draw(&ui, &link_st, now);
        /* LED on PC6. 1uL << 22 clears pin 6. */
        GPIOC->BSRR = (now & 512u) ? 1u << 6 : 1uL << 22;
        bsp_watchdog_feed();
    }
}
