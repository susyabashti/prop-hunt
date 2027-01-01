// Scores during a round, the end of a round and the end of the match.
#include <algorithm>
#include <cstdio>

#include "ui/interface.h"
#include "ui/spoken.h"

namespace ph {

using namespace theme;

namespace {

TextStyle headline(float size, Colour c, float outline, float drop) {
    TextStyle t = display(size, c);
    t.outline = outline;
    t.drop = drop;
    return t;
}

}  // namespace

// One row for each player of a team. During a round the columns suit the team; at the end everyone has played both.
void Interface::score_table(Rect r, const HudState& hud, Team team, bool whole_match, Colour fill, std::string_view title) {
    Painter& p = ui_.paint;
    const bool hunters = team == Team::kHunters;
    p.box(r, {.fill = fill, .radius = 30, .line = 2, .line_colour = kPaper.with(0.14f), .shadow = {24, 60, kInk.with(0.35f)}});
    float x = r.x + 32;
    if (!whole_match) p.icon(hunters ? "hunter" : "prop", {x, r.y + 32, 32, 32}, kPaper), x += 44;
    p.text(title, x, r.y + 31.3f, display(28, kPaper));
    const char* heads[3] = {whole_match || hunters ? "Found" : "Hid for", whole_match ? "Hidden" : hunters ? "Fooled" : "Baited", whole_match ? "Fooled" : "Ping"};
    auto column = [&](int i) { return r.right() - 22 - 78 * (3 - float(i)) + 39; };
    for (int i = 0; i < 3; ++i) p.text(heads[i], column(i), r.y + 38.5f, body(14, kPaper).at(Align::kCentre));
    float y = r.y + 76;
    for (const HudPlayer& m : hud.players) {
        if (m.team != team) continue;
        const Colour c = m.you ? kInk : kPaper;
        if (m.you) p.fill({r.x + 22, y, r.w - 44, 48}, kSun, 14);
        if (m.can_report) {                       // Up to the button for muting, if there is one.
            const Rect row{r.x + 22, y, r.w - 44, 48};
            const WidgetId id = Ui::id("score-player", m.number);
            const Press press = ui_.press(id, {row.x, row.y, (m.can_mute && !whole_match ? r.right() - 324 : row.right()) - row.x, row.h});
            ui_.focus_ring(row, 14, press.focus);
            if (press.hover > 0.01f) p.fill(row, kPaper.with(0.16f * press.hover), 14);
            ui_.name(id, m.name, "Mute, avoid or report"), ui_.kind(id, "button");
            if (press.clicked) open_player(m.number, m.name);
        }
        const float dim = whole_match || (m.alive && m.connected) ? 1.f : 0.7f;
        if (whole_match && m.honours.level > 0) level_picture(m.honours.level, around({r.x + 51, y + 24}, 48, 48));
        else ui_.player_badge({r.x + 36, y + 6, 36, 36}, player_colour(m.colour), !hunters && !whole_match, 2, 11);
        const std::string name = m.you ? "You" : m.name;
        const TextStyle letters = display(19, c.with(dim));
        // Between the name and the first number, or the button for muting.
        const bool mutes = m.can_mute && !whole_match, crossed = !whole_match && !m.alive;
        const float ends = mutes ? r.right() - 308 - 24 : column(0) - 39, cross = crossed ? 26.f : 0.f;
        const TextStyle small = body(14, c, Font::kBody);
        std::string_view lost = m.connected ? "" : "Lost connection";
        if (!m.connected && r.x + 84 + p.measure(name, letters) + 12 + cross + p.measure(lost, small) > ends) lost = "Offline";
        const bool says_muted = !whole_match && m.muted && m.connected;  // The button says so too.
        float w = 0;
        if (mutes) {
            const Rect button{r.right() - 308, y + 7, 38, 34};
            if (ui_.mute_button(Ui::id("mute", m.number), button, {66, 52}, 20, m.muted)) ask(Request::What::kMute, m.number);
            ui_.name(Ui::id("mute", m.number), m.name);
        }
        // The badges they chose to show, and before them the one of the year.
        std::vector<Cutout> badges;
        if (whole_match && m.honours.times) badges.push_back(year_badge(2000 + m.honours.year, m.honours.times));
        for (Badge b : m.honours.worn)
            if (whole_match && !badge_kind(b).id.empty()) badges.push_back(earned_badge(b));
        const float marks = 43.f * float(badges.size()) + cross + (!m.connected ? p.measure(lost, small) + 12 : says_muted ? p.measure("Muted", body(14)) + 12 : !whole_match && m.talking ? 28.f : 0.f);
        w = ui_.text_within(name, r.x + 84, y + 13, ends - marks - r.x - 84, letters);
        float after = r.x + 84 + w + 12;
        for (const Cutout& badge : badges) badge_picture(badge, around({after + 18, y + 24}, 42, 42)), after += 43;
        if (crossed) p.icon("close", {after, y + 16, 16, 16}, c.with(0.8f)), after += 26;
        if (!whole_match && m.talking && m.connected) p.icon("sound", {after, y + 15, 18, 18}, c), after += 28;
        if (says_muted) after += p.text("Muted", after, y + 14.5f, body(14, c)) + 12;
        if (!m.connected) p.text(lost, after, y + 14.5f, small);
        const std::string hid = clock_text(float(m.seconds_survived)), ping = m.bot ? "Bot" : std::to_string(m.ping_ms);
        const std::string cells[3] = {whole_match || hunters ? std::to_string(m.pops) : hid, whole_match ? hid : std::to_string(hunters ? m.decoys_popped : m.shots_baited), whole_match ? std::to_string(m.decoys_popped) : ping};
        for (int i = 0; i < 3; ++i) p.text(cells[i], column(i), y + 12.5f, body(17, c).at(Align::kCentre));
        y += 52;
    }
}

void Interface::scores(const HudState& hud) {
    Painter& p = ui_.paint;
    p.veil(kInk.with(0.26f), covered_ ? 26 : 7);
    clock(hud);
    const bool slept = ui_.asleep;
    ui_.asleep |= !scores_;  // Nobody presses a button that is fading away.
    score_table({106, 190, 600, 410}, hud, Team::kHunters, false, team_colours(true).deep, "Hunters");
    score_table({734, 190, 600, 410}, hud, Team::kProps, false, team_colours(false).deep, "Props");
    ui_.asleep = slept;
    const TextStyle strong = body(16, kPaper), light = body(16, kPaper, Font::kBody);
    const std::string round = "Round " + std::to_string(hud.round) + ", first to " + std::to_string(hud.wins_needed);
    const std::string_view secret = "What Props are hiding as stays secret until they pop";
    const float a = p.measure(hud.map_name, strong), b = p.measure(round, strong), c = p.measure(secret, light), w = 22 + a + 26 + b + 26 + c + 22;
    const Rect r{720 - w * 0.5f, 624, w, 45.6f};
    ui_.smoke(r, 18, 0.6f);
    p.text(hud.map_name, r.x + 22, 635, strong);
    p.text(round, r.x + 22 + a + 26, 635, strong);
    p.text(secret, r.x + 22 + a + 26 + b + 26, 635, light);
    const KeyPair& k = settings.bindings[size_t(Action::kScores)];
    std::vector<Hint> hints = {{label_of(k.keyboard), label_of(k.pad, ui_.brand), "Hold to see this"}};
    const bool known = std::any_of(hud.players.begin(), hud.players.end(), [](const HudPlayer& m) { return m.can_report; });
    const std::string_view does = known ? "Mute, avoid or report a player" : "Mute a teammate, or hear them again";
    if (borrows_ && !ui_.focus()) hints.push_back({"Click", "↑ ↓", ui_.device() != Device::kController ? does : known ? "Pick a player" : "Pick a teammate"});
    else if (borrows_) hints.push_back({"Return", "pad-cross", does});
    ui_.hints(720, 842, hints, Align::kCentre);
}

// A box for each round a team needs, with a check in the ones it has won.
void Interface::win_boxes(float x, float y, int wins, int needed, bool from_right) {
    Painter& p = ui_.paint;
    for (int i = 0; i < needed; ++i) {
        const Rect r{from_right ? x - 38 - 47 * float(i) : x + 47 * float(i), y, 38, 38};
        p.box(r, {.fill = i < wins ? kSun : ui_.solid ? kPaper.with(0.2f) : kInk.with(0.3f), .radius = 12, .line = 3});
        if (i < wins) p.icon("check", {r.x + 9, r.y + 9, 20, 20}, kInk);
    }
}

void Interface::round_over(const HudState& hud) {
    Painter& p = ui_.paint;
    const HudRoundEnd& end = hud.round_end;
    const bool hunters = end.winner == Team::kHunters;
    const Rect all = whole();
    const Colour shade = team_colours(hunters).deep;
    const float in = ease_out(hud.stage_age / 0.4f);
    p.push_opacity(in);
    p.box({all.x, all.y, all.w, all.h * 0.45f}, {.fill = shade.with(0.55f), .fill_low = shade.with(0.12f), .smooth = true});
    p.box({all.x, all.y + all.h * 0.45f, all.w, all.h * 0.55f}, {.fill = shade.with(0.12f), .fill_low = kInk.with(0.45f), .smooth = true});

    const float land = ui_.calm ? 1 : mix(1.35f, 1.f, spring_out(hud.stage_age / 0.45f));
    p.push_turn({720, 220}, 0, land);
    p.box({674, 92, 92, 92}, {.fill = team_colours(hunters).bright, .radius = 30, .line = 4, .lip = 6});
    p.icon(hunters ? "hunter" : "prop", {690, 108, 60, 60}, team_colours(hunters).on_bright);
    p.text(hunters ? "Hunters win" : "Props win", 720, 195, headline(96, kPaper, 7, 8).at(Align::kCentre));
    p.pop();
    const std::string how = hunters ? "Every Prop found with " + clock_text(end.seconds_to_spare) + " left"
                            : hud.props_hiding == 1 ? "One Prop was never found" : count_of(hud.props_hiding, "Prop was", "Props were") + " never found";
    p.text(how, 720, 314, Ui::on_scene(26, kPaper, Font::kDisplay).at(Align::kCentre));
    if (hud.results_age < 0) return p.pop();  // The last catch comes first.
    p.push_opacity(ease_out(hud.results_age / 0.4f));

    // Where the match stands.
    const std::string score = std::to_string(hud.my_wins) + " – " + std::to_string(hud.their_wins);
    const float boxes = 47 * float(hud.wins_needed) - 9, middle = p.measure(score, display(54)), w = 28 + boxes + 30 + middle + 30 + boxes + 28, x = 720 - w * 0.5f;
    ui_.smoke({x, 404, w, 106.25f}, 30, 0.6f);
    p.text("Your team", x + 28 + boxes, 424, body(15, kPaper).at(Align::kRight));
    p.text("Other team", x + w - 28 - boxes, 424, body(15, kPaper));
    win_boxes(x + 28, 452.25f, hud.my_wins, hud.wins_needed, false);
    win_boxes(x + w - 28, 452.25f, hud.their_wins, hud.wins_needed, true);
    p.text(score, 720, 426.1f, display(54, kPaper).at(Align::kCentre));

    // The last one standing, and what comes next.
    const float up = ui_.calm ? 0 : 40 * (1 - spring_out((hud.results_age - 0.3f) / 0.4f));
    p.push_opacity(saturate((hud.results_age - 0.3f) / 0.2f));
    p.push({0, up}, 1);
    const bool last = !end.last_prop.empty();
    const float left = last ? 239 : 485;
    if (last) {
        ui_.paper({left, 696, 470, 140});
        const PictureId picture = form_picture(end.last_form);
        if (picture) p.picture(picture, {left + 24, 714, 104, 104});
        else p.icon("prop", {left + 34, 724, 84, 84}, kInk.with(0.75f));
        bool prop_you = false, hunter_you = false;
        const std::string prop = player_name(hud, end.last_prop, prop_you), hunter = player_name(hud, end.found_by, hunter_you);
        p.text("Last one standing", left + 146, 727.9f, body(15, kMute));
        ui_.text_within(prop + (end.last_form >= 0 ? std::string(", as ") + form_with_article(end.last_form) : std::string()), left + 146, 748.2f, 300, display(26));
        p.text(end.found_by.empty() ? "Never found" : "Found by " + std::string(hunter_you ? "you" : hunter), left + 146, 781.5f, body(16, kInk, Font::kBody));
    }
    const bool hide_next = hud.team == Team::kHunters;
    const float next = last ? 731 : left;
    p.box({next, 696, 470, 140}, {.fill = team_colours(!hide_next).deep, .radius = 28, .shadow = {24, 60, kInk.with(0.28f)}});
    p.icon(hide_next ? "hunter" : "prop", {next + 24, 744, 44, 44}, kPaper);
    p.icon("arrow-right", {next + 78, 753, 26, 26}, kPaper);
    p.icon(hide_next ? "prop" : "hunter", {next + 114, 740, 52, 52}, team_colours(!hide_next).quiet);
    p.text("Swap sides", next + 186, 736, display(28, kPaper));
    const int seconds = max(int(std::ceil(hud.seconds_left)), 0);
    p.text(std::string("You ") + (hide_next ? "hide" : "hunt") + " next, in " + count_of(seconds, "second", "seconds"), next + 186, 771.4f, body(16, kPaper));
    p.pop();
    p.pop();
    p.pop();
    p.pop();
}

std::array<Interface::Honour, 3> Interface::honours(const HudState& hud) {
    const auto most = [&](int HudPlayer::*value) {
        const HudPlayer* best = nullptr;
        for (const HudPlayer& m : hud.players)
            if (m.*value > 0 && (!best || m.*value > best->*value)) best = &m;
        return best;
    };
    const HudPlayer *const finder = most(&HudPlayer::pops), *const hider = most(&HudPlayer::seconds_survived), *const fooled = most(&HudPlayer::decoys_popped);
    return {{{"Sharpest eyes", finder, "Found " + count_of(finder ? finder->pops : 0, "Prop", "Props")},
             {"Best hider", hider, "Hidden for " + clock_text(hider ? float(hider->seconds_survived) : 0)},
             {"Most fooled", fooled, "Shot " + count_of(fooled ? fooled->decoys_popped : 0, "decoy", "decoys")}}};
}

void Interface::match_over(const HudState& hud) {
    Painter& p = ui_.paint;
    const bool wait = hud.results_age < 0;  // For the last catch. Until then there is only the headline.
    if (!wait) p.veil(kInk.with(0.2f), 7, 1.08f);
    else p.box({whole().x, whole().y, whole().w, whole().h * 0.4f}, {.fill = kInk.with(0.5f), .fill_low = kInk.with(0), .smooth = true});
    if (!wait && pay_) return match_pay(hud);
    const float land = ui_.calm ? 1 : mix(1.3f, 1.f, spring_out(hud.stage_age / 0.5f));
    p.push_turn({250, 100}, 0, land);
    p.text(hud.won_match ? "You win!" : "Good game", 60, 40, headline(104, hud.won_match ? kSun : kPaper, 7.5f, 8));
    p.pop();
    const float boxes = 47 * float(hud.wins_needed) - 9;
    const std::string score = std::to_string(hud.my_wins) + " – " + std::to_string(hud.their_wins);
    TextStyle t = display(60, kPaper).at(Align::kCentre);
    t.drop = 4;
    const float score_w = p.measure(score, t), x = 1380 - boxes * 2 - score_w - 44;
    win_boxes(x, 73, hud.my_wins, hud.wins_needed, false);
    p.text(score, x + boxes + 22 + score_w * 0.5f, 58, t);
    win_boxes(1380, 73, hud.their_wins, hud.wins_needed, true);
    if (wait) return;

    int i = 0;
    for (const Honour& h : honours(hud)) {
        const HudPlayer* const best = h.player;
        const float late = saturate((hud.results_age - 0.35f - 0.12f * float(i)) / 0.35f);
        const Rect r{60 + 446.67f * float(i), 194 + (ui_.calm ? 0 : 30 * (1 - spring_out(late))), 426.67f, 104};
        p.push_opacity(ease_out(late));
        ui_.paper(r, 26);
        if (best) ui_.player_badge({r.x + 14, r.y + 18, 68, 68}, player_colour(best->colour), i == 1, 3, 20);
        else p.fill({r.x + 14, r.y + 18, 68, 68}, kWell, 20);
        p.text(h.what, r.x + 96, r.y + 18.2f, body(15, kMute));
        p.text(!best ? "Nobody" : best->you ? "You" : best->name, r.x + 96, r.y + 38.4f, display(24));
        p.text(h.did, r.x + 96, r.y + 65.6f, body(15, kInk, Font::kBody));
        p.pop();
        ++i;
    }
    const Team mine = hud.team, other = mine == Team::kHunters ? Team::kProps : Team::kHunters;
    score_table({60, 326, 650, 410}, hud, mine, true, kInk.with(0.88f), "Your team");
    score_table({730, 326, 650, 410}, hud, other, true, kInk.with(0.88f), "Other team");

    if (!pays()) return p.text("Just for fun, so nothing was earned", 720, 748, Ui::on_scene(18).at(Align::kCentre)), after_match(hud, false);
    const WidgetId next = Ui::id("next");
    ui_.focus_first(next);
    ui_.main_action(next);
    if (ui_.button(next, {602, 784, 236, 76}, "Next", {.kind = ButtonKind::kMain, .text = 34})) then_ = [this] { show_pay(false); };
}

}  // namespace ph
