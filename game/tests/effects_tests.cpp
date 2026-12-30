// Checks the effects without a screen: how they are drawn, how they move, and that they clean up after themselves.
#include <cmath>
#include <cstring>

#include "check.h"
#include "play/cloth_brushes.h"
#include "play/effects.h"
#include "render/billow.h"
#include "render/cloth.h"
#include "render/reach.h"
#include "render/shading.h"
#include "render/view.h"
#include "sim/forms.h"
#include "sim/solids.h"
#include "sim/weapons.h"

using namespace ph;

namespace {

bool finite(float v) { return std::isfinite(v); }
bool finite(float3 v) { return finite(v.x) && finite(v.y) && finite(v.z); }
bool finite(float4 v) { return finite(v.xyz()) && finite(v.w); }

SpriteLight daylight() {
    SpriteLight l;
    l.to_sun = normalize(float3(0.4f, 0.7f, 0.3f)), l.sun = float3(11, 9, 7);
    l.up = {0, 1, 0};
    l.above = float3(1.2f), l.below = float3(0.6f);
    l.to_flash = {1, 0, 0}, l.flash = float3(20, 14, 6);
    return l;
}

float strength_of(float4 c) { return max(c.w, max(c.x, max(c.y, c.z))); }

void every_sprite_is_drawn_well() {
    const SpriteLight light = daylight();
    for (int kind = PH_SPRITE_PUFF; kind <= PH_SPRITE_SPOT; ++kind) {
        float most = 0, at_the_side = 0;
        for (int wear = 0; wear <= 10; ++wear)
            for (int seed = 0; seed < 5; ++seed)
                for (int y = -20; y <= 20; ++y)
                    for (int x = -20; x <= 20; ++x) {
                        GpuSprite s = {{0, 0, 0, 0.2f}, {0, 1, 0, 0.4f}, {0.9f, 0.8f, 0.7f, 1}, {8, 5, 2, 0.2f}, {float(kind), float(wear) / 10, float(seed) / 5, 0}};
                        if (kind == PH_SPRITE_FLARE) s.colour.x = 5;
                        if (kind == PH_SPRITE_FIRE || kind == PH_SPRITE_TONGUE) s.colour.x = 1;
                        if (kind == PH_SPRITE_MARK) s.glow = {1, seed % 2 ? PH_MARK_CHIP : 0.3f, 0.2f, 0};
                        const float2 p(float(x) / 20, float(y) / 20);
                        const float4 billow(ph::sin(float(x + seed)), ph::cos(float(y)), 0.5f + 0.5f * ph::sin(float(x * y)), 0.5f + 0.5f * ph::cos(float(x - y)));
                        const float4 c = shade_sprite(p, billow, s, 0.01f, light);
                        if (strength_of(c) > 0) CHECK(length(p) <= sprite_reach(kind, s.glow.w, s.look.y) + 1e-4f || sprite_follows(kind), "kind %d shows something at %g, which is not drawn", kind, length(p));
                        CHECK(finite(c) && c.x >= 0 && c.y >= 0 && c.z >= 0 && c.w >= 0 && c.w <= 1.0001f, "kind %d at %g %g: %g %g %g %g", kind, p.x, p.y, c.x, c.y, c.z, c.w);
                        const float strength = strength_of(c);
                        most = max(most, strength);
                        if (abs(x) == 20 || (abs(y) == 20 && kind != PH_SPRITE_WISP)) at_the_side = max(at_the_side, strength);
                        if (wear == 10 && kind != PH_SPRITE_DROP) CHECK(strength < 0.02f, "kind %d is still there when it is worn away: %g", kind, strength);
                    }
        CHECK(most > 0.3f, "kind %d shows nothing", kind);
        CHECK(at_the_side < 0.02f, "kind %d is cut off at its side: %g", kind, at_the_side);
    }
}

void sprites_face_whoever_looks() {
    const float3 eye(3, 2, 5), right(1, 0, 0), up(0, 1, 0);
    for (int kind = PH_SPRITE_PUFF; kind <= PH_SPRITE_SPOT; ++kind) {
        const GpuSprite s = {{0, 0, 0, 0.2f}, float4(normalize(float3(0.2f, 0.9f, 0.1f)), 0.4f), {}, {}, {float(kind), 0, 0, 0.7f}};
        const SpriteFrame f = sprite_frame(s, eye, right, up);
        CHECK(abs(length(f.right) - 1) < 1e-4f && abs(length(f.up) - 1) < 1e-4f && abs(dot(f.right, f.up)) < 1e-4f, "kind %d is skewed", kind);
        CHECK(dot(f.front, eye) > 0, "kind %d is seen from behind", kind);
        if (sprite_lies_flat(kind)) CHECK(dot(f.front, s.along.xyz()) > 0.999f, "kind %d does not lie flat", kind);
    }
}

void the_billow_picture_repeats() {
    const std::vector<uint8_t> picture = make_billow_picture();
    CHECK(picture.size() == size_t(kBillowSize * kBillowSize * 4), "%zu bytes", picture.size());
    const auto at = [&](int x, int y, int c) { return int(picture[size_t((y * kBillowSize + x) * 4 + c)]); };
    double inside = 0, seam = 0, height = 0;
    for (int i = 0; i < kBillowSize; ++i) {
        inside += std::abs(at(100, i, 2) - at(101, i, 2)) + std::abs(at(i, 100, 2) - at(i, 101, 2));
        seam += std::abs(at(kBillowSize - 1, i, 2) - at(0, i, 2)) + std::abs(at(i, kBillowSize - 1, 2) - at(i, 0, 2));
        for (int x = 0; x < kBillowSize; ++x) height += at(x, i, 2);
    }
    CHECK(seam < inside * 2.5 + 200, "a seam of %g against %g inside", seam, inside);
    height /= 255.0 * kBillowSize * kBillowSize;
    CHECK(height > 0.4 && height < 0.85, "average height %g", height);
}

void sprites_come_farthest_first() {
    Scene scene;
    scene.bounds = {{-10, 0, -10}, {10, 5, 10}};
    CameraPose camera;
    camera.position = {0, 1.6f, 10};
    const Look look = scene.daylight.look();
    const GpuFrame frame = make_frame(scene, look, camera, 1600, 900, 0, 0, nullptr);
    std::vector<GpuSprite> all;
    for (int i = 0; i < 300; ++i) all.push_back({{float(i % 7) - 3, 1, float((i * 37) % 60) - 30, 0.1f}, {0, 1, 0, 0}, {1, 1, 1, 1}, {}, {}});
    std::vector<GpuSprite> out(400);
    const int n = order_sprites(all, frame, out.data(), 400);
    CHECK(n > 100 && n < 300, "%d of 300 can be seen", n);
    for (int i = 1; i < n; ++i) CHECK(out[size_t(i)].at_size.z >= out[size_t(i - 1)].at_size.z, "sprite %d is out of order", i);
    CHECK(out[size_t(n - 1)].at_size.z < 10.5f, "one behind the camera is drawn");
    const int few = order_sprites(all, frame, out.data(), 50);
    CHECK(few == 50 && out[0].at_size.z > -12, "the nearest are kept: %d from %g", few, out[0].at_size.z);
}

void sprites_come_in_layers() {
    Scene scene;
    scene.bounds = {{-10, 0, -10}, {10, 5, 10}};
    CameraPose camera;
    camera.position = {0, 1.6f, 4};
    const GpuFrame frame = make_frame(scene, scene.daylight.look(), camera, 1600, 900, 0, 0, nullptr);
    const auto sprite = [](int kind, float3 at, float size, float opacity = 1) { return GpuSprite{float4(at, size), {0, 1, 0, size}, {1, 1, 1, opacity}, {1, 1, 1, 0.2f}, {float(kind), 0, 0, 0}}; };
    std::vector<GpuSprite> all, out = std::vector<GpuSprite>(size_t(kMostSprites));
    all.push_back(sprite(PH_SPRITE_GLINT, {0, 1.6f, -2}, 0.05f));  // Behind the smoke.
    all.push_back(sprite(PH_SPRITE_GLINT, {0, 1.6f, 2}, 0.05f));   // In front of it.
    all.push_back(sprite(PH_SPRITE_GLINT, {3, 1.6f, -2}, 0.05f));  // Beside it.
    for (int i = 0; i < 6; ++i) all.push_back(sprite(PH_SPRITE_PUFF, {0, 1.6f, float((i * 5) % 6) * 0.1f}, 0.5f));
    all.push_back(sprite(PH_SPRITE_RIPPLE, {0, 0, 0}, 0.5f));
    all.push_back(sprite(PH_SPRITE_SHOCK, {0, 0, 0}, 0.6f));
    SpriteLayers l = arrange_sprites(all, frame, {}, 0.3f, out.data(), kMostSprites);
    CHECK(l.flat == 1 && l.smoke == 7 && l.sharp >= 2, "%d flat, %d smoke, %d sharp", l.flat, l.smoke, l.sharp);
    CHECK(int(out[0].look.x) == PH_SPRITE_RIPPLE, "the first is of kind %g", out[0].look.x);
    for (int i = 2; i < l.smoke; ++i) CHECK(out[size_t(i)].at_size.z <= out[size_t(i - 1)].at_size.z, "puff %d is out of order", i);
    CHECK(int(out[size_t(l.smoke)].look.x) == PH_SPRITE_SHOCK, "the ring on the ground is not the last of the smoke");
    for (int i = l.flat + l.smoke; i < l.flat + l.smoke + l.sharp; ++i) {
        const GpuSprite& s = out[size_t(i)];
        const bool behind = s.at_size.x == 0 && s.at_size.z < 0;
        CHECK(behind ? s.glow.w < 0.2f : s.glow.w == 1, "the sparkle at %g %g shows %g", s.at_size.x, s.at_size.z, s.glow.w);
    }
    CHECK(l.from.x > 300 && l.to.x < 1300 && l.from.x < 800 && l.to.x > 800 && l.from.y < 450 && l.to.y > 600, "the smoke is from %g %g to %g %g", l.from.x, l.from.y, l.to.x, l.to.y);
    // The nearer the smoke, the smaller its picture. And that does not go back and forth.
    int before = 0;
    for (const float away : {3.f, 1.5f, 1.f, 0.6f}) {
        for (size_t i = 3; i < 9; ++i) all[i].at_size.z = 4 - away - float(i) * 0.01f;
        l = arrange_sprites(all, frame, l, 0.3f, out.data(), kMostSprites);
        CHECK(l.step >= before, "a step of %d after %d", l.step, before);
        before = l.step;
        const SpriteLayers again = arrange_sprites(all, frame, l, 0.3f, out.data(), kMostSprites);
        CHECK(again.step == l.step, "a step of %d and then %d", l.step, again.step);
    }
    CHECK(before >= 4, "smoke right in front has a step of %d", before);
    l = arrange_sprites({}, frame, l, 0.3f, out.data(), kMostSprites);
    CHECK(l.flat + l.smoke + l.sharp == 0, "something is left");

    // The dust of a hit is a little nearer than its flash, and must not hide it. Thick smoke well in front does.
    for (const float puff : {0.05f, 1.f}) {
        const std::vector<GpuSprite> hit = {sprite(PH_SPRITE_FLARE, {0, 1.6f, 0}, 0.2f), sprite(PH_SPRITE_PUFF, {0, 1.6f, puff}, 0.3f), sprite(PH_SPRITE_PUFF, {0, 1.6f, puff}, 0.3f)};
        l = arrange_sprites(hit, frame, {}, 0.3f, out.data(), kMostSprites);
        const float shows = l.sharp == 1 ? out[size_t(l.flat + l.smoke)].glow.w : 0;
        CHECK(puff < 0.5f ? shows == 1 : shows < 0.1f, "a flash shows %g with smoke %g in front", shows, puff);
    }
    // Thick smoke right in front hides much of the screen. Thin smoke there, or thick smoke far away, hides hardly any.
    for (const float2 smoke : {float2(1, 3.2f), float2(0.3f, 3.2f), float2(1, -8)}) {
        const std::vector<GpuSprite> puffs(3, sprite(PH_SPRITE_PUFF, {0, 1.6f, smoke.y}, 0.5f, smoke.x));
        l = arrange_sprites(puffs, frame, {}, 0.3f, out.data(), kMostSprites);
        CHECK(smoke.x == 1 && smoke.y > 0 ? l.hidden > 0.2f && l.hidden < 0.9f : l.hidden < 0.02f, "smoke of %g at %g hides %g", smoke.x, smoke.y, l.hidden);
    }
    // A ring that reaches behind the eye still counts, and takes up the whole width.
    l = arrange_sprites({sprite(PH_SPRITE_SHOCK, {0, 0, 5}, 3)}, frame, {}, 0.3f, out.data(), kMostSprites);
    CHECK(l.smoke == 1 && l.from.x == 0 && l.to.x == 1600, "a ring around the player: %d, from %g to %g", l.smoke, l.from.x, l.to.x);
}

// Flat ground at a height of 0.
bool floor(float3 from, float3 to, float3& at, float3& normal) {
    if (from.y < 0 || to.y >= 0) return false;
    at = mix(from, to, from.y / (from.y - to.y));
    normal = {0, 1, 0};
    return true;
}

struct Stage {
    Scene scene;
    std::unique_ptr<Effects> effects;
    Stage() {
        effects = std::make_unique<Effects>(scene);
        scene.flashes.reserve(64);
    }
    int showing() const {
        int n = 0;
        for (const Instance& i : scene.instances) n += i.shown;
        return n;
    }
    // Runs for a while and checks everything that would reach the renderer.
    void run(float seconds, const char* what, int frames_per_second = 120) {
        const size_t instances = scene.instances.size(), meshes = scene.meshes.size(), materials = scene.materials.size();
        for (int f = 0; f < int(seconds * float(frames_per_second)); ++f) {
            effects->update(scene, 1.f / float(frames_per_second), floor);
            CHECK(scene.sprites.size() <= size_t(kMostSprites), "%s: %zu sprites", what, scene.sprites.size());
            CHECK(scene.flashes.size() <= PH_MAX_FLASHES, "%s: %zu lights", what, scene.flashes.size());
            for (const GpuSprite& s : scene.sprites) {
                const bool good = finite(s.at_size) && finite(s.along) && finite(s.colour) && finite(s.glow) && finite(s.look) && s.at_size.w >= 0 && s.look.y >= 0 && s.look.y <= 1;
                CHECK(good, "%s: a broken sprite of kind %g", what, s.look.x);
                if (sprite_follows(int(s.look.x)) || sprite_lies_flat(int(s.look.x))) CHECK(abs(length(s.along.xyz()) - 1) < 1e-3f, "%s: kind %g has no direction", what, s.look.x);
            }
            for (const Instance& i : scene.instances) {
                if (!i.shown) continue;
                CHECK(finite(i.transform.c[3]) && i.mesh < meshes && i.material < materials, "%s: a broken piece", what);
                CHECK(i.transform.c[3].y > -0.05f, "%s: a piece fell through the floor to %g", what, i.transform.c[3].y);
                CHECK(!i.hunter && !i.in_hand, "%s: a piece has a mark that only Hunters and hands have", what);
            }
        }
        CHECK(scene.instances.size() == instances, "%s: the scene grew", what);
    }
};

void every_effect_ends() {
    Stage s;
    struct Try {
        const char* what;
        std::function<void(Effects&)> start;
        int sprites, pieces;  // At least this many.
    };
    std::vector<Try> all = {
        {"form change", [](Effects& e) { e.change_form({0, 0, 0}, {0.6f, 0.8f, 0.6f}); }, 25, 0},
        {"bang", [](Effects& e) { e.bang({0, 0.4f, 0}, 0); }, 40, 0},
        {"splash", [](Effects& e) { e.splash({0, 0, 0}, 0.4f, 1); }, 15, 0},
        {"tracer", [](Effects& e) { e.tracer({0, 1, 0}, {0, 1, 30}); }, 1, 0},
    };
    for (int m = int(Material::kStone); m <= int(Material::kFlesh); ++m) {
        all.push_back({"landing", [m](Effects& e) { e.land({0, 0, 0}, 0.4f, 1, Material(m)); }, 8, 0});
        all.push_back({"impact", [m](Effects& e) { e.impact({0, 1, 0}, {0, 0, 1}, Material(m), 0, false); }, 6, 0});
    }
    for (int w = 0; w < int(weapon_table().size()); ++w) {
        if (weapon_table()[size_t(w)].slot() == WeaponSlot::kMelee) continue;
        all.push_back({weapon_table()[size_t(w)].id, [w](Effects& e) { e.fire(1, {0, 1.4f, 0}, {0, 0, 1}, w), e.eject({0, 1.4f, 0}, {2, 1, 0}, w, 0); }, 3, 1});  // The smoke comes a moment later.
    }
    for (int form = 0; form < int(form_table().size()); ++form) {
        const float3 middle(0, form_table()[size_t(form)].size.y / 2, 0);
        all.push_back({form_table()[size_t(form)].id, [=](Effects& e) { e.pop(middle, form, {0, 0, 1}, 0); }, 15, 15});
        all.push_back({form_table()[size_t(form)].id, [=](Effects& e) { e.pop_decoy(middle, form, 0); }, 30, 60});
        all.push_back({form_table()[size_t(form)].id, [=](Effects& e) { e.hit(middle, {0, 0, 1}, Material::kWood, form); }, 5, 8});
    }
    for (const Try& t : all) {
        s.effects->clear();
        t.start(*s.effects);
        s.effects->update(s.scene, 1.f / 120);
        const int sprites = int(s.scene.sprites.size()), pieces = s.showing();
        CHECK(sprites >= t.sprites && pieces >= t.pieces, "%s starts with %d sprites and %d pieces", t.what, sprites, pieces);
        s.run(5, t.what, 40);
        CHECK(s.scene.sprites.empty() && s.showing() == 0 && s.scene.flashes.empty(), "%s never ends", t.what);
    }
}

// Whatever a decoy is full of falls to the ground, lies there on its flat side, and goes.
void a_decoy_can_be_full_of_other_things() {
    using Burst = Effects::Burst;
    for (const Burst::Kind kind : {Burst::kRound, Burst::kFlat, Burst::kLong, Burst::kLight}) {
        Stage s;
        const float3 size = kind == Burst::kRound ? float3(0.1f, 0.1f, 0.1f) : kind == Burst::kLong ? float3(0.05f, 0.09f, 0.05f) : float3(0.1f, 0.02f, 0.12f);
        s.effects->learn(3, {.mesh = 1, .material = 2, .size = size, .kind = kind});
        s.effects->pop_decoy({0, 0.6f, 0}, 0, 0, 7);
        s.effects->update(s.scene, 1.f / 120);
        const int confetti = s.showing();
        s.effects->clear(), s.effects->update(s.scene, 1.f / 120);
        s.effects->pop_decoy({0, 0.6f, 0}, 0, 0, 3);
        s.effects->update(s.scene, 1.f / 120);
        const auto pieces = [&] {
            std::vector<float4x4> all;
            for (const Instance& i : s.scene.instances)
                if (i.shown && i.mesh == 1 && i.material == 2) all.push_back(i.transform);
            return all;
        };
        CHECK(pieces().size() >= 26 && s.showing() < confetti, "%zu pieces instead of confetti", pieces().size());
        s.run(1.9f, "a decoy full of something");
        int lie = 0, low = 0;
        const std::vector<float4x4> resting = pieces();
        for (const float4x4& t : resting) {
            const float up = abs(normalize(t.c[1].xyz()).y), much = length(t.c[1].xyz());
            const float middle = t.c[3].y + 0.5f * size.y * t.c[1].y;
            if (middle > 0.5f * much * max(size.x, max(size.y, size.z)) + 0.005f) continue;
            ++low;
            lie += (kind == Burst::kRound || (kind == Burst::kLong ? up < 0.15f : up > 0.98f));
        }
        CHECK(low * 2 > int(resting.size()) && lie * 4 >= low * 3, "kind %d: %d of %zu are on the ground, and %d lie", int(kind), low, resting.size(), lie);
        s.run(3, "a decoy full of something");
        CHECK(s.showing() == 0, "they never go");
    }
}

void only_a_steady_barrel_smokes() {
    // At rest, swaying in the hand, and swung round.
    for (const float speed : {0.f, 0.1f, 2.f}) {
        Stage s;
        int strand = 0;
        for (int f = 0; f < 120; ++f) {
            const float3 at = {speed * float(f) / 120, 1.4f, 0};
            if (f < 30 && f % 6 == 0) s.effects->fire(0, at, {0, 0, 1}, 1);
            s.effects->hold(0, at, {0, 0, 1}, 1.f / 120);
            s.run(1.f / 120 + 1e-4f, "a smoking barrel");
            strand = 0;
            for (const GpuSprite& p : s.scene.sprites) strand += int(p.look.x) == PH_SPRITE_WISP;
        }
        CHECK(speed < 1 ? strand > 15 : strand == 0, "%d wisps at %g metres per second", strand, speed);
    }
}

void a_wild_fight_stays_within_limits() {
    Stage s;
    int most = 0;
    for (int f = 0; f < 600; ++f) {
        for (int who = 0; who < 6; ++who) {
            s.effects->hold(who, {float(who), 1.4f, 0}, {0, 0, 1}, 1.f / 120);
            if (f % 12 == who) s.effects->fire(who, {float(who), 1.4f, 0}, {0, 0, 1}, 1 + who % 3), s.effects->eject({float(who), 1.4f, 0}, {2, 1, 0}, 1 + who % 3, 0), s.effects->impact({float(who), 1, 10}, {0, 0, -1}, Material::kStone, 1 + who % 3, true);
        }
        if (f % 60 == 0) s.effects->pop({0, 0.5f, 5}, f / 60, {0, 0, 1}, 0), s.effects->pop_decoy({2, 0.5f, 5}, f / 60, 0), s.effects->bang({4, 0.4f, 5}, 0);
        s.run(1.f / 120 + 1e-4f, "a wild fight");
        most = max(most, int(s.scene.sprites.size()));
    }
    CHECK(most > 200, "only %d sprites", most);
    int marks = 0;
    for (const GpuSprite& sprite : s.scene.sprites) marks += int(sprite.look.x) == PH_SPRITE_MARK;
    CHECK(marks > 20 && marks <= 90, "%d marks", marks);
}

// A slow computer must not send the pieces elsewhere.
void the_frame_rate_does_not_matter() {
    float height[2], spread[2];
    for (int run = 0; run < 2; ++run) {
        Stage s;
        s.effects->pop({0, 0.4f, 0}, 0, {0, 0, 1}, 0);
        s.run(0.5f, "a pop", run ? 30 : 120);
        float3 middle;
        int n = 0;
        for (const Instance& i : s.scene.instances)
            if (i.shown) middle += i.transform.c[3].xyz(), ++n;
        height[run] = middle.y / float(n), spread[run] = middle.z / float(n);
    }
    CHECK(abs(height[0] - height[1]) < 0.06f && abs(spread[0] - spread[1]) < 0.12f, "%g %g against %g %g", height[0], spread[0], height[1], spread[1]);
    CHECK(spread[0] > 0.2f, "the pieces do not fly the way the shot went: %g", spread[0]);
}

void the_strongest_lights_reach_the_frame() {
    Stage s;
    s.scene.bounds = {{-10, 0, -10}, {10, 5, 10}};
    for (int i = 0; i < 9; ++i) s.effects->fire(i, {float(i), 1, 0}, {0, 0, 1}, i % 5);
    s.effects->bang({0, 0.5f, 3}, 0);
    s.effects->update(s.scene, 0.004f);
    for (int i = 0; i < 40; ++i) s.scene.pushes.push_back({float(i), 0, 0, 0.5f});
    for (int i = 0; i < 40; ++i) s.scene.brushes.push_back({{float(40 - i), 0, 0, 0.1f}, {1, 1, 1, 1.8f}});
    CameraPose camera;
    const GpuFrame f = make_frame(s.scene, s.scene.daylight.look(), camera, 1600, 900, 0, 0, nullptr);
    CHECK(f.brushes[0].x == 1 && f.brushes[1].x == 1 && f.brushes[PH_MAX_BRUSHES * 2 - 2].x == PH_MAX_BRUSHES && f.brushes[1].w == 1.8f, "the nearest swings of cloth are not in the frame");
    CHECK(f.time_frame.w == PH_MAX_FLASHES && f.flashes[0].position_radius.w > 10, "the bang is not the first of %g lights", f.time_frame.w);
    // Shots side by side light the scene as one, as brightly as they would one by one.
    Stage row;
    for (int i = 0; i < 3; ++i) row.effects->fire(i, {float(i) * 0.4f, 1, 0}, {0, 0, 1}, 0);
    row.effects->update(row.scene, 0.004f);
    Stage one;
    one.effects->fire(0, {0, 1, 0}, {0, 0, 1}, 0);
    one.effects->update(one.scene, 0.004f);
    CHECK(row.scene.flashes.size() == 1 && one.scene.flashes.size() == 1, "%zu lights from three shots", row.scene.flashes.size());
    const GpuFlash &three = row.scene.flashes[0], &single = one.scene.flashes[0];
    CHECK(abs(three.colour.x - 3 * single.colour.x) < 0.01f * three.colour.x, "three shots give %g, and one %g", three.colour.x, single.colour.x);
    CHECK(three.position_radius.x >= -0.01f && three.position_radius.x < 0.81f, "the light of three shots is at %g", three.position_radius.x);
    CHECK(f.pushes[0].w > 0.4f && f.pushes[PH_MAX_PUSHES - 1].x < 20, "the nearest things do not part the grass");
}

void flashes_stop_at_walls() {
    // A wall across the way at x = 1, with a doorway from z = 1 to z = 2 and a railing in front of it.
    std::vector<StaticSolid> map(4);
    map[0].shape.size = {0.2f, 3, 10}, map[0].pose.position = {1.1f, 0, -4};
    map[1].shape.size = {0.2f, 3, 10}, map[1].pose.position = {1.1f, 0, 7};
    map[2].shape.size = {40, 0.2f, 40}, map[2].pose.position = {0, -0.2f, 0};
    map[3].shape.size = {0.05f, 1, 1}, map[3].pose.position = {0.9f, 0, 1.5f}, map[3].see_through = true;
    const Solids solids(map, {});
    const Effects::Walls walls = [&](float3 from, float3 way, float length, float3& normal) { return solids.light(from, way, length, normal); };
    float3 normal;
    const float wall = walls({0, 1, 0}, {1, 0, 0}, 5, normal), railing = walls({0, 0.5f, 1.5f}, {1, 0, 0}, 5, normal);
    CHECK(abs(wall - 1) < 0.01f && normal.x < -0.99f, "the wall is at %g and faces %g %g %g", wall, normal.x, normal.y, normal.z);
    CHECK(railing == 5, "a railing stops the light at %g", railing);
    const auto gets = [](const GpuFlash& f, float3 to) {
        return flash_passes(f, to - f.position_radius.xyz());
    };
    Stage s;
    s.effects->bang({0, 0.4f, 1.5f}, 0);
    s.effects->update(s.scene, 0.004f, {}, walls);
    const GpuFlash bang = s.scene.flashes.at(0);
    for (const float3 lit : {float3(0.99f, 1, -2), float3(0.99f, 2, 1.5f - 4), float3(-6, 0.01f, 3), float3(5, 0.5f, 1.5f), float3(3, 0.01f, 1.6f)})
        CHECK(gets(bang, lit) > 0.9f, "%g of a bang gets to %g %g %g", gets(bang, lit), lit.x, lit.y, lit.z);
    for (const float3 dark : {float3(2, 1, -2), float3(2, 0.01f, -1), float3(4, 0.01f, 7), float3(3, 0.01f, -4)})
        CHECK(gets(bang, dark) < 0.05f, "%g of a bang gets through a wall to %g %g %g", gets(bang, dark), dark.x, dark.y, dark.z);

    // One that goes off right on the floor still lights the room.
    Stage low;
    low.effects->bang({0, 0, 1.5f}, 0);
    low.effects->update(low.scene, 0.004f, {}, walls);
    CHECK(gets(low.scene.flashes.at(0), {-3, 1, 1.5f}) > 0.9f, "%g of a bang on the floor", gets(low.scene.flashes.at(0), {-3, 1, 1.5f}));

    // Shots on both sides of a wall stay two lights. A muzzle that pokes into the wall shines from in front of it.
    Stage both;
    both.effects->fire(0, {0.6f, 1, -3}, {0, 0, -1}, 0);
    both.effects->fire(1, {1.6f, 1, -3}, {0, 0, -1}, 0);
    both.effects->fire(2, {1.05f, 1, -8}, {1, 0, 0}, 0);
    both.effects->update(both.scene, 0.004f, {}, walls);
    CHECK(both.scene.flashes.size() == 3, "%zu lights from shots with a wall in between", both.scene.flashes.size());
    for (const GpuFlash& f : both.scene.flashes)
        if (f.position_radius.z > -8.01f && f.position_radius.z < -7.9f) CHECK(f.position_radius.x < 1 && gets(f, {-2, 1, -8}) > 0.9f, "a muzzle in the wall shines from %g", f.position_radius.x);
}

// How wide the hole and the broken surface of a mark are drawn, in millimetres.
float2 widths_of(int weapon, Material m) {
    Stage s;
    s.effects->impact({0, 1, 0}, {0, 0, 1}, m, weapon, true);
    s.effects->update(s.scene, 0.004f);
    for (const GpuSprite& mark : s.scene.sprites) {
        if (int(mark.look.x) != PH_SPRITE_MARK) continue;
        const float4 billow(0, 0, 0.5f, 0.5f);  // Without the ragged edge.
        const auto at = [&](int i) {
            const float2 between(0.94f, 0.341f);  // Of length 1. No crack runs here.
            return shade_mark(between * (float(i) / 1000), billow, {1, 1, 1, 1}, 1, mark.glow.y, mark.glow.z, 0.5f, 0, 0.001f, daylight());
        };
        float brightest = 0;
        for (int i = 1; i < 1000; ++i) brightest = max(brightest, at(i).y);
        int hole = 0, chip = 0;
        while (hole < 999 && at(hole + 1).y < 0.5f * brightest) ++hole;
        for (int i = 1; i < 1000; ++i)
            if (at(i).w > 0.5f) chip = i;
        return float2(float(hole), float(chip)) * (mark.at_size.w * 2);
    }
    return {};
}

void marks_are_as_large_as_real_ones() {
    const std::pair<const char*, float> bullets[] = {{"mp5", 9.0f}, {"m4a1-s", 5.7f}, {"ak-47", 7.9f}, {"remington-870", 8.4f}, {"desert-eagle", 12.7f}, {"glock-18", 9.0f}, {"radian-model-1", 5.7f}};
    for (const auto& [gun, bullet] : bullets)
        for (const Material m : {Material::kStone, Material::kWood, Material::kMetal, Material::kCeramic, Material::kGlass, Material::kPlaster}) {
            const float2 wide = widths_of(find_weapon(gun), m);
            CHECK(wide.x > 0.7f * bullet && wide.x < 1.8f * bullet, "the %s leaves a hole of %g mm in material %d", gun, wide.x, int(m));
            CHECK(wide.y > wide.x && wide.y < (m == Material::kStone ? 74 : 48), "the %s breaks away %g mm of material %d", gun, wide.y, int(m));
        }
    const float rifle = widths_of(find_weapon("ak-47"), Material::kStone).y, small = widths_of(find_weapon("mp5"), Material::kStone).y;
    CHECK(rifle > 34 && small < rifle * 0.8f, "a rifle leaves a crater of %g mm in stone, a compact gun %g", rifle, small);
    for (const char* tool : {"karambit", "mallet"}) CHECK(widths_of(find_weapon(tool), Material::kPlaster).x < 0.5f, "the %s shoots a hole", tool);
}

void fire_does_not_glare_in_the_dark() {
    std::vector<GpuSprite> all;
    for (int kind = PH_SPRITE_PUFF; kind <= PH_SPRITE_SPOT; ++kind) all.push_back({{0, 0, 0, 1}, {0, 1, 0, 1}, {1, 1, 1, 1}, {8, 4, 2, 0.5f}, {float(kind), 0, 0, 0}});
    const std::vector<GpuSprite> before = all;
    keep_from_glaring(all.data(), int(all.size()), 1);
    for (const GpuSprite& s : all) CHECK(s.glow.x == 8, "kind %g changed in the open", s.look.x);
    keep_from_glaring(all.data(), int(all.size()), 4);
    for (const GpuSprite& s : all) {
        const int kind = int(s.look.x);
        const bool light = kind == PH_SPRITE_FIRE || kind == PH_SPRITE_FLARE || kind == PH_SPRITE_GLOW || kind == PH_SPRITE_STREAK || kind == PH_SPRITE_GLINT || kind == PH_SPRITE_TONGUE || kind == PH_SPRITE_SHOCK;
        CHECK(s.glow.x == (light ? 2 : 8) && s.glow.w == 0.5f, "kind %d glows with %g", kind, s.glow.x);
    }
    // What a flash gives a surface levels off. Further away it stays as it was approved.
    for (float light = 0.1f; light < 1000; light *= 1.3f) {
        const float kept = light * held_back(light, 5.6f), more = light * 1.3f * held_back(light * 1.3f, 5.6f);
        CHECK(kept <= 5.601f && more >= kept * 0.999f && (light > 2.8f || kept > 0.98f * light), "%g of a light of %g", kept, light);
    }
    Stage s;
    for (int i = 0; i < 3; ++i) s.effects->fire(i, {float(i) * 0.4f, 1, 0}, {0, 0, 1}, find_weapon("ak-47"));
    s.effects->update(s.scene, 0.004f);
    const float shots = s.scene.flashes.at(0).colour.w;
    s.effects->clear();
    s.effects->bang({0, 0.4f, 0}, 0);
    s.effects->update(s.scene, 0.004f);
    CHECK(shots == 1 && s.scene.flashes.at(0).colour.w > 3, "three shots may light a wall by %g, and a bang by %g", shots, s.scene.flashes.at(0).colour.w);
    // With "Soften flashes", a bang lights walls no more than a shot, and does not fill the view with white.
    const auto whitest = [&] {
        float most = 0;
        for (const GpuSprite& m : s.scene.sprites)
            if (m.at_size.w > 0.4f && sprite_shines(int(m.look.x)) && int(m.look.x) != PH_SPRITE_SHOCK) most = max(most, m.glow.x);
        return most;
    };
    const float full = whitest();
    s.effects->clear();
    s.effects->bang({0, 0.4f, 0}, 0, true);
    s.effects->update(s.scene, 0.004f);
    CHECK(s.scene.flashes.at(0).colour.w == shots && full > 30 && whitest() < 8, "a softened bang may light a wall by %g and glows with %g, not %g", s.scene.flashes.at(0).colour.w, whitest(), full);
}

}  // namespace

