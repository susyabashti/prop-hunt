// Apple's MetalFX: makes a picture larger, and makes the picture between two others.
#pragma once
#import <Metal/Metal.h>

#include "core/math.h"

namespace ph {

// The pixels of every picture these two get and give. Colours are as for the screen, from 0 to 1.
constexpr MTLPixelFormat kPictureFormat = MTLPixelFormatRGBA16Float, kMotionFormat = MTLPixelFormatRG16Float, kSceneDepthFormat = MTLPixelFormatDepth32Float;

class Upscaler {
public:
    static bool works_on(id<MTLDevice> device);
    // Gets ready for pictures of this size. False if this Mac cannot. Going back to an earlier size is quick.
    bool fit(id<MTLDevice> device, NSUInteger from_width, NSUInteger from_height, NSUInteger to_width, NSUInteger to_height);
    MTLTextureUsage needs_from() const;  // What the two pictures must also be made for.
    MTLTextureUsage needs_to() const;
    void enlarge(id<MTLCommandBuffer> commands, id<MTLTexture> from, id<MTLTexture> to);

private:
    NSMutableDictionary* ready_ = [NSMutableDictionary dictionary];  // By size.
    id now_ = nil;
};

class FrameMaker {
public:
    static bool works_on(id<MTLDevice> device);
    // `width` and `height` are those of the pictures. What is known about their motion can be smaller.
    bool fit(id<MTLDevice> device, NSUInteger motion_width, NSUInteger motion_height, NSUInteger width, NSUInteger height);
    void forget() { now_ = nil; }
    MTLTextureUsage needs_picture() const;
    MTLTextureUsage needs_depth() const;
    MTLTextureUsage needs_motion() const;
    MTLTextureUsage needs_result() const;

    struct Between {
        id<MTLTexture> before, after;   // The two pictures, without the interface.
        id<MTLTexture> depth, motion;   // Of the later one. See render/motion.h.
        float seconds = 0;              // From one to the other.
        float4x4 view, projection;      // Of the later one.
        float near_plane = 0;
        bool fresh = false;             // Nothing from before these two counts any more.
    };
    void make(id<MTLCommandBuffer> commands, const Between& of, id<MTLTexture> into);

private:
    id now_ = nil;
};

}  // namespace ph
