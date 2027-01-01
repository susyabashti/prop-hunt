// Everything the Mac needs to run the shared interface: its letters and pictures, where settings are
// kept, and the state it shows. The window and the picture-taking tools both use this.
#pragma once
#import <Metal/Metal.h>

#include <array>
#include <atomic>
#include <functional>
#include <memory>
#include <optional>
#include <string>

#import "app/pad_rumble.h"
#import "audio/microphone.h"
#import "audio/sound_output.h"
#import "audio/system_voice.h"
#import "metal/hunter_renderer.h"
#import "metal/ui_renderer.h"
#include "audio/game_audio.h"
#include "play/aim_help.h"
#include "ui/hunter_show.h"
#include "ui/interface.h"
#include "network/account.h"
#include "ui/match_flow.h"
#include "ui/sample_match.h"

namespace ph {

class InterfaceHost {
public:
    // `content` is the folder with the Hunters, among other things.
    static std::unique_ptr<InterfaceHost> create(id<MTLDevice> device, MTLPixelFormat output, const std::string& content, std::string& error);

    // Lets the menus start real matches. Without this they show the sample match.
    // `account` is the player's on our servers, or null in a game without any.
    void connect(MatchServices services, std::unique_ptr<OurAccount> account);
    // The way into a match and back. Null while the sample is on show.
    MatchFlow* flow() const { return sampling_ ? nullptr : flow_.get(); }

    // One of the designed screens with sample players, for looking at it. False if there is none with that name.
    bool show_sample(std::string_view name, bool hold);
    void show_game();                // Back from there to the main menu.

    // Lets the game be heard. Without `aloud` everything runs as usual and only silence reaches the speakers,
    // for the tests. The tools that take pictures never call this.
    void start_sound(const std::string& content, bool aloud);
    float loudest_sound() { return loudest_.exchange(0); }  // Without `aloud`: since the last time, 0 to 1.
    bool can_be_heard() const { return output_ != nullptr; }
    GameAudio* audio() { return audio_.get(); }
    int lines_read() const { return voice_ ? voice_->begun() : 0; }  // How much was read aloud.

    // From the last time, with what the player has earned. New settings suit the system's accessibility settings.
    // `everything` lets the player use every skin and Hunter, for trying them out.
    // `account` is what was kept of their account on our servers, empty for somebody new. Without our servers there is none.
    void load_settings(bool everything, const std::optional<std::string>& account);
    // What the player had on the last time. Can be called before there is an interface, on any thread.
    static Profile saved_profile(const std::vector<HunterKind>& hunters, bool everything, const std::optional<std::string>& account);
    static Settings saved_settings();  // The same for these.
    void save_settings() const;

    void handle(const InputEvent& e);
    // Works out one frame of the interface and returns what the player wants to do in the match.
    ControlState update(float seconds, float2 pixels);
    // Only draws the interface for these states, without anyone to use it.
    void show(float seconds, float2 pixels, const MenuState& menus, const HudState& match);
    void finish_loading() { hunter_show_->settle(*interface_); }  // Whatever the screen still waits for. For taking pictures.
    Overlay* overlay() { return drawing_.get(); }
    // Draws a frame with the picture that covers all of the world. False when there is none, and the world is to be drawn.
    bool draw_behind(Renderer& renderer, id<MTLTexture> target, id<CAMetalDrawable> drawable, std::function<void(const FrameTiming&)> done);

    Interface& interface() { return *interface_; }
    const MenuState& menu() const { return flow() ? flow_->menu() : sample_->menu(); }
    const HudState& hud() const { return flow() ? flow_->hud() : sample_->hud(); }
    void set_frame_rate(int frames_a_second);
    void files_were_changed() { changed_files_ = true; }  // By somebody else than us. That ends the game.
    void set_display(int hz, bool bright) { displays_hz_ = hz, display_is_bright_ = bright; }  // How often it refreshes, and whether it can show more than white.
    double seconds_to_build() const { return build_seconds_; }  // Main thread time for the last frame.

    std::function<void()> quit;      // Called when the player chooses Quit.

private:
    void load_pictures_of(const std::string& hunter);
    void load_pictures_of(MapId map);
    void load_large_levels();
    void draw_hunter(id<MTLCommandBuffer> commands, uint32_t slot);
    void open_output();
    void play_sounds(const std::vector<Request>& asked, float seconds);
    void read_aloud();
    void use_microphone();
    void vibrate(const Session* match, float seconds);
    void turn_off_voice(std::string why);
    void save_progress() const;
    MenuState& own_menu() { return flow() ? flow_->menu() : sample_->menu(); }

    NSData* atlas_bytes_;
    Atlas atlas_;
    std::unique_ptr<UiRenderer> drawing_;
    std::unique_ptr<Interface> interface_;
    HunterRenderer hunter_renderer_;
    std::unique_ptr<HunterShow> hunter_show_;  // After the renderer, which it uses until it is gone.
    id<MTLTexture> hunter_picture_;
    std::string pictured_hunter_;              // Whose gloves and arms are loaded.
    std::optional<MapId> pictured_map_;     // And whose Props.
    std::array<int, 2> pictured_levels_ = {};  // Which levels have their large badges there: an even one and an odd one.
    float2 pixels_;
    std::unique_ptr<SampleMatch> sample_;
    std::unique_ptr<OurAccount> account_;      // Or null. Then this Mac keeps what the player has earned.
    std::unique_ptr<MatchFlow> flow_;          // It asks the account for its key.
    Progress earned_;                          // The player's own, while the sample shows somebody else's.
    std::string computer_;
    bool changed_files_ = false;
    int displays_hz_ = 60;
    bool display_is_bright_ = false, can_make_frames_ = false;
    ControlReader controls_;
    AimHelp aim_help_;
    Rumble rumble_;
    PadRumble pad_rumble_;
    float vibration_ = -1;                     // The setting, as it was last felt.
    bool was_in_match_ = false;
    bool pointer_was_wanted_ = true, saves_ = false, sampling_ = true;
    double build_seconds_ = 0;
    std::atomic<float> loudest_{0};
    bool aloud_ = false;
    std::string no_output_;                    // Why nothing can be heard.
    std::unique_ptr<GameAudio> audio_;
    std::unique_ptr<SystemVoice> voice_;       // Once there is something to read aloud.
    std::unique_ptr<Microphone> microphone_;   // Once somebody talks.
    bool asking_ = false, may_listen_ = false;
    std::shared_ptr<bool> here_ = std::make_shared<bool>(true);  // For answers that come later than the end of this.
    std::unique_ptr<SoundOutput> output_;      // Last, so that it is gone before what it plays.
};

}  // namespace ph
