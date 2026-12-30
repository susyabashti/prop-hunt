// Checks on what the menus draw live: the large Hunter, and the weapon in the Loadout. Run with: ctest --test-dir build -R hunters
#include <chrono>
#include <cmath>
#include <fstream>
#include <iterator>
#include <thread>

#include "check.h"
#include "play/armory.h"
#include "play/catch_counter.h"
#include "play/hunter_stage.h"
#include "play/menu_scene.h"
#include "play/weapon_view.h"
#include "render/pack.h"
#include "render/view.h"
#include "sim/weapons.h"
#include "ui/hunter_show.h"
#include "ui/sample_match.h"

using namespace ph;

namespace {

Atlas atlas;
std::vector<HunterKind> kinds;
constexpr float kFrame = 1 / 60.f;

bool near(float a, float b, float room) { return std::fabs(a - b) <= room; }

// Where a point ends up in a picture of this size, from the top left.
float2 on_screen(const GpuStage& g, float3 at, float2 size) {
    const float4 p = g.view_projection * float4(at, 1);
    return {(p.x / p.w * 0.5f + 0.5f) * size.x, (0.5f - p.y / p.w * 0.5f) * size.y};
}

void every_hunter_holds_every_weapon() {
    for (size_t k = 0; k < kinds.size(); ++k) {
        const HunterKind& kind = kinds[k];
        Model model;
        std::string error;
        std::ifstream in(kind.show, std::ios::binary);
        const std::vector<uint8_t> file((std::istreambuf_iterator<char>(in)), {});
        const bool moves = !file.empty();  // Without that file they stand as their model does, with nothing in their hands.
        if (moves) CHECK(load_glb(file, model, error), "%s: %s", kind.show.c_str(), error.c_str());
        for (const Weapon& w : weapon_table()) {
            if (!moves) break;
            const Clip *idle = model.find_clip(std::string("idle-") + w.id), *picked = model.find_clip(std::string("picked-") + w.id);
            CHECK(idle && picked, "%s cannot stand with %s", kind.id.c_str(), w.id);
            if (picked) CHECK(picked->length < 3 && !picked->faces.empty(), "%s does not smile with %s", kind.id.c_str(), w.id);
            // What they do between two rounds of the idle starts and stops where it begins, or they would jump.
            const auto stands = [&](const Clip& c, float time) {
                Stance pose = Stance::rest(model.nodes);
                pose.mix_in(c, time, 1, model.nodes);
                std::vector<float4x4> places;
                pose.place(model.nodes, places);
                return places;
            };
            for (const char* habit : {"picked-", "check-", "loosen-"}) {
                const Clip* c = model.find_clip(std::string(habit) + w.id);
                CHECK(c, "%s has no %s%s", kind.id.c_str(), habit, w.id);
                if (!c || !idle) continue;
                const auto first = stands(*idle, 0), begin = stands(*c, 0), end = stands(*c, c->length);
                float most = 0;
                for (size_t n = 0; n < first.size(); ++n) most = max(most, max(length((first[n].c[3] - begin[n].c[3]).xyz()), length((first[n].c[3] - end[n].c[3]).xyz())));
                CHECK(most < 0.002f, "%s jumps %.0f mm at %s%s", kind.id.c_str(), double(most * 1000), habit, w.id);
                // Nor may an elbow snap over to the other side on the way.
                float worst = 0;
                for (const char* joint : {"lowerarm_l", "lowerarm_r"}) {
                    const size_t n = size_t(model.find_node(joint));
                    float3 before[2];
                    int seen = 0;
                    for (float t = 0; t <= c->length; t += 1 / 30.f, ++seen) {
                        const float3 now = stands(*c, t)[n].c[3].xyz();
                        if (seen > 1) worst = max(worst, length(now - before[0] * 2 + before[1]));
                        before[1] = before[0], before[0] = now;
                    }
                }
                CHECK(worst < 0.07f, "an elbow of %s snaps by %.0f mm in %s%s", kind.id.c_str(), double(worst * 1000), habit, w.id);
            }
        }

        const int weapon = int(k % weapon_table().size());  // Not all of them, which would take long.
        const auto stage = HunterStage::load(PH_CONTENT, kind, weapon, {}, error);
        CHECK(stage != nullptr, "%s: %s", kind.id.c_str(), error.c_str());
        if (!stage) continue;
        stage->greet();
        for (const float at : {0.f, 0.9f, 3.f}) {
            stage->advance(at);
            const GpuStage g = stage->show({.turned = 40});
            const Scene& scene = stage->scene();
            const Puppet& held = scene.puppets[1];
            const Model& gun = *scene.models[held.model].model;
            std::vector<float4x4> places;
            held.pose.place(gun.nodes, places);
            const float3 grip = (held.place * places[size_t(gun.find_node("socket-grip"))]).c[3].xyz();
            const float3 hand = (scene.puppets[0].place * float4(stage->place_of("hand_r"), 1)).xyz();
            if (moves) CHECK(length(grip - hand) < 0.16f, "%s holds %s %.2f m from their hand", kind.id.c_str(), weapon_table()[size_t(weapon)].id, length(grip - hand));
            for (const float4& sole : g.feet) CHECK(abs(sole.y) < 0.001f && length(sole.xyz()) < 0.5f, "%s has a foot at %.2f %.2f", kind.id.c_str(), sole.x, sole.z);
        }
        const Instance& gun = stage->scene().instances[stage->scene().puppets[1].first_instance];
        stage->show(portrait_view(stage->head()));
        CHECK(!gun.shown, "a weapon sticks into the portrait of %s", kind.id.c_str());
        stage->show({});
        CHECK(gun.shown == moves, "%s stands %s", kind.id.c_str(), moves ? "without the weapon" : "beside a floating weapon");
        // Their gloves alone, for the small picture beside their name.
        GpuStage g;
        if (stage->show_gloves(1.24f, g)) {
            int shown = 0;
            for (const Instance& i : stage->scene().instances) shown += i.shown;
            CHECK(shown > 0 && !stage->scene().instances[stage->scene().puppets[1].first_instance].shown, "%s shows more than gloves", kind.id.c_str());
            const float2 middle = on_screen(g, {0, 1.2f, 0}, {1, 1});
            CHECK(near(middle.x, 0.5f, 0.01f) && near(middle.y, 0.5f, 0.01f), "the gloves of %s are off to a side", kind.id.c_str());
        } else {
            CHECK(kind.gloves.empty(), "%s has a name for gloves that are not there", kind.id.c_str());
        }
        CHECK(stage->head() > 1.2f && stage->head() < 1.8f, "the head of %s is %.2f m up", kind.id.c_str(), stage->head());
    }
}

// The layout has room for the feet at the bottom and for the face when the player comes closer.
void they_stand_where_the_layout_wants_them() {
    std::string error;
    const auto stage = HunterStage::load(PH_CONTENT, kinds[0], 0, {}, error);
    CHECK(stage != nullptr, "%s", error.c_str());
    if (!stage) return;
    for (const float2 size : {float2(1440, 900), float2(2560, 1080), float2(1024, 768)}) {
        const float scale = min(size.x / 1440, size.y / 900);
        const float2 middle{size.x / 2 + (704 - 720) * scale, size.y / 2};
        const Rect screen{720 - size.x / scale / 2, 450 - size.y / scale / 2, size.x / scale, size.y / scale};
        GpuStage g = stage->show(picker_view({.hunter = 0, .screen = screen}, stage->head()));
        float2 p = on_screen(g, {}, size);
        CHECK(near(p.x, middle.x, 0.5f) && near(p.y, middle.y + (846 - 450) * scale, 0.5f), "the feet are at %.0f %.0f of %.0f x %.0f", p.x, p.y, size.x, size.y);
        const float tall = p.y - on_screen(g, {0, 1.8f, 0}, size).y;
        CHECK(near(tall, 1.8f / 2.36f * 900 * scale, 1), "someone of 1.8 m is %.0f pixels tall", tall);
        g = stage->show(picker_view({.hunter = 0, .near = 1, .screen = screen}, stage->head()));
        p = on_screen(g, {0, stage->head() - 0.12f, 0}, size);
        CHECK(near(p.x, middle.x, 0.5f) && near(p.y, middle.y + (372 - 450) * scale, 0.5f), "from close by the face is at %.0f %.0f", p.x, p.y);
    }
    // Nearer things have more depth, and everything in the sun's reach is in its picture.
    const GpuStage g = stage->show({});
    const float4 front = g.view_projection * float4(0, 1, 0.5f, 1), back = g.view_projection * float4(0, 1, -0.5f, 1);
    CHECK(front.z / front.w > back.z / back.w && front.z / front.w < 1, "depth goes the wrong way");
    for (const float3 at : {float3(0, 0, 0), float3(0.5f, 1.9f, 0.3f), float3(-0.5f, 0, -0.3f)}) {
        const float3 q = (g.shadow * float4(at, 1)).xyz();
        CHECK(q.x > 0 && q.x < 1 && q.y > 0 && q.y < 1 && q.z > 0 && q.z < 1, "the sun does not see %.1f %.1f %.1f", at.x, at.y, at.z);
    }
}

// Every weapon fills the room it has, whole and with the muzzle to the right, however the light stands.
// The counter for catches lies on the side of every weapon, and its numbers read from left to right.
void counters_lie_on_every_weapon() {
    CHECK(counter_digit(482, 0) == 0 && counter_digit(482, 1) == 4 && counter_digit(482, 3) == 2 && counter_digit(23456, 0) == 9, "the numbers");
    std::string error;
    std::vector<CounterPlace> places;
    CHECK(load_counter_places(PH_CONTENT, places, error), "%s", error.c_str());
    for (int w = 0; w < int(places.size()); ++w) {
        const char* const id = weapon_table()[size_t(w)].id;
        const auto plain = weapon_on_show(PH_CONTENT, w, {}, error), counts = weapon_on_show(PH_CONTENT, w, {}, error, 482);
        CHECK(plain && counts, "%s: %s", id, error.c_str());
        if (!plain || !counts) continue;
        CHECK(counts->parts.size() == plain->parts.size() + CatchCounter::kPieces, "%s has %zu parts instead of %zu", id, counts->parts.size(), plain->parts.size());
        std::vector<float4x4> at;
        Stance::rest(counts->nodes).place(counts->nodes, at);
        const auto place = [&](const ModelPart& p) { return at[size_t(p.node)]; };
        const float4x4 middle = place(counts->parts[plain->parts.size()]);
        const float3 right = normalize(middle.c[0].xyz()), out = normalize(middle.c[2].xyz());
        std::string reads;
        for (size_t p = plain->parts.size() + 2; p < counts->parts.size(); ++p) {
            reads += counts->parts[p].name.back();
            const float along = dot(place(counts->parts[p]).c[3].xyz() - middle.c[3].xyz(), right);
            CHECK(near(along, (float(reads.size()) - 2.5f) * 0.0079f * length(middle.c[0].xyz()), 1e-4f), "%s: number %zu is %.4f along", id, reads.size(), along);
        }
        CHECK(reads == "0482", "%s shows %s", id, reads.c_str());
        // A ray from outside meets the weapon where the counter lies.
        float nearest = 1;
        const float3 from = middle.c[3].xyz() + out * 0.5f;
        for (const ModelPart& p : plain->parts)
            for (uint32_t i = 0; i + 2 < p.mesh.index_count; i += 3) {
                float3 c[3];
                for (uint32_t k = 0; k < 3; ++k) {
                    const GpuVertex& v = plain->vertices[p.mesh.base_vertex + plain->indices[p.mesh.first_index + i + k]];
                    c[k] = (at[size_t(p.node)] * float4(v.px, v.py, v.pz, 1)).xyz();
                }
                const float3 e = c[1] - c[0], f = c[2] - c[0], h = cross(out * -1.f, f);
                const float a = dot(e, h);
                if (std::fabs(a) < 1e-12f) continue;
                const float3 s = from - c[0], q = cross(s, e);
                const float u = dot(s, h) / a, v = dot(out * -1.f, q) / a;
                if (u >= 0 && v >= 0 && u + v <= 1) nearest = min(nearest, dot(f, q) / a > 0 ? dot(f, q) / a : 1.f);
            }
        CHECK(near(nearest, 0.5f, 0.002f), "%s: the counter is %.1f mm above its side", id, (nearest - 0.5f) * 1000);
    }
}

void weapons_fit_their_room() {
    std::string error;
    const auto weapons = weapon_table();
    for (int w = 0; w < int(weapons.size()); ++w) {
        const auto stage = WeaponStage::load(PH_CONTENT, w, {.id = finish_table()[size_t(w)].id, .wear = 0.2f}, error);
        CHECK(stage != nullptr, "%s: %s", weapons[size_t(w)].id, error.c_str());
        if (!stage) continue;
        CHECK(!stage->on_ground(), "%s throws a shadow on the ground", weapons[size_t(w)].id);
        Interface::OnShow on_show{.weapon = w, .screen = {0, 0, 1440, 900}, .room = {95, 87.5f, 830, 515}};
        float2 muzzle;
        for (const float light : {0.f, 130.f}) {
            on_show.light = light;
            const GpuStage g = stage->show(weapon_view(on_show, stage->size()));
            const Scene& scene = stage->scene();
            const Puppet& puppet = scene.puppets[0];
            const Model& model = *scene.models[puppet.model].model;
            float2 lo{1e9f, 1e9f}, hi{-1e9f, -1e9f};
            bool lit = true;
            for (size_t p = 0; p < model.parts.size(); ++p)
                for (uint32_t i = 0; i < model.parts[p].mesh.vertex_count; ++i) {
                    const GpuVertex& v = model.vertices[model.parts[p].mesh.base_vertex + i];
                    const float3 at = (scene.instances[puppet.first_instance + p].transform * float4(v.px, v.py, v.pz, 1)).xyz(), q = (g.shadow * float4(at, 1)).xyz();
                    const float2 s = on_screen(g, at, {1440, 900});
                    lo = {min(lo.x, s.x), min(lo.y, s.y)}, hi = {max(hi.x, s.x), max(hi.y, s.y)};
                    lit = lit && q.x > 0 && q.x < 1 && q.y > 0 && q.y < 1 && q.z > 0 && q.z < 1;
                }
            CHECK(lit, "the sun does not see all of %s", weapons[size_t(w)].id);
            const float2 middle = (lo + hi) * 0.5f, size = hi - lo;
            CHECK(near(middle.x, 510, 12) && near(middle.y, 345, 12), "%s is around %.0f %.0f", weapons[size_t(w)].id, middle.x, middle.y);
            CHECK(size.x < 830 * 1.03f && size.y < 515 * 1.03f && (size.x > 800 || size.y > 490), "%s is %.0f x %.0f points", weapons[size_t(w)].id, size.x, size.y);
            std::vector<float4x4> places;
            puppet.pose.place(model.nodes, places);
            if (const int n = model.find_node("socket-muzzle"); n >= 0) {
                const float2 at = on_screen(g, (puppet.place * places[size_t(n)]).c[3].xyz(), {1440, 900});
                CHECK(at.x > 510 + size.x * 0.4f, "%s points the wrong way", weapons[size_t(w)].id);
                CHECK(light == 0 || length(at - muzzle) < 0.1f, "moving the light moves %s", weapons[size_t(w)].id);
                muzzle = at;
            }
        }
        // From below and turned round it is still in the picture, and its muzzle points away to the left.
        on_show.turned = 150, on_show.tilted = -40;
        const GpuStage g = stage->show(weapon_view(on_show, stage->size()));
        const float2 at = on_screen(g, {0, 1, 0}, {1440, 900});
        CHECK(near(at.x, 510, 0.5f) && near(at.y, 345, 0.5f), "%s turns around another point than its middle", weapons[size_t(w)].id);
    }
}

// In the menus a weapon is held exactly as in a match: each part is where it would be on a screen as wide as the window.
void weapons_are_held_as_in_a_match() {
    std::string error;
    const auto weapons = weapon_table();
    const Interface::OnShow on_show{.weapon = 0, .in_hands = true, .screen = {0, 0, 1440, 900}, .room = {60, 116, 900, 408}};
    for (int w = 0; w < int(weapons.size()); ++w) {
        const std::string& hunter = kinds[size_t(w) % kinds.size()].id;
        const SkinChoice finish{.id = finish_table()[size_t(w)].id}, gloves = w % 2 ? glove_choice(0, 0.3f) : SkinChoice();
        const auto stage = HandsStage::load(PH_CONTENT, w, finish, gloves, hunter, error);
        const auto model = first_person_weapon(PH_CONTENT, w, finish, gloves, hunter, error);
        CHECK(stage && model, "%s: %s", weapons[size_t(w)].id, error.c_str());
        if (!stage || !model) continue;
        Scene match;
        Hands hands(match, add_model(match, model));
        CameraPose eye;
        eye.hand_field_of_view = hands.field_of_view();
        const GpuFrame frame = make_frame(match, Look(), eye, 1600, 900, 0, 1, nullptr);
        for (const float at : {0.f, 1.2f, 3.1f}) {
            if (at == 0) hands.look_over(true), stage->look_over(true);
            stage->advance(at);
            hands.update(match, eye, at);
            for (const float light : {0.f, 70.f}) {
                Interface::OnShow lit = on_show;
                lit.light = light;
                const GpuStage g = stage->show(hands_view(lit, stage->reach()));
                const Scene& scene = stage->scene();
                CHECK(scene.instances.size() == match.instances.size(), "%s has other parts", weapons[size_t(w)].id);
                int seen = 0;
                float2 window_top;
                for (size_t i = 0; i < scene.instances.size(); ++i) {
                    CHECK(scene.instances[i].shown == match.instances[i].shown, "%s shows other parts", weapons[size_t(w)].id);
                    const float3 here = scene.instances[i].transform.c[3].xyz(), there = match.instances[i].transform.c[3].xyz();
                    const float4 p = frame.hand_view_projection * float4(there, 1);
                    if (!scene.instances[i].shown || p.w < 0.1f) continue;
                    ++seen;
                    // The window cuts off some of what is above and below. That is the same for every part.
                    const float2 s = on_screen(g, here, {1440, 900});
                    const float2 wanted{60 + (p.x / p.w * 0.5f + 0.5f) * 900, (0.5f - p.y / p.w * 0.5f) * 506.25f};
                    if (seen == 1) window_top = {0, s.y - wanted.y};
                    CHECK(near(s.x, wanted.x, 1.5f) && near(s.y - wanted.y, window_top.y, 1.5f), "%s: part %zu is at %.0f %.0f, not %.0f %.0f", weapons[size_t(w)].id, i, s.x, s.y, wanted.x, wanted.y + window_top.y);
                    if (s.x < 60 || s.x > 960 || s.y < 116 || s.y > 524) continue;  // Such as an empty magazine that has been dropped.
                    const float3 q = (g.shadow * float4(here, 1)).xyz();
                    CHECK(q.x > 0 && q.x < 1 && q.y > 0 && q.y < 1 && q.z > 0 && q.z < 1, "the sun does not see part %zu of %s", i, weapons[size_t(w)].id);
                }
                CHECK(seen > 0 && window_top.y < 116 && window_top.y > 116 - 98.3f, "%s: %d parts, moved by %.0f", weapons[size_t(w)].id, seen, window_top.y);
            }
        }
    }
}

std::vector<uint8_t> evenly_lit(const char* size, uint8_t upper, uint8_t lower) {
    const std::string head = std::string("#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n") + size + "\n";
    std::vector<uint8_t> file(head.begin(), head.end());
    for (int y = 0; y < 32; ++y)
        for (int x = 0; x < 64; ++x) {
            const uint8_t v = y < 16 ? upper : lower;
            file.insert(file.end(), {v, v, v, 129});  // 128 is 1.
        }
    return file;
}

void surroundings_give_the_right_light() {
    Surroundings s;
    std::string error;
    CHECK(s.read(evenly_lit("-Y 32 +X 64", 127, 127), error), "%s", error.c_str());
    GpuStage g = {};
    const auto arriving = [&](float3 n) {
        for (size_t i = 0; i < 9; ++i) g.around[i] = s.around[i];
        return stage_around(g, n).x;
    };
    for (const float3 n : {float3(0, 1, 0), float3(0, -1, 0), float3(0.6f, 0, -0.8f)}) CHECK(near(arriving(n), 1, 0.01f), "even light arrives as %.3f", arriving(n));
    for (const auto& level : s.mirrored)
        for (const size_t i : {size_t(5), level.size() / 2, level.size() - 1}) CHECK(near(unpack_half4(level[i]).x, 1, 0.01f), "even light is reflected as %.3f", unpack_half4(level[i]).x);

    CHECK(s.read(evenly_lit("-Y 32 +X 64", 127, 0), error), "%s", error.c_str());  // Only from above.
    CHECK(arriving({0, 1, 0}) > 0.9f && arriving({0, -1, 0}) < 0.1f && near(arriving({1, 0, 0}), 0.5f, 0.03f), "light from above arrives as %.2f, %.2f and %.2f", arriving({0, 1, 0}), arriving({1, 0, 0}), arriving({0, -1, 0}));
    const float2 up = stage_place({0, 1, 0}), side = stage_place({1, 0, 0});
    CHECK(near(up.y, 0, 1e-3f) && near(side.x, 0.5f, 1e-3f) && near(side.y, 0.5f, 1e-3f), "directions are in the wrong place");

    CHECK(!s.read(evenly_lit("-Y 64 +X 64", 9, 9), error) && !s.read({}, error), "a broken picture was read");
}

struct Picker {
    Interface ui{atlas};
    SampleMatch match{ui.profile};
    int prepared = 0;
    HunterShow show{PH_CONTENT, [this](const OnStage& s, const std::atomic<bool>&, std::string&) { return ++prepared, std::make_shared<size_t>(s.scene().vertices.size()); }};

