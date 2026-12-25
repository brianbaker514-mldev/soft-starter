/* Vector table for the cross check. The Keil projects use startup_stm32f103xb.s. */
#include <stddef.h>
#include <stdint.h>
extern uint32_t _estack, _sidata, _sdata, _edata, _sbss, _ebss;
int main(void);
void SystemInit(void);
size_t strlen(const char *s) { const char *p = s; while (*p) p++; return (size_t)(p - s); }
void Reset_Handler(void)
{
    volatile uint32_t *s = &_sidata, *d = &_sdata;
    while (d < &_edata) *d++ = *s++;
    for (d = &_sbss; d < &_ebss;) *d++ = 0;
    SystemInit();
    main();
    for (;;) {}
}
void Default_Handler(void) { for (;;) {} }
#define W(n) void n(void) __attribute__((weak, alias("Default_Handler")));
W(NMI_Handler) W(HardFault_Handler) W(SysTick_Handler) W(EXTI2_IRQHandler) W(EXTI4_IRQHandler)
W(TIM2_IRQHandler) W(USART1_IRQHandler) W(USART3_IRQHandler) W(EXTI15_10_IRQHandler)
#define IRQ(n) [16 + (n)]
__attribute__((section(".isr"), used)) void (*const vectors[59])(void) = {
    [0] = (void (*)(void))&_estack, Reset_Handler, NMI_Handler, HardFault_Handler,
    [4] = Default_Handler, Default_Handler, Default_Handler, [11] = Default_Handler,
    [14] = Default_Handler, SysTick_Handler,
    IRQ(8) = EXTI2_IRQHandler, IRQ(10) = EXTI4_IRQHandler, IRQ(28) = TIM2_IRQHandler,
    IRQ(37) = USART1_IRQHandler, IRQ(39) = USART3_IRQHandler, IRQ(40) = EXTI15_10_IRQHandler};
