// Draws the interface: turns boxes, text and icons in reference points into shapes for the GPU.
#pragma once
#include <string>
#include <string_view>
#include <vector>

#include "render/ui_types.h"
#include "ui/atlas.h"
#include "ui/theme.h"

namespace ph {

struct Rect {
    float x = 0, y = 0, w = 0, h = 0;
    float right() const { return x + w; }
    float bottom() const { return y + h; }
    float2 centre() const { return {x + w * 0.5f, y + h * 0.5f}; }
    bool contains(float2 p) const { return p.x >= x && p.x < x + w && p.y >= y && p.y < y + h; }
    Rect grown(float by) const { return {x - by, y - by, w + 2 * by, h + 2 * by}; }
    Rect moved(float dx, float dy) const { return {x + dx, y + dy, w, h}; }
};
inline Rect around(float2 centre, float w, float h) { return {centre.x - w * 0.5f, centre.y - h * 0.5f, w, h}; }

struct Shadow {
    float y = 0, blur = 0;
    Colour colour = theme::kNone;
};

struct BoxStyle {
    Colour fill = theme::kNone, fill_low = {0, 0, 0, -1};  // The second colour is for a gradient, when its opacity is not negative.
    float radius = 0;
    float4 corners = float4(-1);          // Top left, then clockwise. Used instead of `radius` when not negative.
    float line = 0;                       // Outline, inside the edge.
    Colour line_colour = theme::kInk;
    float lip = 0;                        // How far the thick ink edge shows below.
    float top = 0, bottom = 0;            // Light along the top and shade along the bottom.
    Colour top_colour = theme::kGloss, bottom_colour = theme::kWarmShade;
    Shadow shadow;
    float behind = 0;                     // Shows the world behind, blurred by this many points.
    float behind_brightness = 1, behind_colour = 1.3f;
    bool sideways = false;                // The gradient runs left to right.
    bool smooth = false;                  // Do not line edges up with pixels. For things that move slowly.
};

enum class Align : uint8_t { kLeft, kCentre, kRight };

struct TextStyle {
    Font font = Font::kBody;
    float size = 18;
    Colour colour = theme::kInk;
    Align align = Align::kLeft;
    float outline = 0;                    // Added around every letter.
    Colour outline_colour = theme::kInk;
    float drop = 0;                       // A solid copy this far below.
    Colour drop_colour = theme::kInk;
    Shadow shadow;                        // A soft copy.
    float spacing = 0;                    // Added after every letter.
    TextStyle in(Colour c) const { TextStyle t = *this; t.colour = c; return t; }
    TextStyle at(Align a) const { TextStyle t = *this; t.align = a; return t; }
};
inline TextStyle display(float size, Colour c = theme::kInk) { return {.font = Font::kDisplay, .size = size, .colour = c}; }
inline TextStyle body(float size, Colour c = theme::kInk, Font f = Font::kBodyBold) { return {.font = f, .size = size, .colour = c}; }

// What was drawn where, in words. Only the tests ask for it: they look for things that run into each other.
struct LayoutNotes {
    struct Words {
        std::string text;                 // Or the name of an icon.
        bool icon;
        float4 box, clip;                 // Left, top, right and bottom of the ink, and of where it may be drawn. In pixels.
        float opacity;
        size_t first, end;                // Its place among the shapes.
    };
    struct Place {                        // Can be pressed.
        uint32_t id;
        float4 box, clip;
        size_t at;
    };
    std::vector<Words> words;
    std::vector<Place> places;
    std::vector<std::pair<size_t, size_t>> flying;  // Shapes that only pass by, from the first up to the second: confetti and coins.
    size_t over = 0;                      // From this shape on, things lie on top of the others on purpose, as a dialog does.
    void clear() { words.clear(), places.clear(), flying.clear(), over = 0; }
};

using PictureId = uint8_t;                // A slot, see ui/pictures.h.

class Painter {
public:
    explicit Painter(const Atlas& atlas) : atlas_(atlas) {}

    void begin(float width, float height);            // In pixels. Clears everything.
    const std::vector<UiShape>& shapes() const { return shapes_; }
    float2 pixels() const { return pixels_; }
    // The sharpest of the blurred copies of the world that anything shows, where 0 is half as large as the screen and each
    // one after it half as large as the one before. Also 0 when the world itself shows anywhere.
    int least_blur() const;
    const Atlas& atlas() const { return atlas_; }

