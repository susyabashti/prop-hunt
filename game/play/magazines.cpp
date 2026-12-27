#include "play/magazines.h"

#include <algorithm>

#include "assets/model.h"
#include "scene/puppet.h"
#include "sim/weapons.h"

namespace ph {
namespace {

constexpr int kMost = 48;             // Eight Hunters who reload every ten seconds leave each there for a minute.
constexpr int kLeft = 10;             // Rounds in one that is not empty. Nobody weighs them.

// Grams of the real ones, which for the AK-47 is ribbed steel and for the M4A1-S aluminium.
struct Weight {
    const char* id;
    float empty, round;
} constexpr kWeights[] = {{"mp5", 170, 12}, {"m4a1-s", 115, 12.3f}, {"ak-47", 330, 16.3f}, {"desert-eagle", 125, 33}, {"glock-18", 80, 12}, {"radian-model-1", 140, 12.3f}};

// The outermost of the points, looked at from every side.
std::vector<float3> corners_of(const Model& model, const ModelPart& part, float3 base) {
    constexpr int kSides = 200;
    std::vector<float3> out;
    const GpuVertex* const all = &model.vertices[part.mesh.base_vertex];
    const auto at = [&](uint32_t i) { return float3(all[i].px, all[i].py, all[i].pz); };
    std::vector<uint32_t> known;
    for (int side = 0; side < kSides; ++side) {
        const float up = 1 - (float(side) + 0.5f) * 2 / kSides, turn = float(side) * 2.39996f, wide = sqrt(max(0.f, 1 - up * up));
        const float3 way(wide * cos(turn), up, wide * sin(turn));
        uint32_t best = 0;
        float far = -1e9f;
        for (uint32_t i = 0; i < part.mesh.vertex_count; ++i)
            if (const float d = dot(at(i), way); d > far) far = d, best = i;
        if (std::find(known.begin(), known.end(), best) != known.end()) continue;
        known.push_back(best);
        out.push_back(at(best) - base);
    }
    return out;
}

}  // namespace

Magazines::Magazines(Scene& scene, const std::vector<const SceneModel*>& models, ClutterPlan& plan) {
    kinds_.resize(models.size());
    for (size_t w = 0; w < models.size(); ++w) {
        if (!models[w]) continue;
        const std::string id = weapon_table()[w].id;
        const auto weight = std::find_if(std::begin(kWeights), std::end(kWeights), [&](const Weight& k) { return k.id == id; });
        const SceneModel& m = *models[w];
        const auto part = [&](const char* name) {
            const auto found = std::find_if(m.model->parts.begin(), m.model->parts.end(), [&](const ModelPart& p) { return p.name == name; });
            return found == m.model->parts.end() ? nullptr : &*found;
        };
        const ModelPart *const shape = part("magazine"), *const rounds = part("rounds");
        if (!shape || shape->skin >= 0 || weight == std::end(kWeights)) continue;
        Kind& k = kinds_[w];
        k.shape = add_meshes(scene, m, *shape);
        k.has_rounds = rounds && rounds->skin < 0;
        if (k.has_rounds) k.rounds = add_meshes(scene, m, *rounds);
        const float3 lo = shape->bounds.lo, hi = shape->bounds.hi;
        k.size = hi - lo;
        k.base = {(lo.x + hi.x) / 2, lo.y, (lo.z + hi.z) / 2};
        k.first = int(plan.kinds.size());
        ClutterKind kind{"magazine-" + id, "", ClutterKind::Shape::kHull, k.size, weight->empty, Material::kMetal};
        kind.corners = corners_of(*m.model, *shape, k.base);
        plan.kinds.push_back(kind);
        kind.grams += weight->round * float(std::min(kLeft, weapon_table()[w].magazine / 2));
        plan.kinds.push_back(std::move(kind));
    }
    if (std::none_of(kinds_.begin(), kinds_.end(), [](const Kind& k) { return k.first >= 0; })) return;
    plan.room = kMost;
    lying_.resize(kMost);
    slots_ = Slots(scene, kMost * 2, PuppetKind::kObject, true);
}

void Magazines::let_go(Clutter& clutter, const Falling& f) {
    if (f.weapon < 0 || size_t(f.weapon) >= kinds_.size() || kinds_[size_t(f.weapon)].first < 0) return;
    const Kind& k = kinds_[size_t(f.weapon)];
    Clutter::Drop d;
    d.kind = k.first + f.rounds;
    d.pose.turn = turn_of(f.at);
    const float3 base = rotate(d.pose.turn, k.base), middle = base + rotate(d.pose.turn, {0, k.size.y / 2, 0});
    d.pose.position = f.at.c[3].xyz() + base;
    d.velocity = f.velocity + cross(f.spin, middle);
    d.spin = f.spin;
    d.from = f.from;
    lying_[size_t(clutter.drop(d))] = {f.weapon, f.rounds, f.material};
}

void Magazines::show(Scene& scene, const Clutter& clutter, float3 eye) {
    for (int i = 0; i < int(lying_.size()); ++i) {
        const Pose* const at = clutter.dropped(i);
        if (!at) continue;
        const Lying& l = lying_[size_t(i)];
        const Kind& k = kinds_[size_t(l.weapon)];
        const float4x4 place = to_matrix(at->turn, at->position - rotate(at->turn, k.base));
        const float near = length(at->position + rotate(at->turn, {0, k.size.y / 2, 0}) - eye) - 0.5f * k.size.y;
        const float there = saturate((near - 0.04f) / 0.04f);
        slots_.add(scene, k.shape, l.material, place, there);
        if (l.rounds && k.has_rounds) slots_.add(scene, k.rounds, l.material, place, there);
    }
    slots_.finish(scene);
}

}  // namespace ph
