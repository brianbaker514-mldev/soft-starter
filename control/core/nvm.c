#include "nvm.h"
#include "fsd_proto.h"
#include <string.h>

/* slot: magic u16 | layout u16 | len u16 | crc u16 | seq u32 | data
 * crc covers layout, len, seq and data */
#define MAGIC 0x4653u
#define HDR 12u

static uint16_t slot_crc(const uint8_t *s, uint16_t len)
{
    uint8_t tmp[NVM_SLOT_SIZE];
    memcpy(tmp, s + 2, 4);
    memcpy(tmp + 4, s + 8, 4u + len);
    return proto_crc16(tmp, 8u + len);
}

static int newest(const nvm_dev_t *d, uint32_t *seq)
{
    int best = -1;
    uint32_t i;
    for (i = 0; i < NVM_SLOTS; i++) {
        const uint8_t *s = d->base + i * NVM_SLOT_SIZE;
        uint16_t len = get_u16(s + 4);
        uint32_t q;
        if (get_u16(s) != MAGIC || len > NVM_MAX_DATA || get_u16(s + 6) != slot_crc(s, len)) continue;
        q = get_u32(s + 8);
        if (best < 0 || (int32_t)(q - *seq) > 0) {
            best = (int)i;
            *seq = q;
        }
    }
    return best;
}

int nvm_load(const nvm_dev_t *d, uint16_t layout, uint8_t *data, uint16_t len)
{
    uint32_t seq = 0;
    int i = newest(d, &seq);
    const uint8_t *s;
    if (i < 0) return 0;
    s = d->base + (uint32_t)i * NVM_SLOT_SIZE;
    if (get_u16(s + 2) != layout || get_u16(s + 4) != len) return 0;
    memcpy(data, s + HDR, len);
    return 1;
}

static int blank(const uint8_t *s)
{
    uint32_t i;
    for (i = 0; i < NVM_SLOT_SIZE; i++)
        if (s[i] != 0xFFu) return 0;
    return 1;
}

int nvm_save(const nvm_dev_t *d, uint16_t layout, const uint8_t *data, uint16_t len)
{
    uint8_t buf[NVM_SLOT_SIZE];
    uint32_t seq = 0, slot, n, tries;
    int last = newest(d, &seq);

    if (len > NVM_MAX_DATA) return 0;
    memset(buf, 0xFF, sizeof buf);
    put_u16(buf, MAGIC);
    put_u16(buf + 2, layout);
    put_u16(buf + 4, len);
    put_u32(buf + 8, last < 0 ? 1u : seq + 1u);
    memcpy(buf + HDR, data, len);
    put_u16(buf + 6, slot_crc(buf, len));
    n = (HDR + len + 1u) & ~1u;

    slot = last < 0 ? 0u : ((uint32_t)last + 1u) % NVM_SLOTS;
    for (tries = 0; tries < NVM_SLOTS; tries++, slot = (slot + 1u) % NVM_SLOTS) {
        const uint32_t per_page = NVM_PAGE_SIZE / NVM_SLOT_SIZE;
        const uint8_t *s = d->base + slot * NVM_SLOT_SIZE;
        uint32_t off, bad = 0;
        if (last >= 0 && slot / per_page == (uint32_t)last / per_page && slot <= (uint32_t)last)
            return 0; /* went round the whole ring: never erase the good record */
        if (slot % per_page == 0u) {
            /* a new page: erase unless it is completely blank */
            uint32_t i, dirty = 0;
            for (i = 0; i < per_page; i++) dirty |= (uint32_t)!blank(s + i * NVM_SLOT_SIZE);
            if (dirty && d->erase_page(slot / per_page) != 0) continue;
        }
        if (!blank(s)) continue; /* remains of an interrupted save */
        /* magic goes last: an unfinished record is never a candidate */
        for (off = 2; off < n && !bad; off += 2) bad = (uint32_t)d->write_u16(slot * NVM_SLOT_SIZE + off, get_u16(buf + off));
        if (!bad) bad = (uint32_t)d->write_u16(slot * NVM_SLOT_SIZE, MAGIC);
        if (!bad && memcmp(s, buf, n) == 0) return 1;
    }
    return 0;
}
