// Prints what a map holds in one round, and ways to walk through it. The layout pages are made from this.
// Usage: map_sample village|workshop|harbor|kitchen|gulch|baths|layover|lido [content folder] < routes
// Each line of `routes` is a start and a goal, as six numbers. Prints one line for each object, then one for each route.
#include <cstdio>

#include "sim/map_file.h"
#include "sim/match.h"
#include "sim/paths.h"

using namespace ph;

int main(int argc, char** argv) {
    int id = 0;
    while (id < kMapCount && (argc < 2 || std::string(argv[1]) != map_folder(MapId(id)))) ++id;
    MapFile map;
    std::string error = "Usage: map_sample village|workshop|harbor|kitchen|gulch|baths|layover|lido [content folder] < routes";
    if (id == kMapCount || !load_map(argc > 2 ? argv[2] : "content", MapId(id), map, error)) return fprintf(stderr, "%s\n", error.c_str()), 1;

    Match match(map.rules, {}, 78);
    match.start_early = true;
    for (int i = 0; i < 8; ++i) match.add_player("Player " + std::to_string(i + 1), true);
    for (int t = 0; t < kStepsPerSecond * 20 && match.objects().empty(); ++t) match.step({});
    for (const Object& o : match.objects()) {
        if (o.kind != Object::Kind::kLoose) continue;
        const float3 p = o.pose.position;
        const Quat q = o.pose.turn;
        printf("object %s %.3f %.3f %.3f %.4f %.4f %.4f %.4f\n", form_table()[o.form].id, p.x, p.y, p.z, q.x, q.y, q.z, q.w);
    }

    const Paths paths(map.rules);
    float3 a, b;
    while (scanf("%f %f %f %f %f %f", &a.x, &a.y, &a.z, &b.x, &b.y, &b.z) == 6) {
        printf("route");
        for (const float3& p : paths.find(a, b)) printf(" %.2f %.2f %.2f", p.x, p.y, p.z);
        printf("\n");
    }
}
