#import "app/game_window.h"

#import <GameController/GameController.h>
#import <QuartzCore/QuartzCore.h>

#include <algorithm>
#include <memory>
#include <mutex>
#include <set>

#import "app/offscreen.h"
#import "metal/renderer.h"
#include "scene/greybox.h"
#include "sim/player.h"

using namespace ph;

namespace {
enum Key : unsigned short { kKeyA = 0, kKeyS = 1, kKeyD = 2, kKeyF = 3, kKeyW = 13, kKeyR = 15, kKeySpace = 49, kKeyEscape = 53, kKeyLeft = 123, kKeyRight = 124, kKeyDown = 125, kKeyUp = 126 };
constexpr float kMouseTurn = 0.0022f;
constexpr float kStickTurn = 3.2f;
}  // namespace

// --- The view: draws with Metal and collects input ---
@interface GameView : NSView
@property(nonatomic, readonly) CAMetalLayer* metalLayer;
@property(nonatomic, readonly) BOOL captured;
@property(nonatomic) BOOL leavesCursorAlone;  // For tests, so they never take the real cursor.
- (float2)takeMouseTravel;
- (BOOL)isDown:(unsigned short)key;
- (BOOL)takeJump;
- (BOOL)takePress:(unsigned short)key;  // True once for each press.
- (BOOL)sprinting;
- (BOOL)firing;
- (void)letGo;
@end

@implementation GameView {
    std::set<unsigned short> _down, _pressed;
    float2 _travel;
    BOOL _jump, _sprint, _firing;
}
- (instancetype)initWithFrame:(NSRect)frame {
    if ((self = [super initWithFrame:frame])) {
        self.wantsLayer = YES;
        self.layerContentsRedrawPolicy = NSViewLayerContentsRedrawNever;
    }
    return self;
}
- (CALayer*)makeBackingLayer {
    CAMetalLayer* layer = [CAMetalLayer layer];
    layer.device = MTLCreateSystemDefaultDevice();
    layer.pixelFormat = MTLPixelFormatBGR10A2Unorm;
    CGColorSpaceRef space = CGColorSpaceCreateWithName(kCGColorSpaceSRGB);
    layer.colorspace = space;
    CGColorSpaceRelease(space);
    layer.framebufferOnly = YES;
    layer.opaque = YES;
    return layer;
}
- (CAMetalLayer*)metalLayer { return (CAMetalLayer*)self.layer; }
- (BOOL)acceptsFirstResponder { return YES; }
- (BOOL)acceptsFirstMouse:(NSEvent*)event { return YES; }
- (void)fitDrawable {
    CGFloat scale = self.window ? self.window.backingScaleFactor : 2;
    self.metalLayer.contentsScale = scale;
    self.metalLayer.drawableSize = CGSizeMake(std::max(16.0, self.bounds.size.width * scale), std::max(16.0, self.bounds.size.height * scale));
}
- (void)setFrameSize:(NSSize)size {
    [super setFrameSize:size];
    [self fitDrawable];
}
- (void)viewDidChangeBackingProperties {
    [super viewDidChangeBackingProperties];
    [self fitDrawable];
}
- (void)mouseDown:(NSEvent*)event {
    if (_captured) {
        _firing = YES;
        return;
    }
    _captured = YES;
    if (_leavesCursorAlone) return;
    CGAssociateMouseAndMouseCursorPosition(false);
    [NSCursor hide];
}
- (void)mouseUp:(NSEvent*)event { _firing = NO; }
- (void)letGo {
    _down.clear();
    _pressed.clear();
    _sprint = _firing = NO;
    if (!_captured) return;
    _captured = NO;
    if (_leavesCursorAlone) return;
    CGAssociateMouseAndMouseCursorPosition(true);
    [NSCursor unhide];
}
- (void)travel:(NSEvent*)event {
    if (_captured) _travel = _travel + float2(float(event.deltaX), float(event.deltaY));
}
- (void)mouseMoved:(NSEvent*)event { [self travel:event]; }
- (void)mouseDragged:(NSEvent*)event { [self travel:event]; }
- (void)rightMouseDragged:(NSEvent*)event { [self travel:event]; }
- (void)keyDown:(NSEvent*)event {
    if (event.keyCode == kKeyEscape) {
        [self letGo];
        return;
    }
    if (!event.isARepeat && event.keyCode == kKeySpace) _jump = YES;
    if (!event.isARepeat) _pressed.insert(event.keyCode);
    _down.insert(event.keyCode);
}
- (void)keyUp:(NSEvent*)event { _down.erase(event.keyCode); }
- (void)flagsChanged:(NSEvent*)event { _sprint = (event.modifierFlags & NSEventModifierFlagShift) != 0; }
- (float2)takeMouseTravel {
    float2 t = _travel;
    _travel = {};
    return t;
}
- (BOOL)isDown:(unsigned short)key { return _down.count(key) > 0; }
- (BOOL)takeJump {
    BOOL j = _jump;
    _jump = NO;
    return j;
}
- (BOOL)takePress:(unsigned short)key { return _pressed.erase(key) > 0; }
- (BOOL)sprinting { return _sprint; }
- (BOOL)firing { return _firing; }
@end

