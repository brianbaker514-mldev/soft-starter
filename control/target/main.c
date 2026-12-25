/* SCR control MCU.
 *
 * Interrupt priorities (4 preemption bits):
 *   0  Sync edges and TIM2 (firing schedule, 1 ms tick) - one level, so they
 *      never interrupt each other and need no locking
 *   5  bus UART
 * TIM2: 1 MHz free-running time base; CC1..3 firing events, CC4 1 ms tick.
 * TIM1: hardware pulse train on the gate pins; MOE is the master gate enable. */
#include <string.h>
#include "board_ctrl.h"
#include "bsp.h"
#include "bus_uart.h"
#include "ctrl_app.h"
#include "gate_sched.h"
#include "phase_sync.h"

/* Settings are stored in the last 4 KB of the 128 KB flash. The Keil project keeps the
 * program out of this area. Do not enlarge the program area (IROM1) over it. */
#define NVM_ADDR 0x0801F000u /* last 4 KB of 128 KB; excluded from the program area */

/* Pins of the gates A, B, C. The second set is only for the simulation (SIM_PROTEUS). */
#ifndef SIM_PROTEUS
#define GATE_PORTS {GPIOE, GPIOE, GPIOE}
#define GATE_PINS {14, 12, 10}
#define GATE_REMAP AFIO_MAPR_TIM1_REMAP_FULLREMAP
#else
#define GATE_PORTS {GPIOA, GPIOB, GPIOB}
#define GATE_PINS {11, 15, 14}
#define GATE_REMAP 0u
#endif

static ctrl_app_t app;
static bus_uart_t bus;
static proto_parser_t parser;

/* owned by priority 0 */
static phase_sync_t sync_st;
static gate_sched_t gates;
static uint8_t gates_running;

/* main -> interrupt: written with interrupts masked */
/* req_enable = fire the SCRs, req_full = gates on continuously (run),
 * req_alpha = firing angle in 0.1 degree */
static volatile uint8_t req_enable, req_full;
static volatile uint16_t req_alpha;
/* interrupt -> main */
static volatile uint32_t g_ms;
static volatile uint8_t block_pct[3];

/* ==================== PROPOSED CODE (NOT ACTIVE) ====================
 * Lines between ">>> PROPOSED n" and "<<< PROPOSED n" belong to a circuit that is NOT on the
 * board yet (sheets "Proposed", docs/IMPROVEMENTS.md). They are switched off with //.
 * After the circuit is built: remove the // from ALL blocks with this number, in ALL files
 * listed, rebuild, and program every CPU concerned. In Keil: select the lines,
 * Edit > Advanced > Uncomment Selection.
 *   1  gate enable by PB13                       control/target/main.c (2 blocks)
 *   2  hardware trip, PE15 (Driver), PB12 (Main) control/target/main.c (5), measure/target/main.c (2)
 *   3  contactor feedback on DI_2                measure/target/main.c (1)
 *   4  normally closed thermostats               measure/target/board_meas.h (1)
 *   5  470 Ohm burden and 10 nF                  common/fsd_params.c (1)
 *   6  temperature sensor on PC4                 measure/target/main.c (3)
 *   7  RS-485 idle during reset                  measure/target/main.c (1)
 *   8  fan alarm on DI_4                         measure/target/main.c (1)
 * Block 2 without its circuit blocks every start: PE15 is then low. */

/* >>> PROPOSED 2: hardware trip, Driver part 1 of 5. Counts down after a trip, in ms */
//static volatile uint8_t hw_trip;
/* <<< PROPOSED 2 */

/* ---- gate outputs ----------------------------------------------------------- */

/* Timer output modes (OCxM bits, reference manual RM0008):
 * 4 = output forced inactive, 5 = forced active, 6 = PWM (pulse train) */
#define OCM_FORCE_OFF 4u
#if BOARD_GATE_CARRIER_HZ
#define OCM_ON 6u /* PWM mode 1 */
#else
#define OCM_ON 5u /* force active */
#endif

/* EMERGENCY GATE OFF. Clearing the one MOE bit switches all three gate pins to the
 * "SCR off" level in hardware, whatever the timer channels are doing. An SCR that is
 * already conducting stops at its next current zero (at most about half a cycle). */
static void gates_kill(void)
{
    TIM1->BDTR &= ~TIM_BDTR_MOE; /* every gate pin goes to its idle level */
    gates_running = 0;
}

