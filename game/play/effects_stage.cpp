#include "play/effects_stage.h"

#include <chrono>
#include <random>

#include "play/match_scene.h"
#include "render/pack.h"
#include "sim/forms.h"
#include "sim/prop_looks.h"
#include "sim/weapons.h"

namespace ph {
namespace {

constexpr float kFrame = 1.f / 120;
const float3 kStage(7.5f, 0, -0.25f), kPuddle(3.7f, 0.008f, 0.9f), kLawn(6.4f, 0, 0.6f);

// Looks at `target` from a side and a height, both in degrees, as on the approval page.
CameraPose looking_at(float3 target, float side, float height, float distance) {
    CameraPose c;
    c.yaw = radians(side), c.pitch = -radians(height);
    c.position = target - look_direction(c) * distance;
    c.field_of_view = 60;
    return c;
}

// A patch of grass, until the maps have their own. Only some scenes show it, because it would stand in front of others.
void add_lawn(Scene& scene) {
    std::minstd_rand random(7);
    const auto between = [&](float a, float b) { return a + (b - a) * float(random() % 10000) / 10000; };
    GpuMaterial m = {};
    m.base_metallic = {0.27f, 0.34f, 0.09f, 0};
    m.rough_coat = {0.7f, 0, 0, 0};
    m.emissive_alpha = {0, 0, 0, 1};
    m.image_use = {0, 0, 0.5f, 0};
    m.subsurface = {0.5f, 0.7f, 0.2f, 0.4f};
    Mesh mesh;
    mesh.gpu = {uint32_t(scene.indices.size()), 0, uint32_t(scene.vertices.size()), 0};
    constexpr int kBends = 4;
    for (int blade = 0; blade < 1500; ++blade) {
        const float x = between(-1.45f, 1.45f), z = between(-0.75f, 0.75f), h = between(0.16f, 0.34f), wide = between(0.006f, 0.011f);
        const float turn = between(0, 2 * kPi), lean = between(0.02f, 0.09f), c = cos(turn), s = sin(turn);
        for (int b = 0; b <= kBends; ++b) {
            const float t = float(b) / kBends, w = wide * (1 - t * t * 0.9f);
            for (const float side : {-1.f, 1.f})
                scene.vertices.push_back({x + c * w * side + s * lean * t * t, h * t, z + s * w * side - c * lean * t * t,
                                          pack_direction(normalize(float3(s * 0.35f, 0.9f, -c * 0.35f))), pack_tangent({c, 0, s}, 1), 0, t});
            if (b == 0) continue;
            const uint32_t k = mesh.gpu.vertex_count + uint32_t(b) * 2;
            for (const uint32_t i : {k - 2, k - 1, k, k, k - 1, k + 1}) scene.indices.push_back(i);
            mesh.gpu.index_count += 6;
        }
        mesh.gpu.vertex_count += (kBends + 1) * 2;
    }
    mesh.centre = {0, 0.17f, 0};
    mesh.radius = 1.7f;
    mesh.bounds = {{-1.6f, 0, -0.9f}, {1.6f, 0.35f, 0.9f}};
    mesh.simpler = mesh.shadow = uint32_t(scene.meshes.size());
    Instance i;
    i.transform = translation(kLawn);
    i.mesh = mesh.simpler;
    i.material = uint32_t(scene.materials.size());
    i.cutout = i.grass = i.moves = true;
    scene.meshes.push_back(mesh);
    scene.materials.push_back(m);
    scene.instances.push_back(i);
}

}  // namespace

std::unique_ptr<EffectsStage> EffectsStage::create(const std::string& content, Scene& scene, std::string& error) {
    MapFile map;
    if (!load_map(content, MapId::kVillage, map, error) || !load_map_scene(content, map, scene, error)) return nullptr;
    const size_t lawn = scene.instances.size();
    add_lawn(scene);
    PropsOnShow props;
    if (!props.load(content, MapId::kVillage, kThings, scene, error)) return nullptr;
    std::unique_ptr<EffectsStage> stage(new EffectsStage(scene));
    if (!learn_bursts(content, stage->effects_, scene, error)) return nullptr;
    stage->lawn_ = lawn;
    stage->props_ = std::move(props);
    stage->solids_ = std::make_unique<Solids>(map.rules.solids, std::vector<SolidShape>{});
    scene.daylight.set(Phase::kActiveHunt);
    return stage;
}

void EffectsStage::show(Scene& scene, int slot, int form, float3 at, float rise) {
    Thing& t = things_[slot];
    t.bounce.update(rise, kFrame);
    const float3 size = form >= 0 ? form_table()[size_t(form)].size : float3(0.f);
    if (form >= 0) scene.pushes.push_back(float4(at, max(size.x, size.z) * 0.5f));
    props_.show(scene, slot, form, {at, {}}, t.bounce.height(), t.struck * t.struck);
    t.struck = max(t.struck - kFrame / 0.22f, 0.f);
}

void EffectsStage::run(Scene& scene, const Act& act, const OnFrame& on_frame) {
    if (!film.empty() && film != act.name) return;
    int frames = 0;
    effects_.clear();
    for (Thing& t : things_) t = {};
    before_ = now_ = 0;
    scene.instances[lawn_].shown = act.lawn;
    size_t next = 0;
    while (next < act.pictures.size()) {
        before_ = now_, now_ += kFrame, clock_ += kFrame;
        scene.pushes.clear();
        act.each(kFrame);
        const auto began = std::chrono::steady_clock::now();
        effects_.update(scene, kFrame, [&](float3 from, float3 to, float3& at, float3& normal) {
            RayHit hit;
            const float far = length(to - from);
            if (!solids_->ray(from, (to - from) / far, far, {}, hit)) return false;
            return at = hit.point, normal = hit.normal, true;
        }, [&](float3 from, float3 direction, float length, float3& normal) { return solids_->light(from, direction, length, normal); });
        update_ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - began).count();
        char name[64];
        bool keep = now_ >= act.pictures[next];
        if (keep) snprintf(name, sizeof name, "%s-%zu", act.name, ++next);
        // The first part is only for the light to settle.
        if (!film.empty() && (keep = ++frames % 2 == 0 && now_ > 0.4f)) snprintf(name, sizeof name, "%s-%04d", act.name, frames / 2);
        on_frame(act.camera, clock_, keep ? name : nullptr);
    }
    props_.show(scene, 0, -1, {});
    props_.show(scene, 1, -1, {});
}

