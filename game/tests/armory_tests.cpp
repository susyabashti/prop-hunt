// Checks on the finished weapons, gloves and arms in content/weapons/: that they fit together and keep to their
// limits, and that the paint rules do what they should.
#include <algorithm>
#include <cmath>
#include <cstring>
#include <fstream>
#include <iterator>
#include <map>
#include <string>
#include <thread>

#include "check.h"
#include "play/armory.h"
#include "play/carry.h"
#include "play/guest_hands.h"
#include "play/hands.h"
#include "play/recoil.h"
#include "render/pack.h"
#include "render/shading.h"
#include "scene/puppet.h"
#include "sim/actor.h"
#include "sim/weapons.h"
#include "slow_paint.h"

using namespace ph;

namespace {

const std::string content = PH_CONTENT;
const char* const kHunters[] = {"marshal", "nonna", "tinker", "harbormaster", "gatecrasher", "detective", "strongman", "lookout", "blackbeard", "oldcrow", "noname", "sniper"};
const char* const kGloves[] = {"", "kraken-gloves", "sapphire-gloves", "scarab-gloves", "quench-gloves", "maestro-gloves", "shard-gloves"};
const char* const kFinishes[] = {"krakens-toll", "lantern-dragon", "plaza-tile", "clockmaker", "bonehead", "sapphire", "ruby", "emerald", "sundown-fade", "nautilus",
                                 "scarab", "sea-opal", "quench-blue", "harbor-copper", "ripple-steel", "maestro", "night-watch", "shard", "halftone-dusk", "alley-tag", "amethyst",
                                 "lemon-grove", "gelato", "pomegranate", "high-striker", "marquetry", "abalone", "high-country", "thunderhead", "glacier", "lumberjack", "forager", "forge-glow"};

std::shared_ptr<const Model> held(int weapon, const SkinChoice& finish = {}, const SkinChoice& gloves = {}, const char* hunter = "marshal") {
    std::string error;
    auto model = first_person_weapon(content, weapon, finish, gloves, hunter, error);
    CHECK(model, "%s", error.c_str());
    return model ? model : std::make_shared<Model>();
}
std::shared_ptr<const Model> carried(int weapon, const SkinChoice& finish = {}) {
    std::string error;
    auto model = carried_weapon(content, weapon, finish, error);
    CHECK(model, "%s", error.c_str());
    return model ? model : std::make_shared<Model>();
}
const Painting* painting_of(const Model& m, std::string_view part) {
    for (const ModelPart& p : m.parts)
        if (p.name == part && p.material >= 0)
            if (const uint32_t image = m.materials[size_t(p.material)].values.colour_image) return m.images[image - 1].painting.get();
    return nullptr;
}
size_t triangles(const Model& m) {
    size_t n = 0;
    for (const ModelPart& p : m.parts) n += p.mesh.index_count / 3;
    return n;
}

void every_set_fits_together() {
    const auto weapons = weapon_table();
    size_t most = 0;
    for (size_t w = 0; w < weapons.size(); ++w)
        for (size_t k = 0; k < 2 * std::size(kHunters); ++k) {  // Every weapon with every Hunter in their own gloves, and every other pair along the way.
            const char *hunter = kHunters[k % std::size(kHunters)], *gloves = k < std::size(kHunters) ? "" : kGloves[(w + k) % std::size(kGloves)], *id = weapons[w].id;
            const auto m = held(int(w), {}, {gloves}, hunter);
            most = std::max(most, triangles(*m));
            CHECK(triangles(*m) <= 90000, "%s, %s and %s have %zu triangles", id, gloves, hunter, triangles(*m));
            CHECK(m->held_view >= 30 && m->held_view <= 60, "%s is posed for a view of %.1f degrees", id, m->held_view);
            for (const char* name : {"left-glove", "right-glove", "left-arm", "right-arm"})
                CHECK(std::any_of(m->parts.begin(), m->parts.end(), [&](const ModelPart& p) { return p.name == name; }), "%s with %s has no %s", id, hunter, name);
            for (const char* clip : {"draw", "fire", "inspect"}) CHECK(m->find_clip(clip), "%s has no clip %s", id, clip);
            if (weapons[w].magazine > 0) CHECK(m->find_clip("reload"), "%s cannot be reloaded", id);
            const Clip* show = m->find_clip("show");
            CHECK(weapons[w].show > 0 ? show && abs(show->length - weapons[w].show) < 0.02f : !show, "%s opens up for %.2f s, its clip lasts %.2f", id, double(weapons[w].show), double(show ? show->length : 0));
            const bool gun = weapons[w].magazine > 0;
            for (const char* socket : {"socket-grip", "socket-muzzle", "socket-eject"}) CHECK((!gun && std::strcmp(socket, "socket-grip")) || m->find_node(socket) >= 0, "%s has no %s", id, socket);

            for (const ModelPart& p : m->parts) {
                CHECK(p.node >= 0 && p.node < int(m->nodes.size()) && p.material >= 0 && p.material < int(m->materials.size()), "%s: %s belongs to nothing", id, p.name.c_str());
                CHECK(p.mesh.base_vertex + p.mesh.vertex_count <= m->vertices.size() && p.mesh.first_index + p.mesh.index_count <= m->indices.size(), "%s: %s is not in the lists", id, p.name.c_str());
                for (const ModelLevel& l : p.simpler) CHECK(l.mesh.base_vertex == p.mesh.base_vertex && l.mesh.first_index + l.mesh.index_count <= m->indices.size(), "%s: a simpler %s is not in the lists", id, p.name.c_str());
                if (p.skin >= 0)
                    for (int bone : m->skins[size_t(p.skin)].bones) CHECK(bone >= 0 && bone < int(m->nodes.size()), "%s: %s hangs on a bone that does not exist", id, p.name.c_str());
            }
            CHECK(m->zones.size() == m->vertices.size() && m->influences.size() == m->vertices.size(), "%s has %zu vertices, %zu zones and %zu influences", id, m->vertices.size(), m->zones.size(), m->influences.size());
            for (size_t i = 1; i < m->nodes.size(); ++i) CHECK(m->nodes[i].parent < int(i), "%s: node %zu comes before its parent", id, i);
        }
    printf("%zu weapons fit %zu Hunters, with at most %zu triangles\n", weapons.size(), std::size(kHunters), most);
}

// Where a surface is seen from behind, an open shape shows that it is hollow, and in others' hands it has a hole. This
// looks at the weapon through the player's eye, at every moment of every clip, and counts the points that show one.
void weapons_have_no_holes() {
    constexpr int kWide = 800, kHigh = 450;
    constexpr float kFront = -0.02f;
    std::vector<float> near(kWide * kHigh);
    std::vector<uint8_t> hole(near.size());
    const auto fill = [&](float3 a, float3 b, float3 c) {
        const float area = (b.x - a.x) * (c.y - a.y) - (c.x - a.x) * (b.y - a.y);
        if (abs(area) < 1e-6f) return;
        const int x0 = int(max(0.f, min(a.x, min(b.x, c.x)))), x1 = int(min(float(kWide - 1), max(a.x, max(b.x, c.x))));
        const int y0 = int(max(0.f, min(a.y, min(b.y, c.y)))), y1 = int(min(float(kHigh - 1), max(a.y, max(b.y, c.y))));
        for (int y = y0; y <= y1; ++y)
            for (int x = x0; x <= x1; ++x) {
                const float px = float(x) + 0.5f - a.x, py = float(y) + 0.5f - a.y;
                const float kb = (px * (c.y - a.y) - (c.x - a.x) * py) / area, kc = ((b.x - a.x) * py - px * (b.y - a.y)) / area;
                if (kb < 0 || kc < 0 || kb + kc > 1) continue;
                const float close = a.z + (b.z - a.z) * kb + (c.z - a.z) * kc;
                const size_t k = size_t(y * kWide + x);
                if (close > near[k]) near[k] = close, hole[k] = area > 0;
            }
    };
    std::vector<float4x4> at;
    std::vector<float3> points, cut;
    for (size_t w = 0; w < weapon_table().size(); ++w) {
        const auto m = held(int(w));
        const float zoom = float(kHigh) / 2 / std::tan(m->held_view * kPi / 360);
        for (const Clip& clip : m->clips)
            for (float t = 0; t <= clip.length; t += 0.2f) {
                Stance pose = Stance::rest(m->nodes);
                pose.mix_in(clip, t, 1, m->nodes);
                pose.place(m->nodes, at);
                std::fill(near.begin(), near.end(), 0.f);
                std::fill(hole.begin(), hole.end(), uint8_t(0));
                for (const ModelPart& p : m->parts) {
                    if (p.skin >= 0) continue;  // Gloves and sleeves bend.
                    points.clear();
                    for (uint32_t i = 0; i < p.mesh.vertex_count; ++i) {
                        const GpuVertex& v = m->vertices[p.mesh.base_vertex + i];
                        points.push_back((at[size_t(p.node)] * float4(v.px, v.py, v.pz, 1)).xyz());
                    }
                    for (uint32_t i = 0; i < p.mesh.index_count; i += 3) {
                        // What is nearer to the eye than the picture begins is cut off, which leaves up to four corners.
                        cut.clear();
                        for (uint32_t k = 0; k < 3; ++k) {
                            const uint32_t* corner = &m->indices[p.mesh.first_index + i];
                            const float3 q = points[corner[k]], next = points[corner[(k + 1) % 3]];
                            if (q.z < kFront) cut.push_back(q);
                            if ((q.z < kFront) != (next.z < kFront)) cut.push_back(q + (next - q) * ((kFront - q.z) / (next.z - q.z)));
                        }
                        for (float3& q : cut) q = {float(kWide) / 2 - q.x / q.z * zoom, float(kHigh) / 2 + q.y / q.z * zoom, -1 / q.z};  // Where it is on the screen, and how near.
                        for (size_t k = 2; k < cut.size(); ++k) fill(cut[0], cut[k - 1], cut[k]);
                    }
                }
                const auto holes = std::count(hole.begin(), hole.end(), uint8_t(1));
                CHECK(holes <= 40, "%s shows %d points of holes in %s at %.1f s", weapon_table()[w].id, int(holes), clip.name.c_str(), double(t));
            }
    }
}

// Every glove and every arm must follow the hand that holds the weapon, in each clip.
void arms_stay_in_the_gloves() {
    const auto m = held(0, {}, {"kraken-gloves"}, "nonna");
    Scene scene;
    const uint32_t model = add_model(scene, m), puppet = add_puppet(scene, model, float4x4(), PuppetKind::kInHand);
    for (const Clip& clip : m->clips)
        for (float t = 0; t <= clip.length; t += 0.25f) {
            Stance pose = Stance::rest(m->nodes);
            pose.mix_in(clip, t, 1, m->nodes);
            std::vector<float4x4> at;
            pose.place(m->nodes, at);
            for (const std::string side : {"left", "right"}) {
                // The end of the arm inside the glove, seen from both skeletons' own rest shape.
                const int wrist = m->find_node(side + "-wrist");
                CHECK(wrist >= 0, "there is no %s wrist", side.c_str());
                int found = 0;
                for (const ModelPart& p : m->parts) {
                    if (p.name != side + "-glove" && p.name != side + "-arm") continue;
                    const ModelSkin& s = m->skins[size_t(p.skin)];
                    for (size_t b = 0; b < s.bones.size(); ++b)
                        if (s.bones[b] == wrist) {
                            const float3 origin = (at[size_t(wrist)] * s.to_bone[b] * float4(0, 0, 0, 1)).xyz(), hand = at[size_t(wrist)].c[3].xyz();
                            CHECK(length(origin - hand) < 0.02f, "%s in %s at %.2f s is %.3f m from its wrist", p.name.c_str(), clip.name.c_str(), t, length(origin - hand));
                            ++found;
                        }
                }
                CHECK(found == 2, "%d of the glove and the arm hang on the %s wrist", found, side.c_str());
            }
        }
    CHECK(scene.puppets.size() == size_t(puppet) + 1, "the weapon could not be placed");
}

// How far a node is from where it was, in metres and in the player's view: the most that three points around it moved.
float apart(const Model& m, const Stance& a, const Stance& b, int node) {
    std::vector<float4x4> from, to;
    a.place(m.nodes, from), b.place(m.nodes, to);
    float most = 0;
    for (const float4 p : {float4(0.1f, 0, 0, 1), float4(0, 0.1f, 0, 1), float4(0, 0, -0.1f, 1)}) most = max(most, length((from[size_t(node)] * p).xyz() - (to[size_t(node)] * p).xyz()));
    return most;
}

// The clips for running and sliding follow each other without a jump, and nothing the hands have to do waits for them.
void weapons_are_carried_on_the_run() {
    constexpr float kStep = 1 / 480.f;
    constexpr int kTenth = 48;
    for (size_t w = 0; w < weapon_table().size(); ++w) {
        const char* id = weapon_table()[w].id;
        const auto m = held(int(w));
        const int weapon = m->find_node("weapon"), left = m->find_node("left-wrist"), right = m->find_node("right-wrist"), arm = m->find_node("left-forearm");
        const Clip *sprint = m->find_clip("sprint"), *down = m->find_clip("slide-down"), *slide = m->find_clip("slide"), *up = m->find_clip("slide-up"), *still = m->find_clip("inspect");
        CHECK(sprint && down && slide && up && still && weapon >= 0 && left >= 0 && right >= 0 && arm >= 0, "%s lacks a clip for running or sliding", id);
        if (!sprint || !down || !slide || !up || !still) continue;
        const auto at = [&](const Clip& clip, float time) {
            Stance pose = Stance::rest(m->nodes);
            pose.mix_in(clip, time, 1, m->nodes);
            return pose;
        };
        const Stance rest = at(*still, 0);

        const struct {
            const char* what;
            Stance before, after;
        } joints[] = {{"a stride and the next", at(*sprint, sprint->length), at(*sprint, 0)},
                      {"the sprint and going down", at(*sprint, sprint->length * 0.15f), at(*down, 0)},
                      {"going down and the slide", at(*down, down->length), at(*slide, 0)},
                      {"the slide and its start", at(*slide, slide->length), at(*slide, 0)},
                      {"the slide and getting up", at(*slide, 0), at(*up, 0)},
                      {"getting up and the sprint", at(*up, up->length), at(*sprint, sprint->length * 0.66f)}};
        for (const auto& j : joints)
            for (int node : {weapon, right}) CHECK(apart(*m, j.before, j.after, node) < 0.002f, "%s jumps by %.1f mm between %s", id, double(apart(*m, j.before, j.after, node) * 1000), j.what);

        // Players shoot from the hip in a slide, so nothing may stand before what they aim at. 1 is the edge at the top.
        if (const int muzzle = m->find_node("socket-muzzle"); muzzle >= 0) {
            const auto stands = [&](const Stance& pose) {
                std::vector<float4x4> places;
                pose.place(m->nodes, places);
                const float4 p = places[size_t(muzzle)].c[3];
                return p.x / -p.z / std::tan(m->held_view * kPi / 360);
            };
            for (float t = 0; t <= slide->length; t += 0.1f) CHECK(stands(at(*slide, t)) > 0.09f, "%s: the muzzle stands at %.2f in a slide, too near the middle", id, double(stands(at(*slide, t))));
        }

        // The long guns have a second way to run, upright in one hand.
        const Clip* raised = m->find_clip("sprint-raised");
        const std::string_view name = id;
        CHECK((raised != nullptr) == (name == "mp5" || name == "m4a1-s" || name == "ak-47" || name == "remington-870" || name == "radian-model-1"), "%s: the wrong ways to run", id);
        if (raised) {
            CHECK(raised->length == sprint->length, "%s: the strides of the two runs differ", id);
            for (int node : {weapon, left, right}) CHECK(apart(*m, at(*raised, raised->length), at(*raised, 0), node) < 0.002f, "%s jumps between two strides with the muzzle up", id);
        }

        // Into a run and a slide, in steps far shorter than a frame: nothing may leap. The hand that lets go
        // of the weapon to catch the fall is the fastest, and its elbow swings furthest.
        for (const bool up_high : {false, true}) {
            if (up_high && !raised) continue;
            const char* way = up_high ? "muzzle up" : "muzzle down";
            Carry carry(*m, rest);
            CHECK(carry.any(), "%s does not use its clips", id);
            Going now;
            Stance last = rest;
            float passed = 0;
            const auto begin = [&](const Going& going) { carry = Carry(*m, rest), last = rest, now = going, passed = 0; };
            const auto step = [&](bool busy) {
                now.stride = std::fmod(now.stride + kStep / sprint->length, 1.f), passed += kStep;
                carry.update(now, busy, kStep);
                Stance pose = rest;
                carry.put_on(pose);
                for (int node : {weapon, left, right, arm}) CHECK(apart(*m, last, pose, node) < (node == arm ? 16 : 12) * kStep, "%s, %s: %s leaps %.1f mm after %.3f s, %.3f s into a slide", id, way, m->nodes[size_t(node)].name.c_str(), double(apart(*m, last, pose, node) * 1000), double(passed), double(now.slide_for));
                last = pose;
            };
            const auto steps = [&](float seconds, bool busy = false) {
                for (float t = 0; t < seconds; t += kStep) step(busy);
            };
            const auto slides = [&](float seconds, bool busy = false) {
                for (float t = 0; t < seconds; t += kStep) now.slide_for += kStep, step(busy);
            };
            const auto rests = [&](const char* when) {
                for (int node : {weapon, left, right}) CHECK(apart(*m, last, rest, node) < 0.001f, "%s, %s: %s is %.1f mm off its place %s", id, way, m->nodes[size_t(node)].name.c_str(), double(apart(*m, last, rest, node) * 1000), when);
            };
            begin({.runs = true, .raised = up_high});
            steps(0.8f);
            CHECK(apart(*m, last, at(up_high ? *raised : *sprint, now.stride * sprint->length), weapon) < 0.001f, "%s, %s: the run is not the one that was asked for", id, way);
            now.runs = false;
            slides(0.7f);
            CHECK(apart(*m, last, rest, left) > 0.1f, "%s, %s: the left hand stays on the weapon in a slide", id, way);

            // Looking down the sights puts the weapon where it always is then, and any work brings the hand back in 0.2 s.
            for (int i = 0; i < 2 * kTenth; ++i) now.aim = min(1.f, now.aim + 6 * kStep), slides(kStep, true);
            rests("while aiming in a slide");
            for (int i = 0; i < 2 * kTenth; ++i) now.aim = max(0.f, now.aim - 6 * kStep), slides(kStep);
            CHECK(length(last.joints[size_t(left)].move - rest.joints[size_t(left)].move) < 0.001f, "%s, %s: the left hand leaves the weapon again in the same slide", id, way);

            // Up again, into the run and to a stop.
            now.slide_for = 0, now.runs = true;
            steps(0.8f);
            now.runs = false;
            steps(0.4f);
            rests("after a run");

            // A shot at any moment of a slide, or right after it. The hand may have to turn round half way.
            for (float shot = 0; shot < 1.3f; shot += 0.09f) {
                begin({.runs = true, .raised = up_high, .stride = shot});
                steps(0.4f);
                for (float t = 0; t < 1.3f; t += kStep) {
                    const bool busy = t >= shot && t < shot + 0.05f;
                    now.slide_for = t < 0.87f ? t + kStep : 0, now.runs = t >= 0.87f && !(t >= shot && t < shot + 0.35f);
                    step(busy);
                }
            }
            // A slide that ends early, on the way into a run or out of it, with the other run after it, or with none.
            for (float early = 0.02f; early < 0.6f; early += 0.06f)
                for (const int next : {0, 1, 2}) {
                    begin({.runs = true, .raised = up_high, .stride = early});
                    steps(early);
                    now.runs = false;
                    slides(max(0.6f - early, 0.1f));
                    now.slide_for = 0, now.runs = next > 0, now.raised = next == 2;
                    steps(early);
                    now.runs = !now.runs;
                    steps(0.1f);
                    now.runs = false;
                    steps(0.4f);
                    rests("after a short slide");
                }
            // A shot out of the run brings the weapon down at once.
            if (up_high) {
                begin({.runs = true, .raised = true});
                steps(0.6f);
                now.runs = false;
                steps(0.152f, true);
                CHECK(apart(*m, last, rest, weapon) < 0.001f, "%s is not down 0.15 s after a shot", id);
            }
        }
    }
}

// The space a weapon fills. Its parts are closed shapes that overlap, so a point is inside when a line from it leaves
// more shapes than it enters.
class Solid {
public:
    explicit Solid(const float3& low, const float3& high) : low_(low), across_(int((high.y - low.y) / kCell) + 1), along_(int((high.z - low.z) / kCell) + 1), cells_(size_t(across_ * along_)) {}