/* Switches the gate of one phase on or off (0 = A, 1 = B, 2 = C).
 * On this board pin LOW = SCR on, see board_ctrl.h.
 * PIN CHECK: phase A = PE14 (TIM1_CH4), B = PE12 (TIM1_CH3N), C = PE10 (TIM1_CH2N).
 * Each case must drive the SCR pair of the same phase as sync_edge() below. */
static void gate_out(int phase, int on)
{
    uint32_t m = on ? OCM_ON : OCM_FORCE_OFF;
    switch (phase) {
    case 0: TIM1->CCMR2 = (TIM1->CCMR2 & ~TIM_CCMR2_OC4M) | (m << TIM_CCMR2_OC4M_Pos); break;  /* PE14 CH4 */
    case 1: TIM1->CCMR2 = (TIM1->CCMR2 & ~TIM_CCMR2_OC3M) | (m << TIM_CCMR2_OC3M_Pos); break;  /* PE12 CH3N */
    default: TIM1->CCMR1 = (TIM1->CCMR1 & ~TIM_CCMR1_OC2M) | (m << TIM_CCMR1_OC2M_Pos); break; /* PE10 CH2N */
    }
    if (on) TIM1->EGR = TIM_EGR_UG; /* restart the train: the first pulse starts now */
}

/* Prepares the gate outputs in the OFF state. It must stay the first action in main().
 * PIN CHECK: the gate pins are PE14, PE12, PE10. They cannot be moved freely: only pins
 * with a TIM1 output work here (full remap: CH1 PE9, CH1N PE8, CH2 PE11, CH2N PE10,
 * CH3 PE13, CH3N PE12, CH4 PE14). When changing one, change pins[] here, the
 * CCER/CR2 bits below, and gate_out(). GATE_PORTS and GATE_PINS are at the top of this file. */
static void gate_init(void)
{
    GPIO_TypeDef *const ports[3] = GATE_PORTS; /* defined at the top of this file */
    const unsigned pins[3] = GATE_PINS;
    int i;
    for (i = 0; i < 3; i++) { /* defined idle level before the timer takes over */
        ports[i]->BSRR = BOARD_GATE_ACTIVE_HIGH ? 1uL << (pins[i] + 16u) : 1uL << pins[i];
        bsp_pin(ports[i], pins[i], PIN_OUT_50M);
    }
    /* Full remap puts TIM1 on port E. JTAG is off, SWD stays on: program and debug
     * with the two-wire SWD connection (PA13, PA14) only. */
    AFIO->MAPR = (AFIO->MAPR & ~(AFIO_MAPR_TIM1_REMAP | AFIO_MAPR_SWJ_CFG)) | GATE_REMAP |
                 AFIO_MAPR_SWJ_CFG_JTAGDISABLE;
#if BOARD_GATE_CARRIER_HZ
    /* Pulse train: period = 72 MHz / carrier, on-time = duty percent of it */
    TIM1->ARR = 72000000u / BOARD_GATE_CARRIER_HZ - 1u;
    TIM1->CCR2 = TIM1->CCR3 = TIM1->CCR4 = 72000000u / BOARD_GATE_CARRIER_HZ * BOARD_GATE_DUTY_PCT / 100u;
#endif
    TIM1->CCMR1 = OCM_FORCE_OFF << TIM_CCMR1_OC2M_Pos;
    TIM1->CCMR2 = (OCM_FORCE_OFF << TIM_CCMR2_OC3M_Pos) | (OCM_FORCE_OFF << TIM_CCMR2_OC4M_Pos);
#if BOARD_GATE_ACTIVE_HIGH
    /* Active high: idle level low. CHxN outputs are switched on by CCxNE. */
    TIM1->CR2 = 0;
    TIM1->CCER = TIM_CCER_CC2NE | TIM_CCER_CC3NE | TIM_CCER_CC4E;
#else
    /* Active low: outputs inverted (CCxP/CCxNP) and idle level high (OISx) */
    TIM1->CR2 = TIM_CR2_OIS2N | TIM_CR2_OIS3N | TIM_CR2_OIS4;
    TIM1->CCER = TIM_CCER_CC2NE | TIM_CCER_CC3NE | TIM_CCER_CC4E | TIM_CCER_CC2NP | TIM_CCER_CC3NP | TIM_CCER_CC4P;
#endif
    TIM1->BDTR = TIM_BDTR_OSSI; /* MOE = 0: outputs driven to the idle level */
    /* >>> PROPOSED 2: hardware trip, part 2 of 5.
     * PE15 (pin 46) = TIM1_BKIN with pull-down. LOW or an open wire switches all three gates
     * off in hardware (break input, active low). They stay off until the program allows them again */
//    GPIOE->BRR = 1u << 15;
//    bsp_pin(GPIOE, 15, PIN_IN_PULL);
//    TIM1->BDTR = TIM_BDTR_OSSI | TIM_BDTR_BKE;
    /* <<< PROPOSED 2 */
    TIM1->EGR = TIM_EGR_UG;
    TIM1->CR1 = TIM_CR1_CEN;
    for (i = 0; i < 3; i++) bsp_pin(ports[i], pins[i], PIN_AF_50M);
}

