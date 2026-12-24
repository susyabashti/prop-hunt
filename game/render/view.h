// Works out what the camera sees and fills in the per-frame numbers the shaders need.
#pragma once
#include "scene/scene.h"

namespace ph {

struct CameraPose {
    float3 position;
    float yaw = 0;    // Radians, turning left is positive. 0 looks along -Z.
    float pitch = 0;  // Radians, up is positive.
    float field_of_view = 80;  // Horizontal degrees at 16:9.
    float hand_field_of_view = 62.7f;  // The same for the player's own weapon and hands. 37.8 degrees from top to bottom.
};

float3 look_direction(const CameraPose& pose);

constexpr int kShadowSize = 2048;
constexpr float kShadowMargin = 0.08f;   // Each shadow map covers this much more than the view needs.
constexpr float kShadowReach = 40.f;     // Metres towards the sun that shadows can fall from.
constexpr float kNearPlane = 0.05f;
constexpr float kHandNearPlane = 0.02f;

// `previous` is the last frame's view-projection matrix, or null on the first frame.
GpuFrame make_frame(const Scene& scene, const Look& look, const CameraPose& pose, float width, float height, float seconds,
                    uint32_t frame_number, const float4x4* previous);

// Sun shadows of things that never move are drawn once and kept. Because each map covers a little more
// than the view needs, it stays good until the camera has moved through that margin.
class StillShadows {
public:
    // Puts the matrices to use into `f`. Bit i of the result says cascade i must be drawn again.
    uint32_t update(GpuFrame& f, uint32_t frame_number);

private:
    float4x4 kept_[PH_CASCADES];
    bool have_ = false;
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
