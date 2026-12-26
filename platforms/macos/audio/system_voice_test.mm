// Has the Mac's own voice say a few lines in silence, and checks that new ones cut off the old ones.
#import <Foundation/Foundation.h>

#import "audio/system_voice.h"
#include "tests/check.h"

using namespace ph;

int main() {
    if (!SystemVoice::available()) return printf("No voice for English here\n"), 77;
    SystemVoice voice(false);
    const auto wait = [&](double seconds, auto done) {  // How long it took.
        NSDate* const begun = [NSDate date];
        while (!done() && -begun.timeIntervalSinceNow < seconds) [NSRunLoop.currentRunLoop runUntilDate:[NSDate dateWithTimeIntervalSinceNow:1.0 / 60]];
        return -begun.timeIntervalSinceNow;
    };
    const auto begins = [&](int lines, double seconds) { return wait(seconds, [&] { return voice.begun() >= lines; }) < seconds; };
    std::string story = "A long story.";
    for (int i = 0; i < 60; ++i) story += " There was a barrel in the village that was not there yesterday.";

    CHECK(!voice.speaking(), "it speaks before anyone asked");
    NSDate* const asked = [NSDate date];
    voice.say({"Main menu", true}, 1);
    CHECK(-asked.timeIntervalSinceNow < 0.01, "the game waits %.0f ms for it", -asked.timeIntervalSinceNow * 1000);
    CHECK(voice.speaking(), "it has something to say now");
    CHECK(begins(1, 60), "it never begins");
    printf("The first line began after %.0f ms\n", -asked.timeIntervalSinceNow * 1000);
    const double short_line = wait(30, [&] { return !voice.speaking(); });
    CHECK(short_line < 30, "it never ends");

    // Lines that can wait come one after the other.
    voice.say({"Play, button", false}, 1), voice.say({"Loadout, button", false}, 1);
    CHECK(begins(3, 30), "only %d of 3 lines", voice.begun());
    wait(30, [&] { return !voice.speaking(); });

    // Walking through a menu fast, each line cuts off the one before.
    voice.say({story, true}, 1);
    CHECK(begins(4, 30), "the story never begins");
    for (int i = 0; i < 5; ++i) voice.say({"Settings, button", true}, 1), wait(0.12, [] { return false; });
    const double rest = wait(60, [&] { return !voice.speaking(); });
    printf("It was done %.1f seconds after the last line\n", rest);
    CHECK(voice.begun() >= 5 && rest < 20, "the story goes on, after %d lines", voice.begun());

    voice.say({story, true}, 1);
    wait(1, [] { return false; });
    voice.say({"", true}, 1);
    const double quiet = wait(20, [&] { return !voice.speaking(); });
    CHECK(quiet < 5, "it takes %.1f seconds to be quiet", quiet);
    const int before = voice.begun();
    voice.say({"Back, button", false}, 1);
    CHECK(begins(before + 1, 30), "it says nothing after it was made quiet");
    return report();
}