void EffectsStage::play(Scene& scene, const OnFrame& on_frame) {
    const int barrel = find_form("wine-barrel"), amphora = find_form("amphora"), planter = find_form("fountain-planter"), rifle = find_weapon("ak-47");
    const auto size_of = [](int form) { return form_table()[size_t(form)].size; };
    const auto middle_of = [&](int form) { return kStage + float3(0, size_of(form).y * 0.5f, 0); };
    const float3 eye = kStage + float3(-1.6f, 1.6f, 4.6f);
    const auto shoot = [&](int slot, int form) {
        const float3 way = normalize(middle_of(form) - eye), at = middle_of(form) - way * (size_of(form).x * 0.5f);
        effects_.tracer(eye, at);
        effects_.hit(at, -way, Material::kWood, form);
        things_[slot].struck = 1;
    };

    run(scene, {"form-change", looking_at(kStage + float3(0, 0.55f, 0), -14, 13, 4.2f), {0.53f, 0.60f, 0.72f, 0.95f, 1.3f}, [&](float) {
        at(0.5f, [&] { effects_.change_form(kStage, max(size_of(barrel), size_of(amphora))), things_[0].bounce.change_form(); });
        show(scene, 0, now_ < 0.5f ? amphora : barrel, kStage, 0);
    }}, on_frame);

    // The same in dark and in bright smoke, and as something small.
    const int bread = find_form("rustic-bread"), bell = find_form("hand-bell");
    const struct {
        const char* name;
        uint32_t smoke;
        int from, to;
        float away;
    } others[] = {{"form-change-small", 0xEFE3D2, bread, bell, 1.9f}};
    for (const auto& o : others)
        run(scene, {o.name, looking_at(kStage + float3(0, size_of(o.to).y * 0.6f, 0), -14, 13, o.away), {0.53f, 0.60f, 0.72f, 0.95f, 1.3f}, [&](float) {
            at(0.5f, [&] { effects_.change_form(kStage, max(size_of(o.from), size_of(o.to)), o.smoke), things_[0].bounce.change_form(); });
            show(scene, 0, now_ < 0.5f ? o.from : o.to, kStage, 0);
        }}, on_frame);
    // Right at a wall, where the smoke has to go round.
    const float3 beside(-16, 0, 6.55f);
    run(scene, {"form-change-at-wall", looking_at(beside + float3(0, 0.6f, 0), -50, 13, 3.6f), {0.53f, 0.60f, 0.72f, 0.95f, 1.3f}, [&](float) {
        at(0.5f, [&] { effects_.change_form(beside, max(size_of(barrel), size_of(amphora))), things_[0].bounce.change_form(); });
        show(scene, 0, now_ < 0.5f ? amphora : barrel, beside, 0);
    }}, on_frame);

    run(scene, {"hit", looking_at(kStage + float3(0, 0.5f, 0), -20, 12, 3.6f), {0.52f, 0.56f, 0.70f}, [&](float) {
        at(0.5f, [&] { shoot(0, barrel); });
        show(scene, 0, barrel, kStage, 0);
    }}, on_frame);

    run(scene, {"prop-pop", looking_at(kStage + float3(0.2f, 0.45f, -0.1f), -14, 14, 4.9f), {0.53f, 0.62f, 0.90f, 1.6f, 3.0f}, [&](float) {
        at(0.5f, [&] { shoot(0, barrel), effects_.pop(middle_of(barrel), barrel, normalize(float3(0.33f, 0, -0.95f)), 0); });
        show(scene, 0, now_ < 0.5f ? barrel : -1, kStage, 0);
    }}, on_frame);

    run(scene, {"decoy-pop", looking_at(kStage + float3(0, 0.8f, 0), -14, 9, 5.2f), {0.53f, 0.62f, 0.90f, 1.6f}, [&](float) {
        at(0.5f, [&] { shoot(0, planter), effects_.pop_decoy(middle_of(planter), planter, 0); });
        show(scene, 0, now_ < 0.5f ? planter : -1, kStage, 0);
    }}, on_frame);

    // What players can earn for their Prop.
    for (const PropPartKind& smoke : prop_parts(PropPart::kSmoke).subspan(1)) {
        const std::string name = "form-change-" + std::string(smoke.id);
        const uint32_t colour = smoke.colour;
        run(scene, {name.c_str(), looking_at(kStage + float3(0, 0.55f, 0), -14, 13, 4.2f), {0.60f, 0.72f, 0.95f, 1.5f}, [&](float) {
            at(0.5f, [&] { effects_.change_form(kStage, max(size_of(barrel), size_of(amphora)), colour), things_[0].bounce.change_form(); });
            show(scene, 0, now_ < 0.5f ? amphora : barrel, kStage, 0);
        }}, on_frame);
    }
    for (const char* burst : {"lemon", "gull-feather", "gold-coin"}) {
        const std::string name = std::string("decoy-pop-") + burst;
        run(scene, {name.c_str(), looking_at(kStage + float3(0, 0.8f, 0), -14, 9, 5.2f), {0.62f, 0.90f, 1.6f, 3.0f}, [&](float) {
            at(0.5f, [&] { shoot(0, planter), effects_.pop_decoy(middle_of(planter), planter, 0, find_prop_part(PropPart::kBurst, burst)); });
            show(scene, 0, now_ < 0.5f ? planter : -1, kStage, 0);
        }}, on_frame);
    }

    for (const bool softened : {false, true}) {  // The second is for players who chose "Soften flashes".
        run(scene, {softened ? "flash-softened" : "flash", looking_at(kStage + float3(0.3f, 0.7f, 0), -6, 12, 4.4f), {0.508f, 0.52f, 0.58f, 0.75f, 1.2f, 1.9f}, [&](float) {
            at(0.5f, [&] { effects_.bang(kStage + float3(0, 0.4f, 0), 0, softened); });
            const float gone = saturate((now_ - 0.55f) / 0.8f);  // The Prop runs off behind the smoke.
            show(scene, 0, barrel, kStage + float3(3.6f * gone * gone, 0, -0.7f * sin(gone * kPi)), 0);
            show(scene, 1, planter, kStage + float3(1.5f, 0, -1.6f), 0);
        }}, on_frame);
    }

    const float3 muzzle = kStage + float3(0.35f, 1.25f, 0), port = kStage + float3(-0.05f, 1.3f, 0.02f);
    run(scene, {"gunfire", looking_at(kStage + float3(0.06f, 1.25f, 0), -24, 8, 1.35f), {0.508f, 0.52f, 1.12f, 1.6f, 2.3f}, [&](float seconds) {
        for (int i = 0; i < 6; ++i)
            at(0.5f + float(i) * 0.1f, [&] { effects_.fire(1, muzzle, {1, 0, 0}, rifle), effects_.eject(port, {-0.4f, 1.7f, 1.9f}, rifle, 0); });
        effects_.hold(1, muzzle, {1, 0, 0}, seconds);
        show(scene, 1, planter, kStage + float3(0.9f, 0, -1.2f), 0);
    }}, on_frame);

    // One shot from each gun, from the side.
    for (int w = 0; w < int(weapon_table().size()); ++w) {
        if (weapon_table()[size_t(w)].slot() == WeaponSlot::kMelee) continue;
        const std::string name = std::string("shot-") + weapon_table()[size_t(w)].id;
        run(scene, {name.c_str(), looking_at(kStage + float3(0.55f, 1.25f, 0), -24, 8, 1.35f), {0.508f, 0.525f, 0.60f}, [&](float) {
            at(0.5f, [&] { effects_.fire(1, muzzle, {1, 0, 0}, w); });
            show(scene, 1, planter, kStage + float3(0.9f, 0, -1.2f), 0);
        }}, on_frame);
    }

    // From a doorway, with a bang in the room on the right and a wall between that and the room on the left.
    run(scene, {"next-door", looking_at({16.8f, 1.3f, -6}, 180, 12, 2.4f), {0.508f, 0.55f}, [&](float) {
        at(0.5f, [&] { effects_.bang({14, 0.4f, -5}, 0); });
    }}, on_frame);

    static const Material kinds[] = {Material::kStone, Material::kWood, Material::kMetal, Material::kCeramic, Material::kGlass, Material::kPlaster};
    run(scene, {"bullet-hits", looking_at(kStage + float3(0, 0, 0), -20, 40, 3.1f), {0.54f, 1.0f, 1.5f, 3.0f}, [&](float) {
        for (int i = 0; i < 6; ++i)
            at(0.5f + float(i) * 0.1f, [&] { effects_.impact(kStage + float3(float(i % 3 - 1) * 0.8f, 0, i < 3 ? -0.5f : 0.4f), {0, 1, 0}, kinds[i], rifle, true); });
    }}, on_frame);

    // What each gun leaves in a plastered wall, from close by. The same order as in weapon_table().
    run(scene, {"bullet-holes", looking_at({-16, 1.5f, 6}, 0, 0, 1.2f), {0.54f, 3.5f}, [&](float) {
        float across = -16.7f;
        for (int w = 0; w < int(weapon_table().size()); ++w, across += 0.23f)
            for (int i = 0; i < 3; ++i) at(0.5f, [&] { effects_.impact({across, 1.3f + 0.2f * float(i), 6}, {0, 0, 1}, Material::kPlaster, w, true); });
    }}, on_frame);

    // In a room without daylight, a metre from the wall. The eye has adjusted to the dark, but not to the shot.
    for (const char* gun : {"desert-eagle", "ak-47"}) {
        const std::string name = std::string("indoors-") + gun;
        CameraPose camera;
        camera.position = {-15.5f, 1.6f, -5.4f}, camera.field_of_view = 60;
        run(scene, {name.c_str(), camera, {0.45f, 0.508f, 0.525f, 0.60f}, [&](float) {
            at(0.5f, [&] { effects_.fire(1, camera.position + float3(0.16f, -0.12f, -0.7f), {0, 0, -1}, find_weapon(gun)); });
        }}, on_frame);
    }

    run(scene, {"landing", looking_at(kStage + float3(0.1f, 0.5f, 0), -10, 11, 5), {0.55f, 0.65f, 0.90f, 1.3f}, [&](float) {
        const float height = max(1.2f * (0.5f - now_) * 4, 0.f);
        at(0.5f, [&] { effects_.land(kStage, size_of(barrel).x * 0.5f, 0.8f, Material::kStone); });
        show(scene, 0, barrel, kStage + float3(0, height, 0), height > 0 ? -4.8f : 0);
    }}, on_frame);

    run(scene, {"splash", looking_at(kPuddle + float3(0, 0.25f, 0), -12, 24, 4.2f), {0.55f, 0.65f, 0.90f, 1.4f}, [&](float) {
        at(0.5f, [&] { effects_.splash(kPuddle, size_of(amphora).x * 0.5f, 0.8f, 0.45f); });
        show(scene, 0, amphora, kPuddle, 0);
    }}, on_frame);

    run(scene, {"grass", looking_at(kLawn + float3(0, 0.2f, 0), -10, 26, 3.7f), {0.10f, 1.2f, 1.7f}, [&](float) {
        const float k = saturate(now_ / 1.6f);
        show(scene, 0, amphora, kLawn + float3(-2.1f + 2.2f * k * k * (3 - 2 * k), 0, -0.1f), 0);
    }, true}, on_frame);
}