namespace {

// Where a point of a cloth hangs that is tied to a pole at height 2, and which way it faces. As surface.metal does it.
struct Hung {
    float3 at, normal;
};
Hung hang(float3 at, float3 normal, float slack, float seconds, const std::vector<ClothBrush>& brushes) {
    const auto lean = [&](float3 p) {
        float3 wind = cloth_breeze(p, seconds);
        for (const ClothBrush& b : brushes) wind += cloth_brush(p, b.place, b.push);
        return cloth_lean(normal, slack, wind);
    };
    const float3 along = cloth_along(normal), across = cross(normal, along);
    const float here = lean(at);
    return {at + cloth_moved(normal, slack, here), cloth_normal(normal, along, across, slack, here, lean(at + along * PH_CLOTH_STEP), lean(at + across * PH_CLOTH_STEP))};
}

void cloth_hangs_from_where_it_is_tied() {
    float least = 1, most = -1, fastest = 0, worst = 1, into_wall = 0;
    ClothBrush brush = {{0.4f, 0, 0.3f, 0}, {0.5f, 0.35f, -0.3f, 1.8f}};
    float before[5] = {};
    for (int t = 0; t < 1200; ++t) {
        const float seconds = 100 + float(t) / 120;
        brush.place.w = float(t) / 120 - 2;  // The swing begins after two seconds and is over long before the end.
        const std::vector<ClothBrush> brushes = {brush.place.w > 0 && brush.place.w < PH_BRUSH_LASTS ? brush : ClothBrush{}};
        const float3 out = normalize(float3(0.3f, 0.05f, 1));
        for (int i = 0; i < 5; ++i) {
            const float slack = float(i) * 0.25f;
            const float3 at(0.2f, 2 - slack, 0);
            const Hung front = hang(at, out, slack, seconds, brushes), back = hang(at, -out, slack, seconds, brushes), wall = hang(at, out, -slack, seconds, brushes);
            CHECK(finite(front.at) && finite(front.normal), "cloth is nowhere");
            if (i == 0) CHECK(length(front.at - at) == 0, "cloth comes off where it is tied");
            CHECK(length(front.at - back.at) < 1e-5f && dot(front.normal, back.normal) < -0.98f, "the two sides of a cloth come apart");
            CHECK(length(front.at - at) <= slack * PH_CLOTH_MOST + 1e-5f, "cloth goes further than its bounds");
            const float moved = dot(front.at - at, out);
            into_wall = min(into_wall, dot(wall.at - at, out));
            if (i == 4) least = min(least, moved), most = max(most, moved);
            if (t) fastest = max(fastest, abs(moved - before[i]));
            before[i] = moved;
            // It faces the way its shape does.
            const float3 side = cloth_along(out);
            const float e = 0.01f;
            const Hung right = hang(at + side * e, out, slack, seconds, brushes), left = hang(at - side * e, out, slack, seconds, brushes);
            const Hung above = hang(at + float3(0, e, 0), out, max(slack - e, 0.f), seconds, brushes), below = hang(at - float3(0, e, 0), out, slack + e, seconds, brushes);
            if (i) worst = min(worst, dot(normalize(cross(right.at - left.at, above.at - below.at)), front.normal));
        }
    }
    CHECK(into_wall == 0, "cloth goes %g m into its wall", -into_wall);
    CHECK(most - least > 0.15f, "a metre of loose cloth moves only %g m", most - least);
    CHECK(fastest < 0.03f, "cloth jumps %g m in a frame", fastest);
    CHECK(worst > 0.96f, "cloth is lit as if it hung differently: %g", worst);
}

void only_what_goes_past_moves_cloth() {
    Scene scene;
    scene.cloth = {{0, 1.5f, 0}, {0.5f, 1.5f, 0}, {0, 2, 0}};
    // How many swings there are after someone goes from `from` for two seconds.
    const auto swings = [&](float3 from, float3 speed, float weight, float* strongest = nullptr) {
        ClothBrushes brushes;
        ClothBrushes::Trail trail;
        for (int i = 0; i < 240; ++i) {
            brushes.go(scene, trail, from + speed * (float(i) / 120), 1.8f, weight, 1.f / 120);
            brushes.update(scene, 1.f / 120);
        }
        if (strongest) *strongest = 0;
        for (const ClothBrush& b : scene.brushes)
            if (strongest) *strongest = max(*strongest, length(b.push.xyz()));
        const int n = int(scene.brushes.size());
        for (int i = 0; i < 360; ++i) brushes.update(scene, 1.f / 120);
        CHECK(scene.brushes.empty(), "%zu swings never end", scene.brushes.size());
        return n;
    };
    float hunter, duck;
    CHECK(swings({-4, 0, 0.5f}, {4.6f, 0, 0}, 1, &hunter) >= 3, "running past cloth does not move it");
    CHECK(swings({-4, 0, 0.5f}, {4.6f, 0, 0}, 0.2f, &duck) >= 3 && duck < hunter * 0.3f, "something small pushes with %g, and a Hunter with %g", duck, hunter);
    CHECK(swings({0, 0, 0.3f}, {0, 0, 0}, 1) == 0, "standing still moves cloth");
    CHECK(swings({-0.4f, 0, 0.3f}, {0.4f, 0, 0}, 1) == 0, "creeping moves cloth");
    CHECK(swings({-4, 0, 6}, {4.6f, 0, 0}, 1) == 0, "cloth moves for someone far away");
    CHECK(swings({-4, 3.7f, 0.5f}, {4.6f, 0, 0}, 1) == 0, "cloth moves for someone on the floor above");
    // Being put somewhere else is not going there.
    ClothBrushes brushes;
    ClothBrushes::Trail trail;
    brushes.go(scene, trail, {-9, 0, 0}, 1.8f, 1, 1.f / 120);
    brushes.go(scene, trail, {0, 0, 0}, 1.8f, 1, 1.f / 120);
    brushes.update(scene, 1.f / 120);
    CHECK(scene.brushes.empty(), "a jump to another place moves cloth");
}

}  // namespace

int main() {
    every_sprite_is_drawn_well();
    sprites_face_whoever_looks();
    the_billow_picture_repeats();
    sprites_come_farthest_first();
    sprites_come_in_layers();
    every_effect_ends();
    a_decoy_can_be_full_of_other_things();
    only_a_steady_barrel_smokes();
    a_wild_fight_stays_within_limits();
    the_frame_rate_does_not_matter();
    the_strongest_lights_reach_the_frame();
    flashes_stop_at_walls();
    cloth_hangs_from_where_it_is_tied();
    only_what_goes_past_moves_cloth();
    marks_are_as_large_as_real_ones();
    fire_does_not_glare_in_the_dark();
    return report();
}
