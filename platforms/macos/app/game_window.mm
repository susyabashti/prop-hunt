#import "app/game_window.h"

#import <Carbon/Carbon.h>
#import <QuartzCore/QuartzCore.h>

#include <algorithm>
#include <memory>
#include <mutex>

#import "app/input.h"
#import "app/interface_host.h"
#import "app/match_world.h"
#import "app/menu_world.h"
#import "app/offscreen.h"
#import "app/opening_view.h"
#import "app/own_files.h"
#import "metal/renderer.h"
#import "online/http_post.h"
#import "online/kept_account.h"
#include "network/services.h"
#include "render/detail.h"
#include "render/display.h"
#include "scene/greybox.h"
#include "sim/player.h"

using namespace ph;

// --- The view: draws with Metal and reports input ---
@interface GameView : NSView
@property(nonatomic, readonly) CAMetalLayer* metalLayer;
@property(nonatomic, readonly) BOOL captured;  // The mouse belongs to the match, and its pointer is hidden.
@property(nonatomic) BOOL menus;               // The pointer is needed, so clicks go to the interface.
@property(nonatomic) BOOL leavesCursorAlone;   // For tests, so they never take the real cursor.
@property(nonatomic, copy) void (^tell)(const InputEvent&);
@property(nonatomic, copy) void (^typed)(NSString*);  // Letters as the player's own keyboard makes them, or pasted text.
- (void)capture;
- (void)letGo;
- (void)goBright:(BOOL)bright;  // For HDR.
@end

// Whether what is drawn can be brighter than white. All other colours look the same either way.
static void set_bright(CAMetalLayer* layer, bool bright) {
    layer.pixelFormat = bright ? kBrightFormat : MTLPixelFormatBGR10A2Unorm;
    CGColorSpaceRef space = CGColorSpaceCreateWithName(bright ? kCGColorSpaceExtendedSRGB : kCGColorSpaceSRGB);
    layer.colorspace = space;
    CGColorSpaceRelease(space);
    layer.wantsExtendedDynamicRangeContent = bright;
}

@implementation GameView {
    NSEventModifierFlags _modifiers;
    float _wheel;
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
    layer.framebufferOnly = YES;
    layer.opaque = YES;
    set_bright(layer, false);
    return layer;
}
- (CAMetalLayer*)metalLayer { return (CAMetalLayer*)self.layer; }
- (void)goBright:(BOOL)bright {
    if (self.metalLayer.wantsExtendedDynamicRangeContent != bright) set_bright(self.metalLayer, bright);
}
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
// Where the pointer is, in pixels from the top left.
- (float2)pixelsAt:(NSEvent*)event {
    const NSPoint p = [self convertPoint:event.locationInWindow fromView:nil];
    const CGFloat scale = self.metalLayer.contentsScale;
    return {float(p.x * scale), float((self.bounds.size.height - p.y) * scale)};
}
- (void)say:(InputEvent::What)what key:(ph::Key)key repeat:(BOOL)repeat {
    if (key != ph::Key::kNone && _tell) _tell({.what = what, .key = key, .repeat = bool(repeat)});
}
- (void)capture {
    if (_captured) return;
    _captured = YES;
    if (_leavesCursorAlone) return;
    // The hidden pointer stays inside the window, so clicks never land in another app.
    const NSRect frame = [self.window convertRectToScreen:[self convertRect:self.bounds toView:nil]];
    if (!NSPointInRect(NSEvent.mouseLocation, frame)) CGWarpMouseCursorPosition(CGPointMake(NSMidX(frame), NSMaxY(NSScreen.screens.firstObject.frame) - NSMidY(frame)));
    CGAssociateMouseAndMouseCursorPosition(false);
    [NSCursor hide];
}
- (void)letGo {
    if (!_captured) return;
    _captured = NO;
    if (_leavesCursorAlone) return;
    CGAssociateMouseAndMouseCursorPosition(true);
    [NSCursor unhide];
}
- (void)button:(NSEvent*)event down:(BOOL)down {
    if (_menus && _tell) _tell({.what = InputEvent::What::kPointer, .at = [self pixelsAt:event]});
    if (down && !_menus && !_captured) return [self capture];  // This click only takes the mouse.
    [self say:down ? InputEvent::What::kPress : InputEvent::What::kRelease key:mouse_button(event.buttonNumber) repeat:NO];
}
- (void)mouseDown:(NSEvent*)event { [self button:event down:YES]; }
- (void)mouseUp:(NSEvent*)event { [self button:event down:NO]; }
- (void)rightMouseDown:(NSEvent*)event { [self button:event down:YES]; }
- (void)rightMouseUp:(NSEvent*)event { [self button:event down:NO]; }
- (void)otherMouseDown:(NSEvent*)event { [self button:event down:YES]; }
- (void)otherMouseUp:(NSEvent*)event { [self button:event down:NO]; }
- (void)travel:(NSEvent*)event {
    if (!_tell) return;
    if (_captured) _tell({.what = InputEvent::What::kLook, .by = {float(event.deltaX), float(event.deltaY)}});
    else if (_menus) _tell({.what = InputEvent::What::kPointer, .at = [self pixelsAt:event]});
}
- (void)mouseMoved:(NSEvent*)event { [self travel:event]; }
- (void)mouseDragged:(NSEvent*)event { [self travel:event]; }
- (void)rightMouseDragged:(NSEvent*)event { [self travel:event]; }
- (void)otherMouseDragged:(NSEvent*)event { [self travel:event]; }
- (void)scrollWheel:(NSEvent*)event {
    if (!_tell) return;
    const float step = event.hasPreciseScrollingDeltas ? 1.f : 12.f, y = float(event.scrollingDeltaY) * step;
    if (_menus) return _tell({.what = InputEvent::What::kScroll, .by = {float(event.scrollingDeltaX) * step, y}});
    if (event.momentumPhase != NSEventPhaseNone) return;  // Coasting on a trackpad would keep switching weapons.
    if (event.phase == NSEventPhaseBegan) _wheel = 0;
    _wheel += y;
    if (std::fabs(_wheel) < (event.hasPreciseScrollingDeltas ? 40 : 6)) return;
    const ph::Key key = _wheel > 0 ? ph::Key::kWheelUp : ph::Key::kWheelDown;
    _wheel = 0;
    [self say:InputEvent::What::kPress key:key repeat:NO];
    [self say:InputEvent::What::kRelease key:key repeat:NO];
}
- (void)keyDown:(NSEvent*)event {
    [self say:InputEvent::What::kPress key:key_for(event.keyCode) repeat:event.isARepeat];
    if (_typed && !(event.modifierFlags & (NSEventModifierFlagCommand | NSEventModifierFlagControl))) _typed(event.characters);
}
- (void)paste:(id)sender {
    NSString* text = [NSPasteboard.generalPasteboard stringForType:NSPasteboardTypeString];
    if (text && _typed) _typed(text);
}
- (void)keyUp:(NSEvent*)event { [self say:InputEvent::What::kRelease key:key_for(event.keyCode) repeat:NO]; }
- (void)flagsChanged:(NSEvent*)event {
    const std::pair<NSEventModifierFlags, ph::Key> keys[] = {
        {NSEventModifierFlagShift, ph::Key::kShift}, {NSEventModifierFlagControl, ph::Key::kControl}, {NSEventModifierFlagOption, ph::Key::kOption}, {NSEventModifierFlagCommand, ph::Key::kCommand}};
    const NSEventModifierFlags now = event.modifierFlags, changed = now ^ _modifiers;
    _modifiers = now;
    for (auto [flag, key] : keys)
        if (changed & flag) [self say:now & flag ? InputEvent::What::kPress : InputEvent::What::kRelease key:key repeat:NO];
}
@end

