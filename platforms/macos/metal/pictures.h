// Pictures on surfaces, kept in ASTC, a compressed format that Apple GPUs read directly. It takes a quarter of
// the memory. Compressing is slow, so it happens once, when the app is built.
#pragma once
#import <Metal/Metal.h>
#import <MetalKit/MetalKit.h>

#include <string>
#include <vector>

#include "scene/scene.h"

namespace ph {

// What a players' copy of the game has inside its models in place of each original picture, because nothing would read
// that. It says how to find the compressed copy, and the light that was worked out with the picture.
// tools/players_copy.py writes it.
struct PictureStandIn {
    char mark[16];
    uint8_t names[2][16];  // What the compressed copy is named after, if the picture holds measurements, and colours.
    uint8_t whole[32];     // The SHA-256 of the original.
};
static_assert(sizeof(PictureStandIn) == 80);
// False if this is a real picture.
bool read_stand_in(const SharedBytes& file, PictureStandIn& out);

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

// The close-ups of cloth and leather, one layer for each, from the app's folder `resources`. Compressed if the build did that.
// One plain layer if the file cannot be read.
id<MTLTexture> load_fabrics(id<MTLDevice> device, NSURL* resources);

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

// Compresses the pictures of every model in `content`, its fabrics, and the pictures of the interface unless that is nil. Leaves out what
// `packed` holds already. False if one failed.
bool pack_pictures(NSURL* content, NSURL* interface, NSURL* packed);

}  // namespace ph
