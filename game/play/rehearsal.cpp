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
    // Turns to where there is the most room to run.
    void face_open_ground(float seconds) {
        float best = 0, turn = 0;
        for (int k = 0; k < 16; ++k) {
            const float off = wrap_angle(float(k) * kPi / 8);
            float room = 0;
            for (float above : {0.12f, 0.35f}) {  // Over low things too.
                SweepHit hit;
                const Pose from{session.me().motion.position + float3(0, above, 0), {}};
                room = max(room, session.solids().sweep(hunter_shape(), from, look_towards(session.camera().yaw + off, 0) * 14.f, {}, hit) ? hit.distance : 14.f);
            }
            if (room > best + 0.5f) best = room, turn = off;
        }
        const int frames = int(seconds / float(kFrame) + 0.5f);
        for (int i = 0; i < frames; ++i) input.turn = float2(turn / float(frames), 0), frame();
    }
    void look_at(float3 there) {
        const float3 d = there - session.camera().at;
        input.turn = {wrap_angle(std::atan2(-d.x, -d.z) - session.camera().yaw), std::atan2(d.y, length(float2(d.x, d.z))) - session.camera().pitch};
    }
    // The same for a Prop, whose camera swings round behind it. Seen from the camera, a Hunter beside the Prop would be on
    // the other side after each turn, and the view would flip in every frame. And no hand turns faster than this.
    void look_past_myself(float3 there) {
        constexpr float kFlick = 2 * kPi * float(kFrame);  // Once around in a second.
        const float3 d = there - (session.me().motion.position + float3(0, 1, 0));
        const float2 wanted = {wrap_angle(std::atan2(-d.x, -d.z) - session.camera().yaw), std::atan2(d.y, length(float2(d.x, d.z))) - session.camera().pitch};
        input.turn = {clamp(wanted.x, -kFlick, kFlick), clamp(wanted.y, -kFlick, kFlick)};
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
    p.face_open_ground(0.5f);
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
                const float away = length(h.position - p.session.me().motion.position);
                if (away < nearest) nearest = away, there = h.position + float3(0, 1.1f, 0);
            }
            if (nearest < 1e9f && hud.alive) p.look_past_myself(there);
            p.frame(i == 479 ? name : nullptr);
        }
    }
    p.press(kFlash, 0.1f, "flash");
}

// --- Films ---

constexpr float kRunUp = 1.1f;                   // Seconds until the slide.
constexpr float kAside = 3.5f;                   // From the Hunter to the camera.
constexpr float kRunsIn = 3.5f;                  // Metres to the edge of a pool.

struct Lane {
    float3 from, way, side;       // Along the ground, and towards the camera.
    float yaw = 0;
};

// Somewhere flat and open, with room for the camera on one side.
bool find_lane(const Solids& solids, const Map& map, float long_enough, Lane& best) {
    float most = -1;
    Skip skip;
    skip.all_bodies = true;  // They can be cleared away.
    std::vector<float3> starts;
    for (const auto* spawns : {&map.hunter_spawns, &map.prop_spawns})
        for (const Spawn& s : *spawns) starts.push_back(s.at);
    for (const LooseSpot& s : map.spots) starts.push_back(s.at);
    // And around each of these.
    for (size_t i = 0, all = starts.size(); i < all; ++i)
        for (int k = 0; k < 8; ++k) starts.push_back(starts[i] + look_towards(float(k) * kPi / 4, 0) * 2);
    for (float3 start : starts) {
        for (int k = 0; k < 24; ++k) {
            Lane t;
            t.yaw = float(k) * kPi / 12;
            t.way = look_towards(t.yaw, 0);
            t.from = start;
            SweepHit hit;
            RayHit ground;
            const Pose raised{start + float3(0, 0.1f, 0), {}};
            if (!solids.fits(hunter_shape(), raised, skip) || solids.sweep(hunter_shape(), raised, t.way * long_enough, skip, hit)) continue;
            bool flat = true;
            for (float along = 0; flat && along <= long_enough; along += 0.5f)
                flat = solids.ray(t.from + t.way * along + float3(0, 0.5f, 0), {0, -1, 0}, 0.8f, skip, ground) && abs(ground.point.y - start.y) < 0.06f;
            if (!flat) continue;
            for (float turn : {1.f, -1.f}) {
                t.side = float3(-t.way.z, 0, t.way.x) * turn;
                float open = 0;
                for (float along = 1; along <= long_enough; along += 0.25f)
                    for (float height : {0.3f, 1.0f, 1.7f}) open += solids.clear(t.from + t.way * along + float3(0, height, 0), t.side, kAside + 0.4f, skip);
                if (open > most) most = open, best = t;
            }
        }
    }
    return most >= 0;
}

