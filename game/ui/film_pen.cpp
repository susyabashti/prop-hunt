#include "ui/film_pen.h"

namespace ph {
namespace {
float across(float2 a, float2 b, float2 c) { return (b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x); }
bool inside(float2 p, float2 a, float2 b, float2 c) { return across(a, b, p) >= 0 && across(b, c, p) >= 0 && across(c, a, p) >= 0; }
float area(const std::vector<float2>& p) {
    float sum = 0;
    for (size_t i = 0, j = p.size() - 1; i < p.size(); j = i++) sum += p[j].x * p[i].y - p[i].x * p[j].y;
    return sum;
}
}  // namespace

void FilmPen::restore() {
    now_ = before_.back().place;
    clip_.resize(before_.back().clips);
    before_.pop_back();
}

void FilmPen::move_to(float x, float y) {
    const float2 p = place({x, y});
    now_.x = p.x, now_.y = p.y;
}

void FilmPen::turn(float r) {
    const float c = cos(r), s = sin(r);
    const Place n = now_;
    now_.a = n.a * c + n.c * s, now_.b = n.b * c + n.d * s, now_.c = n.c * c - n.a * s, now_.d = n.d * c - n.b * s;
}

void FilmPen::grow(float x, float y) { now_.a *= x, now_.b *= x, now_.c *= y, now_.d *= y; }

void FilmPen::curve(float cx, float cy, float x, float y) {
    const float2 p = line_.back(), c = place({cx, cy}), q = place({x, y});
    constexpr int kSteps = 12;
    for (int i = 1; i <= kSteps; ++i) {
        const float k = float(i) / kSteps, u = 1 - k;
        line_.push_back(p * (u * u) + c * (2 * u * k) + q * (k * k));
    }
}

void FilmPen::curve(float ax, float ay, float bx, float by, float x, float y) {
    const float2 p = line_.back(), a = place({ax, ay}), b = place({bx, by}), q = place({x, y});
    constexpr int kSteps = 12;
    for (int i = 1; i <= kSteps; ++i) {
        const float k = float(i) / kSteps, u = 1 - k;
        line_.push_back(p * (u * u * u) + a * (3 * u * u * k) + b * (3 * u * k * k) + q * (k * k * k));
    }
}

void FilmPen::oval(float x, float y, float w, float h, float turned) {
    line_.clear();
    const int n = int(clamp(8 + 2.2f * sqrt(max(w, h) * size()), 10, 72));
    const float c = cos(turned), s = sin(turned);
    for (int i = 0; i < n; ++i) {
        const float a = 2 * kPi * float(i) / float(n), px = cos(a) * w, py = sin(a) * h;
        to(x + px * c - py * s, y + px * s + py * c);
    }
}

void FilmPen::triangle(float2 a, float2 b, float2 c, FilmColour colour) {
    const auto add = [&](float2 p, float2 q, float2 r) { out_.push_back({p, colour}), out_.push_back({q, colour}), out_.push_back({r, colour}); };
    if (clip_.empty()) return add(a, b, c);
    cut_ = {a, b, c};
    for (const std::vector<float2>& edge : clip_) {
        for (size_t i = 0; i < edge.size() && !cut_.empty(); ++i) {
            const float2 p = edge[i], q = edge[(i + 1) % edge.size()];
            next_.clear();
            for (size_t k = 0; k < cut_.size(); ++k) {
                const float2 s = cut_[k], e = cut_[(k + 1) % cut_.size()];
                const float at_s = across(p, q, s), at_e = across(p, q, e);
                if (at_s >= 0) next_.push_back(s);
                if ((at_s >= 0) != (at_e >= 0)) next_.push_back(s + (e - s) * (at_s / (at_s - at_e)));
            }
            cut_.swap(next_);
        }
    }
    for (size_t i = 2; i < cut_.size(); ++i) add(cut_[0], cut_[i - 1], cut_[i]);
}

// Cuts off one corner after the other that has nothing else in it.
void FilmPen::fill(FilmColour c) {
    std::vector<float2> p;
    for (const float2& q : line_)
        if (p.empty() || abs(q.x - p.back().x) + abs(q.y - p.back().y) > 1e-3f) p.push_back(q);
    while (p.size() > 1 && abs(p.front().x - p.back().x) + abs(p.front().y - p.back().y) < 1e-3f) p.pop_back();
    if (p.size() < 3) return;
    if (area(p) < 0) std::reverse(p.begin(), p.end());
    size_t i = 0, tried = 0;
    while (p.size() > 3) {
        const size_t n = p.size(), h = (i + n - 1) % n, j = (i + 1) % n;
        bool free = across(p[h], p[i], p[j]) > 0;
        for (size_t k = 0; free && k < n; ++k)
            if (k != h && k != i && k != j && across(p[h], p[i], p[j]) > 0 && inside(p[k], p[h], p[i], p[j])) free = false;
        if (free || tried > n) {  // Where an outline touches itself no corner may be free. Then any will do.
            if (free) triangle(p[h], p[i], p[j], c);
            p.erase(p.begin() + long(i));
            tried = 0;
            i = i ? i - 1 : 0;
            if (i >= p.size()) i = 0;
        } else {
            ++tried;
            i = j;
        }
    }
    triangle(p[0], p[1], p[2], c);
}

void FilmPen::round(float2 m, float r, FilmColour c) {
    const int n = int(clamp(6 + 1.6f * sqrt(r), 8, 40));
    float2 last = m + float2(r, 0);
    for (int i = 1; i <= n; ++i) {
        const float a = 2 * kPi * float(i) / float(n);
        const float2 next = m + float2(cos(a), sin(a)) * r;
        triangle(m, last, next, c);
        last = next;
    }
}

void FilmPen::stroke(FilmColour c, float width, bool closed) {
    const float r = width * 0.5f * size();
    if (r <= 0) return;
    for (size_t i = 0; i < line_.size(); ++i) {
        if (closed || (i > 0 && i + 1 < line_.size())) round(line_[i], r, c);
        if (i + 1 == line_.size() && !closed) break;
        const float2 a = line_[i], b = line_[(i + 1) % line_.size()], d = b - a;
        const float l = length(d);
        if (l < 1e-4f) continue;
        const float2 n = float2(-d.y, d.x) * (r / l);
        triangle(a + n, a - n, b - n, c), triangle(a + n, b - n, b + n, c);
    }
}

void FilmPen::clip() {
    std::vector<float2> p = line_;
    if (area(p) < 0) std::reverse(p.begin(), p.end());
    clip_.push_back(std::move(p));
}

void FilmPen::rect(float x, float y, float w, float h, FilmColour c) {
    const float2 a = place({x, y}), b = place({x + w, y}), d = place({x + w, y + h}), e = place({x, y + h});
    triangle(a, b, d, c), triangle(a, d, e, c);
}

void FilmPen::ribbon(const std::vector<float2>& left, const std::vector<float2>& right, FilmColour c) {
    for (size_t i = 1; i < left.size(); ++i) {
        const float2 a = place(left[i - 1]), b = place(right[i - 1]), d = place(right[i]), e = place(left[i]);
        triangle(a, b, d, c), triangle(a, d, e, c);
    }
}

}  // namespace ph
