// Checks on the menus and in-match screens. Run with: ctest --test-dir build -R interface
#include <algorithm>
#include <bit>
#include <cmath>
#include <cstring>
#include <fstream>
#include <iterator>
#include <set>

#include "check.h"
#include "progress/barrels.h"
#include "ui/credits.h"
#include "ui/interface.h"
#include "ui/match_flow.h"
#include "ui/owned.h"
#include "ui/sample_match.h"

using namespace ph;

namespace {

std::vector<char> atlas_bytes;
Atlas atlas;
std::vector<HunterKind> hunter_kinds;
constexpr float kFrame = 1 / 60.f;
const char* const kCode = "K7QF-2MXA-9PTD-4WHB-8JRC-5NVE";

// The interface with the pretend match behind it, used the way a platform uses them.
bool near(float a, float b, float within) { return std::fabs(a - b) <= within; }

struct Game {
    Interface ui{atlas};
    SampleMatch match{ui.profile};
    float2 pixels = {1440, 900};
    std::vector<Request> asked;
    std::vector<Cue> heard;
    std::vector<SpokenLine> said;

    Game() { ui.hunter_kinds = hunter_kinds, ui.progress.everything = true; }
    void run(float seconds = 0.5f) {
        for (int i = 0; i < int(std::ceil(seconds / kFrame)); ++i) {
            match.update(kFrame, {});
            ui.update(kFrame, pixels, match.menu(), match.hud());
            for (const Request& r : ui.take_requests()) asked.push_back(r), match.answer(r, ui);
            if (const Cue c = ui.take_cue(); c != Cue::kNone) heard.push_back(c);
            for (SpokenLine& l : ui.take_lines()) said.push_back(std::move(l));
        }
    }
    void point(float2 at) {
        ui.handle({.what = InputEvent::What::kPointer, .at = at});
        run(0.1f);
    }
    void press(Key k) {
        ui.handle({.what = InputEvent::What::kPress, .key = k});
        ui.handle({.what = InputEvent::What::kRelease, .key = k});
        run(0.1f);
    }
    void open(const char* scene) {
        CHECK(match.set_scene(scene, ui, true), "%s", scene);
        run();
    }
    bool shown(std::string_view words) {
        LayoutNotes notes;
        ui.take_notes(&notes), run(kFrame), ui.take_notes(nullptr);
        return std::any_of(notes.words.begin(), notes.words.end(), [&](const LayoutNotes::Words& w) { return !w.icon && w.text == words; });
    }
    void click(std::string_view words) {           // On the first thing that says this.
        LayoutNotes notes;
        ui.take_notes(&notes), run(kFrame), ui.take_notes(nullptr);
        const auto at = std::find_if(notes.words.begin(), notes.words.end(), [&](const LayoutNotes::Words& w) { return !w.icon && w.text == words; });
        CHECK(at != notes.words.end(), "nothing says %.*s", int(words.size()), words.data());
        if (at != notes.words.end()) point({(at->box.x + at->box.z) * 0.5f, (at->box.y + at->box.w) * 0.5f}), press(Key::kMouseLeft);
    }
    bool was_asked(Request::What what) const {
        return std::any_of(asked.begin(), asked.end(), [&](const Request& r) { return r.what == what; });
    }
};

bool same(const std::vector<UiShape>& a, const std::vector<UiShape>& b) { return a.size() == b.size() && std::memcmp(a.data(), b.data(), a.size() * sizeof(UiShape)) == 0; }

bool shows(const std::vector<UiShape>& shapes, PictureId picture) {
    return std::any_of(shapes.begin(), shapes.end(), [&](const UiShape& s) { return s.kind == PH_UI_PICTURE && (s.picture & 0xFF) == picture; });
}

void every_letter_is_there() {
    auto check = [](std::string_view s) {
        for (size_t at = 0; at < s.size();) {
            const uint32_t c = next_character(s, at);
            for (size_t f = 0; f < kFontCount; ++f) CHECK(c == ' ' || atlas.has(Font(f), c), "'%.*s' needs character %u in font %zu", int(s.size()), s.data(), c, f);
        }
    };
    for (int i = 0; i < int(form_table().size()); ++i) check(form_name(i)), check(form_with_article(i));
    for (const Finish& f : finish_table()) check(f.name), check(f.about), check(f.sort);
    for (const Glove& g : glove_table()) check(g.name), check(g.cut), check(g.sort), check(g.about);
    for (const Condition& c : kConditions) check(c.name);
    for (size_t a = 0; a < kActionCount; ++a) check(name_of(Action(a)));
    for (int b = 0; b < kBadges; ++b) check(badge_kind(Badge(b)).name), check(badge_kind(Badge(b)).how);
    for (int part = 0; part < kPropParts; ++part)
        for (const PropPartKind& k : prop_parts(PropPart(part))) check(k.name);
    for (int l = 1; l <= kTopMastery; ++l) check(mastery_gift(false, l)), check(mastery_gift(true, l));
    for (int m = 0; m < kMapCount; ++m) check(map_name(MapId(m))), check(map_about(MapId(m)));
    for (const HunterKind& h : hunter_kinds)
        for (const std::string* words : {&h.name, &h.line, &h.about, &h.says, &h.gloves}) check(*words);
}

void every_prop_has_a_picture() {
    std::set<PictureId> slots;
    for (const PictureFile& p : picture_files()) {
        CHECK(p.slot != kNoPicture && p.slot < PH_UI_PICTURE_SLOTS, "%s is in slot %d", p.file.c_str(), int(p.slot));
        CHECK(slots.insert(p.slot).second, "%s shares its slot", p.file.c_str());
    }
    for (const PictureFile& p : pictures_of_hunter("marshal")) CHECK(p.slot <= kLastFreePicture && slots.insert(p.slot).second, "%s shares its slot or has none", p.file.c_str());
    for (int form = 0; form < int(form_table().size()); ++form) {
        for (int other = 0; other < form; ++other) CHECK(std::string(form_table()[size_t(form)].id) != form_table()[size_t(other)].id, "two objects are called %s", form_table()[size_t(form)].id);
        const std::string file = "form-" + std::string(form_table()[size_t(form)].id) + ".png";
        bool found = false;
        for (const PictureFile& p : pictures_of_map(form_table()[size_t(form)].map)) found |= p.slot == form_picture(form) && p.file == file;
        CHECK(found, "%s", file.c_str());
    }
    for (int m = 0; m < kMapCount; ++m) {  // The maps take turns in the same slots, but share them with nothing else.
        std::set<PictureId> taken = slots;
        for (const PictureFile& p : pictures_of_map(MapId(m))) CHECK(taken.insert(p.slot).second, "%s shares its slot", p.file.c_str());
    }
}

void every_hunter_has_a_card() {
    for (size_t i = 0; i < hunter_kinds.size(); ++i) CHECK(hunter_bust(int(i)).picture != kNoPicture, "run art/characters/tools/cards.py for %s", hunter_kinds[i].id.c_str());
}

// The menus fit a picture into its place by the size the catalogue gives, so a wrong one would stretch it.
void pictures_have_the_size_the_catalogue_gives() {
    std::vector<PictureFile> all(picture_files().begin(), picture_files().end());
    for (const char* hunter : {"marshal", "nonna", "tinker", "harbormaster", "strongman", "lookout", "gatecrasher", "detective", "blackbeard", "oldcrow", "noname", "sniper"}) {
        const std::vector<PictureFile> theirs = pictures_of_hunter(hunter);
        CHECK(theirs.size() == 2 + glove_table().size(), "%s has %zu pictures", hunter, theirs.size());
        all.insert(all.end(), theirs.begin(), theirs.end());
    }
    for (const PictureFile& p : all) {
        if (!p.file.ends_with(".webp")) continue;
        unsigned char head[30] = {};
        std::ifstream(PH_CONTENT "/ui/pictures/" + p.file, std::ios::binary).read(reinterpret_cast<char*>(head), sizeof head);
        // See-through WebP files start with a VP8X part, which holds both sizes less one, low byte first.
        CHECK(!std::memcmp(head + 12, "VP8X", 4), "%s", p.file.c_str());
        const auto size = [&](int at) { return 1 + head[at] + head[at + 1] * 256 + head[at + 2] * 65536; };
        CHECK(size(24) == int(p.width) && size(27) == int(p.height), "%s is %d x %d", p.file.c_str(), size(24), size(27));
    }
}

// The ids are saved with the player's choices and sent to the others in a match.
void gloves_keep_their_ids() {
    const char* const ids[] = {"kraken-gloves", "sapphire-gloves", "scarab-gloves", "quench-gloves", "maestro-gloves", "shard-gloves"};
    CHECK(glove_table().size() >= std::size(ids), "%zu pairs", glove_table().size());
    for (int i = 0; i < int(std::size(ids)); ++i) CHECK(find_glove(ids[i]) == i, "%s", ids[i]);
    CHECK(find_glove("own-marshal") == -1 && find_glove("") == -1, "a Hunter's own pair is not in the list");
    std::set<PictureId> seen;
    for (int g = -1; g < int(glove_table().size()); ++g)
        for (PictureId p : {glove_picture(g, "marshal"), glove_picture_in_hand(g, "marshal")}) CHECK(p != kNoPicture && seen.insert(p).second, "pair %d needs two pictures of its own", g);
}

// Every screen, on different displays and with the options that change the layout.
void every_screen_draws() {
    const float2 sizes[] = {{1440, 900}, {2560, 1080}, {1280, 960}, {3456, 2160}};
    for (const std::string& scene : SampleMatch::scenes())
        for (float2 size : sizes)
            for (int option = 0; option < 3; ++option) {
                Game g;
                g.pixels = size;
                g.ui.settings.text_size = option == 1 ? 2 : 0;
                g.ui.settings.solid_panels = g.ui.settings.reduce_motion = option == 2;
                g.open(scene.c_str());
                const auto& shapes = g.ui.painter().shapes();
                CHECK(shapes.size() > 5, "%s drew %zu shapes", scene.c_str(), shapes.size());
                for (const UiShape& s : shapes) {
                    const float n = s.rect.x + s.rect.y + s.rect.z + s.rect.w + s.turn.x + s.turn.y + s.turn.z + s.form.x + s.form.y + s.form.z + s.form.w + s.edge.x + s.edge.y;
                    if (std::isfinite(n) && s.rect.z >= 0 && s.rect.w >= 0) continue;
                    CHECK(false, "%s at %.0f x %.0f has a broken shape of kind %u", scene.c_str(), size.x, size.y, s.kind);
                    break;
                }
            }
}

// The mark beside the ammunition is there for as long as such a weapon is in the hands. The words with the key go again.
void a_selector_shows_where_it_stands() {
    Game g;
    g.open("hunter-hunt");
    HudState hud = g.match.hud();
    hud.hunter.reloading = false, hud.hunter.slots[size_t(hud.hunter.held)].loaded = hud.hunter.slots[size_t(hud.hunter.held)].magazine;
    const auto shapes = [&](float seconds) {
        for (int i = 0; i < int(std::ceil(seconds / kFrame)); ++i) g.ui.update(kFrame, g.pixels, g.match.menu(), hud);
        return g.ui.painter().shapes().size();
    };
    const size_t without = shapes(3);
    hud.hunter.selector = true;
    const size_t named = shapes(0.5f), mark = shapes(3);
    CHECK(mark == without + 6 && named > mark + 5, "%zu shapes without a selector, %zu with its words and %zu with the mark alone", without, named, mark);
    hud.hunter.full_auto = true;
    CHECK(shapes(0.5f) > mark + 5 && shapes(3) == mark, "the words come back with every change");
}

// Even if the match were to hand over a living Prop's form by mistake, a Hunter must not see it.
void hunters_never_see_a_living_props_form() {
    for (const char* scene : {"hunter-hiding", "hunter-hunt", "hunter-whistle", "hunter-frenzy", "scoreboard"}) {
        Game honest;
        honest.open(scene);
        HudState told = honest.match.hud();
        Interface &a = honest.ui, b{atlas};
        CHECK(told.team == Team::kHunters, "%s", scene);
        int props = 0;
        for (HudPlayer& p : told.players)
            if (p.team == Team::kProps && p.alive) p.form = find_form("wine-barrel"), p.health = 17, ++props;
        CHECK(props > 0, "%s has %d living Props", scene, props);
        const bool before = shows(a.painter().shapes(), form_picture(find_form("wine-barrel")));
        a.update(0, honest.pixels, honest.match.menu(), honest.match.hud());
        const std::vector<UiShape> without = a.painter().shapes();
        a.update(0, honest.pixels, honest.match.menu(), told);
        CHECK(same(without, a.painter().shapes()), "%s changed when it was told a living Prop's form", scene);
        CHECK(!before, "%s shows a wine barrel", scene);
    }
}

// While Props hide, whatever a waiting Hunter opens keeps the map covered.
// A small Prop stands low in the middle of the picture, whether it is yours or a teammate's you watch.
void nothing_covers_your_prop() {
    for (const char* scene : {"prop-hunt", "prop-locked", "prop-whistle", "prop-hit", "prop-popped"})
        for (int text = 0; text < 3; ++text)
            for (const bool pad : {false, true}) {
                Game g;
                g.ui.settings.text_size = text;
                g.open(scene);
                if (pad) g.press(Key::kPadL3);
                int over = 0;
                for (const UiShape& s : g.ui.painter().shapes()) {
                    const bool whole_screen = s.rect.z >= 700;  // Shade, and the red edges when hurt.
                    // Points at where a shot came from. Its box is the whole circle around the aim point.
                    const bool around_aim = s.kind == PH_UI_ARC && s.rect.x == 720 && s.rect.y == 450;
                    over += !whole_screen && !around_aim && s.rect.x + s.rect.z > 600 && s.rect.x - s.rect.z < 780 && s.rect.y + s.rect.w > 560;
                }
                CHECK(over == 0, "%s with text size %d has %d shapes over the Prop", scene, text, over);
            }
}

void waiting_hunters_see_no_map() {
    Game g;
    g.open("hunter-hiding");
    auto covered = [&] {
        // The first shape is the mist, over the whole screen, showing only a very blurred world.
        const UiShape& s = g.ui.painter().shapes().front();
        return s.kind == PH_UI_VEIL && s.turn.w == 1 && s.turn.z > 0.99f && s.extra.x > 2;
    };
    CHECK(covered(), "waiting");
    for (Screen screen : {Screen::kPause, Screen::kSettings, Screen::kLoadout, Screen::kHunters}) {
        g.ui.show(screen);
        for (int i = 0; i < 40; ++i) {
            g.run(kFrame);
            CHECK(covered(), "screen %d, frame %d", int(screen), i);
        }
    }
    for (int page = 0; page < int(SettingsPage::kCount); ++page) {
        g.ui.show_settings(SettingsPage(page));
        for (int i = 0; i < 40; ++i) {
            g.run(kFrame);
            CHECK(covered(), "settings page %d, frame %d", page, i);
        }
    }
}

// From the main menu into a match, and out again, without touching the mouse.
void the_keyboard_reaches_everything() {
    Game g;
    g.run();
    CHECK(g.ui.screen() == Screen::kMain && g.ui.wants_pointer(), "starts at the main menu");
    g.press(Key::kReturn);
    CHECK(g.ui.screen() == Screen::kPlay, "Return on Play");
    g.press(Key::kEscape);
    CHECK(g.ui.screen() == Screen::kMain, "Escape goes back");
    g.press(Key::kDown), g.press(Key::kReturn);
    CHECK(g.ui.screen() == Screen::kLoadout, "one down is Loadout");
    g.press(Key::kEscape);
    g.press(Key::kReturn), g.press(Key::kReturn);
    CHECK(g.was_asked(Request::What::kFindMatch) && g.ui.screen() == Screen::kMain, "Return on Play looks for a match");
    for (int i = 0; i < 60 && g.ui.screen() != Screen::kLobby; ++i) g.run(1);
    CHECK(g.ui.screen() == Screen::kLobby, "a lobby opens");
    g.press(Key::kReturn);
    CHECK(g.was_asked(Request::What::kReady), "Return in the lobby is Ready");
    for (int i = 0; i < 60 && g.ui.screen() != Screen::kMatch; ++i) g.run(1);
    CHECK(g.ui.screen() == Screen::kMatch, "the match begins");
    g.press(Key::kEscape);
    CHECK(g.ui.screen() == Screen::kPause || g.ui.screen() == Screen::kMatch, "Escape pauses");
}

// What is drawn in the frame in which the player leaves a screen is still all of that screen. Anything less is a flicker.
void screens_leave_whole() {
    struct Way {
        const char *scene, *what;
        Key key;
        float2 at = {-1, -1};                     // Where the pointer is, for a click.
    };
    std::vector<Way> ways = {{"play", "a click on Back", Key::kMouseLeft, {66, 64}}, {"loadout", "a click on the Hunter", Key::kMouseLeft, {92, 170}},
                             {"pause", "a click on Back to the match", Key::kMouseLeft, {720, 350}}, {"main", "Return", Key::kReturn}};
    for (const char* scene : {"play", "loadout", "loadout-gloves", "hunters", "settings-graphics", "settings-controls", "settings-accessibility", "pause"})
        ways.push_back({scene, "Esc", Key::kEscape}), ways.push_back({scene, "the right button", Key::kPadRight});
    for (const Way& way : ways) {
        Game g;
        g.open(way.scene);
        // Another key of the same kind first, for the hints and the line around what has the focus.
        if (way.at.x >= 0) g.point(way.at);
        else g.press(way.key == Key::kPadRight ? Key::kPadL3 : Key::kZ);
        g.run();
        const Screen from = g.ui.screen();
        const size_t whole = g.ui.painter().shapes().size();
        const Interface::OnShow live = g.ui.on_show();
        g.ui.handle({.what = InputEvent::What::kPress, .key = way.key});
        g.ui.handle({.what = InputEvent::What::kRelease, .key = way.key});
        for (int frame = 0; frame < 3; ++frame) {
            g.run(kFrame);
            const size_t now = g.ui.painter().shapes().size();
            CHECK(now >= whole, "%s, %s: %zu shapes, and %zu in frame %d after it", way.scene, way.what, whole, now, frame + 1);
            const bool to_hunter = g.ui.screen() == Screen::kHunters;  // Who then takes the place of the weapon.
            CHECK(frame || to_hunter || (g.ui.on_show().weapon == live.weapon && g.ui.on_show().hunter == live.hunter), "%s, %s: what is drawn live is gone", way.scene, way.what);
        }
        CHECK(g.ui.screen() != from, "%s, %s: leaves", way.scene, way.what);
    }
}

void controller_reaches_everything() {
    Game g;
    g.run();
    g.press(Key::kPadBottom);
    CHECK(g.ui.screen() == Screen::kPlay, "the bottom button opens Play");
    g.press(Key::kPadRight);
    CHECK(g.ui.screen() == Screen::kMain, "the right button goes back");
    g.press(Key::kPadBottom), g.press(Key::kPadTop);
    CHECK(g.was_asked(Request::What::kFindMatch), "the top button is the main action");
}

void gloves_can_be_worn() {
    Game g;
    const auto changed = [&g] {
        int value = -1;
        for (const Request& r : std::exchange(g.asked, {}))
            if (r.what == Request::What::kLoadoutChanged) value = r.value;
        return value;
    };
    g.open("loadout");
    changed();
    CHECK(g.ui.profile.gloves == -1, "a new player wears the Hunter's own");
    g.press(Key::k4);
    CHECK(shows(g.ui.painter().shapes(), glove_picture(5, {})), "the fourth slot lists them");
    g.press(Key::kRight);
    CHECK(g.ui.profile.gloves == -1 && changed() == -1, "moving to a pair does not put it on");
    g.press(Key::kReturn);
    CHECK(g.ui.profile.gloves == 0 && changed() == 3, "Return puts on the first pair, not %d", g.ui.profile.gloves);
    g.press(Key::kReturn);
    CHECK(g.ui.profile.gloves == 0 && changed() == -1, "they are on already");
    g.press(Key::kLeft), g.press(Key::kReturn);
    CHECK(g.ui.profile.gloves == -1 && changed() == 0, "and the Hunter's own again");

    // Arms and own pair are those of the Hunter who was chosen. One without such pictures does not borrow another's.
    for (const char* hunter : {"marshal", "nonna", "somebody-new"}) {
        g.ui.profile.hunter = hunter;
        const bool pictured = !pictures_of_hunter(hunter).empty();
        CHECK(pictured == (hunter != std::string("somebody-new")), "%s", hunter);
        for (int pair : {-1, 0}) {
            g.ui.profile.gloves = pair;
            g.open("loadout-gloves-close");
            const auto in_hand = [&] { return shows(g.ui.painter().shapes(), glove_picture_in_hand(pair, "marshal")); };
            CHECK(!in_hand() && shows(g.ui.painter().shapes(), glove_picture(pair, "marshal")) == (pictured || pair >= 0), "%s wears someone else's", hunter);
            for (Key k : {Key::kH, Key::kPadLeft}) {
                g.press(k);
                CHECK(in_hand() == pictured, "%s has someone else's hands", hunter);
                g.press(k);
                CHECK(!in_hand(), "and back");
            }
        }
    }
}

// A closer look shows a weapon on its own or in the player's hands, and looks it over there with one press or two.
void weapons_are_seen_in_the_hands() {
    Game g;
    g.ui.profile.hunter = "nonna", g.ui.profile.gloves = 2, g.ui.profile.glove_wear = 0.4f;
    g.open("loadout-close");
    g.ui.hunter_shown = 1;
    g.run(0.1f);
    const auto on = [&g] { return g.ui.on_show(); };
    CHECK(on().weapon >= 0 && !on().in_hands && on().arms.empty(), "on its own first");
    for (Key k : {Key::kH, Key::kPadLeft}) {
        g.press(k);
        CHECK(on().in_hands && on().arms == "nonna" && on().gloves == glove_choice(2, 0.4f), "in the hands of %s", on().arms.c_str());
        g.press(k);
        CHECK(!on().in_hands, "and back");
    }
    g.press(Key::kH);
    // Only the window shows them, and nothing is stretched.
    for (float2 size : {float2{1440, 900}, float2{2560, 1080}, float2{1280, 960}}) {
        g.pixels = size;
        g.run(0.1f);
        int windows = 0;
        for (const UiShape& s : g.ui.painter().shapes())
            if (s.kind == PH_UI_PICTURE && (s.picture & 0xFF) == kHunterOnShow) ++windows;
        const Rect all = on().screen, room = on().room;
        CHECK(windows == 1 && room.x > all.x && room.right() < all.right() && room.y > all.y && room.bottom() < all.bottom(), "%d windows", windows);
    }
    g.pixels = {1440, 900};
    g.run(0.1f);

    for (Key k : {Key::kF, Key::kPadR2}) {
        g.run(12);
        const int before = on().looks;
        g.press(k);
        CHECK(on().looks == before + 1 && !on().shows, "one press turns it over");
        g.run(1), g.press(k);
        CHECK(on().looks == before + 2 && !on().shows, "and so does another one later");
        g.press(k);
        CHECK(on().looks == before + 3 && on().shows, "two in a row begin the show inspection");
        g.press(k), g.run(3), g.press(k);
        CHECK(on().looks == before + 3 && on().shows, "which nothing starts again");
    }
    // The button does the same, and the switch can be clicked too.
    g.run(12);
    const int before = on().looks;
    g.point({848, 778}), g.press(Key::kMouseLeft);
    CHECK(on().looks == before + 1 && !on().shows, "the button looks it over");
    g.press(Key::kMouseLeft);
    CHECK(on().looks == before + 2 && on().shows, "twice for the show inspection");
    g.point({590, 778}), g.press(Key::kMouseLeft);
    CHECK(!on().in_hands, "the switch puts it away");
    g.point({848, 778}), g.press(Key::kMouseLeft);
    CHECK(on().in_hands && on().looks == before + 3 && !on().shows, "from there the button takes it into the hands");

    // The light is the player's to change meanwhile.
    const float light = on().light;
    g.ui.handle({.what = InputEvent::What::kPress, .key = Key::kL}), g.run(0.5f), g.ui.handle({.what = InputEvent::What::kRelease, .key = Key::kL}), g.run(0.5f);
    CHECK(on().light > light + 20, "the light stays");
    // Back to where the skins are, and then out.
    const int weapon = on().weapon;
    g.press(Key::kEscape), g.run();
    CHECK(g.ui.screen() == Screen::kLoadout && !on().in_hands && on().weapon == weapon, "one step back shows it with its skins");
    g.press(Key::kEscape), g.run();
    CHECK(!on().anything(), "nothing is drawn elsewhere");
}

// Only the pictures of one Hunter are loaded, so another's have to fit into the same places.
void hunters_take_turns_with_their_pictures() {
    const std::vector<PictureFile> first = pictures_of_hunter("marshal"), second = pictures_of_hunter("nonna");
    CHECK(first.size() == second.size(), "%zu and %zu", first.size(), second.size());
    for (size_t i = 0; i < first.size(); ++i) {
        CHECK(first[i].slot == second[i].slot && first[i].width == second[i].width && first[i].height == second[i].height, "%s", second[i].file.c_str());
        CHECK(first[i].file != second[i].file, "%s", second[i].file.c_str());
    }
}

// Every weapon offers the skins that are for it and no others, and the keys keep the one they are on in view.
void every_weapon_offers_its_own_skins() {
    for (int weapon = 0; weapon < int(weapon_table().size()); ++weapon) {
        const int count = int(std::count_if(finish_table().begin(), finish_table().end(), [&](const Finish& f) { return std::string_view(weapon_table()[size_t(weapon)].id) == f.weapon; }));
        Game g;
        g.ui.carry(weapon);
        g.ui.profile.finish[weapon] = -1;
        g.open("loadout");
        g.press(Key::kLeft);                      // The keys are on the plain one.
        std::set<int> worn;
        for (int i = 0; i <= count; ++i) {
            // Two in a row. The next one is beside this one, or below and to the left.
            if (i % 2) g.press(Key::kRight);
            else if (i) g.press(Key::kDown);
            if (i && i % 2 == 0 && i < count) g.press(Key::kLeft);  // The last one is alone in its row.
            g.press(Key::kReturn);
            const int on = g.ui.profile.finish[weapon];
            CHECK((i == 0) == (on < 0) && worn.insert(on).second, "%s gets finish %d for the second time", weapon_table()[size_t(weapon)].id, on);
            CHECK(on < 0 || std::string_view(weapon_table()[size_t(weapon)].id) == finish_table()[size_t(on)].weapon, "%s is not for %s", finish_table()[size_t(on)].id, weapon_table()[size_t(weapon)].id);
            CHECK(g.ui.on_show().weapon == weapon && g.ui.on_show().finish == skin_choice(on, g.ui.profile.wear[weapon]), "it is not on show");
            g.run(0.8f);
            const Cutout look = weapon_look(weapon, on);
            bool whole = false;                   // Its picture on a tile, not only the one on the left.
            for (const UiShape& s : g.ui.painter().shapes())
                whole |= s.kind == PH_UI_PICTURE && s.picture == look.picture && near(s.extra.x, look.part.x, 1e-5f) && near(s.extra.y, look.part.y, 1e-5f) && s.rect.x > 1030 && s.rect.y - s.rect.w > 120 && s.rect.y + s.rect.w < 810;
            CHECK(whole, "the tile of finish %d is off the screen", on);
        }
        CHECK(int(worn.size()) == count + 1, "%s can only have %zu finishes", weapon_table()[size_t(weapon)].id, worn.size());
        for (int other = 0; other < int(weapon_table().size()); ++other) CHECK(other == weapon || g.ui.profile.finish[other] < 0, "another weapon changed too");
        Settings s;
        Profile back;
        read_text(to_text(s, g.ui.profile), s, back);
        CHECK(back.finish[weapon] == g.ui.profile.finish[weapon], "it is not saved");
        const auto sent = card_of(g.ui.profile, "Eve").outfit.weapons[size_t(weapon)].id;
        CHECK(sent == finish_table()[size_t(g.ui.profile.finish[weapon])].id, "the match gets '%s'", sent.c_str());
    }
}

// Each skin has a place of its own in the sheet of its barrel, with room around it. So has every plain weapon.
void every_look_has_its_own_place() {
    std::vector<Cutout> all;
    for (int w = 0; w < int(weapon_table().size()); ++w)
        for (int f = -1; f < int(finish_table().size()); ++f) {
            const Cutout look = weapon_look(w, f);
            if (f >= 0 && std::string_view(weapon_table()[size_t(w)].id) != finish_table()[size_t(f)].weapon) {
                CHECK(look.picture == kNoPicture, "%s has a picture with %s", weapon_table()[size_t(w)].id, finish_table()[size_t(f)].id);
                continue;
            }
            const float4 a = look.part;
            CHECK(a.x > 0 && a.y > 0 && a.z < 1 && a.w < 1 && a.z > a.x && a.w > a.y, "weapon %d, finish %d is outside", w, f);
            CHECK(look.picture != kNoPicture, "weapon %d, finish %d is not drawn yet: see art/weapons/game_pictures.py", w, f);
            for (const Cutout& other : all)
                if (const float4 b = other.part; other.picture == look.picture) CHECK(a.z < b.x || b.z < a.x || a.w < b.y || b.w < a.y, "weapon %d, finish %d shares its place", w, f);
            all.push_back(look);
        }
}

// What the player chose in the menus is what everyone sees in the match.
void choices_reach_the_match() {
    Profile p;
    CHECK(card_of(p, "Eve").outfit.gloves.id.empty(), "a new player wears the Hunter's own");
    p.hunter = "nonna", p.gloves = 3, p.glove_wear = 0.3f, p.prop.which = {1, 5, 6};
    const Outfit o = card_of(p, "Eve").outfit;
    CHECK(o.prop == p.prop && o.hunter == "nonna" && o.gloves.id == "quench-gloves" && o.gloves.wear == 0.3f, "%s wears %s", o.hunter.c_str(), o.gloves.id.c_str());
}

// The menus leave the world behind them alone. Only the screens for choosing a Hunter and a map cover all of it, once they are there.
void menus_show_the_world_behind() {
    for (const char* scene : {"main", "loadout", "loadout-weapons", "loadout-close", "settings-graphics", "lobby", "hunter-hunt", "pause"}) {
        Game g;
        g.open(scene);
        CHECK(g.ui.behind().picture == kNoPicture, "%s hides the world", scene);
    }
    for (float2 size : {float2{1440, 900}, float2{2560, 1080}, float2{1280, 960}}) {
        Game g;
        g.pixels = size;
        for (const auto& [screen, picture] : {std::pair(Screen::kHunters, kHunterPlace), std::pair(Screen::kPlay, map_picture(MapId::kVillage))}) {
            g.open("main");
            g.ui.show(screen);
            g.run(kFrame);
            CHECK(g.ui.behind().picture == kNoPicture, "the world goes before the screen has come");
            g.run();
            const Interface::Behind b = g.ui.behind();
            CHECK(b.picture == picture, "nobody sees the world, but it is drawn");
            const float wide = (b.part.z - b.part.x) * 1600, tall = (b.part.w - b.part.y) * 1000;
            CHECK(b.part.x >= 0 && b.part.y >= 0 && b.part.z <= 1.0001f && b.part.w <= 1.0001f && std::fabs(wide / tall - size.x / size.y) < 0.01f, "it is stretched");
        }
    }
}

// One press for one map, more for more, and back to any of them.
void maps_are_picked() {
    const auto bit = [](MapId map) { return 1u << int(map); };
    Game g;
    g.open("play");
    CHECK(g.ui.profile.maps == kAnyMap, "it starts with any map");
    g.click("Toy Workshop");
    CHECK(g.ui.profile.maps == bit(MapId::kWorkshop), "the first press picks only that map, not %x", g.ui.profile.maps);
    g.run(1);
    CHECK(g.ui.behind().picture == map_picture(MapId::kWorkshop), "the map that is pointed at fills the screen");
    g.click("Coral Lido");
    CHECK(g.ui.profile.maps == (bit(MapId::kWorkshop) | bit(MapId::kLido)), "the next one joins it");
    const uint32_t two = g.ui.profile.maps;
    g.click("Any map");
    CHECK(g.ui.profile.maps == kAnyMap, "any map");
    g.click("2 picked");
    CHECK(g.ui.profile.maps == two, "what was picked is kept");
    g.click("Toy Workshop"), g.click("Coral Lido");
    CHECK(g.ui.profile.maps == kAnyMap, "with none left it is any map again");
    for (int m = 0; m < kMapCount; ++m) g.click(map_name(MapId(m)));
    CHECK(g.ui.profile.maps == kAnyMap, "all of them is any map");

    // A match with friends has a map of its own, and leaves the others as they were.
    g.click("Redrock Gulch"), g.click("Private match"), g.click("Frozen Layover"), g.run();
    CHECK(g.ui.profile.friends_map == int(MapId::kLayover) && g.ui.profile.maps == bit(MapId::kGulch), "one map for friends");
    g.click("Open lobby");
    CHECK(g.was_asked(Request::What::kHostMatch), "a lobby");

    // With the keys: the first press shows where it is, then they move, and the picture follows. The list does too.
    Game keys;
    keys.open("play-many");
    for (int n = 0; n < 6; ++n) keys.press(Key::kDown);
    keys.run(1);
    const size_t rows = keys.ui.painter().shapes().size();
    keys.press(Key::kSpace), keys.run();
    CHECK(rows > 0 && std::popcount(keys.ui.profile.maps) == 1 && keys.ui.behind().picture == map_picture(MapId(std::countr_zero(keys.ui.profile.maps))), "Space picks the one with the focus");
}

// Where only blurred copies of the world show, it can be drawn with fewer pixels.
void blurred_worlds_are_known() {
    for (float2 size : {float2{1440, 900}, float2{3456, 2160}, float2{2560, 1080}}) {
        const auto least = [&](const char* scene) {
            Game g;
            g.pixels = size;
            g.open(scene);
            return g.ui.painter().least_blur();
        };
        for (const char* scene : {"loadout", "loadout-weapons", "loadout-close", "lobby"}) CHECK(least(scene) >= 2, "%s needs copy %d at %.0f x %.0f", scene, least(scene), double(size.x), double(size.y));
        // A weapon in the hands has a sharper world behind it. On a large screen that is still blurred enough.
        for (const char* scene : {"loadout-in-hand", "loadout-gloves-in-hand"}) CHECK((least(scene) >= 2) == (size.y > 1700), "%s needs copy %d at %.0f x %.0f", scene, least(scene), double(size.x), double(size.y));
        // The world itself shows: everywhere, or through a window.
        for (const char* scene : {"main", "settings-graphics", "hunter-hunt"}) CHECK(least(scene) == 0, "%s hides the world", scene);
    }
    // Not before a screen covers it, and not once it begins to leave.
    Game g;
    g.open("main");
    g.ui.show(Screen::kLoadout);
    g.run(kFrame);
    CHECK(g.ui.painter().least_blur() == 0, "the main menu still shows");
    g.run();
    CHECK(g.ui.painter().least_blur() >= 2, "the main menu is gone");
    g.ui.show(Screen::kMain);
    g.run(kFrame);
    CHECK(g.ui.painter().least_blur() == 0, "the main menu is on its way back");
}

void talking_has_to_be_turned_on() {
    Game g;
    g.open("hunter-hunt");
    g.heard.clear();
    const auto hold = [&](bool down) { g.ui.handle({.what = down ? InputEvent::What::kPress : InputEvent::What::kRelease, .key = Key::kV}), g.run(0.1f); };
    hold(true);
    CHECK(g.ui.settings.team_voice == 0 && g.ui.talks() && std::count(g.heard.begin(), g.heard.end(), Cue::kMessage) == 1, "nothing says that team voice is off");
    hold(false);
    CHECK(!g.ui.talks(), "the key came up");
    g.ui.settings.team_voice = 1;
    g.heard.clear();
    hold(true);
    CHECK(g.ui.talks() && g.heard.empty(), "a note about something that works");
    g.ui.handle({.what = InputEvent::What::kLoseFocus});
    CHECK(!g.ui.talks(), "the key counts as held in another app");
    g.open("main");
    hold(true);
    CHECK(!g.ui.talks(), "talking to nobody in the main menu");
    // Settings from before there was a choice to make say nothing about it.
    Settings s;
    read_text("team-voice 1\n", s, g.ui.profile);
    CHECK(s.team_voice == 0, "old settings turn the microphone on");
}

// The last catch comes before the results of a match. Until those are up, nothing needs the pointer and Escape pauses.
void results_wait_for_the_last_catch() {
    Game g;
    g.open("last-catch");
    HudState hud = g.match.hud();
    hud.stage = Stage::kMatchOver;
    const auto run = [&] {
        for (int i = 0; i < 40; ++i) g.ui.update(kFrame, g.pixels, g.match.menu(), hud);
    };
    run();
    CHECK(g.ui.screen() == Screen::kMatch && !g.ui.wants_pointer(), "a replay needs no pointer");
    const size_t during = g.ui.painter().shapes().size();
    CHECK(shows(g.ui.painter().shapes(), form_picture(hud.replay.form)), "it does not show what they were");
    hud.dark = 1;
    run();
    CHECK(g.ui.painter().shapes().size() == during + 1, "the picture does not go dark");
    hud.dark = 0;
    hud.replay = {};
    run();  // The headline.
    CHECK(!g.ui.wants_pointer(), "a headline needs no pointer");
    g.ui.handle({.what = InputEvent::What::kPress, .key = Key::kEscape});
    run();
    CHECK(g.ui.screen() == Screen::kPause && g.ui.wants_pointer(), "Escape does not pause");
    hud.results_age = 0.5f;
    run();
    CHECK(g.ui.screen() == Screen::kMatch && g.ui.wants_pointer(), "the results do not come up");
}

void losing_focus_pauses() {
    Game g;
    g.open("hunter-hunt");
    CHECK(!g.ui.wants_pointer(), "the match has the mouse");
    g.ui.handle({.what = InputEvent::What::kLoseFocus});
    g.run();
    CHECK(g.ui.screen() == Screen::kPause && g.ui.wants_pointer(), "another app came to the front");
}

void codes_can_be_entered() {
    auto join = [](Game& g) {
        g.press(Key::kReturn);
        for (const Request& r : g.asked)
            if (r.what == Request::What::kJoinMatch) return r.text;
        return std::string();
    };
    auto ready = [](Game& g) {
        g.run();
        g.ui.enter_text(kCode);
        g.press(Key::kP);
        g.ui.enter_text("");
    };
    {
        Game g;
        ready(g);
        CHECK(!g.ui.wants_text(), "it opens on Invite, and ignores what was typed before");
        g.ui.enter_text(kCode);
        g.run();
        CHECK(g.ui.wants_text(), "pasting moves to Join");
        CHECK(join(g) == kCode, "a code pasted alone");
        g.run();
        CHECK(!g.ui.wants_text() && g.match.menu().joining, "joining");
    }
    {
        Game g;
        ready(g);
        g.ui.enter_text("Come and join me 12! k7qf-2mxa-9ptd-4whb-8jrc-5nve (Village Plaza)");
        CHECK(join(g) == kCode, "a code inside a message");
    }
    {
        Game g;
        ready(g);
        for (const char* c = "k7qf 2mxa 9ptd 4whb 8jrc 5nvX"; *c; ++c) {
            const char one[] = {*c, 0};
            if (*c == ' ') g.press(Key::kSpace);
            g.ui.enter_text(one);
        }
        g.press(Key::kDelete);
        CHECK(join(g).empty(), "one letter short does not join");
        g.ui.enter_text("e");
        CHECK(join(g) == kCode, "a code typed by hand");
    }
    {
        Game g;
        ready(g);
        g.ui.enter_text("\xC3\xA9\xEF\x9C\x80 -\n");  // An accented letter and an arrow key.
        CHECK(!g.ui.wants_text(), "nothing in there belongs in a code");
        g.press(Key::kReturn);
        g.run();
        CHECK(g.was_asked(Request::What::kInvite), "Return opens a lobby");
    }
}

void inviting_shows_a_code() {
    Game g;
    g.open("friends-invite");
    g.press(Key::kReturn);
    CHECK(std::any_of(g.asked.begin(), g.asked.end(), [](const Request& r) { return r.what == Request::What::kCopyInvite && r.text == kCode; }), "Return copies the code");
    g.press(Key::kEscape);
    CHECK(g.ui.screen() == Screen::kLobby && !g.was_asked(Request::What::kLeaveMatch), "Escape closes the panel and stays in the lobby");
    g.press(Key::kEscape);
    CHECK(g.was_asked(Request::What::kLeaveMatch), "the next one leaves");
}

void a_short_code_is_enough_online() {
    Game g;
    g.open("friends-online-invite");
    g.press(Key::kReturn);
    CHECK(std::any_of(g.asked.begin(), g.asked.end(), [](const Request& r) { return r.what == Request::What::kCopyInvite && r.text == "https://play.example.com/j/K7QF2M"; }), "Return copies the link");

    // Typed, pasted, and in every kind of message a friend may send.
    for (const char* text : {"k7qf2m", " K7QF2M\n", "Join my lobby! https://play.example.com/j/K7QF2M", "https://play.example.com/j/K7QF2M?from=chat", "fistful://join/K7QF2M", "The code is K7QF2M, come quickly"}) {
        Game j;
        j.open("friends-online-join");
        j.asked.clear();
        j.ui.enter_text(text);
        j.run(0.2f);
        j.press(Key::kReturn);
        CHECK(std::any_of(j.asked.begin(), j.asked.end(), [](const Request& r) { return r.what == Request::What::kJoinMatch && r.text == "K7QF2M"; }), "'%s' is not taken for the code", text);
    }
    // One for the same network still works, and too few letters do not.
    Game j;
    j.open("friends-online-join");
    j.press(Key::kReturn);
    CHECK(!j.was_asked(Request::What::kJoinMatch), "four letters are no code");
    j.ui.enter_text(kCode);
    j.run(0.2f);
    j.press(Key::kReturn);
    CHECK(std::any_of(j.asked.begin(), j.asked.end(), [](const Request& r) { return r.what == Request::What::kJoinMatch && r.text == kCode; }), "the long code");

    Game off;
    off.open("friends-join");
    off.ui.open_friends(true, "K7QF2M");
    off.run(0.2f);
    off.press(Key::kReturn);
    CHECK(!off.was_asked(Request::What::kJoinMatch), "without servers a short code leads nowhere");
}

void problems_are_shown_once() {
    Game g;
    g.run();
    g.match.menu().problem = "The connection was lost.";
    g.run();
    CHECK(g.ui.dialog_open(), "the message opens");
    g.press(Key::kReturn);
    g.run();
    CHECK(!g.ui.dialog_open(), "OK closes it, and the same problem does not come back");
    CHECK(g.ui.screen() == Screen::kMain, "still at the main menu");
    // Trying again clears it. The same thing goes wrong before the next frame.
    g.ui.open_friends(true, "K7QF2MXA9PTD4WHB8JRC5NVE");
    g.run();
    g.press(Key::kReturn);
    CHECK(g.was_asked(Request::What::kJoinMatch), "joining");
    g.match.menu().problem = "The connection was lost.";
    g.run();
    CHECK(g.ui.dialog_open() && !g.ui.wants_text(), "the same problem again is news");
}


int asked_for_a_hunter(Game& g) {
    int times = 0;
    for (const Request& r : std::exchange(g.asked, {})) times += r.what == Request::What::kLoadoutChanged && r.value == 4;
    return times;
}

// Looking at a Hunter and choosing one are separate.
void a_hunter_can_be_chosen() {
    Game g;
    const auto on_show = [&g] { return g.ui.on_show().hunter; };
    const int count = int(hunter_kinds.size());
    CHECK(count >= 4, "%d Hunters", count);
    g.ui.profile.hunter = hunter_kinds[1].id;
    g.open("loadout");
    CHECK(on_show() == -1, "nobody has to be drawn for the Loadout");
    g.point({92, 170});
    g.press(Key::kMouseLeft);
    g.run();
    CHECK(g.ui.screen() == Screen::kHunters && on_show() == 1, "it opens at your own, not at %d", on_show());
    CHECK(shows(g.ui.painter().shapes(), kHunterPlace) && !shows(g.ui.painter().shapes(), kHunterOnShow), "the Hunter is not ready yet");
    g.ui.hunter_shown = 1;
    g.run();
    CHECK(shows(g.ui.painter().shapes(), kHunterOnShow), "now they are");

    g.press(Key::kRight);
    CHECK(on_show() == 2, "right looks at the next one, not at %d", on_show());
    g.press(Key::kLeft), g.press(Key::kLeft), g.press(Key::kLeft);
    CHECK(on_show() == count - 1, "left goes round to the last, not to %d", on_show());
    g.press(Key::kPadEast);
    CHECK(on_show() == 0, "and back again");
    const int below = count > 8 ? 3 : 2;                             // More than eight stand three in a row.
    g.press(Key::kDown);
    CHECK(on_show() == below, "down is the card below, not %d", on_show());
    CHECK(g.ui.profile.hunter == hunter_kinds[1].id && !asked_for_a_hunter(g), "so far only looking");
    g.press(Key::kReturn);
    CHECK(g.ui.profile.hunter == hunter_kinds[size_t(below)].id && asked_for_a_hunter(g) == 1, "Return chooses");
    g.press(Key::kReturn);
    CHECK(!asked_for_a_hunter(g), "once");
    g.press(Key::kLeft), g.press(Key::kPadTop);
    CHECK(g.ui.profile.hunter == hunter_kinds[size_t(below - 1)].id && asked_for_a_hunter(g) == 1, "and so does the top button");

    g.point({130, 260}), g.press(Key::kMouseLeft);
    CHECK(on_show() == 0 && !asked_for_a_hunter(g), "a click on a portrait looks at them, not at %d", on_show());
    g.press(Key::kRight);
    CHECK(on_show() == 1, "the keys go on from there, not to %d", on_show());
    g.press(Key::kEscape);
    g.run();
    CHECK(g.ui.screen() == Screen::kLoadout && on_show() == -1, "Escape goes back to the Loadout");
    CHECK(g.ui.profile.hunter == hunter_kinds[size_t(below - 1)].id, "and keeps what was chosen");
}

// Hunters who come with a level are not in the list before.
void only_met_hunters_can_be_chosen() {
    Game g;
    g.ui.progress.everything = false;
    g.open("hunters");
    std::set<int> seen;
    for (size_t i = 0; i < hunter_kinds.size(); ++i) seen.insert(g.ui.on_show().hunter), g.press(Key::kRight);
    for (size_t i = 0; i < hunter_kinds.size(); ++i) CHECK(bool(seen.count(int(i))) == can_be(g.ui.progress, hunter_kinds[i]), "%s", hunter_kinds[i].name.c_str());
    CHECK(seen.size() == 6, "%zu to choose from", seen.size());
}

// Only what was earned can be put on, and each skin as worn as it is.
void only_earned_skins_can_be_worn() {
    Game g;
    g.ui.progress.everything = false;
    const int mp5 = find_weapon("mp5");
    g.ui.carry(mp5);
    g.open("loadout");
    const std::vector<OwnedSkin> skins = skins_for(g.ui.progress, mp5);
    CHECK(skins.size() == 4 && skins[0].look < 0, "%zu skins", skins.size());
    CHECK(finish_table()[size_t(skins[1].look)].rarity == Rarity::kEpic, "the rarest comes first, not %s", finish_table()[size_t(skins[1].look)].id);
    CHECK(skins[2].look == find_finish("mp5", "ruby") && near(skins[2].wear, 0.0942f, 1e-4f), "the less worn one of two");
    g.press(Key::kLeft);
    std::set<std::pair<int, float>> worn;
    for (size_t i = 0; i < skins.size(); ++i) {
        if (i % 2) g.press(Key::kRight);
        else if (i) g.press(Key::kDown);
        if (i && i % 2 == 0 && i + 1 < skins.size()) g.press(Key::kLeft);  // The last one is alone in its row.
        g.press(Key::kReturn);
        worn.insert({g.ui.profile.finish[mp5], g.ui.profile.wear[mp5]});
        CHECK(!take_off_unowned(g.ui.profile, g.ui.progress, hunter_kinds), "something was put on that is not theirs");
    }
    CHECK(worn.size() == skins.size(), "%zu could be worn", worn.size());

    // What was saved before levels came is taken off, once.
    Profile& p = g.ui.profile;
    p.finish[mp5] = find_finish("mp5", "nautilus"), p.wear[mp5] = 0.02f, p.gloves = 0, p.hunter = "lookout";
    CHECK(take_off_unowned(p, g.ui.progress, hunter_kinds) && p.finish[mp5] < 0 && p.gloves < 0 && p.hunter == hunter_kinds[0].id, "%d, %d, %s", p.finish[mp5], p.gloves, p.hunter.c_str());
    CHECK(!take_off_unowned(p, g.ui.progress, hunter_kinds), "twice");
    // So is one that is for another weapon, even when everything is there to try.
    Progress all;
    all.everything = true;
    p.finish[mp5] = find_finish("ak-47", "emerald");
    CHECK(take_off_unowned(p, all, hunter_kinds) && p.finish[mp5] < 0, "an AK-47's skin on the MP5");
    // One that was earned stays, also after saving.
    p.finish[mp5] = find_finish("mp5", "ruby"), p.wear[mp5] = 0.4418f, p.gloves = find_glove("scarab-gloves"), p.glove_wear = 0.0781f;
    Settings s;
    Profile back;
    read_text(to_text(s, p), s, back);
    Progress kept;
    read_text(to_text(g.ui.progress), kept);
    CHECK(!take_off_unowned(back, kept, hunter_kinds) && back.finish[mp5] == p.finish[mp5] && back.gloves == p.gloves, "an earned skin was lost");
}

const std::string kAnyBarrel(kFromLevel);

// From the scores to what they paid, to the barrels, to one of them, to what was in it.
void a_barrel_can_be_opened() {
    Game g;
    g.ui.progress.everything = false;
    int dice = 0;
    g.ui.chance = [&] { return uint64_t(++dice); };
    g.open("match-over");
    g.ui.progress.offer.clear(), g.ui.progress.barrels = {{kAnyBarrel, 2}};
    const size_t had = g.ui.progress.items.size();
    g.press(Key::kReturn);                        // Next.
    g.run(2.5f);
    CHECK(shows(g.ui.painter().shapes(), kLevelBadges) && g.ui.screen() == Screen::kMatch, "no levels");
    g.press(Key::kReturn), g.run();
    CHECK(g.ui.screen() == Screen::kBarrel && g.ui.progress.offer.empty() && !dice && shows(g.ui.painter().shapes(), kBarrels) && g.ui.progress.barrels_waiting() == 2, "no barrels to pick from");
    g.press(Key::kRight), g.run();                // Shows where the keys are.
    CHECK(g.shown("Open Dead Calm"), "the first of them");
    g.press(Key::kRight), g.run();                // The second of them.
    CHECK(!dice && g.shown("Open Bad Apple"), "looking at one opens it");
    g.press(Key::kReturn), g.run();
    CHECK(g.ui.progress.offer.size() == 3 && g.ui.progress.offer[0].from == "market" && g.ui.progress.barrels_waiting() == 1 && dice == 1 && g.was_asked(Request::What::kProgressChanged), "it did not open: %zu, %d", g.ui.progress.offer.size(), dice);
    g.ui.progress.offer[1] = {"mallet", "abalone", 0.1f, 7, 0, "market"};
    const std::vector<Item> offer = g.ui.progress.offer;

    // Leaving loses nothing, and does not roll again.
    g.press(Key::kEscape), g.run();
    CHECK(g.ui.screen() == Screen::kMatch, "back to what the match paid");
    g.press(Key::kReturn), g.run();
    CHECK(g.ui.screen() == Screen::kBarrel && g.ui.progress.offer == offer && g.ui.progress.barrels_waiting() == 1 && dice == 1, "another barrel was opened");

    g.point({320, 400}), g.press(Key::kMouseLeft);
    CHECK(std::count(g.heard.begin(), g.heard.end(), Cue::kPop) == 1, "no pop");
    g.press(Key::kMouseLeft), g.run();
    CHECK(g.ui.progress.offer.size() == 3, "nothing can be kept before all are open");
    g.press(Key::kSpace), g.run(1.5f);
    CHECK(std::count(g.heard.begin(), g.heard.end(), Cue::kPop) == 3, "Space pops the rest");
    g.point({720, 400}), g.press(Key::kMouseLeft), g.run();
    CHECK(g.ui.progress.offer.empty() && g.ui.progress.items.size() == had + 1, "nothing was kept");
    const Item& kept = g.ui.progress.items.back();
    CHECK(kept.look == offer[1].look && kept.weapon == offer[1].weapon && kept.wear == offer[1].wear && kept.day == g.match.menu().today && kept.from == "market", "the wrong one was kept");
    g.press(Key::kReturn), g.run();               // Wear it.
    CHECK(g.ui.screen() == Screen::kLoadout, "the Loadout shows it");
    CHECK(g.ui.profile.finish[find_weapon("mallet")] == find_finish("mallet", "abalone"), "it is not worn");
    CHECK(!take_off_unowned(g.ui.profile, g.ui.progress, hunter_kinds), "it is not theirs");
    g.press(Key::kEscape), g.run();
    CHECK(g.ui.screen() == Screen::kMatch && g.ui.wants_pointer(), "and back to the match");
}

// Anything in a barrel can be seen large before the barrel is open: a skin, gloves or a Hunter. That opens nothing and gives nothing.
void things_in_barrels_can_be_inspected() {
    Game g;
    g.open("barrel-look");
    const int ak = find_weapon("ak-47");
    CHECK(g.shown("AK-47 | Scarab") && g.ui.on_show().weapon == ak && g.ui.on_show().finish.id == std::string_view("scarab"), "no skin");
    g.press(Key::kH), g.run();
    CHECK(g.ui.on_show().in_hands, "it cannot be held");
    g.press(Key::kEscape), g.run();
    CHECK(g.shown("Pick a barrel") && g.ui.screen() == Screen::kBarrel && !g.ui.on_show().anything(), "no way back");

    const std::string mallet = std::string(weapon_table()[size_t(find_weapon("mallet"))].name) + " | Abalone";
    // With the keys alone, which are at the same thing again after that.
    g.open("barrel-pick");
    g.click("Dead Calm");
    for (int i = 0; i < 12 && !g.shown(mallet); ++i) g.press(i < 1 ? Key::kDown : Key::kRight);
    for (const char* times : {"once", "twice"}) {
        g.press(Key::kReturn), g.run();
        CHECK(!g.shown("Pick a barrel") && g.ui.on_show().weapon == find_weapon("mallet"), "%s: no mallet", times);
        g.press(Key::kEscape), g.run();
        CHECK(g.shown("Pick a barrel") && g.shown(mallet), "%s: the keys are lost", times);
    }

    g.open("barrel-look-gloves");
    CHECK(g.shown("Gloves | Kraken’s Reach"), "no gloves");
    g.open("barrel-look-hunter");
    CHECK(g.shown("The Gatecrasher") && hunter_kinds[size_t(g.ui.on_show().hunter)].id == "gatecrasher" && g.ui.behind().picture == kHunterPlace, "no Hunter");
    g.press(Key::kEscape), g.run();
    CHECK(g.shown("Pick a barrel") && g.ui.on_show().hunter < 0, "they stay");

    // Each of them, with the pointer.
    const Progress before = g.ui.progress;
    for (const BarrelKind& kind : barrel_kinds()) {
        g.ui.pick_barrel(find_barrel(kind.id)), g.run();
        for (int i = 0; i < 40; ++i) {
            const float2 at{440.f + 90 * float(i % 10), 480.f + 62 * float(i / 10)};
            g.point(at), g.press(Key::kMouseLeft), g.run(0.2f);
            CHECK(g.ui.screen() == Screen::kBarrel && g.ui.progress.offer.empty(), "a click opened %s", kind.name.c_str());
            if (!g.shown("Pick a barrel")) g.press(Key::kEscape), g.run(0.2f);
        }
    }
    CHECK(g.ui.progress.items == before.items && g.ui.progress.hunters == before.hunters && g.ui.progress.barrels == before.barrels, "something was given away");
}

// Neither how likely something is nor how worn a skin is stands on these screens, and it is not read aloud either.
void barrels_keep_their_odds() {
    for (const char* scene : {"barrel-pick", "barrel-pick-bounty", "barrel-look", "barrel-look-gloves", "barrel-look-hunter", "barrel-open", "barrel-kept", "barrel-surprise"}) {
        Game g;
        g.ui.settings.read_aloud = true;
        g.open(scene);
        LayoutNotes notes;
        g.ui.take_notes(&notes), g.run(kFrame), g.ui.take_notes(nullptr);
        std::string all;
        for (const LayoutNotes::Words& w : notes.words) if (!w.icon) all += std::string(w.text) + " | ";
        if (!g.ui.progress.offer.empty()) g.press(Key::kSpace);  // Pops what is still closed.
        g.press(Key::kTab), g.run(2);
        for (const SpokenLine& l : g.said) all += l.text + " | ";
        CHECK(!g.said.empty() && all.size() > 30 && all.find('%') == std::string::npos && all.find("wear 0") == std::string::npos, "%s: '%s'", scene, all.c_str());
        for (const Condition& c : kConditions) CHECK(all.find(c.name) == std::string::npos, "%s says %s", scene, c.name);
    }
}

// What is in each can be seen before one is picked, and one from hiding can be only the mixed kind.
void barrels_can_be_looked_into() {
    Game g;
    g.ui.progress.everything = false;
    g.ui.settings.read_aloud = true;
    g.open("barrel-pick");
    const auto said = [&](const std::string& words) { return std::any_of(g.said.begin(), g.said.end(), [&](const SpokenLine& l) { return l.text.find(words) != std::string::npos; }); };
    g.run();
    for (const BarrelKind& kind : barrel_kinds()) {
        g.click(kind.name), g.run();
        CHECK(g.ui.progress.offer.empty() && g.shown("Open " + kind.name) && said(kind.name), "%s cannot be looked into", kind.name.c_str());
    }
    g.ui.progress.barrels = {{std::string(kFromHiding), 1}};
    g.click("Dead Calm"), g.run();
    CHECK(!g.shown("Open Dead Calm"), "one from hiding was offered as Dead Calm");
    g.ui.progress.barrels = {{std::string(kFromPosters), 1}};
    g.click("Bounty"), g.run();
    CHECK(!g.shown("Open Bounty"), "one from a poster was offered as Bounty");
}

// A Hunter can be in one, and comes only to those who pick them.
void a_hunter_can_be_in_a_barrel() {
    Game g;
    g.ui.progress.everything = false;
    g.ui.settings.read_aloud = true;
    g.open("rewards");
    Progress& p = g.ui.progress;
    p.hunters.clear(), p.barrels = {{kAnyBarrel, 1}}, p.surprises = {"mp5"};
    p.offer = {{"mp5", "ruby", 0.1f, 1, 0, "deep"}, {std::string(kHunterFound), "lookout", 0, 0, 0, "deep"}, {"karambit", "ripple-steel", 0.2f, 1, 0, "deep"}};
    g.run(), g.said.clear();
    const auto said = [&](const std::string& words) { return std::any_of(g.said.begin(), g.said.end(), [&](const SpokenLine& l) { return l.text.find(words) != std::string::npos; }); };
    g.press(Key::kReturn), g.run();
    CHECK(g.ui.screen() == Screen::kBarrel && !said("Lookout") && !p.met("lookout"), "it was given away");
    g.press(Key::kSpace), g.run(2);
    CHECK(said("Hunter, The Lookout") && !p.met("lookout"), "nobody says who it is");
    g.point({720, 400}), g.press(Key::kMouseLeft), g.run();
    CHECK(p.met("lookout") && p.hunter_days.contains("lookout") && p.offer.empty() && hunter_kinds[size_t(g.ui.on_show().hunter)].id == "lookout", "they did not come out");
    g.press(Key::kReturn), g.run();               // Play as them. What waits comes at once: the skin of a weapon level first.
    CHECK(g.ui.profile.hunter == "lookout" && g.ui.screen() == Screen::kBarrel && p.offer.size() == 1 && p.offer[0].weapon == "mp5" && p.surprises.empty(), "the next one did not open");
    CHECK(!take_off_unowned(g.ui.profile, p, hunter_kinds), "they are not the player's");
    const size_t had = p.items.size();
    g.press(Key::kReturn), g.run();               // Pop it. There is nothing to choose.
    CHECK(p.offer.empty() && p.items.size() == had + 1 && p.items.back().weapon == "mp5", "it was not kept");
    g.click("Next"), g.run();
    CHECK(g.ui.screen() == Screen::kBarrel && p.barrels_waiting() == 1 && g.shown("Pick a barrel"), "the barrel does not follow");
    g.press(Key::kEscape), g.run();
    CHECK(g.ui.screen() == Screen::kRewards, "back to the levels");
}

// The level has its own card on the main screen, which leads to the rewards.
// --- The player's account ---

int account_wishes(const Game& g, AccountWish what) {
    return int(std::count_if(g.asked.begin(), g.asked.end(), [&](const Request& r) { return r.what == Request::What::kAccount && r.value == int(what); }));
}
std::vector<std::string> orders_of(const Game& g) {
    std::vector<std::string> out;
    for (const Request& r : g.asked)
        if (r.what == Request::What::kOrder) out.push_back(r.text);
    return out;
}

void somebody_new_chooses_a_name() {
    Game g;
    g.open("main-account");
    g.match.menu().account = {.link = AccountState::Link::kNew};
    g.run();
    CHECK(g.ui.dialog_open() && g.ui.wants_text(), "nobody asks for a name");
    g.ui.enter_text("  <Ada>\t Lovelace the First");   // Only what can be in a name, and no more than fits.
    g.press(Key::kDelete), g.press(Key::kDelete);
    g.press(Key::kReturn);
    CHECK(account_wishes(g, AccountWish::kMake) == 1, "asked %d times", account_wishes(g, AccountWish::kMake));
    for (const Request& r : g.asked)
        if (r.what == Request::What::kAccount) CHECK(r.text == "Ada Lovelace", "the name is '%s'", r.text.c_str());
    g.run();
    CHECK(!g.ui.dialog_open(), "it asks again");

    // Later, until they want something that takes an account. Then that follows by itself.
    Game later;
    later.open("main-account");
    later.match.menu().account = {.link = AccountState::Link::kNew};
    later.run(), later.press(Key::kEscape), later.run();
    CHECK(!later.ui.dialog_open() && later.ui.screen() == Screen::kMain, "it cannot be put off");
    later.ui.play_kind(true, true), later.ui.show(Screen::kPlay), later.run();
    later.click("Open lobby");
    CHECK(later.ui.wants_text() && !later.was_asked(Request::What::kHostMatch), "a lobby without an account");
    later.ui.enter_text("A"), later.press(Key::kReturn);
    CHECK(account_wishes(later, AccountWish::kMake) == 0, "one letter is a name");
    later.ui.enter_text("da"), later.press(Key::kReturn), later.run();
    CHECK(later.was_asked(Request::What::kHostMatch), "the lobby is forgotten");

    // For fun nobody needs one.
    Game fun;
    fun.open("play-fun");
    fun.match.menu().account = {.link = AccountState::Link::kNew};
    fun.run(), fun.click("Start match");
    CHECK(fun.was_asked(Request::What::kFindMatch) && !fun.ui.dialog_open(), "a match for fun wants a name");

    // A code from another Mac, as somebody types it.
    Game mac;
    mac.open("hello");
    mac.click("I have an account");
    mac.ui.enter_text("7qf2m k3x"), mac.press(Key::kReturn);
    CHECK(account_wishes(mac, AccountWish::kUseCode) == 0, "half a code");
    mac.ui.enter_text("bd"), mac.press(Key::kReturn);
    CHECK(account_wishes(mac, AccountWish::kUseCode) == 1, "the code is not used");
}

void an_account_is_looked_after() {
    Game g;
    g.open("main-account");
    g.click("Ada #4821");
    CHECK(g.ui.screen() == Screen::kAccount, "the card leads to screen %d", int(g.ui.screen()));
    g.click("Matches");
    CHECK(account_wishes(g, AccountWish::kHistory) == 1, "nobody asks for the matches");
    g.click("Your account");
    // Return must never delete anything.
    g.click("Delete"), g.press(Key::kReturn), g.run();
    CHECK(account_wishes(g, AccountWish::kDelete) == 0 && !g.ui.dialog_open(), "Return deletes the account");
    g.click("Delete"), g.click("Delete for good"), g.run();
    CHECK(account_wishes(g, AccountWish::kDelete) == 1 && g.ui.screen() == Screen::kMain, "it is not deleted, or its page is still open");
}

void servers_can_be_away() {
    Game g;
    g.open("play-official");
    AccountState& a = g.match.menu().account;
    a.link = AccountState::Link::kAway;            // Nobody knows yet whether they answer.
    g.run();
    a.unanswered = true;
    g.click("Find match");
    CHECK(g.ui.dialog_open() && !g.was_asked(Request::What::kFindMatch), "it looks for a match without servers");
    g.click("Play for fun"), g.run();
    CHECK(!g.ui.dialog_open(), "the panel stays");
    g.click("Start match");
    CHECK(std::any_of(g.asked.begin(), g.asked.end(), [](const Request& r) { return r.what == Request::What::kFindMatch && r.value == 1; }), "no match for fun");

    Game back;
    back.open("account-away");
    back.click("Try again"), back.run();
    CHECK(!back.ui.dialog_open() && account_wishes(back, AccountWish::kTryAgain) == 1, "they are back, and the panel stays");

    Game banned;
    banned.open("play-official");
    banned.match.menu().account.banned_until = 2'000'000'000;
    banned.click("Find match");
    CHECK(banned.ui.dialog_open() && !banned.was_asked(Request::What::kFindMatch), "somebody who is banned can play");
}

void changed_copies_do_not_play() {
    for (const bool files : {true, false}) {
        Game g;
        g.open("play-fun");
        bool& changed = files ? g.match.menu().changed_files : g.match.menu().account.unknown_copy;
        changed = true;
        g.run();
        g.press(Key::kEscape), g.point({20, 20}), g.press(Key::kMouseLeft), g.run();
        CHECK(g.ui.dialog_open() && !g.was_asked(Request::What::kFindMatch), "there is a way around it");
        g.press(Key::kReturn);
        CHECK(g.was_asked(Request::What::kQuit), "Return does not quit");
        changed = false, g.run();
        CHECK(!g.ui.dialog_open(), "it stays although all is well");
    }
    // Found in the middle of a match. Files end it, and our servers let it end.
    Game g;
    g.open("lobby");
    g.match.menu().account.unknown_copy = true, g.run();
    CHECK(!g.was_asked(Request::What::kLeaveMatch) && !g.ui.dialog_open(), "our servers throw them out");
    g.match.menu().changed_files = true, g.run();
    CHECK(std::count_if(g.asked.begin(), g.asked.end(), [](const Request& r) { return r.what == Request::What::kLeaveMatch; }) == 1 && g.ui.dialog_open(), "the match goes on");
}

void players_can_be_reported() {
    Game g;
    g.open("lobby-official");
    g.click("Tess #7710");                         // On the other team, so without a button for muting.
    g.click("Report"), g.click("Insults");
    CHECK(!g.was_asked(Request::What::kReport), "one press sends it");
    g.click("Send report"), g.run();
    const auto sent = std::find_if(g.asked.begin(), g.asked.end(), [](const Request& r) { return r.what == Request::What::kReport; });
    const int number = g.match.menu().props[0].number;
    CHECK(sent != g.asked.end() && sent->value == number * 16 + 1 && !g.ui.dialog_open(), "the report is not about them");
    g.click("Maya #0934"), g.click("Mute"), g.press(Key::kEscape);
    CHECK(g.was_asked(Request::What::kMute), "nobody is muted");
    // Somebody who left cannot be reported, and neither can whoever took their place.
    g.click("Maya #0934");
    g.match.menu().hunters[1].name = "Somebody else";
    g.run();
    CHECK(!g.ui.dialog_open(), "the panel is about somebody else");
}

// Our servers roll the dice, and until they have, nobody sees anything.
void barrels_come_from_our_servers() {
    Game g;
    g.open("main-account");
    AccountState& a = g.match.menu().account;
    g.ui.progress.everything = false, g.ui.progress.barrels = {{kAnyBarrel, 1}}, g.ui.progress.surprises.clear(), g.ui.progress.offer.clear();
    g.ui.show(Screen::kBarrel), g.run();
    g.click("Open " + barrel_kinds()[0].name);
    a.ordering = true;
    g.run();
    std::vector<std::string> orders = orders_of(g);
    CHECK(orders.size() == 1 && orders[0].starts_with("open deep ") && std::count(orders[0].begin(), orders[0].end(), ' ') == 4 && g.ui.progress.offer.empty() && g.ui.progress.barrels_waiting() == 1, "the game opened it itself");
    g.ui.progress.barrels.clear(), g.ui.progress.offer = {{"m4a1-s", "glacier", 0.1f, 0, 0, "deep"}, {"mallet", "high-striker", 0.4f, 0, 0, "deep"}, {"karambit", "ripple-steel", 0.1f, 0, 0, "deep"}};
    a.ordering = false;
    g.run(), g.press(Key::kSpace), g.run(2);
    g.press(Key::kReturn);
    g.click("Keep");
    orders = orders_of(g);
    CHECK(!g.was_asked(Request::What::kProgressChanged), "this Mac keeps it too");
    CHECK(orders.size() == 2 && orders[1].starts_with("keep "), "%zu orders", orders.size());

    // No answer leads back, with the barrel still there. So it is with the skin of a weapon level.
    Game late;
    late.open("main-account");
    late.ui.progress.barrels = {{kAnyBarrel, 1}}, late.ui.progress.surprises = {"mp5"}, late.ui.progress.offer.clear();
    late.ui.show(Screen::kBarrel), late.run(kFrame);
    orders = orders_of(late);
    CHECK(orders.size() == 1 && orders[0] == "surprise", "%zu orders", orders.size());
    late.run(1);
    CHECK(late.ui.screen() == Screen::kMain && late.ui.progress.barrels_waiting() == 1 && late.ui.progress.surprises.size() == 1, "it waits for ever");
}

void the_server_counts_first() {
    Game g;
    g.open("match-counting");
    const int total = g.ui.progress.match.total;
    g.run(3);
    CHECK(std::none_of(g.heard.begin(), g.heard.end(), [](Cue c) { return c >= Cue::kXp && c <= Cue::kLastXp; }), "it counts %d XP that nobody has paid", total);
    g.ui.progress.match.xp[MatchPay::kCatches] = g.ui.progress.match.total = 300, g.ui.progress.match.count[MatchPay::kCatches] = 3;
    g.match.menu().account.paying = false;
    g.run(3);
    CHECK(std::any_of(g.heard.begin(), g.heard.end(), [](Cue c) { return c >= Cue::kXp && c <= Cue::kLastXp; }), "nothing is counted");

    Game fun;
    fun.open("match-over-fun");
    fun.click("Play again");
    CHECK(fun.was_asked(Request::What::kPlayAgain), "no second match for fun");
}

void the_level_has_a_card() {
    Game g;
    g.open("main");
    CHECK(shows(g.ui.painter().shapes(), kLevelBadges), "no badge");
    g.point({1200, 790}), g.press(Key::kMouseLeft), g.run();
    CHECK(g.ui.screen() == Screen::kRewards, "the card leads nowhere");
}

// Only a match that begins takes the player away from a barrel.
void barrels_are_left_in_peace() {
    Game g;
    g.open("barrel");
    const std::vector<Item> offer = g.ui.progress.offer;
    MenuState menu = g.match.menu();
    HudState hud;
    const auto show = [&] {
        for (int i = 0; i < 30; ++i) g.ui.update(kFrame, g.pixels, menu, hud);
    };
    menu.in_lobby = true, show();
    CHECK(g.ui.screen() == Screen::kBarrel, "a lobby opened over it");
    g.ui.handle({.what = InputEvent::What::kPress, .key = Key::kEscape}), show();
    CHECK(g.ui.screen() == Screen::kLobby, "going back leads to the lobby");
    g.ui.show(Screen::kBarrel), show();
    menu.in_lobby = false, hud.in_match = true, hud.stage = Stage::kHiding, hud.players = {{.name = "You", .you = true}}, show();
    CHECK(g.ui.screen() == Screen::kMatch && g.ui.progress.offer == offer, "the match begins without the player");
}

// Every level is there, and the keys go through all of them.
void levels_can_be_looked_through() {
    Game g;
    g.ui.settings.read_aloud = true;
    g.open("rewards");
    g.ui.progress.barrels.clear();
    g.run();
    g.said.clear();
    g.press(Key::kDown), g.run();
    std::string all;
    for (int i = 0; i < 2 * kTopLevel; ++i) {
        g.press(i < kTopLevel ? Key::kLeft : Key::kRight), g.run(0.3f);
        for (const SpokenLine& l : g.said) all += l.text + "\n";
        g.said.clear();
    }
    for (const char* words : {"Level 10, reached: a barrel", "Level 20: a barrel", "Level 40: the badge of the year, and a barrel"}) CHECK(all.find(words) != std::string::npos, "'%s' is not in '%s'", words, all.c_str());
}

// A click on a badge puts it on the name card, and another takes it off. One that is still to come says how to get it.
void badges_can_be_worn() {
    Game g;
    g.ui.settings.read_aloud = true;
    g.open("rewards");
    Progress& p = g.ui.progress;
    p.badge_days[size_t(Badge::kQuickDraw)] = p.badge_days[size_t(Badge::kPosse)] = 20000;
    CHECK(!shows(g.ui.painter().shapes(), kYearBadges) || p.level < kTopLevel, "a badge of the year out of nowhere");
    g.press(Key::kE), g.run(), g.press(Key::kE), g.run();
    CHECK(shows(g.ui.painter().shapes(), kEarnedBadges) && !shows(g.ui.painter().shapes(), kLevelBadges), "the next page is the wall");
    const std::array<Badge, 3> before = p.worn;
    g.asked.clear();
    g.point({212, 228}), g.press(Key::kMouseLeft), g.run();
    CHECK(p.worn[2] == Badge::kQuickDraw && g.was_asked(Request::What::kProgressChanged), "it was not put on");
    g.press(Key::kMouseLeft), g.run();
    CHECK(p.worn == before, "it was not taken off");
    g.asked.clear(), g.said.clear();
    g.point({692, 228}), g.press(Key::kMouseLeft), g.run(1);
    CHECK(p.worn == before && !g.was_asked(Request::What::kProgressChanged), "one was put on that nobody has earned");
    CHECK(std::any_of(g.said.begin(), g.said.end(), [](const SpokenLine& l) { return l.text.find("without a missed shot") != std::string::npos && l.text.find("still to come") != std::string::npos; }), "nobody says how to get it");
    // The keys do the same.
    g.ui.show_rewards(RewardsPage::kWall), g.run();
    g.press(Key::kRight), g.press(Key::kReturn), g.run();
    CHECK(p.worn[2] == Badge::kPosse || p.worn[2] == Badge::kQuickDraw, "not with the keys");
}

// What is done gets its stamp once. A poster may be swapped once a day, with the pointer and with the keys.
void posters_hang_on_the_wall() {
    Game g;
    g.ui.settings.read_aloud = true;
    g.open("rewards");
    Posters& w = g.ui.progress.posters;
    w.small[1].at = 300;
    g.asked.clear();
    g.press(Key::kE), g.run();
    CHECK(shows(g.ui.painter().shapes(), kWantedPosters) && !shows(g.ui.painter().shapes(), kLevelBadges), "the next page is the wall of posters");
    CHECK(w.small[1].stamped && !w.small[0].stamped && g.was_asked(Request::What::kProgressChanged), "no stamp");
    g.run(120);
    g.asked.clear(), g.said.clear();
    const int first = w.small[0].kind;
    g.point({298, 300}), g.press(Key::kMouseLeft), g.run();
    CHECK(w.small[0].kind == first, "a click on a poster took it away");
    g.point({412, 582}), g.press(Key::kMouseLeft), g.run();
    CHECK(w.small[0].kind != first && !w.small[0].at && g.was_asked(Request::What::kProgressChanged), "it was not swapped");
    const int second = w.small[0].kind;
    g.press(Key::kMouseLeft), g.run();
    CHECK(w.small[0].kind == second, "swapped twice on a day");
    w.swapped = 0;
    g.ui.show_rewards(RewardsPage::kWanted), g.run();
    g.press(Key::kDown), g.press(Key::kReturn), g.run();
    CHECK(w.small[0].kind != second, "not with the keys");
    std::string all;
    for (const SpokenLine& l : g.said) all += l.text + "\n";
    CHECK(all.find("Wanted posters") != std::string::npos && all.find(poster_table()[size_t(w.small[0].kind)].task) != std::string::npos, "nobody says what is wanted: %s", all.c_str());
}

// A weapon leads to its category in the Loadout, and the way back to the same page.
void mastery_leads_to_the_loadout() {
    Game g;
    g.open("rewards");
    g.press(Key::kQ), g.run();                     // The last page is one before the first.
    CHECK(shows(g.ui.painter().shapes(), kWeaponBadges) && !shows(g.ui.painter().shapes(), kLevelBadges), "no weapon levels");
    const std::array<uint8_t, kWeaponSlots> carried = std::to_array(g.ui.profile.loadout.weapon);
    g.point({1200, 640}), g.press(Key::kMouseLeft), g.run();
    CHECK(g.ui.screen() == Screen::kLoadout && g.ui.loadout_slot() == Interface::kPropSlot, "hiding leads to the Prop");
    g.press(Key::kEscape), g.run();
    g.point({520, 300}), g.press(Key::kMouseLeft), g.run();
    CHECK(g.ui.screen() == Screen::kLoadout && g.ui.loadout_slot() == 0 && std::to_array(g.ui.profile.loadout.weapon) == carried, "a weapon leads to the Loadout, and changes nothing");
    g.press(Key::kEscape), g.run(), g.press(Key::kEscape), g.run();
    CHECK(g.ui.screen() == Screen::kRewards && !shows(g.ui.painter().shapes(), kLevelBadges), "not back to the weapon levels");
    g.press(Key::kEscape), g.run();
    CHECK(g.ui.screen() == Screen::kMain, "and then to the main menu");
}

// The Prop has a place in the Loadout: what was earned for it is there, a click takes it and shows it, and nothing else is there.
void a_prop_has_a_look_of_its_own() {
    Game g;
    g.open("loadout");
    g.ui.progress.everything = false;
    LayoutNotes notes;
    g.ui.take_notes(&notes);
    const auto cues = [&g](Cue c) { return std::count(g.heard.begin(), g.heard.end(), c); };
    g.ui.profile.prop = {};
    g.press(Key::k5), g.run();
    CHECK(g.ui.loadout_slot() == Interface::kPropSlot && shows(g.ui.painter().shapes(), kPropGifts), "5 does not open it");
    // Level 17 has brought rose smoke, lemons and a whistle, and hiding at level 9 gold coins.
    const auto tiles = [&] {
        int n = 0;
        for (int i = 0; i < 20; ++i) n += std::any_of(notes.places.begin(), notes.places.end(), [i](const LayoutNotes::Place& p) { return p.id == Ui::id("part", i); });
        return n;
    };
    CHECK(tiles() == 2, "%d kinds of smoke", tiles());
    g.asked.clear(), g.heard.clear();
    g.press(Key::kRight), g.press(Key::kReturn), g.run(0.3f);
    CHECK(g.ui.profile.prop[PropPart::kSmoke] == find_prop_part(PropPart::kSmoke, "rose") && g.was_asked(Request::What::kLoadoutChanged) && cues(Cue::kDisguise), "rose smoke was not taken, or not shown");
    g.point({590, 390}), g.asked.clear(), g.heard.clear();
    g.press(Key::kMouseLeft), g.run(0.3f);
    CHECK(cues(Cue::kDisguise) && !g.was_asked(Request::What::kLoadoutChanged), "a click on the barrel shows it again");
    g.point({1230, 152}), g.press(Key::kMouseLeft), g.run();
    CHECK(tiles() == 3, "%d things in decoys", tiles());
    g.point({1230, 260}), g.heard.clear(), g.press(Key::kMouseLeft), g.run(0.3f);
    CHECK(g.ui.profile.prop[PropPart::kBurst] == find_prop_part(PropPart::kBurst, "lemon") && cues(Cue::kDecoy), "lemons");
    g.point({1300, 152}), g.press(Key::kMouseLeft), g.run();
    g.point({1230, 260}), g.heard.clear(), g.press(Key::kMouseLeft), g.run(0.3f);
    CHECK(g.ui.profile.prop[PropPart::kLaugh] == 1 && cues(Cue(int(Cue::kWhistle) + 1)), "a whistle that can be heard");

    // What was never earned comes off.
    Profile p = g.ui.profile;
    CHECK(!take_off_unowned(p, g.ui.progress, g.ui.hunter_kinds) && p.prop == g.ui.profile.prop, "it was earned");
    CHECK(take_off_unowned(p, Progress(), g.ui.hunter_kinds) && p.prop == PropLook(), "a new player has only the first of each");
}

// At the top the player takes the badge of the year when they want to, and begins again.
void the_top_brings_the_badge_of_the_year() {
    Game g;
    g.open("rewards");
    Progress& p = g.ui.progress;
    p.level = kTopLevel, p.xp = 500, p.barrels = {{kAnyBarrel, 1}}, p.years.clear();
    const std::vector<Item> items = p.items;
    g.run();
    g.press(Key::kReturn), g.run();
    CHECK(g.ui.screen() == Screen::kYear && p.level == kTopLevel, "Return leads to it");
    g.press(Key::kEscape), g.run();
    CHECK(g.ui.screen() == Screen::kRewards && p.years.empty(), "it can wait");
    g.point({905, 822}), g.press(Key::kMouseLeft), g.run();
    CHECK(g.ui.screen() == Screen::kBarrel, "a barrel can be opened first");
    g.press(Key::kEscape), g.run();
    g.press(Key::kReturn), g.run(), g.asked.clear();
    g.press(Key::kReturn), g.run();
    CHECK(p.level == 1 && p.xp == 500 && p.years.size() == 1 && p.years.begin()->second == 1 && p.items == items && g.was_asked(Request::What::kProgressChanged), "level %d, %d XP", p.level, p.xp);
    CHECK(g.ui.screen() == Screen::kRewards && shows(g.ui.painter().shapes(), kYearBadges), "the name card shows it");
    g.press(Key::kEscape), g.run();
    CHECK(g.ui.screen() == Screen::kMain, "back to the main menu");

    // The same after a match, where the way back leads to what the match paid.
    g.open("match-xp");
    p.level = kTopLevel, p.xp = 0;
    g.run(2.5f), g.press(Key::kReturn), g.run();
    CHECK(g.ui.screen() == Screen::kYear, "not after a match");
    g.press(Key::kReturn), g.run();
    CHECK(g.ui.screen() == Screen::kRewards && p.level == 1, "it was not taken");
    g.press(Key::kEscape), g.run();
    CHECK(g.ui.screen() == Screen::kMatch, "back to the match");
}

// What a match brought is on it, and read aloud.
void a_match_shows_new_badges() {
    Game g;
    g.ui.settings.read_aloud = true;
    g.open("match-xp"), g.run(2.5f);
    for (const PictureId picture : {kEarnedBadges, kWantedPosters}) CHECK(shows(g.ui.painter().shapes(), picture), "picture %d is missing", int(picture));
    g.ui.progress.match.posters.clear(), g.run();
    CHECK(shows(g.ui.painter().shapes(), kWeaponBadges), "no weapon level");
    std::string all;
    for (const SpokenLine& l : g.said) all += l.text + "\n";
    for (const char* words : {"New badge: Last second", "AK-47, now level 10"}) CHECK(all.find(words) != std::string::npos, "'%s' is not in '%s'", words, all.c_str());
}

// The badge of the level that was reached takes the place of the old one, with a sound, and the page goes on after it.
void a_new_level_is_shown() {
    const PictureId before = level_large(14).picture, after = level_large(15).picture;
    CHECK(before != after && level_large(16).picture == before, "two badges in one slot");
    for (int level = 1; level <= kTopLevel; ++level) {
        const std::vector<PictureFile> files = pictures_of_level(level);
        CHECK(files.size() == 1 && files[0].slot == level_large(level).picture && files[0].file == "level-" + std::to_string(level) + ".webp", "level %d", level);
    }
    const auto count = [](const Game& g, Cue c) { return std::count(g.heard.begin(), g.heard.end(), c); };
    Game g;
    g.open("match-level");
    const auto large = g.ui.large_levels();
    CHECK(large[0] == 14 && large[1] == 15, "levels %d and %d are loaded", large[0], large[1]);
    CHECK(shows(g.ui.painter().shapes(), before) && !shows(g.ui.painter().shapes(), after), "the next badge is given away");
    g.run(1.2f);
    CHECK(count(g, Cue::kLevelUp) == 1 && shows(g.ui.painter().shapes(), before), "%d sounds", int(count(g, Cue::kLevelUp)));
    g.run(1.3f);
    CHECK(shows(g.ui.painter().shapes(), after) && !shows(g.ui.painter().shapes(), before) && !shows(g.ui.painter().shapes(), kEarnedBadges), "the new badge is not alone");
    CHECK(shows(g.ui.painter().shapes(), kLight), "the new badge is in the dark");
    g.run(5);
    CHECK(!shows(g.ui.painter().shapes(), kLight), "the light stays on");
    CHECK(shows(g.ui.painter().shapes(), after) && shows(g.ui.painter().shapes(), kEarnedBadges) && count(g, Cue::kLevelUp) == 1, "the page did not go on");
    CHECK(g.ui.large_levels()[0] == 15, "level %d is loaded", g.ui.large_levels()[0]);

    // Return skips it, and does not press what lies behind it.
    Game h;
    h.open("match-level"), h.run(1.6f), h.press(Key::kReturn), h.run(0.5f);
    CHECK(h.ui.screen() == Screen::kMatch && shows(h.ui.painter().shapes(), after) && !shows(h.ui.painter().shapes(), before) && !shows(h.ui.painter().shapes(), kLight), "it was not skipped");
    h.run(2), h.press(Key::kReturn), h.run();
    CHECK(h.ui.screen() == Screen::kBarrel, "the barrel does not open after it");

    // Without movement, the same things happen.
    Game calm;
    calm.ui.settings.reduce_motion = true;
    calm.open("match-level"), calm.run(7);
    CHECK(count(calm, Cue::kLevelUp) == 1 && shows(calm.ui.painter().shapes(), after) && shows(calm.ui.painter().shapes(), kEarnedBadges), "not with less movement");

    // While XP are counted, every note is higher than the last, up to the highest one when they reach the level.
    Game counts;
    counts.open("match-level-scores"), counts.press(Key::kReturn), counts.run(3);
    int last = -1, notes = 0;
    for (const Cue c : counts.heard)
        if (c >= Cue::kXp && c <= Cue::kLastXp) {
            CHECK(int(c) > last, "note %d after %d", int(c), last);
            last = int(c), ++notes;
        }
    CHECK(notes >= 10 && last == int(Cue::kLastXp), "%d notes, the last is %d", notes, last - int(Cue::kXp));
}

// A weapon that reaches a level during a match says so once, whatever the end of the round brings.
void a_weapon_reaches_a_level() {
    Game g;
    g.ui.settings.read_aloud = true;
    const auto heard = [&] { return std::count(g.heard.begin(), g.heard.end(), Cue::kWeaponLevel); };
    g.open("hunter-weapon-level");
    CHECK(heard() == 0, "it talks over the catch");
    g.run();
    CHECK(heard() == 1 && shows(g.ui.painter().shapes(), kWeaponBadges), "%d signs", int(heard()));
    g.run(4);
    CHECK(!shows(g.ui.painter().shapes(), kWeaponBadges), "the sign stays");
    // The server pays for the same catch when the round is over.
    g.ui.progress.mastery["ak-47"].xp += 75;
    g.run(2);
    CHECK(heard() == 1, "told %d times", int(heard()));
    // Another level that only the end of the round brought.
    g.ui.progress.mastery["ak-47"].xp += mastery_to_next(10);
    g.run(1);
    CHECK(heard() == 2 && std::any_of(g.said.begin(), g.said.end(), [](const SpokenLine& l) { return l.text == "AK-47, now level 11"; }), "told %d times", int(heard()));
}

void a_hunter_turns_and_comes_closer() {
    Game g;
    g.open("hunters");
    const auto drag = [&g](float by) {
        g.point({700, 500});
        g.ui.handle({.what = InputEvent::What::kPress, .key = Key::kMouseLeft});
        g.run(kFrame);
        for (int i = 1; i <= 10; ++i) g.ui.handle({.what = InputEvent::What::kPointer, .at = {700 + by * float(i) / 10, 500}}), g.run(kFrame);
    };
    const auto drop = [&g] { g.ui.handle({.what = InputEvent::What::kRelease, .key = Key::kMouseLeft}), g.run(kFrame); };
    drag(100);
    CHECK(near(g.ui.on_show().turned, 45, 0.5f), "100 points turn them by %.1f degrees", g.ui.on_show().turned);
    drop();
    g.run(0.2f);
    const float later = g.ui.on_show().turned;
    CHECK(later > 50, "they do not stop at once");
    g.run(3);
    const float rest = g.ui.on_show().turned;
    g.run(1);
    CHECK(near(rest, g.ui.on_show().turned, 0.1f) && rest < 200, "but they do stop");
    g.press(Key::kRight);
    CHECK(g.ui.on_show().turned == 0, "the next one stands as they like");

    g.ui.settings.reduce_motion = true;
    drag(100), drop(), g.run(1);
    CHECK(near(g.ui.on_show().turned, 45, 0.5f), "without coasting where movement is unwelcome");

    g.point({700, 500});
    for (int i = 0; i < 40; ++i) g.ui.handle({.what = InputEvent::What::kScroll, .by = {0, 30}}), g.run(kFrame);
    g.run(1);
    CHECK(near(g.ui.on_show().near, 1, 0.01f), "scrolling comes close, to %.2f", g.ui.on_show().near);
    CHECK(shows(g.ui.painter().shapes(), kHunterPlaceSoft), "and the place behind goes out of focus");
    g.ui.handle({.what = InputEvent::What::kScroll, .by = {0, -2000}}), g.run(1);
    CHECK(near(g.ui.on_show().near, 0, 0.01f), "and back again");
}

// More Hunters may come at any time. Everyone can still be reached, and the list never leaves its panel.
void many_hunters_fit() {
    for (const int count : {1, 5, 8, 9, 24, 60}) {
        Game g;
        while (int(g.ui.hunter_kinds.size()) < count) g.ui.hunter_kinds.push_back({.id = std::to_string(g.ui.hunter_kinds.size()), .name = "Someone"});
        g.ui.hunter_kinds.resize(size_t(count));
        g.ui.hunter_pictures = count;
        g.open("hunters");
        for (int i = 0; i < count; ++i) {
            CHECK(g.ui.on_show().hunter == i, "%d of %d shows %d", i, count, g.ui.on_show().hunter);
            g.run(0.4f);
            // The yellow line around the one on show is the only thing of its size.
            bool whole = false;
            int cards = 0;
            for (const UiShape& s : g.ui.painter().shapes()) {
                if (s.kind != PH_UI_PICTURE || s.picture != kHunterFaces) continue;
                ++cards;
                CHECK(s.extra.x >= 0 && s.extra.y >= 0 && s.extra.z <= 1.0001f && s.extra.w <= 1.0001f && s.extra.x < s.extra.z && s.extra.y < s.extra.w, "%d of %d has no portrait", i, count);
                const float2 cell{(s.extra.x + s.extra.z) * 0.5f * kHuntersAcross, (s.extra.y + s.extra.w) * 0.5f * float((count + kHuntersAcross - 1) / kHuntersAcross)};
                if (int(cell.y) * kHuntersAcross + int(cell.x) != i) continue;
                whole = s.rect.y - s.rect.w >= 175 && s.rect.y + s.rect.w <= 815 && s.rect.x - s.rect.z > 40 && s.rect.x + s.rect.z < 380;
            }
            CHECK(whole && cards <= 24, "%d of %d is out of sight, with %d cards drawn", i, count, cards);
            if (count <= 8) CHECK(cards == count, "%d of %d are in sight at once", cards, count);
            g.press(Key::kRight);
        }
        CHECK(g.ui.on_show().hunter == 0, "all the way round");
    }
}

// Every weapon is in one category, has words, and is in the list of its slot.
void every_weapon_is_sorted() {
    std::vector<int> listed(weapon_table().size());
    for (int slot = 0; slot < kWeaponSlots; ++slot) {
        WeaponCategory last = WeaponCategory::kNone;
        for (int w : weapons_for(WeaponSlot(slot))) {
            const Weapon& weapon = weapon_table()[size_t(w)];
            ++listed[size_t(w)];
            CHECK(weapon.category >= last && int(weapon.slot()) == slot, "%s breaks up a category", weapon.id);
            CHECK(*category_words(weapon.category).many && *category_words(weapon.category).one && *weapon_card(w).about, "%s has no words", weapon.id);
            last = weapon.category;
        }
    }
    for (size_t w = 0; w < listed.size(); ++w) CHECK(listed[w] == 1, "%s is listed %d times", weapon_table()[w].id, listed[w]);
}

// What the Loadout shows, in points of the menu block.
struct LoadoutView {
    const Game& g;
    float k() const { return std::min(g.pixels.x / 1440, g.pixels.y / 900); }
    float2 pixel(float2 p) const { return {(p.x - 720) * k() + g.pixels.x * 0.5f, (p.y - 450) * k() + g.pixels.y * 0.5f}; }
    Rect points(float4 r) const { return {(r.x - r.z - g.pixels.x * 0.5f) / k() + 720, (r.y - r.w - g.pixels.y * 0.5f) / k() + 450, 2 * r.z / k(), 2 * r.w / k()}; }
    static bool is(const UiShape& s, int weapon) {  // In whatever finish.
        if (s.kind != PH_UI_PICTURE) return false;
        if (s.picture == weapon_picture(weapon)) return true;
        for (int f = -1; f < int(finish_table().size()); ++f)
            if (const Cutout c = weapon_look(weapon, f); c.picture != kNoPicture && s.picture == c.picture && near(s.extra.x, c.part.x, 1e-5f) && near(s.extra.y, c.part.y, 1e-5f)) return true;
        return false;
    }
    std::vector<Rect> tiles(int weapon) const {   // Those of a category that show whole.
        std::vector<Rect> out;
        for (const UiShape& s : g.ui.painter().shapes())
            if (const Rect r = points(s.rect); is(s, weapon) && r.x > 170 && r.y > 116 && r.bottom() < 836) out.push_back(r);
        return out;
    }
    bool bench() const {                          // One weapon, large.
        for (const UiShape& s : g.ui.painter().shapes())
            if (const Rect r = points(s.rect); s.kind == PH_UI_PICTURE && max(r.w, r.h) > 350 && r.w < 900 && near(r.centre().x, 590, 2)) return true;
        return false;
    }
};

std::vector<WeaponCategory> categories() {
    std::vector<WeaponCategory> all;
    for (int slot = 0; slot < kWeaponSlots; ++slot)
        for (int w : weapons_for(WeaponSlot(slot)))
            if (const WeaponCategory c = weapon_table()[size_t(w)].category; all.empty() || all.back() != c) all.push_back(c);
    return all;
}

// From the first category to one of them, with the keys.
void open_category(Game& g, WeaponCategory category) {
    g.ui.carry(weapons_for(WeaponSlot::kPrimary).front());
    g.ui.show(Screen::kMain), g.ui.show(Screen::kLoadout), g.run();
    g.press(Key::kE), g.press(Key::kQ);
    for (WeaponCategory c : categories()) {
        if (c == category) break;
        g.press(Key::kE);
    }
    g.run();
}

// Today's weapons and many more, on any screen, with small and large text: the wheel and the keys reach all of them, and
// choosing one takes it along and shows it with its skins.
void every_weapon_can_be_reached() {
    for (float2 size : {float2{1440, 900}, float2{2560, 1080}, float2{1280, 960}, float2{1024, 640}})
        for (int copies : {1, 12})
            for (int text : {0, 2})
                for (WeaponCategory category : categories()) {
                    Game g;
                    const LoadoutView view{g};
                    g.pixels = size, g.ui.settings.text_size = text, g.ui.weapon_copies = copies;
                    std::vector<int> weapons;
                    for (int w : weapons_for(slot_of(category)))
                        if (weapon_table()[size_t(w)].category == category) weapons.push_back(w);
                    const int last = weapons.back(), slot = int(slot_of(category));
                    const char* const id = weapon_table()[size_t(last)].id;
                    const auto carries = [&] { return int(g.ui.profile.loadout.weapon[slot]); };

                    open_category(g, category);
                    const int before = carries();
                    g.point(view.pixel({800, 600}));
                    g.ui.handle({.what = InputEvent::What::kScroll, .by = {0, -90000}});
                    g.run();
                    const std::vector<Rect> at = view.tiles(last);
                    CHECK(!at.empty(), "%s at %.0f x %.0f: it does not scroll into view", id, double(size.x), double(size.y));
                    if (at.empty()) continue;
                    g.point(view.pixel(at.back().centre())), g.run(0.3f);
                    CHECK(carries() == before, "pointing at %s takes it", id);
                    g.asked.clear();
                    g.press(Key::kMouseLeft), g.run();
                    CHECK(carries() == last && view.bench(), "a click takes weapon %d", carries());
                    CHECK(g.was_asked(Request::What::kLoadoutChanged) == (before != last), "%s: the match hears of a change", id);

                    // The keys, one tile after the other: right along a row, then down to the start of the next.
                    open_category(g, category);
                    int met = 0;
                    const int count = int(weapons.size()) * copies;
                    for (int i = 0; i < count; ++i) {
                        if (i % 3) g.press(Key::kRight);
                        else if (i) g.press(Key::kDown), g.press(Key::kLeft), g.press(Key::kLeft);
                        g.run(0.5f);
                        met += !view.tiles(weapons[size_t(i) % weapons.size()]).empty();
                    }
                    CHECK(met == count, "%s: %d of %d tiles were whole when the keys were on them", id, met, count);
                    g.press(Key::kReturn), g.run();
                    CHECK(carries() == last && view.bench(), "Return takes weapon %d, not %s", carries(), id);
                }
}

// While Hunters wait, the row at the bottom has all of them too.
void every_weapon_is_a_last_chance() {
    const std::vector<int>& weapons = weapons_for(WeaponSlot::kPrimary);
    for (float2 size : {float2{1440, 900}, float2{1280, 960}})
        for (int text : {0, 2})
            for (int copies : {1, 6}) {
                Game g;
                g.pixels = size, g.ui.settings.text_size = text, g.ui.weapon_copies = copies;
                g.ui.profile.loadout.weapon[0] = uint8_t(weapons[0]);
                g.open("hunter-hiding");
                g.press(Key::kLeft);
                for (int i = 0; i < int(weapons.size()) * copies; ++i) {
                    if (i) g.press(Key::kRight);
                    g.run(0.5f);
                    const int want = weapons[size_t(i) % weapons.size()];
                    CHECK(g.ui.profile.loadout.weapon[0] == want, "weapon %d, not %d", int(g.ui.profile.loadout.weapon[0]), want);
                    bool whole = false;
                    for (const UiShape& s : g.ui.painter().shapes()) whole |= LoadoutView::is(s, want) && s.rect.y > size.y * 0.75f && s.rect.x - s.rect.z > max(s.clip.x, 0.f) && s.rect.x + s.rect.z < min(s.clip.z, size.x);
                    CHECK(whole, "%s is off the screen, %d of %zu", weapon_table()[size_t(want)].id, i, weapons.size() * size_t(copies));
                }
            }
}

// A click where a tile has scrolled out of sight takes nothing.
void hidden_tiles_take_no_clicks() {
    Game g;
    g.open("loadout-many");
    const int mine = g.ui.profile.loadout.weapon[0];
    g.point({800, 600});
    g.ui.handle({.what = InputEvent::What::kScroll, .by = {0, -120}});
    g.run();
    g.point({800, 104}), g.press(Key::kMouseLeft);
    g.point({800, 846}), g.press(Key::kMouseLeft);
    CHECK(g.ui.profile.loadout.weapon[0] == mine && g.ui.screen() == Screen::kLoadout, "it took weapon %d", int(g.ui.profile.loadout.weapon[0]));
}

// The categories along the top, with the keys, a controller and the pointer. Looking around changes nothing.
void categories_can_be_opened() {
    const std::vector<WeaponCategory> all = categories();
    CHECK(all.size() >= 5, "%zu categories", all.size());
    for (const auto& [forth, back] : {std::pair(Key::kE, Key::kQ), std::pair(Key::kPadR2, Key::kPadL2)}) {
        Game g;
        const LoadoutView view{g};
        g.ui.carry(weapons_for(WeaponSlot::kPrimary).front());
        g.open("loadout");
        const Loadout mine = g.ui.profile.loadout;
        const auto only = [&](WeaponCategory c) {
            for (int w = 0; w < int(weapon_table().size()); ++w)
                CHECK((view.tiles(w).size() == 1) == (weapon_table()[size_t(w)].category == c), "%s, with the %s open", weapon_table()[size_t(w)].id, category_words(c).many);
        };
        g.press(forth), g.press(back), g.run(), only(all[0]);
        for (size_t i = 1; i < all.size(); ++i) g.press(forth), g.run(), only(all[i]);
        g.press(forth), g.run();
        CHECK(shows(g.ui.painter().shapes(), glove_picture(5, {})), "the gloves come last");
        g.press(back), g.run(), only(all.back());
        g.press(Key::kEscape), g.run();
        CHECK(view.bench() && g.ui.screen() == Screen::kLoadout && g.ui.on_show().weapon == -1, "one step back shows what was open before, the gloves");
        g.press(Key::kEscape), g.run();
        CHECK(g.ui.screen() == Screen::kMain, "and the next leaves");
        CHECK(std::equal(std::begin(mine.weapon), std::end(mine.weapon), std::begin(g.ui.profile.loadout.weapon)) && !g.was_asked(Request::What::kLoadoutChanged), "looking around changed something");
    }
}

// The slots, by their keys, by the shoulder buttons and by a click.
void slots_show_what_is_carried() {
    Game g;
    g.open("loadout");
    const auto on = [&g] { return g.ui.on_show().weapon; };
    const auto& mine = g.ui.profile.loadout.weapon;
    CHECK(on() == mine[0], "it opens on the primary");
    g.press(Key::k2), g.run();
    CHECK(on() == mine[1], "2 is the sidearm");
    g.press(Key::kPadR1), g.run();
    CHECK(on() == mine[2], "R1 goes on");
    g.press(Key::kPadR1), g.run();
    CHECK(on() == -1 && g.ui.loadout_slot() == Interface::kGloveSlot, "to the gloves");
    g.press(Key::kPadR1), g.run();
    CHECK(on() == -1 && g.ui.loadout_slot() == Interface::kPropSlot, "and the Prop");
    g.press(Key::kPadR1), g.run();
    CHECK(on() == mine[0], "and round");
    g.press(Key::kPadL1), g.press(Key::kPadL1), g.press(Key::kPadL1), g.run();
    CHECK(on() == mine[2], "L1 goes back");
    for (int slot = 0; slot < 3; ++slot) {
        g.point({92, 266 + 96 * float(slot)}), g.press(Key::kMouseLeft), g.run();
        CHECK(on() == mine[slot], "a click on slot %d", slot);
    }
    // The Loadout remembers the slot on the way to the Hunters and back.
    g.point({92, 170}), g.press(Key::kMouseLeft), g.run();
    CHECK(g.ui.screen() == Screen::kHunters, "the first one is the Hunter");
    g.press(Key::kEscape), g.run();
    CHECK(g.ui.screen() == Screen::kLoadout && on() == mine[2], "back where it was");
}

void settings_survive_saving() {
    Settings s, back;
    Profile p, p_back;
    s.field_of_view = 104, s.quality = Settings::kUltra, s.text_size = 2, s.team_colours = 1, s.crosshair.length = 14, s.crosshair.dot = false;
    s.tuning.mouse_speed = 7.5f, s.tuning.flip_vertical = true, s.solid_panels = true, s.volume = 0.35f;
    s.music_in = {.menu = 0.9f, .hiding = 0, .hunt = 0.2f, .last_seconds = 0.3f, .round_over = 0.4f, .match_over = 0.5f};
    rebind(s.bindings, Action::kDecoy, Key::kT);
    p.maps = 0b101, p.friends_map = 6, p.team_size = 4, p.hunter = "tinker";
    const int painted = find_weapon(finish_table()[3].weapon);
    p.finish[painted] = 3, p.wear[painted] = 0.4f;
    p.gloves = 4, p.glove_wear = 0.3f, p.prop.which = {2, 0, 8};
    read_text(to_text(s, p), back, p_back);
    CHECK(to_text(s, p) == to_text(back, p_back), "%s", to_text(back, p_back).c_str());
    CHECK(back.field_of_view == 104 && back.bindings[size_t(Action::kDecoy)].keyboard == Key::kT && p_back.maps == 0b101 && p_back.friends_map == 6 && p_back.hunter == "tinker", "read back");
    CHECK(back.music_in.menu == 0.9f && back.music_in.hiding == 0 && back.music_in.match_over == 0.5f, "the music of each moment");
    Settings older;
    read_text("volume-music 0.2\n", older, p_back);
    CHECK(older.music == 0.2f && older.music_in.menu == 1 && older.music_in.match_over == 1, "settings from before there was a volume for each moment");
    CHECK(p_back.gloves == 4 && p_back.glove_wear == 0.3f && p_back.prop == p.prop, "the gloves, or the Prop");
    p.gloves = -1, p.glove_wear = 0;
    Profile bare;
    read_text(to_text(s, p) + "gloves a-pair-from-a-later-version 0.3\n", back, bare);
    CHECK(bare.gloves == -1, "unknown gloves are left off");
    // A damaged file never breaks the game.
    for (const auto& [saved, wanted] : {std::pair("maps 7\n", 255), std::pair("maps 5\n", 5), std::pair("maps 7\nmaps-known 4\n", 7), std::pair("maps 15\nmaps-known 4\n", 255), std::pair("maps 15\nmaps-known 5\n", 15), std::pair("maps 31\nmaps-known 5\n", 255)}) {
        Profile chosen;
        read_text(saved, back, chosen);
        CHECK(chosen.maps == wanted, "%s was read as %d", saved, int(chosen.maps));
    }
    const std::string whole = to_text(s, p);
    for (size_t cut = 0; cut < whole.size(); cut += 7) read_text(whole.substr(cut), back, p_back);
    read_text("field_of_view 9999\nteam_size -4\nnonsense\n\xFF\xFE", back, p_back);
    CHECK(back.field_of_view <= 110 && p_back.team_size >= 4 && p_back.maps != 0, "kept within limits");
}

void keys_never_clash() {
    Bindings b = standard_bindings();
    const Key reload = b[size_t(Action::kReload)].keyboard;
    const Action lost = rebind(b, Action::kInspect, reload);
    CHECK(lost == Action::kReload, "Inspect takes the key from Reload");
    CHECK(b[size_t(Action::kInspect)].keyboard == reload && b[size_t(Action::kReload)].keyboard != reload, "only one has it");
    const Bindings s = standard_bindings();
    for (size_t i = 0; i < kActionCount; ++i)
        for (size_t j = i + 1; j < kActionCount; ++j) {
            const ActionGroup gi = group_of(Action(i)), gj = group_of(Action(j));
            if (gi != gj && gi != ActionGroup::kEveryone && gj != ActionGroup::kEveryone) continue;
            for (Key a : {s[i].keyboard, s[i].second})
                for (Key c : {s[j].keyboard, s[j].second}) CHECK(a == Key::kNone || a != c || (i >= size_t(Action::kChoose1) || j >= size_t(Action::kChoose1)), "%s and %s", name_of(Action(i)), name_of(Action(j)));
        }
}

// A key pressed and let go between two frames still counts, once.
void quick_presses_count() {
    ControlReader r;
    const Key jump = r.bindings[size_t(Action::kJump)].keyboard;
    r.handle({.what = InputEvent::What::kPress, .key = jump});
    r.handle({.what = InputEvent::What::kRelease, .key = jump});
    CHECK(r.take(kFrame, false).is_pressed(Action::kJump), "seen");
    CHECK(!r.take(kFrame, false).is_pressed(Action::kJump), "only once");
    r.handle({.what = InputEvent::What::kPress, .key = r.bindings[size_t(Action::kForward)].keyboard});
    CHECK(r.take(kFrame, false).move.y == 1, "walking");
    r.handle({.what = InputEvent::What::kLoseFocus});
    CHECK(r.take(kFrame, false).move.y == 0, "stops when another app comes to the front");
}

// Sprint runs while it is held. Pressed twice in a row it goes on by itself until the next press.
void pressing_run_twice_keeps_running() {
    ControlReader r;
    const Key run = r.bindings[size_t(Action::kSprint)].keyboard, pad = r.bindings[size_t(Action::kSprint)].pad, ahead = r.bindings[size_t(Action::kForward)].keyboard;
    const auto down = [&](Key k) { r.handle({.what = InputEvent::What::kPress, .key = k}); };
    const auto up = [&](Key k) { r.handle({.what = InputEvent::What::kRelease, .key = k}); };
    const auto runs = [&](int frames = 1) {
        bool all = true;
        for (int i = 0; i < frames; ++i) all = r.take(kFrame, false).is_held(Action::kSprint) && all;
        return all;
    };
    const int soon = int(0.1f / kFrame), later = int(1 / kFrame);
    down(ahead);
    down(run);
    CHECK(runs(later), "runs while it is held");
    up(run);
    CHECK(!runs(), "and stops with the key");
    r.take(1, false);
    down(run), runs(soon), up(run), runs(soon), down(run);
    CHECK(runs(soon), "runs from the second press on");
    up(run);
    CHECK(runs(later), "and goes on without the key");
    up(ahead), runs(later), down(ahead);
    CHECK(runs(later), "also after standing still");
    down(run);
    CHECK(!runs(later), "stops with the next press, even if that is held");
    up(run), r.take(1, false);
    down(run), runs(soon), up(run), runs(later), down(run), runs(soon), up(run);
    CHECK(!runs(), "two slow presses are only two presses");
    r.take(1, false);
    for (int i = 0; i < 2; ++i) down(run), runs(soon), up(run), runs(soon);
    CHECK(runs(), "running on again");
    r.crouches(true);
    CHECK(!runs(), "crouching ends it");
    for (int i = 0; i < 2; ++i) down(run), runs(soon), up(run), runs(soon);
    CHECK(runs(), "but does not keep it from starting again");
    r.let_go();
    CHECK(!runs(), "a menu ends it");
    // On a controller one press is enough, and it ends when the stick is let go.
    up(ahead), r.take(1, false);
    r.handle({.what = InputEvent::What::kSticks, .at = {0, 1}});
    down(pad), runs(), up(pad);
    CHECK(runs(later), "one press of the stick runs on");
    r.handle({.what = InputEvent::What::kSticks});
    runs(2);
    r.handle({.what = InputEvent::What::kSticks, .at = {0, 1}});
    CHECK(!runs(), "it does not end with the stick");
}

// What the player does in the menus has one sound each, and what they did not do has none.
void actions_have_sounds() {
    using Cues = std::vector<Cue>;
    Game g;
    const auto heard = [&g] { return std::exchange(g.heard, {}); };
    g.open("main");
    CHECK(heard().empty(), "a screen that is only there makes a sound");
    g.press(Key::kDown), g.press(Key::kDown);
    CHECK((heard() == Cues{Cue::kHover, Cue::kHover}), "moving the focus");
    g.press(Key::kReturn);
    CHECK((heard() == Cues{Cue::kPress}), "a button");
    g.press(Key::kEscape);
    CHECK((heard() == Cues{Cue::kBack}), "going back");

    g.ui.show_settings(SettingsPage::kSound);
    g.run();
    heard();
    g.point({700, 500}), g.point({1190, 730}), g.point({1200, 735});
    CHECK((heard().back() == Cue::kHover), "pointing at a button");
    g.run(1);
    CHECK(heard().empty(), "resting on it");
    g.press(Key::kMouseLeft);
    CHECK((heard() == Cues{Cue::kPress}) && g.was_asked(Request::What::kTestWhistle), "the test whistle");
    g.press(Key::kE);
    CHECK((heard() == Cues{Cue::kTab}), "another page");

    g.ui.open_friends(true);
    g.run(0.1f);
    CHECK((heard() == Cues{Cue::kOpen}), "a panel opens");
    g.press(Key::kEscape);
    CHECK((heard() == Cues{Cue::kClose}), "a panel closes");
    g.ui.notify("Hello");
    g.run(0.1f);
    CHECK((heard() == Cues{Cue::kMessage}), "a message");

    // The keys and the stick that move the player are not for the menus.
    for (const char* scene : {"hunter-hunt", "prop-hiding", "prop-hunt"}) {
        Game m;
        m.open(scene);
        m.heard.clear();
        m.ui.handle({.what = InputEvent::What::kSticks, .at = {1, 0}});
        m.run(1);
        for (Key k : {Key::kUp, Key::kLeft, Key::kSpace, Key::kE, Key::kQ, Key::k1, Key::kMouseLeft, Key::kPadBottom, Key::kPadL1}) m.press(k);
        CHECK(m.heard.empty(), "%s: playing makes the sound %d of the menus", scene, m.heard.empty() ? 0 : int(m.heard[0]));
        m.press(Key::kEscape), m.press(Key::kEscape);
        CHECK((m.heard == Cues{Cue::kOpen, Cue::kClose}), "%s: the pause menu", scene);
    }
}

// While the scores are held open, the pointer and a few keys belong to them and everything else to the match.
void teammates_can_be_muted() {
    using W = InputEvent::What;
    Game g;
    g.open("hunter-hunt");
    const auto muted = [&] {
        std::string names;
        for (const HudPlayer& p : g.match.hud().players)
            if (p.muted) names += p.name + " ";
        return names;
    };
    const auto keeps = [&](Key k) { return g.ui.keeps({.what = W::kPress, .key = k}); };
    CHECK(!keeps(Key::kMouseLeft) && !keeps(Key::kUp) && !g.ui.borrows_pointer(), "the match lost keys while nothing is open");
    g.press(Key::kReturn), g.press(Key::kDown), g.press(Key::kReturn);
    CHECK(!g.was_asked(Request::What::kMute), "somebody was muted without the scores");

    g.ui.handle({.what = W::kPress, .key = Key::kTab});
    g.run();
    CHECK(g.ui.borrows_pointer() && !g.ui.wants_pointer(), "the scores need the pointer, and the match goes on");
    CHECK(keeps(Key::kMouseLeft) && keeps(Key::kReturn) && keeps(Key::kDown) && keeps(Key::kPadUp) && keeps(Key::kPadBottom) && g.ui.keeps({.what = W::kLook, .by = {5, 0}}), "the match hears what was meant for the scores");
    CHECK(!keeps(Key::kW) && !keeps(Key::kSpace) && !g.ui.keeps({.what = W::kRelease, .key = Key::kMouseLeft}) && !g.ui.keeps({.what = W::kSticks, .at = {0, 1}}), "you stop walking to look at the scores");
    g.ui.handle({.what = W::kPress, .key = Key::kTab, .repeat = true});
    g.ui.handle({.what = W::kSticks, .at = {0, -1}});
    g.press(Key::kSpace), g.press(Key::kReturn);
    CHECK(muted().empty(), "%swas muted before a row was picked", muted().c_str());
    g.press(Key::kDown), g.press(Key::kDown), g.press(Key::kSpace), g.press(Key::kReturn);
    CHECK(muted() == "Otto ", "the second row is %s", muted().c_str());
    g.press(Key::kPadUp), g.press(Key::kPadBottom), g.press(Key::kPadDown), g.press(Key::kPadBottom);
    CHECK(muted() == "Maya ", "a controller muted %s", muted().c_str());
    g.point({387, 528}), g.press(Key::kMouseLeft);
    CHECK(muted() == "Maya Nils ", "the pointer, beside the button, muted %s", muted().c_str());

    g.ui.handle({.what = W::kRelease, .key = Key::kTab});
    g.press(Key::kMouseLeft);
    CHECK(!g.ui.borrows_pointer() && muted() == "Maya Nils ", "a button that is gone was pressed");
    HudState alone = g.match.hud();
    for (HudPlayer& p : alone.players) p.can_mute = false;
    g.ui.handle({.what = W::kPress, .key = Key::kTab});
    g.ui.update(kFrame, g.pixels, g.match.menu(), alone);
    CHECK(!g.ui.borrows_pointer(), "with nobody to mute, the mouse still turns you");

    g.open("lobby");
    g.asked.clear();
    g.point({417, 328}), g.press(Key::kMouseLeft);
    CHECK(g.was_asked(Request::What::kMute) && g.match.menu().hunters[1].muted, "Maya's button in the lobby");
}

// All that was said since it was last asked, in one piece.
std::string words(Game& g) {
    std::string all;
    for (const SpokenLine& l : std::exchange(g.said, {})) all += (all.empty() ? "" : " | ") + l.text;
    return all;
}

void signs_become_words() {
    const std::pair<const char*, const char*> lines[] = {
        {"6 v 6, first to 4", "6 versus 6, first to 4"}, {"3 – 2", "3 to 2"}, {"85%", "85 percent"}, {"95°", "95 degrees"}, {"Hidden for 9:58", "Hidden for 9 minutes 58 seconds"}, {"in 1:00", "in 1 minute"}, {"“Hello”", "Hello"}, {"MP5: 30 rounds", "MP5: 30 rounds"}};
    for (const auto& [shown, spoken] : lines) CHECK(for_the_ear(shown) == spoken, "'%s' sounds like '%s'", shown, for_the_ear(shown).c_str());
    const std::pair<const char*, const char*> keys[] = {{"↑ ↓", "up and down"}, {"1 2 3", "1, 2 and 3"}, {"Esc", "Escape"}, {"Right stick", "Right stick"}, {"pad-cross", "Cross"}, {"/", "slash"}, {"L1 R1", "L1 and R1"}};
    for (const auto& [shown, spoken] : keys) CHECK(spoken_key(shown) == spoken, "the key '%s' sounds like '%s'", shown, spoken_key(shown).c_str());
}

// Moving through a screen without seeing it: every single thing that can have the focus says what it is.
void everything_says_what_it_is() {
    std::string error;
    const std::vector<Credit> credits = read_credits(PH_CONTENT, error);
    int controls = 0;
    for (const std::string& scene : SampleMatch::scenes()) {
        Game g;
        g.ui.credits = credits;
        g.ui.settings.read_aloud = true;
        g.open(scene.c_str());
        const std::string first = words(g);
        CHECK(first.size() > 8, "%s says only '%s' when it opens", scene.c_str(), first.c_str());
        // Those of the keyboard and the controller, and with "Private match" and the lists open.
        for (const Key by : {Key::kTab, Key::kDown, Key::kRight}) {
            if (!g.ui.wants_pointer() || (by == Key::kTab && g.ui.screen() == Screen::kMatch)) continue;  // There it holds the scores open.
            std::set<std::string> all;
            for (int i = 0; i < 60; ++i) {
                g.press(by);
                const std::string now = words(g);
                if (by == Key::kTab && scene != "problem" && scene != "account-copy" && scene != "barrel-look-hunter") CHECK(!now.empty(), "%s: something is silent after '%s'", scene.c_str(), all.empty() ? "nothing" : all.rbegin()->c_str());
                for (const char* bad : {"button", "switch", "slider", "list", ",", "."}) CHECK(!now.starts_with(bad), "%s has something without a name: '%s'", scene.c_str(), now.c_str());
                CHECK(now.find(", ,") == std::string::npos && now.find("..") == std::string::npos && now.find("  ") == std::string::npos, "%s: '%s'", scene.c_str(), now.c_str());
                if (by == Key::kTab && !now.empty() && !all.insert(now).second && i > 40) break;
            }
            controls += int(all.size());
        }
    }
    CHECK(controls > 150, "only %d controls spoke", controls);
}

void only_who_wants_it_is_read_to() {
    for (const std::string& scene : SampleMatch::scenes()) {
        Game g;
        g.open(scene.c_str());
        g.press(Key::kTab), g.press(Key::kReturn), g.press(Key::kEscape);
        g.ui.notify("Hello");
        g.run(1);
        CHECK(g.said.empty(), "%s: '%s'", scene.c_str(), words(g).c_str());
    }
}

void menus_are_read_aloud() {
    Game g;
    g.ui.settings.read_aloud = true;
    const auto after = [&g](Key k) { return words(g), g.press(k), words(g); };
    const auto says = [](const std::string& now, const char* wanted) { CHECK(now == wanted, "'%s' instead of '%s'", now.c_str(), wanted); };
    g.run(0.1f);
    says(words(g), "A Fistful of Props. Main menu");
    g.run(1);
    says(words(g), "up and down: Move. Return: Select. P: Invite friends");
    says(after(Key::kDown), "Play, button");
    says(after(Key::kDown), "Loadout, button");
    CHECK(g.said.empty(), "said twice");
    g.run(2);
    says(words(g), "");
    // What the player does cuts off what is being said. The rest waits for its turn.
    g.press(Key::kReturn);
    g.run(1);
    CHECK(g.said.size() == 3 && g.said[0].at_once && g.said[0].text == "Loadout. MP5" && !g.said[1].at_once && !g.said[2].at_once, "a screen, where it starts, and its keys");
    CHECK(g.said[1].text.starts_with("Plain, chosen, 1 of 5") && g.said[2].text.starts_with("1, 2, 3, 4 and 5: What you carry"), "'%s'", words(g).c_str());
    const std::vector<OwnedSkin> skins = skins_for(g.ui.progress, find_weapon("mp5"));
    const char* made = finish_table()[size_t(skins[1].look)].name;
    CHECK(after(Key::kRight).starts_with(std::string(made) + ", 2 of 5. "), "a skin made for it");
    says(after(Key::kReturn), "chosen, 2 of 5");
    CHECK(after(Key::k2).starts_with("Desert Eagle | Plain, chosen, 1 of 4"), "another slot, and what it has on");
    CHECK(after(Key::k1).starts_with(std::string("MP5 | ") + made + ", chosen, 2 of 5. "), "back at the first");
    CHECK(after(Key::kE).starts_with("Rifles | AK-47, 1 of 3. Rifle. "), "the next category");
    says(after(Key::kUp), "Shotguns, 3 of 7");
    CHECK(after(Key::kQ).starts_with("SMGs | MP5, chosen, 1 of 1. SMG. "), "and the one before");
    CHECK(after(Key::kReturn).starts_with("MP5 | "), "choosing one goes to its skins");
    CHECK(after(Key::k4).starts_with("Gloves, Ranch leathers | Ranch leathers, chosen, 1 of 7. The Marshal’s own. "), "the gloves");
    CHECK(after(Key::kRight).starts_with("Kraken’s Reach, 2 of 7. "), "another pair");
    says(after(Key::kReturn), "chosen, 2 of 7");
    g.press(Key::kEscape);
    g.ui.notify("Hello");
    g.run(0.1f);
    CHECK(words(g).find("Hello") != std::string::npos, "a message");

    g.ui.carry(find_weapon("ak-47"));
    g.open("loadout");
    g.point({590, 340}), words(g);
    g.run(1);
    says(words(g), "Turn the weapon. Drag to turn it, scroll to look closer");
    g.point({92, 266}), g.run(1);
    says(words(g), "Primary, AK-47, open");
    g.point({976, 794}), g.run(1);
    says(words(g), "Look closer, button");
    says(after(Key::kF), "A closer look");
    g.point({848, 778}), g.run(1);
    says(words(g), "Inspect, button. Press it twice to show off");
    g.point({590, 778}), g.run(1);
    says(words(g), "Show the weapon, On its own, chosen");
    says(after(Key::kH), "In your hands");
    g.press(Key::kRight);
    says(after(Key::kH), "On its own, 1 of 2");
    g.open("hunters");
    g.point({704, 400}), g.run(1);
    CHECK(words(g).ends_with("Turn the Hunter. Drag to turn them, scroll to look closer"), "the Hunter");

    g.open("loadout-gloves-close");
    words(g);
    says(after(Key::kH), "In your hands");

    // A value that changes is said alone.
    g.open("settings-graphics");
    words(g);
    for (int i = 0; i < 20 && (g.said.empty() || g.said.back().text != "HDR, on, switch. Brighter sun and glints on displays that support it"); ++i) g.press(Key::kTab);
    says(after(Key::kLeft), "off");
    says(after(Key::kDown), "Field of view, 95 degrees, slider");
    says(after(Key::kRight), "97 degrees");
    for (int i = 0; i < 5; ++i) g.press(Key::kUp);
    says(after(Key::kLeft), "");  // It is the first already.
    says(after(Key::kRight), "Balanced, 2 of 4");
    says(after(Key::kDown), "Frame rate, Match display, 120, list");
    says(after(Key::kReturn), "4 choices. Move up or down");
    g.press(Key::kDown);
    says(after(Key::kDown), "60, 2 of 4");
    says(after(Key::kReturn), "Frame rate, 60, list");
    says(after(Key::kE), "Controls, open, 2 of 6");

    // The pointer reads what it rests on, but not everything on its way there.
    g.point({900, 700}), g.run(1), words(g);
    for (float y = 130; y < 540; y += 20) g.ui.handle({.what = InputEvent::What::kPointer, .at = {150, y}}), g.run(kFrame);
    says(words(g), "");
    g.run(0.5f);
    says(words(g), "Credits, 6 of 6");

    // Turning it off is the last thing said.
    g.ui.show_settings(SettingsPage::kAccessibility);
    g.run(1);
    g.point({890, 725}), g.run(0.5f);
    CHECK(words(g).ends_with("Read menus aloud, on, switch"), "its own switch");
    says(after(Key::kMouseLeft), "Read menus aloud, off");
    says(after(Key::kE), "");
    g.point({150, 440}), g.press(Key::kMouseLeft), g.point({890, 725});
    g.press(Key::kMouseLeft), g.run(0.5f);
    says(words(g), "Read menus aloud, on, switch");
}

void typing_a_code_is_read_aloud() {
    Game g;
    g.ui.settings.read_aloud = true;
    g.ui.open_friends(true);
    g.run(1), words(g);
    g.ui.enter_text("k"), g.run(0.1f);
    CHECK(words(g) == "K", "a letter");
    CHECK((g.press(Key::kDelete), words(g)) == "K, deleted", "and without it");
    g.ui.enter_text(kCode), g.run(0.2f);
    const std::string done = words(g);
    CHECK(done == "The code is complete | Join, button" || done == "The code is complete", "'%s'", done.c_str());
    g.open("friends-invite");
    CHECK(words(g).find("K, 7, Q, F, then, 2, M, X, A, then") != std::string::npos, "the code to send");
}

void hunters_are_read_aloud() {
    Game g;
    g.ui.settings.read_aloud = true;
    g.ui.profile.hunter = hunter_kinds[0].id;
    g.open("hunters");
    CHECK(words(g).starts_with("Choose your Hunter. All Hunters play the same."), "the screen");
    for (size_t i = 1; i < hunter_kinds.size(); ++i) {
        g.press(Key::kRight);
        const HunterKind& h = hunter_kinds[i];
        const std::string now = words(g);
        CHECK(now.starts_with(h.name + ", " + place_of(int(i), int(hunter_kinds.size()))) && now.find(h.line) != std::string::npos && now.find(h.gloves) != std::string::npos, "'%s'", now.c_str());
    }
    g.press(Key::kReturn);
    CHECK(words(g).starts_with("your Hunter, "), "choosing one");
}

void matches_are_read_aloud() {
    const auto hears = [](Game& g, const char* wanted) {
        const std::string now = words(g);
        CHECK(now.find(wanted) != std::string::npos, "'%s' without '%s'", now.c_str(), wanted);
    };
    Game g;
    g.ui.settings.read_aloud = true;
    g.open("prop-hiding");
    hears(g, "What will you be? 1, Wine barrel, chosen, Large, 180 health, Slow. 2, Amphora");
    g.open("prop-popped");
    g.run(0.5f);
    const std::string popped = words(g);
    CHECK(popped.find("You got popped. June found you as a cheese wheel.") != std::string::npos && popped.find("Right click: Previous. Click: Next") != std::string::npos, "popped: '%s'", popped.c_str());
    g.open("round-over");
    hears(g, "Your team 3, other team 2. Last one standing: Ines, as a hay bale. Found by you. Swap sides. You hide next, in 5 seconds");
    g.open("match-over");
    hears(g, "Best hider: Kit. Hidden for 9 minutes 58 seconds");

    // News, one at a time.
    g.open("prop-hunt"), words(g);
    HudState hud = g.match.hud();
    const auto show = [&](float seconds) {
        for (int i = 0; i < int(std::ceil(seconds / kFrame)); ++i) {
            g.ui.update(kFrame, g.pixels, g.match.menu(), hud);
            for (SpokenLine& l : g.ui.take_lines()) g.said.push_back(std::move(l));
        }
    };
    show(1), words(g);
    hud.prop.locked = true, show(0.1f);
    CHECK(words(g) == "Locked", "locking");
    hud.prop.health -= 20, show(0.1f), hud.prop.health -= 25, show(1);
    CHECK(words(g) == "Hit. 135 health left", "two shots are one line");
    hud.prop.whistle_in = 5, show(0.1f), hud.prop.whistle_in = 4, show(0.1f);
    CHECK(words(g) == "You whistle in 5 seconds", "once for each whistle");
    hud.feed.insert(hud.feed.begin(), {HudFeedRow::What::kPoppedProp, "Maya", "Kit", find_form("amphora"), false, 0}), show(0.5f);
    CHECK(words(g) == "Maya found Kit, an amphora. 5 hiding", "who was found, once");
    hud.seconds_left = 60, show(0.1f);
    CHECK(words(g) == "1 minute left", "the clock");
    hud.reconnecting = true, show(0.5f);
    CHECK(words(g) == "Finding the server again", "trouble");

    g.open("hunter-hunt"), words(g);
    hud = g.match.hud(), hud.hunter.selector = true, show(0.5f), words(g);
    hud.hunter.full_auto = true, show(0.1f);
    CHECK(words(g) == "Full auto", "what the trigger does");
    hud.hunter.full_auto = false, show(0.1f);
    CHECK(words(g) == "Single shots", "and back");

    // Your own replay waits for the end of what is being said, and names its key. What happens meanwhile comes after it.
    g.open("prop-popped"), words(g);
    const HudReplay replay = [] {
        Game other;
        other.open("prop-replay");
        return other.match.hud().replay;
    }();
    hud = g.match.hud(), show(0.5f), words(g);
    hud.replay = replay, show(0.5f);
    hud.feed.insert(hud.feed.begin(), {HudFeedRow::What::kPoppedProp, "Maya", "Kit", find_form("amphora"), false, 0}), show(0.5f);
    const bool cuts = std::any_of(g.said.begin(), g.said.end(), [](const SpokenLine& l) { return l.at_once; });
    std::string now = words(g);
    CHECK(now == "Replay. How June found you as a cheese wheel | Space: Skip" && !cuts, "a replay: '%s'", now.c_str());
    hud.replay = {}, show(1), now = words(g);
    CHECK(now.starts_with("Maya found Kit, an amphora.") && now.find("popped") == std::string::npos, "after the replay: '%s'", now.c_str());

    // The last catch comes before the results. Nobody hears them early, or the headline twice.
    for (const char* scene : {"round-over", "match-over"}) {
        g.open("prop-popped"), words(g);
        g.open(scene), words(g);
        const HudState full = g.match.hud();
        const std::string wins = "Your team " + std::to_string(full.my_wins);
        hud = full, hud.stage = Stage::kHunt, show(0.5f), words(g);
        hud = full, hud.results_age = -1, show(1), now = words(g);
        CHECK(!now.empty() && now.find("Last one standing") == std::string::npos && now.find("Swap") == std::string::npos && now.find("Play again") == std::string::npos && now.find("Best hider") == std::string::npos, "%s, too early: '%s'", scene, now.c_str());
        const std::string headline = now.substr(0, now.find_first_of(".!"));
        hud.replay = replay, hud.replay.last_catch = true, show(1), now = words(g);
        CHECK(now == "Last catch. June found you as a cheese wheel | Space: Skip", "%s, the last catch: '%s'", scene, now.c_str());
        hud.replay = {}, hud.results_age = 0, show(1), now = words(g);
        CHECK(now.find(full.stage == Stage::kRoundOver ? wins : "Best hider") != std::string::npos && now.find(headline) == std::string::npos, "%s, the results: '%s' after '%s'", scene, now.c_str(), headline.c_str());
    }

    // Holding the scores reads them, and letting go ends it.
    g.open("hunter-hunt"), words(g);
    g.ui.handle({.what = InputEvent::What::kPress, .key = Key::kTab}), g.run(0.5f);
    const std::string table = words(g);
    for (const HudPlayer& p : g.match.hud().players) CHECK(table.find((p.you ? "You" : p.name) + ", ") != std::string::npos, "%s is not in the scores", p.name.c_str());
    g.ui.handle({.what = InputEvent::What::kRelease, .key = Key::kTab}), g.run(0.1f);
    CHECK(g.said.size() == 1 && g.said[0].at_once && g.said[0].text.empty(), "quiet again");

    // A Hunter listens for whistles, so whatever can wait does.
    g.open("hunter-whistle"), words(g);
    hud = g.match.hud(), show(0.5f), words(g);
    g.ui.notify("Hello"), show(0.5f);
    CHECK(g.said.empty(), "'%s' over a whistle", words(g).c_str());
    hud.sounds.clear(), show(0.1f);
    CHECK(words(g).ends_with("Otto shot a decoy | Hello"), "everything after it");
}

// What a Hunter hears is what a Hunter sees, even if the match were to hand over more by mistake.
void hunters_never_hear_a_living_props_form() {
    for (const char* scene : {"hunter-hiding", "hunter-hunt", "hunter-whistle", "hunter-frenzy", "scoreboard"}) {
        Game g;
        g.ui.settings.read_aloud = true;
        g.open(scene), words(g);
        HudState told = g.match.hud();
        for (HudPlayer& p : told.players)
            if (p.team == Team::kProps && p.alive) p.form = find_form("wine-barrel"), p.health = 17;
        told.sounds.clear();
        std::string all;
        for (int i = 0; i < 240; ++i) {
            if (i == 60) g.ui.handle({.what = InputEvent::What::kPress, .key = Key::kTab});
            if (i == 120) told.round += 1;  // Everything is read again.
            g.ui.update(kFrame, g.pixels, g.match.menu(), told);
            for (const SpokenLine& l : g.ui.take_lines()) all += l.text + " | ";
        }
        CHECK(all.size() > 50 && all.find("barrel") == std::string::npos && all.find("17") == std::string::npos, "%s: '%s'", scene, all.c_str());
    }
}

// Whatever others made comes with its licence, and all of it can be written on the screen.
void licences_are_complete() {
    std::string error;
    const std::vector<Credit> credits = read_credits(PH_CONTENT, error);
    CHECK(error.empty(), "%s", error.c_str());
    std::set<std::string> names;
    for (const Credit& c : credits) {
        CHECK(names.insert(c.name).second && !c.group.empty() && !c.by.empty() && !c.use.empty() && !c.licence.empty() && !c.url.empty(), "something is missing or double for %s", c.name.c_str());
        // Only what is in the public domain may do without a text.
        const bool free = c.licence.find("ublic domain") != std::string::npos;
        std::string text;
        for (const std::string& paragraph : c.text) text += paragraph + "\n";
        CHECK(free ? c.text.size() == 2 && !c.text[0].empty() : text.size() > 500, "the licence of %s has %zu letters", c.name.c_str(), text.size());
        for (const std::string& t : {c.name, c.by, c.use, c.licence, c.in_short, c.url, text})
            for (size_t at = 0; at < t.size();) {
                const uint32_t letter = next_character(t, at);
                CHECK(letter == ' ' || letter == '\n' || atlas.has(Font::kBody, letter), "%s needs character %u", c.name.c_str(), letter);
            }
    }
    CHECK(credits.size() >= 14, "only %zu are listed", credits.size());

    // Everything can be reached with the keys, and read to its end.
    Game g;
    g.ui.credits = credits;
    g.open("settings-credits");
    std::set<size_t> pages;  // By how much is drawn on them.
    g.point({600, 261}), g.press(Key::kMouseLeft);
    for (size_t i = 0; i < credits.size(); ++i) {
        if (i) g.press(credits[i].group == credits[i - 1].group ? Key::kDown : Key::kRight);
        g.run(), pages.insert(g.ui.painter().shapes().size());
    }
    CHECK(pages.size() >= 10, "only %zu pages look different", pages.size());
    for (int group = 0; group < 3; ++group) g.press(Key::kLeft);
    g.run();
    const std::vector<UiShape> top = g.ui.painter().shapes();
    g.press(Key::kReturn), g.run(1);
    CHECK(!same(top, g.ui.painter().shapes()), "Return does not turn the page");
    g.press(Key::kReturn), g.run(1);
    CHECK(top.size() == g.ui.painter().shapes().size(), "after the last page comes the first");
}

}  // namespace

