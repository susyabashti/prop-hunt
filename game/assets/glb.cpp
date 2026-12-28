// Reads .glb files. Every number in the file is checked before it is used, so a broken file gives a
// message and never a crash.
#include <algorithm>
#include <cstring>
#include <fstream>
#include <map>

#include "assets/join.h"
#include "assets/model.h"
#include "assets/simplify.h"
#include "core/json.h"
#include "render/cloth.h"
#include "render/pack.h"

namespace ph {
namespace {

constexpr int64_t kMostItems = 4'000'000;  // In one list. Far above any real model.
constexpr size_t kMostParts = 100'000;      // Placed by one file.

uint32_t u32(const uint8_t* p) { return uint32_t(p[0]) | uint32_t(p[1]) << 8 | uint32_t(p[2]) << 16 | uint32_t(p[3]) << 24; }

// Splits a matrix into its parts. Files may store either.
Joint joint_from(const float4x4& m) {
    Joint j;
    j.move = m.c[3].xyz();
    float3 x = m.c[0].xyz(), y = m.c[1].xyz(), z = m.c[2].xyz();
    j.scale = {length(x), length(y), length(z)};
    if (dot(cross(x, y), z) < 0) j.scale.x = -j.scale.x;
    x = x / j.scale.x, y = y / j.scale.y, z = z / j.scale.z;
    const float w2 = 1 + x.x + y.y + z.z, x2 = 1 + x.x - y.y - z.z, y2 = 1 - x.x + y.y - z.z, z2 = 1 - x.x - y.y + z.z;
    const float most = std::max({w2, x2, y2, z2}), s = 0.5f / sqrt(most);
    if (most == w2) j.turn = {(y.z - z.y) * s, (z.x - x.z) * s, (x.y - y.x) * s, w2 * s};
    else if (most == x2) j.turn = {x2 * s, (x.y + y.x) * s, (z.x + x.z) * s, (y.z - z.y) * s};
    else if (most == y2) j.turn = {(x.y + y.x) * s, y2 * s, (y.z + z.y) * s, (z.x - x.z) * s};
    else j.turn = {(z.x + x.z) * s, (y.z + z.y) * s, z2 * s, (x.y - y.x) * s};
    return j;
}

class GlbReader {
public:
    GlbReader(std::span<const uint8_t> file, Model& out) : file_(file), out_(out) {}
    std::string problem;

    bool read() {
        return chunks() && extensions() && nodes() && materials() && meshes() && skins() && clips() && held_view() && kickback() && check_limits();
    }

private:
    bool fail(std::string why) {
        if (problem.empty()) problem = std::move(why);
        return false;
    }
    static std::string quoted(const std::string& name) { return "\"" + name + "\""; }

    bool chunks() {
        if (file_.size() < 20 || std::memcmp(file_.data(), "glTF", 4) != 0) return fail("This is not a .glb file");
        if (u32(&file_[4]) != 2) return fail("Only glTF version 2 is supported");
        if (u32(&file_[8]) > file_.size()) return fail("The file is cut short");
        size_t at = 12;
        std::string_view text;
        while (file_.size() - at >= 8) {
            const size_t length = u32(&file_[at]);
            const uint32_t kind = u32(&file_[at + 4]);
            at += 8;
            if (length > file_.size() - at) return fail("The file is cut short");
            if (kind == 0x4E4F534A && text.empty()) text = {reinterpret_cast<const char*>(&file_[at]), length};
            else if (kind == 0x004E4942 && bytes_.empty()) bytes_ = file_.subspan(at, length);
            at += std::min((length + 3) & ~size_t(3), file_.size() - at);
        }
        std::string error;
        return Json::parse(text, root_, error) || fail(error);
    }

    bool extensions() {
        for (const Json& name : root_["extensionsRequired"].items) {
            static const char* const known[] = {"KHR_mesh_quantization", "KHR_materials_clearcoat", "KHR_materials_sheen", "KHR_materials_anisotropy", "KHR_materials_iridescence",
                                                "KHR_materials_transmission", "KHR_materials_ior", "KHR_materials_volume", "KHR_materials_emissive_strength", "KHR_materials_specular", "EXT_texture_webp"};
            if (std::none_of(std::begin(known), std::end(known), [&](const char* k) { return name.text == k; }))
                return fail("The file needs " + quoted(name.text) + ", which the game does not support");
        }
        return true;
    }

    // --- Lists of numbers ---
    static int width_of(const std::string& type) {
        static const std::pair<const char*, int> widths[] = {{"SCALAR", 1}, {"VEC2", 2}, {"VEC3", 3}, {"VEC4", 4}, {"MAT4", 16}};
        for (auto [name, width] : widths)
            if (type == name) return width;
        return 0;
    }
    static size_t bytes_in(int64_t component) {
        switch (component) {
            case 5120: case 5121: return 1;
            case 5122: case 5123: return 2;
            case 5125: case 5126: return 4;
            default: return 0;
        }
    }
    static float number_at(const uint8_t* p, int64_t component, bool fraction) {
        switch (component) {
            case 5120: return fraction ? max(float(int8_t(*p)) / 127, -1.f) : float(int8_t(*p));
            case 5121: return fraction ? float(*p) / 255 : float(*p);
            case 5122: {
                const float v = float(int16_t(p[0] | p[1] << 8));
                return fraction ? max(v / 32767, -1.f) : v;
            }
            case 5123: return float(p[0] | p[1] << 8) / (fraction ? 65535.f : 1.f);
            case 5125: return float(u32(p));
            default: {
                float v;
                std::memcpy(&v, p, 4);
                return v;
            }
        }
    }

