// Works out what the camera sees and fills in the per-frame numbers the shaders need.
#pragma once
#include "render/detail.h"
#include "scene/scene.h"

namespace ph {

struct CameraPose {
    float3 position;
    float yaw = 0;    // Radians, turning left is positive. 0 looks along -Z.
    float pitch = 0;  // Radians, up is positive.
    float roll = 0;   // Radians, tipped to the left is positive.
    float field_of_view = 80;  // Horizontal degrees at 16:9.
    float hand_field_of_view = 62.7f;  // The same for the player's own weapon and hands. 37.8 degrees from top to bottom.
};

float3 look_direction(const CameraPose& pose);
float4x4 seen_from(const CameraPose& pose);  // From the world to the camera's own space.

constexpr float kShadowMargin = 0.08f;   // Each shadow map covers this much more than the view needs.
constexpr float kShadowReach = 40.f;     // Metres towards the sun that shadows can fall from.
constexpr float kNearPlane = 0.05f;
constexpr float kHandNearPlane = 0.02f;

// `previous` is the last frame's view-projection matrix, or null on the first frame. `shadow_points` is Detail's.
GpuFrame make_frame(const Scene& scene, const Look& look, const CameraPose& pose, float width, float height, float seconds,
                    uint32_t frame_number, const float4x4* previous, int shadow_points = Detail().shadow_points);

// Sun shadows of things that never move are drawn once and kept. Because each map covers a little more
// than the view needs, it stays good until the camera has moved through that margin.
class StillShadows {
public:
    explicit StillShadows(int points = Detail().shadow_points) : points_(points) {}
    // Puts the matrices to use into `f`. Bit i of the result says cascade i must be drawn again.
    // `wrong` has a bit for each map with a shadow that should no longer be there, and `missing` for each one that
    // could take over an object at rest. Those wait for a frame with nothing more pressing to draw.
    uint32_t update(GpuFrame& f, uint32_t frame_number, uint32_t wrong = 0, uint32_t missing = 0);

private:
    static constexpr float kLeadFrames = 8;  // How far ahead of a moving view a map is drawn, if it has the room.
    int points_;  // Across each map.
    float4x4 kept_[PH_CASCADES];
    float4x4 wanted_[PH_CASCADES];  // What the last frame would have drawn.
    uint32_t drawn_at_[PH_CASCADES] = {};
    bool have_ = false;
};

// Most things that can move lie still. Their shadows go into the kept maps as well, until something touches them.
class RestingShadows {
public:
    // Looks for things that moved, changed or came to rest. Call once a frame, before StillShadows::update().
    void watch(const Scene& scene);
    uint32_t wrong() const { return wrong_; }
    uint32_t missing() const { return missing_; }
    // Kept map `cascade` is drawn again, with everything that is at rest.
    void redrawn(int cascade);
    bool at_rest(size_t instance) const { return things_[instance].frames >= kRestFrames; }
    // Whether the kept map already has the shadow of this object, as it is now.
    bool kept(size_t instance, int cascade) const { return things_[instance].maps >> cascade & 1; }

    static constexpr uint32_t kRestFrames = 30;

private:
    struct Thing {
        float4x4 transform;
        uint32_t mesh = 0, frames = 0, maps = 0;  // How long it has been at rest, and which kept maps have it.
        bool shown = false;
    };
    std::vector<Thing> things_;
    uint32_t wrong_ = 0, missing_ = 0;
};

// One bit for each lamp whose light reaches the object. The renderer skips the others for that object.
uint32_t lamps_reaching(const Scene& scene, const Instance& object);

// Fills `out` with the instances a view can see. `matrix` is the view or shadow matrix.
struct Culler {
    float4 planes[6];
    int count = 0;
    static Culler for_camera(const float4x4& view_projection);
    static Culler for_shadow(const float4x4& shadow_matrix);
    bool sees(float3 centre, float radius) const {
        for (int i = 0; i < count; ++i)
            if (dot(planes[i], float4(centre, 1)) < -radius) return false;
        return true;
    }
};

}  // namespace ph