// From a deck into the deepest pool, along the longest way over it, with the camera above the water.
bool find_pool(const Solids& solids, const Map& map, Lane& best) {
    float most = 0;
    Skip skip;
    skip.all_bodies = true;
    for (const Water& w : map.waters) {
        const float3 size = w.hi - w.lo;
        for (int k = 0; k < 4 && size.y > 2; ++k) {
            Lane t;
            t.yaw = float(k) * kPi / 2;
            t.way = look_towards(t.yaw, 0);
            const bool across = abs(t.way.x) > 0.5f;
            const float far = across ? size.x : size.z, wide = across ? size.z : size.x;
            if (far * min(wide, 8.f) <= most) continue;
            const float3 middle((w.lo.x + w.hi.x) / 2, w.hi.y, (w.lo.z + w.hi.z) / 2);
            t.side = float3(-t.way.z, 0, t.way.x);
            t.from = middle - t.way * (far / 2 + kRunsIn);
            bool good = true;
            for (float m = 0; m < kRunsIn && good; m += 0.5f) {
                RayHit hit;
                const float3 at = t.from + t.way * m + float3(0, 2, 0);
                good = solids.ray(at, {0, -1, 0}, 3, skip, hit) && hit.point.y > w.hi.y && hit.point.y < w.hi.y + 0.6f && solids.clear(at, t.side, kAside, skip);
                if (m == 0) t.from.y = hit.point.y;
            }
            if (good) best = t, most = far * min(wide, 8.f);
        }
    }
    return most > 0;
}

// Metres of open ground that a film takes.
float lane_for(const std::string& moves) { return moves == "slide-crouch" ? 20 : moves == "slide-kneel" ? 17.5f : 16.5f; }

constexpr float kReloads = 2.2f;  // Seconds into a film about that.
constexpr float kLooksAtIt = 0.6f;

// Seconds that it lasts.
float length_of(const std::string& moves) {
    if (moves == "crouch") return 8.4f;
    if (moves == "crouch-walk") return 6.6f;
    if (moves == "slide-crouch") return 4.4f;
    if (moves == "swim") return 8.6f;
    if (moves == "slide-kneel") return 5.4f;
    if (moves == "reload-look") return 6.8f;
    return 3.3f;
}
// As Actor::reload_style.
int reload_of(const std::string& moves) {
    for (int style = 1; style < kReloadStyles; ++style)
        if (moves.starts_with(kReloadClips[style])) return style;
    return 0;
}
float length_of(const Film& film) {
    if (film.moves == "inspect") return kLooksAtIt + 4.6f;
    if (film.moves == "show") return kLooksAtIt + weapon_table()[size_t(film.weapon)].show + 0.8f;
    if (!film.moves.starts_with("reload") || film.moves == "reload-look") return length_of(film.moves);
    const Weapon& w = weapon_table()[size_t(film.weapon)];
    const bool fast = reload_of(film.moves) > 0, empty = film.moves.ends_with("-empty");
    float takes = empty ? (fast ? w.fast_reload_empty : w.reload_empty) : fast ? w.fast_reload : w.reload;
    if (w.one_at_a_time) takes += (fast ? w.fast_reload_start : w.reload_start) + float(empty ? w.magazine - 1 : 1) * (fast ? w.fast_reload : w.reload);
    return kReloads + takes + 1.1f;
}

// What the Hunter does at one moment.
struct Cue {
    uint16_t held = 0;
    float2 move;         // To their right, and ahead.
    float turned = 0;    // Where they look, to the left of the way.
    float down = 0;      // And towards the ground. Only for your own eyes.
};

