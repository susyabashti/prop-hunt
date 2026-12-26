// The arms and gloves of somebody else, for a replay. A weapon and its clips are the same for everyone, so theirs go on
// the bones of your own hands. Every Hunter's arms and all kinds of gloves are in the scene from the start, because
// nothing can be added to it later. Their pictures are only there while they are needed.
#pragma once
#include <future>
#include <string>
#include <vector>

#include "play/armory.h"
#include "play/painted_weapons.h"
#include "scene/scene.h"

namespace ph {

class GuestHands {
public:
    // Before the renderer is made. `content` is for painting the gloves.
    GuestHands(Scene& scene, const HandShapes& shapes, std::string content);

    struct Guest {
        std::string hunter;  // An id from content/characters/hunters.json.
        SkinChoice gloves;
        bool operator==(const Guest&) const = default;
    };
    // Each frame: whose hands are on show or will be soon. Null when only your own are.
    void expect(Scene& scene, const Guest* guest, const ShownInFull& in_full);
    // Theirs can be shown. Until then your own have to do.
    bool ready() const { return ready_; }
    // Puts them where the hands of this puppet are, which holds a weapon. Its own have to be hidden, see Hands::bare.
    void hold(Scene& scene, uint32_t puppet);
    void put_away(Scene& scene);

private:
    struct Shape {
        std::string id;
        uint32_t model = 0, puppet = 0;
    };
    void paint(Scene& scene, const Paint& with);

    std::string content_;
    std::vector<Shape> arms_, gloves_;
    uint32_t first_image_ = 0;       // Three pictures of gloves, for whichever pair it is.
    std::future<GuestLook> looking_;
    Guest guest_;                    // Theirs are on, or being made.
    bool wanted_ = false, ready_ = false;
    const Shape *arm_ = nullptr, *glove_ = nullptr;
    float breadth_ = 0;
};

}  // namespace ph
