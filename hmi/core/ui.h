/* Operator interface: screens, navigation and parameter editing (HMI-01..03). */
#ifndef UI_H
#define UI_H

#include <stdint.h>
#include "gfx.h"
#include "hmi_link.h"
#include "keys.h"

typedef enum { SCR_HOME, SCR_MENU, SCR_LIST, SCR_EDIT, SCR_CODE, SCR_WAIT, SCR_MSG, SCR_FAULT } screen_t;

typedef struct {
    screen_t scr, back;      /* back: where WAIT/MSG return to */
    uint8_t group, group_top;
    uint8_t item, item_top;
    uint8_t edit_id;
    int32_t edit_value;      /* temporary until confirmed */
    uint8_t digit;           /* code entry position */
    uint16_t code_entry;
    uint8_t code_is_new;     /* entering a new access code instead of unlocking */
    uint8_t unlocked;
    uint16_t code;
    uint32_t unlock_ms, msg_ms;
    str_id_t msg;
    uint8_t last_state;
    uint8_t want_next;
} ui_t;

void ui_init(ui_t *u);
void ui_keys(ui_t *u, hmi_link_t *l, uint8_t events, const keys_t *k, uint32_t now);
void ui_draw(ui_t *u, hmi_link_t *l, uint32_t now); /* also requests visible values */
#endif