// --- The app ---
@interface GameAppDelegate () <CAMetalDisplayLinkDelegate>
@end

@implementation GameAppDelegate {
    std::vector<std::string> _arguments;
    NSWindow* _window;
    GameView* _view;
    OpeningView* _opening;                 // The studio's film, until the game can be seen.
    BOOL _opensWhole;                      // All of it, and then the game's own logo.
    int _drawnBehind;                      // Frames of the menus, while it was on top.
    NSTextField* _loading;                 // Instead of it, when something is only tried out.
    CAMetalDisplayLink* _link;
    std::unique_ptr<Scene> _scene;          // For testing, measuring and trying things out. Null otherwise.
    std::unique_ptr<Renderer> _renderer;
    std::unique_ptr<MenuKeeper> _menus;     // The place behind the menus, when there is none of those.
    std::unique_ptr<InterfaceHost> _interface;
    std::unique_ptr<WorldKeeper> _worlds;  // Where matches are played. Null when only testing or measuring.
    BOOL _showedMatch;                     // In the last frame.
    NSTimer* _unseen;
    id<NSObject> _busy;                    // Tells the system that a match is going on.
    NSString* _invitation;                 // A link from a friend that the menus have not shown yet.
    std::unique_ptr<PlayerClock> _player;
    PadReader _pad;
    CameraPose _camera;
    CFTimeInterval _began, _menusSince, _previous, _titleUpdated;
    BOOL _wasInMenus;
    TryOut _tryOut;

    // Timing, written from GPU completion threads.
    std::mutex _lock;
    std::vector<double> _shownAt, _gpu, _cpu;
    std::vector<std::pair<double, double>> _drawn;  // For _steady: how long the graphics chip worked on each frame, and when it was done.
    double _showing;                                // How long it takes to show one, with frames in between.

    SteadyPicture _steady;
    FramePacer _pacer;
    float _rate, _displayRate;  // Frames a second: what the game aims for, and what the display can show.
    float _headroom;            // How many times brighter than white the display goes just now.
    float _behind;              // Seconds since the scene was brought up to date.

    double _testSeconds;  // Above 0 in --display-test mode.
    BOOL _inputTest;      // In --input-test mode.
    BOOL _playTest;       // In --play-test mode.
    BOOL _openingTest;    // In --opening-test mode, where the film also runs.
    BOOL _quietTest;      // In either of these: the game as a player gets it, but for nobody.
    CFTimeInterval _launched, _openedAt;
    BOOL _tryingOut;      // The plaza of plain shapes, or a map or model that was asked for, takes the place of what is behind the menus.
}

- (instancetype)initWithArguments:(const std::vector<std::string>&)arguments {
    if ((self = [super init])) {
        _arguments = arguments;
        _testSeconds = std::atof(option(arguments, "--display-test", "0").c_str());
        _inputTest = has_option(arguments, "--input-test");
        _playTest = has_option(arguments, "--play-test");
        _openingTest = has_option(arguments, "--opening-test");
        _quietTest = _playTest || _openingTest;
        _tryingOut = _testSeconds > 0 || _inputTest;
        for (const char* what : {"--map", "--load", "--hands", "--weapon", "--hunter", "--props", "--passer"}) _tryingOut |= has_option(arguments, what);
    }
    return self;
}

- (void)applicationWillFinishLaunching:(NSNotification*)note {
    const bool test = _testSeconds > 0 || _inputTest || _quietTest;
    NSApp.activationPolicy = test ? NSApplicationActivationPolicyAccessory : NSApplicationActivationPolicyRegular;  // A test has a window, but no place in the Dock.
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
    __weak GameAppDelegate* weak = self;
    _view.tell = ^(const InputEvent& e) { [weak heard:e]; };
    [self showOpening];
    if (!_opening) {
        _loading = [NSTextField labelWithString:@"Working out the light…"];
        _loading.font = [NSFont systemFontOfSize:15 weight:NSFontWeightMedium];
        _loading.textColor = [NSColor colorWithWhite:1 alpha:0.7];
        _loading.translatesAutoresizingMaskIntoConstraints = NO;
        [_view addSubview:_loading];
        [NSLayoutConstraint activateConstraints:@[ [_loading.centerXAnchor constraintEqualToAnchor:_view.centerXAnchor], [_loading.centerYAnchor constraintEqualToAnchor:_view.centerYAnchor] ]];
    }
    [_window center];
    [_window makeFirstResponder:_view];
    _view.leavesCursorAlone = _inputTest || _quietTest;
    if (_testSeconds > 0 || _inputTest || _quietTest) {
        // Without taking the keyboard from anyone. Only the test of the display has to be in sight, the others go behind what is open.
        _testSeconds > 0 ? [_window orderFrontRegardless] : [_window orderBack:nil];
    } else {
        _window.frameAutosaveName = @"Game";
        [_window makeKeyAndOrderFront:nil];
        [NSApp activate];
    }

    id<MTLDevice> device = _view.metalLayer.device;
    NSURL* shaders = [NSBundle.mainBundle URLForResource:@"shaders" withExtension:@"metallib"];
    Phase phase = Phase::kActiveHunt;
    phase_option(_arguments, "--phase", phase);
    dispatch_async(dispatch_get_global_queue(QOS_CLASS_USER_INITIATED, 0), ^{
        std::string error;
        if (!self->_tryingOut) {
            const std::string content = content_folder(self->_arguments);
            const std::vector<HunterKind> kinds = load_hunter_kinds(content, error);
            MenuWorld* menus = nullptr;
            if (!kinds.empty()) menus = MenuWorld::make(device, MTLPixelFormatBGR10A2Unorm, content, menu_look(self->_quietTest ? Profile() : InterfaceHost::saved_profile(kinds, has_option(self->_arguments, "--all-skins"), [self keptAccount]), kinds), error).release();
            NSString* message = @(error.c_str());
            dispatch_async(dispatch_get_main_queue(), ^{ [self startWithScene:nullptr renderer:nullptr menus:menus error:message]; });
            return;
        }
        auto* scene = new Scene;
        Renderer* renderer = nullptr;
        const bool made = make_scene(self->_arguments, *scene, error);
        scene->daylight.set(phase);
        if (made && self->_tryOut.load(self->_arguments, *scene, error)) renderer = Renderer::create(device, shaders, *scene, MTLPixelFormatBGR10A2Unorm, error).release();
        NSString* message = @(error.c_str());
        dispatch_async(dispatch_get_main_queue(), ^{ [self startWithScene:scene renderer:renderer menus:nullptr error:message]; });
    });
}

