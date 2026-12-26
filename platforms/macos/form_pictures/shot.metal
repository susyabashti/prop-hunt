// Draws one Prop by following light around it. Slow and clean, because it runs once, when the game is built.
// The light is the one the Props were approved in: a warm sun from the front left under a soft sky.
#include "common.h"
#include "form_pictures/shot.h"
#include <metal_raytracing>
using namespace raytracing;

namespace {

uint scramble(uint v) {
    v = v * 747796405u + 2891336453u;
    v = ((v >> ((v >> 28u) + 4u)) ^ v) * 277803737u;
    return (v >> 22u) ^ v;
}
float random(thread uint& state) {
    state = scramble(state);
    return float(state >> 8) / 16777216.f;
}

float3 around(float3 n, float c, float turn) {
    float s = sqrt(max(0.f, 1 - c * c));
    float3 t = normalize(cross(abs(n.y) < 0.99f ? float3(0, 1, 0) : float3(1, 0, 0), n)), b = cross(n, t);
    return t * (s * cos(turn)) + b * (s * sin(turn)) + n * c;
}
float3 scattered(float3 n, thread uint& state) { return around(n, sqrt(1 - random(state)), 6.2831853f * random(state)); }
float3 mirrored(float3 n, float3 d, float roughness, thread uint& state) {
    float a = max(roughness * roughness, 0.001f), u = random(state);
    return reflect(d, around(n, sqrt((1 - u) / (1 + (a * a - 1) * u)), 6.2831853f * random(state)));
}

float3 surroundings(float3 d) {
    const float3 ground(0.56f, 0.40f, 0.25f), low(1.036f, 0.802f, 0.555f), middle(0.337f, 0.456f, 0.687f), top(0.114f, 0.238f, 0.584f);
    float h = d.y * 0.5f + 0.5f;
    float3 c = h < 0.53f ? mix(ground, low, saturate((h - 0.40f) / 0.13f)) : h < 0.68f ? mix(low, middle, (h - 0.53f) / 0.15f) : mix(middle, top, (h - 0.68f) / 0.32f);
    return c * 0.9f;
}

struct Object {
    primitive_acceleration_structure shape;
    const device ShotCorner* corners;
    const device uint* material_of;
    const device GpuMaterial* materials;
    const device Picture* pictures;
};

struct Found {
    Surface s;
    float3 glow;
    float opacity;
    float distance;
};

float3 picture(Object o, uint image, float2 uv, float blur) { return o.pictures[image - 1].image.sample(kPictureSampler, uv, level(blur)).xyz; }

// The same reading of a material as the game's own surfaces have in surface.metal.
bool look(Object o, ray r, float blur, thread Found& out) {
    intersector<triangle_data> i;
    i.assume_geometry_type(geometry_type::triangle);
    i.force_opacity(forced_opacity::opaque);
    auto hit = i.intersect(r, o.shape);
    if (hit.type == intersection_type::none) return false;
    const device ShotCorner* c = o.corners + hit.primitive_id * 3;
    const device GpuMaterial& m = o.materials[o.material_of[hit.primitive_id]];
    const float3 part(1 - hit.triangle_barycentric_coord.x - hit.triangle_barycentric_coord.y, hit.triangle_barycentric_coord);
    float3 p[3], normal = 0, tangent = 0;
    float2 uv = 0;
    for (int k = 0; k < 3; ++k) {
        p[k] = float3(c[k].px, c[k].py, c[k].pz);
        normal += float3(c[k].nx, c[k].ny, c[k].nz) * part[k];
        tangent += float3(c[k].tx, c[k].ty, c[k].tz) * part[k];
        uv += float2(c[k].u, c[k].v) * part[k];
    }
    const float3 flat = unit_or(cross(p[1] - p[0], p[2] - p[0]), -r.direction);
    const float front = dot(flat, r.direction) < 0 ? 1 : -1;

    float3 base = m.base_metallic.xyz, n = normal, glow = m.emissive_alpha.xyz;
    float roughness = m.rough_coat.x, metallic = m.base_metallic.w;
    if (m.colour_image) base *= picture(o, m.colour_image, uv, blur);
    if (m.surface_image) {
        const float3 s = picture(o, m.surface_image, uv, blur);
        roughness *= s.y;
        metallic *= s.z;
    }
    if (m.normal_image) {
        const float3 q = picture(o, m.normal_image, uv, blur) * 2 - 1;
        n = tangent * (q.x * m.image_use.x) + cross(normal, tangent) * (c[0].side * q.y * m.image_use.x) + normal * q.z;
    }
    if (m.glow_image) glow *= picture(o, m.glow_image, uv, blur);
    n = unit_or(n, flat * front) * front;
    // A bump may lean away from the eye, but light still has to leave the surface.
    const float facing = dot(n, -r.direction);
    if (facing < 0.02f) n = normalize(n - r.direction * (0.02f - facing));

    Surface s;
    s.position = r.origin + r.direction * hit.distance + flat * (front * 0.0004f);
    s.normal = s.coat_normal = n;
    s.tangent = unit_or(tangent - n * dot(tangent, n), float3(0));
    s.view = -r.direction;
    s.diffuse = mediump3(base * (1 - metallic));
    s.f0 = mediump3(mix(float3(0.04f), base, metallic));
    s.roughness = max(roughness, 0.045f);
    s.anisotropy = m.rough_coat.w;
    s.coat = m.rough_coat.y;
    s.coat_roughness = max(m.rough_coat.z, 0.045f);
    s.sheen = mediump3(m.sheen.xyz);
    s.sheen_roughness = m.sheen.w;
    s.subsurface = mediump3(m.subsurface.xyz);
    s.subsurface_strength = m.subsurface.w;
    out.s = s;
    out.glow = glow;
    out.distance = hit.distance;
    out.opacity = m.emissive_alpha.w;
    if (m.image_use.z > 0) out.opacity = m.colour_image && o.pictures[m.colour_image - 1].image.sample(kPictureSampler, uv, level(blur)).w < m.image_use.z ? 0 : 1;
    else if (out.opacity < 1) {
        // Glass and liquid, which is the glossier one. Only the near side shows, as in the game. Glass is fainter than
        // there, so that a small picture still shows what is inside.
        const float through = s.coat > 0 ? out.opacity : out.opacity * 0.45f;
        out.opacity = front > 0 ? mix(through, 0.9f, pow(1 - saturate(dot(n, s.view)), 2.5f)) : 0;
    }
    return true;
}

// Goes on from just behind a surface. What a bottle holds is often less than a millimetre behind its glass.
void step_past(thread ray& r, float distance) {
    r.origin += r.direction * (distance + 0.00002f);
    r.min_distance = 0;
}

// How much sun gets here. Glass lets most of it through.
float sunlit(Object o, float3 from, float3 d) {
    float left = 1;
    ray r(from, d, 0.0005f, 100);
    for (int k = 0; k < 6; ++k) {
        Found f;
        if (!look(o, r, 4, f)) return left;
        left *= 1 - f.opacity;
        if (left < 0.01f) return 0;
        step_past(r, f.distance);
    }
    return left;
}

}  // namespace

