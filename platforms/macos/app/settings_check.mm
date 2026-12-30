#import "app/settings_check.h"

#include <algorithm>
#include <cmath>
#include <functional>

#import "app/interface_host.h"
#import "app/offscreen.h"
#include "render/display.h"
#include "scene/greybox.h"

namespace ph {
namespace {

constexpr int kWide = 960, kHigh = 600;
constexpr float kApart = 1 / 60.f;  // Seconds from one picture to the next.

// Colours as the screen gets them: 1 is white, and only an HDR picture has more.
struct Picture {
    int w = 0, h = 0;
    std::vector<float3> at;
    float3 here(float x, float y) const {  // Between the pixels, too.
        x = clamp(x - 0.5f, 0, float(w - 1)), y = clamp(y - 0.5f, 0, float(h - 1));
        const int x0 = std::min(int(x), w - 2), y0 = std::min(int(y), h - 2);
        const float3* p = &at[size_t(y0 * w + x0)];
        return mix(mix(p[0], p[1], x - float(x0)), mix(p[w], p[w + 1], x - float(x0)), y - float(y0));
    }
};

float half_to_float(uint16_t h) {
    const int exponent = h >> 10 & 31;
    const float v = exponent == 0 ? std::ldexp(float(h & 1023), -24) : std::ldexp(float((h & 1023) | 1024), exponent - 25);
    return h >> 15 ? -v : v;
}

std::vector<uint8_t> bytes_of(id<MTLDevice> device, id<MTLTexture> t, NSUInteger pixel) {
    const NSUInteger row = t.width * pixel;
    id<MTLBuffer> out = [device newBufferWithLength:row * t.height options:MTLResourceStorageModeShared];
    id<MTLCommandBuffer> c = [[device newCommandQueue] commandBuffer];
    id<MTLBlitCommandEncoder> b = [c blitCommandEncoder];
    [b copyFromTexture:t sourceSlice:0 sourceLevel:0 sourceOrigin:MTLOriginMake(0, 0, 0) sourceSize:MTLSizeMake(t.width, t.height, 1)
              toBuffer:out destinationOffset:0 destinationBytesPerRow:row destinationBytesPerImage:row * t.height];
    [b endEncoding];
    [c commit];
    [c waitUntilCompleted];
    const auto* p = static_cast<const uint8_t*>(out.contents);
    return {p, p + row * t.height};
}

// How far apart two pictures are, in steps of 1/255: on average, and the share of pixels that anyone could tell apart.
struct Difference {
    double average = 0, visible = 0;
};
Difference between(const Picture& a, const Picture& b, const std::function<bool(size_t)>& counts = nullptr) {
    Difference d;
    size_t n = 0;
    for (size_t i = 0; i < a.at.size(); ++i) {
        if (counts && !counts(i)) continue;
        const float3 e = saturate(a.at[i]) - saturate(b.at[i]);
        const float most = max(abs(e.x), max(abs(e.y), abs(e.z)));
        d.average += double(abs(e.x) + abs(e.y) + abs(e.z)) / 3 * 255;
        d.visible += most > 8 / 255.f;
        ++n;
    }
    if (n) d.average /= double(n), d.visible /= double(n);
    return d;
}

// How much changes from one pixel to the next, across the picture. Blurring takes that away.
double sharpness(const Picture& p) {
    double sum = 0;
    for (int y = 0; y < p.h; ++y)
        for (int x = 1; x < p.w; ++x) sum += double(length(p.at[size_t(y * p.w + x)] - p.at[size_t(y * p.w + x - 1)]));
    return sum / double(p.w * p.h);
}

class Studio {
public:
    bool start(const std::vector<std::string>& args) {
        device_ = MTLCreateSystemDefaultDevice();
        folder_ = option(args, "--screenshots", "");
        scene_ = make_greybox(GreyboxLoad::kNormal);
        std::string error;
        renderer_ = Renderer::create(device_, [NSBundle.mainBundle URLForResource:@"shaders" withExtension:@"metallib"], scene_, MTLPixelFormatBGRA8Unorm, error);
        if (!renderer_) return fprintf(stderr, "%s\n", error.c_str()), false;
        for (int i = 0; i < 2; ++i) {
            MTLTextureDescriptor* d = [MTLTextureDescriptor texture2DDescriptorWithPixelFormat:i ? kBrightFormat : MTLPixelFormatBGRA8Unorm width:kWide height:kHigh mipmapped:NO];
            d.usage = MTLTextureUsageRenderTarget;
            d.storageMode = MTLStorageModePrivate;
            targets_[i] = [device_ newTextureWithDescriptor:d];
        }
        printf("%s. MetalFX makes pictures larger: %s. Frames in between: %s.\n", device_.name.UTF8String, Renderer::can_upscale(device_) ? "yes" : "no",
               Renderer::can_make_frames_between(device_) ? "yes" : "no");
        return true;
    }

