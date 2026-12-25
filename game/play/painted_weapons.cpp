#include "play/painted_weapons.h"

#include <algorithm>
#include <chrono>

#include "assets/model.h"
#include "scene/puppet.h"

namespace ph {

PaintedWeapons::PaintedWeapons(Scene& scene, std::vector<uint32_t> models, int sets, Mix mix) : models_(std::move(models)), sets_(size_t(sets)), mix_(std::move(mix)) {
    for (Set& s : sets_) {
        s.first_image = uint32_t(scene.images.size());
        for (int sheet = 0; sheet < 3; ++sheet) {
            ImageFile image;
            image.name = "carried weapon";
            image.colour = sheet == 0;
            image.sheet = sheet;
            scene.images.push_back(std::move(image));
        }
        for (uint32_t m : models_) s.materials.push_back(m == kNone ? kNone : add_materials(scene, m, s.first_image));
    }
    for (uint32_t m : models_)
        if (m != kNone) rest_model(scene, m, true);
}

void PaintedWeapons::want(Scene& scene, const std::vector<Wanted>& wanted, const ShownInFull& in_full) {
    const auto known = [&](const Wanted& w) { return w.weapon >= 0 && size_t(w.weapon) < models_.size() && models_[size_t(w.weapon)] != kNone; };
    const auto paint = [&](Set& s, const Paint& with) {
        for (uint32_t i = 0; i < 3; ++i) scene.images[s.first_image + i].painting = with.painting;
        if (with.painting) {
            const uint32_t first = s.materials[size_t(s.holds.weapon)];
            for (uint32_t i = 0; i < scene.models[models_[size_t(s.holds.weapon)]].model->materials.size(); ++i)
                std::copy(with.shift.begin(), with.shift.end(), std::begin(scene.materials[first + i].shift));
        }
        ++scene.repainted;
    };
    // Whatever nobody needs goes first, and its memory with it.
    for (Set& s : sets_) {
        if (s.holds.weapon < 0 || std::find(wanted.begin(), wanted.end(), s.holds) != wanted.end()) continue;
        if (s.mixing.valid() && s.mixing.wait_for(std::chrono::seconds(0)) != std::future_status::ready) continue;  // Never wait for it.
        s.mixing = {};
        s.holds = {-1, {}};
        s.ready = false;
        if (scene.images[s.first_image].painting) paint(s, {});
    }
    for (const Wanted& w : wanted) {
        if (!known(w) || std::any_of(sets_.begin(), sets_.end(), [&](const Set& s) { return s.holds == w; })) continue;
        const auto free = std::find_if(sets_.begin(), sets_.end(), [](const Set& s) { return s.holds.weapon < 0; });
        if (free == sets_.end()) break;
        free->holds = w;
        free->mixing = std::async(std::launch::async, mix_, w.weapon, w.finish);
    }
    for (Set& s : sets_) {
        if (s.mixing.valid() && s.mixing.wait_for(std::chrono::seconds(0)) == std::future_status::ready) paint(s, s.mixing.get());
        s.ready = s.holds.weapon >= 0 && !s.mixing.valid() && scene.images[s.first_image].painting != nullptr;
        for (uint32_t i = 0; s.ready && i < 3; ++i) s.ready = !in_full || in_full(scene, s.first_image + i);
    }
}

uint32_t PaintedWeapons::materials(const Scene& scene, int weapon, const SkinChoice& finish) const {
    const Wanted look{weapon, finish};
    for (const Set& s : sets_)
        if (s.ready && s.holds == look) return s.materials[size_t(weapon)];
    return scene.models[models_[size_t(weapon)]].first_material;
}

}  // namespace ph
