#import <AppKit/AppKit.h>

#import "app/effects_pictures.h"
#import "app/game_window.h"
#import "app/match_pictures.h"
#import "app/offscreen.h"

int main(int argc, const char** argv) {
    @autoreleasepool {
        std::vector<std::string> args(argv + 1, argv + argc);
        int code = 0;
        if (ph::run_offscreen(args, code) || ph::run_match(args, code) || ph::run_effects(args, code)) return code;
        NSApplication* app = NSApplication.sharedApplication;
        GameAppDelegate* delegate = [[GameAppDelegate alloc] initWithArguments:args];
        app.delegate = delegate;
        [app run];
    }
    return 0;
}
