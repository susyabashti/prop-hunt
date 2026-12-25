// What a menu draws live in front of a painted backdrop: a Hunter, or a weapon on its own. The platform draws scene()
// with the light in a GpuStage, which each kind of stage works out for itself.
#pragma once
#include <memory>
#include <string>

#include "render/stage.h"
#include "render/surroundings.h"
#include "scene/scene.h"

namespace ph {

class OnStage {
public:
    virtual ~OnStage() = default;
    virtual void greet() {}         // Plays the short movement made when it is picked, from its start.
    virtual void advance(float) {}  // Moves time on, by so many seconds.

    const Scene& scene() const { return scene_; }
    const Surroundings& surroundings() const { return *surroundings_; }
    bool on_ground() const { return on_ground_; }  // Whether its shadow falls on the ground of the backdrop.

protected:
    explicit OnStage(bool on_ground) : on_ground_(on_ground) {}

    Scene scene_;
    std::shared_ptr<const Surroundings> surroundings_;

private:
    bool on_ground_;
};

// Reads the light around a stage. The last few are kept, because working one out takes a while. Null on failure.
std::shared_ptr<const Surroundings> surroundings_from(const std::string& path, std::string& error);

// What a light at `from` sees of the stage, looking at `aim`: from 0 to 1 across, down, and away from it. The edges are
// in metres around `aim`.
float4x4 light_view(float3 from, float3 aim, float left, float right, float top, float bottom);

// The camera of a stage. It is level, `away` metres from what it looks at, and the edges are where that is.
float4x4 stage_camera(float away, float left, float right, float top, float bottom);

}  // namespace ph