// The first launch: the studio's film, then the game's logo, then the main menu.
void the_game_introduces_itself() {
    Game g;
    g.ui.settings.read_aloud = true;
    g.ui.behind_film = true;
    g.ui.arrive();
    g.run(3);
    const auto parts = [&] { return shows(g.ui.painter().shapes(), kLogoParts); };
    CHECK(g.ui.arriving() && g.ui.quiet() && g.heard.empty() && g.said.empty(), "it began behind the film");
    CHECK(!shows(g.ui.painter().shapes(), kLogo), "the logo is on the menu already");
    g.ui.behind_film = false;
    g.run(1.2f);
    CHECK(parts() && g.ui.quiet() && g.heard == std::vector<Cue>({Cue::kJump, Cue::kPeek}), "%zu sounds", g.heard.size());
    g.run(1.2f);
    CHECK(!g.ui.arriving() && !g.ui.quiet() && !parts() && shows(g.ui.painter().shapes(), kLogo), "the menu is there");
    CHECK(!g.said.empty(), "and is read aloud");
    g.press(Key::kReturn);
    CHECK(g.ui.screen() == Screen::kPlay, "Return opens Play");

    Game hurried;
    hurried.ui.arrive();
    hurried.run(0.5f);
    hurried.press(Key::kReturn);  // Only brings the menu.
    CHECK(hurried.ui.screen() == Screen::kMain && !hurried.ui.quiet(), "a key brings the menu, and does nothing else");
    hurried.run(0.6f);
    CHECK(!hurried.ui.arriving(), "it takes too long after a key");
    hurried.press(Key::kReturn);
    CHECK(hurried.ui.screen() == Screen::kPlay, "the next key is for the menu");

    Game invited;  // A friend's link started the game.
    invited.ui.arrive();
    invited.ui.open_friends(true);
    invited.run(0.1f);
    CHECK(!invited.ui.arriving(), "the logo is in the way of an invitation");

    Game calm;
    calm.ui.settings.reduce_motion = true;
    calm.ui.arrive();
    calm.run(0.1f);
    CHECK(!calm.ui.arriving() && shows(calm.ui.painter().shapes(), kLogo), "it moves for somebody who wants less of that");
}

