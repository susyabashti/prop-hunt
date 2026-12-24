// Reads the small part of SVG the icon set uses: paths, circles and rounded rectangles, filled or
// drawn as lines with round ends, plus dashes.
#pragma once
#include <string>

#include "outline.h"

namespace atlas {

struct Icon {
    std::string name;
    double x = 0, y = 0, size = 24;  // The square the icon is drawn on.
    Shape shape;                     // Y down, in the same units.
};

bool load_icon(const std::string& path, Icon& out, std::string& error);

}  // namespace atlas
