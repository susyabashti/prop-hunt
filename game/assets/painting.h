// Surfaces the game paints itself: which finish, how worn, and on what. The rules are in render/paint.h.
#pragma once
#include <memory>
#include <span>
#include <string>
#include <string_view>
#include <vector>

#include "core/json.h"
#include "render/gpu_types.h"
#include "render/paint.h"
#include "scene/scene.h"

namespace ph {

// One player's choice for a weapon or for their gloves. Ids can come from another player's machine, so they are
// only ever looked up, never made into a file name.
struct SkinChoice {
    std::string id;    // Empty for a plain weapon, or for the gloves the Hunter owns.
    float wear = 0;    // 0 factory new to 1 battle-scarred.
    int pattern = 0;   // 0 to 999. Some finishes come out differently for each.
};

// The shape a painting is made on.
struct PaintShape {
    std::vector<GpuVertex> vertices;
    std::vector<uint8_t> zones;  // One for each vertex, or empty for gloves.
    std::vector<uint32_t> indices;
};

// Everything needed to paint one surface. The result is three pictures, as Painted in render/paint.h says.
struct Painting {
    PaintRules rules = {};
    std::shared_ptr<const PaintShape> shape;
    std::shared_ptr<const ImageFile> marks;   // Red open, green edges, blue crevices, or the zone on gloves.
    std::shared_ptr<const ImageFile> detail;  // Red and green the slope of engraved things, blue their depth.
    std::shared_ptr<const ImageFile> art;     // Null when the finish has none. Colours, or one height for engraving.
    int size = 2048;                          // Texels along each side of the pictures.
};

// Every material, finish and pair of gloves, from content/weapons/looks.json.
class Looks {
public:
    struct Plan {
        PaintRules rules = {};
        std::string art;       // The name of its artwork, or empty.
        std::string gloves;    // Which model of glove. Empty for a weapon.
        float4 shift[4] = {};  // For GpuMaterial.
    };

    static bool read(std::string_view text, Looks& out, std::string& error);

    // A finish nobody knows leaves the weapon plain. False when the weapon itself is not in the list.
    bool weapon(std::string_view id, const SkinChoice& skin, Plan& out) const;
    // Gloves nobody knows give the Hunter's own, and a Hunter nobody knows counts as the first.
    Plan gloves(const SkinChoice& skin, std::string_view hunter) const;
    // The id of that Hunter if there is one, or of the first. Safe to use in a file name.
    const std::string& hunter(std::string_view id) const { return owner(id)["id"].text; }

private:
    const Json& owner(std::string_view hunter) const;
    Json root_;
};

}  // namespace ph
