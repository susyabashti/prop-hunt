// Draws flat shapes as triangles, for the film of the opening. It works like a pen on paper: move, line and curve make an outline,
// then fill it or stroke along it. Later shapes cover earlier ones. Every colour is solid.
#pragma once
#include <array>
#include <vector>

#include "render/opening.h"

namespace ph {

using FilmColour = uint32_t;  // As in GpuFilmCorner.
constexpr FilmColour film_rgb(uint32_t hex) { return 0xff000000u | (hex & 0xff) << 16 | (hex & 0xff00) | (hex >> 16 & 0xff); }

class FilmPen {
public:
    explicit FilmPen(std::vector<GpuFilmCorner>& out) : out_(out) {}

    // --- Where things land. save() and restore() come in pairs. ---
    void save() { before_.push_back({now_, clip_.size()}); }
    void restore();
    void move_to(float x, float y);         // 0, 0 goes there, in the current units.
    void turn(float radians);               // Clockwise on the screen, while y points down.
    void grow(float x, float y);

    // --- An outline ---
    void begin() { line_.clear(); }
    void to(float x, float y) { line_.push_back(place({x, y})); }
    void curve(float cx, float cy, float x, float y);                               // From where the last one ended.
    void curve(float ax, float ay, float bx, float by, float x, float y);
    void oval(float x, float y, float across, float down, float turned = 0);        // On its own.

    void fill(FilmColour c);                // Closes it by itself. It may not cross itself.
    void stroke(FilmColour c, float width, bool closed);
    void clip();                            // From now until restore(), only what lies inside this outline is drawn. It may not have dents.

    // --- Shortcuts ---
    void dot(float2 middle, float radius, FilmColour c) { round(place(middle), radius * size(), c); }
    void rect(float x, float y, float w, float h, FilmColour c);
    void ribbon(const std::vector<float2>& left, const std::vector<float2>& right, FilmColour c);  // Between two lines of as many points.

private:
    struct Place {
        float a = 1, b = 0, c = 0, d = 1, x = 0, y = 0;
    };
    struct Before {
        Place place;
        size_t clips;
    };
    float2 place(float2 p) const { return {now_.a * p.x + now_.c * p.y + now_.x, now_.b * p.x + now_.d * p.y + now_.y}; }
    float size() const { return sqrt(abs(now_.a * now_.d - now_.b * now_.c)); }
    void round(float2 middle, float radius, FilmColour c);  // In points of the screen.
    void triangle(float2 a, float2 b, float2 c, FilmColour colour);

    std::vector<GpuFilmCorner>& out_;
    Place now_;
    std::vector<Before> before_;
    std::vector<std::vector<float2>> clip_;
    std::vector<float2> line_, cut_, next_;
};

}  // namespace ph
