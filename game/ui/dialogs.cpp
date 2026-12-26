// Panels that open over a menu: inviting and joining friends, and why a match ended.
#include <algorithm>

#include "ui/interface.h"
#include "ui/spoken.h"

namespace ph {

using namespace theme;

namespace {

constexpr size_t kGroups = 6, kInGroup = 4;

bool in_code(char c) { return (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9'); }

// The letters of a code alone, as large letters.
std::string letters_of(std::string_view text) {
    std::string out;
    for (char c : text) {
        if (c >= 'a' && c <= 'z') c = char(c - 'a' + 'A');
        if (in_code(c)) out += c;
    }
    return out;
}

// Finds a code inside a longer message, such as "Join me! K7QF-2MXA-9PTD-4WHB-8JRC-5NVE".
std::string_view code_inside(std::string_view text) {
    constexpr size_t length = kCodeLetters + kGroups - 1;
    for (size_t at = 0; at + length <= text.size(); ++at) {
        bool fits = true;
        for (size_t i = 0; i < length && fits; ++i) fits = i % (kInGroup + 1) == kInGroup ? text[at + i] == '-' : !letters_of(text.substr(at + i, 1)).empty();
        if (fits) return text.substr(at, length);
    }
    return text;
}

}  // namespace

std::string Interface::code_with_dashes(std::string_view letters) {
    std::string out;
    for (size_t i = 0; i < letters.size(); ++i) {
        if (i && i % kInGroup == 0) out += '-';
        out += letters[i];
    }
    return out;
}

void Interface::open(Dialog dialog) {
    if (dialog == dialog_) return;
    if (dialog == Dialog::kNone) closing_ = dialog_, closing_age_ = 0;
    dialog_ = dialog;
    dialog_age_ = 0;
    copied_age_ = 100;
    ui_.cue(dialog == Dialog::kNone ? Cue::kClose : Cue::kOpen);
    ui_.forget_focus();
}

void Interface::open_friends(bool join, std::string_view code) {
    open(Dialog::kFriends);
    joining_ = join && !in_lobby_;
    if (!code.empty()) code_ = letters_of(code);
    if (in_lobby_ && menu_.invite_code.empty()) ask(Request::What::kInvite);
}

void Interface::enter_text(std::string_view text) {
    if (dialog_ != Dialog::kFriends || in_lobby_) return;
    const std::string found = letters_of(code_inside(text));
    if (found.empty()) return;
    if (found.size() >= kCodeLetters) code_.clear();  // A whole code replaces what was there.
    joining_ = true;
    const size_t before = code_.size();
    code_ = (code_ + found).substr(0, kCodeLetters);
    if (code_.size() - before <= kInGroup) speak(spelled(std::string_view(code_).substr(before)), true);
    if (code_.size() == kCodeLetters) ui_.set_focus(Ui::id("join")), speak("The code is complete");
}

void Interface::draw_dialog() {
    Painter& p = ui_.paint;
    const bool leaving = dialog_ == Dialog::kNone;
    const Dialog which = leaving ? closing_ : dialog_;
    const float in = leaving ? 1 - saturate(closing_age_ / kPanelOut) : saturate(dialog_age_ / kPanelIn);
    if (which == Dialog::kNone || in <= 0) return;
    const float rise = ui_.calm || leaving ? 0 : 1 - spring_out(in);

    ui_.raise_layer();
    ui_.asleep = leaving;
    p.fill(whole(), kInk.with(0.62f * ease_out(in)));
    const bool outside = ui_.press(Ui::id("dialog-outside"), whole(), false).clicked;
    p.push_opacity(ease_out(in * 1.6f));
    p.push_turn({kWidth * 0.5f, kHeight * 0.5f}, 0, 1 - 0.03f * rise);
    p.push({0, 26 * rise}, 1);
    const bool done = which == Dialog::kFriends ? friends() : problem();
    p.pop();
    p.pop();
    p.pop();
    ui_.asleep = false;
    ui_.lower_layer();
    if (!leaving && dialog_ == which && (done || outside || ui_.back())) open(Dialog::kNone);
}

// Six groups of four letters. The place for the next letter has a line that blinks.
void Interface::code_boxes(Rect r, std::string_view letters, bool typing) {
    Painter& p = ui_.paint;
    const float gap = 10, w = (r.w - gap * float(kGroups - 1)) / float(kGroups), cell = (w - 12) / float(kInGroup);
    const TextStyle t = display(27).at(Align::kCentre);
    const float y = r.y + (r.h - p.line_height(t)) * 0.5f;
    for (size_t g = 0; g < kGroups; ++g) {
        const Rect box{r.x + (w + gap) * float(g), r.y, w, r.h};
        const bool here = typing && letters.size() / kInGroup == g;
        p.box(box, {.fill = kWell, .radius = 14, .line = typing ? (here ? 3.f : 2.f) : 0.f, .line_colour = here ? kPropDeep : kLine});
        for (size_t i = 0; i < kInGroup; ++i) {
            const size_t n = g * kInGroup + i;
            const float x = box.x + 6 + cell * (float(i) + 0.5f);
            if (n < letters.size()) p.text(letters.substr(n, 1), x, y, t);
            else if (n == letters.size() && typing) {
                if (ui_.calm || std::fmod(ui_.now(), 1.0) < 0.55) p.fill({x - 1.5f, r.y + r.h * 0.5f - 15, 3, 30}, kInk, 1.5f);
            } else p.fill({x - 3, r.y + r.h * 0.5f - 3, 6, 6}, kTrack, 3);
        }
    }
}

bool Interface::friends() {
    Painter& p = ui_.paint;
    const bool lobby = in_lobby_, join = joining_ && !lobby;
    const float height = lobby ? 362 : 432;
    const Rect r{380, 436 - height * 0.5f, 680, height};
    ui_.press(Ui::id("friends-panel"), r, false);  // Clicks between the buttons stay here.
    ui_.paper(r);
    p.text(lobby ? "Invite friends" : "Play with friends", r.x + 36, r.y + 28, display(38));
    const bool close = ui_.icon_button(Ui::id("friends-close"), {r.right() - 36 - 48, r.y + 28, 48, 48}, "close", "Close");
    const float left = r.x + 36, width = r.w - 72, bottom = r.bottom() - 36 - 64;
    float y = r.y + 100;
    if (!lobby) {
        joining_ = ui_.choice(Ui::id("friends-tab"), left, y, 50, {"Invite", "Join with a code"}, joining_ ? 1 : 0, 17) == 1;
        ui_.name(Ui::id("friends-tab"), "Play with friends");
        y += 72;
    }
    const TextStyle says = body(17), small = body(15, kMute, Font::kBody);
    auto network = [&](float at) { p.text("For now, codes only work between computers on the same network.", left, at, small); };

    if (join) {
        p.text("Type the code your friend sent, or paste it.", left, y, says);
        code_boxes({left, y + 36, width, 62}, code_, true);
        network(y + 112);
        const bool whole_code = code_.size() == kCodeLetters;
        const float join_w = p.measure("Join", display(28)) + 88, paste_w = 150;
        ui_.focus_first(Ui::id("join"));
        ui_.main_action(Ui::id("join"));
        if (ui_.button(Ui::id("paste"), {r.right() - 36 - join_w - 16 - paste_w, bottom, paste_w, 64}, "Paste")) ask(Request::What::kPaste);
        if (!code_.empty() && ui_.link(Ui::id("clear"), {left - 14, bottom + 10, 92, 44}, "Clear", "", kInk, false)) code_.clear(), speak("The code is empty", true);
        if (ui_.button(Ui::id("join"), {r.right() - 36 - join_w, bottom, join_w, 64}, "Join", {.kind = ButtonKind::kMain, .text = 28, .enabled = whole_code}) && whole_code) {
            ask(Request::What::kJoinMatch, 0, code_with_dashes(code_));
            return true;
        }
        return close;
    }

    const bool has_code = lobby && !menu_.invite_code.empty();
    if (has_code) {
        p.text("Send this code to your friends. Anyone who has it can join.", left, y, says);
        code_boxes({left, y + 36, width, 62}, letters_of(menu_.invite_code), false);
        network(y + 112);
        const bool copied = copied_age_ < 2;
        const std::string_view label = copied ? "Copied" : "Copy code";
        const float w = p.measure("Copy code", display(28)) + 112;
        ui_.focus_first(Ui::id("copy-code"));
        ui_.main_action(Ui::id("copy-code"));
        if (ui_.button(Ui::id("copy-code"), {r.right() - 36 - w, bottom, w, 64}, label, {.kind = ButtonKind::kMain, .icon = copied ? "check" : "copy", .text = 28})) {
            ask(Request::What::kCopyInvite, 0, menu_.invite_code);
            copied_age_ = 0;
            speak("Copied", true);
        }
        ui_.name(Ui::id("copy-code"), "Copy code");
        return close;
    }
    if (lobby) {
        p.text("Only the player who opened this lobby can invite more friends.", left, y, says);
        ui_.focus_first(Ui::id("friends-ok"));
        ui_.main_action(Ui::id("friends-ok"));
        return ui_.button(Ui::id("friends-ok"), {r.right() - 36 - 130, bottom, 130, 64}, "OK", {.kind = ButtonKind::kMain, .text = 28}) || close;
    }
    p.text("Open a lobby and you get a code to send to your friends.", left, y, says);
    p.text("Bots fill any empty places.", left, y + 28, says);
    network(y + 66);
    const float w = p.measure("Open a lobby", display(28)) + 72;
    ui_.focus_first(Ui::id("open-lobby"));
    ui_.main_action(Ui::id("open-lobby"));
    if (ui_.button(Ui::id("open-lobby"), {r.right() - 36 - w, bottom, w, 64}, "Open a lobby", {.kind = ButtonKind::kMain, .text = 28})) ask(Request::What::kInvite);
    return close;
}

bool Interface::problem() {
    Painter& p = ui_.paint;
    const Rect r{450, 316, 540, 240};
    ui_.press(Ui::id("problem-panel"), r, false);
    ui_.paper(r);
    p.text(problem_title_, r.x + 36, r.y + 30, display(32));
    p.paragraph(problem_, r.x + 36, r.y + 84, r.w - 72, 26, body(18));
    ui_.focus_first(Ui::id("problem-ok"));
    ui_.main_action(Ui::id("problem-ok"));
    if (problem_title_ == "Could not join" && !code_.empty() && ui_.button(Ui::id("problem-code"), {r.x + 36, r.bottom() - 32 - 60, 230, 60}, "Change the code", {.text = 21})) {
        open_friends(true);
        return false;
    }
    return ui_.button(Ui::id("problem-ok"), {r.right() - 36 - 130, r.bottom() - 32 - 60, 130, 60}, "OK", {.kind = ButtonKind::kMain, .text = 26});
}

}  // namespace ph
