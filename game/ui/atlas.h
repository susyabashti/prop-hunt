// The letters and icons the interface draws with. A tool builds them once, when the game is
// compiled, from content/ui/fonts and art/screens/icons (see tools/ui_atlas).
//
// The image does not hold pictures of letters. Each point holds the distance to the nearest edge, so
// one image stays sharp at every size and can also draw outlines and soft shadows.
#pragma once
#include <cstddef>
#include <cstdint>
#include <string>
#include <string_view>
#include <unordered_map>
#include <vector>

#include "core/math.h"

namespace ph {

enum class Font : uint8_t { kDisplay, kBody, kBodyBold, kBodyBlack, kCount };  // Lilita One, then Nunito 700, 800 and 900.
constexpr size_t kFontCount = size_t(Font::kCount);

// Pixels outside this many ems (or icon widths) from an edge all count as far away.
constexpr float kAtlasReach = 0.2f;
constexpr uint32_t kAtlasMagic = 0x49554850, kAtlasVersion = 1;  // The file starts with "PHUI".

struct AtlasGlyph {
    float advance = 0;              // In ems.
    float2 lo, hi;                  // Where the image sits around the pen, in ems, Y down.
    float2 uv_lo, uv_hi;            // Place in the image, 0 to 1. Equal when there is nothing to draw.
};
struct AtlasIcon {
    float2 uv_lo, uv_hi;
    float2 lo, hi;                  // Where the image sits around the icon's own square, 0 to 1 being the square.
};
using IconId = uint16_t;

class Atlas {
public:
    // Reads the file made by the tool. The bytes must stay alive while pixels() is in use.
    bool read(const uint8_t* bytes, size_t size, std::string& error);

    const AtlasGlyph& glyph(Font f, uint32_t character) const;  // A question mark when it is missing.
    bool has(Font f, uint32_t character) const;
    float kerning(Font f, uint32_t left, uint32_t right) const;
    float ascent(Font f) const { return fonts_[size_t(f)].ascent; }
    float descent(Font f) const { return fonts_[size_t(f)].descent; }

    IconId find_icon(std::string_view name) const;  // 0 when there is no such icon. Icon 0 draws nothing.
    const AtlasIcon& icon(IconId id) const { return icons_[id < icons_.size() ? id : 0]; }
    size_t icon_count() const { return icons_.size(); }

    uint32_t width() const { return width_; }
    uint32_t height() const { return height_; }
    const uint16_t* pixels() const { return pixels_; }  // One number each. Half way is the edge, more is inside.

private:
    struct FontData {
        float ascent = 0, descent = 0;
        std::unordered_map<uint32_t, AtlasGlyph> glyphs;
        std::unordered_map<uint64_t, float> kerning;
    };
    FontData fonts_[kFontCount];
    std::vector<AtlasIcon> icons_;
    std::unordered_map<std::string, IconId> names_;
    uint32_t width_ = 0, height_ = 0;
    const uint16_t* pixels_ = nullptr;
};

}  // namespace ph
