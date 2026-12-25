#include "ui/atlas.h"

#include <cstring>

namespace ph {
namespace {

struct Reader {
    const uint8_t* at;
    const uint8_t* end;
    bool ok = true;
    template <typename T>
    T next() {
        T v{};
        if (size_t(end - at) < sizeof(T)) return ok = false, v;
        std::memcpy(&v, at, sizeof(T));
        at += sizeof(T);
        return v;
    }
    float2 pair() {
        const float x = next<float>(), y = next<float>();
        return {x, y};
    }
};

}  // namespace

bool Atlas::read(const uint8_t* bytes, size_t size, std::string& error) {
    Reader r{bytes, bytes + size};
    if (r.next<uint32_t>() != kAtlasMagic || r.next<uint32_t>() != kAtlasVersion) return error = "The interface atlas was made by another version of the game", false;
    width_ = r.next<uint32_t>();
    height_ = r.next<uint32_t>();
    for (FontData& f : fonts_) {
        f = {};
        f.ascent = r.next<float>();
        f.descent = r.next<float>();
        const uint32_t glyphs = r.next<uint32_t>(), pairs = r.next<uint32_t>();
        for (uint32_t i = 0; i < glyphs && r.ok; ++i) {
            const uint32_t character = r.next<uint32_t>();
            AtlasGlyph g;
            g.advance = r.next<float>();
            g.lo = r.pair(), g.hi = r.pair(), g.uv_lo = r.pair(), g.uv_hi = r.pair();
            f.glyphs.emplace(character, g);
        }
        for (uint32_t i = 0; i < pairs && r.ok; ++i) {
            const uint64_t left = r.next<uint32_t>(), right = r.next<uint32_t>();
            f.kerning.emplace(left << 32 | right, r.next<float>());
        }
        if (r.ok && !f.glyphs.count('?')) return error = "The interface atlas has no question mark", false;
    }
    icons_.assign(1, {});
    names_.clear();
    const uint32_t icons = r.next<uint32_t>();
    for (uint32_t i = 0; i < icons && r.ok; ++i) {
        const uint32_t length = r.next<uint32_t>();
        std::string name;
        for (uint32_t k = 0; k < length && r.ok; ++k) name += char(r.next<uint8_t>());
        AtlasIcon icon;
        icon.uv_lo = r.pair(), icon.uv_hi = r.pair(), icon.lo = r.pair(), icon.hi = r.pair();
        names_[name] = IconId(icons_.size());
        icons_.push_back(icon);
    }
    while ((r.at - bytes) % 2) r.next<uint8_t>();
    if (!r.ok || size_t(r.end - r.at) < size_t(width_) * height_ * 2) return error = "The interface atlas is cut off", false;
    pixels_ = reinterpret_cast<const uint16_t*>(r.at);
    return true;
}

bool Atlas::has(Font f, uint32_t character) const { return fonts_[size_t(f)].glyphs.count(character) > 0; }

const AtlasGlyph& Atlas::glyph(Font f, uint32_t character) const {
    static const AtlasGlyph nothing;
    const auto& glyphs = fonts_[size_t(f)].glyphs;
    auto it = glyphs.find(character);
    if (it == glyphs.end()) it = glyphs.find('?');
    return it == glyphs.end() ? nothing : it->second;
}

float Atlas::kerning(Font f, uint32_t left, uint32_t right) const {
    const auto& pairs = fonts_[size_t(f)].kerning;
    auto it = pairs.find(uint64_t(left) << 32 | right);
    return it == pairs.end() ? 0 : it->second;
}

IconId Atlas::find_icon(std::string_view name) const {
    auto it = names_.find(std::string(name));
    return it == names_.end() ? IconId(0) : it->second;
}

}  // namespace ph
