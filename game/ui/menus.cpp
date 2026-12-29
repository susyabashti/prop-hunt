// Main menu, Play, Lobby, Loadout, Skins and Pause.
#include <algorithm>
#include <bit>
#include <cstdio>
#include <cstring>

#include "ui/interface.h"
#include "ui/spoken.h"

namespace ph {

using namespace theme;

namespace {

TextStyle scene_label(float size, float drop = 2) {
    TextStyle t = display(size, kPaper);
    t.drop = drop;
    return t;
}
TextStyle scene_text(float size) {
    TextStyle t = body(size, kPaper);
    t.shadow = {1, 4, kInk};
    return t;
}
constexpr int kGloveSlot = kWeaponSlots, kSlots = kWeaponSlots + 1;  // Loadout shows the weapons, then the gloves.
constexpr int kGloveSkins = 100;                                     // The last filter in Skins.
constexpr Rect kInHandsWindow{60, 116, 900, 408};                    // As through the Hunter's own eyes.
constexpr Colour kReady = kPropDeep;

}  // namespace

bool Interface::header(std::string_view title) {
    const bool pressed = ui_.icon_button(Ui::id("back"), {40, 38, 52, 52}, "arrow-left", "Back");
    ui_.paint.text(title, 112, 38, Ui::title(44));
    return pressed || (ui_.back() && !list_.id && waiting_ == Action::kCount);
}

// --- Main menu ---

bool Interface::menu_row(std::string_view icon, std::string_view label, float y) {
    Painter& p = ui_.paint;
    TextStyle t = scene_label(32, 3);
    t.shadow = {0, 14, kInk.with(0.55f)};
    const Rect r{64, y, 66 + p.measure(label, t) + 20, 56};
    const Press press = ui_.press(Ui::id(label), r);
    ui_.focus_ring(r.grown(-6), 14, press.focus);
    const float nudge = ui_.calm ? 0 : 4 * press.hover;
    p.fill({r.x + 6 + nudge, y + 6, 44, 44}, mix(kInk.with(0.55f), kSun, press.hover), 14);
    p.icon(icon, {r.x + 16 + nudge, y + 16, 24, 24}, mix(kPaper, kInk, press.hover));
    p.text(label, r.x + 66 + nudge, y + 9 + max(press.raise, 0.f) * 0.5f, t);
    ui_.name(Ui::id(label), label), ui_.kind(Ui::id(label), "button");
    return press.clicked;
}

void Interface::party() {
    Painter& p = ui_.paint;
    const int count = int(menu_.party.size());
    const bool room = count < menu_.party_limit;
    char text[32];
    std::snprintf(text, sizeof text, "%d of %d", count, menu_.party_limit);
    const TextStyle title = display(20, kPaper), small = body(14, kPaper, Font::kBody);
    const float words = max(p.measure("Your party", title), p.measure(text, small)), tiles = float(count + (room ? 1 : 0));
    const float width = 20 + words + 20 + tiles * 74 - 14 + 14;
    const Rect r{1400 - width, 36, width, 84};
    ui_.smoke(r, 26, 0.5f);
    p.text("Your party", r.x + 20, 56, title);
    p.text(text, r.x + 20, 79, small);
    float x = r.x + 20 + words + 20;
    for (const MenuPlayer& m : menu_.party) {
        ui_.player_badge({x, 48, 60, 60}, player_colour(m.colour), false, 3, 18);
        if (m.ready) {
            p.box({x + 39, 87, 26, 26}, {.fill = kProp, .radius = 11, .line = 2});
            p.icon("check", {x + 45.5f, 93.5f, 13, 13}, kInk);
        }
        x += 74;
    }
    if (room) {
        const Rect add{x, 48, 60, 60};
        const Press press = ui_.press(Ui::id("invite"), add);
        ui_.focus_ring(add, 18, press.focus);
        p.fill(add, mix(kInk.with(0.32f), kPaper.with(0.25f), press.hover), 18);
        ui_.dashed_box(add, 18, 3, 6, kPaper.with(0.85f));
        p.icon("add", around(add.centre() + float2(0, max(press.raise, 0.f) * 0.4f), 26, 26), kPaper);
        ui_.name(Ui::id("invite"), "Invite friends"), ui_.kind(Ui::id("invite"), "button");
        if (press.clicked || ui_.pressed(Key::kP)) open_friends(false);
    }
}

void Interface::finding() {
    Painter& p = ui_.paint;
    ui_.paper({64, 344, 420, 158});
    ui_.spinner({115, 393}, 22, 8, 46);
    p.text(menu_.joining ? "Joining a friend" : "Finding a match", 158, 364.7f, display(28));
    p.text(menu_.joining ? "Waiting for their computer" : "Usually under a minute", 158, 399, body(15, kMute, Font::kBody));
    p.digits(clock_text(std::floor(menu_.finding_seconds)), 462, 378, display(26).at(Align::kRight));
    std::string wanted = std::to_string(profile.team_size) + " v " + std::to_string(profile.team_size) + ", ";
    int left = 0;
    for (int m = 0; m < kMapCount; ++m) left += profile.maps >> m & 1;
    if (menu_.joining) {
        wanted = "They choose the map";
    } else if (left == kMapCount) {
        wanted += "any map";
    } else {
        for (int m = 0; m < kMapCount; ++m)
            if (profile.maps >> m & 1) wanted += map_name(MapId(m)), wanted += --left ? " or " : "";
    }
    const Rect cancel{365.4f, 436, 96.6f, 44};
    if (!menu_.joining && p.measure(wanted, body(15)) > cancel.x - 98) {  // Rather their number than half of their names.
        const int maps = std::popcount(unsigned(profile.maps & ((1 << kMapCount) - 1)));
        wanted = wanted.substr(0, wanted.find(", ") + 2) + count_of(maps, "map", "maps");
    }
    ui_.text_within(wanted, 88, 447.9f, cancel.x - 98, body(15));
    if (ui_.button(Ui::id("cancel"), cancel, "Cancel", {.text = 18, .radius = 14, .lip = 4}) || ui_.back()) ask(Request::What::kStopFinding);
}

void Interface::main_menu() {
    Painter& p = ui_.paint;
    p.picture(kLogo, fit(kLogo, {41.5f, 31.5f, 529, 220}));  // The picture has room for its shadow, so the barrel starts at 56, 46.
    const float extra = ui_.glide(Ui::id("finding"), menu_.finding ? 74 : 0, kPanelIn, kPanelOut);
    ui_.focus_first(menu_.finding ? Ui::id("cancel") : Ui::id("play"));
    if (menu_.finding) {
        finding();
    } else {
        const Rect r{64, 344, 300, 84};
        const Press press = ui_.press(Ui::id("play"), r);
        ui_.button_face(r, press, {.kind = ButtonKind::kMain, .radius = 24});
        p.icon("play", {106, 364 + press.raise, 44, 44}, kInk);
        p.text("Play", 162, 362 + press.raise, display(42));
        ui_.name(Ui::id("play"), "Play"), ui_.kind(Ui::id("play"), "button");
        if (press.clicked) go(Screen::kPlay);
    }
    float y = 456 + extra;
    if (menu_row("loadout", "Loadout", y)) go(Screen::kLoadout);
    if (menu_row("skins", "Skins", y + 66)) go(Screen::kSkins);
    if (menu_row("settings", "Settings", y + 132)) go(Screen::kSettings);
    if (menu_row("leave", "Quit", y + 198)) ask(Request::What::kQuit);
    party();
    ui_.hints(40, 842, {{"↑ ↓", "↑ ↓", "Move"}, {"Return", "pad-cross", "Select"}, {"P", "", "Invite friends"}});
}

// --- Play ---

void Interface::play() {
    Painter& p = ui_.paint;
    if (header("Play")) then_ = [this] { back(); };
    const std::vector<std::string_view> kinds = {"Quick match", "Private match"};
    friends_only_ = ui_.choice(Ui::id("kind"), 1400, 38, 52, kinds, friends_only_ ? 1 : 0, 16, Align::kRight) == 1;

    ui_.name(Ui::id("kind"), "Kind of match");
    const float w = p.text(friends_only_ ? "Pick the map" : "Pick the maps you want", 40, 120, scene_label(26));
    p.text(friends_only_ ? "You choose the map, your friends join your lobby." : "Choose one or more. You join the first match that opens.", 40 + w + 14, 123.8f, body(16, kPaper, Font::kBody));

    ui_.focus_first(Ui::id("map"));
    constexpr float kStep = 1376.f / kMapCount, kInCard = kStep - 28 - 26 - 18;
    // All names are equally large, and so are the words below them. Those take a third line where there is no other way.
    TextStyle name = display(28, kPaper), about = body(15, kPaper, Font::kBody);
    for (int m = 0; m < kMapCount; ++m) name = ui_.fitted(map_name(MapId(m)), kInCard, name);
    size_t rows = 0, fewest = 1000;               // Of the longest one, and of all of them together.
    for (TextStyle t = about; p.text_size(t.size) >= 13 && (t.size >= 13.5f || rows > 3); t.size -= 0.25f) {
        size_t most = 0, all = 0;
        for (int m = 0; m < kMapCount; ++m) {
            const size_t n = p.lines(map_about(MapId(m)), kInCard, t).size();
            most = std::max(most, n), all += n;
        }
        if (all < fewest) fewest = all, rows = most, about = t;
    }
    const float higher = rows > 2 ? 16 : 0;
    for (int m = 0; m < kMapCount; ++m) {
        const bool chosen = profile.maps >> m & 1;
        const WidgetId id = Ui::id("map", m);
        const Rect home{46 + kStep * float(m), 173.3f, kStep - 28, 456};
        const Press press = ui_.press(id, home);
        const float up = ui_.glide(id ^ 3u, chosen ? 1 : 0, 0.22f, 0.16f, true), on = saturate(up);
        const float lift = ui_.calm ? 0 : -8 * up - 3 * press.hover + 5 * max(press.down, 0.f);
        const Rect r = home.moved(0, lift);
        if (press.focus > 0) ui_.focus_ring(r.grown(5), 33, press.focus);
        p.shadow(r, 28, {20 + 10 * on, 40 + 10 * on, kInk.with(0.3f + 0.15f * on)});
        // A chosen card is raised and has a check, so the choice does not depend on colour.
        p.fill(r.moved(0, 6 + 2 * on).grown(6 * on), kInk, 28 + 6 * on);
        if (on > 0) p.fill(r.grown(6 * on), kSun, 28 + 6 * on);
        p.fill(r, kInk, 28);
        const Rect inner = r.grown(-4);
        const float part = inner.w / inner.h * 1000 / 1600;
        p.picture(map_picture(MapId(m)), inner, 1, 24, {0.5f - part * 0.5f, 0, 0.5f + part * 0.5f, 1});
        const float shade = 190;
        p.box({inner.x, inner.bottom() - shade, inner.w, shade - 34}, {.fill = kInk.with(0), .fill_low = kInk.with(0.88f), .smooth = true});
        p.box({inner.x, inner.bottom() - 34, inner.w, 34}, {.fill = kInk.with(0.88f), .corners = {0, 0, 24, 24}, .smooth = true});
        p.text(map_name(MapId(m)), r.x + 26, r.y + 386 - p.line_height(name) - higher, name);
        p.paragraph(map_about(MapId(m)), r.x + 26, r.y + 390 - higher, kInCard, 20, about);
        if (on > 0.02f) {
            const float size = 44 * (ui_.calm ? 1 : up);
            const Rect badge = around({r.right() - 42, r.y + 42}, size, size);
            p.push_opacity(on);
            p.box(badge, {.fill = kSun, .radius = 15 * size / 44, .line = 3});
            p.icon("check", around(badge.centre(), size * 24 / 44, size * 24 / 44), kInk);
            p.pop();
        }
        ui_.name(id, map_name(MapId(m)), map_about(MapId(m))), ui_.value(id, chosen ? "chosen" : "not chosen");
        if (press.clicked) {
            if (friends_only_) profile.maps = uint8_t(1 << m);
            else if (profile.maps != (1 << m)) profile.maps ^= uint8_t(1 << m);  // One always stays chosen.
        }
    }

    ui_.paper({40, 700, 1360, 116});
    p.text("Team size", 68, 717.6f, body(14, kMute));
    profile.team_size = 4 + ui_.choice(Ui::id("size"), 68, 745.4f, 52, {"4 v 4", "5 v 5", "6 v 6"}, profile.team_size - 4, 16);
    ui_.name(Ui::id("size"), "Team size");
    const float x = 68 + ui_.choice_width({"4 v 4", "5 v 5", "6 v 6"}, 16) + 28;
    p.text("Match length", x, 717.6f, body(14, kMute));
    const float first = p.text("First to 4 rounds", x, 758.9f, display(22));
    p.text("Teams swap sides after every round", x + first + 10, 761.3f, body(15, kMute, Font::kBody));

    const std::string_view label = friends_only_ ? "Open lobby" : "Find match";
    const float width = p.measure(label, display(30)) + 68;
    const Rect button{1372 - width, 724, width, 68};
    constexpr float kApart = 40;                  // They overlap, but every hat stays whole.
    const float badges = button.x - 18 - 48 - kApart * float(max(int(menu_.party.size()) - 1, 0));
    for (size_t i = 0; i < menu_.party.size(); ++i) ui_.player_badge({badges + kApart * float(i), 734, 48, 48}, player_colour(menu_.party[i].colour), false, 3, 14);
    ui_.main_action(Ui::id("find"));
    if (ui_.button(Ui::id("find"), button, label, {.kind = ButtonKind::kMain, .text = 30})) {
        ask(friends_only_ ? Request::What::kHostMatch : Request::What::kFindMatch);
        ask(Request::What::kSettingsChanged);
        if (!friends_only_) show(Screen::kMain);
    }
    ui_.hints(40, 842, {{"← →", "← →", "Move"}, {"Space", "pad-cross", "Pick a map"}, {"Return", "pad-triangle", label}, {"Esc", "pad-circle", "Back"}});
}

// --- Lobby ---

void Interface::lobby_team(Rect r, bool hunters) {
    Painter& p = ui_.paint;
    const std::vector<MenuPlayer>& players = hunters ? menu_.hunters : menu_.props;
    const bool mine = (menu_.your_team == Team::kHunters) == hunters;
    p.box(r, {.fill = team_colours(hunters).deep, .radius = 32, .line = 2, .line_colour = kPaper.with(0.14f), .shadow = {24, 60, kInk.with(0.35f)}});
    p.box({r.x + 22, r.y + 22.4f, 52, 52}, {.fill = team_colours(hunters).bright, .radius = 17, .line = 3});
    p.icon(hunters ? "hunter" : "prop", {r.x + 32, r.y + 32.4f, 32, 32}, team_colours(hunters).on_bright);
    p.text(hunters ? "Hunters" : "Props", r.x + 88, r.y + 20, display(30, kPaper));
    p.text(mine ? (hunters ? "Your team hunts first" : "Your team hides first") : (hunters ? "Hunts first" : "Hides first"), r.x + 88, r.y + 54.5f, body(15, kPaper, Font::kBody));
    for (int i = 0; i < menu_.team_size; ++i) {
        const Rect row{r.x + 22, r.y + 90.75f + 76 * float(i), 396, 66};
        if (i < int(players.size())) {
            const MenuPlayer& m = players[size_t(i)];
            p.box(row, {.fill = m.you ? kSun : kPaper, .radius = 20, .line = m.you ? 3.f : 0.f});
            ui_.player_badge({row.x + 12, row.y + 9, 48, 48}, player_colour(m.colour), !hunters, 3, 14);
            std::string note = m.note;
            const float name_y = note.empty() ? row.y + 20.5f : row.y + 11;
            float x = row.right() - 19;
            if (m.can_mute) {
                x -= 44;
                if (ui_.mute_button(Ui::id("lobby-mute", m.number), {x, row.y + 13, 44, 40}, {72, 66}, 24, m.muted)) ask(Request::What::kMute, m.number);
                ui_.name(Ui::id("lobby-mute", m.number), m.name);
                x -= 12;
            }
            const TextStyle state = body(15, m.ready ? (m.you ? kInk : kReady) : m.you ? kInk : kMute).at(Align::kRight);
            x -= p.text(m.ready ? "Ready" : "Not ready", x, row.y + 22.9f, state);
            if (m.ready) x -= 26, p.icon("check", {x, row.y + 23, 20, 20}, state.colour);
            if (m.talking) x -= 34, p.icon("sound", {x, row.y + 22, 22, 22}, m.you ? kInk : kReady);
            else if (m.muted) {
                const float muted = p.measure("Muted", body(15)) + 12, left = x - 12 - (row.x + 74);
                const TextStyle small = ui_.fitted(note, left - muted, body(14, kMute, Font::kBody));
                if (!note.empty() && p.measure(note, small) > left - muted) note = "Muted";  // No room for both.
                else x -= 12, x -= p.text("Muted", x, row.y + 22.9f, body(15, kMute).at(Align::kRight));
            }
            const float room = x - 12 - (row.x + 74);
            ui_.text_within(m.you ? "You" : m.name, row.x + 74, name_y, room, display(21));
            if (!note.empty()) ui_.text_within(note, row.x + 74, row.y + 34, room, body(14, m.you ? kInk : kMute, Font::kBody));
        } else if (i == int(players.size())) {
            const Press press = ui_.press(Ui::id("lobby-invite", hunters), row);
            ui_.focus_ring(row, 20, press.focus);
            if (press.hover > 0.01f) p.fill(row, kPaper.with(0.12f * press.hover), 20);
            ui_.dashed_box(row, 20, 3, 6, kPaper.with(0.6f));
            const TextStyle t = body(16, kPaper);
            const float w = p.measure("Invite a friend", t) + 30, x = row.x + (row.w - w) * 0.5f;
            p.icon("add", {x, row.y + 23, 20, 20}, kPaper);
            p.text("Invite a friend", x + 30, row.y + 22, t);
            ui_.name(Ui::id("lobby-invite", hunters), "Invite a friend"), ui_.kind(Ui::id("lobby-invite", hunters), "button");
            if (press.clicked) open_friends(false);
        } else {
            ui_.dashed_box(row, 20, 3, 6, kPaper.with(0.2f));
        }
    }
}

void Interface::lobby() {
    Painter& p = ui_.paint;
    const bool leave = header(map_name(menu_.map));
    if (leave) ask(Request::What::kLeaveMatch);
    const float skins_w = p.measure("Skins", display(20)) + 87, loadout_w = p.measure("Loadout", display(20)) + 87;
    if (ui_.button(Ui::id("lobby-loadout"), {1400 - skins_w - 16 - loadout_w, 38, loadout_w, 52}, "Loadout", {.icon = "loadout", .text = 20})) go(Screen::kLoadout);
    if (ui_.button(Ui::id("lobby-skins"), {1400 - skins_w, 38, skins_w, 52}, "Skins", {.icon = "skins", .text = 20})) go(Screen::kSkins);

    const float height = 102.75f + 76 * float(menu_.team_size);
    lobby_team({40, 128, 440, height}, true);
    lobby_team({960, 128, 440, height}, false);

    const bool counting = menu_.starts_in >= 0;
    int ready = 0, total = 0;
    bool am_ready = false;
    for (const auto* team : {&menu_.hunters, &menu_.props})
        for (const MenuPlayer& m : *team) {
            ++total;
            ready += m.ready;
            if (m.you) am_ready = m.ready;
        }
    p.text(counting ? "Starting in" : "Waiting for players", 720, 150, scene_label(counting ? 40 : 34, 3).at(Align::kCentre));
    const float2 centre{720, 336};
    p.box(around(centre, 222, 222), {.fill = kPaper, .radius = 111, .line = 6});
    p.arc(centre, 88, 16, 0, 360, kLine);
    if (counting) {
        const float left = saturate(menu_.starts_in / max(menu_.starts_from, 1.f));
        if (left > 0) p.arc(centre, 88, 13, 0, 360 * left, kSun, 3.5f);
        char text[8];
        std::snprintf(text, sizeof text, "%d", int(std::ceil(menu_.starts_in)));
        // Each second lands with a small beat.
        const float into = std::ceil(menu_.starts_in) - menu_.starts_in, beat = ui_.calm ? 0 : 0.06f * (1 - ease_out(into / 0.25f));
        p.push_turn(centre, 0, 1 + beat);
        p.digits(text, centre.x, 276.4f, display(104).at(Align::kCentre));
        p.pop();
    } else {
        ui_.spinner(centre, 44, 12, 70);
    }
    char line[48];
    std::snprintf(line, sizeof line, "%d of %d are ready", ready, total);
    p.text(line, 720, 475, scene_label(24).at(Align::kCentre));
    std::snprintf(line, sizeof line, "%d v %d, first to %d rounds", menu_.team_size, menu_.team_size, menu_.rounds_to_win);
    p.text(line, 720, 508.2f, scene_text(16).at(Align::kCentre));

    ui_.focus_first(Ui::id("ready"));
    ui_.main_action(Ui::id("ready"));
    if (ui_.button(Ui::id("ready"), {580, 560.8f, 280, 76}, am_ready ? "Not ready" : "Ready",
                   {.kind = am_ready ? ButtonKind::kSecond : ButtonKind::kMain, .icon = am_ready ? "" : "check", .text = 34, .icon_size = 36}))
        ask(Request::What::kReady, am_ready ? 0 : 1);
    if (am_ready) ui_.name(Ui::id("ready"), "You are ready. Not ready");
    if (ui_.link(Ui::id("swap"), {632, 650.8f, 176, 44}, "Swap team", "change", kPaper, true)) ask(Request::What::kSwapTeam);
    ui_.hints(720, 842, {{"Return", "pad-triangle", am_ready ? "Not ready" : "Ready"}, {label_of(settings.bindings[size_t(Action::kTalk)].keyboard), "↑", "Talk to your team"}, {"Esc", "pad-circle", "Leave"}},
              Align::kCentre);
}

// --- Pause ---

void Interface::pause() {
    Painter& p = ui_.paint;
    ui_.paper({470, 150, 500, 502});
    p.text("Paused", 506, 181, display(44));
    if (hud_) {
        const std::string time = clock_text(hud_->seconds_left);
        const float w = p.digits(time, 934, 192, display(26).at(Align::kRight));
        p.icon("time", {934 - w - 30, 196, 22, 22}, kMute);
    }
    p.fill({506, 250, 428, 46}, kWell, 16);
    p.icon("party", {522, 262, 22, 22}, kInk);
    p.text("The match keeps going without you.", 556, 261.4f, body(16));
    ui_.focus_first(Ui::id("resume"));
    if (ui_.button(Ui::id("resume"), {506, 316, 428, 72}, "Back to the match", {.kind = ButtonKind::kMain, .icon = "play", .text = 30, .icon_size = 32}) || ui_.back() || ui_.pressed(Key::kPadMenu))
        then_ = [this] { ui_.cue(Cue::kClose), show(Screen::kMatch); };
    if (ui_.button(Ui::id("pause-loadout"), {506, 408, 428, 60}, "Loadout", {.icon = "loadout"})) go(Screen::kLoadout);
    if (ui_.button(Ui::id("pause-settings"), {506, 488, 428, 60}, "Settings", {.icon = "settings"})) go(Screen::kSettings);
    if (ui_.link(Ui::id("leave"), {626, 570, 188, 44}, "Leave match", "leave", rgb(0xa32318), false)) ask(Request::What::kLeaveMatch);
    ui_.hints(720, 842, {{"Esc", "pad-circle", "Back to the match"}}, Align::kCentre);
}

// --- Loadout ---

void Interface::showcase(const Look& look, Rect room, float shade_y, float shade_width) {
    Painter& p = ui_.paint;
    // A soft pool of shade below it. The shape that casts it is far off screen.
    p.shadow({room.centre().x - shade_width * 0.5f, shade_y - 5000, shade_width, 46}, 23, {5000, 36, kInk.with(0.45f)});
    p.picture(look.picture, fit(look.picture, room), 1, 0, look.part);
}

std::string Interface::words_about_weapon(int weapon) const {
    const Weapon& w = weapon_table()[size_t(weapon)];
    const WeaponCard& card = weapon_card(weapon);
    std::string out = std::string(card.sort) + ". " + card.about;
    if (profile.finish[weapon] >= 0) add_words(out, std::string("With the skin ") + finish_table()[size_t(profile.finish[weapon])].name);
    const std::pair<const char*, float> bars[] = {{"Damage", card.damage}, {"range", card.range}, {"fire rate", card.rate}, {"control", card.control}, {"speed", card.speed}};
    for (const auto& [what, much] : bars) add_words(out, std::string(what) + " " + std::to_string(int(std::round(much * 100))), what == bars[0].first ? ". " : ", ");
    if (w.magazine) add_words(out, std::to_string(w.magazine) + " rounds");
    return out;
}

// The weapon as it really looks, painted and lit while the player watches. Its still picture stands in until it is there.
void Interface::live_weapon(int weapon, int finish, float wear, Rect room, float shade_y, float shade_width, float note_y) {
    Painter& p = ui_.paint;
    p.shadow({room.centre().x - shade_width * 0.5f, shade_y - 5000, shade_width, 46}, 23, {5000, 36, kInk.with(0.45f)});
    on_bench_ = {.weapon = weapon, .finish = skin_choice(finish, wear), .turned = bench_.turned, .tilted = bench_.tilted, .light = bench_.light, .near = bench_.near, .screen = whole(), .room = room};
    const bool broken = hunter_shown < 0;
    const PictureId still = broken && finish >= 0 ? finish_picture(finish) : weapon_picture(weapon, finish);
    if (hunter_shown < 0.996f) p.picture(still, fit(still, room), broken ? 1 : 1 - hunter_shown);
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
void Interface::turn_weapon() {
    constexpr Rect kBench{60, 116, 900, 500};
    Bench& at = bench_;
    const float seconds = ui_.seconds();
    const WidgetId turning = Ui::id("turn-weapon");
    const float2 moved = ui_.drag(turning, kBench) * float2(0.45f, 0.3f);
    ui_.name(turning, "Turn the weapon", "Drag to turn it, scroll to look closer");
    if (ui_.dragging(turning) || moved.x != 0) {
        at.turned += moved.x;
        at.spin = ui_.calm || seconds <= 0 ? 0 : moved.x / seconds;
    } else {
        at.turned += at.spin * seconds;
        at.spin *= exp(-4 * seconds);
    }
    at.tilted = clamp(at.tilted + moved.y, -70, 70);
    at.near_to = saturate(at.near_to + ui_.wheel(kBench) * 0.0016f);
    at.near += (at.near_to - at.near) * (1 - exp(-9 * seconds));
}

void Interface::loadout() {
    Painter& p = ui_.paint;
    const auto weapons = weapon_table();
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

    static const char* const names[kSlots] = {"Primary", "Sidearm", "Melee", "Gloves"};
    static const char* const titles[kSlots] = {"Primary weapons", "Sidearms", "Melee weapons", "Gloves"};
    const Pair worn = gloves(profile.gloves);
    int slot = slot_;
    for (int s = 0; s < kSlots; ++s) {
        const Rect r{40, 128 + 176 * float(s), 300, 160};
        const bool on = s == slot_;
        const Press press = ui_.press(Ui::id("slot", s), r);
        if (on) ui_.button_face(r, press, {.kind = ButtonKind::kMain, .radius = 24});
        else {
            ui_.focus_ring(r, 24, press.focus);
            p.box(r.moved(0, ui_.calm ? 0 : press.raise * 0.6f), {.fill = mix(kPaper, kPaperHover, press.hover), .radius = 24, .shadow = {10, 24, kInk.with(0.22f + 0.1f * press.hover)}});
        }
        const float y = r.y + press.raise * (on ? 1.f : 0.6f);
        const int w = s == kGloveSlot ? 0 : profile.loadout.weapon[s];
        const bool own_gloves = s == kGloveSlot && profile.gloves < 0;
        // Its finish is named where the picture cannot show it.
        const int finish = s == kGloveSlot ? -1 : profile.finish[w];
        const bool unseen = finish >= 0 && find_weapon(finish_table()[size_t(finish)].weapon) != w;
        const std::string what = own_gloves ? "Gloves, your Hunter’s own" : unseen ? std::string(names[s]) + ", " + finish_table()[size_t(finish)].name : names[s];
        ui_.text_within(what, r.x + 21, y + 17, 258, body(14, on ? kInk : kMute));
        ui_.text_within(s == kGloveSlot ? worn.name : weapons[size_t(w)].name, r.x + 21, y + 38, 258, display(24));
        const Look look = s == kGloveSlot ? worn.look : weapon_picture(w, profile.finish[w]);
        const Rect fitted = fit(look.picture, {0, 0, 220, 70});
        p.picture(look.picture, {r.right() - 14 - fitted.w, y + 150 - fitted.h, fitted.w, fitted.h}, 1, 0, look.part);
        if (const WidgetId id = Ui::id("slot", s); ui_.wants_words(id)) ui_.name(id, std::string(names[s]) + ", " + (s == kGloveSlot ? worn.name : weapons[size_t(w)].name)), ui_.value(id, on ? "open" : "");
        if (press.clicked) slot = s;
    }
    for (int s = 0; s < kSlots; ++s)
        if (ui_.pressed(Key(int(Key::k1) + s))) slot = s;
    if (ui_.pressed(Key::kPadR1)) slot = (slot + 1) % kSlots;
    if (ui_.pressed(Key::kPadL1)) slot = (slot + kSlots - 1) % kSlots;
    if (slot != slot_) {
        ui_.cue(Cue::kTab);
        slot_ = slot;
        // On to what is carried there, so that the next key already changes it.
        const int pairs = int(glove_table().size());
        ui_.set_focus(slot == kGloveSlot ? Ui::id("pair", profile.gloves < 0 ? pairs : profile.gloves) : Ui::id("weapon", profile.loadout.weapon[slot]));
        if (ui_.focus()) speak(titles[slot], true), ui_.forget_words();     // Then what is carried there says what it is.
        else if (!ui_.wants_words(Ui::id("slot", slot))) speak(std::string(titles[slot]) + ". " + (slot == kGloveSlot ? worn.name : weapons[size_t(profile.loadout.weapon[slot])].name), true);
    }
    if (slot_ == kGloveSlot) return gloves_to_carry();

    const int held = profile.loadout.weapon[slot_];
    const Weapon& w = weapons[size_t(held)];
    const Rect room = around({692, 355}, 620, 384);
    const int finish = profile.finish[held];
    if (finish >= 0 && find_weapon(finish_table()[size_t(finish)].weapon) != held) bench_ = {.waited = bench_.waited}, live_weapon(held, finish, profile.wear[held], room, 468, 560, 562);
    else showcase(weapon_picture(held, finish), room, 468, 560);

    // What it is like to use.
    const WeaponCard& card = weapon_card(held);
    ui_.paper({1044, 128, 356, w.magazine ? 441.5f : 355.f});
    p.text(w.name, 1070, 152, display(p.measure(w.name, display(38)) > 226 ? 30.f : 38.f));
    const float chip_w = p.measure(card.sort, body(15)) + 24;
    p.fill({1374 - chip_w, 159, chip_w, 30}, kWell, 10);
    p.text(card.sort, 1374 - chip_w + 12, 164, body(15));
    ui_.two_lines(card.about, 1070, 208.9f, 304, 22.94f, body(17, kInk, Font::kBody));
    ui_.rule(1070, 271.8f, 304);
    const std::pair<const char*, float> bars[] = {{"Damage", card.damage}, {"Range", card.range}, {"Fire rate", card.rate}, {"Control", card.control}, {"Speed", card.speed}};
    float y = 289.8f;
    for (int i = 0; i < 5; ++i, y += 36.25f) {
        p.text(bars[i].first, 1070, y, body(15));
        p.fill({1176, y + 3.1f, 198, 14}, kChoice, 8);
        const float v = ui_.glide(Ui::id("bar", i), bars[i].second, 0.3f, 0.3f);
        p.fill({1176, y + 3.1f, max(198 * v, 14.f), 14}, kInk, 7);
    }
    if (w.magazine) {
        ui_.rule(1070, 471, 304);
        char rounds[16], reload[16];
        std::snprintf(rounds, sizeof rounds, "%d", w.magazine);
        std::snprintf(reload, sizeof reload, "%.1f s", double(w.one_at_a_time ? w.reload_empty + w.reload_start + w.reload * float(w.magazine - 1) : w.reload));
        const std::pair<const char*, const char*> facts[] = {{rounds, "Rounds"}, {reload, "Reload"}, {"No limit", "Spare ammo"}};
        float x = 1070;
        for (auto [number, what] : facts) {
            const float a = p.text(number, x, 487, display(32)), b = p.text(what, x, 521.6f, body(14, kMute));
            x += max(a, b) + 22;
        }
    }

    // The choices for this slot.
    p.text(titles[slot_], 372, 655.8f, scene_label(24));
    const std::vector<int>& options = weapons_for(WeaponSlot(slot_));
    constexpr float width = 245, kStep = width + 16, kRoom = 1028, kPeek = 56;
    // The row runs off the screen and scrolls, but not over the slots. A piece of the next card shows that there is more.
    const Rect window{356, 636, whole().right() - 356, 196};
    const float most = max(kStep * float(options.size()) - 16 - kRoom, 0.f);
    const auto showing = [&](int weapon, float from) {  // As little scrolling as shows this card whole.
        const float left = kStep * float(std::find(options.begin(), options.end(), weapon) - options.begin());
        return clamp(clamp(from, left + width + kPeek - kRoom, left - kPeek), 0, most);
    };
    if (std::exchange(weapon_list_held_, held) != held) weapon_list_ = weapon_list_to_ = showing(held, weapon_list_to_);
    if (const float wheel = ui_.wheel(window, true); wheel != 0) weapon_list_ = weapon_list_to_ = clamp(weapon_list_ - wheel, 0, most);
    p.push_clip(window);
    for (size_t i = 0; i < options.size(); ++i) {
        const int o = options[i];
        const Rect r{372 + kStep * float(i) - weapon_list_, 694, width, 122};
        const bool on = o == held;
        const Press press = ui_.press(Ui::id("weapon", o), r);
        if (press.focused && weapon_list_focus_ != o) weapon_list_to_ = showing(o, weapon_list_to_), weapon_list_focus_ = o;
        if (on) ui_.focus_first(Ui::id("weapon", o));
        if (on) ui_.button_face(r, press, {.radius = 22});
        else {
            ui_.focus_ring(r, 22, press.focus);
            p.fill(r.moved(0, ui_.calm ? 0 : press.raise * 0.6f), kPaper.with(0.82f + 0.18f * press.hover), 22);
        }
        const float top = r.y + press.raise * (on ? 1.f : 0.6f);
        const float sort = p.measure(weapon_card(o).sort, body(14)) + 10;
        const bool sorted = !on && p.measure(weapons[size_t(o)].name, display(19)) <= width - 38 - sort;  // A long name needs the whole line.
        const float beside = on ? 38 : sorted ? sort : 0;
        ui_.text_within(weapons[size_t(o)].name, r.x + 19, top + (on ? 17.f : 15.f), width - 38 - beside, display(19));
        if (on) {
            p.box({r.right() - 45, top + 15, 26, 26}, {.fill = kSun, .radius = 9, .line = 2});
            p.icon("check", {r.right() - 39, top + 21, 14, 14}, kInk);
        } else if (sorted) {
            p.text(weapon_card(o).sort, r.right() - 19, top + 16.5f, body(14, kMute).at(Align::kRight));
        }
        const PictureId picture = weapon_picture(o, profile.finish[o]);
        p.picture(picture, fit(picture, {r.x + 22, top + 46, width - 44, 62}));
        if (ui_.wants_words(Ui::id("weapon", o))) ui_.name(Ui::id("weapon", o), weapons[size_t(o)].name, words_about_weapon(o)), ui_.value(Ui::id("weapon", o), on ? "chosen" : "");
        // Moving onto a card with the keys picks it.
        const bool keyed = ui_.focus() == Ui::id("weapon", o) && !on && ui_.focus_moved_sideways();
        if ((press.clicked || keyed) && !on) {
            profile.loadout.weapon[slot_] = uint8_t(o);
            weapon_list_to_ = showing(o, weapon_list_to_), weapon_list_held_ = o;
            ask(Request::What::kLoadoutChanged, 1);
        }
    }
    p.pop();
    weapon_list_ = ui_.calm ? weapon_list_to_ : weapon_list_ + (weapon_list_to_ - weapon_list_) * (1 - exp(-14 * ui_.seconds()));
    if (most > 0) ui_.hints(40, 842, {{"1 2 3 4", "L1 R1", "Switch slot"}, {"← →", "← →", "Change weapon"}, {"Scroll", "", "See more"}, {"Esc", "pad-circle", "Back"}});
    else ui_.hints(40, 842, {{"1 2 3 4", "L1 R1", "Switch slot"}, {"← →", "← →", "Change weapon"}, {"Esc", "pad-circle", "Back"}});
}

// The fourth slot. One pair, worn with every weapon.
void Interface::gloves_to_carry() {
    Painter& p = ui_.paint;
    const Pair g = gloves(profile.gloves);
    showcase(g.look, around({692, 365}, 640, 370), 512, 440);

    ui_.paper({1044, 128, 356, profile.gloves >= 0 ? 214.f : 166.f});
    ui_.text_within(g.name, 1070, 152, 304, display(p.measure(g.name, display(38)) > 304 ? 30.f : 38.f));
    p.text(g.cut, 1070, 196.7f, body(16, kMute));
    ui_.two_lines(g.about, 1070, 230.3f, 304, 22.94f, body(17, kInk, Font::kBody));
    if (profile.gloves >= 0) {
        ui_.rule(1070, 291, 304);
        p.text("Condition", 1070, 305, body(15, kMute));
        p.text(condition_name(profile.glove_wear), 1374, 304, body(16).at(Align::kRight));
    }

    p.text("Gloves", 372, 655.8f, scene_label(24));
    const int pairs = int(glove_table().size());
    const float gap = 10, width = (1028 - gap * float(pairs)) / float(pairs + 1);
    for (int i = 0; i <= pairs; ++i) {
        const int pair = i < pairs ? i : -1;      // The Hunter's own come last, as in Skins.
        const Rect r{372 + (width + gap) * float(i), 694, width, 122};
        const bool on = pair == profile.gloves;
        const WidgetId id = Ui::id("pair", i);
        const Press press = ui_.press(id, r);
        if (on) ui_.focus_first(id);
        if (on) ui_.button_face(r, press, {.radius = 22});
        else {
            ui_.focus_ring(r, 22, press.focus);
            p.fill(r.moved(0, ui_.calm ? 0 : press.raise * 0.6f), kPaper.with(0.82f + 0.18f * press.hover), 22);
        }
        const float top = r.y + press.raise * (on ? 1.f : 0.6f);
        const Pair of = gloves(pair);
        ui_.text_within(of.name, r.x + 15, top + 15, width - 28, display(16));
        p.picture(of.look.picture, fit(of.look.picture, {r.x + 14, top + 42, width - (on ? 54.f : 28.f), 68}), 1, 0, of.look.part);
        if (on) {
            p.box({r.right() - 40, top + 82, 26, 26}, {.fill = kSun, .radius = 9, .line = 2});
            p.icon("check", {r.right() - 34, top + 88, 14, 14}, kInk);
        }
        if (ui_.wants_words(id)) ui_.name(id, of.name, of.cut + ". " + of.about + (on && pair >= 0 ? std::string(" Condition: ") + condition_name(profile.glove_wear) : "")), ui_.value(id, on ? "chosen" : "");
        const bool keyed = ui_.focus() == id && !on && ui_.focus_moved_sideways();
        if ((press.clicked || keyed) && !on) wear_gloves(pair, profile.gloves >= 0 ? profile.glove_wear : kConditions[0].wear);
    }
    ui_.hints(40, 842, {{"1 2 3 4", "L1 R1", "Switch slot"}, {"← →", "← →", "Change gloves"}, {"Esc", "pad-circle", "Back"}});
}

Interface::Pair Interface::gloves(int pair) const {
    if (pair >= 0) {
        const Glove& g = glove_table()[size_t(pair)];
        return {g.name, g.cut, g.sort, g.about, g.tray, glove_picture(pair, profile.hunter), glove_picture_in_hand(pair, profile.hunter)};
    }
    const auto at = std::find_if(hunter_kinds.begin(), hunter_kinds.end(), [&](const HunterKind& h) { return h.id == profile.hunter; });
    const std::string who = at == hunter_kinds.end() ? "Your Hunter" : at->name;
    Pair own{at == hunter_kinds.end() || at->gloves.empty() ? "Own gloves" : at->gloves, who + "’s own", "", who + " wears these until you pick a pair.", rgb(0xefdcc0), glove_picture(-1, profile.hunter), glove_picture_in_hand(-1, profile.hunter)};
    // A new Hunter's pair may only be in the picture that the build draws of all of them.
    if (own.look.picture == kNoPicture && at != hunter_kinds.end() && hunter_pictures > 0)
        own.look = {kHunterGloves, hunter_piece(int(at - hunter_kinds.begin()), hunter_pictures, kHunterGloveSize, kHunterGloveSize)};
    return own;
}
void Interface::wear_gloves(int pair, float wear) {
    profile.gloves = pair;
    profile.glove_wear = pair < 0 ? 0 : wear;
    ask(Request::What::kLoadoutChanged, pair < 0 ? 0 : 3);
}
bool Interface::skins_at_gloves() const { return skin_filter_ == kGloveSkins; }

void Interface::show_gloves(bool own, bool in_hands) {
    in_hands_ = in_hands;
    slot_ = kGloveSlot, skin_filter_ = kGloveSkins;
    look_at_worn_gloves();
    if (own) pair_ = -1;
}
void Interface::look_at_worn_gloves() {
    pair_ = max(profile.gloves, 0);
    if (profile.gloves >= 0) condition_ = condition_of(profile.glove_wear);
}

// --- Skins ---

void Interface::open_skins() {
    skin_list_ = -1, bench_ = {};
    if (!skin_filter_ || skin_filter_ == kGloveSkins) return;
    const int w = skin_filter_ - 1;
    skin_ = profile.finish[w];                    // None is the first in the row.
    if (skin_ >= 0) condition_ = condition_of(profile.wear[w]);
}

void Interface::skins() {
    Painter& p = ui_.paint;
    const auto weapons = weapon_table();
    const auto finishes = finish_table();
    if (header("Skins")) then_ = [this] { back(); };

    std::vector<std::string_view> tabs = {"All"};
    for (const Weapon& w : weapons) tabs.push_back(!std::strcmp(w.id, "mallet") ? "Mallet" : w.name);
    // The order players look for them in: rifles first.
    static const char* const order[] = {"ak-47", "m4a1-s", "radian-model-1", "mp5", "remington-870", "desert-eagle", "glock-18", "karambit", "mallet"};
    std::vector<std::string_view> shown = {"All"};
    std::vector<int> filter = {0};
    for (const char* id : order)
        if (const int w = find_weapon(id); w >= 0) shown.push_back(tabs[size_t(w) + 1]), filter.push_back(w + 1);
    shown.push_back("Gloves"), filter.push_back(kGloveSkins);
    int tab = int(std::find(filter.begin(), filter.end(), skin_filter_) - filter.begin());
    if (tab >= int(filter.size())) tab = 0;
    const float title_ends = 112 + p.measure("Skins", Ui::title(44)) + 24;
    tab = ui_.choice(Ui::id("skin-filter"), 1400, 38, 52, shown, tab, 15, Align::kRight, 1400 - title_ends);
    if (ui_.pressed(Key::kPadR1)) tab = min(tab + 1, int(filter.size()) - 1);
    if (ui_.pressed(Key::kPadL1)) tab = max(tab - 1, 0);
    if (skin_filter_ != filter[size_t(tab)]) {
        ui_.cue(Cue::kTab);
        skin_filter_ = filter[size_t(tab)];
        look_at_worn_gloves();
        open_skins();
        if (!ui_.wants_words(Ui::id("skin-filter"))) {
            speak("Skins for " + std::string(tab ? shown[size_t(tab)] : "every weapon"), true);
            if (ui_.focus()) ui_.forget_words();    // Then the skin on show says what it is.
        }
    }
    ui_.name(Ui::id("skin-filter"), "Skins for");
    // The next key already moves on from the chosen card, unless the player is going along the tabs.
    const bool to_cards = skin_list_ < 0 && ui_.focus() != Ui::id("skin-filter");
    if (skin_filter_ == kGloveSkins) {
        if (to_cards) ui_.set_focus(Ui::id("pair", pair_ < 0 ? int(glove_table().size()) : pair_));
        skin_list_ = 0;
        return glove_skins();
    }

    // Any finish goes on any weapon. Those that were made with this one in mind come first.
    const int only = skin_filter_ - 1;            // -1 shows each on its own weapon.
    std::vector<int> cards;
    for (bool own : {true, false})
        for (size_t i = 0; i < finishes.size(); ++i)
            if ((only < 0 || find_weapon(finishes[i].weapon) == only) == own) cards.push_back(int(i));
    if (skin_ < 0) skin_ = cards[0];
    if (to_cards) ui_.set_focus(Ui::id("skin", skin_));

    const Finish& f = finishes[size_t(skin_)];
    const int shown_on = find_weapon(f.weapon), weapon = only < 0 ? shown_on : only;
    const float wear = kConditions[condition_].wear;
    if (!hunter_waits) bench_.looked += ui_.seconds();
    move_light();
    if (in_hands_) {
        held_weapon(weapon, skin_, wear, kInHandsWindow);
    } else {
        turn_weapon();
        live_weapon(weapon, skin_, wear, around({510, 320}, 830, 396), 470, 720, 492);  // Clear of the tabs, and of what is below it.
        if (hunter_shown < 0 && shown_on != weapon) {
            const std::string where = std::string("Shown on the ") + weapons[size_t(shown_on)].name;
            const float w = p.measure(where, Ui::on_scene(15)) + 36;
            ui_.smoke(around({510, 492}, w, 40), 14, 0.62f);
            p.text(where, 510, 482, Ui::on_scene(15).at(Align::kCentre));
        }
    }
    in_hands_or_not(weapon);

    ui_.paper({1028, 128, 372, 505.4f});
    p.text(f.name, 1054, 152, display(34));
    ui_.text_within(std::string(weapons[size_t(weapon)].name) + ", " + f.sort, 1054, 192.7f, 320, body(16, kMute));
    ui_.two_lines(f.about, 1054, 230.3f, 320, 22.94f, body(17, kInk, Font::kBody));
    condition_list(293.2f, false);
    const bool equipped = profile.finish[weapon] == skin_ && std::fabs(profile.wear[weapon] - kConditions[condition_].wear) < 1e-3f;
    ui_.main_action(Ui::id("equip"));
    if (ui_.button(Ui::id("equip"), {1054, 545.4f, 320, 62}, equipped ? "Take off" : "Equip", {.kind = equipped ? ButtonKind::kSecond : ButtonKind::kMain, .icon = equipped ? "" : "check", .text = 28})) {
        profile.finish[weapon] = equipped ? -1 : skin_;
        profile.wear[weapon] = kConditions[condition_].wear;
        ask(Request::What::kLoadoutChanged, equipped ? 0 : 2);
    }
    if (ui_.wants_words(Ui::id("equip"))) ui_.name(Ui::id("equip"), equipped ? "Equipped. Take off" : std::string("Equip ") + f.name);

    // The row runs off the screen and scrolls. A piece of the next card shows that there is more.
    constexpr float kCard = 213.33f, kStep = kCard + 16, kRoom = 1360, kPeek = 56;
    const float most = max(kStep * float(cards.size()) - 16 - kRoom, 0.f);
    const auto showing = [&](float from) {        // As little scrolling as shows the chosen card whole.
        const float left = kStep * float(std::find(cards.begin(), cards.end(), skin_) - cards.begin());
        return clamp(clamp(from, left + kCard + kPeek - kRoom, left - kPeek), 0, most);
    };
    if (skin_list_ < 0) skin_list_ = skin_list_to_ = showing(0);
    if (const float wheel = ui_.wheel({whole().x, 636, whole().w, 196}, true); wheel != 0) skin_list_ = skin_list_to_ = clamp(skin_list_ - wheel, 0, most);
    int look = skin_;
    p.push_clip({whole().x, 610, whole().w, 270});  // For the tests: here things may run off the screen.
    for (size_t i = 0; i < cards.size(); ++i) {
        const int c = cards[i], w = only < 0 ? find_weapon(finishes[size_t(c)].weapon) : only;
        const Finish& skin = finishes[size_t(c)];
        const Rect r{40 + kStep * float(i) - skin_list_, 648, kCard, 168};
        const WidgetId id = Ui::id("skin", c);
        if (skin_card(id, r, c == skin_, profile.finish[w] == c, skin.tray, finish_picture(c), skin.name, only < 0 ? weapons[size_t(w)].name : skin.sort)) look = c;
        if (ui_.wants_words(id)) ui_.name(id, skin.name, std::string(weapons[size_t(w)].name) + ", " + skin.sort + ". " + skin.about), ui_.value(id, profile.finish[w] == c ? "equipped" : c == skin_ ? "not equipped" : "");
    }
    p.pop();
    if (look != skin_) {
        if (only < 0 && find_weapon(finishes[size_t(look)].weapon) != weapon) bench_ = {.light = bench_.light};
        skin_ = look, skin_list_to_ = showing(skin_list_to_);
    }
    skin_list_ = ui_.calm ? skin_list_to_ : skin_list_ + (skin_list_to_ - skin_list_) * (1 - exp(-14 * ui_.seconds()));
    ui_.hints(40, 842, {{"← →", "← →", "Choose"}, {"H", "pad-square", in_hands_ ? "See it on its own" : "See it in your hands"}, {"Return", "pad-triangle", equipped ? "Take off" : "Equip"}, {"Esc", "pad-circle", "Back"}});
    if (in_hands_) ui_.hints(1400, 842, {{"F", "R2", "Inspect, twice to show off"}, {"L", "L2", "Move the light"}}, Align::kRight);
    else ui_.hints(1400, 842, {{"Drag", "Right stick", "Turn it"}, {"Scroll", "", "Look closer"}, {"F", "R2", "Inspect"}, {"L", "L2", "Move the light"}}, Align::kRight);
}

// Below the weapon: how to see it, and the button that looks it over in the player's hands.
void Interface::in_hands_or_not(int weapon) {
    static const std::vector<std::string_view> both = {"On its own", "In your hands"};
    constexpr float kGap = 14, kButton = 118;
    const float width = ui_.choice_width(both, 15), left = 510 - (width + kGap + kButton) * 0.5f;
    const bool was = in_hands_;
    if (ui_.pressed(Key::kH) || ui_.pressed(Key::kPadLeft)) {
        in_hands_ = !in_hands_, ui_.cue(Cue::kTab);
        if (!ui_.wants_words(Ui::id("in-hands"))) speak(in_hands_ ? "In your hands" : "On its own", true);
    }
    in_hands_ = ui_.choice(Ui::id("in-hands"), left, 536, 52, both, in_hands_ ? 1 : 0) == 1;
    ui_.name(Ui::id("in-hands"), "Show the weapon");
    if (in_hands_ != was) bench_.looked = 100, bench_.shows = false;
    const bool clicked = ui_.button(Ui::id("inspect"), {left + width + kGap, 536, kButton, 52}, "Inspect", {.text = 20, .radius = 16});
    ui_.name(Ui::id("inspect"), "Inspect", "Press it twice to show off");
    if (clicked || ui_.pressed(Key::kF) || ui_.pressed(Key::kPadR2)) look_over(weapon);
}

// How worn it looks, from the four to choose from.
void Interface::condition_list(float y, bool gloves) {
    Painter& p = ui_.paint;
    p.text("Condition", 1054, y, body(15, kMute));
    for (int c = 0; c < kConditionCount; ++c) {
        const Rect r{1054, y + 28.2f + 54 * float(c), 320, 46};
        const bool on = c == condition_;
        const Press press = ui_.press(Ui::id("condition", c), r);
        if (on) ui_.button_face(r, press, {.radius = 14, .lip = 3});
        else {
            ui_.focus_ring(r, 14, press.focus);
            p.fill(r, mix(kWell, kPaperHover, press.hover), 14);
        }
        const float top = r.y + (on ? press.raise * 0.6f : 0);
        p.text(kConditions[c].name, r.x + 19, top + 12, body(16));
        p.text(gloves ? kConditions[c].about_gloves : kConditions[c].about, r.right() - 19, top + 13.5f, body(14, kMute, Font::kBody).at(Align::kRight));
        ui_.name(Ui::id("condition", c), kConditions[c].name, gloves ? kConditions[c].about_gloves : kConditions[c].about), ui_.value(Ui::id("condition", c), on ? "chosen" : "");
        if (press.clicked) condition_ = c;
    }
}

// One look to choose, in the row at the bottom. True when the player picks it.
bool Interface::skin_card(WidgetId id, Rect r, bool chosen, bool worn, Colour tray_colour, const Look& look, std::string_view name, std::string_view sort) {
    Painter& p = ui_.paint;
    const Press press = ui_.press(id, r);
    if (chosen) ui_.focus_first(id);
    const float move = chosen ? press.raise : ui_.calm ? 0 : press.raise * 0.6f;
    if (chosen) {
        ui_.focus_ring(r.moved(0, move).grown(3), 25, press.focus);
        p.fill(r.moved(0, move).grown(5), kSun, 27);
        p.box(r.moved(0, move), {.fill = kPaper, .radius = 22, .line = 3, .bottom = 4});
    } else {
        ui_.focus_ring(r, 22, press.focus);
        p.box(r.moved(0, move), {.fill = mix(kPaper, kPaperHover, press.hover), .radius = 22, .shadow = {10, 24, kInk.with(0.25f)}});
    }
    const Rect tray{r.x + 3, r.y + 3 + move, r.w - 6, 98};
    p.box(tray, {.fill = tray_colour, .corners = {19, 19, 0, 0}});
    const Rect fitted = fit(look.picture, around(tray.centre(), tray.w * 0.86f, 80));
    p.silhouette(look.picture, fitted.moved(0, 4), kInk.with(0.16f), look.part);
    p.picture(look.picture, fitted, 1, 0, look.part);
    const float room = r.w - 32, beside = room - (worn ? 36 : 0);
    // The mark moves up when the second line needs the room, and into the corner of the picture when the first does too.
    const bool corner = worn && p.measure(name, ui_.fitted(name, beside, display(18))) > beside, above = corner || p.measure(sort, body(14)) > beside;
    const auto line = [&](std::string_view words, float y, float width, const TextStyle& style) { ui_.text_within(words, r.x + 17, y + move, width, ui_.fitted(words, width, style, 11)); };
    line(name, r.y + 110, corner ? room : beside, display(18));
    line(sort, r.y + 132.8f, above ? room : beside, body(14, kMute));
    if (worn) {
        const Rect mark{r.right() - (corner ? 36.f : 43.f), r.y + (corner ? 10.f : above ? 105.f : 118.f) + move, 26, 26};
        p.box(mark, {.fill = kSun, .radius = 9, .line = 2});
        p.icon("check", around(mark.centre(), 14, 14), kInk);
    }
    const bool keyed = ui_.focus() == id && !chosen && ui_.focus_moved_sideways();
    return press.clicked || keyed;
}

void Interface::glove_skins() {
    Painter& p = ui_.paint;
    const Pair g = gloves(pair_);
    const bool can_hold = g.in_hand != kNoPicture, own = pair_ < 0, worn = profile.gloves == pair_ && (own || condition_of(profile.glove_wear) == condition_);
    if (in_hands_ && can_hold) {
        // Arms and weapon reach in from the edges of a window onto the plaza.
        const Rect window = kInHandsWindow;
        const Rect hands = fit(g.in_hand, window);
        p.box(window, {.radius = 28, .shadow = {18, 44, kInk.with(0.3f)}, .behind = ui_.solid ? 0.f : 3.f, .behind_colour = 1});
        p.picture(g.in_hand, hands.moved(window.right() - hands.right(), 0), 1, 28);
        p.box(window, {.radius = 28, .line = 4});
    } else {
        showcase(g.look, {120, 116, 780, 410}, 472, 520);
    }
    if (can_hold && (ui_.pressed(Key::kH) || ui_.pressed(Key::kPadLeft))) {
        in_hands_ = !in_hands_, ui_.cue(Cue::kTab);
        if (!ui_.wants_words(Ui::id("in-hands"))) speak(in_hands_ ? "In your hands" : "On their own", true);
    }
    if (can_hold) in_hands_ = ui_.choice(Ui::id("in-hands"), 510, 536, 52, {"On their own", "In your hands"}, in_hands_ ? 1 : 0, 15, Align::kCentre) == 1, ui_.name(Ui::id("in-hands"), "Show the gloves");

    ui_.paper({1028, 128, 372, own ? 262.f : 505.4f});
    ui_.text_within(g.name, 1054, 152, 320, display(34));
    ui_.text_within(own ? g.cut : g.cut + ", " + g.sort, 1054, 192.7f, 320, body(16, kMute));
    ui_.two_lines(g.about, 1054, 230.3f, 320, 22.94f, body(17, kInk, Font::kBody));
    if (!own) condition_list(293.2f, true);
    const Rect button{1054, own ? 302.f : 545.4f, 320, 62};
    if (own && worn) {
        p.text("You are wearing these", button.centre().x, button.y + 19, body(17, kMute).at(Align::kCentre));
    } else {
        ui_.main_action(Ui::id("equip"));
        if (ui_.button(Ui::id("equip"), button, worn ? "Take off" : "Wear", {.kind = worn ? ButtonKind::kSecond : ButtonKind::kMain, .icon = worn ? "" : "check", .text = 28}))
            wear_gloves(worn ? -1 : pair_, kConditions[condition_].wear);
        if (ui_.wants_words(Ui::id("equip"))) ui_.name(Ui::id("equip"), worn ? "You are wearing these. Take off" : "Wear " + g.name);
    }

    const int pairs = int(glove_table().size());
    const float width = (1360 - 16 * float(pairs)) / float(pairs + 1);
    for (int i = 0; i <= pairs; ++i) {
        const int pair = i < pairs ? i : -1;
        const Pair card = gloves(pair);
        const WidgetId id = Ui::id("pair", i);
        if (skin_card(id, {40 + (width + 16) * float(i), 648, width, 168}, pair == pair_, pair == profile.gloves, card.tray, card.look, card.name, card.cut)) pair_ = pair;
        if (ui_.wants_words(id)) ui_.name(id, card.name, card.cut + (card.sort.empty() ? ". " : ", " + card.sort + ". ") + card.about), ui_.value(id, pair == profile.gloves ? "you are wearing these" : pair == pair_ ? "not worn" : "");
    }
    const char* does = worn ? "Take off" : "Wear";
    const char* sees = in_hands_ ? "See them on their own" : "See them in your hands";
    if (!can_hold && worn) ui_.hints(40, 842, {{"← →", "← →", "Choose"}, {"Esc", "pad-circle", "Back"}});
    else if (!can_hold) ui_.hints(40, 842, {{"← →", "← →", "Choose"}, {"Return", "pad-triangle", does}, {"Esc", "pad-circle", "Back"}});
    else if (own && worn) ui_.hints(40, 842, {{"← →", "← →", "Choose"}, {"H", "pad-square", sees}, {"Esc", "pad-circle", "Back"}});
    else ui_.hints(40, 842, {{"← →", "← →", "Choose"}, {"H", "pad-square", sees}, {"Return", "pad-triangle", does}, {"Esc", "pad-circle", "Back"}});
}

}  // namespace ph
