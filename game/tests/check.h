// The one macro every test uses.
#pragma once
#include <cstdio>

extern int failures;
#define CHECK(condition, ...)                                     \
    do {                                                          \
        if (!(condition)) {                                       \
            ++failures;                                           \
            printf("FAILED %s:%d: %s: ", __FILE__, __LINE__, #condition); \
            printf(__VA_ARGS__);                                  \
            printf("\n");                                         \
        }                                                         \
    } while (0)
