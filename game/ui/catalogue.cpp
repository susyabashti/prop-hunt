#include "ui/catalogue.h"

#include <cmath>
#include <algorithm>
#include <cstring>
#include <string>
#include <unordered_map>

#include "progress/barrels.h"

namespace ph {
namespace {

struct NamedPicture {
    const char* file;
    float width, height;
};
const NamedPicture kPictures[] = {           // The first is in slot 1. The maps keep their places.
    {"map-village-plaza.jpg", 1600, 1000},
    {"map-toy-workshop.jpg", 1600, 1000},
    {"map-harbor-tavern.jpg", 1600, 1000},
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
// Every weapon in every finish that fits it, all in one picture: a row for each weapon, with the plain one first.
const float2 kSkinCell = {440, 208};
constexpr float kSkinEdge = 2;               // Empty, on every side of a cell. Both as in art/weapons/game_pictures.py.
constexpr PictureId kSkinPicture = 1 + PictureId(std::size(kPictures)), kFirstForm = kSkinPicture + 1;  // The Props of one map follow, in the order of form_table().

// The Hunters with pictures of their gloves, which all have the same two sizes. See pictures_of_hunter.
const char* const kPicturedHunters[] = {"marshal", "nonna", "tinker", "harbormaster", "strongman", "lookout", "gatecrasher", "detective"};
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
PictureId own_pair() { return PictureId(kFirstForm + most_forms()); }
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
            FormInfo i{PictureId(kFirstForm + on_map[int(f.map)]++), f.name, f.name};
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

const Finish kFinishes[] = {
    {"krakens-toll", "Kraken’s Toll", "ak-47", "hand-painted mural", "A sea giant wraps the whole rifle, one arm down the magazine."},
    {"lantern-dragon", "Lantern Dragon", "remington-870", "hand-painted mural", "A paper dragon runs from the stock to the muzzle, lit from inside."},
    {"sapphire", "Sapphire", "desert-eagle", "deep blue steel", "Dark blue metal that lights up along the edges when it turns."},
    {"quench-blue", "Quench Blue", "karambit", "heat-treated steel", "Straw, purple and blue, just as the steel left the fire."},
    {"maestro", "Maestro", "remington-870", "engraved metal", "Scrollwork cut by hand, with warm walnut to match."},
    {"shard", "Shard", "m4a1-s", "cut color", "Clean angles of color, like light through broken glass."},
    {"plaza-tile", "Plaza Tile", "mp5", "hand-painted mural", "Glazed village tiles, set edge to edge with real grout."},
    {"clockmaker", "Clockmaker", "m4a1-s", "hand-painted mural", "Plans from the toy workshop, drawn in white and brass on blue."},
    {"bonehead", "Bonehead", "desert-eagle", "hand-painted mural", "Skulls in hats. Not one of them is taking this seriously."},
    {"ruby", "Ruby", "mp5", "deep red steel", "Toffee-apple red, clear enough to see the metal underneath."},
    {"emerald", "Emerald", "ak-47", "deep green steel", "Bottle green that burns brighter wherever the light lands."},
    {"sundown-fade", "Sundown Fade", "m4a1-s", "fading color", "Gold at the back, violet at the muzzle, a sunset in between."},
    {"nautilus", "Nautilus", "mp5", "color-shifting pearl", "Magenta straight on, cyan at the edges. It never sits still."},
    {"scarab", "Scarab", "ak-47", "color-shifting pearl", "Gold that turns emerald as you move, like a beetle’s shell."},
    {"sea-opal", "Sea Opal", "m4a1-s", "color-shifting pearl", "Milky white with pink and blue underneath, trimmed in gold."},
    {"harbor-copper", "Harbor Copper", "desert-eagle", "aged copper", "Hammered by hand, then left to turn green in the sea air."},
    {"ripple-steel", "Ripple Steel", "karambit", "folded steel", "Layer over layer of steel, etched until every one shows."},
    {"night-watch", "Night Watch", "ak-47", "engraved metal", "Gold scrollwork in blue-black steel, with dark walnut."},
    {"halftone-dusk", "Halftone Dusk", "mp5", "printed color", "Comic-book dots, from peach to purple as the sun goes down."},
    {"alley-tag", "Alley Tag", "m4a1-s", "spray paint", "Taunts from Props that got away. One swears it is not a chair."},
    {"amethyst", "Amethyst", "m4a1-s", "violet chrome", "Mirror-bright violet that runs to deep blue and pale pink."},
    {"lemon-grove", "Lemon Grove", "glock-18", "printed color", "Lemons and blossom, as on the side of an old fruit crate."},
    {"gelato", "Gelato", "glock-18", "hand-painted mural", "Strawberry over cream, in a waffle cone. It is already melting."},
    {"pomegranate", "Pomegranate", "glock-18", "colored mirror chrome", "A dark red mirror that turns to rose where the light lands."},
    {"high-striker", "High Striker", "mallet", "hand-painted mural", "Straight from the fairground. Hit it hard enough and a bell rings."},
    {"marquetry", "Marquetry", "mallet", "hand-painted mural", "Cubes laid from three kinds of wood, under a coat of varnish."},
    {"abalone", "Abalone", "mallet", "color-shifting pearl", "Sea green with blue and pink in it, like the inside of a shell."},
    {"high-country", "High Country", "radian-model-1", "printed color", "A walking map of the hills, with every height in its own color."},
    {"thunderhead", "Thunderhead", "radian-model-1", "hand-painted mural", "Storm clouds piled up over the desert, with lightning between them."},
    {"glacier", "Glacier", "radian-model-1", "color-shifting pearl", "Old ice: white where it is thin, deep blue in the cracks."},
    {"lumberjack", "Lumberjack", "remington-870", "printed color", "Red and black check, like a shirt that has seen some winters."},
    {"forager", "Forager", "remington-870", "hand-painted mural", "Mushrooms, ferns and acorns. Please do not eat the red ones."},
    {"forge-glow", "Forge Glow", "karambit", "colored mirror chrome", "The colors of a blade that has just left the fire."},
};
// Where a weapon's finish is in the picture of all of them. 0 is the plain one, and -1 stands for one that does not fit.
int skin_column(int weapon, int finish) {
    if (weapon < 0 || weapon >= int(weapon_table().size()) || finish >= int(std::size(kFinishes))) return -1;
    const char* id = weapon_table()[size_t(weapon)].id;
    if (finish >= 0 && !fits(id, kFinishes[finish].id)) return -1;
    return finish < 0 ? 0 : 1 + int(std::count_if(kFinishes, kFinishes + finish, [&](const Finish& f) { return fits(id, f.id); }));
}
int skin_columns() {
    static const int most = [] {
        int out = 0;
        for (const Weapon& w : weapon_table()) out = max(out, 1 + int(std::count_if(std::begin(kFinishes), std::end(kFinishes), [&](const Finish& f) { return fits(w.id, f.id); })));
        return out;
    }();
    return most;
}

// Saved with the player's choices and sent to the others in a match, so an id never changes.
const Glove kGloves[] = {
    {"kraken-gloves", "Kraken’s Reach", "Field glove", "custom paint job", "The sea monster from the AK-47, painted across both hands."},
    {"sapphire-gloves", "Sapphire", "Driver glove", "candy coat", "Deep blue patent leather with steel snaps."},
    {"scarab-gloves", "Scarab", "Field glove", "pearl shift", "Gold that turns to emerald as the hand moves."},
    {"quench-gloves", "Quench Blue", "Fingerless glove", "heat-treated foil", "Foil leather in the colors of tempered steel. Every pair is different."},
    {"maestro-gloves", "Maestro", "Driver glove", "gold leaf", "Cream leather pressed with gold leaf scrollwork."},
    {"shard-gloves", "Shard", "Fingerless glove", "printed cloth", "Harbor colors printed on hard-wearing cloth."},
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
static const float2 kPosterSheet = {2512, 2104};  // As in art/posters/pack.py, like the places below.

std::span<const PictureFile> picture_files() {
    static const std::vector<PictureFile> all = [] {
        std::vector<PictureFile> out = {{kHunterPlace, "hunter-place.jpg", 1800, 1125}, {kHunterPlaceSoft, "hunter-place-soft.jpg", 720, 450}, {kLogo, "logo.webp", 1746, 725}, {kLogoParts, "logo-parts.webp", 2512, 725},
                                        {kLevelBadges, "level-badges.webp", 2560, 1600}, {kBarrelPicture, "barrel.webp", 720, 720},
                                        {kEarnedBadges, "earned-badges.webp", 1760, 1320}, {kWeaponBadges, "weapon-badges.webp", 1600, 1280}, {kYearBadges, "year-badges-2027.webp", 4800, 960}, {kPropGifts, "prop-gifts.webp", 2560, 1280}, {kSmokeFilm, "smoke-film.webp", 2400, 1600}, {kBarrelSpin, "barrel-spin.webp", 1600, 1600}, {kWantedPosters, "posters.webp", kPosterSheet.x, kPosterSheet.y}, {kLight, "light.webp", 1024, 1280}, {kLevelSeat, "level-seat.webp", 1800, 900},
                                        {kBarrels, "barrels.webp", 2560, 640 * float(barrel_rows())}, {kBarrelBadges, "barrel-badges.webp", 1760, 440 * float(barrel_rows())}};
        for (size_t i = 0; i < std::size(kPictures); ++i) out.push_back({PictureId(1 + i), kPictures[i].file, kPictures[i].width, kPictures[i].height});
        const float2 skins = kSkinCell * float2(float(skin_columns()), float(weapon_table().size()));
        out.push_back({kSkinPicture, "weapon-skins.webp", skins.x, skins.y});
        return out;
    }();
    return all;
}
std::vector<PictureFile> pictures_of_hunter(std::string_view hunter) {
    if (!has_pictures(hunter)) return {};
    const std::string id(hunter);
    std::vector<PictureFile> out = {{own_pair(), "pair-own-" + id + ".webp", kOwnPairSize.x, kOwnPairSize.y}};
    for (int g = -1; g < int(std::size(kGloves)); ++g) out.push_back({in_hand(g), "hands-" + id + "-" + (g < 0 ? "own" : kGloves[g].id) + ".webp", kInHandSize.x, kInHandSize.y});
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
    if (picture >= in_hand(-1) && picture < in_hand(int(std::size(kGloves)))) return kInHandSize;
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
SkinChoice skin_choice(int finish, float wear) { return finish < 0 ? SkinChoice() : SkinChoice{.id = kFinishes[finish].id, .wear = wear}; }
SkinChoice glove_choice(int glove, float wear) { return glove < 0 ? SkinChoice() : SkinChoice{.id = glove_table()[size_t(glove)].id, .wear = wear}; }
PictureId glove_picture(int glove, std::string_view hunter) {
    if (glove < 0) return has_pictures(hunter) ? own_pair() : kNoPicture;
    return glove < int(std::size(kGloves)) ? find_picture("pair-", kGloves[glove].id) : kNoPicture;
}
PictureId glove_picture_in_hand(int glove, std::string_view hunter) { return has_pictures(hunter) && glove < int(std::size(kGloves)) ? in_hand(max(glove, -1)) : kNoPicture; }
// The badges are in rows, all the same size. As in art/badges/pack.py.
static Cutout one_of(PictureId picture, int i, int across, int down) {
    i = std::clamp(i, 0, across * down - 1);
    const float2 one{1.f / float(across), 1.f / float(down)}, at{float(i % across) * one.x, float(i / across) * one.y};
    return {picture, {at.x, at.y, at.x + one.x, at.y + one.y}, 1};
}
Cutout level_badge(int level) { return one_of(kLevelBadges, level - 1, 8, 5); }
Cutout level_large(int level) { return PictureId(kLargeLevels + level % 2); }
Cutout mastery_badge(int level) { return one_of(kWeaponBadges, level - 1, 5, 4); }
Cutout earned_badge(Badge badge) { return barrel_of(badge) < 0 ? one_of(kEarnedBadges, int(badge), 4, 3) : one_of(kBarrelBadges, barrel_of(badge), 4, barrel_rows()); }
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
    const int column = skin_column(weapon, finish);
    if (column < 0) return {};
    const float2 size = size_of(weapon_picture(weapon)), room = kSkinCell - 2 * kSkinEdge;
    const float k = min(room.x / size.x, room.y / size.y);
    const float2 cells{float(skin_columns()), float(weapon_table().size())}, middle = (float2(float(column), float(weapon)) + 0.5f) / cells, half = size * k * 0.5f / (kSkinCell * cells);
    return {kSkinPicture, {middle.x - half.x, middle.y - half.y, middle.x + half.x, middle.y + half.y}, size.x / size.y};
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

std::span<const Finish> finish_table() { return kFinishes; }
int find_finish(std::string_view id) {
    for (size_t i = 0; i < std::size(kFinishes); ++i)
        if (id == kFinishes[i].id) return int(i);
    return -1;
}

std::span<const Glove> glove_table() { return kGloves; }
int find_glove(std::string_view id) {
    for (size_t i = 0; i < std::size(kGloves); ++i)
        if (id == kGloves[i].id) return int(i);
    return -1;
}

}  // namespace ph
