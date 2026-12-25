#include "metal/finish_painter.h"

#include <algorithm>

#include "scene/scene.h"

namespace ph {
namespace {

constexpr size_t kPainters = 3;       // Paintings on the way at once while loading. Each needs some 150 MB until it is done.
constexpr double kGentle = 0.002;     // Seconds of the graphics chip at a time, while a match is on screen.
constexpr double kRest = 0.006;       // And the pause after that.
constexpr NSUInteger kFewestRows = 32;
constexpr MTLPixelFormat kFormats[3] = {MTLPixelFormatRGBA8Unorm_sRGB, MTLPixelFormatRGBA8Unorm, MTLPixelFormatRGBA8Unorm};

// Leaves `why` alone if all went well.
void complete(id<MTLCommandBuffer> commands, NSError* __strong* why) {
    [commands commit];
    [commands waitUntilCompleted];
    if (commands.error) *why = commands.error;
}

}  // namespace

// What a painting is made from. Loading the next one into it keeps whatever both share.
struct FinishPainter::Sources {
    std::shared_ptr<const ImageFile> marks_file, detail_file, art_file;
    std::shared_ptr<const PaintShape> shape;
    id<MTLTexture> marks, detail, art;
    id<MTLBuffer> vertices, zones, indices;
    NSUInteger corners = 0;
};

bool FinishPainter::start(id<MTLDevice> device, id<MTLLibrary> library, NSError** e) {
    device_ = device;
    queue_ = [device newCommandQueue];
    queue_.label = @"Painting";
    const auto pipeline = [&](NSString* vertex, NSString* fragment) {
        MTLRenderPipelineDescriptor* d = [MTLRenderPipelineDescriptor new];
        d.label = fragment;
        d.vertexFunction = [library newFunctionWithName:vertex];
        d.fragmentFunction = [library newFunctionWithName:fragment];
        for (NSUInteger i = 0; i < 3; ++i) d.colorAttachments[i].pixelFormat = kFormats[i];
        return [device newRenderPipelineStateWithDescriptor:d error:e];
    };
    paint_ = pipeline(@"paint_vertex", @"paint_fragment");
    if (paint_) fill_ = pipeline(@"paint_fill_vertex", @"paint_fill_fragment");
    return fill_ != nil;
}

bool FinishPainter::load(const Painting& painting, const PictureLoader& pictures, Sources& out, NSError** e) const {
    const auto picture = [&](const std::shared_ptr<const ImageFile>& file, std::shared_ptr<const ImageFile>& known, id<MTLTexture> __strong& texture) {
        if (file != known) texture = file ? pictures.load(*file, e) : nil;
        known = file;
        return !file || texture;
    };
    if (!picture(painting.marks, out.marks_file, out.marks) || !picture(painting.detail, out.detail_file, out.detail) || !picture(painting.art, out.art_file, out.art)) return false;
    if (painting.shape == out.shape) return true;
    out.shape = painting.shape;
    const PaintShape& s = *painting.shape;
    const auto buffer = [&](const auto& v) { return [device_ newBufferWithBytes:v.data() length:v.size() * sizeof v[0] options:MTLResourceStorageModeShared]; };
    out.vertices = buffer(s.vertices);
    out.zones = s.zones.empty() ? out.vertices : buffer(s.zones);  // Gloves have none, and then nobody looks.
    out.indices = buffer(s.indices);
    out.corners = s.indices.size();
    return true;
}

PaintedSheets FinishPainter::blank_sheets(NSUInteger size) const {
    PaintedSheets sheets;
    for (size_t i = 0; i < 3; ++i) {
        MTLTextureDescriptor* d = [MTLTextureDescriptor texture2DDescriptorWithPixelFormat:kFormats[i] width:size height:size mipmapped:NO];
        d.usage = MTLTextureUsageRenderTarget | MTLTextureUsageShaderRead;
        d.storageMode = MTLStorageModePrivate;
        sheets[i] = [device_ newTextureWithDescriptor:d];
    }
    return sheets;
}

void FinishPainter::paint_rows(id<MTLCommandBuffer> commands, const Painting& painting, const Sources& sources, const PaintedSheets& sheets, NSUInteger first, NSUInteger last) const {
    MTLRenderPassDescriptor* d = [MTLRenderPassDescriptor renderPassDescriptor];
    for (NSUInteger i = 0; i < 3; ++i) {
        d.colorAttachments[i].texture = sheets[i];
        d.colorAttachments[i].loadAction = first == 0 ? MTLLoadActionClear : MTLLoadActionLoad;
        d.colorAttachments[i].clearColor = MTLClearColorMake(0, 0, 0, 0);
        d.colorAttachments[i].storeAction = MTLStoreActionStore;
    }
    const float size = float(painting.size);
    id<MTLRenderCommandEncoder> pass = [commands renderCommandEncoderWithDescriptor:d];
    pass.label = @"Paint";
    [pass setRenderPipelineState:paint_];
    [pass setCullMode:MTLCullModeNone];  // Mirrored islands lie the other way round.
    [pass setScissorRect:{0, first, NSUInteger(painting.size), last - first}];
    [pass setVertexBuffer:sources.vertices offset:0 atIndex:0];
    [pass setVertexBytes:&painting.rules length:sizeof painting.rules atIndex:1];
    [pass setVertexBuffer:sources.zones offset:0 atIndex:2];
    [pass setFragmentBytes:&painting.rules length:sizeof painting.rules atIndex:1];
    [pass setFragmentBytes:&size length:sizeof size atIndex:3];
    [pass setFragmentTexture:sources.marks atIndex:0];
    [pass setFragmentTexture:sources.detail atIndex:1];
    [pass setFragmentTexture:sources.art ?: sources.marks atIndex:2];  // Without artwork nobody looks at the last one.
    [pass drawIndexedPrimitives:MTLPrimitiveTypeTriangle indexCount:sources.corners indexType:MTLIndexTypeUInt32 indexBuffer:sources.indices indexBufferOffset:0];
    [pass endEncoding];
}

PaintedSheets FinishPainter::finish(id<MTLCommandBuffer> commands, const PaintedSheets& sheets) const {
    PaintedSheets out;
    MTLRenderPassDescriptor* p = [MTLRenderPassDescriptor renderPassDescriptor];
    for (size_t i = 0; i < 3; ++i) {
        const NSUInteger size = sheets[i].width;
        MTLTextureDescriptor* d = [MTLTextureDescriptor texture2DDescriptorWithPixelFormat:kFormats[i] width:size height:size mipmapped:YES];
        d.usage = MTLTextureUsageRenderTarget | MTLTextureUsageShaderRead;
        d.storageMode = MTLStorageModePrivate;
        // Halves the memory. finish_painter_test measures how much of the picture that costs. M2 and later can do this.
        if ([device_ supportsFamily:MTLGPUFamilyApple8]) d.compressionType = MTLTextureCompressionTypeLossy;
        out[i] = [device_ newTextureWithDescriptor:d];
        p.colorAttachments[i].texture = out[i];
        p.colorAttachments[i].loadAction = MTLLoadActionDontCare;
        p.colorAttachments[i].storeAction = MTLStoreActionStore;
    }
    id<MTLRenderCommandEncoder> pass = [commands renderCommandEncoderWithDescriptor:p];
    pass.label = @"Fill the gaps";
    [pass setRenderPipelineState:fill_];
    for (NSUInteger i = 0; i < 3; ++i) [pass setFragmentTexture:sheets[i] atIndex:i];
    [pass drawPrimitives:MTLPrimitiveTypeTriangle vertexStart:0 vertexCount:3];
    [pass endEncoding];
    id<MTLBlitCommandEncoder> blit = [commands blitCommandEncoder];
    for (id<MTLTexture> t : out) [blit generateMipmapsForTexture:t];
    [blit endEncoding];
    return out;
}

std::vector<PaintedSheets> FinishPainter::paint_all(std::span<const std::shared_ptr<const Painting>> paintings, const PictureLoader& pictures, NSError** e) const {
    // A weapon in hand and the same one carried are painted from the same pictures, so those are loaded once for both.
    std::map<const PaintShape*, std::vector<size_t>> by_shape;
    for (size_t i = 0; i < paintings.size(); ++i) by_shape[paintings[i]->shape.get()].push_back(i);
    std::vector<std::vector<size_t>> groups;
    for (auto& [shape, members] : by_shape) groups.push_back(std::move(members));

    std::vector<PaintedSheets> out(paintings.size());
    std::vector<NSError*> problems(groups.size());
    std::atomic<size_t> next = 0;
    PaintedSheets* const sheets = out.data();
    NSError* __strong* const problem = problems.data();
    std::atomic<size_t>* const turn = &next;
    const std::vector<size_t>* const all = groups.data();
    const size_t count = groups.size();
    dispatch_apply(std::min(kPainters, count), DISPATCH_APPLY_AUTO, ^(size_t) {
        std::map<int, PaintedSheets> blanks;  // One of each size, used again and again.
        for (size_t g; (g = (*turn)++) < count;)
            @autoreleasepool {
                NSError* why = nil;
                Sources sources;
                id<MTLCommandBuffer> commands = [this->queue_ commandBuffer];
                bool good = true;
                for (size_t i : all[g]) {
                    const Painting& p = *paintings[i];
                    if (!(good = this->load(p, pictures, sources, &why))) break;
                    if (!blanks.contains(p.size)) blanks[p.size] = this->blank_sheets(NSUInteger(p.size));
                    this->paint_rows(commands, p, sources, blanks[p.size], 0, NSUInteger(p.size));
                    sheets[i] = this->finish(commands, blanks[p.size]);
                }
                if (good) complete(commands, &why);
                problem[g] = why;
            }
    });
    for (NSError* why : problems)
        if (why) {
            if (e) *e = why;
            return {};
        }
    return out;
}

PaintedSheets FinishPainter::paint_gently(const Painting& painting, const PictureLoader& pictures, const std::atomic<bool>& stop, NSError** e) const {
    Sources sources;
    if (!load(painting, pictures, sources, e)) return {};
    const PaintedSheets blank = blank_sheets(NSUInteger(painting.size));
    const NSUInteger size = NSUInteger(painting.size);
    NSUInteger rows = kFewestRows;
    NSError* why = nil;
    for (NSUInteger row = 0; row < size && !why;) {
        if (stop) return {};
        const NSUInteger last = std::min(size, row + rows);
        double took = 0;
        @autoreleasepool {
            id<MTLCommandBuffer> commands = [queue_ commandBuffer];
            paint_rows(commands, painting, sources, blank, row, last);
            complete(commands, &why);
            took = commands.GPUEndTime - commands.GPUStartTime;
        }
        row = last;
        rows = std::max(kFewestRows, NSUInteger(double(rows) * std::clamp(kGentle / std::max(took, 1e-5), 0.25, 2.0)));
        [NSThread sleepForTimeInterval:kRest];
    }
    PaintedSheets out;
    if (!why) @autoreleasepool {
        id<MTLCommandBuffer> commands = [queue_ commandBuffer];
        out = finish(commands, blank);
        complete(commands, &why);
    }
    if (!why) return out;
    if (e) *e = why;
    return {};
}

size_t FinishPainter::size_of(const PaintedSheets& sheets) {
    size_t bytes = 0;
    for (id<MTLTexture> t : sheets) bytes += t.allocatedSize;
    return bytes;
}

}  // namespace ph
