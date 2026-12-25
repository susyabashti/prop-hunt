// Reads the parts of a TrueType font the game needs: shapes, widths and kerning.
#pragma once
#include <cstdint>
#include <map>
#include <string>
#include <utility>
#include <vector>

#include "outline.h"

namespace atlas {

class FontFile {
public:
    // Returns false and fills `error` if the file cannot be used.
    bool load(const std::string& path, std::string& error);

    double units = 1000;                       // Font units in one em.
    double ascent = 0, descent = 0;            // In font units. Descent is positive.
    uint32_t glyph_for(uint32_t character) const;  // 0 when the font does not have it.
    double advance(uint32_t glyph) const;
    Shape shape(uint32_t glyph) const;         // Font units, Y up.
    // How much closer a pair of glyphs sits, in font units.
    std::map<std::pair<uint32_t, uint32_t>, double> kerning(const std::vector<uint32_t>& glyphs) const;

private:
    struct Table {
        size_t at = 0, size = 0;
    };
    uint8_t u8(size_t at) const { return at < data_.size() ? data_[at] : 0; }
    uint16_t u16(size_t at) const { return uint16_t(u8(at) << 8 | u8(at + 1)); }
    int16_t i16(size_t at) const { return int16_t(u16(at)); }
    uint32_t u32(size_t at) const { return uint32_t(u16(at)) << 16 | u16(at + 2); }
    void add_glyph(Shape& to, uint32_t glyph, const double (&m)[6], int depth) const;
    int coverage(size_t table, uint32_t glyph) const;
    int glyph_class(size_t table, uint32_t glyph) const;

    std::vector<uint8_t> data_;
    std::map<std::string, Table> tables_;
    std::map<uint32_t, uint32_t> characters_;
    size_t glyph_count_ = 0, wide_count_ = 0;
    bool long_offsets_ = false;
};

}  // namespace atlas