// --- The app ---
@interface GameAppDelegate () <CAMetalDisplayLinkDelegate>
@end

@implementation GameAppDelegate {
    std::vector<std::string> _arguments;
    NSWindow* _window;
    GameView* _view;
    NSTextField* _loading;
    CAMetalDisplayLink* _link;
    std::unique_ptr<Scene> _scene;
    std::unique_ptr<Renderer> _renderer;
    std::unique_ptr<PlayerClock> _player;
    CameraPose _camera;
    CFTimeInterval _began, _previous, _titleUpdated;
    BOOL _jumpHeld;
    TryOut _tryOut;

    // Timing, written from GPU completion threads.
    std::mutex _lock;
    std::vector<double> _shownAt, _gpu, _cpu;

    double _testSeconds;  // Above 0 in --display-test mode.
    BOOL _inputTest;      // In --input-test mode.
}

- (instancetype)initWithArguments:(const std::vector<std::string>&)arguments {
    if ((self = [super init])) {
        _arguments = arguments;
        _testSeconds = std::atof(option(arguments, "--display-test", "0").c_str());
        _inputTest = has_option(arguments, "--input-test");
    }
    return self;
}

- (void)applicationWillFinishLaunching:(NSNotification*)note {
    NSApp.activationPolicy = NSApplicationActivationPolicyRegular;
    [self buildMenus];
}

- (void)applicationDidFinishLaunching:(NSNotification*)note {
    _window = [[NSWindow alloc] initWithContentRect:NSMakeRect(0, 0, 1440, 900)
                                          styleMask:NSWindowStyleMaskTitled | NSWindowStyleMaskClosable | NSWindowStyleMaskMiniaturizable | NSWindowStyleMaskResizable
                                            backing:NSBackingStoreBuffered
                                              defer:NO];
    _window.title = @"A Fistful of Props";
    _window.releasedWhenClosed = NO;
    _window.collectionBehavior = NSWindowCollectionBehaviorFullScreenPrimary;
    _window.contentMinSize = NSMakeSize(640, 400);
    _window.backgroundColor = NSColor.blackColor;
    _window.acceptsMouseMovedEvents = YES;
    _window.delegate = self;
    _view = [[GameView alloc] initWithFrame:_window.contentView.bounds];
    _window.contentView = _view;
    _loading = [NSTextField labelWithString:@"Working out the light…"];
    _loading.font = [NSFont systemFontOfSize:15 weight:NSFontWeightMedium];
    _loading.textColor = [NSColor colorWithWhite:1 alpha:0.7];
    _loading.translatesAutoresizingMaskIntoConstraints = NO;
    [_view addSubview:_loading];
    [NSLayoutConstraint activateConstraints:@[ [_loading.centerXAnchor constraintEqualToAnchor:_view.centerXAnchor], [_loading.centerYAnchor constraintEqualToAnchor:_view.centerYAnchor] ]];
    [_window center];
    [_window makeFirstResponder:_view];
    _view.leavesCursorAlone = _inputTest;
    if (_testSeconds > 0 || _inputTest) {
        [_window orderFrontRegardless];  // Visible, but without taking the keyboard from anyone.
    } else {
        _window.frameAutosaveName = @"Game";
        [_window makeKeyAndOrderFront:nil];
        [NSApp activate];
    }

    id<MTLDevice> device = _view.metalLayer.device;
    NSURL* shaders = [NSBundle.mainBundle URLForResource:@"shaders" withExtension:@"metallib"];
    BOOL budget = option(_arguments, "--load", "greybox") == "budget";
    Phase phase = Phase::kActiveHunt;
    phase_option(_arguments, "--phase", phase);
    dispatch_async(dispatch_get_global_queue(QOS_CLASS_USER_INITIATED, 0), ^{
        auto* scene = new Scene(make_greybox(budget ? GreyboxLoad::kFinalArtBudget : GreyboxLoad::kNormal));
        scene->daylight.set(phase);
        std::string error;
        Renderer* renderer = nullptr;
        if (self->_tryOut.load(self->_arguments, *scene, error)) renderer = Renderer::create(device, shaders, *scene, MTLPixelFormatBGR10A2Unorm, error).release();
        NSString* message = @(error.c_str());
        dispatch_async(dispatch_get_main_queue(), ^{ [self startWithScene:scene renderer:renderer error:message]; });
    });
}

