// Shapes made of straight lines, and how far any point is from their edge.
#pragma once
#include <cmath>
#include <vector>

namespace atlas {

struct Point {
    double x = 0, y = 0;
};
inline Point operator+(Point a, Point b) { return {a.x + b.x, a.y + b.y}; }
inline Point operator-(Point a, Point b) { return {a.x - b.x, a.y - b.y}; }
inline Point operator*(Point a, double s) { return {a.x * s, a.y * s}; }
inline double length(Point a) { return std::hypot(a.x, a.y); }

using Line = std::vector<Point>;

// One layer of a drawing: a filled area, or a line of some width with round ends and joins.
struct Layer {
    std::vector<Line> lines;
    bool filled = true;
    bool even_odd = false;
    double width = 0;
};

struct Shape {
    std::vector<Layer> layers;
};

// Curves are cut into pieces this many times shorter than a letter is tall.
void add_quadratic(Line& to, Point control, Point end, int pieces);
void add_cubic(Line& to, Point c1, Point c2, Point end, int pieces);

// Answers distance questions quickly after some preparation.
class DistanceField {
public:
    explicit DistanceField(const Shape& shape, double scale);
    // Below 0 inside the shape, above 0 outside.
    double at(Point p) const;

private:
    struct Edge {
        Point a, b;
    };
    struct Part {
        std::vector<Edge> outline;  // Decides what is inside.
        std::vector<Edge> border;   // The outline without pieces buried inside another contour.
        bool filled, even_odd;
        double half_width;
    };
    static bool inside(const Part& part, Point p);
    std::vector<Part> parts_;
};

}  // namespace atlas
