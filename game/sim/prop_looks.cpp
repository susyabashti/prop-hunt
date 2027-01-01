#include "sim/prop_looks.h"

#include <iterator>

namespace ph {
namespace {

constexpr PropPartKind kSmokes[] = {
    {"white", "White smoke", 0xEFE3D2}, {"rose", "Rose smoke", 0xF2B3BD}, {"sky", "Sky smoke", 0xA9CDF0}, {"mint", "Mint smoke", 0xA2EBBB}, {"peach", "Peach smoke", 0xFFB27A},
    {"lilac", "Lilac smoke", 0xCBB4EE}, {"soot", "Soot", 0x6E655F}, {"butter", "Butter smoke", 0xFFE266}, {"gold-dust", "Gold dust", 0xE7B23A},
};
// All but the first are models in content/clutter.
constexpr PropPartKind kBursts[] = {
    {"confetti", "Confetti"}, {"lemon", "Lemons"}, {"button", "Buttons"}, {"gull-feather", "Feathers"}, {"toy-block", "Toy blocks"}, {"small-cog", "Cogs"},
    {"apple", "Apples"}, {"marble", "Marbles"}, {"seashell", "Seashells"}, {"gold-leaf", "Golden leaves"}, {"pencil", "Pencils"}, {"cork", "Corks"},
    {"clay-cup", "Clay cups"}, {"vine-leaf", "Vine leaves"}, {"wood-shaving", "Wood shavings"}, {"tin-mug", "Tin mugs"}, {"gold-coin", "Gold coins"},
};
constexpr PropPartKind kLaughs[] = {
    {"fweet-fweet", "Fweet-fweet"}, {"yoo-hoo", "Yoo-hoo"}, {"over-here", "Over here"}, {"our-tune", "Our tune"}, {"fweeoo-whit", "Fweeoo-whit"}, {"fwip-hoo-fweeoo", "Fwip-hoo-fweeoo"},
    {"hop", "Little hop"}, {"spin", "Spin"}, {"wobble", "Wobble"},
};

}  // namespace

std::span<const PropPartKind> prop_parts(PropPart part) {
    if (part == PropPart::kSmoke) return kSmokes;
    if (part == PropPart::kBurst) return kBursts;
    return kLaughs;
}

int find_prop_part(PropPart part, std::string_view id) {
    const auto all = prop_parts(part);
    for (size_t i = 0; i < all.size(); ++i)
        if (all[i].id == id) return int(i);
    return 0;
}

}  // namespace ph
