// The parts every screen is built from: buttons, sliders, choices, key hints, and how the pointer,
// keyboard and controller move between them.
//
// Screens are drawn from scratch every frame. A widget is a function call that draws itself and says
// whether it was just used. What must last from frame to frame, such as how far a button is pressed
// in, is kept here under the widget's id.
#pragma once
#include <algorithm>
#include <string>
#include <string_view>
#include <unordered_map>
#include <utility>
#include <vector>

#include "input/controls.h"
#include "ui/draw.h"

namespace ph {

using WidgetId = uint32_t;

float ease_out(float t);     // Quick start, soft landing.
float spring_out(float t);   // The same, going 10% too far on the way.

// What a widget needs to know to draw itself.
struct Press {
    float hover = 0, down = 0, focus = 0;  // 0 to 1. `down` passes 0 a little on the way back up.
    bool clicked = false, focused = false;
    int step = 0;            // Left (-1) or right (1) was pressed while it had the focus.
    float raise = 0;         // How far to move it down (up when negative), in points.
};

// What the player just did, for its sound. When several happen at once, the last in this list is the one
// to hear.
enum class Cue : uint8_t { kNone, kHover, kMessage, kSlide, kXp, kLastXp = kXp + 11, kPress, kTab, kOff, kOn, kOpen, kClose, kBack, kLevel, kPop, kWeaponLevel, kLevelUp, kJump, kPeek, kDisguise, kDecoy, kWhistle, kLastWhistle = kWhistle + 5 };  // Twelve notes, each higher than the last, while XP are counted. Six whistles, as in PropPart::kLaugh.

enum class ButtonKind : uint8_t { kMain, kSecond };

struct ButtonStyle {
    ButtonKind kind = ButtonKind::kSecond;
    std::string_view icon;
    float text = 24, radius = 18, lip = 5, icon_size = 0;   // Icon size 0 follows the text.
    bool enabled = true;
    bool gloss = true;
    float gap = 12;
};

struct Hint {
    std::string_view keys, pad;   // What the chip says on a keyboard and on a controller. Empty hides the hint there.
    std::string_view does;
};

class Ui {
public:
    explicit Ui(const Atlas& atlas) : paint(atlas) {}

    Painter paint;

    // --- Every frame ---
    void handle(const InputEvent& e);
    void begin(float seconds, float2 pixels);
    void end();
    float seconds() const { return seconds_; }
    double now() const { return now_; }

    bool calm = false;            // Reduced motion: things fade but do not move.
    bool solid = false;           // No see-through panels.
    bool rows_only = false;       // Of the keys, only up, down and those that select move the focus or press it. The match has the others.
    PadBrand brand = PadBrand::kPlayStation;

    // --- Ids. Widgets in a loop get their index mixed in. ---
    static WidgetId id(std::string_view name, int index = 0);

    // --- Input ---
    Device device() const { return device_; }
    bool pressed(Key k) const;                        // Went down since the last frame.
    bool held(Key k) const;                           // Is down.
    bool back() const { return pressed(Key::kEscape) || pressed(Key::kPadRight); }
    float2 pointer() const { return pointer_; }       // In pixels.
    bool pointer_in(Rect r) const;                    // Of the current points.
    float2 drag(WidgetId w, Rect r);                  // Movement while a drag that began in `r` lasts, plus the right stick.
    bool dragging(WidgetId w) const { return dragging_ == w; }
    float wheel(Rect r, bool sideways = false);       // Scrolling while the pointer is in `r`, in points. A list that runs sideways takes both directions.
    std::vector<Key> take_presses();                  // Every key pressed since the last frame, for choosing a new key.

    // --- Focus ---
    void focus_first(WidgetId w);                     // Where the keyboard starts on this screen.
    void main_action(WidgetId w) { if (!asleep) main_ = w; }       // Return and the top controller button press this one, whatever has the focus.
    WidgetId focus() const { return show_focus_ ? focus_ : 0; }
    bool focus_moved_sideways() const { return sideways_ && !asleep; }  // Since the last frame, with keys or a stick.
    void set_focus(WidgetId w) { focus_ = w; }
    void lead_to(WidgetId w) { focus_ = w, show_focus_ = by_hand_ = true; }  // And shows it, as a key does.
    void forget_focus() { focus_ = first_ = main_ = 0; }
    void raise_layer() { ++layer_, paint.lie_over(); }  // Widgets from here on take all input, as an open list does.
    void lower_layer() { --layer_; }
    bool asleep = false;                              // Widgets draw but do not react. For a screen that is leaving.

    void cue(Cue c) { cue_ = std::max(cue_, c); }
    Cue take_cue() { return std::exchange(cue_, Cue::kNone); }  // Since it was last asked.

    // --- Reading aloud ---
    // Each widget says what it is called and how it is set, for the one that has the focus or the pointer on it. Most
    // know enough by themselves. The others get their words from the screen, right after they are drawn.
    struct Words {
        std::string name;         // "Field of view"
        std::string value;        // "90°". Said alone when only this has changed.
        std::string_view kind;    // "slider"
        std::string more;         // Said last: the small text below the name, or what a card shows.
    };
    bool reads = false;                               // Somebody listens.
    bool wants_words(WidgetId w) const;               // Whether this one's words will be heard. Ask before making long ones.
    void name(WidgetId w, std::string_view name, std::string_view more = {});
    void value(WidgetId w, std::string_view value, std::string_view more = {});
    void kind(WidgetId w, std::string_view kind);
    std::string take_words();                         // What there is to say now, once. Empty if nothing changed.
    bool by_hand() const { return by_hand_; }         // The player moved or pressed something since a screen opened or the last words were taken.
    void forget_words() { words_ = seen_ = said_ = {}, words_of_ = seen_of_ = said_of_ = 0, by_hand_ = false; }  // Another screen opens.
    bool wants_hints = false;                         // Have hints() also write them down here, for one frame.
    std::string hint_words;

