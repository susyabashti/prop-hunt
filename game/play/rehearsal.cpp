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

// --- Being caught ---

// What every match of the film has in common, so that it can be played twice: to see when it happens, and to film it.
struct Hideout {
    std::unique_ptr<Session> session;
    FrameInput input;
    double owed = 0;
    int frame = 0, hidden = 0;

    Hideout(const std::string& content, const CatchFilm& film, uint32_t seed) {
        MatchSetup setup;
        setup.content = content;
        setup.map = film.map;
        setup.seed = seed;
        setup.bot_skill = 0.7f;
        PlayerCard card;
        card.name = "Ada";
        card.outfit = film.outfit;
        session = Session::practice(card, setup);
        if (session->state() == Session::State::kOver) return;
        session->hosted()->stop_clock();
    }
    void advance() {
        const HudState& hud = session->hud();
        input = {};
        if (session->state() == Session::State::kPlaying && hud.stage == Stage::kWaiting) {
            session->take_side(1);
            // The computer's Hunters all look different.
            static const Outfit looks[] = {look("harbormaster", "kraken-gloves", "krakens-toll"), look("nonna", "sapphire-gloves", "sundown-fade"), look("tinker", "shard-gloves", "plaza-tile"),
                                           look("detective", "maestro-gloves", "ruby"), look("strongman", "quench-gloves", "lantern-dragon"), look("lookout", "scarab-gloves", "sea-opal")};
            static const uint8_t guns[] = {uint8_t(find_weapon("ak-47")), uint8_t(find_weapon("m4a1-s")), uint8_t(find_weapon("mp5"))};
            Server& server = session->hosted()->server();
            for (int i = 0; i < kMaxPlayers; ++i) {
                if (i == session->my_number()) continue;
                server.dress(i, looks[size_t(i) % std::size(looks)]);
                server.match().players()[size_t(i)].loadout.weapon[0] = guns[size_t(i) % std::size(guns)];
            }
        }
        // Not far from where the round begins, locked in place.
        if (hud.stage == Stage::kHiding) {
            ++hidden;
            if (hidden == 60) input.choose = 1;
            if (hidden > 120 && hidden < 420) input.move = {0.25f, 1};
            if (hidden == 480) input.pressed = kLock;
        }
        owed += kFrame * kStepsPerSecond;
        for (; owed >= 1; owed -= 1) session->hosted()->step();
        session->advance(kFrame, input);
        ++frame;
    }

private:
    static Outfit look(const char* hunter, const char* gloves, const char* finish) {
        Outfit o;
        o.hunter = hunter;
        o.gloves.id = gloves;
        for (SkinChoice& s : o.weapons) s.id = finish;
        return o;
    }
};

// When it happens, in frames. False if this match does not show both.
struct CatchTimes {
    int caught = 0, back = 0, over = 0, results = 0;
};
bool find_catches(const std::string& content, const CatchFilm& film, uint32_t seed, CatchTimes& t) {
    Hideout h(content, film, seed);
    const HudState& hud = h.session->hud();
    const auto limit = [&](int seconds) { return h.frame + seconds * 120; };
    for (const int end = limit(60); hud.stage != Stage::kHunt; h.advance())
        if (h.frame > end || h.session->state() == Session::State::kOver || (hud.stage == Stage::kHiding && hud.team != Team::kProps)) return false;
    const int begun = h.frame;
    for (; hud.alive; h.advance())
        if (hud.stage == Stage::kRoundOver) return false;
    t.caught = h.frame;
    if (t.caught < begun + 8 * 120) return false;  // They need a moment to get there.
    for (; !h.session->replaying(); h.advance())
        if (h.frame > t.caught + 3 * 120) return false;
    for (; h.session->replaying(); h.advance()) {}
    t.back = h.frame;
    for (; hud.stage != Stage::kRoundOver; h.advance()) {}
    t.over = h.frame;
    if (t.over < t.back + 120 || hud.round_end.found_by.empty()) return false;
    for (; hud.results_age < 0; h.advance()) {}
    t.results = h.frame;
    return t.results > t.over + 6 * 120;
}

}  // namespace

bool film_catches(const std::string& content, const CatchFilm& film, Scene& scene, MatchScene& show, const OnFrame& on_frame, std::string& error, const ShownInFull& in_full) {
    CatchTimes t;
    uint32_t seed = film.seed;
    if (seed ? !find_catches(content, film, seed, t) : ![&] {
            for (seed = 1; seed < 60; ++seed)
                if (find_catches(content, film, seed, t)) return true;
            return false;
        }())
        return error = "Nobody was caught as the film needs it", false;
    Hideout h(content, film, seed);
    int filmed = 0;
    for (; h.frame < t.results + 3 * 120;) {
        h.advance();
        if (!h.session->has_picture()) continue;
        show.update(scene, *h.session, float(kFrame), in_full);
        scene.daylight.advance(float(kFrame));
        const char* name = h.frame > t.caught - 2 * 120 && h.frame < t.back + 1.5 * 120 ? "caught" : h.frame > t.over - 60 ? "last-catch" : nullptr;
        on_frame(*h.session, name && filmed++ % film.every == 0 ? name : nullptr);
    }
    return true;
}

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
