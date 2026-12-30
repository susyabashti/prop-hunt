// Turns a finished map into something to draw, and keeps the loose objects in it up to date.
#pragma once
#include <functional>
#include <memory>
#include <string>
#include <vector>

#include "assets/model.h"
#include "scene/scene.h"
#include "sim/map_file.h"

namespace ph {

// Fills an empty scene with the map's shapes, lamps and light settings.
bool make_map_scene(const MapFile& map, std::shared_ptr<const Model> shapes, Scene& scene, std::string& error);
// The same from the content folder. A map without its map.glb yet is drawn as its plain solids, so that it can
// be walked and tried before its art is ready.
bool load_map_scene(const std::string& content, const MapFile& map, Scene& scene, std::string& error);

// A small part of a map, for a view that never leaves it.
struct MapPiece {
    // Whether a triangle inside this box belongs to it. A shape is there with all of its triangles or not at all.
    // `leaves`: something with holes, such as leaves or a net.
    std::function<bool(const Aabb& box, bool leaves)> keeps;
    Aabb lit;  // The part of the world that gets bounce light. Only lamps that reach it are lit.
};
bool load_map_piece(const std::string& content, const MapFile& map, const MapPiece& piece, Scene& scene, std::string& error);

// Everything that looks like a prop: loose objects, decoys and disguised players. They all go through the
// same few lines, so nothing on screen can give a player away.
class PropsOnShow {
public:
    // Loads the models of one map's props, and makes room to show `most` of them at once.
    // Call before the renderer is made from the scene.
    bool load(const std::string& content, MapId map, int most, Scene& scene, std::string& error);

    // Shows a form, by its place in form_table(), standing at `pose`. A form of -1 hides whatever was there.
    // A form from another map also shows nothing. `stretch` makes it taller and thinner, or flatter and wider
    // below 1, for the bounce of a Prop that jumps or changes. `struck` makes it glow from a hit, up to 1.
    void show(Scene& scene, int slot, int form, const Pose& pose, float stretch = 1, float struck = 0);

    int most() const { return int(shown_.size()); }

    // Makes what is in a slot partly see-through, for things between the camera and what it looks at. 1 is all there
    // and 0 is gone, but its shadow stays. It keeps this until told otherwise, or until show() gets another form.
    void fade(Scene& scene, int slot, float there);

private:
    struct Part {
        uint32_t mesh, material;
        bool transparent, cutout;
        float4x4 place;
    };
    std::vector<std::vector<Part>> forms_;  // For each form. Empty for those of other maps.
    std::vector<int> shown_;                // The form in each slot.
    size_t first_instance_ = 0, parts_ = 0; // Each slot has room for the prop with the most parts.
};

// A fixed number of models that are always on show and may move: the small things that lie about on a map.
class ThingsOnShow {
public:
    // One for each of `which`, a place in `files`. They show from the first time that they are placed. Call before the
    // renderer is made from the scene.
    bool load(const std::vector<std::string>& files, const std::vector<int>& which, Scene& scene, std::string& error);
    // `there` is how much of it can be seen, as for props.
    void place(Scene& scene, int thing, const Pose& pose, float there = 1);

private:
    struct Thing {
        size_t first_instance = 0;
        std::vector<float4x4> parts;
    };
    std::vector<Thing> things_;
};

// Adds small models to a scene without a place in it, one shape with one material each. For Slots to show.
// Call before the renderer is made from the scene.
struct LooseShape {
    uint32_t mesh = 0, material = 0;
};
bool load_loose_shapes(const std::vector<std::string>& files, Scene& scene, std::vector<LooseShape>& out, std::string& error);
// The same for the parts of one model, each with its name.
bool load_loose_parts(const std::string& file, Scene& scene, std::vector<std::pair<std::string, LooseShape>>& out, std::string& error);

}  // namespace ph
