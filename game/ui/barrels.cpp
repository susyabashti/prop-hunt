// Opening a barrel: which one, what is in it, and what the player keeps. What can be in there is in progress/barrels.h, and how
// it gets in there in progress/opening.cpp.
#include <algorithm>
#include <cmath>
#include <iterator>

#include "progress/barrels.h"
#include "ui/interface.h"
#include "ui/owned.h"
#include "ui/spoken.h"

namespace ph {

using namespace theme;

namespace {

constexpr float kPopping = 0.32f;                 // And a prize to land.
constexpr float kPrizeApart = 400;
constexpr Rect kInside{120, 456, 1200, 300};      // What is in the barrel that the player looks at.

TextStyle outlined(float size, Colour c) {
    TextStyle t = display(size, c);
    t.outline = size * 0.08f, t.drop = size * 0.08f;
    return t;
}

const BarrelKind& kind_at(int barrel) { return barrel_kinds()[size_t(barrel)]; }
NameColour colour_of(const Item& item) { return colour_of(rarity_of(item.weapon, item.look)); }

}  // namespace

// --- Which one ---

// What waits comes first: something to choose from already, and then the skin of a weapon level.
void Interface::open_box() {
    box_ = {};
    if (!progress.offer.empty()) return box_.barrel = find_barrel(progress.offer[0].from), make_ready();
    if (!progress.surprises.empty()) return take_surprise();
    // The one from last time, or else the first that is not complete.
    const auto good = [&](int b) { return progress.can_open(kind_at(b).id); };
    const int count = int(barrel_kinds().size());
    if (looked_at_ >= 0 && good(looked_at_)) return;
    for (const bool complete : {false, true})
        for (int b = 0; b < count; ++b)
            if (good(b) && (complete || !progress.collected(kind_at(b).id).all())) return void(looked_at_ = b);
}

void Interface::take_surprise() {
    box_.surprise = progress.surprises.front();
    if (menu_.account.ours()) return box_.asked = 0, order("surprise");  // Our servers roll the dice.
    progress.open_surprise(chance ? chance() : 1);
    order("surprise");
}

std::vector<std::string> Interface::carried() const {
    std::vector<std::string> weapons;
    for (const int weapon : profile.loadout.weapon) weapons.push_back(weapon_table()[size_t(weapon)].id);
    return weapons;
}

void Interface::take_barrel(int barrel) {
    const std::vector<std::string> weapons = carried();
    std::string words = "open " + kind_at(barrel).id;
    for (const std::string& weapon : weapons) words += " " + weapon;
    box_ = {.barrel = barrel};
    age_ = 0;
    ui_.forget_focus();
    ui_.cue(Cue::kPress);
    if (menu_.account.ours()) return box_.asked = 0, order(words);
    progress.open_barrel(kind_at(barrel).id, weapons, chance ? chance() : 1);
    order(words);
    make_ready();
    speak(words_for_barrel(), true);
}

// A Hunter in it is brought out from behind the stage while the barrel is still closed.
void Interface::make_ready() {
    for (const Item& i : progress.offer)
        if (i.weapon == kHunterFound) box_.comes = hunter_with(i.look), picker_ = {.hunter = std::max(box_.comes, 0)};
}

int Interface::hunter_with(std::string_view id) const {
    for (size_t h = 0; h < hunter_kinds.size(); ++h)
        if (hunter_kinds[h].id == id) return int(h);
    return -1;
}

std::string Interface::title_of(const Item& item) const {
    if (item.weapon != kHunterFound) return item_name(item) + " | " + look_name(item);
    const int h = hunter_with(item.look);
    return "Hunter | " + (h < 0 ? item.look : hunter_kinds[size_t(h)].name);
}

// A weapon in its skin, a pair of gloves, or a Hunter who stands behind `shelf`.
void Interface::item_picture(const Item& item, Rect room, float shelf) {
    if (item.weapon == kHunterFound) {
        const int h = hunter_with(item.look);
        const Cutout who = hunter_bust(h);
        const float high = shelf - room.y;
        if (who.picture != kNoPicture) return ui_.paint.picture(who.picture, {room.centre().x - high * who.shape * 0.5f, room.y, high * who.shape, high}, 1, 0, who.part);
        return hunter_face(h, around(room.centre(), min(room.w, room.h * 1.15f), min(room.h, room.w / 1.15f)), room.h * 0.14f);
    }
    const int weapon = item.weapon.empty() ? -1 : find_weapon(item.weapon.c_str());
    const Cutout look = item.weapon.empty() ? Cutout(glove_picture(find_glove(item.look), profile.hunter)) : weapon < 0 ? Cutout() : weapon_look(weapon, find_finish(item.weapon, item.look));
    if (look.picture != kNoPicture) ui_.paint.picture(look.picture, fit(look, room), 1, 0, look.part);
}

// "7 of 13". A mixed barrel holds what is in the others.
std::string Interface::words_about_found(int barrel) const {
    if (kind_at(barrel).mixed) return "Your weapons";
    const Progress::Collected c = progress.collected(kind_at(barrel).id);
    return std::to_string(c.has) + " of " + std::to_string(c.of);
}

// All that can be in it, the usual things first.
std::vector<Item> Interface::inside(int barrel) const {
    std::vector<Item> all;
    const std::vector<std::string> weapons = carried();
    for (const Prize& s : prizes()) {
        bool in = s.barrel == kind_at(barrel).id;
        if (kind_at(barrel).mixed && find_barrel(s.barrel) >= 0 && kind_at(find_barrel(s.barrel)).open)
            in = std::find(weapons.begin(), weapons.end(), s.weapon) != weapons.end();
        if (in) all.push_back({.weapon = std::string(s.weapon), .look = std::string(s.look)});
    }
    std::stable_sort(all.begin(), all.end(), [](const Item& a, const Item& b) { return rarity_of(a.weapon, a.look) < rarity_of(b.weapon, b.look); });
    return all;
}

void Interface::choose_barrel() {
    Painter& p = ui_.paint;
    if (ui_.icon_button(Ui::id("back"), {40, 38, 52, 52}, "arrow-left", "Back") || ui_.back()) then_ = [this] { back(); };
    p.text("Pick a barrel", 720, 44, outlined(56, kPaper).at(Align::kCentre));
    if (const int waiting = progress.barrels_waiting(); waiting > 1) p.text(std::to_string(waiting) + " to open", 1400, 56, Ui::on_scene(20).at(Align::kRight));

    std::vector<int> all;
    for (size_t b = 0; b < barrel_kinds().size(); ++b)
        if (barrel_kinds()[b].open) all.push_back(int(b));
    if (std::find(all.begin(), all.end(), looked_at_) == all.end()) looked_at_ = all[0];
    const float apart = min(1260.f / float(all.size()), 252.f), size = min(apart - 22, 224.f);
    float x = 720 - apart * float(all.size() - 1) * 0.5f;
    int opened = -1;
    for (const int b : all) {
        const BarrelKind& kind = kind_at(b);
        const bool can = progress.can_open(kind.id), mine = b == looked_at_;
        const WidgetId id = Ui::id("pick", b);
        const Rect room{x - apart * 0.5f + 4, 128, apart - 8, 318};
        const Press press = ui_.press(id, room);
        if (mine) ui_.focus_first(id);
        ui_.focus_ring(room, 30, press.focus);
        if (mine) p.fill(room, rgb(kind.colour).with(ui_.solid ? 1.f : 0.9f), 30), p.box(room, {.fill = kNone, .radius = 30, .line = 4, .line_colour = kPaper.with(0.9f)});
        p.push_opacity(can ? 1 : 0.45f);
        const float large = size * (1 + (ui_.calm ? 0 : 0.05f * max(press.hover, mine ? 1.f : 0.f)) - 0.04f * saturate(press.down));
        const Cutout look = barrel_look(b);
        p.picture(look.picture, around({x, 140 + size * 0.5f}, large, large), 1, 0, look.part);
        p.text(kind.name, x, 372, ui_.fitted(kind.name, apart - 28, display(25, kPaper)).at(Align::kCentre));
        const std::string found = words_about_found(b);
        p.text(found, x, 408, ui_.fitted(found, apart - 28, body(17, kPaper)).at(Align::kCentre));
        if (!kind.mixed && progress.collected(kind.id).all()) tick({x + size * 0.5f - 12, 156});
        p.pop();
        if (ui_.wants_words(id)) ui_.name(id, kind.name, kind.line + ". " + (can ? "" : "Only for reaching a level")), ui_.value(id, found), ui_.kind(id, "button");
        // The keys look at one by going to it, and then open it there. With the pointer only the button opens one: nobody does it by mistake.
        if (press.focused && id != box_.focus && !mine) ui_.cue(Cue::kTab), looked_at_ = b;
        if (press.clicked && mine && can && press.focused) opened = b;
        else if (press.clicked && !mine) ui_.cue(Cue::kTab), looked_at_ = b;
        x += apart;
    }
    box_.focus = ui_.focus();
    show_inside(looked_at_);

    const BarrelKind& kind = kind_at(looked_at_);
    if (const WidgetId id = Ui::id("open-it"); progress.can_open(kind.id)) {
        ui_.main_action(id);
        const std::string label = "Open " + kind.name;
        if (ui_.button(id, {530, 784, 380, 76}, label, {.kind = ButtonKind::kMain, .text = 32})) opened = looked_at_;
    } else {
        p.text("Only for reaching a level", 720, 808, Ui::title(23).at(Align::kCentre));
    }
    if (opened >= 0) then_ = [this, opened] { menu_.account.away() ? open(Dialog::kAway) : take_barrel(opened); };
}

// What can be in it, what the player has of that, and how likely each rarity is.
void Interface::show_inside(int barrel) {
    Painter& p = ui_.paint;
    const BarrelKind& kind = kind_at(barrel);
    ui_.smoke(kInside, 30, 0.78f);
    const float left = kInside.x + 32, wide = 280;
    ui_.text_within(kind.name, left, kInside.y + 26, wide, display(30, kPaper));
    ui_.two_lines(kind.line, left, kInside.y + 72, wide, 25, body(18, kSun));
    TextStyle about = body(17, kPaper, Font::kBody);
    while (p.lines(kind.about, wide, about).size() * 23 > 115 && about.size > 12) about.size -= 0.5f;
    p.paragraph(kind.about, left, kInside.y + 132, wide, 23, about);

    // As large as they can be in the space there is, however many there will be.
    const std::vector<Item> all = inside(barrel);
    const Rect room{kInside.x + 344, kInside.y + 22, kInside.w - 344 - 26, 206};
    const int rows = all.size() <= 14 ? 2 : all.size() <= 27 ? 3 : 4, across = max((int(all.size()) + rows - 1) / rows, 5);
    const float gap = 10, w = min((room.w + gap) / float(across) - gap, 150.f), h = (room.h + gap) / float(rows) - gap;
    const Item* pointed = nullptr;
    for (size_t i = 0; i < all.size(); ++i) {
        const Item& item = all[i];
        const Rect r{room.x + (w + gap) * float(int(i) % across), room.y + (h + gap) * float(int(i) / across), w, h};
        const bool has = progress.has(item.weapon, item.look);
        const WidgetId id = Ui::id("inside", int(i));
        const Press press = ui_.press(id, r);
        ui_.focus_ring(r, 16, press.focus);
        p.fill(r, kPaper, 16);
        p.push_clip({r.x, r.bottom() - 9, r.w, 10});
        p.fill(r, on_scene(colour_of(item)), 16);
        p.pop();
        item_picture(item, {r.x + 10, r.y + 8, r.w - 20, r.h - 26}, r.bottom() - 9);
        if (has) tick({r.right() - 8, r.y + 8});
        if (press.hover > 0.5f || press.focused) pointed = &item;
        if (ui_.wants_words(id)) ui_.name(id, title_of(item), rarity_name(rarity_of(item.weapon, item.look))), ui_.value(id, has ? "yours" : ""), ui_.kind(id, "");
    }

    // The chances, or what the pointer is on.
    const float y = kInside.bottom() - 47;
    if (pointed) {
        const std::string name = title_of(*pointed);
        p.text(name, room.x, y, ui_.fitted(name, room.w, display(22, on_scene(colour_of(*pointed)))));
        return;
    }
    TextStyle t = body(17, kPaper);
    const auto chances = progress.chances(kind.id, carried());
    const auto chance_words = [&](Rarity r) {
        char number[16];
        const double c = 100 * double(chances[size_t(r)]);
        std::snprintf(number, sizeof number, c < 0.95 ? "%.1f%%" : "%.0f%%", c);
        return std::string(rarity_name(r)) + " " + number;
    };
    const auto width = [&] { float all_of_them = 0; for (int r = 0; r < int(Rarity::kCount); ++r) if (chances[size_t(r)] > 0) all_of_them += p.measure(chance_words(Rarity(r)), t) + 20 + 22; return all_of_them - 22; };
    while (width() > room.w && t.size > 11) t.size -= 0.5f;
    float at = room.x;
    for (int r = 0; r < int(Rarity::kCount); ++r) {
        if (chances[size_t(r)] <= 0) continue;
        const float middle = y + p.line_height(t) * 0.5f;
        p.fill(around({at + 6, middle}, 12, 12), on_scene(ph::colour_of(Rarity(r))), 6);
        at = p.text(chance_words(Rarity(r)), at + 20, y, t.in(on_scene(ph::colour_of(Rarity(r))))) + at + 42;
    }
}

// Our servers decide what is in it. That takes a moment, and sometimes they do not answer.
void Interface::wait_for_barrel() {
    box_.asked += ui_.seconds();
    if (ui_.icon_button(Ui::id("back"), {40, 38, 52, 52}, "arrow-left", "Back") || ui_.back()) then_ = [this] { back(); };
    closed_barrel(Ui::id("barrel-waits"), {540, 250, 360, 360}, 0, barrel_look(box_.barrel));
    ui_.name(Ui::id("barrel-waits"), "One moment");
    if (box_.asked > 0.6f) ui_.spinner({720, 690}, 22, 8, 46);
    if (ui_.asleep || box_.asked < 0.1f || menu_.account.ordering) return;
    if (!progress.offer.empty()) {
        box_ = {.barrel = box_.barrel, .surprise = box_.surprise};
        make_ready();
        return ui_.forget_focus();
    }
    then_ = [this] {
        back();
        if (menu_.account.away()) open(Dialog::kAway);
        else notify("The barrel stays closed for now. Try again in a minute");
    };
}

// From one barrel straight to the next, as if it were another screen.
void Interface::next_box() {
    open_box();
    age_ = 0;
    ui_.forget_focus();
}

void Interface::show_barrel(int popped, int keep) {
    box_ = {.barrel = progress.offer.empty() ? -1 : find_barrel(progress.offer[0].from)};
    make_ready();
    for (int i = 0; i < popped && i < int(box_.age.size()); ++i) box_.age[size_t(i)] = 10;
    if (keep >= 0) keep_prize(keep), box_.kept_age = 10;
}

// --- What is in it ---

void Interface::pop_barrel(int which) {
    float& age = box_.age[size_t(which)];
    if (age >= 0) return;
    age = 0;
    ui_.cue(Cue::kPop);
    if (progress.offer.size() == 1) return keep_prize(0);  // There is nothing to choose.
    if (settings.read_aloud) speak(words_about(progress.offer[size_t(which)]), true);
}

void Interface::keep_prize(int which) {
    const size_t before = progress.finished.size();
    const std::optional<Item> kept = progress.keep(which, menu_.today);
    if (!kept) return;
    order("keep " + std::to_string(which));
    ui_.forget_focus();
    bench_ = {};
    box_.complete = progress.finished.size() > before;
    box_.kept = kept;
    box_.kept_age = 0;
    std::string words = words_about(*kept) + ". " + (kept->weapon == kHunterFound ? "A new Hunter for you" : "It is yours");
    if (box_.complete && box_.barrel >= 0) add_words(words, kind_at(box_.barrel).name + " is complete, and its badge is yours");
    speak(words, true);
}

std::string Interface::words_about(const Item& item) const {
    std::string out = title_of(item);
    if (const size_t bar = out.find(" | "); bar != std::string::npos) out.replace(bar, 3, ", ");
    if (item.weapon != kHunterFound) out += std::string(", ") + condition_name(item.wear);
    if (const Rarity r = rarity_of(item.weapon, item.look); r < Rarity::kCount) out += std::string(", ") + rarity_name(r);
    return out;
}

std::string Interface::words_for_barrel() const {
    if (box_.asked >= 0) return "One moment";
    if (box_.kept) return title_of(*box_.kept) + " is yours";
    if (progress.offer.size() == 1) return "A skin for your " + item_name(progress.offer[0]) + " is in it. Pop it";
    if (!progress.offer.empty()) return "Three smaller barrels are in it. Pop them, and keep one";
    return "Pick a barrel. " + count_of(progress.barrels_waiting(), "barrel waits", "barrels wait");
}

void Interface::put_on(int weapon, int look, float wear) {
    if (weapon < 0) profile.gloves = look, profile.glove_wear = wear;
    else carry(weapon), profile.finish[weapon] = look, profile.wear[weapon] = wear;
    ask(Request::What::kLoadoutChanged, weapon < 0 ? 3 : 2);
}

// Puts it on, and shows it where everything else is that the player has on.
void Interface::wear(const Item& item) {
    const int weapon = item.weapon.empty() ? -1 : find_weapon(item.weapon.c_str());
    put_on(weapon, item.weapon.empty() ? find_glove(item.look) : find_finish(item.weapon, item.look), item.wear);
    const int slot = weapon < 0 ? kGloveSlot : slot_;
    const std::vector<Screen> trail = trail_;
    show_loadout({.slot = slot});
    trail_ = trail;
}

// Pieces of a barrel and paper fly out of it, and fall.
void Interface::flying_pieces(float2 from, float age, int which) {
    constexpr Colour kPlanks[] = {rgb(0xc97b38), rgb(0xa85c26), rgb(0x7a3f1a), rgb(0x22877c)};
    constexpr int kPieces = 42, kOfWood = 22;
    if (ui_.calm) return;
    Painter& p = ui_.paint;
    for (int i = 0; i < kPieces; ++i) {
        uint32_t dice = 0;
        const auto roll = [&] { return scatter(uint32_t(which * kPieces + i), dice++); };
        const float life = 1.5f + 0.7f * roll(), way = 2 * kPi * roll(), fast = 200 + 620 * roll(), slowed = (1 - exp(-0.8f * age)) / 0.8f;
        const float turned = way * 3 + (roll() - 0.5f) * 16 * age;
        if (age >= life) continue;
        const float2 at{from.x + cos(way) * fast * slowed, from.y + (sin(way) * fast - 420) * age + 750 * age * age};
        p.push_opacity(min((life - age) * 4, 1.f));
        p.push_turn(at, degrees(turned));
        if (i < kOfWood) p.box(around(at, 2 * (26 + 42 * roll()) + 6, 22), {.fill = kPlanks[size_t(roll() * 3.99f)], .radius = 2, .line = 3, .smooth = true});
        else p.box(around(at, 18, max(12 * std::fabs(cos(age * 9 + turned)), 1.f)), {.fill = kConfetti[size_t(roll() * 4.99f)], .smooth = true});
        p.pop();
        p.pop();
    }
}

// Now and then something in there moves. True when it is popped.
bool Interface::closed_barrel(WidgetId id, Rect r, float later, const Cutout& look) {
    Painter& p = ui_.paint;
    const Press press = ui_.press(id, r);
    ui_.focus_ring(r.grown(-4), 40, press.focus);
    const float beat = std::fmod(box_.clock + later, 2.6f) / 2.6f;
    float lean = 0, hop = 0;
    if (!ui_.calm && beat > 0.72f) {
        const auto between = [&](float from, float to, float a, float b) { const float t = saturate((beat - from) / (to - from)); return mix(a, b, t * t * (3 - 2 * t)); };
        lean = beat < 0.78f ? between(0.72f, 0.78f, 0, -4) : beat < 0.84f ? between(0.78f, 0.84f, -4, 4) : beat < 0.9f ? between(0.84f, 0.9f, 4, -2) : between(0.9f, 1, -2, 0);
        hop = beat < 0.84f ? between(0.78f, 0.84f, 0, -8) : between(0.84f, 0.9f, -8, 0);
    }
    p.push_turn(r.centre(), lean, 1 + 0.03f * press.hover - 0.05f * saturate(press.down));
    p.picture(look.picture, r.moved(0, hop), 1, 0, look.part);
    p.pop();
    ui_.kind(id, "button");
    return press.clicked;
}

void Interface::barrel() {
    box_.clock += ui_.seconds();
    if (box_.asked >= 0) return wait_for_barrel();
    if (box_.kept) return box_.kept->weapon == kHunterFound && hunter_with(box_.kept->look) >= 0 ? new_hunter() : kept_prize(*box_.kept);
    if (!progress.offer.empty()) return offered();
    if (progress.barrels_waiting() > 0) return choose_barrel();
    if (!ui_.asleep) then_ = [this] { back(); };  // Nothing in there. That takes a damaged save.
}

void Interface::offered() {
    Painter& p = ui_.paint;
    const float seconds = ui_.seconds();
    const int count = min(int(progress.offer.size()), int(box_.age.size()));
    if (ui_.icon_button(Ui::id("back"), {40, 38, 52, 52}, "arrow-left", "Back") || ui_.back()) then_ = [this] { back(); };  // What was in it waits.

    bool open = true;
    for (int i = 0; i < count; ++i) open = open && box_.age[size_t(i)] >= kPopping;
    const std::string title = open ? "Keep one" : count > 1 ? "Pop them" : "A skin for your " + item_name(progress.offer[0]);
    p.text(title, 720, 60, ui_.fitted(title, 1100, outlined(62, kPaper)).at(Align::kCentre));
    const Cutout closed = barrel_look(box_.barrel);

    // Space pops them all, one after the other.
    if (!open && (ui_.pressed(Key::kSpace) || ui_.pressed(Key::kPadTop)) && box_.all < 0) box_.all = 0;
    if (box_.all >= 0) {
        box_.all += seconds;
        int turn = 0;
        for (int i = 0; i < count; ++i)
            if (box_.age[size_t(i)] < 0 && box_.all >= 0.22f * float(turn++)) {
                then_ = [this, i] { pop_barrel(i), box_.all = 0; };
                break;
            }
    }

    TextStyle names = display(28);                // As large as the longest of them allows, so that they all match.
    for (const Item& item : progress.offer) names.size = min(names.size, ui_.fitted(title_of(item), 300, display(28)).size);
    int popped = -1, taken = -1;
    const float first = 720 - kPrizeApart * float(count - 1) * 0.5f;
    for (int i = 0; i < count; ++i) {
        const float middle = first + kPrizeApart * float(i);
        const Item& item = progress.offer[size_t(i)];
        const WidgetId id = Ui::id("barrel", i);
        float& age = box_.age[size_t(i)];
        if (age < 0) {
            if (closed_barrel(id, {middle - 180, 210, 360, 360}, 0.7f * float(i), closed)) popped = i;
            ui_.name(id, count > 1 ? "Barrel " + std::to_string(i + 1) : "The barrel");
            continue;
        }
        const Press press = ui_.press(id, {middle - 170, 210, 340, 420}, true, open);
        const float up = open && !ui_.calm ? -10 * press.hover + 5 * max(press.down, 0.f) : 0;
        const float t = age / kPopping, land = ui_.calm || t >= 1 ? 1 : t < 0.6f ? mix(0.86f, 1.07f, ease_out(t / 0.6f)) : mix(1.07f, 1.f, (t - 0.6f) / 0.4f);
        const Rect r{middle - 170, 210 + up, 340, 420};
        const Rarity rarity = rarity_of(item.weapon, item.look);
        p.push_turn(r.centre(), 0, land);
        ui_.focus_ring(r, 32, press.focus);
        const float shelf = r.y + 272;
        p.box(r, {.fill = kPaper, .radius = 32, .shadow = {14, 30, kInk.with(0.4f)}});
        p.push_clip({r.x, r.y, r.w, shelf - r.y});
        p.box(r, {.fill = kPaper, .fill_low = rgb(0xdcc39a), .radius = 32});
        p.pop();
        item_picture(item, item.weapon == kHunterFound ? Rect{r.x + 22, r.y + 14, 296, 250} : around({middle, r.y + 140}, 296, 200), shelf);
        p.fill({r.x, shelf, r.w, 10}, on_scene(ph::colour_of(rarity)));
        p.text(title_of(item), middle, r.y + 306, names.in(on_paper(ph::colour_of(rarity))).at(Align::kCentre));
        if (item.weapon != kHunterFound) p.text(condition_name(item.wear), middle, r.y + 344, body(18).at(Align::kCentre));
        rarity_marks(rarity, middle, r.y + 378, Align::kCentre);
        p.pop();
        if (ui_.wants_words(id)) ui_.name(id, open ? "Keep " + words_about(item) : words_about(item)), ui_.kind(id, "button");
        if (press.clicked && open) taken = i;
    }
    p.lie_over();
    for (int i = 0; i < count; ++i)
        if (box_.age[size_t(i)] >= 0) flying_pieces({first + kPrizeApart * float(i), 420}, box_.age[size_t(i)], i), box_.age[size_t(i)] += seconds;
    ui_.focus_first(Ui::id("barrel", 0));
    if (popped >= 0) then_ = [this, popped] { pop_barrel(popped); };
    if (taken >= 0) then_ = [this, taken] { ui_.cue(Cue::kOn), keep_prize(taken); };
}

// --- What the player kept ---

// How far they are with the barrel it came out of. Everything in it brings a badge.
void Interface::about_barrel(float2 at, Align align) {
    if (box_.barrel < 0 || kind_at(box_.barrel).mixed || box_.complete) return;
    const std::string words = kind_at(box_.barrel).name + ", " + words_about_found(box_.barrel);
    ui_.paint.text(words, at.x, at.y, Ui::on_scene(19).at(align));
}
void Interface::barrel_done(float2 middle) {
    if (!box_.complete || box_.barrel < 0) return;
    Painter& p = ui_.paint;
    const float t = ui_.calm ? 1 : saturate((box_.kept_age - 0.5f) / 0.45f);
    if (t <= 0) return;
    p.push_opacity(min(t * 2, 1.f));
    badge_picture(earned_badge(barrel_badge(box_.barrel)), around(middle, 200, 200).grown(ui_.calm ? 0 : 30 * (1 - spring_out(t))));
    const std::string name = kind_at(box_.barrel).name + " is complete";
    p.text(name, middle.x, middle.y + 104, ui_.fitted(name, 300, Ui::title(23)).at(Align::kCentre));
    p.text("Its badge is yours", middle.x, middle.y + 136, Ui::on_scene(18).at(Align::kCentre));
    p.pop();
}

// A weapon is drawn live, so it is seen as it really is, wear and all.
void Interface::kept_prize(const Item& item) {
    Painter& p = ui_.paint;
    box_.kept_age += ui_.seconds();
    constexpr Rect kRoom{290, 80, 860, 480};
    const int weapon = item.weapon.empty() ? -1 : find_weapon(item.weapon.c_str());
    if (weapon >= 0) {
        turn_weapon(kRoom);
        live_weapon(weapon, find_finish(item.weapon, item.look), item.wear, kRoom, 560, 640, 560);
    } else {
        showcase(glove_picture(find_glove(item.look), profile.hunter), {390, 100, 660, 440}, 560, 520);
    }
    const std::string name = title_of(item);
    p.text(name, 720, 602, ui_.fitted(name, box_.complete ? 800 : 1100, Ui::title(50, on_scene(colour_of(item)))).at(Align::kCentre));
    p.text(wear_text(item.wear), 720, 660, Ui::title(23).at(Align::kCentre));
    rarity_marks(rarity_of(item.weapon, item.look), 720, 702, Align::kCentre, true);
    about_barrel({720, 732}, Align::kCentre);
    barrel_done({1262, 640});

    const bool more = progress.waiting() > 0;
    const auto on = [this, more] { more ? next_box() : back(); };
    const WidgetId id = Ui::id("wear-it");
    ui_.focus_first(id);
    ui_.main_action(id);
    if (ui_.button(Ui::id("keep"), {482, 787, 170, 70}, more ? "Next" : "Keep", {.text = 26})) then_ = on;
    if (ui_.back()) then_ = [this] { back(); };
    if (ui_.button(id, {672, 784, 270, 76}, "Wear it", {.kind = ButtonKind::kMain, .icon = "check", .text = 34})) then_ = [this, item] { wear(item); };
    if (box_.surprise.empty()) return;
    p.lie_over();
    flying_pieces({720, 390}, box_.kept_age, 0);
}

// They stand there themselves, drawn live.
void Interface::new_hunter() {
    Painter& p = ui_.paint;
    constexpr float kMiddle = 704;                // Where picker_view() puts them.
    const int who = hunter_with(box_.kept->look);
    const HunterKind& h = hunter_kinds[size_t(who)];
    turn_hunter({kMiddle - 324, 100, 520, 800});
    if (hunter_shown < 0) hunter_face(who, around({kMiddle, 460}, 420, 360), 40);  // It cannot be drawn live.

    constexpr float kLeft = 930, kWide = 450;
    p.push_opacity(ui_.calm ? 1 : saturate(box_.kept_age * 3 - 0.6f));
    p.text(h.name, kLeft, 330, ui_.fitted(h.name, kWide, Ui::title(58, on_scene(colour_of_hunter(h)))));
    rarity_marks(h.rarity, kLeft, 415, Align::kLeft, true);
    about_barrel({kLeft, 440}, Align::kLeft);
    barrel_done({1060, 150});
    const WidgetId id = Ui::id("play-as");
    ui_.focus_first(id);
    ui_.main_action(id);
    const bool more = progress.waiting() > 0;
    const auto on = [this, more] { more ? next_box() : back(); };
    if (ui_.button(id, {kLeft, 490, 300, 76}, "Play as them", {.kind = ButtonKind::kMain, .icon = "check", .text = 32})) {
        profile.hunter = h.id;
        ask(Request::What::kLoadoutChanged, 4);
        then_ = on;
    }
    if (ui_.button(Ui::id("keep"), {kLeft, 590, 300, 64}, "Not now", {.text = 26})) then_ = on;
    if (ui_.back()) then_ = [this] { back(); };
    p.pop();
    p.lie_over();
    flying_pieces({kMiddle, 620}, box_.kept_age, 0);
    box_.kept_age += ui_.seconds();
}

}  // namespace ph
