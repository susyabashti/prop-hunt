#import <AppKit/AppKit.h>

#import "app/effects_pictures.h"
#import "app/game_window.h"
#import "app/match_pictures.h"
#import "app/offscreen.h"
#import "app/own_files.h"

int main(int argc, const char** argv) {
    @autoreleasepool {
        std::vector<std::string> args(argv + 1, argv + argc);
        // Options are for working on the game, and some of them swap its files for others. The copies that players get have none.
        if (ph::is_players_copy()) {
            if (args == std::vector<std::string>{"--check-files"}) return ph::check_own_files();
            args.clear();
        }
        // Tests, pictures and the steps of a build stay out of the Dock. The Mac reads this as soon as the app first asks it for
        // anything, and NSApplication's activationPolicy comes too late: the icon jumps in and out again. A window changes it back.
        if (!args.empty()) [(NSMutableDictionary*)NSBundle.mainBundle.infoDictionary setObject:@YES forKey:@"LSBackgroundOnly"];
        int code = 0;
        if (ph::run_offscreen(args, code) || ph::run_match(args, code) || ph::run_effects(args, code)) return code;
        NSApplication* app = NSApplication.sharedApplication;
        GameAppDelegate* delegate = [[GameAppDelegate alloc] initWithArguments:args];
        app.delegate = delegate;
        [app run];
    }
    return 0;
}
