#include "svg_file.h"

#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iterator>
#include <map>

namespace atlas {
namespace {

constexpr double kPi = 3.14159265358979323846;
using Attributes = std::map<std::string, std::string>;

// Reads numbers written the short SVG way, such as "1.2-.5.3".
struct Numbers {
    const std::string& s;
    size_t at = 0;
    void skip() {
        while (at < s.size() && (isspace(uint8_t(s[at])) || s[at] == ',')) ++at;
    }
    bool more() {
        skip();
        return at < s.size() && (isdigit(uint8_t(s[at])) || s[at] == '-' || s[at] == '+' || s[at] == '.');
    }
    double next() {
        skip();
        std::string n;
        if (at < s.size() && (s[at] == '-' || s[at] == '+')) n += s[at++];
        bool dot = false;
        while (at < s.size() && (isdigit(uint8_t(s[at])) || (s[at] == '.' && !dot))) dot = dot || s[at] == '.', n += s[at++];
        return std::atof(n.c_str());
    }
    bool flag() {  // Arc flags may be written without a space after them.
        skip();
        return at < s.size() && s[at++] == '1';
    }
};

void add_arc(Line& to, double rx, double ry, double turn, bool large, bool sweep, Point end) {
    const Point start = to.back();
    if (rx <= 0 || ry <= 0) return to.push_back(end);
    const double c = std::cos(turn * kPi / 180), s = std::sin(turn * kPi / 180);
    const Point half = (start - end) * 0.5, p{c * half.x + s * half.y, -s * half.x + c * half.y};
    const double big = p.x * p.x / (rx * rx) + p.y * p.y / (ry * ry);
    if (big > 1) rx *= std::sqrt(big), ry *= std::sqrt(big);
    const double n = rx * rx * ry * ry - rx * rx * p.y * p.y - ry * ry * p.x * p.x, d = rx * rx * p.y * p.y + ry * ry * p.x * p.x;
    const double k = (large == sweep ? -1 : 1) * std::sqrt(std::max(0.0, n / d));
    const Point q{k * rx * p.y / ry, -k * ry * p.x / rx}, middle = (start + end) * 0.5;
    const Point centre{c * q.x - s * q.y + middle.x, s * q.x + c * q.y + middle.y};
    const double from = std::atan2((p.y - q.y) / ry, (p.x - q.x) / rx);
    double way = std::atan2((-p.y - q.y) / ry, (-p.x - q.x) / rx) - from;
    if (sweep && way < 0) way += 2 * kPi;
    if (!sweep && way > 0) way -= 2 * kPi;
    const int pieces = std::max(4, int(std::ceil(std::fabs(way) / (kPi / 24))));
    for (int i = 1; i <= pieces; ++i) {
        const double a = from + way * i / pieces, x = rx * std::cos(a), y = ry * std::sin(a);
        to.push_back({c * x - s * y + centre.x, s * x + c * y + centre.y});
    }
}

bool add_path(std::vector<Line>& lines, const std::string& d, bool filled) {
    Numbers n{d};
    char command = 0;
    Point at, first, control;
    char before = 0;
    Line line;
    auto finish = [&] {
        if (!line.empty()) lines.push_back(line);
        line.clear();
    };
    for (;;) {
        n.skip();
        if (n.at >= d.size()) break;
        if (isalpha(uint8_t(d[n.at]))) command = d[n.at++];
        else if (command == 'M') command = 'L';
        else if (command == 'm') command = 'l';
        const char kind = char(toupper(command));
        const Point base = islower(uint8_t(command)) ? at : Point{};
        auto point = [&] { const double x = n.next(), y = n.next(); return Point{x, y} + base; };
        if (kind != 'M' && kind != 'Z' && line.empty()) line.push_back(at);
        switch (kind) {
            case 'M': finish(); at = first = point(); line.push_back(at); break;
            case 'L': at = point(); line.push_back(at); break;
            case 'H': at.x = n.next() + base.x; line.push_back(at); break;
            case 'V': at.y = n.next() + base.y; line.push_back(at); break;
            case 'C': case 'S': {
                const Point c1 = kind == 'C' ? point() : (before == 'C' || before == 'S') ? at * 2 - control : at;
                const Point c2 = point(), end = point();
                add_cubic(line, c1, c2, end, 16);
                control = c2, at = end;
                break;
            }
            case 'Q': case 'T': {
                const Point c1 = kind == 'Q' ? point() : (before == 'Q' || before == 'T') ? at * 2 - control : at;
                const Point end = point();
                add_quadratic(line, c1, end, 16);
                control = c1, at = end;
                break;
            }
            case 'A': {
                const double rx = n.next(), ry = n.next(), turn = n.next();
                const bool large = n.flag(), sweep = n.flag();
                const Point end = point();
                add_arc(line, rx, ry, turn, large, sweep, end);
                at = end;
                break;
            }
            case 'Z':
                if (!filled && !line.empty()) line.push_back(first);
                finish();
                at = first;
                break;
            default: return false;
        }
        before = kind;
    }
    finish();
    return true;
}

Line rounded_rectangle(double x, double y, double w, double h, double r) {
    Line line{{x + r, y}};
    auto corner = [&](Point side, Point end) { line.push_back(side); if (r > 0) add_arc(line, r, r, 0, false, true, end); };
    corner({x + w - r, y}, {x + w, y + r});
    corner({x + w, y + h - r}, {x + w - r, y + h});
    corner({x + r, y + h}, {x, y + h - r});
    corner({x, y + r}, {x + r, y});
    return line;
}

std::vector<Line> dashed(const std::vector<Line>& lines, double on, double off) {
    std::vector<Line> out;
    for (const Line& line : lines) {
        bool drawing = true;
        double left = on;
        Line now{line[0]};
        for (size_t i = 0; i + 1 < line.size(); ++i) {
            Point a = line[i];
            const Point b = line[i + 1];
            for (double rest = length(b - a); rest > 1e-9;) {
                const double step = std::min(rest, left);
                a = a + (b - a) * (step / rest);
                rest -= step, left -= step;
                if (drawing) now.push_back(a);
                if (left <= 1e-9) {
                    if (drawing) out.push_back(now);
                    drawing = !drawing;
                    left = drawing ? on : off;
                    now = {a};
                }
            }
        }
        if (drawing && now.size() > 1) out.push_back(now);
    }
    return out;
}

}  // namespace

bool load_icon(const std::string& path, Icon& out, std::string& error) {
    std::ifstream file(path, std::ios::binary);
    if (!file) return error = "Could not open " + path, false;
    const std::string text{std::istreambuf_iterator<char>(file), {}};
    out.name = std::filesystem::path(path).stem().string();
    std::vector<Attributes> groups;
    for (size_t at = 0; (at = text.find('<', at)) != std::string::npos;) {
        const size_t end = text.find('>', at);
        if (end == std::string::npos) return error = path + " is cut off", false;
        std::string tag = text.substr(at + 1, end - at - 1);
        at = end + 1;
        if (tag.empty() || tag[0] == '?' || tag[0] == '!') continue;
        if (tag[0] == '/') {
            if (tag == "/g" && !groups.empty()) groups.pop_back();
            continue;
        }
        size_t i = tag.find_first_of(" \t\n/");
        const std::string name = tag.substr(0, i);
        Attributes a = groups.empty() ? Attributes{} : groups.back();
        while (i < tag.size()) {
            const size_t equals = tag.find("=\"", i);
            if (equals == std::string::npos) break;
            const size_t close = tag.find('"', equals + 2);
            const size_t start = tag.find_first_not_of(" \t\n", i);
            a[tag.substr(start, equals - start)] = tag.substr(equals + 2, close - equals - 2);
            i = close + 1;
        }
        auto number = [&](const char* key, double fallback) { return a.count(key) ? std::atof(a[key].c_str()) : fallback; };
        if (name == "svg") {
            Numbers box{a["viewBox"]};
            out.x = box.next(), out.y = box.next(), out.size = box.next();
            if (out.size <= 0 || std::fabs(box.next() - out.size) > 1e-6) return error = path + " must be drawn on a square", false;
            continue;
        }
        if (name == "g") {
            groups.push_back(a);
            continue;
        }
        Layer layer;
        layer.filled = a.count("fill") == 0 || a["fill"] != "none";
        layer.even_odd = a["fill-rule"] == "evenodd";
        layer.width = number("stroke-width", 1);
        if (!layer.filled && (a["stroke-linecap"] != "round" || a["stroke-linejoin"] != "round")) return error = path + " has a line without round ends", false;
        if (name == "path") {
            if (!add_path(layer.lines, a["d"], layer.filled)) return error = path + " has a path this tool cannot read", false;
        } else if (name == "circle") {
            const double x = number("cx", 0), y = number("cy", 0), r = number("r", 0);
            layer.lines.push_back({{x + r, y}});
            add_arc(layer.lines[0], r, r, 0, true, true, {x - r, y});
            add_arc(layer.lines[0], r, r, 0, true, true, {x + r, y});
        } else if (name == "rect") {
            layer.lines.push_back(rounded_rectangle(number("x", 0), number("y", 0), number("width", 0), number("height", 0), number("rx", 0)));
            if (!layer.filled) layer.lines[0].push_back(layer.lines[0].front());
        } else {
            return error = path + " uses <" + name + ">, which this tool cannot read", false;
        }
        if (!layer.filled && a.count("stroke-dasharray")) {
            Numbers dash{a["stroke-dasharray"]};
            const double on = dash.next(), off = dash.next();
            layer.lines = dashed(layer.lines, on, off);
        }
        out.shape.layers.push_back(std::move(layer));
    }
    if (out.shape.layers.empty()) return error = path + " has nothing to draw", false;
    return true;
}

}  // namespace atlas
