// What the menus say and show about each weapon, finish, form and map. How they behave in a match is
// in sim/.
#pragma once
#include <span>
#include <vector>

#include "sim/forms.h"
#include "sim/weapons.h"
#include "ui/draw.h"

namespace ph {

struct PictureFile {
    PictureId slot;
    const char* file;           // In content/ui/pictures, or drawn during the build for a form.
    float width, height;        // Its proportions.
};
std::span<const PictureFile> picture_files();
constexpr PictureId kNoPicture = 0;
constexpr PictureId kMenuPicture = 17;  // The village plaza behind the menus.
PictureId map_picture(MapId map);
PictureId form_picture(int form);
PictureId weapon_picture(int weapon);
PictureId finish_picture(int finish);
PictureId glove_picture(int glove);       // -1 for the Hunter's own pair.
PictureId glove_picture_in_hand(int glove);  // The same pair around a weapon, cut off at the right and at the bottom.
// The largest rectangle with the picture's proportions inside `room`.
Rect fit(PictureId picture, Rect room);
// The part of the picture that fills a room of this size, cut evenly on both sides. As left, top, right and bottom, 0 to 1.
float4 fill_part(PictureId picture, float2 room);

const char* form_name(int form);         // Short enough for a card. "Prop" when unknown.
const char* form_with_article(int form); // "a hay bale", for sentences.
const char* map_about(MapId map);

struct WeaponCard {
    const char* sort;                    // Rifle, SMG, Shotgun.
    const char* about;
    float damage, range, rate, control, speed;  // Bars, 0 to 1.
};
const WeaponCard& weapon_card(int weapon);
const std::vector<int>& weapons_for(WeaponSlot slot);  // Indexes into weapon_table(), in the order to show them.

// Painted and treated looks for one weapon.
struct Finish {
    const char* id;
    const char* name;
    const char* weapon;
    const char* sort;                    // "hand-painted mural"
    const char* about;
    Colour tray;                         // Behind its picture.
};
std::span<const Finish> finish_table();
int find_finish(std::string_view id);    // -1 when there is none.

// Painted and treated gloves. Any Hunter can wear any pair.
struct Glove {
    const char* id;
    const char* name;
    const char* cut;                     // "Field glove"
    const char* sort;                    // "custom paint job"
    const char* about;
    Colour tray;
};
std::span<const Glove> glove_table();
int find_glove(std::string_view id);     // -1 when there is none.
// What a Hunter wears until the player picks a pair. The name for the glove the functions above call -1.
extern const Glove kOwnGloves;
const Glove& glove(int index);           // -1 for the Hunter's own.

struct Condition {
    const char* name;
    const char* about;
    const char* about_gloves;
    float wear;                          // 0 factory new to 1 battle-scarred.
};
constexpr int kConditionCount = 4;
extern const Condition kConditions[kConditionCount];
int condition_of(float wear);            // Into kConditions.
inline const char* condition_name(float wear) { return kConditions[condition_of(wear)].name; }

}  // namespace ph
