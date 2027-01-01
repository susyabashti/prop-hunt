// The pages of Settings.
#include <algorithm>
#include <cstdio>

#include "ui/interface.h"
#include "ui/spoken.h"

namespace ph {

using namespace theme;

// --- Rows ---

void Interface::row(float x, float y, float width, std::string_view label, std::string_view note, bool line, float height, float beside) {
    const float middle = y + (height - 2) * 0.5f, room = width - beside;
    ui_.text_within(label, x, middle - (note.empty() ? 12.2f : 22.1f), room, body(18));
    if (!note.empty()) ui_.text_within(note, x, middle + 2.2f, room, body(14, kMute, Font::kBody));
    if (line) ui_.rule(x, y + height - 2, width);
}

void Interface::toggle_row(float x, float y, float width, std::string_view label, std::string_view note, bool& value, bool line) {
    row(x, y, width, label, note, line, 78, 72 + 16);
    value = ui_.toggle(Ui::id(label), x + width - 72, y + 18, value);
    ui_.name(Ui::id(label), label, note);
}

void Interface::slider_row(float x, float y, float width, std::string_view label, std::string_view note, float& value, float low, float high, float step, float track, const char* format, float shown,
                           bool line, float height) {
    row(x, y, width, label, note, line, height, 74 + track + 15 + 4);
    const float middle = y + (height - 2) * 0.5f;
    value = ui_.slider(Ui::id(label), {x + width - 74 - track, middle - 7, track, 14}, value, low, high, step);
    char text[24];
    std::snprintf(text, sizeof text, format, double(value * shown));
    ui_.paint.text(text, x + width, middle - 11, display(20).at(Align::kRight));
    ui_.name(Ui::id(label), label, note), ui_.value(Ui::id(label), text);
}

int Interface::choice_row(float x, float y, float width, std::string_view label, std::string_view note, const std::vector<std::string_view>& options, int value, bool line, float text, float height) {
    // The words keep their size as long as the choices can move closer together.
    constexpr float kApart = 16;
    const float words = max(ui_.paint.measure(label, body(18)), ui_.paint.measure(note, body(14, kMute, Font::kBody))), room = width - words - kApart;
    row(x, y, width, label, note, line, height, ui_.choice_width(options, text, room) + kApart);
    const int now = ui_.choice(Ui::id(label), x + width, y + (height - 2) * 0.5f - 24, 48, options, value, text, Align::kRight, room);
    ui_.name(Ui::id(label), label, note);
    return now;
}

void Interface::list_button(WidgetId id, Rect r, std::string_view label, const std::vector<std::string>& options, int& value) {
    Painter& p = ui_.paint;
    const Press press = ui_.press(id, r);
    ui_.button_face(r, press, {.radius = 14, .lip = 3});
    const float y = r.y + press.raise * 0.6f;
    ui_.text_within(options[size_t(std::clamp(value, 0, int(options.size()) - 1))], r.x + 21, y + 13, r.w - 64, body(16));
    p.icon("arrow-down", {r.right() - 35, y + 15, 18, 18}, kInk);
    ui_.name(id, label), ui_.value(id, options[size_t(std::clamp(value, 0, int(options.size()) - 1))]), ui_.kind(id, "list");
    if (press.clicked) {
        list_ = {id, r, options, &value, 0};
        speak(count_of(int(options.size()), "choice", "choices") + ". Move up or down", true);
    }
}

void Interface::key_row(float y, std::string_view label, std::initializer_list<Action> actions, std::string_view keyboard, std::string_view pad, bool line) {
    Painter& p = ui_.paint;
    const float height = 51;
    ui_.text_within(label, 326, y + 12, 250, body(17));
    if (line) ui_.rule(326, y + height - 2, 600);
    const float top = y + 9.5f;
    float x = 586;
    if (!keyboard.empty()) ui_.key_chip(x, top, keyboard, false, 30, 15);
    float px = 776;
    if (!pad.empty()) ui_.key_chip(px, top, pad, true, 30, 15);
    constexpr float kGap = 6;
    const auto says = [&](Action a, bool controller) {
        const Key key = controller ? settings.bindings[size_t(a)].pad : settings.bindings[size_t(a)].keyboard;
        return waiting_ == a && waiting_second_ == controller ? "Press a key" : key == Key::kNone ? "Not set" : label_of(key, ui_.brand);
    };
    // Several keys with long names get smaller letters, so that they stay in their column.
    const auto letters = [&](bool controller) {
        for (float size = 15;; size -= 0.5f) {
            float all = -kGap;
            for (Action a : actions) all += ui_.key_chip_width(says(a, controller), 30, size) + kGap;
            if (all <= (controller ? 150 : 180) || size <= 8) return size;
        }
    };
    const float sizes[2] = {letters(false), letters(true)};
    for (Action a : actions) {
        const KeyPair& k = settings.bindings[size_t(a)];
        for (const bool controller : {false, true}) {
            if (controller && !pad.empty()) continue;  // A stick, which has only this one use.
            const Key key = controller ? k.pad : k.keyboard;
            const bool waiting = waiting_ == a && waiting_second_ == controller;
            const char* text = says(a, controller);
            const float size = sizes[controller];
            float& at = controller ? px : x;
            const Rect r{at, top, ui_.key_chip_width(text, 30, size), 30};
            const WidgetId id = Ui::id(controller ? "pad-key" : "key", int(a));
            const Press press = fixed(a) ? Press{} : ui_.press(id, {r.x - kGap * 0.5f, y + 2, r.w + kGap, height - 4});
            ui_.focus_ring(r, 8, press.focus);
            if (waiting || key == Key::kNone) {
                p.box(r, {.fill = waiting ? kSun : kWell, .radius = 8, .line = 2});
                const TextStyle t = body(size, kInk, Font::kBodyBlack).at(Align::kCentre);
                p.text(text, r.centre().x, top + (30 - p.line_height(t)) * 0.5f, t);
                at += r.w;
            } else {
                p.push({0, ui_.calm ? 0 : max(press.raise, 0.f) * 0.4f}, 1);
                ui_.key_chip(at, top, text, controller, 30, size);
                p.pop();
                if (press.hover > 0.01f) p.fill(r, (controller ? kPaper : kSun).with(0.35f * press.hover), 8);
            }
            if (ui_.wants_words(id)) {
                ui_.name(id, std::string(actions.size() > 1 ? name_of(a) : label) + (controller ? ", on a controller" : ""));
                ui_.value(id, waiting ? "Press the new key now, or Escape to keep the old one" : spoken_key(text));
            }
            at += kGap;
            if (press.clicked) waiting_ = a, waiting_second_ = controller;
        }
    }
}

// --- Pages ---

void Interface::graphics_page() {
    Painter& p = ui_.paint;
    Settings& s = settings;
    ui_.paper({296, 128, 660, 660});
    const std::string note = "Automatic suits your " + menu_.computer;
    s.quality = choice_row(326, 142, 600, "Quality", note, {"Automatic", "Balanced", "High", "Ultra"}, s.quality);
    row(326, 220, 600, "Frame rate", {});
    list_button(Ui::id("frame-rate"), {706, 234, 220, 48}, "Frame rate", {"Match display, " + std::to_string(menu_.displays_hz), "60", "90", "120"}, s.frame_rate);
    static constexpr const char* kUpscaling[] = {"Always draws every pixel", "Fewer pixels, only when it gets busy", "Always fewer pixels, then sharpened"};
    s.upscaling = choice_row(326, 298, 600, "Upscaling", kUpscaling[s.upscaling], {"Off", "Quality", "Speed"}, s.upscaling);
    const std::string cannot = "Your " + menu_.computer + " cannot make them";
    toggle_row(326, 376, 600, "In-between frames", menu_.can_make_frames ? "Smoother motion, slightly slower aim" : cannot, s.frames_between);
    toggle_row(326, 454, 600, "HDR", menu_.display_is_bright ? "Brighter sun and glints on displays that support it" : "This display cannot go brighter than white", s.hdr);
    slider_row(326, 532, 600, "Field of view", {}, s.field_of_view, 80, 110, 1, 230, "%.0f°");
    toggle_row(326, 610, 600, "Motion blur", {}, s.motion_blur);
    slider_row(326, 688, 600, "Camera shake", {}, s.camera_shake, 0, 1, 0.05f, 230, "%.0f%%", 100, false);

    p.box({980, 128, 420, 420}, {.radius = 28, .line = 4, .shadow = {24, 60, kInk.with(0.3f)}});
    if (menu_.frames_a_second > 0) {
        char text[16];
        std::snprintf(text, sizeof text, "%d", menu_.frames_a_second);
        const float digits = Painter::digits_width(text, 22), words = p.measure("frames a second", body(14, kPaper));
        ui_.smoke({1000, 148, 16 + digits + 8 + words + 16, 40}, 13, 0.62f);
        p.digits(text, 1016, 155, display(22, kPaper).at(Align::kLeft));
        p.text("frames a second", 1016 + digits + 8, 157.6f, body(14, kPaper));
    }
    constexpr std::string_view tuned = "Automatic holds a steady frame rate first, then adds shadow, shape and texture detail with whatever power is left.";
    const TextStyle small = body(16, kInk, Font::kBody);
    ui_.paper({980, 568, 420, 77.2f + 21.6f * float(p.lines(tuned, 368, small).size())});
    p.text("Tuned for your " + menu_.computer, 1006, 589, display(24));
    p.paragraph(tuned, 1006, 622.2f, 368, 21.6f, small);
}

void Interface::controls_page() {
    Painter& p = ui_.paint;
    Settings& s = settings;
    ui_.paper({296, 128, 660, 660});
    controls_tab_ = ui_.choice(Ui::id("controls-tab"), 326, 155, 50, {"As a Prop", "As a Hunter", "Menus"}, controls_tab_, 16);
    ui_.name(Ui::id("controls-tab"), "Keys");
    p.text("Action", 326, 225.6f, body(14, kMute));
    p.text("Keyboard and mouse", 586, 225.6f, body(14, kMute));
    p.text("Controller", 776, 225.6f, body(14, kMute));
    ui_.rule(326, 254, 600);
    float y = 256;
    auto next = [&](std::string_view label, std::initializer_list<Action> actions, std::string_view keyboard = {}, std::string_view pad = {}, bool line = true) {
        key_row(y, label, actions, keyboard, pad, line);
        y += 51;
    };
    using A = Action;
    if (controls_tab_ == 0) {
        next("Lock in place", {A::kLock});
        next("Look around while locked", {}, "Mouse", "Right stick");
        next("Copy the prop you point at", {A::kCopy});
        next("Change to a random prop", {A::kChangeForm});
        next("Drop a decoy", {A::kDecoy});
        next("Flash", {A::kFlash});
        next("Jump", {A::kJump});
        next("Turn on the spot", {A::kTurnLeft, A::kTurnRight});
        next("Talk to your team", {A::kTalk}, {}, {}, false);
    } else if (controls_tab_ == 1) {
        next("Fire, single or full auto", {A::kFire, A::kFireMode});
        next("Aim", {A::kAim});
        next("Reload", {A::kReload});
        next("Look at your weapon", {A::kInspect});
        next("Primary, sidearm, melee", {A::kPrimary, A::kSidearm, A::kMelee});
        next("Next weapon", {A::kNextWeapon});
        next("Jump", {A::kJump});
        next("Run, crouch and slide", {A::kSprint, A::kSlide});
        next("Talk to your team", {A::kTalk}, {}, {}, false);
    } else {
        next("Walk", {A::kForward, A::kLeft, A::kBack, A::kRight}, {}, "Left stick");
        next("See the scores", {A::kScores});
        next("Pause", {A::kPause});
        next("Move in menus", {}, "↑ ↓ ← →", "Left stick");
        next("Select", {}, "Return", ui_.brand == PadBrand::kLetters ? "A" : "pad-cross");
        next("Go back", {}, "Esc", ui_.brand == PadBrand::kLetters ? "B" : "pad-circle");
        next("Switch page", {}, "Q E", ui_.brand == PadBrand::kLetters ? "LB RB" : "L1 R1", false);
    }
    p.icon("keyboard", {326, 734, 22, 22}, kMute);
    p.text(waiting_ != Action::kCount ? "Press the new key now, or Esc to keep the old one." : controls_tab_ == 1 ? "Click any key to change it. Press Run twice to keep running." : "Click any key to change it. Two actions can never share one.", 358, 734.9f, body(15, kMute));

    ui_.paper({980, 128, 420, 660});
    p.text("Aim", 1008, 163.9f, display(22));
    slider_row(1008, 194, 364, "Mouse speed", {}, s.tuning.mouse_speed, 1, 10, 0.1f, 150, "%.1f");
    // This label takes two lines beside its slider.
    ui_.rule(1008, 348, 364);
    p.text("Controller", 1008, 285.7f, body(18));
    p.text("speed", 1008, 310, body(18));
    s.tuning.stick_speed = ui_.slider(Ui::id("stick-speed"), {1148, 303, 150, 14}, s.tuning.stick_speed, 1, 10, 0.1f);
    char text[16];
    std::snprintf(text, sizeof text, "%.1f", double(s.tuning.stick_speed));
    p.text(text, 1372, 299, display(20).at(Align::kRight));
    ui_.name(Ui::id("stick-speed"), "Controller speed"), ui_.value(Ui::id("stick-speed"), text);
    slider_row(1008, 350, 364, "While aiming", {}, s.tuning.aim_speed, 0.2f, 1.5f, 0.05f, 150, "%.0f%%", 100);
    toggle_row(1008, 428, 364, "Flip up and down", {}, s.tuning.flip_vertical);
    p.text("Controller", 1008, 527.9f, display(22));
    toggle_row(1008, 558, 364, "Aim help", "Only on controllers", s.aim_help);
    slider_row(1008, 636, 364, "Vibration", {}, s.vibration, 0, 1, 0.05f, 150, "%.0f%%", 100, false);
}

void Interface::crosshair_page() {
    Painter& p = ui_.paint;
    Crosshair& c = settings.crosshair;
    ui_.paper({296, 128, 660, 660});
    c.moving = choice_row(326, 142, 600, "Style", "Moving opens up when you run or fire", {"Still", "Moving"}, c.moving ? 1 : 0, true, 16) == 1;
    row(326, 220, 600, "Color", {});
    static const char* const names[] = {"cream", "sun", "teal", "pink", "lime"};
    for (int i = 0; i < 5; ++i) {
        const Rect r{656 + 56 * float(i), 235, 46, 46};
        const Press press = ui_.press(Ui::id(names[i]), r);
        const bool on = c.colour == i;
        ui_.focus_ring(r, 15, press.focus);
        if (on) p.fill(r.grown(7), kInk, 22), p.fill(r.grown(4), kPaper, 19);
        p.box(r.moved(0, on ? 0 : press.raise * 0.5f), {.fill = kCrosshairColours[i], .radius = 15, .line = 3, .lip = on ? 0.f : 3.f});
        if (ui_.wants_words(Ui::id(names[i]))) ui_.name(Ui::id(names[i]), std::string("Color, ") + names[i]), ui_.value(Ui::id(names[i]), on ? "chosen" : "");
        if (press.clicked) c.colour = i;
    }
    slider_row(326, 298, 600, "Length", {}, c.length, 0, 20, 1, 210, "%.0f", 1, true, 62);
    slider_row(326, 360, 600, "Thickness", {}, c.thickness, 1, 8, 1, 210, "%.0f", 1, true, 62);
    slider_row(326, 422, 600, "Gap", {}, c.gap, 0, 20, 1, 210, "%.0f", 1, true, 62);
    slider_row(326, 484, 600, "Outline", {}, c.outline, 0, 3, 0.5f, 210, "%g", 1, true, 62);
    row(326, 546, 600, "Center dot", {}, true, 72);
    c.dot = ui_.toggle(Ui::id("Center dot"), 854, 561, c.dot);
    ui_.name(Ui::id("Center dot"), "Center dot");
    const ButtonStyle small{.text = 18, .radius = 15, .lip = 4};
    const auto shape = [&](std::string_view id, std::string_view says) { ui_.name(Ui::id(id), says); };
    if (ui_.button(Ui::id("classic"), {326, 640, 192, 52}, "Classic", small)) c = {.moving = true, .colour = c.colour};
    shape("classic", "Classic crosshair");
    if (ui_.button(Ui::id("dot"), {530, 640, 192, 52}, "Dot", small)) c = {.moving = false, .colour = c.colour, .length = 0, .thickness = 5, .gap = 0, .outline = 2, .dot = true};
    shape("dot", "Crosshair that is only a dot");
    if (ui_.button(Ui::id("wide"), {734, 640, 192, 52}, "Wide", small)) c = {.moving = true, .colour = c.colour, .length = 14, .thickness = 3, .gap = 14, .outline = 2, .dot = false};
    shape("wide", "Wide crosshair");

    p.box({980, 128, 420, 660}, {.radius = 28, .line = 4, .shadow = {24, 60, kInk.with(0.3f)}});
    aim_point({1190, 432}, false, 0, false);
    ui_.smoke({1000, 718.4f, 380, 49.6f}, 18, 0.62f);
    ui_.text_within("Shown at the size you will see in a match.", 1018, 731.4f, 344, body(16, kPaper));
}

void Interface::sound_page() {
    Painter& p = ui_.paint;
    Settings& s = settings;
    ui_.paper({296, 128, 660, 660});
    float y = 190;
    const auto volume = [&](std::string_view label, float& value, std::string_view spoken, std::string_view more = {}, bool line = true) {
        constexpr float kRow = 48;
        slider_row(326, y, 600, label, {}, value, 0, 1, 0.01f, 300, "%.0f%%", 100, line, kRow);
        ui_.name(Ui::id(label), spoken, more);
        y += kRow;
    };
    p.text("Volume", 326, 155, display(22));
    volume("Everything", s.volume, "Everything");
    volume("Whistles and steps", s.cues, "Whistles and steps", "The sounds you play by");
    volume("Weapons", s.weapons, "Weapons");
    volume("Voices", s.voices, "Voices", {}, false);
    p.text("Music", 326, 403, display(22));
    y = 438;
    volume("All music", s.music, "All music", "Dips by itself during whistles");
    volume("Main menu", s.music_in.menu, "Music, main menu");
    volume("Hiding", s.music_in.hiding, "Music, hiding");
    volume("Hunt and chase", s.music_in.hunt, "Music, hunt and chase");
    volume("Last 30 seconds", s.music_in.last_seconds, "Music, last 30 seconds");
    volume("Round won or lost", s.music_in.round_over, "Music, round won or lost");
    volume("Match won or lost", s.music_in.match_over, "Music, match won or lost", {}, false);

    ui_.paper({980, 128, 420, 660});
    p.text("Your microphone", 1008, 155, display(22));
    row(1008, 184, 364, "Team voice", {}, false);
    const std::string hold = std::string("Hold ") + label_of(s.bindings[size_t(Action::kTalk)].keyboard) + " to talk";
    list_button(Ui::id("team-voice"), {1162, 198, 210, 48}, "Team voice", {"Off", hold, "Always on"}, s.team_voice);
    p.text("Where sounds come from", 1008, 283, display(22));
    row(1008, 312, 364, "Playing through", {});
    list_button(Ui::id("speakers"), {1202, 326, 170, 48}, "Playing through", {"Headphones", "Speakers"}, s.speakers);
    toggle_row(1008, 390, 364, "3D sound", "Hear above and behind", s.spatial, false);
    const float2 you{1190, 582};
    p.fill({1008, 480, 364, 204}, kWell, 22);
    // Rings spread from the whistle while the test sound plays.
    for (const float r : {34.f, 61.f, 88.f}) p.arc(you, r, 3.1f, 0, 360, kLine);
    p.icon("hunter", around(you + float2(0, -1), 40, 40), kInk);
    const float2 whistle{1266, 531};
    for (int i = 0; i < 3; ++i) {
        const float2 at = you + (whistle - you) * (0.34f + 0.13f * float(i));
        p.fill(around(at, 5, 5), kInk, 2.5f);
    }
    p.box(around(whistle, 50, 50), {.fill = kSun, .radius = 25, .line = 3});
    p.icon("whistle", around(whistle, 28, 28), kInk);
    if (ui_.button(Ui::id("test-whistle"), {1008, 704, 364, 56}, "Play a test whistle", {.icon = "whistle", .text = 21})) ask(Request::What::kTestWhistle);
}

void Interface::accessibility_page() {
    Painter& p = ui_.paint;
    Settings& s = settings;
    ui_.paper({296, 128, 660, 660});
    s.text_size = choice_row(326, 142, 600, "Text size", "Menus and the match", {"Standard", "Large", "Largest"}, s.text_size);
    toggle_row(326, 220, 600, "Show sounds on screen", "Marks where whistles, steps and shots come from", s.show_sounds);
    s.team_colours = choice_row(326, 298, 600, "Team colors", {}, {"Orange and teal", "Yellow and blue", "Red and white"}, s.team_colours, true, 14);
    toggle_row(326, 376, 600, "Soften flashes", "Fades to gray instead of white", s.soften_flashes);
    toggle_row(326, 454, 600, "Reduce motion", "Calmer menus, no screen shake", s.reduce_motion);
    toggle_row(326, 532, 600, "Solid backgrounds", "No see-through panels in the match", s.solid_panels);
    s.tuning.press_once = choice_row(326, 610, 600, "Hold or press once", "For aim, lock and sprint", {"Hold", "Press once"}, s.tuning.press_once ? 1 : 0) == 1;
    toggle_row(326, 688, 600, "Read menus aloud", {}, s.read_aloud, false);

    p.box({980, 128, 420, 470}, {.radius = 28, .line = 4, .shadow = {24, 60, kInk.with(0.3f)}});
    if (s.show_sounds) sound_mark({1190, 363}, radians(41), 1, 1, HudSound::What::kWhistle, 108);
    ui_.paper({980, 618, 420, 113.4f});
    p.text(s.show_sounds ? "Whistle, up and to the right" : "Sounds stay unmarked", 1006, 637, display(23));
    p.paragraph("Anyone can turn this on, so it is fair for everyone in the match.", 1006, 667.1f, 368, 21.6f, body(16, kInk, Font::kBody));
}

// --- The screen around them ---

void Interface::settings_screen() {
    Painter& p = ui_.paint;
    // Choosing a new key takes every press until it is done.
    if (waiting_ != Action::kCount && !ui_.asleep) {
        for (const Key k : ui_.take_presses()) {
            if (k == Key::kEscape || k == Key::kPadMenu) {
                waiting_ = Action::kCount;
                break;
            }
            if (is_pad(k) != waiting_second_) continue;
            const Action lost = rebind(settings.bindings, waiting_, k);
            if (lost != Action::kCount) notify(std::string(name_of(lost)) + " needs a new key now");
            waiting_ = Action::kCount;
            break;
        }
    }
    const bool leave = header("Settings");
    if (page_ != SettingsPage::kCredits && ui_.link(Ui::id("reset"), {1230, 42, 180, 44}, "Reset this page", "", kPaper, true)) {
        const Settings fresh;
        speak("This page is as it was at first");
        switch (page_) {
            case SettingsPage::kGraphics:
                settings.quality = fresh.quality, settings.frame_rate = fresh.frame_rate, settings.upscaling = fresh.upscaling, settings.frames_between = fresh.frames_between, settings.hdr = fresh.hdr;
                settings.field_of_view = fresh.field_of_view, settings.motion_blur = fresh.motion_blur, settings.camera_shake = fresh.camera_shake;
                break;
            case SettingsPage::kControls: {
                const bool once = settings.tuning.press_once;  // On the Accessibility page.
                settings.bindings = fresh.bindings, settings.tuning = fresh.tuning, settings.aim_help = fresh.aim_help, settings.vibration = fresh.vibration;
                settings.tuning.press_once = once;
                break;
            }
            case SettingsPage::kCrosshair: settings.crosshair = fresh.crosshair; break;
            case SettingsPage::kSound:
                settings.volume = fresh.volume, settings.cues = fresh.cues, settings.weapons = fresh.weapons, settings.music = fresh.music, settings.voices = fresh.voices, settings.music_in = fresh.music_in;
                settings.team_voice = fresh.team_voice, settings.speakers = fresh.speakers, settings.spatial = fresh.spatial;
                break;
            case SettingsPage::kAccessibility:
                settings.text_size = fresh.text_size, settings.show_sounds = fresh.show_sounds, settings.team_colours = fresh.team_colours, settings.soften_flashes = fresh.soften_flashes;
                settings.reduce_motion = fresh.reduce_motion, settings.solid_panels = fresh.solid_panels, settings.read_aloud = fresh.read_aloud, settings.tuning.press_once = fresh.tuning.press_once;
                break;
            case SettingsPage::kCredits:
            case SettingsPage::kCount: break;
        }
    }

    static const std::pair<const char*, const char*> tabs[] = {{"graphics", "Graphics"}, {"keyboard", "Controls"}, {"loadout", "Crosshair"}, {"sound", "Sound"}, {"accessibility", "Accessibility"}, {"credits", "Credits"}};
    int page = int(page_);
    for (int i = 0; i < int(SettingsPage::kCount); ++i) {
        const Rect r{40, 128 + 70 * float(i), 232, 60};
        const bool on = i == page;
        const WidgetId id = Ui::id("settings-tab", i);
        const Press press = ui_.press(id, r);
        if (on) ui_.focus_first(id);
        const float move = on ? press.raise * 0.8f : 0;
        if (on) ui_.button_face(r, press, {.kind = ButtonKind::kMain, .lip = 4});
        else {
            ui_.focus_ring(r, 18, press.focus);
            ui_.smoke(r, 18, 0.5f);
            if (press.hover > 0.01f) p.fill(r, kPaper.with(0.14f * press.hover), 18);
        }
        const Colour c = on ? kInk : kPaper;
        p.icon(tabs[i].first, {r.x + 21, r.y + 18 + move, 24, 24}, c);
        p.text(tabs[i].second, r.x + 59, r.y + 17.5f + move, display(22, c));
        if (ui_.wants_words(id)) ui_.name(id, tabs[i].second), ui_.value(id, (on ? "open, " : "") + place_of(i, int(SettingsPage::kCount)));
        if (press.clicked) page = i;
    }
    if (waiting_ == Action::kCount && !list_.id) {
        const int pages = int(SettingsPage::kCount);
        if (ui_.pressed(Key::kE) || ui_.pressed(Key::kPadR1)) page = (page + 1) % pages;
        if (ui_.pressed(Key::kQ) || ui_.pressed(Key::kPadL1)) page = (page + pages - 1) % pages;
    }

    switch (page_) {
        case SettingsPage::kGraphics: graphics_page(); break;
        case SettingsPage::kControls: controls_page(); break;
        case SettingsPage::kCrosshair: crosshair_page(); break;
        case SettingsPage::kSound: sound_page(); break;
        case SettingsPage::kAccessibility: accessibility_page(); break;
        case SettingsPage::kCredits: credits_page(); break;
        case SettingsPage::kCount: break;
    }
    if (page_ != SettingsPage::kCredits) ui_.hints(40, 842, {{"↑ ↓", "↑ ↓", "Move"}, {"← →", "← →", "Change"}, {"Q E", "L1 R1", "Switch page"}, {"Esc", "pad-circle", "Save and go back"}});

    if (list_.id && !ui_.asleep) {
        ui_.raise_layer();
        list_.opened += ui_.seconds();
        const float in = ease_out(list_.opened / 0.16f), row_h = 46;
        float wide = max(list_.at.w, 170.f);  // With room for the check.
        for (const std::string& o : list_.options) wide = max(wide, p.measure(o, body(16)) + 6 + 15 + 10 + 29 + 6);
        const Rect all{list_.at.right() - wide, list_.at.bottom() + 8, wide, row_h * float(list_.options.size()) + 12};
        const bool outside = ui_.press(Ui::id("list-outside"), whole(), false).clicked;
        p.push_opacity(in);
        p.push({0, ui_.calm ? 0 : -8 * (1 - in)}, 1);
        p.box(all, {.fill = kPaper, .radius = 16, .line = 3, .lip = 3, .shadow = {14, 30, kInk.with(0.3f)}});
        bool done = ui_.back();
        ui_.focus_first(Ui::id("list", *list_.value));
        for (int i = 0; i < int(list_.options.size()); ++i) {
            const Rect r{all.x + 6, all.y + 6 + row_h * float(i), all.w - 12, row_h};
            const Press press = ui_.press(Ui::id("list", i), r);
            const bool on = *list_.value == i;
            if (press.hover > 0.01f || press.focused) p.fill(r, kSun.with(press.focused ? 1.f : press.hover), 11);
            p.text(list_.options[size_t(i)], r.x + 15, r.y + 12, body(16));
            if (on) p.icon("check", {r.right() - 29, r.y + 14, 18, 18}, kInk);
            if (const WidgetId id = Ui::id("list", i); ui_.wants_words(id)) ui_.name(id, list_.options[size_t(i)]), ui_.value(id, (on ? "chosen, " : "") + place_of(i, int(list_.options.size())));
            if (press.clicked) *list_.value = i, done = true;
        }
        p.pop();
        p.pop();
        ui_.lower_layer();
        if (done || outside) {
            ui_.set_focus(list_.id);
            list_ = {};
        }
    }

    if (page != int(page_)) {
        ui_.cue(Cue::kTab);
        page_ = SettingsPage(page);
        if (!ui_.focus() && !ui_.wants_words(Ui::id("settings-tab", page))) speak(tabs[page].second, true);
        waiting_ = Action::kCount;
        list_ = {};
        ui_.set_focus(Ui::id("settings-tab", page));
        ask(Request::What::kSettingsChanged);
    }
    if (leave) {
        ask(Request::What::kSettingsChanged);
        back();
    }
}

}  // namespace ph