    // Finds `count` rows of `row` bytes inside a buffer view.
    bool rows(const Json& view_index, const Json& offset, int64_t count, size_t row, const uint8_t*& first, size_t& stride) {
        const Json& view = root_["bufferViews"][size_t(view_index.as_index(INT64_MAX))];
        if (!view) return fail("A list points outside the file");
        const int64_t inside = offset ? offset.as_index() : 0, start = view["byteOffset"] ? view["byteOffset"].as_index() : 0, length = view["byteLength"].as_index();
        const int64_t step = view["byteStride"] ? view["byteStride"].as_index() : int64_t(row);
        const int64_t size = int64_t(bytes_.size());
        if (view["buffer"].as_index(0) != 0 || inside < 0 || start < 0 || length < 0 || start > size || length > size - start || step < int64_t(row) || step > size ||
            inside > length || (count > 0 && (count - 1) * step + int64_t(row) > length - inside))
            return fail("A list points outside the file");
        first = bytes_.data() + start + inside;
        stride = size_t(step);
        return true;
    }

    // Reads a whole list. Numbers stored as fractions come out as fractions. `count` below 0 accepts any length.
    bool numbers(const Json& which, int width, int64_t count, std::vector<float>& out) {
        const Json& a = root_["accessors"][size_t(which.as_index(INT64_MAX))];
        const int64_t n = a["count"].as_index(), component = a["componentType"].as_index();
        const size_t bytes = bytes_in(component);
        if (!a || n < 0 || n > kMostItems || !bytes || width_of(a["type"].text) != width) return fail("A list of numbers has the wrong form");
        if (count >= 0 && n != count) return fail("Two lists that belong together have different lengths");
        const bool fraction = a["normalized"].as_bool(false);
        const size_t w = size_t(width), row = bytes * w;
        out.assign(size_t(n) * w, 0.f);
        if (a["bufferView"]) {
            const uint8_t* p;
            size_t stride;
            if (!rows(a["bufferView"], a["byteOffset"], n, row, p, stride)) return false;
            for (size_t i = 0; i < size_t(n); ++i)
                for (size_t k = 0; k < w; ++k) out[i * w + k] = number_at(p + i * stride + k * bytes, component, fraction);
        }
        if (const Json& sparse = a["sparse"]) {  // Only the numbers that differ are stored.
            const int64_t changed = sparse["count"].as_index(), kind = sparse["indices"]["componentType"].as_index();
            if (changed < 0 || changed > n || (kind != 5121 && kind != 5123 && kind != 5125)) return fail("A list of numbers has the wrong form");
            const uint8_t *at, *p;
            size_t at_stride, stride;
            if (!rows(sparse["indices"]["bufferView"], sparse["indices"]["byteOffset"], changed, bytes_in(kind), at, at_stride) ||
                !rows(sparse["values"]["bufferView"], sparse["values"]["byteOffset"], changed, row, p, stride))
                return false;
            for (size_t i = 0; i < size_t(changed); ++i) {
                const uint8_t* q = at + i * at_stride;
                const size_t place = kind == 5121 ? *q : kind == 5123 ? size_t(q[0] | q[1] << 8) : u32(q);
                if (place >= size_t(n)) return fail("A list of numbers has the wrong form");
                for (size_t k = 0; k < w; ++k) out[place * w + k] = number_at(p + i * stride + k * bytes, component, fraction);
            }
        }
        for (float v : out)
            if (!std::isfinite(v)) return fail("The file holds a number that is not finite");
        return true;
    }

    bool triangle_corners(const Json& which, size_t vertices, std::vector<uint32_t>& out) {
        if (!which) {
            for (size_t i = 0; i < vertices; ++i) out.push_back(uint32_t(i));
        } else {
            const Json& a = root_["accessors"][size_t(which.as_index(INT64_MAX))];
            const int64_t n = a["count"].as_index(), kind = a["componentType"].as_index();
            if (!a || n < 0 || n > 3 * kMostItems || (kind != 5121 && kind != 5123 && kind != 5125) || a["type"].text != "SCALAR" || a["sparse"]) return fail("A list of triangles has the wrong form");
            const uint8_t* p;
            size_t stride;
            if (!rows(a["bufferView"], a["byteOffset"], n, bytes_in(kind), p, stride)) return false;
            out.reserve(size_t(n));
            for (size_t i = 0; i < size_t(n); ++i, p += stride) out.push_back(kind == 5121 ? *p : kind == 5123 ? uint32_t(p[0] | p[1] << 8) : u32(p));
        }
        if (out.empty() || out.size() % 3) return fail("A mesh has part of a triangle, or none at all");
        for (uint32_t i : out)
            if (i >= vertices) return fail("A triangle uses a corner that does not exist");
        return true;
    }

    // --- Nodes ---
    template <int N>
    bool fixed(const Json& list, float (&out)[N]) {
        if (!list) return true;
        if (list.size() != N) return fail("A node has the wrong number of values");
        for (int i = 0; i < N; ++i) {
            out[i] = list[size_t(i)].as_float(NAN);
            if (!std::isfinite(out[i])) return fail("A node has a value that is not a number");
        }
        return true;
    }