// --- The inventory ---

// The places of what it shows for these words, in their order.
std::vector<Belonging> found(const std::vector<Belonging>& all, const Wanted& wanted) {
    std::vector<Belonging> out;
    for (int i : pick_out(all, wanted)) out.push_back(all[size_t(i)]);
    return out;
}

void everything_earned_is_listed() {
    Progress p;
    CHECK(belongings_of(p, hunter_kinds).empty(), "a new player has earned nothing");
    p.items = {{"ak-47", "krakens-toll", 0.0312f, 0, 100}, {"mp5", "ruby", 0.2f, 0, 102}, {"", "scarab-gloves", 0.3f, 0, 101}, {"ak-47", "emerald", 0.5f, 0, 102}, {"ak-47", "gone", 0.1f}, {"gone", "ruby", 0.1f}};
    p.hunters = {"strongman", "detective"}, p.hunter_days = {{"detective", 102}};
    const std::vector<Belonging> all = belongings_of(p, hunter_kinds);
    CHECK(all.size() == 6, "%zu things, without what this version does not know", all.size());
    const auto names = [&](Wanted w) {
        std::string out;
        for (const Belonging& b : found(all, w)) out += (out.empty() ? "" : ", ") + b.name;
        return out;
    };
    const auto is = [&](Wanted w, const char* wanted, const char* what) { const std::string now = names(w); CHECK(now == wanted, "%s: '%s' instead of '%s'", what, now.c_str(), wanted); };
    is({}, "The Detective, Emerald, Ruby, Scarab, Kraken’s Toll, The Strongman", "the newest first, and what nobody wrote a day for last");
    is({.sort = Sort::kName}, "Emerald, Kraken’s Toll, Scarab, The Detective, The Strongman, Ruby", "by name, which begins with the weapon");
    is({.sort = Sort::kType}, "Ruby, Kraken’s Toll, Emerald, Scarab, The Detective, The Strongman", "by type");
    const std::vector<Belonging> rare = found(all, {.sort = Sort::kRarity});
    for (size_t i = 1; i < rare.size(); ++i) CHECK(rare[i - 1].paint >= rare[i].paint, "%s is rarer than %s", rare[i].name.c_str(), rare[i - 1].name.c_str());
    is({.type = int(WeaponCategory::kRifle)}, "Emerald, Kraken’s Toll", "one type");
    is({.type = kHunterType}, "The Detective, The Strongman", "Hunters");
    // Which rarity something has is the owner's to change, so it is not written down here.
    for (int paints = 1; paints < 1 << int(NameColour::kCount); ++paints) {
        std::string wanted;
        for (const Belonging& b : found(all, {}))
            if (paints >> int(b.paint) & 1) wanted += (wanted.empty() ? "" : ", ") + b.name;
        is({.paints = uint8_t(paints)}, wanted.c_str(), "those rarities");
    }
    for (const char* words : {"ak", "AK-47", "ak47", "rifle", "  Ak  "}) is({.words = words}, "Emerald, Kraken’s Toll", words);
    for (const char* words : {"kraken", "kraken's", "KRAKEN’S", "krakens to", "ak kraken", "toll ak"}) is({.words = words}, "Kraken’s Toll", words);
    is({.words = "gloves"}, "Scarab", "gloves");
    is({.words = "aken"}, "Kraken’s Toll", "letters inside a word, when no word begins with them");
    is({.type = kGloveType, .words = "ak"}, "", "under another tab");
    for (const char* words : {"banana", "ak ruby", "ak factory", "é", "\xFF"}) is({.words = words}, "", words);

    p.items.push_back({"ak-47", "krakens-toll", 0.01f, 0, 103}), p.items.push_back({"ak-47", "krakens-toll", 0.9f, 0, 90});
    const std::vector<Belonging> thrice = found(belongings_of(p, hunter_kinds), {.words = "kraken"});
    CHECK(thrice.size() == 1 && thrice[0].count == 3 && thrice[0].wear == 0.01f && thrice[0].day == 103, "three of a kind are one tile, for the least worn one");

    Progress every;
    every.everything = true;
    std::set<std::pair<int, int>> made;
    for (const Belonging& b : belongings_of(every, hunter_kinds)) {
        if (b.weapon < 0) continue;
        CHECK(finish_table()[size_t(b.look)].weapon == std::string_view(weapon_table()[size_t(b.weapon)].id) && made.insert({b.weapon, b.look}).second, "%s on %s", b.name.c_str(), b.of.c_str());
    }
    CHECK(made.size() == finish_table().size(), "%zu skins", made.size());

    // A barrel's name finds all that can come out of it, and nothing else. What is in which is the owner's to change too.
    for (const BarrelKind& barrel : barrel_kinds()) {
        const std::vector<Belonging> in = found(belongings_of(every, hunter_kinds), {.words = barrel.name});
        size_t wanted = 0;
        for (const Finish& f : finish_table()) wanted += f.barrel == barrel.id;
        for (const Glove& g : glove_table()) wanted += g.barrel == barrel.id;
        for (const HunterKind& h : hunter_kinds) wanted += h.barrel == barrel.id;
        CHECK(in.size() == wanted, "%zu found in %s instead of %zu", in.size(), barrel.name.c_str(), wanted);
        for (const Belonging& b : in) {
            const std::string_view from = b.hunter >= 0 ? std::string_view(hunter_kinds[size_t(b.hunter)].barrel) : b.weapon >= 0 ? finish_table()[size_t(b.look)].barrel : glove_table()[size_t(b.look)].barrel;
            CHECK(from == barrel.id, "%s is not in %s", b.whole().c_str(), barrel.name.c_str());
        }
    }
    // What came out of the barrel for a new level is found by that one as well.
    const std::string level = barrel_kinds()[size_t(find_barrel("level"))].name;
    Progress levelled;
    levelled.items = {{"mp5", "ruby", 0.2f, 0, 100}, {"ak-47", "emerald", 0.5f, 0, 101}, {"mp5", "ruby", 0.3f, 0, 102, "level"}};
    const std::vector<Belonging> out = found(belongings_of(levelled, hunter_kinds), {.words = level});
    CHECK(out.size() == 1 && out[0].name == "Ruby" && out[0].count == 2, "%zu found in %s", out.size(), level.c_str());
    CHECK(found(belongings_of(levelled, hunter_kinds), {.words = barrel_kinds()[size_t(find_barrel(finish_table()[size_t(find_finish("mp5", "ruby"))].barrel))].name}).size() >= 1, "and by its own");
}