    void add(const float3& a, const float3& b, const float3& c) {
        const int y0 = cell(min(a.y, min(b.y, c.y)) - low_.y, across_), y1 = cell(max(a.y, max(b.y, c.y)) - low_.y, across_);
        const int z0 = cell(min(a.z, min(b.z, c.z)) - low_.z, along_), z1 = cell(max(a.z, max(b.z, c.z)) - low_.z, along_);
        for (int y = y0; y <= y1; ++y)
            for (int z = z0; z <= z1; ++z) cells_[size_t(y * along_ + z)].push_back(uint32_t(corners_.size()));
        corners_.insert(corners_.end(), {a, b, c});
    }

    // How far a point is inside, in metres, or 0.
    float depth(const float3& p) const {
        const int y = int((p.y - low_.y) / kCell), z = int((p.z - low_.z) / kCell);
        if (p.y < low_.y || p.z < low_.z || y >= across_ || z >= along_) return 0;
        int left = 0, right = 0;  // Both ways along x, so a shape that is open on one side cannot fool it.
        for (uint32_t i : cells_[size_t(y * along_ + z)]) {
            const float3 &a = corners_[i], &b = corners_[i + 1], &c = corners_[i + 2];
            const float area = (b.y - a.y) * (c.z - a.z) - (c.y - a.y) * (b.z - a.z);
            if (abs(area) < 1e-12f) continue;
            const float kb = ((p.y - a.y) * (c.z - a.z) - (c.y - a.y) * (p.z - a.z)) / area, kc = ((b.y - a.y) * (p.z - a.z) - (p.y - a.y) * (b.z - a.z)) / area;
            if (kb < 0 || kc < 0 || kb + kc > 1) continue;
            const float x = a.x + (b.x - a.x) * kb + (c.x - a.x) * kc;
            (x > p.x ? left : right) += (x > p.x) == (area > 0) ? 1 : -1;
        }
        return left > 0 && right > 0 ? distance(p) : 0;
    }