    bool nodes() {
        const std::vector<Json>& list = root_["nodes"].items;
        if (list.size() > 4096) return fail("The model has too many nodes");
        std::vector<int> parent(list.size(), -1);
        for (size_t i = 0; i < list.size(); ++i)
            for (const Json& child : list[i]["children"].items) {
                const int64_t c = child.as_index();
                if (c < 0 || c >= int64_t(list.size()) || parent[size_t(c)] >= 0) return fail("The nodes do not form a tree");
                parent[size_t(c)] = int(i);
            }
        // Put parents first, so one pass can place them all.
        std::vector<size_t> order;
        for (size_t i = 0; i < list.size(); ++i)
            if (parent[i] < 0) order.push_back(i);
        for (size_t k = 0; k < order.size(); ++k)
            for (const Json& child : list[order[k]]["children"].items) order.push_back(size_t(child.as_index()));
        if (order.size() != list.size()) return fail("The nodes do not form a tree");
        place_.assign(list.size(), 0);
        for (size_t k = 0; k < order.size(); ++k) place_[order[k]] = int(k);
        for (size_t i : order) {
            const Json& j = list[i];
            Node n;
            n.name = j["name"].text;
            n.parent = parent[i] < 0 ? -1 : place_[size_t(parent[i])];
            if (j["matrix"]) {
                float m[16];
                if (!fixed(j["matrix"], m)) return false;
                float4x4 matrix;
                for (int c = 0; c < 4; ++c) matrix.c[c] = {m[c * 4], m[c * 4 + 1], m[c * 4 + 2], m[c * 4 + 3]};
                n.rest = joint_from(matrix);
            } else {
                float move[3] = {}, turn[4] = {0, 0, 0, 1}, scale[3] = {1, 1, 1};
                if (!fixed(j["translation"], move) || !fixed(j["rotation"], turn) || !fixed(j["scale"], scale)) return false;
                n.rest = {{move[0], move[1], move[2]}, {turn[0], turn[1], turn[2], turn[3]}, {scale[0], scale[1], scale[2]}};
                const float l = sqrt(dot(n.rest.turn, n.rest.turn));
                if (!(l > 1e-6f)) return fail("Node " + quoted(n.name) + " has a rotation of zero length");
                n.rest.turn = n.rest.turn / l;
            }
            const float3 s = n.rest.scale;
            if (!(s.x * s.y * s.z > 0)) return fail("Node " + quoted(n.name) + " is mirrored or has no size. Apply its scale before exporting");
            out_.nodes.push_back(n);
        }
        return true;
    }
    // Turns a node number from the file into its place in the model.
    int node_at(const Json& which) const {
        const int64_t i = which.as_index();
        return i >= 0 && i < int64_t(place_.size()) ? place_[size_t(i)] : -1;
    }

    // --- Materials ---
    // Gives one more than the image's place in the model, or 0 when the surface has none.
    bool image(const Json& use, bool colour, uint32_t& out) {
        out = 0;
        if (!use) return true;
        if (use["texCoord"].as_index(0) != 0) return fail("A material uses a second set of texture coordinates");
        const Json& texture = root_["textures"][size_t(use["index"].as_index(INT64_MAX))];
        const Json& webp = texture["extensions"]["EXT_texture_webp"]["source"];
        const int64_t which = webp ? webp.as_index() : texture["source"].as_index();
        const Json& j = root_["images"][size_t(which < 0 ? INT64_MAX : which)];
        if (!j) return fail("A material uses an image that does not exist");
        if (!j["bufferView"]) return fail("Image " + quoted(j["name"].text) + " is not inside the file");
        for (size_t i = 0; i < used_images_.size(); ++i)
            if (used_images_[i] == which) {
                if (out_.images[i].colour != colour) return fail("Image " + quoted(j["name"].text) + " is used both for colour and for something else");
                out = uint32_t(i + 1);
                return true;
            }
        const Json& view = root_["bufferViews"][size_t(j["bufferView"].as_index(INT64_MAX))];
        const uint8_t* p;
        size_t stride;
        const int64_t length = view["byteLength"].as_index();
        if (length <= 0 || !rows(j["bufferView"], Json(), 1, size_t(length), p, stride)) return fail("Image " + quoted(j["name"].text) + " points outside the file");
        used_images_.push_back(which);
        out_.images.push_back({j["name"].text, {p, p + length}, colour});
        out = uint32_t(out_.images.size());
        return true;
    }
    static float3 colour(const Json& list, float3 otherwise) {
        return list.size() < 3 ? otherwise : float3(list[size_t(0)].as_float(0), list[1].as_float(0), list[2].as_float(0));
    }

