#import "app/pad_rumble.h"

#import <CoreHaptics/CoreHaptics.h>
#import <GameController/GameController.h>

#include <algorithm>
#include <cmath>
#include <mutex>
#include <utility>

// One motor. It is only used on the queue it was made with.
@interface PadMotor : NSObject
- (instancetype)initWithEngine:(CHHapticEngine*)engine sharpness:(float)sharpness queue:(dispatch_queue_t)queue;
- (void)run:(float)strength;
@end

@implementation PadMotor {
    CHHapticEngine* _engine;
    id<CHHapticPatternPlayer> _player;
    float _sharpness;
    BOOL _started, _running, _broken;
}

- (instancetype)initWithEngine:(CHHapticEngine*)engine sharpness:(float)sharpness queue:(dispatch_queue_t)queue {
    if (!(self = [super init])) return nil;
    _engine = engine;
    _sharpness = sharpness;
    engine.playsHapticsOnly = YES;
    engine.autoShutdownEnabled = YES;  // The system stops it when nothing has moved for a while, to spare the battery.
    __weak PadMotor* weak = self;
    engine.stoppedHandler = ^(CHHapticEngineStoppedReason) { dispatch_async(queue, ^{ [weak stopped]; }); };
    engine.resetHandler = ^{ dispatch_async(queue, ^{ [weak stopped]; }); };
    return self;
}

- (void)stopped {
    _player = nil;
    _started = _running = NO;
}

- (void)run:(float)strength {
    if (_broken || (strength <= 0 && !_running)) return;
    if (strength <= 0) {
        [_player stopAtTime:CHHapticTimeImmediate error:nil];
        _running = NO;
        return;
    }
    NSError* error = nil;
    if (!_started && !(_started = [_engine startAndReturnError:&error])) return [self giveUp:error];
    if (!_player) {
        // One long buzz at full strength, which is then turned up and down.
        CHHapticEvent* const buzz = [[CHHapticEvent alloc] initWithEventType:CHHapticEventTypeHapticContinuous
                                                                  parameters:@[[[CHHapticEventParameter alloc] initWithParameterID:CHHapticEventParameterIDHapticIntensity value:1],
                                                                               [[CHHapticEventParameter alloc] initWithParameterID:CHHapticEventParameterIDHapticSharpness value:_sharpness]]
                                                                relativeTime:0
                                                                    duration:GCHapticDurationInfinite];
        CHHapticPattern* const pattern = [[CHHapticPattern alloc] initWithEvents:@[buzz] parameters:@[] error:&error];
        _player = pattern ? [_engine createPlayerWithPattern:pattern error:&error] : nil;
        if (!_player) return [self giveUp:error];
    }
    [_player sendParameters:@[[[CHHapticDynamicParameter alloc] initWithParameterID:CHHapticDynamicParameterIDHapticIntensityControl value:strength relativeTime:0]]
                     atTime:CHHapticTimeImmediate
                      error:nil];
    if (!_running) _running = [_player startAtTime:CHHapticTimeImmediate error:nil];
}

- (void)giveUp:(NSError*)error {
    NSLog(@"The controller does not vibrate: %@", error.localizedDescription);
    _broken = YES;
}
@end

namespace ph {

struct PadRumble::Shared {
    std::mutex mutex;             // For the first three.
    GCController* wanted_pad = nil;
    Motors wanted;
    bool waiting = false;         // The queue has been asked to look at them.

    // Only for the queue.
    GCController* pad = nil;
    PadMotor *heavy = nil, *light = nil;

    void take_up(GCController* now, dispatch_queue_t queue) {
        [heavy run:0];
        [light run:0];
        heavy = light = nil;
        pad = now;
        GCDeviceHaptics* const haptics = pad.haptics;
        auto motor = [&](GCHapticsLocality place, float sharpness) -> PadMotor* {
            CHHapticEngine* const engine = [haptics.supportedLocalities containsObject:place] ? [haptics createEngineWithLocality:place] : nil;
            return engine ? [[PadMotor alloc] initWithEngine:engine sharpness:sharpness queue:queue] : nil;
        };
        heavy = motor(GCHapticsLocalityLeftHandle, 0.1f);
        light = motor(GCHapticsLocalityRightHandle, 0.7f);
        if (!heavy && !light) heavy = motor(GCHapticsLocalityDefault, 0.4f);
    }

    void look(dispatch_queue_t queue) {
        GCController* now;
        Motors motors;
        {
            std::lock_guard lock(mutex);
            now = wanted_pad, motors = wanted, waiting = false;
        }
        if (now != pad) take_up(now, queue);
        if (heavy && light) {
            [heavy run:motors.heavy];
            [light run:motors.light];
        } else {
            PadMotor* const only = heavy ? heavy : light;
            [only run:std::max(motors.heavy, 0.7f * motors.light)];
        }
    }
};

PadRumble::PadRumble()
    : shared_(std::make_shared<Shared>()),
      queue_(dispatch_queue_create("rumble", dispatch_queue_attr_make_with_qos_class(DISPATCH_QUEUE_SERIAL, QOS_CLASS_USER_INTERACTIVE, 0))) {}

PadRumble::~PadRumble() {
    const std::shared_ptr<Shared> shared = shared_;
    const dispatch_queue_t queue = queue_;
    dispatch_sync(queue, ^{ shared->take_up(nil, queue); });
}

void PadRumble::run(Motors m) {
    // Nobody feels a smaller change than this.
    const bool still = m.heavy < 0.02f && m.light < 0.02f, was_still = last_.heavy == 0 && last_.light == 0;
    if (still) m = {};
    if (still ? was_still : std::fabs(m.heavy - last_.heavy) < 0.02f && std::fabs(m.light - last_.light) < 0.02f) return;
    last_ = m;
    std::lock_guard lock(shared_->mutex);
    shared_->wanted_pad = GCController.current;
    shared_->wanted = m;
    if (std::exchange(shared_->waiting, true)) return;
    const std::shared_ptr<Shared> shared = shared_;
    const dispatch_queue_t queue = queue_;
    dispatch_async(queue, ^{ shared->look(queue); });
}

}  // namespace ph
