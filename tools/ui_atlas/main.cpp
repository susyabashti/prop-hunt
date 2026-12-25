// Builds the letters and icons the interface draws with. Runs while the game is compiled.
#include <algorithm>
#include <array>
#include <atomic>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <memory>
#include <thread>
#include <tuple>

#include "font_file.h"
#include "svg_file.h"
#include "ui/atlas.h"

using namespace atlas;

namespace {

constexpr int kAtlasWidth = 2048;
constexpr double kDisplayPixels = 96, kBodyPixels = 56, kIconPixels = 96;  // Image pixels for one em or one icon square.

struct Cell {
    const DistanceField* field = nullptr;
    int w = 0, h = 0, x = 0, y = 0;
    double left = 0, top = 0, per_pixel = 1, flip = 1, reach = 1;  // Where the cell starts and how big a pixel is, in the shape's units.
};

std::vector<uint32_t> wanted_characters() {
    std::vector<uint32_t> c;
    for (uint32_t i = 0x20; i < 0x7F; ++i) c.push_back(i);
    for (uint32_t i = 0xA0; i < 0x180; ++i) c.push_back(i);  // Western, central and northern European names.
    for (uint32_t i : {0x218u, 0x219u, 0x21Au, 0x21Bu, 0x1E9Eu, 0x2013u, 0x2014u, 0x2018u, 0x2019u, 0x201Au, 0x201Cu, 0x201Du, 0x201Eu, 0x2022u, 0x2026u, 0x2032u, 0x2033u, 0x2039u, 0x203Au,
                       0x20ACu, 0x2122u, 0x2190u, 0x2191u, 0x2192u, 0x2193u, 0x2212u, 0x00D7u})
        c.push_back(i);
    std::sort(c.begin(), c.end());
    c.erase(std::unique(c.begin(), c.end()), c.end());
    return c;
}

template <typename T>
void put(std::vector<uint8_t>& out, T v) {
    const size_t at = out.size();
    out.resize(at + sizeof(T));
    std::memcpy(out.data() + at, &v, sizeof(T));
}

int fail(const std::string& why) {
    fprintf(stderr, "ui_atlas: %s\n", why.c_str());
    return 1;
}

}  // namespace

