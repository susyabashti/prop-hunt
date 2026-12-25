// What each prop is made of, and the small solid shapes it breaks into: staves, shards, gears, straw and so on.
// Also confetti, comic stars and empty cartridges.
#pragma once
#include <array>
#include <vector>

#include "scene/scene.h"
#include "sim/solids.h"

namespace ph {

enum class PieceShape : uint8_t {
    kPlank, kStave, kSplinter, kShard, kGlass, kPlate, kGear, kCoin, kScrap, kStraw, kLump, kLeaf, kPaper, kFluff,
    kConfetti, kStar, kSmallCase, kRifleCase, kPistolCase, kShotshell,
    kCount
};

struct Substance {
    PieceShape shape = PieceShape::kLump;
    uint32_t colour = 0;  // As on screen, 0xRRGGBB.
    bool metal = false;
};

struct Matter {
    const char* id;
    Substance parts[3];   // About half of the pieces are the first, and a quarter each of the others.
    uint32_t liquid = 0;  // What was inside, or 0.
};

// For a form, by its place in form_table().
const Matter& matter_of(int form);

// Every piece as shapes in a scene. Make it before the renderer is made.
class PieceShapes {
public:
    explicit PieceShapes(Scene& scene);

    uint32_t mesh(PieceShape shape, uint32_t pick) const {
        const std::vector<uint32_t>& all = meshes_[size_t(shape)];
        return all[pick % all.size()];
    }
    // The material for one of a form's three substances.
    uint32_t material(int form, int part) const { return substances_ + uint32_t(form * 3 + part); }
    // Chips off the map itself, by what it is made of there.
    Substance chip(Material m) const { return chips_[size_t(m)]; }
    uint32_t chip_material(Material m) const { return chip_materials_ + uint32_t(m); }
    static float size_of(PieceShape shape);  // Its longest side in metres, before it is scaled.

    uint32_t confetti[6], star, brass, shell_red;  // Materials.

private:
    uint32_t cut(const std::vector<float2>& outline, float thickness, float bevel, float bend, float dome, bool smooth);
    uint32_t paint(Substance s, float glow = 0);

    Scene& scene_;
    std::array<std::vector<uint32_t>, size_t(PieceShape::kCount)> meshes_;
    uint32_t substances_ = 0;
    uint32_t chip_materials_ = 0;
    static const Substance chips_[];
};

}  // namespace ph
