#include "play/pieces.h"

#include <cstring>

#include "render/look.h"
#include "render/pack.h"
#include "scene/mesh_builder.h"
#include "sim/forms.h"

namespace ph {
namespace {

using enum PieceShape;

// Colours were read from the finished models' own pictures.
constexpr uint32_t kWine = 0x8A1538, kWater = 0x9ED4DC, kOil = 0xD9961E, kPaint = 0x2F58B2, kInk = 0x101E78, kBrushWater = 0x1C8A7E, kRum = 0xA8581C, kGrog = 0x9A5A20,
                   kSoup = 0xC23A1E, kMilk = 0xF4F1EA, kTea = 0x8A4A1C, kYolk = 0xF2A81E, kSuds = 0xD8ECF0;
const Matter kMatter[] = {
    // Village plaza
    {"market-cart", {{kPlank, 0xC1965A}, {kSplinter, 0x93633A}, {kPlate, 0x4D464A, true}}},
    {"wine-barrel", {{kStave, 0xBB7C48}, {kSplinter, 0xA26437}, {kPlate, 0x5A545A, true}}, kWine},
    {"awning-pole", {{kScrap, 0xC4493B}, {kSplinter, 0x967E6A}, {kScrap, 0xECE1C3}}},
    {"fountain-planter", {{kLump, 0xB6A797}, {kLeaf, 0x6B8A35}, {kLeaf, 0xD87066}}},
    {"hay-bale", {{kStraw, 0xDFBD6C}, {kStraw, 0xC19A4E}, {kStraw, 0x9C7337}}},
    {"oak-table", {{kPlank, 0xB07442}, {kSplinter, 0x724228}, {kScrap, 0x2E52A1}}},
    {"amphora", {{kShard, 0xBE7A58}, {kShard, 0xB06647}, {kShard, 0xE6C7A2}}},
    {"bread-crate", {{kPlank, 0xBD8C6D}, {kSplinter, 0x976E52}, {kLump, 0xC1803C}}},
    {"laundry-basket", {{kStraw, 0x9D7654}, {kScrap, 0xE0D8C7}, {kScrap, 0x45608C}}},
    {"citrus-tree", {{kLeaf, 0x6B8A35}, {kShard, 0xBF7450}, {kLump, 0xE8912D}}},
    {"tavern-chair", {{kSplinter, 0x2A8B86}, {kPlank, 0x2A8B86}, {kSplinter, 0xBC955B}}},
    {"copper-washbasin", {{kPlate, 0xD38252, true}, {kPlate, 0xC2693E, true}, {kPlate, 0xD38252, true}}, kWater},
    {"cheese-wheel", {{kLump, 0xE6BD64}, {kShard, 0xC93F34}, {kLump, 0xF0D488}}},
    {"rustic-bread", {{kLump, 0xE6CC9E}, {kShard, 0xC1803C}, {kLump, 0xAC662C}}},
    {"hand-bell", {{kPlate, 0xDEAD4F, true}, {kPlate, 0xCB9231, true}, {kSplinter, 0xA26938}}},
    {"olive-oil-bottle", {{kGlass, 0x7A9A45}, {kLump, 0xCCA96C}, {kPaper, 0xDFCAA4}}, kOil},
    {"painted-plate", {{kShard, 0xE9E5C9}, {kShard, 0x2E62C2}, {kShard, 0xE9E5C9}}},
    {"watering-can", {{kPlate, 0x3562C6}, {kPlate, 0x2B5AB5}, {kPlate, 0xE8B958, true}}, kWater},
    {"roof-tiles", {{kShard, 0xBE7754}, {kShard, 0xCD8C67}, {kLeaf, 0x7A8040}}},
    // Toy workshop
    {"rocking-horse", {{kPlank, 0xB06846}, {kSplinter, 0xE3D3B2}, {kScrap, 0x2F4E9D}}},
    {"steamer-trunk", {{kScrap, 0x8E4F38}, {kPlank, 0x27625E}, {kPlate, 0xD09E45, true}}},
    {"gear-housing", {{kGear, 0xD29F46, true}, {kGear, 0x807A78, true}, {kPlate, 0x28716A}}},
    {"easel", {{kSplinter, 0xB78056}, {kPlank, 0xD3A36C}, {kScrap, 0xE8DCC0}}},
    {"velvet-armchair", {{kScrap, 0x2B857D}, {kFluff, 0xF4ECDC}, {kSplinter, 0x94642E}}},
    {"giant-toolbox", {{kPlate, 0xBD4436}, {kGear, 0xADADB0, true}, {kPlate, 0x8A2C27}}},
    {"paint-bucket", {{kPlate, 0xB9BABF, true}, {kPlate, 0x2F58B2}, {kPlate, 0xB9BABF, true}}, kPaint},
    {"spellbooks", {{kPaper, 0xEADFC4}, {kScrap, 0x2C5B9E}, {kScrap, 0x7A3140}}},
    {"toy-train-car", {{kPlank, 0xAD5E39}, {kPlank, 0x2D4487}, {kGear, 0xE2B759}}},
    {"lantern-cage", {{kPlate, 0xDDAB4C, true}, {kGlass, 0xFFE0A0}, {kSplinter, 0xCC9534, true}}},
    {"nutcracker", {{kSplinter, 0xA65A4A}, {kPlank, 0x356070}, {kFluff, 0xE8DECC}}},
    {"sewing-mannequin", {{kScrap, 0xE7D0A2}, {kFluff, 0xF4ECDC}, {kSplinter, 0x723F2B}}},
    {"rubber-duck", {{kLump, 0xEBB92B}, {kScrap, 0xF0CC3E}, {kLump, 0xE07A24}}},
    {"wind-up-key", {{kGear, 0xE0AE4D, true}, {kPlate, 0xD09733, true}, {kGear, 0xE0AE4D, true}}},
    {"glass-inkwell", {{kGlass, 0xB8DCFF}, {kPlate, 0xE1AF4F, true}, {kGlass, 0xB8DCFF}}, kInk},
    {"spinning-top", {{kSplinter, 0xC8483A}, {kSplinter, 0x2D7BA1}, {kSplinter, 0xE9DFC4}}},
    {"magnifying-glass", {{kGlass, 0xD8F0FF}, {kPlate, 0xD8A344, true}, {kSplinter, 0x966132}}},
    {"thread-spool", {{kStraw, 0xB0583F}, {kSplinter, 0xC58153}, {kStraw, 0x8A4234}}},
    {"brush-jar", {{kGlass, 0xD0E8DC}, {kSplinter, 0x3D67CB}, {kSplinter, 0xB96049}}, kBrushWater},
    // Harbor tavern
    {"ship-anchor", {{kLump, 0x5A585E, true}, {kPlate, 0x68462D}, {kStraw, 0xB69366}}},
    {"rum-cask", {{kStave, 0x9B653D}, {kSplinter, 0x7E5036}, {kPlate, 0x5A585E, true}}, kRum},
    {"rowboat", {{kPlank, 0x29706C}, {kPlank, 0xA98061}, {kSplinter, 0xE7DFC3}}},
    {"fishing-crate", {{kPlank, 0xA28666}, {kSplinter, 0xBCA481}, {kStraw, 0x6F5D49}}},
    {"deck-cannon", {{kPlank, 0xA9703F}, {kPlate, 0x6D6766, true}, {kLump, 0x47434A, true}}},
    {"lobster-traps", {{kSplinter, 0xAE8864}, {kStraw, 0x336861}, {kPlank, 0x8A6248}}},
    {"hemp-rope", {{kStraw, 0xB99A74}, {kStraw, 0x957454}, {kStraw, 0xB99A74}}},
    {"life-buoy", {{kLump, 0xE8DCC8}, {kScrap, 0xC5352B}, {kScrap, 0xE3D7C1}}},
    {"treasure-chest", {{kPlank, 0x8D5733}, {kCoin, 0xF0BE48, true}, {kPlate, 0xD59E4B, true}}},
    {"porthole-lantern", {{kPlate, 0xD3A349, true}, {kGlass, 0xFFD088}, {kPlate, 0x28867F}}},
    {"wooden-oar", {{kSplinter, 0xA0704E}, {kPlank, 0x8A6248}, {kSplinter, 0xC9A27A}}},
    {"ice-bucket", {{kGlass, 0xD8F0FF}, {kPlate, 0x9EA4AC, true}, {kPlate, 0x3163A1}}, kWater},
    {"message-bottle", {{kGlass, 0x4FAE88}, {kPaper, 0xEADFC4}, {kStraw, 0xB99A74}}},
    {"frying-pan", {{kPlate, 0x4D4B52, true}, {kPlate, 0x4D4B52, true}, {kSplinter, 0xB59C82}}},
    {"brass-compass", {{kGear, 0xDDAC4F, true}, {kGlass, 0xE0F4FF}, {kPaper, 0xE5D8BE}}},
    {"grog-mug", {{kShard, 0x289B92}, {kShard, 0xEBEADA}, {kShard, 0xB99B7A}}, kGrog},
    {"sailors-cap", {{kScrap, 0xE6DECD}, {kScrap, 0x293B65}, {kScrap, 0xE6DECD}}},
    {"glass-float", {{kGlass, 0x5FC0AE}, {kStraw, 0xBB9A6A}, {kGlass, 0x2B8F82}}},
    {"ship-in-a-bottle", {{kGlass, 0xE0F6FF}, {kSplinter, 0x8A4F36}, {kPaper, 0xE9DFC4}}, 0x2F7898},
    // Rats' kitchen
    {"soup-tin", {{kPlate, 0xB9BABF, true}, {kScrap, 0xB92D22}, {kPlate, 0xB9BABF, true}}, kSoup},
    {"milk-carton", {{kPaper, 0xF4F1E8}, {kPaper, 0x24549B}, {kPaper, 0xF4F1E8}}, kMilk},
    {"teapot", {{kShard, 0x24549B}, {kShard, 0xF1E8D2}, {kShard, 0x24549B}}, kTea},
    {"biscuit-tin", {{kPlate, 0xB92D22}, {kLump, 0xD9A55A}, {kPlate, 0xDFA63A, true}}},
    {"egg-box", {{kPaper, 0xA59C8C}, {kShard, 0xD9A67E}, {kPaper, 0xA59C8C}}, kYolk},
    {"tea-caddy", {{kPlate, 0x1F6145}, {kLeaf, 0x4A3A22}, {kPlate, 0xDFA63A, true}}},
    {"mug", {{kShard, 0xF1E8D2}, {kShard, 0x2F58B2}, {kShard, 0xF1E8D2}}, kTea},
    {"jam-jar", {{kGlass, 0xE0F0F0}, {kLump, 0xB01E2C}, {kScrap, 0xD04A40}}, 0xA81626},
    {"salt-shaker", {{kShard, 0xF1EEE6}, {kLump, 0xFFFFFF}, {kPlate, 0xB9BABF, true}}},
    {"drink-can", {{kPlate, 0xE27A1E}, {kPlate, 0xB9BABF, true}, {kPlate, 0xE27A1E}}, 0xF08A24},
    {"yoghurt-pot", {{kScrap, 0xF4F1F0}, {kScrap, 0xE0708C}, {kPlate, 0xB9BABF, true}}, 0xF0B8C4},
    {"dish-sponge", {{kLump, 0xF0C83C}, {kFluff, 0x2F7A3F}, {kLump, 0xF0C83C}}, kSuds},
    {"wine-cork", {{kLump, 0xC09468}, {kLump, 0xA87C50}, {kLump, 0xC09468}}},
    {"sugar-lump", {{kLump, 0xFAF8F2}, {kLump, 0xEFEAE0}, {kLump, 0xFFFFFF}}},
    {"bottle-caps", {{kPlate, 0xB92D22, true}, {kPlate, 0x24549B, true}, {kPlate, 0xDFA63A, true}}},
    {"matchbox", {{kPaper, 0xE0A63A}, {kSplinter, 0xDDBE8C}, {kPaper, 0xB92D22}}},
    {"egg", {{kShard, 0xD9A67E}, {kShard, 0xE6BC98}, {kShard, 0xD9A67E}}, kYolk},
    {"cheese-wedge", {{kLump, 0xF0C04A}, {kLump, 0xE0A834}, {kLump, 0xF0C04A}}},
    {"walnut", {{kShard, 0xA5743F}, {kShard, 0x8A5C30}, {kLump, 0xD9B482}}},
    // Redrock Gulch
    {"straw-bale", {{kStraw, 0xE0B24A}, {kStraw, 0xC4923A}, {kFluff, 0xEBCB7C}}},
    {"ore-cart", {{kPlate, 0x5A4A42, true}, {kLump, 0xA8553A}, {kCoin, 0xE0A92E, true}}},
    {"iron-safe", {{kPlate, 0x2E5A4A, true}, {kGear, 0xD8A23C, true}, {kPlate, 0x2E5A4A, true}}},
    {"saddle-stand", {{kScrap, 0x8A4A26}, {kSplinter, 0x9A6A3C}, {kScrap, 0xB3392E}}},
    {"dynamite-crate", {{kPlank, 0xC79A5E}, {kStave, 0xC0342A}, {kStraw, 0xE0B96A}}},
    {"rocking-chair", {{kSplinter, 0x8E5630}, {kStave, 0x9C6238}, {kStraw, 0xD2A866}}},
    {"potted-cactus", {{kLump, 0x4F8A4A}, {kShard, 0xC4643C}, {kFluff, 0xE8668E}}, 0x8FBF7A},
    {"washtub", {{kPlate, 0xA9B0B4, true}, {kFluff, 0xF2F6F8}, {kSplinter, 0xB08050}}, kSuds},
    {"milk-can", {{kPlate, 0xB4B6B4, true}, {kPlate, 0x8E6A4C, true}, {kPlate, 0xB4B6B4, true}}, kMilk},
    {"flour-sack", {{kScrap, 0xE9DDC2}, {kFluff, 0xFBF8F0}, {kFluff, 0xFBF8F0}}},
    {"cash-register", {{kPlate, 0xD0983A, true}, {kGear, 0xB07A2C, true}, {kCoin, 0xE8C25A, true}}},
    {"banjo", {{kSplinter, 0x7A4424}, {kScrap, 0xF0E4CC}, {kPlate, 0xD8A23C, true}}},
    {"cowboy-hat", {{kScrap, 0xCDA468}, {kScrap, 0x7A4424}, {kScrap, 0xCDA468}}},
    {"cowboy-boot", {{kScrap, 0x8A4A26}, {kScrap, 0xD9A55A}, {kGear, 0xC8CACC, true}}},
    {"whiskey-bottle", {{kGlass, 0x7A4420}, {kPaper, 0xEADCB8}, {kGlass, 0x7A4420}}, kRum},
    {"coffee-pot", {{kPlate, 0x2F5F9A}, {kShard, 0x2F5F9A}, {kPlate, 0x2A2A2E, true}}, 0x4A2A16},
    {"horseshoe", {{kPlate, 0x6A6E74, true}, {kSplinter, 0xA8703E}, {kPlate, 0x6A6E74, true}}},
    {"gold-nugget", {{kLump, 0xE4AE34, true}, {kLump, 0xF2EEE8}, {kCoin, 0xE4AE34, true}}},
    {"poker-chips", {{kCoin, 0xC0342A}, {kCoin, 0x2F5FA8}, {kPaper, 0xF6F0E2}}},
    // The Rivals' Baths
    {"deck-chair", {{kSplinter, 0xA9682F}, {kScrap, 0x1F5F94}, {kScrap, 0xF0E4C8}}},
    {"towel-trolley", {{kPlank, 0xA8322A}, {kScrap, 0x1F5F94}, {kScrap, 0xF0E4C8}}},
    {"weighing-chair", {{kPlate, 0xC98F35, true}, {kGear, 0xC98F35, true}, {kScrap, 0xA8322A}}},
    {"lobster-float", {{kScrap, 0xC93A2A}, {kScrap, 0x8E2219}, {kScrap, 0xC93A2A}}},
    {"bath-boiler", {{kPlate, 0xC2693E, true}, {kPlate, 0xD8A23C, true}, {kGear, 0xD8A23C, true}}, kWater},
    {"race-clock", {{kPlate, 0x1F5F94}, {kGear, 0xD8A23C, true}, {kShard, 0xF7F2E4}}},
    {"beach-ball", {{kScrap, 0x1F5F94}, {kScrap, 0xF0E4C8}, {kScrap, 0xD99A2B}}},
    {"mop-bucket", {{kPlate, 0xA9B0B2, true}, {kSplinter, 0xB98348}, {kFluff, 0xD9D2BD}}, kSuds},
    {"bath-stool", {{kSplinter, 0xC79A62}, {kPlank, 0xC79A62}, {kSplinter, 0xA9824F}}},
    {"club-trophy", {{kPlate, 0xCFD2D0, true}, {kScrap, 0x1F5F94}, {kScrap, 0xA8322A}}},
    {"float-stack", {{kLump, 0x1F5F94}, {kLump, 0xD99A2B}, {kLump, 0xA8322A}}},
    {"parlour-fern", {{kLeaf, 0x4F8A3A}, {kShard, 0x1C5688}, {kLeaf, 0x3C7433}}},
    {"soap-dish", {{kShard, 0xEEF0EA}, {kLump, 0x8FB98A}, {kShard, 0xEEF0EA}}, kSuds},
    {"race-stopwatch", {{kGear, 0xC7C5BD, true}, {kPlate, 0xC7C5BD, true}, {kGlass, 0xF6F1E2}}},
    {"swim-goggles", {{kGlass, 0x3FA39A}, {kScrap, 0x7A4424}, {kPlate, 0xD8A23C, true}}},
    {"rolled-towel", {{kScrap, 0xA8322A}, {kScrap, 0xF0E4C8}, {kFluff, 0xF0E4C8}}},
    {"bath-sponge", {{kLump, 0xE0AE55}, {kFluff, 0xF0C873}, {kLump, 0xE0AE55}}},
    {"bathing-cap", {{kScrap, 0x1F5F94}, {kScrap, 0x86B6D2}, {kScrap, 0x1F5F94}}},
    {"scent-bottle", {{kGlass, 0xD6ECEC}, {kLump, 0xA78BC4}, {kPaper, 0xF0E4C8}}},
    // Frozen Layover
    {"cabin-trunk", {{kPlank, 0x1F7F86}, {kPlate, 0xC8963E, true}, {kScrap, 0x7A3F20}}},
    {"flight-compass", {{kGear, 0xC8963E, true}, {kGlass, 0xE0F0F2}, {kPaper, 0xF4EAD0}}},
    {"drinks-trolley", {{kPlate, 0xC8402F}, {kGlass, 0x2F7A4A}, {kPlate, 0xB9BABF, true}}, kRum},
    {"snowman", {{kLump, 0xF2F7FC}, {kFluff, 0xFBFDFF}, {kScrap, 0xC8402F}}},
    {"rescue-sled", {{kSplinter, 0xC98D4E}, {kScrap, 0xE57A2C}, {kPlank, 0xC49A63}}},
    {"fuel-drum", {{kPlate, 0xE2A92C}, {kPlate, 0x4A4440, true}, {kPlate, 0xE2A92C}}, kOil},
    {"landing-wheel", {{kLump, 0x26272B}, {kPlate, 0xC9CCD0, true}, {kLump, 0x26272B}}},
    {"suitcase", {{kScrap, 0xB5652F}, {kPaper, 0xF3E7CB}, {kScrap, 0x5F97C9}}},
    {"hat-box", {{kPaper, 0xD7788C}, {kPaper, 0xF6E6D2}, {kScrap, 0x25407A}}},
    {"jerrycan", {{kPlate, 0x5C6B42}, {kPlate, 0x8A8C88, true}, {kPlate, 0x5C6B42}}, kOil},
    {"field-radio", {{kPlate, 0x66774A}, {kGear, 0xA8ACB0, true}, {kGlass, 0x2A3A34}}},
    {"parachute-pack", {{kScrap, 0xE57A2C}, {kFluff, 0xF7F3E8}, {kScrap, 0xF0E3C4}}},
    {"tea-urn", {{kPlate, 0xE2844C, true}, {kPlate, 0xC8963E, true}, {kPlate, 0xE2844C, true}}, kTea},
    {"pilots-cap", {{kScrap, 0x25407A}, {kPlate, 0xD9A441, true}, {kScrap, 0x15171C}}},
    {"thermos-flask", {{kPlate, 0x1F8A90}, {kGlass, 0xDDE4E6}, {kPlate, 0xB9BABF, true}}, kTea},
    {"flying-goggles", {{kGlass, 0xF2B04A}, {kScrap, 0x7A4322}, {kPlate, 0xC8963E, true}}},
    {"snow-globe", {{kGlass, 0xEAF7FB}, {kFluff, 0xFBFDFF}, {kSplinter, 0x7D4023}}, kWater},
    {"meal-tray", {{kShard, 0xF6EFDF}, {kPlate, 0x1F8A90}, {kLump, 0xF4DFA0}}, 0x6B3317},
    {"paper-plane", {{kPaper, 0xF6F0E2}, {kPaper, 0xFBF8F0}, {kPaper, 0xF6F0E2}}},
    // Coral Lido
    {"ice-cream-cart", {{kPlank, 0x86C9AE}, {kScrap, 0xE8674E}, {kLump, 0xF7E3E0}}, kSuds},
    {"wicker-beach-chair", {{kSplinter, 0xC9A05E}, {kScrap, 0x86C9AE}, {kStraw, 0xD9B56A}}},
    {"jukebox", {{kPlank, 0xA8322A}, {kGlass, 0xF2A83A}, {kPlate, 0xC9CCD0, true}}},
    {"surfboard", {{kPlank, 0xF3E9D2}, {kSplinter, 0xE8674E}, {kFluff, 0xE3C892}}},
    {"popcorn-machine", {{kGlass, 0xE4F0F0}, {kLump, 0xF6E3A6}, {kPlate, 0xD9402F}}},
    {"potted-palm", {{kLeaf, 0x4D8A3A}, {kShard, 0x86C9AE}, {kLeaf, 0x84AD4A}}},
    {"sandcastle", {{kLump, 0xE3C083}, {kFluff, 0xEBD09A}, {kLump, 0xD3AC6C}}},
    {"picnic-basket", {{kSplinter, 0xA9743A}, {kScrap, 0xC8402F}, {kStraw, 0xC08A4A}}},
    {"gramophone", {{kPlate, 0xD8A23C, true}, {kPlank, 0x7A3F20}, {kGear, 0xD8A23C, true}}},
    {"cool-box", {{kPlate, 0x7FBF9F}, {kShard, 0xDCEFF5}, {kPlate, 0xF0E6CF}}, kWater},
    {"table-fan", {{kPlate, 0xF0E6CF}, {kGear, 0xA8ACB0, true}, {kPlate, 0x2F7F78}}},
    {"megaphone", {{kPlate, 0xD9402F}, {kPlate, 0xF0E6CF}, {kPlate, 0xD9402F}}},
    {"sand-bucket", {{kPlate, 0xE9B93A}, {kFluff, 0xE3C083}, {kPlate, 0xE8674E}}},
    {"beach-sandals", {{kScrap, 0xF0E6CF}, {kScrap, 0x4FA38C}, {kScrap, 0xC8402F}}},
    {"pinwheel", {{kPaper, 0xE8674E}, {kPaper, 0x86C9AE}, {kSplinter, 0xC98D4E}}},
    {"sundae", {{kGlass, 0xE8F2F2}, {kLump, 0xF6EFDF}, {kLump, 0xE59AA0}}, 0xF3D9C8},
    {"box-camera", {{kScrap, 0x24221F}, {kGlass, 0xD6E6EE}, {kGear, 0xC8963E, true}}},
    {"lemonade", {{kGlass, 0xEEF3E0}, {kLump, 0xF2CF45}, {kGlass, 0xEEF3E0}}, 0xF0D873},
    {"sun-cream", {{kGlass, 0xE8893A}, {kPaper, 0xF6EFDF}, {kLump, 0xFBF6EA}}, 0xFBF6EA},
};
const Matter kUnknown = {"", {{kLump, 0xB5AA9A}, {kLump, 0xB5AA9A}, {kSplinter, 0xB5713A}}};

float2 polar(float radius, float angle) { return {radius * ph::cos(angle), radius * ph::sin(angle)}; }

}  // namespace

const Matter& matter_of(int form) {
    static const std::vector<const Matter*> by_form = [] {
        std::vector<const Matter*> out;
        for (const Form& f : form_table()) {
            const Matter* found = &kUnknown;
            for (const Matter& m : kMatter)
                if (!std::strcmp(m.id, f.id)) found = &m;
            out.push_back(found);
        }
        return out;
    }();
    return form >= 0 && size_t(form) < by_form.size() ? *by_form[size_t(form)] : kUnknown;
}

float PieceShapes::size_of(PieceShape shape) {
    switch (shape) {
        case kPlank: return 0.34f;
        case kStave: return 0.40f;
        case kSplinter: return 0.26f;
        case kStraw: return 0.20f;
        case kGear: return 0.15f;
        case kShard:
        case kGlass:
        case kPlate: return 0.16f;
        case kLump: return 0.12f;
        case kFluff: return 0.16f;
        case kStar: return 0.20f;
        case kCoin: return 0.06f;
        case kConfetti: return 0.06f;
        case kSmallCase: return 0.024f;
        case kPistolCase: return 0.042f;
        case kRifleCase: return 0.056f;
        case kShotshell: return 0.085f;
        default: return 0.13f;
    }
}

uint32_t PieceShapes::paint(Substance s, float glow) {
    GpuMaterial m = {};
    const float3 colour = hex(s.colour);
    const bool glass = s.shape == kGlass;
    m.base_metallic = float4(colour, s.metal ? 1.f : 0.f);
    const float rough = s.metal ? 0.34f : glass ? 0.06f : s.shape == kShard ? 0.5f : s.shape == kPlate ? 0.35f : s.shape == kScrap || s.shape == kFluff || s.shape == kStraw ? 0.92f : 0.68f;
    m.rough_coat = {rough, 0, 0.1f, 0};
    m.sheen = {0, 0, 0, 0.5f};
    m.emissive_alpha = float4(colour * glow, glass ? 0.45f : 1.f);
    scene_.materials.push_back(m);
    return uint32_t(scene_.materials.size() - 1);
}

// In the order of the Material list.
const Substance PieceShapes::chips_[] = {{kLump, 0xB5AA9A}, {kSplinter, 0xB5814F}, {kPlate, 0x8A8780, true}, {kShard, 0xC27A55}, {kGlass, 0xBFE0D4},
                                        {kStraw, 0xD9C9A0}, {kScrap, 0x3A3836}, {kLump, 0xEADFC8}, {kLump, 0xA8D6DC}, {kLump, 0xF1F5FA}, {kShard, 0xCFE7F0}, {kScrap, 0xE4502B}};

// A flat shape cut from a sheet, with bevelled edges. The outline runs anticlockwise round the middle and every
// point of it can be seen from there. `bend` curls it across its width, by the radius given, and `dome` raises
// the middle. `smooth` rounds the outline, and without it every corner is sharp.
uint32_t PieceShapes::cut(const std::vector<float2>& outline, float thickness, float bevel, float bend, float dome, bool smooth) {
    const uint32_t v0 = uint32_t(scene_.vertices.size()), i0 = uint32_t(scene_.indices.size());
    const size_t n = outline.size();
    const auto outward = [&](size_t i) {
        const float2 d = outline[(i + 1) % n] - outline[i];
        const float l = max(length(d), 1e-6f);
        return float2(d.y / l, -d.x / l);
    };
    const auto put = [&](float2 at, float z, float2 side, float up) {
        float3 p(at.x, at.y, z), normal = normalize(float3(side.x, side.y, up)), tangent(0, 1, 0);
        if (bend != 0) {
            const float a = p.x / bend, s = ph::sin(a), c = ph::cos(a), r = bend + p.z;
            p = {r * s, p.y, r * c - bend};
            normal = {normal.x * c + normal.z * s, normal.y, normal.z * c - normal.x * s};
        }
        tangent = normalize(tangent - normal * normal.y);
        if (abs(normal.y) > 0.99f) tangent = {1, 0, 0};
        scene_.vertices.push_back({p.x, p.y, p.z, pack_direction(normal), pack_tangent(tangent, 1), 0, 0});
        return uint32_t(scene_.vertices.size() - 1) - v0;
    };
    const auto triangle = [&](uint32_t a, uint32_t b, uint32_t c) { scene_.indices.insert(scene_.indices.end(), {a, b, c}); };
    const float half = thickness * 0.5f;
    bevel = min(bevel, half * 0.98f);
    const uint32_t top = put({0, 0}, half + dome, {0, 0}, 1), bottom = put({0, 0}, -half - dome, {0, 0}, -1);
    for (size_t i = 0; i < n; ++i) {
        const size_t j = (i + 1) % n;
        const float2 edge = outward(i), before = outward((i + n - 1) % n), after = outward(j);
        const float2 na = smooth ? edge + before : edge, nb = smooth ? edge + after : edge;
        const float2 ua = na / max(length(na), 1e-6f), ub = nb / max(length(nb), 1e-6f);
        // From the middle of the front over the edge to the middle of the back.
        const float2 a = outline[i], b = outline[j];
        const float2 a_in = a - ua * bevel, b_in = b - ub * bevel;
        const float lean = dome > 0 ? 0.45f : 0.12f;
        const uint32_t ring[4][2] = {
            {put(a_in, half, ua * (0.35f + lean), 1), put(b_in, half, ub * (0.35f + lean), 1)},
            {put(a, half - bevel, ua, 0.35f), put(b, half - bevel, ub, 0.35f)},
            {put(a, bevel - half, ua, -0.35f), put(b, bevel - half, ub, -0.35f)},
            {put(a_in, -half, ua * (0.35f + lean), -1), put(b_in, -half, ub * (0.35f + lean), -1)},
        };
        triangle(top, ring[0][0], ring[0][1]);
        for (int r = 0; r < 3; ++r) {
            triangle(ring[r][0], ring[r + 1][0], ring[r + 1][1]);
            triangle(ring[r][0], ring[r + 1][1], ring[r][1]);
        }
        triangle(bottom, ring[3][1], ring[3][0]);
    }
    Mesh mesh;
    mesh.gpu = {i0, uint32_t(scene_.indices.size()) - i0, v0, uint32_t(scene_.vertices.size()) - v0};
    mesh.bounds = {float3(1e9f), float3(-1e9f)};
    for (size_t i = v0; i < scene_.vertices.size(); ++i) {
        const float3 p(scene_.vertices[i].px, scene_.vertices[i].py, scene_.vertices[i].pz);
        mesh.bounds = {min(mesh.bounds.lo, p), max(mesh.bounds.hi, p)};
    }
    mesh.centre = (mesh.bounds.lo + mesh.bounds.hi) * 0.5f;
    mesh.radius = length(mesh.bounds.hi - mesh.bounds.lo) * 0.5f;
    mesh.simpler = mesh.shadow = uint32_t(scene_.meshes.size());
    scene_.meshes.push_back(mesh);
    return uint32_t(scene_.meshes.size() - 1);
}

PieceShapes::PieceShapes(Scene& scene) : scene_(scene) {
    MeshBuilder build(scene, 1);
    const auto add = [&](PieceShape s, uint32_t mesh) { meshes_[size_t(s)].push_back(mesh); };

    // Wood snaps along the grain, so its ends are long and jagged. The grain runs along Y.
    add(kPlank, cut({{-0.045f, -0.15f}, {-0.012f, -0.115f}, {0.012f, -0.17f}, {0.045f, -0.13f}, {0.045f, 0.12f}, {0.022f, 0.165f}, {-0.006f, 0.12f}, {-0.026f, 0.15f}, {-0.045f, 0.115f}}, 0.026f, 0.005f, 0, 0, false));
    add(kPlank, cut({{-0.038f, -0.10f}, {0.002f, -0.13f}, {0.038f, -0.085f}, {0.038f, 0.10f}, {0.018f, 0.075f}, {-0.004f, 0.135f}, {-0.038f, 0.09f}}, 0.024f, 0.005f, 0, 0, false));
    add(kPlank, cut({{-0.05f, -0.075f}, {-0.02f, -0.095f}, {0.05f, -0.07f}, {0.05f, 0.06f}, {0.016f, 0.10f}, {-0.02f, 0.065f}, {-0.05f, 0.085f}}, 0.03f, 0.006f, 0, 0, false));
    // A stave is bent along its length, so that runs along X.
    const auto stave = [&](float long_half, float jag) {
        std::vector<float2> o;
        for (int i = 0; i <= 6; ++i) o.push_back({-long_half + 2 * long_half * float(i) / 6, -0.038f - 0.008f * ph::cos((float(i) / 6 - 0.5f) * kPi)});
        o.push_back({long_half + jag, -0.012f});
        o.push_back({long_half - jag * 0.4f, 0.008f});
        o.push_back({long_half + jag * 0.6f, 0.024f});
        for (int i = 6; i >= 0; --i) o.push_back({-long_half + 2 * long_half * float(i) / 6, 0.038f + 0.008f * ph::cos((float(i) / 6 - 0.5f) * kPi)});
        o.push_back({-long_half - jag * 0.7f, 0.014f});
        o.push_back({-long_half + jag * 0.3f, -0.004f});
        o.push_back({-long_half - jag, -0.022f});
        return cut(o, 0.024f, 0.005f, 0.55f, 0, false);
    };
    add(kStave, stave(0.17f, 0.035f));
    add(kStave, stave(0.11f, 0.045f));
    add(kSplinter, cut({{-0.012f, -0.13f}, {0.010f, -0.09f}, {0.020f, 0.02f}, {0.004f, 0.13f}, {-0.008f, 0.06f}, {-0.018f, -0.02f}}, 0.016f, 0.004f, 0, 0, false));
    add(kSplinter, cut({{-0.006f, -0.10f}, {0.014f, -0.05f}, {0.012f, 0.04f}, {-0.002f, 0.11f}, {-0.014f, 0.01f}}, 0.013f, 0.003f, 0, 0, false));

    // Pottery breaks into curved pieces with straight edges, glass into flat pointed ones.
    add(kShard, cut({{-0.075f, -0.045f}, {0.03f, -0.07f}, {0.08f, 0.0f}, {0.02f, 0.07f}, {-0.05f, 0.045f}}, 0.018f, 0.004f, 0.16f, 0, false));
    add(kShard, cut({{-0.06f, -0.05f}, {0.065f, -0.03f}, {0.0f, 0.075f}}, 0.018f, 0.004f, 0.14f, 0, false));
    add(kShard, cut({{-0.04f, -0.05f}, {0.045f, -0.045f}, {0.05f, 0.03f}, {-0.03f, 0.055f}}, 0.018f, 0.004f, 0.18f, 0, false));
    add(kGlass, cut({{-0.03f, -0.06f}, {0.04f, -0.05f}, {0.015f, 0.09f}}, 0.009f, 0.003f, 0.35f, 0, false));
    add(kGlass, cut({{-0.06f, -0.03f}, {0.02f, -0.055f}, {0.065f, 0.015f}, {-0.01f, 0.05f}}, 0.009f, 0.003f, 0.35f, 0, false));
    add(kGlass, cut({{-0.018f, -0.045f}, {0.022f, -0.03f}, {-0.004f, 0.055f}}, 0.008f, 0.002f, 0, 0, false));

    // Sheet metal curls as it tears.
    add(kPlate, cut({{-0.07f, -0.035f}, {-0.02f, -0.05f}, {0.03f, -0.035f}, {0.075f, -0.045f}, {0.07f, 0.03f}, {0.02f, 0.05f}, {-0.025f, 0.03f}, {-0.08f, 0.045f}}, 0.009f, 0.003f, 0.075f, 0, false));
    add(kPlate, cut({{-0.05f, -0.045f}, {0.045f, -0.05f}, {0.055f, 0.02f}, {0.01f, 0.055f}, {-0.055f, 0.03f}}, 0.009f, 0.003f, 0.06f, 0, false));
    const auto gear = [&](float radius, int teeth) {
        std::vector<float2> o;
        for (int i = 0; i < teeth; ++i)
            for (const auto& [r, a] : {std::pair{0.78f, 0.0f}, {1.0f, 0.12f}, {1.0f, 0.38f}, {0.78f, 0.50f}}) o.push_back(polar(radius * r, 2 * kPi * (float(i) + a) / float(teeth)));
        return cut(o, radius * 0.34f, radius * 0.05f, 0, -radius * 0.08f, false);
    };
    add(kGear, gear(0.075f, 9));
    add(kGear, gear(0.045f, 7));
    std::vector<float2> round;
    for (int i = 0; i < 14; ++i) round.push_back(polar(0.03f, 2 * kPi * float(i) / 14));
    add(kCoin, cut(round, 0.007f, 0.002f, 0, 0, true));

    add(kScrap, cut({{-0.05f, -0.06f}, {-0.015f, -0.05f}, {0.03f, -0.065f}, {0.055f, -0.02f}, {0.045f, 0.045f}, {0.0f, 0.06f}, {-0.05f, 0.04f}}, 0.006f, 0.002f, 0.07f, 0, true));
    add(kScrap, cut({{-0.04f, -0.035f}, {0.03f, -0.045f}, {0.045f, 0.02f}, {0.0f, 0.05f}, {-0.045f, 0.02f}}, 0.006f, 0.002f, 0.045f, 0, true));
    add(kPaper, cut({{-0.045f, -0.06f}, {0.045f, -0.06f}, {0.045f, 0.06f}, {-0.045f, 0.06f}}, 0.003f, 0.001f, 0.09f, 0, false));
    add(kPaper, cut({{-0.045f, -0.05f}, {0.03f, -0.055f}, {0.045f, 0.02f}, {0.01f, 0.03f}, {-0.02f, 0.055f}, {-0.045f, 0.03f}}, 0.003f, 0.001f, 0.06f, 0, false));
    add(kStraw, cut({{-0.0035f, -0.10f}, {0.0035f, -0.10f}, {0.0045f, 0.0f}, {0.0025f, 0.10f}, {-0.0025f, 0.10f}, {-0.0045f, 0.0f}}, 0.006f, 0.002f, 0, 0, false));
    add(kStraw, cut({{-0.0035f, -0.065f}, {0.0035f, -0.06f}, {0.004f, 0.065f}, {-0.004f, 0.06f}}, 0.006f, 0.002f, 0, 0, false));
    add(kLeaf, cut({{0.0f, -0.055f}, {0.016f, -0.03f}, {0.023f, 0.0f}, {0.015f, 0.032f}, {0.0f, 0.06f}, {-0.015f, 0.032f}, {-0.023f, 0.0f}, {-0.016f, -0.03f}}, 0.004f, 0.0015f, 0.03f, 0, true));

    add(kLump, build.rounded_box({0.105f, 0.085f, 0.095f}, 0.026f, 1));
    add(kLump, build.rounded_box({0.075f, 0.065f, 0.085f}, 0.020f, 1));
    add(kFluff, build.sphere(0.075f, 10));

    add(kConfetti, cut({{-0.018f, -0.027f}, {0.018f, -0.027f}, {0.018f, 0.027f}, {-0.018f, 0.027f}}, 0.0025f, 0.001f, 0.05f, 0, false));
    add(kConfetti, cut({{-0.007f, -0.045f}, {0.007f, -0.045f}, {0.007f, 0.045f}, {-0.007f, 0.045f}}, 0.0025f, 0.001f, 0.012f, 0, false));

    // A plump star with rounded points, like a sweet.
    std::vector<float2> star_shape;
    for (int i = 0; i < 50; ++i) {
        const float a = 2 * kPi * float(i) / 50, k = 0.5f + 0.5f * ph::cos(5 * (a - kPi / 2));
        star_shape.push_back(polar(0.1f * (0.50f + 0.50f * pow(k, 1.35f)), a));
    }
    add(kStar, cut(star_shape, 0.042f, 0.013f, 0, 0.012f, true));

    // Empty cartridges, a little larger than life so that they can be seen.
    const auto cartridge = [&](float length, float radius, float neck) {
        const float rim = radius * 0.16f;
        return build.turned({{0, 0, 0}, {radius, 0, rim}, {radius, rim * 2, 0}, {radius * 0.86f, rim * 2.6f, 0}, {radius * 0.97f, rim * 5, 0}, {radius * 0.95f, length * 0.74f, radius * 0.3f},
                             {neck, length * 0.84f, radius * 0.2f}, {neck, length, 0}, {neck * 0.8f, length, 0}, {neck * 0.75f, length * 0.5f, 0}, {0, length * 0.45f, 0}}, 12);
    };
    add(kSmallCase, cartridge(0.024f, 0.0062f, 0.0059f));
    add(kPistolCase, cartridge(0.042f, 0.0088f, 0.0084f));
    add(kRifleCase, cartridge(0.056f, 0.0068f, 0.0042f));
    add(kShotshell, build.turned({{0, 0.018f, 0}, {0.0122f, 0.018f, 0}, {0.0122f, 0.085f, 0.001f}, {0.0098f, 0.085f, 0}, {0.0095f, 0.03f, 0}, {0, 0.03f, 0}}, 12));
    add(kShotshell, build.turned({{0, 0, 0}, {0.0142f, 0, 0.001f}, {0.0142f, 0.004f, 0}, {0.0127f, 0.0045f, 0}, {0.0127f, 0.024f, 0.001f}, {0, 0.024f, 0}}, 12));

    substances_ = uint32_t(scene.materials.size());
    for (size_t form = 0; form < form_table().size(); ++form)
        for (const Substance& s : matter_of(int(form)).parts) paint(s);
    chip_materials_ = uint32_t(scene.materials.size());
    for (const Substance& s : chips_) paint(s);
    static const uint32_t papers[] = {0xE8507A, 0x22A699, 0xFFC23C, 0xE4502B, 0x2B63C6, 0xFFF4DE};
    for (size_t i = 0; i < std::size(papers); ++i) confetti[i] = paint({kConfetti, papers[i]}, 0.10f);
    star = paint({kStar, 0xFFC23C}, 0.35f);
    scene.materials[star].rough_coat = {0.38f, 0.8f, 0.12f, 0};
    brass = paint({kSmallCase, 0xE2A93B, true});
    shell_red = paint({kLump, 0xB8281F});
}

}  // namespace ph
