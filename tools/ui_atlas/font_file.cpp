#include "font_file.h"

#include <fstream>
#include <algorithm>
#include <iterator>
#include <set>

namespace atlas {

bool FontFile::load(const std::string& path, std::string& error) {
    std::ifstream file(path, std::ios::binary);
    if (!file) return error = "Could not open " + path, false;
    data_.assign(std::istreambuf_iterator<char>(file), {});
    const int count = u16(4);
    for (int i = 0; i < count; ++i) {
        const size_t at = 12 + size_t(i) * 16;
        const std::string name{char(u8(at)), char(u8(at + 1)), char(u8(at + 2)), char(u8(at + 3))};
        tables_[name] = {u32(at + 8), u32(at + 12)};
    }
    for (const char* need : {"head", "hhea", "hmtx", "maxp", "loca", "glyf", "cmap"})
        if (!tables_.count(need)) return error = path + " has no " + need + " table", false;

    units = u16(tables_["head"].at + 18);
    long_offsets_ = u16(tables_["head"].at + 50) != 0;
    ascent = i16(tables_["hhea"].at + 4);
    descent = -i16(tables_["hhea"].at + 6);
    wide_count_ = u16(tables_["hhea"].at + 34);
    glyph_count_ = u16(tables_["maxp"].at + 4);

    const size_t cmap = tables_["cmap"].at;
    for (int i = 0; i < u16(cmap + 2); ++i) {
        const size_t at = cmap + u32(cmap + 4 + size_t(i) * 8 + 4);
        if (u16(at) == 4) {
            const size_t segments = u16(at + 6) / 2, ends = at + 14, starts = ends + segments * 2 + 2, deltas = starts + segments * 2, offsets = deltas + segments * 2;
            for (size_t s = 0; s < segments; ++s) {
                const uint32_t from = u16(starts + s * 2), to = u16(ends + s * 2), offset = u16(offsets + s * 2);
                for (uint32_t c = from; c <= to && c != 0xFFFF; ++c) {
                    uint32_t g = offset ? u16(offsets + s * 2 + offset + (c - from) * 2) : c;
                    if (g || !offset) g = (g + u16(deltas + s * 2)) & 0xFFFF;
                    if (g) characters_.emplace(c, g);
                }
            }
        } else if (u16(at) == 12) {
            for (uint32_t s = 0; s < u32(at + 12); ++s) {
                const size_t row = at + 16 + size_t(s) * 12;
                for (uint32_t c = u32(row); c <= u32(row + 4); ++c) characters_.emplace(c, u32(row + 8) + c - u32(row));
            }
        }
    }
    if (characters_.empty()) return error = path + " has no character map this tool can read", false;
    return true;
}

uint32_t FontFile::glyph_for(uint32_t c) const {
    auto it = characters_.find(c);
    return it == characters_.end() ? 0 : it->second;
}

double FontFile::advance(uint32_t glyph) const { return u16(tables_.at("hmtx").at + std::min<size_t>(glyph, wide_count_ - 1) * 4); }

Shape FontFile::shape(uint32_t glyph) const {
    Shape s;
    s.layers.push_back({});
    add_glyph(s, glyph, {1, 0, 0, 1, 0, 0}, 0);
    return s;
}

void FontFile::add_glyph(Shape& to, uint32_t glyph, const double (&m)[6], int depth) const {
    if (glyph >= glyph_count_ || depth > 6) return;
    const size_t loca = tables_.at("loca").at;
    const size_t from = long_offsets_ ? u32(loca + glyph * 4) : size_t(u16(loca + glyph * 2)) * 2;
    const size_t end = long_offsets_ ? u32(loca + glyph * 4 + 4) : size_t(u16(loca + glyph * 2 + 2)) * 2;
    if (end <= from) return;
    size_t at = tables_.at("glyf").at + from;
    const int contours = i16(at);
    at += 10;
    auto place = [&](double x, double y) { return Point{m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5]}; };

    if (contours < 0) {  // Made of other glyphs.
        uint16_t flags;
        do {
            flags = u16(at);
            const uint32_t part = u16(at + 2);
            at += 4;
            double dx, dy, a = 1, b = 0, c = 0, d = 1;
            if (flags & 1) dx = i16(at), dy = i16(at + 2), at += 4;
            else dx = int8_t(u8(at)), dy = int8_t(u8(at + 1)), at += 2;
            if (!(flags & 2)) dx = dy = 0;  // Placed by matching points, which these fonts do not use.
            auto fraction = [&] { const double v = i16(at) / 16384.0; at += 2; return v; };
            if (flags & 8) a = d = fraction();
            else if (flags & 0x40) a = fraction(), d = fraction();
            else if (flags & 0x80) a = fraction(), b = fraction(), c = fraction(), d = fraction();
            const Point origin = place(dx, dy);
            add_glyph(to, part, {m[0] * a + m[2] * b, m[1] * a + m[3] * b, m[0] * c + m[2] * d, m[1] * c + m[3] * d, origin.x, origin.y}, depth + 1);
        } while (flags & 0x20);
        return;
    }

