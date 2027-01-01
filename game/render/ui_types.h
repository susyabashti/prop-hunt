// One shape of the interface, as the drawing code sends it to the GPU. Everything on screen is made
// of these: boxes, soft shadows, rings, letters, icons and pictures. All sizes are in pixels.
#pragma once
#include "core/shader_compat.h"
#ifndef __METAL_VERSION__
#include <cstdint>
#endif

PH_SHARED_BEGIN

#define PH_UI_BOX 0      // Rounded box: fill, outline inside the edge, light top and dark bottom.
#define PH_UI_SHADOW 1   // Soft shadow of a rounded box. Nothing is drawn where the box itself is.
#define PH_UI_GLOW 2     // Soft light from the edges of a box inwards.
#define PH_UI_ARC 3      // Part of a ring with round ends.
#define PH_UI_LETTER 4   // A letter or icon from the atlas.
#define PH_UI_PICTURE 5  // A picture, cut to a rounded box.
#define PH_UI_VEIL 6     // Everything except a rounded box: the fill of a box, turned inside out.

#define PH_UI_PICTURE_SLOTS 120  // Metal has room for 128 in a pass, with the two that ui.metal needs besides.

struct UiShape {
    float4 rect;      // Centre x and y, half width and half height.
    float4 turn;      // Cosine and sine of its rotation, opacity, 1 to show the blurred world behind the fill.
    float4 clip;      // Left, top, right and bottom of the area it may draw in.
    float4 form;      // Box and picture: corner radii from top left, clockwise. Letter: place in the atlas.
                      // Arc: radius, half thickness, where it starts and how far it runs, in radians from the top.
    float4 edge;      // Outline width, softness, height of the light top, height of the dark bottom.
    float4 extra;     // Shadow: offset and half size of the box that casts it. Letter: pixels per unit of distance.
                      // Picture: place in the image. Box with the world behind it: blur level, brightness, colour strength.
    uint32_t fill;      // Colours are 0xAABBGGRR in the same encoding as the finished picture.
    uint32_t fill_low;  // The colour at the bottom edge, or on the right.
    uint32_t line;      // Outline colour.
    uint32_t top;       // Colour of the light top.
    uint32_t bottom;    // Colour of the dark bottom.
    uint32_t kind;
    uint32_t picture;   // Slot. The top bit draws only its outline, filled with one colour. The next one colours what is white in it.
    uint32_t sideways;  // 1 when fill changes from left to right.
};

struct UiFrame {
    float4 screen;    // Width, height, 1/width, 1/height.
};

PH_SHARED_END
