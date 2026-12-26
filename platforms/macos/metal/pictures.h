// Pictures on surfaces, kept in ASTC, a compressed format that Apple GPUs read directly. It takes a quarter of
// the memory. Compressing is slow, so it happens once, when the app is built.
#pragma once
#import <Metal/Metal.h>
#import <MetalKit/MetalKit.h>

#include <string>
#include <vector>

#include "scene/scene.h"

namespace ph {

// Reads pictures into memory for the GPU. Can be used from many threads at once.
class PictureLoader {
public:
    // `packed` is a folder that pack_pictures() has filled.
    PictureLoader(id<MTLDevice> device, NSURL* packed);
    // The compressed copy if there is one. Otherwise unpacks the original, which is slower and takes four times
    // the memory. Null if it cannot be read. A `small` one has only the smallest sizes of the compressed copy.
    id<MTLTexture> load(const ImageFile& image, NSError** error, bool small = false) const;

private:
    id<MTLTexture> load_packed(const ImageFile& image, bool small) const;
    id<MTLDevice> device_;
    NSURL* packed_;
    MTKTextureLoader* originals_;
};

// Compresses the pictures of every model in `content` that `packed` does not hold yet. False if one failed.
bool pack_pictures(NSURL* content, NSURL* packed);

}  // namespace ph
