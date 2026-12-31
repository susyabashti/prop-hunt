// What the film of the opening shows at each moment: the ninja, the water that splashes and the effects, as hand-drawn action
// films have them. All of it follows from the time alone. The lake itself is in render/opening.h.
#include <cmath>
#include <functional>

#include "ui/film_pen.h"
#include "ui/opening.h"

namespace ph {
namespace {

using T = FilmTimes;
using Line = std::vector<float2>;
constexpr FilmColour kFilmInk = film_rgb(0x151411), kIvory = film_rgb(0xFFF5E1), kRed = film_rgb(0xD83620), kBright = film_rgb(0xFFFFFF);
constexpr FilmColour kGhosts[] = {film_rgb(0x8F8A80), film_rgb(0xB9B2A4), film_rgb(0xDCD3C1)};  // Afterimages, the nearest first.
constexpr FilmColour kNoTone = 0;
constexpr float kFocal = PH_FILM_FOCAL, kLane = PH_FILM_LANE, kPi2 = kPi * 0.5f;
const float2 kLanding{7.1f, 2.12f};       // On the water, where the last stroke of the logo is.

float part(float t, float from, float to) { return saturate((t - from) / (to - from)); }
float eased(float k) { return k * k * (3 - 2 * k); }
float slows(float k) { return 1 - (1 - k) * (1 - k) * (1 - k); }
float overshoots(float k, float by) { return 1 + (by + 1) * pow(k - 1, 3.f) + by * (k - 1) * (k - 1); }
float2 mix2(float2 a, float2 b, float k) { return a + (b - a) * k; }

// The effects are drawn anew 24 times a second, as by hand. chance() is any number from 0 to 1, always the same for the same two.
int beat(float t) { return int(std::floor(double(t) * 24 + 1e-4)); }
float chance(double a, double b = 0) {
    const double v = std::sin(a * 127.1 + b * 311.7 + 74.7) * 43758.5453;
    return float(v - std::floor(v));
}

// --- The run: ever faster, one step after the other ---

constexpr float kStepLength = 2.1f, kStartsAt = -9.6f;
float steps_done(float t) {
    const float u = max(0.f, t - T::kRun);
    return 5 * u + 0.7f * u * u;
}
float run_at(float t) { return kStartsAt + kStepLength * steps_done(t); }
struct Step {
    float t, x;
};
const std::vector<Step>& steps() {
    static const std::vector<Step> all = [] {
        std::vector<Step> out;
        for (int n = 0; n < 26; ++n)
            if (const float t = T::kRun + (-5 + sqrt(25 + 2.8f * float(n))) / 1.4f; t < T::kCrouch) out.push_back({t, kStartsAt + kStepLength * float(n) + 0.42f});
        return out;
    }();
    return all;
}

// --- The ninja: joints in units, feet on 0, facing right, up is up ---

struct Limb {
    float2 a, b, c;
};
struct Joints {
    float2 hip, neck, head;
    float tilt = 0;
    Limb legs[2], arms[2];              // The far one first.
};
float2 knee(float2 a, float2 b, float upper, float lower) {
    const float2 d = b - a;
    const float n = max(length(d), 1e-4f), l = min(upper + lower - 0.001f, n), k = (upper * upper - lower * lower + l * l) / (2 * l), h = sqrt(max(0.f, upper * upper - k * k));
    return {a.x + d.x / n * k - d.y / n * h, a.y + d.y / n * k + d.x / n * h};
}
float2 stride(float p) {                // Where a foot is during two steps. On the water it stays where it landed.
    static const float3 at[] = {{0, 0.42f, 0}, {0.2f, -0.42f, 0}, {0.32f, -0.82f, 0.22f}, {0.47f, -0.66f, 0.56f}, {0.66f, -0.02f, 0.50f}, {0.85f, 0.62f, 0.34f}, {1, 0.42f, 0}};
    p -= floor(p);
    size_t i = 0;
    while (i < 5 && at[i + 1].x < p) ++i;
    const float q = (p - at[i].x) / (at[i + 1].x - at[i].x), k = i ? eased(q) : q;
    return {mix(at[i].y, at[i + 1].y, k), mix(at[i].z, at[i + 1].z, k)};
}
Joints running(float f) {               // Leaning far forward, both arms trailing.
    const float up = 0.07f * abs(sin(kPi * (f - 0.2f))), lean = 1.06f + 0.03f * sin(f * kPi * 2);
    Joints j;
    j.hip = {0, 0.68f + up};
    j.neck = {sin(lean) * 0.52f, j.hip.y + cos(lean) * 0.52f};
    j.head = j.neck + float2(0.185f, 0.09f);
    j.tilt = 0.50f;
    const float2 shoulder = j.neck - float2(0.06f, 0.035f);
    for (int i = 0; i < 2; ++i) {
        const float2 q = stride((f + float(i)) / 2), foot{q.x, q.y + up * min(1.f, q.y * 4)};
        j.legs[1 - i] = {j.hip, knee(j.hip, foot, 0.44f, 0.44f), foot};
        const float a = (i ? 0.40f : 0.10f) + 0.05f * sin(f * kPi * 2 + float(i) * 2);
        j.arms[1 - i] = {shoulder, shoulder + float2(-cos(a + 0.05f), sin(a - 0.05f)) * 0.38f, shoulder + float2(-cos(a), sin(a + 0.04f)) * 0.78f};
    }
    return j;
}
const Joints kCrouched{{0, .34f}, {.44f, .60f}, {.61f, .71f}, .42f, {{{0, .34f}, {.36f, .42f}, {.12f, .02f}}, {{0, .34f}, {-.10f, .10f}, {-.50f, .02f}}},
                       {{{.38f, .57f}, {.10f, .70f}, {-.18f, .80f}}, {{.38f, .57f}, {.36f, .28f}, {.46f, .02f}}}};
const Joints kSpringing{{0, .80f}, {.24f, 1.26f}, {.34f, 1.44f}, .12f, {{{0, .80f}, {-.20f, .42f}, {-.42f, .06f}}, {{0, .80f}, {.34f, .74f}, {.18f, .38f}}},
                        {{{.21f, 1.19f}, {-.04f, 1.02f}, {-.28f, .80f}}, {{.21f, 1.19f}, {.02f, .94f}, {-.18f, .68f}}}};
const Joints kTucked{{0, .62f}, {.30f, .99f}, {.48f, .90f}, 1.2f, {{{0, .62f}, {.40f, .70f}, {.16f, .38f}}, {{0, .62f}, {.36f, .60f}, {.08f, .32f}}},
                     {{{.27f, .93f}, {.44f, .66f}, {.24f, .44f}}, {{.27f, .93f}, {.36f, .62f}, {.16f, .40f}}}};
const Joints kHanging{{0, .80f}, {.08f, 1.31f}, {.14f, 1.51f}, .16f, {{{0, .80f}, {-.32f, .60f}, {-.68f, .76f}}, {{0, .80f}, {.40f, .94f}, {.38f, .50f}}},
                      {{{.06f, 1.24f}, {.34f, 1.18f}, {.60f, 1.34f}}, {{.06f, 1.24f}, {-.24f, 1.34f}, {-.14f, 1.64f}}}};
const Joints kSlashing{{0, .80f}, {.30f, 1.22f}, {.46f, 1.36f}, .42f, {{{0, .80f}, {-.36f, .78f}, {-.76f, .92f}}, {{0, .80f}, {-.26f, .54f}, {-.66f, .48f}}},
                       {{{.27f, 1.16f}, {.52f, .98f}, {.66f, .70f}}, {{.27f, 1.16f}, {.56f, 1.06f}, {.72f, .76f}}}};
Joints blend(const Joints& a, const Joints& b, float k) {
    const auto limb = [&](const Limb& p, const Limb& q) { return Limb{mix2(p.a, q.a, k), mix2(p.b, q.b, k), mix2(p.c, q.c, k)}; };
    return {mix2(a.hip, b.hip, k), mix2(a.neck, b.neck, k), mix2(a.head, b.head, k), mix(a.tilt, b.tilt, k), {limb(a.legs[0], b.legs[0]), limb(a.legs[1], b.legs[1])}, {limb(a.arms[0], b.arms[0]), limb(a.arms[1], b.arms[1])}};
}

// --- Shapes ---

// A band along a line, `wide` to each side of it.
template <class Wide> void band(FilmPen& c, const Line& pts, Wide wide, FilmColour colour) {
    Line left, right;
    for (size_t i = 0; i < pts.size(); ++i) {
        const float2 d = pts[min(int(i + 1), int(pts.size()) - 1)] - pts[i ? i - 1 : 0];
        const float l = length(d), w = wide(float(i) / float(pts.size() - 1));
        const float2 n = float2(-d.y, d.x) * (w / (l > 0 ? l : 1));
        left.push_back(pts[i] + n), right.push_back(pts[i] - n);
    }
    c.ribbon(left, right, colour);
}
// One stroke of the brush through the points, thick to thin, round at the corners.
void brush(FilmPen& c, std::initializer_list<float2> through, float from, float to, FilmColour colour) {
    Line p;
    for (const float2* a = through.begin(); a + 1 < through.end(); ++a)
        for (int j = 0; j <= 8; ++j) p.push_back(mix2(a[0], a[1], float(j) / 8));
    for (int r = 0; r < 3; ++r)
        for (size_t i = 1; i + 1 < p.size(); ++i) p[i] = (p[i - 1] + p[i] * 2 + p[i + 1]) / 4;
    band(c, p, [&](float k) { return mix(from, to, k); }, colour);
    for (size_t i = 0; i < p.size(); ++i) c.dot(p[i], mix(from, to, float(i) / float(p.size() - 1)), colour);
}
void streak(FilmPen& c, float2 at, float l, float h, float turned, FilmColour colour) {
    Line top, low;
    for (int i = 0; i <= 10; ++i) {
        const float k = float(i) / 10, u = 1 - k, x = l * (0.5f * (k * k - u * u) + 0.4f * u * k), y = 2 * u * k * h;
        top.push_back({x, -y}), low.push_back({x, y});
    }
    c.save(), c.move_to(at.x, at.y), c.turn(turned);
    c.ribbon(top, low, colour);
    c.restore();
}
void speed_lines(FilmPen& c, float4 seen, float t, int n, float turned, std::initializer_list<FilmColour> colours, float clear_at = 0, float clear = 0) {
    const int f = beat(t);
    for (int i = 0; i < n; ++i) {
        const float y = seen.y + chance(i, f) * seen.w, x = seen.x - 130 + chance(i + 50, f) * (seen.z + 260);
        if (abs(y - clear_at) < clear && chance(i + 9, f) < 0.8f) continue;
        streak(c, {x, y}, 260 + chance(i + 90, f) * 760, 0.8f + pow(chance(i + 130, f), 3.f) * 7, turned, colours.begin()[size_t(i) % colours.size()]);
    }
}
void focus_lines(FilmPen& c, float2 at, float inner, int n, float t, FilmColour colour) {
    const int f = beat(t);
    const auto to = [&](float a, float r) { c.to(at.x + cos(a) * r, at.y + sin(a) * r); };
    for (int i = 0; i < n; ++i) {
        const float a = (float(i) + chance(i, f)) / float(n) * kPi * 2, r = inner * (1 + chance(i + 40, f) * 0.7f), w = 0.004f + chance(i + 80, f) * chance(i + 80, f) * 0.022f;
        c.begin(), to(a, r), to(a - w, 2000), to(a + w, 2000), c.fill(colour);
    }
}
void crescent(FilmPen& c, float2 at, float r, float from, float to, float thick, FilmColour colour, FilmColour edge = kNoTone, float line = 3) {
    constexpr int kSteps = 24;
    Line outer, inner;
    for (int i = 0; i <= kSteps; ++i) {
        const float k = float(i) / kSteps, a = mix(from, to, k), q = r - thick * pow(max(sin(kPi * k), 0.f), 0.8f);
        outer.push_back(at + float2(cos(a), sin(a)) * r), inner.push_back(at + float2(cos(a), sin(a)) * q);
    }
    if (edge != kNoTone) {
        c.begin();
        for (const float2& p : outer) c.to(p.x, p.y);
        for (size_t i = inner.size(); i-- > 0;) c.to(inner[i].x, inner[i].y);
        c.stroke(edge, line * 2, true);
    }
    c.ribbon(outer, inner, colour);
}
void star(FilmPen& c, float2 at, float r, int points, int seed, FilmColour colour) {
    c.begin();
    for (int i = 0; i < points * 2; ++i) {
        const float a = float(i) / float(points) * kPi + chance(seed) * 3, q = i % 2 ? r * 0.42f : r * (0.7f + chance(i, seed) * 0.8f);
        c.to(at.x + cos(a) * q, at.y + sin(a) * q);
    }
    c.fill(colour);
}
void glint(FilmPen& c, float2 at, float r, float turned, FilmColour colour) {
    if (r <= 0) return;
    for (int i = 0; i < 4; ++i) {
        c.save(), c.move_to(at.x, at.y), c.turn(turned + float(i) * kPi2);
        c.begin(), c.to(0, -r * 0.05f), c.to(i % 2 ? r * 0.62f : r, 0), c.to(0, r * 0.05f), c.fill(colour);
        c.restore();
    }
    c.dot(at, r * 0.09f, colour);
}
// A gust of wind: a long line that curls over itself once. `k` is how far it has come.
void gust(FilmPen& c, float2 at, float size, float k) {
    const float bend = sin(0.45f * 9) * 16;
    Line pts;
    for (int i = 0; i <= 60; ++i) {
        const float q = k - 0.42f * (1 - float(i) / 60);
        if (q < 0 || q > 1.15f) continue;
        const float curl = saturate((q - 0.45f) / 0.22f), b = curl * kPi * 2;
        const float2 p = curl <= 0 ? float2(q * 1000 - 300, sin(q * 9) * 16) : curl < 1 ? float2(150 + sin(b) * 62 + curl * 40, -62 + cos(b) * 62 + bend) : float2(190 + (q - 0.67f) * 1000, sin(q * 9) * 14 - 12);
        pts.push_back(at + p * size);
    }
    if (pts.size() > 3) band(c, pts, [&](float q) { return 3.4f * size * pow(max(sin(kPi * q), 0.f), 0.7f); }, kFilmInk);
}

struct Wearing {
    float t = 0;
    float turn = 0;
    float2 pivot;                       // The point of the joints that is at the given place.
    FilmColour tone = kNoTone;          // One flat colour, for an afterimage.
    float2 flow{-1, 0.12f};             // Where the tails of the headband blow.
    float blade = 100;                  // The angle of the drawn sword. Above 10 it is in its sheath.
    bool tails = true, runs = false;
};
void ninja(FilmPen& c, const Joints& j, float2 at, float size, const Wearing& o) {
    const bool plain = o.tone != kNoTone, drawn = o.blade < 10;
    const FilmColour dark = plain ? o.tone : kFilmInk;
    constexpr float kThick = 0.045f;
    c.save(), c.move_to(at.x, at.y), c.turn(o.turn), c.grow(size, -size), c.move_to(-o.pivot.x, -o.pivot.y);
    const float2 spine = j.neck - j.hip, u = spine / length(spine), n{-u.y, u.x};
    if (o.tails)                        // Of the headband, from under the hat.
        for (int i = 0; i < 2; ++i) {
            const float l = 0.62f - 0.14f * float(i);
            const float2 from{j.head.x - cos(j.tilt) * 0.13f, j.head.y + sin(j.tilt) * 0.13f};
            Line pts;
            for (int k = 0; k <= 16; ++k) {
                const float q = float(k) / 16, a = sin(q * 6.5f - o.t * 26 + float(i) * 1.3f) * 0.12f * q;
                pts.push_back({from.x + o.flow.x * q * l - o.flow.y * a, from.y + o.flow.y * q * l - o.flow.x * a + (i ? -0.02f : 0.10f) * q});
            }
            band(c, pts, [](float q) { return mix(0.016f, 0.026f, q) * (1 - pow(q, 6.f)); }, dark);
        }
    const auto wraps = [&](const Limb& l) {
        if (plain) return;
        const float2 d = (l.c - l.b) / length(l.c - l.b), side{-d.y, d.x};
        for (float k : {0.45f, 0.60f, 0.75f}) {
            const float2 p = mix2(l.b, l.c, k), a = p + side * 0.05f - d * 0.014f, b = p - side * 0.05f + d * 0.014f;
            c.begin(), c.to(a.x, a.y), c.to(b.x, b.y), c.stroke(kIvory, 0.011f, false);
        }
    };
    if (!o.runs) {                      // The sheath on their back.
        const float2 a = j.neck + n * 0.075f + u * 0.13f, b = j.hip + n * 0.10f - u * 0.16f;
        brush(c, {a, b}, 0.020f, 0.020f, dark);
        if (!drawn) {
            const float2 g = mix2(a, b, 0.17f);
            brush(c, {g + n * 0.05f, g - n * 0.05f}, 0.014f, 0.014f, dark);
        }
    }
    const auto limb = [&](const Limb& l, float from, float to) { brush(c, {l.a, l.b, l.c}, from, to, dark), wraps(l); };
    limb(j.arms[0], kThick, 0.032f), limb(j.legs[0], kThick * 1.15f, 0.034f);
    brush(c, {j.neck, j.hip}, kThick * 1.25f, kThick * 1.35f, dark);
    limb(j.legs[1], kThick * 1.2f, 0.036f);
    const float2 waist = j.hip + u * 0.055f;
    band(c, {waist + n * 0.10f, waist - n * 0.10f}, [](float) { return 0.042f; }, plain ? dark : kRed);
    if (drawn) {
        const float2 h = j.arms[1].c, d{cos(o.blade), sin(o.blade)}, m{-d.y, d.x};
        brush(c, {h - d * 0.13f, h + d * 0.05f}, 0.022f, 0.022f, dark);
        const float2 a = h + d * 0.05f + m * 0.022f, b = h + d * 0.55f + m * 0.07f, tip = h + d * 0.95f, e = h + d * 0.5f + m * 0.015f, f = h + d * 0.05f - m * 0.022f;
        c.begin(), c.to(a.x, a.y), c.curve(b.x, b.y, tip.x, tip.y), c.curve(e.x, e.y, f.x, f.y);
        if (!plain) c.stroke(kFilmInk, 0.022f, true);
        c.fill(plain ? dark : kIvory);
    }
    limb(j.arms[1], kThick * 1.05f, 0.034f);

    // The head: a mask, one fierce slit of an eye, and the kasa pulled down over it.
    c.move_to(j.head.x, j.head.y), c.turn(-j.tilt);
    c.dot({0, 0}, 0.165f, dark);
    if (!plain) {
        c.begin(), c.to(.015f, 0), c.to(.158f, -.012f), c.to(.150f, -.060f), c.to(.045f, -.048f), c.fill(kIvory);
        c.begin(), c.to(.062f, 0), c.to(.150f, -.022f), c.to(.112f, -.052f), c.fill(kFilmInk);
    }
    c.begin(), c.to(0, .335f), c.curve(.13f, .215f, .43f, .030f), c.curve(.20f, -.004f, 0, -.006f), c.curve(-.20f, -.004f, -.43f, .030f), c.curve(-.13f, .215f, 0, .335f);
    if (!plain) c.stroke(kIvory, 0.034f, true);
    c.fill(dark);
    if (!plain) {
        for (float a : {-.27f, -.13f, 0.f, .13f, .27f}) c.begin(), c.to(a * .12f, .285f), c.curve(a * .62f, .17f, a * 1.15f, .045f), c.stroke(kIvory, 0.010f, false);
        c.begin(), c.to(-.215f, .128f), c.curve(0, .092f, .215f, .128f), c.stroke(kIvory, 0.010f, false);
    }
    c.restore();
}

// The look under the hat: a slanted strip across the screen.
void eyes(FilmPen& c, float t) {
    const float a = T::kEyes, k = slows(part(t, a, a + 0.10f)) * (1 - eased(part(t, T::kClose - 0.04f, T::kClose + 0.06f)));
    if (k <= 0) return;
    const float h = 178 * k;
    const int f = beat(t);
    c.save(), c.move_to(720, 450), c.turn(-0.13f);
    c.rect(-1200, -h - 16, 2400, 2 * h + 32, kFilmInk), c.rect(-1200, -h - 8, 2400, 2 * h + 16, kRed);
    c.begin(), c.to(-1200, -h), c.to(1200, -h), c.to(1200, h), c.to(-1200, h), c.clip();
    c.rect(-1200, -h, 2400, 2 * h, kFilmInk);
    const FilmColour lines[] = {kIvory, kRed, film_rgb(0x5A564C)};
    for (int i = 0; i < 34; ++i) streak(c, {chance(i, f) * 2000 - 1000, (chance(i + 30, f) * 2 - 1) * 178}, 300 + chance(i + 60, f) * 700, 0.6f + pow(chance(i + 7, f), 3.f) * 6, 0, lines[i % 3]);
    c.move_to(mix(70, -30, part(t, a, T::kClose + 0.05f)), 0), c.grow(1.12f, 1.12f);
    c.oval(0, 60, 400, 330), c.fill(kFilmInk);  // The head, dark against the speed.
    c.begin(), c.to(-345, -70), c.to(345, -70), c.curve(350, 30, 318, 72), c.curve(150, 58, 0, 98), c.curve(-150, 58, -318, 72), c.curve(-350, 30, -345, -70), c.fill(kIvory);  // Between hat and mask.
    for (float s : {-1.f, 1.f}) {
        const auto white = [&] { c.begin(), c.to(58, 44), c.curve(120, -16, 262, -22), c.curve(236, 46, 150, 56), c.curve(96, 58, 58, 44); };
        c.save(), c.grow(s, 1);
        white(), c.fill(kBright);
        c.save(), white(), c.clip();
        c.dot({158, 14}, 40, kFilmInk), c.dot({158, 14}, 34, kRed), c.dot({158, 14}, 14, kFilmInk);
        c.restore();
        c.dot({158 + s * 13, 1}, 7, kBright);
        c.begin(), c.to(36, 56), c.curve(110, -34, 300, -46), c.curve(210, -6, 152, 6), c.curve(92, 20, 58, 48), c.fill(kFilmInk);
        c.begin(), c.to(62, 48), c.curve(150, 50, 240, 26), c.curve(152, 78, 62, 48), c.fill(kFilmInk);
        c.begin(), c.to(26, 16), c.curve(120, -62, 330, -84), c.to(330, -60), c.curve(140, -34, 30, 26), c.fill(kFilmInk);
        c.restore();
    }
    c.begin(), c.to(-1100, -10), c.to(-900, -10), c.curve(-420, -78, 0, -72), c.curve(420, -78, 900, -10), c.to(1100, -10), c.to(1100, -400), c.to(-1100, -400);  // The brim of the hat.
    c.fill(kFilmInk), c.stroke(kIvory, 6, true);
    for (int i = -9; i <= 9; ++i) c.begin(), c.to(float(i) * 22, -400), c.curve(float(i) * 52, -200, float(i) * 88, -74 + float(std::abs(i)) * 3.6f), c.stroke(kIvory, 3, false);
    c.begin(), c.to(-900, -70), c.curve(-420, -136, 0, -130), c.curve(420, -136, 900, -70), c.stroke(kIvory, 3, false);
    const float g = part(t, a + 0.20f, a + 0.46f);
    glint(c, {252, -14}, 210 * sin(kPi * g), 0.3f + g * 0.8f, kBright);
    c.restore();
}

// --- The camera ---

struct View {
    float3 eye;
    float pitch = 0, pan = 0, zoom = 1, blur = 0;
};
View view_at(float t) {
    const auto shake = [&](float by) { return float2(chance(beat(t), 1) - 0.5f, chance(beat(t), 2) - 0.5f) * by; };
    if (t < T::kClose) return {{0, 2.5f, mix(0.9f, 0, eased(part(t, 0, T::kClose)))}, -0.05f};
    if (t < T::kAbove) {                // Beside the ninja, close.
        const float x = run_at(min(t, T::kCrouch));
        const float2 q = shake(t > T::kLeap ? 0.16f : 0.035f);
        return {{x + mix(3.2f, 0.05f, slows(part(t, T::kClose - 0.02f, T::kClose + 0.28f))) + q.x, 1.08f + q.y, kLane + mix(4.1f, 3.7f, part(t, T::kClose, T::kCrouch))}, 0.036f, (x - 20) * 22 - 140, 0.78f, 3.2f};
    }
    // From above, ending straight over the logo and as far away as the studio's kit has it.
    constexpr float kTop = 22.6f, kRest = kFocal * 16.29f / 434;
    const float k = eased(part(t, T::kAbove, T::kLands - 0.45f)), a = mix(0.62f, kPi2, k);
    const float y = t < T::kFlood ? mix(10, kTop, k) : mix(kTop, kRest, overshoots(part(t, T::kFlood - 0.01f, T::kFlood + 0.32f), 1.1f));
    const float2 q = t > T::kLands ? shake(1.1f * (1 - part(t, T::kLands, T::kLands + 0.38f))) : float2();
    return {{q.x, y, (k >= 1 ? 0 : y / tan(a)) + q.y}, a};
}
struct Seen {
    float2 at;                          // On the screen.
    float size;                         // Points for each unit there.
};
Seen project(const View& v, float x, float y, float z) {
    const float dx = x - v.eye.x, dy = y - v.eye.y, dz = z - v.eye.z, c = cos(v.pitch), s = sin(v.pitch), far = -dy * s - dz * c, up = dy * c - dz * s;
    return {{720 + kFocal * dx / far, 450 - kFocal * up / far}, kFocal / far};
}

// --- Water ---

struct Drop {
    float a, b, d, r;
};
const std::vector<Drop>& drops() {
    static const std::vector<Drop> all = [] {
        int64_t seed = 9;
        const auto next = [&] { return float(double(seed = seed * 16807 % 2147483647) / 2147483647); };
        std::vector<Drop> out;
        for (int i = 0; i < 26; ++i) {
            const float a = next() * 2 - 1, b = next(), d = 0.4f + next() * 0.6f;
            out.push_back({a, b, d, next()});
        }
        return out;
    }();
    return all;
}
void splash(FilmPen& c, const View& v, float x, float age, float big) {
    if (age < 0 || age > 0.7f) return;
    for (const Drop& d : drops()) {
        const float y = (1.6f + 4.2f * d.b) * big * age - 9 * age * age;
        if (y < 0) continue;
        const Seen q = project(v, x + (d.a * 2.6f - 1.2f) * big * age, y, kLane);
        c.dot(q.at, q.size * 0.0095f * (1 + d.r * 2) * (1 - age), kFilmInk);
    }
}
// One lick of water: fat at the foot, curling over at the tip.
void tongue(FilmPen& c, float2 p, float l, float w, float lean, float curl, float line) {
    const float x = p.x + lean * l, y = p.y - l;
    c.begin(), c.to(p.x - w, p.y);
    c.curve(p.x - w * .8f + lean * l * .2f, p.y - l * .45f, x - curl * l * .10f, y + l * .10f, x + curl * l * .34f, y + l * .02f);
    c.curve(x + curl * l * .10f, y + l * .16f, p.x + w * .7f + lean * l * .45f, p.y - l * .35f, p.x + w, p.y);
    c.stroke(kFilmInk, line, true), c.fill(kIvory);
}
// What a fast runner throws up behind.
void wall(FilmPen& c, const View& v, float x, float t, float reach, float high) {
    const int f = beat(t);
    for (int i = 13; i >= 0; --i) {
        const float q = float(i) / 13;
        const Seen g = project(v, x - 0.35f - q * reach - chance(i, f) * 0.12f, 0, kLane - 0.06f);
        const float l = g.size * high * (0.35f + 0.9f * chance(i, f + 7)) * min(1.f, q * 4 + 0.35f) * pow(1 - q, 0.8f);
        if (l > 3) tongue(c, g.at, l, g.size * 0.17f * (1 - q * 0.4f), -0.55f - 0.5f * chance(i + 5, f), -1, g.size * 0.03f);
    }
    for (int i = 0; i < 18; ++i) {
        const Seen p = project(v, x - 0.5f - chance(i, f + 3) * reach * 0.9f, (0.2f + 1.1f * chance(i + 20, f)) * high, kLane);
        c.dot(p.at, p.size * (0.006f + 0.02f * chance(i + 40, f) * chance(i + 40, f)), kFilmInk);
    }
}
void fountain(FilmPen& c, const View& v, float x, float age, float big) {
    if (age < 0 || age > 0.32f) return;
    const float k = age / 0.32f;
    const Seen g = project(v, x, 0, kLane);
    const float s = g.size;
    for (int i : {0, 8, 1, 7, 2, 6, 3, 5, 4}) {
        const float a = float(i - 4) / 4, l = s * big * (0.55f + 0.45f * chance(i, 4)) * slows(k) * (1 - 0.55f * abs(a)) * (1 - 0.35f * k);
        tongue(c, g.at + float2(a * s * 0.55f * (0.5f + k), s * 0.05f * (1 - abs(a))), l, s * 0.20f * (1 - 0.6f * k), a * 0.75f, a < 0 ? -1 : 1, s * 0.03f);
    }
    for (int i = 0; i < 26; ++i) {
        const float a = (chance(i, 2) - 0.5f) * 2.4f, r = s * big * (0.3f + 0.9f * chance(i, 5)) * slows(k);
        c.dot(g.at + float2(sin(a) * r, -cos(a) * r + k * k * s * 0.5f), s * (0.012f + 0.03f * chance(i, 8) * chance(i, 8)) * (1 - k * 0.6f), kFilmInk);
    }
}

// --- In the air, seen from above ---

const float2 kMiddle{0.10f, 0.82f};     // Of the body, which it turns around.
struct Flight {
    float2 at, landing;
    float size, turn, blade, rises, dives;
    Joints pose;
};
Flight flight(const View& v, float t) {
    constexpr float up = T::kAbove, hit = T::kLands;
    Flight f;
    f.landing = project(v, kLanding.x, 0, kLanding.y).at;
    f.rises = part(t, up, up + 0.55f), f.dives = part(t, hit - 0.27f, hit);
    const float down = f.dives * f.dives * f.dives, hangs = part(t, up + 0.45f, hit - 0.27f);
    f.at = {mix(mix(520, 800, slows(f.rises)) + 34 * hangs, f.landing.x - 20, down), mix(mix(1080, 400, slows(f.rises)) - 26 * hangs, f.landing.y - 28, down)};
    f.size = mix(mix(360, 250, eased(f.rises)), 74, down);
    f.turn = 4 * kPi * (1 - pow(1 - f.rises, 2.2f)) + 0.55f * eased(f.dives);
    f.pose = blend(blend(blend(kSpringing, kTucked, eased(part(t, up, up + 0.12f))), kHanging, eased(part(t, up + 0.36f, up + 0.56f))), kSlashing, eased(part(f.dives, 0.05f, 0.5f)));
    f.blade = t > up + 0.42f ? mix(2.5f, -1.0f, eased(part(f.dives, 0.25f, 0.95f))) : 100;
    return f;
}

struct Stage {
    const View& v;
    float t;
    bool soft;
    FilmPen &c, &e;                     // The ninja, and the effects on top.
    GpuOpening& out;
};

void on_the_water(const Stage& s) {
    const View& v = s.v;
    const float t = s.t, jump = T::kCrouch, up = T::kLeap;
    FilmPen &c = s.c, &e = s.e;
    const float x = run_at(min(t, jump)) + 0.5f * slows(part(t, jump, up)) + (t > up ? (t - up) * 7 : 0), hop = t > up ? (t - up) * 24 : 0;
    const bool near = t >= T::kClose;
    const auto pose = [&](float u) {
        if (u < jump - 0.03f) return running(steps_done(u));
        return u < up ? blend(running(steps_done(jump - 0.03f)), kCrouched, eased(part(u, jump - 0.03f, jump + 0.04f))) : blend(kCrouched, kSpringing, eased(part(u, up, up + 0.03f)));
    };
    const Joints j = pose(t);
    const Seen q = project(v, x, hop, kLane), g = project(v, x, 0, kLane);
    s.out.runner.x = g.at.y;
    if (t < jump + 0.12f) wall(c, v, x - (t > jump ? 0.3f : 0), t, near ? 4.2f : 5.2f, (near ? 0.95f : 1.15f) * (1 - part(t, jump, jump + 0.12f)));

    // The sash remembers where the waist was, sinks behind the runner and touches the water.
    constexpr float kSash = 3.6f;
    Line sash;
    for (int i = 0; i <= 40; ++i) {
        const float k = float(i) / 40, b = k * kSash, wave = sin(b * 3.4f - t * 24) * 0.15f * min(1.f, k * 4) * (1 - k * k * k);
        sash.push_back(project(v, x - 0.03f - b, (j.hip.y + 0.05f + hop) * (1 - pow(k, 2.1f)) + wave + 0.02f, kLane).at);
    }
    s.out.runner.y = x - kSash + 0.12f;
    for (const Step& step : steps()) splash(c, v, step.x, t - step.t, 1.05f);
    fountain(c, v, run_at(jump) + 0.5f, t - up, 2.6f);
    if (near && t < up)                 // Every step leaves blades of wind behind.
        for (const Step& step : steps()) {
            const float age = t - step.t, k = age / 0.30f;
            if (age < 0.03f || age > 0.30f || step.t < T::kClose - 0.1f) continue;
            const Seen p = project(v, step.x - 0.1f, 0.70f, kLane);
            for (int i = 0; i < 2; ++i) {
                const float o = i ? 0.7f : 1;
                crescent(c, p.at - float2(p.size * (i ? 1.22f : 1.f), 0), p.size * (1.05f + 0.3f * k), -0.95f * o, 0.95f * o, p.size * 0.15f * (1 - k) * o, kIvory, kFilmInk, 3 * (1 - k) + 0.5f);
            }
        }
    for (int i = 2; i > 0; --i) {       // Afterimages.
        if (const float u = t - float(i) * 0.042f; t < jump && u > T::kRun) ninja(c, pose(u), {project(v, run_at(u), 0, kLane).at.x, q.at.y}, q.size, {.t = u, .tone = kGhosts[i], .tails = false, .runs = true});
        if (t <= up) continue;
        const Seen p = project(v, x - float(i) * 0.12f, max(0.f, hop - float(i) * 0.42f), kLane);
        ninja(c, j, p.at, p.size, {.t = t, .tone = kGhosts[i], .flow = {-0.3f, -0.95f}});
    }
    band(c, sash, [&](float k) { return q.size * mix(0.035f, 0.085f, min(1.f, k * 3)); }, kRed);
    ninja(c, j, q.at, q.size, {.t = t, .flow = t > up ? float2(-0.3f, -0.95f) : float2(-1, 0.42f + 0.06f * sin(t * 9)), .runs = t < up});

    if (!near) {
        gust(e, {360, 250}, 1, part(t, 0.95f, 1.9f) * 1.5f), gust(e, {900, 395}, 0.62f, part(t, 1.15f, 2.05f) * 1.5f);
        const float2 h = project(v, x - 0.4f, 0.62f, kLane).at;
        const int f = beat(t);
        for (int i = 0; i < 7; ++i) streak(e, h + float2(-120 - chance(i, f) * 420, (chance(i + 9, f) - 0.6f) * 150), 180 + chance(i + 5, f) * 300, 1 + chance(i + 3, f) * 2.2f, 0, kFilmInk);
        return;
    }
    speed_lines(e, s.out.seen, t, int(std::lround(40 * (1 - part(t, jump, jump + 0.05f)))), 0, {kFilmInk, kIvory, kFilmInk, kIvory}, q.at.y - 0.6f * q.size, 250);
    if (t > jump && t < up) focus_lines(e, q.at + float2(0.3f, -0.4f) * q.size, 430, 64, t, kFilmInk);
    if (t >= up && t < up + 0.05f) {    // For a blink everything turns round.
        s.out.runner.z = s.soft ? 0 : 1;
        focus_lines(e, g.at, 260, 70, t, s.soft ? kFilmInk : kIvory);
        star(e, g.at, 190, 11, 3, kIvory);
    }
    if (t >= up + 0.05f)                // Rings of air that they shoot through.
        for (int i = 0; i < 3; ++i) {
            const float o = float(i), k = part(t, up + 0.02f + o * 0.02f, up + 0.22f + o * 0.03f);
            if (k <= 0 || k >= 1) continue;
            const Seen p = project(v, x, hop * 0.35f + o * 0.6f, kLane);
            e.oval(p.at.x, p.at.y, p.size * (0.3f + 1.5f * k), p.size * (0.07f + 0.30f * k));
            e.stroke(kFilmInk, 16 * (1 - k) + 2, true), e.stroke(kIvory, 10 * (1 - k), true);
        }
}

void in_the_air(const Stage& s) {
    const View& v = s.v;
    const float t = s.t, up = T::kAbove, hit = T::kLands;
    FilmPen &c = s.c, &e = s.e;
    const Flight m = flight(v, t);
    const float x = m.at.x, y = m.at.y, z = m.size, comes = eased(part(t, up, hit));
    s.out.shade = {mix(1.5f, kLanding.x, comes), mix(4.2f, kLanding.y, comes), mix(1.5f, 0.55f, m.dives), 0.30f + 0.3f * m.dives};

    // The sash is a spiral while they spin, then it hangs, and then it is the tail of a comet.
    const float spins = 1 - eased(part(t, up + 0.34f, up + 0.60f)), dives = eased(part(m.dives, 0.1f, 0.6f));
    const Flight old = flight(v, max(up, t - 0.05f));
    const float back = atan2(old.at.y - y, old.at.x - x);
    Line sash;
    for (int i = 0; i <= 44; ++i) {
        const float q = float(i) / 44, b = q * 2.5f * z, wave = sin(q * 7 - t * 14) * 0.20f * z * min(1.f, q * 3), a = m.turn + 1.6f - q * 7.5f;
        const float2 spiral = m.at + float2(cos(a), sin(a)) * (z * (0.12f + 1.05f * q)), hangs = {x - b * 0.62f - wave * 0.5f, y + b * 0.62f + wave * 0.8f};
        const float2 tail = {x + cos(back) * b * 2.2f - sin(back) * wave * 0.35f, y + sin(back) * b * 2.2f + cos(back) * wave * 0.35f};
        sash.push_back(mix2(mix2(hangs, tail, dives), spiral, spins));
    }
    band(c, sash, [&](float q) { return z * mix(0.04f, 0.09f, min(1.f, q * 3)) * (1 - pow(q, 5.f)); }, kRed);
    if (m.rises < 1 || m.dives > 0)
        for (int i = 3; i > 0; --i) {
            const Flight o = flight(v, max(up, t - float(i) * (m.dives > 0 ? 0.030f : 0.022f)));
            ninja(c, o.pose, o.at, o.size, {.t = t, .turn = o.turn, .pivot = kMiddle, .tone = kGhosts[i - 1], .blade = o.blade});
        }
    ninja(c, m.pose, m.at, z, {.t = t, .turn = m.turn, .pivot = kMiddle, .flow = m.dives > 0 ? float2(-0.9f, 0.45f) : m.rises < 1 ? float2(-0.8f, 0.5f) : float2(-0.75f, -0.55f), .blade = m.blade});

    if (m.rises < 0.92f) {
        const float p = 1 - part(m.rises, 0.55f, 0.92f);
        const auto slash = [&](float from, float r, float thick, FilmColour colour, FilmColour edge) { crescent(e, m.at, z * r, m.turn + from - 1.5f, m.turn + from, z * thick * p, colour, edge, 2.6f); };
        slash(0, 1.05f, 0.20f, kIvory, kFilmInk), slash(2.2f, 1.28f, 0.13f, kRed, kNoTone), slash(4.2f, 0.90f, 0.14f, kFilmInk, kNoTone);
    }
    if (t < up + 0.42f) speed_lines(e, s.out.seen, t, int(std::lround(26 * (1 - part(t, up + 0.1f, up + 0.42f)))), -1.25f, {kFilmInk, kIvory});
    if (const float k = part(t, hit - 0.56f, hit - 0.30f); k > 0 && k < 1) {  // On the blade.
        const float2 h = m.pose.arms[1].c, p = h + float2(cos(m.blade), sin(m.blade)) * 0.8f - kMiddle, at = m.at + float2(p.x * cos(m.turn) + p.y * sin(m.turn), p.x * sin(m.turn) - p.y * cos(m.turn)) * z;
        glint(e, at, 170 * sin(kPi * k) + 14, 0.2f + k, kFilmInk), glint(e, at, 150 * sin(kPi * k), 0.2f + k, kBright);
    }
    if (t > hit - 0.32f) focus_lines(e, mix2(m.at, m.landing, 0.5f), mix(620, 330, m.dives), 74, t, kFilmInk);
}

void landed(const Stage& s) {
    const float t = s.t, hit = T::kLands, flood = T::kFlood;
    FilmPen& e = s.e;
    const float2 at = project(s.v, kLanding.x, 0, kLanding.y).at;
    if (t < flood + 0.12f) ninja(s.c, kCrouched, at + float2(-20, 12), 80, {.t = t, .blade = -0.35f});
    if (t < flood) {
        s.out.runner.z = s.soft ? 0 : 1;
        focus_lines(e, at, 210, 90, t, s.soft ? kFilmInk : kIvory);
        star(e, at, 150, 13, 8, kRed), star(e, at, 96, 11, 5, kIvory);
    }
    if (const float k = part(t, hit - 0.01f, hit + 0.17f); k < 1)  // The cut of the sword.
        for (int i = 0; i < 2; ++i) streak(e, at + float2(-30 + 60 * k, -14 + 24 * k), 1500 * (1 - 0.3f * k), (i ? 13.f : 26.f) * (1 - k), 0.36f, i ? kIvory : kRed);
    for (int i = 0; i < 6; ++i) {
        const float q = part(t, flood + 0.03f, flood + 0.42f + 0.05f * float(i)), a = float(i) * 1.05f + 0.4f;
        if (q > 0 && q < 1) crescent(e, at, 120 + 620 * slows(q), a - 0.34f, a + 0.34f, 30 * (1 - q), i % 2 ? kIvory : kRed);
    }
    for (const Drop& d : drops()) {
        const float q = part(t, flood, flood + 0.3f + 0.5f * d.d), r = slows(q) * (160 + 640 * d.b), a = d.a * 3.14f;
        if (q <= 0 || q >= 1) continue;
        e.oval(at.x + cos(a) * r, at.y + sin(a) * r, (5 + 13 * d.r) * (1 - q) * (1.8f - q), (4 + 7 * d.r) * (1 - q), a);
        e.fill(kRed);
    }
}

}  // namespace

float4 film_seen(float2 size) {
    // The screen is filled. One that is much wider than 1440 x 900 shows more at the sides, instead of losing hats and feet, and
    // a tall one shows more above and below.
    const float scale = min(max(size.x / 1440, size.y / 900), min(size.y / 780, size.x / 1100));
    const float w = size.x / scale, h = size.y / scale;
    return {720 - w * 0.5f, 450 - h * 0.5f, w, h};
}

OpeningPicture opening_picture(const OpeningLook& look, float2 size) {
    OpeningPicture p;
    const float t = look.time, up = T::kAbove, flood = T::kFlood;
    const View v = view_at(t);
    GpuOpening& f = p.frame;
    f.seen = film_seen(size);
    f.eye = float4(v.eye, v.pitch);
    f.world = {t + look.waited, v.pan, v.zoom, v.blur};
    f.runner = {0, -99, 0, 0};
    f.logo = {t >= up ? 1.f : 0.f, t >= T::kLands ? 1.f : 0.f, eased(part(t, flood + 0.12f, flood + 0.4f)), look.logo};
    f.shade = {0, 0, 1, 0};
    for (float4& r : f.rings) r = {};
    const float2 at = project(v, kLanding.x, 0, kLanding.y).at;
    f.ink = {at.x, at.y, t >= flood ? 20 + 1900 * slows(part(t, flood, flood + 0.34f)) : -1, 0};
    f.gone = {at.x, at.y, t > T::kOpens ? 1900 * pow(part(t, T::kOpens, T::kOver), 1.7f) : -1, look.opacity};
    f.open = {0, 0, 4000, 0};
    if (look.still) return p;

    if (look.from_above && t < up + 0.4f) {
        f.open = {620, 980, 2 + 1900 * eased(part(t, up, up + 0.3f)), 0};
    } else if (t < T::kDrop + 0.6f) {   // One drop falls into the dark.
        const float2 drop = project(v, 0.35f, 0, -13.5f).at;
        f.open = {drop.x, drop.y, t < T::kDrop ? -1 : 2 + 1500 * pow(eased(part(t, T::kDrop, T::kDrop + 0.6f)), 1.3f), 0};
    }

    std::vector<float4> rings;
    if (t < up) {
        if (t < T::kRun + 0.9f) rings.push_back({0.35f, -13.5f, T::kDrop, 0.9f});
        for (const Step& s : steps())
            if (t >= s.t && t - s.t < 1.6f) rings.push_back({s.x, kLane, s.t, 0.95f});
        if (t > T::kLeap) rings.push_back({run_at(T::kCrouch) + 0.5f, kLane, T::kLeap, 1});
    } else if (t < T::kLands) {
        const float2 near[] = {{-6, -2.2f}, {-3.4f, 1.6f}, {-1.6f, -1.8f}, {1.4f, -2.4f}, {3.2f, -0.4f}, {5.6f, 1.9f}, {2.2f, 2.4f}};
        for (size_t i = 0; i < std::size(near); ++i) rings.push_back({near[i].x, near[i].y, up - 0.5f + float(i) * 0.09f, 0.55f});
    } else {
        rings.push_back({kLanding.x, kLanding.y, flood, 2});
    }
    const size_t first = rings.size() > PH_FILM_RINGS ? rings.size() - PH_FILM_RINGS : 0;
    for (size_t i = first; i < rings.size(); ++i) f.rings[i - first] = rings[i];

    FilmPen ninja_pen(p.ninja), effects_pen(p.effects);
    const Stage stage{v, t, look.soft, ninja_pen, effects_pen, f};
    if (t > T::kRun && t < up) on_the_water(stage);
    if (t >= up && t < T::kLands) in_the_air(stage);
    if (t >= T::kLands && t < T::kLands + 0.8f) landed(stage);
    eyes(effects_pen, t);
    return p;
}

}  // namespace ph
