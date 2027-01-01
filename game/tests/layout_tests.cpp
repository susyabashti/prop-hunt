// Looks for things that run into each other on every screen: words across the edge of a panel, below a button, beside
// other words with no room between, cut off, or outside the window. At every text size, in small and large windows, with
// a keyboard and with a controller. Run with: ctest --test-dir build -R layout
//
// A new screen is checked as soon as it is in SampleMatch::scenes(). What it finds is named by its words, as in
//   settings-accessibility, text size 2, 1440 x 900: "Team colors" is below something at 382, 398
#include <algorithm>
#include <cmath>
#include <fstream>
#include <functional>
#include <iterator>
#include <map>
#include <set>

#include "check.h"
#include "progress/barrels.h"
#include "ui/credits.h"
#include "ui/interface.h"
#include "ui/owned.h"
#include "ui/sample_match.h"

using namespace ph;

namespace {

std::vector<char> atlas_bytes;
Atlas atlas;
std::vector<HunterKind> hunter_kinds;
std::vector<Credit> credits;
constexpr float kFrame = 1 / 60.f;
const std::string kAnyBarrel(kFromLevel);

struct Game {
    Interface ui{atlas};
    SampleMatch match{ui.profile};
    LayoutNotes notes;
    float2 pixels = {1440, 900};
    std::function<void(MenuState&, HudState&)> change;       // Something the pretend match never gets to.