- (void)startWithScene:(Scene*)scene renderer:(Renderer*)renderer error:(NSString*)error {
    _scene.reset(scene);
    _renderer.reset(renderer);
    if (!renderer) {
        NSAlert* alert = [NSAlert new];
        alert.messageText = @"The game could not start";
        alert.informativeText = error;
        [alert runModal];
        [NSApp terminate:nil];
        return;
    }
    [_loading removeFromSuperview];
    PlayerState start;
    start.position = scene->spawn;
    start.grounded = true;
    _player = std::make_unique<PlayerClock>(start);
    _camera.yaw = scene->spawn_yaw;
    _began = _previous = CACurrentMediaTime();
    _link = [[CAMetalDisplayLink alloc] initWithMetalLayer:_view.metalLayer];
    _link.delegate = self;
    _link.preferredFrameLatency = 1;
    [self matchDisplay];
    if (_inputTest) [self runInputTest];
    [_link addToRunLoop:NSRunLoop.mainRunLoop forMode:NSRunLoopCommonModes];
}

// Sends real events through the window and checks the game responds. Does not touch the user's cursor.
- (void)runInputTest {
    auto key = [self](NSEventType type, unsigned short code, NSString* text) {
        [self->_window sendEvent:[NSEvent keyEventWithType:type location:NSZeroPoint modifierFlags:0 timestamp:NSProcessInfo.processInfo.systemUptime windowNumber:self->_window.windowNumber
                                             context:nil characters:text charactersIgnoringModifiers:text isARepeat:NO keyCode:code]];
    };
    const float3 from = _player->state().position;
    const float yaw = _camera.yaw;
    [_view mouseDown:[NSEvent mouseEventWithType:NSEventTypeLeftMouseDown location:NSMakePoint(200, 200) modifierFlags:0 timestamp:0 windowNumber:_window.windowNumber context:nil eventNumber:0 clickCount:1 pressure:1]];
    CGEventRef move = CGEventCreateMouseEvent(nullptr, kCGEventMouseMoved, CGPointMake(0, 0), kCGMouseButtonLeft);
    CGEventSetIntegerValueField(move, kCGMouseEventDeltaX, 100);
    [_view mouseMoved:[NSEvent eventWithCGEvent:move]];
    CFRelease(move);
    key(NSEventTypeKeyDown, kKeyW, @"w");
    // Step the game directly, so the result does not depend on the window being visible.
    auto play = [self](float seconds) {
        for (int i = 0; i < int(seconds * 60 + 0.5f); ++i) {
            [self readInputFor:kStepSeconds];
            self->_tryOut.update(*self->_scene, self->_camera, kStepSeconds);
        }
    };
    play(0.7f);
    const float walked = length(_player->state().position - from), turned = _camera.yaw - yaw;
    key(NSEventTypeKeyUp, kKeyW, @"w");
    key(NSEventTypeKeyDown, kKeySpace, @" ");
    play(0.2f);
    const float height = _player->state().position.y;
    // With --hands, a click fires and R reloads. A click during the reload does nothing.
    bool hands_ok = true;
    if (const Hands* hands = _tryOut.hands.get()) {
        auto click = [self] {
            [self->_view mouseDown:[NSEvent mouseEventWithType:NSEventTypeLeftMouseDown location:NSMakePoint(200, 200) modifierFlags:0 timestamp:0 windowNumber:self->_window.windowNumber context:nil eventNumber:0 clickCount:1 pressure:1]];
        };
        play(2);
        click();
        play(0.05f);
        hands_ok = hands->clip() && hands->clip()->name == "fire";
        [_view mouseUp:[NSEvent mouseEventWithType:NSEventTypeLeftMouseUp location:NSMakePoint(200, 200) modifierFlags:0 timestamp:0 windowNumber:_window.windowNumber context:nil eventNumber:0 clickCount:1 pressure:0]];
        key(NSEventTypeKeyDown, kKeyR, @"r");
        key(NSEventTypeKeyUp, kKeyR, @"r");
        click();
        play(0.5f);
        hands_ok = hands_ok && hands->clip()->name == "reload";
        printf("hands %s, ", hands_ok ? "ok" : "FAILED");
    }
    // Command-3 in the View menu starts the change to the Final Frenzy light.
    NSEvent* menu = [NSEvent keyEventWithType:NSEventTypeKeyDown location:NSZeroPoint modifierFlags:NSEventModifierFlagCommand timestamp:NSProcessInfo.processInfo.systemUptime
                                 windowNumber:_window.windowNumber context:nil characters:@"3" charactersIgnoringModifiers:@"3" isARepeat:NO keyCode:20];
    const bool light_ok = [NSApp.mainMenu performKeyEquivalent:menu] && _scene->daylight.target() == Phase::kFinalFrenzy;
    [_window setContentSize:NSMakeSize(1100, 700)];
    const CGSize size = _view.metalLayer.drawableSize;
    const CGFloat scale = _window.backingScaleFactor;
    key(NSEventTypeKeyDown, kKeyEscape, @"\x1b");
    const bool walk_ok = walked > 1.5f && walked < 5, turn_ok = abs(turned + 100 * kMouseTurn) < 1e-3f, jump_ok = height > 0.2f;
    const bool size_ok = size.width == 1100 * scale && size.height == 700 * scale, esc_ok = !_view.captured;
    printf("walk %s (%.2f m), look %s (%.3f rad), jump %s (%.2f m), resize %s (%.0fx%.0f), light menu %s, escape %s\n", walk_ok ? "ok" : "FAILED", walked, turn_ok ? "ok" : "FAILED", turned,
           jump_ok ? "ok" : "FAILED", height, size_ok ? "ok" : "FAILED", size.width, size.height, light_ok ? "ok" : "FAILED", esc_ok ? "ok" : "FAILED");
    fflush(stdout);
    [self stopDrawing];
    _renderer->wait_until_idle();
    exit(walk_ok && turn_ok && jump_ok && size_ok && light_ok && esc_ok && hands_ok ? 0 : 1);
}

