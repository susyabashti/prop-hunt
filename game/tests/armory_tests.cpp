// Checks on the finished weapons, gloves and arms in content/weapons/: that they fit together and keep to their
// limits, and that the paint rules do what they should.
#include <algorithm>
#include <cmath>
#include <cstring>
#include <fstream>
#include <iterator>
#include <string>

#include "check.h"
#include "play/armory.h"
#include "render/pack.h"
#include "render/shading.h"
#include "scene/puppet.h"
#include "sim/weapons.h"
#include "slow_paint.h"

using namespace ph;

namespace {

const std::string content = PH_CONTENT;
const char* const kHunters[] = {"marshal", "nonna", "tinker", "harbormaster"};
const char* const kGloves[] = {"", "kraken-gloves", "sapphire-gloves", "scarab-gloves", "quench-gloves", "maestro-gloves", "shard-gloves"};
const char* const kFinishes[] = {"krakens-toll", "lantern-dragon", "plaza-tile", "clockmaker", "bonehead", "sapphire", "ruby", "emerald", "sundown-fade", "nautilus",
                                 "scarab", "sea-opal", "quench-blue", "harbor-copper", "ripple-steel", "maestro", "night-watch", "shard", "halftone-dusk", "alley-tag"};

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
        for (size_t k = 0; k < 8; ++k) {  // Every weapon with every Hunter in their own gloves, and every other pair along the way.
            const char *hunter = kHunters[k % 4], *gloves = k < 4 ? "" : kGloves[(w + k) % std::size(kGloves)], *id = weapons[w].id;
            const auto m = held(int(w), {}, {gloves}, hunter);
            most = std::max(most, triangles(*m));
            CHECK(triangles(*m) <= 90000, "%s, %s and %s have %zu triangles", id, gloves, hunter, triangles(*m));
            CHECK(m->held_view >= 30 && m->held_view <= 60, "%s is posed for a view of %.1f degrees", id, m->held_view);
            for (const char* name : {"left-glove", "right-glove", "left-arm", "right-arm"})
                CHECK(std::any_of(m->parts.begin(), m->parts.end(), [&](const ModelPart& p) { return p.name == name; }), "%s with %s has no %s", id, hunter, name);
            for (const char* clip : {"draw", "fire", "inspect"}) CHECK(m->find_clip(clip), "%s has no clip %s", id, clip);
            if (weapons[w].magazine > 0) CHECK(m->find_clip("reload"), "%s cannot be reloaded", id);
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
    printf("%zu weapons fit four Hunters, with at most %zu triangles\n", weapons.size(), most);
}

// The game draws nothing where a surface is seen from behind, so an open shape has a hole there. This looks at the
// weapon through the player's eye, at every moment of every clip, and counts the points that show one.
void weapons_have_no_holes() {
    constexpr int kWide = 800, kHigh = 450;
    for (size_t w = 0; w < weapon_table().size(); ++w) {
        const auto m = held(int(w));
        const float zoom = float(kHigh) / 2 / std::tan(m->held_view * kPi / 360);
        std::vector<float> near(kWide * kHigh);
        std::vector<uint8_t> hole(near.size());
        std::vector<float4x4> at;
        std::vector<float3> seen;  // Where a point is on the screen, and how near.
        for (const Clip& clip : m->clips)
            for (float t = 0; t <= clip.length; t += 0.2f) {
                Stance pose = Stance::rest(m->nodes);
                pose.mix_in(clip, t, 1, m->nodes);
                pose.place(m->nodes, at);
                std::fill(near.begin(), near.end(), 0.f);
                std::fill(hole.begin(), hole.end(), uint8_t(0));
                for (const ModelPart& p : m->parts) {
                    if (p.skin >= 0) continue;  // Gloves and sleeves bend.
                    seen.clear();
                    for (uint32_t i = 0; i < p.mesh.vertex_count; ++i) {
                        const GpuVertex& v = m->vertices[p.mesh.base_vertex + i];
                        const float3 q = (at[size_t(p.node)] * float4(v.px, v.py, v.pz, 1)).xyz();
                        const float close = q.z < -0.02f ? -1 / q.z : 0;
                        seen.push_back({float(kWide) / 2 + q.x * close * zoom, float(kHigh) / 2 - q.y * close * zoom, close});
                    }
                    for (uint32_t i = 0; i < p.mesh.index_count; i += 3) {
                        const uint32_t* corner = &m->indices[p.mesh.first_index + i];
                        const float3 a = seen[corner[0]], b = seen[corner[1]], c = seen[corner[2]];
                        const float area = (b.x - a.x) * (c.y - a.y) - (c.x - a.x) * (b.y - a.y);
                        if (a.z == 0 || b.z == 0 || c.z == 0 || abs(area) < 1e-6f) continue;
                        const int x0 = std::max(0, int(min(a.x, min(b.x, c.x)))), x1 = std::min(kWide - 1, int(max(a.x, max(b.x, c.x))));
                        const int y0 = std::max(0, int(min(a.y, min(b.y, c.y)))), y1 = std::min(kHigh - 1, int(max(a.y, max(b.y, c.y))));
                        for (int y = y0; y <= y1; ++y)
                            for (int x = x0; x <= x1; ++x) {
                                const float px = float(x) + 0.5f - a.x, py = float(y) + 0.5f - a.y;
                                const float kb = (px * (c.y - a.y) - (c.x - a.x) * py) / area, kc = ((b.x - a.x) * py - px * (b.y - a.y)) / area;
                                if (kb < 0 || kc < 0 || kb + kc > 1) continue;
                                const float close = a.z + (b.z - a.z) * kb + (c.z - a.z) * kc;
                                const size_t k = size_t(y * kWide + x);
                                if (close > near[k]) near[k] = close, hole[k] = area > 0;
                            }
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
        CHECK(triangles(*m) <= 5000, "carried %s has %zu triangles", weapons[w].id, triangles(*m));
        const auto full = held(int(w));
        for (const Node& n : full->nodes) {
            if (n.name.rfind("socket-", 0) != 0) continue;
            const int same = m->find_node(n.name);
            CHECK(same >= 0 && length(m->nodes[size_t(same)].rest.move - n.rest.move) < 1e-4f, "carried %s has no %s, or in another place", weapons[w].id, n.name.c_str());
        }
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
    auto seen = [&](int kind, float facing, float amount = 1) { return shifted_colour(blue, kind, a, b, c, d, amount, facing, 0, 0); };
    CHECK(length(seen(PH_SHIFT_NONE, 0.3f) - blue) == 0 && length(seen(PH_SHIFT_CANDY, 0.3f, 0) - blue) < 1e-6f, "a plain colour shifts");
    CHECK(luminance(seen(PH_SHIFT_CANDY, 1)) > luminance(seen(PH_SHIFT_CANDY, 0.1f)) + 0.05f, "candy paint does not darken towards its edges");
    CHECK(length(seen(PH_SHIFT_PEARL, 1) - seen(PH_SHIFT_PEARL, 0.3f)) > 0.5f, "pearl paint has one colour");
}

}  // namespace

int main(int argc, char** argv) {
    const std::string part = argc > 1 ? argv[1] : "";
    if (part.empty() || part == "models") every_set_fits_together(), weapons_have_no_holes(), arms_stay_in_the_gloves(), gloves_fit_the_hunter(), carried_weapons_are_light(), choices_from_elsewhere_are_safe(), equal_choices_share_one_painting();
    if (part.empty() || part == "paint") every_finish_paints_and_wears(), the_approved_look_stays(), colours_shift_with_the_angle();
    return report();
}