// So that the colour alone says how rare something is.
void name_colours_can_be_told_apart() {
    const auto bright = [](Colour c) {
        const auto line = [](float v) { return v <= 0.04045f ? v / 12.92f : std::pow((v + 0.055f) / 1.055f, 2.4f); };
        return 0.2126f * line(c.r) + 0.7152f * line(c.g) + 0.0722f * line(c.b);
    };
    const auto apart = [&](Colour a, Colour b) { return (std::max(bright(a), bright(b)) + 0.05f) / (std::min(bright(a), bright(b)) + 0.05f); };
    for (int i = 0; i < int(NameColour::kCount); ++i) {
        const NameColour c = NameColour(i);
        CHECK(apart(on_paper(c), theme::kPaper) >= 4.5f, "%s on paper: %.1f", rarity_name(c), apart(on_paper(c), theme::kPaper));
        CHECK(apart(on_scene(c), theme::kInk) >= 4.5f, "%s on the dark: %.1f", rarity_name(c), apart(on_scene(c), theme::kInk));
        for (int o = 0; o < i; ++o)
            for (const auto colour : {on_paper, on_scene}) {
                const Colour a = colour(c), b = colour(NameColour(o));
                CHECK(std::hypot(a.r - b.r, a.g - b.g, a.b - b.b) > 0.2f, "%s looks like %s", rarity_name(c), rarity_name(NameColour(o)));
            }
    }
}

