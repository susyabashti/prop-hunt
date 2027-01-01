// What the player carries, and how it looks.
//
// On the left is everything they have on. Beside it is one of those things, large, with its skins next to it. A category
// along the top opens all of its weapons as tiles instead. A click on a tile is all it takes: there is nothing to confirm.
// The button with the eye puts everything else away, for a closer look.
#include <algorithm>
#include <cmath>
#include <cstdio>

#include "ui/interface.h"
#include "ui/owned.h"
#include "ui/spoken.h"

namespace ph {

using namespace theme;

namespace {

constexpr Rect kChip{40, 128, 104, 78};           // The first thing on the left. The others follow below.
constexpr float kChipStep = 90, kLeft = 180, kRight = 1400;
constexpr Rect kWeapons{168, 116, 1244, 720}, kSkins{1034, 116, 378, 720};  // Where tiles show, with room for what is around them.
const Rect kThing = around({590, 372}, 820, 440), kThingClose = around({720, 400}, 1220, 560);
constexpr Rect kHands{170, 104, 1100, 619};       // As through the Hunter's own eyes.

// Two of the same kind differ in how worn they are.
int worn_id(int look, float wear) { return (look + 1) * 10001 + int(std::lround(wear * 10000)); }
WidgetId skin_tile(int finish, float wear) { return Ui::id("skin", worn_id(finish, wear)); }
WidgetId pair_tile(int pair, float wear) { return Ui::id("pair", worn_id(pair, wear)); }

}  // namespace

// --- Getting around in it ---

void Interface::open_loadout(const LoadoutPlace& at) {
    slot_ = at.slot;
    carry_ = {.category = at.category, .close = at.close};
    in_hands_ = at.in_hands;
    prop_part_ = at.part;
    trial_ = {};
    if (at.tried) try_out({prop_part_, profile.prop[prop_part_]});
    bench_ = {};
}

void Interface::show_loadout(const LoadoutPlace& at) {
    show(Screen::kLoadout);
    open_loadout(at);
}

void Interface::carry(int weapon) {
    slot_ = int(weapon_table()[size_t(weapon)].slot());
    profile.loadout.weapon[slot_] = uint8_t(weapon);
}

// To the large view of what is carried in a slot. The keys go to what it has on.
void Interface::to_bench(int slot) {
    if (slot != slot_ || carry_.close) bench_ = {}, in_hands_ = false;
    slot_ = slot;
    carry_ = {};
    if (slot == kPropSlot) return trial_ = {}, ui_.set_focus(Ui::id("part", profile.prop[prop_part_])), speak(words_for_loadout(), true);
    ui_.set_focus(slot == kGloveSlot ? pair_tile(profile.gloves, profile.glove_wear) : skin_tile(profile.finish[profile.loadout.weapon[slot]], profile.wear[profile.loadout.weapon[slot]]));
    speak(words_for_loadout(), true);
    if (ui_.focus()) ui_.forget_words();          // Then the one it has on says what it is.
}

void Interface::to_category(WeaponCategory category) {
    if (category == WeaponCategory::kNone) return to_bench(kGloveSlot);
    carry_ = {.category = category};
    const int slot = int(slot_of(category)), carried = profile.loadout.weapon[slot];
    int first = -1;
    for (int w : weapons_for(WeaponSlot(slot)))
        if (weapon_table()[size_t(w)].category == category && (first < 0 || w == carried)) first = w;
    ui_.set_focus(Ui::id("weapon", first));
    speak(words_for_loadout(), true);
    if (ui_.focus()) ui_.forget_words();
}

void Interface::loadout() {
    const bool close = carry_.close;
    if (ui_.icon_button(Ui::id("back"), {40, 38, 52, 52}, "arrow-left", "Back") || ui_.back())
        then_ = [this] {
            if (!carry_.close && carry_.category == WeaponCategory::kNone) return back();
            const bool was_close = carry_.close;
            ui_.cue(Cue::kBack);
            to_bench(slot_);
            if (was_close) ui_.set_focus(Ui::id("look-closer"));
        };
    if (close) return slot_ == kGloveSlot ? gloves_up_close() : weapon_up_close();

    loadout_chips();
    loadout_categories();
    if (carry_.category != WeaponCategory::kNone) return loadout_weapons();
    if (slot_ == kPropSlot) return prop_bench();
    if (slot_ == kGloveSlot) glove_bench();
    else weapon_bench();

    // The world stays free of words. Whoever uses the keys or a controller sees what they do.
    const float keys = ui_.glide(Ui::id("loadout-keys"), ui_.focus() ? 1 : 0, 0.2f);
    if (ui_.icon_button(Ui::id("look-closer"), {950, 768, 52, 52}, "eye", "Look closer") || ui_.pressed(Key::kF) || ui_.pressed(Key::kPadR3))
        then_ = [this] {
            ui_.cue(Cue::kOpen);
            carry_ = {.close = true};
            speak("A closer look", true);
        };
    loadout_hints(keys);
}

void Interface::loadout_hints(float shown) {
    if (shown <= 0.01f && !ui_.wants_hints) return;
    const bool closer = carry_.category == WeaponCategory::kNone && slot_ != kPropSlot;
    ui_.paint.push_opacity(shown);
    ui_.hints(40, 850, {{"1 2 3 4 5", "L1 R1", "What you carry"}, {"Q E", "L2 R2", "Category"}, {"Return", "pad-cross", "Choose"}, {closer ? "F" : "", closer ? "R3" : "", "Look closer"}, {"Esc", "pad-circle", "Back"}});
    ui_.paint.pop();
}

// --- The left side ---

void Interface::loadout_chips() {
    Painter& p = ui_.paint;
    static const char* const names[kSlots] = {"Primary", "Sidearm", "Melee", "Gloves", "Your Prop"};
    const bool bench = carry_.category == WeaponCategory::kNone;
    Rect r = kChip;
    // Yellow is the one that is open. A chip gives a small hop when what is on it changes.
    const auto chip = [&](WidgetId id, bool open, uint32_t shows) {
        const Press press = ui_.press(id, r);
        Hop& hop = hops_[id];
        if (hop.shows != shows) hop.age = hop.shows && !ui_.calm ? 0.f : 1.f, hop.shows = shows;
        hop.age += ui_.seconds();
        const float t = saturate(hop.age / 0.32f);
        p.push_turn(r.centre(), 0, 1 + 0.1f * sin(t * kPi) * (1 - t));
        if (open) ui_.button_face(r, press, {.kind = ButtonKind::kMain, .radius = 20});
        else {
            ui_.focus_ring(r, 20, press.focus);
            p.box(r.moved(0, press.raise * 0.6f), {.fill = mix(kPaper, kPaperHover, press.hover), .radius = 20, .shadow = {8, 18, kInk.with(0.2f + 0.1f * press.hover)}});
        }
        return std::pair(press.clicked, press.raise * (open ? 1.f : 0.6f));
    };

    if (!hunter_kinds.empty()) {
        const WidgetId id = Ui::id("to-hunters");
        const auto at = std::find_if(hunter_kinds.begin(), hunter_kinds.end(), [&](const HunterKind& h) { return h.id == profile.hunter; });
        const int hunter = at == hunter_kinds.end() ? 0 : int(at - hunter_kinds.begin());
        const auto [clicked, down] = chip(id, false, uint32_t(hunter + 1));
        const Rect face = r.grown(-3).moved(0, down);
        p.box(face, {.fill = rgb(0xecc98f), .fill_low = rgb(0xb57f48), .radius = 17});
        if (hunter_pictures > 0) p.picture(kHunterFaces, face, 1, 17, hunter_piece(hunter, hunter_pictures, kHunterFaceSize, {face.w, face.h}));
        else p.icon("hunter", around(face.centre(), 44, 44), kInk.with(0.5f));
        p.pop();
        if (ui_.wants_words(id)) ui_.name(id, "Your Hunter, " + hunter_kinds[size_t(hunter)].name), ui_.kind(id, "button");
        if (clicked) then_ = [this] { go(Screen::kHunters); };
        r = r.moved(0, kChipStep);
    }
    int slot = -1;
    for (int s = 0; s < kSlots; ++s, r = r.moved(0, kChipStep)) {
        const bool hands = s == kGloveSlot, prop = s == kPropSlot, open = bench && s == slot_;
        const WidgetId id = Ui::id("slot", s);
        const int w = hands || prop ? 0 : profile.loadout.weapon[s], finish = hands || prop ? -1 : profile.finish[w];
        const auto [clicked, down] = chip(id, open, prop ? 1 : hands ? uint32_t(profile.gloves + 2) : uint32_t(w * 256 + finish + 2));
        const Cutout look = prop ? trial_barrel() : hands ? gloves(profile.gloves).look : weapon_look(w, finish);
        p.picture(look.picture, fit(look, around(r.centre() + float2(0, down), 86, prop ? 66 : 60)), 1, 0, look.part);
        p.pop();
        if (ui_.wants_words(id)) {
            std::string has = hands ? gloves(profile.gloves).name : weapon_table()[size_t(w)].name;
            if (finish >= 0) has += std::string(", ") + finish_table()[size_t(finish)].name;
            ui_.name(id, prop ? names[s] : std::string(names[s]) + ", " + has), ui_.value(id, open ? "open" : "");
        }
        if (clicked) slot = s;
    }

    for (int s = 0; s < kSlots; ++s)
        if (ui_.pressed(Key(int(Key::k1) + s))) slot = s;
    if (ui_.pressed(Key::kPadR1)) slot = (slot_ + 1) % kSlots;
    if (ui_.pressed(Key::kPadL1)) slot = (slot_ + kSlots - 1) % kSlots;
    if (slot < 0 || (bench && slot == slot_)) return;
    then_ = [this, slot] { ui_.cue(Cue::kTab), to_bench(slot); };
}

// --- Along the top ---

void Interface::loadout_categories() {
    // Only categories that hold something. Then come the gloves, and the Prop.
    std::vector<WeaponCategory> all;
    for (int slot = 0; slot < kWeaponSlots; ++slot)
        for (int w : weapons_for(WeaponSlot(slot)))
            if (const WeaponCategory c = weapon_table()[size_t(w)].category; all.empty() || all.back() != c) all.push_back(c);
    std::vector<std::string_view> names;
    for (WeaponCategory c : all) names.push_back(category_words(c).many);
    names.push_back("Gloves"), names.push_back("Prop");
    const WeaponCategory open = carry_.category != WeaponCategory::kNone ? carry_.category : slot_ >= kGloveSlot ? WeaponCategory::kNone : weapon_table()[profile.loadout.weapon[slot_]].category;
    const int guns = int(all.size()), now = open == WeaponCategory::kNone ? guns + slot_ - kGloveSlot : int(std::find(all.begin(), all.end(), open) - all.begin());
    const int next = top_tabs("category", names, now);
    if (next >= guns) then_ = [this, slot = kGloveSlot + next - guns] { ui_.cue(Cue::kTab), to_bench(slot); };
    else if (next >= 0) then_ = [this, c = all[size_t(next)]] { ui_.cue(Cue::kTab), to_category(c); };
}

// The parts of a screen, beside the button that leads back. Returns the one that was chosen, or -1.
int Interface::top_tabs(std::string_view ids, const std::vector<std::string_view>& names, int now) {
    Painter& p = ui_.paint;
    const int count = int(names.size());
    // With many categories or large text they stand closer together, and then get smaller.
    constexpr float kGap = 6, kHeight = 46;
    TextStyle style = display(21, kPaper);
    float words = 0;
    for (std::string_view name : names) words += p.measure(name, style);
    const float room = kRight - kWeapons.x - kGap * float(count - 1), beside = clamp((room - words) / (2 * float(count)), 7, 21);
    if (words + 2 * beside * float(count) > room) style.size *= (room - 2 * beside * float(count)) / words;
    style.shadow = {2, 6, kInk.with(0.8f)};

    int next = -1;
    float x = kWeapons.x;
    for (int i = 0; i < count; ++i) {
        const std::string_view name = names[size_t(i)];
        const Rect r{x, 41, p.measure(name, style) + 2 * beside, kHeight};
        x = r.right() + kGap;
        const WidgetId id = Ui::id(ids, i);
        const Press press = ui_.press(id, r);
        if (i == now) ui_.button_face(r, press, {.radius = 15});
        else {
            ui_.focus_ring(r, 15, press.focus);
            if (press.hover > 0.01f) p.fill(r, kPaper.with(0.18f * press.hover), 15);
        }
        const TextStyle t = i == now ? [&] { TextStyle on = style; on.colour = kInk, on.shadow = {}; return on; }() : style;
        p.text(name, r.x + beside, r.y + press.raise * (i == now ? 1.f : 0.6f) + (kHeight - p.line_height(t)) * 0.5f, t);
        ui_.name(id, name), ui_.value(id, i == now ? "open" : place_of(i, count));
        if (press.clicked) next = i;
    }
    const bool forth = ui_.pressed(Key::kE) || ui_.pressed(Key::kPadR2), back = ui_.pressed(Key::kQ) || ui_.pressed(Key::kPadL2);
    return forth == back ? next : (now + (forth ? 1 : count - 1)) % count;
}

// --- Tiles ---

// Where each of these goes: in rows, in a window that scrolls when they do not fit. Also draws the bar beside them. There is
// room around them in the window, for what is drawn around a tile. `on` is the one to open at, if there is one.
std::vector<Rect> Interface::scrolled_rows(Scrolled& at, WidgetId bar, const std::vector<WidgetId>& ids, int on, Rect window, int across, float2 size, float gap) {
    constexpr float kAround = 12;
    const int count = int(ids.size());
    const auto top = [&](int i) { return kAround + float(i / across) * (size.y + gap); };
    const float most = max(top(count - 1) + size.y + kAround - window.h, 0.f);
    const auto showing = [&](int i, float from) {  // As little scrolling as shows this one whole, and a piece of the row before or after.
        const float peek = min(size.y * 0.3f, (window.h - size.y) * 0.5f);
        return clamp(clamp(from, top(i) + size.y + peek - window.h, top(i) - peek), 0, most);
    };

    // The wheel, the bar and the right stick, and along with the keys.
    if (!at.open) at.open = true, at.now = at.to = on >= 0 && on < count ? showing(on, 0) : 0;
    if (const float wheel = ui_.wheel(window); wheel != 0) at.now = at.to = clamp(at.now - wheel, 0, most);
    if (const WidgetId focus = ui_.focus(); focus != at.focus) {
        if (const auto i = std::find(ids.begin(), ids.end(), focus); i != ids.end()) at.to = showing(int(i - ids.begin()), at.to);
        at.focus = focus;
    }
    if (most > 0) {
        const Rect track{window.right() - 6, window.y + kAround, 24, window.h - 2 * kAround};
        const float length = max(track.h * window.h / (window.h + most), 60.f), room = track.h - length;
        const float pulled = ui_.drag(bar, track).y;
        if (ui_.dragging(bar)) at.now = at.to = clamp(at.now + pulled * most / room, 0, most);
        ui_.paint.fill({window.right() - 2, track.y + room * at.now / most, 6, length}, kPaper.with(0.85f), 3);
    }
    std::vector<Rect> places;
    for (int i = 0; i < count; ++i) places.push_back({window.x + kAround + float(i % across) * (size.x + gap), window.y + top(i) - at.now, size.x, size.y});
    at.now = ui_.calm ? at.to : at.now + (at.to - at.now) * (1 - exp(-16 * ui_.seconds()));
    return places;
}

// Rows of tiles in a window that scrolls when they do not fit. Returns the one that was clicked, or -1. Their pictures can
// be drawn by `fill` instead, which gets the place of the tile, where it is, and whether it is pointed at. Without room for a
// picture it draws everything on them.
int Interface::loadout_tiles(const std::vector<Tile>& all, Rect window, int across, float2 size, float gap, Rect picture, float text, const std::function<void(int, Rect, bool)>& fill) {
    Painter& p = ui_.paint;
    const int count = int(all.size());
    const int on = int(std::find_if(all.begin(), all.end(), [](const Tile& t) { return t.on; }) - all.begin());
    std::vector<WidgetId> ids;
    for (const Tile& t : all) ids.push_back(t.id);
    const std::vector<Rect> places = scrolled_rows(carry_.scrolled, Ui::id("loadout-scroll"), ids, on, window, across, size, gap);

    int clicked = -1;
    p.push_clip(window);
    for (int i = 0; i < count; ++i) {
        const Tile& t = all[size_t(i)];
        const Rect r = places[size_t(i)];
        const Press press = ui_.press(t.id, r);
        if (press.clicked) clicked = i;
        if (r.bottom() < window.y - 20 || r.y > window.bottom() + 20) continue;
        const float lift = press.raise - (ui_.calm ? 0 : press.hover);
        const Rect face = r.moved(0, lift);
        ui_.focus_ring(face, 22, press.focus);
        p.box(face, {.fill = mix(kPaper, kPaperHover, press.hover), .radius = 22, .shadow = {8, 18, kInk.with(0.2f + 0.08f * press.hover)}});
        if (t.on) p.box(face.grown(3), {.radius = 25, .line = 6, .line_colour = kSun});
        if (fill) {
            fill(i, face, press.hover > 0.5f || press.focused);
            if (picture.w <= 0) continue;
        } else {
            p.picture(t.look.picture, fit(t.look, picture.moved(face.x, face.y)), 1, 0, t.look.part);
        }
        const TextStyle name = ui_.fitted(t.name, size.x - 20, display(text, on_paper(t.paint)));
        const float middle = (picture.bottom() + size.y - 4) * 0.5f;
        p.text(t.name, face.centre().x, face.y + middle - p.line_height(name) * 0.5f, name.at(Align::kCentre));
        if (t.on) {
            const Rect badge{face.right() - 21, face.y - 9, 30, 30};
            p.box(badge, {.fill = kSun, .radius = 10, .line = 2.5f});
            p.icon("check", around(badge.centre(), 16, 16), kInk);
        }
    }
    p.pop();
    if (count) ui_.focus_first(all[size_t(on < count ? on : 0)].id);

    if (clicked >= 0) ui_.cue(Cue::kPress);
    for (int i = 0; i < count; ++i)
        if (ui_.wants_words(all[size_t(i)].id)) ui_.name(all[size_t(i)].id, all[size_t(i)].name), ui_.value(all[size_t(i)].id, (all[size_t(i)].on ? "chosen, " : "") + place_of(i, count));
    return clicked;
}

// Every weapon of a category, each as the player has it. Picking one also takes it along.
void Interface::loadout_weapons() {
    const int slot = int(slot_of(carry_.category)), carried = profile.loadout.weapon[slot], kinds = int(weapon_table().size());
    std::vector<Tile> tiles;
    std::vector<int> weapons;
    for (int copy = 0; copy < weapon_copies; ++copy)
        for (int w : weapons_for(WeaponSlot(slot))) {
            const Weapon& weapon = weapon_table()[size_t(w)];
            if (weapon.category != carry_.category) continue;
            // The plain one has a sharper picture of its own.
            tiles.push_back({Ui::id("weapon", w + copy * kinds), profile.finish[w] < 0 ? Cutout(weapon_picture(w)) : weapon_look(w, profile.finish[w]), skinned_name(w, profile.finish[w]), w == carried && copy == 0, colour_of_look(profile.finish[w] < 0 ? "" : finish_table()[size_t(profile.finish[w])].id)});
            weapons.push_back(w);
        }
    const int clicked = loadout_tiles(tiles, kWeapons, 3, {396, 214}, 16, {43, 24, 310, 130}, 23);
    for (size_t i = 0; i < tiles.size(); ++i)
        if (ui_.wants_words(tiles[i].id)) ui_.name(tiles[i].id, weapon_table()[size_t(weapons[i])].name, words_about_weapon(weapons[i]));
    loadout_hints(ui_.glide(Ui::id("loadout-keys"), ui_.focus() ? 1 : 0, 0.2f));
    if (clicked < 0) return;
    then_ = [this, slot, w = weapons[size_t(clicked)]] {
        if (profile.loadout.weapon[slot] != w) ask(Request::What::kLoadoutChanged, 1);
        profile.loadout.weapon[slot] = uint8_t(w);
        bench_ = {};
        to_bench(slot);
    };
}

// --- One thing, large ---

// What it is, in the colour that says how rare it is, and below it how worn.
void Interface::loadout_name(std::string_view name, std::string_view rest, NameColour paint) {
    Painter& p = ui_.paint;
    constexpr float kRoom = 740;
    const TextStyle large = ui_.fitted(name, kRoom, Ui::title(50, on_scene(paint)));
    p.text(name, kLeft, 712 - p.line_height(large), large);
    ui_.text_within(rest, kLeft, 716, kRoom, Ui::title(23));
}

void Interface::weapon_bench() {
    Painter& p = ui_.paint;
    const int w = profile.loadout.weapon[slot_], finish = profile.finish[w];
    turn_weapon({160, 128, 860, 500});
    move_light();
    live_weapon(w, finish, profile.wear[w], kThing, 556, 620, 600);
    const Finish* const skin = finish < 0 ? nullptr : &finish_table()[size_t(finish)];
    loadout_name(skinned_name(w, finish), skin ? wear_text(profile.wear[w]) : "", colour_of_look(skin ? skin->id : ""));
    badge_picture(mastery_badge(progress.mastery_of(weapon_table()[size_t(w)].id).level), {40, 667, 104, 104});

    const WeaponCard& card = weapon_card(w);
    const std::pair<const char*, float> bars[] = {{"Damage", card.damage}, {"Range", card.range}, {"Fire rate", card.rate}, {"Control", card.control}, {"Speed", card.speed}};
    for (int i = 0; i < 5; ++i) {
        const Rect bar{kLeft + 126 * float(i), 803, 104, 8};
        ui_.text_within(bars[i].first, bar.x, 778, 116, Ui::on_scene(15));
        p.box(bar, {.fill = kPaper.with(0.32f), .radius = 4});
        p.fill({bar.x, bar.y, max(bar.w * ui_.glide(Ui::id("bar", i), bars[i].second, 0.25f, 0.25f), bar.h), bar.h}, kPaper, 4);
    }

    const std::vector<OwnedSkin> skins = skins_for(progress, w);
    std::vector<Tile> tiles;
    for (const auto [f, wear] : skins) tiles.push_back({skin_tile(f, wear), weapon_look(w, f), f < 0 ? "Plain" : finish_table()[size_t(f)].name, f == finish && (f < 0 || worn_id(f, wear) == worn_id(f, profile.wear[w])), colour_of_look(f < 0 ? "" : finish_table()[size_t(f)].id)});
    const int clicked = loadout_tiles(tiles, kSkins, 2, {164, 122}, 14, {12, 12, 140, 70}, 17);
    for (size_t i = 0; i < tiles.size(); ++i)
        if (ui_.wants_words(tiles[i].id) && skins[i].look >= 0) {
            const Finish& f = finish_table()[size_t(skins[i].look)];
            ui_.name(tiles[i].id, tiles[i].name, std::string(condition_name(skins[i].wear)) + ", " + f.sort + ". " + f.about);
        }
    if (clicked < 0 || tiles[size_t(clicked)].on) return;
    profile.finish[w] = skins[size_t(clicked)].look;
    profile.wear[w] = skins[size_t(clicked)].wear;
    ask(Request::What::kLoadoutChanged, profile.finish[w] < 0 ? 0 : 2);
}

void Interface::glove_bench() {
    const Pair worn = gloves(profile.gloves);
    showcase(worn.look, kThing, 580, 520);
    const auto paint = [](int pair) { return colour_of_look(pair < 0 ? "" : glove_table()[size_t(pair)].id); };
    loadout_name((profile.gloves < 0 ? "" : "Gloves | ") + std::string(worn.name), profile.gloves < 0 ? "" : wear_text(profile.glove_wear), paint(profile.gloves));
    const std::vector<OwnedSkin> pairs = gloves_for(progress);
    std::vector<Tile> tiles;
    for (const auto [pair, wear] : pairs) {
        const Pair g = gloves(pair);
        tiles.push_back({pair_tile(pair, wear), g.look, g.name, pair == profile.gloves && (pair < 0 || worn_id(pair, wear) == worn_id(pair, profile.glove_wear)), paint(pair)});
    }
    const int clicked = loadout_tiles(tiles, kSkins, 2, {164, 122}, 14, {12, 9, 140, 76}, 17);
    for (size_t i = 0; i < tiles.size(); ++i)
        if (ui_.wants_words(tiles[i].id)) ui_.name(tiles[i].id, tiles[i].name, words_about_gloves(pairs[i].look));
    if (clicked < 0 || tiles[size_t(clicked)].on) return;
    profile.gloves = pairs[size_t(clicked)].look;
    profile.glove_wear = pairs[size_t(clicked)].wear;
    ask(Request::What::kLoadoutChanged, profile.gloves < 0 ? 0 : 3);
}

// --- A closer look ---

void Interface::weapon_up_close() {
    const int w = profile.loadout.weapon[slot_], finish = profile.finish[w];
    if (!hunter_waits) bench_.looked += ui_.seconds();
    move_light();
    if (in_hands_) {
        held_weapon(w, finish, profile.wear[w], kHands);
    } else {
        turn_weapon({60, 104, 1320, 620});
        live_weapon(w, finish, profile.wear[w], kThingClose, 640, 900, 690);
    }

    // How to see it, and the button that looks it over in the player's hands.
    static const std::vector<std::string_view> both = {"On its own", "In your hands"};
    constexpr float kGap = 14, kButton = 118, kTop = 752;
    const float width = ui_.choice_width(both, 15), left = 720 - (width + kGap + kButton) * 0.5f;
    const WidgetId id = Ui::id("in-hands");
    const bool was = in_hands_;
    if (ui_.pressed(Key::kH) || ui_.pressed(Key::kPadLeft)) {
        in_hands_ = !in_hands_, ui_.cue(Cue::kTab);
        if (!ui_.wants_words(id)) speak(in_hands_ ? "In your hands" : "On its own", true);
    }
    in_hands_ = ui_.choice(id, left, kTop, 52, both, in_hands_ ? 1 : 0) == 1;
    ui_.name(id, "Show the weapon");
    ui_.focus_first(id);
    if (in_hands_ != was) bench_.looked = 100, bench_.shows = false;
    const bool clicked = ui_.button(Ui::id("inspect"), {left + width + kGap, kTop, kButton, 52}, "Inspect", {.text = 20, .radius = 16});
    ui_.name(Ui::id("inspect"), "Inspect", "Press it twice to show off");
    if (clicked || ui_.pressed(Key::kF) || ui_.pressed(Key::kPadR2)) look_over(w);

    if (in_hands_) ui_.hints(720, 842, {{"F", "R2", "Inspect, twice to show off"}, {"L", "L2", "Move the light"}, {"H", "pad-square", "On its own"}, {"Esc", "pad-circle", "Back"}}, Align::kCentre);
    else ui_.hints(720, 842, {{"Drag", "Right stick", "Turn it"}, {"Scroll", "", "Look closer"}, {"L", "L2", "Move the light"}, {"H", "pad-square", "In your hands"}, {"Esc", "pad-circle", "Back"}}, Align::kCentre);
}

void Interface::gloves_up_close() {
    Painter& p = ui_.paint;
    const Pair g = gloves(profile.gloves);
    const bool can_hold = g.in_hand != kNoPicture;
    if (in_hands_ && can_hold) {
        // Arms and weapon reach in from the edges of a window onto the plaza.
        const Rect hands = fit(g.in_hand, kHands);
        p.box(kHands, {.radius = 28, .shadow = {18, 44, kInk.with(0.3f)}, .behind = ui_.solid ? 0.f : 3.f, .behind_colour = 1});
        p.picture(g.in_hand, hands.moved(kHands.right() - hands.right(), kHands.bottom() - hands.bottom()), 1, 28);
        p.box(kHands, {.radius = 28, .line = 4});
    } else {
        showcase(g.look, kThingClose, 670, 640);
    }
    if (can_hold) {
        const WidgetId id = Ui::id("in-hands");
        if (ui_.pressed(Key::kH) || ui_.pressed(Key::kPadLeft)) {
            in_hands_ = !in_hands_, ui_.cue(Cue::kTab);
            if (!ui_.wants_words(id)) speak(in_hands_ ? "In your hands" : "On their own", true);
        }
        in_hands_ = ui_.choice(id, 720, 752, 52, {"On their own", "In your hands"}, in_hands_ ? 1 : 0, 15, Align::kCentre) == 1;
        ui_.name(id, "Show the gloves");
        ui_.focus_first(id);
    }
    ui_.hints(720, 842, {{can_hold ? "H" : "", can_hold ? "pad-square" : "", in_hands_ ? "On their own" : "In your hands"}, {"Esc", "pad-circle", "Back"}}, Align::kCentre);
}

void Interface::showcase(const Cutout& look, Rect room, float shade_y, float shade_width) {
    Painter& p = ui_.paint;
    // A soft pool of shade below it. The shape that casts it is far off screen.
    p.shadow({room.centre().x - shade_width * 0.5f, shade_y - 5000, shade_width, 30}, 15, {5000, 64, kInk.with(0.6f)});
    p.picture(look.picture, fit(look, room), 1, 0, look.part);
}

// The weapon as it really looks, painted and lit while the player watches. Its still picture stands in until it is there.
void Interface::live_weapon(int weapon, int finish, float wear, Rect room, float shade_y, float shade_width, float note_y) {
    Painter& p = ui_.paint;
    p.shadow({room.centre().x - shade_width * 0.5f, shade_y - 5000, shade_width, 30}, 15, {5000, 64, kInk.with(0.6f)});
    on_bench_ = {.weapon = weapon, .finish = skin_choice(finish, wear), .turned = bench_.turned, .tilted = bench_.tilted, .light = bench_.light, .near = bench_.near, .screen = whole(), .room = room};
    const Cutout still = finish < 0 ? Cutout(weapon_picture(weapon)) : weapon_look(weapon, finish);
    if (hunter_shown < 0.996f && still_pictures) p.picture(still.picture, fit(still, room), hunter_shown < 0 ? 1 : 1 - hunter_shown, 0, still.part);
    if (hunter_shown > 0.004f) p.picture(kHunterOnShow, whole(), hunter_shown);
    still_painting({room.centre().x, note_y});
}

// The same in the player's own hands, through a window onto the plaza: their Hunter's arms, and the gloves they wear.
void Interface::held_weapon(int weapon, int finish, float wear, Rect window) {
    Painter& p = ui_.paint;
    const Rect all = whole();
    on_bench_ = {.weapon = weapon, .finish = skin_choice(finish, wear), .in_hands = true, .arms = profile.hunter, .gloves = glove_choice(profile.gloves, profile.glove_wear), .looks = looks_, .shows = bench_.shows, .light = bench_.light, .screen = all, .room = window};
    p.box(window, {.radius = 28, .shadow = {18, 44, kInk.with(0.3f)}, .behind = ui_.solid ? 0.f : 3.f, .behind_colour = 1});
    if (hunter_shown > 0.004f)
        p.picture(kHunterOnShow, window, hunter_shown, 28, {(window.x - all.x) / all.w, (window.y - all.y) / all.h, (window.right() - all.x) / all.w, (window.bottom() - all.y) / all.h});
    p.box(window, {.radius = 28, .line = 4});
    still_painting({window.centre().x, window.bottom() - 40});
}

// Says so when the next one takes longer than a moment.
void Interface::still_painting(float2 middle) {
    bench_.waited = hunter_waits ? bench_.waited + ui_.seconds() : 0;
    if (bench_.waited <= 0.6f) return;
    const Rect r = around(middle, 166, 40);
    ui_.smoke(r, 14, 0.62f);
    ui_.spinner({r.x + 26, r.centre().y}, 8, 3, 14);
    ui_.paint.text("Painting it", r.x + 46, r.y + 10, Ui::on_scene(15));
}

// As in a match: one press turns the weapon over, and another right after it begins the show inspection, which nothing
// starts again before it is over.
void Interface::look_over(int weapon) {
    const float show = weapon_table()[size_t(weapon)].show;
    if (in_hands_ && bench_.shows && bench_.looked < show) return;
    bench_.shows = !bench_.shows && bench_.looked < kShowWithin && show > 0;
    bench_.looked = 0;
    in_hands_ = true;
    ++looks_;
}

void Interface::move_light() {
    constexpr float kTurn = 80;                   // Degrees in a second.
    const float seconds = ui_.seconds();
    bench_.light_spin += ((ui_.held(Key::kL) || ui_.held(Key::kPadL2) ? kTurn : 0) - bench_.light_spin) * (1 - exp(-12 * seconds));
    bench_.light += bench_.light_spin * seconds;
}

// Turning it, and coming closer. Let go while moving, it coasts to a stop.
void Interface::turn_weapon(Rect room) {
    Bench& at = bench_;
    const float seconds = ui_.seconds();
    const WidgetId turning = Ui::id("turn-weapon");
    const float2 moved = ui_.drag(turning, room) * float2(0.45f, 0.3f);
    ui_.name(turning, "Turn the weapon", "Drag to turn it, scroll to look closer");
    if (ui_.dragging(turning) || moved.x != 0) {
        at.turned += moved.x;
        at.spin = ui_.calm || seconds <= 0 ? 0 : moved.x / seconds;
    } else {
        at.turned += at.spin * seconds;
        at.spin *= exp(-4 * seconds);
    }
    at.tilted = clamp(at.tilted + moved.y, -70, 70);
    at.near_to = saturate(at.near_to + ui_.wheel(room) * 0.0016f);
    at.near += (at.near_to - at.near) * (1 - exp(-9 * seconds));
}

Interface::Pair Interface::gloves(int pair) const {
    if (pair >= 0) {
        const Glove& g = glove_table()[size_t(pair)];
        return {g.name, g.cut, g.sort, g.about, glove_picture(pair, profile.hunter), glove_picture_in_hand(pair, profile.hunter)};
    }
    const auto at = std::find_if(hunter_kinds.begin(), hunter_kinds.end(), [&](const HunterKind& h) { return h.id == profile.hunter; });
    const std::string who = at == hunter_kinds.end() ? "Your Hunter" : at->name;
    Pair own{at == hunter_kinds.end() || at->gloves.empty() ? "Own gloves" : at->gloves, who + "’s own", "", who + " wears these until you pick a pair.", glove_picture(-1, profile.hunter), glove_picture_in_hand(-1, profile.hunter)};
    // A new Hunter's pair may only be in the picture that the build draws of all of them.
    if (own.look.picture == kNoPicture && at != hunter_kinds.end() && hunter_pictures > 0)
        own.look = {kHunterGloves, hunter_piece(int(at - hunter_kinds.begin()), hunter_pictures, kHunterGloveSize, kHunterGloveSize)};
    return own;
}

// --- Words, for menus that are read aloud ---

// What of it is open.
std::string Interface::words_for_loadout() const {
    if (carry_.category != WeaponCategory::kNone) return category_words(carry_.category).many;
    if (slot_ == kPropSlot) return "Your Prop. " + words_about_gift({prop_part_, profile.prop[prop_part_]});
    return slot_ == kGloveSlot ? "Gloves, " + gloves(profile.gloves).name : weapon_table()[size_t(profile.loadout.weapon[slot_])].name;
}

std::string Interface::words_about_gloves(int pair) const {
    const Pair g = gloves(pair);
    return g.cut + (g.sort.empty() ? ". " : ", " + g.sort + ". ") + g.about;
}

std::string Interface::words_about_weapon(int weapon) const {
    const Weapon& w = weapon_table()[size_t(weapon)];
    const WeaponCard& card = weapon_card(weapon);
    std::string out = std::string(category_words(w.category).one) + ". " + card.about;
    if (profile.finish[weapon] >= 0) add_words(out, std::string("With the skin ") + finish_table()[size_t(profile.finish[weapon])].name);
    const std::pair<const char*, float> bars[] = {{"Damage", card.damage}, {"range", card.range}, {"fire rate", card.rate}, {"control", card.control}, {"speed", card.speed}};
    for (const auto& [what, much] : bars) add_words(out, std::string(what) + " " + std::to_string(int(std::round(much * 100))), what == bars[0].first ? ". " : ", ");
    if (w.magazine) add_words(out, std::to_string(w.magazine) + " rounds");
    return out;
}

}  // namespace ph
