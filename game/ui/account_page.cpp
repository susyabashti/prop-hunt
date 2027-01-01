// The player's account on our servers: choosing a name, the page about it, the matches they played, and what they can do
// about somebody else. All of it shows AccountState and asks through Request::What::kAccount. Nothing here is there in a
// game that knows no servers of ours.
#include <algorithm>

#include "net/protocol.h"
#include "sim/map_file.h"
#include "ui/interface.h"
#include "ui/spoken.h"

namespace ph {

using namespace theme;

namespace {

constexpr std::string_view kChangedTitle = "This copy can't be played",
                           kChangedWords = "Some of the game's files were changed or are broken. Delete this copy, download the game again, and everything works. Your account is safe.",
                           kUnknownWords = "Our servers don't know this copy. It may be an older version, or its files were changed. Download the game again. Your account is safe.";

constexpr size_t kNameLetters = 14, kLongestCode = 20, kMacCodeLetters = 10, kInPiece = 5;  // As in services/lobby/accounts.go.
constexpr Colour kWrong = rgb(0xa6341a), kGood = kPropDeep;
constexpr Rect kLeftSide{40, 120, 440, 680}, kRightSide{520, 120, 880, 680};
constexpr int kAvoidedAtOnce = 5;

size_t letters_in(std::string_view s) { return size_t(std::count_if(s.begin(), s.end(), [](char c) { return (uint8_t(c) & 0xC0) != 0x80; })); }
void drop_letter(std::string& s) {
    while (!s.empty() && (uint8_t(s.back()) & 0xC0) == 0x80) s.pop_back();
    if (!s.empty()) s.pop_back();
}

// "7QF2M KX3BD"
std::string in_pieces(std::string_view code) {
    std::string out;
    for (size_t i = 0; i < code.size(); ++i) {
        if (i && i % kInPiece == 0) out += ' ';
        out += code[i];
    }
    return out;
}

int map_by_folder(const std::string& folder) {
    for (int m = 0; m < kMapCount; ++m)
        if (folder == map_folder(MapId(m))) return m;
    return -1;
}

std::string long_time(int seconds) {
    if (seconds < 3600) return clock_text(float(seconds));
    return std::to_string(seconds / 3600) + " h " + std::to_string(seconds / 60 % 60) + " min";
}

std::string day_words(long long seconds, int today) {
    const int ago = today - int(seconds / 86400);
    return ago == 0 ? "Today" : ago == 1 ? "Yesterday" : date_words(seconds);
}

std::string other_macs(int macs) { return macs <= 1 ? "Only this one" : "This one and " + count_of(macs - 1, "other", "others"); }

}  // namespace

// --- Asking ---

// What the player did to what they own. With an account our servers do it too, and have the last word.
void Interface::order(std::string what) {
    if (menu_.account.ours()) ask(Request::What::kOrder, 0, std::move(what));
    else ask(Request::What::kProgressChanged);
}

void Interface::wish(AccountWish what, std::string text) {
    wished_ = what;
    asked_age_ = 0;
    ask(Request::What::kAccount, int(what), std::move(text));
}

// Whether our servers would let the player in. If not, the panel that opens says why. Somebody new is asked for a name later, by ask().
bool Interface::may_enter() {
    const AccountState& a = menu_.account;
    if (!a.ours()) return true;
    if (a.away()) open(Dialog::kAway);
    else if (a.banned_until) open(Dialog::kBanned);
    else return true;
    return false;
}

void Interface::open_hello() {
    open(Dialog::kHello);
    typed_.clear();
    has_code_ = false;
}

void Interface::open_player(int number, std::string_view name) {
    open(Dialog::kPlayer);
    who_ = number, who_name_ = name;
    reporting_ = false, reason_ = 0;
}

void Interface::open_account(int page) {
    show(Screen::kAccount);
    account_page_ = page;
}

// Every frame, whatever is open.
void Interface::follow_account() {
    const AccountState& a = menu_.account;
    using L = AccountState::Link;
    asked_age_ += ui_.seconds();
    // In a match our servers decide when it is over. Files that somebody changed end it at once.
    const bool changed = menu_.changed_files || a.unknown_copy, playing = in_match_ || in_lobby_;
    if (menu_.changed_files && playing && !left_changed_) ask(Request::What::kLeaveMatch);
    left_changed_ = menu_.changed_files && playing;
    if (changed && !playing && !behind_film && !arriving() && dialog_ != Dialog::kChanged) open(Dialog::kChanged);
    if (!changed && dialog_ == Dialog::kChanged) open(Dialog::kNone);
    if (changed) return;
    const bool menus = screen_ == Screen::kMain && !in_match_ && !in_lobby_ && dialog_ == Dialog::kNone && !behind_film && !arriving() && age_ > kPanelIn;
    if (a.link == L::kNew && menus && !greeted_) greeted_ = true, open_hello();
    if (a.link == L::kHere && dialog_ == Dialog::kHello) {
        open(Dialog::kNone);
        notify("Hello, " + a.full_name());
        if (after_hello_) requests_.push_back(*std::exchange(after_hello_, std::nullopt));
    }
    if (dialog_ == Dialog::kNone) after_hello_.reset();
    if (a.link == L::kHere && menus && a.macs && !a.has_rescue && progress.level >= 5 && !profile.asked_rescue) {
        profile.asked_rescue = true;
        ask(Request::What::kSettingsChanged);
        open(Dialog::kRescue);
    }
    if (dialog_ == Dialog::kAway && a.link == L::kHere) open(Dialog::kNone), notify("Our servers are back");
    if (screen_ == Screen::kAccount && a.link == L::kNew && !ui_.asleep) then_ = [this] { back(); };  // It was deleted.
}

bool Interface::typing_name() const { return dialog_ == Dialog::kRename || (dialog_ == Dialog::kHello && !has_code_); }

void Interface::type(std::string_view text) {
    if (typing_name()) {
        for (size_t i = 0; i < text.size();) {
            const uint8_t c = uint8_t(text[i]);
            const size_t n = c < 0x80 ? 1 : c < 0xE0 ? 2 : c < 0xF0 ? 3 : 4;
            if (i + n > text.size()) break;
            const std::string_view letter = text.substr(i, n);
            i += n;
            uint32_t code = n == 1 ? c : c & (0x7Fu >> n);
            for (size_t k = 1; k < n; ++k) code = code << 6 | (uint8_t(letter[k]) & 0x3Fu);
            const bool plain = (c >= '0' && c <= '9') || (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || c == '-' || c == '_' || c == '.' || c == '\'';
            const bool space = c == ' ' && !typed_.empty() && typed_.back() != ' ';
            const bool abroad = code >= 0xC0 && code != 0xD7 && code != 0xF7 && ui_.paint.can_write(code);  // Such as É. Only what every screen can show.
            if ((plain || space || abroad) && letters_in(typed_) < kNameLetters) typed_ += letter;
        }
        return;
    }
    for (char c : text) {
        if (c >= 'a' && c <= 'z') c = char(c - 'a' + 'A');
        if (((c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9')) && typed_.size() < kLongestCode) typed_ += c;
    }
}

void Interface::untype() {
    if (typed_.empty()) return;
    std::string last = typed_;
    drop_letter(typed_);
    speak(spelled(last.substr(typed_.size())) + ", deleted", true);
}

// --- Small things ---

// What others see: a check on green when it counts.
void Interface::official_mark(float x, float y) {
    if (!menu_.account.ours()) return;
    Painter& p = ui_.paint;
    const std::string_view words = menu_.official ? "Official" : "Just for fun";
    const TextStyle t = display(20, menu_.official ? kInk : kPaper);
    const float w = p.measure(words, t) + (menu_.official ? 62 : 32);
    const Rect r{x, y, w, 40};
    if (menu_.official) {
        p.box(r, {.fill = kProp, .radius = 14, .line = 3});
        p.icon("check", {r.x + 14, r.y + 10, 20, 20}, kInk);
    } else {
        ui_.smoke(r, 14, 0.6f);
    }
    p.text(words, r.right() - 16, r.y + (r.h - p.line_height(t)) * 0.5f, t.at(Align::kRight));
}

std::string Interface::words_about_online() const {
    const AccountState& a = menu_.account;
    if (a.link != AccountState::Link::kHere || a.online <= 0) return {};
    return grouped(a.online) + " online, " + (a.playing ? grouped(a.playing) : "nobody") + " in a match";
}

// Under the party: how many play right now, or that nobody can say.
void Interface::online_sign() {
    Painter& p = ui_.paint;
    const bool away = menu_.account.away();
    const std::string words = away ? "Our servers don't answer" : words_about_online();
    if (words.empty()) return;
    const TextStyle t = body(15, kPaper);
    const float w = p.measure(words, t) + 50;
    const Rect r{1400 - w, 132, w, 38};
    const WidgetId id = Ui::id("online");
    const Press press = away ? ui_.press(id, r) : Press{};
    ui_.focus_ring(r, 14, press.focus);
    ui_.smoke(r, 14, mix(0.5f, 0.7f, press.hover));
    p.fill({r.x + 16, r.y + 14, 10, 10}, away ? kHunter : kQuiet, 5);
    p.text(words, r.x + 34, r.y + (r.h - p.line_height(t)) * 0.5f, t);
    if (away) ui_.name(id, words), ui_.kind(id, "button");
    if (press.clicked) open(Dialog::kAway);
}

// A line to type in, with what was typed so far.
void Interface::text_line(Rect r, std::string_view text, std::string_view empty, float size) {
    Painter& p = ui_.paint;
    const TextStyle t = display(size);
    const float y = r.y + (r.h - p.line_height(t)) * 0.5f;
    p.box(r, {.fill = kWell, .radius = 18, .line = 3, .line_colour = kPropDeep});
    float x = r.x + 22;
    if (text.empty()) p.text(empty, x + 8, y, t.in(rgb(0xa8957d)));
    else x += p.text(text, x, y, ui_.fitted(text, r.w - 60, t)) + 4;
    if (ui_.calm || std::fmod(ui_.now(), 1.0) < 0.55) p.fill({x, r.y + r.h * 0.5f - size * 0.55f, 3, size * 1.1f}, kInk, 1.5f);
}

Rect Interface::account_panel(std::string_view title, float width, float height, bool& close, bool closes) {
    const Rect r{720 - width * 0.5f, 436 - height * 0.5f, width, height};
    ui_.press(Ui::id("account-panel"), r, false);  // Clicks between the buttons stay here.
    ui_.paper(r);
    const TextStyle t = ui_.fitted(title, width - 72 - (closes ? 64 : 0), display(36));
    ui_.paint.text(title, r.x + 36, r.y + 30, t);
    close = closes && ui_.icon_button(Ui::id("account-close"), {r.right() - 36 - 48, r.y + 28, 48, 48}, "close", "Close");
    return r;
}

// The large button at the lower right corner. While our servers think, it waits.
bool Interface::account_button(Rect panel, std::string_view label, bool enabled) {
    Painter& p = ui_.paint;
    const bool busy = menu_.account.busy;
    const float w = p.measure(label, display(28)) + 80;
    const Rect r{panel.right() - 36 - w, panel.bottom() - 36 - 64, w, 64};
    const WidgetId id = Ui::id("account-main");
    ui_.focus_first(id);
    ui_.main_action(id);
    const bool pressed = ui_.button(id, r, busy ? "" : label, {.kind = ButtonKind::kMain, .text = 28, .enabled = enabled && !busy});
    if (busy) ui_.spinner(r.centre(), 18, 7, 36);
    ui_.name(id, busy ? "One moment" : label);
    return pressed && enabled && !busy;
}

// --- Panels ---

bool Interface::hello() {
    Painter& p = ui_.paint;
    const AccountState& a = menu_.account;
    const bool rename = dialog_ == Dialog::kRename || (dialog_ == Dialog::kNone && closing_ == Dialog::kRename), code = has_code_ && !rename;
    bool close = false;
    const Rect r = account_panel(rename ? "Change your name" : code ? "Bring your account here" : "What shall we call you?", 680, 400, close);
    const float left = r.x + 36, width = r.w - 72;
    float y = r.y + 96;
    const TextStyle says = body(17), small = body(15, kMute, Font::kBody);
    p.paragraph(code ? "On your other Mac, open your account and press Add another. Your rescue code works here too." : rename ? "The number behind it may change too. You can do this once a day." : "Just a name, no email and no password. A number behind it keeps two of the same name apart.",
                left, y, width, 24, says);
    y += 62;
    text_line({left, y, width, 74}, code ? in_pieces(typed_) : typed_, code ? "The code" : "Your name", code ? 28 : 36);
    if (!a.problem.empty()) ui_.two_lines(a.problem, left, y + 88, width, 21, body(15, kWrong));
    else p.text(code ? "It has 10 letters and digits, or 20 for a rescue code." : "2 to 14 letters. Everybody in a match sees it.", left, y + 88, small);

    if (!rename && ui_.link(Ui::id("hello-other"), {left - 14, r.bottom() - 36 - 54, p.measure(code ? "I'm new here" : "I have an account", body(17)) + 28, 44}, code ? "I'm new here" : "I have an account", "", kInk, false)) {
        has_code_ = !has_code_, typed_.clear();
        ui_.forget_focus();
        speak(words_for_account(), true);
    }
    if (code && ui_.button(Ui::id("hello-paste"), {r.right() - 36 - p.measure("Connect", display(28)) - 80 - 16 - 130, r.bottom() - 100, 130, 64}, "Paste", {.text = 22})) ask(Request::What::kPaste);
    const bool enough = code ? typed_.size() == kMacCodeLetters || typed_.size() == kLongestCode : letters_in(typed_) >= 2;
    if (account_button(r, rename ? "Change it" : code ? "Connect" : "Let's go", enough)) {
        sent_name_ = a.full_name();
        wish(rename ? AccountWish::kRename : code ? AccountWish::kUseCode : AccountWish::kMake, typed_);
    }
    if (rename && asked_age_ > 0 && asked_age_ < 60 && wished_ == AccountWish::kRename && !a.busy && a.problem.empty() && a.full_name() != sent_name_) return notify("You are " + a.full_name() + " now"), true;
    return close;
}

// A code to type elsewhere, for another Mac or for a lost one.
bool Interface::account_code() {
    Painter& p = ui_.paint;
    const AccountState& a = menu_.account;
    const bool rescue = (dialog_ == Dialog::kNone ? closing_ : dialog_) == Dialog::kRescue;
    const std::string& code = rescue ? a.rescue_code : a.mac_code;
    bool close = false;
    const Rect r = account_panel(rescue ? "Your rescue code" : "Add another Mac", 680, 380, close);
    const float left = r.x + 36, width = r.w - 72, y = r.y + 96;
    const TextStyle says = body(17), small = body(15, kMute, Font::kBody);
    if (code.empty()) {
        p.paragraph(rescue ? "If you ever lose this Mac, this code brings your account back, with everything in it. Keep it somewhere else, such as on your phone." : "You get a code to type there, when the game starts for the first time. Both Macs then share your account.", left, y, width, 25, says);
        if (rescue && a.has_rescue) p.text("You have one already. A new one takes its place.", left, y + 84, small);
        if (!a.problem.empty()) ui_.two_lines(a.problem, left, y + 110, width, 21, body(15, kWrong));
        if (account_button(r, rescue ? a.has_rescue ? "Make a new one" : "Show my code" : "Get a code", true)) wish(rescue ? AccountWish::kRescueCode : AccountWish::kMacCode);
        return close;
    }
    p.text(rescue ? "Write it down now. It is shown only this once." : "On the other Mac, press I have an account and type this.", left, y, says);
    const Rect box{left, y + 40, width, 80};
    p.fill(box, kWell, 18);
    const std::string pieces = in_pieces(code);
    const TextStyle t = ui_.fitted(pieces, width - 40, display(40)).at(Align::kCentre);
    p.text(pieces, box.centre().x, box.y + (box.h - p.line_height(t)) * 0.5f, t);
    if (!rescue) p.text("It works once, for the next " + clock_text(a.mac_code_seconds) + " minutes.", left, y + 136, small);
    const bool copied = copied_age_ < 2;
    if (ui_.button(Ui::id("account-copy"), {left, r.bottom() - 100, 200, 64}, copied ? "Copied" : "Copy it", {.icon = copied ? "check" : "copy", .text = 24})) {
        ask(Request::What::kCopyInvite, 0, code);
        copied_age_ = 0;
        speak("Copied", true);
    }
    const bool done = account_button(r, rescue ? "I have it" : "Done", true);
    return done || close;
}

// One sentence or two, and a button that does it.
bool Interface::account_question(std::string_view title, std::string_view words, std::string_view does, std::string_view other, bool& pressed, bool& pressed_other) {
    Painter& p = ui_.paint;
    bool close = false;
    const Rect r = account_panel(title, 600, 300, close);
    p.paragraph(words, r.x + 36, r.y + 94, r.w - 72, 25, body(17));
    if (!menu_.account.problem.empty() && dialog_ != Dialog::kAway) ui_.two_lines(menu_.account.problem, r.x + 36, r.y + 158, r.w - 72, 20, body(15, kWrong));
    pressed = account_button(r, does, true);
    pressed_other = !other.empty() && ui_.button(Ui::id("account-other"), {r.x + 36, r.bottom() - 100, p.measure(other, display(24)) + 64, 64}, other, {.text = 24});
    return close;
}

bool Interface::servers_away() {
    bool again = false, fun = false;
    const bool close = account_question("Our servers don't answer", "Official matches and barrels have to wait. What you own is safe, and you can still play just for fun on this Mac.", "Try again", "Play for fun", again, fun);
    if (again) wish(AccountWish::kTryAgain), speak("Trying again", true);
    if (fun) play_for_fun();
    return close || fun;
}

bool Interface::turned_away() {
    const AccountState& a = menu_.account;
    constexpr long long kForGood = 200'000'000'000;  // Thousands of years from now.
    std::string words = a.banned_until > kForGood ? "You can't play on our servers any more." : "You can't play on our servers until " + date_words(a.banned_until) + ".";
    if (!a.ban_reason.empty()) words += " Reason: " + a.ban_reason + (a.ban_reason.ends_with('.') ? "" : ".");
    words += " You can still play just for fun on this Mac.";
    bool fun = false, none = false;
    const bool close = account_question("You are banned", words, "Play for fun", "", fun, none);
    if (fun) play_for_fun();
    return close || fun;
}

// Nobody gets past this one. What they see does not say what was found, because that would only help with the next try.
void Interface::changed_copy() {
    Painter& p = ui_.paint;
    bool close = false;
    const Rect r = account_panel(kChangedTitle, 640, 300, close, false);
    p.paragraph(menu_.changed_files ? kChangedWords : kUnknownWords, r.x + 36, r.y + 94, r.w - 72, 25, body(17));
    if (account_button(r, "Quit", true)) ask(Request::What::kQuit);
}

void Interface::play_for_fun() {
    official_ = false, friends_only_ = false;
    then_ = [this] {
        if (screen_ != Screen::kPlay) go(Screen::kPlay);
    };
}

bool Interface::delete_account() {
    bool yes = false, no = false;
    const bool close = account_question("Delete " + menu_.account.full_name() + "?", "Your level, your items, your matches and your name are gone then, on all of your Macs. Nobody can bring them back.", "Keep it", "Delete for good", no, yes);
    if (yes) wish(AccountWish::kDelete);
    return close || no || menu_.account.link == AccountState::Link::kNew;
}

bool Interface::avoided_players() {
    Painter& p = ui_.paint;
    const std::vector<std::string>& all = menu_.account.avoided;
    bool close = false;
    const Rect r = account_panel("Players you avoid", 600, 520, close);
    p.text(all.empty() ? "Nobody. Press a name in a match to avoid somebody." : "Quick match keeps you apart.", r.x + 36, r.y + 92, body(17));
    const int pages = (int(all.size()) + kAvoidedAtOnce - 1) / kAvoidedAtOnce;
    avoided_page_ = pages ? std::clamp(avoided_page_, 0, pages - 1) : 0;
    for (int i = 0; i < kAvoidedAtOnce; ++i) {
        const size_t at = size_t(avoided_page_ * kAvoidedAtOnce + i);
        if (at >= all.size()) break;
        const float y = r.y + 130 + 54 * float(i), w = p.measure("Meet again", display(18)) + 36;
        ui_.rule(r.x + 36, y, r.w - 72);
        ui_.text_within(all[at], r.x + 36, y + 16, r.w - 72 - w - 20, display(21));
        if (ui_.button(Ui::id("meet-again", i), {r.right() - 36 - w, y + 7, w, 42}, "Meet again", {.text = 18, .radius = 13, .lip = 3})) wish(AccountWish::kMeetAgain, all[at]);
        ui_.name(Ui::id("meet-again", i), "Meet " + all[at] + " again");
    }
    if (pages > 1 && ui_.button(Ui::id("avoided-more"), {r.x + 36, r.bottom() - 100, 200, 64}, "More", {.text = 24})) avoided_page_ = (avoided_page_ + 1) % pages;
    return account_button(r, "Done", true) || close;
}

// What the player can do about somebody in the match. They are looked up in every frame, because they may leave.
bool Interface::somebody() {
    Painter& p = ui_.paint;
    bool found = false, can_mute = false, muted = false;
    int level = 0;
    if (in_match_ && hud_) {
        for (const HudPlayer& m : hud_->players)
            if (m.number == who_ && m.name == who_name_) found = m.can_report, can_mute = m.can_mute, muted = m.muted, level = m.honours.level;
    } else {
        for (const auto* team : {&menu_.hunters, &menu_.props})
            for (const MenuPlayer& m : *team)
                if (m.number == who_ && m.name == who_name_) found = m.can_report, can_mute = m.can_mute, muted = m.muted, level = m.level;
    }
    const bool leaving = dialog_ == Dialog::kNone;
    if (!found && !leaving) return true;
    bool close = false;
    const Rect r = account_panel(reporting_ ? "Report " + who_name_ : who_name_, 560, reporting_ ? 470 : can_mute ? 386 : 304, close);
    const float left = r.x + 36, width = r.w - 72;
    float y = r.y + 92;
    const auto row = [&](std::string_view id, std::string_view icon, std::string_view what, std::string_view about) {
        const Rect at{left, y, width, 72};
        y += 82;
        const WidgetId w = Ui::id(id);
        const Press press = ui_.press(w, at);
        ui_.focus_ring(at, 18, press.focus);
        p.fill(at.moved(0, press.raise * 0.5f), mix(kWell, kSun, 0.55f * press.hover), 18);
        const float up = at.y + press.raise * 0.5f;
        p.icon(icon, {at.x + 20, up + 22, 28, 28}, kInk);
        p.text(what, at.x + 66, up + 12, display(22));
        ui_.text_within(about, at.x + 66, up + 41, width - 86, body(15, kInk, Font::kBody));
        ui_.name(w, what, about), ui_.kind(w, "button");
        ui_.focus_first(w);
        return press.clicked;
    };
    if (!reporting_) {
        if (level) p.text("Level " + std::to_string(level), left, r.y + 72, body(15, kMute));
        y += 12;
        if (can_mute && row("who-mute", muted ? "sound" : "muted", muted ? "Hear them again" : "Mute", muted ? "Their voice is off in this match." : "You don't hear their voice in this match.")) {
            ask(Request::What::kMute, who_);
            speak(muted ? "You hear them again" : "Muted", true);
        }
        if (row("who-avoid", "close", "Avoid", "Quick match keeps you apart from now on.")) {
            ask(Request::What::kReport, who_ * 16 + int(Remark::kAvoid));
            notify("Quick match keeps you apart from now on");
            return true;
        }
        if (row("who-report", "eye", "Report", "Tell us that something was wrong.")) reporting_ = true, reason_ = 0, ui_.forget_focus(), speak("What was wrong?", true);
        return close;
    }
    static constexpr std::string_view kReasons[] = {"Cheating", "Insults", "A bad name", "Spoiling the match"};
    static_assert(int(Remark::kCheating) == 0 && int(Remark::kInsults) == 1 && int(Remark::kName) == 2 && int(Remark::kSpoiling) == 3);
    for (int i = 0; i < 4; ++i) {
        const Rect at{left, y, width, 54};
        y += 62;
        const WidgetId w = Ui::id("reason", i);
        const Press press = ui_.press(w, at);
        const bool on = reason_ == i;
        ui_.focus_ring(at, 16, press.focus);
        p.fill(at, on ? kSun : mix(kWell, kSun, 0.3f * press.hover), 16);
        p.box({at.x + 16, at.y + 15, 24, 24}, {.fill = on ? kInk : kPaper, .radius = 12, .line = 2.5f});
        if (on) p.fill({at.x + 24, at.y + 23, 8, 8}, kSun, 4);
        const TextStyle t = display(20);
        p.text(kReasons[i], at.x + 56, at.y + (at.h - p.line_height(t)) * 0.5f, t);
        ui_.name(w, kReasons[i]), ui_.value(w, on ? "chosen" : place_of(i, 4)), ui_.kind(w, "button");
        if (press.clicked) reason_ = i;
    }
    if (ui_.button(Ui::id("report-back"), {left, r.bottom() - 100, 140, 64}, "Back", {.text = 24})) return reporting_ = false, ui_.forget_focus(), false;
    if (account_button(r, "Send report", true)) {
        ask(Request::What::kReport, who_ * 16 + reason_);
        notify("Thank you. We will look at it");
        return true;
    }
    return close;
}

// --- The page ---

void Interface::account_screen() {
    if (ui_.icon_button(Ui::id("back"), {40, 38, 52, 52}, "arrow-left", "Back") || (ui_.back() && !list_.id)) then_ = [this] { back(); };
    if (const int next = top_tabs("account", {"Your account", "Matches"}, account_page_); next >= 0 && next != account_page_) {
        then_ = [this, next] {
            ui_.cue(Cue::kTab);
            account_page_ = next;
            history_ = {};
            ui_.forget_focus();
            if (next == 1) wish(AccountWish::kHistory);
            speak(words_for_account(), true);
        };
    }
    if (account_page_ == 1) matches_page();
    else account_page();
}

void Interface::account_page() {
    Painter& p = ui_.paint;
    const AccountState& a = menu_.account;
    const bool here = a.link == AccountState::Link::kHere;

    // Who they are.
    name_card({kLeftSide.x, kLeftSide.y, kLeftSide.w, 218});
    const Rect about{kLeftSide.x, 358, kLeftSide.w, 190};
    ui_.smoke(about, 28, 0.66f);
    const bool top = progress.level >= kTopLevel;
    p.text("Level " + std::to_string(progress.level), about.x + 26, about.y + 22, display(30, kPaper));
    p.text(top ? "The top" : grouped(xp_to_next(progress.level) - progress.xp) + " XP to go", about.right() - 26, about.y + 32, body(16, kPaper, Font::kBody).at(Align::kRight));
    xp_bar({about.x + 26, about.y + 70, about.w - 52, 20}, progress.part(), 3, kInk.with(0.7f));
    if (a.made) ui_.text_within("Playing since " + date_words(a.made), about.x + 26, about.y + 110, about.w - 52, body(16, kPaper));
    const std::string state = a.away() ? "Our servers don't answer. This is from the last time." : a.no_voice_until ? "You can't use team voice until " + date_words(a.no_voice_until) + "." : words_about_online();
    if (!state.empty()) ui_.text_within(state, about.x + 26, about.y + 140, about.w - 52, body(16, kPaper, Font::kBody));
    if (progress.waiting() && !top) barrel_button({kLeftSide.x, 572, 300, 76});
    else if (ui_.button(Ui::id("to-rewards"), {kLeftSide.x, 572, 230, 70}, "Rewards", {.icon = "best", .text = 26})) then_ = [this] { go(Screen::kRewards); };
    ui_.smoke({kLeftSide.x, 690, kLeftSide.w, 110}, 24, 0.5f);
    p.paragraph("We keep your name, what you earned, your matches and when you last played. Not your email, your real name or where you live.", kLeftSide.x + 22, 708, kLeftSide.w - 44, 22, body(15, kPaper, Font::kBody));

    // What they can do about it.
    const Rect r = kRightSide;
    ui_.paper(r);
    float y = r.y + 10;
    int i = 0;
    const auto row = [&](std::string_view what, std::string_view value, std::string_view more, std::string_view does, bool can = true) {
        constexpr float kRow = 132;
        if (i) ui_.rule(r.x + 36, y, r.w - 72);
        const float w = p.measure(does, display(22)) + 56, room = r.w - 72 - w - 24;
        p.text(what, r.x + 36, y + 20, body(15, kMute));
        ui_.text_within(value, r.x + 36, y + 42, room, display(26));
        ui_.text_within(more, r.x + 36, y + 80, room, body(16, kInk, Font::kBody));
        const WidgetId id = Ui::id("account-row", i);
        const bool pressed = ui_.button(id, {r.right() - 36 - w, y + 36, w, 56}, does, {.text = 22, .radius = 16, .enabled = here && can});
        ui_.name(id, std::string(what) + ": " + std::string(does), std::string(value) + ". " + std::string(more));
        y += kRow, ++i;
        return pressed && here && can;
    };
    ui_.focus_first(Ui::id("account-row", 0));
    if (row("Name", a.full_name(), "Others see it in every match.", "Change")) open(Dialog::kRename), typed_ = a.name, sent_name_ = a.full_name();
    const bool full = a.macs >= 5;
    if (row("Macs", other_macs(a.macs), full ? "Five is the most. Disconnect the others first." : "A second Mac can share this account.", full ? "Disconnect others" : "Add another")) {
        if (full) wish(AccountWish::kOnlyThisMac), notify("Only this Mac is connected now");
        else wish(AccountWish::kForgetCodes), open(Dialog::kMacCode);
    }
    if (!full && a.macs > 1) {
        const float w = p.measure("Disconnect the others", body(15)) + 28;
        if (ui_.link(Ui::id("only-this"), {r.x + 36 + p.measure(other_macs(a.macs), display(26)) + 14, y - 132 + 38, w, 40}, "Disconnect the others", "", kInk, false) && here) wish(AccountWish::kOnlyThisMac), notify("Only this Mac is connected now");
    }
    if (row("Rescue code", a.has_rescue ? "You have one" : "Not made yet", "It brings your account back if you lose this Mac.", a.has_rescue ? "Make a new one" : "Show it")) wish(AccountWish::kForgetCodes), open(Dialog::kRescue);
    std::string avoided;
    for (const std::string& name : a.avoided) add_words(avoided, name, ", ");
    if (row("Players you avoid", a.avoided.empty() ? "Nobody" : count_of(int(a.avoided.size()), "player", "players"), a.avoided.empty() ? "Press a name in a match to avoid somebody." : avoided, "See them", !a.avoided.empty())) open(Dialog::kAvoided), avoided_page_ = 0;
    if (row("Delete my account", "With everything in it", "This is for good.", "Delete")) open(Dialog::kDelete);
}

void Interface::matches_page() {
    Painter& p = ui_.paint;
    const AccountState& a = menu_.account;
    const PlayerNumbers& n = a.numbers;

    // All of them together.
    const Rect l = kLeftSide;
    ui_.paper(l);
    std::string best;
    int most = 0;
    for (const auto& [id, m] : progress.mastery)
        if (m.catches > most && !hides(id)) most = m.catches, best = skill_name(id);
    const int map = map_by_folder(n.map), form = n.disguise.empty() ? -1 : find_form(n.disguise.c_str());
    const auto part = [](int of, int all) { return all ? std::to_string(int(std::lround(100.f * float(of) / float(all)))) + "%" : std::string("–"); };
    const std::string lines[][2] = {
        {"Matches", grouped(n.matches)},
        {"Won", part(n.won, n.matches)},
        {"Catches", grouped(n.catches)},
        {"Best weapon", best.empty() ? "–" : best + ", " + grouped(most)},
        {"Never found", part(n.survived, n.hidings) + (n.hidings ? " of rounds" : "")},
        {"Longest hidden", n.longest_hidden ? clock_text(float(n.longest_hidden)) : "–"},
        {"Hidden in all", n.hidden ? long_time(n.hidden) : "–"},
        {"Most played map", map < 0 ? "–" : map_name(MapId(map))},
        {"Best disguise", form < 0 ? "–" : form_name(form)},
    };
    float y = l.y + 16;
    for (const auto& line : lines) {
        if (y > l.y + 20) ui_.rule(l.x + 30, y, l.w - 60);
        const TextStyle what = body(16, kMute);
        p.text(line[0], l.x + 30, y + 26, what);
        const float room = l.w - 60 - p.measure(line[0], what) - 16;
        p.text(line[1], l.right() - 30, y + 24, ui_.fitted(line[1], room, display(23)).at(Align::kRight));
        y += 72;
    }

    // And one by one.
    const Rect r = kRightSide;
    const auto note = [&](std::string_view words) { p.text(words, r.centre().x, 420, Ui::title(26).at(Align::kCentre)); };
    if (a.matches.empty()) {
        if (!a.has_history && !a.away()) return ui_.spinner(r.centre(), 30, 10, 60);
        return note(a.away() && !a.has_history ? "Our servers don't answer" : "Your official matches show up here");
    }
    std::vector<WidgetId> ids;
    for (int i = 0; i < int(a.matches.size()); ++i) ids.push_back(Ui::id("played", i));
    const Rect window{r.x - 12, r.y - 12, r.w + 32, r.h + 24};
    const std::vector<Rect> places = scrolled_rows(history_, Ui::id("played-scroll"), ids, -1, window, 1, {r.w - 20, 104}, 12);
    ui_.focus_first(ids[0]);
    p.push_clip(window);
    for (size_t i = 0; i < ids.size(); ++i) {
        const PlayedMatch& m = a.matches[i];
        const Rect at = places[i];
        const Press press = ui_.press(ids[i], at);
        const int where = map_by_folder(m.map);
        const std::string name = where < 0 ? "A map" : map_name(MapId(where));
        const std::string result = !m.over ? "left early" : std::string(m.won ? "won " : "lost ") + std::to_string(m.our_wins) + " to " + std::to_string(m.their_wins);
        std::string did = day_words(m.ended, menu_.today) + ", " + count_of(std::max(m.seconds / 60, 1), "minute", "minutes") + ". " + count_of(m.catches, "catch", "catches") + ", " + clock_text(float(m.hidden)) + " hidden";
        std::string with;
        for (const std::string& other : m.with) add_words(with, other, ", ");
        if (ui_.wants_words(ids[i])) ui_.name(ids[i], name + ", " + result, did + ". " + grouped(m.xp) + " XP" + (with.empty() ? "" : ". With " + with)), ui_.value(ids[i], place_of(int(i), int(ids.size())));
        if (at.bottom() < window.y - 20 || at.y > window.bottom() + 20) continue;
        ui_.focus_ring(at, 22, press.focus);
        p.box(at, {.fill = kPaper, .radius = 22, .shadow = {8, 18, kInk.with(0.2f)}});
        const Rect picture{at.x + 12, at.y + 12, 128, 80};
        if (where >= 0) p.picture(map_picture(MapId(where)), picture, 1, 14, fill_part(map_picture(MapId(where)), {picture.w, picture.h}));
        else p.fill(picture, kWell, 14);
        const TextStyle xp = display(24, kGood);
        const std::string paid = "+" + grouped(m.xp) + " XP";
        const float left = picture.right() + 20, room = at.right() - 24 - p.measure(paid, xp) - 20 - left;
        p.text(paid, at.right() - 24, at.y + (at.h - p.line_height(xp)) * 0.5f, xp.at(Align::kRight));
        const float low = with.empty() ? 10 : 0;
        ui_.text_within(name + ", " + result, left, at.y + 14 + low, room, display(23));
        ui_.text_within(did, left, at.y + 45 + low, room, body(15, kInk, Font::kBody));
        if (!with.empty()) ui_.text_within("With " + with, left, at.y + 69, room, body(15, kMute, Font::kBody));
    }
    p.pop();
}

// --- Read aloud ---

std::string Interface::words_for_account() const {
    const AccountState& a = menu_.account;
    constexpr std::string_view kAwayWords = "Official matches and barrels have to wait. You can still play just for fun on this Mac";
    std::string out;
    switch (dialog_) {
        case Dialog::kHello:
            if (has_code_) return "Bring your account here. Type the code from your other Mac, or your rescue code.";
            return "What shall we call you? Type a name of 2 to 14 letters. No email and no password.";
        case Dialog::kRename: return "Change your name. You are " + a.full_name() + ".";
        case Dialog::kMacCode:
        case Dialog::kRescue: {
            const bool rescue = dialog_ == Dialog::kRescue;
            const std::string& code = rescue ? a.rescue_code : a.mac_code;
            out = rescue ? "Your rescue code. If you ever lose this Mac, it brings your account back." : "Add another Mac. You get a code to type there.";
            if (!code.empty()) add_words(out, "It is " + spelled(code));
            return out;
        }
        case Dialog::kDelete: return "Delete " + a.full_name() + "? Your level, your items and your matches are gone then, for good.";
        case Dialog::kAvoided: return "Players you avoid. " + count_of(int(a.avoided.size()), "player", "players");
        case Dialog::kAway: return std::string("Our servers don't answer. ") + std::string(kAwayWords);
        case Dialog::kChanged: return std::string(kChangedTitle) + ". " + std::string(menu_.changed_files ? kChangedWords : kUnknownWords);
        case Dialog::kBanned: return "You are banned from our servers. " + a.ban_reason;
        case Dialog::kPlayer: return reporting_ ? "Report " + who_name_ + ". What was wrong?" : who_name_;
        default: break;
    }
    if (account_page_ == 1) return "Matches. You played " + count_of(a.numbers.matches, "match", "matches") + " and won " + std::to_string(a.numbers.won) + ". " + count_of(a.numbers.catches, "catch", "catches");
    out = "Your account. " + a.full_name() + ", level " + std::to_string(progress.level);
    if (a.away()) add_words(out, "Our servers don't answer");
    return out;
}

}  // namespace ph
