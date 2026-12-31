#import "app/chip_watch.h"
#import "app/offscreen.h"

#import <Foundation/Foundation.h>
#import <ImageIO/ImageIO.h>
#import <UniformTypeIdentifiers/UniformTypeIdentifiers.h>

#include <algorithm>
#include <chrono>
#include <filesystem>
#include <map>
#include <mutex>
#include <optional>
#include <random>
#include <sstream>

#import "app/hunter_pictures.h"
#import "app/interface_host.h"
#import "app/menu_world.h"
#import "app/hitch_check.h"
#import "app/memory_check.h"
#import "app/menus_check.h"
#import "app/settings_check.h"
#include "metal/light_file.h"
#include "metal/pictures.h"
#import "metal/hunter_renderer.h"
#import "metal/opening_film.h"
#import "metal/renderer.h"
#import "metal/ui_renderer.h"
#include "play/armory.h"
#include "scene/puppet.h"
#include "scene/greybox.h"
#include "scene/light_card.h"

namespace ph {

std::string option(const std::vector<std::string>& a, const std::string& name, const std::string& fallback) {
    for (size_t i = 0; i + 1 < a.size(); ++i)
        if (a[i] == name) return a[i + 1];
    return fallback;
}
bool has_option(const std::vector<std::string>& a, const std::string& name) { return std::find(a.begin(), a.end(), name) != a.end(); }

bool phase_option(const std::vector<std::string>& a, const std::string& which, Phase& phase) {
    const std::string name = option(a, which, "hunt");
    if (name == "hiding") phase = Phase::kHiding;
    else if (name == "hunt") phase = Phase::kActiveHunt;
    else if (name == "frenzy") phase = Phase::kFinalFrenzy;
    else return false;
    return true;
}

bool draw_options(const std::vector<std::string>& args, DrawOptions& options) {
    const std::string quality = option(args, "--quality", "high");
    if (quality == "balanced") options.quality = Quality::kBalanced;
    else if (quality == "ultra") options.quality = Quality::kUltra;
    else if (quality != "high") return false;
    options.scale = std::stof(option(args, "--scale", "1"));
    options.motion_blur = has_option(args, "--motion-blur");
    options.less_when_blurred = !has_option(args, "--every-pixel");
    return options.scale >= 0.25f && options.scale <= 1;
}

std::string content_folder(const std::vector<std::string>& args) { return option(args, "--content", std::string(NSBundle.mainBundle.resourcePath.UTF8String) + "/content"); }

// False if there is no such map.
static bool map_option(const std::vector<std::string>& args, MapId& id) {
    for (int i = 0; i < kMapCount; ++i)
        if (option(args, "--map", "") == map_folder(MapId(i))) return id = MapId(i), true;
    return false;
}

bool make_scene(const std::vector<std::string>& args, Scene& scene, std::string& error) {
    MapFile map;
    MapId id;
    if (!has_option(args, "--map")) {
        scene = make_greybox(option(args, "--load", "greybox") == "budget" ? GreyboxLoad::kFinalArtBudget : GreyboxLoad::kNormal);
    } else if (!map_option(args, id)) {
        error = "--map must be village, workshop, harbor, kitchen, gulch, baths, layover or lido";
        return false;
    } else if (!load_map(content_folder(args), id, map, error) || !load_map_scene(content_folder(args), map, scene, error)) {
        return false;
    }
    scene.full_shapes = has_option(args, "--full-shapes");
    return true;
}

// Puts an object in every spot, let down onto what is below, much as a round does. One slot stays free.
static bool fill_spots(const std::vector<std::string>& args, PropsOnShow& props, Scene& scene, std::string& error) {
    MapId id;
    MapFile map;
    if (!map_option(args, id)) {
        error = "--props needs a --map";
        return false;
    }
    if (!load_map(content_folder(args), id, map, error) || !props.load(content_folder(args), id, int(map.rules.spots.size()) + 1, scene, error)) return false;
    std::minstd_rand random(unsigned(std::stoi(option(args, "--props", "1"))));
    const std::vector<int> forms = forms_of(id);
    for (size_t i = 0; i < map.rules.spots.size(); ++i) {
        const LooseSpot& spot = map.rules.spots[i];
        std::vector<int> fitting;
        for (int form : forms)
            if (spot.tiers >> (form_table()[size_t(form)].tier - 1) & 1) fitting.push_back(form);
        if (fitting.empty()) continue;
        float ground = map.rules.lo.y;
        for (const Aabb& s : scene.solids)
            if (spot.at.x > s.lo.x && spot.at.x < s.hi.x && spot.at.z > s.lo.z && spot.at.z < s.hi.z && s.hi.y <= spot.at.y + 0.01f) ground = std::max(ground, s.hi.y);
        const float turn = radians(spot.yaw + float(random() % 41) - 20);
        props.show(scene, int(i), fitting[random() % fitting.size()], {{spot.at.x, ground, spot.at.z}, turned_by(turn)});
        props.fade(scene, int(i), std::stof(option(args, "--fade", "1")));
    }
    return true;
}

bool TryOut::load(const std::vector<std::string>& args, Scene& scene, std::string& error) {
    const std::string clip = option(args, "--clip", "");
    const float at = std::stof(option(args, "--clip-time", "0"));
    still = !clip.empty();
    if (has_option(args, "--props") && !fill_spots(args, props, scene, error)) return false;
    if (has_option(args, "--passer")) {
        MapId id;
        if (!map_option(args, id) || (passer_ = find_form(option(args, "--passer", "").c_str())) < 0 || form_table()[size_t(passer_)].map != id) {
            error = "--passer needs a --map and the name of a prop in it";
            return false;
        }
        std::vector<float> numbers;
        std::stringstream list(option(args, "--way", ""));
        for (std::string n; std::getline(list, n, ',');) numbers.push_back(std::stof(n));
        if (numbers.empty() || numbers.size() % 3) {
            error = "--way needs three numbers for each point";
            return false;
        }
        for (size_t i = 0; i < numbers.size(); i += 3) way_.push_back({numbers[i], numbers[i + 1], numbers[i + 2]});
        if (!props.most() && !props.load(content_folder(args), id, 1, scene, error)) return false;
        foot_ = way_[0];
        if (way_.size() > 1) yaw_ = heading_ = std::atan2(way_[1].x - foot_.x, way_[1].z - foot_.z);
        pass(scene, 0);
    }
    if (has_option(args, "--hands") || has_option(args, "--weapon")) {
        const std::string name = option(args, "--weapon", ""), file = name.empty() ? std::filesystem::path(option(args, "--hands", "")).filename().string() : name;
        const float wear = std::stof(option(args, "--wear", "0"));
        auto model = name.empty() ? load_model(option(args, "--hands", ""), error)
                                  : first_person_weapon(content_folder(args), find_weapon(name.c_str()), {option(args, "--finish", ""), wear, std::stoi(option(args, "--pattern", "0"))},
                                                        {option(args, "--gloves", ""), wear}, option(args, "--hunter-is", "marshal"), error);
        if (!model) return false;
        hands = std::make_unique<Hands>(scene, add_model(scene, model));
        // A file named after a weapon gets that weapon's rate of fire and ammunition.
        for (const Weapon& w : weapon_table())
            if (file.starts_with(w.id)) hands->use(w);
        if (still ? !hands->show(clip, at) : !hands->draw()) {
            error = "The weapon has no clip named " + (still ? clip : std::string("draw"));
            return false;
        }
    }
    if (has_option(args, "--hunter")) {
        std::vector<std::pair<uint32_t, const Clip*>> kinds;
        std::stringstream files(option(args, "--hunter", ""));
        for (std::string file; std::getline(files, file, ',');) {
            auto model = load_model(file, error);
            if (!model) return false;
            kinds.push_back({add_model(scene, model), still && !hands ? model->find_clip(clip) : model->clips.empty() ? nullptr : &model->clips[0]});
        }
        if (kinds.empty()) return error = "--hunter needs a file", false;
        const int count = std::clamp(std::stoi(option(args, "--hunter-count", "1")), 1, 100);
        for (int i = 0; i < count; ++i) {
            const float turn = 2 * kPi * float(i) / float(count);
            const float4x4 place = count == 1 ? translation({2.4f, 0, 6.4f}) * rotation({0, 1, 0}, radians(25)) : translation({5.5f * sin(turn), 0, 1 + 5.5f * cos(turn)}) * rotation({0, 1, 0}, turn);
            const auto [loaded, c] = kinds[size_t(i) % kinds.size()];
            hunters.push_back(add_puppet(scene, loaded, place, PuppetKind::kHunter));
            hunter_players.emplace_back();
            if (c) hunter_players.back().play(*c, true);
            hunter_players.back().advance(still && !hands ? at : float(i) * 0.37f);  // Not all in step.
        }
        std::string list = option(args, "--expression", "");
        for (size_t from = 0; from < list.size();) {
            const size_t end = std::min(list.find(',', from), list.size()), equals = list.find('=', from);
            if (equals >= end) break;
            expressions.push_back({list.substr(from, equals - from), std::stof(list.substr(equals + 1, end - equals - 1))});
            from = end + 1;
        }
    }
    return true;
}

void TryOut::pass(Scene& scene, float seconds) {
    if (passer_ < 0) return;
    float left = 5.2f * seconds;  // About as fast as a Prop sprints.
    while (left > 0 && !way_.empty()) {
        const float3 to = way_[0] - foot_;
        const float far = length(to);
        if (far > left) {
            foot_ = foot_ + to * (left / far);
            heading_ = std::atan2(to.x, to.z);
        } else {
            foot_ = way_[0];
            way_.erase(way_.begin());
        }
        left -= far;
    }
    yaw_ += wrap_angle(heading_ - yaw_) * min(1.f, 12 * seconds);
    const float3 size = form_table()[size_t(passer_)].size;
    brushes_.go(scene, trail_, foot_, size.y, ClothBrushes::weight(size), seconds);
    brushes_.update(scene, seconds);
    props.show(scene, props.most() - 1, passer_, {foot_, turned_by(yaw_)});
}

void TryOut::update(Scene& scene, CameraPose& camera, float seconds) {
    if (still) seconds = 0;
    if (hands) {
        camera.hand_field_of_view = hands->field_of_view();
        hands->reload_speed = scene.daylight.target() == Phase::kFinalFrenzy ? Rules().frenzy_reload : 1;
        hands->update(scene, camera, seconds);
    }
    for (size_t h = 0; h < hunters.size(); ++h) {
        Puppet& a = scene.puppets[hunters[h]];
        const Model& m = *scene.models[a.model].model;
        hunter_players[h].advance(seconds);
        hunter_players[h].pose(m.nodes, a.pose);
        if (!expressions.empty()) {  // Named ones replace whatever the animation asks for.
            std::fill(a.pose.expressions.begin(), a.pose.expressions.end(), 0.f);
            for (const ModelPart& part : m.parts)
                for (size_t i = 0; i < part.expressions.size(); ++i)
                    for (const auto& [name, amount] : expressions)
                        if (part.expressions[i] == name) a.pose.expressions[size_t(a.pose.first_expression[size_t(part.node)]) + i] = amount;
        }
        update_puppet(scene, hunters[h]);
    }
}

CameraPose tour(float progress) {
    struct Stop {
        float3 at, look;
    };
    static const Stop stops[] = {
        {{5.2f, 1.7f, 11.5f}, {-2.5f, 1.4f, -6}}, {{2.2f, 1.6f, 7.6f}, {-4, 1.1f, 3.4f}},     {{-3.0f, 1.5f, 7.4f}, {-3.4f, 1.0f, 4.6f}},
        {{-6.4f, 1.6f, 4.2f}, {-9, 1.4f, -2}},    {{-7.0f, 1.65f, 0.3f}, {-13, 1.3f, 0}},     {{-10.5f, 1.65f, 0.4f}, {-14.5f, 1.0f, -1.8f}},
        {{-10.2f, 1.65f, 1.0f}, {-4, 1.4f, -2}},  {{-6.0f, 1.65f, -4.5f}, {-5, 1.3f, -9}},    {{0.5f, 1.7f, -6.0f}, {5, 1.4f, -10}},
        {{7.5f, 1.7f, -3.0f}, {0, 1.6f, 3}},      {{8.4f, 1.7f, 4.5f}, {-3, 1.6f, -4}},       {{5.2f, 1.7f, 11.5f}, {-2.5f, 1.4f, -6}}};
    const int n = int(std::size(stops));
    float t = saturate(progress) * (n - 1);
    int i = std::min(int(t), n - 2);
    float k = t - i;
    auto curve = [&](auto get) {
        float3 a = get(stops[std::max(i - 1, 0)]), b = get(stops[i]), c = get(stops[i + 1]), d = get(stops[std::min(i + 2, n - 1)]);
        return 0.5f * (2 * b + (c - a) * k + (2 * a - 5 * b + 4 * c - d) * (k * k) + (3 * b - a - 3 * c + d) * (k * k * k));
    };
    CameraPose p;
    p.position = curve([](const Stop& s) { return s.at; });
    float3 d = normalize(curve([](const Stop& s) { return s.look; }) - p.position);
    p.yaw = std::atan2(-d.x, -d.z);
    p.pitch = std::asin(d.y);
    return p;
}

namespace {

double percentile(std::vector<double> v, double p) {
    if (v.empty()) return 0;
    std::sort(v.begin(), v.end());
    return v[std::min(v.size() - 1, size_t(p * double(v.size())))];
}
double mean(const std::vector<double>& v) {
    double s = 0;
    for (double x : v) s += x;
    return v.empty() ? 0 : s / double(v.size());
}
NSDictionary* summary(const std::vector<double>& v) {
    return @{@"average" : @(mean(v)), @"fastest_tenth" : @(percentile(v, 0.1)), @"median" : @(percentile(v, 0.5)), @"p99" : @(percentile(v, 0.99)), @"worst" : @(percentile(v, 1))};
}

id<MTLBuffer> read_pixels(id<MTLDevice> device, id<MTLTexture> texture) {
    NSUInteger w = texture.width, h = texture.height, row = w * 4;
    id<MTLBuffer> pixels = [device newBufferWithLength:row * h options:MTLResourceStorageModeShared];
    id<MTLCommandBuffer> c = [[device newCommandQueue] commandBuffer];
    id<MTLBlitCommandEncoder> b = [c blitCommandEncoder];
    [b copyFromTexture:texture sourceSlice:0 sourceLevel:0 sourceOrigin:MTLOriginMake(0, 0, 0) sourceSize:MTLSizeMake(w, h, 1)
                       toBuffer:pixels destinationOffset:0 destinationBytesPerRow:row destinationBytesPerImage:row * h];
    [b endEncoding];
    [c commit];
    [c waitUntilCompleted];
    return pixels;
}

// Draws the light card at each time of day and compares it with the art book.
bool light_matches(Renderer& renderer, Scene& scene, id<MTLDevice> device, id<MTLTexture> target) {
    bool all = true;
    for (int phase = 0; phase < kPhaseCount; ++phase) {
        scene.daylight.set(Phase(phase));
        for (int i = 0; i < 60; ++i)
            @autoreleasepool { renderer.draw(scene, light_card_camera(), 0, target, nil, nullptr); }
        renderer.wait_until_idle();
        id<MTLBuffer> pixels = read_pixels(device, target);
        auto* bytes = static_cast<const uint8_t*>(pixels.contents);
        for (const LightCheck& check : kLightChecks) {
            const int reach = 6, w = int(target.width), cx = int(check.x * float(w)), cy = int(check.y * float(target.height));
            int sum[3] = {};
            for (int y = cy - reach; y <= cy + reach; ++y)
                for (int x = cx - reach; x <= cx + reach; ++x)
                    for (int c = 0; c < 3; ++c) sum[c] += bytes[(y * w + x) * 4 + 2 - c];
            const int n = (2 * reach + 1) * (2 * reach + 1);
            bool ok = true;
            for (int c = 0; c < 3; ++c) ok = ok && std::abs(sum[c] / n - check.rgb[phase][c]) <= kLightCheckTolerance;
            static const char* const names[kPhaseCount] = {"hiding", "hunt", "frenzy"};
            printf("%-6s %-6s %-22s art book %3d %3d %3d, game %3d %3d %3d\n", ok ? "ok" : "FAILED", names[phase], check.name, check.rgb[phase][0], check.rgb[phase][1], check.rgb[phase][2],
                   sum[0] / n, sum[1] / n, sum[2] / n);
            all = all && ok;
        }
    }
    return all;
}

CameraPose looking(float3 from, float3 at, float degrees) {
    const float3 ahead = normalize(at - from);
    return {.position = from, .yaw = std::atan2(-ahead.x, -ahead.z), .pitch = std::asin(ahead.y), .field_of_view = degrees};
}

// Looks around the plaza for black patches. One bad number in one pixel can spread into a large one.
bool nothing_is_black(Renderer& renderer, Scene& scene, id<MTLDevice> device, id<MTLTexture> target) {
    bool all = true;
    for (int stop = 0; stop <= 24; ++stop) {
        CameraPose camera = tour(float(stop) / 24);
        scene.daylight.set(Phase(stop % kPhaseCount));
        if (stop == 24) {  // Where one was found.
            camera = looking({3.6f, 1.6f, 9}, {2.4f, 1, 6.4f}, 60);
            scene.daylight.set(Phase::kActiveHunt);
        }
        for (int i = 0; i < 6; ++i)
            @autoreleasepool { renderer.draw(scene, camera, 2, target, nil, nullptr); }
        renderer.wait_until_idle();
        id<MTLBuffer> pixels = read_pixels(device, target);
        auto* bytes = static_cast<const uint8_t*>(pixels.contents);
        size_t black = 0;
        const size_t count = target.width * target.height;
        for (size_t i = 0; i < count; ++i) black += bytes[i * 4] + bytes[i * 4 + 1] + bytes[i * 4 + 2] == 0;
        if (black * 200 < count) continue;
        printf("FAILED stop %d: %.1f%% of the picture is black\n", stop, double(black) * 100 / double(count));
        all = false;
    }
    if (all) printf("No black patches anywhere in the plaza\n");
    return all;
}

}  // namespace

bool save_png(id<MTLDevice> device, id<MTLTexture> texture, NSString* path) {
    NSUInteger w = texture.width, h = texture.height, row = w * 4;
    id<MTLBuffer> pixels = read_pixels(device, texture);
    CGColorSpaceRef space = CGColorSpaceCreateWithName(kCGColorSpaceSRGB);
    CGContextRef context = CGBitmapContextCreate(pixels.contents, w, h, 8, row, space, uint32_t(kCGImageAlphaNoneSkipFirst) | uint32_t(kCGBitmapByteOrder32Little));
    CGImageRef image = CGBitmapContextCreateImage(context);
    const bool jpeg = [path.pathExtension isEqualToString:@"jpg"];
    CGImageDestinationRef out = CGImageDestinationCreateWithURL((__bridge CFURLRef)[NSURL fileURLWithPath:path], (__bridge CFStringRef)(jpeg ? UTTypeJPEG : UTTypePNG).identifier, 1, nullptr);
    bool ok = false;
    if (out) {
        CGImageDestinationAddImage(out, image, (__bridge CFDictionaryRef)@{(__bridge NSString*)kCGImageDestinationLossyCompressionQuality : @0.92});
        ok = CGImageDestinationFinalize(out);
        CFRelease(out);
    }
    CGImageRelease(image);
    CGContextRelease(context);
    CGColorSpaceRelease(space);
    return ok;
}

namespace {

// The time of day that goes with a screen.
Phase light_for(const HudState& hud) {
    if (!hud.in_match) return Phase::kHiding;
    return hud.stage == Stage::kHiding ? Phase::kHiding : hud.stage == Stage::kFrenzy ? Phase::kFinalFrenzy : Phase::kActiveHunt;
}

// The place behind the menus, for whoever the interface says stands there. Null on failure, after saying why.
std::unique_ptr<MenuWorld> menus_for(const std::vector<std::string>& args, InterfaceHost& host, const DrawOptions& options, id<MTLDevice> device, id<MTLTexture> target) {
    std::string error;
    auto menus = MenuWorld::make(device, target.pixelFormat, content_folder(args), menu_look(host.interface().profile, host.interface().hunter_kinds), error);
    if (!menus) return fprintf(stderr, "%s\n", error.c_str()), nullptr;
    menus->renderer->set_overlay(host.overlay());
    menus->renderer->set_options(options);
    menus->renderer->resize(uint32_t(target.width), uint32_t(target.height));
    menus->renderer->catch_up(menus->scene);
    printf("The place behind the menus took %.2f s, %.2f of them for its light%s.\n", menus->seconds_to_make, menus->renderer->bake_seconds(),
           menus->renderer->light_was_stored() ? ", which was stored" : "");
    return menus;
}

void choose_looks(const std::vector<std::string>& args, Interface& ui) {
    std::string& hunter = ui.profile.hunter;
    hunter = option(args, "--hunter-is", hunter);
    if (const int w = find_weapon(option(args, "--weapon", "").c_str()); w >= 0) {
        ui.progress.everything = true;  // Nobody has earned what is asked for here.
        Profile& p = ui.profile;
        const auto finishes = finish_table();
        const auto at = std::find_if(finishes.begin(), finishes.end(), [&](const Finish& f) { return option(args, "--finish", "") == f.id; });
        p.loadout.weapon[size_t(weapon_table()[size_t(w)].slot())] = uint8_t(w);
        p.finish[w] = at == finishes.end() ? -1 : int(at - finishes.begin());
        p.wear[w] = std::stof(option(args, "--wear", "0"));
        ui.carry(w);
    }
}

// Which keys a player presses in a film, and when: "1:F,1.2:F,4:Right" has the seconds first.
bool read_keys(const std::string& text, std::vector<std::pair<float, Key>>& out) {
    static const std::map<std::string, Key> named = {{"Left", Key::kLeft}, {"Right", Key::kRight}, {"Up", Key::kUp}, {"Down", Key::kDown}, {"Return", Key::kReturn}, {"Esc", Key::kEscape}, {"Tab", Key::kTab}};
    std::stringstream list(text);
    for (std::string one; std::getline(list, one, ',');) {
        const size_t colon = one.find(':');
        if (colon == std::string::npos || colon == 0) return false;
        const std::string name = one.substr(colon + 1);
        const auto at = named.find(name);
        if (at == named.end() && (name.size() != 1 || name[0] < 'A' || name[0] > 'Z')) return false;
        out.push_back({float(std::atof(one.c_str())), at != named.end() ? at->second : Key(int(Key::kA) + name[0] - 'A')});
    }
    return true;
}

// Pictures of the interface: one screen by name, or "all" into a folder. With --seconds, a film of one.
int picture_screens(const std::vector<std::string>& args, InterfaceHost& host, const DrawOptions& options, Renderer& renderer, Scene& scene, id<MTLDevice> device, id<MTLTexture> target) {
    const std::string which = option(args, "--screen", "main");
    const bool all = which == "all";
    const std::vector<std::string> names = all ? SampleMatch::scenes() : std::vector<std::string>{which};
    Settings& s = host.interface().settings;
    s.text_size = std::stoi(option(args, "--text-size", "0"));
    s.solid_panels = has_option(args, "--solid");
    choose_looks(args, host.interface());
    std::unique_ptr<MenuWorld> menus;
    const float2 pixels(float(target.width), float(target.height));
    float clock = 0;
    for (const std::string& name : names) {
        if (!host.show_sample(name, true)) {
            fprintf(stderr, "There is no screen called %s. Use one of:", name.c_str());
            for (const std::string& n : SampleMatch::scenes()) fprintf(stderr, " %s", n.c_str());
            fprintf(stderr, "\n");
            return 1;
        }
        if (!has_option(args, "--phase")) scene.daylight.set(light_for(host.hud()));
        // Any controller button changes the hints. This one does nothing in the menus.
        if (has_option(args, "--controller")) host.interface().handle({.what = InputEvent::What::kPress, .key = Key::kPadL3});
        const float time = 2;
        animate(scene, time);
        if (!host.interface().in_match() && !menus && !(menus = menus_for(args, host, options, device, target))) return 1;
        const auto draw = [&](float seconds) {
            if (host.interface().in_match()) return renderer.draw(scene, tour(std::stof(option(args, "--at", "0.3"))), time, target, nil, nullptr);
            clock += seconds;
            animate(menus->scene, clock);
            menus->show->update(menus->scene, host.interface().menu_shot(), seconds);
            if (!host.draw_behind(*menus->renderer, target, nil, nullptr)) menus->renderer->draw(menus->scene, menus->show->camera(), clock, target, nil, nullptr);
        };
        for (int i = 0; i < 50; ++i)
            @autoreleasepool {
                host.update(1 / 60.f, pixels);
                if (i == 37) host.finish_loading();
                if (i < 38) continue;  // The interface has to settle. The world does not.
                draw(host.interface().in_match() ? 0 : 0.25f);  // The camera has to get to where this screen wants it.
            }
        renderer.wait_until_idle();
        if (menus) menus->renderer->wait_until_idle();
        if (has_option(args, "--seconds") && !all) {
            const int kRate = std::clamp(std::stoi(option(args, "--rate", "30")), 1, 120);
            const int count = int(std::stof(option(args, "--seconds", "1")) * float(kRate));
            NSString* const film = @(option(args, "--screenshot", "film.png").c_str()).stringByDeletingPathExtension;
            std::vector<std::pair<float, Key>> keys;
            if (!read_keys(option(args, "--keys", ""), keys)) return fprintf(stderr, "--keys must look like 1:F,1.2:F,4:Right\n"), 1;
            size_t next = 0;
            const CFTimeInterval began = CACurrentMediaTime();
            // As when the game starts: with the studio's film on top, or right after it.
            std::unique_ptr<OpeningFilm> studio;
            std::unique_ptr<Opening> opening;
            bool greets = menus != nullptr;
            if (const std::string which_one = option(args, "--opening", "none"); which_one != "none") {
                std::string error;
                if (!(studio = OpeningFilm::create(device, [NSBundle.mainBundle URLForResource:@"shaders" withExtension:@"metallib"], content_folder(args) + "/ui/opening", error)))
                    return fprintf(stderr, "%s\n", error.c_str()), 1;
                opening = std::make_unique<Opening>(Opening::Choices{.whole = which_one == "first", .still = s.reduce_motion, .soft = s.soften_flashes}, 0);
                opening->ready(0);
                if (which_one == "first") host.interface().arrive();
            }
            for (int i = 0; i < count; ++i) @autoreleasepool {
                const double at = double(i) / kRate;
                host.interface().behind_film = opening && !opening->opened(at);
                if (greets && !host.interface().quiet()) menus->show->greet(), greets = false;
                // What the keys call up takes a moment to load, as it does for a player.
                if (!keys.empty()) [NSThread sleepForTimeInterval:std::max(0.0, began + double(i) / kRate - CACurrentMediaTime())];
                for (; next < keys.size() && keys[next].first <= float(at); ++next)
                    if (host.interface().behind_film) opening->skip(at);
                    else for (const auto what : {InputEvent::What::kPress, InputEvent::What::kRelease}) host.interface().handle({.what = what, .key = keys[next].second});
                host.update(1.f / float(kRate), pixels);
                draw(1.f / float(kRate));
                (menus ? *menus->renderer : renderer).wait_until_idle();
                if (opening && !opening->over(at)) studio->draw_over(opening->look(at), target);
                if (!save_png(device, target, [NSString stringWithFormat:@"%@-%04d.jpg", film, i])) return fprintf(stderr, "Could not write %s\n", film.UTF8String), 1;
            }
            printf("Wrote %d pictures.\n", count);
            return 0;
        }
        const std::string to = option(args, "--screenshot", "screenshot.png"), path = all ? to + "/" + name + ".png" : to;
        if (!save_png(device, target, @(path.c_str()))) {
            fprintf(stderr, "Could not write %s\n", path.c_str());
            return 1;
        }
    }
    printf("Wrote %zu %s.\n", names.size(), names.size() == 1 ? "picture" : "pictures");
    return 0;
}

// Builds every shader as the app does when it starts. That fails if a shader and the code that draws with it disagree.
int check_shaders() {
    id<MTLDevice> device = MTLCreateSystemDefaultDevice();
    if (![device supportsFamily:MTLGPUFamilyApple5]) {
        printf("The shaders were not checked, because this machine has no Apple GPU.\n");
        return 77;  // ctest calls this skipped.
    }
    NSBundle* bundle = NSBundle.mainBundle;
    NSURL* shaders = [bundle URLForResource:@"shaders" withExtension:@"metallib"];
    NSData* bytes = [NSData dataWithContentsOfURL:[bundle URLForResource:@"ui" withExtension:@"atlas"]];
    Atlas atlas;
    std::string error;
    if (!Renderer::shaders_fit(device, shaders, MTLPixelFormatBGRA8Unorm, error) || !atlas.read(static_cast<const uint8_t*>(bytes.bytes), bytes.length, error) ||
        !UiRenderer::create(device, shaders, atlas, MTLPixelFormatBGRA8Unorm, error) || !HunterRenderer().start(device, shaders, nil, error) ||
        !OpeningFilm::create(device, shaders, content_folder({}) + "/ui/opening", error)) {
        fprintf(stderr, "%s\n", error.c_str());
        return 1;
    }
    printf("Every shader fits, on %s.\n", device.name.UTF8String);
    return 0;
}

}  // namespace

bool run_offscreen(const std::vector<std::string>& args, int& code) {
    if (args.size() == 3 && args[0] == "--pack-pictures") {  // From one folder to another. The build does this.
        code = pack_pictures([NSURL fileURLWithPath:@(args[1].c_str())], [NSBundle.mainBundle.resourceURL URLByAppendingPathComponent:@"pictures"], [NSURL fileURLWithPath:@(args[2].c_str())]) ? 0 : 1;
        return true;
    }
    if (args.size() == 3 && args[0] == "--pack-light") {  // The same, for the bounced light of the maps.
        code = pack_light(args[1], [NSBundle.mainBundle URLForResource:@"shaders" withExtension:@"metallib"], [NSURL fileURLWithPath:@(args[2].c_str())]) ? 0 : 1;
        return true;
    }
    if (args.size() == 3 && args[0] == "--pack-hunters") {  // The same, for the small pictures of the Hunters.
        code = make_hunter_pictures(args[1], [NSURL fileURLWithPath:@(args[2].c_str())]) ? 0 : 1;
        return true;
    }
    if (has_option(args, "--hunters-check")) {
        code = check_hunters(args);
        return true;
    }
    if (has_option(args, "--skins-check")) {
        code = check_skins(args);
        return true;
    }
    if (has_option(args, "--hitch-check")) {
        code = check_hitches(args);
        return true;
    }
    if (has_option(args, "--memory-check")) {
        code = check_memory(args);
        return true;
    }
    if (has_option(args, "--menus-check")) {
        code = check_menus(args);
        return true;
    }
    if (has_option(args, "--settings-check")) {
        code = check_settings(args);
        return true;
    }
    if (has_option(args, "--shader-check")) {
        code = check_shaders();
        return true;
    }
    const bool shot = has_option(args, "--screenshot"), bench = has_option(args, "--benchmark"), check = has_option(args, "--light-check"), look = has_option(args, "--plaza-check");
    if (!shot && !bench && !check && !look) return false;
    code = 1;
    unsigned w = 0, h = 0;
    if (sscanf((check || look ? std::string("1600x1000") : option(args, "--size", bench ? "3456x2234" : "1920x1200")).c_str(), "%ux%u", &w, &h) != 2 || w < 16 || h < 16 || w > 8192 || h > 8192) {
        fprintf(stderr, "--size must look like 1920x1200\n");
        return true;
    }
    const bool budget = option(args, "--load", "greybox") == "budget";
    const bool card = check || has_option(args, "--light-card");
    Phase phase, from;
    if (!phase_option(args, "--phase", phase) || !phase_option(args, "--from", from)) {
        fprintf(stderr, "--phase and --from must be hiding, hunt or frenzy\n");
        return true;
    }
    Scene scene;
    std::string error;
    if (card) scene = make_light_card();
    else if (!make_scene(args, scene, error)) {
        fprintf(stderr, "%s\n", error.c_str());
        return true;
    }
    scene.daylight.set(phase);
    if (has_option(args, "--from")) {  // Part way through the change from one phase to the next.
        scene.daylight.set(from);
        scene.daylight.change_to(phase);
        scene.daylight.advance(std::stof(option(args, "--after", "1")));
    }
    id<MTLDevice> device = MTLCreateSystemDefaultDevice();
    TryOut try_out;
    if (!try_out.load(args, scene, error)) {
        fprintf(stderr, "%s\n", error.c_str());
        return true;
    }
    auto renderer = Renderer::create(device, [NSBundle.mainBundle URLForResource:@"shaders" withExtension:@"metallib"], scene, MTLPixelFormatBGRA8Unorm, error);
    if (!renderer) {
        fprintf(stderr, "%s\n", error.c_str());
        return true;
    }
    DrawOptions options;
    if (!draw_options(args, options)) {
        fprintf(stderr, "--quality must be balanced, high or ultra, and --scale from 0.25 to 1\n");
        return true;
    }
    renderer->set_options(options);
    renderer->resize(w, h);
    MTLTextureDescriptor* d = [MTLTextureDescriptor texture2DDescriptorWithPixelFormat:MTLPixelFormatBGRA8Unorm width:w height:h mipmapped:NO];
    d.usage = MTLTextureUsageRenderTarget;
    d.storageMode = MTLStorageModePrivate;
    id<MTLTexture> target = [device newTextureWithDescriptor:d];

    std::unique_ptr<InterfaceHost> host;
    std::unique_ptr<MenuWorld> menus;
    if (has_option(args, "--screen")) {
        if (!(host = InterfaceHost::create(device, MTLPixelFormatBGRA8Unorm, content_folder(args), error))) {
            fprintf(stderr, "%s\n", error.c_str());
            return true;
        }
        renderer->set_overlay(host->overlay());
        host->interface().credits = read_credits(content_folder(args), error);
        if (!error.empty()) {
            fprintf(stderr, "%s\n", error.c_str());
            return true;
        }
        if (shot) {
            code = picture_screens(args, *host, options, *renderer, scene, device, target);
            return true;
        }
        if (!host->show_sample(option(args, "--screen", "hunter-hunt"), true)) {
            fprintf(stderr, "There is no screen with that name\n");
            return true;
        }
        if (!host->interface().in_match()) {
            choose_looks(args, host->interface());
            if (!(menus = menus_for(args, *host, options, device, target))) return true;
            renderer = nullptr;  // So that the memory in the report is only what the menus take.
            try_out.hands = nullptr;  // It is in the scene that goes. --weapon is for the menus here.
            Scene nothing;
            scene = std::move(nothing);
            host->update(1 / 120.f, {float(w), float(h)});
            host->finish_loading();  // What the screen draws live belongs to its time.
        }
    }

    if (check) {
        code = light_matches(*renderer, scene, device, target) ? 0 : 1;
        return true;
    }
    if (look) {
        code = nothing_is_black(*renderer, scene, device, target) ? 0 : 1;
        return true;
    }
    std::optional<CameraPose> chosen;
    if (has_option(args, "--from-point")) {  // x,y,z of the camera, then of what it looks at.
        float3 p, q;
        if (sscanf(option(args, "--from-point", "").c_str(), "%f,%f,%f,%f,%f,%f", &p.x, &p.y, &p.z, &q.x, &q.y, &q.z) != 6) {
            fprintf(stderr, "--from-point needs six numbers\n");
            return true;
        }
        chosen = looking(p, q, std::stof(option(args, "--view", "80")));
    }
    if (shot) {
        CameraPose pose = chosen ? *chosen : card ? light_card_camera() : tour(std::stof(option(args, "--at", "0")));
        float time = std::stof(option(args, "--time", "2"));
        // Lead up to the moment, so whatever is kept from frame to frame is in its usual state.
        for (int i = 89; i >= 0; --i) {
            const float now = time - float(i) / 120;
            if (!card) animate(scene, now);
            try_out.update(scene, pose, 1.f / 120);
            @autoreleasepool { renderer->draw(scene, pose, now, target, nil, nullptr); }
        }
        if (has_option(args, "--seconds")) {
            constexpr int kRate = 30;
            const int count = int(std::stof(option(args, "--seconds", "1")) * kRate);
            NSString* name = @(option(args, "--screenshot", "film.png").c_str()).stringByDeletingPathExtension;
            for (int i = 0; i < count; ++i) @autoreleasepool {
                const float now = time + float(i + 1) / kRate;
                animate(scene, now);
                try_out.update(scene, pose, 1.f / kRate);
                if (i >= kRate) try_out.pass(scene, 1.f / kRate);  // First a second without it.
                renderer->draw(scene, pose, now, target, nil, nullptr);
                renderer->wait_until_idle();
                NSString* path = [NSString stringWithFormat:@"%@-%04d.jpg", name, i];
                if (!save_png(device, target, path)) {
                    fprintf(stderr, "Could not write %s\n", path.UTF8String);
                    return true;
                }
            }
            printf("Wrote %d pictures, %s-0000.jpg and on\n", count, name.UTF8String);
            code = 0;
            return true;
        }
        renderer->wait_until_idle();
        NSString* path = @(option(args, "--screenshot", "screenshot.png").c_str());
        if (!save_png(device, target, path)) {
            fprintf(stderr, "Could not write %s\n", path.UTF8String);
            return true;
        }
        printf("Wrote %s. Bounced light took %.2f s%s.\n", path.UTF8String, renderer->bake_seconds(), renderer->light_was_stored() ? " to read" : "");
        code = 0;
        return true;
    }

    // First as fast as possible, which shows the frame rate the GPU can sustain. Then one frame at a
    // time, which shows what each part costs without frames overlapping.
    const int flowing = std::max(60, std::stoi(option(args, "--frames", "1200"))), alone = flowing / 2, warm_up = 240;
    std::vector<double> cpu, animation, gpu, apart, passes[kPassCount];
    double last_end = 0;
    uint64_t triangles = 0, shadow_triangles = 0;
    uint32_t draws = 0;
    std::vector<std::pair<float, Key>> keys;
    if (!read_keys(option(args, "--keys", ""), keys)) {
        fprintf(stderr, "--keys must look like -1.5:H,0:F,4:F\n");
        return true;
    }
    size_t next = 0;
    std::mutex lock;
    ChipWatch watch;
    for (int i = -warm_up; i < flowing + alone; ++i) {
        @autoreleasepool {
            const bool solo = i >= flowing;
            const auto started = std::chrono::steady_clock::now();
            float progress = solo ? float(i - flowing) / float(alone) : float(std::max(i, 0)) / float(flowing), time = float(i + warm_up) / 120.f;
            Scene& drawn = menus ? menus->scene : scene;
            Renderer& drawer = menus ? *menus->renderer : *renderer;
            animate(drawn, time);
            for (; host && next < keys.size() && keys[next].first <= float(i) / 120; ++next)
                for (const auto what : {InputEvent::What::kPress, InputEvent::What::kRelease}) host->interface().handle({.what = what, .key = keys[next].second});
            if (host) host->update(1 / 120.f, {float(w), float(h)});
            if (host && i < 0) host->finish_loading();  // What the keys call up, too.
            if (menus) menus->show->update(drawn, host->interface().menu_shot(), 1 / 120.f);
            CameraPose camera = menus ? menus->show->camera() : chosen ? *chosen : tour(progress);
            if (chosen) camera.yaw += progress * 2 * kPi;  // Looks all the way round. A still picture costs less than play does.
            try_out.update(scene, camera, 1.f / 120);
            if (try_out.hands && try_out.hands->ready()) try_out.hands->reload();  // Always busy, so the time includes it.
            const double animated_ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - started).count();
            if (i >= 0) animation.push_back(animated_ms);
            drawer.draw(drawn, camera, time, target, nil, [&, i, solo](const FrameTiming& t) {
                std::lock_guard<std::mutex> hold(lock);
                if (i >= 0) {
                    cpu.push_back(t.cpu_ms);
                    if (!solo && i > 0) apart.push_back((t.gpu_end - last_end) * 1000);
                    if (solo) {
                        gpu.push_back(t.gpu_ms);
                        for (int p = 0; p < kPassCount; ++p) passes[p].push_back(t.pass_ms[p]);
                    }
                    triangles = std::max(triangles, t.triangles);
                    shadow_triangles = std::max(shadow_triangles, t.shadow_triangles);
                    draws = std::max(draws, t.draws);
                }
                last_end = t.gpu_end;
            });
            if (solo) drawer.wait_until_idle();
        }
    }
    if (menus) renderer = std::move(menus->renderer);
    renderer->wait_until_idle();
    std::lock_guard<std::mutex> hold(lock);
    NSMutableArray* parts = [NSMutableArray array];
    for (int p = 0; p < kPassCount; ++p) [parts addObject:@{@"name" : @(kPassNames[p]), @"ms" : summary(passes[p])}];
    NSMutableDictionary* others = [NSMutableDictionary dictionary];  // With much here, the times say little.
    for (const auto& [program, seconds] : watch.others()) others[@(program.c_str())] = @(seconds);
    NSDictionary* report = @{
        @"device" : device.name, @"width" : @(w), @"height" : @(h), @"frames" : @(flowing), @"solo_frames" : @(alone), @"load" : @(menus ? "menus" : option(args, "--map", budget ? "budget" : "greybox").c_str()),
        @"cpu_ms" : summary(cpu), @"animation_ms" : summary(animation), @"gpu_ms" : summary(gpu), @"frame_apart_ms" : summary(apart), @"passes" : parts,
        @"most_triangles" : @(triangles), @"most_shadow_triangles" : @(shadow_triangles), @"most_draws" : @(draws), @"lamps" : @((menus ? menus->scene : scene).lights.size()),
        @"others_on_chip_seconds" : others, @"bake_seconds" : @(renderer->bake_seconds()), @"gpu_memory_mb" : @(double(device.currentAllocatedSize) / 1048576.0),
    };
    NSData* json = [NSJSONSerialization dataWithJSONObject:report options:NSJSONWritingPrettyPrinted | NSJSONWritingSortedKeys error:nil];
    std::string path = option(args, "--report", "");
    if (path.empty()) fwrite(json.bytes, 1, json.length, stdout), putchar('\n');
    else if (![json writeToFile:@(path.c_str()) atomically:YES]) {
        fprintf(stderr, "Could not write %s\n", path.c_str());
        return true;
    }
    code = 0;
    return true;
}

}  // namespace ph