// --- The studio's film ---

// It is shown whole on the first launch after an install or an update, and only its end on others. --opening first, later or none
// chooses one of these.
- (void)showOpening {
    static NSString* const kSeen = @"OpeningSeen";
    const std::string asked = option(_arguments, "--opening", "");
    if (_tryingOut || _playTest || has_option(_arguments, "--screen") || asked == "none") return;
    NSDate* built = nil;
    [NSBundle.mainBundle.executableURL getResourceValue:&built forKey:NSURLContentModificationDateKey error:nil];
    NSString* const version = [NSString stringWithFormat:@"%@ %.0f", NSBundle.mainBundle.infoDictionary[@"CFBundleShortVersionString"], built.timeIntervalSince1970];
    Settings settings = InterfaceHost::saved_settings();
    if (_openingTest) settings = {}, settings.volume = 0;
    _opensWhole = asked == "first" || (asked != "later" && ![[NSUserDefaults.standardUserDefaults stringForKey:kSeen] isEqualToString:version]);
    _launched = CACurrentMediaTime();
    _opening = [[OpeningView alloc] initWithFrame:_view.bounds whole:_opensWhole settings:settings content:content_folder(_arguments)];
    [_view addSubview:_opening];
    _view.menus = YES;  // So that a click does not take the mouse.
    __weak GameAppDelegate* weak = self;
    _opening.always = ^{ [weak whileOpening]; };
    _opening.nearly = ^{ [weak drawAgain]; };
    const BOOL test = _openingTest;
    _opening.opens = ^{
        if (!test) [NSUserDefaults.standardUserDefaults setObject:version forKey:kSeen];
        [weak openingOpens];
    };
    _opening.over = ^{ [weak openingIsOver]; };
}
- (void)openingOpens {
    _openedAt = CACurrentMediaTime();
    if (_interface) _interface->interface().behind_film = false;
}
- (void)openingIsOver {
    _opening = nil;
    _menusSince = CACurrentMediaTime();
    [self drawAgain];
    if (_openingTest) [self performSelector:@selector(finishOpeningTest) withObject:nil afterDelay:1];
}
// Behind the film the menus only draw until everything they need is loaded, and again shortly before they can be seen.
- (void)drawAgain { _link.paused = NO; }
- (void)drewBehindOpening {
    if (!_opening || _opening.opened || ++_drawnBehind != 4) return;  // The first frames are slow, and nobody sees them.
    _link.paused = YES;
    [_opening gameIsReady];
}
- (void)whileOpening {
    if (_opening.opened) return;
    // Where nobody sees the window nothing is drawn, and nobody has to wait for it.
    if (_link && !(_window.occlusionState & NSWindowOcclusionStateVisible) && CACurrentMediaTime() - _began > 1) [_opening gameIsReady];
    if (_openingTest && option(_arguments, "--opening-test", "") == "skip" && CACurrentMediaTime() - _launched > 1.5) [self key:kVK_Space text:@" " down:YES], [self key:kVK_Space text:@" " down:NO];
    if (!_link || _link.paused) _pad.read([self](const InputEvent& e) { [self heard:e]; });
}
// The film has gone. A moment later the menu has to be there, and to work.
- (void)finishOpeningTest {
    Interface& ui = _interface->interface();
    const bool skips = option(_arguments, "--opening-test", "") == "skip", behind = ui.behind_film;
    for (int i = 0; i < int(3 / kStepSeconds); ++i) [self readInputFor:kStepSeconds];
    const bool arrived = !ui.arriving() && !ui.quiet();
    [self type:kVK_ANSI_P text:@"p"];
    for (int i = 0; i < 30; ++i) [self readInputFor:kStepSeconds];
    const bool works = ui.dialog_open(), ok = !_opening && !behind && arrived && works && _view.subviews.count == 0;
    printf("opening %s: %s after %.1f s, %s, %s\n", ok ? "ok" : "FAILED", skips ? "skipped" : "opened", _openedAt - _launched, arrived ? "the menu came" : "the menu did not come", works ? "and works" : "and does not work");
    fflush(stdout);
    [self stopDrawing];
    [self renderer].wait_until_idle();
    exit(ok ? 0 : 1);
}

// Everything the player does with keys, mouse and controller. Any key ends the film.
- (void)heard:(const InputEvent&)e {
    if (_opening && !_opening.opened) {
        if (e.what == InputEvent::What::kPress && !e.repeat && !starts_a_shortcut(e.key)) [_opening skip];
        if (e.what != InputEvent::What::kPointer) return;
    }
    if (_interface) _interface->handle(e);
}

- (void)giveUp:(NSString*)what because:(NSString*)why {
    [_opening stop];
    _opening = nil;
    if (_testSeconds > 0 || _inputTest || _quietTest) {  // Nobody is there to close a message.
        fprintf(stderr, "%s: %s\n", what.UTF8String, why.UTF8String);
        exit(1);
    }
    NSAlert* alert = [NSAlert new];
    alert.messageText = what;
    alert.informativeText = why;
    [alert runModal];
    [NSApp terminate:nil];
}

// What is drawn when no match is on.
- (Scene&)scene { return _menus ? _menus->world().scene : *_scene; }
- (Renderer&)renderer { return _menus ? *_menus->world().renderer : *_renderer; }

- (std::string)lobbyService { return option(_arguments, "--lobby-service", PH_LOBBY_SERVICE); }
// What this Mac knows of the player's account on our servers. Nothing in a game without any.
- (std::optional<std::string>)keptAccount {
    const std::string service = [self lobbyService];
    if (service.empty()) return std::nullopt;
    return _quietTest ? std::string() : read_account(service);
}