// Safe to call more than once. Invalidating the same display link twice crashes inside QuartzCore.
- (void)stopDrawing {
    [_link invalidate];
    _link = nil;
}

- (void)matchDisplay {
    float most = float((_window.screen ?: NSScreen.mainScreen).maximumFramesPerSecond);
    _link.preferredFrameRateRange = CAFrameRateRangeMake(std::min(60.f, most), most, most);
}
- (void)windowDidChangeScreen:(NSNotification*)note { [self matchDisplay]; }

- (void)metalDisplayLink:(CAMetalDisplayLink*)link needsUpdate:(CAMetalDisplayLinkUpdate*)update {
    CFTimeInterval now = update.targetPresentationTimestamp;
    float passed = float(std::clamp(now - _previous, 0.0, 0.25));
    _previous = now;
    float seconds = float(now - _began);
    id<CAMetalDrawable> drawable = update.drawable;
    if (_testSeconds > 0) {
        _camera = tour(float(std::fmod(seconds, 20) / 20));
    } else {
        [self readInputFor:passed];
    }
    _scene->daylight.advance(passed);
    animate(*_scene, seconds);
    _tryOut.update(*_scene, _camera, passed);
    _renderer->resize(uint32_t(drawable.texture.width), uint32_t(drawable.texture.height));

    __weak GameAppDelegate* weak = self;
    [drawable addPresentedHandler:^(id<MTLDrawable> d) { [weak shownAt:d.presentedTime]; }];
    _renderer->draw(*_scene, _camera, seconds, drawable.texture, drawable, [weak](const FrameTiming& t) { [weak drew:t]; });

    if (now - _titleUpdated > 0.5) {
        _titleUpdated = now;
        [self showTiming];
    }
    if (_testSeconds > 0 && seconds > _testSeconds) {
        [self stopDrawing];
        _renderer->wait_until_idle();
        [self finishDisplayTest];
    }
}

