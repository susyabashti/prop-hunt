// Bounced light, which takes seconds to work out. The build does it once for every map and keeps the result, so
// that a map opens without waiting for it.
#pragma once
#import <Metal/Metal.h>

#include <array>
#include <span>
#include <string>

#include "render/eye.h"
#include "render/view.h"
#include "scene/scene.h"

namespace ph {

constexpr int kReflectionLevels = 7;
constexpr NSUInteger kReflectionSize = 256;
constexpr uint32_t kBakeBounces = 4, kBakeRays = 64;
// How many batches of rays each bounce gets. The last one is what the game shows, so it gets the most: the bounces
// before it are averaged over once more, which evens them out. By hand it takes longer.
constexpr uint32_t kEarlyBatches = PH_RAYS_BY_HAND ? 1 : 4, kLastBatches = PH_RAYS_BY_HAND ? 5 : 12;

// Everything stored about the light around the scene at one time of day.
struct StoredLight {
    id<MTLTexture> bounce[3], reflection;
    float brightness = 1;  // Where the reflection image was taken.
    BrightnessMap map;
};

// What the light is worked out from, besides the scene itself. One for each phase.
std::array<GpuFrame, kPhaseCount> bake_frames(const Scene& scene);

// The file for the light of this scene. It is named after everything that the light depends on, so a changed map
// or shader never finds old light.
NSURL* light_file(NSURL* folder, const Scene& scene, const std::array<GpuFrame, kPhaseCount>& frames);

// Fills `lights`, which already have their textures. False if there is no such file or it is not whole.
bool read_light(id<MTLCommandQueue> queue, NSURL* file, const Scene& scene, std::span<StoredLight, kPhaseCount> lights);
bool write_light(id<MTLCommandQueue> queue, NSURL* file, std::span<const StoredLight, kPhaseCount> lights, std::string& error);

// Works out the light of every map in `content`, and of the place behind the menus, that `packed` does not hold yet, and removes light that nothing
// uses any more. False if one failed.
bool pack_light(const std::string& content, NSURL* shaders, NSURL* packed);

}  // namespace ph
