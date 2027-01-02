#include "ui/catalogue.h"

#include <cmath>
#include <algorithm>
#include <cstring>
#include <map>
#include <string>
#include <unordered_map>

#include "assets/built_in.h"
#include "core/json.h"
#include "progress/barrels.h"

namespace ph {
namespace {

struct NamedPicture {
    const char* file;
    float width, height;
};
const NamedPicture kPictures[] = {           // The first is in slot 1. The maps keep their places.
    {"map-village-plaza.jpg", 1920, 1200},
    {"map-toy-workshop.jpg", 1920, 1200},
    {"map-harbor-tavern.jpg", 1920, 1200},
    {"map-rats-kitchen.jpg", 1600, 1000},
    {"map-redrock-gulch.jpg", 1600, 1000},
    {"map-rivals-baths.jpg", 1600, 1000},
    {"map-frozen-layover.jpg", 1600, 1000},
    {"map-coral-lido.jpg", 1600, 1000},
    {"weapon-mp5.webp", 1761, 699},
    {"weapon-m4a1-s.webp", 1768, 538},
    {"weapon-ak-47.webp", 1758, 495},
    {"weapon-remington-870.webp", 1785, 316},
    {"weapon-desert-eagle.webp", 1633, 924},
    {"weapon-karambit.webp", 1391, 953},
    {"weapon-mallet.webp", 420, 928},
    {"weapon-glock-18.webp", 1248, 940},
    {"weapon-radian-model-1.webp", 1765, 448},
    {"pair-kraken-gloves.webp", 1530, 1120},
    {"pair-sapphire-gloves.webp", 1512, 1111},
    {"pair-scarab-gloves.webp", 1530, 1120},
    {"pair-quench-gloves.webp", 1498, 1104},
    {"pair-maestro-gloves.webp", 1512, 1111},
    {"pair-shard-gloves.webp", 1498, 1104},
};
// Every weapon in every look, small. Each barrel has a sheet of its own, so a new one leaves the others alone. What is where is
// in a list that art/weapons/game_pictures.py writes with them: "mp5/plain", "mp5/ruby".
struct SkinSheets {
    struct Sheet {
        std::string file;
        int rows = 0;
    };
    struct Place {
        int sheet = 0, column = 0, row = 0;
    };
    int across = 1;
    float2 cell;
    float edge = 0;                          // Empty, on every side of a cell.
    std::vector<Sheet> all;
    std::map<std::string, Place, std::less<>> places;
};
const SkinSheets& skin_sheets() {
    static const SkinSheets sheets = [] {
        SkinSheets out;
        Json json;
        if (std::string error; !Json::parse(built_in::skin_sheets(), json, error) || json["across"].as_index() < 1) return out;  // The interface test finds every skin in it.
        out.across = int(json["across"].as_index());
        out.cell = {json["cell"][0].as_float(1), json["cell"][1].as_float(1)};
        out.edge = json["edge"].as_float(0);
        for (const Json& sheet : json["sheets"].items) {
            const int count = int(sheet["has"].size());
            for (int i = 0; i < count; ++i) out.places[sheet["has"][size_t(i)].text] = {int(out.all.size()), i % out.across, i / out.across};
            out.all.push_back({sheet["file"].text, (count + out.across - 1) / out.across});
        }
        return out;
    }();
    return sheets;
}
constexpr PictureId kFirstSheet = 1 + PictureId(std::size(kPictures));
PictureId first_form() { return PictureId(kFirstSheet + skin_sheets().all.size()); }  // The Props of one map follow, in the order of form_table().

// The Hunters with pictures of their gloves, which all have the same two sizes. See pictures_of_hunter.
const char* const kPicturedHunters[] = {"marshal", "nonna", "tinker", "harbormaster", "strongman", "lookout", "gatecrasher", "detective", "blackbeard", "oldcrow", "noname", "sniper"};
const float2 kOwnPairSize = {1400, 1120}, kInHandSize = {1848, 1002};
bool has_pictures(std::string_view hunter) { return std::find(std::begin(kPicturedHunters), std::end(kPicturedHunters), hunter) != std::end(kPicturedHunters); }
// After the last Prop: the own pair, then every pair in hand, beginning with the own one again.
int most_forms() {
    static const int most = [] {
        int out = 0;
        for (int m = 0; m < kMapCount; ++m) out = max(out, int(forms_of(MapId(m)).size()));
        return out;
    }();
    return most;
}
PictureId own_pair() { return PictureId(first_form() + most_forms()); }
PictureId in_hand(int glove) { return PictureId(own_pair() + 2 + glove); }

// "weapon-" and "mp5" find "weapon-mp5.webp".
PictureId find_picture(std::string_view sort, std::string_view id) {
    for (size_t i = 0; i < std::size(kPictures); ++i)
        if (const std::string_view file = kPictures[i].file; file.starts_with(sort) && file.substr(sort.size(), file.rfind('.') - sort.size()) == id) return PictureId(1 + i);
    return kNoPicture;
}

// Forms whose full name is too long for a card, and how each reads in a sentence.
struct Words {
    const char *id, *name, *sentence;
};
const Words kFormWords[] = {
    {"market-cart", "Market cart", "a market cart"},
    {"wine-barrel", "Wine barrel", "a wine barrel"},
    {"awning-pole", "Awning pole", "an awning pole"},
    {"fountain-planter", "Stone planter", "a stone planter"},
    {"hay-bale", "Hay bale", "a hay bale"},
    {"oak-table", "Oak table", "an oak table"},
    {"amphora", "Amphora", "an amphora"},
    {"bread-crate", "Bread crate", "a bread crate"},
    {"laundry-basket", "Laundry basket", "a laundry basket"},
    {"citrus-tree", "Citrus tree", "a citrus tree"},
    {"tavern-chair", "Tavern chair", "a tavern chair"},
    {"copper-washbasin", "Copper basin", "a copper basin"},
    {"cheese-wheel", "Cheese wheel", "a cheese wheel"},
    {"rustic-bread", "Rustic bread", "a loaf of bread"},
    {"hand-bell", "Hand bell", "a hand bell"},
    {"olive-oil-bottle", "Olive oil", "a bottle of olive oil"},
    {"painted-plate", "Painted plate", "a painted plate"},
    {"watering-can", "Watering can", "a watering can"},
    {"roof-tiles", "Roof tiles", "a pile of roof tiles"},
    {"rocking-horse", "Rocking horse", "a rocking horse"},
    {"steamer-trunk", "Steamer trunks", "a stack of trunks"},
    {"gear-housing", "Gear housing", "a gear housing"},
    {"easel", "Easel", "an easel"},
    {"velvet-armchair", "Armchair", "an armchair"},
    {"giant-toolbox", "Toolbox", "a toolbox"},
    {"paint-bucket", "Paint bucket", "a paint bucket"},
    {"spellbooks", "Spellbooks", "a stack of spellbooks"},
    {"toy-train-car", "Toy train car", "a toy train car"},
    {"lantern-cage", "Lantern cage", "a lantern cage"},
    {"nutcracker", "Nutcracker", "a nutcracker"},
    {"sewing-mannequin", "Mannequin", "a sewing mannequin"},
    {"rubber-duck", "Rubber duck", "a rubber duck"},
    {"wind-up-key", "Wind-up key", "a wind-up key"},
    {"glass-inkwell", "Inkwell", "an inkwell"},
    {"spinning-top", "Spinning top", "a spinning top"},
    {"magnifying-glass", "Magnifier", "a magnifying glass"},
    {"thread-spool", "Thread spool", "a spool of thread"},
    {"brush-jar", "Brush jar", "a jar of brushes"},
    {"ship-anchor", "Ship anchor", "a ship anchor"},
    {"rum-cask", "Rum cask", "a rum cask"},
    {"rowboat", "Rowboat", "a rowboat"},
    {"fishing-crate", "Fishing crate", "a fishing crate"},
    {"deck-cannon", "Deck cannon", "a deck cannon"},
    {"lobster-traps", "Lobster traps", "a stack of lobster traps"},
    {"hemp-rope", "Coiled rope", "a coil of rope"},
    {"life-buoy", "Life buoy", "a life buoy"},
    {"treasure-chest", "Treasure chest", "a treasure chest"},
    {"porthole-lantern", "Ship lantern", "a ship lantern"},
    {"wooden-oar", "Wooden oar", "a wooden oar"},
    {"ice-bucket", "Ice bucket", "an ice bucket"},
    {"message-bottle", "Message bottle", "a message in a bottle"},
    {"frying-pan", "Frying pan", "a frying pan"},
    {"brass-compass", "Compass", "a compass"},
    {"grog-mug", "Grog mug", "a grog mug"},
    {"sailors-cap", "Sailor’s cap", "a sailor’s cap"},
    {"glass-float", "Glass float", "a glass float"},
    {"ship-in-a-bottle", "Ship in a bottle", "a ship in a bottle"},
    {"soup-tin", "Tomato soup", "a tin of tomato soup"},
    {"milk-carton", "Milk carton", "a carton of milk"},
    {"teapot", "Teapot", "a teapot"},
    {"biscuit-tin", "Biscuit tin", "a biscuit tin"},
    {"egg-box", "Egg box", "a box of eggs"},
    {"tea-caddy", "Tea caddy", "a tea caddy"},
    {"mug", "Striped mug", "a striped mug"},
    {"jam-jar", "Jam jar", "a jar of jam"},
    {"salt-shaker", "Salt shaker", "a salt shaker"},
    {"drink-can", "Orange pop", "a can of orange pop"},
    {"yoghurt-pot", "Yoghurt pot", "a pot of yoghurt"},
    {"dish-sponge", "Dish sponge", "a dish sponge"},
    {"wine-cork", "Wine cork", "a wine cork"},
    {"sugar-lump", "Sugar lump", "a sugar lump"},
    {"bottle-caps", "Bottle caps", "a stack of bottle caps"},
    {"matchbox", "Matchbox", "a matchbox"},
    {"egg", "Egg", "an egg"},
    {"cheese-wedge", "Cheese", "a wedge of cheese"},
    {"walnut", "Walnut", "a walnut"},
    {"straw-bale", "Straw bale", "a bale of straw"},
    {"ore-cart", "Ore cart", "an ore cart"},
    {"iron-safe", "Iron safe", "an iron safe"},
    {"saddle-stand", "Saddle", "a saddle on a stand"},
    {"dynamite-crate", "Dynamite crate", "a crate of dynamite"},
    {"rocking-chair", "Rocking chair", "a rocking chair"},
    {"potted-cactus", "Potted cactus", "a potted cactus"},
    {"washtub", "Washtub", "a washtub"},
    {"milk-can", "Milk can", "a milk can"},
    {"flour-sack", "Flour sack", "a sack of flour"},
    {"cash-register", "Cash register", "a cash register"},
    {"banjo", "Banjo", "a banjo"},
    {"cowboy-hat", "Cowboy hat", "a cowboy hat"},
    {"cowboy-boot", "Cowboy boot", "a cowboy boot"},
    {"whiskey-bottle", "Brown bottle", "a brown bottle"},
    {"coffee-pot", "Coffee pot", "a coffee pot"},
    {"horseshoe", "Horseshoe", "a horseshoe"},
    {"gold-nugget", "Gold nugget", "a gold nugget"},
    {"poker-chips", "Poker chips", "a stack of poker chips"},
    {"deck-chair", "Deck chair", "a deck chair"},
    {"towel-trolley", "Towel trolley", "a towel trolley"},
    {"weighing-chair", "Weighing chair", "a weighing chair"},
    {"lobster-float", "Inflatable lobster", "an inflatable lobster"},
    {"bath-boiler", "Copper boiler", "a copper boiler"},
    {"race-clock", "Race clock", "a race clock"},
    {"beach-ball", "Beach ball", "a beach ball"},
    {"mop-bucket", "Mop and bucket", "a mop and bucket"},
    {"bath-stool", "Bath stool", "a bath stool"},
    {"club-trophy", "Trophy", "a trophy"},
    {"float-stack", "Swim floats", "a stack of swim floats"},
    {"parlour-fern", "Fern", "a fern in a pot"},
    {"soap-dish", "Soap dish", "a soap dish"},
    {"race-stopwatch", "Stopwatch", "a stopwatch"},
    {"swim-goggles", "Swim goggles", "a pair of swim goggles"},
    {"rolled-towel", "Rolled towel", "a rolled towel"},
    {"bath-sponge", "Sponge", "a sponge"},
    {"bathing-cap", "Bathing cap", "a bathing cap"},
    {"scent-bottle", "Bath salts", "a bottle of bath salts"},
    {"cabin-trunk", "Cabin trunk", "a cabin trunk"},
    {"drinks-trolley", "Drinks trolley", "a drinks trolley"},
    {"snowman", "Snowman", "a snowman"},
    {"rescue-sled", "Rescue sled", "a rescue sled"},
    {"fuel-drum", "Fuel drum", "a fuel drum"},
    {"landing-wheel", "Landing wheel", "a landing wheel"},
    {"suitcase", "Suitcase", "a suitcase"},
    {"hat-box", "Hat box", "a hat box"},
    {"jerrycan", "Jerrycan", "a jerrycan"},
    {"field-radio", "Field radio", "a field radio"},
    {"parachute-pack", "Parachute pack", "a parachute pack"},
    {"tea-urn", "Tea urn", "a tea urn"},
    {"pilots-cap", "Pilot's cap", "a pilot's cap"},
    {"thermos-flask", "Thermos flask", "a thermos flask"},
    {"flying-goggles", "Flying goggles", "a pair of flying goggles"},
    {"snow-globe", "Snow globe", "a snow globe"},
    {"flight-compass", "Flight compass", "a flight compass"},
    {"meal-tray", "Meal tray", "an airline meal"},
    {"paper-plane", "Paper plane", "a paper plane"},
    {"ice-cream-cart", "Ice cream cart", "an ice cream cart"},
    {"wicker-beach-chair", "Hooded beach chair", "a hooded beach chair"},
    {"jukebox", "Jukebox", "a jukebox"},
    {"surfboard", "Surfboard", "a surfboard"},
    {"popcorn-machine", "Popcorn machine", "a popcorn machine"},
    {"potted-palm", "Potted palm", "a potted palm"},
    {"sandcastle", "Sandcastle", "a sandcastle"},
    {"picnic-basket", "Picnic basket", "a picnic basket"},
    {"gramophone", "Gramophone", "a gramophone"},
    {"cool-box", "Cool box", "a cool box"},
    {"table-fan", "Electric fan", "an electric fan"},
    {"megaphone", "Megaphone", "a megaphone"},
    {"sand-bucket", "Bucket and spade", "a bucket and spade"},
    {"beach-sandals", "Beach sandals", "a pair of beach sandals"},
    {"pinwheel", "Paper pinwheel", "a paper pinwheel"},
    {"sundae", "Ice cream sundae", "an ice cream sundae"},
    {"box-camera", "Box camera", "a box camera"},
    {"lemonade", "Lemonade", "a glass of lemonade"},
    {"sun-cream", "Sun cream", "a bottle of sun cream"},
};

struct FormInfo {
    PictureId picture;
    const char *name, *sentence;
};
const std::vector<FormInfo>& form_infos() {
    static const std::vector<FormInfo> all = [] {
        std::vector<FormInfo> out;
        int on_map[kMapCount] = {};
        for (const Form& f : form_table()) {
            FormInfo i{PictureId(first_form() + on_map[int(f.map)]++), f.name, f.name};
            for (const Words& w : kFormWords)
                if (!std::strcmp(w.id, f.id)) i.name = w.name, i.sentence = w.sentence;
            out.push_back(i);
        }
        return out;
    }();
    return all;
}

struct WeaponWords {
    const char* id;
    WeaponCard card;
};
const WeaponWords kWeaponWords[] = {  // Within a category, the menus show them in this order.
    {"mp5", {"Quick to raise and easy to hold steady. Best up close.", 0.42f, 0.45f, 0.81f, 0.76f, 0.7f}},
    {"ak-47", {"Hits hard at long range. Kicks up, settles fast.", 0.84f, 0.78f, 0.62f, 0.48f, 0.55f}},
    {"m4a1-s", {"Quiet and precise. Hard for Props to tell where you are.", 0.71f, 0.8f, 0.62f, 0.62f, 0.6f}},
    {"radian-model-1", {"Loud and very precise. Quick back on target.", 0.71f, 0.82f, 0.56f, 0.66f, 0.6f}},
    {"remington-870", {"Clears a corner in one shot. Loads shell by shell.", 1.0f, 0.24f, 0.16f, 0.4f, 0.58f}},
    {"desert-eagle", {"Seven heavy rounds. Take your time with each one.", 0.95f, 0.55f, 0.3f, 0.34f, 0.84f}},
    {"glock-18", {"Light and quick, with nineteen rounds in the grip.", 0.45f, 0.4f, 0.55f, 0.66f, 0.92f}},
    {"karambit", {"Light and quiet. Run faster while you hold it.", 0.72f, 0.08f, 0.52f, 1.0f, 1.0f}},
    {"mallet", {"Made for tapping things that might not be things.", 1.0f, 0.09f, 0.3f, 1.0f, 0.95f}},
};

}  // namespace

const Condition kConditions[kConditionCount] = {
    {"Factory New", 0.03f},
    {"Minimal Wear", 0.12f},
    {"Field-Tested", 0.3f},
    {"Battle-Scarred", 0.8f},
};

int condition_of(float wear) { return wear < 0.07f ? 0 : wear < 0.15f ? 1 : wear < 0.45f ? 2 : 3; }

static int barrel_rows() { return (int(barrel_kinds().size()) + 3) / 4; }  // Of four, as in art/barrels/make.py.
static int hunter_card_rows() { return (int(std::size(kPicturedHunters)) + 3) / 4; }  // Of four, as in art/characters/tools/cards.py.
static const float2 kPosterSheet = {2512, 2104};  // As in art/posters/pack.py, like the places below.

std::span<const PictureFile> picture_files() {
    static const std::vector<PictureFile> all = [] {
        std::vector<PictureFile> out = {{kHunterPlace, "hunter-place.jpg", 1800, 1125}, {kHunterPlaceSoft, "hunter-place-soft.jpg", 720, 450}, {kLogo, "logo.webp", 1746, 725}, {kLogoParts, "logo-parts.webp", 2512, 725},
                                        {kLevelBadges, "level-badges.webp", 2560, 1600}, {kBarrelPicture, "barrel.webp", 720, 720},
                                        {kEarnedBadges, "earned-badges.webp", 1760, 1320}, {kWeaponBadges, "weapon-badges.webp", 1600, 1280}, {kYearBadges, "year-badges-2027.webp", 4800, 960}, {kPropGifts, "prop-gifts.webp", 2560, 1280}, {kSmokeFilm, "smoke-film.webp", 2400, 1600}, {kBarrelSpin, "barrel-spin.webp", 1600, 1600}, {kWantedPosters, "posters.webp", kPosterSheet.x, kPosterSheet.y}, {kHunterCards, "hunter-cards.webp", 2080, 416 * float(hunter_card_rows())}, {kLight, "light.webp", 1024, 1280}, {kLevelSeat, "level-seat.webp", 1800, 900},
                                        {kBarrels, "barrels.webp", 2560, 640 * float(barrel_rows())}};
        for (size_t i = 0; i < std::size(kPictures); ++i) out.push_back({PictureId(1 + i), kPictures[i].file, kPictures[i].width, kPictures[i].height});
        const SkinSheets& skins = skin_sheets();
        for (size_t i = 0; i < skins.all.size(); ++i) out.push_back({PictureId(kFirstSheet + i), skins.all[i].file, skins.cell.x * float(skins.across), skins.cell.y * float(skins.all[i].rows)});
        return out;
    }();
    return all;
}
std::vector<PictureFile> pictures_of_hunter(std::string_view hunter) {
    if (!has_pictures(hunter)) return {};
    const std::string id(hunter);
    std::vector<PictureFile> out = {{own_pair(), "pair-own-" + id + ".webp", kOwnPairSize.x, kOwnPairSize.y}};
    for (int g = -1; g < int(glove_table().size()); ++g) out.push_back({in_hand(g), "hands-" + id + "-" + (g < 0 ? "own" : glove_table()[size_t(g)].id) + ".webp", kInHandSize.x, kInHandSize.y});
    return out;
}
std::vector<PictureFile> pictures_of_level(int level) { return {{level_large(level).picture, "level-" + std::to_string(level) + ".webp", 800, 800}}; }
std::vector<PictureFile> pictures_of_map(MapId map) {
    std::vector<PictureFile> out;
    for (int f : forms_of(map)) out.push_back({form_picture(f), "form-" + std::string(form_table()[size_t(f)].id) + ".png", 1, 1});
    return out;
}
static float2 size_of(PictureId picture) {
    if (picture == kHunterGloves) return kHunterGloveSize;  // One pair of them.
    if (picture == own_pair()) return kOwnPairSize;
    if (picture >= in_hand(-1) && picture < in_hand(int(glove_table().size()))) return kInHandSize;
    for (const PictureFile& p : picture_files())
        if (p.slot == picture) return {p.width, p.height};
    return {1, 1};
}
PictureId map_picture(MapId map) { return PictureId(1 + int(map)); }
PictureId form_picture(int form) { return form >= 0 && form < int(form_infos().size()) ? form_infos()[size_t(form)].picture : kNoPicture; }
PictureId weapon_picture(int weapon) {
    static const std::vector<PictureId> all = [] {
        std::vector<PictureId> out;
        for (const Weapon& w : weapon_table()) out.push_back(find_picture("weapon-", w.id));
        return out;
    }();
    return weapon >= 0 && weapon < int(all.size()) ? all[size_t(weapon)] : kNoPicture;
}
SkinChoice skin_choice(int finish, float wear) { return finish < 0 ? SkinChoice() : SkinChoice{.id = finish_table()[size_t(finish)].id, .wear = wear}; }
SkinChoice glove_choice(int glove, float wear) { return glove < 0 ? SkinChoice() : SkinChoice{.id = glove_table()[size_t(glove)].id, .wear = wear}; }
PictureId glove_picture(int glove, std::string_view hunter) {
    if (glove < 0) return has_pictures(hunter) ? own_pair() : kNoPicture;
    return glove < int(glove_table().size()) ? find_picture("pair-", glove_table()[size_t(glove)].id) : kNoPicture;
}
PictureId glove_picture_in_hand(int glove, std::string_view hunter) { return has_pictures(hunter) && glove < int(glove_table().size()) ? in_hand(max(glove, -1)) : kNoPicture; }
// The badges are in rows, all the same size. As in art/badges/pack.py.
static Cutout one_of(PictureId picture, int i, int across, int down) {
    i = std::clamp(i, 0, across * down - 1);
    const float2 one{1.f / float(across), 1.f / float(down)}, at{float(i % across) * one.x, float(i / across) * one.y};
    return {picture, {at.x, at.y, at.x + one.x, at.y + one.y}, 1};
}
Cutout hunter_bust(int hunter) {
    constexpr int kAcross = 4;
    const int down = hunter_card_rows();
    if (hunter < 0 || hunter >= kAcross * down) return {};
    Cutout one = one_of(kHunterCards, hunter, kAcross, down);
    one.part.y += 16.f / (416 * float(down));                     // The gap above.
    one.shape = 1.3f;
    return one;
}
Cutout level_badge(int level) { return one_of(kLevelBadges, level - 1, 8, 5); }
Cutout level_large(int level) { return PictureId(kLargeLevels + level % 2); }
Cutout mastery_badge(int level) { return one_of(kWeaponBadges, level - 1, 5, 4); }
Cutout earned_badge(Badge badge) { return one_of(kEarnedBadges, int(badge), 4, 3); }
Cutout barrel_look(int barrel) { return barrel < 0 ? Cutout(kBarrelPicture) : one_of(kBarrels, barrel, 4, barrel_rows()); }
Cutout year_badge(int, int times) { return one_of(kYearBadges, times - 1, 5, 1); }  // 2027 is the only one so far.
Cutout light_shafts() { return {kLight, {0, 0, 1, 0.8f}, 1}; }  // As in art/badges/light.py.
Cutout light_streak() { return {kLight, {0, 0.8f, 1, 0.9f}, 8}; }
Cutout light_speck() { return {kLight, {0, 0.9f, 0.125f, 1}, 1}; }
Cutout seat_steel() { return one_of(kLevelSeat, 0, 2, 1); }
Cutout seat_collar() { return one_of(kLevelSeat, 1, 2, 1); }
Cutout burst_look(int burst) { return one_of(kPropGifts, burst - 1, 8, 4); }  // Two rows, as in the table without the confetti.
Cutout smoke_moment(int which) { return one_of(kSmokeFilm, which, 6, 4); }
Cutout barrel_turned(float turns) { return one_of(kBarrelSpin, int((turns - std::floor(turns)) * 16 + 0.5f) % 16, 4, 4); }
static Cutout of_posters(float x, float y, float wide, float high) { return {kWantedPosters, {x / kPosterSheet.x, y / kPosterSheet.y, (x + wide) / kPosterSheet.x, (y + high) / kPosterSheet.y}, wide / high}; }
Cutout poster_paper(int which) { return which < 0 ? of_posters(1776, 0, 736, 1192) : of_posters(592 * float(which % 3), 0, 592, 876); }
Cutout poster_portrait(int kind) {
    return kind < 4 ? of_posters(408 * float(kind), 878, 408, 312) : kind < 10 ? of_posters(408 * float(kind - 4), 1194, 408, 312) : of_posters(500 * float(kind - 10), 1508, 500, 382);
}
Cutout poster_stamp() { return of_posters(0, 1894, 460, 200); }
Cutout trial_barrel() { return {kPropGifts, {0, 0.5f, 0.25f, 1}, 1}; }
Cutout weapon_look(int weapon, int finish) {
    if (weapon < 0 || weapon >= int(weapon_table().size()) || finish >= int(finish_table().size())) return {};
    const std::string_view id = weapon_table()[size_t(weapon)].id;
    if (finish >= 0 && id != finish_table()[size_t(finish)].weapon) return {};
    const SkinSheets& sheets = skin_sheets();
    const auto at = sheets.places.find(std::string(id) + "/" + (finish < 0 ? "plain" : finish_table()[size_t(finish)].id));
    if (at == sheets.places.end()) return {};
    const auto [sheet, column, row] = at->second;
    const float2 size = size_of(weapon_picture(weapon)), room = sheets.cell - 2 * sheets.edge;
    const float k = min(room.x / size.x, room.y / size.y);
    const float2 cells{float(sheets.across), float(sheets.all[size_t(sheet)].rows)}, middle = (float2(float(column), float(row)) + 0.5f) / cells, half = size * k * 0.5f / (sheets.cell * cells);
    return {PictureId(kFirstSheet + sheet), {middle.x - half.x, middle.y - half.y, middle.x + half.x, middle.y + half.y}, size.x / size.y};
}

std::string skinned_name(int weapon, int finish) {
    const std::string name = weapon_table()[size_t(weapon)].name;
    return finish < 0 ? name : name + " | " + finish_table()[size_t(finish)].name;
}

const CategoryWords& category_words(WeaponCategory category) {
    static const CategoryWords words[] = {{"", ""}, {"SMGs", "SMG"}, {"Rifles", "Rifle"}, {"Shotguns", "Shotgun"}, {"Snipers", "Sniper rifle"}, {"Machine guns", "Machine gun"}, {"Pistols", "Pistol"}, {"Melee", "Melee weapon"}};
    static_assert(std::size(words) == size_t(WeaponCategory::kCount), "A category has no name.");
    return words[size_t(category)];
}

const std::vector<int>& weapons_for(WeaponSlot slot) {
    static const std::vector<std::vector<int>> all = [] {
        std::vector<std::vector<int>> out(kWeaponSlots);
        const auto table = weapon_table();
        const auto place = [&](int w) {
            const WeaponWords* at = std::find_if(std::begin(kWeaponWords), std::end(kWeaponWords), [&](const WeaponWords& words) { return !std::strcmp(words.id, table[size_t(w)].id); });
            return std::pair(table[size_t(w)].category, at - std::begin(kWeaponWords));
        };
        for (size_t i = 0; i < table.size(); ++i) out[size_t(table[i].slot())].push_back(int(i));
        for (std::vector<int>& weapons : out) std::stable_sort(weapons.begin(), weapons.end(), [&](int a, int b) { return place(a) < place(b); });
        return out;
    }();
    return all[size_t(slot)];
}

Rect fit(PictureId picture, Rect room) {
    const float2 size = size_of(picture);
    const float k = min(room.w / size.x, room.h / size.y);
    return around(room.centre(), size.x * k, size.y * k);
}
Rect fit(const Cutout& look, Rect room) {
    if (look.shape <= 0) return fit(look.picture, room);
    const float height = min(room.h, room.w / look.shape);
    return around(room.centre(), height * look.shape, height);
}
float4 hunter_piece(int hunter, int hunters, float2 size, float2 room) {
    constexpr float kFromAbove = 0.3f;    // Of what does not fit, this much is cut from above.
    hunter %= hunters;
    const float2 all{float(kHuntersAcross), float((hunters + kHuntersAcross - 1) / kHuntersAcross)};
    const float2 first{float(hunter % kHuntersAcross), float(hunter / kHuntersAcross)};
    const float k = min(size.x / room.x, size.y / room.y);
    const float2 part{room.x * k / size.x, room.y * k / size.y};
    const float2 from = (first + float2((1 - part.x) * 0.5f, (1 - part.y) * kFromAbove)) / all, to = from + part / all;
    return {from.x, from.y, to.x, to.y};
}
float4 fill_part(PictureId picture, float2 room) {
    const float2 size = size_of(picture);
    const float k = max(room.x / size.x, room.y / size.y);
    const float x = 0.5f * room.x / (size.x * k), y = 0.5f * room.y / (size.y * k);
    return {0.5f - x, 0.5f - y, 0.5f + x, 0.5f + y};
}

const char* form_name(int form) { return form >= 0 && form < int(form_infos().size()) ? form_infos()[size_t(form)].name : "Prop"; }
const char* form_with_article(int form) { return form >= 0 && form < int(form_infos().size()) ? form_infos()[size_t(form)].sentence : "a Prop"; }
const char* map_about(MapId map) {
    static const char* const words[kMapCount] = {"Rooftops, awnings and a fountain to circle", "A sunlit attic full of gears and toys", "Creaky piers over open water", "A kitchen as large as a town, for the very small", "A gold rush town with cellars, roofs and a mine", "Two rival clubs, one deep pool and a slide to get away", "A crashed airliner across a frozen river, with ice caves below", "A drained seaside pool with a slide and a beach"};
    return words[int(map)];
}

const WeaponCard& weapon_card(int weapon) {
    static const WeaponCard none{"", 0, 0, 0, 0, 0};
    const auto table = weapon_table();
    if (weapon < 0 || weapon >= int(table.size())) return none;
    for (const WeaponWords& w : kWeaponWords)
        if (!std::strcmp(w.id, table[size_t(weapon)].id)) return w.card;
    return none;
}

}  // namespace ph