void the_inventory_can_be_searched() {
    Game g;
    g.ui.settings.read_aloud = true;
    g.open("inventory");
    g.ui.progress.everything = false;
    g.run();
    const auto after = [&g](Key k) { return words(g), g.press(k), words(g); };
    const auto type = [&g](const char* text) {  // As a keyboard does it: the key, and the letter on it.
        for (const char* c = text; *c; ++c) {
            const char one[] = {*c, 0};
            if (*c == 'q') g.press(Key::kQ);
            if (*c == 'e') g.press(Key::kE);
            if (*c == ' ') g.press(Key::kSpace);
            g.ui.enter_text(one);
        }
        g.run(0.1f);
    };
    CHECK(!g.ui.wants_text(), "nobody types yet");
    g.ui.enter_text("ruby");
    g.point({170, 128}), g.press(Key::kMouseLeft);
    CHECK(g.ui.wants_text(), "a click on the field");
    type("qke");
    CHECK(g.ui.wants_text() && g.ui.screen() == Screen::kInventory, "Q and E are letters there");
    for (int i = 0; i < 5; ++i) g.press(Key::kDelete);
    type("ak kraken");
    g.ui.enter_text("\xEF\x9C\x80\x7F");      // An arrow key and Delete also arrive as letters.
    const std::string first = after(Key::kReturn);
    CHECK(!g.ui.wants_text() && first.find("Kraken’s Toll") != std::string::npos && first.find("1 of 1. Legendary, 2 of them") != std::string::npos, "Return goes to what was found: '%s'", first.c_str());
    g.point({170, 128}), g.press(Key::kMouseLeft);
    g.press(Key::kEscape);
    CHECK(!g.ui.wants_text() && g.ui.screen() == Screen::kInventory, "Escape stops typing and stays");
    g.point({278, 128}), g.press(Key::kMouseLeft);
    g.point({1270, 500}), g.run(1);
    CHECK(words(g).find(" of 1.") == std::string::npos, "the cross shows everything again");
    g.point({170, 128}), g.press(Key::kMouseLeft);
    type("banana");
    g.press(Key::kEscape);
    g.point({720, 538}), words(g), g.run(1);
    CHECK(words(g).find("Show everything") != std::string::npos, "nothing was found");
    g.press(Key::kMouseLeft), g.point({146, 262}), g.run(1);
    CHECK(words(g).find("1 of ") != std::string::npos, "and everything is back");
    g.point({170, 128}), g.press(Key::kMouseLeft);
    for (int i = 0; i < 300; ++i) g.ui.enter_text("ä");
    g.run();
    g.press(Key::kEscape), g.press(Key::kEscape);
    CHECK(g.ui.screen() == Screen::kMain, "and out");
}

