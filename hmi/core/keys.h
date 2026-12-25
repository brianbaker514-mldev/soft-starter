/* Debounce and auto-repeat for the six keys. Sample every 5 ms. */
#ifndef KEYS_H
#define KEYS_H
#include <stdint.h>

#define KEY_BACK 0x01u
#define KEY_UP 0x02u
#define KEY_OK 0x04u
#define KEY_START 0x08u
#define KEY_DOWN 0x10u
#define KEY_STOP 0x20u
#define KEY_ALL 0x3Fu

typedef struct {
    uint8_t down;      /* debounced */
    uint8_t cnt[6];
    uint16_t hold;     /* samples UP or DOWN has been held */
    uint16_t repeats;  /* auto-repeat count, for acceleration */
} keys_t;

void keys_init(keys_t *k);
/* raw: 1 bits = pressed. Returns press events, including UP/DOWN repeats. */
uint8_t keys_scan(keys_t *k, uint8_t raw);
#endif
