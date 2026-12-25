// Checks what the graphics settings mean: how finely to draw, how often, how bright, and where things were before.
#include <cstdio>

#include "check.h"
#include "render/detail.h"
#include "render/display.h"
#include "render/motion.h"
#include "render/view.h"

using namespace ph;

namespace {

void high_is_the_approved_look() {
    CHECK(detail_for(Quality::kHigh) == Detail() && detail_for(Quality::kAutomatic) == Detail(), "High changed the look");
    const Detail low = detail_for(Quality::kBalanced), high = detail_for(Quality::kHigh), most = detail_for(Quality::kUltra);
    CHECK(low.shadow_points < high.shadow_points && high.shadow_points < most.shadow_points, "shadows do not get finer");
    CHECK(low.occlusion_slices * low.occlusion_steps < high.occlusion_slices * high.occlusion_steps, "Balanced looks around as much as High");
    CHECK(high.occlusion_slices * high.occlusion_steps < most.occlusion_slices * most.occlusion_steps, "Ultra looks around no more than High");
    CHECK(low.unseen > high.unseen && high.unseen > most.unseen && low.most_smoke < high.most_smoke && high.most_smoke < most.most_smoke, "shapes or smoke do not get finer");
    CHECK(low.slanted < high.slanted && high.slanted < most.slanted && most.slanted <= 16, "pictures do not get finer");
}

// A graphics chip that takes `full` milliseconds for a frame in High with every pixel.
struct Chip {
    double full = 5;
    double now = 0;
    double takes(const SteadyPicture& p) const {
        const double s = double(p.scale());
        return full / 1000 * (0.25 + 0.75 * s * s) * (p.quality() == Quality::kBalanced ? 0.8 : p.quality() == Quality::kUltra ? 1.4 : 1);
    }
    // Returns how often the picture changed.
    int play(SteadyPicture& p, double seconds, double a_second = 120) {
        int changes = 0;
        for (const double until = now + seconds; now < until;) {
            const float scale = p.scale();
            const Quality quality = p.quality();
            const double took = takes(p);
            now += std::max(took, 1 / a_second);
            p.drew(took, now);
            changes += p.scale() != scale || p.quality() != quality;
        }
        return changes;
    }
};

void a_fast_computer_draws_every_pixel() {
    SteadyPicture p;
    p.aim(Quality::kAutomatic, Upscaling::kQuality, 1 / 120.0);
    Chip chip;
    CHECK(chip.play(p, 60) == 0 && p.scale() == 1 && p.quality() == Quality::kHigh, "it went down to %.2f", double(p.scale()));
    // One slow moment, such as when a match begins, changes nothing.
    chip.full = 30;
    CHECK(chip.play(p, 0.1) == 0, "one slow moment was enough");
    chip.full = 5;
    CHECK(chip.play(p, 10) == 0 && p.scale() == 1, "one slow moment had an effect later");
}

void a_busy_one_draws_less_and_recovers() {
    SteadyPicture p;
    p.aim(Quality::kAutomatic, Upscaling::kQuality, 1 / 120.0);
    Chip chip;
    chip.full = 10;
    chip.play(p, 2);
    CHECK(p.scale() < 1 && chip.takes(p) < 1 / 120.0, "after two seconds a frame still takes %.1f ms", chip.takes(p) * 1000);
    CHECK(p.quality() == Quality::kHigh, "detail went before pixels");
    // It must not go up and down all the time.
    const int changes = chip.play(p, 300);
    CHECK(changes <= 16, "%d changes in five minutes", changes);
    chip.full = 4;
    chip.play(p, 200);
    CHECK(p.scale() == 1 && p.quality() == Quality::kHigh, "with less to do it stayed at %.2f", double(p.scale()));
    // Far too slow: everything goes, at once.
    chip.full = 40;
    chip.play(p, 1.5);
    CHECK(p.scale() < 0.6f && p.quality() == Quality::kBalanced, "a slow computer still draws %.2f", double(p.scale()));
}

void it_changes_only_what_the_player_allows() {
    Chip chip;
    chip.full = 40;
    SteadyPicture p;
    p.aim(Quality::kUltra, Upscaling::kOff, 1 / 120.0);
    CHECK(chip.play(p, 10) == 0 && p.scale() == 1 && p.quality() == Quality::kUltra, "Ultra without upscaling changed");
    p.aim(Quality::kUltra, Upscaling::kQuality, 1 / 120.0);
    chip.play(p, 10);
    CHECK(p.scale() < 1 && p.quality() == Quality::kUltra, "Ultra became something else");
    p.aim(Quality::kAutomatic, Upscaling::kOff, 1 / 120.0);
    chip.play(p, 10);
    CHECK(p.scale() == 1 && p.quality() == Quality::kBalanced, "Automatic without upscaling draws %.2f", double(p.scale()));
    p.aim(Quality::kHigh, Upscaling::kSpeed, 1 / 120.0);
    CHECK(p.scale() < 0.7f && p.quality() == Quality::kHigh, "Speed starts with %.2f", double(p.scale()));
    // Saying the same again must not start it anew, because the game says it every frame.
    chip.play(p, 10);
    const float before = p.scale();
    p.aim(Quality::kHigh, Upscaling::kSpeed, 1 / 120.0);
    CHECK(p.scale() == before && before < 0.55f, "it began again at %.2f", double(p.scale()));
}

void a_hidden_window_says_nothing() {
    SteadyPicture p;
    p.aim(Quality::kAutomatic, Upscaling::kQuality, 1 / 120.0);
    for (int i = 0; i < 40; ++i) p.drew(0.02, i * 5.0);  // One slow frame every five seconds.
    CHECK(p.scale() == 1, "it went down to %.2f", double(p.scale()));
}

void the_frame_rate_can_be_held_back() {
    for (const double display : {60.0, 120.0, 144.0})
        for (const double wanted : {0.0, 60.0, 90.0, 120.0}) {
            FramePacer pacer;
            int shown = 0;
            double last = 0, longest = 0;
            for (int i = 1; i <= int(display) * 10; ++i) {
                const double at = i / display + (i % 3 - 1) * 0.0004;  // A display is never quite even.
                if (!pacer.due(at, wanted)) continue;
                if (shown) longest = std::max(longest, at - last);
                last = at, ++shown;
            }
            const double expected = wanted > 0 ? std::min(wanted, display) : display;
            CHECK(std::fabs(shown / 10.0 - expected) < 0.02 * expected, "%.0f on a display of %.0f came to %.1f", wanted, display, shown / 10.0);
            CHECK(longest < 1 / expected + 1 / display + 0.001, "%.0f on a display of %.0f stopped for %.1f ms", wanted, display, longest * 1000);
        }
    // After a pause it goes on at once, and also if the clock starts again.
    FramePacer pacer;
    CHECK(pacer.due(1, 60) && !pacer.due(1.008, 60) && pacer.due(9, 60) && pacer.due(9.0167, 60) && pacer.due(0.5, 60), "a pause confused it");
}

void only_what_is_brighter_than_white_gains() {
    float last = 0;
    for (float x = 0; x < 2000; x = x * 1.05f + 0.001f) {
        const float3 light(x, x * 0.8f, x * 0.5f), usual = aces_filmic(light), bright = display_colour(light, 4);
        CHECK(bright.x >= usual.x && bright.y >= usual.y && bright.z >= usual.z && bright.x <= 4.0001f, "at %.2f it shows %.3f", double(x), double(bright.x));
        CHECK(x > 4 || length(bright - usual) == 0, "at %.2f, no brighter than sunlit white, it changed", double(x));
        CHECK(bright.x >= last - 1e-5f, "at %.2f it gets darker", double(x));
        CHECK(length(display_colour(light, 1) - usual) == 0, "an ordinary display changed at %.2f", double(x));
        last = bright.x;
    }
    CHECK(last > 3.9f, "the sun only reaches %.2f", double(last));
    // The most that can be shown must fit into what is kept for later.
    const float3 most = encode_srgb(float3(PH_MOST_HEADROOM));
    CHECK(most.x > 1.8f && most.x < 1.9f && abs(encode_srgb(float3(1.f)).x - 1) < 1e-5f, "four times white is %.3f", double(most.x));
}

void motion_points_back() {
    // The camera turned a little to the left, so everything went to the right, and came from the left.
    const Scene nothing;
    CameraPose before, now;
    now.yaw = before.yaw + 0.02f;
    const GpuFrame a = make_frame(nothing, nothing.daylight.look(), before, 1600, 1000, 0, 0, nullptr), b = make_frame(nothing, nothing.daylight.look(), now, 1600, 1000, 0, 1, &a.view_projection);
    const float4 ahead(now.position + look_direction(now) * 6, 1);
    const float2 here = place_of(b.view_projection * ahead), back = way_back(here, a.view_projection * ahead);
    CHECK(length(here - float2(0.5f)) < 1e-4f, "straight ahead is at %.3f, %.3f", double(here.x), double(here.y));
    CHECK(back.x < -0.005f && back.x > -0.03f && abs(back.y) < 1e-4f, "it was %.4f, %.4f away", double(back.x), double(back.y));
    // The same from a depth, as the shader does for whatever stands still.
    const float4x4 still = b.previous_view_projection * b.inverse_view_projection;
    const float4 clip = b.view_projection * ahead;
    const float2 again = way_back(here, still * float4(here.x * 2 - 1, 1 - here.y * 2, clip.z / clip.w, 1));
    CHECK(length(again - back) < 2e-4f, "from the depth it was %.4f, %.4f away", double(again.x), double(again.y));
    CHECK(length(way_back(here, float4(1, 1, 0.2f, -1))) == 0, "something behind the camera left a streak");
    CHECK(abs(length(at_most({30, 40}, 10)) - 10) < 1e-3f && length(at_most({3, 4}, 10) - float2(3, 4)) == 0, "streaks are cut wrongly");
}

void streaks_know_what_is_in_front() {
    // Something still in front of a moving wall keeps a clean edge. Something moving in front of a still wall smears over it.
    CHECK(smears(5, 0.5f, 20, 1, 10) < 0.01f, "the wall smears over what is in front of it");
    CHECK(smears(5, 0.5f, 20, 10, 1) > 0.5f, "a moving thing leaves no streak on the wall");
    CHECK(smears(5, 20, 0.5f, 1, 10) > 0.5f, "nothing shows behind a moving thing");
    CHECK(smears(30, 20, 20, 5, 5) == 0, "a streak is too long");
    CHECK(smears(5, 20, 20, 5, 5) > 2, "one surface does not smear over itself");
}

}  // namespace

int main() {
    high_is_the_approved_look();
    a_fast_computer_draws_every_pixel();
    a_busy_one_draws_less_and_recovers();
    it_changes_only_what_the_player_allows();
    a_hidden_window_says_nothing();
    the_frame_rate_can_be_held_back();
    only_what_is_brighter_than_white_gains();
    motion_points_back();
    streaks_know_what_is_in_front();
    return report();
}
