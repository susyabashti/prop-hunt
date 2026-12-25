#include "play/guest_hands.h"

#include <algorithm>
#include <chrono>

#include "assets/model.h"
#include "scene/puppet.h"

namespace ph {

GuestHands::GuestHands(Scene& scene, const HandShapes& shapes, std::string content) : content_(std::move(content)) {
    first_image_ = uint32_t(scene.images.size());
    for (int sheet = 0; sheet < 3; ++sheet) {
        ImageFile image;
        image.name = "gloves of a guest";
        image.colour = sheet == 0;
        image.sheet = sheet;
        scene.images.push_back(std::move(image));
    }
    const auto add = [&](const HandShapes::List& from, std::vector<Shape>& to, bool gloves) {
        uint32_t largest = 0;
        for (const auto& [id, model] : from) largest = std::max(largest, bend_size(*model));
        const BendRoom room = add_bend_room(scene, largest);  // Only one of them is ever on show.
        for (const auto& [id, model] : from) {
            Shape s{id, add_model(scene, model), 0};
            if (gloves) {
                for (size_t m = 0; m < model->materials.size(); ++m) {
                    GpuMaterial& g = scene.materials[scene.models[s.model].first_material + m];
                    g.colour_image = first_image_ + 1, g.surface_image = first_image_ + 2, g.normal_image = first_image_ + 3;
                }
            }
            rest_model(scene, s.model, true);
            s.puppet = add_puppet(scene, s.model, float4x4(), PuppetKind::kInHand, &room);
            show_puppet(scene, s.puppet, false);
            to.push_back(std::move(s));
        }
    };
    add(shapes.arms, arms_, false);
    add(shapes.gloves, gloves_, true);
}

void GuestHands::paint(Scene& scene, const Paint& with) {
    for (uint32_t i = 0; i < 3; ++i) scene.images[first_image_ + i].painting = with.painting;
    if (glove_ && with.painting) {
        const SceneModel& m = scene.models[glove_->model];
        for (size_t i = 0; i < m.model->materials.size(); ++i) std::copy(with.shift.begin(), with.shift.end(), std::begin(scene.materials[m.first_material + i].shift));
    }
    ++scene.repainted;
}

void GuestHands::expect(Scene& scene, const Guest* guest, const ShownInFull& in_full) {
    if (looking_.valid() && looking_.wait_for(std::chrono::seconds(0)) != std::future_status::ready) return;  // Never wait for it.
    if (wanted_ && !(guest && *guest == guest_)) {
        // The pictures go, and their memory with them.
        wanted_ = ready_ = false;
        looking_ = {};
        put_away(scene);
        for (const Shape* s : {arm_, glove_})
            if (s) rest_model(scene, s->model, true);
        if (scene.images[first_image_].painting) paint(scene, {});
        arm_ = glove_ = nullptr;
    }
    if (!guest) return;
    if (!wanted_) {
        wanted_ = true;
        guest_ = *guest;
        looking_ = std::async(std::launch::async, [content = content_, who = guest_] {
            std::string why;
            return look_of_hands(content, who.gloves, who.hunter, why);
        });
        return;
    }
    if (looking_.valid()) {
        const GuestLook look = looking_.get();
        const auto named = [](const std::vector<Shape>& all, const std::string& id) {
            const auto at = std::find_if(all.begin(), all.end(), [&](const Shape& s) { return s.id == id; });
            return at == all.end() ? nullptr : &*at;
        };
        arm_ = named(arms_, look.arms), glove_ = named(gloves_, look.gloves);
        if (!look.paint.painting || !glove_) arm_ = nullptr;
        if (!arm_) return void(glove_ = nullptr);
        breadth_ = look.breadth;
        for (const Shape* s : {arm_, glove_}) rest_model(scene, s->model, false);
        paint(scene, look.paint);
    }
    ready_ = arm_ != nullptr;
    if (!ready_ || !in_full) return;
    for (uint32_t i = 0; i < 3; ++i) ready_ = ready_ && in_full(scene, first_image_ + i);
    for (uint32_t i : scene.models[arm_->model].images) ready_ = ready_ && in_full(scene, i);
}

void GuestHands::hold(Scene& scene, uint32_t puppet) {
    if (!ready_) return;
    const Puppet& from = scene.puppets[puppet];
    const Model& weapon = *scene.models[from.model].model;
    static thread_local std::vector<float4x4> places;
    from.pose.place(weapon.nodes, places);
    for (const Shape* s : {arm_, glove_}) {
        Puppet& to = scene.puppets[s->puppet];
        const Model& m = *scene.models[s->model].model;
        to.place = from.place;
        for (size_t n = 0; n < m.nodes.size(); ++n) {
            const int same = weapon.find_node(m.nodes[n].name);
            if (same < 0) continue;
            to.pose.joints[n] = from.pose.joints[size_t(same)];
            // The two hands hang from the weapon there, and from nothing here.
            const int holder = weapon.nodes[size_t(same)].parent;
            if (m.nodes[n].parent < 0 && holder >= 0) to.place = from.place * places[size_t(holder)];
        }
        for (const ModelPart& part : m.parts)
            for (size_t e = 0; e < part.expressions.size(); ++e)
                if (part.expressions[e] == "broad") to.pose.expressions[size_t(to.pose.first_expression[size_t(part.node)]) + e] = breadth_;
        show_puppet(scene, s->puppet, true);
        update_puppet(scene, s->puppet);
    }
}

void GuestHands::put_away(Scene& scene) {
    for (const Shape* s : {arm_, glove_})
        if (s) show_puppet(scene, s->puppet, false);
}

}  // namespace ph
