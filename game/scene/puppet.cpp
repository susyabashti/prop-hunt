#include "scene/puppet.h"

#include <algorithm>
#include <array>

namespace ph {
namespace {

// True for parts whose vertices are worked out again each frame.
bool bends(const ModelPart& part) { return part.skin >= 0 || !part.expressions.empty(); }

// The box around a turned box.
Aabb moved(const float4x4& m, const Aabb& box) {
    const float3 centre = (m * float4((box.lo + box.hi) * 0.5f, 1)).xyz(), half = (box.hi - box.lo) * 0.5f;
    auto size = [](float3 v) { return float3(abs(v.x), abs(v.y), abs(v.z)); };
    const float3 reach = size(m.c[0].xyz()) * half.x + size(m.c[1].xyz()) * half.y + size(m.c[2].xyz()) * half.z;
    return {centre - reach, centre + reach};
}

void set_bounds(Mesh& mesh, const Aabb& box) {
    mesh.bounds = box;
    mesh.centre = (box.lo + box.hi) * 0.5f;
    mesh.radius = length(box.hi - box.lo) * 0.5f;
}

// Picks the strongest expressions when more are showing than can be drawn at once.
void choose_expressions(const float* amounts, int count, GpuBend& bend) {
    std::array<int, kMaxExpressions> order;
    int showing = 0;
    for (int i = 0; i < count; ++i)
        if (std::fabs(amounts[i]) > 0.001f) order[size_t(showing++)] = i;
    if (showing > PH_ACTIVE_EXPRESSIONS) {
        std::partial_sort(order.begin(), order.begin() + PH_ACTIVE_EXPRESSIONS, order.begin() + showing,
                          [&](int a, int b) { return std::fabs(amounts[a]) != std::fabs(amounts[b]) ? std::fabs(amounts[a]) > std::fabs(amounts[b]) : a < b; });
        showing = PH_ACTIVE_EXPRESSIONS;
    }
    bend.expressions = uint32_t(showing);
    for (int i = 0; i < showing; ++i) {
        bend.which[i] = uint32_t(order[size_t(i)]);
        bend.amount[i] = amounts[order[size_t(i)]];
    }
}

}  // namespace

uint32_t add_model(Scene& scene, std::shared_ptr<const Model> model) {
    const Model& m = *model;
    SceneModel s;
    s.first_vertex = uint32_t(scene.vertices.size());
    s.first_index = uint32_t(scene.indices.size());
    s.first_influence = uint32_t(scene.influences.size());
    s.first_morph = uint32_t(scene.morphs.size());
    s.first_material = uint32_t(scene.materials.size());
    // Files often bring the same picture along, such as the arms with every weapon. One copy is enough for all of them.
    for (const ImageFile& image : m.images) {
        const auto same = std::find_if(scene.images.begin(), scene.images.end(), [&](const ImageFile& i) {
            return i.colour == image.colour && i.painting == image.painting && i.sheet == image.sheet && i.file == image.file;
        });
        const uint32_t place = uint32_t(same - scene.images.begin());
        if (same == scene.images.end()) scene.images.push_back(image), scene.images.back().users = 0;
        ++scene.images[place].users;
        s.images.push_back(place);
    }
    scene.vertices.insert(scene.vertices.end(), m.vertices.begin(), m.vertices.end());
    scene.indices.insert(scene.indices.end(), m.indices.begin(), m.indices.end());
    scene.influences.insert(scene.influences.end(), m.influences.begin(), m.influences.end());
    scene.morphs.insert(scene.morphs.end(), m.morphs.begin(), m.morphs.end());
    for (const ModelMaterial& material : m.materials) {
        GpuMaterial g = material.values;
        for (uint32_t* image : {&g.colour_image, &g.surface_image, &g.normal_image, &g.glow_image, &g.fabric_image})
            if (*image) *image = s.images[*image - 1] + 1;
        scene.materials.push_back(g);
    }
    GpuMaterial plain = {};  // For parts without a material of their own.
    plain.base_metallic = {0.5f, 0.5f, 0.5f, 0};
    plain.rough_coat = {0.6f, 0, 0, 0};
    plain.emissive_alpha = {0, 0, 0, 1};
    scene.materials.push_back(plain);
    s.model = std::move(model);
    scene.models.push_back(std::move(s));
    return uint32_t(scene.models.size() - 1);
}

void rest_model(Scene& scene, uint32_t model, bool resting) {
    SceneModel& m = scene.models[model];
    if (m.resting == resting) return;
    m.resting = resting;
    for (uint32_t image : m.images) scene.images[image].users += resting ? -1 : 1;
    ++scene.repainted;
}

uint32_t add_materials(Scene& scene, uint32_t model, uint32_t first_image) {
    const uint32_t from = scene.models[model].first_material, first = uint32_t(scene.materials.size());
    for (uint32_t i = 0; i <= scene.models[model].model->materials.size(); ++i) {  // With the plain one at the end.
        GpuMaterial g = scene.materials[from + i];
        for (uint32_t* image : {&g.colour_image, &g.surface_image, &g.normal_image, &g.glow_image, &g.fabric_image})
            if (*image && scene.images[*image - 1].painting) *image = first_image + uint32_t(scene.images[*image - 1].sheet) + 1;
        scene.materials.push_back(g);
    }
    return first;
}

void dress_puppet(Scene& scene, uint32_t puppet, uint32_t first_material) {
    const Puppet& a = scene.puppets[puppet];
    const Model& m = *scene.models[a.model].model;
    for (size_t p = 0; p < m.parts.size(); ++p)
        scene.instances[a.first_instance + p].material = first_material + uint32_t(m.parts[p].material >= 0 ? m.parts[p].material : int(m.materials.size()));
}

uint32_t add_meshes(Scene& scene, const SceneModel& model, const ModelPart& part, Mesh full) {
    const uint32_t first = uint32_t(scene.meshes.size());
    full.simpler = full.shadow = first;
    scene.meshes.push_back(full);
    for (const bool shadow : {false, true}) {
        uint32_t before = first;
        for (const ModelLevel& level : shadow ? part.shadow : part.simpler) {
            const uint32_t place = uint32_t(scene.meshes.size());
            Mesh mesh = full;
            mesh.gpu.first_index = model.first_index + level.mesh.first_index;
            mesh.gpu.index_count = level.mesh.index_count;
            mesh.error = level.error;
            mesh.simpler = mesh.shadow = place;
            (shadow ? scene.meshes[before].shadow : scene.meshes[before].simpler) = place;
            scene.meshes.push_back(mesh);
            before = place;
        }
    }
    return first;
}

uint32_t bend_size(const Model& model) {
    uint32_t size = 0;
    for (const ModelPart& part : model.parts) size += bends(part) ? part.mesh.vertex_count : 0;
    return size;
}

BendRoom add_bend_room(Scene& scene, uint32_t size) {
    scene.bent_vertices += size;
    return {scene.bent_vertices - size, size};
}

uint32_t add_meshes(Scene& scene, const SceneModel& model, const ModelPart& part) {
    Mesh mesh;
    mesh.gpu = {model.first_index + part.mesh.first_index, part.mesh.index_count, model.first_vertex + part.mesh.base_vertex, part.mesh.vertex_count};
    set_bounds(mesh, part.bounds);
    return add_meshes(scene, model, part, mesh);
}

uint32_t add_puppet(Scene& scene, uint32_t model, const float4x4& place, PuppetKind kind, const BendRoom* room) {
    const SceneModel& s = scene.models[model];
    const Model& m = *s.model;
    const uint32_t size = bend_size(m);
    uint32_t bent = room && size <= room->size ? room->first : add_bend_room(scene, size).first;
    Puppet a;
    a.model = model;
    a.first_instance = uint32_t(scene.instances.size());
    a.first_bone = uint32_t(scene.bones.size());
    a.place = place;
    a.pose = Stance::rest(m.nodes);
    // One block of bones for each skeleton, in order.
    std::vector<uint32_t> first_bone;
    for (const ModelSkin& skin : m.skins) {
        first_bone.push_back(uint32_t(scene.bones.size()));
        scene.bones.resize(scene.bones.size() + skin.bones.size());
    }
    for (const ModelPart& part : m.parts) {
        Mesh mesh;
        mesh.gpu = {s.first_index + part.mesh.first_index, part.mesh.index_count, s.first_vertex + part.mesh.base_vertex, part.mesh.vertex_count};
        if (bends(part)) {
            GpuBend b = {};
            b.first_vertex = mesh.gpu.base_vertex;
            b.vertex_count = part.mesh.vertex_count;
            b.first_influence = part.skin < 0 ? PH_NOTHING : s.first_influence + part.mesh.base_vertex;
            b.first_bone = part.skin < 0 ? 0 : first_bone[size_t(part.skin)];
            b.first_out = bent;
            b.first_morph = s.first_morph + part.first_morph;
            b.morph_size = {part.morph_move, part.morph_turn, 0, 0};
            mesh.bend = int(scene.bends.size());
            mesh.gpu.base_vertex = bent;
            bent += part.mesh.vertex_count;
            scene.bends.push_back(b);
        }
        set_bounds(mesh, part.bounds);
        const bool known = part.material >= 0;
        Instance i;
        i.mesh = add_meshes(scene, s, part, mesh);
        i.material = s.first_material + uint32_t(known ? part.material : int(m.materials.size()));
        i.moves = true;
        i.transparent = known && m.materials[size_t(part.material)].glass;
        // A neckerchief or a hat shows its inside. That is drawn like a shape with holes that has none.
        i.cutout = known && (m.materials[size_t(part.material)].cutout || (kind == PuppetKind::kHunter && m.materials[size_t(part.material)].two_sided && !i.transparent));
        i.casts_shadow = kind != PuppetKind::kInHand;
        i.hunter = kind == PuppetKind::kHunter;
        i.in_hand = kind == PuppetKind::kInHand;
        scene.instances.push_back(i);
    }
    scene.puppets.push_back(std::move(a));
    update_puppet(scene, uint32_t(scene.puppets.size() - 1));
    return uint32_t(scene.puppets.size() - 1);
}

void update_puppet(Scene& scene, uint32_t puppet) {
    const Puppet& a = scene.puppets[puppet];
    const Model& m = *scene.models[a.model].model;
    static thread_local std::vector<float4x4> places;
    a.pose.place(m.nodes, places);
    size_t bone = a.first_bone;
    std::vector<size_t> first_bone;
    for (const ModelSkin& skin : m.skins) {
        first_bone.push_back(bone);
        for (size_t i = 0; i < skin.bones.size(); ++i) scene.bones[bone++] = places[size_t(skin.bones[i])] * skin.to_bone[i];
    }
    for (size_t p = 0; p < m.parts.size(); ++p) {
        const ModelPart& part = m.parts[p];
        Instance& instance = scene.instances[a.first_instance + p];
        Mesh& mesh = scene.meshes[instance.mesh];
        // Bones already hold where a skinned part is, so its own node does not move it.
        instance.transform = part.skin >= 0 ? a.place : a.place * places[size_t(part.node)];
        if (mesh.bend < 0) continue;
        GpuBend& bend = scene.bends[size_t(mesh.bend)];
        float reach = 0;  // How far expressions could carry a vertex.
        if (!part.expressions.empty()) {
            choose_expressions(&a.pose.expressions[size_t(a.pose.first_expression[size_t(part.node)])], int(part.expressions.size()), bend);
            for (uint32_t i = 0; i < bend.expressions; ++i) reach += std::fabs(bend.amount[i]) * part.morph_move * 1.7321f;
        }
        Aabb box = part.bounds;
        if (part.skin >= 0) {
            box = {float3(1e9f), float3(-1e9f)};
            for (const auto& [index, around] : part.around_bones) {
                const Aabb b = moved(places[size_t(m.skins[size_t(part.skin)].bones[size_t(index)])], around);
                box = {min(box.lo, b.lo), max(box.hi, b.hi)};
            }
        }
        set_bounds(mesh, {box.lo - float3(reach), box.hi + float3(reach)});
    }
}

void show_puppet(Scene& scene, uint32_t puppet, bool shown) {
    show_parts(scene, puppet, [shown](const ModelPart&) { return shown; });
}

void show_parts(Scene& scene, uint32_t puppet, const std::function<bool(const ModelPart& part)>& which) {
    const Puppet& a = scene.puppets[puppet];
    const std::vector<ModelPart>& parts = scene.models[a.model].model->parts;
    for (size_t p = 0; p < parts.size(); ++p) {
        Instance& i = scene.instances[a.first_instance + p];
        const bool shown = which(parts[p]);
        if (i.shown == shown) continue;
        i.shown = shown;
        ++scene.rearranged;
    }
}

void fade_puppet(Scene& scene, uint32_t puppet, float there) {
    const Puppet& a = scene.puppets[puppet];
    for (size_t p = 0; p < scene.models[a.model].model->parts.size(); ++p) scene.instances[a.first_instance + p].fade = there;
}

}  // namespace ph