/* ---- priority 0 -------------------------------------------------------------- */

/* A sync input has changed: pass the edge and its time to the phase detector.
 * phase: 0 = A, 1 = B, 2 = C. t = time in microseconds. */
static void sync_edge(int phase, uint32_t idr_bit, uint16_t t)
{
    int level = idr_bit != 0;
    ps_edge(&sync_st, phase, BOARD_SYNC_ACTIVE_HIGH ? level : !level, t, g_ms);
    if (!sync_st.valid) gates_kill(); /* no firing without a trustworthy reference */
}

/* PIN CHECK: the three sync inputs. The interrupt belongs to the pin NUMBER, not to
 * the port: pin 2 = EXTI2, pin 4 = EXTI4, pins 10 to 15 = EXTI15_10. To move a sync
 * input, change all of these together:
 *   1. the handler name, the EXTI_PR_PRx flag and the IDR bit here
 *   2. the port selection and the line numbers in timebase_init()
 *   3. the NVIC lines in main()
 * The three inputs need three different pin numbers.
 *
 * Sync_B on PA2 */
void EXTI2_IRQHandler(void)
{
    uint16_t t = (uint16_t)TIM2->CNT;
    EXTI->PR = EXTI_PR_PR2;
    sync_edge(1, GPIOA->IDR & GPIO_IDR_IDR2, t);
}

/* PIN CHECK: Sync_C on PA4 */
void EXTI4_IRQHandler(void)
{
    uint16_t t = (uint16_t)TIM2->CNT;
    EXTI->PR = EXTI_PR_PR4;
    sync_edge(2, GPIOA->IDR & GPIO_IDR_IDR4, t);
}

/* PIN CHECK: Sync_A on PB11 */
void EXTI15_10_IRQHandler(void)
{
    uint16_t t = (uint16_t)TIM2->CNT;
    EXTI->PR = EXTI_PR_PR11;
    sync_edge(0, GPIOB->IDR & GPIO_IDR_IDR11, t);
}

/* Sets the time of the next gate on/off event: CCR1 = A, CCR2 = B, CCR3 = C */
static void load_compare(int phase) { (&TIM2->CCR1)[phase] = gates.next[phase]; }

/* Runs every millisecond: checks the sync, starts or stops the firing, reads Sig_x. */
static void tick_1ms(void)
{
    static uint8_t n, cnt[3];
    uint32_t a = GPIOA->IDR, b = GPIOB->IDR;
    uint8_t sig[3];
    int i;

    g_ms++;
    ps_poll(&sync_st, g_ms);
    /* >>> PROPOSED 2: hardware trip, part 3 of 5. Notices the trip and prevents a restart */
//    if ((TIM1->SR & TIM_SR_BIF) || !(GPIOE->IDR & GPIO_IDR_IDR15)) {
//        TIM1->SR = (uint16_t)~TIM_SR_BIF;
//        req_enable = 0;
//        if (gates_running) gates_kill();
//        hw_trip = 100; /* keep the message for 100 ms, so that the main loop sees it */
//    } else if (hw_trip) {
//        hw_trip--;
//    }
    /* <<< PROPOSED 2 */
    /* SAFETY: without a valid sync or without permission from ctrl_tick() the gates are
     * switched off here, at the latest after 1 ms. */
    if (!sync_st.valid || !req_enable) {
        if (gates_running) gates_kill();
    } else if (!gates_running) {
        gs_set(&gates, req_alpha, req_full);
        gs_begin(&gates, &sync_st, (uint16_t)TIM2->CNT);
        for (i = 0; i < 3; i++) {
            gate_out(i, 0);
            load_compare(i);
        }
        TIM2->SR = (uint16_t)~(TIM_SR_CC1IF | TIM_SR_CC2IF | TIM_SR_CC3IF);
        gates_running = 1;
        /* THE ONLY PLACE where the gate outputs are enabled. */
        TIM1->BDTR |= TIM_BDTR_MOE;
    } else {
        gs_set(&gates, req_alpha, req_full);
    }

    /* share of time with voltage across each SCR pair, over 200 ms */
    /* PIN CHECK: Sig_A = PB10, Sig_B = PA1, Sig_C = PA3 */
    sig[0] = (b & GPIO_IDR_IDR10) != 0;
    sig[1] = (a & GPIO_IDR_IDR1) != 0;
    sig[2] = (a & GPIO_IDR_IDR3) != 0;
    for (i = 0; i < 3; i++) cnt[i] = (uint8_t)(cnt[i] + (sig[i] == BOARD_SIG_BLOCKING_LEVEL));
    if (++n == 200u) {
        for (i = 0; i < 3; i++) {
            block_pct[i] = (uint8_t)(cnt[i] / 2u);
            cnt[i] = 0;
        }
        n = 0;
    }
}