    bool materials() {
        for (const Json& j : root_["materials"].items) {
            const Json &pbr = j["pbrMetallicRoughness"], &more = j["extensions"], &extras = j["extras"];
            const Json &coat = more["KHR_materials_clearcoat"], &sheen = more["KHR_materials_sheen"], &skin = extras["subsurface"];
            ModelMaterial m;
            m.name = j["name"].text;
            GpuMaterial& g = m.values;
            g.base_metallic = float4(colour(pbr["baseColorFactor"], float3(1.f)), pbr["metallicFactor"].as_float(1));
            // An extension that is there but leaves its amount out means none of it.
            g.rough_coat = {pbr["roughnessFactor"].as_float(1), coat["clearcoatFactor"].as_float(0), coat["clearcoatRoughnessFactor"].as_float(0),
                            more["KHR_materials_anisotropy"]["anisotropyStrength"].as_float(0)};
            g.sheen = float4(colour(sheen["sheenColorFactor"], float3(0.f)), sheen["sheenRoughnessFactor"].as_float(sheen ? 0.f : 0.5f));
            // Light spreads about this far in real skin, so that much counts as full strength.
            g.subsurface = float4(colour(skin["color"], float3(0.f)), saturate(skin["radius_mm"].as_float(0) / 7.5f));
            float opacity = pbr["baseColorFactor"][3].as_float(1);
            const float through = more["KHR_materials_transmission"]["transmissionFactor"].as_float(0);
            m.glass = through > 0 || j["alphaMode"].text == "BLEND";
            m.cutout = j["alphaMode"].text == "MASK";
            m.two_sided = j["doubleSided"].as_bool(false);
            opacity *= mix(1.f, 0.3f, saturate(through));
            g.emissive_alpha = float4(colour(j["emissiveFactor"], float3(0.f)) * more["KHR_materials_emissive_strength"]["emissiveStrength"].as_float(1), opacity);
            g.second_wet = {0, 0, 0, saturate(extras["wetness"].as_float(0))};
            const Json &surface = pbr["metallicRoughnessTexture"], &occlusion = j["occlusionTexture"];
            const bool shares = occlusion && occlusion["index"].as_index() == surface["index"].as_index();
            g.image_use = {j["normalTexture"]["scale"].as_float(1), shares ? occlusion["strength"].as_float(1) : 0.f, m.cutout ? j["alphaCutoff"].as_float(0.5f) : 0.f, 0};
            g.pattern.w = m.cutout && !m.two_sided ? 1.f : 0.f;
            if (occlusion && !shares) return fail("Material " + quoted(m.name) + " keeps occlusion apart from roughness and metalness. Put all three in one image");
            if (!image(pbr["baseColorTexture"], true, g.colour_image) || !image(surface, false, g.surface_image) || !image(j["normalTexture"], false, g.normal_image) ||
                !image(j["emissiveTexture"], true, g.glow_image))
                return false;
            out_.materials.push_back(std::move(m));
        }
        return true;
    }

    // --- Shapes ---
    bool meshes() {
        const std::vector<Json>& list = root_["nodes"].items;
        for (size_t i = 0; i < list.size(); ++i) {
            if (!list[i]["mesh"]) continue;
            const Json& mesh = root_["meshes"][size_t(list[i]["mesh"].as_index(INT64_MAX))];
            if (!mesh) return fail("A node uses a mesh that does not exist");
            const int node = place_[i];
            if (out_.nodes[size_t(node)].name == "collision" || mesh["name"].text == "collision") {
                if (!collision(mesh)) return false;
                continue;
            }
            const int64_t skin = list[i]["skin"] ? list[i]["skin"].as_index(INT64_MAX) : -1;
            if (skin >= int64_t(root_["skins"].size())) return fail("Mesh " + quoted(mesh["name"].text) + " uses a skeleton that does not exist");
            const auto& primitives = mesh["primitives"].items;
            // A mesh used by several nodes is stored once.
            const auto [before, fresh] = shapes_.try_emplace({list[i]["mesh"].as_index(), skin}, out_.parts.size());
            for (size_t p = 0; p < primitives.size(); ++p) {
                if (primitives[p]["targets"].size() != primitives[0]["targets"].size()) return fail("The parts of mesh " + quoted(mesh["name"].text) + " have different expressions");
                if (fresh) {
                    if (!part(mesh, primitives[p], node, int(skin))) return false;
                } else {
                    ModelPart again = out_.parts[before->second + p];
                    again.node = node;
                    out_.nodes[size_t(node)].expressions = int(again.expressions.size());
                    out_.parts.push_back(std::move(again));
                }
                if (out_.parts.size() > kMostParts) return fail("The file places too many shapes");
            }
        }
        return true;
    }

    bool collision(const Json& mesh) {
        for (const Json& p : mesh["primitives"].items) {
            std::vector<float> position;
            if (!numbers(p["attributes"]["POSITION"], 3, -1, position)) return false;
            for (size_t i = 0; i + 2 < position.size(); i += 3) out_.collision.push_back({position[i], position[i + 1], position[i + 2]});
        }
        return true;
    }