int main(int argc, char** argv) {
    if (argc != 4) {
        puts("Usage: ui_atlas <fonts folder> <icons folder> <output file>\n"
             "Builds the letter and icon image for the game's interface. The build runs it by itself.");
        return argc == 2 && std::string(argv[1]) == "--help" ? 0 : 1;
    }
    const std::string fonts_folder = argv[1], icons_folder = argv[2];
    std::string error;

    struct GlyphOut {
        uint32_t character;
        double advance;
        size_t cell = SIZE_MAX;
    };
    struct FontOut {
        FontFile file;
        std::vector<GlyphOut> glyphs;
        std::vector<std::pair<uint64_t, float>> kerning;
        double pixels = 0;
    } fonts[ph::kFontCount];
    static const char* const names[ph::kFontCount] = {"lilita-one.ttf", "nunito-700.ttf", "nunito-800.ttf", "nunito-900.ttf"};
    std::vector<std::unique_ptr<DistanceField>> fields;
    std::vector<Cell> cells;

    auto add_cell = [&](const Shape& shape, double x0, double y0, double x1, double y1, double unit, double pixels, bool y_up) {
        // Leaves room around the shape, because outlines and shadows are drawn there.
        const double per_pixel = unit / pixels, reach = unit * double(ph::kAtlasReach), room = reach + per_pixel;
        Cell c;
        fields.push_back(std::make_unique<DistanceField>(shape, unit));
        c.field = fields.back().get();
        c.w = int(std::ceil((x1 - x0 + 2 * room) / per_pixel));
        c.h = int(std::ceil((y1 - y0 + 2 * room) / per_pixel));
        c.left = x0 - room;
        c.top = y_up ? y1 + room : y0 - room;
        c.flip = y_up ? -1 : 1;
        c.per_pixel = per_pixel;
        c.reach = reach;
        cells.push_back(c);
        return cells.size() - 1;
    };
    auto bounds = [](const Shape& s, double& x0, double& y0, double& x1, double& y1) {
        x0 = y0 = 1e9, x1 = y1 = -1e9;
        for (const Layer& l : s.layers)
            for (const Line& line : l.lines)
                for (Point p : line) {
                    const double r = l.filled ? 0 : l.width / 2;
                    x0 = std::min(x0, p.x - r), y0 = std::min(y0, p.y - r), x1 = std::max(x1, p.x + r), y1 = std::max(y1, p.y + r);
                }
        return x1 > x0 && y1 > y0;
    };

    for (size_t f = 0; f < ph::kFontCount; ++f) {
        FontOut& font = fonts[f];
        if (!font.file.load(fonts_folder + "/" + names[f], error)) return fail(error);
        font.pixels = f == 0 ? kDisplayPixels : kBodyPixels;
        std::vector<uint32_t> ids;
        std::vector<std::pair<uint32_t, uint32_t>> characters;
        for (uint32_t c : wanted_characters()) {
            const uint32_t id = font.file.glyph_for(c);
            if (!id) continue;
            GlyphOut g{c, font.file.advance(id) / font.file.units};
            const Shape shape = font.file.shape(id);
            double x0, y0, x1, y1;
            if (bounds(shape, x0, y0, x1, y1)) g.cell = add_cell(shape, x0, y0, x1, y1, font.file.units, font.pixels, true);
            font.glyphs.push_back(g);
            ids.push_back(id);
            characters.push_back({id, c});
        }
        for (const auto& [pair, amount] : font.file.kerning(ids)) {
            if (amount == 0) continue;
            for (auto [left, a] : characters)
                if (left == pair.first)
                    for (auto [right, b] : characters)
                        if (right == pair.second) font.kerning.push_back({uint64_t(a) << 32 | b, float(amount / font.file.units)});
        }
    }

    std::vector<Icon> icons;
    std::vector<size_t> icon_cells;
    std::vector<std::filesystem::path> paths;
    for (const auto& entry : std::filesystem::directory_iterator(icons_folder))
        if (entry.path().extension() == ".svg") paths.push_back(entry.path());
    std::sort(paths.begin(), paths.end());
    for (const auto& path : paths) {
        Icon icon;
        if (!load_icon(path.string(), icon, error)) return fail(error);
        double x0, y0, x1, y1;
        if (!bounds(icon.shape, x0, y0, x1, y1)) return fail(path.string() + " is empty");
        icon_cells.push_back(add_cell(icon.shape, x0, y0, x1, y1, icon.size, kIconPixels, false));
        icons.push_back(std::move(icon));
    }

    // Place the tallest cells first, in rows.
    std::vector<size_t> order(cells.size());
    for (size_t i = 0; i < order.size(); ++i) order[i] = i;
    std::stable_sort(order.begin(), order.end(), [&](size_t a, size_t b) { return cells[a].h > cells[b].h; });
    int x = 0, y = 0, row = 0;
    for (size_t i : order) {
        Cell& c = cells[i];
        if (x + c.w > kAtlasWidth) x = 0, y += row, row = 0;
        c.x = x, c.y = y;
        x += c.w;
        row = std::max(row, c.h);
    }
    const int height = (y + row + 15) & ~15;
    std::vector<uint16_t> image(size_t(kAtlasWidth) * size_t(height), 0);

    std::atomic<size_t> next{0};
    auto work = [&] {
        for (size_t i; (i = next++) < cells.size();) {
            const Cell& c = cells[i];
            for (int py = 0; py < c.h; ++py)
                for (int px = 0; px < c.w; ++px) {
                    const Point p{c.left + (px + 0.5) * c.per_pixel, c.top + c.flip * (py + 0.5) * c.per_pixel};
                    const double v = 0.5 - c.field->at(p) / c.reach * 0.5;
                    image[size_t(c.y + py) * kAtlasWidth + size_t(c.x + px)] = uint16_t(std::clamp(v, 0.0, 1.0) * 65535 + 0.5);
                }
        }
    };
    std::vector<std::thread> threads;
    for (unsigned i = 0; i < std::clamp(std::thread::hardware_concurrency(), 1u, 8u); ++i) threads.emplace_back(work);
    for (std::thread& t : threads) t.join();

    std::vector<uint8_t> out;
    put(out, ph::kAtlasMagic), put(out, ph::kAtlasVersion);
    put(out, uint32_t(kAtlasWidth)), put(out, uint32_t(height));
    auto put_place = [&](const Cell& c, double unit, double origin_x, double origin_y) {
        const double x0 = (c.left - origin_x) / unit, y0 = c.flip < 0 ? -c.top / unit : (c.top - origin_y) / unit;
        const double w = c.w * c.per_pixel / unit, h = c.h * c.per_pixel / unit;
        const float place[4] = {float(x0), float(y0), float(x0 + w), float(y0 + h)};
        const float uv[4] = {float(c.x) / kAtlasWidth, float(c.y) / float(height), float(c.x + c.w) / kAtlasWidth, float(c.y + c.h) / float(height)};
        return std::pair(std::to_array(place), std::to_array(uv));
    };
    for (FontOut& f : fonts) {
        put(out, float(f.file.ascent / f.file.units)), put(out, float(f.file.descent / f.file.units));
        put(out, uint32_t(f.glyphs.size())), put(out, uint32_t(f.kerning.size()));
        for (const GlyphOut& g : f.glyphs) {
            put(out, g.character), put(out, float(g.advance));
            std::array<float, 4> place{}, uv{};
            if (g.cell != SIZE_MAX) std::tie(place, uv) = put_place(cells[g.cell], f.file.units, 0, 0);
            for (float v : place) put(out, v);
            for (float v : uv) put(out, v);
        }
        for (auto [pair, amount] : f.kerning) put(out, uint32_t(pair >> 32)), put(out, uint32_t(pair)), put(out, amount);
    }
    put(out, uint32_t(icons.size()));
    for (size_t i = 0; i < icons.size(); ++i) {
        put(out, uint32_t(icons[i].name.size()));
        for (char c : icons[i].name) put(out, c);
        const auto [place, uv] = put_place(cells[icon_cells[i]], icons[i].size, icons[i].x, icons[i].y);
        for (float v : uv) put(out, v);
        for (float v : place) put(out, v);
    }
    if (out.size() % 2) put(out, uint8_t(0));
    const size_t head = out.size();
    out.resize(head + image.size() * 2);
    std::memcpy(out.data() + head, image.data(), image.size() * 2);
    std::ofstream file(argv[3], std::ios::binary);
    file.write(reinterpret_cast<const char*>(out.data()), std::streamsize(out.size()));
    if (!file) return fail(std::string("Could not write ") + argv[3]);
    size_t glyphs = 0;
    for (const FontOut& f : fonts) glyphs += f.glyphs.size();
    printf("Interface atlas: %zu letters, %zu icons, %d x %d\n", glyphs, icons.size(), kAtlasWidth, height);
    return 0;
}
