// What the player carries: a slot for each sort of thing on the left, everything that fits the open slot in the middle,
// sorted into categories, and the one the player looks at on the right.
//
// Pointing at a card, or moving to it with the keys, looks at it. A click or Return takes it along.
#include <algorithm>
#include <cmath>
#include <cstdio>

#include "ui/interface.h"
#include "ui/shelf.h"
#include "ui/spoken.h"

namespace ph {

using namespace theme;

namespace {

const Rect kList{288, 128, 604, 688};             // The panel, at its tallest.
constexpr float kInside = 22, kAbove = 12, kBelow = 18, kEdge = 4;  // Room beside the cards, in the window above and below them, and below the window.
constexpr float kDetails = 908, kDetailsWide = 492, kFloor = 816;
const Rect kView = around({1154, 284}, 488, 270);  // Where the thing itself is shown.
constexpr double kLookAfter = 0.06, kLookBack = 0.16;  // Seconds before the pointer changes what is on show, so that crossing cards does not flicker.

std::string without(std::string s, std::string_view ending) {
    if (s.ends_with(ending)) s.resize(s.size() - ending.size());
    return s;
}

// Text centred in a room, and smaller if it has to be.
void centred(Painter& p, std::string_view s, float2 top, float room, TextStyle style) {
    const float height = p.line_height(style);
    style.size *= min(room / max(p.measure(s, style), 1.f), 1.f);
    p.text(s, top.x, top.y + (height - p.line_height(style)) * 0.5f, style.at(Align::kCentre));
}

}  // namespace

// Everything for one slot, with things of one category together.
std::vector<Interface::Carried> Interface::carried_in(int slot) const {
    std::vector<Carried> out;
    if (slot != kGloveSlot) {
        const std::vector<int>& weapons = weapons_for(WeaponSlot(slot));
        for (size_t from = 0; from < weapons.size();) {
            const WeaponCategory category = weapon_table()[size_t(weapons[from])].category;
            size_t to = from;
            while (to < weapons.size() && weapon_table()[size_t(weapons[to])].category == category) ++to;
            for (int copy = 0; copy < weapon_copies; ++copy)
                for (size_t i = from; i < to; ++i) {
                    const int w = weapons[i];
                    const CategoryWords& words = category_words(category);
                    out.push_back({Ui::id("weapon", w + copy * int(weapon_table().size())), w, int(category), words.many, words.one, weapon_table()[size_t(w)].name, weapon_picture(w, profile.finish[w]), copy == 0 && profile.loadout.weapon[slot] == w});
                }
            from = to;
        }
        return out;
    }
    const int pairs = int(glove_table().size());
    std::vector<std::string> cuts;
    for (const Glove& g : glove_table())
        if (std::find(cuts.begin(), cuts.end(), g.cut) == cuts.end()) cuts.push_back(g.cut);
    const auto add = [&](int pair, int group, std::string category) {
        const Pair g = gloves(pair);
        out.push_back({Ui::id("pair", pair < 0 ? pairs : pair), pair, group, std::move(category), g.cut, g.name, g.look, pair == profile.gloves});
    };
    add(-1, 1, "Hunter’s own");
    for (size_t c = 0; c < cuts.size(); ++c)
        for (int pair = 0; pair < pairs; ++pair)
            if (glove_table()[size_t(pair)].cut == cuts[c]) add(pair, int(c) + 2, without(cuts[c], " glove"));
    return out;
}

void Interface::loadout() {
    Painter& p = ui_.paint;
    if (header("Loadout")) then_ = [this] { back(); };
    const float skins_w = p.measure("Skins", display(20)) + 87;
    if (ui_.button(Ui::id("to-skins"), {1400 - skins_w, 38, skins_w, 52}, "Skins", {.icon = "skins", .text = 20}))
        then_ = [this] {
            skin_filter_ = slot_ == kGloveSlot ? kGloveSkins : profile.loadout.weapon[slot_] + 1;
            look_at_worn_gloves();
            go(Screen::kSkins);
        };
    const float hunter_w = p.measure("Hunter", display(20)) + 87;
    if (!hunter_kinds.empty() && ui_.button(Ui::id("to-hunters"), {1400 - skins_w - 16 - hunter_w, 38, hunter_w, 52}, "Hunter", {.icon = "hunter", .text = 20}))
        then_ = [this] { go(Screen::kHunters); };

    loadout_slots();
    const std::vector<Carried> all = carried_in(slot_);
    loadout_list(all);

    const Carried* held = nullptr;
    const Carried* shown = nullptr;
    for (const Carried& c : all) {
        if (c.on) held = &c;
        if (c.id == carry_.look) shown = &c;
    }
    if (!held) held = &all.front();
    if (!shown) shown = held;
    if (slot_ == kGloveSlot) glove_details(*shown, *held);
    else weapon_details(*shown, *held);
}

void Interface::loadout_slots() {
    Painter& p = ui_.paint;
    static const char* const names[kSlots] = {"Primary", "Sidearm", "Melee", "Gloves"};
    const auto weapons = weapon_table();
    const Pair worn = gloves(profile.gloves);
    int slot = slot_;
    for (int s = 0; s < kSlots; ++s) {
        const Rect r{40, 128 + 176 * float(s), 232, 160};
        const bool on = s == slot_, hands = s == kGloveSlot;
        const WidgetId id = Ui::id("slot", s);
        const Press press = ui_.press(id, r);
        if (on) ui_.button_face(r, press, {.kind = ButtonKind::kMain, .radius = 24});
        else {
            ui_.focus_ring(r, 24, press.focus);
            p.box(r.moved(0, ui_.calm ? 0 : press.raise * 0.6f), {.fill = mix(kPaper, kPaperHover, press.hover), .radius = 24, .shadow = {10, 24, kInk.with(0.22f + 0.1f * press.hover)}});
        }
        const float y = r.y + press.raise * (on ? 1.f : 0.6f);
        const int w = hands ? 0 : profile.loadout.weapon[s];
        // Its finish is named where the picture cannot show it.
        const int finish = hands ? -1 : profile.finish[w];
        const bool unseen = finish >= 0 && find_weapon(finish_table()[size_t(finish)].weapon) != w;
        std::string what = hands && profile.gloves < 0 ? "Gloves, your Hunter’s own" : unseen ? std::string(names[s]) + ", " + finish_table()[size_t(finish)].name : names[s];
        if (p.measure(what, body(14)) > 192 && !unseen) what = names[s];  // Large text has no room for more.
        const std::string name = hands ? worn.name : weapons[size_t(w)].name;
        ui_.text_within(what, r.x + 20, y + 17, 192, body(14, on ? kInk : kMute));
        ui_.text_within(name, r.x + 20, y + 38, 192, display(24));
        const Look look = hands ? worn.look : weapon_picture(w, profile.finish[w]);
        const Rect fitted = fit(look.picture, {0, 0, 190, 70});
        p.picture(look.picture, {r.right() - 14 - fitted.w, y + 150 - fitted.h, fitted.w, fitted.h}, 1, 0, look.part);
        if (ui_.wants_words(id)) ui_.name(id, std::string(names[s]) + ", " + name), ui_.value(id, on ? "open" : "");
        if (press.clicked) slot = s;
    }
    for (int s = 0; s < kSlots; ++s)
        if (ui_.pressed(Key(int(Key::k1) + s))) slot = s;
    if (ui_.pressed(Key::kPadR1)) slot = (slot + 1) % kSlots;
    if (ui_.pressed(Key::kPadL1)) slot = (slot + kSlots - 1) % kSlots;
    if (slot == slot_) return;

    ui_.cue(Cue::kTab);
    slot_ = slot;
    carry_ = {};
    // On to what is carried there, so that the next key already looks at another.
    for (const Carried& c : carried_in(slot)) {
        if (!c.on) continue;
        ui_.set_focus(c.id);
        if (ui_.focus()) speak(slot_title(), true), ui_.forget_words();  // Then what is carried there says what it is.
        else if (!ui_.wants_words(Ui::id("slot", slot))) speak(slot_title() + ". " + c.name, true);
    }
}

std::string Interface::slot_title() const {
    static const char* const titles[kSlots] = {"Primary weapons", "Sidearms", "Melee weapons", "Gloves"};
    return titles[slot_];
}

void Interface::loadout_list(const std::vector<Carried>& all) {
    Painter& p = ui_.paint;
    // Only categories that hold something get a tab, and a slot with one category needs none.
    std::vector<int> groups{0};
    std::vector<std::string_view> tabs{"All"};
    for (const Carried& c : all)
        if (c.group != groups.back()) groups.push_back(c.group), tabs.push_back(c.category);
    const bool sorted = groups.size() > 2;
    int tab = sorted ? int(std::find(groups.begin(), groups.end(), carry_.group) - groups.begin()) % int(groups.size()) : 0;

    std::vector<const Carried*> cards;
    std::vector<int> of;
    for (const Carried& c : all)
        if (tab == 0 || c.group == groups[size_t(tab)]) cards.push_back(&c), of.push_back(c.group);
    const Shelf shelf(of, sorted && tab == 0);
    const auto place = [&](WidgetId id) { return int(std::find_if(cards.begin(), cards.end(), [&](const Carried* c) { return c->id == id; }) - cards.begin()); };
    const int count = int(cards.size());
    const int held = int(std::find_if(cards.begin(), cards.end(), [](const Carried* c) { return c->on; }) - cards.begin());

    const float top = sorted ? 110 : 56;
    const Rect panel{kList.x, kList.y, kList.w, min(top + kAbove + shelf.height + kBelow + kEdge, kList.h)};
    const Rect window{panel.x + 4, panel.y + top, panel.w - 8, panel.h - top - kEdge};
    const float most = shelf.most(window.h, kAbove, kBelow);
    const auto showing = [&](int card, float from) { return shelf.showing(card, from, window.h, kAbove, kBelow); };
    if (!carry_.open) carry_.open = true, carry_.at = carry_.to = held < count ? showing(held, 0) : 0;
    ui_.paper(panel);
    p.text(slot_title(), panel.x + kInside, panel.y + 18, display(24));
    p.text(std::to_string(count), panel.right() - kInside, panel.y + 23, body(16, kMute).at(Align::kRight));

    if (sorted) {
        const WidgetId id = Ui::id("category");
        ui_.name(id, "Category");
        int next = ui_.choice(id, panel.x + kInside, panel.y + 56, 48, tabs, tab, 15, Align::kLeft, panel.w - 2 * kInside);
        const bool forth = ui_.pressed(Key::kE) || ui_.pressed(Key::kPadR2), back = ui_.pressed(Key::kQ) || ui_.pressed(Key::kPadL2);
        const int tab_count = int(tabs.size());
        if (forth != back) next = (tab + (forth ? 1 : tab_count - 1)) % tab_count, ui_.cue(Cue::kTab);
        if (next != tab) {
            // The next frame draws it. The keys stay on their card if it is still there, or go to the first one.
            const bool on_card = place(ui_.focus()) < count;
            carry_ = {.group = groups[size_t(next)]};
            const Carried* first = nullptr;
            for (const Carried& c : all)
                if ((next == 0 || c.group == groups[size_t(next)]) && (!first || c.id == ui_.focus() || (c.on && first->id != ui_.focus()))) first = &c;
            if (on_card) ui_.set_focus(first->id);
            if (forth != back) speak(std::string(tabs[size_t(next)]), true), ui_.forget_words();
        }
    }

    // Scrolling: the wheel, the bar, the right stick, and along with the keys.
    if (const float wheel = ui_.wheel(panel); wheel != 0) carry_.at = carry_.to = clamp(carry_.at - wheel, 0, most);
    if (const WidgetId focus = ui_.focus(); focus != carry_.focus) {
        if (const int card = place(focus); card < count) carry_.to = showing(card, carry_.to);
        carry_.focus = focus;
    }
    const Rect track{panel.right() - 18, window.y, 18, window.h - 14};
    const float length = max(track.h * window.h / (window.h + most), 60.f), room = track.h - length;
    if (most > 0) {
        const WidgetId id = Ui::id("loadout-scroll");
        const float pulled = ui_.drag(id, track).y;
        if (ui_.dragging(id)) carry_.at = carry_.to = clamp(carry_.at + pulled * most / room, 0, most);
        else if (pulled != 0) carry_.at = carry_.to = clamp(carry_.at + pulled, 0, most);
    }

    p.push_clip(window);
    const float2 from{panel.x + kInside, window.y + kAbove - carry_.at};
    for (const Shelf::Heading& h : shelf.headings) {
        const float y = from.y + h.y, right = panel.right() - 24;
        if (y > window.bottom() || y + 24 < window.y) continue;
        const std::string number = std::to_string(h.count);
        const auto of_it = std::find_if(cards.begin(), cards.end(), [&](const Carried* c) { return c->group == h.group; });
        const float left = from.x + p.text((*of_it)->category, from.x, y + 1, body(15)) + 12, end = right - p.measure(number, body(15)) - 12;
        ui_.rule(left, y + 11, end - left);
        p.text(number, right, y + 1, body(15, kMute).at(Align::kRight));
    }
    WidgetId pointed = 0;
    for (int i = 0; i < count; ++i) {
        const Carried& c = *cards[size_t(i)];
        const Rect r = shelf.cards[size_t(i)].moved(from.x, from.y);
        const Press press = ui_.press(c.id, r, true, true, true);
        if (r.bottom() > window.y - 16 && r.y < window.bottom() + 16) loadout_card(c, r, press);
        if (!ui_.focus() && ui_.pointer_in(window) && ui_.pointer_in(r)) pointed = c.id;
        if (ui_.wants_words(c.id)) {
            ui_.name(c.id, c.name, slot_ == kGloveSlot ? words_about_gloves(c.what) : words_about_weapon(c.what));
            ui_.value(c.id, (c.on ? "chosen, " : "") + place_of(i, count));
        }
        // Left and right go on into the row before or after. Left of the first card are the slots.
        if (press.step) {
            const bool leaves = i + press.step < 0;
            const int to = std::clamp(i + press.step, 0, count - 1);
            ui_.set_focus(leaves ? Ui::id("slot", slot_) : cards[size_t(to)]->id);
            if (leaves || to != i) ui_.cue(Cue::kHover);
        }
        if (press.clicked) {
            ui_.cue(Cue::kPress);
            carry_.look = c.id;
            if (!c.on && slot_ == kGloveSlot) wear_gloves(c.what, profile.gloves >= 0 ? profile.glove_wear : kConditions[0].wear);
            else if (!c.on) profile.loadout.weapon[slot_] = uint8_t(c.what), ask(Request::What::kLoadoutChanged, 1);
        }
    }
    p.pop();
    ui_.focus_first(cards[size_t(held < count ? held : 0)]->id);

    // What is on show follows the keys at once, and the pointer a moment later.
    if (const WidgetId focus = ui_.focus()) carry_.look = place(focus) < count ? focus : 0;
    else if (pointed != carry_.pointed) carry_.pointed = pointed, carry_.since = ui_.now();
    else if (ui_.now() - carry_.since >= (pointed ? kLookAfter : kLookBack)) carry_.look = pointed;

    if (most > 0) {
        const Colour paper = kPaper.with(saturate((most - carry_.at) / 30));
        p.box({panel.x + 12, window.bottom() - 32, panel.w - 32, 32}, {.fill = paper.with(0), .fill_low = paper});
        p.fill({track.x + 4, track.y + room * carry_.at / most, 6, length}, kInk, 3);
    }
    carry_.at = ui_.calm ? carry_.to : carry_.at + (carry_.to - carry_.at) * (1 - exp(-16 * ui_.seconds()));

    std::vector<Hint> hints{{"1 2 3 4", "L1 R1", "Switch slot"}};
    if (sorted) hints.push_back({"Q E", "L2 R2", "Category"});
    hints.push_back({"← ↑ ↓ →", "← ↑ ↓ →", "Look"}), hints.push_back({"Return", "pad-cross", "Choose"});
    if (most > 0) hints.push_back({"Scroll", "Right stick", "See more"});
    hints.push_back({"Esc", "pad-circle", "Back"});
    ui_.hints(40, 842, hints);
}

void Interface::loadout_card(const Carried& c, Rect r, const Press& press) {
    Painter& p = ui_.paint;
    const bool looked = c.id == carry_.look || (!carry_.look && c.on);
    float raise = press.raise * 0.6f;
    if (looked) {
        ui_.button_face(r, press, {.radius = 20});
        raise = press.raise;
    } else {
        ui_.focus_ring(r, 20, press.focus);
        const Rect at = r.moved(0, ui_.calm ? 0 : raise);
        if (c.on) p.box(at, {.fill = kPaper, .radius = 20, .line = 3, .line_colour = kSun});
        else p.fill(at, mix(kWell, kPaperHover, press.hover), 20);
    }
    const float y = r.y + raise;
    p.picture(c.look.picture, fit(c.look.picture, around({r.centre().x, y + 42}, 146, 58)), 1, 0, c.look.part);
    centred(p, c.name, {r.centre().x, y + 80}, 152, display(17));
    if (c.on) {
        const Rect badge{r.right() - 21, y - 9, 28, 28};
        p.box(badge, {.fill = kSun, .radius = 9, .line = 2.5f});
        p.icon("check", around(badge.centre(), 15, 15), kInk);
    }
}

// The panel at the lower right, from its name down to the line that says whether you have it. Returns where its own part starts.
float Interface::loadout_panel(const Carried& shown, const Carried& held, std::string_view about, float inside) {
    Painter& p = ui_.paint;
    const float height = 118 + inside + 26 + 22, x = kDetails + 26, w = kDetailsWide - 52, top = kFloor - height;
    ui_.paper({kDetails, top, kDetailsWide, height});
    const float chip = min(p.measure(shown.sort, body(15)) + 24, w * 0.5f);
    TextStyle name = display(38);
    const float full = p.measure(shown.name, name), line = p.line_height(name);
    name.size *= min((w - chip - 14) / full, 1.f);
    p.text(shown.name, x, top + 22 + (line - p.line_height(name)) * 0.5f, name);
    p.fill({x + w - chip, top + 27, chip, 30}, kWell, 10);
    ui_.text_within(shown.sort, x + w - chip + 12, top + 32, chip - 24, body(15));
    ui_.two_lines(about, x, top + 66, w, 23, body(17, kInk, Font::kBody));

    const float foot = kFloor - 22 - 26;
    const bool hands = slot_ == kGloveSlot;
    if (shown.what == held.what) {
        p.box({x, foot, 26, 26}, {.fill = kSun, .radius = 9, .line = 2.5f});
        p.icon("check", {x + 6, foot + 6, 14, 14}, kInk);
        p.text(hands ? "You wear these" : "In your loadout", x + 35, foot + 3, body(15));
    } else if (hands) {
        ui_.text_within("You wear " + held.name, x, foot + 3, w, body(15));
    } else {
        p.box({x, foot + 2, 8, 22}, {.fill = kSun, .radius = 4, .line = 2});
        ui_.text_within("Your " + held.name, x + 17, foot + 3, w - 17, body(15));
    }
    return top + 118;
}

void Interface::weapon_details(const Carried& shown, const Carried& held) {
    Painter& p = ui_.paint;
    const Weapon& w = weapon_table()[size_t(shown.what)];
    const int finish = profile.finish[shown.what];
    if (finish >= 0 && find_weapon(finish_table()[size_t(finish)].weapon) != shown.what) bench_ = {.waited = bench_.waited}, live_weapon(shown.what, finish, profile.wear[shown.what], kView, 400, 430, 436);
    else showcase(shown.look, kView, 400, 430);

    const WeaponCard &card = weapon_card(shown.what), &yours = weapon_card(held.what);
    constexpr float kStep = 30;
    const float x = kDetails + 26, y = loadout_panel(shown, held, card.about, 16 + 5 * kStep + 12);
    ui_.rule(x, y, kDetailsWide - 52);

    float facts = 0;                              // How wide the numbers on the right are.
    char rounds[16], reload[16];
    std::snprintf(rounds, sizeof rounds, "%d", w.magazine);
    std::snprintf(reload, sizeof reload, "%.1f s", double(w.one_at_a_time ? w.reload_empty + w.reload_start + w.reload * float(w.magazine - 1) : w.reload));
    const std::pair<const char*, const char*> numbers[] = {{rounds, "Rounds"}, {reload, "Reload"}, {"No limit", "Spare ammo"}};
    if (w.magazine) {
        for (auto [number, what] : numbers) facts = max(facts, max(p.measure(number, display(26)), p.measure(what, body(14))));
        facts = max(facts, 98.f) + 20;
        const float left = x + kDetailsWide - 52 - facts;
        p.fill({left, y + 16, 2, 5 * kStep - 4}, kLine);
        for (int i = 0; i < 3; ++i) {
            p.text(numbers[i].first, left + 20, y + 13 + 51 * float(i), display(26));
            p.text(numbers[i].second, left + 20, y + 40 + 51 * float(i), body(14, kMute));
        }
        facts += 24;
    }
    const std::pair<const char*, float WeaponCard::*> bars[] = {{"Damage", &WeaponCard::damage}, {"Range", &WeaponCard::range}, {"Fire rate", &WeaponCard::rate}, {"Control", &WeaponCard::control}, {"Speed", &WeaponCard::speed}};
    float label = 0;
    for (const auto& bar : bars) label = max(label, p.measure(bar.first, body(15)) + 12);
    const float left = x + label, wide = kDetailsWide - 52 - label - facts;
    for (int i = 0; i < 5; ++i) {
        const float at = y + 16 + kStep * float(i);
        p.text(bars[i].first, x, at, body(15));
        p.fill({left, at + 3, wide, 14}, kChoice, 7);
        p.fill({left, at + 3, max(wide * ui_.glide(Ui::id("bar", i), card.*bars[i].second, 0.25f, 0.25f), 14.f), 14}, kInk, 7);
        if (shown.what != held.what) p.box({left + clamp(wide * (yours.*bars[i].second) - 4, 0, wide - 8), at - 1, 8, 22}, {.fill = kSun, .radius = 4, .line = 2});  // Where yours is.
    }
}

// One pair, worn with every weapon.
void Interface::glove_details(const Carried& shown, const Carried& held) {
    Painter& p = ui_.paint;
    const Pair g = gloves(shown.what);
    showcase(g.look, kView, 400, 400);
    const bool worn = shown.what >= 0 && shown.what == held.what;
    const float x = kDetails + 26, y = loadout_panel(shown, held, g.about, g.sort.empty() ? 0.f : 30.f);
    if (g.sort.empty()) return;
    std::string sort = g.sort;
    sort[0] = char(std::toupper(static_cast<unsigned char>(sort[0])));
    p.text(sort, x, y, body(15, kMute));
    if (worn) p.text(condition_name(profile.glove_wear), x + kDetailsWide - 52, y, body(15, kMute).at(Align::kRight));
}

std::string Interface::words_about_gloves(int pair) const {
    const Pair g = gloves(pair);
    std::string out = g.cut + ". " + g.about;
    if (pair >= 0 && pair == profile.gloves) add_words(out, std::string("Condition: ") + condition_name(profile.glove_wear), " ");
    return out;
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
