#import "app/opening_view.h"

#import <QuartzCore/QuartzCore.h>

#include <atomic>
#include <memory>
#include <mutex>

#import "audio/sound_output.h"
#import "metal/opening_film.h"
#include "audio/game_audio.h"
#include "ui/opening.h"

using namespace ph;

namespace {
constexpr float kFrameRate = 60;           // The game loads at the same time and needs the graphics chip too.
constexpr double kOpensEarly = 0.12;       // The sound of the opening begins before the hole does. See art/opening/sound.py.
constexpr double kNearly = 0.5;
constexpr double kLatestSound = 0.3;       // Wireless headphones can be later than anyone wants to wait.

// Its two sounds. Everything but `play` happens before or after the film.
struct OpeningSound {
    SoundClip film, opens;
    Mixer mixer;
    float volume = 1;
    uint32_t playing = 0;
    std::unique_ptr<SoundOutput> output;   // Last, so that it is gone before what it plays.

    static bool read(const std::string& file, SoundClip& out, std::string& error) {
        NSData* bytes = [NSData dataWithContentsOfFile:@(file.c_str())];
        if (!bytes) return error = file + " is missing", false;
        return decode_clip({static_cast<const uint8_t*>(bytes.bytes), bytes.length}, out, error);
    }
    static std::shared_ptr<OpeningSound> load(const std::string& folder, float volume) {
        const auto s = std::make_shared<OpeningSound>();
        std::string error;
        s->volume = volume;
        if (read(folder + "/film.ogg", s->film, error) && read(folder + "/opens.ogg", s->opens, error))
            s->output = SoundOutput::start([mixer = &s->mixer](float* out, int frames) { mixer->render(out, frames); }, error);
        if (!s->output) return NSLog(@"The opening is silent: %s", error.c_str()), nullptr;
        return s;
    }
    uint32_t play(const SoundClip& clip, double from) { return mixer.play({.clip = &clip, .bus = Bus::kInterface, .gain = volume, .from = float(from), .fade_in = from > 0 ? 0.03f : 0, .importance = 10}); }
};
}  // namespace

@interface OpeningView () <CAMetalDisplayLinkDelegate>
@end

@implementation OpeningView {
    Opening::Choices _choices;
    std::unique_ptr<OpeningFilm> _film;
    std::shared_ptr<OpeningSound> _sound;
    id<MTLCommandQueue> _queue;
    NSTimer* _timer;
    std::atomic<bool> _stopped;
    BOOL _ready, _skipped, _toldNearly, _playedOpens;

    std::mutex _lock;                     // The thread that draws reads this too.
    std::unique_ptr<Opening> _opening;    // Null until everything it needs is there.
}

- (instancetype)initWithFrame:(NSRect)frame whole:(BOOL)whole settings:(const Settings&)settings content:(const std::string&)content {
    if (!(self = [super initWithFrame:frame])) return nil;
    self.wantsLayer = YES;
    self.layerContentsRedrawPolicy = NSViewLayerContentsRedrawNever;
    self.autoresizingMask = NSViewWidthSizable | NSViewHeightSizable;
    _choices = {.whole = bool(whole), .still = settings.reduce_motion, .soft = settings.soften_flashes};
    id<MTLDevice> device = ((CAMetalLayer*)self.layer).device;
    _queue = [device newCommandQueue];
    const std::string folder = content + "/ui/opening";
    const float volume = _choices.still ? 0 : slider(settings.volume, Settings().volume);
    dispatch_async(dispatch_get_global_queue(QOS_CLASS_USER_INTERACTIVE, 0), ^{
        std::string error;
        std::unique_ptr<OpeningFilm> film = OpeningFilm::create(device, [NSBundle.mainBundle URLForResource:@"shaders" withExtension:@"metallib"], folder, error);
        const std::shared_ptr<OpeningSound> sound = film && volume > 0 ? OpeningSound::load(folder, volume) : nullptr;
        OpeningFilm* const made = film.release();
        NSString* const problem = @(error.c_str());
        dispatch_async(dispatch_get_main_queue(), ^{ [self beginWith:made sound:sound problem:problem]; });
    });
    return self;
}

- (CALayer*)makeBackingLayer {
    CAMetalLayer* layer = [CAMetalLayer layer];
    layer.device = MTLCreateSystemDefaultDevice();
    layer.pixelFormat = OpeningFilm::kFormat;
    layer.framebufferOnly = YES;
    layer.opaque = NO;  // The game is seen through it at the end.
    CGColorSpaceRef space = CGColorSpaceCreateWithName(kCGColorSpaceSRGB);
    layer.colorspace = space;
    CGColorSpaceRelease(space);
    return layer;
}
- (NSView*)hitTest:(NSPoint)point { return nil; }  // The view behind it reports all input.
- (void)fitDrawable {
    const CGFloat scale = self.window ? self.window.backingScaleFactor : 2;
    CAMetalLayer* const layer = (CAMetalLayer*)self.layer;
    layer.contentsScale = scale;
    layer.drawableSize = CGSizeMake(std::max(16.0, self.bounds.size.width * scale), std::max(16.0, self.bounds.size.height * scale));
}
- (void)setFrameSize:(NSSize)size {
    [super setFrameSize:size];
    [self fitDrawable];
}
- (void)viewDidMoveToWindow {
    [super viewDidMoveToWindow];
    [self fitDrawable];
}
- (void)viewDidChangeBackingProperties {
    [super viewDidChangeBackingProperties];
    [self fitDrawable];
}

