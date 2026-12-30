#import "app/hitch_check.h"

#include <pthread.h>

#include <algorithm>
#include <array>
#include <atomic>
#include <chrono>
#include <cstdio>
#include <mutex>
#include <thread>

#import "app/interface_host.h"
#import "app/match_world.h"
#import "app/menu_world.h"
#import "app/offscreen.h"
#include "play/hunters.h"
#include "play/rehearsal.h"

namespace ph {
namespace {

using Clock = std::chrono::steady_clock;
constexpr double kPace = 1.0 / 120;  // Seconds from one picture to the next.
double ms_since(Clock::time_point then) { return std::chrono::duration<double, std::milli>(Clock::now() - then).count(); }

// Pictures that are due one after another, as on a screen.
class Paced {
public:
    void begin(const char* stage) {
        const std::lock_guard hold(lock_);
        stages_.push_back({stage, {}, {}});
        last_end_ = 0;
        due_ = Clock::now();
    }
    // Waits until the next picture is due. `make` hands it over, with what to call once the chip is done.
    void frame(const std::function<void(std::function<void(const FrameTiming&)>)>& make) {
        due_ = std::max(due_ + std::chrono::duration_cast<Clock::duration>(std::chrono::duration<double>(kPace)), Clock::now() - std::chrono::milliseconds(1));
        std::this_thread::sleep_until(due_);
        const auto began = Clock::now();
        const size_t stage = stages_.size() - 1;
        @autoreleasepool {
            make([this, stage](const FrameTiming& t) {
                const std::lock_guard hold(lock_);
                if (t.gpu_end <= 0) return void(last_end_ = 0);
                if (last_end_ > 0 && stage + 1 == stages_.size()) stages_[stage].apart.push_back((t.gpu_end - last_end_) * 1000);
                last_end_ = t.gpu_end;
            });
        }
        const std::lock_guard hold(lock_);
        stages_.back().here.push_back(ms_since(began));
    }
    void report() {
        const std::lock_guard hold(lock_);
        printf("%-36s %8s %10s %14s %18s\n", "", "pictures", "late", "longest wait", "longest work here");
        for (Stage& s : stages_) {
            // Due every 8.3 ms, so half a turn more means that a screen at 120 Hz would have shown the one before again.
            const auto late = std::count_if(s.apart.begin(), s.apart.end(), [](double ms) { return ms > kPace * 1500; });
            const auto most = [](const std::vector<double>& all) { return all.empty() ? 0 : *std::max_element(all.begin(), all.end()); };
            printf("%-36s %8zu %10ld %11.1f ms %15.1f ms\n", s.name, s.apart.size(), long(late), most(s.apart), most(s.here));
        }
    }

private:
    struct Stage {
        const char* name;
        std::vector<double> apart, here;  // From one finished picture to the next, and what this thread took for each. In ms.
    };
    std::vector<Stage> stages_;
    std::mutex lock_;
    double last_end_ = 0;
    Clock::time_point due_;
};

}  // namespace

int check_hitches(const std::vector<std::string>& args) {
    unsigned w = 0, h = 0;
    if (sscanf(option(args, "--size", "3456x2234").c_str(), "%ux%u", &w, &h) != 2 || w < 16 || h < 16 || w > 8192 || h > 8192) return fprintf(stderr, "--size must look like 1920x1200\n"), 1;
    MapId map = MapId::kVillage;
    for (int i = 0; i < kMapCount; ++i)
        if (option(args, "--map", "") == map_folder(MapId(i))) map = MapId(i);
    // As the thread of a window has. macOS does not give that to a program without one, whatever it asks for by name.
    sched_param window = {.sched_priority = 47};
    pthread_setschedparam(pthread_self(), SCHED_OTHER, &window);
    id<MTLDevice> device = MTLCreateSystemDefaultDevice();
    const MTLPixelFormat format = MTLPixelFormatBGR10A2Unorm;
    const std::string content = content_folder(args);
    std::string error;
    const auto failed = [&] { return fprintf(stderr, "%s\n", error.c_str()), 1; };

    // As the game starts: the place behind the menus on another thread, then the interface.
    const auto started = Clock::now();
    const std::vector<HunterKind> kinds = load_hunter_kinds(content, error);
    if (kinds.empty()) return failed();
    const auto menus = MenuWorld::make(device, format, content, menu_look(Profile(), kinds), error);
    if (!menus) return failed();
    const double place = ms_since(started);
    const auto host = InterfaceHost::create(device, format, content, error);
    if (!host) return failed();
    host->start_sound(content, false);
    host->show_sample("main", true);
    std::array<id<MTLTexture>, 3> targets;  // As many as a window has.
    for (id<MTLTexture> __strong& t : targets) {
        MTLTextureDescriptor* d = [MTLTextureDescriptor texture2DDescriptorWithPixelFormat:format width:w height:h mipmapped:NO];
        d.usage = MTLTextureUsageRenderTarget;
        d.storageMode = MTLStorageModePrivate;
        t = [device newTextureWithDescriptor:d];
    }
    DrawOptions in_menus, in_match;
    in_menus.less_when_blurred = true;

    Paced paced;
    int frame = 0;
    const auto draw = [&](Renderer& r, const Scene& scene, const CameraPose& camera, std::function<void(const FrameTiming&)> done) {
        r.draw(scene, camera, float(frame) / 120, targets[size_t(frame % 3)], nil, std::move(done));
        ++frame;
    };
    const auto draw_menus = [&](MenuWorld& m) {
        paced.frame([&](auto done) {
            host->show(1 / 120.f, {float(w), float(h)}, host->menu(), host->hud());
            m.show->update(m.scene, host->interface().menu_shot(), 1 / 120.f);
            draw(*m.renderer, m.scene, m.show->camera(), done);
        });
    };
    // The menus go on until `job` is done.
    const auto meanwhile = [&](const char* stage, const std::function<void()>& job) {
        std::atomic<bool> done = false;
        paced.begin(stage);
        dispatch_group_t group = dispatch_group_create();
        dispatch_group_async(group, dispatch_get_global_queue(QOS_CLASS_USER_INITIATED, 0), ^{
            @autoreleasepool { job(); }
        });
        dispatch_group_notify(group, dispatch_get_global_queue(QOS_CLASS_USER_INTERACTIVE, 0), [&done] { done = true; });
        while (!done) draw_menus(*menus);
    };

    menus->renderer->set_overlay(host->overlay());
    menus->renderer->set_options(in_menus);
    menus->renderer->resize(w, h);
    {
        paced.begin("The first second of the menus");
        draw_menus(*menus);
        menus->renderer->wait_until_idle();
    }
    printf("The place behind the menus took %.0f ms, and the first picture was there after %.0f ms\n", place, ms_since(started));
    for (int i = 0; i < 120; ++i) draw_menus(*menus);
    paced.begin("The menus on their own");
    for (int i = 0; i < 240; ++i) draw_menus(*menus);

    std::unique_ptr<MatchWorld> world;
    meanwhile("The menus while a map loads", [&] { world = MatchWorld::make(device, format, content, map, {}, error); });
    if (!world) return failed();
    world->renderer->set_overlay(host->overlay());

    int moments = 0;
    const bool played = rehearse(content, map, Team::kHunters, world->scene, *world->show, [&](const Session& session, const char*) {
        if (++moments > 480) return;  // Later on, the match's own thread would be counted too.
        if (moments == 1) paced.begin("Into the match, 1 second");
        if (moments == 121) paced.begin("The next 3 seconds");
        paced.frame([&](auto done) {
            if (moments == 1) {
                menus->renderer->rest();
                world->renderer->set_options(in_match);
                world->renderer->resize(w, h);
            }
            host->show(1 / 120.f, {float(w), float(h)}, host->menu(), session.hud());
            draw(*world->renderer, world->scene, world->show->camera(), done);
        });
    }, error, [&](const Scene& s, uint32_t image) { return world->renderer->in_full(s, image); });
    if (!played) return failed();
    world->renderer->wait_until_idle();

    host->show_sample("main", true);
    paced.begin("Back in the menus, 1 second");
    for (int i = 0; i < 120; ++i) {
        if (i == 0) world->renderer->rest(), menus->renderer->resize(w, h);
        draw_menus(*menus);
    }
    std::unique_ptr<MenuWorld> other;
    MenuLook other_look = menus->look;
    if (kinds.size() > 1) other_look.hunter = kinds[1];
    meanwhile("The menus while another Hunter loads", [&] { other = MenuWorld::make(device, format, content, other_look, error); });
    if (!other) return failed();
    menus->renderer->wait_until_idle();
    paced.report();
    return 0;
}

}  // namespace ph
