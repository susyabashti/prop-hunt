// The order in which a shape's triangles are drawn. A graphics chip remembers the last few corners it worked out. When
// triangles that share corners follow one another, it works out each corner about once, and not for every triangle anew.
// The shape stays the same.
#pragma once
#include <cstdint>
#include <span>

#include "core/pages.h"
#include "scene/scene.h"

namespace ph {

// Puts the triangles of one shape, three indices each, in an order that uses corners again soon. After Sander, Nehab and
// Barczak, "Fast Triangle Reordering for Vertex Locality and Reduced Overdraw", 2007. Each triangle keeps its corners
// and the side it faces.
void arrange_triangles(std::span<uint32_t> indices);

// All of the scene's indices with every shape arranged. Glass is left as it is, since what is drawn last there covers the
// rest.
LongList<uint32_t> arranged_indices(const Scene& scene);

// How many corners a chip that remembers the last `remembered` ones works out for each triangle. 0.5 to 3.
float corners_per_triangle(std::span<const uint32_t> indices, uint32_t remembered = 16);

}  // namespace ph
