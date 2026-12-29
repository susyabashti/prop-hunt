#import "app/memory_check.h"

#include <mach/mach.h>

#include <algorithm>
#include <array>
#include <chrono>
#include <cstdio>

#import "app/interface_host.h"
#import "app/match_world.h"
#import "app/menu_world.h"
#import "app/offscreen.h"
#include "play/hunters.h"
#include "play/rehearsal.h"

namespace ph {
namespace {

using Clock = std::chrono::steady_clock;
constexpr double kLimit = 3000;  // MB. See docs/architecture/performance-budget.md.
constexpr int kOneIn = 30;       // Of the pictures of a match. The rest of it is only played.

// What macOS counts for this program, in MB. What the graphics chip holds is part of it.
double memory() {
    task_vm_info_data_t info;
    mach_msg_type_number_t n = TASK_VM_INFO_COUNT;
    if (task_info(mach_task_self(), TASK_VM_INFO, task_info_t(&info), &n) != KERN_SUCCESS) return 0;
    return double(info.phys_footprint) / 1e6;
}

// The same once it stops falling. What the graphics chip no longer needs is only given back after a second or two.
double settled_memory() {
    double least = memory();
    for (int still = 0, waits = 0; still < 15 && waits < 100; ++waits) {
        [NSThread sleepForTimeInterval:0.1];
        const double now = memory();
        still = now < least - 1 ? 0 : still + 1;
        least = std::min(least, now);
    }
    return least;
}

}  // namespace

int check_memory(const std::vector<std::string>& args) {
    unsigned w = 0, h = 0;
    if (sscanf(option(args, "--size", "3456x2234").c_str(), "%ux%u", &w, &h) != 2 || w < 16 || h < 16 || w > 8192 || h > 8192) return fprintf(stderr, "--size must look like 1920x1200\n"), 1;
    MapId map = MapId::kVillage;
    for (int i = 0; i < kMapCount; ++i)
        if (option(args, "--map", "") == map_folder(MapId(i))) map = MapId(i);
    DrawOptions in_match, in_menus;
    if (!draw_options(args, in_match)) return fprintf(stderr, "--quality must be balanced, high or ultra, and --scale from 0.25 to 1\n"), 1;
    in_match.less_when_blurred = false, in_menus.less_when_blurred = true;
    in_match.frames_between = has_option(args, "--frames-between");

    id<MTLDevice> device = MTLCreateSystemDefaultDevice();
    const MTLPixelFormat format = MTLPixelFormatBGR10A2Unorm;
    const std::string content = content_folder(args);
    std::string error;
    const auto failed = [&] { return fprintf(stderr, "%s\n", error.c_str()), 1; };
    double most = 0;
    const auto say = [&](const char* when) {
        const double now = settled_memory();
        most = std::max(most, now);
        printf("%-34s %5.0f MB, %5.0f of them for the graphics chip\n", when, now, double(device.currentAllocatedSize) / 1e6);
        fflush(stdout);
    };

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
    say("With the interface and the sounds");

    // As in the game: whoever isn't seen any more rests, and the other gets the size of the window.
    int frame = 0;
    const auto draw = [&](Renderer& r, const Scene& scene, const CameraPose& camera) {
        @autoreleasepool { r.draw(scene, camera, float(frame) / 120, targets[size_t(frame % 3)], nil, nullptr); }
        ++frame;
    };
    const auto draw_menus = [&](MenuWorld& menus) {
        host->show(1 / 120.f, {float(w), float(h)}, host->menu(), host->hud());
        menus.show->update(menus.scene, host->interface().menu_shot(), 1 / 120.f);
        draw(*menus.renderer, menus.scene, menus.show->camera());
    };
    const auto since = [](Clock::time_point then) { return std::chrono::duration<double, std::milli>(Clock::now() - then).count(); };

    const std::vector<HunterKind> kinds = load_hunter_kinds(content, error);
    if (kinds.empty()) return failed();
    const auto menus = MenuWorld::make(device, format, content, menu_look(Profile(), kinds), error);
    if (!menus) return failed();
    menus->renderer->set_overlay(host->overlay());
    menus->renderer->set_options(in_menus);
    menus->renderer->resize(w, h);
    for (int i = 0; i < 60; ++i) draw_menus(*menus);
    menus->renderer->wait_until_idle();
    say("In the menus");

    const auto world = MatchWorld::make(device, format, content, map, {}, error);
    if (!world) return failed();
    world->renderer->set_overlay(host->overlay());
    say("With a map waiting");
    for (int round = 0; round < 2; ++round) {
        int moments = 0;
        const bool played = rehearse(content, map, Team::kHunters, world->scene, *world->show, [&](const Session& session, const char*) {
            if (moments++ % kOneIn) return;
            host->show(kOneIn / 120.f, {float(w), float(h)}, host->menu(), session.hud());
            const auto began = Clock::now();
            if (moments == 1) {
                menus->renderer->rest();
                world->renderer->set_options(in_match);
                world->renderer->resize(w, h);
            }
            draw(*world->renderer, world->scene, world->show->camera());
            if (moments == 1) world->renderer->wait_until_idle(), printf("The first picture of the match took %.0f ms\n", since(began));
        }, error, [&](const Scene& s, uint32_t image) { return world->renderer->in_full(s, image); });
        if (!played) return failed();
        world->renderer->wait_until_idle();
        say("In the match");
        host->show_sample("main", true);
        const auto began = Clock::now();
        world->renderer->rest();
        menus->renderer->resize(w, h);
        draw_menus(*menus);
        menus->renderer->wait_until_idle();
        printf("The first picture of the menus took %.0f ms\n", since(began));
        for (int i = 0; i < 60; ++i) draw_menus(*menus);
        menus->renderer->wait_until_idle();
        say("Back in the menus");
    }
    {  // The game makes these next to the old ones, which stay on show until then.
        MenuLook other_look = menus->look;
        other_look.hunter = kinds.back().id == other_look.hunter.id ? kinds.front() : kinds.back();
        const auto other_menus = MenuWorld::make(device, format, content, other_look, error);
        if (!other_menus) return failed();
        say("With another Hunter for the menus");
    }
    Kit kit;
    kit.outfit.hunter = kinds.back().id;
    const auto other_world = MatchWorld::make(device, format, content, map, kit, error);
    if (!other_world) return failed();
    printf("The map took %.2f s, and %.2f s with the other Hunter\n", world->seconds_to_make, other_world->seconds_to_make);
    say("With another Hunter for the map");
    const bool good = most < kLimit;
    printf("%s  The game takes %.0f MB at most, and may take %.0f\n", good ? "good " : "WRONG", most, kLimit);
    return good ? 0 : 1;
}

}  // namespace ph