    // Leads up to the last of `count` pictures, always from the same beginning. `move` says where the camera is and what
    // time it is in picture i, which counts up to 0.
    struct Moment {
        CameraPose camera;
        float seconds;
    };
    using Move = std::function<Moment(float i)>;
    void begin(const DrawOptions& options) {
        renderer_->set_options(options);
        renderer_->resize(kWide, kHigh + 8);  // Another size makes it forget the pictures before.
        renderer_->resize(kWide, kHigh);
    }
    void step(const Moment& m, bool bright = false) {
        @autoreleasepool {
            animate(scene_, m.seconds);
            renderer_->draw(scene_, m.camera, m.seconds, targets_[bright], nil, nullptr);
        }
    }
    Picture shoot(const DrawOptions& options, const Move& move, const char* name, bool bright = false, int count = 12) {
        begin(options);
        for (int i = 1 - count; i <= 0; ++i) step(move(float(i)), bright);
        return take(name, bright);
    }

    Picture take(const char* name, bool bright = false) {
        renderer_->wait_until_idle();
        id<MTLTexture> t = targets_[bright];
        Picture p = {kWide, kHigh, std::vector<float3>(size_t(kWide * kHigh))};
        const std::vector<uint8_t> bytes = bytes_of(device_, t, bright ? 8 : 4);
        for (size_t i = 0; i < p.at.size(); ++i) {
            if (bright) {
                const auto* h = reinterpret_cast<const uint16_t*>(bytes.data()) + i * 4;
                p.at[i] = {half_to_float(h[0]), half_to_float(h[1]), half_to_float(h[2])};
            } else {
                p.at[i] = float3(bytes[i * 4 + 2], bytes[i * 4 + 1], bytes[i * 4]) / 255;
            }
        }
        if (!folder_.empty() && name && !bright) save_png(device_, t, [NSString stringWithFormat:@"%s/%s.png", folder_.c_str(), name]);
        return p;
    }

    // For each pixel of the last picture, how far away it was in the one before, in pixels of ours.
    std::vector<float2> motion() {
        renderer_->wait_until_idle();
        id<MTLTexture> t = renderer_->motion();
        if (!t || t.width != kWide || t.height != kHigh) return {};
        const std::vector<uint8_t> bytes = bytes_of(device_, t, 4);
        const auto* h = reinterpret_cast<const uint16_t*>(bytes.data());
        std::vector<float2> out(t.width * t.height);
        for (size_t i = 0; i < out.size(); ++i) out[i] = {half_to_float(h[2 * i]) * kWide, half_to_float(h[2 * i + 1]) * kHigh};
        return out;
    }

