// Choosing a Hunter: a list of portraits, and one of them at full height to turn and look at. Everything about the
// Hunters comes from content/characters/hunters.json, so a new one needs nothing here.
#include <algorithm>
#include <cmath>

#include "ui/interface.h"
#include "ui/owned.h"
#include "ui/spoken.h"

namespace ph {

using namespace theme;

namespace {

const Rect kStage{380, 100, 648, 800};        // Between the panels. Dragging here turns the Hunter.
const float2 kPlaceGrowsFrom{704, 380};
constexpr float kTurn = 0.45f;                    // Degrees for each point of a drag.

const Rect kList{40, 128, 340, 687};          // The panel, at its tallest.
constexpr float kListTop = 56, kListEnd = 20;     // Above the portraits in it, and below them.
constexpr size_t kLargeCards = 8;                 // More Hunters than this get smaller cards, three in a row.

struct Cards {
    int across;
    float width, height, picture, gap_x, gap_y;

    explicit Cards(size_t hunters) {
        if (hunters <= kLargeCards) across = 2, width = 146, height = 166, picture = 126, gap_x = 12, gap_y = 14;
        else across = 3, width = 94.67f, height = 104, picture = 74, gap_x = 10, gap_y = 12;
        // Large cards are a little lower if that lets everyone fit without scrolling.
        const float rows = float((int(hunters) + across - 1) / across);
        const float fits = std::floor((kList.h - kListTop - kListEnd - (rows - 1) * gap_y) / rows);
        if (across == 2 && fits < height) picture -= height - fits, height = fits;
    }
    float top(int hunter) const { return float(hunter / across) * (height + gap_y); }
    float all(size_t hunters) const { return top(int(hunters) - 1) + height; }
};

std::string_view without_the(std::string_view name) { return name.starts_with("The ") ? name.substr(4) : name; }

// How tall Painter::paragraph() makes this.
float height_of(const Painter& p, std::string_view s, float width, float line_step, const TextStyle& style) {
    float height = 0;
    for (size_t start = 0; start < s.size();) {
        size_t end = s.find(' ', start);
        for (size_t next = end; next != std::string_view::npos && p.measure(s.substr(start, next - start), style) <= width; next = s.find(' ', next + 1)) end = next;
        if (p.measure(s.substr(start), style) <= width) end = std::string_view::npos;
        height += line_step;
        start = end == std::string_view::npos ? s.size() : end + 1;
    }
    return height;
}

}  // namespace

// The first ones, and everybody that the player has met. The others wait in barrels, see rewards.cpp.
std::vector<int> Interface::hunters_to_choose() const {
    std::vector<int> all;
    for (size_t i = 0; i < hunter_kinds.size(); ++i)
        if (can_be(progress, hunter_kinds[i])) all.push_back(int(i));
    return all;
}

void Interface::open_picker() {
    picker_ = {};
    for (size_t i = 0; i < hunter_kinds.size(); ++i)
        if (hunter_kinds[i].id == profile.hunter) picker_.hunter = int(i);
    picker_.waited = -1;                          // Drawing the list scrolls it to the right card.
    ui_.set_focus(Ui::id("hunter", picker_.hunter));
}

void Interface::look_at(int hunter) {
    if (hunter == picker_.hunter) return;
    ui_.cue(Cue::kTab);
    picker_.hunter = hunter;
    picker_.turned = picker_.spin = picker_.waited = 0;
}

Interface::OnShow Interface::on_show() const {
    // The one in a barrel is made ready before it is open.
    const auto there = [&](Screen s) { return s == Screen::kHunters || (s == Screen::kBarrel && box_.hunter >= 0); };
    if (hunter_kinds.empty() || (!there(screen_) && !(there(leaving_) && leaving_age_ < kPanelOut))) return on_bench_;
    const bool met = screen_ == Screen::kBarrel && box_.age[0] >= 0;
    const int weapon = profile.loadout.weapon[0];
    return {.hunter = picker_.hunter, .weapon = weapon, .finish = skin_choice(profile.finish[weapon], profile.wear[weapon]), .looks = met ? 1 : 0, .turned = picker_.turned, .near = picker_.near, .screen = whole()};
}

void Interface::hunter_place() {
    Painter& p = ui_.paint;
    const Rect all = whole();
    // It fills the screen. Coming closer to the Hunter brings it closer too, and out of focus.
    const float k = max(all.w / 1440, all.h / 900), near = picker_.near, grow = 1 + 0.2f * near;
    const Rect far = around({kWidth * 0.5f, kHeight * 0.5f}, 1440 * k, 900 * k);
    const Rect place{kPlaceGrowsFrom.x + (far.x - kPlaceGrowsFrom.x) * grow, kPlaceGrowsFrom.y + (far.y - kPlaceGrowsFrom.y) * grow, far.w * grow, far.h * grow};
    p.picture(kHunterPlace, place);
    if (near > 0.004f) p.picture(kHunterPlaceSoft, place, near);
    // Darker towards the edges, so the Hunter stands out.
    const float reach = max(all.right() - 704, 704 - all.x) + 40, bright = 434;
    p.glow({704 - reach, 470 - reach - 98, 2 * reach, 2 * (reach + 98)}, 214, reach - bright, kInk.with(0.42f), reach);
    p.box({all.x, all.y, all.w, all.h * 0.15f}, {.fill = kInk.with(0.5f), .fill_low = kInk.with(0), .smooth = true});
    p.box({all.x, all.y + all.h * 0.8f, all.w, all.h * 0.2f}, {.fill = kInk.with(0), .fill_low = kInk.with(0.45f), .smooth = true});
    float seen = hunter_shown;
    if (box_.hunter >= 0 && screen_ == Screen::kBarrel) {
        seen = box_.age[0] < 0 ? 0 : min(seen, saturate(box_.age[0] * 8));
        if (box_.age[0] >= 0) rarity_glow(hunter_kinds[size_t(box_.hunter)].rarity, {704, 470}, saturate(box_.age[0] * 3));
    }
    if (seen > 0.004f) p.picture(kHunterOnShow, all, seen);
}

void Interface::hunter_picker() {
    if (header("Choose your Hunter")) then_ = [this] { back(); };
    const std::vector<int> all = hunters_to_choose();
    if (all.empty()) return;
    Picker& at = picker_;
    if (std::find(all.begin(), all.end(), at.hunter) == all.end()) at.hunter = all[0];
    turn_hunter(kStage);

    hunter_list();
    hunter_details(hunter_kinds[size_t(at.hunter)]);

    at.waited = hunter_shown != 0 ? 0 : at.waited + ui_.seconds();
    if (at.waited > 0.6f) {
        const Rect r{588, 56, 232, 44};
        ui_.smoke(r, 14, 0.62f);
        ui_.spinner({r.x + 28, r.centre().y}, 8, 3, 14);
        ui_.paint.text("Bringing them out", r.x + 48, r.y + 12, Ui::on_scene(15));
    }
    ui_.hints(40, 842, {{"← →", "← →", "Look at another"}, {"Return", "pad-triangle", "Choose"}, {"Esc", "pad-circle", "Back"}});
    ui_.hints(1400, 842, {{"Drag", "", "Turn"}, {"Scroll", "", "Look closer"}, {"", "Right stick", "Turn, look closer"}}, Align::kRight);
}

// Let go while moving, they coast to a stop.
void Interface::turn_hunter(Rect room) {
    Picker& at = picker_;
    const float seconds = ui_.seconds();
    const WidgetId turning = Ui::id("turn-hunter");
    const float2 moved = ui_.drag(turning, room);
    ui_.name(turning, "Turn the Hunter", "Drag to turn them, scroll to look closer");
    if (ui_.dragging(turning) || moved.x != 0) {
        at.turned += moved.x * kTurn;
        at.spin = ui_.calm || seconds <= 0 ? 0 : moved.x * kTurn / seconds;
    } else {
        at.turned += at.spin * seconds;
        at.spin *= exp(-4 * seconds);
    }
    at.near_to += ui_.wheel(room) * 0.0016f;
    if (!ui_.dragging(turning)) at.near_to -= moved.y * 0.0025f;  // The right stick.
    at.near_to = saturate(at.near_to);
    at.near += (at.near_to - at.near) * (1 - exp(-9 * seconds));
}

void Interface::hunter_list() {
    Painter& p = ui_.paint;
    Picker& at = picker_;
    const std::vector<int> shown = hunters_to_choose();
    const int count = int(shown.size()), now = int(std::find(shown.begin(), shown.end(), at.hunter) - shown.begin());
    const Cards cards(shown.size());
    const float all = cards.all(shown.size()), height = min(kListTop + all + kListEnd, kList.h);
    const Rect panel{kList.x, kList.y, kList.w, height};
    ui_.paper(panel);
    p.text("Hunters", panel.x + 20, panel.y + 16, display(24));
    p.text(std::to_string(count), panel.right() - 20, panel.y + 21, body(16, kMute).at(Align::kRight));

    // Everything outside the window is cut off. It is a little larger than the cards, for the lines around them.
    constexpr float kRoom = 9;
    const Rect window{panel.x + 4, panel.y + kListTop - kRoom, panel.w - 8, height - kListTop + kRoom - 4};
    const bool scrolls = kListTop + all + kListEnd > kList.h;
    const float most = scrolls ? all + 2 * kRoom - window.h : 0;
    const auto showing = [&](int hunter, float from) {  // As little scrolling as shows this card whole.
        const float top = cards.top(hunter);
        return clamp(clamp(from, top + cards.height + 2 * kRoom - window.h, top), 0, most);
    };
    if (at.waited < 0) at.list = at.list_to = showing(now, 0), at.waited = 0;
    if (const float wheel = ui_.wheel(panel); wheel != 0) at.list = at.list_to = clamp(at.list - wheel, 0, most);

    // Left and right look at the one before or after. Up, down and Tab move between the cards.
    int look = now;
    p.push_clip(window);
    for (int i = 0; i < count; ++i) {
        const Rect r{panel.x + 18 + float(i % cards.across) * (cards.width + cards.gap_x), panel.y + kListTop + cards.top(i) - at.list, cards.width, cards.height};
        const WidgetId id = Ui::id("hunter", shown[size_t(i)]);
        const Press press = ui_.press(id, r, true, true, true);
        if (r.bottom() > window.y - kRoom && r.y < window.bottom() + kRoom) hunter_card(shown[size_t(i)], r.moved(0, ui_.calm ? 0 : press.raise * 0.6f), press, cards.picture);
        if (ui_.wants_words(id)) {
            const HunterKind& h = hunter_kinds[size_t(shown[size_t(i)])];
            std::string more = h.line;
            add_words(more, h.about), add_words(more, h.says);
            if (!h.gloves.empty()) add_words(more, "Own gloves: " + h.gloves);
            if (!h.for_all()) add_words(more, rarity_name(h.rarity));
            ui_.name(id, h.name, more), ui_.value(id, (h.id == profile.hunter ? "your Hunter, " : "") + place_of(i, count));
        }
        if (press.step) look = (now + press.step + count) % count;
        else if (press.clicked || (ui_.focus() == id && i != now)) look = i;
    }
    p.pop();
    if (look != now) {
        look_at(shown[size_t(look)]);
        ui_.set_focus(Ui::id("hunter", at.hunter));
        at.list_to = showing(look, at.list_to);
    }
    ui_.focus_first(Ui::id("hunter", at.hunter));

    if (scrolls) {
        const Rect track{panel.right() - 18, panel.y + kListTop, 18, panel.h - kListTop - 18};
        const float length = max(track.h * window.h / (all + 2 * kRoom), 60.f), room = track.h - length;
        const WidgetId id = Ui::id("hunter-scroll");
        const float2 pulled = ui_.drag(id, track);
        if (ui_.dragging(id)) at.list = at.list_to = clamp(at.list + pulled.y * most / room, 0, most);
        p.fill({track.x + 6, track.y + room * at.list / most, 6, length}, kInk, 3);
    }
    at.list = ui_.calm ? at.list_to : at.list + (at.list_to - at.list) * (1 - exp(-16 * ui_.seconds()));
}

void Interface::hunter_card(int hunter, Rect r, const Press& press, float picture) {
    Painter& p = ui_.paint;
    const HunterKind& h = hunter_kinds[size_t(hunter)];
    const bool on = hunter == picker_.hunter, small = r.w < 120;
    constexpr float kCorner = 18, kEdge = 3;
    if (on) {
        ui_.focus_ring(r, kCorner, press.focus);
        p.fill(r.grown(4), kSun, kCorner + 4);
        p.box(r, {.fill = kPaper, .radius = kCorner, .line = kEdge});
    } else {
        p.fill(r, mix(kWell, kPaperHover, press.hover), kCorner);
    }
    const Rect tray{r.x + kEdge, r.y + kEdge, r.w - 2 * kEdge, picture};
    p.box(tray, {.fill = rgb(0xecc98f), .fill_low = rgb(0xb57f48), .corners = {kCorner - kEdge, kCorner - kEdge, 0, 0}});
    if (hunter_pictures > 0) p.picture(kHunterFaces, tray, 1, 0, hunter_piece(hunter, hunter_pictures, kHunterFaceSize, {tray.w, tray.h}));
    else p.icon("hunter", around(tray.centre(), picture * 0.5f, picture * 0.5f), kInk.with(0.35f));
    const std::string_view name = without_the(h.name);
    const TextStyle t = ui_.fitted(name, r.w - 2 * kEdge - 8, display(small ? 13.f : 18.f, on_paper(colour_of_hunter(h))).at(Align::kCentre), 6);
    p.text(name, r.centre().x, (tray.bottom() + r.bottom() - kEdge - p.line_height(t)) * 0.5f, t);
    if (h.id == profile.hunter) {                 // The one you play.
        const float size = small ? 21.f : 26.f, in = small ? 4.f : 7.f, tick = small ? 11.f : 15.f;
        const Rect badge{tray.right() - in - size, tray.y + in, size, size};
        p.box(badge, {.fill = kSun, .radius = small ? 7.f : 9.f, .line = 2.5f});
        p.icon("check", around(badge.centre(), tick, tick), kInk);
    }
}

void Interface::hunter_details(const HunterKind& h) {
    Painter& p = ui_.paint;
    constexpr float kWide = 372, x = 1400 - kWide + 26, w = kWide - 52;
    // The words come first, because they decide how tall the panel is.
    const TextStyle about = body(17, kInk, Font::kBody), says = body(17, kMute), note = body(15, kInk, Font::kBody);
    const std::string quote = h.says.empty() ? "" : "“" + h.says + "”";
    const auto room_for = [&](std::string_view s, const TextStyle& t) { return s.empty() ? 0 : max(height_of(p, s, w, 23, t), 46.f); };  // Two lines, so most panels are equally tall.
    const float about_h = room_for(h.about, about), quote_h = room_for(quote, says);
    constexpr std::string_view kSame = "All Hunters play the same. Teammates can pick the same one.";
    const float same_h = height_of(p, kSame, w, 20.25f, note);
    const float words = (about_h > 0 ? about_h + 16 : 0) + (quote_h > 0 ? quote_h + 16 : 0);
    ui_.paper({1400 - kWide, 128, kWide, 92 + 14 + words + 18 + (h.gloves.empty() ? 0 : 92) + 92 + 18 + same_h + 16 + 62 + 26});

    p.text(h.name, x, 152, ui_.fitted(h.name, w, display(38, on_paper(colour_of_hunter(h)))));
    p.text(h.line, x, 196.7f, ui_.fitted(h.line, w - 100, body(16, kMute)));
    if (!h.for_all()) rarity_marks(h.rarity, x + w - (22 * float(int(h.rarity) + 1) - 7), 200, Align::kLeft);
    float y = 234;
    if (about_h > 0) p.paragraph(h.about, x, y, w, 23, about), y += about_h + 16;
    if (quote_h > 0) p.paragraph(quote, x, y, w, 23, says), y += quote_h + 16;
    ui_.rule(x, y, w), y += 18;

    const auto thing = [&](std::string_view what, std::string_view name, std::string_view more, NameColour colour = NameColour::kPlain) {
        p.fill({x, y, 96, 76}, kWell, 16);
        p.text(what, x + 112, y + 8, body(14, kMute));
        p.text(name, x + 112, y + 28, ui_.fitted(name, w - 112, display(20, on_paper(colour)), 10));
        p.text(more, x + 112, y + 50, ui_.fitted(more, w - 112, body(14, kMute, Font::kBody), 10));
        y += 92;
    };
    const Rect shown{x + 6, y + 4, 84, 68};
    if (!h.gloves.empty()) {
        thing("Own gloves", h.gloves, "Worn until you swap them");
        if (hunter_pictures > 0) p.picture(kHunterGloves, shown, 1, 0, hunter_piece(picker_.hunter, hunter_pictures, kHunterGloveSize, {shown.w, shown.h}));
    }
    const int held = profile.loadout.weapon[0];
    const Cutout look = weapon_look(held, profile.finish[held]);
    thing("In hand", skinned_name(held, profile.finish[held]), "Your primary, from Loadout", colour_of_look(profile.finish[held] < 0 ? "" : finish_table()[size_t(profile.finish[held])].id));
    p.picture(look.picture, fit(look, {shown.x, y - 88, shown.w, shown.h}), 1, 0, look.part);
    ui_.rule(x, y, w), y += 18;
    p.paragraph(kSame, x, y, w, 20.25f, note), y += same_h + 16;

    // The Hunter you already play has a flat button that does nothing.
    const WidgetId choose = Ui::id("choose-hunter");
    const Rect r{x, y, w, 62};
    const bool yours = h.id == profile.hunter;
    ui_.main_action(choose);
    if (yours) {
        const TextStyle t = display(26);
        const float width = p.measure("Your Hunter", t) + 26 + 12;
        p.fill(r, kWell, 18);
        p.icon("check", {r.centre().x - width * 0.5f, r.centre().y - 13, 26, 26}, kInk);
        p.text("Your Hunter", r.centre().x - width * 0.5f + 38, r.y + (r.h - p.line_height(t)) * 0.5f - 0.5f, t);
    } else if (ui_.button(choose, r, "Choose", {.kind = ButtonKind::kMain, .icon = "check", .text = 26, .icon_size = 26})) {
        profile.hunter = h.id;
        ui_.set_focus(Ui::id("hunter", picker_.hunter));
        ask(Request::What::kLoadoutChanged, 4);
        if (!ui_.focus()) speak(h.name + " is your Hunter now", true);
    }
    if (ui_.wants_words(choose)) ui_.name(choose, "Choose " + h.name);
}

}  // namespace ph
