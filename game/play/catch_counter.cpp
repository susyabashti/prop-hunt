#include "play/catch_counter.h"

#include <algorithm>
#include <fstream>
#include <iterator>

#include "assets/join.h"
#include "core/json.h"
#include "core/quat.h"
#include "scene/map_scene.h"

namespace ph {
namespace {

constexpr float kApart = 0.0079f;     // Metres from one number to the next, as in art/weapons/counter/make.py.
constexpr float kRollsFor = 0.32f;    // Seconds.

}  // namespace

int counter_digit(int count, int place) {
    int most = 1;
    for (int i = 0; i < CatchCounter::kDigits; ++i) most *= 10;
    count = std::clamp(count, 0, most - 1);
    for (int i = CatchCounter::kDigits - 1; i > place; --i) count /= 10;
    return count % 10;
}

bool load_counter_places(const std::string& content, std::vector<CounterPlace>& out, std::string& error) {
    const std::string path = content + "/weapons/parts/catch-counter.json";
    std::ifstream in(path, std::ios::binary);
    const std::string text((std::istreambuf_iterator<char>(in)), {});
    Json json;
    std::string why;
    if (text.empty()) return error = "Could not open " + path, false;
    if (!Json::parse(text, json, why)) return error = path + ": " + why, false;
    out.assign(weapon_table().size(), {});
    for (size_t w = 0; w < out.size(); ++w) {
        const Json& place = json["weapons"][weapon_table()[w].id];
        if (!place) continue;
        const auto vector = [&](const char* name) { return float3(place[name][0].as_float(0), place[name][1].as_float(0), place[name][2].as_float(0)); };
        const float3 right = vector("right"), up = vector("up");
        const float size = place["size"].as_float(0);
        if (size <= 0 || std::fabs(length(right) - 1) > 0.01f || std::fabs(length(up) - 1) > 0.01f) return error = path + ": bad place on " + weapon_table()[w].id, false;
        out[w].part = place["part"].text;
        out[w].at.c[0] = float4(right * size, 0), out[w].at.c[1] = float4(up * size, 0), out[w].at.c[2] = float4(cross(right, up) * size, 0), out[w].at.c[3] = float4(vector("at"), 1);
    }
    return true;
}

bool CatchCounter::load(const std::string& content, Scene& scene, std::string& error) {
    if (!load_counter_places(content, places_, error)) return false;
    std::vector<std::pair<std::string, LooseShape>> shapes;
    if (!load_loose_parts(content + kFile, scene, shapes, error)) return false;
    const auto take = [&](const std::string& name, Piece& piece) {
        for (const auto& [called, shape] : shapes)
            if (called == name) return piece.mesh = shape.mesh, piece.material = shape.material, true;
        return error = std::string(kFile) + " has no " + name, false;
    };
    if (!take("case", case_) || !take("enamel", enamel_)) return false;
    for (int n = 0; n < 10; ++n)
        if (!take("number-" + std::to_string(n), numbers_[n])) return false;
    return true;
}

bool add_counter(Model& weapon, const std::string& content, int which, int count, std::string& error) {
    std::vector<CounterPlace> places;
    if (!load_counter_places(content, places, error)) return false;
    const CounterPlace& place = places[size_t(which)];
    if (place.part.empty() || weapon.find_node(place.part) < 0) return true;
    const auto whole = load_model(content + CatchCounter::kFile, error);
    if (!whole) return false;
    Model counter = *whole;
    counter.nodes = {{.name = place.part}};
    counter.parts.clear();
    const auto add = [&](const std::string& name, float along) {
        for (const ModelPart& part : whole->parts) {
            if (part.name != name) continue;
            const float3 x = place.at.c[0].xyz(), at = (place.at * float4(along, 0, 0, 1)).xyz();
            const float size = length(x);
            const Quat turn = turn_of(place.at * scaling(1 / size));
            Node node{.name = "counter-" + std::to_string(counter.nodes.size()), .parent = 0};
            node.rest = {at, {turn.x, turn.y, turn.z, turn.w}, float3(size)};
            counter.parts.push_back(part);
            counter.parts.back().node = int(counter.nodes.size());
            counter.nodes.push_back(std::move(node));
        }
    };
    add("case", 0), add("enamel", 0);
    for (int i = 0; i < CatchCounter::kDigits; ++i) add("number-" + std::to_string(counter_digit(count, i)), (float(i) - 0.5f * float(CatchCounter::kDigits - 1)) * kApart);
    join(weapon, counter);
    return true;
}

void CatchCounter::update(int weapon, int count, float seconds) {
    if (weapon != weapon_) weapon_ = weapon, count_ = before_ = count, rolls_ = 1;
    if (count != count_) before_ = count_, count_ = count, rolls_ = 0;
    rolls_ = min(1.f, rolls_ + seconds / kRollsFor);
}

void CatchCounter::add_to(Slots& slots, Scene& scene, const float4x4& on) const {
    if (weapon_ < 0 || part(weapon_).empty()) return;
    const float4x4 whole = on * places_[size_t(weapon_)].at;
    slots.add(scene, case_.mesh, case_.material, whole);
    slots.add(scene, enamel_.mesh, enamel_.material, whole);
    for (int i = 0; i < kDigits; ++i) {
        // The old number turns flat, and the new one comes up in its place.
        const int now = counter_digit(count_, i), old = counter_digit(before_, i);
        const bool first = now != old && rolls_ < 0.5f;
        const float tall = now == old ? 1.f : max(0.04f, abs(cos(kPi * rolls_)));
        const Piece& p = numbers_[first ? old : now];
        slots.add(scene, p.mesh, p.material, whole * translation({(float(i) - 0.5f * float(kDigits - 1)) * kApart, 0, 0}) * scaling(float3(1, tall, 1)));
    }
}

}  // namespace ph
