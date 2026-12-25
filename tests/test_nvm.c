#include "check.h"
#include "nvm.h"
#include <string.h>

static uint8_t flash[NVM_PAGES * NVM_PAGE_SIZE];
static int budget = -1; /* operations until the power fails; -1 = never */
static int erases;

static int spend(void)
{
    if (budget == 0) return 0;
    if (budget > 0) budget--;
    return 1;
}
static int er(uint32_t p)
{
    if (!spend()) {
        /* interrupted erase: page content undefined */
        uint32_t i;
        for (i = 0; i < NVM_PAGE_SIZE; i += 3) flash[p * NVM_PAGE_SIZE + i] = 0xFF;
        return 1;
    }
    memset(flash + p * NVM_PAGE_SIZE, 0xFF, NVM_PAGE_SIZE);
    erases++;
    return 0;
}
static int wr(uint32_t o, uint16_t v)
{
    if (!spend()) return 1;
    if (flash[o] != 0xFF || flash[o + 1] != 0xFF) return 1; /* STM32F1 refuses non-blank cells */
    flash[o] = (uint8_t)v;
    flash[o + 1] = (uint8_t)(v >> 8);
    return 0;
}
static const nvm_dev_t dev = {flash, er, wr};

int main(void)
{
    uint8_t d[122], r[122];
    int i, cut, start;

    memset(flash, 0xFF, sizeof flash);
    CHECK(!nvm_load(&dev, 1, r, sizeof r));
    for (i = 0; i < 100; i++) {
        memset(d, i, sizeof d);
        CHECK(nvm_save(&dev, 1, d, sizeof d));
        CHECK(nvm_load(&dev, 1, r, sizeof r) && !memcmp(d, r, sizeof d));
    }
    CHECK(erases <= 26); /* wear is spread over four records per page */
    CHECK(!nvm_load(&dev, 2, r, sizeof r)); /* incompatible layout refused */

    /* cut the power at every single flash operation, for every ring position */
    for (start = 0; start < (int)NVM_SLOTS + 1; start++) {
        for (cut = 0; cut < 80; cut++) {
            memset(flash, 0xFF, sizeof flash);
            budget = -1;
            for (i = 0; i <= start + 16; i++) {
                memset(d, i, sizeof d);
                nvm_save(&dev, 1, d, sizeof d);
            }
            memset(d, 0xEE, sizeof d);
            budget = cut;
            nvm_save(&dev, 1, d, sizeof d);
            budget = -1;
            CHECK(nvm_load(&dev, 1, r, sizeof r));
            CHECK(r[0] == start + 16 || r[0] == 0xEE);
            for (i = 1; i < (int)sizeof r; i++)
                if (r[i] != r[0]) break;
            CHECK(i == sizeof r);
            /* and the store still works afterwards */
            memset(d, 0x77, sizeof d);
            CHECK(nvm_save(&dev, 1, d, sizeof d) && nvm_load(&dev, 1, r, sizeof r) && r[0] == 0x77);
        }
    }
    /* completely corrupted flash is refused, then recovered */
    for (i = 0; i < (int)sizeof flash; i++) flash[i] = (uint8_t)(i * 7);
    CHECK(!nvm_load(&dev, 1, r, sizeof r));
    CHECK(nvm_save(&dev, 1, d, sizeof d) && nvm_load(&dev, 1, r, sizeof r));
    DONE();
}
