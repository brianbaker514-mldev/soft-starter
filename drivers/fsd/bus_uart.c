#include "bus_uart.h"
#include <string.h>

void bus_init(bus_uart_t *b, USART_TypeDef *u, uint32_t pclk, GPIO_TypeDef *tx_port, unsigned tx_pin, int slave)
{
    memset(b, 0, sizeof *b);
    b->usart = u;
    b->tx_port = tx_port;
    b->tx_pin = (uint8_t)tx_pin;
    b->slave = (uint8_t)slave;
    u->BRR = (pclk + PROTO_BAUD / 2u) / PROTO_BAUD;
    u->CR1 = USART_CR1_UE | USART_CR1_TE | USART_CR1_RE | USART_CR1_RXNEIE;
    bsp_pin(tx_port, tx_pin, slave ? PIN_IN_FLOAT : PIN_AF_50M);
}

void bus_irq(bus_uart_t *b)
{
    uint32_t sr = b->usart->SR;
    if (sr & (USART_SR_RXNE | USART_SR_ORE)) {
        uint8_t c = (uint8_t)b->usart->DR; /* also clears the error flags */
        uint16_t next = (uint16_t)((b->head + 1u) & 255u);
        if (next != b->tail) {
            b->rx[b->head] = c;
            b->head = next;
        }
    }
    if ((b->usart->CR1 & USART_CR1_TXEIE) && (sr & USART_SR_TXE)) {
        b->usart->DR = b->tx[b->tx_pos++];
        if (b->tx_pos == b->tx_len) b->usart->CR1 = (b->usart->CR1 & ~USART_CR1_TXEIE) | USART_CR1_TCIE;
    } else if ((b->usart->CR1 & USART_CR1_TCIE) && (sr & USART_SR_TC)) {
        b->usart->CR1 &= ~USART_CR1_TCIE;
        if (b->slave) bsp_pin(b->tx_port, b->tx_pin, PIN_IN_FLOAT); /* release the shared line */
        b->busy = 0;
    }
}

int bus_getc(bus_uart_t *b)
{
    uint8_t c;
    if (b->tail == b->head) return -1;
    c = b->rx[b->tail];
    b->tail = (uint16_t)((b->tail + 1u) & 255u);
    return c;
}

int bus_send(bus_uart_t *b, const uint8_t *p, uint8_t n)
{
    if (b->busy || n == 0 || n > sizeof b->tx) return 0;
    memcpy(b->tx, p, n);
    b->tx_len = n;
    b->tx_pos = 0;
    b->busy = 1;
    /* Two boards share this line. A slave drives it only while it answers; otherwise
     * both transmitters would work against each other. */
    if (b->slave) bsp_pin(b->tx_port, b->tx_pin, PIN_AF_50M);
    __disable_irq();
    b->usart->CR1 |= USART_CR1_TXEIE;
    __enable_irq();
    return 1;
}
