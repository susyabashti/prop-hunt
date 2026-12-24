// The few words everyone needs: the rules, the network and the interface.
#pragma once
#include <cstdint>

namespace ph {

enum class Team : uint8_t { kNone, kHunters, kProps };

enum class Stage : uint8_t {
    kWaiting,    // Not enough players yet, or the lobby countdown.
    kHiding,     // Props hide, Hunters cannot see.
    kHunt,
    kFrenzy,     // The last part of the hunt.
    kRoundOver,
    kMatchOver,
};

// What a shot hit. The four hit marks in art/screens.
enum class HitKind : uint8_t { kScenery, kDecoy, kProp, kPop };

}  // namespace ph
