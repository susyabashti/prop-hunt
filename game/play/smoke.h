// Clouds of smoke that move like real ones. The air around each is worked out on a coarse grid, 60 times a second: a
// burst pushes it outwards, it rolls up at the edges, rises, and goes round walls and along the floor. How the smoke in
// it looks is in render/cloud.h.
//
// Only for show. Nothing in a match depends on it.
#pragma once
#include <functional>
#include <memory>
#include <vector>

#include "render/cloud.h"

namespace ph {

// How a cloud begins.
struct SmokeBurst {
    float3 middle, half;       // The shape that is full of smoke at once. It hides whatever is in there from the first moment.
    float3 colour = float3(1);
    float room = 1;            // How far it may spread beyond that shape, in metres.
    float force = 2;           // How fast it bursts outwards, in metres a second.
    float swells = 1.5f;       // How many times larger it gets while it bursts.
    float along_ground = 0;    // From 0, all round, to 1, outwards along the floor only.
    float rises = 1.6f;
    float thick = 14;          // How much smoke hides, across a cloud of the size of `half`.
    float billow = 1.15f;      // The size of its billows, compared with that of the cloud.
    float folds = 1;           // How deep the folds between them are.
    float carried = 0.5f;      // How far the air takes them along. A burst that swells a lot would draw them out to threads.
    float thins_from = 0.12f, gone_at = 0.82f;  // Seconds.
};

class Smoke {
public:
    // Whether a place is inside a wall or under the floor. Only asked while a burst is added.
    using Solid = std::function<bool(float3 at)>;

    Smoke();
    ~Smoke();
    void burst(const SmokeBurst& b, const Solid& solid = {});
    // Something as large as `radius` moves through the air and takes some along.
    void stir(float3 at, float radius, float3 velocity);
    // A bullet leaves a narrow gap that soon closes.
    void pierce(float3 from, float3 to);
    void clear();
    // `to_sun` is where the light comes from. A renderer may keep the clouds of the last two frames.
    const std::vector<std::shared_ptr<const SmokeCloud>>& update(float seconds, float3 to_sun);
    bool empty() const { return clouds_.empty(); }

private:
    class Cloud;
    class Helpers;
    std::vector<std::shared_ptr<Cloud>> clouds_;
    std::vector<std::shared_ptr<const SmokeCloud>> shown_;
    std::unique_ptr<Helpers> helpers_;
    uint32_t seed_ = 1;
};

}  // namespace ph