/* Firing events. The timer calls this at the exact firing time of each phase;
 * gs_event() decides if the gate goes on or off and when the next event is. */
void TIM2_IRQHandler(void)
{
    uint32_t sr = TIM2->SR;
    int i;
    for (i = 0; i < 3; i++) {
        uint32_t flag = TIM_SR_CC1IF << i;
        if (!(sr & flag)) continue;
        TIM2->SR = (uint16_t)~flag;
        if (!gates_running) continue;
        gate_out(i, gs_event(&gates, &sync_st, i, (uint16_t)TIM2->CNT));
        load_compare(i);
    }
    if (sr & TIM_SR_CC4IF) {
        TIM2->SR = (uint16_t)~TIM_SR_CC4IF;
        TIM2->CCR4 = (uint16_t)(TIM2->CCR4 + 1000u);
        tick_1ms();
    }
}

void NMI_Handler(void) /* crystal failure: timing is lost */
{
    TIM1->BDTR &= ~TIM_BDTR_MOE;
    RCC->CIR |= RCC_CIR_CSSC;
    NVIC_SystemReset();
}

void HardFault_Handler(void)
{
    TIM1->BDTR &= ~TIM_BDTR_MOE;
    NVIC_SystemReset();
}

void USART1_IRQHandler(void) { bus_irq(&bus); }

static void timebase_init(void)
{
    TIM2->PSC = 71;
    TIM2->ARR = 0xFFFF;
    TIM2->EGR = TIM_EGR_UG;
    TIM2->SR = 0;
    TIM2->CCR4 = 1000;
    TIM2->DIER = TIM_DIER_CC1IE | TIM_DIER_CC2IE | TIM_DIER_CC3IE | TIM_DIER_CC4IE;
    TIM2->CR1 = TIM_CR1_CEN;

    /* PIN CHECK: port of each sync input: line 2 = PA2, line 4 = PA4, line 11 = PB11 */
    AFIO->EXTICR[0] = AFIO_EXTICR1_EXTI2_PA;
    AFIO->EXTICR[1] = AFIO_EXTICR2_EXTI4_PA;
    AFIO->EXTICR[2] = AFIO_EXTICR3_EXTI11_PB;
    /* Interrupt on both edges: the pulse centre is the reference for the firing angle */
    EXTI->RTSR = EXTI->FTSR = EXTI->IMR = (1u << 2) | (1u << 4) | (1u << 11);
    EXTI->PR = 0x7FFFF;
}

/* ---- configuration flash ------------------------------------------------------ */

#ifndef SIM_PROTEUS
static int flash_wait(void)
{
    uint32_t bad;
    while (FLASH->SR & FLASH_SR_BSY) {}
    bad = FLASH->SR & (FLASH_SR_PGERR | FLASH_SR_WRPRTERR);
    FLASH->SR = FLASH_SR_EOP | FLASH_SR_PGERR | FLASH_SR_WRPRTERR;
    return bad != 0;
}

static void flash_unlock(void)
{
    if (FLASH->CR & FLASH_CR_LOCK) {
        FLASH->KEYR = 0x45670123u;
        FLASH->KEYR = 0xCDEF89ABu;
    }
}

