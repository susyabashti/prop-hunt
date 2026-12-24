// Draws a Scene with Metal.
#pragma once
#import <Metal/Metal.h>
#import <QuartzCore/QuartzCore.h>

#include <functional>
#include <memory>
#include <string>
#include <vector>

#include "render/view.h"

namespace ph {

enum Pass { kPassShadows, kPassDepth, kPassOcclusion, kPassAir, kPassMain, kPassBloom, kPassFinal, kPassBend, kPassCount };
extern const char* const kPassNames[kPassCount];

struct FrameTiming {
    double cpu_ms = 0;             // Preparing and submitting the frame.
    double gpu_ms = 0;             // From the GPU starting this frame to finishing it.
    double gpu_end = 0;            // When the GPU finished, in seconds. Used to measure throughput.
    double pass_ms[kPassCount] = {};
    uint32_t draws = 0;            // Main pass only.
    uint64_t triangles = 0;        // Main pass only.
    uint64_t shadow_triangles = 0;
};

class Renderer {
public:
    // `output` is the pixel format of the textures passed to draw().
    static std::unique_ptr<Renderer> create(id<MTLDevice> device, NSURL* shaders, const Scene& scene,
                                            MTLPixelFormat output, std::string& error);
    virtual ~Renderer() = default;
    virtual void resize(uint32_t width, uint32_t height) = 0;
    // Draws one frame. `drawable` is shown when the frame is ready, or pass nil to only draw.
    virtual void draw(const Scene& scene, const CameraPose& pose, float seconds, id<MTLTexture> target,
                      id<CAMetalDrawable> drawable, std::function<void(const FrameTiming&)> done) = 0;
    virtual void wait_until_idle() = 0;
    virtual double bake_seconds() const = 0;
};

}  // namespace ph
