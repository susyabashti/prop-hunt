// Opens the Mac's sound output for a moment and checks that it asks for samples at the right pace.
// Plays silence, so that nobody is startled. With a content folder it plays the whistles of the sound settings.
#import <Foundation/Foundation.h>

#include <atomic>

#import "audio/sound_output.h"
#include "audio/game_audio.h"
#include "tests/check.h"

using namespace ph;

int main(int argc, char** argv) {
    std::string error;
    auto audio = std::make_unique<GameAudio>();
    const bool aloud = argc > 1;
    if (aloud) {
        CHECK(audio->open(argv[1], error), "%s", error.c_str());
        audio->bank().wait();
    }
    std::atomic<int> frames{0}, calls{0}, longest{0};
    std::unique_ptr<SoundOutput> output = SoundOutput::start([&](float* out, int n) {
        audio->render(out, n);
        frames += n, ++calls;
        if (n > longest) longest = n;
    }, error);
    if (!output) {
        printf("No sound output here: %s\n", error.c_str());
        return 0;
    }
    [NSThread sleepForTimeInterval:0.3];  // Let it get going.
    const int before = frames;
    const Settings settings;
    const double seconds = aloud ? 8 : 1;
    NSDate* begun = [NSDate date];
    if (aloud) audio->in_menus(settings, 0), audio->test_whistle();
    while (-begun.timeIntervalSinceNow < seconds) {
        [NSRunLoop.currentRunLoop runUntilDate:[NSDate dateWithTimeIntervalSinceNow:1.0 / 60]];
        if (aloud) audio->in_menus(settings, 1.f / 60);
    }
    const double rate = (frames - before) / -begun.timeIntervalSinceNow;
    printf("%.0f samples a second in steps of up to %d, heard after %.0f ms\n", rate, longest.load(), output->seconds_late() * 1000);
    CHECK(output->running() && rate > 46000 && rate < 50000, "the pace is wrong");
    output.reset();
    const int after = calls;
    [NSThread sleepForTimeInterval:0.1];
    CHECK(calls == after, "it still asks for samples after the end");
    return report();
}