/* An erase stops the CPU for up to 40 ms, so ctrl_app only saves with the gates off. */
static int flash_erase(uint32_t page)
{
    int bad;
    bsp_watchdog_feed();
    flash_unlock();
    FLASH->CR |= FLASH_CR_PER;
    FLASH->AR = NVM_ADDR + page * NVM_PAGE_SIZE;
    FLASH->CR |= FLASH_CR_STRT;
    bad = flash_wait();
    FLASH->CR &= ~FLASH_CR_PER;
    FLASH->CR |= FLASH_CR_LOCK;
    return bad;
}

static int flash_write(uint32_t off, uint16_t v)
{
    int bad;
    flash_unlock();
    FLASH->CR |= FLASH_CR_PG;
    *(volatile uint16_t *)(NVM_ADDR + off) = v;
    bad = flash_wait();
    FLASH->CR &= ~FLASH_CR_PG;
    FLASH->CR |= FLASH_CR_LOCK;
    return bad;
}

static const nvm_dev_t nvm = {(const uint8_t *)NVM_ADDR, flash_erase, flash_write};
#else
/* Simulation: the settings are kept in RAM and are lost when the simulation stops */
static uint8_t sim_mem[NVM_PAGES * NVM_PAGE_SIZE];
static int flash_erase(uint32_t page)
{
    memset(sim_mem + page * NVM_PAGE_SIZE, 0xFF, NVM_PAGE_SIZE);
    return 0;
}
static int flash_write(uint32_t off, uint16_t v)
{
    sim_mem[off] = (uint8_t)v;
    sim_mem[off + 1u] = (uint8_t)(v >> 8);
    return 0;
}
static const nvm_dev_t nvm = {sim_mem, flash_erase, flash_write};

/* Simulation: example settings, marked as confirmed, so that START works without entering
 * every parameter by hand. This code does not exist in the program for the real board. */
static void sim_preset(void)
{
    uint8_t reply[PROTO_MAX_FRAME];
    proto_frame_t f;
    memset(&f, 0, sizeof f);
    app.cfg.value[P_RAMP_TIME] = 20; /* 2.0 s: the simulation runs slower than real time */
    app.cfg.set_mask = 0xFFFFFFFFu;
    app.state = ST_INHIBITED; /* parameters are accepted only in this state */
    f.dst = NODE_CTRL;
    f.src = NODE_HMI;
    f.type = MSG_PARAM_SET;
    f.len = 7;
    f.payload[0] = P_RESTART_DELAY;
    f.payload[1] = 5; /* s */
    (void)ctrl_rx(&app, &f, 0, reply);
    app.state = ST_INIT;
}
#endif

/* ---- main ---------------------------------------------------------------------- */