    float distance(const float3& p) const {
        float best = 1e9f;
        for (size_t i = 0; i < corners_.size(); i += 3) best = min(best, away(p, corners_[i], corners_[i + 1], corners_[i + 2]));
        return best;
    }

private:
    static constexpr float kCell = 0.004f;
    static int cell(float at, int count) { return std::clamp(int(at / kCell), 0, count - 1); }

    // The distance to a triangle.
    static float away(const float3& p, const float3& a, const float3& b, const float3& c) {
        const float3 n = cross(b - a, c - a);
        const float size = dot(n, n);
        const auto edge = [&p](const float3& from, const float3& to) {
            const float3 d = to - from;
            return length(p - from - d * std::clamp(dot(p - from, d) / max(dot(d, d), 1e-16f), 0.f, 1.f));
        };
        if (size > 0 && dot(cross(b - a, p - a), n) >= 0 && dot(cross(c - b, p - b), n) >= 0 && dot(cross(a - c, p - c), n) >= 0) return abs(dot(p - a, n)) / std::sqrt(size);
        return min(edge(a, b), min(edge(b, c), edge(c, a)));
    }

    float3 low_;
    int across_, along_;
    std::vector<std::vector<uint32_t>> cells_;
    std::vector<float3> corners_;
};

// A reload is over when the match says so, and on the way nothing leaps: neither the weapon, nor a hand that is on show.
// A magazine that is out stays out until the new one is pushed in.
void reloads_flow() {
    constexpr float kStep = 1 / 240.f;
    for (size_t w = 0; w < weapon_table().size(); ++w) {
        const Weapon& rules = weapon_table()[w];
        if (!rules.magazine) continue;
        const auto m = held(int(w));
        const int weapon = m->find_node("weapon"), wrists[] = {m->find_node("left-wrist"), m->find_node("right-wrist")}, magazine = m->find_node("magazine");
        const struct {
            const char* clip;
            float ready;
        } reloads[] = {{"reload", rules.reload}, {"reload-empty", rules.reload_empty}, {"reload-fast", rules.fast_reload}, {"reload-fast-empty", rules.fast_reload_empty}, {"reload-rush", rules.fast_reload}, {"reload-rush-empty", rules.fast_reload_empty}, {"reload-race", rules.fast_reload}, {"reload-race-empty", rules.fast_reload_empty}};
        for (const auto& r : reloads) {
            if (rules.fast_reloads < 3 && std::string_view(r.clip).starts_with("reload-race")) continue;
            const Clip* clip = m->find_clip(r.clip);
            CHECK(clip, "%s has no clip %s", rules.id, r.clip);
            if (!clip) continue;
            const auto ready = std::find_if(clip->events.begin(), clip->events.end(), [](const ClipEvent& e) { return e.name == "ready"; });
            CHECK(ready != clip->events.end() && std::fabs(ready->time - r.ready) < 0.02f, "%s: %s is not ready after %.2f s", rules.id, r.clip, double(r.ready));
            const auto in = std::find_if(clip->events.begin(), clip->events.end(), [](const ClipEvent& e) { return e.name == "magazine-in"; });
            CHECK(magazine < 0 || in != clip->events.end(), "%s: in %s no magazine goes in", rules.id, r.clip);
            float gun = 0, hand = 0, back_in = -1;
            bool out = false;
            float3 home;
            std::vector<float4x4> last, now;
            for (float t = 0; t <= clip->length; t += kStep, last = now) {
                Stance pose = Stance::rest(m->nodes);
                pose.mix_in(*clip, t, 1, m->nodes);
                pose.place(m->nodes, now);
                if (magazine >= 0 && in != clip->events.end()) {
                    // Where it is as the weapon sees it.
                    const float4x4& g = now[size_t(weapon)];
                    const float3 d = now[size_t(magazine)].c[3].xyz() - g.c[3].xyz(), at(dot(d, g.c[0].xyz()), dot(d, g.c[1].xyz()), dot(d, g.c[2].xyz()));
                    if (last.empty()) home = at;
                    out |= length(at - home) > 0.06f;
                    if (out && back_in < 0 && length(at - home) < 0.03f) back_in = t;
                }
                if (last.empty()) continue;
                const auto speed = [&](int node) { return length(now[size_t(node)].c[3].xyz() - last[size_t(node)].c[3].xyz()) / kStep; };
                gun = max(gun, speed(weapon));
                for (int wrist : wrists) hand = max(hand, speed(wrist));
            }
            const bool fast = std::strlen(r.clip) > 7 && std::strcmp(r.clip, "reload-empty");
            CHECK(gun < (fast ? 3.5f : 2.5f) && hand < (fast ? 7 : 6), "%s: in %s the weapon moves at up to %.1f m/s and a hand at %.1f", rules.id, r.clip, double(gun), double(hand));
            CHECK(magazine < 0 || (out && back_in > in->time - 0.08f), "%s: in %s the magazine is back in after %.3f s, and should be after %.3f s", rules.id, r.clip, double(back_in), double(in != clip->events.end() ? in->time : 0));
        }
    }
}

// With a round in the chamber only the magazine changes. An empty gun is made ready to fire: one whose bolt or slide locks
// back stands open until its catch is struck, the others are cocked, and in the end every one is closed.
void two_reloads() {
    for (size_t w = 0; w < weapon_table().size(); ++w) {
        const Weapon& rules = weapon_table()[w];
        if (!rules.magazine || rules.one_at_a_time) continue;
        const auto m = held(int(w));
        const int bolt = max(m->find_node("bolt"), m->find_node("slide"));
        const bool locks = m->find_clip("fire-last") != nullptr;
        const auto open = [&](const Clip& clip, float t) {  // How far from where it rests, in metres.
            Stance pose = Stance::rest(m->nodes);
            pose.mix_in(clip, t, 1, m->nodes);
            return length(pose.joints[size_t(bolt)].move - m->nodes[size_t(bolt)].rest.move);
        };
        const auto at = [](const Clip& clip, std::string_view name) {
            const auto e = std::find_if(clip.events.begin(), clip.events.end(), [&](const ClipEvent& moment) { return moment.name == name; });
            return e == clip.events.end() ? -1 : e->time;
        };
        for (int i = 0; i <= rules.fast_reloads; ++i) {
            const std::string style = kReloadClips[i];
            const Clip *round_in = m->find_clip(style), *empty = m->find_clip(style + "-empty");
            CHECK(round_in && empty && bolt >= 0, "%s lacks a %s", rules.id, style.c_str());
            if (!round_in || !empty || bolt < 0) continue;
            float moved = 0, opened = 0;
            for (float t = 0; t <= round_in->length; t += 0.01f) moved = max(moved, open(*round_in, t));
            for (float t = 0; t <= empty->length; t += 0.01f) opened = max(opened, open(*empty, t));
            const float home = max(at(*empty, "bolt-home"), at(*empty, "slide-home"));
            CHECK(moved < 1e-4f && at(*round_in, "bolt-home") < 0 && at(*round_in, "slide-home") < 0, "%s: %s works the action by %.0f mm with a round in the chamber", rules.id, style.c_str(), double(moved * 1000));
            CHECK(opened > 0.03f && home > at(*empty, "magazine-in"), "%s: %s-empty does not load a round", rules.id, style.c_str());
            CHECK((open(*empty, 0) > 0.03f) == locks && open(*empty, home + 0.01f) < 1e-3f, "%s: %s-empty begins %.0f mm open and is %.1f mm open at the slam", rules.id, style.c_str(), double(open(*empty, 0) * 1000),
                  double(open(*empty, home + 0.01f) * 1000));
        }
    }
}

// A shot pushes the weapon back and its muzzle up, and it comes to rest where it was. A burst builds up, but it stays in
// the hands, and how often the picture is drawn makes no difference.
// The thumb turns the selector, and it stays where it was put until the thumb turns it back.
void selectors_stay_where_they_are_put() {
    const auto check = [](const char* id, std::shared_ptr<const Model> m, Actor me) {
        const int lever = m->find_node("selector");
        const Clip *there = m->find_clip("to-auto"), *back = m->find_clip("to-single");
        CHECK(lever >= 0 && there && back, "%s needs a node `selector` and the clips `to-auto` and `to-single`", id);
        if (lever < 0 || !there || !back) return;
        for (const Clip* c : {there, back}) CHECK(std::fabs(c->length - kModeTime) < 0.03f, "%s: %s takes %.2f s", id, c->name.c_str(), double(c->length));
        Scene scene;
        Hands hands(scene, add_model(scene, m));
        const auto turned = [&] {
            const float4 at = scene.puppets[hands.puppet()].pose.joints[size_t(lever)].turn, rest = m->nodes[size_t(lever)].rest.turn;
            return 2 * std::acos(min(1.f, std::fabs(dot(at, rest)))) * 180 / kPi;
        };
        const auto run = [&](float seconds) {
            for (float t = 0; t < seconds; t += 1 / 60.f) {
                if (me.weapon().full_auto > 0) hands.agree(me);
                hands.update(scene, {}, 1 / 60.f);
            }
        };
        const auto say = [&](What what, int amount) { hands.act({.what = what, .amount = int16_t(amount)}, me); };
        run(0.2f);
        CHECK(turned() < 0.5f, "%s begins at %.1f degrees", id, double(turned()));
        me.full_auto = 0xff;
        say(What::kFireMode, 1), run(0.03f);
        CHECK(hands.clip() == there && turned() < 5, "%s jumps to %.1f degrees", id, double(turned()));
        run(0.4f);
        const float on = turned();
        CHECK(on > 10, "%s turns by %.1f degrees", id, double(on));
        say(What::kShot, 0);
        const Clip* quick = m->find_clip("fire-auto");
        CHECK(hands.clip() == (quick ? quick : m->find_clip("fire")), "%s: the wrong clip for a shot on full auto", id);
        CHECK(!quick || quick->length < 0.2f, "%s: `fire-auto` takes %.2f s", id, double(quick ? quick->length : 0));
        for (int i = 0; i < 30; ++i) {
            run(1 / 60.f);
            CHECK(std::fabs(turned() - on) < 0.5f, "%s: a shot moves the selector to %.1f degrees", id, double(turned()));
        }
        say(What::kReload, 0);
        for (int i = 0; i < 120; ++i) {
            run(1 / 60.f);
            CHECK(std::fabs(turned() - on) < 0.5f, "%s: a reload moves the selector to %.1f degrees", id, double(turned()));
        }
        me.full_auto = 0;
        say(What::kFireMode, 0), run(0.03f);
        CHECK(turned() > on - 5, "%s jumps back to %.1f degrees", id, double(turned()));
        run(0.4f);
        CHECK(turned() < 0.5f, "%s stays at %.1f degrees", id, double(turned()));
        say(What::kShot, 0);
        CHECK(hands.clip() == m->find_clip("fire"), "%s: the wrong clip for a single shot", id);
    };
    for (size_t w = 0; w < weapon_table().size(); ++w) {
        Actor me;
        const Weapon& rules = weapon_table()[w];
        me.slot = uint8_t(rules.slot());
        me.loadout.weapon[me.slot] = uint8_t(w), me.loaded[me.slot] = 5;
        if (rules.full_auto > 0) check(rules.id, held(int(w)), me);
    }
    // A made-up lever on a weapon without one, so that this is tried whatever the table holds.
    const size_t pistol = size_t(find_weapon("desert-eagle"));
    auto m = std::make_shared<Model>(*held(int(pistol)));
    const int lever = int(m->nodes.size());
    m->nodes.push_back({"selector", m->find_node("weapon"), {}, 0});
    const float s = ph::sin(kPi / 4), c = ph::cos(kPi / 4);
    const auto turn = [&](const char* name, std::vector<float> values) {
        Clip clip{name, kModeTime, {}, {}};
        clip.tracks.push_back({lever, Track::Part::kTurn, Track::Between::kLinear, 4, {0.08f, 0.12f}, std::move(values)});
        m->clips.push_back(std::move(clip));
    };
    turn("to-auto", {0, 0, 0, 1, s, 0, 0, c});
    turn("to-single", {s, 0, 0, c, 0, 0, 0, 1});
    Actor me;
    me.slot = uint8_t(WeaponSlot::kSidearm);
    me.loadout.weapon[me.slot] = uint8_t(pistol), me.loaded[me.slot] = 5;
    check("a made-up selector", m, me);
}

// Every blow of a show inspection goes through the head, never so far that the player loses sight of the match, and a shot
// finds the view where the rules have it.
void a_show_turns_the_head() {
    for (size_t w = 0; w < weapon_table().size(); ++w) {
        const Weapon& rules = weapon_table()[w];
        if (rules.show <= 0) continue;
        Actor me;
        me.slot = uint8_t(rules.slot());
        me.loadout.weapon[me.slot] = uint8_t(w), me.loaded[me.slot] = 5;
        Scene scene;
        const auto m = held(int(w));
        Hands hands(scene, add_model(scene, m));
        const auto turned = [&] { return 2 * std::acos(min(1.f, std::fabs(hands.head().w))) * 180 / kPi; };
        const auto frame = [&] { hands.go({.shows = true}, 1 / 60.f), hands.update(scene, {}, 1 / 60.f); };
        const auto begin = [&] { hands.act({.what = What::kInspect, .amount = 1}, me); };
        float most = 0, fastest = 0, last = 0;
        begin();
        for (int i = 0; i < int(rules.show * 60) - 1; ++i) {
            frame();
            most = max(most, turned()), fastest = max(fastest, std::fabs(turned() - last)), last = turned();
            CHECK(i > 0 || last < 0.1f, "%s: the head begins at %.1f degrees", rules.id, double(last));
        }
        CHECK(most > 2 && most < 7 && last < 0.2f, "%s: the head turns by %.1f degrees and ends at %.1f", rules.id, double(most), double(last));
        CHECK(fastest < 1, "%s: the head jumps by %.1f degrees in a frame", rules.id, double(fastest));
        begin();
        for (int i = 0; i < 60; ++i) frame();
        const float before = turned();
        hands.act({.what = What::kShot}, me);
        for (int i = 0; i < 3; ++i) frame();
        CHECK(before > 1 && turned() < 0.1f, "%s: the head is at %.1f degrees after a shot, from %.1f", rules.id, double(turned()), double(before));
    }
}

void recoil_springs_back() {
    for (size_t w = 0; w < weapon_table().size(); ++w) {
        const Weapon& rules = weapon_table()[w];
        const auto m = held(int(w));
        const Clip* still = m->find_clip("inspect");
        const int weapon = m->find_node("weapon"), muzzle = m->find_node("socket-muzzle"), hand = m->find_node("left-wrist");
        if (!rules.magazine) {
            CHECK(m->kickback.back.push == 0, "%s has a recoil", rules.id);
            continue;
        }
        CHECK(m->kickback.back.push > 0 && still && weapon >= 0 && muzzle >= 0 && hand >= 0, "%s has no recoil", rules.id);
        if (!still) continue;
        Stance rest = Stance::rest(m->nodes);
        rest.mix_in(*still, 0, 1, m->nodes);
        const auto places = [&](const Recoil& recoil, float aim) {
            Stance pose = rest;
            recoil.put_on(pose, aim);
            std::vector<float4x4> at;
            pose.place(m->nodes, at);
            return at;
        };
        const std::vector<float4x4> quiet = places(Recoil(*m), 0);
        const auto moved = [&](const std::vector<float4x4>& at, int node) { return at[size_t(node)].c[3].xyz() - quiet[size_t(node)].c[3].xyz(); };

        // Shots at one of the weapon's own rates, at so many frames a second.
        struct Seen { float back = 0, up = 0, aimed = 0, end = 0, at_half = 0, slips = 0; };
        const auto fire = [&](int shots, int rate, float per_minute) {
            Recoil recoil(*m);
            Seen seen;
            int fired = 0;
            const float gap = 60 / per_minute, whole = gap * float(shots - 1) + 2;
            for (int i = 0; i <= int(whole * float(rate)); ++i) {
                const float t = float(i) / float(rate);
                for (; fired < shots && t >= gap * float(fired) - 1e-4f; ++fired) recoil.shot();
                const auto at = places(recoil, 0);
                seen.back = max(seen.back, moved(at, weapon).z), seen.up = max(seen.up, moved(at, muzzle).y);
                seen.aimed = max(seen.aimed, length(moved(places(recoil, 1), muzzle)));
                // The hand stays where it holds the weapon.
                const float4 held = inverse(quiet[size_t(weapon)]) * quiet[size_t(hand)].c[3], holds = inverse(at[size_t(weapon)]) * at[size_t(hand)].c[3];
                seen.slips = max(seen.slips, length(held.xyz() - holds.xyz()));
                if (i == rate / 10) seen.at_half = moved(at, muzzle).y;
                seen.end = length(moved(at, muzzle));
                recoil.update(1 / float(rate));
            }
            return seen;
        };
        const float single = rules.shots_per_minute;
        const Seen once = fire(1, 120, single), burst = fire(min(rules.magazine, 10), 120, single), slow = fire(1, 30, single);
        if (rules.full_auto > 0) {  // A machine pistol is held down: a whole magazine climbs little further than a few shots.
            const Seen held_down = fire(rules.magazine, 120, rules.full_auto);
            CHECK(held_down.up < 1.6f * once.up && held_down.end < 0.0005f, "%s on full auto climbs %.0f mm, %.0f at one shot", rules.id, double(held_down.up * 1000), double(once.up * 1000));
        }
        CHECK(once.back > 0.004f && once.up > 0.002f, "%s: a shot moves it back %.1f mm and the muzzle up %.1f", rules.id, double(once.back * 1000), double(once.up * 1000));
        CHECK(once.end < 0.0005f && burst.end < 0.0005f, "%s stays %.1f mm away after a shot, %.1f after a burst", rules.id, double(once.end * 1000), double(burst.end * 1000));
        CHECK(burst.back < 0.09f && burst.up < 0.22f, "%s: a burst pushes it back %.0f mm and the muzzle up %.0f", rules.id, double(burst.back * 1000), double(burst.up * 1000));
        CHECK(once.aimed < 0.8f * length(float3(0, once.up, once.back)) + 0.002f, "%s jumps as far when it is aimed", rules.id);
        CHECK(once.slips < 0.0005f, "%s slips through the hand by %.1f mm", rules.id, double(once.slips * 1000));
        CHECK(std::fabs(once.at_half - slow.at_half) < 0.003f, "%s: at 30 frames a second the muzzle is %.1f mm elsewhere", rules.id, double(std::fabs(once.at_half - slow.at_half) * 1000));
    }
}

// Where every corner of a model is in one pose, as the weapon sees it.
std::vector<float3> corners(const Model& m, const std::vector<float4x4>& at) {
    const float4x4 to_weapon = inverse(at[size_t(m.find_node("weapon"))]);
    std::vector<float3> points(m.vertices.size());
    for (const ModelPart& p : m.parts)
        for (uint32_t i = 0; i < p.mesh.vertex_count; ++i) {
            const size_t v = p.mesh.base_vertex + i;
            const float4 rest(m.vertices[v].px, m.vertices[v].py, m.vertices[v].pz, 1);
            float3 q(0.f);
            if (p.skin < 0) {
                q = (to_weapon * at[size_t(p.node)] * rest).xyz();
            } else {
                const ModelSkin& s = m.skins[size_t(p.skin)];
                for (int k = 0; k < 4; ++k) {
                    const uint32_t share = m.influences[v].weights >> (8 * k) & 255, bone = m.influences[v].bones >> (8 * k) & 255;
                    if (share) q += (to_weapon * at[size_t(s.bones[bone])] * s.to_bone[bone] * rest).xyz() * (float(share) / 255);
                }
            }
            points[v] = q;
        }
    return points;
}

// The room some parts of a model take up.
template <typename Which>
Aabb bounds(const Model& m, const std::vector<float3>& points, Which which) {
    Aabb room{float3(1e9f), float3(-1e9f)};
    for (const ModelPart& p : m.parts)
        for (uint32_t i = 0; which(p) && i < p.mesh.vertex_count; ++i) room = {min(room.lo, points[p.mesh.base_vertex + i]), max(room.hi, points[p.mesh.base_vertex + i])};
    return room;
}

// All through a reload the left hand and its arm go round the weapon and never into it, whatever it is that moves.
void reloads_stay_outside() {
    constexpr float kStep = 1 / 60.f, kGives = 0.005f;  // Leather and skin give way a little.
    for (size_t w = 0; w < weapon_table().size(); ++w) {
        if (!weapon_table()[w].magazine) continue;
        const char* const id = weapon_table()[w].id;
        // A slim hand and the broadest one, with its thick sleeve, on every other weapon.
        const char* const hunter = w % 2 ? "tinker" : "harbormaster";
        const auto m = held(int(w), {}, {}, hunter);
        for (const std::string name : {"reload-start", "reload", "reload-end", "reload-empty", "reload-fast-start", "reload-fast", "reload-fast-end", "reload-fast-empty", "reload-rush-start", "reload-rush", "reload-rush-end", "reload-rush-empty", "reload-race", "reload-race-empty"}) {
            const Clip* clip = m->find_clip(name);
            if (!clip || (!weapon_table()[w].one_at_a_time && name.ends_with("-empty"))) continue;  // With a magazine it is the same movement.
            const auto when = [&](std::string_view event) {
                const auto e = std::find_if(clip->events.begin(), clip->events.end(), [&](const ClipEvent& c) { return c.name == event; });
                return e == clip->events.end() ? 1e9f : e->time;
            };
            const float comes = when("spare"), swaps = when("swap");  // The new magazine is on show beside the old one.
            for (float t = 0; t < clip->length; t += kStep) {
                Stance pose = Stance::rest(m->nodes);
                pose.mix_in(*clip, t, 1, m->nodes);
                std::vector<float4x4> at;
                pose.place(m->nodes, at);
                const std::vector<float3> points = corners(*m, at);
                const auto arm = [](const ModelPart& p) { return p.skin >= 0 && p.name.starts_with("left"); };
                const Aabb reach = bounds(*m, points, arm);
                Solid weapon(reach.lo, reach.hi);
                for (const ModelPart& p : m->parts) {
                    // What waits out of sight is not in the way: the next shell, and the next magazine until the hand has it.
                    if (p.name.starts_with("spare") && (t < comes || t >= swaps)) continue;
                    if (p.skin >= 0 || p.name == "shell" || at[size_t(p.node)].c[3].y < -0.25f) continue;
                    for (uint32_t i = 0; i < p.mesh.index_count; i += 3) {
                        const uint32_t* corner = &m->indices[p.mesh.first_index + i];
                        const float3 &a = points[p.mesh.base_vertex + corner[0]], &b = points[p.mesh.base_vertex + corner[1]], &c = points[p.mesh.base_vertex + corner[2]];
                        const float3 lo = min(a, min(b, c)), hi = max(a, max(b, c));
                        if (hi.y > reach.lo.y && lo.y < reach.hi.y && hi.z > reach.lo.z && lo.z < reach.hi.z) weapon.add(a, b, c);
                    }
                }
                for (const ModelPart& p : m->parts) {
                    float deepest = 0;
                    for (uint32_t i = 0; arm(p) && i < p.mesh.vertex_count; ++i) deepest = max(deepest, weapon.depth(points[p.mesh.base_vertex + i]));
                    CHECK(deepest < kGives, "%s of the %s is %.1f mm inside %s, %.2f s into %s", p.name.c_str(), hunter, double(deepest * 1000), id, double(t), name.c_str());
                }
            }
        }
    }
}

// The hands hold every weapon the way people do: around it and not inside it, with the first finger on the trigger.
void hands_hold_the_weapon() {
    struct Moment { const char* clip; float at; };
    for (size_t w = 0; w < weapon_table().size(); ++w)
        for (const char* hunter : kHunters) {
            const char* const id = weapon_table()[w].id;
            const auto m = held(int(w), {}, {}, hunter);
            for (const Moment moment : {Moment{"inspect", 0}, Moment{"fire", 0}}) {
                const Clip* clip = nullptr;
                for (const Clip& c : m->clips)
                    if (c.name == moment.clip) clip = &c;
                CHECK(clip, "%s has no clip %s", id, moment.clip);
                if (!clip) continue;
                Stance pose = Stance::rest(m->nodes);
                pose.mix_in(*clip, moment.at, 1, m->nodes);
                std::vector<float4x4> at;
                pose.place(m->nodes, at);
                const std::vector<float3> points = corners(*m, at);
                const Aabb room = bounds(*m, points, [](const ModelPart& p) { return p.skin < 0; });
                Solid weapon(room.lo, room.hi), trigger(room.lo, room.hi);
                for (const ModelPart& p : m->parts) {
                    if (p.skin >= 0 || p.name == "shell") continue;  // The next shell waits inside the shotgun.
                    for (uint32_t i = 0; i < p.mesh.index_count; i += 3) {
                        const uint32_t* corner = &m->indices[p.mesh.first_index + i];
                        const float3 &a = points[p.mesh.base_vertex + corner[0]], &b = points[p.mesh.base_vertex + corner[1]], &c = points[p.mesh.base_vertex + corner[2]];
                        weapon.add(a, b, c);
                        if (p.name == "trigger") trigger.add(a, b, c);
                    }
                }
                float finger = 1;
                for (const ModelPart& p : m->parts) {
                    if (p.skin < 0) continue;  // Gloves and arms.
                    const ModelSkin& s = m->skins[size_t(p.skin)];
                    float deepest = 0;
                    for (uint32_t i = 0; i < p.mesh.vertex_count; ++i) {
                        const size_t v = p.mesh.base_vertex + i;
                        deepest = max(deepest, weapon.depth(points[v]));
                        if (m->nodes[size_t(s.bones[m->influences[v].bones & 255])].name == "right-index-finger-phalanx-distal") finger = min(finger, trigger.distance(points[v]));
                    }
                    CHECK(deepest < 0.004f, "%s of the %s is %.1f mm inside %s in %s", p.name.c_str(), hunter, double(deepest * 1000), id, moment.clip);
                }
                if (weapon_table()[w].magazine > 0) CHECK(finger < 0.002f, "the finger of the %s is %.1f mm from the trigger of %s in %s", hunter, double(finger * 1000), id, moment.clip);
            }
        }
}

// The same gloves are broader on the Harbormaster than on the Tinker, and stay where they touch the weapon.
void gloves_fit_the_hunter() {
    for (const char* gloves : {"kraken-gloves", "sapphire-gloves", "quench-gloves"}) {
        const auto slim = held(0, {}, {gloves}, "tinker"), broad = held(0, {}, {gloves}, "harbormaster");
        CHECK(slim->morphs.empty() && broad->morphs.empty(), "%s still have shapes to mix in every frame", gloves);
        for (size_t p = 0; p < slim->parts.size(); ++p) {
            const ModelPart &a = slim->parts[p], &b = broad->parts[p];
            if (a.name != "left-glove" && a.name != "right-glove") continue;
            float most[2] = {}, wide[2] = {}, longest = 0;
            for (uint32_t i = 0; i < a.mesh.vertex_count; ++i) {
                const GpuVertex &v = slim->vertices[a.mesh.base_vertex + i], &w = broad->vertices[b.mesh.base_vertex + i];
                const float3 from(v.px, v.py, v.pz), moved = float3(w.px, w.py, w.pz) - from;
                const float out = a.name == "left-glove" ? v.px : -v.px;  // Towards the little finger, away from the thumb.
                const bool palm = unpack_direction(v.normal).y < -0.9f && v.pz > 0.05f && v.pz < 0.09f && out > -0.02f;
                if (palm) most[0] = max(most[0], abs(moved.y));
                most[1] = max(most[1], length(moved)), longest = max(longest, abs(moved.z));
                if (v.pz > 0.07f && v.pz < 0.1f) wide[0] = max(wide[0], abs(v.px)), wide[1] = max(wide[1], abs(w.px));
            }
            CHECK(most[0] < 0.001f, "the palm of %s moves by %.1f mm", gloves, double(most[0] * 1000));
            CHECK(longest < 0.004f, "%s get longer by %.1f mm", gloves, double(longest * 1000));
            CHECK(most[1] > 0.008f && most[1] < 0.025f && wide[1] > wide[0], "%s change by %.1f mm for a broad hand", gloves, double(most[1] * 1000));
        }
    }
}

void carried_weapons_are_light() {
    const auto weapons = weapon_table();
    for (size_t w = 0; w < weapons.size(); ++w) {
        const auto m = carried(int(w), {"krakens-toll", 0.3f});
        // A second magazine is only on show for half a second of a fast reload.
        size_t drawn = triangles(*m);
        for (const ModelPart& p : m->parts) drawn -= m->nodes[size_t(p.node)].name == "spare" ? p.mesh.index_count / 3 : 0;
        CHECK(drawn <= 5000, "carried %s has %zu triangles", weapons[w].id, drawn);
        const auto full = held(int(w));
        for (const Node& n : full->nodes) {
            if (n.name.rfind("socket-", 0) != 0) continue;
            const int same = m->find_node(n.name);
            CHECK(same >= 0 && length(m->nodes[size_t(same)].rest.move - n.rest.move) < 1e-4f, "carried %s has no %s, or in another place", weapons[w].id, n.name.c_str());
        }
        for (const char* part : {"feed", "action"})
            CHECK((m->find_node(part) >= 0) == (weapons[w].slot() != WeaponSlot::kMelee), "carried %s: is there a part called %s that can move?", weapons[w].id, part);
        CHECK((m->find_node("spare") >= 0) == (full->find_node("spare") >= 0), "carried %s: a second magazine is missing, or nobody needs it", weapons[w].id);
        CHECK(painting_of(*m, weapons[w].id) && painting_of(*m, weapons[w].id)->size == 1024, "carried %s is not painted", weapons[w].id);
    }
}

void choices_from_elsewhere_are_safe() {
    const auto plain = held(0), odd = held(0, {"../../secret", 0.f}, {"nobody-has-these"}, "stranger");
    CHECK(painting_of(*plain, "base") && painting_of(*plain, "base") == painting_of(*odd, "base"), "an unknown finish is not the plain weapon");
    CHECK(painting_of(*plain, "left-glove") && painting_of(*plain, "left-glove") == painting_of(*odd, "left-glove"), "unknown gloves are not the Hunter's own");
    const auto wild = held(0, {"quench-blue", NAN, -5}, {"quench-gloves", 80.f, 1 << 30});
    const PaintRules &a = painting_of(*wild, "base")->rules, &b = painting_of(*wild, "left-glove")->rules;
    CHECK(a.choice.x >= 0 && a.choice.y == 0 && b.choice.x == 1 && b.choice.y < 10, "wear and pattern leave their range");
    std::string error;
    CHECK(!first_person_weapon(content, 99, {}, {}, "marshal", error) && !error.empty(), "weapon 99 exists");
    CHECK(!first_person_weapon(content + "/nowhere", 0, {}, {}, "marshal", error) && !error.empty(), "weapons load from a folder that is not there");
}

// Two weapons held with the same gloves must not paint the gloves twice.
void equal_choices_share_one_painting() {
    const SkinChoice gloves{"maestro-gloves", 0.2f};
    const auto rifle = held(2, {"sapphire", 0.1f, 7}, gloves), pistol = held(4, {"sapphire", 0.1f, 7}, gloves), again = held(2, {"sapphire", 0.1f, 9}, gloves);
    CHECK(painting_of(*rifle, "left-glove") == painting_of(*pistol, "left-glove"), "two weapons paint the same gloves twice");
    CHECK(painting_of(*rifle, "base") != painting_of(*pistol, "base"), "two weapons share one painting");
    CHECK(painting_of(*rifle, "base") == painting_of(*again, "base"), "a finish without patterns depends on the pattern number");
    const auto one = held(5, {"quench-blue", 0.1f, 7}), other = held(5, {"quench-blue", 0.1f, 8});
    CHECK(painting_of(*one, "base") != painting_of(*other, "base"), "the pattern number changes nothing");
}

// --- The paint rules ---
struct Average {
    float3 colour;
    float rough = 0, metal = 0, coat = 0, chip = 0, relief = 0;
    size_t texels = 0;
};
// Marks as on an open surface with a rounded edge every so often, and no engraving.
TestPicture test_marks(const PaintRules& rules) {
    TestPicture p;
    p.width = p.height = 64;
    p.texels.clear();
    for (int y = 0; y < 64; ++y)
        for (int x = 0; x < 64; ++x)
            for (int v : {230, x % 16 < 5 ? 220 : 20, rules.glove ? (y / 16 % 2) * 25 : 240}) p.texels.push_back(uint8_t(v));
    return p;
}
Average paint_test(const Painting& painting, int size = 96) {
    TestPicture detail, art;
    detail.texels = {128, 128, 128};
    art.texels = {200, 90, 60};
    const TestPainting made = paint_slowly(painting.rules, *painting.shape, test_marks(painting.rules), detail, art, size);
    Average a;
    a.colour = float3(0.f);
    for (size_t i = 0; i < made.texels.size(); ++i) {
        if (!made.covered[i]) continue;
        const Painted& t = made.texels[i];
        const float all[] = {t.colour.x, t.colour.y, t.colour.z, t.shift, t.open, t.rough, t.metal, t.coat, t.coat_rough, t.chip, made.normals[i].x, made.normals[i].y, made.normals[i].z};
        for (float v : all) CHECK(std::isfinite(v), "a texel is not a number");
        CHECK(t.colour.x >= 0 && t.rough >= 0.06f && t.rough <= 1 && t.metal >= 0 && t.metal <= 1 && t.coat >= 0 && t.coat <= 1 && made.normals[i].z > 0, "a texel is out of range");
        a.colour += t.colour;
        a.rough += t.rough, a.metal += t.metal, a.coat += t.coat, a.chip += t.chip, a.relief += 1 - made.normals[i].z;
        ++a.texels;
    }
    const float n = float(std::max<size_t>(a.texels, 1));
    return {a.colour / n, a.rough / n, a.metal / n, a.coat / n, a.chip / n, a.relief / n, a.texels};
}

void every_finish_paints_and_wears() {
    const char* const weapon = "desert-eagle";
    float3 last(0.f);
    std::string last_art;
    for (const char* id : kFinishes) {
        const auto clean = carried(find_weapon(weapon), {id, 0.02f, 1}), worn = carried(find_weapon(weapon), {id, 0.86f, 1});
        const Painting &p = *painting_of(*clean, weapon), &q = *painting_of(*worn, weapon);
        CHECK(p.rules.finish != PH_FINISH_NONE && (p.art != nullptr) == paint_has_art(p.rules), "there is no finish %s, or it lacks its artwork", id);
        const Average a = paint_test(p), b = paint_test(q);
        const std::string art = p.art ? p.art->name : "";
        CHECK(a.texels > 2000, "%s covers %zu texels", id, a.texels);
        CHECK(a.chip < 0.01f && b.chip > 0.05f, "%s is %.3f chipped when new and %.3f when worn", id, a.chip, b.chip);
        CHECK(b.coat <= a.coat + 1e-3f, "%s gets shinier as it wears", id);
        CHECK(length(a.colour - last) > 0.002f || art != last_art, "%s looks like the finish before it", id);
        last = a.colour, last_art = art;
    }
    for (const char* id : kGloves) {
        const auto m = held(find_weapon(weapon), {}, {id, 0.12f, 1});
        const Painting* p = painting_of(*m, "left-glove");
        CHECK((p->rules.finish != PH_FINISH_NONE) == (*id != 0) && p->rules.glove == 1, "%s are not themselves", id);
        CHECK(paint_test(*p).texels > 2000, "%s cover too little", id);
    }
}

// The rules were compared with the page Eran approved, texel by texel, when they were moved into the game. This holds
// them there: if a number moves, the approved look has changed.
void the_approved_look_stays() {
    struct Known {
        const char *weapon, *finish;
        float wear;
        float3 colour;
        float rough, metal, coat;
    };
    const Known known[] = {
#include "approved_looks.inc"
    };
    for (const Known& k : known) {
        const bool gloves = std::strstr(k.finish, "-gloves");
        const SkinChoice skin{k.finish, k.wear, 137};
        const auto m = gloves ? held(find_weapon(k.weapon), {}, skin) : carried(find_weapon(k.weapon), skin);
        const Average a = paint_test(*painting_of(*m, gloves ? "left-glove" : k.weapon));
        const bool same = length(a.colour - k.colour) < 0.004f && abs(a.rough - k.rough) < 0.01f && abs(a.metal - k.metal) < 0.01f && abs(a.coat - k.coat) < 0.01f;
        CHECK(same, "{\"%s\", \"%s\", %.2ff, {%.4ff, %.4ff, %.4ff}, %.3ff, %.3ff, %.3ff},", k.weapon, k.finish, double(k.wear), a.colour.x, a.colour.y, a.colour.z, a.rough, a.metal, a.coat);
    }
}

void colours_shift_with_the_angle() {
    const float3 blue(0.02f, 0.2f, 1.f), a(1, 0, 0), b(0, 1, 0), c(0, 0, 1), d(1, 1, 1);
    auto seen = [&](int kind, float facing, float amount = 1, float across = 0) { return shifted_colour(blue, kind, a, b, c, d, amount, facing, 0, across); };
    CHECK(length(seen(PH_SHIFT_NONE, 0.3f) - blue) == 0 && length(seen(PH_SHIFT_CANDY, 0.3f, 0) - blue) < 1e-6f, "a plain colour shifts");
    CHECK(luminance(seen(PH_SHIFT_CANDY, 1)) > luminance(seen(PH_SHIFT_CANDY, 0.1f)) + 0.05f, "candy paint does not darken towards its edges");
    CHECK(length(seen(PH_SHIFT_PEARL, 1) - seen(PH_SHIFT_PEARL, 0.3f)) > 0.5f, "pearl paint has one colour");
    // A weapon in the hands fills the right of the view and is seen along its length.
    CHECK(length(seen(PH_SHIFT_PEARL_HELD, 0.6f, 1, 0.3f) - seen(PH_SHIFT_PEARL_HELD, 0.2f, 1, 0.7f)) > 0.5f, "pearl paint has one colour in the hands");
    std::string why;
    const int rifle = find_weapon("m4a1-s");
    CHECK(weapon_paint(PH_CONTENT, rifle, {"sea-opal", 0, 0}, SeenFrom::kInHand, why).shift[0].w == PH_SHIFT_PEARL_HELD, "pearl paint in the hands is not marked %s", why.c_str());
    CHECK(weapon_paint(PH_CONTENT, rifle, {"sea-opal", 0, 0}, SeenFrom::kCarried, why).shift[0].w == PH_SHIFT_PEARL, "pearl paint on others is marked");
    CHECK(weapon_paint(PH_CONTENT, rifle, {"sapphire", 0, 0}, SeenFrom::kInHand, why).shift[1].w > 0, "Sapphire is not deeper under an open sky");
    CHECK(weapon_paint(PH_CONTENT, rifle, {"ruby", 0, 0}, SeenFrom::kInHand, why).shift[1].w == 0, "Ruby is darker under an open sky");
}

}  // namespace

