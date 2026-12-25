#ifndef CHECK_H
#define CHECK_H
#include <stdio.h>
#include <stdlib.h>
static int g_checks, g_fails;
#define CHECK(c) do { g_checks++; if (!(c)) { if (g_fails++ < 20) printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #c); } } while (0)
#define DONE() do { printf("%s: %d checks, %d failed\n", __FILE__, g_checks, g_fails); return g_fails != 0; } while (0)
#endif
