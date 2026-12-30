// Plays many matches between bots and prints how they went, to judge the balance of the rules.
// Usage: bot_matches [matches] [team size] [skill 0..1] [village|workshop|harbor|kitchen|gulch|baths|layover|lido] [content folder] [seed] [hunt seconds]
// Without a map it plays in the plaza that needs no files.
#include <chrono>
#include <cstdio>
#include <cstdlib>

#include "sim/map_file.h"
#include "tests/bot_match.h"

using namespace ph;

int main(int argc, char** argv) {
    const int matches = argc > 1 ? std::atoi(argv[1]) : 4;
    Rules rules;
    rules.last_catch_seconds = 0;  // Nobody is watching.
    rules.team_size = argc > 2 ? std::atoi(argv[2]) : 4;
    const float skill = argc > 3 ? float(std::atof(argv[3])) : 0.5f;
    MapFile map;
    map.rules = make_plaza();
    if (argc > 4) {
        int id = 0;
        while (id < kMapCount && std::string(argv[4]) != map_folder(MapId(id))) ++id;
        std::string error = "There is no such map";
        if (id == kMapCount || !load_map(argc > 5 ? argv[5] : "content", MapId(id), map, error)) return fprintf(stderr, "%s\n", error.c_str()), 1;
    }
    if (argc > 7) rules.hunt_seconds = float(std::atof(argv[7]));  // To try how much time a map needs.
    else if (map.rules.hunt_seconds > 0) rules.hunt_seconds = map.rules.hunt_seconds;
    const uint32_t seed = argc > 6 ? uint32_t(std::atoi(argv[6])) : 0;
    const auto paths = std::make_shared<const Paths>(map.rules);
    int rounds = 0, hunters = 0, pops = 0, popped_tier[4] = {}, decoys = 0, changes = 0, dropped = 0, flashes = 0, shots = 0, on_target = 0, slides = 0, reloads = 0, fast = 0;
    double hunt_seconds = 0, life = 0, worst_ms = 0, total_ms = 0;
    long steps = 0, walking = 0, stuck = 0, in_the_air = 0;
    for (int m = 0; m < matches; ++m) {
        BotMatch game(map.rules, paths, rules, (seed * 1000 + uint32_t(m)) * 7919 + 1, skill);
        Tick hunt_began = 0;
        for (int t = 0; t < 60 * 60 * 40 && game.match.round().stage != Stage::kMatchOver; ++t) {
            const auto from = std::chrono::steady_clock::now();
            game.step();
            const double ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - from).count();
            worst_ms = std::max(worst_ms, ms);
            total_ms += ms;
            ++steps;
            if (const Stage s = game.match.round().stage; s == Stage::kHunt || s == Stage::kFrenzy)
                for (size_t i = 0; i < game.bots.size(); ++i) {
                    const Actor& a = game.match.players()[i].actor;
                    if (!a.alive || a.team != Team::kHunters || !game.bots[i].walking()) continue;
                    ++walking;
                    stuck += length(float2(a.motion.velocity.x, a.motion.velocity.z)) < 0.5f;
                    in_the_air += !a.motion.grounded;
                }
            for (const Event& e : game.match.events()) {
                if (e.what == What::kStageBegan && Stage(e.detail) == Stage::kHunt) hunt_began = game.match.now();
                if (e.what == What::kStageBegan && (Stage(e.detail) == Stage::kRoundOver || Stage(e.detail) == Stage::kMatchOver)) {
                    ++rounds;
                    hunters += game.match.round().winner == Team::kHunters;
                    hunt_seconds += double(game.match.now() - hunt_began) / 60;
                }
                if (e.what == What::kPropPopped) ++pops, ++popped_tier[form_table()[size_t(e.detail)].tier], life += double(game.match.now() - hunt_began) / 60;
                decoys += e.what == What::kDecoyPopped;
                changes += e.what == What::kFormChange;
                dropped += e.what == What::kDecoyDropped;
                flashes += e.what == What::kFlashUsed;
                slides += e.what == What::kSlide;
                if (e.what == What::kReload && e.amount != 2) ++reloads, fast += e.seed != 0;
                shots += e.what == What::kShot;
                on_target += e.what == What::kImpact && (e.hit == HitKind::kProp || e.hit == HitKind::kPop);
            }
        }
    }
    const double r = std::max(rounds, 1);
    printf("%d matches, %d rounds. Hunters won %.0f%%. A hunt lasted %.0f s, a popped Prop %.0f s.\n", matches, rounds, 100 * hunters / r, hunt_seconds / r, life / std::max(pops, 1));
    printf("Each round: %.1f of %d Props popped (large %.1f, medium %.1f, tiny %.1f), %.0f shots, %.0f hits, %.1f decoys dropped, %.1f popped, %.1f form changes, %.1f flashes.\n", pops / r,
           rules.team_size, popped_tier[1] / r, popped_tier[2] / r, popped_tier[3] / r, shots / r, on_target / r, dropped / r, decoys / r, changes / r, flashes / r);
    printf("While going somewhere, Hunters were stuck %.1f%% of the time and in the air %.1f%%. They slid %.1f times a round and reloaded %.1f times, %.0f%% of them fast.\n", 100 * double(stuck) / double(std::max(walking, 1l)), 100 * double(in_the_air) / double(std::max(walking, 1l)), slides / r, reloads / r, 100.0 * fast / std::max(reloads, 1));
    printf("One step took %.3f ms on average and %.2f ms at worst, bots included.\n", total_ms / double(steps), worst_ms);
}
