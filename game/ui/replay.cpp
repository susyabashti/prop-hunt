// What is on screen while a replay is on: whose eyes these are, who was caught, and when the catch comes.
#include <algorithm>

#include "ui/interface.h"

namespace ph {

using namespace theme;

namespace {

constexpr float kBand = 92;  // The dark bands above and below the picture.

}  // namespace

void Interface::replay(const HudState& hud) {
    Painter& p = ui_.paint;
    const HudReplay& r = hud.replay;
    const Rect all = whole();
    const float grow = scale_for(0), band = kBand * grow;
    const float in = ui_.calm ? 1 : ease_out(r.age / 0.35f), under = band * (1 - in);
    bool hunter_you = false, prop_you = false;
    const std::string hunter = player_name(hud, r.hunter, hunter_you), prop = player_name(hud, r.prop, prop_you);

    aiming(r.eyes, false);
    blinding(r.eyes);
    p.fill({all.x, all.y - under, all.w, band}, kInk);
    p.fill({all.x, all.bottom() - band + under, all.w, band}, kInk);

    // A line along the lower band fills up as it goes. The Prop's icon marks where it was caught.
    const float line = all.bottom() - band + under, catch_at = all.x + all.w * r.caught_at;
    p.fill({all.x, line - 3, all.w, 6}, rgb(0x5a463a));
    p.fill({all.x, line - 3, all.w * r.shown, 6}, kSun);
    const float since = (r.shown - r.caught_at) / max(1 - r.caught_at, 0.01f);
    const float jump = r.caught && !ui_.calm ? 1 + 0.35f * (1 - ease_out(since / 0.35f)) : 1;
    const Rect mark = around({catch_at, line}, 44 * grow * jump, 44 * grow * jump);
    p.box(mark, {.fill = r.caught ? kSun : kInk, .radius = 15 * grow * jump, .line = 3, .line_colour = r.caught ? kInk : rgb(0x8a7565)});
    p.icon("popped", mark.grown(-9 * grow * jump), r.caught ? kInk : kPaper);

    // Above: what this is, and who was caught.
    const float2 slide{0, -under / grow};
    anchor(-1, -1);
    p.push(slide, 1);
    const std::string_view tag = r.last_catch ? "Last catch" : "Replay";
    const TextStyle tag_text = display(24);
    const Rect label{32, 23, 18 + 24 + 10 + p.measure(tag, tag_text) + 20, 46};
    p.fill(label, kSun, 16);
    p.icon(r.last_catch ? "find" : "play", {label.x + 18, label.y + 11, 24, 24}, kInk);
    p.text(tag, label.x + 52, label.y + 10, tag_text);
    p.pop();
    release();
    anchor(0, -1);
    p.push(slide, 1);
    const std::string by = r.last_catch ? hunter + " found " + (prop_you ? "you" : prop) : "How " + hunter + " found you";
    const std::string as = std::string("as ") + form_with_article(r.form);
    const PictureId picture = form_picture(r.form);
    const TextStyle strong = display(32, kPaper), light = display(32, kQuiet);
    const float room = min(all.w / grow - 2 * (label.right() + 28), 860.f);
    float a = p.measure(by, strong), b = p.measure(as, light);
    const float extra = 10 + (picture ? 14 + 60 : 0);
    // Long names go first when there is no room for everything.
    const float fits = min((room - extra) / (a + b), 1.f);
    const TextStyle one = display(32 * fits, kPaper), two = display(32 * fits, kQuiet);
    a = p.measure(by, one), b = p.measure(as, two);
    float x = 720 - (a + b + extra) * 0.5f;
    const float y = 46 - 16 * fits;
    p.text(by, x, y, one);
    p.text(as, x + a + 10, y, two);
    if (picture) p.picture(picture, {x + a + 10 + b + 14, 16, 60, 60});
    p.pop();
    release();

    // Below: the Hunter and the weapon in their hands.
    const float2 rise{0, under / grow};
    anchor(-1, 1);
    p.push(rise, 1);
    ui_.player_badge({32, 829, 50, 50}, player_colour(r.hunter_colour), false, 3, 16);
    const std::string eyes = hunter_you ? "Your own eyes" : hunter;
    p.text(hunter_you ? "Seen through" : "Through the eyes of", 96, 831, body(14, rgb(0xd8c4a8)));
    p.text(eyes, 96, 849.8f, display(24, kPaper));
    x = 96 + max(p.measure(eyes, display(24)), p.measure(hunter_you ? "Seen through" : "Through the eyes of", body(14))) + 28;
    const HudWeapon& held = r.eyes.slots[size_t(std::clamp(r.eyes.held, 0, kWeaponSlots - 1))];
    if (held.weapon >= 0) {
        p.fill({x, 834, 2, 40}, kPaper.with(0.22f));
        x += 28;
        const Rect gun = fit(weapon_picture(held.weapon), {x, 829, 116, 50});
        p.silhouette(weapon_picture(held.weapon), {x, gun.y, gun.w, gun.h}, kPaper);
        x += gun.w + 20;
        const int finish = find_finish(held.finish);
        const Colour name = on_scene(colour_of_look(finish >= 0 ? finish_table()[size_t(finish)].id : ""));
        p.text(weapon_table()[size_t(held.weapon)].name, x, finish >= 0 ? 831 : 842, display(22, name));
        if (finish >= 0) p.text(finish_table()[size_t(finish)].name, x, 857, body(14, name));
    }
    p.pop();
    release();
    anchor(1, 1);
    p.push(rise, 1);
    const KeyPair& skip = settings.bindings[size_t(Action::kJump)];
    ui_.hints(1408, 839, {{label_of(skip.keyboard), label_of(skip.pad, ui_.brand), "Skip"}}, Align::kRight);
    p.pop();
    release();
}

}  // namespace ph