    explicit Picker(const char* model = nullptr, const char* scene = "hunters") {
        ui.hunter_kinds = kinds;
        for (HunterKind& k : ui.hunter_kinds)
            if (model && k.id == ui.profile.hunter) k.model = model;
        CHECK(match.set_scene(scene, ui, true), "there is no screen %s", scene);
        run(0.5f);
    }
    void run(float seconds) {
        for (int i = 0; i < int(std::ceil(seconds / kFrame)); ++i) {
            match.update(kFrame, {});
            ui.update(kFrame, {1440, 900}, match.menu(), match.hud());
            show.update(ui, kFrame);
        }
    }
    // Loading takes as long as it takes.
    void wait_for(int prepared_before) {
        for (int i = 0; i < 60000 && (prepared == prepared_before || ui.hunter_shown == 0); ++i) run(kFrame), std::this_thread::sleep_for(std::chrono::milliseconds(1));
    }
    void press(Key k) {
        ui.handle({.what = InputEvent::What::kPress, .key = k});
        ui.handle({.what = InputEvent::What::kRelease, .key = k});
        run(kFrame);
    }
};

void one_follows_the_other() {
    Picker p;
    p.wait_for(0);
    CHECK(p.ui.hunter_shown > 0 && p.ui.hunter_shown < 1 && p.show.now().stage, "the first one fades in, at %.2f", p.ui.hunter_shown);
    p.run(0.5f);
    CHECK(p.ui.hunter_shown == 1 && p.prepared == 1, "and is there after half a second");
    const OnStage* first = p.show.now().stage;

    p.press(Key::kRight);
    p.run(3 * kFrame);
    CHECK(p.ui.hunter_shown > 0 && p.ui.hunter_shown < 1 && p.show.now().stage == first, "the old one fades out first, now %.2f", p.ui.hunter_shown);
    p.wait_for(1);
    p.run(0.5f);
    CHECK(p.ui.hunter_shown == 1 && p.prepared == 2 && p.show.now().stage, "then the next one is there");

    // Whoever passes by quickly is never shown, and going back finds the right one.
    p.press(Key::kRight), p.press(Key::kRight), p.press(Key::kLeft), p.press(Key::kLeft);
    p.run(0.5f);
    CHECK(p.ui.hunter_shown == 1, "back to where they were, now %.2f", p.ui.hunter_shown);

    const OnStage* before = p.show.now().stage;
    p.ui.handle({.what = InputEvent::What::kPress, .key = Key::kRight});
    p.ui.update(kFrame, {1440, 900}, p.match.menu(), p.match.hud());
    p.show.settle(p.ui);
    CHECK(p.ui.hunter_shown == 1 && p.show.now().stage && p.show.now().stage != before, "a picture waits for the one that was just picked");
    p.run(kFrame);

    p.press(Key::kEscape);
    for (int i = 0; i < 10000 && (p.show.now().stage || p.ui.hunter_shown != 0); ++i) p.run(kFrame), std::this_thread::sleep_for(std::chrono::milliseconds(1));
    CHECK(!p.show.now().stage && p.ui.hunter_shown == 0, "nobody is kept once the screen is closed");
}

void a_weapon_changes_its_finish_in_place() {
    Picker p(nullptr, "loadout");
    CHECK(p.ui.on_show().weapon >= 0 && p.ui.on_show().hunter < 0, "the Loadout shows no weapon");
    p.show.settle(p.ui);
    CHECK(p.ui.hunter_shown == 1 && p.show.now().stage && !p.ui.hunter_waits, "the weapon is not there");
    // Dragging turns it, and it coasts on.
    p.ui.handle({.what = InputEvent::What::kPointer, .at = {500, 300}});
    p.run(kFrame);
    p.ui.handle({.what = InputEvent::What::kPress, .key = Key::kMouseLeft});
    p.run(kFrame);
    p.ui.handle({.what = InputEvent::What::kPointer, .at = {600, 340}});
    p.run(kFrame);
    const float turned = p.ui.on_show().turned;
    CHECK(near(turned, 45, 0.5f) && near(p.ui.on_show().tilted, 12, 0.5f), "turned by %.1f and %.1f", turned, p.ui.on_show().tilted);
    p.ui.handle({.what = InputEvent::What::kRelease, .key = Key::kMouseLeft});
    p.run(0.2f);
    CHECK(p.ui.on_show().turned > turned, "it stops dead");
    // The light goes round while L is down.
    p.ui.handle({.what = InputEvent::What::kPress, .key = Key::kL});
    p.run(0.5f);
    p.ui.handle({.what = InputEvent::What::kRelease, .key = Key::kL});
    p.run(1);
    const float light = p.ui.on_show().light;
    p.run(1);
    CHECK(light > 20 && light < 60 && near(p.ui.on_show().light, light, 0.1f), "the light is at %.1f and then %.1f", light, p.ui.on_show().light);

    // Another skin takes the place of this one without a gap, and stays as it was turned.
    const int before = p.prepared;
    const OnStage* const first = p.show.now().stage;
    const float kept = p.ui.on_show().turned;
    p.ui.handle({.what = InputEvent::What::kPointer, .at = {1306, 325}});
    p.press(Key::kMouseLeft);
    p.run(kFrame);
    CHECK(p.ui.hunter_waits, "nothing new is asked for");
    bool gap = false;
    for (int i = 0; i < 60000 && p.show.now().stage == first; ++i) p.run(kFrame), gap = gap || p.ui.hunter_shown != 1, std::this_thread::sleep_for(std::chrono::milliseconds(1));
    CHECK(p.prepared == before + 1 && !gap && !p.ui.hunter_waits && p.ui.hunter_shown == 1, "the weapon goes away while it is painted");
    CHECK(near(p.ui.on_show().turned, kept, 3), "it turned back");
    p.press(Key::kEscape);
    for (int i = 0; i < 10000 && p.show.now().stage; ++i) p.run(kFrame), std::this_thread::sleep_for(std::chrono::milliseconds(1));
    CHECK(!p.show.now().stage, "the weapon is kept once the screen is closed");
}

// Every bone and part moves as the match's own WeaponView has it, all through drawing the weapon and both inspections. In the
// middle of each, another finish takes over.
void hands_move_as_in_a_match() {
    std::string error;
    const auto weapons = weapon_table();
    for (int w = 0; w < int(weapons.size()); ++w) {
        const char* const id = weapons[size_t(w)].id;
        std::vector<std::shared_ptr<const Model>> models(weapons.size());
        models[size_t(w)] = first_person_weapon(PH_CONTENT, w, {}, {}, "marshal", error);
        auto stage = HandsStage::load(PH_CONTENT, w, {}, {}, "marshal", error), next = HandsStage::load(PH_CONTENT, w, {.id = finish_table()[0].id}, {}, "marshal", error);
        CHECK(models[size_t(w)] && stage && next, "%s: %s", id, error.c_str());
        if (!models[size_t(w)] || !stage || !next) continue;
        Scene match;
        const StandIns shapes(match);
        WeaponView view(match, shapes, models);
        Actor me;
        me.team = Team::kHunters, me.alive = true, me.motion.grounded = true;
        me.slot = uint8_t(weapons[size_t(w)].slot()), me.loadout.weapon[me.slot] = uint8_t(w), me.loaded[me.slot] = 5;
        const auto held = std::find_if(match.puppets.begin(), match.puppets.end(), [&](const Puppet& p) { return match.models[p.model].model == models[size_t(w)]; });
        CHECK(held != match.puppets.end(), "%s is not in the match", id);
        if (held == match.puppets.end()) continue;
        const auto frame = [&] {
            CameraPose eye;
            view.update(match, &me, eye, kFrame);
            stage->advance(kFrame), stage->show({});
        };
        for (int i = 0; i < 90; ++i) frame();
        for (const int what : {0, 1, 2}) {  // Drawn, turned over, opened up.
            const Event e{.what = what ? What::kInspect : What::kDraw, .detail = int16_t(w), .amount = int16_t(what == 2)};
            me.showing = what == 2;
            view.act(e, me);
            if (what) stage->look_over(what == 2);
            else stage->greet();
            const float lasts = what == 0 ? 1.5f : what == 1 ? 5.f : weapons[size_t(w)].show;
            float most = 0, when = 0;
            const auto measure = [&](int i) {
                const Stance &a = held->pose, &b = stage->scene().puppets[0].pose;
                CHECK(a.joints.size() == b.joints.size(), "%s has other bones", id);
                for (size_t n = 0; n < min(a.joints.size(), b.joints.size()); ++n) {
                    const float4x4 there = a.joints[n].matrix(), here = b.joints[n].matrix();
                    for (int c = 0; c < 4; ++c)
                        if (const float apart = length((there.c[c] - here.c[c]).xyz()); apart > most) most = apart, when = float(i) * kFrame;
                }
            };
            for (int i = 0; i < int(lasts * 60); ++i) {
                if (what && i == int(lasts * 30)) next->go_on_from(*stage), std::swap(stage, next);
                frame(), measure(i);
            }
            CHECK(most < 0.002f, "%s, move %d: a bone is off by %.3f after %.1f seconds", id, what, most, when);
        }
    }
}

void a_weapon_is_looked_over_in_the_hands() {
    Picker p(nullptr, "loadout");
    p.ui.carry(find_weapon("ak-47"));
    p.ui.profile.finish[find_weapon("ak-47")] = -1;
    CHECK(p.match.set_scene("loadout-close", p.ui, true), "no closer look");
    p.show.settle(p.ui);
    std::vector<Handled> did;
    const auto run = [&](float seconds) {
        for (float t = 0; t < seconds; t += kFrame) {
            p.run(kFrame);
            if (p.show.move().what == Handled::kNothing) continue;
            did.push_back(p.show.move().what);
            CHECK(p.show.move().weapon == find_weapon("ak-47"), "the sounds of another weapon");
        }
    };
    const auto key = [&](Key k) {
        p.ui.handle({.what = InputEvent::What::kPress, .key = k});
        p.ui.handle({.what = InputEvent::What::kRelease, .key = k});
        run(kFrame);
    };
    // It gets ready in the background. Time must not pass faster than it does in the game meanwhile, or what the hands do is
    // over before a slow machine is ready.
    const auto until_there = [&](int before) {
        for (int i = 0; i < 60000 && (p.prepared == before || p.ui.hunter_waits || p.ui.hunter_shown < 1); ++i) run(kFrame), std::this_thread::sleep_for(std::chrono::milliseconds(p.prepared == before ? 16 : 1));
    };
    const auto in = [&]() -> std::string {
        const auto* hands = dynamic_cast<const HandsStage*>(p.show.now().stage);
        return hands ? hands->hands().clip()->name : "no hands";
    };
    const auto check_did = [&](std::vector<Handled> wanted, const char* what) {
        CHECK(did == wanted, "%s: %zu things, the last is %d", what, did.size(), did.empty() ? -1 : int(did.back()));
        did.clear();
    };

    // Only what the window shows is drawn. On its own, a weapon may be anywhere.
    const auto drawn = [&](const char* what, bool window) {
        const Rect seen = p.show.now().seen, all = p.ui.on_show().screen, room = p.ui.on_show().room;
        const Rect wanted = window ? Rect{(room.x - all.x) / all.w, (room.y - all.y) / all.h, room.w / all.w, room.h / all.h} : Rect{0, 0, 1, 1};
        CHECK(near(seen.x, wanted.x, 1e-4f) && near(seen.y, wanted.y, 1e-4f) && near(seen.w, wanted.w, 1e-4f) && near(seen.h, wanted.h, 1e-4f), "%s: drawn from %.2f %.2f, %.2f by %.2f", what, seen.x, seen.y, seen.w, seen.h);
    };
    CHECK(in() == "no hands", "on its own first");
    drawn("on its own", false);
    key(Key::kH);
    until_there(1);
    drawn("in the hands", true);
    CHECK(in() == "draw", "it is taken into the hands with %s", in().c_str());
    check_did({Handled::kDrawn}, "drawn");
    run(1);
    key(Key::kF);
    run(0.8f);
    CHECK(in() == "inspect", "one press begins %s", in().c_str());
    key(Key::kF), run(0.2f), key(Key::kF), run(0.2f);
    CHECK(in() == "show", "two begin %s", in().c_str());
    key(Key::kF), run(0.1f), key(Key::kF), run(0.1f);
    check_did({Handled::kInspected, Handled::kInspected, Handled::kShown}, "nothing starts it again before it is over");

    // Another finish does not stop the hands.
    const OnStage* const first = p.show.now().stage;
    p.ui.profile.finish[find_weapon("ak-47")] = 0;
    until_there(2);
    CHECK(p.show.now().stage != first && in() == "show", "the next finish does %s", in().c_str());
    check_did({}, "the sounds go on");
    run(11);
    CHECK(static_cast<const HandsStage*>(p.show.now().stage)->hands().clip()->name.empty() || in() == "show", "it ends in %s", in().c_str());
    key(Key::kF), run(0.1f);
    check_did({Handled::kInspected}, "after the end it can begin again");
    key(Key::kH), run(0.3f);
    check_did({Handled::kPutAway}, "put away");
    until_there(3);
    CHECK(in() == "no hands", "on its own again");
    drawn("on its own again", false);

    // From there, looking it over takes it into the hands. It is not drawn first, and a second press while it loads counts.
    key(Key::kF), run(0.1f), key(Key::kF);
    until_there(4);
    CHECK(in() == "show", "straight into %s", in().c_str());
    check_did({Handled::kShown}, "only that");
    key(Key::kEscape), run(0.5f);
    check_did({Handled::kPutAway}, "leaving stops it");
}

void one_that_is_missing_is_said() {
    Picker p("nothing.glb");
    p.show.settle(p.ui);
    CHECK(p.ui.hunter_shown < 0 && !p.show.now().stage, "someone without a model is shown");
    p.press(Key::kRight);
    p.show.settle(p.ui);
    CHECK(p.ui.hunter_shown == 1 && p.show.now().stage, "but the next one is fine");
}

// Your Hunter stands in the village behind the main menu, faces you, and is never still.
void somebody_lives_behind_the_menus() {
    std::string error;
    MapFile map;
    Scene whole;
    CHECK(load_map(PH_CONTENT, MapId::kVillage, map, error) && load_map_scene(PH_CONTENT, map, whole, error), "%s", error.c_str());
    const char* const weapons[] = {"mp5", "ak-47"};
    for (int k = 0; k < 2; ++k) {
        const int weapon = find_weapon(weapons[k]);
        Scene scene;
        const auto show = MenuScene::create(PH_CONTENT, kinds[size_t(k) * 3], weapon, {}, scene, error);
        CHECK(show != nullptr, "%s", error.c_str());
        if (!show) return;
        const size_t still = scene.still_count();
        CHECK(still > 100 && still < whole.still_count() * 6 / 10, "%zu of %zu pieces of the map are there", still, whole.still_count());
        CHECK(scene.images.size() < whole.images.size() + 40 && scene.lights.size() < whole.lights.size(), "%zu pictures, %zu lamps", scene.images.size(), scene.lights.size());
        for (const Instance& i : scene.instances) CHECK(i.material < scene.materials.size() && i.mesh < scene.meshes.size() && scene.materials[i.material].colour_image <= scene.images.size(), "a piece lost its looks");

        const Puppet &body = scene.puppets[0], &held = scene.puppets[1];
        const Model &hunter = *scene.models[body.model].model, &gun = *scene.models[held.model].model;
        const auto place = [](const Puppet& p, const Model& m, const char* node) {
            std::vector<float4x4> places;
            p.pose.place(m.nodes, places);
            return p.place * places[size_t(m.find_node(node))];
        };
        // On every shape of display they stand to the right of the menu, whole, and below the party.
        for (float2 size : {float2{1440, 900}, float2{3440, 1440}, float2{1280, 960}}) {
            Interface ui{atlas};
            SampleMatch match{ui.profile};
            CHECK(match.set_scene("main", ui, true), "main");
            for (int i = 0; i < 40; ++i) ui.update(kFrame, size, match.menu(), match.hud());
            MenuShot shot = ui.menu_shot();
            shot.cut = true;
            show->update(scene, shot, 0);
            const float across = ph::tan(radians(show->camera().field_of_view * 0.5f)) * 9 / 16, points = min(size.x / 1440, size.y / 900);
            const auto seen = [&](float3 at) {  // In points of the menus.
                const float4 p = seen_from(show->camera()) * float4(at, 1);
                return float2(p.x, -p.y) / (-p.z * across) * (size.y * 0.5f / points) + float2(720, 450);
            };
            const float2 head = seen(place(body, hunter, "head").c[3].xyz()), foot = seen(place(body, hunter, "foot_l").c[3].xyz());
            CHECK(head.x > 930 && head.x < 1070 && head.y > 130 && head.y < 260, "the head is at %.0f %.0f", double(head.x), double(head.y));
            CHECK(foot.x > 900 && foot.x < 1100 && foot.y > 780 && foot.y < 890, "a foot is at %.0f %.0f", double(foot.x), double(foot.y));
        }
        // Facing the camera, with the weapon in hand, and moving all the time.
        const float3 to_camera = normalize((show->camera().position - body.place.c[3].xyz()) * float3(1, 0, 1));
        float longest_still = 0, still_for = 0;
        float3 lo(1e9f), hi(-1e9f), last;
        for (float t = 0; t < 15; t += kFrame * 4) {
            show->update(scene, {.cut = true}, kFrame * 4);
            const float4x4 chest = place(body, hunter, "spine_03"), hand = place(body, hunter, "hand_r");
            const float3 left = place(body, hunter, "upperarm_l").c[3].xyz(), right = place(body, hunter, "upperarm_r").c[3].xyz();
            CHECK(dot(normalize(cross(left - right, {0, 1, 0})), to_camera) > 0.75f, "they turn away");
            CHECK(length(place(held, gun, "socket-grip").c[3].xyz() - hand.c[3].xyz()) < 0.16f, "the weapon is not in their hand");
            const float3 now = hand.c[3].xyz();
            still_for = t > 0 && length(now - last) < 0.0002f ? still_for + kFrame * 4 : 0, longest_still = max(longest_still, still_for);
            last = now, lo = min(lo, chest.c[3].xyz()), hi = max(hi, chest.c[3].xyz());
        }
        CHECK(longest_still < 0.5f && length(hi - lo) > 0.04f, "still for %.1f s, and the chest moves %.0f mm", double(longest_still), double(length(hi - lo) * 1000));
        printf("The place behind the menus: %zu of %zu pieces, %zu of %zu triangles, %zu pictures\n", still, whole.still_count(), scene.indices.size() / 3, whole.indices.size() / 3, scene.images.size());
    }
}

}  // namespace

