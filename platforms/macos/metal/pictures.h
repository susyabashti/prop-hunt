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
    // Everyone who loads the same picture may get the same texture.
    id<MTLTexture> load(const ImageFile& image, NSError** error, bool small = false) const;

private:
    id<MTLTexture> load_packed(const ImageFile& image, bool small) const;
    id<MTLDevice> device_;
    NSURL* packed_;
    MTKTextureLoader* originals_;
};

// The smaller sizes of a texture, in the background. Wait for `made` before drawing with it.
void make_smaller_copies(id<MTLTexture> texture, id<MTLCommandQueue> queue, dispatch_group_t made);

// The same for a picture of the interface, whose colours have their alpha multiplied in.
class InterfacePicture {
public:
    explicit InterfacePicture(NSURL* file);
    bool readable() const { return width_ > 0; }  // Only the start of the file was looked at.
    // The compressed copy if there is one. Otherwise unpacks the original, and `queue` makes its smaller sizes. That
    // happens later, so wait for `made` before drawing with it.
    id<MTLTexture> load(id<MTLDevice> device, NSURL* packed, id<MTLCommandQueue> queue, dispatch_group_t made) const;
    bool pack(id<MTLCommandQueue> queue, NSURL* packed, bool& fresh, float& worst) const;  // False after saying what went wrong.

private:
    id<MTLTexture> unpack(id<MTLCommandQueue> queue, dispatch_group_t made) const;
    NSURL* packed_file(NSURL* packed) const;
    NSString* name_;
    NSData* data_;
    size_t width_ = 0, height_ = 0;
};

// Compresses the pictures of every model in `content`, and those of the interface unless that is nil. Leaves out what
// `packed` holds already. False if one failed.
bool pack_pictures(NSURL* content, NSURL* interface, NSURL* packed);

}  // namespace ph