// Either a scene with its renderer, or the place behind the menus.
- (void)startWithScene:(Scene*)scene renderer:(Renderer*)renderer menus:(MenuWorld*)menus error:(NSString*)error {
    _scene.reset(scene);
    _renderer.reset(renderer);
    std::unique_ptr<MenuWorld> place(menus);
    if (!renderer && !place) return [self giveUp:@"The game could not start" because:error];
    std::string missing;
    _interface = InterfaceHost::create(_view.metalLayer.device, MTLPixelFormatBGR10A2Unorm, content_folder(_arguments), missing);
    if (!_interface) return [self giveUp:@"The menus could not be loaded" because:@(missing.c_str())];
    const std::string first = option(_arguments, "--screen", _inputTest ? "hunter-hunt" : "");
    if (_testSeconds <= 0 && !_inputTest && !_quietTest) _interface->load_settings(has_option(_arguments, "--all-skins"), [self keptAccount]);
    if (place) _menus = std::make_unique<MenuKeeper>(_view.metalLayer.device, MTLPixelFormatBGR10A2Unorm, content_folder(_arguments), _interface->overlay(), std::move(place));
    else if (_testSeconds <= 0 || !first.empty()) _renderer->set_overlay(_interface->overlay());
    if (_testSeconds <= 0 && !_inputTest) {
        NSString* name = [NSFullUserName() componentsSeparatedByCharactersInSet:NSCharacterSet.whitespaceCharacterSet].firstObject;
        const std::string content = content_folder(_arguments);
        LobbyService service{[self lobbyService], system_http(), nullptr, copy_id()};
        std::unique_ptr<OurAccount> account;
        if (service) {
            account = std::make_unique<OurAccount>(service, *[self keptAccount], [at = service.url, keeps = !_quietTest](const std::string& kept) {
                if (keeps) keep_account(at, kept);
            });
            service.key = [mine = account.get()] { return mine->key(); };  // The interface keeps the account as long as the matches.
        }
        _interface->connect(online_services(content, name.length ? name.UTF8String : "Player", service), std::move(account));
        _interface->start_sound(content, !_quietTest);
        std::string problem;
        _interface->interface().credits = read_credits(content, problem);
        if (!problem.empty()) NSLog(@"%s", problem.c_str());
        _worlds = std::make_unique<WorldKeeper>(_view.metalLayer.device, MTLPixelFormatBGR10A2Unorm, content, _interface->overlay());
        __weak GameAppDelegate* weak = self;
        _unseen = [NSTimer timerWithTimeInterval:1.0 / 30 repeats:YES block:^(NSTimer*) { [weak playUnseen]; }];
        [NSRunLoop.mainRunLoop addTimer:_unseen forMode:NSRunLoopCommonModes];
    }
    if (!first.empty()) _interface->show_sample(first, true);
    if (is_players_copy()) {
        dispatch_async(dispatch_get_global_queue(QOS_CLASS_UTILITY, 0), ^{
            std::string what;
            if (own_files_are_whole(what)) return;
            NSLog(@"Files of the game were changed: %s", what.c_str());
            dispatch_async(dispatch_get_main_queue(), ^{ self->_interface->files_were_changed(); });
        });
    }
    _interface->quit = [] { [NSApp terminate:nil]; };
    InterfaceHost* interface = _interface.get();
    if (_opening) {
        _interface->interface().behind_film = !_opening.opened;
        if (_opensWhole) _interface->interface().arrive();
    }
    _view.typed = ^(NSString* text) { interface->interface().enter_text(text.UTF8String ?: ""); };
    _view.menus = YES;
    [_loading removeFromSuperview];
    PlayerState start;
    start.position = [self scene].spawn;
    start.grounded = true;
    _player = std::make_unique<PlayerClock>(start);
    _camera.yaw = [self scene].spawn_yaw;
    _began = _menusSince = _previous = CACurrentMediaTime();
    _link = [[CAMetalDisplayLink alloc] initWithMetalLayer:_view.metalLayer];
    _link.delegate = self;
    _link.preferredFrameLatency = 1;
    [self matchDisplay];
    if (_inputTest) [self runInputTest];
    [_link addToRunLoop:NSRunLoop.mainRunLoop forMode:NSRunLoopCommonModes];
    [self showInvitation];
    if (_playTest) [self performSelector:@selector(runPlayTest) withObject:nil afterDelay:0];  // Not from here, or the finished map could not arrive.
}

// A friend's link was opened. It may be what started the game, before there are any menus.
- (void)application:(NSApplication*)app openURLs:(NSArray<NSURL*>*)urls {
    _invitation = urls.lastObject.absoluteString;
    [self showInvitation];
}

// Fills in the code. The player still chooses to join, because any web page can open such a link.
- (void)showInvitation {
    if (!_invitation || !_interface || !_interface->flow()) return;
    Interface& ui = _interface->interface();
    if (_interface->flow()->running()) {
        ui.notify("Leave this match first, then open the link again");
    } else {
        ui.open_friends(true);
        ui.enter_text(_invitation.UTF8String ?: "");
    }
    _invitation = nil;
}

// Real events for the tests. None of them touch the user's cursor.
- (void)clickAt:(float2)at {  // Where it is on the 1440 x 900 drawing of the screen.
    const NSSize size = _view.bounds.size;
    const CGFloat s = fmin(size.width / 1440, size.height / 900);
    const NSPoint there = NSMakePoint(size.width / 2 + (at.x - 720) * s, size.height / 2 - (at.y - 450) * s);
    for (NSEventType type : {NSEventTypeMouseMoved, NSEventTypeLeftMouseDown, NSEventTypeLeftMouseUp}) {
        NSEvent* e = [NSEvent mouseEventWithType:type location:there modifierFlags:0 timestamp:0 windowNumber:_window.windowNumber context:nil eventNumber:0 clickCount:1 pressure:1];
        if (type == NSEventTypeMouseMoved) [_view mouseMoved:e];
        else if (type == NSEventTypeLeftMouseDown) [_view mouseDown:e];
        else [_view mouseUp:e];
        [self readInputFor:kStepSeconds];
    }
}
- (void)key:(unsigned short)code text:(NSString*)text down:(BOOL)down {
    [_window sendEvent:[NSEvent keyEventWithType:down ? NSEventTypeKeyDown : NSEventTypeKeyUp location:NSZeroPoint modifierFlags:0 timestamp:NSProcessInfo.processInfo.systemUptime
                                    windowNumber:_window.windowNumber context:nil characters:text charactersIgnoringModifiers:text isARepeat:NO keyCode:code]];
}
- (void)type:(unsigned short)code text:(NSString*)text {
    [self key:code text:text down:YES];
    [self key:code text:text down:NO];
    [self readInputFor:kStepSeconds];
}