- (void)beginWith:(OpeningFilm*)film sound:(std::shared_ptr<OpeningSound>)sound problem:(NSString*)problem {
    _film.reset(film);
    if (_stopped) return;
    if (!film) {  // The game does not need it.
        NSLog(@"%@", problem);
        if (_nearly) _nearly();
        [self open];
        return [self finish];
    }
    _sound = sound;
    const double now = CACurrentMediaTime();
    {
        std::lock_guard<std::mutex> hold(_lock);
        _opening = std::make_unique<Opening>(_choices, now + (sound ? std::min(sound->output->seconds_late(), kLatestSound) : 0));
        if (_ready) _opening->ready(now);
        if (_skipped) _opening->skip(now);
    }
    if (sound && !_skipped) sound->playing = sound->play(sound->film, _opening->sound_from());
    [NSCursor setHiddenUntilMouseMoves:YES];
    NSThread* thread = [[NSThread alloc] initWithBlock:^{ [self drawUntilStopped]; }];
    thread.name = @"Opening";
    thread.qualityOfService = NSQualityOfServiceUserInteractive;
    [thread start];
    __weak OpeningView* weak = self;
    _timer = [NSTimer timerWithTimeInterval:1.0 / 60 repeats:YES block:^(NSTimer*) { [weak moveOn]; }];
    [NSRunLoop.mainRunLoop addTimer:_timer forMode:NSRunLoopCommonModes];
}

// --- On its own thread ---

- (void)drawUntilStopped {
    CAMetalDisplayLink* link = [[CAMetalDisplayLink alloc] initWithMetalLayer:(CAMetalLayer*)self.layer];
    link.delegate = self;
    link.preferredFrameRateRange = CAFrameRateRangeMake(30, kFrameRate, kFrameRate);
    [link addToRunLoop:NSRunLoop.currentRunLoop forMode:NSDefaultRunLoopMode];
    while (!_stopped)
        @autoreleasepool { [NSRunLoop.currentRunLoop runMode:NSDefaultRunLoopMode beforeDate:[NSDate dateWithTimeIntervalSinceNow:0.1]]; }
    [link invalidate];
}

- (void)metalDisplayLink:(CAMetalDisplayLink*)link needsUpdate:(CAMetalDisplayLinkUpdate*)update {
    if (_stopped) return;
    OpeningLook look;
    {
        std::lock_guard<std::mutex> hold(_lock);
        look = _opening->look(update.targetPresentationTimestamp);
    }
    id<MTLCommandBuffer> commands = [_queue commandBuffer];
    _film->draw(commands, look, update.drawable.texture);
    [commands presentDrawable:update.drawable];
    [commands commit];
}

// --- On the main thread ---

- (void)gameIsReady {
    _ready = YES;
    std::lock_guard<std::mutex> hold(_lock);
    if (_opening) _opening->ready(CACurrentMediaTime());
}

- (void)skip {
    if (_skipped || _opened) return;
    _skipped = YES;
    if (_sound && _sound->playing) _sound->mixer.stop(_sound->playing, 0.25f);
    std::lock_guard<std::mutex> hold(_lock);
    if (_opening) _opening->skip(CACurrentMediaTime());
}

- (void)moveOn {
    if (_stopped) return;
    if (_always) _always();
    const double now = CACurrentMediaTime();
    double opens;
    bool opened, over;
    {
        std::lock_guard<std::mutex> hold(_lock);
        opens = _opening->opens_at(), opened = _opening->opened(now), over = _opening->over(now);
    }
    if (_sound && !_playedOpens && now >= opens - kOpensEarly) _playedOpens = YES, _sound->play(_sound->opens, 0);
    if (!_toldNearly && now >= opens - kNearly) {
        _toldNearly = YES;
        if (_nearly) _nearly();
    }
    if (opened && !_opened) [self open];
    if (over) [self finish];
}

- (void)open {
    _opened = YES;
    if (_opens) _opens();
}

- (void)finish {
    void (^over)(void) = _over;
    [self stop];
    if (over) over();
}

- (void)stop {
    if (_stopped.exchange(true)) return;
    [_timer invalidate];
    _timer = nil;
    _always = _nearly = _opens = _over = nil;
    [self removeFromSuperview];
    if (!_sound) return;
    const std::shared_ptr<OpeningSound> sound = _sound;  // Its last notes ring on.
    _sound = nullptr;
    dispatch_after(dispatch_time(DISPATCH_TIME_NOW, 4 * NSEC_PER_SEC), dispatch_get_main_queue(), ^{ sound->output.reset(); });
}
@end
