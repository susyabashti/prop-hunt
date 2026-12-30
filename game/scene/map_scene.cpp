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
        if (up.y < 0.999f || s.hull || s.ground) continue;
        const float3 x = rotate(s.pose.turn, {s.shape.size.x * 0.5f, 0, 0}), z = rotate(s.pose.turn, {0, 0, s.shape.size.z * 0.5f});
        const float3 half(std::fabs(x.x) + std::fabs(z.x), 0, std::fabs(x.z) + std::fabs(z.z));
        scene.solids.push_back({s.pose.position - half, s.pose.position + half + float3(0, s.shape.size.y, 0)});
    }
}

// Everything about a map's scene that does not depend on what its shapes look like.
bool set_the_scene(const MapFile& map, const Aabb& shapes, Scene& scene, std::string& error) {
    for (const MapLamp& l : map.lamps) scene.lights.push_back({float4(l.at, l.radius), float4(l.colour * (l.strength * kLantern), l.flicker ? 1.f : 0.f)});
    scene.sun_heading = map.sun_heading;
    if (map.sky) scene.sky = SkyColours{map.sky->top, map.sky->low, map.sky->haze};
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

// Pools. The boxes of a map may lie half inside each other. What is drawn must not, or water would count twice there.
void add_waters(const Map& map, Scene& scene) {
    if (map.waters.empty()) return;
    for (const Water& w : map.waters) {
        std::vector<Aabb> left = {{w.lo, w.hi}};
        for (const Water& other : map.waters) {
            if (&other == &w) break;
            std::vector<Aabb> outside;
            for (Aabb box : left) {
                const float3 lo = max(box.lo, other.lo), hi = min(box.hi, other.hi);
                if (!(lo.x < hi.x && lo.y < hi.y && lo.z < hi.z)) {
                    outside.push_back(box);
                    continue;
                }
                for (float float3::*axis : {&float3::x, &float3::z, &float3::y}) {  // Cuts off what sticks out on either side.
                    Aabb below = box, above = box;
                    below.hi.*axis = box.lo.*axis = lo.*axis;
                    above.lo.*axis = box.hi.*axis = hi.*axis;
                    for (const Aabb& piece : {below, above})
                        if (piece.lo.*axis < piece.hi.*axis) outside.push_back(piece);
                }
            }
            left = std::move(outside);
        }
        scene.waters.insert(scene.waters.end(), left.begin(), left.end());
    }
    GpuMaterial water = {};
    water.base_metallic = {0.03f, 0.30f, 0.38f, 0};
    water.rough_coat = {0.05f, 0, 0, 0};
    water.emissive_alpha = {0, 0, 0, 1};
    water.pattern = {PH_PATTERN_WATER, 1, 1, 0};
    scene.materials.push_back(water);
    MeshBuilder build(scene, 1);
    for (const Aabb& box : scene.waters) {
        Instance i;
        i.material = uint32_t(scene.materials.size() - 1);
        i.mesh = build.sheet([&](float u, float v) { return float3(mix(box.lo.x, box.hi.x, u), box.hi.y, mix(box.lo.z, box.hi.z, v)); }, 1, 1);
        i.transparent = true;
        i.casts_shadow = false;
        scene.instances.push_back(i);
    }
}

// Draws the solids themselves, coloured by what they are made of.
bool make_plain_scene(const MapFile& map, Scene& scene, std::string& error) {
    static const float3 colours[] = {{0.52f, 0.47f, 0.41f}, {0.42f, 0.24f, 0.12f}, {0.20f, 0.20f, 0.22f}, {0.62f, 0.24f, 0.13f}, {0.45f, 0.62f, 0.62f},
                                     {0.55f, 0.16f, 0.12f}, {0.06f, 0.06f, 0.06f}, {0.78f, 0.70f, 0.58f}, {0.05f, 0.22f, 0.25f}, {0.80f, 0.85f, 0.92f}, {0.42f, 0.62f, 0.70f}, {0.70f, 0.45f, 0.34f}};
    const uint32_t first = uint32_t(scene.materials.size());
    for (size_t i = 0; i < std::size(colours); ++i) {
        const Material kind = Material(i);
        GpuMaterial g = {};
        g.base_metallic = float4(colours[i], kind == Material::kMetal ? 1.f : 0.f);
        g.rough_coat = {kind == Material::kWater || kind == Material::kGlass || kind == Material::kIce ? 0.08f : kind == Material::kMetal ? 0.4f : 0.8f, 0, 0, 0};
        g.emissive_alpha = {0, 0, 0, 1};
        scene.materials.push_back(g);
    }
    add_waters(map.rules, scene);
    MeshBuilder build(scene, 1);
    Aabb all = {float3(1e9f), float3(-1e9f)};
    for (const StaticSolid& s : map.rules.solids) {
        if (s.see_through) continue;
        const float3 size = s.shape.size;
        Instance i;
        i.material = first + uint32_t(s.material);
        i.transform = to_matrix(s.pose.turn, s.pose.position);
        if (s.shape.kind == SolidShape::Kind::kBox || s.hull) {
            i.mesh = build.rounded_box(size, min(0.04f, min(size.x, min(size.y, size.z)) * 0.3f), 2);
            i.transform = i.transform * translation({0, size.y * 0.5f, 0});
        } else if (s.ground) {
            i.mesh = build.ground(*s.ground);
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

// Reads them all at the same time.
bool load_all(const std::vector<std::string>& files, std::vector<std::shared_ptr<Model>>& models, std::string& error) {
    using Loaded = std::pair<std::shared_ptr<Model>, std::string>;
    std::vector<std::future<Loaded>> all;
    for (const std::string& path : files)
        all.push_back(std::async(std::launch::async, [&path] {
            Loaded l;
            l.first = load_model(path, l.second);
            if (l.first && !solid_only(*l.first, l.second)) l = {nullptr, path + ": " + l.second};
            return l;
        }));
    error.clear();
    for (auto& a : all) {
        Loaded l = a.get();
        if (!l.first && error.empty()) error = l.second;
        models.push_back(std::move(l.first));
    }
    return error.empty();
}

}  // namespace

bool make_map_scene(const MapFile& map, std::shared_ptr<const Model> shapes, Scene& scene, std::string& error) {
    if (!solid_only(*shapes, error)) return false;
    const Model& model = *shapes;
    const SceneModel placed = scene.models[add_model(scene, shapes)];
    add_waters(map.rules, scene);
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
    const auto shapes = load_model(path, error);
    if (!shapes || !make_map_scene(map, shapes, scene, error)) return false;
    shapes->forget_triangles();
    return true;
}

bool load_map_piece(const std::string& content, const MapFile& map, const MapPiece& piece, Scene& scene, std::string& error) {
    std::vector<float4x4> places;
    const auto shapes = load_model(content + "/maps/" + map_folder(map.rules.id) + "/map.glb", error, [&](const Model& whole, const ModelPart& part) {
        if (places.empty()) places = resting_places(whole);
        const float4x4& at = places[size_t(part.node)];
        const bool leaves = part.material >= 0 && whole.materials[size_t(part.material)].cutout;
        if (!piece.keeps(box_around(at, part.bounds), leaves)) return false;  // The quick look: none of it can be.
        const GpuMesh& m = part.mesh;
        for (uint32_t i = 0; i + 2 < m.index_count; i += 3) {
            float3 corners[3];
            for (uint32_t c = 0; c < 3; ++c) {
                const GpuVertex& v = whole.vertices[m.base_vertex + whole.indices[m.first_index + i + c]];
                corners[c] = (at * float4(v.px, v.py, v.pz, 1)).xyz();
            }
            if (piece.keeps({min(min(corners[0], corners[1]), corners[2]), max(max(corners[0], corners[1]), corners[2])}, leaves)) return true;
        }
        return false;
    });
    if (!shapes || !make_map_scene(map, shapes, scene, error)) return false;
    shapes->forget_triangles();
    scene.bounds = {max(scene.bounds.lo, piece.lit.lo), min(scene.bounds.hi, piece.lit.hi)};
    std::erase_if(scene.lights, [&](const GpuLight& l) {
        const float3 at = l.position_radius.xyz();
        return length(at - min(max(at, scene.bounds.lo), scene.bounds.hi)) > l.position_radius.w;
    });
    return true;
}

void PropsOnShow::fade(Scene& scene, int slot, float there) {
    for (size_t p = 0; p < parts_; ++p) scene.instances[first_instance_ + size_t(slot) * parts_ + p].fade = there;
}

bool PropsOnShow::load(const std::string& content, MapId map, int most, Scene& scene, std::string& error) {
    forms_.assign(form_table().size(), {});
    parts_ = 0;
    std::vector<std::string> files;
    for (int form : forms_of(map)) files.push_back(content + "/props/" + map_folder(map) + "/" + form_table()[size_t(form)].id + ".glb");
    std::vector<std::shared_ptr<Model>> models;
    if (!load_all(files, models, error)) return false;
    size_t next = 0;
    for (int form : forms_of(map)) {
        const auto& model = models[next++];
        const SceneModel placed = scene.models[add_model(scene, model)];
        SharedMeshes meshes(scene, placed);
        const std::vector<float4x4> places = resting_places(*model);
        for (const ModelPart& part : model->parts) {
            const ModelMaterial* m = part.material >= 0 ? &model->materials[size_t(part.material)] : nullptr;
            forms_[size_t(form)].push_back({meshes.of(part), meshes.material_of(part), m && m->glass, m && m->cutout, places[size_t(part.node)]});
        }
        parts_ = std::max(parts_, model->parts.size());
        model->forget_triangles();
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

bool load_loose_shapes(const std::vector<std::string>& files, Scene& scene, std::vector<LooseShape>& out, std::string& error) {
    std::vector<std::shared_ptr<Model>> models;
    if (!load_all(files, models, error)) return false;
    for (size_t i = 0; i < files.size(); ++i) {
        if (models[i]->parts.size() != 1) return error = files[i] + " has more than one part", false;
        const SceneModel placed = scene.models[add_model(scene, models[i])];
        SharedMeshes meshes(scene, placed);
        out.push_back({meshes.of(models[i]->parts[0]), meshes.material_of(models[i]->parts[0])});
        models[i]->forget_triangles();
    }
    return true;
}

bool load_loose_parts(const std::string& file, Scene& scene, std::vector<std::pair<std::string, LooseShape>>& out, std::string& error) {
    std::vector<std::shared_ptr<Model>> models;
    if (!load_all({file}, models, error)) return false;
    const SceneModel placed = scene.models[add_model(scene, models[0])];
    SharedMeshes meshes(scene, placed);
    for (const ModelPart& part : models[0]->parts) out.push_back({part.name, {meshes.of(part), meshes.material_of(part)}});
    models[0]->forget_triangles();
    return true;
}

bool ThingsOnShow::load(const std::vector<std::string>& files, const std::vector<int>& which, Scene& scene, std::string& error) {
    things_.clear();
    if (which.empty()) return true;
    std::vector<std::shared_ptr<Model>> models;
    if (!load_all(files, models, error)) return false;
    // Kind by kind, so that the same shapes follow each other. Those are drawn together.
    things_.resize(which.size());
    for (size_t kind = 0; kind < files.size(); ++kind) {
        if (std::find(which.begin(), which.end(), int(kind)) == which.end()) continue;
        const Model& model = *models[kind];
        const SceneModel placed = scene.models[add_model(scene, models[kind])];
        SharedMeshes meshes(scene, placed);
        const std::vector<float4x4> places = resting_places(model);
        for (size_t t = 0; t < which.size(); ++t) {
            if (which[t] != int(kind)) continue;
            things_[t].first_instance = scene.instances.size();
            for (const ModelPart& part : model.parts) {
                const ModelMaterial* m = part.material >= 0 ? &model.materials[size_t(part.material)] : nullptr;
                Instance i = empty_place();
                i.mesh = meshes.of(part);
                i.material = meshes.material_of(part);
                i.transparent = m && m->glass;
                i.cutout = m && m->cutout;
                scene.instances.push_back(i);
                things_[t].parts.push_back(places[size_t(part.node)]);
            }
        }
        models[kind]->forget_triangles();
    }
    return true;
}

void ThingsOnShow::place(Scene& scene, int thing, const Pose& pose, float there) {
    const Thing& t = things_[size_t(thing)];
    const float4x4 place = to_matrix(pose.turn, pose.position);
    for (size_t p = 0; p < t.parts.size(); ++p) {
        Instance& i = scene.instances[t.first_instance + p];
        if (!i.shown) i.shown = true, ++scene.rearranged;
        i.transform = place * t.parts[p];
        i.fade = there;
    }
}

}  // namespace ph
