#include "core/pages.h"

#include <new>

#if defined(__unix__) || defined(__APPLE__)
#include <sys/mman.h>
#endif

namespace ph {
namespace {
constexpr size_t kWorthIt = size_t(1) << 20;  // Smaller ones are quicker from malloc.
}

void* take_pages(size_t bytes) {
#if defined(__unix__) || defined(__APPLE__)
    if (bytes >= kWorthIt) {
        void* const at = mmap(nullptr, bytes, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANON, -1, 0);
        if (at == MAP_FAILED) throw std::bad_alloc();
        return at;
    }
#endif
    return ::operator new(bytes);
}

void give_back_pages(void* at, size_t bytes) {
#if defined(__unix__) || defined(__APPLE__)
    if (bytes >= kWorthIt) return void(munmap(at, bytes));
#endif
    ::operator delete(at);
}

}  // namespace ph