void things_can_be_put_on() {
    Game g;
    g.ui.settings.read_aloud = true;
    g.open("main");
    g.ui.progress.everything = false;
    g.press(Key::kDown), g.press(Key::kDown), g.press(Key::kDown);
    g.press(Key::kReturn);
    CHECK(g.ui.screen() == Screen::kInventory, "below the Loadout in the main menu");
    const std::string opened = words(g);
    CHECK(opened.find("Inventory. All, 16 items") != std::string::npos, "it says how much there is: '%s'", opened.c_str());
    const int mp5 = find_weapon("mp5"), ak = find_weapon("ak-47");
    const auto changed = [&g] {
        int times = 0;
        for (const Request& r : std::exchange(g.asked, {})) times += r.what == Request::What::kLoadoutChanged;
        return times;
    };
    const auto after = [&g](Key k) { return words(g), g.press(k), words(g); };

    g.ui.carry(ak), g.ui.profile.finish[mp5] = -1;
    g.ui.show_inventory({.words = "mp5 nautilus"});
    g.run(), changed(), words(g);
    g.press(Key::kReturn);
    const std::string large = words(g);
    CHECK(large.find("MP5, Nautilus") != std::string::npos && large.find(rarity_name(rarity_of("mp5", "nautilus"))) != std::string::npos, "it opens large: '%s'", large.c_str());
    CHECK(g.ui.profile.finish[mp5] == -1 && !changed(), "looking changes nothing");
    g.press(Key::kReturn);
    CHECK(g.ui.profile.finish[mp5] == find_finish("mp5", "nautilus") && g.ui.profile.loadout.weapon[0] == mp5 && near(g.ui.profile.wear[mp5], 0.2874f, 1e-4f) && changed(), "it is in their hands, with its wear");
    g.press(Key::kReturn);
    CHECK(!changed(), "once");
    CHECK(after(Key::kEscape).find("in use") != std::string::npos && g.ui.screen() == Screen::kInventory, "back at its tile");

    g.ui.show_inventory({.words = "scarab"});
    g.run(), g.press(Key::kPadBottom), g.press(Key::kPadBottom);
    CHECK(g.ui.profile.gloves == find_glove("scarab-gloves") && changed(), "gloves, with a controller");
    g.press(Key::kPadEast);

    g.ui.show_inventory({.type = kPropType});
    g.run(), g.press(Key::kReturn), g.press(Key::kReturn);
    CHECK((g.ui.profile.prop[PropPart::kSmoke] || g.ui.profile.prop[PropPart::kBurst] || g.ui.profile.prop[PropPart::kLaugh]) && changed(), "what the Prop does");

    // Hunters are seen where they are chosen.
    g.ui.show_inventory({.words = "detective"});
    g.run(), g.press(Key::kReturn);
    CHECK(g.ui.screen() == Screen::kHunters && hunter_kinds[size_t(g.ui.on_show().hunter)].id == "detective" && g.ui.profile.hunter != "detective", "on their own screen");
    g.press(Key::kReturn);
    CHECK(g.ui.profile.hunter == "detective", "chosen there");
    g.press(Key::kEscape);
    CHECK(g.ui.screen() == Screen::kInventory, "and back where they came from");
    CHECK(!take_off_unowned(g.ui.profile, g.ui.progress, hunter_kinds), "all of it is theirs");
}

