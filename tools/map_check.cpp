// Walks through a finished map and prints what it found. Fails if a player could get stuck in it or out of it.
// Usage: map_check village|workshop|harbor|kitchen|gulch|baths|layover|lido [content folder] [--walks 20]
// Props wander at random to find places out of sight. `--walks` tries more ways than the test does, about 10 seconds each.
#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <map>

#include "sim/map_file.h"
#include "sim/match.h"
#include "sim/paths.h"
#include "tests/check.h"

using namespace ph;

namespace {

struct Random {
    uint32_t state = 12345;
    float next() {
        state ^= state << 13;
        state ^= state >> 17;
        state ^= state << 5;
        return float(state >> 8) / 16777216.f;
    }
    float range(float a, float b) { return a + (b - a) * next(); }
};

constexpr float kReach = 1.7f;     // From the middle of a body to something it can walk up to.
constexpr int kMostObjects = 400;  // In one round. More has not been measured.

float distance_to(const std::vector<float3>& places, float3 p) {
    float best = 1e9f;
    for (const float3& at : places) best = std::min(best, length(at + float3(0, 0.8f, 0) - p));
    return best;
}

// Everybody starts somewhere they can walk away from, and things stand where they can be walked up to.
void every_place_can_be_reached(const Map& map, const std::vector<float3>& floor) {
    for (const std::vector<Spawn>* side : {&map.hunter_spawns, &map.prop_spawns})
        for (const Spawn& s : *side) CHECK(distance_to(floor, s.at + float3(0, 0.8f, 0)) < 0.8f, "nobody can walk from the start at %.1f %.1f %.1f", s.at.x, s.at.y, s.at.z);
    int far = 0;
    for (const LooseSpot& s : map.spots) {
        const float away = distance_to(floor, s.at);
        far += away > kReach;
        // Some stand on roofs that take a jump, which this does not try.
        CHECK(away < 3, "the spot at %.1f %.1f %.1f is %.1f m from any floor", s.at.x, s.at.y, s.at.z, away);
    }
    printf("%zu spots for objects, %d of them only within a jump's reach\n", map.spots.size(), far);
    CHECK(far <= int(map.spots.size()) / 20, "%d spots are out of reach", far);
}

// How far a Hunter sees from everywhere they can stand.
void views_are_short_enough(const Map& map, const Solids& solids, const std::vector<float3>& floor) {
    std::vector<float> furthest;
    for (const float3& p : floor) {
        float far = 0;
        for (int i = 0; i < 48; ++i) {
            const float angle = 2 * kPi * float(i) / 48;
            RayHit hit;
            far = std::max(far, solids.ray(p + float3(0, 1.62f, 0), {ph::cos(angle), 0, ph::sin(angle)}, 80, {}, hit) ? hit.distance : 80);
        }
        furthest.push_back(far);
    }
    std::sort(furthest.begin(), furthest.end());
    printf("The longest view is %.0f m from most places and %.0f m at worst\n", furthest[furthest.size() / 2], furthest.back());
    CHECK(furthest.back() < 80, "someone can see out of the map between %.0f m and %.0f m", length(map.hi - map.lo), furthest.back());
}

// Pushes every Prop around at random. Nothing may end up inside a wall, stuck, or outside the map.
void nobody_gets_stuck_or_out(const Map& map, const Solids& solids, const std::vector<float3>& floor) {
    Random random;
    size_t steps = 0, inside_walls = 0, rests = 0, still = 0;
    for (int form : forms_of(map.id)) {
        for (int from = 0; from < 24; ++from) {
            Motion m;
            m.position = floor[size_t(random.next() * float(floor.size() - 1))] + float3(0, 0.05f, 0);
            float yaw = random.range(0, 2 * kPi);
            Quat turn = turned_by(yaw);
            if (!make_room(solids, ShapeId(form), turn, {}, m.position, 1.5f)) continue;  // Too big for this corner.
            Gait gait;
            gait.sprint = 7.6f;
            float3 before = m.position;
            for (int t = 0; t < kStepsPerSecond * 20; ++t) {
                if (t % 45 == 0) yaw += random.range(-1.6f, 1.6f);
                turn = turn_in_place(solids, ShapeId(form), turn, blend(turn, turned_by(yaw), 0.2f), {}, m.position);
                const float3 wanted = float3(-ph::sin(yaw), 0, -ph::cos(yaw)) * gait.sprint;
                m = walk(solids, ShapeId(form), turn, {}, m, wanted, random.next() < 0.02f, gait);
                ++steps;
                inside_walls += !solids.fits(ShapeId(form), {m.position, turn}, {}, 0.035f);  // Walking lets a ceiling brush 0.03 m of the top.
                if (t % 300 == 299) {
                    ++rests;
                    still += length(m.position - before) < 0.05f;
                    before = m.position;
                }
            }
            const float3 p = m.position;
            CHECK(p.y > map.lo.y - 0.1f && p.x > map.lo.x && p.x < map.hi.x && p.z > map.lo.z && p.z < map.hi.z, "%s left the map at %.1f %.1f %.1f", form_table()[size_t(form)].id, p.x, p.y, p.z);
        }
    }
    printf("Props walked for %zu minutes. %.2f%% of steps touched a wall too deeply, %zu of %zu times one had not moved for 5 seconds\n", steps / kStepsPerSecond / 60, 100.0 * double(inside_walls) / double(steps), still,
           rests);
    CHECK(inside_walls < steps / 1000, "%zu of %zu steps were inside something", inside_walls, steps);
    CHECK(still <= rests / 50, "%zu of %zu times a Prop was stuck", still, rests);
}

// Props may freeze in the middle of a jump. Wherever they get to like that, a Hunter must be able to see and shoot some of
// them from a place to stand, or at least in a jump.
void nobody_can_hang_out_of_sight(const Map& map, const Solids& solids, const std::vector<float3>& floor, int which) {
    Random random;
    for (int i = 0; i < which; ++i) random.next();
    int tried = 0, in_a_jump = 0, hidden = 0;
    const auto shot_from = [&](const std::vector<float3>& spots, float eye, const std::vector<float3>& parts) {
        for (const float3& at : spots)
            for (const float3& part : parts) {
                const float3 from = at + float3(0, eye, 0), way = part - from;
                const float far = length(way);
                if (far < 0.05f || solids.clear(from, way / far, far - 0.02f, {})) return true;
            }
        return false;
    };
    // The places on the floor are half a metre apart, and some corners lie between them. So walk up to those, straight or in a bend.
    const auto shot_on_the_way = [&](const std::vector<float3>& spots, float3 goal, const std::vector<float3>& parts) {
        for (const float aside : {0.f, -0.4f, 0.4f})
            for (const float3& at : spots) {
                if (length(at - goal) > 5) continue;
                Motion m;
                m.position = at + float3(0, 0.02f, 0);
                for (int t = 0; t < kStepsPerSecond * 2; ++t) {
                    const float3 way(goal.x - m.position.x, 0, goal.z - m.position.z);
                    if (length(way) < 0.1f) break;
                    m = walk(solids, hunter_shape(), {}, {}, m, rotate(turned_by(aside), normalize(way)) * Gait().walk, false, Gait());
                    if (t % 6 == 0 && shot_from({m.position}, kHunterEye, parts)) return true;
                }
            }
        return false;
    };
    for (int form : forms_of(map.id)) {
        const float3 size = form_table()[size_t(form)].size;
        Motion m;
        for (int from = 0; from < 12; ++from) {
            m = {};
            m.position = floor[size_t(random.next() * float(floor.size() - 1))] + float3(0, 0.05f, 0);
            float yaw = random.range(0, 2 * kPi);
            Quat turn = turned_by(yaw);
            if (!make_room(solids, ShapeId(form), turn, {}, m.position, 1.5f)) continue;
            Gait gait;
            gait.sprint = 7.6f;
            for (int t = 0; t < kStepsPerSecond * 30; ++t) {
                if (t % 30 == 0) yaw += random.range(-1.6f, 1.6f);
                turn = turn_in_place(solids, ShapeId(form), turn, blend(turn, turned_by(yaw), 0.2f), {}, m.position);
                m = walk(solids, ShapeId(form), turn, {}, m, float3(-ph::sin(yaw), 0, -ph::cos(yaw)) * gait.sprint, random.next() < 0.06f, gait);
                if (m.grounded || random.next() > 0.06f) continue;
                const Pose hold = find_hold(solids, ShapeId(form), {m.position, turn}, {});
                std::vector<float3> parts;
                for (const float3 part : {float3(0, 0.5f, 0), float3(0, 0.95f, 0), float3(0, 0.05f, 0), float3(-0.45f, 0.5f, 0), float3(0.45f, 0.5f, 0), float3(0, 0.5f, -0.45f), float3(0, 0.5f, 0.45f)})
                    parts.push_back(hold.position + rotate(hold.turn, part * size));
                std::vector<float3> near;
                for (const float3& p : floor)
                    if (length(p - hold.position) < 18) near.push_back(p);
                // Any order but one place after the next, because its neighbours most likely see no more than it does.
                for (size_t i = near.size(); i > 1; --i) std::swap(near[i - 1], near[size_t(random.next() * float(i - 1))]);
                ++tried;
                if (shot_from(near, kHunterEye, parts) || shot_on_the_way(near, hold.position, parts)) continue;
                if (shot_from(near, kHunterEye + 1, parts)) {
                    ++in_a_jump;
                    continue;
                }
                ++hidden;
                if (hidden <= 12) printf("  a %s can hang out of sight at %.2f %.2f %.2f\n", form_table()[size_t(form)].id, double(hold.position.x), double(hold.position.y), double(hold.position.z));
            }
        }
    }
    printf("Of %d places to hang in the air, Hunters see %d only in a jump and %d not at all\n", tried, in_a_jump, hidden);
    CHECK(tried > 2000 && hidden == 0, "%d of %d places to hang in the air are out of sight", hidden, tried);
}

// Loose objects leave room around every starting place, or whoever starts beside a wall cannot walk away.
void nobody_is_boxed_in_by(const Object& o, const Map& map) {
    const float3 size = form_table()[o.form].size, at = o.pose.position;
    for (const std::vector<Spawn>* side : {&map.hunter_spawns, &map.prop_spawns})
        for (const Spawn& s : *side) {
            const float gap = length(float2(at.x - s.at.x, at.z - s.at.z)) - 0.5f * length(float2(size.x, size.z));
            CHECK(std::fabs(at.y - s.at.y) >= 2 || gap >= kClearOfStarts, "%s stands %.2f m from the start at %.1f %.1f %.1f", form_table()[o.form].id, gap, s.at.x, s.at.y, s.at.z);
        }
}

void rounds_have_enough_to_hide_among(const Map& map) {
    int most = 0, sum = 0, tiers[4] = {};
    constexpr int kRounds = 30;
    for (int round = 0; round < kRounds; ++round) {
        Match match(map, {}, uint32_t(round) * 77 + 1);
        match.start_early = true;
        for (int i = 0; i < 8; ++i) match.add_player("Player " + std::to_string(i + 1), true);
        for (int t = 0; t < kStepsPerSecond * 20 && match.objects().empty(); ++t) match.step({});
        int count = 0;
        for (const Object& o : match.objects())
            if (o.kind == Object::Kind::kLoose) ++count, ++tiers[form_table()[o.form].tier], nobody_is_boxed_in_by(o, map);
        most = std::max(most, count);
        sum += count;
    }
    printf("%d objects in a round: %d large, %d medium, %d tiny\n", sum / kRounds, tiers[1] / kRounds, tiers[2] / kRounds, tiers[3] / kRounds);
    CHECK(sum / kRounds > 150 && most <= kMostObjects, "%d objects on average and %d at most", sum / kRounds, most);
}

}  // namespace

