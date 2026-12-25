// Turns what the screens show into words a voice can read out.
#pragma once
#include <string>
#include <string_view>

namespace ph {

// One thing to say. `at_once` ones answer what the player just did, so they cut off whatever is being said. An empty one
// only makes it quiet. The others wait until the voice is done.
struct SpokenLine {
    std::string text;
    bool at_once = false;
};

// Puts more words behind what is there, with one mark between them. Does nothing without words.
void add_words(std::string& line, std::string_view more, std::string_view between = ". ");
std::string count_of(int n, std::string_view one, std::string_view many);  // "1 Prop", "3 Props"
std::string place_of(int index, int count);        // "2 of 6"
std::string spoken_time(float seconds);            // "2 minutes 41 seconds"
std::string spelled(std::string_view letters);     // "K, 7, Q, F"
std::string spoken_key(std::string_view label);    // "up and down" for "↑ ↓", "Escape" for "Esc"
// Signs that only make sense to the eye become words: "4 v 4", "3 – 2", "85%", "9:58".
std::string for_the_ear(std::string_view text);

}  // namespace ph