// Goes round the menus with real clicks and keys, starting from Pause. Says where it stopped, or nothing.
- (const char*)walkMenus {
    Interface& ui = _interface->interface();
    auto frames = [self] {
        for (int i = 0; i < 30; ++i) [self readInputFor:kStepSeconds];
    };
    auto click = [&](float x, float y) { [self clickAt:{x, y}], frames(); };
    auto type = [&](unsigned short code, NSString* text) { [self type:code text:text]; };
    frames();
    click(720, 498);
    if (ui.screen() != Screen::kSettings) return "clicking Settings in Pause";
    type(kVK_Escape, @"\x1b"), frames();
    if (ui.screen() != Screen::kPause) return "Escape back to Pause";
    click(720, 592);
    if (ui.screen() != Screen::kMain) return "clicking Leave match";
    click(214, 386);
    if (ui.screen() != Screen::kPlay) return "clicking Play";
    click(66, 64);
    if (ui.screen() != Screen::kMain) return "clicking the back arrow";
    type(kVK_ANSI_P, @"p"), frames();
    if (!ui.dialog_open()) return "P for friends";
    click(560, 356);  // Join with a code.
    if (!ui.wants_text()) return "clicking Join with a code";
    // Where a letter sits differs between keyboards, so only the letter itself counts.
    for (int i = 0; i < 24; ++i) type(kVK_ANSI_A, [@"K7QF2MXA9PTD4WHB8JRC5NVE" substringWithRange:NSMakeRange(NSUInteger(i), 1)]);
    type(kVK_Return, @"\r"), frames();
    return ui.dialog_open() ? "typing a code and Return" : nullptr;
}

// Goes from the menus into a real match by clicks and keys, moves about as a Prop, and leaves again. All of it
// happens in real time, as it does for a player.
- (void)runPlayTest {
    MatchFlow& flow = *_interface->flow();
    Interface& ui = _interface->interface();
    ui.profile.maps = 1 << int(MapId::kVillage);
    ui.settings.read_aloud = true;
    auto wait = [](float seconds, auto done) {
        const CFTimeInterval end = CACurrentMediaTime() + seconds;
        while (!done() && CACurrentMediaTime() < end) [NSRunLoop.mainRunLoop runMode:NSDefaultRunLoopMode beforeDate:[NSDate dateWithTimeIntervalSinceNow:0.005]];
        return bool(done());
    };
    auto rest = [&](float seconds) { wait(seconds, [] { return false; }); };
    auto heard = [&](const char* where) {
        const float loudest = self->_interface->loudest_sound();
        const SoundBank& bank = self->_interface->audio()->bank();
        const bool have = self->_interface->can_be_heard() && bank.loaded() == 1 && bank.problem().empty() && !bank.sounds().empty();
        printf("The loudest sound in %s is %.3f%s\n", where, loudest, have ? "" : ", because there are no sounds here");
        return !have || (loudest > 0.01f && loudest < 0.95f);
    };
    auto play = [&]() -> const char* {
        if (!wait(60, [&] { return self->_worlds->world() != nullptr; })) return "making the map";
        printf("The map took %.1f seconds, %.1f of them for its light\n", _worlds->world()->seconds_to_make, _worlds->world()->renderer->bake_seconds());
        [self type:kVK_Return text:@"\r"];
        if (!wait(1, [&] { return ui.screen() == Screen::kPlay; })) return "Play";
        rest(0.5f);
        [self type:kVK_Return text:@"\r"];
        if (!wait(5, [&] { return ui.screen() == Screen::kLobby; })) return "opening a lobby";
        flow.running()->take_side(1);
        rest(0.5f);
        if (!heard("the menus")) return "hearing the menus";
        [self type:kVK_Return text:@"\r"];
        if (!wait(30, [&] { return flow.session() != nullptr && ui.screen() == Screen::kMatch; })) return "starting the match";
        const Session& s = *flow.session();
        if (s.hud().team != Team::kProps) return "starting as a Prop";
        rest(1);
        // Where a Prop starts, and what stands around it, differs every time. Some way out is always free.
        float walked = 0;
        const std::pair<unsigned short, NSString*> ways[] = {{kVK_ANSI_W, @"w"}, {kVK_ANSI_D, @"d"}, {kVK_ANSI_S, @"s"}, {kVK_ANSI_A, @"a"}};
        for (auto [code, text] : ways) {
            if (walked > 1) break;
            const float3 from = s.me().motion.position;
            [self key:code text:text down:YES];
            rest(1);
            [self key:code text:text down:NO];
            walked = length(s.me().motion.position - from);
            printf("%s: %.2f m, ", text.UTF8String, walked);
        }
        printf("%s\n", _showedMatch ? "in sight" : "with the window out of sight");
        if (walked < 1) return "walking";
        if (!heard("the match")) return "hearing the match";
        [self type:kVK_Escape text:@"\x1b"];
        if (!wait(1, [&] { return ui.screen() == Screen::kPause; })) return "Escape to Pause";
        rest(0.5f);
        [self clickAt:{720, 592}];
        if (!wait(1, [&] { return ui.screen() == Screen::kMain && !flow.running(); })) return "leaving the match";
        rest(0.5f);
        printf("%d lines were read aloud\n", self->_interface->lines_read());
        if (SystemVoice::available() && self->_interface->lines_read() < 5) return "reading the menus aloud";
        return nullptr;
    };
    const char* stuck = play();
    printf("play %s %s\n", stuck ? "FAILED at" : "ok", stuck ? stuck : "");
    if (stuck) printf("The window was %s\n", (_window.occlusionState & NSWindowOcclusionStateVisible) ? "in sight" : "out of sight");
    if (stuck && !flow.menu().problem.empty()) printf("The game says: %s\n", flow.menu().problem.c_str());
    fflush(stdout);
    [self stopDrawing];
    [self renderer].wait_until_idle();
    if (_worlds->world()) _worlds->world()->renderer->wait_until_idle();
    exit(stuck ? 1 : 0);
}