    std::vector<size_t> ends;
    for (int i = 0; i < contours; ++i, at += 2) ends.push_back(u16(at));
    const size_t points = ends.empty() ? 0 : ends.back() + 1;
    at += 2 + u16(at);  // Skip the hinting instructions.
    std::vector<uint8_t> flags;
    while (flags.size() < points) {
        const uint8_t f = u8(at++);
        flags.push_back(f);
        if (f & 8)
            for (int n = u8(at++); n > 0; --n) flags.push_back(f);
    }
    std::vector<Point> p(points);
    double v = 0;
    for (size_t i = 0; i < points; ++i) {
        if (flags[i] & 2) v += (flags[i] & 16) ? u8(at) : -double(u8(at)), ++at;
        else if (!(flags[i] & 16)) v += i16(at), at += 2;
        p[i].x = v;
    }
    v = 0;
    for (size_t i = 0; i < points; ++i) {
        if (flags[i] & 4) v += (flags[i] & 32) ? u8(at) : -double(u8(at)), ++at;
        else if (!(flags[i] & 32)) v += i16(at), at += 2;
        p[i].y = v;
    }
    size_t first = 0;
    for (size_t last : ends) {
        const size_t n = last + 1 - first;
        if (n >= 2) {
            auto point = [&](size_t i) { return place(p[first + i % n].x, p[first + i % n].y); };
            auto on = [&](size_t i) { return (flags[first + i % n] & 1) != 0; };
            size_t begin = 0;
            while (begin < n && !on(begin)) ++begin;
            Line line;
            if (begin == n) begin = 0, line.push_back((point(n - 1) + point(0)) * 0.5);  // Every point is a control point.
            else line.push_back(point(begin++));
            for (size_t k = 0; k < n; ++k) {
                const size_t i = begin + k;
                if (on(i)) {
                    line.push_back(point(i));
                } else {
                    const Point next = on(i + 1) ? point(i + 1) : (point(i) + point(i + 1)) * 0.5;
                    add_quadratic(line, point(i), next, 8);
                    if (on(i + 1)) ++k;
                }
            }
            to.layers[0].lines.push_back(std::move(line));
        }
        first = last + 1;
    }
}

int FontFile::coverage(size_t t, uint32_t glyph) const {
    if (u16(t) == 1) {
        for (int i = 0; i < u16(t + 2); ++i)
            if (u16(t + 4 + size_t(i) * 2) == glyph) return i;
    } else {
        for (int i = 0; i < u16(t + 2); ++i) {
            const size_t r = t + 4 + size_t(i) * 6;
            if (glyph >= u16(r) && glyph <= u16(r + 2)) return int(u16(r + 4) + glyph - u16(r));
        }
    }
    return -1;
}
int FontFile::glyph_class(size_t t, uint32_t glyph) const {
    if (u16(t) == 1) {
        const uint32_t first = u16(t + 2);
        return glyph >= first && glyph < first + u16(t + 4) ? u16(t + 6 + size_t(glyph - first) * 2) : 0;
    }
    for (int i = 0; i < u16(t + 2); ++i) {
        const size_t r = t + 4 + size_t(i) * 6;
        if (glyph >= u16(r) && glyph <= u16(r + 2)) return u16(r + 4);
    }
    return 0;
}

std::map<std::pair<uint32_t, uint32_t>, double> FontFile::kerning(const std::vector<uint32_t>& glyphs) const {
    std::map<std::pair<uint32_t, uint32_t>, double> out;
    auto found = tables_.find("GPOS");
    if (found == tables_.end()) return out;
    const size_t gpos = found->second.at, features = gpos + u16(gpos + 6), lookups = gpos + u16(gpos + 8);
    std::set<int> used;
    for (int i = 0; i < u16(features); ++i) {
        const size_t row = features + 2 + size_t(i) * 6;
        if (u32(row) != 0x6B65726E) continue;  // "kern"
        const size_t feature = features + u16(row + 4);
        for (int k = 0; k < u16(feature + 2); ++k) used.insert(u16(feature + 4 + size_t(k) * 2));
    }
    auto bits = [](int v) { int n = 0; for (; v; v &= v - 1) ++n; return n; };
    for (int index : used) {
        const size_t lookup = lookups + u16(lookups + 2 + size_t(index) * 2);
        std::set<std::pair<uint32_t, uint32_t>> done;  // Only the first matching part of a lookup counts.
        for (int s = 0; s < u16(lookup + 4); ++s) {
            int type = u16(lookup);
            size_t t = lookup + u16(lookup + 6 + size_t(s) * 2);
            if (type == 9) type = u16(t + 2), t += u32(t + 4);
            if (type != 2) continue;
            const int format = u16(t), f1 = u16(t + 4), f2 = u16(t + 6), size = (bits(f1) + bits(f2)) * 2;
            if (!(f1 & 4)) continue;
            const size_t skip = size_t(bits(f1 & 3)) * 2;  // The width change comes after any placement change.
            for (uint32_t a : glyphs) {
                const int row = coverage(t + u16(t + 2), a);
                if (row < 0) continue;
                if (format == 1) {
                    const size_t set = t + u16(t + 10 + size_t(row) * 2);
                    for (int k = 0; k < u16(set); ++k) {
                        const size_t pair = set + 2 + size_t(k) * size_t(size + 2);
                        if (done.insert({a, u16(pair)}).second) out[{a, u16(pair)}] += i16(pair + 2 + skip);
                    }
                } else if (format == 2) {
                    const int c1 = glyph_class(t + u16(t + 8), a), columns = u16(t + 14);
                    for (uint32_t b : glyphs) {
                        const int c2 = glyph_class(t + u16(t + 10), b);
                        const size_t cell = t + 16 + size_t(c1 * columns + c2) * size_t(size);
                        if (done.insert({a, b}).second) out[{a, b}] += i16(cell + skip);
                    }
                }
            }
        }
    }
    return out;
}

}  // namespace atlas