    bool part(const Json& mesh, const Json& p, int node, int skin) {
        const std::string name = quoted(mesh["name"].text);
        if (p["mode"] && p["mode"].as_index() != 4) return fail("Mesh " + name + " is not made of triangles");
        const Json& attributes = p["attributes"];
        std::vector<float> position, normal, uv, tangent, joints, weights, zone, slack;
        if (!numbers(attributes["POSITION"], 3, -1, position)) return false;
        const int64_t count = int64_t(position.size() / 3);
        std::vector<uint32_t> corners;
        if (!triangle_corners(p["indices"], size_t(count), corners)) return false;
        if (attributes["NORMAL"]) {
            if (!numbers(attributes["NORMAL"], 3, count, normal)) return false;
        } else {
            normal = smooth_normals(position, corners);
        }
        if (attributes["TEXCOORD_0"] && !numbers(attributes["TEXCOORD_0"], 2, count, uv)) return false;
        if (attributes["TANGENT"] && !numbers(attributes["TANGENT"], 4, count, tangent)) return false;
        if (attributes["_ZONE"] && !numbers(attributes["_ZONE"], 4, count, zone)) return false;
        if (attributes["_SLACK"] && !numbers(attributes["_SLACK"], 1, count, slack)) return false;
        if (attributes["JOINTS_1"]) return fail("Mesh " + name + " has more than 4 bones pulling on one vertex");
        if (attributes["JOINTS_0"] && attributes["WEIGHTS_0"]) {
            if (!numbers(attributes["JOINTS_0"], 4, count, joints) || !numbers(attributes["WEIGHTS_0"], 4, count, weights)) return false;
        } else {
            skin = -1;
        }

        std::vector<uint32_t> from;
        std::vector<float4> along;
        if (tangent.empty()) along = tangents(position, normal, uv, corners, from);
        else
            for (size_t i = 0; i < tangent.size(); i += 4) along.push_back({tangent[i], tangent[i + 1], tangent[i + 2], tangent[i + 3]});
        add_copies(position, 3, from), add_copies(normal, 3, from), add_copies(uv, 2, from), add_copies(joints, 4, from), add_copies(weights, 4, from), add_copies(zone, 4, from), add_copies(slack, 1, from);
        const size_t n = position.size() / 3;

        ModelPart out;
        out.name = mesh["name"].text;
        out.node = node;
        out.skin = skin;
        out.material = p["material"] ? int(std::min<int64_t>(p["material"].as_index(INT32_MAX), INT32_MAX)) : -1;
        if (out.material >= int(out_.materials.size())) return fail("Mesh " + name + " uses a material that does not exist");
        out.mesh = {uint32_t(out_.indices.size()), uint32_t(corners.size()), uint32_t(out_.vertices.size()), uint32_t(n)};
        out.bounds = {float3(1e9f), float3(-1e9f)};
        auto three = [](const std::vector<float>& v, size_t i) { return float3(v[i * 3], v[i * 3 + 1], v[i * 3 + 2]); };
        for (size_t i = 0; i < n; ++i) {
            const float3 at = three(position, i);
            out.bounds = {min(out.bounds.lo, at), max(out.bounds.hi, at)};
            out_.vertices.push_back({at.x, at.y, at.z, pack_direction(three(normal, i)), pack_tangent(along[i].xyz(), along[i].w), uv.empty() ? 0 : uv[i * 2], uv.empty() ? 0 : uv[i * 2 + 1]});
        }
        out_.indices.insert(out_.indices.end(), corners.begin(), corners.end());
        out.cloth = !slack.empty();
        float loosest = 0;
        for (size_t i = 0; i < slack.size(); ++i) {
            uint32_t& packed = out_.vertices[out.mesh.base_vertex + i].tangent;
            packed = pack_slack(packed, slack[i]);
            loosest = max(loosest, std::fabs(slack[i]));
        }
        out.bounds = {out.bounds.lo - float3(loosest * PH_CLOTH_MOST), out.bounds.hi + float3(loosest * PH_CLOTH_MOST)};
        if (!zone.empty()) {
            out_.zones.resize(out.mesh.base_vertex, 0);  // Parts before this one may have none.
            for (size_t i = 0; i < n; ++i) out_.zones.push_back(uint8_t(clamp(zone[i * 4], 0, 255)));
        }
        if (skin >= 0 && !influences(name, joints, weights, size_t(skin), out)) return false;
        return expressions(mesh, p, count, from, out) && (out_.parts.push_back(std::move(out)), true);
    }

    bool influences(const std::string& name, const std::vector<float>& joints, const std::vector<float>& weights, size_t skin, ModelPart& part) {
        const size_t bones = root_["skins"][skin]["joints"].size(), n = joints.size() / 4;
        out_.influences.resize(part.mesh.base_vertex, GpuInfluence{});  // Parts before this one may have no bones.
        for (size_t i = 0; i < n; ++i) {
            float sum = 0;
            for (size_t k = 0; k < 4; ++k) {
                const float w = weights[i * 4 + k];
                if (w < 0) return fail("Mesh " + name + " has a negative bone weight");
                if (w > 0 && !(joints[i * 4 + k] < float(bones))) return fail("Mesh " + name + " uses a bone that does not exist");
                sum += w;
            }
            if (!(sum > 1e-6f)) return fail("Mesh " + name + " has a vertex that no bone holds");
            // Rounding must leave a total of exactly 255, or the vertex would shrink. The strongest bone takes the difference.
            int whole[4], total = 0, strongest = 0;
            for (int k = 0; k < 4; ++k) {
                whole[k] = int(std::lround(weights[i * 4 + size_t(k)] / sum * 255));
                total += whole[k];
                if (whole[k] > whole[strongest]) strongest = k;
            }
            whole[strongest] += 255 - total;
            GpuInfluence v = {};
            for (int k = 0; k < 4; ++k) {
                if (!whole[k]) continue;
                v.bones |= uint32_t(joints[i * 4 + size_t(k)]) << (8 * k);
                v.weights |= uint32_t(whole[k]) << (8 * k);
            }
            out_.influences.push_back(v);
        }
        return true;
    }

    bool expressions(const Json& mesh, const Json& p, int64_t count, const std::vector<uint32_t>& from, ModelPart& part) {
        const std::vector<Json>& targets = p["targets"].items;
        if (targets.empty()) return true;
        const std::string name = quoted(mesh["name"].text);
        if (targets.size() > size_t(kMaxExpressions)) return fail("Mesh " + name + " has " + std::to_string(targets.size()) + " expressions. The limit is " + std::to_string(kMaxExpressions));
        const Json& names = mesh["extras"]["targetNames"];
        std::vector<std::vector<float>> moves(targets.size()), turns(targets.size());
        float most_move = 0, most_turn = 0;
        for (size_t t = 0; t < targets.size(); ++t) {
            part.expressions.push_back(names[t].text.empty() ? "expression-" + std::to_string(t + 1) : names[t].text);
            if (targets[t]["POSITION"] && !numbers(targets[t]["POSITION"], 3, count, moves[t])) return false;
            if (targets[t]["NORMAL"] && !numbers(targets[t]["NORMAL"], 3, count, turns[t])) return false;
            add_copies(moves[t], 3, from), add_copies(turns[t], 3, from);
            for (float v : moves[t]) most_move = max(most_move, std::fabs(v));
            for (float v : turns[t]) most_turn = max(most_turn, std::fabs(v));
        }
        part.first_morph = uint32_t(out_.morphs.size());
        part.morph_move = most_move;
        part.morph_turn = most_turn;
        auto fraction = [](const std::vector<float>& v, size_t i, float most) { return v.empty() || most == 0 ? int16_t(0) : int16_t(std::lround(v[i] / most * 32767)); };
        for (size_t t = 0; t < targets.size(); ++t)
            for (size_t i = 0; i < part.mesh.vertex_count; ++i)
                out_.morphs.push_back({fraction(moves[t], i * 3, most_move), fraction(moves[t], i * 3 + 1, most_move), fraction(moves[t], i * 3 + 2, most_move),
                                       fraction(turns[t], i * 3, most_turn), fraction(turns[t], i * 3 + 1, most_turn), fraction(turns[t], i * 3 + 2, most_turn)});
        out_.nodes[size_t(part.node)].expressions = int(targets.size());
        return true;
    }

