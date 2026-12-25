#import "app/interface_host.h"

#import <AppKit/AppKit.h>
#import <QuartzCore/QuartzCore.h>

#include "ui/catalogue.h"

namespace ph {
namespace {
NSString* const kSavedSettings = @"Settings";
}

std::unique_ptr<InterfaceHost> InterfaceHost::create(id<MTLDevice> device, MTLPixelFormat output, std::string& error) {
    auto h = std::make_unique<InterfaceHost>();
    NSBundle* bundle = NSBundle.mainBundle;
    h->atlas_bytes_ = [NSData dataWithContentsOfURL:[bundle URLForResource:@"ui" withExtension:@"atlas"]];
    if (!h->atlas_.read(static_cast<const uint8_t*>(h->atlas_bytes_.bytes), h->atlas_bytes_.length, error)) return nullptr;
    h->drawing_ = UiRenderer::create(device, [bundle URLForResource:@"shaders" withExtension:@"metallib"], h->atlas_, output, error);
    if (!h->drawing_) return nullptr;
    for (const PictureFile& p : picture_files())
        if (!h->drawing_->load_picture(p.slot, [bundle URLForResource:@(p.file) withExtension:nil subdirectory:@"pictures"])) return error = std::string("The picture ") + p.file + " is missing", nullptr;
    h->interface_ = std::make_unique<Interface>(h->atlas_);
    h->sample_ = std::make_unique<SampleMatch>(h->interface_->profile);
    MenuState& menu = h->sample_->menu();
    menu.computer = [device.name stringByReplacingOccurrencesOfString:@"Apple " withString:@""].UTF8String;
    menu.displays_hz = int(NSScreen.mainScreen.maximumFramesPerSecond);
    return h;
}

void InterfaceHost::load_settings() {
    saves_ = true;
    Settings& s = interface_->settings;
    NSWorkspace* system = NSWorkspace.sharedWorkspace;
    s.reduce_motion = system.accessibilityDisplayShouldReduceMotion;
    s.solid_panels = system.accessibilityDisplayShouldReduceTransparency;
    if (NSString* saved = [NSUserDefaults.standardUserDefaults stringForKey:kSavedSettings]) read_text(saved.UTF8String, s, interface_->profile);
    sample_->answer({Request::What::kLoadoutChanged}, *interface_);
}

void InterfaceHost::save_settings() const {
    if (saves_) [NSUserDefaults.standardUserDefaults setObject:@(to_text(interface_->settings, interface_->profile).c_str()) forKey:kSavedSettings];
}

void InterfaceHost::handle(const InputEvent& e) {
    interface_->handle(e);
    if (!interface_->wants_pointer() || e.what != InputEvent::What::kPress) controls_.handle(e);
}

ControlState InterfaceHost::update(float seconds, float2 pixels) {
    Interface& ui = *interface_;
    controls_.bindings = ui.settings.bindings;
    controls_.tuning = ui.settings.tuning;
    const bool menus = ui.wants_pointer();
    if (menus != pointer_was_wanted_) controls_.let_go();
    pointer_was_wanted_ = menus;
    const HudState& hud = sample_->hud();
    ControlState controls = controls_.take(seconds, hud.team == Team::kProps, hud.hunter.aim > 0.5f);
    if (menus) controls = {};

    sample_->update(seconds, controls);
    const CFTimeInterval began = CACurrentMediaTime();
    ui.update(seconds, pixels, sample_->menu(), sample_->hud());
    drawing_->set_shapes(ui.painter());
    build_seconds_ = CACurrentMediaTime() - began;
    for (const Request& r : ui.take_requests()) {
        if (r.what == Request::What::kSettingsChanged || r.what == Request::What::kLoadoutChanged) save_settings();
        if (r.what == Request::What::kQuit && quit) quit();
        NSPasteboard* clipboard = NSPasteboard.generalPasteboard;
        if (r.what == Request::What::kCopyInvite) [clipboard clearContents], [clipboard setString:@(r.text.c_str()) forType:NSPasteboardTypeString];
        if (r.what == Request::What::kPaste) ui.enter_text([clipboard stringForType:NSPasteboardTypeString].UTF8String ?: "");
        sample_->answer(r, ui);
    }
    return controls;
}

}  // namespace ph
