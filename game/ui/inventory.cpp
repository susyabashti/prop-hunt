// Everything the player has earned, as one wall of tiles. A tab along the top shows one kind of thing. Below are a field to
// search in, a switch for each rarity and the order. A click on a tile shows that thing large, where it can be put on.
// What is in the list is decided in ui/belongings.h, and the colours of the names in ui/rarity.h.
#include <algorithm>
#include <cmath>

#include "ui/interface.h"
#include "ui/owned.h"

namespace ph {

using namespace theme;

namespace {

constexpr float kLeft = 40, kRight = 1400, kRowAt = 106, kRowHigh = 44;
constexpr Rect kField{kLeft, kRowAt, 262, kRowHigh}, kTilesAt{28, 162, 1384, 674};
constexpr int kAcross = 5;
constexpr float kApart = 16;
const float2 kTile{(kTilesAt.w - 24 - kApart * (kAcross - 1)) / kAcross, 176};
constexpr float kBand = 6, kBelow = 46;          // The line across a tile in the colour of its rarity, and how much it and the name below take.
constexpr size_t kMostTyped = 24;                 // Letters.
constexpr Rect kLarge{290, 90, 860, 470};         // The one that is looked at.

WidgetId tile_of(int thing) { return Ui::id("thing", thing); }
const WidgetId kSearch = Ui::id("search");

const char* type_name(int type) {
    return type == kAllTypes ? "All" : type == kGloveType ? "Gloves" : type == kHunterType ? "Hunters" : type == kPropType ? "Prop" : category_words(WeaponCategory(type)).many;
}

// "Field-Tested, wear 0.213", or what else there is to say.
std::string rest_of(const Belonging& b) { return b.type == kPropType ? gift_words(b.gift) : ""; }

}  // namespace

// --- What is in it ---

void Interface::open_inventory() {
    things_ = {};
    carry_ = {.scrolled = {.open = true}};                      // From the top.
    sort_things();
}

void Interface::show_inventory(const Wanted& wanted, int look) {
    show(Screen::kInventory);
    open_inventory();
    things_.wanted = wanted;
    sort_things();
    ui_.forget_focus();
    if (look >= 0 && look < int(things_.shown.size())) look_at_thing(things_.shown[size_t(look)]);
}

// Only when something has changed: making the list takes longer than drawing it.
void Interface::sort_things() {
    Things& t = things_;
    const std::array<int, 4> has = {int(progress.items.size()), int(progress.hunters.size()), progress.level + progress.climbs() * kTopLevel, progress.everything};
    if (has != t.has) t.all = belongings_of(progress, hunter_kinds), t.has = has, t.made = false, t.look = -1;
    if (t.made && t.made_for == t.wanted) return;
    if (t.wanted.type != kAllTypes && std::none_of(t.all.begin(), t.all.end(), [&](const Belonging& b) { return b.type == t.wanted.type; })) t.wanted.type = kAllTypes;
    if (t.made) carry_ = {.scrolled = {.open = true}};
    t.shown = pick_out(t.all, t.wanted);
    t.made = true, t.made_for = t.wanted;
}

bool Interface::has_on(const Belonging& b) const {
    if (b.type == kPropType) return profile.prop[b.gift.part] == b.gift.which;
    if (b.type == kHunterType) return profile.hunter == hunter_kinds[size_t(b.hunter)].id;
    if (b.type == kGloveType) return profile.gloves == b.look;
    return profile.finish[b.weapon] == b.look;
}

std::string Interface::words_about_thing(const Belonging& b) const {
    std::string out = rarity_name(b.paint);
    add_words(out, rest_of(b), ", ");
    if (b.count > 1) add_words(out, count_of(b.count, "of them", "of them"), ", ");
    return out;
}

std::string Interface::words_for_inventory() const {
    if (things_.look >= 0) return things_.all[size_t(things_.look)].whole() + ", " + words_about_thing(things_.all[size_t(things_.look)]);
    return std::string(type_name(things_.wanted.type)) + ", " + count_of(int(things_.shown.size()), "item", "items");
}

// --- Searching ---

void Interface::stop_typing(bool to_tiles) {
    if (!std::exchange(things_.typing, false)) return;
    if (to_tiles && !things_.shown.empty()) ui_.lead_to(tile_of(things_.shown[0]));
}

// While the player types, letters belong to the field and not to the keys they are on. True when the event was for it.
bool Interface::types_in_search(const InputEvent& e) {
    if (!searching() || e.what != InputEvent::What::kPress) return false;
    std::string& words = things_.wanted.words;
    switch (e.key) {
        case Key::kMouseLeft: case Key::kMouseRight: case Key::kMouseMiddle: return false;
        case Key::kEscape: stop_typing(false); return true;
        case Key::kReturn: stop_typing(true); return true;
        case Key::kTab: case Key::kUp: case Key::kDown: stop_typing(false); return false;  // And it moves on from there.
        case Key::kDelete:
            while (!words.empty() && (uint8_t(words.back()) & 0xC0) == 0x80) words.pop_back();  // All of one letter.
            if (!words.empty()) words.pop_back();
            return true;
        default: break;
    }
    if (!is_pad(e.key)) return true;
    stop_typing(false);
    return false;
}

void Interface::type_search(std::string_view text) {
    std::string& words = things_.wanted.words;
    for (size_t at = 0; at < text.size();) {
        const size_t from = at;
        const uint32_t c = next_character(text, at);
        // Keys such as the arrows arrive as letters that nobody can read.
        if (c < 0x20 || c == 0x7F || (c >= 0xE000 && c <= 0xF8FF) || c == 0xFFFD || (c == ' ' && words.empty())) continue;
        if (words.size() + (at - from) <= kMostTyped) words += text.substr(from, at - from);
    }
}

void Interface::search_field() {
    Painter& p = ui_.paint;
    Things& t = things_;
    const bool clears = !t.wanted.words.empty();
    const Press press = ui_.press(kSearch, clears ? Rect{kField.x, kField.y, kField.w - 44, kField.h} : kField);
    if (t.typing && ui_.pressed(Key::kMouseLeft) && !ui_.pointer_in(kField)) stop_typing(false);
    if (press.clicked) {
        if (ui_.device() == Device::kController) notify("Searching needs a keyboard");
        else t.typing = true;
    }
    ui_.focus_ring(kField, 14, max(press.focus, ui_.glide(kSearch ^ 5u, t.typing ? 1 : 0, 0.12f)));
    p.box(kField, {.fill = mix(kPaper, kPaperHover, press.hover), .radius = 14, .line = 2.5f});
    p.icon("find", {kField.x + 14, kField.y + 12, 20, 20}, kInk);
    const TextStyle style = body(17, clears ? kInk : kMute);
    const float x = kField.x + 44, room = kField.w - 44 - 48, y = kField.y + (kField.h - p.line_height(style)) * 0.5f;
    // The end of it is what the player is working on.
    std::string_view words = t.wanted.words;
    while (!words.empty() && p.measure(words, style) > room) {
        size_t at = 0;
        next_character(words, at);
        words.remove_prefix(at);
    }
    if (clears) p.text(words, x, y, style);
    else if (!t.typing) p.text("Search", x, y, style);
    if (t.typing && (ui_.calm || std::fmod(ui_.now(), 1.0) < 0.55)) p.fill({x + (clears ? p.measure(words, style) + 4 : 0), kField.y + 11, 2.5f, 22}, kInk, 1);
    ui_.name(kSearch, "Search"), ui_.value(kSearch, t.wanted.words), ui_.kind(kSearch, "text field");
    if (!clears) return;
    const WidgetId id = Ui::id("search-clear");
    const Rect r{kField.right() - 42, kField.y + 4, 36, 36};
    const Press clear = ui_.press(id, r);
    ui_.focus_ring(r.grown(-6), 10, clear.focus);
    if (clear.hover > 0.01f) p.fill(r, kInk.with(0.1f * clear.hover), 11);
    p.icon("close", around(r.centre(), 15, 15), kInk);
    ui_.name(id, "Clear the search"), ui_.kind(id, "button");
    if (clear.clicked) t.wanted.words.clear();
}

// --- The screen ---

void Interface::inventory_filters() {
    Painter& p = ui_.paint;
    Wanted& wanted = things_.wanted;
    search_field();

    // The one place that says what each colour means. None of them on is the same as all of them.
    static const std::vector<std::string_view> orders = {"Newest", "Rarity", "Type", "Name"};
    const TextStyle label = body(15, kPaper);
    const float tray = ui_.choice_width(orders, 15, 340), by = p.measure("Sort by", label), ends = kRight - tray - 14 - by - 24;
    constexpr float kGap = 6, kBeside = 15;
    TextStyle style = display(18);
    float words = 0;
    constexpr int kFirst = int(NameColour::kCommon), kCount = int(NameColour::kCount) - kFirst;
    for (int i = 0; i < kCount; ++i) words += p.measure(rarity_name(NameColour(kFirst + i)), style);
    const float begins = kField.right() + 20, room = ends - begins - kGap * (kCount - 1), beside = clamp((room - words) / (2 * kCount), 8, kBeside);
    if (words + 2 * beside * kCount > room) style.size *= (room - 2 * beside * kCount) / words;
    float x = begins;
    for (int i = 0; i < kCount; ++i) {
        const NameColour paint = NameColour(kFirst + i);
        const std::string_view name = rarity_name(paint);
        const Rect r{x, kRowAt, p.measure(name, style) + 2 * beside, kRowHigh};
        x = r.right() + kGap;
        const WidgetId id = Ui::id("rarity", i);
        const Press press = ui_.press(id, r);
        const bool on = wanted.has(paint);
        if (on) ui_.button_face(r, press, {.radius = 14, .lip = 4});
        else {
            ui_.focus_ring(r, 14, press.focus);
            p.fill(r, kInk.with(ui_.solid ? 1.f : mix(0.62f, 0.8f, press.hover)), 14);
        }
        p.text(name, r.x + beside, r.y + press.raise * (on ? 0.8f : 0.6f) + (r.h - p.line_height(style)) * 0.5f, style.in(on ? on_paper(paint) : on_scene(paint)));
        ui_.name(id, name), ui_.value(id, on ? "on" : "off"), ui_.kind(id, "switch");
        if (press.clicked) wanted.paints ^= uint8_t(1 << int(paint));
    }

    TextStyle beside_tray = label;
    beside_tray.shadow = {1, 4, kInk};
    p.text("Sort by", kRight - tray - 14 - by, kRowAt + (kRowHigh - p.line_height(label)) * 0.5f, beside_tray);
    const WidgetId id = Ui::id("sort");
    wanted.sort = Sort(ui_.choice(id, kRight, kRowAt, kRowHigh, orders, int(wanted.sort), 15, Align::kRight, 340));
    ui_.name(id, "Sort by");
}

void Interface::inventory() {
    sort_things();
    if (things_.look >= 0) return thing_up_close(things_.all[size_t(things_.look)]);
    if (ui_.icon_button(Ui::id("back"), {40, 38, 52, 52}, "arrow-left", "Back") || ui_.back()) then_ = [this] { back(); };

    Things& t = things_;
    if (t.all.empty()) return empty_inventory();
    std::vector<int> types = {kAllTypes};
    for (int type = kAllTypes + 1; type <= kPropType; ++type)
        if (std::any_of(t.all.begin(), t.all.end(), [&](const Belonging& b) { return b.type == type; })) types.push_back(type);
    std::vector<std::string_view> names;
    for (int type : types) names.push_back(type_name(type));
    const int now = int(std::find(types.begin(), types.end(), t.wanted.type) - types.begin());
    if (const int next = top_tabs("inventory", names, now); next >= 0 && next != now)
        then_ = [this, type = types[size_t(next)]] {
            ui_.cue(Cue::kTab);
            things_.wanted.type = type;
            sort_things();
            ui_.set_focus(things_.shown.empty() ? 0 : tile_of(things_.shown[0]));
            speak(words_for_inventory(), true);
            if (ui_.focus()) ui_.forget_words();
        };
    inventory_filters();
    if (t.shown.empty()) return empty_inventory();

    std::vector<Tile> tiles;
    tiles.reserve(t.shown.size());
    for (int i : t.shown) tiles.push_back({tile_of(i), {}, {}, has_on(t.all[size_t(i)])});
    int pointed = -1;
    ui_.focus_first(tiles[0].id);
    const int clicked = loadout_tiles(tiles, kTilesAt, kAcross, kTile, kApart, {}, 18, [&](int i, Rect r, bool on_it) {
        thing_tile(t.all[size_t(t.shown[size_t(i)])], r, tiles[size_t(i)].on);
        if (on_it) pointed = t.shown[size_t(i)];
    });
    ui_.focus_first(tiles[0].id);
    for (size_t i = 0; i < tiles.size(); ++i)
        if (ui_.wants_words(tiles[i].id)) {
            const Belonging& b = t.all[size_t(t.shown[i])];
            ui_.name(tiles[i].id, b.whole(), words_about_thing(b)), ui_.value(tiles[i].id, (tiles[i].on ? "in use, " : "") + place_of(int(i), int(tiles.size())));
        }
    if (pointed >= 0 && t.all[size_t(pointed)].type == kPropType) {  // The pictures of these don't say what they are for.
        const Belonging& b = t.all[size_t(pointed)];
        painted_words(b.whole(), rest_of(b), 720, 850, 1360, Ui::title(23), b.paint, Align::kCentre);
    }
    if (clicked < 0) return;
    then_ = [this, i = t.shown[size_t(clicked)]] {
        const Belonging& b = things_.all[size_t(i)];
        if (b.type != kHunterType) return look_at_thing(i);
        const int who = b.hunter;                 // They have a screen of their own.
        go(Screen::kHunters);
        picker_.hunter = who;
        ui_.set_focus(Ui::id("hunter", who));
    };
}

void Interface::thing_tile(const Belonging& b, Rect r, bool on) {
    Painter& p = ui_.paint;
    const Rect shelf{r.x, r.y, r.w, r.h - kBelow};
    p.push_clip(shelf);
    p.box(r, {.fill = kPaper, .fill_low = rgb(0xdcc39a), .radius = 22});
    p.pop();
    const float middle = r.centre().x;
    if (b.type == kHunterType) {
        const Cutout who = hunter_bust(b.hunter);
        const float high = shelf.h - 4;
        if (who.picture != kNoPicture) p.picture(who.picture, {middle - high * who.shape * 0.5f, shelf.bottom() + 1 - high, high * who.shape, high}, 1, 0, who.part);
        else hunter_face(b.hunter, around(shelf.centre(), 120, 104), 16);
    } else if (b.type == kPropType) {
        gift_picture(b.gift, around(shelf.centre(), 88, 88));
    } else {
        const Cutout look = b.type == kGloveType ? Cutout(glove_picture(b.look, profile.hunter)) : weapon_look(b.weapon, b.look);
        if (look.picture != kNoPicture) p.picture(look.picture, fit(look, around(shelf.centre(), 222, 108)), 1, 0, look.part);
    }
    // The line in the colour of its rarity is also what a Hunter stands behind. Nobody has to read it, so it may shine.
    p.fill({r.x, shelf.bottom(), r.w, kBand}, b.paint == NameColour::kPlain ? rgb(0xc9ad80) : on_scene(b.paint));
    if (b.count > 1) {
        const std::string times = "×" + std::to_string(b.count);
        p.text(times, r.x + 14, r.y + 9, display(23));
    }
    const std::string name = b.whole();
    const TextStyle t = ui_.fitted(name, r.w - 20, display(18, on_paper(b.paint)));
    p.text(name, middle, r.bottom() - (kBelow - kBand) * 0.5f - p.line_height(t) * 0.5f, t.at(Align::kCentre));
    if (on) p.box(r.grown(3), {.radius = 25, .line = 6, .line_colour = kSun}), tick({r.right() - 6, r.y + 6});
}

// Before anything was earned, or when nothing is what the player asked for.
void Interface::empty_inventory() {
    Painter& p = ui_.paint;
    const bool nothing = things_.all.empty();
    const std::string_view title = nothing ? "Nothing in here yet" : "Nothing like that";
    const std::string words = !nothing ? "You may have it under another tab." : progress.waiting() ? "What you get from barrels comes in here." : "Skins and Hunters come in barrels. The first one waits at level 2.";
    p.text(title, 720, 392, ui_.fitted(title, 1100, Ui::title(44)).at(Align::kCentre));
    if (nothing || things_.wanted.type != kAllTypes) p.text(words, 720, 452, ui_.fitted(words, 1100, Ui::title(21)).at(Align::kCentre));
    if (!nothing) {
        const WidgetId id = Ui::id("show-all");
        ui_.focus_first(id);
        if (ui_.button(id, {590, 506, 260, 64}, "Show everything", {.text = 24})) {
            const Sort sort = things_.wanted.sort;
            things_.wanted = {.sort = sort};
            ui_.forget_focus();
        }
    } else if (progress.waiting()) {
        barrel_button({550, 510, 340, 76});
    } else {
        const WidgetId id = Ui::id("play");
        ui_.focus_first(id), ui_.main_action(id);
        if (ui_.button(id, {590, 510, 260, 76}, "Play", {.kind = ButtonKind::kMain, .icon = "play", .text = 34})) then_ = [this] { go(Screen::kPlay); };
    }
}

// --- One of them, large ---

void Interface::look_at_thing(int thing) {
    things_.look = thing;
    things_.typing = false;
    bench_ = {};
    trial_ = {};
    ui_.forget_focus();
    const Belonging& b = things_.all[size_t(thing)];
    if (b.type == kPropType) try_out(b.gift);
    speak(words_for_inventory(), true);
}

void Interface::thing_up_close(const Belonging& b) {
    Painter& p = ui_.paint;
    if (ui_.icon_button(Ui::id("back"), {40, 38, 52, 52}, "arrow-left", "Back") || ui_.back())
        then_ = [this] {
            ui_.cue(Cue::kBack);
            ui_.set_focus(tile_of(std::exchange(things_.look, -1)));
            speak(words_for_inventory(), true);
        };
    if (b.paint != NameColour::kPlain) glow(mix(on_scene(b.paint), kPaper, 0.15f).with(0.012f), {720, 330}, {900, 760});
    if (b.type == kPropType) {
        const WidgetId again = Ui::id("try-it");
        const Rect r = around({720, 350}, 300, 400);
        const Press press = ui_.press(again, r);
        ui_.focus_ring(r, 40, press.focus);
        ui_.name(again, "Try it"), ui_.kind(again, "button");
        if (press.clicked) then_ = [this, gift = b.gift] { try_out(gift); };
        trial_.age += ui_.seconds();
        trial({720, 350}, 380);
        if (p.notes) p.lie_over();                // Pieces fly anywhere, but behind the words.
    } else if (b.weapon >= 0) {
        turn_weapon(kLarge);
        live_weapon(b.weapon, b.look, b.wear, kLarge, 560, 640, 560);
    } else {
        showcase(glove_picture(b.look, profile.hunter), {390, 100, 660, 440}, 560, 520);
    }
    const std::string name = b.whole(), rest = b.type == kPropType ? "Your Prop, " + rest_of(b) : rest_of(b);
    p.text(name, 720, 602, ui_.fitted(name, 1100, Ui::title(50, on_scene(b.paint))).at(Align::kCentre));
    p.text(rest, 720, 660, ui_.fitted(rest, 1100, Ui::title(23)).at(Align::kCentre));

    const bool on = has_on(b) && (b.weapon < 0 || profile.loadout.weapon[int(weapon_table()[size_t(b.weapon)].slot())] == b.weapon);
    const Rect r{585, 764, 270, 76};
    const WidgetId id = Ui::id("wear-it");
    const std::string_view done = b.type == kPropType ? "In use" : "You wear it", label = b.type == kPropType ? "Use it" : "Wear it";
    if (on) {                                     // Flat, because there is nothing left to do.
        const TextStyle t = display(28);
        const float width = p.measure(done, t) + 40, x = r.centre().x - width * 0.5f;
        p.fill(r, kWell, 18);
        p.icon("check", {x, r.centre().y - 14, 28, 28}, kInk);
        p.text(done, x + 40, r.y + (r.h - p.line_height(t)) * 0.5f, t);
    } else {
        ui_.focus_first(id);
        ui_.main_action(id);
        if (ui_.button(id, r, label, {.kind = ButtonKind::kMain, .icon = "check", .text = 34}))
            then_ = [this, b] {
                ui_.cue(Cue::kOn);
                if (b.type == kPropType) profile.prop[b.gift.part] = uint8_t(b.gift.which), ask(Request::What::kLoadoutChanged);
                else put_on(b.weapon, b.look, b.wear);
                speak(b.type == kPropType ? "In use" : "You wear it", true);
            };
    }
}

// --- Names in the colour of their rarity ---

// The name of something, and beside it more about it in the colour of the style.
void Interface::painted_words(std::string_view name, std::string_view rest, float x, float y, float room, const TextStyle& style, NameColour paint, Align align) {
    Painter& p = ui_.paint;
    const float gap = rest.empty() ? 0 : style.size * 0.6f;
    const TextStyle t = ui_.fitted(std::string(name) + std::string(rest), room - gap, style);
    const float wide = p.measure(name, t), all = wide + gap + p.measure(rest, t);
    x -= align == Align::kCentre ? all * 0.5f : align == Align::kRight ? all : 0;
    p.text(name, x, y, t.in(on_scene(paint)).at(Align::kLeft));
    if (!rest.empty()) p.text(rest, x + wide + gap, y, t.at(Align::kLeft));
}

}  // namespace ph