- (void)readInputFor:(float)passed {
    PlayerInput input;
    auto pair = [&](unsigned short a, unsigned short b) { return ([_view isDown:a] || [_view isDown:b]) ? 1.f : 0.f; };
    input.move = {pair(kKeyD, kKeyRight) - pair(kKeyA, kKeyLeft), pair(kKeyW, kKeyUp) - pair(kKeyS, kKeyDown)};
    input.jump = [_view takeJump];
    input.sprint = [_view sprinting];
    float2 travel = [_view takeMouseTravel];
    float turn = -travel.x * kMouseTurn, tilt = -travel.y * kMouseTurn;
    if (GCExtendedGamepad* pad = GCController.current.extendedGamepad) {
        input.move = input.move + float2(pad.leftThumbstick.xAxis.value, pad.leftThumbstick.yAxis.value);
        auto ease = [](float v) { return v * std::fabs(v); };  // Gentle near the centre, for fine aim.
        turn -= ease(pad.rightThumbstick.xAxis.value) * kStickTurn * passed;
        tilt += ease(pad.rightThumbstick.yAxis.value) * kStickTurn * 0.7f * passed;
        BOOL held = pad.buttonA.pressed;
        input.jump = input.jump || (held && !_jumpHeld);
        _jumpHeld = held;
        input.sprint = input.sprint || pad.leftThumbstickButton.pressed;
    }
    if (Hands* hands = _tryOut.hands.get()) {
        GCExtendedGamepad* pad = GCController.current.extendedGamepad;
        if ([_view firing] || pad.rightTrigger.pressed) hands->fire();
        if ([_view takePress:kKeyR] || pad.buttonX.pressed) hands->reload();
        if ([_view takePress:kKeyF] || pad.buttonY.pressed) hands->inspect();
    }
    _camera.yaw += turn;
    _camera.pitch = clamp(_camera.pitch + tilt, radians(-86), radians(86));
    input.yaw = _camera.yaw;
    _player->advance(passed, input, _scene->solids);
    _camera.position = _player->display_position() + float3(0, PlayerShape{}.eye, 0);
}

- (void)shownAt:(CFTimeInterval)time {
    if (time <= 0) return;  // Never reached the screen.
    std::lock_guard<std::mutex> hold(_lock);
    _shownAt.push_back(time);
}
- (void)drew:(const FrameTiming&)t {
    std::lock_guard<std::mutex> hold(_lock);
    _gpu.push_back(t.gpu_ms);
    _cpu.push_back(t.cpu_ms);
}

- (void)showTiming {
    std::lock_guard<std::mutex> hold(_lock);
    if (_testSeconds > 0 || _shownAt.size() < 2 || _gpu.empty()) return;
    double rate = double(_shownAt.size() - 1) / (_shownAt.back() - _shownAt.front()), gpu = 0;
    for (double g : _gpu) gpu += g / double(_gpu.size());
    _window.subtitle = [NSString stringWithFormat:@"Greybox · %.0f fps · GPU %.1f ms%@", rate, gpu, _view.captured ? @"" : @" · Click to look around, Esc to let go"];
    _shownAt.erase(_shownAt.begin(), _shownAt.end() - 1);
    _gpu.clear();
    _cpu.clear();
}

- (void)finishDisplayTest {
    dispatch_after(dispatch_time(DISPATCH_TIME_NOW, 300 * NSEC_PER_MSEC), dispatch_get_main_queue(), ^{
        std::lock_guard<std::mutex> hold(self->_lock);
        double refresh = 1.0 / double((self->_window.screen ?: NSScreen.mainScreen).maximumFramesPerSecond);
        std::vector<double> gaps;
        size_t late = 0, paused = 0;
        std::sort(self->_shownAt.begin(), self->_shownAt.end());
        for (size_t i = 61; i < self->_shownAt.size(); ++i) {  // The first half second is start-up.
            double gap = self->_shownAt[i] - self->_shownAt[i - 1];
            if (gap > 0.5) {  // The window was covered or the screen slept, so nothing was due.
                ++paused;
                continue;
            }
            gaps.push_back(gap * 1000);
            if (gap > refresh * 1.5) ++late;
        }
        std::sort(gaps.begin(), gaps.end());
        double total = 0;
        for (double g : gaps) total += g;
        if (gaps.empty()) printf("{\"error\": \"the window was not shown long enough, on screen: %s\"}\n", (self->_window.occlusionState & NSWindowOcclusionStateVisible) ? "yes" : "no");
        else
            printf("{\"width\": %.0f, \"height\": %.0f, \"refresh_hz\": %.0f, \"frames_shown\": %zu, \"average_fps\": %.2f, \"p99_gap_ms\": %.2f, \"worst_gap_ms\": %.2f, \"late_frames\": %zu, \"times_hidden\": %zu}\n",
                   self->_view.metalLayer.drawableSize.width, self->_view.metalLayer.drawableSize.height, 1 / refresh, gaps.size(), 1000.0 * double(gaps.size()) / total,
                   gaps[size_t(double(gaps.size()) * 0.99)], gaps.back(), late, paused);
        fflush(stdout);
        [NSApp terminate:nil];
    });
}

