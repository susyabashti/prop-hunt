#import "app/interface_host.h"

#import <AppKit/AppKit.h>
#import <QuartzCore/QuartzCore.h>

#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <ctime>

#include "play/hunters.h"
#include "ui/catalogue.h"
#include "ui/owned.h"

namespace ph {
namespace {
NSString* const kSavedSettings = @"Settings";
NSString* const kSavedProgress = @"Progress";  // What the player has earned. On its own, so that the one can never spoil the other.
NSURL* picture_file(const PictureFile& p) { return [NSBundle.mainBundle URLForResource:@(p.file.c_str()) withExtension:nil subdirectory:@"pictures"]; }

void save(const Progress& p) { [NSUserDefaults.standardUserDefaults setObject:@(to_text(p).c_str()) forKey:kSavedProgress]; }

uint64_t any_number() {
    uint64_t any = 0;
    arc4random_buf(&any, sizeof any);
    return any;
}

Progress saved_progress(bool everything, const std::optional<std::string>& account) {
    Progress p;
    if (account) p = OurAccount::progress_in(*account);
    else if (NSString* saved = [NSUserDefaults.standardUserDefaults stringForKey:kSavedProgress]) read_text(saved.UTF8String, p);
    p.everything = everything;
    return p;
}

// How somebody new finds the settings: as they like the rest of their Mac.
void suit_system(Settings& s) {
    NSWorkspace* system = NSWorkspace.sharedWorkspace;
    s.reduce_motion = system.accessibilityDisplayShouldReduceMotion;
    s.solid_panels = system.accessibilityDisplayShouldReduceTransparency;
    s.read_aloud = system.voiceOverEnabled;
}

// In days since 1970, by the clock on the wall.
int today() {
    const time_t now = time(nullptr);
    tm here = {};
    localtime_r(&now, &here);
    return int((now + here.tm_gmtoff) / (24 * 60 * 60));
}
}

std::unique_ptr<InterfaceHost> InterfaceHost::create(id<MTLDevice> device, MTLPixelFormat output, const std::string& content, std::string& error) {
    auto h = std::make_unique<InterfaceHost>();
    NSBundle* bundle = NSBundle.mainBundle;
    h->atlas_bytes_ = [NSData dataWithContentsOfURL:[bundle URLForResource:@"ui" withExtension:@"atlas"]];
    if (!h->atlas_.read(static_cast<const uint8_t*>(h->atlas_bytes_.bytes), h->atlas_bytes_.length, error)) return nullptr;
    NSURL* const shaders = [bundle URLForResource:@"shaders" withExtension:@"metallib"];
    h->drawing_ = UiRenderer::create(device, shaders, h->atlas_, output, error);
    if (!h->drawing_) return nullptr;
    for (const PictureFile& p : picture_files())
        if (!h->drawing_->load_picture(p.slot, picture_file(p))) return error = "The picture " + p.file + " is missing", nullptr;
    h->interface_ = std::make_unique<Interface>(h->atlas_);
    h->interface_->chance = any_number;
    h->sample_ = std::make_unique<SampleMatch>(h->interface_->profile);

    std::string problem;
    h->interface_->hunter_kinds = load_hunter_kinds(content, problem);
    if (h->interface_->hunter_kinds.empty()) NSLog(@"No Hunters to choose from: %s", problem.c_str());
    NSURL* const made = [bundle.resourceURL URLByAppendingPathComponent:@"hunter-pictures"];
    if (h->drawing_->load_picture(kHunterFaces, [made URLByAppendingPathComponent:@"faces.png"]) && h->drawing_->load_picture(kHunterGloves, [made URLByAppendingPathComponent:@"gloves.png"]))
        h->interface_->hunter_pictures = int(h->interface_->hunter_kinds.size());
    if (!h->hunter_renderer_.start(device, shaders, [bundle.resourceURL URLByAppendingPathComponent:@"packed-pictures"], error)) return nullptr;
    h->hunter_show_ = std::make_unique<HunterShow>(content, [r = &h->hunter_renderer_](const OnStage& stage, const std::atomic<bool>& stop, std::string& e) { return r->prepare(stage, stop, e); });
    h->drawing_->draw_pictures = [host = h.get()](id<MTLCommandBuffer> commands, uint32_t slot) { host->draw_hunter(commands, slot); };
    h->computer_ = [device.name stringByReplacingOccurrencesOfString:@"Apple " withString:@""].UTF8String;
    h->set_display(int(NSScreen.mainScreen.maximumFramesPerSecond), NSScreen.mainScreen.maximumPotentialExtendedDynamicRangeColorComponentValue > 1);
    h->can_make_frames_ = Renderer::can_make_frames_between(device);
    return h;
}

void InterfaceHost::connect(MatchServices services, std::unique_ptr<OurAccount> account) {
    account_ = std::move(account);
    flow_ = std::make_unique<MatchFlow>(std::move(services));
    sampling_ = false;
}

bool InterfaceHost::show_sample(std::string_view name, bool hold) {
    if (flow_) flow_->answer({Request::What::kLeaveMatch}, interface_->profile);
    if (!sampling_) earned_ = interface_->progress;
    sampling_ = true;
    return sample_->set_scene(name, *interface_, hold);
}

void InterfaceHost::show_game() {
    if (!flow_) return void(show_sample("main", false));
    if (sampling_) interface_->progress = earned_;
    sampling_ = false;
    interface_->show(Screen::kMain);
}

bool InterfaceHost::draw_behind(Renderer& renderer, id<MTLTexture> target, id<CAMetalDrawable> drawable, std::function<void(const FrameTiming&)> done) {
    const Interface::Behind behind = interface_->behind();
    if (behind.picture == kNoPicture) return false;
    renderer.draw_picture(drawing_->picture(behind.picture), behind.part, target, drawable, std::move(done));
    return true;
}

void InterfaceHost::set_frame_rate(int frames_a_second) { own_menu().frames_a_second = frames_a_second; }

void InterfaceHost::start_sound(const std::string& content, bool aloud) {
    aloud_ = aloud;
    audio_ = std::make_unique<GameAudio>();
    std::string problem;
    if (!audio_->open(content, problem)) NSLog(@"No sounds: %s", problem.c_str());
    open_output();
}

void InterfaceHost::open_output() {
    output_ = SoundOutput::start([this, audio = audio_.get(), aloud = aloud_](float* out, int frames) {
        audio->render(out, frames);
        if (aloud) return;
        float most = loudest_.load(std::memory_order_relaxed);
        for (int i = 0; i < 2 * frames; ++i) most = std::max(most, std::fabs(out[i])), out[i] = 0;
        loudest_.store(most, std::memory_order_relaxed);
    }, no_output_);
}

void InterfaceHost::play_sounds(const std::vector<Request>& asked, float seconds) {
    if (!audio_) return;
    Session* const company = flow() ? flow_->company() : nullptr;
    if (company) audio_->talk(interface_->settings, *company, interface_->talks(), seconds);
    else audio_->no_talk();
    use_microphone();
    const Session* match = flow() ? flow_->session() : nullptr;
    if (match) audio_->in_match(interface_->settings, *match, seconds);
    else audio_->music_waits = interface_->quiet(), audio_->in_menus(interface_->settings, seconds);
    for (const Request& r : asked) {
        if (r.what != Request::What::kTestWhistle) continue;
        if (!output_) open_output();  // There may be headphones by now.
        const SoundBank& bank = audio_->bank();
        if (!output_) interface_->notify(no_output_);
        else if (bank.sounds().empty() || (bank.loaded() == 1 && !bank.problem().empty())) interface_->notify("The game has no sound yet");
    }
    audio_->interface({interface_->take_cue(), asked, menu(), match != nullptr}, seconds);
    audio_->hands(hunter_show_->move().what, hunter_show_->move().weapon);
}

void InterfaceHost::read_aloud() {
    const std::vector<SpokenLine> lines = interface_->take_lines();
    if (!audio_) return;
    if (!voice_ && !lines.empty()) voice_ = std::make_unique<SystemVoice>(aloud_);
    const float volume = slider(interface_->settings.volume, Settings().volume);
    for (const SpokenLine& l : lines) voice_->say(l, volume);
    audio_->reading = voice_ && voice_->speaking();
}

// The system asks the player as soon as they turn team voice on, and not in the middle of their first match.
void InterfaceHost::use_microphone() {
    if (interface_->settings.team_voice == 0) {
        may_listen_ = false;
        if (microphone_) microphone_->want(false);
        return;
    }
    if (!may_listen_ && !asking_) {
        switch (Microphone::allowed()) {
            case Microphone::Allowed::kYes: may_listen_ = true; break;
            case Microphone::Allowed::kNo: return turn_off_voice("To talk, allow the microphone in System Settings, Privacy & Security");
            case Microphone::Allowed::kNotAsked:
                asking_ = true;
                Microphone::ask([this, here = std::weak_ptr<bool>(here_)](bool) {
                    if (!here.expired()) asking_ = false;  // The next frame looks at the answer.
                });
                break;
        }
    }
    const bool wanted = may_listen_ && audio_->wants_microphone();
    if (wanted && !microphone_) microphone_ = std::make_unique<Microphone>([voice = &audio_->my_voice()](const float* samples, int count, double rate) { voice->feed(samples, count, rate); });
    if (!microphone_) return;
    microphone_->want(wanted);
    if (std::string why = microphone_->take_problem(); !why.empty()) turn_off_voice(std::move(why));
}

void InterfaceHost::turn_off_voice(std::string why) {
    interface_->settings.team_voice = 0;
    save_settings();
    interface_->notify(std::move(why));
}

// Right after the match has moved on, while what just happened is known. `match` is null while menus are open.
void InterfaceHost::vibrate(const Session* match, float seconds) {
    const float strength = interface_->settings.vibration;
    if (vibration_ != strength) {  // Somebody moves the slider, and should feel what it does.
        if (vibration_ >= 0 && rumble_.still()) rumble_.feel({.heavy = 0.6f, .light = 0.5f, .lasts = 0.25f});
        vibration_ = strength;
    } else if (!match && was_in_match_) {
        rumble_.stop();
    }
    was_in_match_ = match != nullptr;
    if (match && !match->replaying() && controls_.last_device() == Device::kController)
        for (const Event& e : match->events()) rumble_.feel(jolt_of(e, match->my_number(), match->me()));
    pad_rumble_.run(rumble_.update(seconds, strength));
}

void InterfaceHost::load_settings(bool everything, const std::optional<std::string>& account) {
    saves_ = true;
    suit_system(interface_->settings);
    if (NSString* saved = [NSUserDefaults.standardUserDefaults stringForKey:kSavedSettings]) read_text(saved.UTF8String, interface_->settings, interface_->profile);
    interface_->progress = saved_progress(everything, account);
    take_off_unowned(interface_->profile, interface_->progress, interface_->hunter_kinds);
    sample_->answer({Request::What::kLoadoutChanged}, *interface_);
}

Profile InterfaceHost::saved_profile(const std::vector<HunterKind>& hunters, bool everything, const std::optional<std::string>& account) {
    Settings s;
    Profile p;
    if (NSString* saved = [NSUserDefaults.standardUserDefaults stringForKey:kSavedSettings]) read_text(saved.UTF8String, s, p);
    take_off_unowned(p, saved_progress(everything, account), hunters);
    return p;
}

Settings InterfaceHost::saved_settings() {
    Settings s;
    Profile p;
    suit_system(s);
    if (NSString* saved = [NSUserDefaults.standardUserDefaults stringForKey:kSavedSettings]) read_text(saved.UTF8String, s, p);
    return s;
}

void InterfaceHost::save_settings() const {
    if (saves_) [NSUserDefaults.standardUserDefaults setObject:@(to_text(interface_->settings, interface_->profile).c_str()) forKey:kSavedSettings];
}

void InterfaceHost::save_progress() const {
    if (saves_ && !sampling_ && !account_) save(interface_->progress);
}

void InterfaceHost::handle(const InputEvent& e) {
    interface_->handle(e);
    if (!interface_->keeps(e)) controls_.handle(e);
    if (e.what == InputEvent::What::kLoseFocus) rumble_.stop(), pad_rumble_.run({});
}

void InterfaceHost::show(float seconds, float2 pixels, const MenuState& menus, const HudState& match) {
    const CFTimeInterval began = CACurrentMediaTime();
    interface_->update(seconds, pixels, menus, match);
    hunter_show_->update(*interface_, seconds);
    load_pictures_of(interface_->profile.hunter);
    load_pictures_of(menus.map);
    load_large_levels();
    pixels_ = pixels;
    drawing_->set_shapes(interface_->painter());
    build_seconds_ = CACurrentMediaTime() - began;
}

void InterfaceHost::load_pictures_of(const std::string& hunter) {
    if (hunter == pictured_hunter_) return;
    pictured_hunter_ = hunter;
    for (const PictureFile& p : pictures_of_hunter(hunter))
        if (!drawing_->load_picture(p.slot, picture_file(p))) NSLog(@"The picture %s is missing", p.file.c_str());
}

void InterfaceHost::load_pictures_of(MapId map) {
    if (map == pictured_map_) return;
    pictured_map_ = map;
    for (const PictureFile& p : pictures_of_map(map))
        if (!drawing_->load_picture(p.slot, picture_file(p))) NSLog(@"The picture %s is missing", p.file.c_str());
}

void InterfaceHost::load_large_levels() {
    const std::array<int, 2> levels = interface_->large_levels();
    for (const int level : levels) {
        if (!level || pictured_levels_[size_t(level % 2)] == level) continue;
        pictured_levels_[size_t(level % 2)] = level;
        for (const PictureFile& p : pictures_of_level(level))
            if (!drawing_->load_picture(p.slot, picture_file(p))) NSLog(@"The picture %s is missing", p.file.c_str());
    }
}

void InterfaceHost::draw_hunter(id<MTLCommandBuffer> commands, uint32_t slot) {
    const HunterShow::Now& now = hunter_show_->now();
    id<MTLTexture> picture = nil;
    if (now.stage && pixels_.x >= 1 && pixels_.y >= 1) {
        const float left = std::clamp(std::floor(now.seen.x * pixels_.x), 0.f, pixels_.x - 1), top = std::clamp(std::floor(now.seen.y * pixels_.y), 0.f, pixels_.y - 1);
        const float right = std::clamp(std::ceil(now.seen.right() * pixels_.x), left + 1, pixels_.x), bottom = std::clamp(std::ceil(now.seen.bottom() * pixels_.y), top + 1, pixels_.y);
        const MTLScissorRect seen = {NSUInteger(left), NSUInteger(top), NSUInteger(right - left), NSUInteger(bottom - top)};
        picture = hunter_renderer_.draw(commands, *now.stage, now.prepared.get(), now.light, NSUInteger(pixels_.x), NSUInteger(pixels_.y), seen, slot);
    } else {
        hunter_renderer_.forget_picture();
    }
    if (picture != hunter_picture_) drawing_->set_picture(kHunterOnShow, hunter_picture_ = picture);
}

ControlState InterfaceHost::update(float seconds, float2 pixels) {
    Interface& ui = *interface_;
    controls_.bindings = ui.settings.bindings;
    controls_.tuning = ui.settings.tuning;
    const bool menus = ui.wants_pointer();
    if (menus != pointer_was_wanted_) controls_.let_go();
    pointer_was_wanted_ = menus;
    MatchFlow* const game = flow();
    const Session* const match = game ? game->session() : nullptr;
    StickHelp help;
    if (match && !menus && ui.settings.aim_help && controls_.last_device() == Device::kController) help = aim_help_.update(*match, seconds);
    else aim_help_.forget();
    controls_.crouches(match && match->me().crouched);
    ControlState controls = controls_.take(seconds, game ? game->controls_a_prop() : hud().team == Team::kProps, hud().hunter.aim > 0.5f, help);
    if (menus) controls = {};

    own_menu().computer = computer_;
    own_menu().changed_files = changed_files_;
    own_menu().displays_hz = displays_hz_;
    own_menu().display_is_bright = display_is_bright_;
    own_menu().can_make_frames = can_make_frames_;
    if (game) {
        own_menu().today = today();
        game->honours = ui.progress.honours();
        game->update(seconds, controls, ui.profile);
        if (account_) {                       // Our servers say what was earned.
            if (account_->keep_up(seconds, *game, ui)) game->answer({Request::What::kLoadoutChanged}, ui.profile), save_settings();
        } else {
            const std::vector<RoundDeeds> done = game->take_deeds();
            for (const RoundDeeds& d : done) ui.progress.add(d, own_menu().today);
            if (!done.empty()) save_progress();
        }
    } else {
        sample_->update(seconds, controls);
    }
    vibrate(menus || !game ? nullptr : game->session(), seconds);
    show(seconds, pixels, menu(), hud());
    const std::vector<Request> asked = ui.take_requests();
    read_aloud();
    play_sounds(asked, seconds);  // Before the answers, which may end the match.
    for (const Request& r : asked) {
        if (r.what == Request::What::kSettingsChanged || r.what == Request::What::kLoadoutChanged) save_settings();
        if (r.what == Request::What::kProgressChanged) save_progress();
        if (r.what == Request::What::kQuit && quit) quit();
        NSPasteboard* clipboard = NSPasteboard.generalPasteboard;
        if (r.what == Request::What::kCopyInvite) [clipboard clearContents], [clipboard setString:@(r.text.c_str()) forType:NSPasteboardTypeString];
        if (r.what == Request::What::kPaste) ui.enter_text([clipboard stringForType:NSPasteboardTypeString].UTF8String ?: "");
        if (game && account_) account_->answer(r);
        if (game) game->answer(r, ui.profile);
        else sample_->answer(r, ui);
    }
    if (game)
        if (std::string note = game->take_note(); !note.empty()) ui.notify(std::move(note));
    return controls;
}

}  // namespace ph
