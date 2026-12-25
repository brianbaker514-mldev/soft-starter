#include "keys.h"
#include <string.h>

#define DEBOUNCE 4u       /* 20 ms */
#define REPEAT_DELAY 100u /* 500 ms */
#define REPEAT_EVERY 16u  /* 80 ms */

void keys_init(keys_t *k)
{
    memset(k, 0, sizeof *k);
    /* Everything counts as held: a key stuck at power-up makes no event until it
     * has been released (SAFE-03). */
    k->down = KEY_ALL;
}

uint8_t keys_scan(keys_t *k, uint8_t raw)
{
    uint8_t ev = 0;
    int i;
    for (i = 0; i < 6; i++) {
        uint8_t bit = (uint8_t)(1u << i);
        if (((raw ^ k->down) & bit) == 0) {
            k->cnt[i] = 0;
        } else if (++k->cnt[i] >= DEBOUNCE) {
            k->cnt[i] = 0;
            k->down ^= bit;
            if (k->down & bit) ev |= bit;
        }
    }
    /* repeat only for exactly one held arrow key */
    if (k->down == KEY_UP || k->down == KEY_DOWN) {
        if (++k->hold >= REPEAT_DELAY) {
            k->hold = REPEAT_DELAY - REPEAT_EVERY;
            if (k->repeats < 1000u) k->repeats++;
            ev |= k->down;
        }
    } else {
        k->hold = 0;
        k->repeats = 0;
    }
    return ev;
}
