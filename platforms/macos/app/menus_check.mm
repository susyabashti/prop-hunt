#import "app/menus_check.h"

#include <chrono>
#include <cstdio>

#import "app/menu_world.h"
#import "app/offscreen.h"
#include "play/hunters.h"

namespace ph {
namespace {

constexpr float kFrame = 0.02f;
constexpr double kPatience = 60;  // Seconds. GitHub's Macs take a while to make a place.

class Menus {
public:
    bool start(const std::vector<std::string>& args) {
        std::string error;
        const std::string content = content_folder(args);
        kinds_ = load_hunter_kinds(content, error);
        std::unique_ptr<MenuWorld> first;
        id<MTLDevice> device = MTLCreateSystemDefaultDevice();
        if (kinds_.size() > 1) first = MenuWorld::make(device, MTLPixelFormatBGRA8Unorm, content, look(0, 0), error);
        if (!first) return fprintf(stderr, "%s\n", error.c_str()), false;
        keeper_ = std::make_unique<MenuKeeper>(device, MTLPixelFormatBGRA8Unorm, content, nullptr, std::move(first));
        return true;
    }

    MenuLook look(size_t hunter, int weapon) const { return {kinds_[hunter % kinds_.size()], weapon, {}}; }
    const MenuLook& there() const { return keeper_->world().look; }

    // One frame of the menus. As in the game, the choice is gone after it, and something else is in its place.
    void frame(const MenuLook& wanted, const MenuLook& after) {
        choice_ = wanted;
        keeper_->want(choice_, kFrame);
        choice_ = after;
        [NSRunLoop.mainRunLoop runUntilDate:[NSDate dateWithTimeIntervalSinceNow:double(kFrame)]];
    }
    void stay(const MenuLook& wanted, const MenuLook& after, double seconds) {
        for (double t = 0; t < seconds; t += double(kFrame)) frame(wanted, after);
    }
    bool arrives(const MenuLook& wanted, const MenuLook& after) {
        const auto began = std::chrono::steady_clock::now();
        while (!(there() == wanted) && std::chrono::duration<double>(std::chrono::steady_clock::now() - began).count() < kPatience) frame(wanted, after);
        return there() == wanted;
    }

private:
    std::vector<HunterKind> kinds_;
    std::unique_ptr<MenuKeeper> keeper_;
    MenuLook choice_;
};

}  // namespace

int check_menus(const std::vector<std::string>& args) {
    int wrong = 0;
    const auto expect = [&](bool good, const char* what) {
        printf("%s  %s\n", good ? "good " : "WRONG", what);
        fflush(stdout);
        wrong += !good;
    };
    @autoreleasepool {
        Menus m;
        if (!m.start(args)) return 1;
        const MenuLook other = m.look(1, 1);
        expect(m.arrives(m.look(0, 2), other), "Another weapon arrives, and not what took its place in memory");

        // Someone who cannot be drawn. The game crashed here, a moment after the choice was made.
        MenuLook nobody = m.look(0, 0);
        nobody.hunter.id = "nobody", nobody.hunter.model = "a file with a long name that is not there.glb";
        m.stay(nobody, other, 3);
        expect(m.there() == m.look(0, 2), "The menus go on as they were when somebody cannot be drawn");
        expect(m.arrives(other, m.look(0, 0)), "The next choice arrives after that");

        // Through many of them, faster and slower than they can be made.
        for (int i = 0; i < 24; ++i) m.stay(m.look(size_t(i), i % 4), other, i % 3 == 0 ? 0.5 : 0.1);
        expect(m.arrives(m.look(1, 3), other), "After many quick changes the last one is there");
    }
    return wrong ? 1 : 0;
}

}  // namespace ph