int main(int argc, char** argv) {
    int id = 0;
    while (id < kMapCount && (argc < 2 || std::string(argv[1]) != map_folder(MapId(id)))) ++id;
    if (id == kMapCount) return fprintf(stderr, "Usage: map_check village|workshop|harbor|kitchen|gulch|baths|layover|lido [content folder] [--walks 20]\n"), 1;
    MapFile file;
    std::string error;
    if (!load_map(argc > 2 ? argv[2] : "content", MapId(id), file, error)) return fprintf(stderr, "%s\n", error.c_str()), 1;
    const Map& map = file.rules;

    const Paths paths(map);
    std::vector<float3> floor;
    std::map<int, int> storeys;
    for (uint32_t i = 0; i < paths.size(); ++i) {
        floor.push_back(paths.anywhere(i));
        ++storeys[int(std::lround(floor.back().y))];
    }
    printf("%s: %zu solids, %zu m2 of floor to walk on\n", map.name.c_str(), map.solids.size(), floor.size() / 4);
    for (const auto& [height, places] : storeys)
        if (places > 100) printf("  %4d m2 at about %d m\n", places / 4, height);

    const Solids solids(map.solids, match_shapes(), map.waters);
    every_place_can_be_reached(map, floor);
    views_are_short_enough(map, solids, floor);
    nobody_gets_stuck_or_out(map, solids, floor);
    const int walks = argc > 4 && std::string(argv[3]) == "--walks" ? std::atoi(argv[4]) : 1;
    for (int walk = 0; walk < walks; ++walk) nobody_can_hang_out_of_sight(map, solids, floor, walk);
    rounds_have_enough_to_hide_among(map);
    return report();
}
