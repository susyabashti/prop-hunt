// Plays matches with nobody but bots.
#pragma once
#include <memory>

#include "sim/bots.h"

namespace ph {

struct BotMatch {
    Match match;
    std::vector<Bot> bots;

    BotMatch(const Map& map, std::shared_ptr<const Paths> paths, const Rules& rules, uint32_t seed, float skill = 0.5f) : match(map, rules, seed) {
        for (int i = 0; i < rules.team_size * 2; ++i) {
            match.add_player("Bot " + std::to_string(i + 1), true);
            bots.emplace_back(paths, seed * 31 + uint32_t(i) * 977 + 5, skill);
        }
    }
    // In the plaza that needs no files.
    BotMatch(const Rules& rules, uint32_t seed, float skill = 0.5f) : BotMatch(make_plaza(), plaza_paths(), rules, seed, skill) {}
    static std::shared_ptr<const Paths> plaza_paths() {
        static const auto paths = std::make_shared<const Paths>(make_plaza());
        return paths;
    }
    void step() {
        std::array<Input, kMaxPlayers> inputs;
        for (size_t i = 0; i < bots.size(); ++i) inputs[i] = bots[i].think(match, int(i));
        match.step(inputs);
    }
    int count_props() const {
        int left = 0;
        for (const Player& p : match.players()) left += p.present && p.actor.alive && p.actor.team == Team::kProps;
        return left;
    }
};

}  // namespace ph
