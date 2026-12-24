// Plays matches with nobody but bots.
#pragma once
#include <memory>

#include "sim/bots.h"

namespace ph {

struct BotMatch {
    Match match;
    std::vector<Bot> bots;

    BotMatch(const Rules& rules, uint32_t seed, float skill = 0.5f) : match(make_plaza(), rules, seed) {
        static const auto paths = std::make_shared<const Paths>(make_plaza());
        for (int i = 0; i < rules.team_size * 2; ++i) {
            match.add_player("Bot " + std::to_string(i + 1), true);
            bots.emplace_back(paths, seed * 31 + uint32_t(i) * 977 + 5, skill);
        }
    }
    void step() {
        std::array<Input, kMaxPlayers> inputs;
        for (size_t i = 0; i < bots.size(); ++i) inputs[i] = bots[i].think(match, int(i));
        match.step(inputs);
    }
};

}  // namespace ph