    LayoutNotes* notes = nullptr;                     // Filled in when set. Cleared with every begin().
    void lie_over() { if (notes) notes->over = shapes_.size(); }  // What comes next may cover what is there.

    // --- Where things land. Changes last until the matching pop. ---
    void push(float2 origin, float scale);            // `origin` is where 0, 0 goes, in the current points.
    void push_turn(float2 pivot, float degrees, float scale = 1);  // Turns and grows around a point.
    void push_opacity(float opacity);
    void push_clip(Rect r);
    void pop();
    float scale() const { return now_.scale; }        // Pixels in one point.
    float4 clip() const { return now_.clip; }         // In pixels.
    float2 to_points(float2 pixel) const;             // For the pointer.
    float2 to_pixels(float2 point) const;

    // --- Shapes ---
    void box(Rect r, const BoxStyle& style);
    void fill(Rect r, Colour c, float radius = 0) { box(r, {.fill = c, .radius = radius}); }
    void shadow(Rect r, float radius, Shadow s, bool cut = true);  // Nothing is drawn under the shape itself, unless `cut` is off.
    void glow(Rect r, float blur, float spread, Colour c, float radius = 0);  // Light from the edges inwards.
    // A line with round ends.
    void stroke(float2 a, float2 b, float width, Colour c, float outline = 0, Colour outline_colour = theme::kInk);
    // Degrees clockwise from the top. The width of the line is `width`.
    void arc(float2 centre, float radius, float width, float from, float run, Colour c, float outline = 0, Colour outline_colour = theme::kInk);
    void icon(std::string_view name, Rect r, Colour c, float grow = 0);
    // Covers the whole screen like a box would, but leaves the world showing through `hole`.
    void veil(Colour fill, float behind, float brightness = 1, float colour = 1, Rect hole = {}, float hole_radius = 0);
    void picture(PictureId id, Rect r, float opacity = 1, float radius = 0, float4 part = {0, 0, 1, 1});
    void silhouette(PictureId id, Rect r, Colour c, float4 part = {0, 0, 1, 1});
    void tinted(PictureId id, Rect r, Colour c, float4 part = {0, 0, 1, 1});  // What is white in the picture gets this colour.

    // Small text is drawn this much larger, around the middle of its line. For players who ask for larger text.
    void set_small_text(float grow) { small_text_ = grow; }
    // The width a style takes up changes with it, the height does not.

    // --- Text. `y` is the top of the line, not the baseline. Returns the width. ---
    float text(std::string_view s, float x, float y, const TextStyle& style);
    float measure(std::string_view s, const TextStyle& style) const;
    float text_size(float size) const;                // With the growth above.
    bool can_write(uint32_t character) const { return atlas_.has(Font::kDisplay, character) && atlas_.has(Font::kBodyBold, character); }
    float line_height(const TextStyle& style) const;  // Top of the tallest letter to the bottom of the lowest.
    // Digits in equal cells, so a clock does not wobble. `x` is the middle.
    float digits(std::string_view s, float x, float y, const TextStyle& style);
    static float digits_width(std::string_view s, float size);
    // Where to break lines so that they fit.
    std::vector<std::string_view> lines(std::string_view s, float width, const TextStyle& style) const;
    // Draws such lines. Returns the height.
    float paragraph(std::string_view s, float x, float y, float width, float line_step, const TextStyle& style);

private:
    struct State {
        float scale = 1, cosine = 1, sine = 0, opacity = 1;
        float2 origin;
        float4 clip;
    };
    struct Letter {
        const AtlasGlyph* glyph;
        float x;
    };
    float lay_out(std::string_view s, const TextStyle& style, std::vector<Letter>& out) const;
    UiShape& add(uint32_t kind, Rect r, bool snap);
    float2 place(float2 p) const;
    void note(std::string_view text, bool icon, float2 lo, float2 hi, size_t first);

    const Atlas& atlas_;
    std::vector<UiShape> shapes_;
    std::vector<State> before_;
    State now_;
    float2 pixels_;
    float small_text_ = 1;
    mutable std::vector<Letter> letters_;
};

// Reads one character of UTF-8 and moves `at` past it.
uint32_t next_character(std::string_view s, size_t& at);

}  // namespace ph