int main(void)
{
    uint8_t cause, reply[PROTO_MAX_FRAME];
    uint32_t last = 0;
    proto_frame_t f;
    ctrl_in_t in;
    int c, i;

    RCC->APB2ENR |= RCC_APB2ENR_AFIOEN | RCC_APB2ENR_IOPAEN | RCC_APB2ENR_IOPBEN | RCC_APB2ENR_IOPEEN |
                    RCC_APB2ENR_TIM1EN | RCC_APB2ENR_USART1EN;
    RCC->APB1ENR |= RCC_APB1ENR_TIM2EN;
    /* Port A, B, E and the timers now have a clock. PIN CHECK: if you move a pin to
     * another port, also enable the clock of that port above (RCC_APB2ENR_IOPxEN). */
    gate_init(); /* first action: gate pins to a driven, inactive level */

    cause = bsp_reset_cause();
    if (!bsp_clock_init()) { /* firing on an RC oscillator is not acceptable */
        bsp_delay_us(500000);
        NVIC_SystemReset();
    }
    bsp_watchdog_start();

    /* PIN CHECK: LED on PB12 (also in the main loop below) */
    bsp_pin(GPIOB, 12, PIN_OUT_2M);
    /* >>> PROPOSED 1: gate enable, part 1 of 2. PB13 (pin 52) feeds the charge pump */
//    GPIOB->BSRR = 1uL << 29; /* PB13 low */
//    bsp_pin(GPIOB, 13, PIN_OUT_2M);
    /* <<< PROPOSED 1 */
    /* sync and signal inputs have external resistors: reset state (floating) is right */
    /* PIN CHECK: bus RX on PA10 with pull-up, bus TX on PA9 (USART1, no remap) */
    GPIOA->BSRR = 1u << 10;
    bsp_pin(GPIOA, 10, PIN_IN_PULL);
    bus_init(&bus, USART1, 72000000u, GPIOA, 9, 1);
    proto_parser_init(&parser);
    ps_init(&sync_st);
#ifdef SIM_PROTEUS
    memset(sim_mem, 0xFF, sizeof sim_mem);
    ctrl_init(&app, &nvm, cause, 0);
    sim_preset();
#else
    ctrl_init(&app, &nvm, cause, 0);
#endif

    /* Lower number = more urgent. Do not give anything a priority equal to or above
     * the firing interrupts: a delay there shifts the firing angle. */
    NVIC_SetPriorityGrouping(3); /* 4 bits preemption */
    NVIC_SetPriority(EXTI2_IRQn, 0);
    NVIC_SetPriority(EXTI4_IRQn, 0);
    NVIC_SetPriority(EXTI15_10_IRQn, 0);
    NVIC_SetPriority(TIM2_IRQn, 0);
    NVIC_SetPriority(USART1_IRQn, 5);
    timebase_init();
    NVIC_EnableIRQ(EXTI2_IRQn);
    NVIC_EnableIRQ(EXTI4_IRQn);
    NVIC_EnableIRQ(EXTI15_10_IRQn);
    NVIC_EnableIRQ(TIM2_IRQn);
    NVIC_EnableIRQ(USART1_IRQn);

    for (;;) {
        uint32_t now = g_ms;
        /* 1. Answer the display board */
        while ((c = bus_getc(&bus)) >= 0) {
            if (proto_feed(&parser, (uint8_t)c, g_ms, &f)) {
                uint8_t n = ctrl_rx(&app, &f, g_ms, reply);
                if (n) bus_send(&bus, reply, n);
            }
        }
        if (now == last) continue; /* the watchdog also guards the tick interrupt */
        last = now;
        /* 2. Once per ms: collect the inputs, with interrupts off so the values belong together */
        memset(&in, 0, sizeof in);
        __disable_irq();
        in.sync_valid = sync_st.valid;
        in.seq = sync_st.seq;
        in.period_us = sync_st.period;
        sync_st.offset_x10 = (int16_t)app.cfg.value[P_SYNC_OFFSET];
        __enable_irq();
        for (i = 0; i < 3; i++) in.blocking_pct[i] = block_pct[i];
        in.hw_confirmed = BOARD_HW_CONFIRMED;
        /* >>> PROPOSED 2: hardware trip, part 4 of 5. Reports the trip to the state machine (fault E20) */
//        in.hw_trip = hw_trip != 0;
        /* <<< PROPOSED 2 */
        now = g_ms;
        /* 3. State machine and all protections: control/core/ctrl_app.c */
        ctrl_tick(&app, &in, now);

        __disable_irq();
        /* 4. Hand the result to the interrupts. SAFETY: with BOARD_HW_CONFIRMED = 0 the
         * firing can never be requested, whatever the application decides. */
        req_enable = (uint8_t)(app.gate.enable && BOARD_HW_CONFIRMED);
        /* >>> PROPOSED 2: hardware trip, part 5 of 5. A trip since step 2 has priority */
//        if (hw_trip) req_enable = 0;
        /* <<< PROPOSED 2 */
        req_alpha = app.gate.alpha_x10;
        req_full = app.gate.full;
        if (!req_enable && gates_running) gates_kill(); /* stop now, not at the next tick */
        __enable_irq();

        /* >>> PROPOSED 1: gate enable, part 2 of 2.
         * PB13 changes every ms (500 Hz) only while firing is requested and this loop runs.
         * A pin stuck high or low gives no supply to the optotriac LEDs */
//        if (req_enable) GPIOB->BSRR = (now & 1u) ? 1uL << 13 : 1uL << 29;
//        else GPIOB->BSRR = 1uL << 29;
        /* <<< PROPOSED 1 */

        /* LED on PB12: slow blinking = normal, fast = fault. 1uL << 28 clears pin 12. */
        GPIOB->BSRR = (now & (app.state == ST_FAULT ? 128u : 512u)) ? 1u << 12 : 1uL << 28;
        /* If the loop hangs, the watchdog resets the MCU after about 0.4 s and the gates go off. */
        bsp_watchdog_feed();
    }
}
