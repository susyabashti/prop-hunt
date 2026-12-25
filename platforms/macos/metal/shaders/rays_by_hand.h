// Stands in for Metal's ray tracing on graphics chips without it, such as the virtual ones of GitHub's Macs. The
// build puts this file in front of a shader that traces rays, and the shader itself stays as it is: `intersector`
// and the acceleration structures become the ones below, which look through the list that render/ray_tree.h describes.
#pragma once
#include <metal_stdlib>
#include <metal_raytracing>
#include "render/ray_tree.h"

template <typename... Tags>
struct HandIntersector {
    struct Result {
        metal::raytracing::intersection_type type;
        float distance;
        uint primitive_id, instance_id;
        float2 triangle_barycentric_coord;
    };
    bool any = false;

    void assume_geometry_type(metal::raytracing::geometry_type) {}
    void force_opacity(metal::raytracing::forced_opacity) {}
    void accept_any_intersection(bool enough) { any = enough; }
    Result intersect(metal::raytracing::ray r, const device RayEntry* tree, uint = 0xFF) const {
        const TreeHit h = follow_ray(tree, r.origin, r.direction, r.min_distance, r.max_distance, any);
        const bool met = h.distance < PH_RAY_MISSED;
        return {met ? metal::raytracing::intersection_type::triangle : metal::raytracing::intersection_type::none, h.distance, h.triangle, h.object, float2(h.u, h.v)};
    }
};

#define intersector HandIntersector
#define instance_acceleration_structure const device RayEntry*
#define primitive_acceleration_structure const device RayEntry*
