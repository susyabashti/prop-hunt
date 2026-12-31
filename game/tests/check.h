// The one macro the tests use.
#pragma once
#include <atomic>
#include <cstdio>

inline std::atomic<int> failures = 0;
#define CHECK(condition, ...)                                             \
    do {                                                                  \
        if (!(condition)) {                                               \
            ++failures;                                                   \
            printf("FAILED %s:%d: %s: ", __FILE__, __LINE__, #condition); \
            printf(__VA_ARGS__);                                          \
            printf("\n");                                                 \
        }                                                                 \
    } while (0)

inline int report() {
    if (failures) printf("%d checks failed\n", failures.load());
    else printf("All checks passed\n");
    return failures ? 1 : 0;
}
