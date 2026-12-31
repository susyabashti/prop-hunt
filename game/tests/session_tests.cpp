// Plays through the same door as the app. Run with: ctest --test-dir build
#include <chrono>

#include "check.h"
#include "play/aim_help.h"
#include "play/session.h"

using namespace ph;

namespace {

// Runs the server by hand, one step for each 120th of a second pair of frames, so tests take no real time.
struct Play {
    std::unique_ptr<Session> session;
    std::vector<Event> heard;
    FrameInput in;

    explicit Play(std::unique_ptr<Session> s) : session(std::move(s)) {
        if (session->hosted()) session->hosted()->stop_clock();
    }
    void frame(int n = 1) {
        for (int i = 0; i < n; ++i) {
            if (session->hosted() && ++frames % 2) session->hosted()->step();
            session->advance(1.0 / 120, in);
            in.pressed = 0;
            in.choose = in.next_weapon = 0;
            in.turn = {};
            heard.insert(heard.end(), session->events().begin(), session->events().end());
        }
    }
    template <class Until>
    bool wait(int seconds, Until&& until) {
        for (int i = 0; i < seconds * 120; ++i) {
            if (until()) return true;
            frame();
        }
        return until();
    }
    Match& match() { return session->hosted()->server().match(); }
    int frames = 0;
};

MatchSetup setup(uint64_t seed) {
    MatchSetup s;
    s.seed = seed;
    return s;
}

void practice(Team side) {
    PlayerCard card;
    card.name = "Ada";
    card.skins[0].finish = "candy-chrome";
    // The seed decides who starts as what, so try a few.
    bool played = false;
    for (uint64_t seed = 1; seed < 12 && !played; ++seed) {
        Play p(Session::practice(card, setup(seed)));
        const HudState& hud = p.session->hud();
        CHECK(p.wait(3, [&] { return p.session->state() == Session::State::kPlaying && hud.players.size() == 8; }), "the match never opened");
        CHECK(hud.stage == Stage::kWaiting && !hud.in_match, "it should start in the lobby");
        p.session->take_side(int(seed & 1));
        CHECK(p.wait(8, [&] { return hud.stage == Stage::kHiding; }), "the first round never began");
        p.frame(30);
        if (hud.team != side) continue;
        played = true;
        int you = 0;
        for (const HudPlayer& q : hud.players) you += q.you && q.name == "Ada";
        CHECK(you == 1 && hud.players[0].team == hud.team, "the player list is wrong");
        CHECK(hud.seconds_left > 25 && hud.seconds_left < 30.1f && hud.map_name == "Village Plaza", "the clock says %.1f", double(hud.seconds_left));
        CHECK(hud.props_hiding == 4 && hud.props_total == 4, "%d of %d Props", hud.props_hiding, hud.props_total);
        const Actor& truth = p.match().players()[size_t(p.session->my_number())].actor;
        if (hud.team == Team::kProps) {
            CHECK(hud.prop.choosing && hud.prop.offered[0] >= 0 && !p.session->camera().first_person, "no starting forms on offer");
            p.in.choose = 1;
            p.frame(20);
            CHECK(!hud.prop.choosing && hud.prop.form == hud.prop.offered[0] && truth.form == hud.prop.form, "the first form was not taken");
            CHECK(hud.prop.form_changes == 3 && hud.prop.max_health > 0 && hud.prop.health == hud.prop.max_health, "the numbers are off");
            p.in.move = {0, 1};
            const float3 from = p.session->me().motion.position;
            p.frame(60);
            p.in.move = {};
            CHECK(length(p.session->me().motion.position - from) > 0.8f, "the Prop did not walk");
            p.frame(30);
            // A tap shorter than a frame must still count.
            p.in.pressed = kLock;
            p.frame(30);
            CHECK(hud.prop.locked && truth.locked, "the Prop did not lock");
            p.in.pressed = kDecoy;
            p.frame(30);
            CHECK(hud.prop.decoys == 2, "no decoy was dropped");
            const size_t things = p.session->things().size();
            CHECK(things > 60, "only %zu things in the world", things);
            CHECK(p.wait(40, [&] { return hud.stage == Stage::kHunt; }), "the hunt never began");
            CHECK(hud.seconds_left > 209, "%.1f seconds left in the hunt", double(hud.seconds_left));
            CHECK(hud.prop.whistle_in > 10 && hud.prop.whistle_every >= 20, "the whistle is due in %.1f", double(hud.prop.whistle_in));
        } else {
            CHECK(hud.hunter.waiting_to_start && p.session->things().empty(), "a Hunter sees something too early");
            CHECK(p.wait(40, [&] { return hud.stage == Stage::kHunt; }), "the hunt never began");
            p.frame(120);
            CHECK(p.session->camera().first_person && !hud.hunter.waiting_to_start, "the Hunter is still waiting");
            CHECK(hud.hunter.slots[0].loaded == hud.hunter.slots[0].magazine && hud.hunter.slots[0].finish == "candy-chrome", "the weapon is wrong");
            CHECK(p.session->things().size() > 40, "only %zu things in the world", p.session->things().size());
            // Aim help finds what is really there: with the crosshair on them, some things in sight are small enough.
            const Eye eye = hunter_eye(p.session->me());
            float slowest = 1;
            for (const Client::Thing& t : p.session->things()) {
                AimHelp help;
                const float3 way = t.pose.position + float3(0, form_table()[t.form].size.y * 0.5f, 0) - eye.at;
                for (int i = 0; i < 30; ++i) slowest = min(slowest, help.look(eye.at, ph::atan2(-way.x, -way.z), ph::atan2(way.y, length(float2(way.x, way.z))), p.session->things(), p.session->solids(), 1.f / 60).slow);
            }
            CHECK(slowest < 0.7f, "aim help finds nothing, %.2f at most", double(slowest));
            p.heard.clear();
            p.in.held = kFire;
            p.frame(60);
            p.in.held = 0;
            const int left = hud.hunter.slots[0].loaded;
            CHECK(left < hud.hunter.slots[0].magazine - 3, "%d rounds left after firing", left);
            CHECK(p.session->camera().pitch > 0.005f, "no recoil");
            p.frame(60);
            CHECK(truth.loaded[0] == left, "the server counts %d rounds, the screen %d", truth.loaded[0], left);
            int shots = 0, impacts = 0;
            for (const Event& e : p.heard) shots += e.what == What::kShot && e.player == p.session->my_number(), impacts += e.what == What::kImpact && e.player == p.session->my_number();
            CHECK(shots == hud.hunter.slots[0].magazine - left && impacts > shots / 2, "%d shots and %d impacts for %d rounds", shots, impacts, hud.hunter.slots[0].magazine - left);
            p.in.pressed = kReload;
            p.frame(10);
            CHECK(hud.hunter.reloading && hud.hunter.reload_done < 0.5f, "not reloading");
            CHECK(p.wait(5, [&] { return !hud.hunter.reloading; }) && hud.hunter.slots[0].loaded == hud.hunter.slots[0].magazine, "the reload did not finish");
            // Holding the view down against it, and then letting go of everything: the picture never jumps, and stays there.
            p.frame(30);
            const float level = p.session->camera().pitch;
            const auto step = [&](uint16_t held, float pull) {
                const float was = p.session->camera().pitch;
                p.in.held = held;
                p.in.turn = {0, pull};
                p.frame();
                return p.session->camera().pitch - was - pull;
            };
            for (int i = 0; i < 100; ++i) step(kFire, (level - p.session->camera().pitch) * 0.12f);
            const float held_at = p.session->camera().pitch;
            CHECK(p.session->me().countered.x > 1, "only %.2f degrees were pulled back", double(p.session->me().countered.x));
            float jump = 0, sunk = 0;
            for (int i = 0; i < 120; ++i) jump = max(jump, abs(step(0, 0))), sunk = max(sunk, held_at - p.session->camera().pitch);
            CHECK(jump < radians(0.25f) && sunk < radians(1.5f), "after letting go the view jumped by %.2f degrees and sank by %.2f", double(degrees(jump)), double(degrees(sunk)));
            // A catch counts for the weapon it was made with, at once. One Prop is held in front of the Hunter for it.
            const int rifle = truth.loadout.weapon[0], number = p.session->my_number();
            int other = 0;
            while (p.match().players()[size_t(other)].actor.team != Team::kProps || !p.match().players()[size_t(other)].actor.alive) ++other;
            const auto caught = [&] {
                int all = 0;
                for (const uint8_t n : hud.caught) all += n;
                return all;
            };
            CHECK(caught() == 0, "%d catches before the first", caught());
            for (int i = 0; i < 360 && !caught(); ++i) {
                Actor& held = p.match().players()[size_t(other)].actor;
                const auto& c = p.session->camera();
                held.health = min(held.health, 1);
                held.motion.position = truth.motion.position + float3(-ph::sin(c.yaw), 0, -ph::cos(c.yaw)) * 2.f;
                p.in.turn = {0, clamp(-0.3f - c.pitch, -0.1f, 0.1f)};
                p.in.held = i > 60 ? kFire : 0;
                p.frame();
            }
            p.in.held = 0;
            CHECK(caught() == 1 && hud.caught[size_t(rifle)] == 1 && p.match().players()[size_t(number)].score.pops == 1, "%d catches, %d with the rifle", caught(), hud.caught[size_t(rifle)]);
            p.in.next_weapon = 1;
            p.frame(5);
            CHECK(hud.hunter.held == 1, "slot %d in hand", hud.hunter.held);
        }
        CHECK(p.wait(230, [&] { return hud.stage == Stage::kRoundOver; }), "the round never ended");
        CHECK(hud.round_end.winner != Team::kNone && !hud.round_end.last_prop.empty() && hud.round_end.last_form >= 0, "the result is empty");
        const Team was = hud.team;
        CHECK(p.wait(20, [&] { return hud.round == 2 && hud.team != Team::kNone && hud.team != was; }), "the teams did not swap");
        CHECK(std::count(hud.caught.begin(), hud.caught.end(), 0) == std::ssize(hud.caught), "the catches of the last round still count");
        CHECK(hud.my_wins + hud.their_wins == 1, "the score is %d to %d", hud.my_wins, hud.their_wins);
        CHECK(p.session->client()->health().jumps == 0, "the clock jumped");
    }
    CHECK(played, "never got to play that side");
}

// You are caught and see how, through the Hunter's eyes. Then the round ends and everyone sees the last catch.
void replays() {
    int own = 0, skipped = 0, last = 0, without = 0;
    for (uint64_t seed = 1; seed < 40 && (own < 2 || skipped < 1 || last < 2); ++seed) {
        MatchSetup s = setup(seed);
        s.bot_skill = 1;
        Play p(Session::practice({}, s));
        const Session& me = *p.session;
        const HudState& hud = me.hud();
        p.wait(3, [&] { return me.state() == Session::State::kPlaying && hud.players.size() == 8; });
        p.session->take_side(int(seed & 1));
        CHECK(p.wait(8, [&] { return hud.stage == Stage::kHiding; }), "the first round never began");
        p.frame(30);
        const bool prop = hud.team == Team::kProps;
        if (prop) p.in.choose = 1;
        p.wait(40, [&] { return hud.stage == Stage::kHunt; });
        const auto over = [&] { return hud.stage == Stage::kRoundOver; };
        // Standing about in the open, somebody finds you.
        p.wait(230, [&] { return over() || (prop && !hud.alive); });
        if (prop && !over()) {
            const int cuts = me.cuts(), form = hud.popped.form;
            const std::string by = hud.popped.by;
            CHECK(!me.replaying() && me.eyes() == kNobody, "it should wait for the pop");
            float waited = 0, seen = 0, darkest = 0;
            for (; waited < 3 && !me.replaying() && !over(); waited += 1.f / 120) p.frame();
            if (me.replaying()) {
                CHECK(waited > 1 && waited < 2, "it came after %.2f seconds", double(waited));
                CHECK(me.cuts() == cuts + 1 && me.camera().first_person, "the picture did not change");
                CHECK(me.me().team == Team::kHunters && me.me().alive && me.own_number() == me.eyes() && me.eyes() != me.my_number() && me.my_number() != kNobody, "whose eyes are these?");
                CHECK(hud.replay.on && !hud.replay.last_catch && hud.replay.hunter == by && hud.replay.prop == "Player" && hud.replay.form == form && !hud.alive, "%s's catch is shown as %s's", by.c_str(), hud.replay.hunter.c_str());
                const bool skip = own >= 2;
                // Shorter only for somebody who was caught right after the hunt began.
                const float before = float(me.replay()->popped - me.replay()->from) / kStepsPerSecond;
                CHECK(before > kReplayBefore - 0.1f || hud.popped.seconds_hidden < kReplayBefore + 0.1f, "it begins only %.2f seconds before", double(before));
                int shots = 0, pops = 0;
                float nearest = 10;
                p.in.pressed = kFire;  // Too soon to mean anything.
                while (me.replaying() && seen < 10) {
                    p.in.turn = {0.02f, 0};
                    p.in.held = kFire;
                    p.in.move = {0, 1};
                    if (skip && seen > 1) p.in.pressed = kFire;
                    if (!hud.replay.caught) {
                        // The Hunter comes to look at what you were.
                        for (const Client::Thing& t : me.things())
                            if (int(t.form) == form) nearest = min(nearest, length(cross(look_towards(me.camera().yaw, me.camera().pitch), t.pose.position + float3(0, form_table()[t.form].size.y * 0.5f, 0) - me.camera().at)));
                    }
                    p.frame();
                    seen += 1.f / 120;
                    darkest = max(darkest, hud.dark);
                    if (!me.replaying()) break;
                    for (const Event& e : me.events()) shots += e.what == What::kShot && e.player == me.eyes(), pops += e.what == What::kPropPopped && e.player == me.my_number();  // Others may be caught in the same seconds.
                    for (const Client::Figure& f : me.hunters()) CHECK(f.player != me.eyes(), "the Hunter sees themself");
                    CHECK(me.pace() == 1, "your own is not slowed down");
                }
                p.in = {};
                if (over()) continue;
                CHECK(me.cuts() == cuts + 2 && !me.camera().first_person && me.eyes() == kNobody && me.own_number() == me.my_number(), "it did not go back to the others");
                if (skip) {
                    CHECK(seen > 1 && seen < 1.2f, "skipped after %.2f seconds", double(seen));
                    ++skipped;
                } else {
                    CHECK(abs(seen - before - kReplayAfter) < 0.2f, "it took %.2f seconds", double(seen));
                    CHECK(shots > 0 && pops == 1 && nearest < 0.6f && darkest > 0.9f, "%d shots, %d pops, %.2f metres off the crosshair at best, %.2f dark", shots, pops, double(nearest), double(darkest));
                    ++own;
                }
                p.wait(2, [&] { return over() || me.replaying(); });
                CHECK(!me.replaying() || over(), "the same one is shown twice");
            }
            p.wait(230, over);
        }
        if (!over()) continue;
        // Everybody, whichever side they are on.
        CHECK(hud.stage_age < 0.2f && hud.results_age <= 0, "the results are there at once");
        if (hud.round_end.found_by.empty()) {
            p.frame(60);
            CHECK(!me.replaying() && hud.results_age > 0.4f && hud.seconds_left < 8, "nobody was caught, but something waits");
            ++without;
            continue;
        }
        float waited = 0, seen = 0, slowest = 1;
        for (; waited < 5 && !me.replaying() && hud.results_age < 0; waited += 1.f / 120) p.frame();
        CHECK(me.replaying() && waited > 1.8f && waited < 2.6f, "the last catch came after %.2f seconds", double(waited));
        if (!me.replaying()) continue;
        CHECK(hud.replay.last_catch && hud.replay.hunter == hud.round_end.found_by && hud.replay.prop == hud.round_end.last_prop, "it shows %s and %s", hud.replay.hunter.c_str(), hud.replay.prop.c_str());
        for (; me.replaying() && seen < 15; seen += 1.f / 120) {
            CHECK(hud.results_age < 0, "the results cover it");
            slowest = min(slowest, me.pace());
            p.frame();
        }
        CHECK(slowest < 0.5f && seen > kReplayBefore + kReplayAfter + 0.4f && seen < 8.5f, "%.2f seconds, at %.2f of the speed", double(seen), double(slowest));
        CHECK(over() && hud.seconds_left > 4 && hud.results_age >= 0 && hud.results_age < 0.1f, "%.1f seconds left for the results", double(hud.seconds_left));
        ++last;
    }
    printf("Replays: %d of your own, %d skipped, %d of a round's last catch, %d rounds without one\n", own, skipped, last, without);
    CHECK(own >= 2 && skipped >= 1 && last >= 2, "too few to say anything");
}

// Popped, you follow your teammates: Fire goes to the next one, Aim to the one before, round and round.
void following() {
    bool followed = false;
    for (uint64_t seed = 1; seed < 12 && !followed; ++seed) {
        Play p(Session::practice({}, setup(seed)));
        const Session& me = *p.session;
        const HudState& hud = me.hud();
        p.wait(3, [&] { return me.state() == Session::State::kPlaying && hud.players.size() == 8; });
        p.session->take_side(int(seed & 1));
        CHECK(p.wait(8, [&] { return hud.stage == Stage::kHiding; }), "the first round never began");
        p.frame(30);
        if (hud.team != Team::kProps) continue;
        followed = true;
        CHECK(p.wait(40, [&] { return hud.stage == Stage::kHunt; }), "the hunt never began");
        p.match().players()[size_t(me.my_number())].actor.alive = false;
        CHECK(p.wait(1, [&] { return !hud.alive && !hud.watching.empty(); }), "nobody to follow");
        const auto press = [&](uint16_t button) {
            p.in.pressed = p.in.held = button;
            p.frame(4);  // Holding it does not go on and on.
            p.in.held = 0;
            p.frame(4);
            return hud.watching;
        };
        const std::string first = hud.watching, second = press(kFire), third = press(kFire);
        CHECK(first != second && second != third && third != first, "Fire goes from %s to %s and %s", first.c_str(), second.c_str(), third.c_str());
        CHECK(press(kFire) == first, "after the last one comes %s", hud.watching.c_str());
        CHECK(press(kAim) == third, "before the first one comes %s", hud.watching.c_str());
        CHECK(press(kAim) == second, "Aim goes from %s to %s", third.c_str(), hud.watching.c_str());
        CHECK(press(kAim) == first && press(kFire | kAim) == first, "Aim goes to %s", hud.watching.c_str());
        CHECK(me.camera().behind && me.camera().object, "the camera is not on them");
    }
    CHECK(followed, "never got to be a Prop");
}

// The real thing, with the server on its own thread and the clock on the wall. Plays the first 2 seconds of a round,
// which begins 5 seconds after the map is loaded. A slow machine may take longer over that, but not for ever.
void on_its_own_thread() {
    std::unique_ptr<Session> s = Session::practice({}, setup(5));
    const auto from = std::chrono::steady_clock::now();
    auto last = from;
    int steps = 0;
    auto until = from + std::chrono::seconds(30);
    bool begun = false;
    while (last < until) {
        std::this_thread::sleep_for(std::chrono::milliseconds(8));
        const auto now = std::chrono::steady_clock::now();
        FrameInput in;
        in.move = {0, 1};
        in.turn = {0.01f, 0};
        s->advance(std::chrono::duration<double>(now - last).count(), in);
        last = now;
        ++steps;
        if (!begun && s->state() == Session::State::kPlaying && s->hud().stage == Stage::kHiding) begun = true, until = now + std::chrono::seconds(2);
    }
    CHECK(s->state() == Session::State::kPlaying && s->hud().stage == Stage::kHiding, "no match after %d frames", steps);
    const Client::Health h = s->client()->health();
    printf("On its own thread: %d updates, %d corrections (largest %.0f cm), inputs %.1f steps early, screen %.1f steps late, %d clock jumps\n", h.updates, h.corrections, double(h.largest_correction) * 100, double(h.lead), double(h.delay), h.jumps);
    CHECK(h.updates > 300, "only %d updates", h.updates);
    CHECK(h.corrections < 20, "%d corrections", h.corrections);
}

void nobody_there() {
    // A connection that never opens.
    struct Silent : ClientLink {
        State state() const override { return State::kClosed; }
        void receive(std::vector<Bytes>&) override {}
        void send(const Bytes&, Delivery) override {}
        int ping_ms() const override { return 0; }
    };
    std::unique_ptr<Session> s = Session::join({}, {}, [] { return std::make_unique<Silent>(); });
    s->advance(0.01, {});
    CHECK(s->state() == Session::State::kOver && !s->problem().empty(), "a dead connection goes unnoticed");
    s = Session::join({}, {}, [] { return std::unique_ptr<ClientLink>(); });
    s->advance(0.01, {});
    CHECK(s->state() == Session::State::kOver, "a missing connection goes unnoticed");
}

}  // namespace

// Parts can run at the same time: hunter, prop, replays, rest. Without a name, all of them.
int main(int argc, char** argv) {
    const std::string part = argc > 1 ? argv[1] : "";
    if (part.empty() || part == "hunter") practice(Team::kHunters);
    if (part.empty() || part == "prop") practice(Team::kProps);
    if (part.empty() || part == "replays") replays();
    if (part.empty() || part == "rest") {
        nobody_there();
        following();
        on_its_own_thread();
    }
    return report();
}
