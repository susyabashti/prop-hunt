// Draws the studio's film, one moment at a time. It needs nothing else of the game, because it runs while all of that loads.
#pragma once
#import <Metal/Metal.h>

#include <memory>
#include <string>

#include "ui/opening.h"

namespace ph {

class OpeningFilm {
public:
    static constexpr MTLPixelFormat kFormat = MTLPixelFormatBGRA8Unorm;

    // `pictures` is the folder with hills.webp and logo.webp. Null on failure, and `error` says why. Can be called on any thread.
    static std::unique_ptr<OpeningFilm> create(id<MTLDevice> device, NSURL* shaders, const std::string& pictures, std::string& error);

    // Fills `target` with the film. Where the game is to be seen, it is left see-through, with premultiplied colours.
    void draw(id<MTLCommandBuffer> commands, const OpeningLook& look, id<MTLTexture> target);
    // Draws it over a picture of the game, which has the same format, and waits until that is done.
    void draw_over(const OpeningLook& look, id<MTLTexture> game);

private:
    id<MTLTexture> own(id<MTLTexture> __strong& kept, id<MTLTexture> like, bool many, bool read);
    id<MTLBuffer> corners(const std::vector<GpuFilmCorner>& all);

    id<MTLDevice> device_;
    id<MTLCommandQueue> queue_;                   // Only for draw_over.
    id<MTLRenderPipelineState> shapes_, screen_, over_;
    id<MTLTexture> hills_, logo_;
    id<MTLTexture> ninja_, ninja_soft_, soft_, finished_;  // As large as the screen. Those that are soft have four samples in each pixel.
};

}  // namespace ph
