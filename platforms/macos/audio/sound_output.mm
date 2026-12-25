#import "audio/sound_output.h"

#import <AVFAudio/AVFAudio.h>
#import <AudioToolbox/AudioToolbox.h>
#import <CoreAudio/CoreAudio.h>

namespace ph {
namespace {

constexpr UInt32 kFramesAtATime = 256;  // About 5 milliseconds. The usual 512 is easier on the battery and later to the ear.

}  // namespace

struct SoundOutput::Parts {
    Render render;
    AVAudioEngine* engine = nil;
    AVAudioSourceNode* source = nil;
    id change = nil;

    bool begin(std::string& error) {
        UInt32 frames = kFramesAtATime;
        // The system says no when another app needs larger steps. That is fine.
        AudioUnitSetProperty(engine.outputNode.audioUnit, kAudioDevicePropertyBufferFrameSize, kAudioUnitScope_Global, 0, &frames, sizeof frames);
        NSError* problem = nil;
        [engine prepare];
        if ([engine startAndReturnError:&problem]) return true;
        error = problem.localizedDescription.UTF8String ?: "The sound output did not start";
        return false;
    }
};

std::unique_ptr<SoundOutput> SoundOutput::start(Render render, std::string& error) {
    std::unique_ptr<SoundOutput> output(new SoundOutput);
    output->parts_ = std::make_unique<Parts>();
    Parts* p = output->parts_.get();
    p->render = std::move(render);
    p->engine = [[AVAudioEngine alloc] init];
    if ([p->engine.outputNode outputFormatForBus:0].channelCount == 0) return error = "This Mac has no sound output", nullptr;

    // Left and right take turns in one buffer, as the mixer makes them. The engine changes the rate if the device wants another.
    AVAudioFormat* format = [[AVAudioFormat alloc] initWithCommonFormat:AVAudioPCMFormatFloat32 sampleRate:48000 channels:2 interleaved:YES];
    const Render* make = &p->render;
    p->source = [[AVAudioSourceNode alloc] initWithFormat:format
                                              renderBlock:^OSStatus(BOOL*, const AudioTimeStamp*, AVAudioFrameCount count, AudioBufferList* buffers) {
                                                  (*make)(static_cast<float*>(buffers->mBuffers[0].mData), int(count));
                                                  return noErr;
                                              }];
    [p->engine attachNode:p->source];
    [p->engine connect:p->source to:p->engine.mainMixerNode format:[[AVAudioFormat alloc] initStandardFormatWithSampleRate:48000 channels:2]];
    if (!p->begin(error)) return nullptr;

    // Headphones came or went. The engine has stopped, and goes on with the new device.
    p->change = [NSNotificationCenter.defaultCenter addObserverForName:AVAudioEngineConfigurationChangeNotification
                                                                object:p->engine
                                                                 queue:NSOperationQueue.mainQueue
                                                            usingBlock:^(NSNotification*) {
                                                                std::string ignored;
                                                                if (!p->engine.running) p->begin(ignored);
                                                            }];
    return output;
}

SoundOutput::~SoundOutput() {
    if (!parts_) return;
    if (parts_->change) [NSNotificationCenter.defaultCenter removeObserver:parts_->change];
    [parts_->engine stop];
    if (parts_->source) [parts_->engine detachNode:parts_->source];
}

bool SoundOutput::running() const { return parts_->engine.running; }

double SoundOutput::seconds_late() const { return parts_->engine.outputNode.presentationLatency + double(kFramesAtATime) / 48000; }

}  // namespace ph
