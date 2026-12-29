// The small pictures of the Hunters for the menus, and checks of the screens that draw a Hunter or a weapon live.
#pragma once
#import <Foundation/Foundation.h>

#include <string>
#include <vector>

namespace ph {

// Draws everyone's portrait into faces.png and their gloves into gloves.png, see kHunterFaces in ui/catalogue.h. True
// without pictures if this machine has no Apple GPU. The menus then show an icon instead.
bool make_hunter_pictures(const std::string& content, NSURL* folder);

// Opens the screen with each Hunter and looks whether they are there. The exit code of the app.
//   --screenshots FOLDER  keeps the pictures, one for each Hunter
//   --size 1440x900
int check_hunters(const std::vector<std::string>& arguments);
// The same for the closer look in the Loadout, with every weapon in three finishes.
int check_skins(const std::vector<std::string>& arguments);

}  // namespace ph