- (void)runInputTest {
    auto key = [self](NSEventType type, unsigned short code, NSString* text) {
        [self->_window sendEvent:[NSEvent keyEventWithType:type location:NSZeroPoint modifierFlags:0 timestamp:NSProcessInfo.processInfo.systemUptime windowNumber:self->_window.windowNumber
                                             context:nil characters:text charactersIgnoringModifiers:text isARepeat:NO keyCode:code]];
    };
    // Step the game directly, so the result does not depend on the window being visible.
    auto play = [self](float seconds) {
        for (int i = 0; i < int(seconds * 60 + 0.5f); ++i) {
            [self readInputFor:kStepSeconds];
            self->_tryOut.update(*self->_scene, self->_camera, kStepSeconds);
        }
    };
    play(0.02f);
    const float3 from = _player->state().position;
    const float yaw = _camera.yaw;
    [_view mouseDown:[NSEvent mouseEventWithType:NSEventTypeLeftMouseDown location:NSMakePoint(200, 200) modifierFlags:0 timestamp:0 windowNumber:_window.windowNumber context:nil eventNumber:0 clickCount:1 pressure:1]];
    CGEventRef move = CGEventCreateMouseEvent(nullptr, kCGEventMouseMoved, CGPointMake(0, 0), kCGMouseButtonLeft);
    CGEventSetIntegerValueField(move, kCGMouseEventDeltaX, 100);
    [_view mouseMoved:[NSEvent eventWithCGEvent:move]];
    CFRelease(move);
    const bool captured = _view.captured;
    key(NSEventTypeKeyDown, kVK_ANSI_W, @"w");
    play(0.7f);
    const float walked = length(_player->state().position - from), turned = _camera.yaw - yaw;
    key(NSEventTypeKeyUp, kVK_ANSI_W, @"w");
    key(NSEventTypeKeyDown, kVK_Space, @" ");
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
        key(NSEventTypeKeyDown, kVK_ANSI_R, @"r");
        key(NSEventTypeKeyUp, kVK_ANSI_R, @"r");
        click();
        play(0.5f);
        hands_ok = hands_ok && hands->clip()->name == "reload";
        printf("hands %s, ", hands_ok ? "ok" : "FAILED");
    }
    // Command-3 in the View menu starts the change to the Final Frenzy light.
    NSEvent* menu = [NSEvent keyEventWithType:NSEventTypeKeyDown location:NSZeroPoint modifierFlags:NSEventModifierFlagCommand timestamp:NSProcessInfo.processInfo.systemUptime
                                 windowNumber:_window.windowNumber context:nil characters:@"3" charactersIgnoringModifiers:@"3" isARepeat:NO keyCode:20];
    const bool light_ok = [NSApp.mainMenu performKeyEquivalent:menu] && [self scene].daylight.target() == Phase::kFinalFrenzy;
    // macOS keeps a window within the display, and the one of GitHub's Macs is small.
    const NSSize room = [_window contentRectForFrameRect:(_window.screen ?: NSScreen.mainScreen).visibleFrame].size;
    const NSSize asked = NSMakeSize(std::min(1100.0, room.width), std::min(700.0, room.height));
    [_window setContentSize:asked];
    const CGSize size = _view.metalLayer.drawableSize;
    const CGFloat scale = _window.backingScaleFactor;
    // While the scores are held open, a click mutes the first teammate and the keys still walk.
    play(0.02f);
    key(NSEventTypeKeyDown, kVK_Tab, @"\t");
    play(0.3f);
    const bool freed = !_view.captured;
    [self clickAt:{417, 342}];
    const float3 before = _player->state().position;
    key(NSEventTypeKeyDown, kVK_ANSI_S, @"s");  // Back to where nothing is in the way.
    play(0.4f);
    key(NSEventTypeKeyUp, kVK_ANSI_S, @"s");
    key(NSEventTypeKeyUp, kVK_Tab, @"\t");
    play(0.1f);
    int muted = 0;
    for (const HudPlayer& p : _interface->hud().players) muted += p.muted;
    const bool scores_ok = freed && muted == 1 && length(_player->state().position - before) > 0.3f && (_view.captured || !_window.isKeyWindow);
    key(NSEventTypeKeyDown, kVK_Escape, @"\x1b");
    play(0.1f);
    const bool pause_ok = captured && _interface->interface().screen() == Screen::kPause;
    const bool walk_ok = walked > 1.5f && walked < 5, turn_ok = abs(turned + 0.22f) < 1e-3f, jump_ok = height > 0.2f;
    const bool size_ok = size.width == asked.width * scale && size.height == asked.height * scale, esc_ok = !_view.captured;
    printf("walk %s (%.2f m), look %s (%.3f rad), jump %s (%.2f m), resize %s (%.0fx%.0f), light menu %s, scores %s, escape %s, pause %s\n", walk_ok ? "ok" : "FAILED", walked, turn_ok ? "ok" : "FAILED", turned,
           jump_ok ? "ok" : "FAILED", height, size_ok ? "ok" : "FAILED", size.width, size.height, light_ok ? "ok" : "FAILED", scores_ok ? "ok" : "FAILED", esc_ok ? "ok" : "FAILED", pause_ok ? "ok" : "FAILED");
    const char* stuck = [self walkMenus];
    printf("menus %s %s\n", stuck ? "FAILED at" : "ok", stuck ? stuck : "");
    fflush(stdout);
    [self stopDrawing];
    _renderer->wait_until_idle();
    exit(!stuck && walk_ok && turn_ok && jump_ok && size_ok && light_ok && scores_ok && esc_ok && pause_ok && hands_ok ? 0 : 1);
}

// Safe to call more than once. Invalidating the same display link twice crashes inside QuartzCore.
- (void)stopDrawing {
    [_link invalidate];
    _link = nil;
}

// Asks for as many frames as the player wants, or as the display can show.
- (void)matchDisplay {
    constexpr float kRates[] = {0, 60, 90, 120};
    NSScreen* const screen = _window.screen ?: NSScreen.mainScreen;
    const float most = float(screen.maximumFramesPerSecond), wanted = _interface ? kRates[_interface->interface().settings.frame_rate] : 0;
    const float rate = wanted > 0 ? std::min(wanted, most) : most;
    if (!_link || (rate == _rate && most == _displayRate)) return;
    _rate = rate, _displayRate = most;
    // A display can only show each frame for a whole number of its own. For anything else _pacer leaves some out.
    const bool even = std::fabs(most / rate - std::round(most / rate)) < 0.01f;
    _link.preferredFrameRateRange = CAFrameRateRangeMake(std::min(60.f, rate), even ? rate : most, rate);
}
- (void)windowDidChangeScreen:(NSNotification*)note { [self matchDisplay]; }

// How many times brighter than white this display can go just now. It changes with its brightness and with the room.
- (void)matchBrightness:(float)passed {
    NSScreen* const screen = _window.screen ?: NSScreen.mainScreen;
    const Settings& s = _interface->interface().settings;
    const bool can = screen.maximumPotentialExtendedDynamicRangeColorComponentValue > 1, bright = can && s.hdr;
    _interface->set_display(int(screen.maximumFramesPerSecond), can);
    [_view goBright:bright];
    const float most = s.soften_flashes ? 1.5f : PH_MOST_HEADROOM;
    const float now = bright ? std::clamp(float(screen.maximumExtendedDynamicRangeColorComponentValue), 1.f, most) : 1;
    const float before = std::max(_headroom, 1.f);
    _headroom = bright ? before + (now - before) * std::min(1.f, passed * 2) : 1;  // Slowly, so that nobody sees it change.
}

