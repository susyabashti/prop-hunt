// Checks on the menus and in-match screens. Run with: ctest --test-dir build -R interface
#include <algorithm>
#include <cmath>
#include <cstring>
#include <fstream>
#include <iterator>
#include <set>

#include "check.h"
#include "ui/interface.h"
#include "ui/sample_match.h"

using namespace ph;

namespace {

std::vector<char> atlas_bytes;
Atlas atlas;
constexpr float kFrame = 1 / 60.f;
const char* const kCode = "K7QF-2MXA-9PTD-4WHB-8JRC-5NVE";

// The interface with the pretend match behind it, used the way a platform uses them.
struct Game {
    Interface ui{atlas};
    SampleMatch match{ui.profile};
    float2 pixels = {1440, 900};
    std::vector<Request> asked;
    std::vector<Cue> heard;

    void run(float seconds = 0.5f) {
        for (int i = 0; i < int(std::ceil(seconds / kFrame)); ++i) {
            match.update(kFrame, {});
            ui.update(kFrame, pixels, match.menu(), match.hud());
            for (const Request& r : ui.take_requests()) asked.push_back(r), match.answer(r, ui);
            if (const Cue c = ui.take_cue(); c != Cue::kNone) heard.push_back(c);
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
    bool was_asked(Request::What what) const {
        return std::any_of(asked.begin(), asked.end(), [&](const Request& r) { return r.what == what; });
    }
};

bool same(const std::vector<UiShape>& a, const std::vector<UiShape>& b) { return a.size() == b.size() && std::memcmp(a.data(), b.data(), a.size() * sizeof(UiShape)) == 0; }

bool shows(const std::vector<UiShape>& shapes, PictureId picture) {
    return std::any_of(shapes.begin(), shapes.end(), [&](const UiShape& s) { return s.kind == PH_UI_PICTURE && (s.picture & 0x7FFFFFFF) == picture; });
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
    for (int g = -1; g < int(glove_table().size()); ++g) check(glove(g).name), check(glove(g).cut), check(glove(g).sort), check(glove(g).about);
    for (const Condition& c : kConditions) check(c.name), check(c.about), check(c.about_gloves);
    for (size_t a = 0; a < kActionCount; ++a) check(name_of(Action(a)));
    for (int m = 0; m < kMapCount; ++m) check(map_name(MapId(m))), check(map_about(MapId(m)));
}

void every_prop_has_a_picture() {
    std::set<PictureId> slots;
    for (const PictureFile& p : picture_files()) {
        CHECK(p.slot != kNoPicture && p.slot < PH_UI_PICTURE_SLOTS, "%s is in slot %d", p.file, int(p.slot));
        CHECK(slots.insert(p.slot).second, "%s shares its slot", p.file);
    }
    for (int form = 0; form < int(form_table().size()); ++form) {
        const std::string file = "form-" + std::string(form_table()[size_t(form)].id) + ".png";
        bool found = false;
        for (const PictureFile& p : picture_files()) found |= p.slot == form_picture(form) && p.file == file;
        CHECK(found, "%s", file.c_str());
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
        for (PictureId p : {glove_picture(g), glove_picture_in_hand(g)}) CHECK(p != kNoPicture && seen.insert(p).second, "%s needs two pictures of its own", glove(g).name);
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
    for (Screen screen : {Screen::kPause, Screen::kSettings, Screen::kLoadout, Screen::kSkins}) {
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
    const int own = g.ui.profile.gloves;
    CHECK(own == -1, "a new player wears the Hunter's own");
    g.press(Key::k4);
    CHECK(shows(g.ui.painter().shapes(), glove_picture(5)), "the fourth slot lists them");
    g.press(Key::kLeft);
    CHECK(g.ui.profile.gloves == 5 && changed() == 3, "the keys put on the next pair, not %d", g.ui.profile.gloves);
    g.press(Key::kRight);
    CHECK(g.ui.profile.gloves == -1 && changed() == 0, "and take it off");

    g.open("skins-gloves");
    changed();
    CHECK(shows(g.ui.painter().shapes(), glove_picture(0)) && !shows(g.ui.painter().shapes(), glove_picture_in_hand(0)), "on their own first");
    for (Key k : {Key::kH, Key::kPadLeft}) {
        g.press(k);
        CHECK(shows(g.ui.painter().shapes(), glove_picture_in_hand(0)), "in your hands");
        g.press(k);
        CHECK(!shows(g.ui.painter().shapes(), glove_picture_in_hand(0)), "and back");
    }
    g.press(Key::kRight);
    CHECK(g.ui.profile.gloves == -1 && changed() == -1, "looking is not wearing");
    g.press(Key::kReturn);
    CHECK(g.ui.profile.gloves == 1 && changed() == 3, "Return puts on the pair on show, not %d", g.ui.profile.gloves);
    g.press(Key::kReturn);
    CHECK(g.ui.profile.gloves == -1 && changed() == 0, "and takes it off");
}

// The approved picture is behind the menus, and never behind a match.
void menus_have_a_picture_behind() {
    for (const char* scene : {"main", "play", "loadout", "skins", "settings-graphics", "lobby"})
        for (float2 size : {float2{1440, 900}, float2{2560, 1080}, float2{1280, 960}}) {
            Game g;
            g.pixels = size;
            g.open(scene);
            const Interface::Behind b = g.ui.behind();
            CHECK(b.picture == kMenuPicture, "%s has no picture", scene);
            const float wide = (b.part.z - b.part.x) * 1600, tall = (b.part.w - b.part.y) * 1000;
            CHECK(b.part.x >= 0 && b.part.y >= 0 && b.part.z <= 1.0001f && b.part.w <= 1.0001f && std::fabs(wide / tall - size.x / size.y) < 0.01f, "%s is stretched", scene);
        }
    for (const char* scene : {"hunter-hunt", "prop-hunt", "pause"}) {
        Game g;
        g.open(scene);
        CHECK(g.ui.behind().picture == kNoPicture, "%s hides the match", scene);
    }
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

void settings_survive_saving() {
    Settings s, back;
    Profile p, p_back;
    s.field_of_view = 104, s.quality = Settings::kUltra, s.text_size = 2, s.team_colours = 1, s.crosshair.length = 14, s.crosshair.dot = false;
    s.tuning.mouse_speed = 7.5f, s.tuning.flip_vertical = true, s.solid_panels = true, s.volume = 0.35f;
    rebind(s.bindings, Action::kDecoy, Key::kT);
    p.maps = 0b101, p.team_size = 4;
    const int painted = find_weapon(finish_table()[3].weapon);
    p.finish[painted] = 3, p.wear[painted] = 0.4f;
    p.gloves = 4, p.glove_wear = 0.3f;
    read_text(to_text(s, p), back, p_back);
    CHECK(to_text(s, p) == to_text(back, p_back), "%s", to_text(back, p_back).c_str());
    CHECK(back.field_of_view == 104 && back.bindings[size_t(Action::kDecoy)].keyboard == Key::kT && p_back.maps == 0b101, "read back");
    CHECK(p_back.gloves == 4 && p_back.glove_wear == 0.3f, "the gloves");
    p.gloves = -1, p.glove_wear = 0;
    Profile bare;
    read_text(to_text(s, p) + "gloves a-pair-from-a-later-version 0.3\n", back, bare);
    CHECK(bare.gloves == -1, "unknown gloves are left off");
    // A damaged file never breaks the game.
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

}  // namespace

int main() {
    std::ifstream file(PH_UI_ATLAS, std::ios::binary);
    atlas_bytes.assign(std::istreambuf_iterator<char>(file), {});
    std::string error;
    CHECK(atlas.read(reinterpret_cast<const uint8_t*>(atlas_bytes.data()), atlas_bytes.size(), error), "%s", error.c_str());
    if (failures) return report();
    every_letter_is_there();
    every_prop_has_a_picture();
    gloves_keep_their_ids();
    every_screen_draws();
    hunters_never_see_a_living_props_form();
    nothing_covers_your_prop();
    waiting_hunters_see_no_map();
    the_keyboard_reaches_everything();
    controller_reaches_everything();
    gloves_can_be_worn();
    menus_have_a_picture_behind();
    losing_focus_pauses();
    codes_can_be_entered();
    inviting_shows_a_code();
    problems_are_shown_once();
    settings_survive_saving();
    keys_never_clash();
    quick_presses_count();
    actions_have_sounds();
    return report();
}
