// Memory for long lists that are only there while something loads. It comes straight from the system and goes straight
// back, while malloc may keep what was freed for the rest of the game.
#pragma once
#include <cstddef>
#include <vector>

namespace ph {

void* take_pages(size_t bytes);  // Throws std::bad_alloc like new.
void give_back_pages(void* at, size_t bytes);

template <typename T>
struct FromSystem {
    using value_type = T;
    FromSystem() = default;
    template <typename U>
    FromSystem(const FromSystem<U>&) {}
    T* allocate(size_t n) { return static_cast<T*>(take_pages(n * sizeof(T))); }
    void deallocate(T* at, size_t n) { give_back_pages(at, n * sizeof(T)); }
    bool operator==(const FromSystem&) const { return true; }
};

template <typename T>
using LongList = std::vector<T, FromSystem<T>>;

}  // namespace ph