// This long after the beginning.
Cue cue(const std::string& moves, float seconds) {
    Cue c;
    const auto during = [&](float from, float to) { return seconds > from && seconds < to; };
    const auto tap = [&](float at, uint16_t button) { if (during(at, at + 0.05f)) c.held |= button; };
    const auto run = [&](float from, float to) { if (during(from, to)) c.held |= kSprint, c.move = {0, 1}; };
    if (moves == "crouch") {  // Down on one knee, two bursts, a reload, a look to either side, and up again.
        tap(0.5f, kSlide), tap(7.4f, kSlide);
        if (during(1.4f, 3.2f)) c.held |= kAim;
        if (during(1.9f, 2.1f) || during(2.5f, 2.8f)) c.held |= kFire;
        tap(3.4f, kReload);
        c.turned = radians(55) * (smoothstep(5.8f, 6.1f, seconds) - smoothstep(6.5f, 6.9f, seconds));
        return c;
    }
    if (moves == "crouch-walk") {  // Along the same line, but looking ahead, to one side, back and to the other side.
        tap(0.1f, kSlide);
        c.turned = 0.5f * kPi * (smoothstep(1.9f, 2.2f, seconds) + smoothstep(3.4f, 3.7f, seconds) + smoothstep(4.9f, 5.2f, seconds));
        if (during(0.5f, 6.2f)) c.move = {ph::sin(c.turned), ph::cos(c.turned)};
        if (during(2.4f, 3.3f)) c.held |= kAim;
        return c;
    }
    if (moves == "swim") {  // Jumps in, swims on, treads water and shoots, dives, comes up and climbs out.
        run(0.1f, 1.1f), tap(0.62f, kJump);
        if (during(1.1f, 2.1f) || during(4.4f, 5.6f) || during(6.2f, 8.4f)) c.move = {0, 1};
        if (during(2.9f, 4.0f)) c.held |= kAim;
        if (during(3.3f, 3.6f)) c.held |= kFire;
        if (during(4.3f, 5.6f)) c.held |= kSlide;
        if (during(6.8f, 8.4f)) c.held |= kJump;
        return c;
    }
    if (moves.starts_with("reload")) {  // Two shots, and then a new magazine, or shells.
        if (during(0.1f, 1.6f)) c.held |= kAim;
        tap(0.4f, kFire), tap(1.3f, kFire), tap(kReloads, kReload);
        if (moves == "reload-look") c.down = radians(80) * smoothstep(1.5f, 2.1f, seconds) + radians(3) * smoothstep(5.2f, 5.6f, seconds);  // At the old magazine.
        return c;
    }
    if (moves == "inspect" || moves == "show") {  // The second press opens the weapon up.
        tap(kLooksAtIt, kInspect);
        if (moves == "show") tap(kLooksAtIt + 0.2f, kInspect);
        return c;
    }
    const float whole = length_of(moves);
    if (moves == "slide-crouch") {  // Walks on crouched, and then runs again.
        run(0.15f, kRunUp + 0.4f), run(whole - 0.8f, whole);
        if (during(kRunUp + 0.4f, whole - 0.8f)) c.move = {0, 1};
    } else if (moves == "slide-kneel") {  // Stays there on one knee and shoots, and then runs again.
        run(0.15f, kRunUp + 0.4f), run(whole - 1, whole);
        if (during(kRunUp + 1, kRunUp + 2.4f)) c.held |= kAim;
        if (during(kRunUp + 1.5f, kRunUp + 1.8f)) c.held |= kFire;
    } else {
        run(0.15f, whole - 0.45f);
    }
    if (moves == "run") return c;
    tap(kRunUp, kSlide);
    if (moves == "slide-shoot" && during(kRunUp + 0.2f, kRunUp + 0.8f)) c.held |= kAim | (seconds > kRunUp + 0.35f ? kFire : 0);
    if (moves == "slide-jump") tap(kRunUp + 0.45f, kJump);
    return c;
}

