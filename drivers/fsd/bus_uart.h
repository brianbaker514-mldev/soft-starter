/* Interrupt-driven UART for the shared inter-MCU bus, 57600 8N1.
 * The HMI drives its TX line permanently. The two slaves share one line, so a slave
 * releases its TX pin (input) except while it is answering. */
#ifndef BUS_UART_H
#define BUS_UART_H

#include "bsp.h"
#include "fsd_proto.h"

typedef struct {
    USART_TypeDef *usart;
    GPIO_TypeDef *tx_port;
    uint8_t tx_pin, slave;
    volatile uint16_t head, tail;
    uint8_t rx[256];
    uint8_t tx[PROTO_MAX_FRAME];
    volatile uint8_t tx_len, tx_pos, busy;
} bus_uart_t;

/* Clocks, remap and the RX pin are set up by the caller. */
void bus_init(bus_uart_t *b, USART_TypeDef *u, uint32_t pclk, GPIO_TypeDef *tx_port, unsigned tx_pin, int slave);
void bus_irq(bus_uart_t *b);               /* call from the USART interrupt */
int bus_getc(bus_uart_t *b);               /* -1 when empty */
int bus_send(bus_uart_t *b, const uint8_t *p, uint8_t n); /* 0 if still sending */

#endif
