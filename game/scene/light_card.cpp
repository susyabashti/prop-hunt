#include "scene/light_card.h"

#include "scene/mesh_builder.h"

namespace ph {

Scene make_light_card() {
    Scene scene;
    MeshBuilder mesh(scene, 1);
    auto put = [&](uint32_t shape, uint32_t colour, float roughness, float metallic, float3 at) {
        GpuMaterial m = {};
        m.base_metallic = float4(hex(colour), metallic);
        m.rough_coat = {roughness, 0, 0.1f, 0};
        m.emissive_alpha = {0, 0, 0, 1};
        scene.materials.push_back(m);
        Instance i;
        i.transform = translation(at);
        i.mesh = shape;
        i.material = uint32_t(scene.materials.size() - 1);
        scene.instances.push_back(i);
    };
    const uint32_t ball = mesh.sphere(0.35f, 64), block = mesh.rounded_box({0.7f, 0.7f, 0.7f}, 0.03f);
    put(mesh.rounded_box({40, 0.4f, 40}, 0.05f, 1), 0xCBB68F, 0.95f, 0, {0, -0.2f, 0});
    scene.instances.back().casts_shadow = false;
    put(ball, 0xE6D5B8, 0.88f, 0, {-1.4f, 1.35f, 0});  // Plaster
    put(ball, 0x808080, 1.00f, 0, {-0.5f, 1.35f, 0});  // Middle grey
    put(ball, 0xE2A93B, 0.30f, 1, {0.4f, 1.35f, 0});   // Brass
    put(ball, 0xC5352B, 0.60f, 0, {1.3f, 1.35f, 0});   // Red paint
    put(block, 0xE6D5B8, 0.88f, 0, {-1.4f, 0.35f, 0});
    put(block, 0xB5713A, 0.55f, 0, {-0.5f, 0.35f, 0});  // Oak
    put(block, 0x4B4A50, 0.50f, 1, {0.4f, 0.35f, 0});   // Iron
    put(block, 0x2B63C6, 0.50f, 0, {1.3f, 0.35f, 0});   // Cobalt
    scene.sun_heading = 220;  // 40 degrees to the left of the camera, as in the art book.
    scene.bounds = {{-4, -0.1f, -4}, {4, 3.9f, 4}};
    scene.light_spacing = 0.25f;
    scene.reflection_centre = {0, 0.9f, 1.6f};
    scene.reflection_box = {{-200, 0, -200}, {200, 200, 200}};
    return scene;
}

CameraPose light_card_camera() {
    const float turn = radians(22), down = radians(8);
    const float3 target(0, 0.9f, 0);
    CameraPose pose;
    pose.position = target + float3(sin(turn) * cos(down), sin(down), cos(turn) * cos(down)) * 6.f;
    pose.yaw = turn;
    pose.pitch = -down;
    pose.field_of_view = 2 * std::atan(tan(radians(14)) * 16.f / 9.f) * 180.f / kPi;  // 28 degrees tall.
    return pose;
}

}  // namespace ph
