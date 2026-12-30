// Checks that what is drawn is what the match says, by playing a round without a screen.
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <map>
#include <set>
#include <string>
#include <thread>

#include "check.h"
#include "play/armory.h"
#include "play/catch_counter.h"
#include "play/rehearsal.h"
#include "render/sprites.h"
#include "ui/catalogue.h"

using namespace ph;

namespace {

bool finite(const float4x4& m) {
    for (int c = 0; c < 4; ++c)
        for (int r = 0; r < 4; ++r)
            if (!std::isfinite((&m.c[c].x)[r])) return false;
    return true;
}

// The real content, with bread and bells on the ground wherever players begin.
struct Littered {
    const std::string folder = (std::filesystem::temp_directory_path() / ("littered-" + std::to_string(std::chrono::steady_clock::now().time_since_epoch().count()))).string();

    Littered() {
        namespace fs = std::filesystem;
        const auto link = [&](const std::string& from) {
            for (const auto& e : fs::directory_iterator(std::string(PH_CONTENT) + from))
                if (const std::string name = e.path().filename().string(); name != "maps" && name != "village" && name != "clutter" && name != "clutter.json") fs::create_symlink(e.path(), folder + from + "/" + name);
        };
        fs::create_directories(folder + "/maps/village"), fs::create_directories(folder + "/clutter");
        link(""), link("/maps"), link("/maps/village"), link("/clutter");
        // The real kinds stay, because decoys burst into them.
        std::ifstream real(std::string(PH_CONTENT) + "/clutter/clutter.json");
        std::string kinds((std::istreambuf_iterator<char>(real)), std::istreambuf_iterator<char>());
        kinds.resize(kinds.rfind(']'));
        std::ofstream(folder + "/clutter/clutter.json") << kinds << R"(,
            {"id": "bread", "model": "../props/village/rustic-bread.glb", "shape": "ball", "size": [0.2, 0.2, 0.2], "grams": 500, "material": "wood"},
            {"id": "bell", "model": "../props/village/hand-bell.glb", "shape": "cylinder", "size": [0.12, 0.2, 0.12], "grams": 400, "material": "metal"}]})";
        MapFile map;
        std::string error;
        CHECK(find_map(folder, MapId::kVillage, map, error), "%s", error.c_str());
        std::ofstream out(folder + "/maps/village/clutter.json");
        out << R"({"format": 1, "things": [)";
        int n = 0;
        for (const auto* spawns : {&map.rules.hunter_spawns, &map.rules.prop_spawns})
            for (const Spawn& s : *spawns)
                for (int i = 0; i < 12; ++i, ++n) {
                    const float a = float(i) * 2.4f, far = 0.7f + 0.13f * float(i);
                    out << (n ? "," : "") << R"({"id": ")" << (i % 2 ? "bell" : "bread") << R"(", "at": [)" << s.at.x + far * ph::sin(a) << "," << s.at.y << "," << s.at.z + far * ph::cos(a) << "]}";
                }
        out << "]}";
    }
    ~Littered() { std::filesystem::remove_all(folder); }
};

