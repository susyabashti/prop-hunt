// Checks that what is drawn is what the match says, by playing a round without a screen.
#include <algorithm>
#include <cmath>
#include <string>

#include "check.h"
#include "play/rehearsal.h"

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

    int frames = 0, pictures = 0, most_hunters = 0, armed = 0;
    const bool played = rehearse(PH_CONTENT, MapId::kVillage, team, scene, *show, [&](const Session& s, const char* picture) {
        ++frames;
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
        // Each object has at least one piece. Only one that the camera is in may be missing.
        const auto apart = [&](float3 at) { return length(at - view.at) > 2; };
        const auto things = std::count_if(s.things().begin(), s.things().end(), [&](const Client::Thing& t) { return apart(t.pose.position); });
        const int objects = int(things) + (s.me().alive && s.me().team == Team::kProps && apart(s.me().motion.position));
        CHECK(plain >= objects, "%d pieces for %d objects", plain, objects);
        CHECK(length(show->camera().position - view.at) == 0 && show->camera().field_of_view <= 80, "the camera is somewhere else");
        most_hunters = std::max(most_hunters, int(s.hunters().size()));
        armed += hands > 0;
    }, error);
    CHECK(played, "%s", error.c_str());
    CHECK(scene.instances.size() == instances && scene.meshes.size() == meshes, "the scene grew while playing");
    CHECK(frames > 3000 && pictures > 10, "%d frames, %d pictures", frames, pictures);
    CHECK(most_hunters == (team == Team::kHunters ? 3 : 4), "%d Hunters at most", most_hunters);
    CHECK((armed > 20) == (team == Team::kHunters), "armed in %d frames", armed);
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
        shows_the_match(Team::kHunters);
    }
    if (part.empty() || part == "prop") shows_the_match(Team::kProps);
    return report();
}
