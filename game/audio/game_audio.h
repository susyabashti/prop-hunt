// All the sound of the game behind one door. The app opens it, calls one of the frame functions once a
// frame, and lets its sound output call render() from the system's own sound thread.
#pragma once
#include <memory>
#include <string>
#include <string_view>

#include "audio/breathing.h"
#include "audio/match_sounds.h"
#include "audio/menu_sounds.h"
#include "audio/talk.h"
#include "play/hunters.h"
#include "play/session.h"
#include "ui/settings.h"

namespace ph {

class GameAudio {
public:
    GameAudio();

    // `content` is the content folder. Returns false when there are no sounds. The game then goes on in silence.
    bool open(const std::string& content, std::string& error);

    // Call one of these every frame, on the main thread.
    void in_menus(const Settings& settings, float seconds);
    void in_match(const Settings& settings, const Session& session, float seconds);

    // Then this, in the menus and in a match: buttons, sliders, the lobby and the test whistle.
    void interface(const MenuSounds::Frame& frame, float seconds);
    // And what HunterShow::move() says.
    void hands(Handled what, int weapon) { match_.in_menu(what, weapon); }
    // One sound of the interface by its name, such as "press". content/audio/sounds.json has them all.
    void interface(std::string_view name, int take = -1, float db = 0);
    // For the sound settings: whistles from the left, ahead, the right, behind and above.
    void test_whistle();
    float testing() const { return testing_; }   // Seconds left of it.

    bool music_waits = false;                    // For the opening to be over.
    bool reading = false;                        // A voice reads the menus aloud, so the music makes room for it.

    // Talking to your team, and hearing them. Call one of these every frame as well, before the ones above: the first in
    // a match and its lobby, with whether the key for it is down, and the second everywhere else.
    // While wants_microphone(), the platform hands what the microphone hears to my_voice().feed(), from any one thread.
    void talk(const Settings& settings, Session& session, bool held, float seconds);
    void no_talk() { mine_.stop(), theirs_.silence(), hush_ = 1; }
    bool wants_microphone() const { return mine_.wants_microphone(); }
    MyVoice& my_voice() { return mine_; }

    // Fills `frames` pairs of left and right samples, 48,000 a second. From any one thread.
    void render(float* out, int frames) { mixer_->render(out, frames); }

    SoundBank& bank() { return bank_; }
    Mixer& mixer() { return *mixer_; }
    Voices& voices() { return voices_; }
    Music& music() { return music_; }
    MatchSounds& match() { return match_; }

private:
    void set_levels(const Settings& settings, float beds, float music);
    float room_for_words(float seconds);         // How loud the music may be beside whoever is talking.
    void leave_match();
    void breathe(const Session& session, float seconds);

    SoundBank bank_;
    MyVoice mine_;
    TheirVoices theirs_;
    std::vector<Talk> said_;
    float hush_ = 1, quiet_ = 1;                 // The music makes room for voices, and for reading aloud.
    std::unique_ptr<Mixer> mixer_;
    Voices voices_;
    Music music_;
    MatchSounds match_;
    std::vector<OnFoot> hunters_;
    Breathing breathing_;
    std::vector<Runner> runners_;
    std::vector<HunterKind> kinds_;              // Who has which voice.
    MenuSounds menus_;
    std::string content_;
    MapFile map_;
    bool playing_ = false;
    float levels_[kBuses];
    float testing_ = 0;
};

// How loud a slider makes things. At `usual`, where it stands at first, sounds are as they were mixed.
float slider(float value, float usual);

}  // namespace ph
