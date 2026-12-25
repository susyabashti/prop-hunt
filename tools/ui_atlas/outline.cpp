#include "outline.h"

#include <algorithm>
#include <limits>

namespace atlas {

void add_quadratic(Line& to, Point control, Point end, int pieces) {
    const Point start = to.back();
    for (int i = 1; i <= pieces; ++i) {
        const double t = double(i) / pieces, u = 1 - t;
        to.push_back(start * (u * u) + control * (2 * u * t) + end * (t * t));
    }
}
void add_cubic(Line& to, Point c1, Point c2, Point end, int pieces) {
    const Point start = to.back();
    for (int i = 1; i <= pieces; ++i) {
        const double t = double(i) / pieces, u = 1 - t;
        to.push_back(start * (u * u * u) + c1 * (3 * u * u * t) + c2 * (3 * u * t * t) + end * (t * t * t));
    }
}

DistanceField::DistanceField(const Shape& shape, double scale) {
    const double tiny = scale * 1e-4, piece = scale * 0.05;
    for (const Layer& layer : shape.layers) {
        Part part{{}, {}, layer.filled, layer.even_odd, layer.width / 2};
        for (const Line& line : layer.lines) {
            for (size_t i = 0; i + 1 < line.size(); ++i) part.outline.push_back({line[i], line[i + 1]});
            if (layer.filled && line.size() > 1) part.outline.push_back({line.back(), line.front()});
            if (!layer.filled && line.size() == 1) part.outline.push_back({line[0], line[0]});
        }
        if (!layer.filled) {
            part.border = part.outline;
        } else {
            // Where two contours overlap, the edges in the middle are not part of the visible border.
            for (const Edge& e : part.outline) {
                const Point d = e.b - e.a;
                const double l = length(d);
                if (l < tiny * 0.01) continue;
                const int n = std::max(1, int(std::ceil(l / piece)));
                const Point side = Point{-d.y, d.x} * (tiny / l);
                for (int i = 0; i < n; ++i) {
                    const Point a = e.a + d * (double(i) / n), b = e.a + d * (double(i + 1) / n), m = (a + b) * 0.5;
                    if (inside(part, m + side) != inside(part, m - side)) part.border.push_back({a, b});
                }
            }
        }
        parts_.push_back(std::move(part));
    }
}

bool DistanceField::inside(const Part& part, Point p) {
    int turns = 0;
    for (const Edge& e : part.outline) {
        const bool up = e.a.y <= p.y && e.b.y > p.y, down = e.a.y > p.y && e.b.y <= p.y;
        if (!up && !down) continue;
        const double side = (e.b.x - e.a.x) * (p.y - e.a.y) - (p.x - e.a.x) * (e.b.y - e.a.y);
        if (up && side > 0) ++turns;
        if (down && side < 0) --turns;
    }
    return part.even_odd ? (turns & 1) != 0 : turns != 0;
}

double DistanceField::at(Point p) const {
    double nearest = std::numeric_limits<double>::max();
    for (const Part& part : parts_) {
        double best = std::numeric_limits<double>::max();
        for (const Edge& e : part.border) {
            const Point d = e.b - e.a, q = p - e.a;
            const double l = d.x * d.x + d.y * d.y;
            const double t = l > 0 ? std::clamp((q.x * d.x + q.y * d.y) / l, 0.0, 1.0) : 0;
            const double dx = q.x - d.x * t, dy = q.y - d.y * t;
            best = std::min(best, dx * dx + dy * dy);
        }
        if (part.border.empty()) continue;
        best = std::sqrt(best);
        nearest = std::min(nearest, part.filled ? (inside(part, p) ? -best : best) : best - part.half_width);
    }
    return nearest;
}

}  // namespace atlas
