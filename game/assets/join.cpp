#include "assets/join.h"

namespace ph {

void join(Model& into, const Model& from) {
    const uint32_t vertex = uint32_t(into.vertices.size()), index = uint32_t(into.indices.size()), morph = uint32_t(into.morphs.size()), image = uint32_t(into.images.size());
    const int material = int(into.materials.size()), skin = int(into.skins.size());

    std::vector<int> node;  // Where each node of `from` ends up.
    for (const Node& n : from.nodes) {
        int at = n.name.empty() ? -1 : into.find_node(n.name);
        if (at < 0) {
            at = int(into.nodes.size());
            into.nodes.push_back(n);
            if (n.parent >= 0) into.nodes.back().parent = node[size_t(n.parent)];
        }
        node.push_back(at);
    }

    auto add = [](auto& list, const auto& more) { list.insert(list.end(), more.begin(), more.end()); };
    // These have one entry for every vertex, or none at all.
    auto add_for_vertices = [&](auto& list, const auto& more) {
        if (list.empty() && more.empty()) return;
        list.resize(vertex);
        add(list, more);
        list.resize(vertex + from.vertices.size());
    };
    add(into.vertices, from.vertices);
    add(into.indices, from.indices);
    add(into.morphs, from.morphs);
    add_for_vertices(into.influences, from.influences);
    add_for_vertices(into.zones, from.zones);
    add(into.images, from.images);
    add(into.collision, from.collision);

    for (ModelMaterial m : from.materials) {
        for (uint32_t* used : {&m.values.colour_image, &m.values.surface_image, &m.values.normal_image, &m.values.glow_image})
            if (*used) *used += image;
        into.materials.push_back(std::move(m));
    }
    for (ModelSkin s : from.skins) {
        for (int& bone : s.bones) bone = node[size_t(bone)];
        into.skins.push_back(std::move(s));
    }
    auto moved = [&](GpuMesh& mesh) { mesh.first_index += index, mesh.base_vertex += vertex; };
    for (ModelPart p : from.parts) {
        p.node = node[size_t(p.node)];
        if (p.skin >= 0) p.skin += skin;
        if (p.material >= 0) p.material += material;
        moved(p.mesh);
        for (ModelLevel& level : p.simpler) moved(level.mesh);
        for (ModelLevel& level : p.shadow) moved(level.mesh);
        p.first_morph += morph;
        into.parts.push_back(std::move(p));
    }
    for (Clip c : from.clips) {
        for (Track& t : c.tracks) t.node = node[size_t(t.node)];
        into.clips.push_back(std::move(c));
    }
    if (into.held_view == 0) into.held_view = from.held_view;
}

}  // namespace ph