// In a replay another Hunter's arms and gloves go on the weapon that you have in the scene. They have to be where they
// are on a weapon that was put together for that Hunter.
void guests_hold_the_weapon_as_their_own() {
    HandShapes shapes;
    std::string error;
    CHECK(load_hand_shapes(content, shapes, error) && shapes.arms.size() == std::size(kHunters) && shapes.gloves.size() == 8, "%s, %zu arms and %zu gloves", error.c_str(), shapes.arms.size(), shapes.gloves.size());
    const GuestHands::Guest guests[] = {{"nonna", {"kraken-gloves"}}, {"harbormaster", {}}, {"tinker", {"quench-gloves"}}};
    for (const int w : {0, find_weapon("remington-870"), find_weapon("karambit")}) {
        Scene scene;
        Hands mine(scene, add_model(scene, held(w)));
        GuestHands other(scene, shapes, content);
        std::vector<Hands> theirs;
        for (const auto& g : guests) theirs.emplace_back(scene, add_model(scene, held(w, {}, g.gloves, g.hunter.c_str())));
        const size_t images = scene.images.size(), instances = scene.instances.size();
        const auto painted = [&] { return std::count_if(scene.images.begin(), scene.images.end(), [](const ImageFile& i) { return i.name == "gloves of a guest" && i.painting; }); };
        for (size_t g = 0; g < std::size(guests); ++g) {
            bool full = false;
            for (int i = 0; i < 3000 && !other.ready(); ++i) {
                other.expect(scene, &guests[g], [&](const Scene&, uint32_t) { return full; });
                if (full) continue;
                CHECK(!other.ready(), "they are shown before their pictures are there");
                full = painted() == 3;
                std::this_thread::sleep_for(std::chrono::milliseconds(1));
            }
            CHECK(other.ready() && painted() == 3, "%s never came", guests[g].hunter.c_str());
            const CameraPose camera{.position = {3, 1.6f, -2}, .yaw = 0.7f, .pitch = -0.2f};
            for (Hands* h : {&mine, &theirs[g]}) CHECK(h->show("reload", 0.6f) || h->show("inspect", 0.6f), "nothing to do");
            mine.bare = true;
            mine.update(scene, camera, 0), theirs[g].update(scene, camera, 0);
            other.hold(scene, mine.puppet());
            // Every bone of theirs, by the name of the part and the bone.
            const auto bones = [&](const Puppet& p, bool only_hands) {
                std::map<std::string, float4x4> all;
                const Model& m = *scene.models[p.model].model;
                std::vector<float4x4> places;
                p.pose.place(m.nodes, places);
                for (size_t i = 0; i < m.parts.size(); ++i) {
                    const ModelPart& part = m.parts[i];
                    if (!scene.instances[p.first_instance + i].shown || (only_hands && part.skin < 0)) continue;
                    if (part.skin < 0) all[part.name] = p.place * places[size_t(part.node)];
                    else for (int b : m.skins[size_t(part.skin)].bones) all[part.name + " " + m.nodes[size_t(b)].name] = p.place * places[size_t(b)];
                }
                return all;
            };
            std::map<std::string, float4x4> seen, right = bones(scene.puppets[theirs[g].puppet()], false);
            for (const Puppet& p : scene.puppets)
                if (&p != &scene.puppets[theirs[g].puppet()] && std::none_of(theirs.begin(), theirs.end(), [&](const Hands& h) { return &p == &scene.puppets[h.puppet()]; }))
                    for (const auto& [name, at] : bones(p, false)) CHECK(seen.emplace(name, at).second, "%s is there twice", name.c_str());
            CHECK(seen.size() == right.size() && right.size() > 40, "%zu of %zu bones and pieces", seen.size(), right.size());
            float off = 0;
            for (const auto& [name, at] : right)
                for (int c = 0; c < 4; ++c) off = max(off, length(at.c[c].xyz() - seen[name].c[c].xyz()));
            CHECK(off < 1e-4f, "%s's hands are off by %.2f mm on weapon %d", guests[g].hunter.c_str(), double(off * 1000), w);
            theirs[g].put_away(scene);
        }
        for (int i = 0; i < 100 && painted(); ++i) other.expect(scene, nullptr, {});
        CHECK(!painted() && !other.ready(), "their pictures stay");
        CHECK(scene.images.size() == images && scene.instances.size() == instances, "the scene grew");
    }
}

int main(int argc, char** argv) {
    const std::string part = argc > 1 ? argv[1] : "";
    if (part.empty() || part == "models") every_set_fits_together(), weapons_have_no_holes(), arms_stay_in_the_gloves(), gloves_fit_the_hunter(), carried_weapons_are_light(), choices_from_elsewhere_are_safe(), equal_choices_share_one_painting();
    if (part.empty() || part == "hands") hands_hold_the_weapon();
    if (part.empty() || part == "handling") reloads_flow(), two_reloads(), selectors_stay_where_they_are_put(), a_show_turns_the_head(), recoil_springs_back();
    if (part.empty() || part == "reloads") reloads_stay_outside();
    if (part.empty() || part == "running") weapons_are_carried_on_the_run();
    if (part.empty() || part == "guests") guests_hold_the_weapon_as_their_own();
    if (part.empty() || part == "paint") every_finish_paints_and_wears(), the_approved_look_stays(), colours_shift_with_the_angle();
    return report();
}