// All of it with the keys alone: the tabs, the colours, the order.
void the_inventory_can_be_sorted() {
    Game g;
    g.ui.settings.read_aloud = true;
    g.open("inventory");
    g.ui.progress.everything = false;
    g.run();
    const auto after = [&g](Key k) { return words(g), g.press(k), words(g); };
    CHECK(after(Key::kE).starts_with("SMGs"), "E is the next type");
    CHECK(after(Key::kE).starts_with("Rifles"), "and the next");
    CHECK(after(Key::kQ).starts_with("SMGs"), "Q goes back");
    g.press(Key::kQ);
    std::set<std::string> names;
    for (int i = 0; i < 90; ++i) {
        const std::string now = after(Key::kTab);
        for (const char* what : {"Search", "Common, off, switch", "Uncommon, off, switch", "Rare, off, switch", "Epic, off, switch", "Legendary, off, switch", "Sort by"})
            if (now.find(what) != std::string::npos) names.insert(what);
        if (now.starts_with("Legendary, off, switch")) CHECK(after(Key::kReturn).find("on") != std::string::npos, "it goes on");
        if (now.starts_with("Sort by")) g.press(Key::kRight);
        if (names.size() == 7) break;
    }
    CHECK(names.size() == 7, "the keys reach %zu of 7", names.size());
    // Legendary is on, and the order is by rarity: the first tile is the rarest of those.
    const std::string rifles = (g.press(Key::kE), after(Key::kE));
    CHECK(rifles.starts_with("Rifles") && rifles.find("1 of 2") != std::string::npos && rifles.find("Legendary") != std::string::npos, "'%s'", rifles.c_str());
}

