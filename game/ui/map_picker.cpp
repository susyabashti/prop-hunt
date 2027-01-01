// Where the player says what to play: which maps, how large the teams are, and with whom.
//
// The maps are a list of tiles that keep their size however many there are, and it scrolls. The one that is pointed at
// fills the screen behind them. Nobody has to pick one: it starts at "Any map", and the first tile that is pressed picks
// only that one. For a match with friends there is always exactly one.
#include <algorithm>
#include <bit>
#include <utility>

#include "ui/interface.h"
#include "ui/spoken.h"

namespace ph {

using namespace theme;

namespace {

constexpr Rect kList{28, 104, 604, 584};          // Where tiles show, with room for what is around them.
const float2 kTile{184, 118};
constexpr int kAcross = 3;
constexpr float kGap = 14, kAbout = 690, kRight = 1400;  // Between tiles. Where the words about a map begin, and where they have to end.
constexpr float kFade = 0.22f;                    // From one map to the next, in seconds.

}  // namespace

void Interface::open_maps() {
    maps_.scrolled = {};
    if (friends_only_) maps_.now = profile.friends_map;
    else if (profile.maps != kAnyMap) maps_.now = std::countr_zero(profile.maps);
    maps_.now = clamp(maps_.now, 0, kMapCount - 1);
    maps_.was = maps_.next = maps_.now, maps_.age = 100;
}

void Interface::map_place() {
    const Rect all = whole();
    const auto show = [&](int map, float opacity) { ui_.paint.picture(map_picture(MapId(map)), all, opacity, 0, fill_part(map_picture(MapId(map)), {all.w, all.h})); };
    const float seen = saturate(maps_.age / kFade);
    if (seen < 1) show(maps_.was, 1);
    show(maps_.now, seen);
}

void Interface::pick_map(int map) {
    maps_.next = map;
    if (friends_only_) return void(profile.friends_map = map);
    const uint32_t bit = 1u << map;
    profile.maps = profile.maps == kAnyMap ? bit : profile.maps ^ bit;
    if (profile.maps == 0) profile.maps = kAnyMap;  // Nothing is left of what they wanted, so anything goes.
    maps_.kept = 0;
}

std::string Interface::words_about_kind() const {
    const AccountState& a = menu_.account;
    if (!official_) return friends_only_ ? a.away() || a.banned_until ? "With friends on your own network. Nothing is earned." : "Friends join with your link or code. Nothing is earned." : "With computer players, on this Mac. Nothing is earned.";
    if (friends_only_) return "Friends join with your link or code. You earn XP, levels and items.";
    return a.strangers ? "With other players. You earn XP, levels and items." : "With computer players for now, so it pays half the XP.";
}

void Interface::play() {
    Painter& p = ui_.paint;
    if (header("Play")) then_ = [this] { back(); };
    const std::vector<std::string_view> kinds = {"Quick match", "Private match"};
    const bool with_friends = ui_.choice(Ui::id("kind"), kRight, 38, 52, kinds, friends_only_ ? 1 : 0, 16, Align::kRight) == 1;
    ui_.name(Ui::id("kind"), "Kind of match");
    if (with_friends != friends_only_) {
        friends_only_ = with_friends;
        if (friends_only_) maps_.next = profile.friends_map;
    }
    const AccountState& account = menu_.account;
    const bool ours = account.ours(), fun = ours && !official_;
    if (ours) {
        official_ = ui_.choice(Ui::id("counts"), kRight - ui_.choice_width(kinds, 16) - 16, 38, 52, {"Official", "Just for fun"}, official_ ? 0 : 1, 16, Align::kRight) == 0;
        ui_.name(Ui::id("counts"), "What it is for");
        const std::string about = words_about_kind(), online = words_about_online();
        const TextStyle t = body(16, kPaper);
        const float wide = max(p.measure(about, t), online.empty() ? 0 : p.measure(online, t) + 20) + 36;
        ui_.smoke({kRight - wide, 104, wide, online.empty() ? 42.f : 68.f}, 16, 0.62f);
        p.text(about, kRight - 18, 114, t.at(Align::kRight));
        if (!online.empty()) {
            p.fill({kRight - 18 - p.measure(online, t) - 20, 146, 10, 10}, kQuiet, 5);
            p.text(online, kRight - 18, 140, t.at(Align::kRight));
        }
    }

    // --- The maps ---
    const int count = kMapCount * map_copies;
    const auto chosen = [&](int i) { return i < kMapCount && (friends_only_ ? profile.friends_map == i : profile.maps != kAnyMap && profile.maps >> i & 1); };
    std::vector<WidgetId> ids;
    int first = -1;
    for (int i = 0; i < count; ++i) {
        ids.push_back(Ui::id("map", i));
        if (first < 0 && chosen(i)) first = i;
    }
    ui_.focus_first(ids[size_t(max(first, 0))]);
    const std::vector<Rect> places = scrolled_rows(maps_.scrolled, Ui::id("maps-scroll"), ids, first, kList, kAcross, kTile, kGap + 4);
    const WidgetId focus = ui_.focus();
    int pointed = -1, clicked = -1;
    p.push_clip(kList);
    for (int i = 0; i < count; ++i) {
        const WidgetId id = ids[size_t(i)];
        const Rect home = places[size_t(i)];
        const MapId map = MapId(i % kMapCount);
        const Press press = ui_.press(id, home);
        if (press.clicked) clicked = int(map);
        if (!ui_.asleep && (focus ? focus == id : ui_.pointer_in(home) && ui_.pointer_in(kList))) pointed = int(map);
        const bool on = chosen(i);
        if (ui_.wants_words(id)) ui_.name(id, map_name(map), map_about(map)), ui_.value(id, (on ? "chosen, " : "") + place_of(i, count));
        const float up = ui_.glide(id ^ 3u, on ? 1 : 0, 0.22f, 0.16f, true), lit = saturate(up);
        if (home.bottom() < kList.y - 20 || home.y > kList.bottom() + 20) continue;

        const Rect r = home.moved(0, press.raise - (ui_.calm ? 0 : 2 * press.hover));
        ui_.focus_ring(r.grown(5), 23, press.focus);
        // A chosen tile has a frame and a check, so the choice does not depend on colour.
        p.fill(r.moved(0, 6).grown(6 * lit), kInk, 18 + 6 * lit);
        if (lit > 0) p.fill(r.grown(6 * lit), kSun, 18 + 6 * lit);
        // The one that fills the screen has a plain frame.
        const float shown = ui_.glide(id ^ 5u, maps_.next == int(map) && i < kMapCount ? 1 : 0, 0.12f) * (1 - lit);
        if (shown > 0.01f) p.fill(r.grown(4), kPaper.with(shown), 22);
        p.fill(r, kInk, 18);
        const Rect inner = r.grown(-3);
        p.picture(map_picture(map), inner, 1, 15, fill_part(map_picture(map), {inner.w, inner.h}));
        p.box({inner.x, inner.y + inner.h * 0.4f, inner.w, inner.h * 0.6f}, {.fill = kInk.with(0), .fill_low = kInk.with(0.88f), .corners = {0, 0, 15, 15}, .smooth = true});
        const TextStyle name = ui_.fitted(map_name(map), r.w - 24, [] { TextStyle t = display(19, kPaper); t.drop = 1.5f; return t; }());
        p.text(map_name(map), r.x + 13, r.bottom() - 11 - p.line_height(name), name);
        // An empty box says that several can be picked. Where only one can be, there is none.
        const Rect box{r.right() - 37, r.y + 9, 28, 28};
        if (!friends_only_ && lit < 1) p.box(box, {.fill = kInk.with(0.45f), .radius = 9, .line = 2.5f, .line_colour = kPaper});
        if (lit > 0.02f) {
            const float size = 28 * (ui_.calm ? 1 : up);
            const Rect badge = around(box.centre(), size, size);
            p.push_opacity(lit);
            p.box(badge, {.fill = kSun, .radius = 9 * size / 28, .line = 2.5f});
            p.icon("check", around(badge.centre(), size * 0.57f, size * 0.57f), kInk);
            p.pop();
        }
    }
    p.pop();
    if (pointed >= 0) maps_.next = pointed;
    if (clicked >= 0) pick_map(clicked);

    // --- The one that is pointed at ---
    maps_.age += ui_.seconds();
    if (maps_.next != maps_.now && maps_.age >= kFade) maps_.was = maps_.now, maps_.now = maps_.next, maps_.age = 0;
    const auto words = [&](int map, float opacity) {
        p.push_opacity(opacity);
        const TextStyle name = ui_.fitted(map_name(MapId(map)), kRight - kAbout, Ui::title(64)), about = Ui::on_scene(21);
        const size_t lines = p.lines(map_about(MapId(map)), kRight - kAbout, about).size();
        const float top = 664 - 27 * float(std::min<size_t>(lines, 2)) * max(p.text_size(21) / 21, 1.f);
        p.text(map_name(MapId(map)), kAbout, top - p.line_height(name), name);
        ui_.two_lines(map_about(MapId(map)), kAbout, top, kRight - kAbout, 27 * max(p.text_size(21) / 21, 1.f), about);
        p.pop();
    };
    const float seen = saturate(maps_.age / kFade);   // The old words are gone before the new ones come.
    if (seen < 0.5f) words(maps_.was, 1 - 2 * seen);
    else words(maps_.now, 2 * seen - 1);

    // --- The bar below, which stays where it is ---
    ui_.paper({40, 700, 1360, 116});
    const std::vector<std::string_view> sizes = {"4 v 4", "5 v 5", "6 v 6"};
    p.text("Team size", 68, 717.6f, body(14, kMute));
    profile.team_size = 4 + ui_.choice(Ui::id("size"), 68, 745.4f, 52, sizes, profile.team_size - 4, 16);
    ui_.name(Ui::id("size"), "Team size");

    const std::string_view label = friends_only_ ? "Open lobby" : fun ? "Start match" : "Find match";
    const float width = p.measure(label, display(30)) + 68;
    const Rect button{1372 - width, 724, width, 68};
    constexpr float kApart = 40;                  // They overlap, but every hat stays whole.
    const float badges = button.x - 18 - 48 - kApart * float(max(int(menu_.party.size()) - 1, 0));
    for (size_t i = 0; i < menu_.party.size(); ++i) ui_.player_badge({badges + kApart * float(i), 734, 48, 48}, player_colour(menu_.party[i].colour), false, 3, 14);

    const float x = 68 + ui_.choice_width(sizes, 16) + 30;
    p.text(friends_only_ ? "Map" : "Maps", x, 717.6f, body(14, kMute));
    if (friends_only_) {
        ui_.text_within(map_name(MapId(profile.friends_map)), x, 757, badges - 24 - x, display(24));
    } else {
        // It says how many were picked, also when those are out of sight. What was picked stays one press away.
        const bool any = profile.maps == kAnyMap;
        const uint32_t picked = any ? maps_.kept : profile.maps;
        const std::string some = std::to_string(std::popcount(picked)) + " picked";
        std::vector<std::string_view> ways = {"Any map"};
        if (picked) ways.push_back(some);
        const int way = ui_.choice(Ui::id("any"), x, 745.4f, 52, ways, any ? 0 : 1, 16);
        ui_.name(Ui::id("any"), "Maps");
        if (way == 0 && !any) maps_.kept = profile.maps, profile.maps = kAnyMap;
        if (way == 1 && any) profile.maps = std::exchange(maps_.kept, 0);
    }

    ui_.main_action(Ui::id("find"));
    if (ui_.button(Ui::id("find"), button, label, {.kind = ButtonKind::kMain, .text = 30})) {
        ask(Request::What::kSettingsChanged);
        const bool alone = fun && (account.away() || account.banned_until);  // Without our servers, for friends in the same home.
        if (fun || may_enter()) {
            ask(friends_only_ ? Request::What::kHostMatch : Request::What::kFindMatch, fun ? alone && friends_only_ ? 2 : 1 : 0);
            if (!friends_only_ && dialog_ == Dialog::kNone) show(Screen::kMain);
        }
    }
    ui_.hints(40, 842, {{"← → ↑ ↓", "← → ↑ ↓", "Move"}, {"Space", "pad-cross", friends_only_ ? "Pick a map" : "Pick maps"}, {"Return", "pad-triangle", label}, {"Esc", "pad-circle", "Back"}});
}

}  // namespace ph
