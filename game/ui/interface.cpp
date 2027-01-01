#include "ui/interface.h"

#include <algorithm>
#include <cstdio>

namespace ph {

using namespace theme;

std::string clock_text(float seconds) {
    const int s = max(int(std::ceil(seconds - 0.001f)), 0);
    char text[16];
    std::snprintf(text, sizeof text, "%d:%02d", s / 60, s % 60);
    return text;
}

// --- Getting around ---

void Interface::show(Screen screen) {
    trail_.clear();
    if (screen == screen_) return;
    leaving_ = screen_;
    screen_ = screen;
    age_ = leaving_age_ = 0;
    list_ = {};
    waiting_ = Action::kCount;
    ui_.forget_focus();
    if (screen == Screen::kPlay) open_maps();
    if (screen == Screen::kHunters) open_picker();
    if (screen == Screen::kRewards) {             // Whoever comes back from what it leads to finds the page they left.
        track_ = {}, carry_ = {};
        if (leaving_ != Screen::kLoadout && leaving_ != Screen::kBarrel) rewards_page_ = RewardsPage::kLevel;
    }
    if (screen == Screen::kBarrel) open_box();
    // Whoever comes back from a Hunter finds it as they left it.
    if (screen == Screen::kInventory && leaving_ != Screen::kHunters) open_inventory();
    // It opens at the weapon that matters most. Only whoever chose a Hunter comes back to where they were.
    if (screen == Screen::kLoadout) open_loadout({.slot = leaving_ == Screen::kHunters ? slot_ : 0});
}

void Interface::show_settings(SettingsPage page) {
    go(Screen::kSettings);
    page_ = page;
}

void Interface::go(Screen screen) {
    if (screen == screen_) return;
    std::vector<Screen> trail = trail_;
    trail.push_back(screen_);
    show(screen);
    trail_ = trail;
}

void Interface::back() {
    ui_.cue(Cue::kBack);
    if (trail_.empty()) return show(in_match_ ? Screen::kMatch : in_lobby_ ? Screen::kLobby : Screen::kMain);
    std::vector<Screen> trail = trail_;
    const Screen to = trail.back();
    trail.pop_back();
    show(to);
    trail_ = trail;
}

bool Interface::wants_pointer() const { return dialog_ != Dialog::kNone || screen_ != Screen::kMatch || results_ || hunters_wait(); }

void Interface::notify(std::string message) {
    note_ = std::move(message);
    ui_.cue(Cue::kMessage);
    note_age_ = 0;
    speak(note_);
}

Interface::Behind Interface::behind() const {
    // Where a map is picked, its picture fills the screen. The place for choosing a Hunter is a picture of its own.
    if (screen_ == Screen::kPlay && !in_match_ && age_ >= kPanelIn) return {map_picture(MapId(maps_.now)), fill_part(map_picture(MapId(maps_.now)), pixels_)};
    if (in_match_ || (screen_ != Screen::kHunters && (screen_ != Screen::kBarrel || box_.hunter < 0)) || age_ < kPanelIn) return {};
    return {kHunterPlace, fill_part(kHunterPlace, pixels_)};
}

MenuShot Interface::menu_shot() const {
    constexpr float kTall = 0.265f;                // Room for all of a tall Hunter with a hat, and their shadow.
    const float2 kStands{1000, 510};           // Between the menu and the party, feet above the bottom.
    MenuShot shot{.cut = settings.reduce_motion};
    float2 at = kStands;
    float tall = kTall;
    if (const Rect window = settings_window(); screen_ == Screen::kSettings && window.w > 0) {
        at = window.centre();
        tall = kTall * 1.95f;
        if (page_ == SettingsPage::kGraphics) tall = kTall * 2.8f * tan(radians(settings.field_of_view * 0.5f)) / tan(radians(55.f));  // A narrower view sees less.
        if (page_ == SettingsPage::kCrosshair) shot.barrel = true, at.y = 432, tall = 0.33f;                                            // The aim point rests on the barrel.
    }
    const float high = whole().h;
    shot.at = float2(at.x - kWidth * 0.5f, kHeight * 0.5f - at.y) / (high * 0.5f);
    shot.tall = tall * high / kHeight;
    return shot;
}

Rect Interface::settings_window() const {
    if (covered_) return {};
    switch (page_) {
        case SettingsPage::kGraphics: return {980, 128, 420, 420};
        case SettingsPage::kCrosshair: return {980, 128, 420, 660};
        case SettingsPage::kAccessibility: return {980, 128, 420, 470};
        default: return {};
    }
}

// Whether it is a code for a lobby on our servers.
static bool letters_short(std::string_view code) { return std::count_if(code.begin(), code.end(), [](char c) { return c != '-' && c != ' '; }) <= std::ptrdiff_t(kShortCodeLetters); }

void Interface::ask(Request::What what, int value, std::string text) {
    using W = Request::What;
    // Trying again may go wrong for the same reason, and the player should hear about that too.
    if (what == W::kFindMatch || what == W::kHostMatch || what == W::kInvite || what == W::kJoinMatch) problem_.clear();
    Request r{what, value, std::move(text)};
    // Whoever has no account yet chooses a name first, and then goes on with what they wanted.
    const bool online = (what == W::kFindMatch && value == 0) || (what == W::kHostMatch && value != 2) || (what == W::kInvite && !in_lobby_) || (what == W::kJoinMatch && letters_short(r.text));
    if (online && menu_.account.link == AccountState::Link::kNew) return open_hello(), void(after_hello_ = std::move(r));
    requests_.push_back(std::move(r));
}

std::vector<Request> Interface::take_requests() {
    std::vector<Request> r;
    r.swap(requests_);
    return r;
}

void Interface::handle(const InputEvent& e) {
    if (hurry_arrival(e)) return;
    const bool press = e.what == InputEvent::What::kPress, release = e.what == InputEvent::What::kRelease;
    if (press || release) {
        const KeyPair& k = settings.bindings[size_t(Action::kScores)];
        if (e.key == k.keyboard || e.key == k.second || e.key == k.pad) {
            scores_ = press && screen_ == Screen::kMatch;
            if (scores_ && !e.repeat) ui_.forget_focus(), ui_.rows_only = true;  // No row is picked before the first press.
        }
        const KeyPair& t = settings.bindings[size_t(Action::kTalk)];
        if (e.key == t.keyboard || e.key == t.second || e.key == t.pad) {
            talks_ = press && !wants_text() && waiting_ == Action::kCount;
            // Not for a controller in the lobby, where the same button moves through the menu.
            if (talks() && !e.repeat && settings.team_voice == 0 && (screen_ == Screen::kMatch || !is_pad(e.key))) notify("Team voice is off. You can turn it on in Settings, under Sound");
        }
    }
    if (e.what == InputEvent::What::kLoseFocus) {
        scores_ = talks_ = false;
        speak("", true);  // Another app is in front now.
        if (screen_ == Screen::kMatch && !results_) show(Screen::kPause);
    }
    if (types_in_search(e)) return;
    if (press && wants_text()) {
        if (e.key == Key::kDelete && dialog_ != Dialog::kFriends) untype();
        else if (e.key == Key::kDelete && !code_.empty()) speak(spelled(code_.substr(code_.size() - 1)) + ", deleted", true), code_.pop_back();
        if (e.key == Key::kSpace) return;  // Part of the text, not a press of the button in focus.
    }
    ui_.handle(e);
}

bool Interface::keeps(const InputEvent& e) const {
    using W = InputEvent::What;
    if (wants_pointer()) return e.what == W::kPress;
    if (!borrows_pointer()) return false;
    if (e.what == W::kLook) return true;
    if (e.what != W::kPress) return false;  // What was held before can still be let go.
    switch (e.key) {
        case Key::kMouseLeft: case Key::kMouseRight: case Key::kMouseMiddle:
        case Key::kUp: case Key::kDown: case Key::kReturn:
        case Key::kPadUp: case Key::kPadDown: case Key::kPadBottom: return true;
        default: return false;
    }
}

// --- Every frame ---

Rect Interface::whole() const {
    const float s = min(pixels_.x / kWidth, pixels_.y / kHeight);
    const float w = pixels_.x / s, h = pixels_.y / s;
    return {(kWidth - w) * 0.5f, (kHeight - h) * 0.5f, w, h};
}

void Interface::update(float seconds, float2 pixels, const MenuState& menu, const HudState& hud) {
    const bool was_joining = menu_.joining || menu.joining;
    pixels_ = pixels;
    menu_ = menu;
    hud_ = &hud;
    ui_.calm = settings.reduce_motion;
    ui_.solid = settings.solid_panels;
    ui_.rows_only = screen_ == Screen::kMatch && (scores_ || !wants_pointer());
    borrows_ = std::any_of(hud.players.begin(), hud.players.end(), [](const HudPlayer& p) { return p.can_mute || p.can_report; });
    ui_.reads = settings.read_aloud;
    ui_.begin(seconds, pixels);
    ui_.paint.set_small_text(screen_ == Screen::kMatch ? 1 : settings.text_scale());

    // The game decides when a match or a lobby begins and ends. The screens follow.
    const bool was_playing = in_match_ || in_lobby_;
    const bool begins = !was_playing && (hud.in_match || menu.in_lobby);
    if (begins) progress.begin_match();
    // Only a match takes the player away from an open barrel. Whatever else changes, they find it when they go back.
    if (hud.in_match != in_match_) {
        in_match_ = hud.in_match;
        if (in_match_ || screen_ != Screen::kBarrel) show(in_match_ ? Screen::kMatch : menu.in_lobby ? Screen::kLobby : Screen::kMain);
        else trail_.clear();
    } else if (menu.in_lobby != in_lobby_ && !in_match_) {
        if (screen_ != Screen::kBarrel) show(menu.in_lobby ? Screen::kLobby : Screen::kMain);
        else trail_.clear();
    }
    in_lobby_ = menu.in_lobby;
    if (up(hud) && !results_ && in_match_) show(Screen::kMatch);  // The result replaces whatever is open.
    if (up(hud) != results_) {
        pay_ = false, rise_age_ = -1;
        if (results_ && in_match_ && (screen_ == Screen::kBarrel || screen_ == Screen::kYear || screen_ == Screen::kRewards)) show(Screen::kMatch);  // The next one begins.
    }
    stage_ = hud.stage;
    results_ = up(hud);
    if (menu.problem != problem_) {
        if (!menu.problem.empty()) {
            open(Dialog::kProblem);
            problem_ = menu.problem;
            problem_title_ = was_playing ? "The match ended" : was_joining ? "Could not join" : "Could not start";
        }
        else if (dialog_ != Dialog::kProblem) problem_.clear();
    }
    age_ += seconds;
    dialog_age_ += seconds;
    closing_age_ += seconds;
    copied_age_ += seconds;
    leaving_age_ += seconds;
    note_age_ += seconds;
    advance_arrival(seconds);
    follow_account();

    const float s = min(pixels.x / kWidth, pixels.y / kHeight);
    const float2 origin = (pixels - float2(kWidth, kHeight) * s) * 0.5f;
    const float gone = leaving_ == screen_ ? 1 : saturate(leaving_age_ / kPanelOut), here = saturate(age_ / kPanelIn);

    on_bench_ = {};
    ui_.paint.push(origin, s);
    // While Props hide, a Hunter sees only bright mist. It lies under every screen, so opening a menu shows no more.
    covered_ = hunters_wait();
    const float mist = covered_ ? 1 : ui_.glide(Ui::id("mist"), 0, 0.3f, 0.45f);
    if (covered_) ui_.glide(Ui::id("mist"), 1, 0.01f, 0.01f);
    if (mist > 0.004f) {
        ui_.paint.push_opacity(mist);
        ui_.paint.veil(rgb(0xd6e2f0).with(0.46f), 26, 1.12f, 0.9f);
        ui_.paint.glow(whole(), 220, 90, kWhite.with(0.62f));
        ui_.paint.pop();
    }
    if (!in_match_ && menu_place_shown < 1) ui_.paint.fill(whole(), kInk.with(1 - menu_place_shown));
    if (gone < 1) backdrop(leaving_, 1 - gone);
    if (arriving()) {
        ui_.paint.push_opacity(1 - menu_arrived());
        ui_.paint.veil(kNone, 26);
        ui_.paint.pop();
    }
    backdrop(screen_, ease_out(here) * menu_arrived());
    ui_.paint.pop();

    if (gone < 1 && leaving_ != Screen::kMatch) {
        ui_.asleep = true;
        ui_.paint.push(origin, s);
        ui_.paint.push_opacity(1 - gone);
        draw(leaving_);
        ui_.paint.pop();
        ui_.paint.pop();
        ui_.asleep = false;
    }
    ui_.paint.push(origin, s);
    ui_.asleep = dialog_ != Dialog::kNone || arriving();
    if (screen_ == Screen::kMatch) {
        ui_.paint.push_opacity(ease_out(here));
        draw(screen_);
        ui_.paint.pop();
    } else {
        // New screens rise into place with a small overshoot.
        const float rise = ui_.calm ? 0 : 1 - spring_out(here);
        ui_.paint.push_opacity(ease_out(here * 1.6f) * menu_arrived());
        ui_.paint.push_turn({kWidth * 0.5f, kHeight * 0.5f}, 0, 1 - 0.03f * rise);
        ui_.paint.push({0, 26 * rise}, 1);
        draw(screen_);
        ui_.paint.pop();
        ui_.paint.pop();
        ui_.paint.pop();
    }
    if (arriving()) arriving_logo();
    if (then_) std::exchange(then_, nullptr)();
    ui_.asleep = false;
    draw_dialog();
    if (note_age_ < 3.5f) {
        const float show_note = saturate(note_age_ / 0.2f) * saturate((3.5f - note_age_) / 0.3f);
        const TextStyle t = body(16, kPaper);
        const float w = ui_.paint.measure(note_, t) + 44;
        ui_.paint.lie_over();
        ui_.paint.push_opacity(show_note);
        ui_.smoke({(kWidth - w) * 0.5f, 776 + (ui_.calm ? 0 : 10 * (1 - ease_out(note_age_ / 0.2f))), w, 46}, 16, 0.78f);
        ui_.paint.text(note_, kWidth * 0.5f, 788, t.at(Align::kCentre));
        ui_.paint.pop();
    }
    ui_.paint.pop();
    ui_.end();
    if (!quiet()) read_aloud();
}

void Interface::draw(Screen screen) {
    switch (screen) {
        case Screen::kMain: main_menu(); break;
        case Screen::kPlay: play(); break;
        case Screen::kLobby: lobby(); break;
        case Screen::kLoadout: loadout(); break;
        case Screen::kHunters: hunter_picker(); break;
        case Screen::kSettings: settings_screen(); break;
        case Screen::kRewards: rewards(); break;
        case Screen::kBarrel: barrel(); break;
        case Screen::kYear: year_screen(); break;
        case Screen::kAccount: account_screen(); break;
        case Screen::kInventory: inventory(); break;
        case Screen::kPause: pause(); break;
        case Screen::kMatch:
            if (!hud_) break;
            match(*hud_);
            if (hud_->dark > 0) ui_.paint.fill(whole(), kInk.with(hud_->dark));
            break;
        case Screen::kCount: break;
    }
}

// The world behind each menu: how blurred, and how it is shaded so text stays readable.
void Interface::backdrop(Screen screen, float weight) {
    if (weight <= 0) return;
    Painter& p = ui_.paint;
    const Rect all = whole();
    const float least = covered_ ? 26 : 0;
    p.push_opacity(weight);
    auto down = [&](float from, float to, float a, float b) {  // A band shaded from one height to another, as parts of the screen.
        p.box({all.x, all.y + all.h * from, all.w, all.h * (to - from)}, {.fill = kInk.with(a), .fill_low = kInk.with(b), .smooth = true});
    };
    switch (screen) {
        case Screen::kMain:
            p.box({all.x, all.y, all.w * 0.26f, all.h}, {.fill = kInk.with(0.62f), .fill_low = kInk.with(0.36f), .sideways = true});
            p.box({all.x + all.w * 0.26f, all.y, all.w * 0.22f, all.h}, {.fill = kInk.with(0.36f), .fill_low = kInk.with(0), .sideways = true});
            break;
        case Screen::kPlay:
            map_place();
            // Dark where the list is, and clear where the place is to be seen.
            p.box({all.x, all.y, 640 - all.x, all.h}, {.fill = kInk.with(0.84f), .fill_low = kInk.with(0.56f), .sideways = true, .smooth = true});
            p.box({640, all.y, 330, all.h}, {.fill = kInk.with(0.56f), .fill_low = kInk.with(0), .sideways = true, .smooth = true});
            down(0, 0.22f, 0.5f, 0), down(0.55f, 1, 0, 0.64f);
            break;
        case Screen::kLobby: p.veil(kInk.with(0.16f), max(9.f, least), 1.1f, 1.1f); break;
        case Screen::kRewards:
        case Screen::kBarrel:
        case Screen::kYear:
        case Screen::kAccount:
        case Screen::kInventory:
        case Screen::kLoadout:
            if (screen == Screen::kBarrel && box_.hunter >= 0) {
                hunter_place();
                break;
            }
            p.veil(kNone, max(10.f, least), 1.15f);
            down(0, 0.4f, 0.5f, 0.16f), down(0.4f, 1, 0.16f, 0.5f);
            break;
        case Screen::kHunters: hunter_place(); break;
        case Screen::kSettings: {
            // The world shows through a window, so graphics and aim point changes can be seen at once.
            p.veil(kInk.with(0.28f), max(12.f, least), 1, 1, settings_window(), 28);
            break;
        }
        case Screen::kPause: p.veil(kInk.with(0.34f), max(8.f, least)); break;
        case Screen::kMatch:
        case Screen::kCount: break;
    }
    p.pop();
}

float Interface::scale_for(float needs_width) const {
    const float grow = settings.text_scale();
    return needs_width > 0 ? max(min(grow, whole().w / needs_width), 1.f) : grow;
}

void Interface::anchor(int side_x, int side_y, float needs_width) {
    const float grow = scale_for(needs_width);
    const Rect all = whole();
    // Where the still point is on the real screen, and where it was on the reference one.
    const float2 real = {side_x < 0 ? all.x : side_x > 0 ? all.right() : kWidth * 0.5f, side_y < 0 ? all.y : side_y > 0 ? all.bottom() : kHeight * 0.5f};
    const float2 reference = {side_x < 0 ? 0 : side_x > 0 ? kWidth : kWidth * 0.5f, side_y < 0 ? 0 : side_y > 0 ? kHeight : kHeight * 0.5f};
    ui_.paint.push(real - reference * grow, grow);
}

}  // namespace ph