kernel void follow_light(uint2 id [[thread_position_in_grid]], constant Shot& shot [[buffer(0)]], primitive_acceleration_structure shape [[buffer(1)]],
                         const device ShotCorner* corners [[buffer(2)]], const device uint* material_of [[buffer(3)]],
                         const device GpuMaterial* materials [[buffer(4)]], const device Picture* pictures [[buffer(5)]],
                         device float4* sums [[buffer(6)]]) {
    const Object o = {shape, corners, material_of, materials, pictures};
    float4 sum = 0;
    for (uint k = shot.first; k < shot.first + shot.count; ++k) {
        uint state = scramble(id.x + shot.size * (id.y + shot.size * k));
        // Spread evenly over the pixel and a little past it, which gives clean, soft edges.
        const float2 in_pixel = (fract(float2(0.75487767f, 0.56984029f) * float(k + 1)) - 0.5f) * 1.3f + 0.5f;
        const float2 at = ((float2(id) + in_pixel) / shot.size * 2 - 1) * float2(1, -1) * shot.forward.w;
        ray r(shot.eye.xyz, normalize(shot.forward.xyz + shot.right.xyz * (shot.right.w + at.x) + shot.up.xyz * (shot.up.w + at.y)), 0.001f, 100);
        float3 light = 0, through = 1;
        bool straight = true;  // Nothing solid was met yet.
        float clear = 1;       // How much of what is behind the Prop shows through its glass.
        int bounces = 0;
        for (int step = 0; step < 16 && bounces < 5; ++step) {
            Found f;
            if (!look(o, r, bounces ? 3 : 0, f)) {
                if (!straight) light += through * surroundings(r.direction);
                break;
            }
            if (straight && f.opacity > 0 && f.opacity < 1) {
                // Seen directly, glass gets the same share of every ray. Leaving that to chance would look grainy.
                const Surface g = f.s;
                const float2 e = environment_response(g.roughness, max(dot(g.normal, g.view), 1e-3f));
                float3 c = float3(g.diffuse) * surroundings(g.normal) + (float3(g.f0) * e.x + e.y) * surroundings(reflect(r.direction, g.normal));
                if (dot(g.normal, shot.to_sun.xyz) > 0) c += shade_light(g, shot.to_sun.xyz, shot.sun.xyz, sunlit(o, g.position, shot.to_sun.xyz));
                const float bright = max(f.opacity, saturate(0.25f * luminance(c) - 0.25f));  // A glint hides what is behind it.
                light += through * bright * min(c, 6.f);
                through *= 1 - bright;
                clear *= 1 - bright;
                step_past(r, f.distance);
                continue;
            }
            if (random(state) >= f.opacity) {
                step_past(r, f.distance);
                continue;
            }
            straight = false;
            const Surface s = f.s;
            light += through * f.glow;
            const float3 sun = around(shot.to_sun.xyz, 1 - random(state) * (1 - cos(shot.to_sun.w)), 6.2831853f * random(state));
            if (dot(s.normal, sun) > 0) {
                const float seen = sunlit(o, s.position, sun);
                // After a bounce, a sharp glint of the sun is only a stray bright dot.
                if (seen > 0) light += min(through * shade_light(s, sun, shot.sun.xyz, seen), bounces ? 4.f : 40.f);
            }

            const float n_v = max(dot(s.normal, s.view), 1e-3f);
            const float coat = (0.04f + 0.96f * fifth_power(1 - n_v)) * s.coat;
            float3 d;
            if (random(state) < coat) {
                d = mirrored(s.normal, r.direction, s.coat_roughness, state);
            } else {
                const float2 e = environment_response(s.roughness, n_v);
                const float3 mirror = float3(s.f0) * e.x + e.y, soft = float3(s.diffuse) * (1 - mirror) + float3(s.sheen) * sheen_response(s.sheen_roughness, n_v);
                const float a = luminance(mirror), chance = a / max(a + luminance(soft), 1e-4f);
                if (random(state) < chance) {
                    d = mirrored(s.normal, r.direction, s.roughness, state);
                    through *= mirror / chance;
                } else {
                    d = scattered(s.normal, state);
                    through *= soft / (1 - chance);
                }
            }
            if (dot(d, s.normal) <= 0) break;
            r = ray(s.position, d, 0.0005f, 100);
            ++bounces;
            if (bounces > 2) {  // Follow only the paths that still matter.
                const float keep = min(max(through.x, max(through.y, through.z)), 0.95f);
                if (random(state) >= keep) break;
                through /= keep;
            }
        }
        sum += float4(min(light, 12.f), straight ? 1 - clear : 1);
    }
    sums[id.y * shot.size + id.x] += sum;
}
