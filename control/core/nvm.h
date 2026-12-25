/* Power-loss-safe record store on raw flash pages (SAFE-05).
 * Records are appended to a ring of pages. A record counts only if its CRC is
 * good, and the page holding the newest record is never the one being erased, so
 * an interrupted save always leaves the previous record readable. */
#ifndef NVM_H
#define NVM_H

#include <stdint.h>

#define NVM_PAGE_SIZE 1024u
#define NVM_PAGES 4u
#define NVM_SLOT_SIZE 256u
#define NVM_SLOTS (NVM_PAGES * NVM_PAGE_SIZE / NVM_SLOT_SIZE)
#define NVM_MAX_DATA (NVM_SLOT_SIZE - 12u)

typedef struct {
    const uint8_t *base;
    int (*erase_page)(uint32_t page);                 /* 0 = ok */
    int (*write_u16)(uint32_t offset, uint16_t value); /* 0 = ok */
} nvm_dev_t;

/* Both return 1 on success. `layout` identifies the data format. */
int nvm_load(const nvm_dev_t *d, uint16_t layout, uint8_t *data, uint16_t len);
int nvm_save(const nvm_dev_t *d, uint16_t layout, const uint8_t *data, uint16_t len);

#endif
