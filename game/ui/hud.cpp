// Everything on screen during a match, for Hunters and Props.
#include <algorithm>
#include <cstdio>

#include "ui/interface.h"
#include "ui/spoken.h"

namespace ph {

using namespace theme;

namespace {

const float2 kMiddle{720, 450};
constexpr Colour kBright = rgb(0xfffaf0);
constexpr float kFeedStays = 7;
constexpr float kClockWidth = 500;       // And the clock.
constexpr float kPropCardsWidth = 1290;  // How much room the cards need with the team list beside them.

const char* stage_name(Stage s) {
    switch (s) {
        case Stage::kHiding: return "Hiding";
        case Stage::kHunt: return "Hunt";
        case Stage::kFrenzy: return "Final Frenzy";
        case Stage::kRoundOver: return "Round over";
        case Stage::kMatchOver: return "Match over";
        case Stage::kWaiting: break;
    }
    return "Get ready";
}
float2 direction(float radians_right) { return {sin(radians_right), -cos(radians_right)}; }

// 1.7 or 2 times the size, a little too small, then right.
float slam(float age, float length, float from, float under) {
    const float t = age / length;
    if (t >= 1) return 1;
    return t < 0.7f ? mix(from, under, ease_out(t / 0.7f)) : mix(under, 1.f, ease_out((t - 0.7f) / 0.3f));
}

}  // namespace

// The one moment in a match when a Hunter has nothing to aim at, so the pointer is theirs.
bool Interface::hunters_wait() const { return hud_ && in_match_ && hud_->team == Team::kHunters && hud_->stage == Stage::kHiding && hud_->hunter.waiting_to_start; }

std::string Interface::player_name(const HudState& hud, const std::string& name, bool& you) const {
    you = false;
    for (const HudPlayer& p : hud.players)
        if (p.you && p.name == name) you = true;
    return you ? "You" : name;
}

// A short message with an icon. Returns its width.
float Interface::chip(float x, float y, std::string_view text, std::string_view icon, Colour fill, Colour label, Align align, float height) {
    Painter& p = ui_.paint;
    const TextStyle t = display(21, label);
    const float w = 17 + (icon.empty() ? 0 : 34) + p.measure(text, t) + 23;
    if (align == Align::kCentre) x -= w * 0.5f;
    if (align == Align::kRight) x -= w;
    p.box({x, y, w, height}, {.fill = fill, .radius = 16, .line = 3});
    if (!icon.empty()) p.icon(icon, {x + 17, y + (height - 24) * 0.5f, 24, 24}, label);
    p.text(text, x + 17 + (icon.empty() ? 0 : 34), y + (height - 24) * 0.5f, t);
    return w;
}

// --- Shared by both teams ---

// A line below your panel while you are not rested. It empties as you run, and turns yellow and beats until you have
// caught your breath.
void Interface::breath_line(const Rect& panel, const HudBreath& breath) {
    Painter& p = ui_.paint;
    const float shown = ui_.glide(Ui::id("breath"), breath.left < 0.999f || breath.winded ? 1 : 0, 0.15f, 0.5f);
    if (shown < 0.01f) return;
    p.push_opacity(shown);
    const Rect line{panel.x + 26, panel.y + panel.h + 7, panel.w - 34, 8};
    ui_.smoke({panel.x, line.y - 5, panel.w, 18}, 9, 0.55f);
    const float beat = breath.winded && !ui_.calm ? 0.65f + 0.35f * std::cos(float(std::fmod(ui_.now(), 0.8)) / 0.8f * 2 * kPi) : 1;
    const Colour c = breath.winded ? kSun.with(beat) : kPaper;
    p.icon("sprint", {panel.x + 7, line.y - 3, 14, 14}, c);
    p.fill(line, kPaper.with(0.22f), 4);
    if (breath.left > 0) p.fill({line.x, line.y, max(line.w * breath.left, 8.f), line.h}, c, 4);
    p.pop();
}

void Interface::clock(const HudState& hud) {
    Painter& p = ui_.paint;
    anchor(0, -1, kClockWidth);
    const bool frenzy = hud.stage == Stage::kFrenzy;
    const bool hunters = hud.team != Team::kProps;
    const int wins[2] = {hunters ? hud.my_wins : hud.their_wins, hunters ? hud.their_wins : hud.my_wins};
    const float wing = 71 + 21 * float(hud.wins_needed);
    for (int side = 0; side < 2; ++side) {
        const Rect r{side ? 786 : 654 - wing, 34, wing, 52};
        p.box(r, {.fill = team_colours(side == 0).deep, .corners = side ? float4(0, 18, 18, 0) : float4(18, 0, 0, 18)});
        p.icon(side ? "prop" : "hunter", {side ? r.right() - 44 : r.x + 14, 45, 30, 30}, kPaper);
        for (int i = 0; i < hud.wins_needed; ++i) {
            const float x = side ? r.right() - 72 - 21 * float(i) : r.x + 56 + 21 * float(i);
            p.box({x, 52, 16, 16}, {.fill = i < wins[side] ? kSun : kPaper.with(0.28f), .radius = 5, .line = 2});
        }
    }
    p.box({646, 24, 148, 72}, {.fill = mix(kPaper, kSun, ui_.glide(Ui::id("clock"), frenzy ? 1 : 0, 0.3f, 0.3f)), .radius = 22, .line = 3});
    // The last ten seconds of a stage beat once a second.
    const float left = hud.seconds_left, into = std::ceil(left) - left;
    const float beat = left > 0 && left <= 10 && !ui_.calm ? 0.1f * (1 - ease_out(into / 0.3f)) : 0;
    p.push_turn({720, 52}, 0, 1 + beat);
    p.digits(clock_text(left), 720, 33.3f, display(34).at(Align::kCentre));
    p.pop();
    p.text(stage_name(hud.stage), 720, 67.3f, body(14).at(Align::kCentre));

    if (hud.props_total > 0) {
        char text[24];
        std::snprintf(text, sizeof text, "%d hiding", hud.props_hiding);
        const TextStyle t = body(14, kPaper);
        const float words = p.measure(text, t), icons = 22 * float(hud.props_total) - 4, w = 10 + icons + 9 + words + 10;
        const Rect r{720 - w * 0.5f, 104, w, 26};
        ui_.smoke(r, 9, 0.5f);
        for (int i = 0; i < hud.props_total; ++i) {
            const Rect icon{r.x + 10 + 22 * float(i), 108, 18, 18};
            if (i < hud.props_hiding) p.icon("prop", icon, team_colours(false).quiet);
            else p.icon("close", icon, kPaper.with(0.32f));
        }
        p.text(text, r.x + 10 + icons + 9, 107.5f, t);
    }
    release();
}

void Interface::feed(const HudState& hud) {
    Painter& p = ui_.paint;
    anchor(1, -1);
    float y = 24;
    int shown = 0;
    // Long names stop short of the clock.
    const float widest = (whole().w * 0.5f - (137 + 21 * float(hud.wins_needed)) * scale_for(kClockWidth)) / scale_for(0) - 32 - 16;
    for (const HudFeedRow& f : hud.feed) {
        if (f.age > kFeedStays || shown == 4) break;
        const bool decoy = f.what == HudFeedRow::What::kPoppedDecoy;
        bool hunter_you = false, prop_you = false;
        std::string hunter = player_name(hud, f.hunter, hunter_you), prop = decoy ? "Decoy" : player_name(hud, f.prop, prop_you);
        const TextStyle a = body(15, hunter_you ? kSun : kPaper), b = body(15, prop_you ? kSun : kPaper);
        const PictureId picture = form_picture(f.form);
        const float others = 13 + 9 + 19 + 9 + (picture ? 9 + 30 + 6 : 13), room = widest - others;
        float wa = p.measure(hunter, a), wb = p.measure(prop, b);
        if (wa + wb > room) {  // The shorter one keeps all of its letters if it can.
            hunter = ui_.shortened(hunter, max(room - wb, room * 0.5f), a), wa = p.measure(hunter, a);
            prop = ui_.shortened(prop, room - wa, b), wb = p.measure(prop, b);
        }
        const float w = others + wa + wb;
        const float in = ease_out(f.age / kPanelIn), out = saturate((kFeedStays - f.age) / 0.4f);
        p.push_opacity(in * out * (shown == 2 ? 0.75f : shown == 3 ? 0.5f : 1.f));
        p.push({ui_.calm ? 0 : 24 * (1 - in), 0}, 1);
        const Rect r{1408 - w, y, w, 38};
        ui_.smoke(r, 12, 0.6f);
        float x = r.x + 13;
        x += p.text(hunter, x, y + 9, a) + 9;
        p.icon(f.what == HudFeedRow::What::kHitProp ? "loadout" : decoy ? "decoy" : "popped", {x, y + 9.5f, 19, 19}, kPaper);
        x += 28;
        x += p.text(prop, x, y + 9, b) + 9;
        if (picture) p.picture(picture, {x, y + 4, 30, 30});
        p.pop();
        p.pop();
        y += 45 * (ui_.calm ? 1 : in);
        ++shown;
    }
    release();
}

void Interface::team_list(const HudState& hud, bool above_health) {
    Painter& p = ui_.paint;
    anchor(-1, 1);
    int count = 0;
    for (const HudPlayer& m : hud.players) count += m.team == hud.team && !m.you;
    float y = 877 - 41 * float(count) - 104 * ui_.glide(Ui::id("team-list"), above_health ? 1 : 0, 0.3f);
    // Long names stop short of what is in the middle.
    const bool cards = hud.team == Team::kProps && hud.prop.choosing;
    const float widest = cards ? (whole().w * 0.5f - 462 * scale_for(kPropCardsWidth) - 6) / scale_for(0) - 32 : 310;
    for (const HudPlayer& m : hud.players) {
        if (m.team != hud.team || m.you) continue;
        const bool here = m.alive && m.connected;
        const TextStyle t = body(15, kPaper.with(here ? 1 : 0.84f));
        const std::string state = here ? "" : m.connected ? ", popped" : ", offline";
        float extras = 12 + (m.talking || m.muted ? 27 : 0) + (m.alive && m.form >= 0 ? 32 : 0);
        std::string words = m.name + state;
        const bool cross = !here && p.measure(words, t) > widest - 43 - extras;  // Says the same in less room, as the scoreboard does.
        if (cross) words = m.name, extras += 22;
        words = ui_.shortened(words, widest - 43 - extras, t);
        const float w = 43 + p.measure(words, t) + extras;
        ui_.smoke({32, y, w, 34}, 10, 0.62f);  // Names have to be readable on sunlit ground too.
        ui_.player_badge({32, y, 34, 34}, player_colour(m.colour).with(here ? 1 : 0.55f), m.team == Team::kProps, 2, 10);
        float x = 75 + p.text(words, 75, y + 7, t) + 9;
        if (cross) p.icon("close", {x - 1, y + 9, 16, 16}, t.colour), x += 22;
        if (m.talking || m.muted) p.icon(m.muted ? "muted" : "sound", {x, y + 8, 18, 18}, m.muted ? kPaper : kSun), x += 27;
        if (m.alive && m.form >= 0) p.picture(form_picture(m.form), {x, y + 3, 28, 28});
        y += 41;
    }
    release();
}

// --- The middle of the screen ---

void Interface::aim_point(float2 c, bool open, float spread_points, bool frenzy) {
    Painter& p = ui_.paint;
    const Crosshair& a = settings.crosshair;
    const Colour colour = kCrosshairColours[std::clamp(a.colour, 0, 4)];
    const float length = frenzy && a.length > 1 ? a.length - 1 : a.length, width = a.thickness;
    float gap = a.gap + (frenzy ? 3 : 0);
    if (a.moving && open) gap = max(gap, spread_points);
    const Rect bars[4] = {{c.x - width * 0.5f, c.y - gap - length, width, length}, {c.x - width * 0.5f, c.y + gap, width, length}, {c.x - gap - length, c.y - width * 0.5f, length, width}, {c.x + gap, c.y - width * 0.5f, length, width}};
    // All the edges first, so no edge covers a neighbour's bar.
    for (const bool edge : {true, false}) {
        if (edge && a.outline <= 0) continue;
        const float grow = edge ? a.outline : 0;
        if (length > 0)
            for (const Rect& b : bars) p.box(b.grown(grow), {.fill = edge ? kInk : colour, .radius = 1.5f + grow, .smooth = true});
        if (a.dot) p.box(around(c, width, width).grown(grow), {.fill = edge ? kInk : colour, .radius = 1.5f + grow, .smooth = true});
    }
}

void Interface::hit_mark(float2 c, const HudHitMark& mark) {
    const bool pop = mark.kind == HitKind::kPop;
    const float stays = pop ? 0.75f : 0.32f, goes = 0.18f;
    if (mark.age > stays + goes) return;
    Painter& p = ui_.paint;
    p.push_opacity(saturate((stays + goes - mark.age) / goes));
    p.push_turn(c, 0, 1.16f * (ui_.calm ? 1 : slam(mark.age, kHitMark, 1.7f, 0.88f)));
    struct Strokes {
        float from, to, ink, width;
        Colour colour;
    };
    static const Strokes kinds[4] = {{9, 15, 7, 3.2f, rgb(0xd9ccb4)}, {11, 23, 9.5f, 5, kSun}, {10, 28, 12.5f, 7, kBright}, {9, 24, 12, 6.5f, kBright}};
    const Strokes& l = kinds[size_t(mark.kind)];
    const Rect all = around(c, 100, 100);
    if (pop) p.icon("mark-burst", all, kInk, 2), p.icon("mark-burst", all, kHunter);
    if (mark.kind == HitKind::kDecoy) p.icon("mark-springs", all, kInk, 1.9f), p.icon("mark-springs", all, kSun);
    for (int i = 0; i < 4; ++i) {
        const float2 d = direction(radians(45 + 90 * float(i)));
        p.stroke(c + d * l.from, c + d * l.to, l.width, l.colour, (l.ink - l.width) * 0.5f);
    }
    if (mark.kind == HitKind::kProp) p.box(around(c, 12.5f, 12.5f), {.fill = kHunter, .radius = 6.25f, .line = 2.5f, .smooth = true});
    p.pop();
    p.pop();
}

void Interface::sound_mark(float2 c, float where, float nearness, float opacity, HudSound::What what, float radius) {
    if (opacity <= 0) return;
    Painter& p = ui_.paint;
    const float near = mix(0.72f, 1.f, saturate(nearness)), run = 26 * mix(0.85f, 1.f, saturate(nearness));
    p.push_opacity(opacity);
    p.arc(c, radius, 10 * near, where * 180 / kPi - run * 0.5f, run, kSun, 3.5f * near);
    const float2 at = c + direction(where) * (radius + 40);
    const float size = 46 * near;
    p.box(around(at, size, size), {.fill = kSun, .radius = size * 0.5f, .line = 3, .smooth = true});
    p.icon(what == HudSound::What::kWhistle ? "whistle" : what == HudSound::What::kSteps ? "sprint" : "ammo", around(at, size * 0.58f, size * 0.58f), kInk);
    p.pop();
}

void Interface::sound_marks(const HudState& hud, float2 c) {
    if (!settings.show_sounds) return;
    for (const HudSound& s : hud.sounds) {
        const float stays = s.what == HudSound::What::kWhistle ? 1.6f : 0.6f;
        sound_mark(c, s.direction, s.nearness, saturate(s.age / 0.08f) * saturate((stays + 0.4f - s.age) / 0.4f), s.what, 232);
    }
}

void Interface::frenzy_banner(const HudState& hud) {
    const float stays = 2.6f, goes = 0.35f, age = hud.stage_age;
    if (hud.stage != Stage::kFrenzy || age > stays + goes) return;
    Painter& p = ui_.paint;
    const float out = saturate((age - stays) / goes);
    anchor(0, -1, 700);
    p.push_opacity(saturate(age / 0.12f) * (1 - out));
    // It lands hard, then shrinks up into the clock.
    const float size = ui_.calm ? 1 : slam(age, kFrenzyBanner, 2, 0.95f) * mix(1.f, 0.25f, out * out);
    p.push({0, ui_.calm ? 0 : -150 * out * out}, 1);
    p.push_turn({720, 206}, 0, size);
    TextStyle t = display(92, kSun).at(Align::kCentre);
    t.outline = 7;
    t.drop = 8;
    p.text("Final Frenzy", 720, 153, t);
    p.pop();
    const float chips = ease_out((age - 0.45f) / 0.3f);
    if (chips > 0 && hud.team == Team::kHunters) {
        p.push_opacity(chips);
        const TextStyle words = display(21);
        const float a = p.measure("You run faster", words) + 74, b = p.measure("You reload faster", words) + 74, x = 720 - (a + 12 + b) * 0.5f;
        chip(x, 276, "You run faster", "sprint", kPaper, kInk, Align::kLeft);
        chip(x + a + 12, 276, "You reload faster", "ammo", kPaper, kInk, Align::kLeft);
        p.pop();
    } else if (chips > 0) {
        p.push_opacity(chips);
        chip(720, 276, "Hunters are faster now", "hunter", kPaper, kInk);
        p.pop();
    }
    p.pop();
    p.pop();
    release();
}

// --- Hunters ---

void Interface::hunter_waiting(const HudState& hud) {
    Painter& p = ui_.paint;
    clock(hud);

    anchor(0, -1, 700);
    p.text("Props are hiding", 720, 175, display(54).at(Align::kCentre));
    p.text("No peeking. You go in when the clock runs out.", 720, 241.7f, body(19).at(Align::kCentre));
    release();

    // A last chance to change the main weapon. With more of them than the screen is wide, the row scrolls.
    constexpr float kCard = 142, kStep = kCard + 10, kPeek = 40;
    const auto weapons = weapon_table();
    const std::vector<int>& options = weapons_for(WeaponSlot::kPrimary);
    const int count = int(options.size()) * weapon_copies;
    const float label = p.measure("Last chance to switch", body(16)), beside = 24 + label + 22 + 18, all = kStep * float(count) - 10;
    const float room = min(all, 1340 - beside), width = beside + room, most = all - room;
    anchor(0, 1, width + 2 * kMargin);
    const Rect bar{720 - width * 0.5f, 746, width, 110};
    ui_.paper(bar, 26);
    p.text("Last chance to switch", bar.x + 24, 787.2f, body(16));
    const Rect window{bar.x + 24 + label + 22 - 10, bar.y, room + 20, bar.h};
    const auto showing = [&](int card, float from) { return clamp(clamp(from, kStep * float(card) + kCard + kPeek - room, kStep * float(card) - kPeek), 0, most); };
    if (std::exchange(last_chance_held_, int(profile.loadout.weapon[0])) != profile.loadout.weapon[0])
        last_chance_to_ = showing(int(std::find(options.begin(), options.end(), profile.loadout.weapon[0]) - options.begin()), last_chance_to_);
    if (const float wheel = ui_.wheel(window, true); wheel != 0) last_chance_ = last_chance_to_ = last_chance_ - wheel;
    last_chance_to_ = clamp(last_chance_to_, 0, most), last_chance_ = clamp(last_chance_, 0, most);
    p.push_clip(window);
    for (int i = 0; i < count; ++i) {
        const int o = options[size_t(i) % options.size()], copy = i / int(options.size());
        const Rect r{window.x + 10 + kStep * float(i) - last_chance_, 760, kCard, 78};
        const bool on = profile.loadout.weapon[0] == o && copy == 0;
        const WidgetId id = Ui::id("last-weapon", o + copy * int(weapons.size()));
        const Press press = ui_.press(id, r);
        if (on) ui_.focus_first(id);
        const bool keyed = ui_.focus() == id && ui_.focus_moved_sideways();
        if (keyed) last_chance_to_ = showing(i, last_chance_to_);
        const float move = on ? press.raise * 0.8f : 0;
        if (on) ui_.button_face(r, press, {.kind = ButtonKind::kMain, .radius = 17, .lip = 4});
        else {
            ui_.focus_ring(r, 17, press.focus);
            p.fill(r, mix(kWell, kPaperHover, press.hover), 17);
        }
        const Cutout look = weapon_look(o, profile.finish[o]);
        p.picture(look.picture, fit(look, around({r.centre().x, 788 + move}, 108, 34)), 1, 0, look.part);
        const Colour name = on_paper(colour_of_look(profile.finish[o] < 0 ? "" : finish_table()[size_t(profile.finish[o])].id));
        p.text(weapons[size_t(o)].name, r.centre().x, 808 + move, body(14, on ? mix(name, kInk, 0.4f) : name).at(Align::kCentre));  // Darker on yellow.
        ui_.name(id, weapons[size_t(o)].name, category_words(weapons[size_t(o)].category).one), ui_.value(id, on ? "chosen" : "");
        if ((press.clicked || keyed) && !on) {
            profile.loadout.weapon[0] = last_chance_held_ = uint8_t(o);
            ask(Request::What::kLoadoutChanged, 1);
        }
    }
    p.pop();
    last_chance_ = ui_.calm ? last_chance_to_ : last_chance_ + (last_chance_to_ - last_chance_) * (1 - exp(-14 * ui_.seconds()));
    release();
}

// The aim point, and what your shots did.
void Interface::aiming(const HudHunter& h, bool frenzy) {
    Painter& p = ui_.paint;
    if (h.aim < 0.98f) {
        p.push_opacity(1 - h.aim);
        // The gap shows where shots can land: the spread angle as a distance on this screen.
        const float spread = tan(radians(h.spread_degrees)) / tan(radians(settings.field_of_view * 0.5f)) * kWidth * 0.5f;
        aim_point(kMiddle, true, spread, frenzy);
        p.pop();
    }
    for (const HudHitMark& m : h.hit_marks) hit_mark(kMiddle, m);
    for (const HudHitMark& m : h.hit_marks) {
        if (m.damage <= 0 || m.age > 0.8f) continue;
        TextStyle t = display(34, kBright);
        t.outline = 3;
        p.push_opacity(saturate((0.8f - m.age) / 0.3f));
        p.text(std::to_string(m.damage), 786, 384 - (ui_.calm ? 0 : 26 * ease_out(m.age / 0.8f)), t);
        p.pop();
    }
}

// A flash covers everything, the aim point included.
void Interface::blinding(const HudHunter& h) {
    if (h.blinded > 0) ui_.paint.fill(whole(), (settings.soften_flashes ? rgb(0x8b8782) : rgb(0xfffdf6)).with(saturate(h.blinded)));
}

// One round upright for single shots, three for full auto. The others stay faint, so that the place of the mark is known.
void Interface::mode_mark(const Rect& r, bool full_auto) {
    const float wide = 5, gap = (r.w - 3 * wide) / 2, tip = r.h * 0.4f;
    for (int i = 0; i < 3; ++i) {
        const float x = r.x + (wide + gap) * float(i);
        const Colour c = kPaper.with(full_auto || i == 0 ? 1.f : 0.28f);
        ui_.paint.box({x, r.y, wide, tip}, {.fill = c, .corners = float4(wide / 2, wide / 2, 0, 0)});
        ui_.paint.fill({x, r.y + tip + 1.5f, wide, r.h - tip - 1.5f}, c, 1);
    }
}

// A few words above the ammunition, with the key for `action` if there is one.
void Interface::prompt(Action action, const char* words) {
    Painter& p = ui_.paint;
    const bool controller = ui_.device() == Device::kController;
    const KeyPair keys = action == Action::kCount ? KeyPair() : settings.bindings[size_t(action)];
    const Key key = controller ? keys.pad : keys.keyboard;
    const char* label = label_of(key, ui_.brand);
    const TextStyle t = body(15, kPaper);
    const float chip_w = key == Key::kNone ? 0 : ui_.key_chip_width(label) + 9, all = 10 + chip_w + p.measure(words, t) + 12;
    const Rect r{720 - all * 0.5f, 746, all, 42};
    ui_.smoke(r, 16, 0.55f);
    float x = r.x + 10;
    if (key != Key::kNone) ui_.key_chip(x, 753, label, controller), x += 9;
    else x += 1;
    p.text(words, x, 756.9f, t);
}

// Whoever takes out a weapon with a skin sees its name for a moment, in the colour of its rarity.
void Interface::weapon_name(const HudWeapon& held, float y) {
    constexpr double kShown = 2.6;
    if (held.weapon != named_.weapon || held.finish != named_.finish) named_ = {held.weapon, held.finish, ui_.now()};
    const int finish = find_finish(held.finish);
    const float age = float(ui_.now() - named_.since), shown = saturate(min(age / 0.15f, (float(kShown) - age) / 0.3f));
    if (held.weapon < 0 || finish < 0 || shown <= 0) return;
    Painter& p = ui_.paint;
    const Finish& f = finish_table()[size_t(finish)];
    const std::string_view weapon = weapon_table()[size_t(held.weapon)].name;
    const TextStyle what = body(16, kPaper), skin = display(21, on_scene(colour_of_look(f.id)));
    const float first = p.measure(weapon, what), all = 16 + first + 10 + p.measure(f.name, skin) + 16;
    const Rect r{720 - all * 0.5f, y, all, 42};
    p.push_opacity(shown);
    ui_.smoke(r, 16, 0.62f);
    p.text(weapon, r.x + 16, r.y + (r.h - p.line_height(what)) * 0.5f, what);
    p.text(f.name, r.x + 16 + first + 10, r.y + (r.h - p.line_height(skin)) * 0.5f, skin);
    p.pop();
}

void Interface::hunter_hud(const HudState& hud) {
    Painter& p = ui_.paint;
    const HudHunter& h = hud.hunter;
    const bool frenzy = hud.stage == Stage::kFrenzy;
    // Looking a weapon over clears the screen. Only its name stays.
    const float inspect = ui_.glide(Ui::id("inspect"), h.inspecting ? 1 : 0, kPanelIn, kPanelOut);
    const auto weapons = weapon_table();
    const HudWeapon& held = h.slots[size_t(std::clamp(h.held, 0, 2))];

    if (frenzy) p.glow(whole(), 150, 30, rgb(0xffaa3c).with(0.5f * saturate(hud.stage_age / 0.6f)));
    p.push_opacity(1 - inspect);
    sound_marks(hud, kMiddle);
    aiming(h, frenzy);
    clock(hud);
    feed(hud);
    team_list(hud);
    frenzy_banner(hud);

    bool whistling = false;
    for (const HudSound& s : hud.sounds) whistling = whistling || (s.what == HudSound::What::kWhistle && s.age < 2);
    const float listen = ui_.glide(Ui::id("listen"), whistling ? 1 : 0, 0.2f, 0.3f);
    if (listen > 0.01f && !(frenzy && hud.stage_age < 3)) {
        anchor(0, -1);
        p.push_opacity(listen);
        chip(720, 150, "Whistles. Listen.", "sound", kPaper, kInk);
        p.pop();
        release();
    }

    anchor(0, 1, 460);
    ui_.smoke({500, 800, 440, 68}, 22, 0.62f);
    breath_line({500, 800, 440, 68}, h.breath);
    bool prompted = false;
    if (held.magazine > 0) {
        const bool low = held.loaded * 10 <= held.magazine * 3;
        const Colour c = low ? kSun : kPaper;
        const float gap = held.magazine > 45 ? 2 : 3, tick = (408 - gap * float(held.magazine - 1)) / float(held.magazine);
        const float filled = h.reloading ? h.reload_done * float(held.magazine) : 0;
        for (int i = 0; i < held.magazine; ++i) {
            const bool there = i < held.loaded, coming = !there && float(i) < filled;
            p.fill({516 + (tick + gap) * float(i), 809, tick, 6}, there ? c : coming ? kSun.with(0.7f) : kPaper.with(0.24f), 3);
        }
        char text[12];
        std::snprintf(text, sizeof text, "%d", held.loaded);
        const float w = p.digits(text, 518, 817, display(40, h.reloading ? c.with(0.5f) : c).at(Align::kLeft));
        std::snprintf(text, sizeof text, "/ %d", held.magazine);
        p.text(text, 518 + w + 7, 836, display(19, kPaper));
        if (h.selector) mode_mark({629, 832, 23, 17}, h.full_auto);
        // What to press when it runs low, and for a moment what the trigger does, when that is new.
        if (h.selector != mode_.selector || h.full_auto != mode_.full_auto || held.weapon != mode_.weapon) mode_ = {h.selector, h.full_auto, held.weapon, ui_.now()};
        const float told = h.selector && !h.reloading ? saturate(float(kModeShown - (ui_.now() - mode_.since)) / 0.25f) : 0;
        prompted = told > 0 || h.reloading || (low && held.loaded < held.magazine);
        if (told > 0) p.push_opacity(told), prompt(Action::kFireMode, h.full_auto ? "Full auto" : "Single shots"), p.pop();
        else if (h.reloading) prompt(Action::kCount, "Reloading");
        else if (prompted) prompt(Action::kReload, "Reload");
    } else if (held.weapon >= 0) {
        ui_.text_within(weapons[size_t(held.weapon)].name, 518, 820, 136, display(24, on_scene(colour_of_look(find_finish(held.finish) < 0 ? "" : held.finish))));
    }
    weapon_name(held, prompted ? 698 : 746);
    for (int i = 0; i < 3; ++i) {
        const HudWeapon& w = h.slots[size_t(i)];
        const Rect r{664 + 90 * float(i), 820, 84, 40};
        const bool on = i == h.held;
        p.box(r, {.fill = on ? kPaper.with(0.22f) : kInk.with(0.35f), .radius = 12, .line = on ? 2.f : 0.f, .line_colour = kPaper});
        if (w.weapon >= 0) p.silhouette(weapon_picture(w.weapon), fit(weapon_picture(w.weapon), around({r.x + 49, 840}, 56, 27)), kPaper.with(on ? 1.f : 0.62f));
        p.text(std::to_string(i + 1), r.x + 8, 832, body(14, kPaper, Font::kBodyBlack));
    }
    release();
    p.pop();

    if (inspect > 0.01f && held.weapon >= 0) {
        anchor(0, 1);
        p.push_opacity(inspect);
        const int finish = find_finish(held.finish);
        const std::string name = finish >= 0 ? finish_table()[size_t(finish)].name : weapons[size_t(held.weapon)].name;
        const std::string more = finish >= 0 ? std::string(weapons[size_t(held.weapon)].name) + ", " + condition_name(held.wear) : weapons[size_t(held.weapon)].kind;
        const float a = p.measure(name, display(28)), b = p.measure(more, body(17)), w = 24 + a + 18 + 2 + 18 + b + 24, x = 720 - w * 0.5f;
        ui_.smoke({x, 782.6f, w, 57.4f}, 22, 0.55f);
        p.text(name, x + 24, 794.6f, display(28, on_scene(colour_of_look(finish >= 0 ? finish_table()[size_t(finish)].id : ""))));
        p.fill({x + 24 + a + 18, 797.3f, 2, 28}, kPaper.with(0.3f));
        p.text(more, x + 24 + a + 38, 798.8f, body(17, kPaper));
        p.pop();
        release();
    }
    blinding(h);
}

// --- Props ---

void Interface::prop_choosing(const HudState& hud) {
    Painter& p = ui_.paint;
    const auto forms = form_table();
    const float in = saturate(hud.stage_age / 0.45f);
    anchor(0, -1);
    TextStyle t = display(46, kPaper).at(Align::kCentre);
    t.outline = 4;
    p.push_opacity(ease_out(in));
    p.text("What will you be?", 720, 153, t);
    p.pop();
    release();

    const bool pad = ui_.device() == Device::kController;
    anchor(0, 1, kPropCardsWidth);  // The cards, and the team list beside them.
    for (int i = 0; i < 4; ++i) {
        const int form = hud.prop.offered[size_t(i)];
        if (form < 0 || form >= int(forms.size())) continue;
        const Form& f = forms[size_t(form)];
        const bool on = hud.prop.form == form;
        const float lift = ui_.glide(Ui::id("form-card", i), on ? 1 : 0, 0.22f, 0.16f, true), late = saturate((hud.stage_age - 0.06f * float(i)) / 0.3f);
        p.push_opacity(ease_out(late));
        const Rect r{257 + 236 * float(i), 570 - 10 * lift + (ui_.calm ? 0 : 60 * (1 - spring_out(late))), 218, 238};
        if (on) p.box(r, {.fill = kSun, .radius = 26, .line = 3, .lip = 6, .top = 3, .bottom = 4});
        else p.box(r, {.fill = kPaper, .radius = 26, .shadow = {12, 28, kInk.with(0.3f)}});
        if (const PictureId picture = form_picture(form)) p.picture(picture, {r.x + 50, r.y + 17, 118, 118});
        else p.icon("prop", {r.x + 62, r.y + 29, 94, 94}, kInk.with(0.75f));
        const TextStyle name = display(23).at(Align::kCentre);
        p.text(form_name(form), r.centre().x, r.y + 154.5f, name);
        const TextStyle small = body(15);
        const std::string health = std::to_string(f.health);
        const char *size = tier_name(f.tier), *speed = tier_speed_name(f.tier);
        const float a = p.measure(size, small), b = p.measure(health, small), c = p.measure(speed, small);
        float x = r.centre().x - (a + 12 + 22 + b + 12 + c) * 0.5f;
        const float y = r.y + 201;
        p.text(size, x, y, small), x += a + 12;
        p.icon("health", {x, y + 1.5f, 17, 17}, on ? kInk : kHunter), x += 22;
        p.text(health, x, y, small), x += b + 12;
        p.text(speed, x, y, small);
        if (pad) {
            static const char* const arrows[] = {"←", "↑", "→", "↓"};
            float cx = r.x + 14;
            ui_.key_chip(cx, r.y + 14, arrows[i], true);
        }
        p.pop();
    }
    ui_.hints(720, 842, {{"1 2 3 4", "← ↑ → ↓", "Choose"}, {label_of(settings.bindings[size_t(Action::kCopy)].keyboard), label_of(settings.bindings[size_t(Action::kCopy)].pad), "Copy something you point at"},
                        {label_of(settings.bindings[size_t(Action::kLock)].keyboard), label_of(settings.bindings[size_t(Action::kLock)].pad), "Lock in place"}},
              Align::kCentre);
    release();
}

void Interface::prop_hud(const HudState& hud) {
    Painter& p = ui_.paint;
    const HudProp& me = hud.prop;
    const auto forms = form_table();
    const bool frenzy = hud.stage == Stage::kFrenzy;

    if (frenzy) p.glow(whole(), 150, 30, rgb(0xffaa3c).with(0.35f * saturate(hud.stage_age / 0.6f)));
    if (me.hurt_age < 0.9f) {
        const float hurt = 1 - ease_out(max(me.hurt_age - 0.1f, 0.f) / 0.8f);
        p.glow(whole(), 110, 10, kHunter.with(0.55f * hurt));
        p.push_opacity(hurt);
        p.arc(kMiddle, 290, 14, me.hurt_from * 180 / kPi - 15, 30, kHunter, 4);
        p.pop();
    }
    sound_marks(hud, kMiddle);
    if (!me.locked && !me.choosing) {  // Just enough to point at something to copy.
        const float ready = ui_.glide(Ui::id("can-copy"), me.pointing_at >= 0 ? 1 : 0, 0.12f);
        const float size = 5 + 4 * ready;
        p.box(around(kMiddle, size + 4, size + 4), {.fill = mix(kPaper, kSun, ready), .radius = size, .line = 2, .smooth = true});
    }
    clock(hud);
    feed(hud);
    team_list(hud, !me.choosing);
    frenzy_banner(hud);
    if (me.choosing) return prop_choosing(hud);

    // One message at a time, most urgent first.
    anchor(0, -1);
    if (!(frenzy && hud.stage_age < 3)) {
        if (me.hunters_dazzled > 0) chip(720, 156, me.hunters_dazzled == 1 ? "A Hunter is dazzled. Run!" : "Hunters are dazzled. Run!", "flash", kSun, kInk);
        else if (me.room_denied) chip(720, 150, "No room to change here", "change", kPaper, kInk);
        else if (me.locked) chip(720, 150, "Locked", "lock", team_colours(false).bright, team_colours(false).on_bright);
    }
    release();

    // A small Prop stands low in the middle of the picture, so everything here keeps to the two corners.
    anchor(-1, 1);
    // What you are, and how much you can take.
    if (me.form != last_form_) last_form_ = me.form, form_age_ = 0;
    form_age_ += ui_.seconds();
    const Rect panel{32, 778, 326, 92};
    ui_.smoke(panel, 26, 0.62f);
    breath_line(panel, me.breath);
    const float change = form_age_ / kChangeForm;
    const float grow = ui_.calm || change >= 1 ? 1 : change < 0.55f ? mix(0.85f, 1.12f, ease_out(change / 0.55f)) : mix(1.12f, 1.f, ease_out((change - 0.55f) / 0.45f));
    const Rect portrait = around({79, 824}, 74 * grow, 74 * grow);
    if (const PictureId picture = form_picture(me.form)) p.picture(picture, portrait);
    else p.icon("prop", portrait.grown(-9), kPaper);
    const char* tier = me.form >= 0 && me.form < int(forms.size()) ? tier_name(forms[size_t(me.form)].tier) : "";
    const float tier_w = p.measure(tier, body(14));
    ui_.text_within(form_name(me.form), 130, 795.6f, 208 - tier_w - 10, display(21, kPaper));
    p.text(tier, 338, 800.6f, body(14, kPaper).at(Align::kRight));
    const float full = float(max(me.max_health, 1)), part = saturate(float(me.health) / full);
    const bool low = part < 0.4f;
    const std::string number = std::to_string(std::max(me.health, 0));
    const float bar_w = 208 - Painter::digits_width(number, 22) - 10;
    const Rect bar{130, 832.4f, bar_w, 16};
    p.box(bar.grown(2.5f), {.radius = 10.5f, .line = 2.5f});
    p.fill(bar, kPaper.with(0.2f), 8);
    const float behind = ui_.glide(Ui::id("health-behind"), part, 0.2f, 0.7f);  // The part just lost shrinks away.
    if (behind > part) p.fill({bar.x, bar.y, max(bar.w * behind, 16.f), 16}, kPaper, 8);
    if (part > 0) p.box({bar.x, bar.y, max(bar.w * part, 16.f), 16}, {.fill = low ? kHunter : kProp, .radius = 8, .top = 4, .top_colour = kWhite.with(0.3f)});
    p.digits(number, 338, 827.4f, display(22, low ? kSun : kPaper).at(Align::kRight));

    release();

    // The whistle.
    anchor(1, 1);
    const float2 ring{1062, 804};
    if (me.whistling) {
        const float t = float(std::fmod(ui_.now(), 0.9));
        if (ui_.calm) {
            p.arc(ring, 79.5f, 5, 0, 360, kSun.with(0.8f));
        } else {
            for (const float start : {0.f, kWhistleRingDelay}) {
                const float k = std::fmod(t - start + 0.9f, 0.9f) / kWhistleRing;
                p.arc(ring, 66 + 40 * ease_out(k), 5 - 2 * k, 0, 360, kSun.with(0.9f * (1 - k)));
            }
        }
        p.box(around(ring, 132, 132), {.fill = kSun, .radius = 66});
        p.arc(ring, 57, 9, 0, 360, kHunter, 2.5f);
        p.icon("whistle", {ring.x - 16.5f, 776.5f, 33, 33}, kInk);
        p.text("Whistling", ring.x, 809.5f, display(19).at(Align::kCentre));
    } else {
        p.box(around(ring, 132, 132), {.fill = kInk.with(ui_.solid ? 1.f : 0.66f), .radius = 66, .line = 1.5f, .line_colour = kPaper.with(0.16f), .shadow = {8, 24, kInk.with(0.22f)}, .behind = ui_.solid ? 0.f : 16.f});
        p.arc(ring, 57, 10, 0, 360, kPaper.with(0.2f));
        const bool due = me.whistle_in >= 0, soon = due && me.whistle_in <= 5;
        p.icon("whistle", {ring.x - 16.5f, due ? 764.f : 787.f, 33, 33}, due ? kPaper : kPaper.with(0.5f));
        if (due) {
            const float left = saturate(me.whistle_in / max(me.whistle_every, 1.f));
            if (left > 0.004f) p.arc(ring, 57, 9, 0, 360 * left, soon ? kSun : kQuiet, 2.5f);
            const float into = std::ceil(me.whistle_in) - me.whistle_in, beat = soon && !ui_.calm ? 0.14f * (1 - ease_out(into / 0.3f)) : 0;
            p.push_turn({ring.x, 821}, 0, 1 + beat);
            p.digits(std::to_string(int(std::ceil(me.whistle_in))), ring.x, 795, display(45, soon ? kSun : kPaper).at(Align::kCentre));
            p.pop();
        }
    }

    // What you can still do.
    struct Charge {
        const char *label, *icon;
        Action action;
        int left, most;
    };
    const Charge charges[] = {{"Change", "change", Action::kChangeForm, me.form_changes, me.max_form_changes}, {"Decoy", "decoy", Action::kDecoy, me.decoys, me.max_decoys}, {"Flash", "flash", Action::kFlash, me.flashes, me.max_flashes}};
    const bool pad = ui_.device() == Device::kController;
    for (int i = 0; i < 3; ++i) {
        const Charge& c = charges[i];
        const Rect r{1162 + 90 * float(i), 752.5f, 66, 66};
        p.push_opacity(c.left > 0 ? 1 : 0.7f);
        ui_.smoke(r, 21, 0.62f);
        // Using one makes its button jump.
        const float used = ui_.glide(Ui::id("charge", i), float(c.left), 0.25f, 0.25f) - float(c.left);
        const float jump = ui_.calm ? 0 : saturate(used) * 0.25f;
        p.icon(c.icon, around(r.centre(), 36 * (1 + jump), 36 * (1 + jump)), kPaper);
        const KeyPair& k = settings.bindings[size_t(c.action)];
        float x = r.x - 7;
        ui_.key_chip(x, r.y - 7, label_of(pad ? k.pad : k.keyboard, ui_.brand), pad, 26, 13);
        x = r.centre().x - (18 * float(c.most) - 4) * 0.5f;
        for (int n = 0; n < c.most; ++n, x += 18) p.box({x, 825.5f, 14, 9}, {.fill = n < c.left ? kSun : kPaper.with(0.3f), .radius = 4, .line = 2});
        TextStyle t = body(14, kPaper).at(Align::kCentre);
        t.shadow = {1, 3, kInk.with(0.75f)};
        p.text(c.label, r.centre().x, 838.5f, t);
        p.pop();
    }

    // Keys that matter right now. The rings of a whistle need the room.
    if (me.whistling) return release();
    std::vector<Hint> keys;
    auto hint = [&](Action a, std::string_view does) { keys.push_back({label_of(settings.bindings[size_t(a)].keyboard), label_of(settings.bindings[size_t(a)].pad, ui_.brand), does}); };
    const std::string turn = std::string(label_of(settings.bindings[size_t(Action::kTurnLeft)].keyboard)) + " " + label_of(settings.bindings[size_t(Action::kTurnRight)].keyboard);
    const std::string copy = std::string("Copy ") + (me.pointing_at >= 0 ? form_with_article(me.pointing_at) : "");
    if (me.locked) {
        keys.push_back({"Mouse", "Right stick", "Look around"});
        keys.push_back({turn, "← →", "Turn"});
        hint(Action::kLock, "Unlock");
    } else {
        if (me.pointing_at >= 0 && me.form_changes > 0) hint(Action::kCopy, copy);
        hint(Action::kLock, "Lock in place");
    }
    key_strip(678, keys);
    release();
}

// Keys in the lower right corner, on a strip of their own.
void Interface::key_strip(float y, const std::vector<Hint>& keys) {
    const bool pad = ui_.device() == Device::kController;
    float width = 24 - 26;
    for (const Hint& h : keys) width += ui_.key_chip_width(pad ? h.pad : h.keys) + 9 + ui_.paint.measure(h.does, Ui::on_scene(15)) + 26;
    ui_.smoke({1408 - width, y, width, 44}, 16, 0.5f);
    ui_.hints(1396, y + 8, keys, Align::kRight);
}

void Interface::prop_popped(const HudState& hud) {
    Painter& p = ui_.paint;
    clock(hud);
    feed(hud);
    team_list(hud);
    const HudPopped& me = hud.popped;

    anchor(0, -1, 1000);
    bool by_you = false;
    const std::string line = player_name(hud, me.by, by_you) + " found you as " + form_with_article(me.form);
    const std::string stats[3][2] = {{clock_text(std::floor(me.seconds_hidden)), "Hidden for"}, {std::to_string(me.decoys_shot), "Decoys shot"}, {std::to_string(me.shots_missed), "Bullets dodged"}};
    const TextStyle number = display(30), small = body(14, kMute);
    const float words = max(p.measure("You got popped", display(34)), p.measure(line, body(17)));
    float w = 18 + 96 + 22 + words + 22 + 2 + 22;
    float widths[3];
    for (int i = 0; i < 3; ++i) widths[i] = max(p.measure(stats[i][0], number), p.measure(stats[i][1], small)), w += widths[i] + (i < 2 ? 24 : 28);
    const float x0 = 720 - w * 0.5f;
    ui_.paper({x0, 150, w, 128});
    if (const PictureId picture = form_picture(me.form)) p.picture(picture, {x0 + 18, 166, 96, 96});
    else p.icon("prop", {x0 + 28, 176, 76, 76}, kInk.with(0.75f));
    float x = x0 + 136;
    p.text("You got popped", x, 180.7f, display(34));
    p.text(line, x, 221.4f, body(17));
    x += words + 22;
    p.fill({x, 183, 2, 62}, kLine);
    x += 24;
    for (int i = 0; i < 3; ++i) {
        p.text(stats[i][0], x, 186.8f, number);
        p.text(stats[i][1], x, 219.3f, small);
        x += widths[i] + 24;
    }
    release();

    const HudPlayer* watched = nullptr;
    int hiding = 0;
    for (const HudPlayer& m : hud.players) {
        if (m.name == hud.watching && !m.you) watched = &m;
        hiding += m.team == Team::kProps && m.alive && !m.you;
    }
    if (!watched) return;
    anchor(1, 1);  // In the corner, because the Prop being watched stands in the middle.
    const float name_w = max(p.measure(watched->name, display(24)), p.measure("Watching", body(14)));
    const PictureId picture = form_picture(watched->form);
    const float bar_w = 18 + 52 + 18 + name_w + (picture ? 18 + 58 : 0) + 18;
    const Rect bar{1408 - bar_w, 792, bar_w, 78};
    ui_.smoke(bar, 26, 0.62f);
    x = bar.x + 18;
    ui_.player_badge({x, 805, 52, 52}, player_colour(watched->colour), true, 3, 16);
    x += 70;
    p.text("Watching", x, 808, body(14, kPaper));
    p.text(watched->name, x, 826.8f, display(24, kPaper));
    x += name_w + 18;
    if (picture) p.picture(picture, {x, 802, 58, 58});
    // Session listens to the same two while you follow a teammate. With one left there is nobody to go to.
    if (hiding > 1) {
        const KeyPair &back = settings.bindings[size_t(Action::kAim)], &on = settings.bindings[size_t(Action::kFire)];
        key_strip(738, {{label_of(back.keyboard), label_of(back.pad, ui_.brand), "Previous"}, {label_of(on.keyboard), label_of(on.pad, ui_.brand), "Next"}});
    }
    release();
}

// --- All of it ---

void Interface::match(const HudState& hud) {
    Painter& p = ui_.paint;
    const bool over = !hud.replay.on && (hud.stage == Stage::kRoundOver || hud.stage == Stage::kMatchOver);
    watch_weapon_levels(hud);
    if (over && hud.stage == Stage::kMatchOver && hud.results_age >= 0) return match_over(hud);
    if (ui_.pressed(Key::kEscape) || ui_.pressed(Key::kPadMenu)) return ui_.cue(Cue::kOpen), show(Screen::kPause);
    if (over) {
        if (hud.stage == Stage::kMatchOver) match_over(hud);
        else round_over(hud);
        // Between the score and what comes next.
        anchor(0, 0);
        weapon_sign(hud.stage == Stage::kRoundOver && hud.results_age > 0.6f ? 562.f : -1.f);
        return release();
    }

    const float open = ui_.glide(Ui::id("scores"), scores_ ? 1 : 0, 0.12f, 0.1f);
    if (open < 0.99f) {
        p.push_opacity(1 - open);
        if (!hunters_wait() && !hud.replay.on) {
            // A little shade along the top and bottom keeps small text readable over bright walls.
            const Rect all = whole();
            const float choosing = ui_.glide(Ui::id("choosing"), hud.team == Team::kProps && hud.prop.choosing ? 1 : 0, 0.3f);
            const float low = mix(0.7f, 0.45f, choosing);
            p.box({all.x, all.y, all.w, all.h * 0.18f}, {.fill = kInk.with(0.22f), .fill_low = kInk.with(0), .smooth = true});
            p.box({all.x, all.y + all.h * low, all.w, all.h * (1 - low)}, {.fill = kInk.with(0), .fill_low = kInk.with(mix(0.32f, 0.55f, choosing)), .smooth = true});
        }
        if (hud.replay.on) {
            replay(hud);
        } else if (hud.team == Team::kProps) {
            if (hud.alive) prop_hud(hud);
            else prop_popped(hud);
        } else if (hud.hunter.waiting_to_start) {
            hunter_waiting(hud);
        } else {
            hunter_hud(hud);
        }
        // Below the clock, where nothing else is while Props are being looked for.
        const bool room = !hud.replay.on && (hud.stage == Stage::kHunt || (hud.stage == Stage::kFrenzy && hud.stage_age > 3));
        anchor(0, -1);
        weapon_sign(room ? 146.f : -1.f);
        release();
        p.pop();
    }
    if (open > 0.01f) {
        p.push_opacity(open);
        scores(hud);
        p.pop();
    }
    if (hud.reconnecting) {
        anchor(0, -1);
        const TextStyle t = display(21);
        const float w = p.measure("Finding the server again", t) + 74, x = 720 - w * 0.5f;
        p.box({x, 210, w, 46}, {.fill = kPaper, .radius = 16, .line = 3});
        ui_.spinner({x + 29, 233}, 9, 4, 18);
        p.text("Finding the server again", x + 51, 221, t);
        release();
    }
}

}  // namespace ph