CameraPose filmed_from(const std::string& from, const Lane& t, float metres, float3 hunter) {
    const float3 ahead = t.way * 0.35f, chest(0, 0.85f, 0);
    float3 eye = hunter + ahead + t.side * kAside + float3(0, 1.0f, 0), target = hunter + ahead + chest;
    if (from == "front") eye = hunter + t.way * 3.6f + t.side * 0.9f + float3(0, 1.1f, 0);
    if (from == "behind") eye = hunter - t.way * 2.9f + t.side * 0.8f + float3(0, 1.6f, 0);
    if (from == "still") eye = t.from + t.way * (0.6f * metres) + t.side * kAside + float3(0, 1.2f, 0);
    const float3 look = normalize(target - eye);
    return {.position = eye, .yaw = atan2(-look.x, -look.z), .pitch = atan2(look.y, length(float2(look.x, look.z))), .field_of_view = 62};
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

bool shoot_film(const std::string& content, const Film& film, Scene& scene, MatchScene& show, const OnFrame& on_frame, std::string& error, const ShownInFull& in_full) {
    MatchSetup setup;
    setup.content = content;
    setup.map = film.map;
    setup.seed = 7;
    PlayerCard card;
    card.outfit = film.outfit;
    const int slot = int(weapon_table()[size_t(film.weapon)].slot());
    card.loadout.weapon[slot] = uint8_t(film.weapon);
    const std::unique_ptr<Session> session = Session::practice(card, setup);
    if (session->state() == Session::State::kOver) return error = session->problem(), false;
    session->hosted()->stop_clock();
    show.sprint_like(film.sprint);
    Performer p{*session, scene, show, on_frame, in_full, {}};
    if (!p.until(3, [&] { return session->has_picture(); })) return error = "The match never opened", false;
    const bool own_eyes = film.from == "eyes";
    session->take_side(own_eyes ? 0 : 1);

    // The computer's Hunters wait. One of them is the star, unless that is you.
    Server& server = session->hosted()->server();
    Match& match = server.match();
    int star = -1;
    float filmed = -1;            // Seconds since it began.
    Lane lane;
    server.direct([&](const Match& m, int player, Input& in) {
        const Actor& a = m.players()[size_t(player)].actor;
        if (a.team != Team::kHunters) return false;
        in.set_look(a.yaw, 0);
        if (player != star) return true;
        in.set_look(lane.yaw, 0);
        if (filmed < 0) return in.choice = uint8_t(slot + 1), true;
        const Cue now = cue(film.moves, filmed);
        in.buttons = now.held;
        in.set_move(now.move);
        in.set_look(lane.yaw + now.turned, 0);
        return true;
    });
    if (!p.until(45, [&] { return session->hud().stage == Stage::kHunt; })) return error = "The hunt never began", false;
    const float metres = lane_for(film.moves);
    if (film.moves == "swim") {
        if (!find_pool(match.solids(), match.map(), lane)) return error = "There is no pool on this map", false;
    } else if (!find_lane(match.solids(), match.map(), metres, lane)) return error = "There is no room to run on this map", false;
    for (int i = 0; i < kMaxPlayers && star < 0; ++i)
        if (match.players()[size_t(i)].present && match.players()[size_t(i)].actor.team == Team::kHunters && match.players()[size_t(i)].bot != own_eyes) star = i;
    if (star < 0) return error = "There is no Hunter", false;
    server.dress(star, film.outfit);
    for (float aside : {0.f, 0.5f * kAside, kAside}) match.clear_path(lane.from + lane.side * aside, lane.from + lane.side * aside + lane.way * metres, 0.95f);
    Player& player = match.players()[size_t(star)];
    Actor& hunter = player.actor;
    player.loadout.weapon[slot] = uint8_t(film.weapon);
    give_weapons(hunter, player.loadout);
    if (film.moves.starts_with("reload") && film.moves.ends_with("-empty")) hunter.loaded[slot] = 2;
    hunter.motion = {};
    hunter.motion.position = lane.from + float3(0, 0.03f, 0);
    hunter.yaw = lane.yaw;

    const auto place = [&] {
        for (const Client::Figure& f : session->hunters())
            if (int(f.player) == star) show.look_from = filmed_from(film.from, lane, metres, f.position);
    };
    const int style = reload_of(film.moves);
    const auto frame = [&](const char* name) {
        // In a fight or not, and with such reloads behind them that the right one comes next.
        hunter.fight = style > 0;
        for (int before = 0; style > 0 && before < 256 && next_fast_reload(hunter) != style; ++before) hunter.fast_reloads = uint8_t(before);
        if (own_eyes) {
            const Cue now = filmed >= 0 ? cue(film.moves, filmed) : Cue();
            p.input.held = now.held;
            p.input.move = now.move;
            p.input.turn = float2(wrap_angle(lane.yaw + now.turned - session->camera().yaw), filmed < 0 || film.moves == "reload-look" ? -now.down - session->camera().pitch : 0.f);
            if (filmed < 0 && session->me().slot != slot) p.input.choose = slot + 1;
        } else {
            place();
        }
        p.frame(name);
    };
    for (int i = 0; i < 240; ++i) frame(nullptr);  // The weapon comes up, and the dust settles.
    const int frames = int(length_of(film) / float(kFrame));
    for (int i = 0; i < frames; ++i) {
        filmed = float(double(i) * kFrame);
        frame(i % film.every == 0 ? "film" : nullptr);
    }
    show.sprint_like(Sprint::kEither);
    show.look_from.reset();
    server.direct({});
    return true;
}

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
