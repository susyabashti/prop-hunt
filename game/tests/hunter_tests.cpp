// Checks on the large Hunter of the screen for choosing one. Run with: ctest --test-dir build -R hunters
#include <chrono>
#include <cmath>
#include <fstream>
#include <iterator>
#include <thread>

#include "check.h"
#include "play/hunter_stage.h"
#include "render/pack.h"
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
    HunterShow show{PH_CONTENT, [this](const HunterStage& s, const std::atomic<bool>&, std::string&) { return ++prepared, std::make_shared<size_t>(s.scene().vertices.size()); }};

    explicit Picker(const char* model = nullptr) {
        ui.hunter_kinds = kinds;
        for (HunterKind& k : ui.hunter_kinds)
            if (model && k.id == ui.profile.hunter) k.model = model;
        CHECK(match.set_scene("hunters", ui, true), "no screen for choosing a Hunter");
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
    const HunterStage* first = p.show.now().stage;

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

    const HunterStage* before = p.show.now().stage;
    p.ui.handle({.what = InputEvent::What::kPress, .key = Key::kRight});
    p.ui.update(kFrame, {1440, 900}, p.match.menu(), p.match.hud());
    p.show.settle(p.ui);
    CHECK(p.ui.hunter_shown == 1 && p.show.now().stage && p.show.now().stage != before, "a picture waits for the one that was just picked");
    p.run(kFrame);

    p.press(Key::kEscape);
    for (int i = 0; i < 10000 && (p.show.now().stage || p.ui.hunter_shown != 0); ++i) p.run(kFrame), std::this_thread::sleep_for(std::chrono::milliseconds(1));
    CHECK(!p.show.now().stage && p.ui.hunter_shown == 0, "nobody is kept once the screen is closed");
}

void one_that_is_missing_is_said() {
    Picker p("nothing.glb");
    p.show.settle(p.ui);
    CHECK(p.ui.hunter_shown < 0 && !p.show.now().stage, "someone without a model is shown");
    p.press(Key::kRight);
    p.show.settle(p.ui);
    CHECK(p.ui.hunter_shown == 1 && p.show.now().stage, "but the next one is fine");
}

}  // namespace

int main() {
    std::ifstream file(PH_UI_ATLAS, std::ios::binary);
    static const std::vector<char> bytes((std::istreambuf_iterator<char>(file)), {});
    std::string error;
    CHECK(atlas.read(reinterpret_cast<const uint8_t*>(bytes.data()), bytes.size(), error), "%s", error.c_str());
    kinds = load_hunter_kinds(PH_CONTENT, error);
    CHECK(!kinds.empty(), "%s", error.c_str());
    if (failures) return report();
    surroundings_give_the_right_light();
    every_hunter_holds_every_weapon();
    they_stand_where_the_layout_wants_them();
    one_follows_the_other();
    one_that_is_missing_is_said();
    return report();
}