void shows_the_match(Team team, bool finished) {
    const Littered content;
    Scene scene;
    std::string error;
    Kit you;
    you.outfit.hunter = "nonna";
    you.outfit.gloves.id = "quench-gloves";
    you.outfit.weapons[0] = {finish_table()[0].id, 0.2f, 3};
    const std::unique_ptr<MatchScene> show = MatchScene::create(content.folder, MapId::kVillage, finished ? &you : nullptr, scene, error);
    CHECK(show, "%s", error.c_str());
    if (!show) return;
    show->shake = finished ? 1 : 0;
    if (finished) show->caught.fill(481);
    float tipped = 0;
    const size_t instances = scene.instances.size(), meshes = scene.meshes.size(), materials = scene.materials.size();
    const size_t still = scene.still_count();
    for (size_t i = still; i < instances; ++i) CHECK(scene.instances[i].moves && !scene.instances[i].shown, "instance %zu is showing before the match", i);

    CHECK(std::any_of(scene.instances.begin(), scene.instances.end(), [](const Instance& i) { return i.cloth && !i.moves; }) && !scene.cloth.empty(), "the village's awnings hang stiff");
    const Clutter& clutter = show->clutter();
    CHECK(clutter.size() > 100, "%d small things", clutter.size());
    std::vector<Pose> before;
    for (int i = 0; i < clutter.size(); ++i) before.push_back(clutter.pose(i));

    // How many models may be on show and so have their pictures in full.
    const auto awake = [&](bool in_hand) {
        int n = 0;
        for (size_t m = 0; m < scene.models.size(); ++m)
            if (!scene.models[m].resting) n += std::any_of(scene.puppets.begin(), scene.puppets.end(), [&](const Puppet& p) { return p.model == m && (in_hand ? scene.instances[p.first_instance].in_hand : scene.instances[p.first_instance].hunter); });
        return n;
    };
    if (finished) CHECK(awake(false) == 0 && awake(true) == kWeaponSlots, "%d Hunters and %d weapons of yours have their pictures before the match", awake(false), awake(true));
    Kit other = you;
    other.outfit.hunter = "tinker";
    CHECK(!show->wear(other), "a Hunter's arms change without a new scene");
    const auto finish_in_hand = [&](size_t weapon) -> const Painting* {
        for (const Puppet& p : scene.puppets)
            if (scene.instances[p.first_instance].in_hand && weapon-- == 0)
                for (uint32_t i : scene.models[p.model].images)
                    if (scene.images[i].painting) return scene.images[i].painting.get();
        return nullptr;
    };
    const Painting *first = nullptr, *second = nullptr;

    int frames = 0, pictures = 0, most_hunters = 0, armed = 0, swings = 0;
    int waiting = 0, fidgeting = 0;
    float3 muzzle;
    const bool played = rehearse(content.folder, MapId::kVillage, team, scene, *show, [&](const Session& s, const char* picture) {
        ++frames;
        swings += !scene.brushes.empty();
        CHECK(scene.brushes.size() < 200, "%zu swings of cloth", scene.brushes.size());
        pictures += picture != nullptr;
        if (finished && s.hud().hunter.waiting_to_start && s.me().team == Team::kHunters)
            for (const Puppet& p : scene.puppets) {
                const Instance& i = scene.instances[p.first_instance];
                if (!i.in_hand || !i.shown) continue;
                const Model& m = *scene.models[p.model].model;
                std::vector<float4x4> places;
                p.pose.place(m.nodes, places);
                const float3 at = places[size_t(m.find_node("socket-muzzle"))].c[3].xyz();
                ++waiting, fidgeting += length(at - muzzle) > 1e-5f;
                muzzle = at;
            }
        tipped = max(tipped, std::fabs(show->camera().roll));
        if (!picture && frames % 30) return;
        if (finished) {
            // Four Hunters in a round, of whom you see at most three of your own.
            const int hunt = team == Team::kHunters ? 3 : 4;
            CHECK(awake(false) > 0 && awake(false) <= hunt, "%d Hunters have their pictures", awake(false));
            CHECK(awake(true) == (team == Team::kHunters ? kWeaponSlots : 0), "%d weapons of yours have their pictures", awake(true));
            if (frames == 600) {
                first = finish_in_hand(0);
                other = you;
                other.outfit.weapons[0].id = finish_table()[1].id;
                CHECK(show->wear(other), "another finish takes a new scene");
            }
            if (frames == 1200) second = finish_in_hand(0);
        }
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
        CHECK(plain >= objects + clutter.size(), "%d pieces for %d objects and %d small things", plain, objects, clutter.size());
        const CameraPose& camera = show->camera();
        const float3 off = view.at - camera.position;
        CHECK(off.x == 0 && off.z == 0 && (finished ? off.y > -0.03f && off.y < 0.13f : off.y == 0), "the camera is %.2f %.2f %.2f away", double(off.x), double(off.y), double(off.z));
        CHECK(camera.yaw == view.yaw && camera.pitch == view.pitch && camera.field_of_view < 84.1f, "the camera looks somewhere else");
        if (picture && std::strcmp(picture, "sliding") == 0) CHECK(s.me().slide_for > 0 && s.me().low > 0.9f && camera.roll > 0, "no slide after %.1f m/s", length(s.me().motion.velocity));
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
    // A Prop only shakes when it is hit, and here nobody finds it.
    CHECK((tipped > radians(0.3f)) == (team == Team::kHunters) && tipped < radians(7), "the camera tips over by %.2f degrees", double(tipped * 180 / kPi));
    if (finished && team == Team::kHunters) CHECK(fidgeting > waiting / 4 && fidgeting < waiting * 3 / 4, "the hands move in %d of %d frames of waiting", fidgeting, waiting);
    CHECK(!finished || (first && second && first != second && first->rules.finish != 0), "the finish did not change in the middle of the match");
    int went = 0;
    for (int i = 0; i < clutter.size(); ++i) {
        const float3 at = clutter.pose(i).position;
        went += length(at - before[size_t(i)].position) > 0.1f;
        CHECK(at.y > -5 && length(at - before[size_t(i)].position) < 25, "small thing %d went to %g %g %g", i, at.x, at.y, at.z);
    }
    CHECK(went > 5 && went < clutter.size(), "%d of %d small things were kicked", went, clutter.size());
    CHECK(!show->take_knocks().empty(), "nobody heard them");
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

// Everyone has the model of the Hunter they chose, with their weapon in its right hand, and leaves nothing behind.
void hunters_have_their_own_models() {
    std::string error;
    const std::vector<HunterKind> kinds = load_hunter_kinds(PH_CONTENT, error);
    CHECK(!kinds.empty(), "%s", error.c_str());
    std::vector<HunterLook> looks(1);  // The first is shown with stand-in shapes.
    for (const HunterKind& k : kinds) {
        if (!std::filesystem::exists(k.moves)) continue;
        HunterLook look;
        look.model = load_model(k.model, error);
        const auto moves = load_model(k.moves, error);
        if (look.model && moves) look.moves = read_hunter_moves(*look.model, *moves, error);
        CHECK(look.moves, "%s", error.c_str());
        if (look.moves) looks.push_back(look);
    }
    std::vector<std::shared_ptr<const Model>> carried;
    for (int w = 0; w < int(weapon_table().size()); ++w) carried.push_back(carried_weapon(PH_CONTENT, w, {}, error));

    Scene scene;
    const StandIns shapes(scene);
    HunterFigures figures(scene, shapes, 3, looks, carried);
    const size_t bodies = 3 * (looks.size() - 1);  // They come first, then the weapons.
    const auto shown = [&](size_t from, size_t to) {
        std::vector<size_t> all;
        for (size_t p = from; p < to; ++p)
            if (scene.instances[scene.puppets[p].first_instance].shown) all.push_back(p);
        return all;
    };
    std::vector<Client::Figure> two(2);
    two[0].player = 4, two[0].position = {3, 1, 2}, two[0].yaw = 0.8f, two[0].aiming = true;
    two[1].player = 9, two[1].position = {5, 1, 2}, two[1].weapon = 5;
    const auto play = [&](const HunterMotion::Ground& ground = {}) {
        for (int i = 0; i < 40; ++i) figures.update(scene, two, 1 / 60.f, ground);
    };
    for (size_t look = 0; look < looks.size(); ++look) {
        figures.wear(4, look);
        play();
        const std::vector<size_t> body = shown(0, bodies), weapons = shown(bodies, scene.puppets.size());
        CHECK(body.size() == (look > 0) && weapons.size() == 2, "look %zu: %zu bodies and %zu weapons on show", look, body.size(), weapons.size());
        float3 at, along;
        CHECK(figures.muzzle(4, at, along), "no muzzle");
        const float3 ahead(-ph::sin(0.8f), 0, -ph::cos(0.8f));
        CHECK(dot(along, ahead) > 0.99f && dot(at - two[0].position, ahead) > 0.4f && at.y > 2.2f, "look %zu aims along %.2f %.2f %.2f from %.2f m up", look, along.x, along.y, along.z, at.y - 1);
        if (body.size() != 1 || weapons.empty()) continue;
        const Puppet &hunter = scene.puppets[body[0]], &weapon = scene.puppets[weapons[0]];
        const auto place_of = [&](const Puppet& p, const char* name) {
            const Model& m = *scene.models[p.model].model;
            std::vector<float4x4> places;
            p.pose.place(m.nodes, places);
            const int node = m.find_node(name);
            CHECK(node >= 0, "no %s", name);
            return node < 0 ? float3() : (p.place * places[size_t(node)]).c[3].xyz();
        };
        const float apart = length(place_of(hunter, "hand_r") - place_of(weapon, "socket-grip"));
        CHECK(apart < 0.13f, "look %zu holds the weapon %.2f m from the hand", look, apart);
        // On a crate the map's floor is far below, and the feet stay on the crate.
        const float foot = place_of(hunter, "foot_l").y;
        play([](float3 p) { return p.y - 0.4f; });
        CHECK(abs(place_of(hunter, "foot_l").y - foot) < 0.03f, "look %zu: a foot went from %.2f to %.2f", look, foot, place_of(hunter, "foot_l").y);
    }
    // Whoever comes too close to the camera makes way for the view, with what they hold.
    const auto there = [&](float away) {
        figures.update(scene, two, 1 / 60.f, {}, {}, two[0].position + float3(away, 1.6f, 0));
        float least = 1, most = 0;
        for (const Puppet& p : scene.puppets)
            for (size_t i = 0; i < scene.models[p.model].model->parts.size(); ++i)
                if (const Instance& part = scene.instances[p.first_instance + i]; part.shown && length(part.transform.c[3].xyz() - two[0].position) < 1.8f) least = min(least, part.fade), most = max(most, part.fade);
        CHECK(least == most, "%.2f m away, %.2f of one part shows and %.2f of another", away, least, most);
        return least;
    };
    if (looks.size() > 1) {
        const float inside = there(0.3f), close = there(0.7f), beside = there(1.1f);
        CHECK(inside == 0 && close > 0.2f && close < 0.8f && beside == 1, "%.2f of them shows from inside, %.2f close by and %.2f beside", inside, close, beside);
    }
    figures.update(scene, {}, 1 / 60.f);
    for (size_t i = 0; i < scene.instances.size(); ++i) CHECK(!scene.instances[i].shown, "instance %zu stayed behind", i);
    float3 at, along;
    CHECK(!figures.muzzle(4, at, along), "a muzzle of someone out of sight");
}

// One film shows everything there is to do in a pool, and none of it happens on a map without one.
void films_a_swimmer() {
    Scene scene;
    std::string error;
    std::unique_ptr<MatchScene> show = MatchScene::create(PH_CONTENT, MapId::kBaths, nullptr, scene, error);
    CHECK(show, "%s", error.c_str());
    if (!show) return;
    Film film;
    film.moves = "swim", film.map = MapId::kBaths;
    int frames = 0, afloat = 0, dives = 0, shoots = 0, off = 0;
    float ends = -9;
    const bool shot = shoot_film(PH_CONTENT, film, scene, *show, [&](const Session& s, const char* name) {
        for (const Event& e : s.events()) shoots += e.what == What::kShot;
        if (!name) return;
        ++frames;
        float nearest = 1e9f;
        const Client::Figure* star = nullptr;
        for (const Client::Figure& f : s.hunters())
            if (const float far = length(f.position - show->camera().position); far < nearest) nearest = far, star = &f;
        if (!star) return void(++off);
        const float wet = s.solids().water_above(star->position);
        afloat += wet > 1.1f && wet < 1.6f, dives += wet > 2, ends = star->position.y;
    }, error);
    CHECK(shot, "%s", error.c_str());
    CHECK(off == 0, "nobody to be seen in %d frames", off);
    CHECK(afloat > 60 && dives > 15 && shoots > 1 && ends > -0.1f, "afloat in %d frames of %d, below in %d, %d shots, ends at %.2f", afloat, frames, dives, shoots, double(ends));
    film.map = MapId::kVillage;
    show = MatchScene::create(PH_CONTENT, MapId::kVillage, nullptr, scene = Scene(), error);
    CHECK(show && !shoot_film(PH_CONTENT, film, scene, *show, [](const Session&, const char*) {}, error), "somebody swims in the village");
}

// Films of a Hunter keep it in the middle of the picture, and it does what was asked.
void films_follow_the_star() {
    for (const auto& [moves, from] : {std::pair("slide", "side"), {"slide", "eyes"}, {"run", "front"}, {"slide-jump", "still"}, {"slide-shoot", "behind"},
                                     {"slide-crouch", "side"}, {"slide-kneel", "eyes"}, {"crouch", "front"}, {"crouch-walk", "side"}, {"reload", "side"}, {"reload-empty", "eyes"}, {"reload-look", "eyes"}, {"reload-fast", "eyes"}, {"reload-rush-empty", "eyes"}, {"inspect", "eyes"}, {"show", "eyes"}}) {
        Scene scene;
        std::string error;
        const std::unique_ptr<MatchScene> show = MatchScene::create(PH_CONTENT, MapId::kVillage, nullptr, scene, error);
        CHECK(show, "%s", error.c_str());
        if (!show) return;
        Film film;
        film.moves = moves, film.from = from;
        const bool own = film.from == "eyes", looks = film.moves == "inspect" || film.moves == "show", still = looks || film.moves.starts_with("reload"), low = film.moves.find("crouch") != std::string::npos || film.moves == "slide-kneel", runs = still || film.moves == "run" || film.moves.starts_with("crouch"), jumps = film.moves == "slide-jump";
        int frames = 0, slides = 0, crouches = 0, off = 0, flies = 0, reloads = 0, fast = 0, inspects = 0, opens = 0;
        float went = 0;
        float3 last;
        const bool shot = shoot_film(PH_CONTENT, film, scene, *show, [&](const Session& s, const char* name) {
            if (!name) return;
            float3 at = s.me().motion.position;
            bool sliding = s.me().slide_for > 0, crouching = s.me().crouched, grounded = s.me().motion.grounded, reloading = s.me().reload_left > 0;
            float nearest = 1e9f;
            for (const Client::Figure& f : s.hunters()) {
                const float3 way = f.position + float3(0, 0.85f, 0) - show->camera().position;
                if (own || length(way) > nearest) continue;
                nearest = length(way), at = f.position, sliding = f.sliding, crouching = f.crouching, grounded = f.grounded, reloading = f.reloading;
                off += dot(normalize(way), look_direction(show->camera())) < 0.95f;
            }
            if (frames) went += length(at - last);
            last = at;
            ++frames, slides += sliding, crouches += crouching, flies += !grounded, reloads += reloading;
            if (own && reloading) fast = s.me().reload_style;
            inspects += s.me().inspect_for > 0, opens += s.me().showing;
        }, error);
        CHECK(shot, "%s", error.c_str());
        CHECK(off == 0, "%s from %s: out of the picture in %d", moves, from, off);
        CHECK(low ? crouches > 30 : crouches == 0, "%s from %s: crouched in %d frames", moves, from, crouches);
        if (looks) CHECK(went < 0.3f && inspects > 100 && (film.moves == "show" ? opens > 200 : opens == 0), "%s from %s: %.1f m, inspects in %d frames, open in %d", moves, from, double(went), inspects, opens);
        else if (still) CHECK(went < 0.3f && reloads > 40 && reloads < 110 && fast == (film.moves.starts_with("reload-fast") ? 1 : film.moves.starts_with("reload-rush") ? 2 : 0), "%s from %s: %.1f m, reloads in %d frames", moves, from, double(went), reloads);
        else if (!low) CHECK(frames == 99 && went > 14 && went < 20, "%s from %s: %d frames, %.1f m", moves, from, frames, double(went));
        else CHECK(film.moves == "crouch" ? went < 0.3f : went > 12 && went < 20, "%s from %s: %.1f m", moves, from, double(went));
        CHECK(runs ? slides == 0 : slides > (jumps ? 9 : 20) && slides < 30, "%s from %s: slides in %d frames", moves, from, slides);
        CHECK((flies > 8) == jumps, "%s from %s: in the air in %d frames", moves, from, flies);
    }
}

}  // namespace

// Everyone's own finishes, with a renderer that takes a while to paint them.
void weapons_get_their_finishes() {
    std::string error;
    std::vector<std::shared_ptr<const Model>> carried;
    for (int w = 0; w < int(weapon_table().size()); ++w) carried.push_back(carried_weapon(PH_CONTENT, w, {}, error));
    Scene scene;
    const StandIns shapes(scene);
    HunterFigures figures(scene, shapes, 2, {}, carried, [](int weapon, const SkinChoice& finish) {
        std::string why;
        return weapon_paint(PH_CONTENT, weapon, finish, SeenFrom::kCarried, why);
    });
    const size_t images = scene.images.size(), materials = scene.materials.size();
    std::vector<const Painting*> painted(images);
    const ShownInFull in_full = [&](const Scene& s, uint32_t i) { return painted[i] == s.images[i].painting.get(); };

    std::vector<Client::Figure> seen;
    const auto play = [&](int frames, bool paints) {
        for (int i = 0; i < frames; ++i) {
            figures.update(scene, seen, 1 / 60.f, {}, in_full);
            std::this_thread::sleep_for(std::chrono::milliseconds(2));
            for (size_t p = 0; paints && p < images; ++p) painted[p] = scene.images[p].painting.get();
        }
    };
    const auto kit = [&](size_t finish) {
        static constexpr const char* kFinishes[] = {"krakens-toll", "lantern-dragon", "plaza-tile", "clockmaker", "bonehead", "sapphire", "ruby"};
        Kit k;
        for (SkinChoice& s : k.outfit.weapons) s = {kFinishes[finish], 0.1f, 5};
        return k;
    };
    // What the weapon of each figure is painted with. Null while it is plain and small.
    const auto on_show = [&] {
        std::vector<const Painting*> all;
        for (const Puppet& p : scene.puppets) {
            const Instance& i = scene.instances[p.first_instance];
            if (!i.shown) continue;
            const uint32_t image = scene.materials[i.material].colour_image - 1;
            CHECK(image < images && scene.images[image].painting, "a weapon has no pictures");
            all.push_back(scene.images[image].users ? scene.images[image].painting.get() : nullptr);
            if (scene.images[image].users) CHECK(painted[image] == all.back(), "a weapon shows pictures that are not painted yet");
        }
        return all;
    };
    const auto paintings = [&] {
        std::set<const Painting*> all;
        for (const ImageFile& i : scene.images)
            if (i.users && i.painting) all.insert(i.painting.get());
        return all.size();
    };

    play(5, true);
    CHECK(paintings() == 0, "%zu paintings before anyone came", paintings());
    figures.wear(1, 0, kit(0)), figures.wear(2, 0, kit(1));
    play(150, false);
    CHECK(paintings() == 6, "%zu paintings for two Hunters with three weapons each", paintings());
    seen.resize(2);
    seen[0].player = 1, seen[1].player = 2;
    play(1, false);
    CHECK(on_show() == std::vector<const Painting*>(2), "a finish shows before it is painted");
    play(3, true);
    const std::vector<const Painting*> theirs = on_show();
    CHECK(theirs.size() == 2 && theirs[0] && theirs[1] && theirs[0] != theirs[1], "two Hunters do not have their own finishes");
    CHECK(paintings() == 6, "%zu paintings", paintings());

    // Someone with the same taste shares them. Whoever is gone takes theirs along.
    figures.wear(2, 0, kit(0));
    play(150, true);
    const std::vector<const Painting*> same = on_show();
    CHECK(same.size() == 2 && same[0] == theirs[0] && same[1] == same[0] && paintings() == 3, "%zu paintings for the same finishes", paintings());
    // A weapon that nobody was told about, and more finishes than there is room for.
    seen[1].weapon = 1;
    for (int p = 3; p < 7; ++p) figures.wear(p, 0, kit(size_t(p)));
    play(200, true);
    CHECK(on_show()[1] && paintings() == 6, "%zu paintings with six Hunters where two were planned", paintings());
    for (int p = 0; p < kMaxPlayers; ++p) figures.leave_out(p);
    seen.clear();
    play(150, true);
    CHECK(paintings() == 0, "%zu paintings are left", paintings());
    CHECK(scene.images.size() == images && scene.materials.size() == materials, "the scene grew");
}

// The numbers of the counter on the weapon in your hands go up with a catch, one after the other.
void the_counter_counts() {
    Scene scene;
    std::string error;
    CatchCounter counter;
    CHECK(counter.load(PH_CONTENT, scene, error), "%s", error.c_str());
    Slots slots(scene, CatchCounter::kPieces, PuppetKind::kInHand, false);
    const auto shown = [&](int weapon, int count, float seconds) {
        counter.update(weapon, count, seconds);
        counter.add_to(slots, scene, {});
        slots.finish(scene);
        std::vector<uint32_t> all;
        for (const Instance& i : scene.instances)
            if (i.shown) all.push_back(i.mesh);
        return all;
    };
    const std::vector<uint32_t> before = shown(0, 199, 0.1f), first = shown(0, 200, 0.01f), last = shown(0, 200, 1), other = shown(1, 199, 0.01f);
    CHECK(before.size() == CatchCounter::kPieces && first == before, "the old numbers go at once");
    CHECK(last != before && last[2] == before[2] && last[4] == before[2] && last[5] == before[2], "200 is not there");
    CHECK(other == before, "another weapon rolls its numbers");
}

// You are caught, and the picture goes to the Hunter who did it, with their arms, their gloves and their finish, and back.
void replays_show_the_other_hunter() {
    const std::string content = PH_CONTENT;
    int shown = 0, others = 0;
    for (uint64_t seed = 1; seed < 20 && shown < 2; ++seed) {
        Scene scene;
        std::string error;
        PlayerCard card;
        card.outfit.hunter = "nonna";
        card.outfit.gloves.id = "quench-gloves";
        const Kit you{card.outfit, card.loadout};
        MatchSetup setup;
        setup.content = content;
        setup.seed = seed;
        setup.bot_skill = 1;
        const std::unique_ptr<Session> s = Session::practice(card, setup);
        s->hosted()->stop_clock();
        std::unique_ptr<MatchScene> show;
        FrameInput in;
        const auto frame = [&] {
            for (int i = 0; i < 2; ++i) s->hosted()->step();
            s->advance(1.0 / 30, in);
            in = {};
            if (!s->has_picture()) return;
            if (!show && error.empty()) show = MatchScene::create(content, s->map().id, &you, scene, error);
            if (!show || s->hud().stage == Stage::kWaiting) return;
            show->update(scene, *s, 1.f / 30);
            // The Hunter's gloves are painted in the background before the replay begins. A match here goes by many times
            // faster than a real one and would not leave the time for it.
            const auto painted = [&] { return std::any_of(scene.images.begin(), scene.images.end(), [](const ImageFile& i) { return i.name == "gloves of a guest" && i.painting; }); };
            for (int i = 0; i < 20000 && s->replay() && !s->replaying() && !painted(); ++i) {
                std::this_thread::sleep_for(std::chrono::milliseconds(1));
                show->update(scene, *s, 0);
            }
        };
        const auto wait = [&](int seconds, auto until) {
            for (int i = 0; i < seconds * 30 && !until(); ++i) frame();
            return until();
        };
        const HudState& hud = s->hud();
        wait(3, [&] { return s->state() == Session::State::kPlaying; });
        s->take_side(int(seed & 1));
        wait(20, [&] { return hud.stage == Stage::kHiding && hud.team != Team::kNone; });
        CHECK(show, "%s", error.c_str());
        if (!show || hud.team != Team::kProps) continue;
        in.choose = 1;
        if (!wait(260, [&] { return s->replaying() || hud.stage == Stage::kRoundOver; }) || !s->replaying()) continue;
        ++shown;
        const int hunter = s->replay()->hunter;
        const size_t meshes = scene.meshes.size(), images = scene.images.size();
        const auto in_hand = [&] {
            std::map<std::string, const Model*> all;  // The model that every piece in hand is of.
            for (const Puppet& p : scene.puppets)
                for (size_t i = 0; i < scene.models[p.model].model->parts.size(); ++i) {
                    const Instance& at = scene.instances[p.first_instance + i];
                    if (!at.in_hand || !at.shown) continue;
                    const std::string& name = scene.models[p.model].model->parts[i].name;
                    CHECK(finite(at.transform) && all.emplace(name, scene.models[p.model].model.get()).second, "two of %s", name.c_str());
                }
            return all;
        };
        frame(), frame();
        // The gloves and arms are not part of the weapon's own model now, because yours are.
        const auto theirs = in_hand();
        CHECK(theirs.count("left-glove") && theirs.count("right-arm") && theirs.size() > 5, "%zu pieces in hand", theirs.size());
        others += theirs.count("left-glove") && theirs.at("left-glove") != theirs.at("left-arm");
        CHECK(length(show->camera().position - s->camera().at) < 0.2f && s->eyes() == hunter, "the camera is not in the Hunter's head");
        float most = 0;
        float3 last = show->camera().position;
        while (s->replaying() && hud.stage != Stage::kRoundOver) {
            frame();
            if (s->replaying()) most = max(most, length(show->camera().position - last));
            last = show->camera().position;
            for (const Client::Figure& f : s->hunters()) CHECK(!s->replaying() || f.player != hunter, "the Hunter stands in the way");
        }
        CHECK(most < 0.35f, "the camera jumps by %.2f metres", double(most));
        if (hud.stage == Stage::kRoundOver) continue;
        frame();
        CHECK(in_hand().empty(), "the hands stay");
        CHECK(wait(5, [&] { return std::none_of(scene.images.begin(), scene.images.end(), [](const ImageFile& i) { return i.name == "gloves of a guest" && i.painting; }); }), "the pictures of the gloves stay");
        CHECK(scene.meshes.size() == meshes && scene.images.size() == images, "the scene grew");
    }
    printf("%d replays, %d with other hands\n", shown, others);
    CHECK(shown > 0 && others == shown, "%d of %d replays show the Hunter's own hands", others, shown);
}

int main(int argc, char** argv) {
    const std::string part = argc > 1 ? argv[1] : "";
    if (part.empty() || part == "hunter") {
        arms_and_legs_keep_their_length();
        nothing_hides_your_own_prop();
        hunters_have_their_own_models();
        weapons_get_their_finishes();
        the_counter_counts();
        shows_the_match(Team::kHunters, true);
        shows_the_match(Team::kHunters, false);
    }
    if (part.empty() || part == "replay") replays_show_the_other_hunter();
    if (part.empty() || part == "prop") shows_the_match(Team::kProps, true);
    if (part == "swim") return films_a_swimmer(), report();
    if (part.empty() || part == "films") films_follow_the_star(), films_a_swimmer();
    return report();
}