// Draws as the player chose, and with less when frames take too long.
- (void)prepare:(Renderer&)renderer inMatch:(bool)playing {
    const Settings& s = _interface->interface().settings;
    // With frames in between there is twice as long for each one that is drawn, but both also have to be shown.
    const bool between = renderer.makes_frames_between();
    _steady.aim(Quality(s.quality), Upscaling(s.upscaling), (between ? 2 : 1) / double(_rate));
    std::vector<std::pair<double, double>> drawn;
    {
        std::lock_guard<std::mutex> hold(_lock);
        drawn.swap(_drawn);
    }
    for (const auto& [took, at] : drawn) _steady.drew(took + (between ? 2 * _showing : 0), at);
    DrawOptions options = {.quality = _steady.quality(), .headroom = _headroom};
    if (playing || _interface->interface().behind().picture == kNoPicture) {  // Else a finished picture covers the world.
        options.scale = _steady.scale();
        options.motion_blur = s.motion_blur;
        options.less_when_blurred = !playing;
        options.frames_between = s.frames_between && playing;
    }
    renderer.set_options(options);
}

- (void)metalDisplayLink:(CAMetalDisplayLink*)link needsUpdate:(CAMetalDisplayLinkUpdate*)update {
    CFTimeInterval now = update.targetPresentationTimestamp;
    [self matchDisplay];
    if (!_pacer.due(now, _rate < _displayRate ? _rate : 0)) return;
    float passed = float(std::clamp(now - _previous, 0.0, 0.25));
    _previous = now;
    float seconds = float(now - _began);
    id<CAMetalDrawable> drawable = update.drawable;
    if (_testSeconds > 0) {
        _camera = tour(float(std::fmod(seconds, 20) / 20));
    } else {
        [self readInputFor:passed];
    }
    MatchWorld* const world = _worlds ? _worlds->world() : nullptr;
    const Session* const session = world && _interface->flow() ? _interface->flow()->session() : nullptr;
    Scene& scene = session ? world->scene : [self scene];
    Renderer& renderer = session ? *world->renderer : [self renderer];
    if ((session != nullptr) != _showedMatch) {  // Both renderers draw the same menus, so one has to be done before the other begins.
        _showedMatch = !_showedMatch;
        if (_showedMatch) [self renderer].rest();
        else if (world) world->renderer->rest();
    }
    if (_testSeconds <= 0) {  // That test measures the approved look.
        [self matchBrightness:passed];
        [self prepare:renderer inMatch:session != nullptr];
    }
    renderer.resize(uint32_t(drawable.texture.width), uint32_t(drawable.texture.height));
    const bool fresh = renderer.wants_scene();
    const float behind = _behind += passed;  // Since the scene was last brought up to date.
    if (fresh) _behind = 0;
    if (!fresh) {
        // This picture is made from two others.
    } else if (session) {
        const Settings& settings = _interface->interface().settings;
        world->show->field_of_view = settings.field_of_view;
        world->show->reduce_motion = settings.reduce_motion;
        world->show->shake = settings.reduce_motion ? 0 : settings.camera_shake;
        world->show->soften_flashes = settings.soften_flashes;
        world->show->update(scene, *session, behind, [&](const Scene& s, uint32_t image) { return world->renderer->in_full(s, image); });
        if (GameAudio* const audio = _interface->audio())
            for (const Clutter::Knock& k : world->show->take_knocks()) {
                if (k.magazine) audio->match().magazine_lands(k.at, k.speed, k.grams);
                else audio->match().knock(k.at, k.material, k.speed, k.grams);
            }
        _camera = world->show->camera();
    } else if (_menus) {
        _menus->update(_interface->interface(), seconds, behind);
        _camera = _menus->world().show->camera();
    } else {
        animate(scene, seconds);
        _tryOut.update(scene, _camera, behind);
    }
    if (fresh) scene.daylight.advance(behind);

    __weak GameAppDelegate* weak = self;
    [drawable addPresentedHandler:^(id<MTLDrawable> d) { [weak shownAt:d.presentedTime]; }];
    const auto drew = [weak](const FrameTiming& t) { [weak drew:t]; };
    if (session || _testSeconds > 0 || !_interface->draw_behind(renderer, drawable.texture, drawable, drew)) renderer.draw(scene, _camera, seconds, drawable.texture, drawable, drew);

    [self drewBehindOpening];

    if (now - _titleUpdated > 0.5) {
        _titleUpdated = now;
        [self showTiming];
    }
    if (_testSeconds > 0 && seconds > _testSeconds) {
        [self stopDrawing];
        [self renderer].wait_until_idle();
        [self finishDisplayTest];
    }
}

// Has the map of the next match made, tells the match when it is there, and keeps the Mac awake for it.
- (void)prepareMatch {
    MatchFlow* const flow = _interface->flow();
    if (!flow || !_worlds) return;
    const Session* running = flow->running();
    // Once the menus are up, one map is made ahead of time, so that Play rarely has to wait.
    const bool ahead = !_worlds->started() && !_opening && CACurrentMediaTime() - _menusSince > 1;
    const Profile& profile = _interface->interface().profile;
    if ((running && running->has_picture()) || ahead) {
        const PlayerCard card = card_of(profile, "");
        _worlds->want(flow->wanted_map(profile), {card.outfit, card.loadout});
    }
    const std::string problem = _worlds->take_problem();
    if (!problem.empty() && running) flow->fail(problem), running = nullptr;
    flow->map_on_show(_worlds->world() ? std::optional(_worlds->world()->map) : std::nullopt);

    if ((running != nullptr) == (_busy != nil)) return;
    if (running) {
        _busy = [NSProcessInfo.processInfo beginActivityWithOptions:NSActivityUserInitiated | NSActivityLatencyCritical | NSActivityIdleDisplaySleepDisabled reason:@"In a match"];
    } else {
        [NSProcessInfo.processInfo endActivity:_busy];
        _busy = nil;
    }
}

// Nothing is drawn while the window is covered or minimized, but the others in the match play on.
- (void)playUnseen {
    const CFTimeInterval now = CACurrentMediaTime();
    if (!_link || !_interface->flow() || now - _previous < 0.1) return;
    if (!_interface->flow()->running() && !_playTest) return;  // Menus nobody sees can wait, but not in a test.
    const float passed = float(std::min(now - _previous, 0.25));
    _previous = now;
    [self readInputFor:passed];
}

