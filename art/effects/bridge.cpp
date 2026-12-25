// Lets the approval page run the game's own effects. Built for the web by build.sh, and used by page/engine.js.
// Nothing about how an effect looks or moves is in here.
#include <cstring>

#include "play/effects.h"
#include "render/billow.h"
#include "render/pack.h"
#include "sim/forms.h"
#include "sim/weapons.h"

using namespace ph;

namespace {

Scene scene;
std::unique_ptr<Effects> effects;
std::vector<float> points, paints, placed, lights;
std::vector<uint8_t> billow;
std::vector<GpuSprite> ordered(kMostSprites);
Bounce bounces[8];
float wall = -1000;   // The page has one flat floor, and one wall that faces +Z.
float ledge[5] = {};  // A raised box to land on: x from and to, z from and to, height.
float frame_in[32], look_out[32];

bool ground(float3 from, float3 to, float3& at, float3& normal) {
    if (from.z >= wall && to.z < wall) {
        at = mix(from, to, (from.z - wall) / (from.z - to.z)), normal = {0, 0, 1};
        return true;
    }
    const bool above = to.x > ledge[0] && to.x < ledge[1] && to.z > ledge[2] && to.z < ledge[3];
    const float height = above ? ledge[4] : 0;
    if (from.y < height - 0.02f || to.y >= height) return false;
    at = float3(to.x, height, to.z), normal = {0, 1, 0};
    return true;
}

}  // namespace

#define PAGE(name) extern "C" __attribute__((export_name(#name)))

PAGE(begin) void begin() {
    effects = std::make_unique<Effects>(scene);
    for (const GpuVertex& v : scene.vertices) {
        const float3 n = unpack_direction(v.normal);
        points.insert(points.end(), {v.px, v.py, v.pz, n.x, n.y, n.z});
    }
    for (const GpuMaterial& m : scene.materials)
        paints.insert(paints.end(), {m.base_metallic.x, m.base_metallic.y, m.base_metallic.z, m.base_metallic.w, m.rough_coat.x, m.rough_coat.y,
                                     m.emissive_alpha.x, m.emissive_alpha.y, m.emissive_alpha.z, m.emissive_alpha.w});
    billow = make_billow_picture();
}

// What the page reads once.
PAGE(vertices) const float* vertices() { return points.data(); }
PAGE(vertex_count) int vertex_count() { return int(points.size() / 6); }
PAGE(indices) const uint32_t* indices() { return scene.indices.data(); }
PAGE(index_count) int index_count() { return int(scene.indices.size()); }
PAGE(meshes) int meshes() { return int(scene.meshes.size()); }
PAGE(mesh) const GpuMesh* mesh(int i) { return &scene.meshes[size_t(i)].gpu; }
PAGE(materials) const float* materials() { return paints.data(); }
PAGE(material_count) int material_count() { return int(paints.size() / 10); }
PAGE(billow_picture) const uint8_t* billow_picture() { return billow.data(); }
PAGE(billow_size) int billow_size() { return kBillowSize; }
PAGE(forms) int forms() { return int(form_table().size()); }
PAGE(form_id) const char* form_id(int i) { return form_table()[size_t(i)].id; }
PAGE(form_size) const float* form_size(int i) { return &form_table()[size_t(i)].size.x; }
PAGE(weapons) int weapons() { return int(weapon_table().size()); }
PAGE(weapon_id) const char* weapon_id(int i) { return weapon_table()[size_t(i)].id; }
PAGE(weapon_rate) float weapon_rate(int i) { return 60 / weapon_table()[size_t(i)].shots_per_minute; }

// The light of a stage: towards the sun, its colour, then the light from above, from the middle and from below.
PAGE(light_of) const float* light_of(int phase, float heading) {
    const Look look = look_for(Phase(phase));
    const float3 all[5] = {sun_direction(look.sun_elevation, heading), look.sun_colour, look.fill_zenith, look.fill_horizon, look.fill_ground};
    for (int i = 0; i < 5; ++i) look_out[i * 3] = all[i].x, look_out[i * 3 + 1] = all[i].y, look_out[i * 3 + 2] = all[i].z;
    look_out[15] = look.exposure, look_out[16] = look.bloom;
    return look_out;
}