    Renderer& renderer() { return *renderer_; }
    id<MTLDevice> device() const { return device_; }
    bool expect(bool good, const char* what) {
        printf("%s %s\n", good ? "ok    " : "FAILED", what);
        all_ = all_ && good;
        return good;
    }
    bool all() const { return all_; }

private:
    id<MTLDevice> device_;
    std::string folder_;
    Scene scene_;
    std::unique_ptr<Renderer> renderer_;
    id<MTLTexture> targets_[2];
    bool all_ = true;
};

CameraPose plaza() { return tour(0.03f); }

Studio::Moment at_rest(float) { return {plaza(), 2}; }
Studio::Moment standing(float i) { return {plaza(), 2 + i * kApart}; }  // The Hunters in the plaza walk about.
Studio::Moment turning(float i) {
    CameraPose p = plaza();
    p.yaw += i * kApart * 0.9f;
    p.position.x += i * kApart * 3;
    return {p, 2 + i * kApart};
}

void check_quality(Studio& s, const Picture& usual) {
    const Picture ultra = s.shoot({.quality = Quality::kUltra}, at_rest, "quality-ultra"), balanced = s.shoot({.quality = Quality::kBalanced}, at_rest, "quality-balanced");
    const Picture again = s.shoot({}, at_rest, nullptr);
    const Difference u = between(ultra, usual), b = between(balanced, usual), a = between(again, usual);
    printf("       from High: Ultra %.2f (%.1f%% visible), Balanced %.2f (%.1f%%), High once more %.2f (%.1f%%)\n", u.average, u.visible * 100, b.average, b.visible * 100, a.average, a.visible * 100);
    s.expect(a.average < 0.5 && a.visible < 0.005, "High looks the same after the others");
    s.expect(u.average > a.average && b.average > a.average, "Balanced and Ultra are drawn in another way");
    s.expect(u.average < 4 && b.average < 4, "and still look like the same place");
}

// The menus rest during a match, and the match in the menus.
void check_rest(Studio& s, const Picture& usual) {
    const DrawOptions all = {.quality = Quality::kUltra, .scale = 0.67f, .motion_blur = true, .frames_between = true};
    const Picture before = s.shoot(all, turning, nullptr);
    s.renderer().rest();
    s.renderer().rest();  // Once more changes nothing.
    const Picture after = s.shoot(all, turning, "rested-everything-on");
    s.renderer().rest();
    const Difference a = between(after, before), b = between(s.shoot({}, at_rest, "rested"), usual);
    printf("       after a rest: %.2f (%.1f%% visible) with everything on, %.2f (%.1f%%) as usual\n", a.average, a.visible * 100, b.average, b.visible * 100);
    s.expect(a.average < 0.5 && a.visible < 0.005 && b.average < 0.5 && b.visible < 0.005, "The picture looks the same after a rest");
}

void check_upscaling(Studio& s, const Picture& usual) {
    for (const float scale : {0.87f, 0.67f, 0.5f}) {
        char name[32], what[64];
        std::snprintf(name, sizeof name, "upscaled-%.0f", double(scale) * 100);
        const Difference d = between(s.shoot({.scale = scale}, at_rest, name), usual);
        printf("       drawn at %.0f%%: %.2f from every pixel, %.1f%% visible\n", double(scale) * 100, d.average, d.visible * 100);
        std::snprintf(what, sizeof what, "Upscaling from %.0f%% looks like the same picture", double(scale) * 100);
        s.expect(d.average > 0 && d.average < 5, what);
    }
}

void check_hdr(Studio& s) {
    const auto up = [](float) {  // Into the sun, over the roofs.
        CameraPose p = plaza();
        const float3 sun = sun_direction(look_for(Phase::kActiveHunt).sun_elevation, make_greybox(GreyboxLoad::kNormal).sun_heading);
        p.yaw = std::atan2(-sun.x, -sun.z), p.pitch = std::asin(sun.y) - 0.25f;
        return Studio::Moment{p, 2};
    };
    const Picture usual = s.shoot({}, up, "hdr-off"), white = s.shoot({}, up, nullptr, true), bright = s.shoot({.headroom = 4}, up, nullptr, true);
    const Picture small = s.shoot({.scale = 0.67f, .headroom = 4}, up, nullptr, true);
    const Difference same = between(white, usual);
    float most = 0, most_small = 0, most_white = 0;
    size_t beyond = 0, darker = 0;
    for (size_t i = 0; i < bright.at.size(); ++i) {
        most = max(most, bright.at[i].x), most_small = max(most_small, small.at[i].x), most_white = max(most_white, white.at[i].x);
        beyond += bright.at[i].x > 1.05f;
        darker += bright.at[i].x < white.at[i].x - 0.02f;
    }
    const Difference dim = between(bright, white, [&](size_t i) { return max(white.at[i].x, max(white.at[i].y, white.at[i].z)) < 0.9f; });
    printf("       at most %.2f, and %.2f upscaled, %.2f without room above white. %.2f%% of the pixels are beyond white. Below it %.3f apart\n", double(most), double(most_small), double(most_white),
           100 * double(beyond) / double(bright.at.size()), dim.average);
    s.expect(same.average < 0.6 && most_white < 1.01f, "On a display without room above white, HDR looks as usual");
    s.expect(most > 1.6f && most < 1.9f && most_small > 1.5f && most_small < 2, "With HDR the sun is brighter than white");
    s.expect(dim.average < 0.3 && darker == 0, "and everything below white stays as it was");
    s.expect(beyond > 0 && beyond < bright.at.size() / 10, "Only a small part goes beyond white");
}

void check_motion(Studio& s, const Picture& usual) {
    const DrawOptions blurred = {.motion_blur = true};
    const Difference still = between(s.shoot(blurred, at_rest, nullptr), usual);
    s.expect(still.average < 0.5 && still.visible < 0.005, "Motion blur leaves a picture without motion alone");

    const Picture now = s.shoot({}, turning, "motion-blur-off"), streaks = s.shoot(blurred, turning, "motion-blur-on");
    const std::vector<float2> way = s.motion();
    double light = 0, light_blurred = 0;
    for (size_t i = 0; i < now.at.size(); ++i) light += double(luminance(now.at[i])), light_blurred += double(luminance(streaks.at[i]));
    printf("       sharpness while turning %.4f, with motion blur %.4f\n", sharpness(now), sharpness(streaks));
    s.expect(sharpness(streaks) < 0.85 * sharpness(now), "Motion blur softens a turning view");
    s.expect(std::fabs(light_blurred / light - 1) < 0.02, "and makes it neither darker nor brighter");

    // Fetching every pixel from where it was in the picture before has to give nearly the present picture.
    const auto fetched = [&](const Studio::Move& move, const Picture& present, const std::vector<float2>& ways, bool only_moving, const char* what) {
        if (!s.expect(ways.size() == present.at.size(), "The motion is known")) return;
        const Picture before = s.shoot({}, [&](float i) { return move(i - 1); }, nullptr);
        Picture warped = present;
        for (int y = 0; y < kHigh; ++y)
            for (int x = 0; x < kWide; ++x) {
                const float2 w = ways[size_t(y * kWide + x)];
                warped.at[size_t(y * kWide + x)] = before.here(float(x) + 0.5f + w.x, float(y) + 0.5f + w.y);
            }
        const auto counts = [&](size_t i) { return !only_moving || length(ways[i]) > 0.3f; };
        size_t counted = 0;
        for (size_t i = 0; i < ways.size(); ++i) counted += counts(i);
        const Difference with = between(warped, present, counts), without = between(before, present, counts);
        printf("       %.1f%% of the pixels: %.2f from the picture before as it was, %.2f following the motion\n", 100 * double(counted) / double(ways.size()), without.average, with.average);
        s.expect(counted > 500 && with.average < 0.5 * without.average, what);
    };
    fetched(turning, now, way, false, "The motion of a turning view is right");
    const Picture walkers = s.shoot({}, standing, nullptr);
    s.shoot(blurred, standing, nullptr);
    fetched(standing, walkers, s.motion(), true, "The motion of whatever walks about is right");
}

void check_between(Studio& s) {
    s.begin({.frames_between = true});
    if (!s.renderer().makes_frames_between()) return void(printf("       Frames in between were not checked, because this chip cannot make them.\n"));
    // Two pictures on the display for each one that is drawn.
    float i = -12;
    int drawn = 0, made = 0;
    bool in_turns = true, last = false;
    for (int n = 0; n < 24; ++n) {
        const bool fresh = s.renderer().wants_scene();
        if (n > 2) in_turns = in_turns && fresh != last;
        last = fresh;
        fresh ? ++drawn : ++made;
        s.step(turning(i));
        if (fresh) i += 1;
        if (n >= 20 && !fresh) break;
    }
    const Picture halfway = s.take("in-between");
    s.expect(in_turns && std::abs(drawn - made) <= 2, "Every other picture is made in between");
    // It lies between the last two that were drawn, i - 2 and i - 1.
    const float from = i - 2;
    const auto up_to = [&](float end) { return s.shoot({}, [end](float k) { return turning(end + k); }, end == from + 0.5f ? "in-between-as-drawn" : nullptr); };
    const Picture before = up_to(from), truth = up_to(from + 0.5f), after = up_to(from + 1);
    const double off = between(halfway, truth).average, first = between(before, truth).average, second = between(after, truth).average;
    printf("       from a picture drawn at that moment: made %.2f, the one before %.2f, the one after %.2f\n", off, first, second);
    s.expect(off < 0.6 * std::min(first, second), "It shows what is halfway between two");
    s.begin({.scale = 0.67f, .motion_blur = true, .frames_between = true, .headroom = 3});
    for (int n = 0; n < 9; ++n) s.step(turning(float(n - 9)), true);
    const Picture all = s.take(nullptr, true);
    float most = 0;
    for (const float3& c : all.at) most = max(most, c.x);
    s.expect(between(all, after).average < 40 && most > 0.5f && most < 2, "All of them work together");
}

// Menus that show the world only blurred look the same when it is drawn with fewer pixels. In a picture as small as this
// they read the sharpest copies that is done for.
void check_blurred(Studio& s, const std::vector<std::string>& args) {
    std::string error;
    const auto host = InterfaceHost::create(s.device(), MTLPixelFormatBGRA8Unorm, content_folder(args), error);
    if (!host) return void((fprintf(stderr, "%s\n", error.c_str()), s.expect(false, "The menus could be loaded")));
    for (const char* screen : {"play", "lobby", "loadout", "loadout-close", "main"}) {
        if (!host->show_sample(screen, true)) return void(s.expect(false, "The screens are there"));
        for (int i = 0; i < 50; ++i) host->update(kApart, {float(kWide), float(kHigh)});
        host->finish_loading();
        host->update(kApart, {float(kWide), float(kHigh)});
        const bool blurred = host->overlay()->least_blur() >= 2;
        s.expect(blurred == (std::string(screen) != "main"), "It is known whether a screen shows the world only blurred");
        s.renderer().set_overlay(host->overlay());
        const std::string name = std::string("behind-") + screen;
        const Picture every = s.shoot({}, standing, (name + "-every-pixel").c_str()), fewer = s.shoot({.less_when_blurred = true}, standing, name.c_str());
        s.renderer().set_overlay(nullptr);
        const Difference d = between(fewer, every);
        printf("       the world behind %s with fewer pixels: %.2f from every pixel, %.2f%% visible\n", screen, d.average, d.visible * 100);
        s.expect(d.average < (blurred ? 1 : 0.05) && d.visible < 0.001, "Nobody sees that the blurred world has fewer pixels");
    }
}

}  // namespace

int check_settings(const std::vector<std::string>& args) {
    Studio s;
    if (!s.start(args)) return 1;
    s.shoot({}, at_rest, nullptr);  // The first pictures of all are not quite like those after them.
    const Picture usual = s.shoot({}, at_rest, "as-approved");
    check_quality(s, usual);
    check_rest(s, usual);
    check_upscaling(s, usual);
    check_hdr(s);
    check_motion(s, usual);
    check_between(s);
    check_blurred(s, args);
    return s.all() ? 0 : 1;
}

}  // namespace ph