- (void)readInputFor:(float)passed {
    _pad.read([self](const InputEvent& e) { [self heard:e]; });
    Interface& ui = _interface->interface();
    ui.set_pad_brand(_pad.brand());
    const CGSize size = _view.metalLayer.drawableSize;
    [self prepareMatch];
    const ControlState controls = _interface->update(passed, {float(size.width), float(size.height)});

    // The match takes the mouse as soon as nothing on screen needs it, and gives it back when something does.
    const BOOL menus = ui.wants_pointer() || ui.borrows_pointer();
    if (menus != _view.menus) {
        _view.menus = menus;
        if (menus) [_view letGo];
        else if (_window.isKeyWindow) [_view capture];
    }

    if (_menus && !ui.in_match() && !ui.hunter_kinds.empty()) _menus->want(menu_look(ui.profile, ui.hunter_kinds), passed);
    if (!ui.in_match() || _menus || _interface->flow()) {  // The place behind the menus and a match have their own cameras.
        _wasInMenus = YES;
        return;
    }
    if (_wasInMenus) _camera.yaw = _scene->spawn_yaw, _camera.pitch = 0, _wasInMenus = NO;
    PlayerInput input;
    input.move = controls.move;
    input.jump = controls.is_pressed(Action::kJump);
    input.sprint = controls.is_held(Action::kSprint);
    _camera.yaw += controls.turn.x;
    _camera.pitch = clamp(_camera.pitch + controls.turn.y, radians(-86), radians(86));
    _camera.field_of_view = ui.settings.field_of_view;
    if (Hands* hands = _tryOut.hands.get()) {
        if (controls.is_held(Action::kFire)) hands->fire();
        if (controls.is_pressed(Action::kReload)) hands->reload();
        if (controls.is_pressed(Action::kInspect)) hands->inspect();
    }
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
    if (t.only_shown) return void(_showing = t.gpu_ms / 1000);
    _gpu.push_back(t.gpu_ms);
    _cpu.push_back(t.cpu_ms);
    if (_testSeconds <= 0) _drawn.push_back({t.gpu_ms / 1000, CACurrentMediaTime()});
}

- (void)showTiming {
    std::lock_guard<std::mutex> hold(_lock);
    if (_testSeconds > 0 || _shownAt.size() < 2 || _gpu.empty()) return;
    double rate = double(_shownAt.size() - 1) / (_shownAt.back() - _shownAt.front()), gpu = 0;
    for (double g : _gpu) gpu += g / double(_gpu.size());
    const char* place = _showedMatch ? map_name(_worlds->world()->map) : _menus ? "Menus" : "Greybox";
    // What Settings, Graphics came to. In full it says nothing.
    NSString* const size = _steady.scale() < 1 ? [NSString stringWithFormat:@" · Drawn at %.0f%%", double(_steady.scale()) * 100] : @"";
    NSString* const quality = _steady.quality() == Quality::kBalanced ? @" · Balanced" : _steady.quality() == Quality::kUltra ? @" · Ultra" : @"";
    // Not %s, which takes the name for old Mac text and garbles the apostrophe in "Rats’ Kitchen".
    _window.subtitle = [NSString stringWithFormat:@"%@ · %.0f fps · GPU %.1f ms%@%@%@", @(place), rate, gpu, size, quality, _view.menus || _view.captured ? @"" : @" · Click to look around"];
    _interface->set_frame_rate(int(rate + 0.5));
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

- (void)windowDidResignKey:(NSNotification*)note {
    [_view letGo];
    if (_interface) _interface->handle({.what = InputEvent::What::kLoseFocus});
}
- (BOOL)applicationShouldTerminateAfterLastWindowClosed:(NSApplication*)app { return YES; }
- (BOOL)applicationSupportsSecureRestorableState:(NSApplication*)app { return YES; }
- (void)applicationWillTerminate:(NSNotification*)note {
    [_opening stop];
    [_view letGo];
    [_unseen invalidate];
    if (_interface) _interface->save_settings();
    if (_interface && _interface->flow()) _interface->flow()->answer({Request::What::kLeaveMatch}, _interface->interface().profile);  // Says goodbye to the others.
    [self stopDrawing];
    if (_renderer) _renderer->wait_until_idle();
    _menus.reset();
    _worlds.reset();
}

- (void)changeLight:(NSMenuItem*)item {
    if (_link) [self scene].daylight.change_to(Phase(item.tag));
}
// Jumps straight to one of the designed screens, with sample players and the clock stopped.
- (void)showScreen:(NSMenuItem*)item {
    if (_interface) _interface->show_sample(item.title.UTF8String, true);
}
- (void)showMainMenu:(NSMenuItem*)item {
    if (_interface) _interface->show_game();
}
- (BOOL)validateMenuItem:(NSMenuItem*)item {
    if (item.action != @selector(changeLight:)) return YES;
    item.state = _link && [self scene].daylight.target() == Phase(item.tag) ? NSControlStateValueOn : NSControlStateValueOff;
    return _link != nil;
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
    [add(@"Edit") addItemWithTitle:@"Paste" action:@selector(paste:) keyEquivalent:@"v"];
    NSMenu* view = add(@"View");
    NSMenuItem* full = [view addItemWithTitle:@"Enter Full Screen" action:@selector(toggleFullScreen:) keyEquivalent:@"f"];
    full.keyEquivalentModifierMask = NSEventModifierFlagCommand | NSEventModifierFlagControl;
    [view addItem:NSMenuItem.separatorItem];
    NSArray<NSString*>* times = @[ @"Hiding Light", @"Active Hunt Light", @"Final Frenzy Light" ];
    for (int i = 0; i < kPhaseCount; ++i)
        [view addItemWithTitle:times[NSUInteger(i)] action:@selector(changeLight:) keyEquivalent:[NSString stringWithFormat:@"%d", i + 1]].tag = i;
    [view addItem:NSMenuItem.separatorItem];
    NSMenuItem* screens = [view addItemWithTitle:@"Screens" action:nil keyEquivalent:@""];
    screens.submenu = [[NSMenu alloc] initWithTitle:@"Screens"];
    [screens.submenu addItemWithTitle:@"Back to the Main Menu" action:@selector(showMainMenu:) keyEquivalent:@"0"];
    [screens.submenu addItem:NSMenuItem.separatorItem];
    for (const std::string& screen : SampleMatch::scenes()) [screens.submenu addItemWithTitle:@(screen.c_str()) action:@selector(showScreen:) keyEquivalent:@""];
    NSMenu* window = add(@"Window");
    [window addItemWithTitle:@"Minimize" action:@selector(performMiniaturize:) keyEquivalent:@"m"];
    [window addItemWithTitle:@"Zoom" action:@selector(performZoom:) keyEquivalent:@""];
    [window addItemWithTitle:@"Close" action:@selector(performClose:) keyEquivalent:@"w"];
    NSApp.mainMenu = bar;
    NSApp.windowsMenu = window;
}
@end