    static std::vector<float> smooth_normals(const std::vector<float>& p, const std::vector<uint32_t>& corners) {
        std::vector<float> out(p.size(), 0.f);
        auto at = [&](uint32_t i) { return float3(p[i * 3], p[i * 3 + 1], p[i * 3 + 2]); };
        for (size_t i = 0; i < corners.size(); i += 3) {
            const float3 face = cross(at(corners[i + 1]) - at(corners[i]), at(corners[i + 2]) - at(corners[i]));
            for (size_t k = 0; k < 3; ++k) {
                float* n = &out[corners[i + k] * 3];
                n[0] += face.x, n[1] += face.y, n[2] += face.z;
            }
        }
        return out;
    }

    // Works out which way the picture runs across the surface at each vertex, in the way that baking tools
    // agree on (MikkTSpace): each triangle counts by its angle at the vertex, and a vertex where the picture
    // is mirrored becomes two. `from` gets one entry for each vertex added, saying which it copies.
    static std::vector<float4> tangents(const std::vector<float>& p, const std::vector<float>& n, const std::vector<float>& uv, std::vector<uint32_t>& corners, std::vector<uint32_t>& from) {
        const size_t count = p.size() / 3;
        std::vector<float3> sum(2 * count, float3(0.f));  // One for each side a picture can be on.
        std::vector<uint8_t> used(2 * count, 0), side(corners.size() / 3, 2);
        auto at = [&](uint32_t i) { return float3(p[i * 3], p[i * 3 + 1], p[i * 3 + 2]); };
        auto normal = [&](uint32_t i) { return normalize(float3(n[i * 3], n[i * 3 + 1], n[i * 3 + 2])); };
        auto flat = [&](float3 v, uint32_t i) { return normalize(v - normal(i) * dot(v, normal(i))); };
        // Exporters split vertices more than they need to. Those that match in every way act as one.
        const std::vector<uint32_t> same = matching(p, n, uv);
        if (!uv.empty())
            for (size_t f = 0; f < side.size(); ++f) {
                const uint32_t a = corners[f * 3], b = corners[f * 3 + 1], c = corners[f * 3 + 2];
                const float bu = uv[b * 2] - uv[a * 2], bv = uv[b * 2 + 1] - uv[a * 2 + 1], cu = uv[c * 2] - uv[a * 2], cv = uv[c * 2 + 1] - uv[a * 2 + 1];
                const float area = bu * cv - cu * bv;
                if (!(std::fabs(area) > 1e-20f)) continue;
                const float3 along = ((at(b) - at(a)) * cv - (at(c) - at(a)) * bv) * (area > 0 ? 1.f : -1.f);
                side[f] = area > 0;  // Pictures count downwards, so this way round is mirrored.
                for (size_t k = 0; k < 3; ++k) {
                    const uint32_t v = corners[f * 3 + k];
                    const float3 e1 = flat(at(corners[f * 3 + (k + 1) % 3]) - at(v), v), e2 = flat(at(corners[f * 3 + (k + 2) % 3]) - at(v), v);
                    sum[2 * same[v] + side[f]] += flat(along, v) * acos(clamp(dot(e1, e2), -1, 1));
                }
            }
        for (size_t f = 0; f < side.size(); ++f)
            if (side[f] < 2)
                for (size_t k = 0; k < 3; ++k) used[2 * corners[f * 3 + k] + side[f]] = 1;
        std::vector<float4> out(count);
        std::vector<uint32_t> second(count, 0);
        for (uint32_t v = 0; v < count; ++v) {
            const bool mirrored = used[2 * v + 1] && !used[2 * v];
            auto direction = [&](bool m) {
                float3 t = sum[2 * same[v] + m];
                if (!(length(t) > 1e-6f)) t = cross(normal(v), abs(normal(v).y) < 0.9f ? float3(0, 1, 0) : float3(1, 0, 0));
                return float4(normalize(t), m ? -1.f : 1.f);
            };
            out[v] = direction(mirrored);
            if (used[2 * v] && used[2 * v + 1]) {
                second[v] = uint32_t(count + from.size());
                from.push_back(v);
            }
        }
        for (uint32_t v : from) {
            const float3 t = sum[2 * same[v] + 1];
            out.push_back(float4(length(t) > 1e-6f ? normalize(t) : out[v].xyz(), -1));
        }
        for (size_t f = 0; f < side.size(); ++f)
            if (side[f] == 1)
                for (size_t k = 0; k < 3; ++k)
                    if (second[corners[f * 3 + k]]) corners[f * 3 + k] = second[corners[f * 3 + k]];
        return out;
    }

