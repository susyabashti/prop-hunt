#include "scene/map_scene.h"

#include <algorithm>
#include <cmath>
#include <filesystem>
#include <future>
#include <map>
#include <set>

#include "render/pack.h"
#include "scene/mesh_builder.h"
#include "scene/puppet.h"

namespace ph {
namespace {

static_assert(kMostLamps == PH_MAX_LIGHTS);
constexpr float kLantern = 3.2f;  // How bright a lamp of strength 1 is.

// The shapes of one model, each added to the scene once however often the model uses it.
class SharedMeshes {
public:
    SharedMeshes(Scene& scene, const SceneModel& model) : scene_(scene), model_(model) {}

    uint32_t of(const ModelPart& part) {
        const auto known = known_.find(part.mesh.first_index);
        if (known != known_.end()) return known->second;
        Mesh mesh;
        mesh.gpu = {model_.first_index + part.mesh.first_index, part.mesh.index_count, model_.first_vertex + part.mesh.base_vertex, part.mesh.vertex_count};
        mesh.bounds = part.bounds;
        mesh.centre = (part.bounds.lo + part.bounds.hi) * 0.5f;
        mesh.radius = length(part.bounds.hi - part.bounds.lo) * 0.5f;
        return known_[part.mesh.first_index] = add_meshes(scene_, model_, part, mesh);
    }
    uint32_t material_of(const ModelPart& part) const { return model_.first_material + uint32_t(part.material >= 0 ? part.material : int(model_.model->materials.size())); }

private:
    Scene& scene_;
    const SceneModel& model_;
    std::map<uint32_t, uint32_t> known_;
};

bool solid_only(const Model& model, std::string& error) {
    for (const ModelPart& part : model.parts)
        if (part.skin >= 0 || !part.expressions.empty()) {
            error = "\"" + part.name + "\" has bones or expressions, which only Hunters and hands may have";
            return false;
        }
    return true;
}

std::vector<float4x4> resting_places(const Model& model) {
    std::vector<float4x4> places;
    Stance::rest(model.nodes).place(model.nodes, places);
    return places;
}

Instance empty_place() {
    Instance i;
    i.moves = true;
    i.shown = false;
    return i;
}

// Boxes for the simple walking code, which only knows upright ones. The match's own movement uses the solids as they are.
void add_plain_solids(const Map& map, Scene& scene) {
    for (const StaticSolid& s : map.solids) {
        const float3 up = rotate(s.pose.turn, {0, 1, 0});
        if (up.y < 0.999f) continue;
        const float3 x = rotate(s.pose.turn, {s.shape.size.x * 0.5f, 0, 0}), z = rotate(s.pose.turn, {0, 0, s.shape.size.z * 0.5f});
        const float3 half(std::fabs(x.x) + std::fabs(z.x), 0, std::fabs(x.z) + std::fabs(z.z));
        scene.solids.push_back({s.pose.position - half, s.pose.position + half + float3(0, s.shape.size.y, 0)});
    }
}

// Everything about a map's scene that does not depend on what its shapes look like.
bool set_the_scene(const MapFile& map, const Aabb& shapes, Scene& scene, std::string& error) {
    for (const MapLamp& l : map.lamps) scene.lights.push_back({float4(l.at, l.radius), float4(l.colour * (l.strength * kLantern), l.flicker ? 1.f : 0.f)});
    scene.sun_heading = map.sun_heading;
    // Light is stored for where players can be, but not for empty air above the highest roof.
    const float3 margin(0.75f, 0.25f, 0.75f);
    scene.bounds = {max(map.rules.lo - margin, shapes.lo - margin), min(map.rules.hi + margin, shapes.hi + float3(1.f))};
    if (!(scene.bounds.lo.x < scene.bounds.hi.x && scene.bounds.lo.y < scene.bounds.hi.y && scene.bounds.lo.z < scene.bounds.hi.z)) {
        error = "The shapes of the map are not inside its bounds";
        return false;
    }
    scene.reflection_centre = map.reflection_at;
    scene.reflection_box = {map.reflection_lo, map.reflection_hi};
    scene.spawn = map.rules.hunter_spawns[0].at;
    scene.spawn_yaw = map.rules.hunter_spawns[0].yaw;
    add_plain_solids(map.rules, scene);
    return true;
}

Aabb box_around(const float4x4& m, const Aabb& box) {
    Aabb out = {float3(1e9f), float3(-1e9f)};
    for (int c = 0; c < 8; ++c) {
        const float3 corner(c & 1 ? box.hi.x : box.lo.x, c & 2 ? box.hi.y : box.lo.y, c & 4 ? box.hi.z : box.lo.z);
        const float3 at = (m * float4(corner, 1)).xyz();
        out = {min(out.lo, at), max(out.hi, at)};
    }
    return out;
}

// Adds the places where a piece of cloth hangs loose to the scene.
void mark_cloth(const Model& model, const ModelPart& part, const float4x4& transform, Scene& scene) {
    constexpr float kApart = 0.5f;
    std::set<std::array<int, 3>> places;
    for (uint32_t v = 0; v < part.mesh.vertex_count; ++v) {
        const GpuVertex& g = model.vertices[part.mesh.base_vertex + v];
        if (unpack_slack(g.tangent) == 0) continue;
        const float3 at = (transform * float4(g.px, g.py, g.pz, 1)).xyz() / kApart;
        places.insert({int(std::lround(at.x)), int(std::lround(at.y)), int(std::lround(at.z))});
    }
    for (const auto& p : places) scene.cloth.push_back(float3(float(p[0]), float(p[1]), float(p[2])) * kApart);
}

// Draws the solids themselves, coloured by what they are made of.
bool make_plain_scene(const MapFile& map, Scene& scene, std::string& error) {
    static const float3 colours[] = {{0.52f, 0.47f, 0.41f}, {0.42f, 0.24f, 0.12f}, {0.20f, 0.20f, 0.22f}, {0.62f, 0.24f, 0.13f}, {0.45f, 0.62f, 0.62f},
                                     {0.55f, 0.16f, 0.12f}, {0.06f, 0.06f, 0.06f}, {0.78f, 0.70f, 0.58f}, {0.05f, 0.22f, 0.25f}, {0.70f, 0.45f, 0.34f}};
    const uint32_t first = uint32_t(scene.materials.size());
    for (size_t i = 0; i < std::size(colours); ++i) {
        const Material kind = Material(i);
        GpuMaterial g = {};
        g.base_metallic = float4(colours[i], kind == Material::kMetal ? 1.f : 0.f);
        g.rough_coat = {kind == Material::kWater || kind == Material::kGlass ? 0.08f : kind == Material::kMetal ? 0.4f : 0.8f, 0, 0, 0};
        g.emissive_alpha = {0, 0, 0, 1};
        scene.materials.push_back(g);
    }
    MeshBuilder build(scene, 1);
    Aabb all = {float3(1e9f), float3(-1e9f)};
    for (const StaticSolid& s : map.rules.solids) {
        if (s.see_through) continue;
        const float3 size = s.shape.size;
        Instance i;
        i.material = first + uint32_t(s.material);
        i.transform = to_matrix(s.pose.turn, s.pose.position);
        if (s.shape.kind == SolidShape::Kind::kBox) {
            i.mesh = build.rounded_box(size, min(0.04f, min(size.x, min(size.y, size.z)) * 0.3f), 2);
            i.transform = i.transform * translation({0, size.y * 0.5f, 0});
        } else {
            const float round = s.shape.kind == SolidShape::Kind::kCapsule ? size.x * 0.49f : min(0.04f, min(size.x * 0.3f, size.y * 0.3f));
            i.mesh = build.turned({{0, 0, 0}, {0.5f * size.x, 0, round}, {0.5f * size.x, size.y, round}, {0, size.y, 0}});
            i.transform = i.transform * scaling({1, 1, size.z / size.x});
        }
        const Aabb box = box_around(i.transform, scene.meshes[i.mesh].bounds);
        all = {min(all.lo, box.lo), max(all.hi, box.hi)};
        scene.instances.push_back(i);
    }
    return set_the_scene(map, all, scene, error);
}

}  // namespace

bool make_map_scene(const MapFile& map, std::shared_ptr<const Model> shapes, Scene& scene, std::string& error) {
    if (!solid_only(*shapes, error)) return false;
    const Model& model = *shapes;
    const SceneModel placed = scene.models[add_model(scene, shapes)];
    SharedMeshes meshes(scene, placed);
    const std::vector<float4x4> places = resting_places(model);
    // Whatever an animation turns is a wheel. It moves, so it comes after everything that is still.
    std::vector<const Track*> turns(model.nodes.size());
    for (const Clip& clip : model.clips)
        for (const Track& t : clip.tracks)
            if (t.part == Track::Part::kTurn && t.times.back() > 0) turns[size_t(t.node)] = &t;
    std::vector<const ModelPart*> parts;
    for (const ModelPart& part : model.parts) parts.push_back(&part);
    std::stable_partition(parts.begin(), parts.end(), [&](const ModelPart* p) { return !turns[size_t(p->node)]; });
    Aabb all = {float3(1e9f), float3(-1e9f)};
    for (const ModelPart* p : parts) {
        const ModelPart& part = *p;
        Instance i;
        i.transform = places[size_t(part.node)];
        i.mesh = meshes.of(part);
        i.material = meshes.material_of(part);
        i.transparent = part.material >= 0 && model.materials[size_t(part.material)].glass;
        i.cutout = part.material >= 0 && model.materials[size_t(part.material)].cutout;
        i.grass = part.material >= 0 && model.materials[size_t(part.material)].name == "Grass";
        i.cloth = part.cloth;
        if (part.cloth) mark_cloth(model, part, i.transform, scene);
        if (const Track* turn = turns[size_t(part.node)]) {
            const Node& node = model.nodes[size_t(part.node)];
            scene.wheels.push_back({uint32_t(scene.instances.size()), node.parent < 0 ? float4x4() : places[size_t(node.parent)], node.rest, turn});
            i.moves = true;
        }
        scene.instances.push_back(i);
        const Aabb box = box_around(i.transform, part.bounds);
        all = {min(all.lo, box.lo), max(all.hi, box.hi)};
    }
    return set_the_scene(map, all, scene, error);
}

void turn_wheels(Scene& scene, double seconds) {
    for (const Wheel& w : scene.wheels) {
        Joint now = w.axle;
        w.turn->sample(float(std::fmod(seconds, double(w.turn->times.back()))), &now.turn.x);
        scene.instances[w.instance].transform = w.holder * now.matrix();
    }
}

bool load_map_scene(const std::string& content, const MapFile& map, Scene& scene, std::string& error) {
    const std::string path = content + "/maps/" + map_folder(map.rules.id) + "/map.glb";
    if (!std::filesystem::exists(path)) return make_plain_scene(map, scene, error);
    auto shapes = load_model(path, error);
    return shapes && make_map_scene(map, shapes, scene, error);
}

void PropsOnShow::fade(Scene& scene, int slot, float there) {
    for (size_t p = 0; p < parts_; ++p) scene.instances[first_instance_ + size_t(slot) * parts_ + p].fade = there;
}

bool PropsOnShow::load(const std::string& content, MapId map, int most, Scene& scene, std::string& error) {
    forms_.assign(form_table().size(), {});
    parts_ = 0;
    // Reads them all at the same time, then adds them in order.
    struct Loading {
        int form;
        std::string error;
        std::future<std::shared_ptr<const Model>> model;
    };
    std::vector<Loading> all;
    for (int form : forms_of(map)) all.push_back({form, "", {}});
    for (Loading& l : all)
        l.model = std::async(std::launch::async, [&l, path = content + "/props/" + map_folder(map) + "/" + form_table()[size_t(l.form)].id + ".glb"] {
            auto model = load_model(path, l.error);
            if (model && !solid_only(*model, l.error)) l.error = path + ": " + l.error, model = nullptr;
            return model;
        });
    for (Loading& l : all) l.model.wait();
    for (Loading& l : all) {
        const int form = l.form;
        const auto model = l.model.get();
        if (!model) return error = l.error, false;
        const SceneModel placed = scene.models[add_model(scene, model)];
        SharedMeshes meshes(scene, placed);
        const std::vector<float4x4> places = resting_places(*model);
        for (const ModelPart& part : model->parts) {
            const ModelMaterial* m = part.material >= 0 ? &model->materials[size_t(part.material)] : nullptr;
            forms_[size_t(form)].push_back({meshes.of(part), meshes.material_of(part), m && m->glass, m && m->cutout, places[size_t(part.node)]});
        }
        parts_ = std::max(parts_, model->parts.size());
    }
    first_instance_ = scene.instances.size();
    shown_.assign(size_t(most), -1);
    scene.instances.resize(first_instance_ + size_t(most) * parts_, empty_place());
    return true;
}

void PropsOnShow::show(Scene& scene, int slot, int form, const Pose& pose, float stretch, float struck) {
    static const std::vector<Part> nothing;
    const std::vector<Part>& parts = form >= 0 && size_t(form) < forms_.size() ? forms_[size_t(form)] : nothing;
    Instance* const instances = &scene.instances[first_instance_ + size_t(slot) * parts_];
    if (shown_[size_t(slot)] != form) {
        shown_[size_t(slot)] = form;
        for (size_t p = 0; p < parts_; ++p) {
            Instance& i = instances[p];
            i = empty_place();  // Nothing of the prop that was here before is left.
            if (p >= parts.size()) continue;
            i.shown = true;
            i.mesh = parts[p].mesh;
            i.material = parts[p].material;
            i.transparent = parts[p].transparent;
            i.cutout = parts[p].cutout;
        }
        ++scene.rearranged;
    }
    float4x4 place = to_matrix(pose.turn, pose.position);
    if (stretch != 1) place = place * scaling({1 / sqrt(stretch), stretch, 1 / sqrt(stretch)});
    for (size_t p = 0; p < parts.size(); ++p) instances[p].transform = place * parts[p].place, instances[p].struck = struck;
}

}  // namespace ph