void EffectsStage::play_busiest(Scene& scene, const OnFrame& on_frame) {
    const int barrel = find_form("wine-barrel"), amphora = find_form("amphora"), rifle = find_weapon("ak-47");
    // What a Prop sees that gets away behind its own smoke, and what a Hunter sees who runs into it.
    run(scene, {"behind-smoke", looking_at(kStage + float3(0, 0.6f, 0), -10, 14, 2.4f), {1.0f}, [&](float) {
        at(0.02f, [&] { effects_.bang(kStage + float3(0, 0.4f, 0), 0); });
        show(scene, 0, barrel, kStage, 0);
    }, true}, on_frame);
    run(scene, {"inside-smoke", looking_at(kStage + float3(0, 0.6f, 0), -10, 20, 0.9f), {1.0f}, [&](float) {
        at(0.02f, [&] { effects_.bang(kStage + float3(0, 0.4f, 0), 0); });
    }, true}, on_frame);
    run(scene, {"form-change", looking_at(kStage + float3(0, 0.55f, 0), -14, 13, 1.8f), {0.9f}, [&](float) {
        at(0.02f, [&] { effects_.change_form(kStage, max(form_table()[size_t(barrel)].size, form_table()[size_t(amphora)].size)); });
        show(scene, 0, barrel, kStage, 0);
    }, true}, on_frame);
    // A bang fills the screen with smoke right in front of the player, while six others fire and Props pop behind it.
    run(scene, {"busiest", looking_at(kStage + float3(0, 0.6f, 0), -10, 10, 2.6f), {2.0f}, [&](float seconds) {
        at(0.02f, [&] { effects_.bang(kStage + float3(0, 0.4f, 0), 0); });
        at(0.1f, [&] { effects_.pop(kStage + float3(-0.8f, 0.5f, -1.2f), barrel, {0, 0, -1}, 0); });
        at(0.25f, [&] { effects_.pop(kStage + float3(0.9f, 0.5f, -1.0f), amphora, {0, 0, -1}, 0); });
        at(0.4f, [&] { effects_.pop_decoy(kStage + float3(0, 0.6f, -0.8f), amphora, 0); });
        for (int gun = 0; gun < 6; ++gun) {
            const float3 muzzle = kStage + float3(float(gun) * 0.5f - 1.25f, 1.1f, -0.4f);
            for (int i = 0; i < 20; ++i)
                at(0.05f + float(i) * 0.1f + float(gun) * 0.015f, [&] { effects_.fire(gun, muzzle, {1, 0, 0}, rifle), effects_.eject(muzzle, {-0.4f, 1.7f, 1.9f}, rifle, 0); });
            effects_.hold(gun, muzzle, {1, 0, 0}, seconds);
        }
    }, true}, on_frame);
}

}  // namespace ph
