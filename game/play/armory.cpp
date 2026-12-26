#include "play/armory.h"

#include <algorithm>
#include <fstream>
#include <functional>
#include <iterator>
#include <map>
#include <mutex>

#include "assets/join.h"
#include "sim/weapons.h"

namespace ph {
namespace {

constexpr int kInHand = 2048, kCarried = 1024;  // Texels along each side of the painted pictures.

bool read_file(const std::string& path, std::vector<uint8_t>& out) {
    std::ifstream in(path, std::ios::binary);
    out.assign(std::istreambuf_iterator<char>(in), {});
    return in && !out.empty();
}

// Hands out one copy of each thing for as long as someone uses it, so two weapons that show the same gloves share
// them, and the renderer paints them once.
template <typename T>
class Shared {
public:
    std::shared_ptr<const T> get(const std::string& key, const std::function<std::shared_ptr<const T>()>& make) {
        {
            std::lock_guard lock(mutex_);
            if (auto known = known_[key].lock()) return known;
        }
        auto made = make();
        std::lock_guard lock(mutex_);
        if (auto known = known_[key].lock()) return known;  // Another thread was faster.
        std::erase_if(known_, [](const auto& entry) { return entry.second.expired(); });
        if (made) known_[key] = made;
        return made;
    }

private:
    std::mutex mutex_;
    std::map<std::string, std::weak_ptr<const T>> known_;
};

std::shared_ptr<const Looks> looks_in(const std::string& folder, std::string& error) {
    static std::mutex mutex;
    static std::map<std::string, std::shared_ptr<const Looks>> known;  // Small, and needed all the time.
    std::lock_guard lock(mutex);
    if (const auto at = known.find(folder); at != known.end()) return at->second;
    const std::string path = folder + "looks.json";
    std::vector<uint8_t> file;
    auto looks = std::make_shared<Looks>();
    if (!read_file(path, file)) return error = "Could not open " + path, nullptr;
    if (!Looks::read({reinterpret_cast<const char*>(file.data()), file.size()}, *looks, error)) return error = path + ": " + error, nullptr;
    return known[folder] = looks;
}

std::shared_ptr<const ImageFile> picture(const std::string& path, bool colour, std::string& error) {
    static Shared<ImageFile> all;
    return all.get(path, [&]() -> std::shared_ptr<const ImageFile> {
        auto image = std::make_shared<ImageFile>();
        image->name = path.substr(path.rfind('/') + 1);
        image->colour = colour;
        std::vector<uint8_t> file;
        if (!read_file(path, file)) return error = "Could not open " + path, nullptr;
        image->file = std::move(file);
        return image;
    });
}

// The triangles to paint on: every part of a weapon, and one hand of a pair, because both share its pictures.
std::shared_ptr<const PaintShape> shape_of(const Model& model, bool gloves) {
    auto out = std::make_shared<PaintShape>();
    std::vector<uint32_t> place(model.vertices.size(), PH_NOTHING);
    for (const ModelPart& part : model.parts) {
        if (gloves && part.name != "left-glove") continue;
        for (uint32_t i = 0; i < part.mesh.index_count; ++i) {
            const uint32_t from = part.mesh.base_vertex + model.indices[part.mesh.first_index + i];
            if (place[from] == PH_NOTHING) {
                place[from] = uint32_t(out->vertices.size());
                out->vertices.push_back(model.vertices[from]);
                if (!gloves) out->zones.push_back(from < model.zones.size() ? model.zones[from] : uint8_t(0));
            }
            out->indices.push_back(place[from]);
        }
    }
    return out;
}

// `surface` is a weapon or a model of glove, as a path below content/weapons/ without its ending.
std::shared_ptr<const Painting> painting(const std::string& folder, const std::string& surface, const Looks::Plan& plan, int size, std::string& error) {
    static Shared<Painting> all;
    static Shared<PaintShape> shapes;
    const bool gloves = !plan.gloves.empty();
    // Two choices that come out the same are the same painting: the rules say everything about it but the shape.
    std::string key = folder + surface + " " + std::to_string(size) + " " + plan.art + " ";
    key.append(reinterpret_cast<const char*>(&plan.rules), sizeof plan.rules);
    return all.get(key, [&]() -> std::shared_ptr<const Painting> {
        auto out = std::make_shared<Painting>();
        out->rules = plan.rules;
        out->size = size;
        out->shape = shapes.get(folder + surface, [&]() -> std::shared_ptr<const PaintShape> {
            std::vector<uint8_t> file;
            Model model;
            const std::string path = folder + surface + ".glb";
            if (!read_file(path, file)) return error = "Could not open " + path, nullptr;
            if (!load_glb(file, model, error)) return error = path + ": " + error, nullptr;
            return shape_of(model, gloves);
        });
        out->marks = picture(folder + surface + (gloves ? "-marks.png" : "-marks.jpg"), false, error);
        out->detail = picture(folder + surface + (gloves ? "-detail.jpg" : "-detail.png"), false, error);
        const bool engraved = plan.rules.finish == PH_FINISH_ENGRAVED;  // Then the artwork is a depth.
        if (!plan.art.empty()) out->art = picture(folder + "patterns/" + plan.art + ".png", !engraved, error);
        return out->shape && out->marks && out->detail && (plan.art.empty() || out->art) ? out : nullptr;
    });
}

// Gives every material of the model the painted pictures.
void dress(Model& model, std::shared_ptr<const Painting> painting, const std::string& name, const Looks::Plan& plan) {
    const uint32_t first = uint32_t(model.images.size()) + 1;
    static constexpr const char* kSheets[] = {"-colour", "-surface", "-normal"};
    for (int sheet = 0; sheet < 3; ++sheet) model.images.push_back({name + kSheets[sheet], {}, sheet == 0, painting, sheet});
    for (ModelMaterial& m : model.materials) {
        GpuMaterial& g = m.values = {};
        g.base_metallic = {1, 1, 1, 1};
        g.rough_coat = {1, 1, 1, 0};
        g.sheen = {0, 0, 0, 0.5f};
        g.emissive_alpha = {0, 0, 0, 1};
        g.image_use = {1, 1, 0, 1};
        g.colour_image = first, g.surface_image = first + 1, g.normal_image = first + 2;
        std::copy(std::begin(plan.shift), std::end(plan.shift), std::begin(g.shift));
    }
}

// What looks different on a weapon in the player's own hands. Pearl paint is seen from another side there, and Sapphire
// mirrors so much of an open sky that it needs a deeper blue to stay as dark as it is in the menus.
void hold(Looks::Plan& plan, const SkinChoice& finish) {
    if (int(plan.shift[0].w) == PH_SHIFT_PEARL) plan.shift[0].w = PH_SHIFT_PEARL_HELD;
    if (int(plan.shift[0].w) == PH_SHIFT_CHROME) plan.shift[0].w = PH_SHIFT_CHROME_HELD;
    if (finish.id == "sapphire") plan.shift[1].w = 0.5f;
}

const char* weapon_id(int weapon) {
    const auto table = weapon_table();
    return weapon >= 0 && size_t(weapon) < table.size() ? table[size_t(weapon)].id : "";
}

}  // namespace

std::shared_ptr<const Model> first_person_weapon(const std::string& content, int weapon, const SkinChoice& finish, const SkinChoice& gloves, std::string_view hunter, std::string& error) {
    const std::string folder = content + "/weapons/", id = weapon_id(weapon);
    error.clear();
    const auto looks = looks_in(folder, error);
    if (!looks) return nullptr;
    Looks::Plan plan;
    if (!looks->weapon(id, finish, plan)) return error = "There is no finished model of weapon " + std::to_string(weapon), nullptr;
    hold(plan, finish);
    const Looks::Plan pair = looks->gloves(gloves, hunter);
    const std::string glove = "gloves/" + pair.gloves;

    const auto paint = painting(folder, id, plan, kInHand, error), glove_paint = painting(folder, glove, pair, kInHand, error);
    const auto parts = load_model(folder + id + ".glb", error), hands = load_model(folder + glove + ".glb", error), arms = load_model(folder + "arms/" + looks->hunter(hunter) + ".glb", error);
    if (!paint || !glove_paint || !parts || !hands || !arms) return nullptr;
    auto out = std::make_shared<Model>(*parts);
    dress(*out, paint, id, plan);
    Model worn = *hands;
    settle(worn, "broad", looks->breadth(hunter));
    dress(worn, glove_paint, pair.gloves, pair);
    join(*out, worn);
    join(*out, *arms);
    return out;
}

Paint weapon_paint(const std::string& content, int weapon, const SkinChoice& finish, SeenFrom from, std::string& error) {
    const std::string folder = content + "/weapons/", id = weapon_id(weapon);
    error.clear();
    const auto looks = looks_in(folder, error);
    if (!looks) return {};
    Looks::Plan plan;
    if (!looks->weapon(id, finish, plan)) return error = "There is no finished model of weapon " + std::to_string(weapon), Paint();
    if (from == SeenFrom::kInHand) hold(plan, finish);
    Paint out;
    out.painting = painting(folder, id, plan, from == SeenFrom::kInHand ? kInHand : kCarried, error);
    std::copy(std::begin(plan.shift), std::end(plan.shift), out.shift.begin());
    return out;
}

bool load_hand_shapes(const std::string& content, HandShapes& out, std::string& error) {
    const std::string folder = content + "/weapons/";
    error.clear();
    out = {};
    const auto looks = looks_in(folder, error);
    if (!looks) return false;
    for (const std::string& id : looks->hunters()) out.arms.push_back({id, load_model(folder + "arms/" + id + ".glb", error)});
    for (const std::string& id : looks->kinds_of_gloves()) {
        const auto shape = load_model(folder + "gloves/" + id + ".glb", error);
        if (!shape) return false;
        auto bare = std::make_shared<Model>(*shape);
        dress(*bare, nullptr, id, {});
        bare->images.clear();
        for (ModelMaterial& m : bare->materials) m.values.colour_image = m.values.surface_image = m.values.normal_image = 0;
        out.gloves.push_back({id, std::move(bare)});
    }
    return std::all_of(out.arms.begin(), out.arms.end(), [](const auto& a) { return a.second != nullptr; });
}

GuestLook look_of_hands(const std::string& content, const SkinChoice& gloves, std::string_view hunter, std::string& error) {
    const std::string folder = content + "/weapons/";
    error.clear();
    const auto looks = looks_in(folder, error);
    if (!looks) return {};
    const Looks::Plan pair = looks->gloves(gloves, hunter);
    GuestLook out{looks->hunter(hunter), pair.gloves, looks->breadth(hunter), {}};
    out.paint.painting = painting(folder, "gloves/" + pair.gloves, pair, kInHand, error);
    std::copy(std::begin(pair.shift), std::end(pair.shift), out.paint.shift.begin());
    return out;
}

namespace {

// A weapon without hands. `shapes` is the folder of its model, below content/weapons/.
std::shared_ptr<const Model> alone(const std::string& content, int weapon, const SkinChoice& finish, const std::string& shapes, int size, std::string& error) {
    const std::string folder = content + "/weapons/", id = weapon_id(weapon);
    error.clear();
    const auto looks = looks_in(folder, error);
    if (!looks) return nullptr;
    Looks::Plan plan;
    if (!looks->weapon(id, finish, plan)) return error = "There is no finished model of weapon " + std::to_string(weapon), nullptr;
    const auto paint = painting(folder, id, plan, size, error);
    const auto shape = load_model(folder + shapes + id + ".glb", error);
    if (!paint || !shape) return nullptr;
    auto out = std::make_shared<Model>(*shape);
    dress(*out, paint, id, plan);
    // The model for a player's own view waits in front of their eyes. This one stands at the origin.
    if (const int root = out->find_node("weapon"); root >= 0) out->nodes[size_t(root)].rest = {};
    return out;
}

}  // namespace

std::shared_ptr<const Model> carried_weapon(const std::string& content, int weapon, const SkinChoice& finish, std::string& error) {
    return alone(content, weapon, finish, "carried/", kCarried, error);
}

std::shared_ptr<const Model> weapon_on_show(const std::string& content, int weapon, const SkinChoice& finish, std::string& error) {
    return alone(content, weapon, finish, "", kInHand, error);
}

}  // namespace ph
