#include "play/menu_scene.h"

#include <cmath>
#include <future>

namespace ph {
namespace {

// Beside the fountain of the village, seen from the south-east.
const float3 kEye{5.6f, 1.15f, 5.2f}, kHunter{2.55f, 0, 1.7f}, kBarrel{0.75f, 0, 3.35f};
constexpr float kMiddle = 0.95f, kBarrelMiddle = 0.65f;  // How high up the middle of each is.
constexpr Phase kTime = Phase::kFinalFrenzy;
constexpr float kAhead = -50.7f;                         // Which way the camera looks on the main menu, clockwise from north.
constexpr float kWide = 1.2f, kTall = 0.6f;              // How far to the sides, up and down any shot sees: tangents.
constexpr float kLongestShadow = 24, kNear = 9;          // Metres. Shadows only have to be right near the Hunter.

struct Thing {
    const char* prop;
    float3 at;
    float yaw;
};
const Thing kThings[] = {{"wine-barrel", kBarrel, 118}, {"bread-crate", {-0.15f, 0, 3.75f}, 150}, {"hay-bale", {-3.1f, 0, 1.3f}, 24}, {"amphora", {-4.35f, 0, -2.0f}, 0}};

float3 to_sun(const MapFile& map) { return sun_direction(look_for(kTime).sun_elevation, map.sun_heading); }

// Whether a box is in what any shot can see, seen from the camera's place.
bool in_view(const Aabb& box) {
    const float turn = radians(kAhead);
    const float3 ahead(sin(turn), 0, -cos(turn)), right(cos(turn), 0, sin(turn));
    bool before = false, left = false, rightward = false, above = false, below = false;  // Whether some corner is not beyond that side.
    for (int c = 0; c < 8; ++c) {
        const float3 to = float3(c & 1 ? box.hi.x : box.lo.x, c & 2 ? box.hi.y : box.lo.y, c & 4 ? box.hi.z : box.lo.z) - kEye;
        const float far = dot(to, ahead), side = dot(to, right);
        before |= far > 0, left |= side > -kWide * far, rightward |= side < kWide * far, above |= to.y > -kTall * far, below |= to.y < kTall * far;
    }
    return before && left && rightward && above && below;
}

// Whether its shadow falls on something near the Hunter.
bool shades(const Aabb& box, float3 sun) {
    for (float t = 0; t < kLongestShadow; t += 0.5f) {
        const float3 lo = box.lo - sun * t, hi = box.hi - sun * t;
        if (hi.y > 0 && length(kHunter - min(max(kHunter, lo), hi)) < kNear) return true;
    }
    return false;
}

}  // namespace

bool load_menu_place(const std::string& content, Scene& scene, std::string& error) {
    MapFile map;
    if (!load_map(content, MapId::kVillage, map, error)) return false;
    const float3 sun = to_sun(map);
    const MapPiece piece{[=](const Aabb& box, bool leaves) {
        const bool under_ground = box.hi.y < 0.05f && box.lo.y < -0.5f && length(box.lo - box.hi) < 60;  // Unlike the sea and the hills.
        const bool puddle = box.hi.y - box.lo.y < 0.001f && box.lo.y > 0.005f && box.hi.y < 0.02f;  // It mirrors a pink wall, which looks like a stain here.
        return !under_ground && !puddle && (in_view(box) || (!leaves && shades(box, sun)));  // Leaves behind the camera would only speckle a face.
    }, {{-13, -0.5f, -16}, {9, 6.5f, 9}}};
    if (!load_map_piece(content, map, piece, scene, error)) return false;
    scene.daylight.set(kTime);
    return true;
}

std::unique_ptr<MenuScene> MenuScene::create(const std::string& content, const HunterKind& hunter, int weapon, const SkinChoice& finish, Scene& scene, std::string& error) {
    auto s = std::make_unique<MenuScene>();
    std::string nobody;
    auto coming = std::async(std::launch::async, [&] { return AtEase::load(content, hunter, weapon, finish, nobody); });
    const bool ready = load_menu_place(content, scene, error);
    s->hunter_ = coming.get();
    if (!ready) return nullptr;
    if (!s->hunter_) return error = nobody, nullptr;
    // Still things come first in a scene, and everything from here on may move.
    std::vector<std::string> files;
    std::vector<int> which;
    for (const Thing& t : kThings) which.push_back(int(files.size())), files.push_back(content + "/props/village/" + t.prop + ".glb");
    if (!s->things_.load(files, which, scene, error)) return nullptr;
    for (size_t i = 0; i < std::size(kThings); ++i) s->things_.place(scene, int(i), {kThings[i].at, turned_by(radians(kThings[i].yaw))});
    s->hunter_->enter(scene);
    s->update(scene, {}, 0);
    s->begun_ = false;
    return s;
}

void MenuScene::update(Scene& scene, const MenuShot& shot, float seconds) {
    clock_ += seconds;
    const float3 goal = shot.barrel ? kBarrel + float3(0, kBarrelMiddle, 0) : kHunter + float3(0, kMiddle, 0);
    const float k = shot.cut || !begun_ ? 1 : 1 - exp(-7 * seconds);
    begun_ = true;
    look_ = look_ + (goal - look_) * k;
    now_.at = now_.at + (shot.at - now_.at) * k;
    now_.tall += (shot.tall - now_.tall) * k;

    // A little drift, as if somebody held the camera. Near and far then move against each other.
    const float drift = shot.cut ? 0 : 1;
    camera_.position = kEye + float3(0.030f * sin(clock_ * 0.23f), 0.012f * sin(clock_ * 0.31f + 1), 0.026f * sin(clock_ * 0.19f + 2)) * drift;
    camera_.field_of_view = degrees(2 * std::atan(now_.tall * 16 / 9));
    // Turned so that what it looks at comes out where it belongs on the screen.
    const float3 to = look_ - camera_.position, way = normalize(float3(now_.at.x * now_.tall, now_.at.y * now_.tall, -1)), d = normalize(to);
    camera_.pitch = std::asin(clamp(d.y / length(float2(way.y, way.z)), -1, 1)) - std::atan2(way.y, -way.z);
    const float ahead = way.z * cos(camera_.pitch) + way.y * sin(camera_.pitch);
    camera_.yaw = std::atan2(-d.x, -d.z) - std::atan2(-way.x, -ahead);

    hunter_->advance(seconds);
    const float3 facing = kEye - kHunter;
    hunter_->show(scene, translation(kHunter) * rotation({0, 1, 0}, std::atan2(facing.x, facing.z)));
}

}  // namespace ph
