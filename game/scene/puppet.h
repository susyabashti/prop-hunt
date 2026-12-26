// Puts finished models into a scene and keeps them in step with their animations.
#pragma once
#include <functional>
#include <memory>

#include "assets/model.h"
#include "scene/scene.h"

namespace ph {

// Adds a model's shapes, materials and images to the scene. Returns its place in Scene::models.
// Everything has to be in the scene before the renderer is made from it.
uint32_t add_model(Scene& scene, std::shared_ptr<const Model> model);

// A model that nobody will see for now rests, so that its pictures take next to no memory. The renderer gets them in the
// background after it wakes, and shows small versions until then.
void rest_model(Scene& scene, uint32_t model, bool resting);

// Adds the model's materials once more, with three other images in place of those that are painted. `first_image` is the
// place of the first in Scene::images. Returns the place of the first material, for dress_puppet().
uint32_t add_materials(Scene& scene, uint32_t model, uint32_t first_image);
// Shows a puppet in a set of its model's materials: SceneModel::first_material, or one from add_materials().
void dress_puppet(Scene& scene, uint32_t puppet, uint32_t first_material);

enum class PuppetKind {
    kObject,
    kHunter,  // Gets the edge light.
    kInHand,  // The player's own weapon and hands, drawn over the world. They are placed by the camera.
};

// Room for the bent shapes of puppets that are never on show together, such as the weapons one player can carry. It
// has to be as large as the largest of them needs.
struct BendRoom {
    uint32_t first = 0, size = 0;
};
uint32_t bend_size(const Model& model);
BendRoom add_bend_room(Scene& scene, uint32_t size);

// Adds a part's mesh and its simpler versions. `full` is the finished mesh of the full version. Returns its place.
uint32_t add_meshes(Scene& scene, const SceneModel& model, const ModelPart& part, Mesh full);
// The same for a part that never bends, as it is in the file.
uint32_t add_meshes(Scene& scene, const SceneModel& model, const ModelPart& part);

// Places a model that can move. Returns its place in Scene::puppets. Without a `room` it gets one of its own.
uint32_t add_puppet(Scene& scene, uint32_t model, const float4x4& place, PuppetKind kind, const BendRoom* room = nullptr);

// Moves every part of the puppet to match its place and pose. Call after changing either.
void update_puppet(Scene& scene, uint32_t puppet);

// Takes every part of the puppet out of the picture, or puts it back.
void show_puppet(Scene& scene, uint32_t puppet, bool shown);
// Shows the parts that `which` picks, and no others.
void show_parts(Scene& scene, uint32_t puppet, const std::function<bool(const ModelPart& part)>& which);

// How much of the puppet there is to see, as for Instance::fade.
void fade_puppet(Scene& scene, uint32_t puppet, float there);

}  // namespace ph