// Starting effects.
PAGE(clear) void clear() {
    effects->clear();
    for (Bounce& b : bounces) b = {};
}
PAGE(set_wall) void set_wall(float z) { wall = z; }
PAGE(set_ledge) void set_ledge(float x0, float x1, float z0, float z1, float height) { ledge[0] = x0, ledge[1] = x1, ledge[2] = z0, ledge[3] = z1, ledge[4] = height; }
PAGE(change_form) void change_form(int which, float x, float y, float z, float w, float h, float d) {
    effects->change_form({x, y, z}, {w, h, d});
    bounces[which].change_form();
}
PAGE(bounce) float bounce(int which, float rise, float seconds) {
    if (seconds > 0) bounces[which].update(rise, seconds);
    return bounces[which].height();
}
PAGE(hit) void hit(float x, float y, float z, float nx, float ny, float nz, int material, int form) { effects->hit({x, y, z}, {nx, ny, nz}, Material(material), form); }
PAGE(pop) void pop(float x, float y, float z, int form, float px, float py, float pz) { effects->pop({x, y, z}, form, {px, py, pz}, 0); }
PAGE(pop_decoy) void pop_decoy(float x, float y, float z, int form) { effects->pop_decoy({x, y, z}, form, 0); }
PAGE(bang) void bang(float x, float y, float z) { effects->bang({x, y, z}, 0); }
PAGE(fire) void fire(int who, float x, float y, float z, float dx, float dy, float dz, int weapon) { effects->fire(who, {x, y, z}, {dx, dy, dz}, weapon); }
PAGE(hold) void hold(int who, float x, float y, float z, float dx, float dy, float dz, float seconds) { effects->hold(who, {x, y, z}, {dx, dy, dz}, seconds); }
PAGE(eject) void eject(float x, float y, float z, float vx, float vy, float vz, int weapon) { effects->eject({x, y, z}, {vx, vy, vz}, weapon, 0); }
PAGE(tracer) void tracer(float x, float y, float z, float tx, float ty, float tz) { effects->tracer({x, y, z}, {tx, ty, tz}); }
PAGE(impact) void impact(float x, float y, float z, float nx, float ny, float nz, int material, int weapon) { effects->impact({x, y, z}, {nx, ny, nz}, Material(material), weapon, true); }
PAGE(land) void land(float x, float y, float z, float radius, float strength, int material, float room) { effects->land({x, y, z}, radius, strength, Material(material), room); }
PAGE(splash) void splash(float x, float y, float z, float radius, float strength, float room) { effects->splash({x, y, z}, radius, strength, room); }

// Each frame.
PAGE(advance) void advance(float seconds) {
    effects->update(scene, seconds, ground);
    placed.clear();
    for (const Instance& i : scene.instances) {
        if (!i.shown) continue;
        placed.insert(placed.end(), {float(i.mesh), float(i.material)});
        placed.insert(placed.end(), &i.transform.c[0].x, &i.transform.c[0].x + 16);
    }
    lights.clear();
    for (const GpuFlash& l : scene.flashes) lights.insert(lights.end(), &l.position_radius.x, &l.position_radius.x + 8);
}
// Write the camera's view-projection and projection matrices here first.
PAGE(camera_matrices) float* camera_matrices() { return frame_in; }
PAGE(sprites) const GpuSprite* sprites() { return ordered.data(); }
PAGE(sprite_count) int sprite_count() {
    GpuFrame f = {};
    std::memcpy(&f.view_projection, frame_in, 64);
    std::memcpy(&f.projection, frame_in + 16, 64);
    return order_sprites(scene.sprites, f, ordered.data(), kMostSprites);
}
PAGE(pieces) const float* pieces() { return placed.data(); }
PAGE(piece_count) int piece_count() { return int(placed.size() / 18); }
PAGE(flashes) const float* flashes() { return lights.data(); }
PAGE(flash_count) int flash_count() { return int(lights.size() / 8); }