    Game() { ui.hunter_kinds = hunter_kinds, ui.credits = credits, ui.take_notes(&notes), ui.progress.everything = true; }
    void run(float seconds = 0.4f) {
        for (int i = 0; i < int(std::ceil(seconds / kFrame)); ++i) {
            match.update(kFrame, {});
            draw();
            for (const Request& r : ui.take_requests()) match.answer(r, ui);
        }
    }
    void draw() {
        menu = match.menu(), hud = match.hud();
        if (change) change(menu, hud);
        ui.update(kFrame, pixels, menu, hud);
    }
    void press(Key k) {
        ui.handle({.what = InputEvent::What::kPress, .key = k});
        ui.handle({.what = InputEvent::What::kRelease, .key = k});
        run();
    }
    // A click on something, found by what is written on it.
    void click(std::string_view words) {
        run(kFrame);
        const auto at = std::find_if(notes.words.begin(), notes.words.end(), [&](const LayoutNotes::Words& w) { return !w.icon && w.text == words; });
        CHECK(at != notes.words.end(), "nothing says %.*s", int(words.size()), words.data());
        if (at == notes.words.end()) return;
        ui.handle({.what = InputEvent::What::kPointer, .at = {(at->box.x + at->box.z) * 0.5f, (at->box.y + at->box.w) * 0.5f}});
        run(kFrame);
        press(Key::kMouseLeft);
        ui.handle({.what = InputEvent::What::kPointer, .at = {-5, -5}});
        run();
    }
    MenuState menu;
    HudState hud;
};

// --- What counts as running into something ---

// In points of the 1440 x 900 screen.
constexpr float kSlack = 1;          // Edges that meet are fine, and so is a hair more.
constexpr float kBeside = 3;         // The least room between words and what stands beside them.
constexpr float kInside = 3;         // The least room between words and the left and right edge of what they are in.
constexpr float kAbove = 9;          // And above and below them, in a large panel.
constexpr float kOfIcon = 0.15f;     // An icon is still whole when less of it than this is covered. Its own shape rarely reaches its corners.

float wide(const float4& b) { return b.z - b.x; }
float tall(const float4& b) { return b.w - b.y; }
float4 common(const float4& a, const float4& b) { return {max(a.x, b.x), max(a.y, b.y), min(a.z, b.z), min(a.w, b.w)}; }
bool any(const float4& b, float least = 0) { return wide(b) > least && tall(b) > least; }
bool holds(const float4& outer, const float4& b, float slack) { return b.x >= outer.x - slack && b.y >= outer.y - slack && b.z <= outer.z + slack && b.w <= outer.w + slack; }

struct Box {
    float4 at;
    size_t shape;
    bool solid;                      // Can be seen as something to stand on or to hide behind.
    bool opaque;                     // Nothing shows through.
    bool panel;                      // Large enough to hold other things.
};

// Every box and picture somebody can see the edges of. Shade that fades out and what covers the whole screen have none.
std::vector<Box> boxes_of(const std::vector<UiShape>& shapes, const LayoutNotes& notes, float2 pixels, float point) {
    std::vector<Box> all;
    std::vector<float4> fades;
    for (size_t i = 0; i < shapes.size(); ++i) {
        const UiShape& s = shapes[i];
        if (s.kind != PH_UI_BOX && s.kind != PH_UI_PICTURE) continue;
        if (std::any_of(notes.flying.begin(), notes.flying.end(), [&](const auto& f) { return i >= f.first && i < f.second; })) continue;
        const float cosine = std::fabs(s.turn.x), sine = std::fabs(s.turn.y), w = s.rect.z * cosine + s.rect.w * sine, h = s.rect.z * sine + s.rect.w * cosine;
        const float4 at = common({s.rect.x - w, s.rect.y - h, s.rect.x + w, s.rect.y + h}, s.clip);
        if (!any(at) || wide(at) * tall(at) > 0.5f * pixels.x * pixels.y || wide(at) > pixels.x - 2) continue;
        const float fill = float(s.fill >> 24) / 255 * s.turn.z, low = float(s.fill_low >> 24) / 255 * s.turn.z, line = s.edge.x > 0 ? float(s.line >> 24) / 255 * s.turn.z : 0;
        if (s.kind == PH_UI_BOX && std::fabs(fill - low) > 0.05f) {
            fades.push_back(at);
            continue;
        }
        // What goes on where shade has faded in belongs to it.
        if (std::any_of(fades.begin(), fades.end(), [&](const float4& f) { return std::fabs(f.x - at.x) < 1.5f && std::fabs(f.z - at.z) < 1.5f && std::fabs(f.w - at.y) < 1.5f; })) continue;
        const float seen = s.turn.w > 0 ? s.turn.z : max(fill, line);
        if (seen < 0.12f) continue;
        all.push_back({at, i, fill > 0.35f || s.turn.w > 0, s.kind == PH_UI_BOX && fill > 0.55f, s.kind == PH_UI_BOX && wide(at) > 200 * point && tall(at) > 90 * point});
    }
    return all;
}

struct Fault {
    std::string what;
    std::string words;               // What it is about, to name it once.
};

std::vector<Fault> faults_in(const Painter& painter, const LayoutNotes& notes, const std::set<std::string>& names) {
    std::vector<Fault> found;
    const float2 pixels = painter.pixels();
    const float point = min(pixels.x / theme::kWidth, pixels.y / theme::kHeight), slack = kSlack * point;
    const float2 origin = (pixels - float2(theme::kWidth, theme::kHeight) * point) * 0.5f;
    const std::vector<Box> boxes = boxes_of(painter.shapes(), notes, pixels, point);
    const auto say = [&](const LayoutNotes::Words& w, const std::string& what, const float4& at) {
        char where[64];
        std::snprintf(where, sizeof where, " at %.0f, %.0f", double((at.x - origin.x) / point), double((at.y - origin.y) / point));
        found.push_back({(w.icon ? "the icon " + w.text : "\"" + w.text + "\"") + " " + what + where, w.text + "|" + what});
    };
    const auto called = [](const LayoutNotes::Words& w) { return w.icon ? "the icon " + w.text : "\"" + w.text + "\""; };
    // What a dialog covers may be covered.
    const auto apart = [&](size_t a, size_t b) { return (a < notes.over) != (b < notes.over); };
    const float4 window{0, 0, pixels.x, pixels.y};

    std::vector<const LayoutNotes::Words*> all;
    for (const LayoutNotes::Words& w : notes.words)
        if (w.opacity > 0.3f && any(common(w.box, w.clip), 0.5f)) all.push_back(&w);

    for (const LayoutNotes::Words* w : all) {
        // Lists that scroll cut their words above and below, but never at the sides.
        const bool list = w->clip.y > 1 || w->clip.w < pixels.y - 1 || w->clip.x > 1 || w->clip.z < pixels.x - 1;
        if (!list && !holds(window, w->box, 0)) say(*w, "leaves the window", w->box);
        if (list && (w->box.x < w->clip.x - slack || w->box.z > w->clip.z + slack) && (w->clip.x > 1 || w->clip.z < pixels.x - 1)) say(*w, "is cut off at the side", w->box);
        if (!w->icon && w->text.ends_with("…") && std::none_of(names.begin(), names.end(), [&](const std::string& n) { return n.starts_with(w->text.substr(0, w->text.size() - 3)); }))
            say(*w, "is cut short", w->box);

        const float4 seen = common(w->box, w->clip);
        // Whatever lies below the last thing that holds all of it cannot be seen there.
        size_t floor = 0;
        for (const Box& b : boxes)
            if (b.opaque && b.shape < w->first && holds(b.at, seen, 0)) floor = b.shape;
        const auto matters = [&](const float4& part) { return any(part, slack) && (!w->icon || wide(part) * tall(part) > kOfIcon * wide(seen) * tall(seen)); };
        for (const Box& b : boxes) {
            if (b.shape < floor || (b.shape >= w->first && b.shape < w->end) || apart(b.shape, w->first)) continue;
            const float4 shared = common(seen, b.at);
            const bool over = b.shape > w->first;
            if (over && b.solid && matters(shared)) say(*w, "is below something", b.at);
            else if (matters(shared) && !holds(b.at, seen, slack) && (!w->icon || wide(shared) * tall(shared) < (1 - kOfIcon) * wide(seen) * tall(seen))) say(*w, "crosses an edge", b.at);
            if (w->icon || !b.solid) continue;
            if (!over && holds(b.at, seen, slack) && ((b.at.x > w->clip.x + 1 && seen.x - b.at.x < kInside * point) || (b.at.z < w->clip.z - 1 && b.at.z - seen.z < kInside * point))) say(*w, "fills all of its box", b.at);
            const bool scrolls = w->clip.y > 1 || w->clip.w < pixels.y - 1;
            if (!over && b.panel && !scrolls && holds(b.at, seen, slack) && (seen.y - b.at.y < kAbove * point || b.at.w - seen.w < kAbove * point)) say(*w, "is too close to the top or bottom of its panel", b.at);
            if (!any(shared) && min(seen.w, b.at.w) - max(seen.y, b.at.y) > 0.5f * tall(seen)) {
                const float gap = max(b.at.x - seen.z, seen.x - b.at.z);
                if (gap > -slack && gap < kBeside * point) say(*w, "touches something beside it", b.at);
            }
        }
    }
    for (size_t i = 0; i < all.size(); ++i)
        for (size_t j = i + 1; j < all.size(); ++j) {
            const LayoutNotes::Words &a = *all[i], &b = *all[j];
            if (apart(a.first, b.first) || (a.icon && b.icon) || (a.text.size() == 1 && b.text.size() == 1)) continue;  // Single letters stand in cells.
            const float4 one = common(a.box, a.clip), two = common(b.box, b.clip);
            if (any(common(one, two), slack)) say(a, "runs into " + called(b), two);
            else if (min(one.w, two.w) - max(one.y, two.y) > 0.5f * min(tall(one), tall(two))) {
                const float gap = max(two.x - one.z, one.x - two.z);
                if (gap > -slack && gap < kBeside * point) say(a, "touches " + called(b), two);
            }
        }

    // What can be pressed stays in its panel, in the window, and apart from the next.
    const auto place = [&](const LayoutNotes::Place& p, const std::string& what) {
        const float4 at{(p.box.x - origin.x) / point, (p.box.y - origin.y) / point, wide(p.box) / point, tall(p.box) / point};
        char text[120];
        std::snprintf(text, sizeof text, "the button at %.0f, %.0f, %.0f x %.0f %s", double(at.x), double(at.y), double(at.z), double(at.w), what.c_str());
        found.push_back({text, text});
    };
    for (size_t i = 0; i < notes.places.size(); ++i) {
        const LayoutNotes::Place& p = notes.places[i];
        const float4 seen = common(p.box, p.clip);
        if (!any(seen, 1)) continue;
        if (!holds(window, p.box, 0) && holds(p.clip, window, 1)) place(p, "leaves the window");
        for (const Box& b : boxes)
            if (b.panel && b.shape < p.at && !apart(b.shape, p.at) && any(common(seen, b.at), 6 * point) && !holds(b.at, seen, 6 * point) && !holds(seen, b.at, 6 * point)) place(p, "leaves its panel");
        for (size_t j = i + 1; j < notes.places.size(); ++j)
            if (!apart(p.at, notes.places[j].at) && any(common(seen, common(notes.places[j].box, notes.places[j].clip)), slack)) place(p, "lies over another one");
    }
    return found;
}

// --- Everywhere ---

struct Kind {
    std::string scene;
    std::string more;                // What was done there.
    std::function<void(Game&)> then;
};

// As long as a name may be, see clean_name() in net/protocol.h.
// The last one of a barrel, kept this moment. Hunters have a screen of their own, so it is never them.
void complete(Interface& ui, std::string_view barrel) {
    Progress& p = ui.progress;
    p = {};
    for (const Prize& s : skins_in(barrel))
        if (s.weapon == kHunterFound) p.hunters.emplace_back(s.look);
        else if (p.offer.empty()) p.offer = {{std::string(s.weapon), std::string(s.look), 0.1f, 0, 0, std::string(barrel)}};
        else p.items.push_back({std::string(s.weapon), std::string(s.look), 0.1f});
    ui.show_barrel(1, 0);
}

const char* const kLongNames[] = {"Bartholomew Hastings", "Maximilian Wetherbee", "Wilhelmina Overstrom", "Montgomery Ashworthy", "Gwendolyn Marchwood", "Cornelius Winterbomb",
                                  "Rosamund Quackenbush", "Thaddeus Hummingbird", "Seraphina Goldhammer", "Evangeline Moonwater", "Archibald Mudwrestle"};
void long_names(MenuState& menu, HudState& hud) {
    std::map<std::string, std::string> now;
    const auto rename = [&](std::string& name) {
        if (name.empty() || name == "You") return;
        const auto [at, fresh] = now.try_emplace(name, kLongNames[now.size() % std::size(kLongNames)]);
        name = at->second;
    };
    for (auto* team : {&menu.party, &menu.hunters, &menu.props})
        for (MenuPlayer& p : *team) rename(p.name);
    for (HudPlayer& p : hud.players) rename(p.name);
    for (HudFeedRow& f : hud.feed) rename(f.hunter), rename(f.prop);
    for (std::string* name : {&hud.watching, &hud.popped.by, &hud.round_end.last_prop, &hud.round_end.found_by, &hud.replay.hunter, &hud.replay.prop}) rename(*name);
}

// The one that takes the most room on a card, and in a sentence.
int longest_form() {
    int best = 0;
    for (int f = 0; f < int(form_table().size()); ++f)
        if (std::string_view(form_name(f)).size() + std::string_view(form_with_article(f)).size() > std::string_view(form_name(best)).size() + std::string_view(form_with_article(best)).size()) best = f;
    return best;
}

// What is carried when `w` is put in its own slot.
int primary_with(int w, WeaponSlot slot) { return slot == WeaponSlot::kPrimary ? w : weapons_for(WeaponSlot::kPrimary)[0]; }
int sidearm_with(int w, WeaponSlot slot) { return slot == WeaponSlot::kPrimary ? weapons_for(WeaponSlot::kSidearm).back() : slot == WeaponSlot::kSidearm ? w : weapons_for(WeaponSlot::kSidearm)[0]; }

// Every screen, and the ways it can look that change how much room its words need.
std::vector<Kind> everything() {
    std::vector<Kind> all;
    for (const std::string& scene : SampleMatch::scenes())
        all.push_back({scene, "", nullptr});
    for (Kind& k : all)                            // Light and sparks fly over the words while the badge locks.
        if (k.scene == "hunter-weapon-level") k.then = [](Game& g) { g.run(1); };
    const auto add = [&](const char* scene, std::string more, std::function<void(Game&)> then) { all.push_back({scene, " with " + more, std::move(then)}); };
    const auto told = [&](const char* scene, std::string more, std::function<void(MenuState&, HudState&)> change) { add(scene, std::move(more), [change](Game& g) { g.change = change; }); };

    // Menus.
    std::string group;
    for (size_t i = 0; i < credits.size(); ++i) {
        if (credits[i].group == group) continue;
        group = credits[i].group;
        const int count = int(std::count_if(credits.begin(), credits.end(), [&](const Credit& c) { return c.group == group; }));
        add("settings-credits", group, [group](Game& g) { g.click(group); });
        for (const int down : {count / 2, count - 1})
            if (down > 0)
                add("settings-credits", group + ", " + std::to_string(down) + " down", [group, down, first = credits[i].name](Game& g) {
                    g.click(group), g.click(first);
                    for (int n = 0; n < down; ++n) g.press(Key::kDown);
                });
    }
    for (const char* tab : {"As a Hunter", "Menus"}) add("settings-controls", tab, [tab](Game& g) { g.click(tab); });
    add("settings-controls", "a key being chosen", [](Game& g) { g.click("As a Hunter"), g.click("2"); });
    add("settings-controls", "keys that have long names", [](Game& g) {
        for (const Action a : {Action::kLock, Action::kFire, Action::kSprint, Action::kTurnLeft}) g.ui.settings.bindings[size_t(a)].keyboard = Key::kMouseMiddle;
        for (const Action a : {Action::kFireMode, Action::kSlide, Action::kSidearm, Action::kTurnRight}) g.ui.settings.bindings[size_t(a)].keyboard = Key::kCapsLock;
        g.click("As a Hunter");
    });
    add("settings-graphics", "its list open", [](Game& g) { g.click("Match display, 120"); });
    add("settings-sound", "its list open", [](Game& g) { g.click("Headphones"); });
    for (int u = 0; u < 3; ++u)
        add("settings-graphics", "upscaling " + std::to_string(u) + " on an M5 Ultra", [u](Game& g) {
            g.ui.settings.upscaling = u;
            g.change = [u](MenuState& m, HudState&) { m.computer = "M5 Ultra", m.frames_a_second = 120, m.can_make_frames = u > 0, m.display_is_bright = u > 0; };
        });
    add("settings-accessibility", "sounds on show", [](Game& g) { g.ui.settings.show_sounds = true; });
    add("play", "a private match", [](Game& g) { g.click("Private match"); });
    for (int map = 0; map < kMapCount; ++map) add("play", map_name(MapId(map)), [map](Game& g) { g.click(map_name(MapId(map))); });
    add("play-many", "further down, with two picked", [](Game& g) {
        g.click("Redrock Gulch"), g.click("Coral Lido");
        for (int n = 0; n < 6; ++n) g.press(Key::kDown);
    });
    told("play", "a party of six", [](MenuState& m, HudState&) {
        while (m.party.size() < 6) m.party.push_back({.name = "Ines", .colour = int(m.party.size())});
    });
    for (const int maps : {1, 3, (1 << kMapCount) - 2}) add("finding", "maps " + std::to_string(maps), [maps](Game& g) { g.ui.profile.maps = uint32_t(maps); });
    told("finding", "a friend", [](MenuState& m, HudState&) { m.joining = true; });
    told("lobby", "long names", long_names);
    told("lobby", "computer players", [](MenuState& m, HudState&) {
        for (auto* team : {&m.hunters, &m.props})
            for (MenuPlayer& p : *team) p.note = "Computer player", p.muted = p.can_mute, p.talking = !p.muted;
        m.starts_in = -1;
    });
    for (int type = 0; type <= kPropType; ++type)
        for (int sort = 0; sort < int(Sort::kCount); ++sort)
            if (type == kAllTypes || sort == type % int(Sort::kCount))
                add("inventory", "type " + std::to_string(type) + ", order " + std::to_string(sort), [type, sort](Game& g) {
                    g.ui.progress.everything = type != kAllTypes;
                    g.ui.show_inventory({.type = type, .sort = Sort(sort)});
                });
    add("inventory", "a long search", [](Game& g) {
        g.click("Search");
        g.ui.enter_text("Workshop mallet, Lantern Dragon, Battle-Scarred, and a lot of other words");
    });
    for (int f = 0; f < int(finish_table().size()); ++f)
        add("inventory", finish_table()[size_t(f)].name, [f](Game& g) {
            g.ui.progress.items = {{finish_table()[size_t(f)].weapon, finish_table()[size_t(f)].id, 0.7f}}, g.ui.progress.hunters.clear();
            g.ui.show_inventory({}, 0);
        });
    for (int map = 0; map < kMapCount; ++map) told("lobby", map_name(MapId(map)), [map](MenuState& m, HudState&) { m.map = MapId(map); });
    for (int c = 0; c < 6; ++c)
        add("loadout", "category " + std::to_string(c + 1), [c](Game& g) {
            for (int n = 0; n <= c; ++n) g.press(Key::kE);
        });
    for (int w = 0; w < int(weapon_table().size()); ++w) {
        const WeaponSlot slot = weapon_table()[size_t(w)].slot();
        const std::string name = weapon_table()[size_t(w)].name;
        for (const char* scene : {"lobby", "hunter-hunt", "hunter-inspect", "last-catch", "hunters"})
            add(scene, name, [w, slot](Game& g) {
                g.ui.profile.loadout.weapon[size_t(slot)] = uint8_t(w);
                const auto hold = [w, slot](HudHunter& h) { h.held = int(slot), h.slots[size_t(slot)] = {w, 2, weapon_table()[size_t(w)].magazine, "krakens-toll", 0.5f}, h.selector = weapon_table()[size_t(w)].magazine > 0; };
                g.change = [w, slot, hold](MenuState& m, HudState& h) {
                    hold(h.hunter), hold(h.replay.eyes);
                    const std::string note = std::string(weapon_table()[size_t(primary_with(w, slot))].name) + ", " + weapon_table()[size_t(sidearm_with(w, slot))].name;
                    for (MenuPlayer& p : m.hunters)
                        if (p.you) p.note = note;
                };
            });
        for (const char* scene : {"loadout", "loadout-close", "loadout-in-hand"})
            add(scene, name, [w, scene](Game& g) {
                g.ui.carry(w), g.ui.profile.finish[w] = skins_for(g.ui.progress, w)[1].look;
                CHECK(g.match.set_scene(scene, g.ui, true), "%s", scene);
            });
    }
    for (int f = 0; f < int(finish_table().size()); ++f)
        add("loadout", finish_table()[size_t(f)].name, [f](Game& g) {
            const int w = find_weapon(finish_table()[size_t(f)].weapon);
            g.ui.carry(w), g.ui.profile.finish[w] = f;
            CHECK(g.match.set_scene("loadout", g.ui, true), "it scrolls there");
        });
    for (int f = 0; f < int(finish_table().size()); ++f)
        told("hunter-inspect", finish_table()[size_t(f)].name, [f](MenuState&, HudState& h) {
            const int w = find_weapon(finish_table()[size_t(f)].weapon);
            const size_t slot = size_t(weapon_table()[size_t(w)].slot());
            h.hunter.held = int(slot), h.hunter.slots[slot] = {w, 2, weapon_table()[size_t(w)].magazine, finish_table()[size_t(f)].id, 0.7f};
        });
    for (int p = 0; p < int(glove_table().size()); ++p)
        for (const char* scene : {"loadout-gloves", "loadout-gloves-close"}) add(scene, glove_table()[size_t(p)].name, [p](Game& g) { g.ui.profile.gloves = p; });
    for (int h = 0; h < int(hunter_kinds.size()); ++h) {
        add("hunters", hunter_kinds[size_t(h)].name, [h](Game& g) {
            for (int n = 0; n < h; ++n) g.press(Key::kRight);
        });
        for (const char* scene : {"loadout", "loadout-gloves", "loadout-gloves-close"})
            add(scene, hunter_kinds[size_t(h)].name, [h](Game& g) { g.ui.profile.hunter = hunter_kinds[size_t(h)].id; });
    }
    for (const char* why : {"Friends cannot reach this computer. Check that it is on a network.", "That is not an invite code. Check it with your friend.", "The host has a different version of the game.",
                            "There is no lobby with this code. Ask your friend for a new one.", "Your game and our servers have different versions. Update the game to play online.", "Our servers do not answer. Check your internet connection."})
        told("problem", why, [why](MenuState& m, HudState&) { m.problem = why; });
    told("friends-invite", "somebody else as the host", [](MenuState& m, HudState&) { m.invite_code = ""; });
    add("main", "no servers", [](Game& g) { g.ui.notify("Our servers do not answer. This lobby is only for friends on your own network."); });
    add("friends-online-join", "a long code", [](Game& g) { g.ui.enter_text("K7QF2MXA9PTD4W"); });
    add("friends-online-join", "a whole code", [](Game& g) { g.ui.enter_text("K7QF2M"); });
    add("friends-online-invite", "copied", [](Game& g) { g.press(Key::kReturn); });
    told("friends-online", "being opened", [](MenuState& m, HudState&) { m.finding = m.opening = true; });
    add("main", "a long message", [](Game& g) { g.ui.notify("You play with computer players for now. Invite friends for a match with people."); });

    // In a match.
    for (const char* scene : {"hunter-hunt", "hunter-whistle", "scoreboard", "prop-hiding", "prop-hunt", "prop-hit", "prop-popped", "prop-replay", "last-catch", "round-over", "match-over", "match-xp", "pause"}) told(scene, "long names", long_names);
    told("scoreboard", "everyone muted, popped and offline", [](MenuState& m, HudState& h) {
        long_names(m, h);
        for (HudPlayer& p : h.players) p.muted = p.can_mute, p.talking = !p.muted, p.alive = p.connected = false, p.ping_ms = 999, p.seconds_survived = 1799;
    });
    told("prop-popped", "everyone muted, popped and offline", [](MenuState&, HudState& h) {
        for (HudPlayer& p : h.players) p.muted = !p.you, p.alive = p.connected = false;
    });
    for (const char* scene : {"hunter-hunt", "prop-hunt"}) told(scene, "the server gone", [](MenuState&, HudState& h) { h.reconnecting = true; });
    told("hunter-hunt", "a weapon being loaded", [](MenuState&, HudState& h) { h.hunter.reloading = true, h.hunter.reload_done = 0.4f; });
    told("hunter-frenzy", "a chip for each thing", [](MenuState&, HudState& h) { h.stage_age = 1.2f; });
    told("prop-hit", "the frenzy beginning", [](MenuState&, HudState& h) { h.stage_age = 1.2f; });
    told("prop-hunt", "no room", [](MenuState&, HudState& h) { h.prop.room_denied = true; });
    told("prop-hunt", "a dazzled Hunter", [](MenuState&, HudState& h) { h.prop.hunters_dazzled = 1; });
    told("round-over", "the Props as winners", [](MenuState& m, HudState& h) {
        long_names(m, h);
        h.round_end.winner = Team::kProps, h.round_end.found_by = "", h.props_hiding = 3, h.round_end.last_form = longest_form();
    });
    told("round-over", "nobody last", [](MenuState&, HudState& h) { h.round_end.last_prop = ""; });
    told("match-over", "a lost match", [](MenuState& m, HudState& h) { long_names(m, h), h.won_match = false, h.my_wins = 3, h.their_wins = 4; });
    for (const char* scene : {"hunter-hunt", "prop-hunt"})
        add(scene, "keys that have long names", [](Game& g) {
            for (KeyPair& k : g.ui.settings.bindings) k.keyboard = Key::kMouseMiddle;
            g.change = [](MenuState&, HudState& h) { h.prop.pointing_at = longest_form(); };
        });
    for (int f = 0; f < int(form_table().size()); ++f) {
        const std::string name = form_name(f);
        told("prop-hunt", name, [f](MenuState&, HudState& h) { h.prop.form = f, h.prop.pointing_at = f, h.prop.health = h.prop.max_health = form_table()[size_t(f)].health; });
        told("prop-hiding", name, [f](MenuState&, HudState& h) { h.prop.form = f, h.prop.offered = {f, f, f, f}; });
    }
    // What the player has earned.
    add("match-xp", "every line there is", [](Game& g) {
        MatchPay& m = g.ui.progress.match;
        m.count.fill(28), m.xp.fill(12800), m.xp[MatchPay::kRoundLimit] = -1240, m.xp[MatchPay::kLongWeek] = -12840, m.total = 188350;
        m.count[MatchPay::kHidden] = 3599;
        m.level_before = 38, m.xp_before = 0, m.reached = {10, 15, 20, 25, 39, 40};
    });
    add("match-xp", "nothing, and no barrel", [](Game& g) { g.ui.progress.match = {}, g.ui.progress.barrels.clear(); });
    told("match-xp", "waiting for the others", [](MenuState&, HudState& h) {
        for (HudPlayer& p : h.players) p.wants_rematch = true;
    });
    add("match-xp", "waiting for the others without a barrel", [](Game& g) {
        g.ui.progress.barrels.clear();
        g.change = [](MenuState&, HudState& h) {
            for (HudPlayer& p : h.players) p.wants_rematch = true;
        };
    });
    for (const auto& [level, xp] : {std::pair(1, 0), {10, 3000}, {39, 1}, {40, 90000}})
        add("rewards", "level " + std::to_string(level), [l = level, xp = xp](Game& g) {
            Progress& p = g.ui.progress;
            p.level = l, p.xp = xp, p.week_xp = l * 200, p.barrels = {{kAnyBarrel, l / 10}};
            g.ui.show(Screen::kMain), g.ui.show(Screen::kRewards);
        });
    const auto decorated = [](Progress& p, int times) {
        p.badge_days.fill(20000), p.worn = {Badge::kLastStanding, Badge::kCloseCall, Badge::kLastStanding}, p.years = {{2027, times}};
    };
    for (const int barrels : {0, 3})
        for (const RewardsPage page : {RewardsPage::kLevel, RewardsPage::kWall})
            add("rewards", std::string("every badge, at the top again") + (barrels ? " with barrels" : "") + (page == RewardsPage::kWall ? ", all of them" : ""), [decorated, barrels, page](Game& g) {
                decorated(g.ui.progress, 3), g.ui.progress.level = 40, g.ui.progress.xp = 90000, g.ui.progress.barrels = {{kAnyBarrel, barrels}};
                g.ui.show(Screen::kMain), g.ui.show_rewards(page);
            });
    // Every poster, in every place.
    for (int i = 0; i < kSmallPosters; ++i)
        for (const bool done : {false, true})
            add("rewards-wanted", std::string(poster_table()[size_t(i)].task) + (done ? ", done" : ""), [i, done](Game& g) {
                Posters& w = g.ui.progress.posters;
                w.small.clear();
                for (int k = 0; k < Posters::kMost; ++k) w.small.push_back({.kind = (i + k) % kSmallPosters, .at = done ? 100000 : 0, .stamped = true});
                w.big = {.kind = kSmallPosters + i % int(poster_table().size() - kSmallPosters), .at = done ? 100000 : 0, .stamped = true};
            });
    add("match-xp", "posters, and nothing else that is new", [](Game& g) {
        Progress& p = g.ui.progress;
        p.match.badges.clear(), p.match.reached.clear(), p.match.gifts.clear(), p.match.mastery_before.clear(), p.match.posters.clear();
        p.posters.small = {{.kind = find_poster("tiny"), .at = 1}, {.kind = find_poster("frenzy")}}, p.posters.big = {.kind = find_poster("big-hide"), .at = 1800}, p.posters.big_done = 3;
        for (const Poster& one : {p.posters.small[0], p.posters.small[1], p.posters.big}) p.match.posters.push_back(one);
    });
    add("rewards-badges", "nothing yet", [](Game& g) { g.ui.progress = {}; });
    add("rewards-mastery", "nothing yet", [](Game& g) { g.ui.progress = {}; });
    add("rewards-mastery", "every weapon at the top", [](Game& g) {
        for (const Weapon& w : weapon_table()) g.ui.progress.mastery[w.id].xp = 90000;
    });
    add("rewards-mastery", "many weapons", [](Game& g) { g.ui.weapon_copies = 4; });
    for (const int times : {0, 1, 5, 120}) add("year", "earned " + std::to_string(times) + " times", [times](Game& g) { g.ui.progress.years = {{2027, times}}; });
    add("match-xp", "badges, and nothing that is new", [](Game& g) { g.ui.progress.match.badges = {Badge::kLastStanding, Badge::kPosse, Badge::kCloseCall, Badge::kNerves}; });
    add("match-xp", "at the top", [](Game& g) {
        g.ui.progress.level = 40, g.ui.progress.match.badges.clear(), g.ui.progress.match.reached.clear();
        for (const Weapon& w : weapon_table()) g.ui.progress.mastery[w.id].xp = 90000, g.ui.progress.match.mastery_before[w.id] = 1;
        g.ui.progress.match.mastery_before[std::string(kHidingSkill)] = 1;
    });
    told("match-over", "everybody wears all they can, with long names", [](MenuState& m, HudState& h) {
        long_names(m, h);
        for (HudPlayer& p : h.players) p.honours = {40, 27, 5, {Badge::kLastStanding, Badge::kCloseCall, Badge::kGhost}};
    });
    for (int f = 0; f < int(finish_table().size()); ++f)
        for (const int keep : {-1, 0, 1})
            add("barrel", std::string(finish_table()[size_t(f)].name) + (keep < 0 ? "" : ", kept"), [f, keep](Game& g) {
                const auto skin = [f](int by, float wear) { const Finish& one = finish_table()[size_t(f + by) % finish_table().size()]; return Item{one.weapon, one.id, wear}; };
                g.ui.progress.offer = {skin(0, 0.4f), {"", glove_table()[size_t(f) % glove_table().size()].id, 0.9999f}, skin(4, 0.1f)};
                g.ui.show_barrel(3, keep);
            });
    for (const HunterFind& h : hunter_finds())
        for (const bool met : {false, true})
            add("barrel", std::string(h.id) + (met ? ", met" : ""), [id = h.id, barrel = h.barrel, met](Game& g) {
                g.ui.progress.hunters.clear(), g.ui.progress.offer = {{"radian-model-1", "thunderhead", 0.1f, 0, 0, barrel}, {std::string(kHunterFound), id, 0, 0, 0, barrel}, {"", "sapphire-gloves", 0.1f, 0, 0, barrel}};
                g.ui.show_barrel(3, met ? 1 : -1);
            });
    for (const Weapon& w : weapon_table()) add("barrel-surprise", std::string("for the ") + w.name, [id = w.id](Game& g) { g.ui.progress.offer.clear(), g.ui.progress.surprises = {id}, g.ui.progress.open_surprise(1), g.ui.show_barrel(0); });
    // Each barrel, for somebody who has nothing, for somebody who has everything, and with other weapons.
    for (int b = 0; b < int(barrel_kinds().size()); ++b) {
        add("barrel-pick", barrel_kinds()[size_t(b)].name + ", nothing found", [b](Game& g) { g.ui.progress = {}, g.ui.progress.barrels = {{kAnyBarrel, 12}}, g.ui.pick_barrel(b); });
        add("barrel-pick", barrel_kinds()[size_t(b)].name + ", all found", [b](Game& g) {
            g.ui.progress.hunters.clear(), g.ui.progress.items.clear(), g.ui.progress.barrels = {{std::string(barrel_kinds()[size_t(b)].mixed ? kFromPosters : kFromHiding), 1}};
            for (const Prize& s : prizes())
                if (s.weapon == kHunterFound) g.ui.progress.hunters.emplace_back(s.look);
                else g.ui.progress.items.push_back({std::string(s.weapon), std::string(s.look), 0.1f});
            g.ui.pick_barrel(b);
        });
        if (!barrel_kinds()[size_t(b)].mixed) add("barrel-complete", barrel_kinds()[size_t(b)].name, [b](Game& g) { complete(g.ui, barrel_kinds()[size_t(b)].id); });
    }
    add("barrel-pick", "three weapons with many skins", [](Game& g) { g.ui.profile.loadout.weapon[0] = find_weapon("m4a1-s"); });
    for (const int level : {1, 9, 40})
        for (const int barrels : {0, 3})
            add("main", "level " + std::to_string(level) + (barrels ? " with barrels" : ""), [level, barrels](Game& g) { g.ui.progress.level = level, g.ui.progress.xp = 0, g.ui.progress.barrels = {{kAnyBarrel, barrels}}; });
    add("barrel", "one still closed", [](Game& g) { g.ui.show_barrel(2); });
    for (int w = 0; w < int(weapon_table().size()); ++w)
        for (const bool worn : {false, true})
            add("loadout", std::string("only what was earned for the ") + weapon_table()[size_t(w)].name + (worn ? ", put on" : ""), [w, worn](Game& g) {
                g.ui.progress.everything = false;
                g.ui.carry(w);
                if (const std::vector<OwnedSkin> skins = skins_for(g.ui.progress, w); worn) g.ui.profile.finish[w] = skins.back().look, g.ui.profile.wear[w] = skins.back().wear;
                g.ui.show_loadout({.slot = g.ui.loadout_slot()});
            });
    for (int part = 0; part < kPropParts; ++part)
        for (int i = 0; i < int(prop_parts(PropPart(part)).size()); ++i)
            add("loadout-prop", prop_parts(PropPart(part))[size_t(i)].name, [part, i](Game& g) {
                g.ui.progress.everything = true, g.ui.profile.prop.which[size_t(part)] = uint8_t(i);
                g.ui.show_loadout({.slot = Interface::kPropSlot, .part = PropPart(part)});
            });
    add("loadout-gloves", "only those that were earned", [](Game& g) { g.ui.progress.everything = false, g.ui.profile.gloves = 2, g.ui.profile.glove_wear = 0.0781f; });
    add("hunters", "only those that were earned", [](Game& g) { g.ui.progress.everything = false; });
    for (const char* scene : {"prop-popped", "prop-replay", "last-catch", "round-over"})
        told(scene, "the longest form", [](MenuState& m, HudState& h) { long_names(m, h), h.popped.form = h.replay.form = h.round_end.last_form = longest_form(); });
    return all;
}

void nothing_runs_into_anything(int part, int parts) {
    const float2 sizes[] = {{1440, 900}, {640, 400}, {1024, 768}, {2560, 1080}, {3456, 2160}};
    std::map<std::string, std::pair<std::string, int>> found;    // Each once, with the first place it was seen.
    const std::vector<Kind> kinds = everything();
    for (size_t k = 0; k < kinds.size(); ++k) {
        if (int(k) % parts != part) continue;
        const Kind& kind = kinds[k];
        for (int text = 0; text < 3; ++text)
            for (const bool pad : {false, true})
                for (float2 size : sizes) {
                    Game g;
                    g.pixels = size;
                    g.ui.settings.text_size = text;
                    CHECK(g.match.set_scene(kind.scene, g.ui, true), "%s", kind.scene.c_str());
                    if (pad) g.press(Key::kPadL3);
                    g.run();
                    if (kind.then) kind.then(g), g.run();
                    std::set<std::string> names = {"You"};
                    for (const HudPlayer& p : g.hud.players) names.insert(p.name);
                    for (const auto* team : {&g.menu.hunters, &g.menu.props, &g.menu.party})
                        for (const MenuPlayer& p : *team) names.insert(p.name);
                    for (const Fault& f : faults_in(g.ui.painter(), g.notes, names)) {
                        char where[160];
                        std::snprintf(where, sizeof where, "%s%s, text size %d, %.0f x %.0f%s: ", kind.scene.c_str(), kind.more.c_str(), text, double(size.x), double(size.y), pad ? ", controller" : "");
                        auto [at, fresh] = found.try_emplace(kind.scene + kind.more + f.words, where + f.what, 0);
                        ++at->second.second;
                    }
                }
    }
    for (const auto& [key, seen] : found) CHECK(false, "%s (%d times)", seen.first.c_str(), seen.second);
}

}  // namespace

int main(int count, char** args) {
    std::ifstream in(PH_UI_ATLAS, std::ios::binary);
    atlas_bytes.assign(std::istreambuf_iterator<char>(in), {});
    std::string error;
    CHECK(atlas.read(reinterpret_cast<const uint8_t*>(atlas_bytes.data()), atlas_bytes.size(), error), "%s", error.c_str());
    if (failures) return report();
    hunter_kinds = load_hunter_kinds(PH_CONTENT, error);
    CHECK(!hunter_kinds.empty(), "%s", error.c_str());
    credits = read_credits(PH_CONTENT, error);
    CHECK(!credits.empty(), "%s", error.c_str());
    const int part = count > 2 ? std::atoi(args[1]) : 0, parts = count > 2 ? std::atoi(args[2]) : 1;
    nothing_runs_into_anything(part, parts);
    return report();
}