- (void)windowDidResignKey:(NSNotification*)note { [_view letGo]; }
- (BOOL)applicationShouldTerminateAfterLastWindowClosed:(NSApplication*)app { return YES; }
- (BOOL)applicationSupportsSecureRestorableState:(NSApplication*)app { return YES; }
- (void)applicationWillTerminate:(NSNotification*)note {
    [_view letGo];
    [self stopDrawing];
    if (_renderer) _renderer->wait_until_idle();
}

- (void)changeLight:(NSMenuItem*)item {
    if (_scene) _scene->daylight.change_to(Phase(item.tag));
}
- (BOOL)validateMenuItem:(NSMenuItem*)item {
    if (item.action != @selector(changeLight:)) return YES;
    item.state = _scene && _scene->daylight.target() == Phase(item.tag) ? NSControlStateValueOn : NSControlStateValueOff;
    return _scene != nullptr;
}

- (void)buildMenus {
    NSString* name = @"A Fistful of Props";
    NSMenu* bar = [NSMenu new];
    auto add = [&](NSString* title) {
        NSMenuItem* item = [bar addItemWithTitle:title action:nil keyEquivalent:@""];
        item.submenu = [[NSMenu alloc] initWithTitle:title];
        return item.submenu;
    };
    NSMenu* app = add(name);
    [app addItemWithTitle:[@"About " stringByAppendingString:name] action:@selector(orderFrontStandardAboutPanel:) keyEquivalent:@""];
    [app addItem:NSMenuItem.separatorItem];
    [app addItemWithTitle:[@"Hide " stringByAppendingString:name] action:@selector(hide:) keyEquivalent:@"h"];
    NSMenuItem* others = [app addItemWithTitle:@"Hide Others" action:@selector(hideOtherApplications:) keyEquivalent:@"h"];
    others.keyEquivalentModifierMask = NSEventModifierFlagCommand | NSEventModifierFlagOption;
    [app addItemWithTitle:@"Show All" action:@selector(unhideAllApplications:) keyEquivalent:@""];
    [app addItem:NSMenuItem.separatorItem];
    [app addItemWithTitle:[@"Quit " stringByAppendingString:name] action:@selector(terminate:) keyEquivalent:@"q"];
    NSMenu* view = add(@"View");
    NSMenuItem* full = [view addItemWithTitle:@"Enter Full Screen" action:@selector(toggleFullScreen:) keyEquivalent:@"f"];
    full.keyEquivalentModifierMask = NSEventModifierFlagCommand | NSEventModifierFlagControl;
    [view addItem:NSMenuItem.separatorItem];
    NSArray<NSString*>* times = @[ @"Hiding Light", @"Active Hunt Light", @"Final Frenzy Light" ];
    for (int i = 0; i < kPhaseCount; ++i)
        [view addItemWithTitle:times[NSUInteger(i)] action:@selector(changeLight:) keyEquivalent:[NSString stringWithFormat:@"%d", i + 1]].tag = i;
    NSMenu* window = add(@"Window");
    [window addItemWithTitle:@"Minimize" action:@selector(performMiniaturize:) keyEquivalent:@"m"];
    [window addItemWithTitle:@"Zoom" action:@selector(performZoom:) keyEquivalent:@""];
    [window addItemWithTitle:@"Close" action:@selector(performClose:) keyEquivalent:@"w"];
    NSApp.mainMenu = bar;
    NSApp.windowsMenu = window;
}
@end
