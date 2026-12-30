#import "app/match_pictures.h"

#import <Metal/Metal.h>

#include <algorithm>
#include <chrono>
#include <cstdlib>
#include <mutex>
#include <optional>

#import "app/chip_watch.h"
#import "app/interface_host.h"
#import "app/offscreen.h"
#import "metal/renderer.h"
#include "play/rehearsal.h"

namespace ph {
namespace {

void print_times(const char* what, std::vector<double>& ms) {
    if (ms.empty()) return;
    std::sort(ms.begin(), ms.end());
    double sum = 0;
    for (double v : ms) sum += v;
    printf("%-16s %6.2f ms average, %6.2f at the 99th percentile, %6.2f worst\n", what, sum / double(ms.size()), ms[size_t(double(ms.size() - 1) * 0.99)], ms.back());
}

struct TimedFrame {
    int frame;
    double apart;  // Milliseconds since the one before.
    FrameTiming timing;
};

std::vector<int> numbers(const std::string& list) {
    std::vector<int> out;
    for (const char* at = list.c_str(); *at;) {
        char* end = nullptr;
        out.push_back(int(std::strtol(at, &end, 10)));
        if (end == at) return {};
        at = *end == ',' ? end + 1 : end;
    }
    return out;
}

// Where in the match the slowest 1 in 100 frames are, and what in them took longer than it does otherwise.
void print_slowest(std::vector<TimedFrame>& all) {
    if (all.size() < 200) return;
    std::sort(all.begin(), all.end(), [](const TimedFrame& a, const TimedFrame& b) { return a.apart > b.apart; });
    const size_t n = all.size() / 100;
    const auto mean = [&](size_t from, size_t to, auto&& of) {
        double sum = 0;
        for (size_t i = from; i < to; ++i) sum += double(of(all[i]));
        return sum / double(to - from);
    };
    printf("The slowest 1 in 100 frames, and all others:\n");
    // Steps of neighbouring frames overlap on the chip, so these times say what grew and not how the frame adds up.
    for (int p = 0; p < kPassCount; ++p) {
        const auto of = [p](const TimedFrame& f) { return f.timing.pass_ms[p]; };
        const double here = mean(0, n, of), else_ = mean(n, all.size(), of);
        if (here > else_ + 0.1) printf("  %-24s %6.2f ms, %6.2f\n", kPassNames[p], here, else_);
    }
    const auto triangles = [](const TimedFrame& f) { return f.timing.triangles; };
    const auto shadows = [](const TimedFrame& f) { return f.timing.shadow_triangles; };
    printf("  thousand triangles       %6.0f,    %6.0f\n", mean(0, n, triangles) / 1e3, mean(n, all.size(), triangles) / 1e3);
    printf("  the same in shadows      %6.0f,    %6.0f\n", mean(0, n, shadows) / 1e3, mean(n, all.size(), shadows) / 1e3);
    std::vector<int> where;
    for (size_t i = 0; i < n; ++i) where.push_back(all[i].frame);
    std::sort(where.begin(), where.end());
    printf("  They are frames");
    for (size_t i = 0, from = 0; i < n; ++i) {
        if (i + 1 < n && where[i + 1] - where[i] <= 30) continue;
        printf("%s %d to %d (%zu)", from ? "," : "", where[from], where[i], i + 1 - from);
        from = i + 1;
    }
    printf("\n");
}

}  // namespace

bool run_match(const std::vector<std::string>& args, int& code) {
    const bool filming = has_option(args, "--match-film"), pictures = filming || has_option(args, "--match-pictures"), bench = has_option(args, "--match-benchmark");
    const bool caught = filming && option(args, "--moves", "slide") == "caught";  // The other films are of one Hunter.
    if (!pictures && !bench) return false;
    code = 1;
    unsigned w = 0, h = 0;
    if (sscanf(option(args, "--size", bench ? "3456x2234" : filming ? "1280x720" : "1920x1200").c_str(), "%ux%u", &w, &h) != 2 || w < 16 || h < 16 || w > 8192 || h > 8192) {
        fprintf(stderr, "--size must look like 1920x1200\n");
        return true;
    }
    MapId map = MapId::kVillage;
    for (int i = 0; i < kMapCount; ++i)
        if (option(args, "--map", "") == map_folder(MapId(i))) map = MapId(i);
    const Team team = option(args, "--side", "hunter") == "prop" ? Team::kProps : Team::kHunters;
    const std::string content = content_folder(args);
    const bool quick = pictures && has_option(args, "--quick");

    Kit you;
    you.outfit.hunter = option(args, "--hunter-is", "marshal");
    you.outfit.gloves.id = option(args, "--gloves", "");
    for (SkinChoice& s : you.outfit.weapons) s.id = option(args, "--finish", ""), s.wear = float(std::atof(option(args, "--wear", "0").c_str()));

    Film film{.map = map, .moves = option(args, "--moves", "slide"), .from = option(args, "--from", "side"), .outfit = you.outfit};
    const std::string way = option(args, "--sprint", "");
    film.sprint = way == "raised" ? Sprint::kRaised : way == "low" ? Sprint::kLow : Sprint::kEither;
    film.weapon = std::max(0, find_weapon(option(args, "--weapon", "ak-47").c_str()));
    you.loadout.weapon[size_t(weapon_table()[size_t(film.weapon)].slot())] = uint8_t(film.weapon);

    const auto began = std::chrono::steady_clock::now();
    id<MTLDevice> device = MTLCreateSystemDefaultDevice();
    Scene scene;
    std::string error;
    const std::unique_ptr<MatchScene> show = MatchScene::create(content, map, &you, scene, error);
    std::unique_ptr<Renderer> renderer;
    if (show) renderer = Renderer::create(device, [NSBundle.mainBundle URLForResource:@"shaders" withExtension:@"metallib"], scene, MTLPixelFormatBGRA8Unorm, error);
    if (!renderer) {
        fprintf(stderr, "%s\n", error.c_str());
        return true;
    }
    show->caught.fill(std::atoi(option(args, "--caught", "-1").c_str()));
    const double loading = std::chrono::duration<double>(std::chrono::steady_clock::now() - began).count();
    DrawOptions options;
    if (!draw_options(args, options)) {
        fprintf(stderr, "--quality must be balanced, high or ultra, and --scale from 0.25 to 1\n");
        return true;
    }
    renderer->set_options(options);
    renderer->resize(w, h);
    std::unique_ptr<InterfaceHost> hud;
    if ((caught || !filming) && !has_option(args, "--no-hud")) {
        if (!(hud = InterfaceHost::create(device, MTLPixelFormatBGRA8Unorm, content, error))) {
            fprintf(stderr, "%s\n", error.c_str());
            return true;
        }
        renderer->set_overlay(hud->overlay());
    }
    MTLTextureDescriptor* d = [MTLTextureDescriptor texture2DDescriptorWithPixelFormat:MTLPixelFormatBGRA8Unorm width:w height:h mipmapped:NO];
    d.usage = MTLTextureUsageRenderTarget;
    d.storageMode = MTLStorageModePrivate;
    id<MTLTexture> target = [device newTextureWithDescriptor:d];

    const std::vector<int> asked = numbers(option(args, "--frames", ""));  // More frames to save a picture of.
    MenuState menus;
    menus.map = map;  // The interface shows the Props of this map.

    std::mutex lock;
    std::vector<double> gpu, cpu, apart, game;
    std::vector<std::pair<std::string, std::vector<double>>> moments;  // Those of `apart` after each picture that would be taken.
    std::string moment = "start";
    std::vector<std::string> slow;  // Frames that a player would notice.
    std::vector<TimedFrame> timed;
    int lost = 0;
    std::optional<ChipWatch> watch;
    if (bench) watch.emplace();
    double last_end = 0;
    uint64_t triangles = 0, shadow_triangles = 0;
    uint32_t draws = 0;
    int frames = 0, saved = 0;
    auto shown = std::chrono::steady_clock::now();
    const OnFrame on_frame = [&](const Session& session, const char* named) {
        const std::string number = "frame-" + std::to_string(frames);
        const char* picture = pictures && !filming && std::find(asked.begin(), asked.end(), frames) != asked.end() ? number.c_str() : named;
        if (hud) hud->show(1 / 120.f, {float(w), float(h)}, menus, session.hud());
        // What the match itself took since the last frame was handed over.
        if (frames > 240) game.push_back(std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - shown).count());
        // The renderer keeps things from frame to frame, such as shadows. A few frames of the same moment bring it up to date.
        const int times = filming ? (picture ? 2 : frames % 40 == 0) : !quick ? 1 : picture ? 8 : frames % 16 == 0;
        for (int i = 0; i < times; ++i) @autoreleasepool {
            if (pictures) renderer->catch_up(scene);
            renderer->draw(scene, show->camera(), float(frames) / 120, target, nil, [&, frame = frames, now = scene.daylight.weight(scene.daylight.target()) < 1 ? std::string("sun moving") : moment](const FrameTiming& t) {
                std::lock_guard<std::mutex> hold(lock);
                if (t.gpu_end <= 0) {  // The chip was started again, usually after another program's mistake.
                    ++lost, last_end = 0;
                    return;
                }
                if (frame > 240 && last_end > 0) {
                    gpu.push_back(t.gpu_ms);
                    cpu.push_back(t.cpu_ms);
                    apart.push_back((t.gpu_end - last_end) * 1000);
                    if (bench) timed.push_back({frame, apart.back(), t});
                    if (apart.back() > 20 && slow.size() < 20) {
                        char line[160];
                        std::snprintf(line, sizeof line, "%s  %.0f ms, frame %d, %s", clock_at(t.gpu_end).c_str(), apart.back(), frame, now.c_str());
                        slow.push_back(line);
                    }
                    auto same = std::find_if(moments.begin(), moments.end(), [&](const auto& m) { return m.first == now; });
                    if (same == moments.end()) same = moments.insert(same, {now, {}});
                    same->second.push_back(apart.back());
                    triangles = std::max(triangles, t.triangles);
                    shadow_triangles = std::max(shadow_triangles, t.shadow_triangles);
                    draws = std::max(draws, t.draws);
                }
                last_end = t.gpu_end;
            });
            if (picture && pictures && i + 1 == times) {
                renderer->wait_until_idle();
                NSString* path = caught    ? [NSString stringWithFormat:@"%s/%04d-%s.jpg", option(args, "--match-film", ".").c_str(), saved, picture]
                                 : filming ? [NSString stringWithFormat:@"%s/%04d.jpg", option(args, "--match-film", ".").c_str(), saved]
                                           : [NSString stringWithFormat:@"%s/%s-%02d-%s.png", option(args, "--match-pictures", ".").c_str(), team == Team::kProps ? "prop" : "hunter", saved, picture];
                if (save_png(device, target, path)) ++saved;
                else fprintf(stderr, "Could not write %s\n", path.UTF8String);
            }
        }
        ++frames;
        if (named) moment = named;
        shown = std::chrono::steady_clock::now();
    };
    const ShownInFull in_full = [&](const Scene& s, uint32_t image) { return renderer->in_full(s, image); };
    const CatchFilm last{.map = map, .seed = uint32_t(std::atoi(option(args, "--seed", "0").c_str())), .outfit = you.outfit};
    const bool played = caught    ? film_catches(content, last, scene, *show, on_frame, error, in_full)
                        : filming ? shoot_film(content, film, scene, *show, on_frame, error, in_full)
                                  : rehearse(content, map, team, scene, *show, on_frame, error, in_full);
    renderer->wait_until_idle();
    if (!played) {
        fprintf(stderr, "%s\n", error.c_str());
        return true;
    }
    std::lock_guard<std::mutex> hold(lock);
    printf("%s, %ux%u, %d frames, %d pictures\n", device.name.UTF8String, w, h, frames, saved);
    if (bench) {
        print_times("between frames", apart);
        print_times("graphics chip", gpu);
        print_times("drawing", cpu);
        print_times("the match", game);
        printf("at most %.2f million triangles, %.2f million in shadows, %u draws\n", double(triangles) / 1e6, double(shadow_triangles) / 1e6, draws);
        printf("Between frames, after each moment of the match:\n");
        for (auto& [name, ms] : moments) print_times(("  " + name).c_str(), ms);
        print_slowest(timed);
        printf("%zu frames took more than 20 ms, and %d were lost\n", slow.size(), lost);
        for (const std::string& s : slow) printf("  %s\n", s.c_str());
        printf("Other programs on the graphics chip meanwhile:%s\n", watch->others().empty() ? " none" : "");
        for (const auto& [program, seconds] : watch->others()) printf("  %-24s %5.1f s\n", program.c_str(), seconds);
        printf("%.2f s to load, %.0f MB of graphics memory\n", loading, double(device.currentAllocatedSize) / 1048576);
    }
    code = 0;
    return true;
}

}  // namespace ph
