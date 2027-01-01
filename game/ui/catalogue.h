// What the menus say and show about each weapon, finish, form and map. How they behave in a match is
// in sim/.
#pragma once
#include <span>
#include <string>
#include <string_view>
#include <vector>

#include "assets/skin.h"
#include "sim/forms.h"
#include "sim/honours.h"
#include "sim/weapons.h"
#include "ui/draw.h"

namespace ph {

struct PictureFile {
    PictureId slot;
    std::string file;           // In content/ui/pictures, or drawn during the build for a form.
    float width, height;        // Its proportions.
};
std::span<const PictureFile> picture_files();
// The pictures of gloves that show one Hunter: their own pair, and every pair around a weapon with their arms. Only the
// chosen Hunter's are ever on show, so they take the slots of the one before. Empty for a Hunter without any.
std::vector<PictureFile> pictures_of_hunter(std::string_view hunter);
std::vector<PictureFile> pictures_of_level(int level);  // Its badge, large. Loaded when it is about to be shown.
// The Props of one map. Every map puts its own in the same slots, so those of the map being played have to be loaded.
std::vector<PictureFile> pictures_of_map(MapId map);
constexpr PictureId kNoPicture = 0;
// For choosing a Hunter. These count back from the last slot.
constexpr PictureId kHunterOnShow = PH_UI_PICTURE_SLOTS - 1;    // As large as the screen, and drawn anew for every frame. See play/hunter_stage.h.
constexpr PictureId kHunterFaces = PH_UI_PICTURE_SLOTS - 2, kHunterGloves = PH_UI_PICTURE_SLOTS - 3;  // One of each Hunter, all in one picture.
constexpr PictureId kHunterPlace = PH_UI_PICTURE_SLOTS - 4, kHunterPlaceSoft = PH_UI_PICTURE_SLOTS - 5;  // Behind them, and the same out of focus.
constexpr PictureId kLogo = PH_UI_PICTURE_SLOTS - 6;             // The barrel and the game's name, on the main menu. Made by art/logo/make.py.
constexpr PictureId kLevelBadges = PH_UI_PICTURE_SLOTS - 7, kBarrelPicture = PH_UI_PICTURE_SLOTS - 8;  // One badge for each level, all in one picture, and what skins come in. Made by art/badges.
constexpr PictureId kEarnedBadges = PH_UI_PICTURE_SLOTS - 9, kWeaponBadges = PH_UI_PICTURE_SLOTS - 10, kYearBadges = PH_UI_PICTURE_SLOTS - 11;  // Made there too, and just as many in one.
constexpr PictureId kPropGifts = PH_UI_PICTURE_SLOTS - 12;  // What bursts out of decoys, and a barrel to try it on.
constexpr PictureId kLargeLevels = PH_UI_PICTURE_SLOTS - 14;  // Two slots: the badge of an even level, and that of an odd one.
constexpr PictureId kLight = PH_UI_PICTURE_SLOTS - 15, kLevelSeat = PH_UI_PICTURE_SLOTS - 16;  // The light of a new level, and what its badge is locked into. Made there too.
constexpr PictureId kLogoParts = PH_UI_PICTURE_SLOTS - 17;       // The logo in pieces, for ui/arrival.cpp. Made by art/logo/make.py too.
constexpr PictureId kSmokeFilm = PH_UI_PICTURE_SLOTS - 18;       // A cloud of the game's own smoke, one moment after another. Made by art/effects.
constexpr PictureId kBarrelSpin = PH_UI_PICTURE_SLOTS - 19;      // That barrel, turning. Made by art/badges.
constexpr PictureId kWantedPosters = PH_UI_PICTURE_SLOTS - 20;   // Their papers, portraits and stamp. Made by art/posters.
constexpr PictureId kBarrels = PH_UI_PICTURE_SLOTS - 21, kBarrelBadges = PH_UI_PICTURE_SLOTS - 22;  // One of each of progress/barrels.h. Made by art/barrels, and by art/badges.
constexpr PictureId kLastFreePicture = kBarrelBadges - 1;
constexpr int kHuntersAcross = 8;                                // In those pictures. Then follows the next row.
inline const float2 kHunterFaceSize = {384, 346}, kHunterGloveSize = {252, 204};  // Of one of them, in pixels.
PictureId map_picture(MapId map);
PictureId form_picture(int form);
PictureId weapon_picture(int weapon);
SkinChoice skin_choice(int finish, float wear);  // For the armory. -1 is a plain weapon.
SkinChoice glove_choice(int glove, float wear);  // The same. -1 is the Hunter's own pair.
// A picture, or a piece of one.
struct Cutout {
    PictureId picture = kNoPicture;
    float4 part = {0, 0, 1, 1};
    float shape = 0;                      // Its width for each point of height. 0 is that of the whole picture.
    Cutout(PictureId p = kNoPicture, float4 of = {0, 0, 1, 1}, float s = 0) : picture(p), part(of), shape(s) {}
};
Cutout level_badge(int level);
Cutout level_large(int level);             // The same, for the moment it is reached. Only there once pictures_of_level has been loaded.
Cutout mastery_badge(int level);          // The same one for every weapon.
Cutout earned_badge(Badge badge);         // Those of barrels too.
Cutout barrel_look(int barrel);           // A place in barrel_kinds(). -1 is the one of the logo.
Cutout year_badge(int year, int times);   // It is drawn anew for every year, and has other stones each time it is earned.
Cutout light_shafts();                    // Of kLight: shafts of light from the middle,
Cutout light_streak();                    // the streak that a bright light leaves in a film camera,
Cutout light_speck();                     // and something small that glows.
Cutout seat_steel();                      // Of kLevelSeat: the seat,
Cutout seat_collar();                     // and the brass in it that turns.
Cutout burst_look(int burst);             // One of what bursts out of a decoy: a place among the PropPart::kBurst, from 1.
Cutout poster_paper(int which);           // Three small ones, each a little different. -1 is the big one. With 18 points of room for the shadow.
Cutout poster_portrait(int kind);         // Of the Prop that is wanted, in ink: a place in poster_table().
Cutout poster_stamp();                    // For one that is done.
Cutout trial_barrel();                    // Every part of a Prop is tried out on it.
Cutout barrel_turned(float turns);        // The same, turned around its axis.
constexpr int kSmokeMoments = 23;         // The cloud of a new disguise, white, 30 for each second. As in tools/smoke_film.cpp,
constexpr float kSmokeWide = 2.5f, kSmokeHigh = 0.1f;  // which also says how many times the barrel's height each is wide, and how much of it its middle is higher.
Cutout smoke_moment(int which);           // The one after the last is a small cloud for lists.
Cutout weapon_look(int weapon, int finish);  // From the side, in a finish that fits it, or plain. Up to about 200 points wide. Empty when it does not fit.
// -1 is this Hunter's own pair. See pictures_of_hunter: not every Hunter has a picture of it, or of any pair in their hands.
PictureId glove_picture(int glove, std::string_view hunter);
PictureId glove_picture_in_hand(int glove, std::string_view hunter);  // The same pair around a weapon, cut off at the right and at the bottom.
// The largest rectangle with the picture's proportions inside `room`.
constexpr Rect kLogoRoom = {41.5f, 31.5f, 529, 220};             // On the main menu. The picture has room for its shadow, so the barrel starts at 56, 46.
Rect fit(PictureId picture, Rect room);
Rect fit(const Cutout& look, Rect room);
// One Hunter's piece of kHunterFaces or kHunterGloves, which hold `hunters` of them of this size, cut to fill `room`.
float4 hunter_piece(int hunter, int hunters, float2 size, float2 room);
// The part of the picture that fills a room of this size, cut evenly on both sides. As left, top, right and bottom, 0 to 1.
float4 fill_part(PictureId picture, float2 room);

const char* form_name(int form);         // Short enough for a card. "Prop" when unknown.
const char* form_with_article(int form); // "a hay bale", for sentences.
const char* map_about(MapId map);

struct WeaponCard {
    const char* about;
    float damage, range, rate, control, speed;  // Bars, 0 to 1.
};
const WeaponCard& weapon_card(int weapon);
struct CategoryWords {
    const char *many, *one;              // "Rifles", "Rifle"
};
const CategoryWords& category_words(WeaponCategory category);
const std::vector<int>& weapons_for(WeaponSlot slot);  // Indexes into weapon_table(), in the order to show them: by category.

// Painted and treated looks. Each is for one weapon, except the three that weapon levels bring: see progress/skins.h.
struct Finish {
    const char* id;
    const char* name;
    const char* weapon;                  // By id. The three for every weapon were made for this one.
    const char* sort;                    // "hand-painted mural"
    const char* about;
};
std::span<const Finish> finish_table();  // Add new ones at the end, here and in progress/skins.cpp.
int find_finish(std::string_view id);    // -1 when there is none.
// "AK-47 | Kraken’s Toll", the one way in which a weapon with a skin is written. Only "AK-47" below 0.
std::string skinned_name(int weapon, int finish);

// Painted and treated gloves. Any Hunter can wear any pair.
struct Glove {
    const char* id;
    const char* name;
    const char* cut;                     // "Field glove"
    const char* sort;                    // "custom paint job"
    const char* about;
};
std::span<const Glove> glove_table();
int find_glove(std::string_view id);     // -1 when there is none. Also what Profile calls the Hunter's own pair.

struct Condition {
    const char* name;
    float wear;                          // 0 factory new to 1 battle-scarred.
};
constexpr int kConditionCount = 4;
extern const Condition kConditions[kConditionCount];
int condition_of(float wear);            // Into kConditions.
inline const char* condition_name(float wear) { return kConditions[condition_of(wear)].name; }

}  // namespace ph
