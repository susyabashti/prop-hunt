// Checks that what is drawn is what the match says, by playing a round without a screen.
#include <algorithm>
#include <cmath>
#include <cstring>
#include <string>

#include "check.h"
#include "play/rehearsal.h"
#include "render/sprites.h"

using namespace ph;

namespace {

bool finite(const float4x4& m) {
    for (int c = 0; c < 4; ++c)
        for (int r = 0; r < 4; ++r)
            if (!std::isfinite((&m.c[c].x)[r])) return false;
    return true;
}

void shows_the_match(Team team) {
    Scene scene;
    std::string error;
    const std::unique_ptr<MatchScene> show = MatchScene::create(PH_CONTENT, MapId::kVillage, scene, error);
    CHECK(show, "%s", error.c_str());
    if (!show) return;
    const size_t instances = scene.instances.size(), meshes = scene.meshes.size(), materials = scene.materials.size();
    const size_t still = scene.still_count();
    for (size_t i = still; i < instances; ++i) CHECK(scene.instances[i].moves && !scene.instances[i].shown, "instance %zu is showing before the match", i);

    CHECK(std::any_of(scene.instances.begin(), scene.instances.end(), [](const Instance& i) { return i.cloth && !i.moves; }) && !scene.cloth.empty(), "the village's awnings hang stiff");
    int frames = 0, pictures = 0, most_hunters = 0, armed = 0, swings = 0;
    const bool played = rehearse(PH_CONTENT, MapId::kVillage, team, scene, *show, [&](const Session& s, const char* picture) {
        ++frames;
        swings += !scene.brushes.empty();
        CHECK(scene.brushes.size() < 200, "%zu swings of cloth", scene.brushes.size());
        pictures += picture != nullptr;
        if (!picture && frames % 30) return;
        // Count what is showing, by the marks that the renderer goes by.
        int plain = 0, hunters = 0, hands = 0;
        for (size_t i = still; i < scene.instances.size(); ++i) {
            const Instance& at = scene.instances[i];
            if (!at.shown) continue;
            CHECK(at.mesh < meshes && at.material < materials && finite(at.transform), "instance %zu is broken", i);
            CHECK(!(at.hunter && at.in_hand), "instance %zu is marked twice", i);
            (at.hunter ? hunters : at.in_hand ? hands : plain) += 1;
        }
        const Session::Camera& view = s.camera();
        CHECK((hands > 0) == (view.first_person && s.me().alive), "%d pieces in hand, first person %d", hands, view.first_person);
        CHECK((hunters > 0) == !s.hunters().empty(), "%d pieces for %zu Hunters", hunters, s.hunters().size());
        // Each object has at least one piece, also when it is see-through.
        const int objects = int(s.things().size()) + (s.me().alive && s.me().team == Team::kProps);
        CHECK(plain >= objects, "%d pieces for %d objects", plain, objects);
        CHECK(length(show->camera().position - view.at) == 0 && show->camera().field_of_view <= 80, "the camera is somewhere else");
        if (picture && std::strstr(picture, "firing")) {
            const long fire = std::count_if(scene.sprites.begin(), scene.sprites.end(), [&](const GpuSprite& p) {
                return int(p.look.x) == PH_SPRITE_FIRE && length(p.at_size.xyz() - view.at) < 2;
            });
            CHECK(fire > 0 && !scene.flashes.empty(), "%s: %ld balls of fire and %zu lights", picture, fire, scene.flashes.size());
        }
        most_hunters = std::max(most_hunters, int(s.hunters().size()));
        armed += hands > 0;
    }, error);
    CHECK(played, "%s", error.c_str());
    CHECK(scene.instances.size() == instances && scene.meshes.size() == meshes, "the scene grew while playing");
    CHECK(frames > 3000 && pictures > 10, "%d frames, %d pictures", frames, pictures);
    CHECK(most_hunters == (team == Team::kHunters ? 3 : 4), "%d Hunters at most", most_hunters);
    CHECK(swings > 0, "nobody brushed any cloth");
    CHECK((armed > 20) == (team == Team::kHunters), "armed in %d frames", armed);
}

void nothing_hides_your_own_prop() {
    const int barrel = find_form("wine-barrel");
    Session::Camera camera;
    camera.at = {0, 1.5f, 4};
    camera.body = {0, 0.5f, 0};
    camera.behind = true;
    CHECK(share_on_show(camera, 7, barrel, {{0, 0, 2}, {}}) < 1, "a barrel hides the Prop that the camera follows");
    CHECK(share_on_show(camera, 7, barrel, {{2, 0, 2}, {}}) == 1, "a barrel to the side is gone");
    CHECK(share_on_show(camera, 7, barrel, {{0, 0, -2}, {}}) == 1, "a barrel beyond the Prop is gone");
    CHECK(share_on_show(camera, 7, barrel, {{0, 0.8f, 4}, {}}) == 0, "the camera is inside a barrel that is on show");
    camera.object = 7;
    CHECK(share_on_show(camera, 7, barrel, {{0, 0, 0}, {}}) == 1, "the Prop that the camera follows is gone");
    const float top = form_table()[size_t(barrel)].size.y;
    camera.at = {0, top + 0.08f, 0.2f};
    CHECK(share_on_show(camera, 7, barrel, {{0, 0, 0}, {}}) == 1, "the Prop is gone when the camera is right above it");
    CHECK(share_on_show(camera, 8, barrel, {{0, 0, 0}, {}}) == 0, "another barrel fills the picture");
    camera.at = {0, 1.5f, 4};
    camera.object = 0, camera.behind = false;
    CHECK(share_on_show(camera, 7, barrel, {{0, 0, 2}, {}}) == 1, "a Hunter sees through a barrel");
}

void arms_and_legs_keep_their_length() {
    for (int i = 0; i < 500; ++i) {
        const float a = float(i) * 0.37f, far = 0.02f + float(i % 23) * 0.05f;
        const float3 start(0.1f, 1.4f, 0);
        float3 end = start + float3(ph::cos(a) * far, ph::sin(a * 1.7f) * far, ph::sin(a) * far);
        const float3 joint = bend_to(start, end, 0.29f, 0.27f, {0.5f, -1, 0});
        CHECK(abs(length(joint - start) - 0.29f) < 2e-3f && abs(length(end - joint) - 0.27f) < 2e-3f, "%.4f and %.4f at %.2f m", length(joint - start), length(end - joint), far);
    }
}

}  // namespace

int main(int argc, char** argv) {
    const std::string part = argc > 1 ? argv[1] : "";
    if (part.empty() || part == "hunter") {
        arms_and_legs_keep_their_length();
        nothing_hides_your_own_prop();
        shows_the_match(Team::kHunters);
    }
    if (part.empty() || part == "prop") shows_the_match(Team::kProps);
    return report();
}
