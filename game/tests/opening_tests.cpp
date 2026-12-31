// The studio's film at the start: when it opens onto the game, and that there is something sound to draw at every moment.
#include <cmath>
#include <fstream>
#include <iterator>

#include "audio/clip.h"
#include "check.h"
#include "ui/opening.h"

using namespace ph;

namespace {
using T = FilmTimes;
bool near(double a, double b, double by = 1e-3) { return std::fabs(a - b) < by; }

void it_plays_and_opens() {
    Opening whole({.whole = true}, 100);
    whole.ready(101);
    CHECK(near(whole.look(100).time, 0) && near(whole.look(103).time, 3) && !whole.look(103).from_above, "at %g and %g", double(whole.look(100).time), double(whole.look(103).time));
    CHECK(near(whole.opens_at(), 100 + T::kOpens) && !whole.opened(106.05) && whole.opened(106.2) && !whole.over(106.5) && whole.over(106.61), "opens at %g", whole.opens_at());
    CHECK(near(whole.look(106.4).time, 6.4) && whole.sound_from() == 0, "at %g", double(whole.look(106.4).time));

    Opening later({.whole = false}, 100);
    later.ready(100.5);
    CHECK(near(later.look(100).time, T::kAbove) && later.look(100).from_above, "starts at %g", double(later.look(100).time));
    CHECK(later.over(103) && !later.opened(102.3), "it is longer than three seconds, or shorter than the landing");
    CHECK(near(later.sound_from(), T::kAbove), "its sound starts at %g", later.sound_from());
}

void it_waits_for_the_game() {
    Opening o({}, 0);
    CHECK(!o.opened(60) && near(o.look(60).time, T::kStands) && near(o.look(60).waited, 60 - T::kStands), "at %g, waited %g", double(o.look(60).time), double(o.look(60).waited));
    o.ready(60);
    CHECK(!o.opened(60) && o.opened(60.11) && o.over(60.61), "opens at %g", o.opens_at());
    float before = 0;
    for (double t = 0; t < 61; t += 1 / 60.) {  // Time never jumps or runs back, so nothing on screen does.
        const float now = o.look(t).time;
        CHECK(now >= before - 1e-4f && now - before < 0.02f, "from %g to %g at %g s", double(before), double(now), t);
        before = now;
    }
}

void any_key_skips_it() {
    Opening o({}, 0);
    o.ready(1);
    o.skip(2);
    CHECK(o.skipped() && o.opened(2) && near(o.look(2.2).time, T::kOpens + 0.2) && o.over(2.51), "a skip opens it");
    o.skip(2.3);
    CHECK(near(o.opens_at(), 2), "a second key opens it again");

    Opening early({}, 0);  // The game is not there yet. The logo stands meanwhile, and nothing more is needed when it is.
    early.skip(1);
    CHECK(!early.opened(1.5) && near(early.look(1.5).time, T::kStands) && early.look(1.5).waited > 0.4f, "at %g", double(early.look(1.5).time));
    early.ready(3);
    CHECK(early.opened(3), "it opens at %g", early.opens_at());

    Opening late({}, 0);
    late.ready(0);
    late.skip(6.2);
    CHECK(!late.skipped() && near(late.opens_at(), T::kOpens), "a key while it opens changes nothing");
}

void less_motion_is_only_the_logo() {
    Opening o({.still = true}, 0);
    o.ready(0.2);
    CHECK(o.sound_from() < 0, "it is silent");
    CHECK(o.look(0).logo == 0 && o.look(1).logo == 1 && o.look(1).opacity == 1, "the logo comes in");
    CHECK(o.over(2) && o.look(o.opens_at() + 0.2).opacity < 0.9f, "and everything goes");
    const float4 gone = opening_picture(o.look(1), {1440, 900}).frame.gone;
    CHECK(gone.z <= 0 && opening_picture(o.look(1), {1440, 900}).ninja.empty(), "nobody runs");
}

bool finite(float4 v) { return std::isfinite(v.x) && std::isfinite(v.y) && std::isfinite(v.z) && std::isfinite(v.w); }

void every_moment_can_be_drawn() {
    int turned = 0;
    bool was = false, ever_ninja = false, ever_effects = false;
    for (const float2 size : {float2(1440, 900), float2(3456, 2234), float2(2560, 1080), float2(640, 800)})
        for (const bool soft : {false, true})
            for (float t = 0; t < T::kOver; t += size.x == 1440 ? 1 / 60.f : 0.21f) {
                const OpeningPicture p = opening_picture({.time = t, .soft = soft}, size);
                const GpuOpening& f = p.frame;
                bool sound = finite(f.seen) && finite(f.eye) && finite(f.world) && finite(f.runner) && finite(f.logo) && finite(f.shade) && finite(f.open) && finite(f.ink) && finite(f.gone);
                for (const float4& r : f.rings) sound &= finite(r);
                for (const auto* all : {&p.ninja, &p.effects}) {
                    sound &= all->size() % 3 == 0 && all->size() < 100000;
                    for (const GpuFilmCorner& c : *all) sound &= std::fabs(c.at.x) < 20000 && std::fabs(c.at.y) < 20000;
                }
                CHECK(sound, "at %g s on %g x %g", double(t), double(size.x), double(size.y));
                ever_ninja |= !p.ninja.empty(), ever_effects |= !p.effects.empty();
                const bool now = f.runner.z > 0.5f;
                CHECK(!(soft && now), "the colours turn round at %g s for somebody sensitive to flashes", double(t));
                if (size.x == 1440 && !soft) turned += now && !was, was = now;
            }
    CHECK(ever_ninja && ever_effects, "no ninja, or no effects");
    CHECK(turned <= 2, "the colours turn round %d times. More than three flashes in a second can hurt people", turned);
}

void the_screen_shows_all_of_the_film() {
    for (const float2 size : {float2(1440, 900), float2(3440, 1440), float2(800, 1200)}) {
        const float4 seen = film_seen(size);
        CHECK(near(seen.z / seen.w, size.x / size.y, 1e-2), "stretched on %g x %g", double(size.x), double(size.y));
        CHECK(seen.x <= 260 && seen.x + seen.z >= 1180, "the logo is cut on %g x %g: %g to %g", double(size.x), double(size.y), double(seen.x), double(seen.x + seen.z));
    }
}

void its_sounds_are_there() {
    for (const auto& [name, least, most] : {std::tuple{"film.ogg", T::kOver, 12.f}, std::tuple{"opens.ogg", 0.5f, 3.f}}) {
        std::ifstream file(std::string(PH_CONTENT "/ui/opening/") + name, std::ios::binary);
        const std::vector<uint8_t> bytes((std::istreambuf_iterator<char>(file)), {});
        SoundClip clip;
        std::string error;
        CHECK(decode_clip(bytes, clip, error), "%s: %s", name, error.c_str());
        CHECK(clip.channels == 2 && clip.seconds() > least && clip.seconds() < most, "%s has %d channels and lasts %g s", name, clip.channels, double(clip.seconds()));
    }
}

}  // namespace

int main() {
    it_plays_and_opens();
    it_waits_for_the_game();
    any_key_skips_it();
    less_motion_is_only_the_logo();
    every_moment_can_be_drawn();
    the_screen_shows_all_of_the_film();
    its_sounds_are_there();
    return report();
}