    // For each vertex, the first one with the same position, normal and place in the picture.
    static std::vector<uint32_t> matching(const std::vector<float>& p, const std::vector<float>& n, const std::vector<float>& uv) {
        std::vector<uint32_t> order(p.size() / 3), out(order.size());
        for (uint32_t i = 0; i < order.size(); ++i) order[i] = i;
        auto compare = [&](uint32_t a, uint32_t b) {
            for (const auto& [v, w] : {std::pair(&p, 3u), std::pair(&n, 3u), std::pair(&uv, 2u)})
                for (uint32_t k = 0; k < w && !v->empty(); ++k)
                    if ((*v)[a * w + k] != (*v)[b * w + k]) return (*v)[a * w + k] < (*v)[b * w + k] ? -1 : 1;
            return 0;
        };
        std::sort(order.begin(), order.end(), [&](uint32_t a, uint32_t b) {
            const int c = compare(a, b);
            return c ? c < 0 : a < b;
        });
        for (size_t i = 0; i < order.size(); ++i) out[order[i]] = i > 0 && compare(order[i - 1], order[i]) == 0 ? out[order[i - 1]] : order[i];
        return out;
    }

    // Repeats the values of the vertices listed in `from` at the end.
    static void add_copies(std::vector<float>& v, size_t width, const std::vector<uint32_t>& from) {
        if (v.empty()) return;
        v.reserve(v.size() + from.size() * width);
        for (uint32_t i : from)
            for (size_t k = 0; k < width; ++k) v.push_back(v[i * width + k]);
    }

    // --- Skeletons ---
    bool skins() {
        for (const Json& j : root_["skins"].items) {
            ModelSkin s;
            s.name = j["name"].text;
            for (const Json& bone : j["joints"].items) {
                s.bones.push_back(node_at(bone));
                if (s.bones.back() < 0) return fail("Skeleton " + quoted(s.name) + " uses a bone that does not exist");
            }
            if (s.bones.size() > size_t(kMaxBones)) return fail("Skeleton " + quoted(s.name) + " has " + std::to_string(s.bones.size()) + " bones. The limit is " + std::to_string(kMaxBones));
            s.to_bone.resize(s.bones.size());
            if (j["inverseBindMatrices"]) {
                std::vector<float> m;
                if (!numbers(j["inverseBindMatrices"], 16, int64_t(s.bones.size()), m)) return false;
                for (size_t i = 0; i < s.bones.size(); ++i)
                    for (size_t c = 0; c < 4; ++c) s.to_bone[i].c[c] = {m[i * 16 + c * 4], m[i * 16 + c * 4 + 1], m[i * 16 + c * 4 + 2], m[i * 16 + c * 4 + 3]};
            }
            out_.skins.push_back(std::move(s));
        }
        // How far each part reaches from each of its bones, so the game can tell where it is in any pose.
        for (ModelPart& part : out_.parts) {
            if (part.skin < 0) continue;
            const ModelSkin& s = out_.skins[size_t(part.skin)];
            std::vector<Aabb> boxes(s.bones.size(), {float3(1e9f), float3(-1e9f)});
            for (uint32_t i = 0; i < part.mesh.vertex_count; ++i) {
                const GpuVertex& v = out_.vertices[part.mesh.base_vertex + i];
                const GpuInfluence& f = out_.influences[part.mesh.base_vertex + i];
                for (int k = 0; k < 4; ++k) {
                    if (!(f.weights >> (8 * k) & 255)) continue;
                    const size_t bone = f.bones >> (8 * k) & 255;
                    const float3 at = (s.to_bone[bone] * float4(v.px, v.py, v.pz, 1)).xyz();
                    boxes[bone] = {min(boxes[bone].lo, at), max(boxes[bone].hi, at)};
                }
            }
            for (size_t b = 0; b < boxes.size(); ++b)
                if (boxes[b].lo.x <= boxes[b].hi.x) part.around_bones.push_back({int(b), boxes[b]});
        }
        return true;
    }

