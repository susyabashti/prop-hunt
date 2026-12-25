// Puts finished models into a scene and keeps them in step with their animations.
#pragma once
#include <memory>

#include "assets/model.h"
#include "scene/scene.h"

namespace ph {

// Adds a model's shapes, materials and images to the scene. Returns its place in Scene::models.
// Everything has to be in the scene before the renderer is made from it.
uint32_t add_model(Scene& scene, std::shared_ptr<const Model> model);

enum class PuppetKind {
    kObject,
    kHunter,  // Gets the edge light.
    kInHand,  // The player's own weapon and hands, drawn over the world. They are placed by the camera.
};

// Places a model that can move. Returns its place in Scene::puppets.
// Adds a part's mesh and its simpler versions. `full` is the finished mesh of the full version. Returns its place.
uint32_t add_meshes(Scene& scene, const SceneModel& model, const ModelPart& part, Mesh full);

uint32_t add_puppet(Scene& scene, uint32_t model, const float4x4& place, PuppetKind kind);

// Moves every part of the puppet to match its place and pose. Call after changing either.
void update_puppet(Scene& scene, uint32_t puppet);

// Takes every part of the puppet out of the picture, or puts it back.
void show_puppet(Scene& scene, uint32_t puppet, bool shown);

}  // namespace ph
