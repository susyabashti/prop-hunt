// The finished weapons, painted and put together for one player. The files are in content/weapons/.
// Safe to call from a loading thread, and from several at once.
#pragma once
#include <array>
#include <memory>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "assets/model.h"
#include "assets/painting.h"

namespace ph {

// What a player sees of their own: the weapon with its clips and sockets, the gloves, and the Hunter's arms, for
// add_puppet() and Hands. `content` is the content folder, `weapon` a place in weapon_table(), and `hunter` an id from
// content/characters/hunters.json. Ids nobody knows give the plain weapon, the Hunter's own gloves, or the first
// Hunter. With a number in `caught` it has a counter that shows it. Null when a file is missing or broken, and `error` says which.
std::shared_ptr<const Model> first_person_weapon(const std::string& content, int weapon, const SkinChoice& finish, const SkinChoice& gloves, std::string_view hunter, std::string& error, int caught = -1);

// The same weapon as others see it carried: one light shape with the same sockets, no hands and no clips.
std::shared_ptr<const Model> carried_weapon(const std::string& content, int weapon, const SkinChoice& finish, std::string& error);

// And the weapon by itself with every detail, to look at closely in the menus. It stands as carried_weapon does.
std::shared_ptr<const Model> weapon_on_show(const std::string& content, int weapon, const SkinChoice& finish, std::string& error, int caught = -1);

// Only what turns one finish of a weapon into another, for when its model is in a scene already: `painting` for the
// images and `shift` for the materials. See Scene::repainted. The painting is null on failure.
struct Paint {
    std::shared_ptr<const Painting> painting;
    std::array<float4, 4> shift = {};
};
enum class SeenFrom { kInHand, kCarried };
Paint weapon_paint(const std::string& content, int weapon, const SkinChoice& finish, SeenFrom from, std::string& error);

// Every Hunter's arms and every kind of glove, each on its own, for putting another pair of hands on a weapon that is in
// a scene already. See play/guest_hands.h. The gloves come without pictures.
struct HandShapes {
    using List = std::vector<std::pair<std::string, std::shared_ptr<const Model>>>;  // With their ids.
    List arms, gloves;
};
bool load_hand_shapes(const std::string& content, HandShapes& out, std::string& error);
// Which of those one player wears, and what their gloves are painted with. The painting is null on failure.
struct GuestLook {
    std::string arms, gloves;
    float breadth = 0;  // How much of the gloves' shape "broad" this Hunter's hands need, 0 to 1.
    Paint paint;
};
GuestLook look_of_hands(const std::string& content, const SkinChoice& gloves, std::string_view hunter, std::string& error);

}  // namespace ph
