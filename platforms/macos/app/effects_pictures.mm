#import "app/effects_pictures.h"

#import <Metal/Metal.h>

#include <algorithm>

#import "app/offscreen.h"
#import "metal/renderer.h"
#include "play/effects_stage.h"

namespace ph {
namespace {

constexpr double kBudget = 0.8;  // Milliseconds, from docs/architecture/performance-budget.md.

double middle(std::vector<double> v) {
    if (v.empty()) return 0;
    std::nth_element(v.begin(), v.begin() + long(v.size() / 2), v.end());
    return v[v.size() / 2];
}

// What the effects add to one frame, in milliseconds.
struct Cost {
    float at;       // Seconds since the scene began.
    double all;
    double light;   // The part that is the light of flashes on everything around.
    double work;    // What the processor needed for all effects, before anything is drawn.
    size_t sprites, flashes, clouds;
};

}  // namespace

bool run_effects(const std::vector<std::string>& args, int& code) {
    const bool pictures = has_option(args, "--effects-pictures"), bench = has_option(args, "--effects-benchmark");
    if (!pictures && !bench) return false;
    code = 1;
    unsigned w = 0, h = 0;
    if (sscanf(option(args, "--size", bench ? "3456x2234" : "1600x1000").c_str(), "%ux%u", &w, &h) != 2 || w < 16 || h < 16 || w > 8192 || h > 8192) {
        fprintf(stderr, "--size must look like 1600x1000\n");
        return true;
    }
    Phase phase;
    if (!phase_option(args, "--phase", phase)) {
        fprintf(stderr, "--phase must be hiding, hunt or frenzy\n");
        return true;
    }
    id<MTLDevice> device = MTLCreateSystemDefaultDevice();
    Scene scene;
    std::string error;
    const std::unique_ptr<EffectsStage> stage = EffectsStage::create(content_folder(args), scene, error);
    std::unique_ptr<Renderer> renderer;
    if (stage) renderer = Renderer::create(device, [NSBundle.mainBundle URLForResource:@"shaders" withExtension:@"metallib"], scene, MTLPixelFormatBGRA8Unorm, error);
    if (!renderer) {
        fprintf(stderr, "%s\n", error.c_str());
        return true;
    }
    scene.daylight.set(phase);
    renderer->resize(w, h);
    MTLTextureDescriptor* d = [MTLTextureDescriptor texture2DDescriptorWithPixelFormat:MTLPixelFormatBGRA8Unorm width:w height:h mipmapped:NO];
    d.usage = MTLTextureUsageRenderTarget;
    d.storageMode = MTLStorageModePrivate;
    id<MTLTexture> target = [device newTextureWithDescriptor:d];

    if (pictures) {
        int saved = 0;
        const std::string folder = option(args, "--effects-pictures", ".");
        stage->film = option(args, "--film", "");
        stage->play(scene, [&](const CameraPose& camera, float seconds, const char* picture) {
            @autoreleasepool {
                renderer->draw(scene, camera, seconds, target, nil, nullptr);
                if (!picture) return;
                renderer->wait_until_idle();
                NSString* path = [NSString stringWithFormat:@"%s/%s.png", folder.c_str(), picture];
                if (save_png(device, target, path)) ++saved;
                else fprintf(stderr, "Could not write %s\n", path.UTF8String);
            }
        });
        printf("Wrote %d pictures.\n", saved);
        code = saved > 0 ? 0 : 1;
        return true;
    }

    // Every frame is drawn with its effects, without the light of flashes, and without any, a few times over and one at
    // a time. The differences are what they cost, however fast the chip is running just then.
    std::vector<Cost> cost;
    std::vector<double> frames;
    size_t most = 0;
    const auto time = [&](const CameraPose& camera, float seconds) {
        double ms = 0;
        @autoreleasepool {
            renderer->draw(scene, camera, seconds, target, nil, [&](const FrameTiming& t) { ms = t.gpu_ms; });
            renderer->wait_until_idle();
        }
        return ms;
    };
    double worst = 0;
    float began = -1;
    const std::string without = option(args, "--without", "");  // To find out which part costs how much.
    printf("%s, %ux%u, budget %.1f ms\n", device.name.UTF8String, w, h, kBudget);
    stage->play_busiest(scene, [&](const CameraPose& camera, float seconds, const char* finished) {
        if (without == "clouds") scene.clouds.clear();
        std::erase_if(scene.sprites, [&](const GpuSprite& s) {
            const int kind = int(s.look.x);
            const bool puff = kind == PH_SPRITE_PUFF || kind == PH_SPRITE_WISP, flat = sprite_lies_flat(kind);
            return without == "puffs" ? puff : without == "marks" ? flat : without == "sparks" && !puff && !flat;
        });
        const std::vector<GpuSprite> sprites = scene.sprites;
        const std::vector<GpuFlash> flashes = scene.flashes;
        const auto clouds = scene.clouds;
        most = std::max(most, sprites.size());
        if (began < 0) began = seconds;
        std::vector<double> differences, lights, whole;
        for (int i = 0; i < 5; ++i) {
            scene.sprites = sprites, scene.flashes = flashes, scene.clouds = clouds;
            const double with = time(camera, seconds);
            scene.flashes.clear();
            const double unlit = time(camera, seconds);
            scene.sprites.clear(), scene.clouds.clear();
            differences.push_back(with - time(camera, seconds));
            lights.push_back(with - unlit);
            whole.push_back(with);
        }
        cost.push_back({seconds - began, middle(differences), middle(lights), stage->update_ms, sprites.size(), flashes.size(), clouds.size()});
        frames.push_back(middle(whole));
        if (!finished) return;
        std::sort(cost.begin(), cost.end(), [](const Cost& a, const Cost& b) { return a.all < b.all; });
        std::sort(frames.begin(), frames.end());
        double sum = 0;
        for (const Cost& c : cost) sum += c.all;
        const double high = cost[cost.size() * 95 / 100].all;
        printf("%-16s %.2f ms average, %.2f at the 95th percentile, %.2f worst, up to %zu sprites. The whole frame takes %.2f ms at the 95th percentile, %.2f worst\n",
               finished, sum / double(cost.size()), high, cost.back().all, most, frames[frames.size() * 95 / 100], frames.back());
        for (size_t i = 0; i < 8 && i < cost.size(); ++i) {
            const Cost& c = cost[cost.size() - 1 - i];
            printf("    %.2f ms at %.2f s, %.2f of it the light of %zu flashes, with %zu sprites and %zu clouds\n", c.all, c.at, c.light, c.flashes, c.sprites, c.clouds);
        }
        std::sort(cost.begin(), cost.end(), [](const Cost& a, const Cost& b) { return a.work < b.work; });
        printf("    The processor needs %.2f ms in the middle, %.2f at the 95th percentile, %.2f worst, at %.2f s\n", cost[cost.size() / 2].work, cost[cost.size() * 95 / 100].work, cost.back().work,
               cost.back().at);
        worst = std::max(worst, high);
        cost.clear(), frames.clear(), most = 0, began = -1;
    });
    code = worst <= kBudget ? 0 : 1;
    return true;
}

}  // namespace ph
