#import "audio/system_voice.h"

#import <AVFAudio/AVFAudio.h>
#import <Foundation/Foundation.h>

#include <algorithm>
#include <atomic>

// Counts what the synthesizer begins to say.
@interface PHVoiceListener : NSObject <AVSpeechSynthesizerDelegate> {
@public
    std::atomic<int> begun;
}
@end
@implementation PHVoiceListener
- (void)speechSynthesizer:(AVSpeechSynthesizer*)synthesizer didStartSpeechUtterance:(AVSpeechUtterance*)utterance {
    ++begun;
}
@end

namespace ph {
namespace {

// The game is in English, so a voice for another language would be hard to follow. Players whose Mac speaks a kind of
// English keep that one.
AVSpeechSynthesisVoice* english() {
    NSString* const here = [AVSpeechSynthesisVoice currentLanguageCode];
    AVSpeechSynthesisVoice* const own = [here hasPrefix:@"en"] ? [AVSpeechSynthesisVoice voiceWithLanguage:here] : nil;
    return own ?: [AVSpeechSynthesisVoice voiceWithLanguage:@"en-US"];
}

}  // namespace

// Finding the voice and starting to speak can take longer than a frame, so all of it happens on a queue of its own.
struct SystemVoice::Parts {
    dispatch_queue_t queue = dispatch_queue_create("read menus aloud", dispatch_queue_attr_make_with_qos_class(DISPATCH_QUEUE_SERIAL, QOS_CLASS_USER_INITIATED, 0));
    AVSpeechSynthesizer* synthesizer;                 // Only used on the queue, like the voice.
    AVSpeechSynthesisVoice* voice;
    PHVoiceListener* listener = [PHVoiceListener new];
    bool aloud = false;
    std::atomic<int> waiting{0};                      // Lines the queue has not handed over yet.
    std::atomic<bool> speaking{false}, looking{false};
};

SystemVoice::SystemVoice(bool aloud) : parts_(std::make_shared<Parts>()) {
    const std::shared_ptr<Parts> p = parts_;  // The queue may still use them after the end of this.
    p->aloud = aloud;
    dispatch_async(p->queue, ^{
        p->voice = english();
        p->synthesizer = [AVSpeechSynthesizer new];
        p->synthesizer.delegate = p->listener;
    });
}

SystemVoice::~SystemVoice() {
    const std::shared_ptr<Parts> p = parts_;
    dispatch_async(p->queue, ^{ [p->synthesizer stopSpeakingAtBoundary:AVSpeechBoundaryImmediate]; });
}

void SystemVoice::say(const SpokenLine& line, float volume) {
    const std::shared_ptr<Parts> p = parts_;
    NSString* const text = @(line.text.c_str());
    const bool at_once = line.at_once;
    ++p->waiting;
    dispatch_async(p->queue, ^{
        if (at_once) [p->synthesizer stopSpeakingAtBoundary:AVSpeechBoundaryImmediate];
        if (text.length) {
            AVSpeechUtterance* const words = [AVSpeechUtterance speechUtteranceWithString:text];
            words.voice = p->voice;
            words.volume = p->aloud ? std::clamp(volume, 0.f, 1.f) : 0;
            words.prefersAssistiveTechnologySettings = p->aloud;
            [p->synthesizer speakUtterance:words];
        }
        p->speaking = p->synthesizer.speaking;
        --p->waiting;
    });
}

bool SystemVoice::speaking() const {
    const std::shared_ptr<Parts> p = parts_;
    if (!p->looking.exchange(true))
        dispatch_async(p->queue, ^{
            p->speaking = p->synthesizer.speaking;
            p->looking = false;
        });
    return p->waiting > 0 || p->speaking;
}

int SystemVoice::begun() const { return parts_->listener->begun; }

bool SystemVoice::available() { return english() != nil; }

}  // namespace ph
