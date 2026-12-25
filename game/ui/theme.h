// Colours, sizes and timings of the interface, from art/screens/ui.json. Points on a 1440 x 900
// reference screen, and seconds.
#pragma once
#include <cstdint>

#include "core/math.h"

namespace ph {

// A colour as it looks in the finished picture, with an opacity.
struct Colour {
    float r = 0, g = 0, b = 0, a = 1;
    constexpr Colour with(float opacity) const { return {r, g, b, a * opacity}; }
    uint32_t packed() const {
        auto byte = [](float v) { return uint32_t(clamp(v, 0, 1) * 255.f + 0.5f); };
        return byte(r) | byte(g) << 8 | byte(b) << 16 | byte(a) << 24;
    }
};
constexpr Colour rgb(uint32_t hex) { return {float(hex >> 16 & 0xFF) / 255.f, float(hex >> 8 & 0xFF) / 255.f, float(hex & 0xFF) / 255.f, 1}; }
inline Colour mix(Colour a, Colour b, float t) { return {mix(a.r, b.r, t), mix(a.g, b.g, t), mix(a.b, b.b, t), mix(a.a, b.a, t)}; }

namespace theme {

constexpr float kWidth = 1440, kHeight = 900, kMargin = 32;

constexpr Colour kInk = rgb(0x2b1d16), kPaper = rgb(0xfff4de), kWell = rgb(0xf4e3c1), kLine = rgb(0xe2cda4), kMute = rgb(0x7a5f4b), kSun = rgb(0xffc23c);
constexpr Colour kHunter = rgb(0xe4502b), kHunterDeep = rgb(0x8f2a12), kProp = rgb(0x22a699), kPropDeep = rgb(0x0d5a54), kQuiet = rgb(0x7fe6da), kTrack = rgb(0xd9c5a0);
constexpr Colour kChoice = rgb(0xead5ab);          // Behind a row of choices, and empty bars on paper.
constexpr Colour kWhite = {1, 1, 1, 1}, kNone = {0, 0, 0, 0};
constexpr Colour kGloss = {1, 1, 1, 0.55f}, kWarmShade = {120 / 255.f, 60 / 255.f, 0, 0.18f};
constexpr Colour kSunHover = rgb(0xffd061), kPaperHover = rgb(0xfffaf0), kSunPressed = rgb(0xf3b02a), kPaperPressed = rgb(0xf4e3c1);
constexpr Colour kOffFill = rgb(0xe6d8bd), kOffLabel = rgb(0x756353), kOffLine = rgb(0xa8957d);
constexpr Colour kPadKey = rgb(0x4a3a30);

// Seconds.
constexpr float kPressDown = 0.09f, kPressUp = 0.22f, kPanelIn = 0.28f, kPanelOut = 0.14f, kChangeForm = 0.42f, kWhistleRing = 0.9f, kWhistleRingDelay = 0.35f, kHitMark = 0.12f,
                kFrenzyBanner = 0.6f;
constexpr float kSpringOvershoot = 0.1f;

// Team colours. Players who cannot tell the usual two apart can pick another pair.
struct TeamColours {
    Colour bright, deep;             // For small things, and for large panels behind light text.
    Colour quiet;                    // For icons on dark, see-through panels.
    Colour on_bright;                // Icons on the bright colour.
};
constexpr TeamColours kTeamColours[3][2] = {
    {{kHunter, kHunterDeep, rgb(0xff9b7a), kPaper}, {kProp, kPropDeep, kQuiet, kInk}},
    {{rgb(0xe0a106), rgb(0x6e4a00), rgb(0xffd566), kInk}, {rgb(0x3f7fe8), rgb(0x173f86), rgb(0x9cc4ff), kPaper}},
    {{rgb(0xd2322a), rgb(0x7d1512), rgb(0xff8f86), kPaper}, {rgb(0xf3efe6), rgb(0x47505c), rgb(0xffffff), kInk}},
};

// Each player keeps one of these for the whole match.
constexpr Colour kPlayers[12] = {rgb(0xffc23c), rgb(0xe2a93b), rgb(0x2b63c6), rgb(0x8b9560), rgb(0xc5352b), rgb(0x7fa3a8),
                                 rgb(0xd0703f), rgb(0x1f8f88), rgb(0xb5713a), rgb(0x6e7fa8), rgb(0xf2e2c4), rgb(0x8a4b2a)};
inline Colour player_colour(int i) { return kPlayers[((i % 12) + 12) % 12]; }

}  // namespace theme
}  // namespace ph