    // --- Building blocks ---
    Press press(WidgetId w, Rect r, bool stop = true, bool enabled = true, bool steps = false);
    float glide(WidgetId w, float target, float up, float down = -1, bool spring = false);  // Follows `target` over so many seconds.
    void focus_ring(Rect r, float radius, float amount);

    // --- Surfaces ---
    void paper(Rect r, float radius = 28);
    void smoke(Rect r, float radius, float opacity, float4 corners = float4(-1));
    void rule(float x, float y, float width) { paint.fill({x, y, width, 2}, theme::kLine); }

    // --- Widgets ---
    bool button(WidgetId w, Rect r, std::string_view label, const ButtonStyle& style = {});
    void button_face(Rect r, const Press& p, const ButtonStyle& style);   // Only the shape. Contents go at p.raise.
    bool icon_button(WidgetId w, Rect r, std::string_view icon, std::string_view name);
    bool link(WidgetId w, Rect r, std::string_view label, std::string_view icon, Colour c, bool shade);  // Text without a box.
    // A row of choices in a tray. Returns the chosen one. To stay within `room` they move closer together, and then their
    // letters get smaller.
    int choice(WidgetId w, float x, float y, float height, const std::vector<std::string_view>& labels, int chosen, float text = 15, Align align = Align::kLeft, float room = 1e6f);
    float choice_width(const std::vector<std::string_view>& labels, float text, float room = 1e6f) const { return tray_for(labels, text, room).width; }
    bool toggle(WidgetId w, float x, float y, bool on);                   // 72 x 40.
    float slider(WidgetId w, Rect track, float value, float low, float high, float step);
    // Whether this player is heard. The button is small, so a press counts anywhere within `reach` around its middle.
    bool mute_button(WidgetId w, Rect r, float2 reach, float icon, bool muted);
    void key_chip(float& x, float y, std::string_view label, bool pad, float size = 28, float text = 14);
    float key_chip_width(std::string_view label, float size = 28, float text = 14) const;
    void hints(float x, float y, const std::vector<Hint>& hints, Align align = Align::kLeft);
    void player_badge(Rect r, Colour c, bool prop, float line, float radius);
    void spinner(float2 centre, float radius, float width, float dash);

    // --- Text styles ---
    static TextStyle on_scene(float size, Colour c = theme::kPaper, Font f = Font::kBodyBold);  // Small text over the world.
    static TextStyle title(float size, Colour c = theme::kPaper);
    // Shrinks a line until it fits, down to 13 points, then cuts it short. Returns the width.
    float text_within(std::string_view s, float x, float y, float width, TextStyle style);
    // The same style, as small as it has to be for `s` to fit, but no smaller than `least` points as the player sees it.
    TextStyle fitted(std::string_view s, float width, TextStyle style, float least = 13) const;
    // Two lines at most. Smaller letters where the largest text size would need a third.
    void two_lines(std::string_view s, float x, float y, float width, float line_step, TextStyle style);
    std::string shortened(std::string_view s, float width, const TextStyle& style) const;  // Ends in … if it had to be cut.
    void dashed_box(Rect r, float radius, float width, float dash, Colour c);

private:
    struct Motion {
        float from = 0, to = 0, value = 0, age = 0, length = 0;
        bool spring = false;
        double seen = 0;
    };
    struct Stop {
        WidgetId id;
        float2 lo, hi;         // In pixels.
        int layer;
        bool stop, steps;
        float4 clip;
    };
    struct Tray {
        float text, beside, width;                 // The size of the letters, the room on each side of a label, and all of it.
    };
    Tray tray_for(const std::vector<std::string_view>& labels, float text, float room) const;
    const Stop* under(float2 p) const;
    void move_focus(int dx, int dy);
    void step_focus(int by);
    void activate(WidgetId w);
    int top_layer() const;

    std::unordered_map<WidgetId, Motion> motion_;
    std::vector<Stop> stops_, building_;
    std::vector<WidgetId> clicked_;
    std::vector<std::pair<WidgetId, int>> stepped_;
    std::vector<Key> keys_, down_;
    std::unordered_map<WidgetId, double> tapped_;  // Used with the keyboard, so it dips for a moment.
    WidgetId held_ = 0, focus_ = 0, first_ = 0, main_ = 0, dragging_ = 0;
    WidgetId over_ = 0, was_over_ = 0;             // Below the pointer in this frame and the last.
    WidgetId area_ = 0;                            // What a drag from there would move, when nothing else is below it.
    Words words_, seen_, said_;                    // Of this frame, of the last one, and what was said last.
    WidgetId words_of_ = 0, seen_of_ = 0, said_of_ = 0;
    float steady_ = 0;                             // How long the words have stayed the same.
    bool by_hand_ = false;
    Cue cue_ = Cue::kNone;
    float2 pointer_ = {-1, -1}, drag_from_, dragged_, stick_, right_stick_;
    float2 wheel_;
    float stick_wait_ = 0;
    bool pointer_moved_ = false;
    bool pointer_down_ = false, show_focus_ = false, shift_ = false, sideways_ = false;
    Device device_ = Device::kKeyboard;
    float seconds_ = 0;
    double now_ = 0;
    int layer_ = 0;
};

}  // namespace ph
