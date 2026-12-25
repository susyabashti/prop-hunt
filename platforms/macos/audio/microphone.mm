#import "audio/microphone.h"

#import <AVFAudio/AVFAudio.h>
#import <AVFoundation/AVFoundation.h>

#include <mutex>
#include <utility>

namespace ph {

struct Microphone::Parts {
    Take take;
    dispatch_queue_t queue = dispatch_queue_create("microphone", DISPATCH_QUEUE_SERIAL);
    // Only on the queue.
    bool wanted = false;
    AVAudioEngine* engine = nil;
    id change = nil;
    // From any thread.
    std::mutex mutex;
    std::string problem;

    void fail(std::string why) {
        const std::lock_guard lock(mutex);
        problem = std::move(why);
    }

    void close() {
        if (change) [NSNotificationCenter.defaultCenter removeObserver:change];
        change = nil;
        [engine stop];  // No samples come after this.
        engine = nil;
    }

    static void open(const std::shared_ptr<Parts>& p) {
        p->engine = [[AVAudioEngine alloc] init];
        @try {
            AVAudioInputNode* const input = p->engine.inputNode;
            AVAudioFormat* const format = [input outputFormatForBus:0];
            if (format.sampleRate <= 0 || format.channelCount == 0) return p->fail("This Mac has no microphone"), p->close();
            const Take* const take = &p->take;
            const double rate = format.sampleRate;
            // One channel says enough. They lie in buffers of their own, or take turns in one.
            const int step = format.interleaved ? int(format.channelCount) : 1;
            AVAudioSinkNode* const sink = [[AVAudioSinkNode alloc] initWithReceiverBlock:^OSStatus(const AudioTimeStamp*, AVAudioFrameCount count, const AudioBufferList* heard) {
                const float* const samples = static_cast<const float*>(heard->mBuffers[0].mData);
                if (!samples) return noErr;
                if (step == 1) return (*take)(samples, int(count), rate), noErr;
                float one[256];
                for (int at = 0; at < int(count);) {
                    int n = 0;
                    for (; n < 256 && at < int(count); ++n, ++at) one[n] = samples[at * step];
                    (*take)(one, n, rate);
                }
                return noErr;
            }];
            [p->engine attachNode:sink];
            [p->engine connect:input to:sink format:format];
            NSError* error = nil;
            [p->engine prepare];
            if (![p->engine startAndReturnError:&error]) return p->fail(error.localizedDescription.UTF8String ?: "The microphone did not start"), p->close();
        } @catch (NSException* e) {
            return p->fail(e.reason.UTF8String ?: "The microphone did not start"), p->close();
        }
        // Another microphone was chosen, or this one was unplugged. The new one may have another rate, so begin afresh.
        const std::weak_ptr<Parts> weak = p;
        p->change = [NSNotificationCenter.defaultCenter addObserverForName:AVAudioEngineConfigurationChangeNotification
                                                                    object:p->engine
                                                                     queue:nil
                                                                usingBlock:^(NSNotification*) {
                                                                    const std::shared_ptr<Parts> again = weak.lock();
                                                                    if (!again) return;
                                                                    dispatch_async(again->queue, ^{
                                                                        if (!again->wanted || !again->engine || again->engine.running) return;
                                                                        again->close();
                                                                        open(again);
                                                                    });
                                                                }];
    }
};

Microphone::Microphone(Take take) : parts_(std::make_shared<Parts>()) { parts_->take = std::move(take); }

Microphone::~Microphone() {
    const std::shared_ptr<Parts> p = parts_;
    dispatch_sync(p->queue, ^{
        p->wanted = false;
        p->close();
    });
}

void Microphone::want(bool open) {
    if (open == wanted_) return;
    wanted_ = open;
    const std::shared_ptr<Parts> p = parts_;
    dispatch_async(p->queue, ^{
        p->wanted = open;
        if (open && !p->engine) Parts::open(p);
        if (!open && p->engine) p->close();
    });
}

std::string Microphone::take_problem() {
    const std::lock_guard lock(parts_->mutex);
    return std::exchange(parts_->problem, {});
}

Microphone::Allowed Microphone::allowed() {
    switch ([AVCaptureDevice authorizationStatusForMediaType:AVMediaTypeAudio]) {
        case AVAuthorizationStatusAuthorized: return Allowed::kYes;
        case AVAuthorizationStatusNotDetermined: return Allowed::kNotAsked;
        default: return Allowed::kNo;
    }
}

void Microphone::ask(std::function<void(bool)> then) {
    [AVCaptureDevice requestAccessForMediaType:AVMediaTypeAudio completionHandler:^(BOOL yes) {
        dispatch_async(dispatch_get_main_queue(), ^{ then(yes); });
    }];
}

}  // namespace ph
