#include "scene/mesh_builder.h"

#include "render/pack.h"

namespace ph {

void MeshBuilder::vertex(float3 p, float3 n, float3 t) {
    scene_.vertices.push_back({p.x, p.y, p.z, pack_direction(n), pack_tangent(t, 1), 0, 0});
}

uint32_t MeshBuilder::with_simpler(const std::function<uint32_t()>& build) {
    uint32_t full = build();
    if (detail_ > 1) {
        int detail = detail_;
        detail_ = std::max(1, detail / 2);
        uint32_t light = build();
        detail_ = detail;
        scene_.meshes[full].simpler = scene_.meshes[full].shadow = light;
        scene_.meshes[light].error = scene_.meshes[full].radius * 0.0027f;  // Switches these stand-ins about nine times their radius away.
    }
    return full;
}
uint32_t MeshBuilder::rounded_box(float3 size, float bevel, int steps) {
    return with_simpler([&] { return rounded_box_once(size, bevel, steps); });
}
uint32_t MeshBuilder::turned(const std::vector<OutlinePoint>& outline, int sides) {
    return with_simpler([&] { return turned_once(outline, sides); });
}
uint32_t MeshBuilder::sphere(float radius, int sides) {
    return with_simpler([&] { return sphere_once(radius, sides); });
}
uint32_t MeshBuilder::sheet(const std::function<float3(float, float)>& shape, int across, int along) {
    return with_simpler([&] { return sheet_once(shape, across, along); });
}

uint32_t MeshBuilder::ground(const Ground& g) {
    const uint32_t v0 = uint32_t(scene_.vertices.size()), i0 = uint32_t(scene_.indices.size());
    std::vector<float3> normals(g.heights.size());
    g.each_triangle([&](const int* c) {
        const float3 a = g.corner(c[0]), n = cross(g.corner(c[1]) - a, g.corner(c[2]) - a);
        for (int k = 0; k < 3; ++k) {
            normals[size_t(c[k])] += n;
            scene_.indices.push_back(uint32_t(c[k]));
        }
    });
    for (size_t i = 0; i < g.heights.size(); ++i) {
        const float3 n = length(normals[i]) > 1e-9f ? normalize(normals[i]) : float3(0, 1, 0);
        vertex(g.corner(int(i)), n, normalize(cross(n, abs(n.z) < 0.9f ? float3(0, 0, 1) : float3(1, 0, 0))));
    }
    return finish(v0, i0);
}

uint32_t MeshBuilder::finish(uint32_t first_vertex, uint32_t first_index) {
    Mesh mesh;
    mesh.gpu = {first_index, uint32_t(scene_.indices.size()) - first_index, first_vertex,
                uint32_t(scene_.vertices.size()) - first_vertex};
    float3 lo(1e9f), hi(-1e9f);
    for (size_t i = first_vertex; i < scene_.vertices.size(); ++i) {
        const GpuVertex& v = scene_.vertices[i];
        lo = min(lo, {v.px, v.py, v.pz});
        hi = max(hi, {v.px, v.py, v.pz});
    }
    mesh.bounds = {lo, hi};
    mesh.centre = (lo + hi) * 0.5f;
    for (size_t i = first_vertex; i < scene_.vertices.size(); ++i) {
        const GpuVertex& v = scene_.vertices[i];
        mesh.radius = max(mesh.radius, length(float3(v.px, v.py, v.pz) - mesh.centre));
    }
    mesh.simpler = mesh.shadow = uint32_t(scene_.meshes.size());
    scene_.meshes.push_back(mesh);
    return uint32_t(scene_.meshes.size() - 1);
}

uint32_t MeshBuilder::rounded_box_once(float3 size, float bevel, int steps) {
    steps *= detail_;
    uint32_t v0 = uint32_t(scene_.vertices.size()), i0 = uint32_t(scene_.indices.size());
    float3 half = size * 0.5f;
    bevel = min(bevel, min(half.x, min(half.y, half.z)) * 0.99f);

    // Positions along one axis: close together over each rounded edge, one span across the flat part.
    auto line = [&](float h) {
        std::vector<float> out;
        for (int i = 0; i <= steps; ++i) out.push_back(-h + bevel * (1 - tan((kPi / 4) * (1 - float(i) / steps))));
        for (int i = steps; i >= 0; --i) out.push_back(-out[size_t(i)]);
        return out;
    };
    const std::vector<float> lines[3] = {line(half.x), line(half.y), line(half.z)};
    const float h[3] = {half.x, half.y, half.z};

    for (int axis = 0; axis < 3; ++axis) {
        int u = (axis + 1) % 3, v = (axis + 2) % 3;
        for (int side = -1; side <= 1; side += 2) {
            uint32_t base = uint32_t(scene_.vertices.size()) - v0;
            uint32_t nu = uint32_t(lines[u].size()), nv = uint32_t(lines[v].size());
            for (uint32_t j = 0; j < nv; ++j)
                for (uint32_t i = 0; i < nu; ++i) {
                    float p[3];
                    p[axis] = side * h[axis];
                    p[u] = lines[u][i];
                    p[v] = lines[v][j];
                    float3 outer(p[0], p[1], p[2]);
                    float3 inner = max(min(outer, half - float3(bevel)), float3(bevel) - half);
                    float3 n = normalize(outer - inner);
                    float t[3] = {0, 0, 0};
                    t[u] = 1;
                    float3 tangent = normalize(float3(t[0], t[1], t[2]) - n * (u == 0 ? n.x : u == 1 ? n.y : n.z));
                    vertex(inner + n * bevel, n, tangent);
                }
            for (uint32_t j = 0; j + 1 < nv; ++j)
                for (uint32_t i = 0; i + 1 < nu; ++i) {
                    uint32_t a = base + j * nu + i, b = a + 1, c = a + nu, d = c + 1;
                    if (side > 0) scene_.indices.insert(scene_.indices.end(), {a, b, d, a, d, c});
                    else scene_.indices.insert(scene_.indices.end(), {a, d, b, a, c, d});
                }
        }
    }
    return finish(v0, i0);
}

uint32_t MeshBuilder::turned_once(const std::vector<OutlinePoint>& outline, int sides) {
    sides *= detail_;
    const int steps = 4 * detail_;
    struct P {
        float2 p, n;
    };
    std::vector<P> path;
    auto direction = [](float2 a, float2 b) {
        float2 d = b - a;
        float l = length(d);
        return l > 1e-6f ? d / l : float2(0, 1);
    };
    auto outward = [](float2 d) { return float2(d.y, -d.x); };
    for (size_t i = 0; i < outline.size(); ++i) {
        float2 here(outline[i].radius, outline[i].height);
        bool first = i == 0, last = i + 1 == outline.size();
        if (first || last) {
            float2 other = first ? float2(outline[1].radius, outline[1].height)
                                 : float2(outline[i - 1].radius, outline[i - 1].height);
            path.push_back({here, outward(first ? direction(here, other) : direction(other, here))});
            continue;
        }
        float2 before(outline[i - 1].radius, outline[i - 1].height);
        float2 after(outline[i + 1].radius, outline[i + 1].height);
        float2 din = direction(before, here), dout = direction(here, after);
        float reach = min(outline[i].round, 0.49f * min(length(here - before), length(after - here)));
        if (reach < 1e-5f) {  // A hard corner: two points with their own directions.
            path.push_back({here, outward(din)});
            path.push_back({here, outward(dout)});
            continue;
        }
        float2 a = here - din * reach, b = here + dout * reach;
        for (int s = 0; s <= steps; ++s) {
            float t = float(s) / steps, k = 1 - t;
            float2 p = a * (k * k) + here * (2 * k * t) + b * (t * t);
            float2 d = (here - a) * (2 * k) + (b - here) * (2 * t);
            path.push_back({p, outward(d / max(length(d), 1e-6f))});
        }
    }

    uint32_t v0 = uint32_t(scene_.vertices.size()), i0 = uint32_t(scene_.indices.size());
    uint32_t ring = uint32_t(sides) + 1;
    for (const P& p : path)
        for (uint32_t s = 0; s < ring; ++s) {
            float a = 2 * kPi * float(s) / float(sides), ca = cos(a), sa = sin(a);
            vertex({p.p.x * ca, p.p.y, p.p.x * sa}, normalize({p.n.x * ca, p.n.y, p.n.x * sa}), {-sa, 0, ca});
        }
    for (uint32_t r = 0; r + 1 < path.size(); ++r)
        for (uint32_t s = 0; s + 1 < ring; ++s) {
            uint32_t a = r * ring + s, b = a + 1, c = a + ring, d = c + 1;
            if (path[r].p.x > 1e-5f) scene_.indices.insert(scene_.indices.end(), {a, d, b});
            if (path[r + 1].p.x > 1e-5f) scene_.indices.insert(scene_.indices.end(), {a, c, d});
        }
    return finish(v0, i0);
}

uint32_t MeshBuilder::sphere_once(float radius, int sides) {
    int rings = sides / 2 * detail_;
    int around = sides * detail_;
    uint32_t v0 = uint32_t(scene_.vertices.size()), i0 = uint32_t(scene_.indices.size());
    for (int r = 0; r <= rings; ++r)
        for (int s = 0; s <= around; ++s) {
            float e = -kPi / 2 + kPi * float(r) / rings, a = 2 * kPi * float(s) / around;
            float3 n(cos(e) * cos(a), sin(e), cos(e) * sin(a));
            vertex(n * radius, n, {-sin(a), 0, cos(a)});
        }
    uint32_t ring = uint32_t(around) + 1;
    for (uint32_t r = 0; r < uint32_t(rings); ++r)
        for (uint32_t s = 0; s < uint32_t(around); ++s) {
            uint32_t a = r * ring + s, b = a + 1, c = a + ring, d = c + 1;
            if (r > 0) scene_.indices.insert(scene_.indices.end(), {a, d, b});
            if (r + 1 < uint32_t(rings)) scene_.indices.insert(scene_.indices.end(), {a, c, d});
        }
    return finish(v0, i0);
}

uint32_t MeshBuilder::sheet_once(const std::function<float3(float, float)>& shape, int across, int along) {
    across *= detail_;
    along *= detail_;
    uint32_t v0 = uint32_t(scene_.vertices.size()), i0 = uint32_t(scene_.indices.size());
    const float e = 1e-3f;
    for (int side = 0; side < 2; ++side) {
        uint32_t base = uint32_t(scene_.vertices.size()) - v0;
        for (int j = 0; j <= along; ++j)
            for (int i = 0; i <= across; ++i) {
                float u = float(i) / across, v = float(j) / along;
                float3 du = shape(u + e, v) - shape(u - e, v), dv = shape(u, v + e) - shape(u, v - e);
                float3 n = normalize(cross(du, dv));
                if (side) n = -n;
                vertex(shape(u, v) + n * 0.006f, n, normalize(du));
            }
        uint32_t w = uint32_t(across) + 1;
        for (uint32_t j = 0; j < uint32_t(along); ++j)
            for (uint32_t i = 0; i < uint32_t(across); ++i) {
                uint32_t a = base + j * w + i, b = a + 1, c = a + w, d = c + 1;
                if (side == 0) scene_.indices.insert(scene_.indices.end(), {a, b, d, a, d, c});
                else scene_.indices.insert(scene_.indices.end(), {a, d, b, a, c, d});
            }
    }
    return finish(v0, i0);
}

}  // namespace ph
