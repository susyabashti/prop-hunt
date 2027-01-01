// Main menu, Play, Lobby and Pause.
#include <algorithm>
#include <bit>
#include <cstdio>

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
    p.text(menu_.joining ? "Joining a friend" : menu_.opening ? "Opening a lobby" : "Finding a match", 158, 364.7f, display(28));
    p.text(menu_.joining ? (menu_.online ? "Looking for their lobby" : "Waiting for their computer") : menu_.opening ? "Only a few seconds" : "Usually under a minute", 158, 399, body(15, kMute, Font::kBody));
    p.digits(clock_text(std::floor(menu_.finding_seconds)), 462, 378, display(26).at(Align::kRight));
    std::string wanted = std::to_string(profile.team_size) + " v " + std::to_string(profile.team_size) + ", ";
    int left = 0;
    for (int m = 0; m < kMapCount; ++m) left += profile.maps >> m & 1;
    if (menu_.joining) {
        wanted = "They choose the map";
    } else if (menu_.opening) {
        wanted += map_name(menu_.map);
    } else if (left == kMapCount) {
        wanted += "any map";
    } else {
        for (int m = 0; m < kMapCount; ++m)
            if (profile.maps >> m & 1) wanted += map_name(MapId(m)), wanted += --left ? " or " : "";
    }
    const Rect cancel{365.4f, 436, 96.6f, 44};
    if (!menu_.joining && !menu_.opening && p.measure(wanted, body(15)) > cancel.x - 98) {  // Rather their number than half of their names.
        const int maps = std::popcount(unsigned(profile.maps & ((1 << kMapCount) - 1)));
        wanted = wanted.substr(0, wanted.find(", ") + 2) + count_of(maps, "map", "maps");
    }
    ui_.text_within(wanted, 88, 447.9f, cancel.x - 98, body(15));
    if (ui_.button(Ui::id("cancel"), cancel, "Cancel", {.text = 18, .radius = 14, .lip = 4}) || ui_.back()) ask(Request::What::kStopFinding);
}

void Interface::main_menu() {
    Painter& p = ui_.paint;
    if (!arriving()) p.picture(kLogo, fit(kLogo, kLogoRoom));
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
    if (menu_row("skins", "Inventory", y + 60)) go(Screen::kInventory);
    if (menu_row("best", "Rewards", y + 120)) go(Screen::kRewards);
    if (menu_row("settings", "Settings", y + 180)) go(Screen::kSettings);
    if (menu_row("leave", "Quit", y + 240)) ask(Request::What::kQuit);
    party();
    level_card();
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
    constexpr float kGap = 18, kInset = 15, kStep = (1348.f + kGap) / kMapCount, kCard = kStep - kGap, kInCard = kCard - 2 * kInset + 2;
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
        const Rect home{46 + kStep * float(m), 173.3f, kCard, 456};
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
        p.text(map_name(MapId(m)), r.x + kInset, r.y + 386 - p.line_height(name) - higher, name);
        p.paragraph(map_about(MapId(m)), r.x + kInset, r.y + 390 - higher, kInCard, 20, about);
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
    const float loadout_w = p.measure("Loadout", display(20)) + 87;
    if (ui_.button(Ui::id("lobby-loadout"), {1400 - loadout_w, 38, loadout_w, 52}, "Loadout", {.icon = "loadout", .text = 20})) go(Screen::kLoadout);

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

}  // namespace ph