// Loading the models takes a while, so that parts can run side by side: "hunters", "weapons" and "hands". Without a name,
// all of them.
int main(int argc, char** argv) {
    const auto part = [&](const char* name) { return argc < 2 || std::string_view(argv[1]) == name; };
    std::ifstream file(PH_UI_ATLAS, std::ios::binary);
    static const std::vector<char> bytes((std::istreambuf_iterator<char>(file)), {});
    std::string error;
    CHECK(atlas.read(reinterpret_cast<const uint8_t*>(bytes.data()), bytes.size(), error), "%s", error.c_str());
    kinds = load_hunter_kinds(PH_CONTENT, error);
    CHECK(!kinds.empty(), "%s", error.c_str());
    if (failures) return report();
    if (part("hunters")) {
        surroundings_give_the_right_light();
        every_hunter_holds_every_weapon();
        they_stand_where_the_layout_wants_them();
        somebody_lives_behind_the_menus();
        one_follows_the_other();
        one_that_is_missing_is_said();
    }
    if (part("weapons")) {
        counters_lie_on_every_weapon();
        weapons_fit_their_room();
        a_weapon_changes_its_finish_in_place();
        weapons_are_held_as_in_a_match();
    }
    if (part("hands")) {
        hands_move_as_in_a_match();
        a_weapon_is_looked_over_in_the_hands();
    }
    return report();
}
