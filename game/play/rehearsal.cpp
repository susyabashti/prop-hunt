#include "play/rehearsal.h"

namespace ph {
namespace {

constexpr double kFrame = 1.0 / 120;

struct Performer {
    Session& session;
    Scene& scene;
    MatchScene& show;
    const OnFrame& on_frame;
    const ShownInFull& in_full;
    FrameInput input;
    double owed = 0;

    void frame(const char* picture = nullptr) {
        owed += kFrame * kStepsPerSecond;
        for (; owed >= 1; owed -= 1) session.hosted()->step();
        session.advance(kFrame, input);
        input.pressed = 0;
        input.choose = input.next_weapon = 0;
        input.turn = {};
        if (!session.has_picture()) return;
        show.update(scene, session, float(kFrame), in_full);
        scene.daylight.advance(float(kFrame));
        on_frame(session, picture);
    }
    // Goes on for a while, and names the last frame.
    void go_on(float seconds, const char* picture = nullptr) {
        const int frames = int(seconds / float(kFrame) + 0.5f);
        for (int i = 0; i < frames; ++i) frame(i + 1 == frames ? picture : nullptr);
    }
    void press(uint16_t button, float seconds, const char* picture = nullptr) {
        input.pressed = button;
        go_on(seconds, picture);
    }
    template <class Done>
    bool until(float seconds, const Done& done) {
        for (float t = 0; t < seconds; t += float(kFrame)) {
            if (done()) return true;
            frame();
        }
        return done();
    }
    // Holds the trigger until the next shot goes off, and names the frame after it, while the muzzle still burns.
    void shoot(const char* picture) {
        const auto loaded = [&] { return session.hud().hunter.slots[size_t(session.hud().hunter.held)].loaded; };
        const int before = loaded();
        input.held = kFire;
        until(0.5f, [&] { return loaded() < before; });
        frame(picture);
    }
    void look_at(float3 there) {
        const float3 d = there - session.camera().at;
        input.turn = {wrap_angle(std::atan2(-d.x, -d.z) - session.camera().yaw), std::atan2(d.y, length(float2(d.x, d.z))) - session.camera().pitch};
    }
};

void hunt(Performer& p) {
    const HudState& hud = p.session.hud();
    p.until(40, [&] { return hud.stage == Stage::kHunt; });
    p.go_on(1, "ready");
    p.input.held = kAim;
    p.go_on(0.5f, "aiming");
    p.input.held = 0;
    p.go_on(0.4f);
    p.input.held = kFire;
    p.go_on(0.25f);
    p.shoot("firing");
    p.go_on(0.3f);
    p.input.held = 0;
    p.go_on(0.1f, "fired");
    p.press(kReload, 0.8f, "reloading");
    p.go_on(2.2f);
    p.input.held = kSprint;
    p.input.move = {0, 1};
    p.go_on(0.8f, "running");
    p.press(kSlide, 0.35f, "sliding");
    p.go_on(0.4f);
    p.go_on(0.3f, "getting-up");
    p.input.held = 0;
    p.input.move = {};
    p.go_on(0.5f);
    p.press(kInspect, 1, "inspecting");
    p.go_on(3.5f);
    p.input.next_weapon = 1;
    p.go_on(1, "sidearm");
    p.shoot("sidearm-firing");
    p.input.held = 0;
    p.go_on(0.6f);
    p.input.next_weapon = 1;
    p.go_on(1, "melee");
    p.input.held = kFire;
    p.go_on(0.12f, "swinging");
    p.input.held = 0;
    p.go_on(0.8f);
    p.input.choose = 1;
    p.go_on(0.8f);
    // Once around, and shoot at whatever is there.
    static const char* const names[] = {"around-1", "around-2", "around-3", "around-4", "around-5", "around-6", "around-7", "around-8"};
    for (const char* name : names) {
        for (int i = 0; i < 48; ++i) {
            p.input.turn = {2 * kPi / 8 / 48, 0};
            p.input.move = {0, 0.6f};
            p.input.held = i < 20 ? kFire : 0;
            p.frame(i == 47 ? name : nullptr);
        }
    }
    p.input = {};
}

void hide(Performer& p) {
    const HudState& hud = p.session.hud();
    p.input.choose = 1;
    p.go_on(0.5f, "first-form");
    p.input.move = {0, 1};
    p.go_on(1);
    p.press(kJump, 0.17f, "jumping");
    p.go_on(0.8f);
    p.input.move = {};
    p.press(kDecoy, 0.4f);
    p.input.move = {0.4f, -1};
    p.go_on(0.6f, "decoy");
    p.input.move = {};
    p.press(kChange, 0.07f, "changing");
    p.go_on(0.6f, "changed");
    p.press(kLock, 0.6f, "locked");
    p.until(40, [&] { return hud.stage == Stage::kHunt; });
    // Watch the Hunters come.
    static const char* const names[] = {"hunt-1", "hunt-2", "hunt-3", "hunt-4", "hunt-5", "hunt-6"};
    for (const char* name : names) {
        for (int i = 0; i < 480 && hud.stage == Stage::kHunt; ++i) {
            float nearest = 1e9f;
            float3 there;
            for (const Client::Figure& h : p.session.hunters()) {
                const float away = length(h.position - p.session.camera().at);
                if (away < nearest) nearest = away, there = h.position + float3(0, 1.1f, 0);
            }
            if (nearest < 1e9f && hud.alive) p.look_at(there);
            p.frame(i == 479 ? name : nullptr);
        }
    }
    p.press(kFlash, 0.1f, "flash");
}

}  // namespace

bool rehearse(const std::string& content, MapId map, Team team, Scene& scene, MatchScene& show, const OnFrame& on_frame, std::string& error, const ShownInFull& in_full) {
    MatchSetup setup;
    setup.content = content;
    setup.map = map;
    setup.seed = 7;
    const std::unique_ptr<Session> session = Session::practice({}, setup);
    if (session->state() == Session::State::kOver) {
        error = session->problem();
        return false;
    }
    session->hosted()->stop_clock();
    Performer p{*session, scene, show, on_frame, in_full, {}};
    if (!p.until(3, [&] { return session->has_picture(); })) {
        error = "The match never opened";
        return false;
    }
    session->take_side(team == Team::kProps ? 1 : 0);
    if (!p.until(10, [&] { return session->hud().stage == Stage::kHiding; }) || session->hud().team != team) {
        error = "The first round did not begin as asked";
        return false;
    }
    p.go_on(0.3f);
    if (team == Team::kHunters) hunt(p);
    else hide(p);
    return true;
}

}  // namespace ph