    // --- Animations ---
    bool clips() {
        for (const Json& j : root_["animations"].items) {
            Clip clip;
            clip.name = j["name"].text;
            const std::string name = quoted(clip.name);
            for (const Json& channel : j["channels"].items) {
                const Json& sampler = j["samplers"][size_t(channel["sampler"].as_index(INT64_MAX))];
                if (!sampler) return fail("Animation " + name + " has a channel without keys");
                if (!channel["target"]["node"]) continue;  // Allowed by the format, and means nothing to move.
                Track t;
                t.node = node_at(channel["target"]["node"]);
                if (t.node < 0) return fail("Animation " + name + " moves a node that does not exist");
                const std::string &path = channel["target"]["path"].text, &between = sampler["interpolation"].text;
                if (path == "translation") t.part = Track::Part::kMove;
                else if (path == "rotation") t.part = Track::Part::kTurn, t.width = 4;
                else if (path == "scale") t.part = Track::Part::kScale;
                else if (path == "weights") t.part = Track::Part::kExpressions, t.width = out_.nodes[size_t(t.node)].expressions;
                else return fail("Animation " + name + " changes something unknown, " + quoted(path));
                if (t.width == 0) return fail("Animation " + name + " moves expressions on a mesh that has none");
                t.between = between == "STEP" ? Track::Between::kStep : between == "CUBICSPLINE" ? Track::Between::kCurve : Track::Between::kLinear;
                if (!numbers(sampler["input"], 1, -1, t.times)) return false;
                if (t.times.empty()) return fail("Animation " + name + " has a channel without keys");
                for (size_t i = 0; i < t.times.size(); ++i)
                    if (t.times[i] < 0 || (i > 0 && !(t.times[i] > t.times[i - 1]))) return fail("Animation " + name + " has keys that are not in order of time");
                // Expressions are stored as one long list of single numbers. The rest come in threes or fours.
                const bool single = t.part == Track::Part::kExpressions;
                const int64_t keys = int64_t(t.times.size()) * (t.between == Track::Between::kCurve ? 3 : 1);
                if (!numbers(sampler["output"], single ? 1 : t.width, single ? keys * t.width : keys, t.values)) return false;
                clip.length = max(clip.length, t.times.back());
                clip.tracks.push_back(std::move(t));
            }
            const Json& extras = j["extras"];
            const float length = extras["length"].as_float(clip.length);
            if (length > 0 && length <= 600) clip.length = length;
            for (const Json& e : extras["events"].items) clip.events.push_back({clamp(e["time"].as_float(0), 0, clip.length), e["name"].text});
            std::stable_sort(clip.events.begin(), clip.events.end(), [](const ClipEvent& a, const ClipEvent& b) { return a.time < b.time; });
            for (const Json& f : extras["faces"].items) clip.faces.push_back({f["name"].text, clamp(f["start"].as_float(0), 0, clip.length), clamp(f["end"].as_float(0), 0, clip.length)});
            out_.clips.push_back(std::move(clip));
        }
        return true;
    }

    bool held_view() {
        const Json& fov = root_["scenes"][size_t(root_["scene"].as_index(0))]["extras"]["fov"];
        if (!fov) return true;
        out_.held_view = fov.as_float(0);
        return (out_.held_view >= 10 && out_.held_view <= 120) || fail("The scene's fov must be from 10 to 120 degrees");
    }

    bool kickback() {
        const Json& file = root_["scenes"][size_t(root_["scene"].as_index(0))]["extras"]["recoil"];
        if (!file) return true;
        Kickback& k = out_.kickback;
        const Json& about = file["about"];
        k.about = {about[0].as_float(0), about[1].as_float(0), about[2].as_float(0)};
        bool fine = length(k.about) < 2;
        const auto spring = [&](const char* name, Kickback::Spring& s, float unit) {
            const Json& from = file[name];
            s = {from[0].as_float(0) * unit, from[1].as_float(0), from[2].as_float(0)};
            // Anything stiffer would fly apart in the steps it is moved on in.
            fine = fine && abs(s.push) <= 100 && s.stiff > 0 && s.stiff <= 40000 && s.damping > 0 && s.damping <= 400;
        };
        spring("back", k.back, 1), spring("up", k.up, kPi / 180), spring("side", k.side, kPi / 180), spring("roll", k.roll, kPi / 180);
        k.loose = clamp(file["loose"].as_float(0), 0, 1), k.braced = clamp(file["braced"].as_float(1), 0, 1);
        for (const Json& knock : file["knocks"].items) k.knocks.push_back({max(knock[0].as_float(0), 0), knock[1].as_float(0), knock[2].as_float(0)});
        std::stable_sort(k.knocks.begin(), k.knocks.end(), [](const Kickback::Knock& a, const Kickback::Knock& b) { return a.after < b.after; });
        return fine || fail("The scene's recoil has numbers that no weapon can have");
    }

    bool check_limits() {
        if (out_.parts.empty() && out_.clips.empty()) return fail("The file has no shapes to draw");  // A file with only movements is fine.
        if (!out_.influences.empty()) out_.influences.resize(out_.vertices.size(), GpuInfluence{});
        return true;
    }

    std::span<const uint8_t> file_, bytes_;
    Model& out_;
    Json root_;
    std::vector<int> place_;  // Where each of the file's nodes ended up in the model.
    std::vector<int64_t> used_images_;
    std::map<std::pair<int64_t, int64_t>, size_t> shapes_;  // The first part made from each mesh and skeleton.
};

}  // namespace

int Model::find_node(std::string_view name) const {
    for (size_t i = 0; i < nodes.size(); ++i)
        if (nodes[i].name == name) return int(i);
    return -1;
}
const Clip* Model::find_clip(std::string_view name) const {
    for (const Clip& c : clips)
        if (c.name == name) return &c;
    return nullptr;
}

bool load_glb(std::span<const uint8_t> file, Model& out, std::string& error) {
    out = Model();
    GlbReader reader(file, out);
    if (reader.read()) return true;
    error = reader.problem;
    out = Model();
    return false;
}

std::shared_ptr<const Model> load_model(const std::string& path, std::string& error, const std::function<bool(const Model& whole, const ModelPart& part)>& keeps) {
    std::ifstream in(path, std::ios::binary | std::ios::ate);
    const std::streamoff size = in ? std::streamoff(in.tellg()) : -1;
    if (size < 0 || size > std::streamoff(256) << 20) {
        error = "Could not open " + path;
        return nullptr;
    }
    std::vector<uint8_t> file(static_cast<size_t>(size));
    in.seekg(0);
    in.read(reinterpret_cast<char*>(file.data()), size);
    auto model = std::make_shared<Model>();
    if (in.gcount() == size && load_glb(file, *model, error)) {
        if (keeps) *model = piece_of(*model, [&](const ModelPart& part) { return keeps(*model, part); });
        add_simpler_shapes(*model);
        return model;
    }
    error = path + ": " + (error.empty() ? "could not be read" : error);
    return nullptr;
}

}  // namespace ph
