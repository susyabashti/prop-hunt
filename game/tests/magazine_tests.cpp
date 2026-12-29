// Checks that an old magazine goes from the hand to the ground without a jump, and that it is seen once and not twice.
#include <algorithm>
#include <cmath>

#include "check.h"
#include "letting_go.h"
#include "play/armory.h"
#include "play/hunter_figures.h"
#include "play/weapon_view.h"

using namespace ph;

namespace {

constexpr float kFrame = 1 / 60.f;

// The weapon in the hands.
std::shared_ptr<const Model> held(int weapon) {
    std::string error;
    const auto model = first_person_weapon(PH_CONTENT, weapon, {}, {}, "marshal", error);
    CHECK(model, "%s", error.c_str());
    if (!model) return nullptr;
    return std::make_shared<Model>(letting_go(*model));
}

std::vector<StaticSolid> yard() { return {{{SolidShape::Kind::kBox, {60, 1, 60}}, {{0, -1, 0}, {}}}}; }

struct Range {
    Scene scene;
    StandIns shapes{scene};
    WeaponView view;
    ClutterPlan plan;
    Magazines magazines;
    Clutter clutter;
    Actor me;
    CameraPose camera;

    explicit Range(const std::vector<std::shared_ptr<const Model>>& models) : view(scene, shapes, models), magazines(scene, all(), plan), clutter(yard(), plan) {
        me.team = Team::kHunters;
        me.alive = true;
        me.motion.grounded = true;
        camera.field_of_view = 80;
    }
    std::vector<const SceneModel*> all() const {
        std::vector<const SceneModel*> m;
        for (size_t w = 0; w < weapon_table().size(); ++w) m.push_back(view.model(scene, int(w)));
        return m;
    }
    void hold(int weapon, bool rounds) {
        me.slot = uint8_t(weapon_table()[size_t(weapon)].slot());
        me.loadout.weapon[me.slot] = uint8_t(weapon);
        me.loaded[me.slot] = rounds ? 5 : 0;
    }
    void reload(int style = 0) {
        Event e;
        e.what = What::kReload;
        e.detail = me.loadout.weapon[me.slot];
        e.amount = me.loaded[me.slot] == 0;
        e.seed = uint32_t(style);
        view.act(e, me);
    }
    // Whether something fell in this frame.
    bool frame() {
        me.motion.position = me.motion.position + me.motion.velocity * kFrame;
        camera.position = me.motion.position + float3(0, kHunterEye, 0);
        view.update(scene, &me, camera, kFrame);
        Magazines::Falling f;
        const bool falls = view.let_go(f);
        if (falls) f.material = view.model(scene, f.weapon)->first_material, magazines.let_go(clutter, f);
        clutter.update(kFrame, {});
        magazines.show(scene, clutter, camera.position);
        return falls;
    }
    // The magazine in the hands, with what is in it, and whether it is on show.
    const Instance* in_hand(const char* name) const {
        for (const Puppet& p : scene.puppets) {
            const auto& parts = scene.models[p.model].model->parts;
            if (p.model != uint32_t(view.model(scene, me.loadout.weapon[me.slot]) - scene.models.data())) continue;
            for (size_t i = 0; i < parts.size(); ++i)
                if (parts[i].name == name) return &scene.instances[p.first_instance + i];
        }
        return nullptr;
    }
    std::vector<const Instance*> lying() const {
        std::vector<const Instance*> out;
        for (const Instance& i : scene.instances)
            if (i.shown && !i.in_hand && !i.hunter) out.push_back(&i);
        return out;
    }
    // Where on the screen a place is, and how large something of one metre looks there.
    float3 on_screen(float3 at, float field_of_view) const {
        const float3 p = (look_along(camera.position, look_direction(camera), {0, 1, 0}) * float4(at, 1)).xyz();
        const float wide = -p.z * ph::tan(radians(field_of_view) / 2);
        return {p.x / wide, p.y / wide, 1 / wide};
    }
};

void they_go_from_the_hand_to_the_ground() {
    std::vector<std::shared_ptr<const Model>> models;
    for (int w = 0; w < int(weapon_table().size()); ++w) models.push_back(weapon_table()[size_t(w)].magazine ? held(w) : nullptr);
    if (std::any_of(models.begin(), models.end(), [](const auto& m) { return m && m->nodes.empty(); })) return;
    Range r(models);
    const size_t meshes = r.scene.meshes.size(), instances = r.scene.instances.size();
    size_t fallen = 0;
    for (int w = 0; w < int(weapon_table().size()); ++w) {
        const Weapon& rules = weapon_table()[size_t(w)];
        if (!rules.magazine) continue;
        for (int way = 0; way < 2 + 2 * rules.fast_reloads; ++way) {
            const bool rounds = way % 2 == 0;
            const int style = way / 2;  // Calm, and those of a fight.
            r.clutter.reset();
            r.me.motion.position = {};
            r.hold(w, rounds);
            r.camera.yaw = r.me.yaw = float(w) + (rounds ? 0.5f : 0);
            r.camera.pitch = r.me.pitch = -0.2f;
            r.me.motion.velocity = look_towards(r.camera.yaw, 0) * (rounds ? 3.f : 0.f);
            for (int i = 0; i < 30; ++i) r.frame();
            r.reload(style);
            bool gone = false, back = false;
            float3 last;  // The new magazine in the frame before, seen from the eye,
            int seen = 0;  // and for how many frames it has been on show.
            const size_t before = r.lying().size();
            for (int i = 0; i < int(4 / kFrame); ++i) {
                const Instance* const own = r.in_hand("magazine");
                const float3 was = own ? r.on_screen(own->transform.c[3].xyz(), r.camera.hand_field_of_view) : float3();
                const Instance* const spare = r.in_hand("spare");
                const bool beside = spare && spare->shown;
                const bool falls = r.frame();
                if (!own) {
                    CHECK(!falls, "%s let go of a magazine that it does not have", rules.id);
                    continue;
                }
                if (falls) {
                    CHECK(!gone && own->shown == false, "%s: it falls and is still in the hand", rules.id);
                    gone = true;
                    ++fallen;
                    // In this very frame it is where the clip has it, just as large, and turned alike.
                    const Instance& f = *r.lying()[before];
                    const float3 in_hand = r.on_screen(own->transform.c[3].xyz(), r.camera.hand_field_of_view), now = r.on_screen(f.transform.c[3].xyz(), r.camera.field_of_view);
                    const float jump = length(float2(in_hand.x - now.x, in_hand.y - now.y)), grows = now.z / in_hand.z;
                    CHECK(jump < 0.02f + length(float2(in_hand.x - was.x, in_hand.y - was.y)) && std::abs(grows - 1) < 0.08f, "%s: it jumps by %.3f of the screen and grows to %.2f of its size", rules.id, double(jump), double(grows));
                    CHECK(dot(f.transform.c[1].xyz(), own->transform.c[1].xyz()) > 0.95f, "%s: it turns as it falls", rules.id);
                    CHECK(length(f.transform.c[3].xyz() - r.camera.position) < 1, "%s: it falls %.2f m from the eye", rules.id, double(length(f.transform.c[3].xyz() - r.camera.position)));
                }
                // The new one may come up before the old one falls. Then it is a second magazine until it is in its place.
                const bool now_beside = spare && spare->shown;
                if (now_beside || (gone && own->shown)) back = true;
                if (back) CHECK(own->shown || now_beside, "%s: the new magazine went away again", rules.id);
                CHECK(!beside || now_beside || length(spare->transform.c[3].xyz() - own->transform.c[3].xyz()) < 0.002f, "%s: the new magazine leaps into its place", rules.id);
                if (back && own) {
                    const float3 next = (now_beside ? spare : own)->transform.c[3].xyz() - r.camera.position;
                    CHECK(!seen || seen > 6 || length(next - last) < 0.09f, "%s: a second magazine flashes up in reload %d and leaps %.0f mm", rules.id, way, double(length(next - last) * 1000));
                    last = next, ++seen;
                }
                CHECK(!now_beside || style == 1, "%s: a second magazine in reload %d", rules.id, style);
            }
            if (!r.in_hand("magazine")) continue;
            CHECK(!r.in_hand("spare") || !r.in_hand("spare")->shown, "%s: the second magazine stays", rules.id);
            CHECK(gone && back, "%s: the old magazine %s, the new one %s", rules.id, gone ? "fell" : "did not fall", back ? "came" : "did not come");
            const auto there = r.lying();
            const size_t pieces = rounds && r.in_hand("rounds") ? 2 : 1;
            CHECK(there.size() == before + pieces, "%s: %zu pieces lie there and not %zu", rules.id, there.size() - before, pieces);
            const auto& shapes = r.view.model(r.scene, w)->model->parts;
            const Aabb box = std::find_if(shapes.begin(), shapes.end(), [](const ModelPart& p) { return p.name == "magazine"; })->bounds;
            const float3 at = (there.back()->transform * float4((box.lo + box.hi) * 0.5f, 1)).xyz();
            CHECK(at.y < 0.25f && at.y > -0.05f && there.back()->fade == 1, "%s: it lies at %.2f m", rules.id, double(at.y));
            printf("  %s, %s, reload %d: it lies %.1f m from the feet\n", rules.id, rounds ? "with rounds" : "empty", style, double(length(float2(at.x - r.me.motion.position.x + r.me.motion.velocity.x * 3, at.z - r.me.motion.position.z + r.me.motion.velocity.z * 3))));
        }
    }
    CHECK(fallen == 38, "%zu fell", fallen);
    CHECK(r.scene.meshes.size() == meshes && r.scene.instances.size() == instances, "the scene grew");

    // The rules have the last word on how fast it goes, even if the news of it came too early.
    const int rifle = find_weapon("ak-47");
    r.hold(rifle, true);
    r.reload(0);
    r.me.reload_style = 1;
    bool beside = false;
    for (r.me.reload_left = weapon_table()[size_t(rifle)].fast_reload; r.me.reload_left > 0; r.me.reload_left -= kFrame) r.frame(), beside |= r.in_hand("spare")->shown;
    CHECK(beside, "it goes on with the calm reload in a fight");
    r.me.reload_left = 0, r.me.reload_style = 0;
    r.clutter.reset();
    for (int i = 0; i < 60; ++i) r.frame();

    // Whoever puts the gun away before that keeps the magazine.
    r.hold(0, true);
    const size_t before = r.lying().size();
    r.reload();
    for (int i = 0; i < 12; ++i) r.frame();
    const int other = find_weapon("desert-eagle");
    r.hold(other, true);
    Event draw;
    draw.what = What::kDraw;
    draw.detail = int16_t(other);
    r.view.act(draw, r.me);
    for (int i = 0; i < 120; ++i) CHECK(!r.frame(), "a magazine fell from a gun that is put away");
    CHECK(r.lying().size() == before && r.in_hand("magazine")->shown, "the gun has no magazine");
    // A new round clears them all away.
    r.clutter.reset();
    r.frame();
    CHECK(r.lying().empty(), "%zu pieces are left from the last round", r.lying().size());
}

// The same for somebody else, who runs past while they reload.
void others_drop_theirs_too() {
    std::string error;
    const auto model = load_model(PH_CONTENT "/characters/marshal.glb", error), moves = load_model(PH_CONTENT "/characters/marshal-moves.glb", error);
    CHECK(model && moves, "%s", error.c_str());
    if (!model || !moves) return;
    const HunterLook look{model, read_hunter_moves(*model, letting_go(*moves), error)};
    CHECK(look.moves, "%s", error.c_str());
    if (!look.moves) return;
    Scene scene;
    const StandIns shapes(scene);
    std::vector<std::shared_ptr<const Model>> carried, own;
    for (int w = 0; w < int(weapon_table().size()); ++w) {
        carried.push_back(carried_weapon(PH_CONTENT, w, {}, error));
        own.push_back(weapon_table()[size_t(w)].magazine ? held(w) : nullptr);
    }
    const WeaponView view(scene, shapes, own);
    std::vector<const SceneModel*> models;
    for (int w = 0; w < int(own.size()); ++w) models.push_back(view.model(scene, w));
    ClutterPlan plan;
    Magazines magazines(scene, models, plan);
    Clutter clutter(yard(), plan);
    HunterFigures figures(scene, shapes, 1, {look}, carried);
    for (const char* id : {"mp5", "m4a1-s", "ak-47", "desert-eagle", "glock-18"}) {
        const int w = find_weapon(id);
        for (const float speed : {0.f, 4.f}) {
            Client::Figure f;
            f.player = 2, f.weapon = uint8_t(w), f.grounded = true, f.yaw = 0.7f;
            f.velocity = look_towards(f.yaw, 0) * speed;
            const auto feed = [&]() -> const Instance* {
                for (const Puppet& p : scene.puppets) {
                    const auto& parts = scene.models[p.model].model->parts;
                    for (size_t i = 0; i < parts.size(); ++i)
                        if (parts[i].name == "feed" && scene.instances[p.first_instance].shown) return &scene.instances[p.first_instance + i];
                }
                return nullptr;
            };
            const auto frame = [&] {
                f.position += f.velocity * kFrame;
                figures.update(scene, {f}, kFrame);
                for (const Magazines::Falling& m : figures.let_go()) magazines.let_go(clutter, m);
                clutter.update(kFrame, {});
                magazines.show(scene, clutter, {0, 30, 0});
            };
            clutter.reset();
            for (int i = 0; i < 40; ++i) frame();
            Event e;
            e.what = What::kReload, e.player = f.player, e.detail = int16_t(w), e.amount = 1;
            figures.act(e);
            int fell = 0;
            bool gone = false;
            float3 left_at;
            for (int i = 0; i < int(weapon_table()[size_t(w)].reload_empty / kFrame) + 60; ++i) {
                f.reloading = float(i) * kFrame < weapon_table()[size_t(w)].reload_empty;
                const float3 was = feed()->transform.c[3].xyz();
                frame();
                if (!figures.let_go().empty()) {
                    ++fell;
                    const Magazines::Falling& m = figures.let_go()[0];
                    const float3 at = m.at.c[3].xyz();
                    left_at = at;
                    CHECK(m.weapon == w && !m.rounds && m.material == feed()->material, "%s: another magazine falls", id);
                    CHECK(length(at - was) < 0.12f && at.y > 0.4f && at.y < 1.8f, "%s: it jumps %.2f m to a height of %.2f m", id, double(length(at - was)), double(at.y));
                    CHECK(length(m.velocity - f.velocity) < 5 && length(m.from - at) < 1, "%s: it flies off at %.1f m/s", id, double(length(m.velocity - f.velocity)));
                }
                gone = gone || !feed()->shown;
            }
            CHECK(fell == 1 && gone && feed()->shown, "%s: %d fell, the old one was %s", id, fell, gone ? "gone" : "still there");
            const Pose* const lies = clutter.dropped(0);
            CHECK(lies, "%s: nothing lies on the ground", id);
            if (!lies) continue;
            const float far = length(float2(lies->position.x - left_at.x, lies->position.z - left_at.z));
            CHECK(lies->position.y < 0.2f && far < (speed > 0 ? 4.5f : 2.f), "%s: it lies %.2f m away at %.2f m", id, double(far), double(lies->position.y));
            printf("  %s, somebody at %.0f m/s: it lies %.1f m from where they let go\n", id, double(speed), double(far));
        }
    }
}

}  // namespace

int main() {
    they_go_from_the_hand_to_the_ground();
    others_drop_theirs_too();
    return report();
}