int main() {
    std::ifstream file(PH_UI_ATLAS, std::ios::binary);
    atlas_bytes.assign(std::istreambuf_iterator<char>(file), {});
    std::string error;
    CHECK(atlas.read(reinterpret_cast<const uint8_t*>(atlas_bytes.data()), atlas_bytes.size(), error), "%s", error.c_str());
    if (failures) return report();
    hunter_kinds = load_hunter_kinds(PH_CONTENT, error);
    CHECK(!hunter_kinds.empty(), "%s", error.c_str());
    every_letter_is_there();
    every_prop_has_a_picture();
    every_hunter_has_a_card();
    pictures_have_the_size_the_catalogue_gives();
    gloves_keep_their_ids();
    every_screen_draws();
    the_game_introduces_itself();
    a_selector_shows_where_it_stands();
    hunters_never_see_a_living_props_form();
    nothing_covers_your_prop();
    waiting_hunters_see_no_map();
    the_keyboard_reaches_everything();
    controller_reaches_everything();
    screens_leave_whole();
    gloves_can_be_worn();
    weapons_are_seen_in_the_hands();
    hunters_take_turns_with_their_pictures();
    choices_reach_the_match();
    every_weapon_offers_its_own_skins();
    every_look_has_its_own_place();
    menus_show_the_world_behind();
    maps_are_picked();
    blurred_worlds_are_known();
    losing_focus_pauses();
    results_wait_for_the_last_catch();
    teammates_can_be_muted();
    talking_has_to_be_turned_on();
    codes_can_be_entered();
    inviting_shows_a_code();
    a_short_code_is_enough_online();
    problems_are_shown_once();
    a_hunter_can_be_chosen();
    only_met_hunters_can_be_chosen();
    barrels_can_be_looked_into();
    barrels_keep_their_odds();
    things_in_barrels_can_be_inspected();
    a_hunter_can_be_in_a_barrel();
    only_earned_skins_can_be_worn();
    a_barrel_can_be_opened();
    somebody_new_chooses_a_name();
    an_account_is_looked_after();
    servers_can_be_away();
    changed_copies_do_not_play();
    players_can_be_reported();
    barrels_come_from_our_servers();
    the_server_counts_first();
    the_level_has_a_card();
    barrels_are_left_in_peace();
    levels_can_be_looked_through();
    badges_can_be_worn();
    posters_hang_on_the_wall();
    mastery_leads_to_the_loadout();
    a_prop_has_a_look_of_its_own();
    the_top_brings_the_badge_of_the_year();
    a_match_shows_new_badges();
    a_new_level_is_shown();
    a_weapon_reaches_a_level();
    a_hunter_turns_and_comes_closer();
    many_hunters_fit();
    every_weapon_is_sorted();
    every_weapon_can_be_reached();
    every_weapon_is_a_last_chance();
    hidden_tiles_take_no_clicks();
    slots_show_what_is_carried();
    categories_can_be_opened();
    settings_survive_saving();
    keys_never_clash();
    licences_are_complete();
    quick_presses_count();
    pressing_run_twice_keeps_running();
    actions_have_sounds();
    signs_become_words();
    everything_says_what_it_is();
    everything_earned_is_listed();
    name_colours_can_be_told_apart();
    the_inventory_can_be_searched();
    the_inventory_can_be_sorted();
    things_can_be_put_on();
    only_who_wants_it_is_read_to();
    menus_are_read_aloud();
    typing_a_code_is_read_aloud();
    hunters_are_read_aloud();
    matches_are_read_aloud();
    hunters_never_hear_a_living_props_form();
    return report();
}
