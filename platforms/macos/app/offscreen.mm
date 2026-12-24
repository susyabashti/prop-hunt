#import "app/offscreen.h"

#import <Foundation/Foundation.h>
#import <ImageIO/ImageIO.h>
#import <UniformTypeIdentifiers/UniformTypeIdentifiers.h>

#include <algorithm>
#include <mutex>

#import "app/interface_host.h"
#import "metal/renderer.h"
#include "scene/greybox.h"
#include "scene/light_card.h"

namespace ph {

std::string option(const std::vector<std::string>& a, const std::string& name, const std::string& fallback) {
    for (size_t i = 0; i + 1 < a.size(); ++i)
        if (a[i] == name) return a[i + 1];
    return fallback;
}
bool has_option(const std::vector<std::string>& a, const std::string& name) { return std::find(a.begin(), a.end(), name) != a.end(); }

bool phase_option(const std::vector<std::string>& a, const std::string& which, Phase& phase) {
    const std::string name = option(a, which, "hunt");
    if (name == "hiding") phase = Phase::kHiding;
    else if (name == "hunt") phase = Phase::kActiveHunt;
    else if (name == "frenzy") phase = Phase::kFinalFrenzy;
    else return false;
    return true;
}

CameraPose tour(float progress) {
    struct Stop {
        float3 at, look;
    };
    static const Stop stops[] = {
        {{5.2f, 1.7f, 11.5f}, {-2.5f, 1.4f, -6}}, {{2.2f, 1.6f, 7.6f}, {-4, 1.1f, 3.4f}},     {{-3.0f, 1.5f, 7.4f}, {-3.4f, 1.0f, 4.6f}},
        {{-6.4f, 1.6f, 4.2f}, {-9, 1.4f, -2}},    {{-7.0f, 1.65f, 0.3f}, {-13, 1.3f, 0}},     {{-10.5f, 1.65f, 0.4f}, {-14.5f, 1.0f, -1.8f}},
        {{-10.2f, 1.65f, 1.0f}, {-4, 1.4f, -2}},  {{-6.0f, 1.65f, -4.5f}, {-5, 1.3f, -9}},    {{0.5f, 1.7f, -6.0f}, {5, 1.4f, -10}},
        {{7.5f, 1.7f, -3.0f}, {0, 1.6f, 3}},      {{8.4f, 1.7f, 4.5f}, {-3, 1.6f, -4}},       {{5.2f, 1.7f, 11.5f}, {-2.5f, 1.4f, -6}}};
    const int n = int(std::size(stops));
    float t = saturate(progress) * (n - 1);
    int i = std::min(int(t), n - 2);
    float k = t - i;
    auto curve = [&](auto get) {
        float3 a = get(stops[std::max(i - 1, 0)]), b = get(stops[i]), c = get(stops[i + 1]), d = get(stops[std::min(i + 2, n - 1)]);
        return 0.5f * (2 * b + (c - a) * k + (2 * a - 5 * b + 4 * c - d) * (k * k) + (3 * b - a - 3 * c + d) * (k * k * k));
    };
    CameraPose p;
    p.position = curve([](const Stop& s) { return s.at; });
    float3 d = normalize(curve([](const Stop& s) { return s.look; }) - p.position);
    p.yaw = std::atan2(-d.x, -d.z);
    p.pitch = std::asin(d.y);
    return p;
}

namespace {

double percentile(std::vector<double> v, double p) {
    if (v.empty()) return 0;
    std::sort(v.begin(), v.end());
    return v[std::min(v.size() - 1, size_t(p * double(v.size())))];
}
double mean(const std::vector<double>& v) {
    double s = 0;
    for (double x : v) s += x;
    return v.empty() ? 0 : s / double(v.size());
}
NSDictionary* summary(const std::vector<double>& v) {
    return @{@"average" : @(mean(v)), @"fastest_tenth" : @(percentile(v, 0.1)), @"median" : @(percentile(v, 0.5)), @"p99" : @(percentile(v, 0.99)), @"worst" : @(percentile(v, 1))};
}

id<MTLBuffer> read_pixels(id<MTLDevice> device, id<MTLTexture> texture) {
    NSUInteger w = texture.width, h = texture.height, row = w * 4;
    id<MTLBuffer> pixels = [device newBufferWithLength:row * h options:MTLResourceStorageModeShared];
    id<MTLCommandBuffer> c = [[device newCommandQueue] commandBuffer];
    id<MTLBlitCommandEncoder> b = [c blitCommandEncoder];
    [b copyFromTexture:texture sourceSlice:0 sourceLevel:0 sourceOrigin:MTLOriginMake(0, 0, 0) sourceSize:MTLSizeMake(w, h, 1)
                       toBuffer:pixels destinationOffset:0 destinationBytesPerRow:row destinationBytesPerImage:row * h];
    [b endEncoding];
    [c commit];
    [c waitUntilCompleted];
    return pixels;
}

// Draws the light card at each time of day and compares it with the art book.
bool light_matches(Renderer& renderer, Scene& scene, id<MTLDevice> device, id<MTLTexture> target) {
    bool all = true;
    for (int phase = 0; phase < kPhaseCount; ++phase) {
        scene.daylight.set(Phase(phase));
        for (int i = 0; i < 60; ++i)
            @autoreleasepool { renderer.draw(scene, light_card_camera(), 0, target, nil, nullptr); }
        renderer.wait_until_idle();
        id<MTLBuffer> pixels = read_pixels(device, target);
        auto* bytes = static_cast<const uint8_t*>(pixels.contents);
        for (const LightCheck& check : kLightChecks) {
            const int reach = 6, w = int(target.width), cx = int(check.x * float(w)), cy = int(check.y * float(target.height));
            int sum[3] = {};
            for (int y = cy - reach; y <= cy + reach; ++y)
                for (int x = cx - reach; x <= cx + reach; ++x)
                    for (int c = 0; c < 3; ++c) sum[c] += bytes[(y * w + x) * 4 + 2 - c];
            const int n = (2 * reach + 1) * (2 * reach + 1);
            bool ok = true;
            for (int c = 0; c < 3; ++c) ok = ok && std::abs(sum[c] / n - check.rgb[phase][c]) <= kLightCheckTolerance;
            static const char* const names[kPhaseCount] = {"hiding", "hunt", "frenzy"};
            printf("%-6s %-6s %-22s art book %3d %3d %3d, game %3d %3d %3d\n", ok ? "ok" : "FAILED", names[phase], check.name, check.rgb[phase][0], check.rgb[phase][1], check.rgb[phase][2],
                   sum[0] / n, sum[1] / n, sum[2] / n);
            all = all && ok;
        }
    }
    return all;
}

bool save_png(id<MTLDevice> device, id<MTLTexture> texture, NSString* path) {
    NSUInteger w = texture.width, h = texture.height, row = w * 4;
    id<MTLBuffer> pixels = read_pixels(device, texture);
    CGColorSpaceRef space = CGColorSpaceCreateWithName(kCGColorSpaceSRGB);
    CGContextRef context = CGBitmapContextCreate(pixels.contents, w, h, 8, row, space, uint32_t(kCGImageAlphaNoneSkipFirst) | uint32_t(kCGBitmapByteOrder32Little));
    CGImageRef image = CGBitmapContextCreateImage(context);
    CGImageDestinationRef out = CGImageDestinationCreateWithURL((__bridge CFURLRef)[NSURL fileURLWithPath:path], (__bridge CFStringRef)UTTypePNG.identifier, 1, nullptr);
    bool ok = false;
    if (out) {
        CGImageDestinationAddImage(out, image, nullptr);
        ok = CGImageDestinationFinalize(out);
        CFRelease(out);
    }
    CGImageRelease(image);
    CGContextRelease(context);
    CGColorSpaceRelease(space);
    return ok;
}

// The time of day that goes with a screen.
Phase light_for(const HudState& hud) {
    if (!hud.in_match) return Phase::kHiding;
    return hud.stage == Stage::kHiding ? Phase::kHiding : hud.stage == Stage::kFrenzy ? Phase::kFinalFrenzy : Phase::kActiveHunt;
}

// Pictures of the interface: one screen by name, or "all" into a folder.
int picture_screens(const std::vector<std::string>& args, InterfaceHost& host, Renderer& renderer, Scene& scene, id<MTLDevice> device, id<MTLTexture> target) {
    const std::string which = option(args, "--screen", "main");
    const bool all = which == "all";
    const std::vector<std::string> names = all ? SampleMatch::scenes() : std::vector<std::string>{which};
    Settings& s = host.interface().settings;
    s.text_size = std::stoi(option(args, "--text-size", "0"));
    s.solid_panels = has_option(args, "--solid");
    const float2 pixels(float(target.width), float(target.height));
    for (const std::string& name : names) {
        if (!host.sample().set_scene(name, host.interface(), true)) {
            fprintf(stderr, "There is no screen called %s. Use one of:", name.c_str());
            for (const std::string& n : SampleMatch::scenes()) fprintf(stderr, " %s", n.c_str());
            fprintf(stderr, "\n");
            return 1;
        }
        if (!has_option(args, "--phase")) scene.daylight.set(light_for(host.sample().hud()));
        const float time = 2;
        animate(scene, time);
        for (int i = 0; i < 50; ++i)
            @autoreleasepool {
                host.update(1 / 60.f, pixels);
                const CameraPose pose = host.interface().wants_menu_scene() ? host.interface().menu_camera() : tour(std::stof(option(args, "--at", "0.3")));
                renderer.draw(scene, pose, time, target, nil, nullptr);
            }
        renderer.wait_until_idle();
        const std::string to = option(args, "--screenshot", "screenshot.png"), path = all ? to + "/" + name + ".png" : to;
        if (!save_png(device, target, @(path.c_str()))) {
            fprintf(stderr, "Could not write %s\n", path.c_str());
            return 1;
        }
    }
    printf("Wrote %zu %s.\n", names.size(), names.size() == 1 ? "picture" : "pictures");
    return 0;
}

}  // namespace

bool run_offscreen(const std::vector<std::string>& args, int& code) {
    const bool shot = has_option(args, "--screenshot"), bench = has_option(args, "--benchmark"), check = has_option(args, "--light-check");
    if (!shot && !bench && !check) return false;
    code = 1;
    unsigned w = 0, h = 0;
    if (sscanf((check ? std::string("1600x1000") : option(args, "--size", bench ? "3456x2234" : "1920x1200")).c_str(), "%ux%u", &w, &h) != 2 || w < 16 || h < 16 || w > 8192 || h > 8192) {
        fprintf(stderr, "--size must look like 1920x1200\n");
        return true;
    }
    const bool budget = option(args, "--load", "greybox") == "budget";
    const bool card = check || has_option(args, "--light-card");
    Phase phase, from;
    if (!phase_option(args, "--phase", phase) || !phase_option(args, "--from", from)) {
        fprintf(stderr, "--phase and --from must be hiding, hunt or frenzy\n");
        return true;
    }
    Scene scene = card ? make_light_card() : make_greybox(budget ? GreyboxLoad::kFinalArtBudget : GreyboxLoad::kNormal);
    scene.daylight.set(phase);
    if (has_option(args, "--from")) {  // Part way through the change from one phase to the next.
        scene.daylight.set(from);
        scene.daylight.change_to(phase);
        scene.daylight.advance(std::stof(option(args, "--after", "1")));
    }
    id<MTLDevice> device = MTLCreateSystemDefaultDevice();
    std::string error;
    auto renderer = Renderer::create(device, [NSBundle.mainBundle URLForResource:@"shaders" withExtension:@"metallib"], scene, MTLPixelFormatBGRA8Unorm, error);
    if (!renderer) {
        fprintf(stderr, "%s\n", error.c_str());
        return true;
    }
    renderer->resize(w, h);
    MTLTextureDescriptor* d = [MTLTextureDescriptor texture2DDescriptorWithPixelFormat:MTLPixelFormatBGRA8Unorm width:w height:h mipmapped:NO];
    d.usage = MTLTextureUsageRenderTarget;
    d.storageMode = MTLStorageModePrivate;
    id<MTLTexture> target = [device newTextureWithDescriptor:d];

    std::unique_ptr<InterfaceHost> host;
    if (has_option(args, "--screen")) {
        if (!(host = InterfaceHost::create(device, MTLPixelFormatBGRA8Unorm, error))) {
            fprintf(stderr, "%s\n", error.c_str());
            return true;
        }
        renderer->set_overlay(host->overlay());
        if (shot) {
            code = picture_screens(args, *host, *renderer, scene, device, target);
            return true;
        }
        if (!host->sample().set_scene(option(args, "--screen", "hunter-hunt"), host->interface(), true)) {
            fprintf(stderr, "There is no screen with that name\n");
            return true;
        }
    }

    if (check) {
        code = light_matches(*renderer, scene, device, target) ? 0 : 1;
        return true;
    }
    if (shot) {
        CameraPose pose = card ? light_card_camera() : tour(std::stof(option(args, "--at", "0")));
        float time = std::stof(option(args, "--time", "2"));
        if (!card) animate(scene, time);
        for (int i = 0; i < 90; ++i)
            @autoreleasepool { renderer->draw(scene, pose, time, target, nil, nullptr); }
        renderer->wait_until_idle();
        NSString* path = @(option(args, "--screenshot", "screenshot.png").c_str());
        if (!save_png(device, target, path)) {
            fprintf(stderr, "Could not write %s\n", path.UTF8String);
            return true;
        }
        printf("Wrote %s. Bounced light took %.2f s.\n", path.UTF8String, renderer->bake_seconds());
        code = 0;
        return true;
    }

    // First as fast as possible, which shows the frame rate the GPU can sustain. Then one frame at a
    // time, which shows what each part costs without frames overlapping.
    const int flowing = std::max(60, std::stoi(option(args, "--frames", "1200"))), alone = flowing / 2, warm_up = 240;
    std::vector<double> cpu, gpu, apart, passes[kPassCount];
    double last_end = 0;
    uint64_t triangles = 0, shadow_triangles = 0;
    uint32_t draws = 0;
    std::mutex lock;
    for (int i = -warm_up; i < flowing + alone; ++i) {
        @autoreleasepool {
            const bool solo = i >= flowing;
            float progress = solo ? float(i - flowing) / float(alone) : float(std::max(i, 0)) / float(flowing), time = float(i + warm_up) / 120.f;
            animate(scene, time);
            if (host) host->update(1 / 120.f, {float(w), float(h)});
            renderer->draw(scene, tour(progress), time, target, nil, [&, i, solo](const FrameTiming& t) {
                std::lock_guard<std::mutex> hold(lock);
                if (i >= 0) {
                    cpu.push_back(t.cpu_ms);
                    if (!solo && i > 0) apart.push_back((t.gpu_end - last_end) * 1000);
                    if (solo) {
                        gpu.push_back(t.gpu_ms);
                        for (int p = 0; p < kPassCount; ++p) passes[p].push_back(t.pass_ms[p]);
                    }
                    triangles = std::max(triangles, t.triangles);
                    shadow_triangles = std::max(shadow_triangles, t.shadow_triangles);
                    draws = std::max(draws, t.draws);
                }
                last_end = t.gpu_end;
            });
            if (solo) renderer->wait_until_idle();
        }
    }
    renderer->wait_until_idle();
    std::lock_guard<std::mutex> hold(lock);
    NSMutableArray* parts = [NSMutableArray array];
    for (int p = 0; p < kPassCount; ++p) [parts addObject:@{@"name" : @(kPassNames[p]), @"ms" : summary(passes[p])}];
    NSDictionary* report = @{
        @"device" : device.name, @"width" : @(w), @"height" : @(h), @"frames" : @(flowing), @"solo_frames" : @(alone), @"load" : budget ? @"budget" : @"greybox",
        @"cpu_ms" : summary(cpu), @"gpu_ms" : summary(gpu), @"frame_apart_ms" : summary(apart), @"passes" : parts,
        @"most_triangles" : @(triangles), @"most_shadow_triangles" : @(shadow_triangles), @"most_draws" : @(draws), @"lamps" : @(scene.lights.size()),
        @"bake_seconds" : @(renderer->bake_seconds()), @"gpu_memory_mb" : @(double(device.currentAllocatedSize) / 1048576.0),
    };
    NSData* json = [NSJSONSerialization dataWithJSONObject:report options:NSJSONWritingPrettyPrinted | NSJSONWritingSortedKeys error:nil];
    std::string path = option(args, "--report", "");
    if (path.empty()) fwrite(json.bytes, 1, json.length, stdout), putchar('\n');
    else if (![json writeToFile:@(path.c_str()) atomically:YES]) {
        fprintf(stderr, "Could not write %s\n", path.c_str());
        return true;
    }
    code = 0;
    return true;
}

}  // namespace ph
