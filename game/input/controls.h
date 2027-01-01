// Turns keys, mouse and controller into what the player wants to do. Each platform reports raw
// events with the names below. Which key does what, holding or pressing once, and speeds live here,
// so they are the same everywhere.
#pragma once
#include <array>
#include <bitset>
#include <cstdint>
#include <string>
#include <vector>

#include "core/math.h"

namespace ph {

// Everything that can be pressed. Letters and digits are named by their place on a US keyboard.
enum class Key : uint8_t {
    kNone,
    kA, kB, kC, kD, kE, kF, kG, kH, kI, kJ, kK, kL, kM, kN, kO, kP, kQ, kR, kS, kT, kU, kV, kW, kX, kY, kZ,
    k0, k1, k2, k3, k4, k5, k6, k7, k8, k9,
    kSpace, kReturn, kEscape, kTab, kDelete, kShift, kControl, kOption, kCommand, kCapsLock,
    kUp, kDown, kLeft, kRight,
    kMinus, kEqual, kLeftBracket, kRightBracket, kSemicolon, kQuote, kComma, kPeriod, kSlash, kBackslash, kGrave,
    kMouseLeft, kMouseRight, kMouseMiddle, kMouse4, kMouse5, kWheelUp, kWheelDown,
    // Controller buttons by position: bottom is ✕ on one brand and A on another.
    kPadBottom, kPadRight, kPadLeft, kPadTop,
    kPadUp, kPadDown, kPadWest, kPadEast,
    kPadL1, kPadR1, kPadL2, kPadR2, kPadL3, kPadR3, kPadMenu, kPadOptions,
    kCount
};
constexpr size_t kKeyCount = size_t(Key::kCount);
constexpr bool is_pad(Key k) { return k >= Key::kPadBottom && k < Key::kCount; }
constexpr bool starts_a_shortcut(Key k) { return k >= Key::kShift && k <= Key::kCapsLock; }  // Held for another key. By itself it asks for nothing.
constexpr bool is_mouse(Key k) { return k >= Key::kMouseLeft && k <= Key::kWheelDown; }

enum class Device : uint8_t { kKeyboard, kController };
enum class PadBrand : uint8_t { kPlayStation, kLetters };  // Shapes, or A B X Y.

struct InputEvent {
    enum class What : uint8_t {
        kPress,      // `key` went down. `repeat` when the system repeats a held key.
        kRelease,    // `key` came up.
        kPointer,    // The pointer is at `at`, in pixels from the top left.
        kLook,       // The mouse moved by `by` points while it belongs to the match.
        kScroll,     // `by` in points. Positive y moves the content down.
        kSticks,     // `at` is the left stick and `by` the right one, each -1 to 1, up positive.
        kLoseFocus,  // Another app came to the front. Everything held is let go.
    };
    What what = What::kPress;
    Key key = Key::kNone;
    bool repeat = false;
    float2 at, by;
};

enum class Action : uint8_t {
    kForward, kBack, kLeft, kRight, kJump, kSprint, kTalk, kScores, kPause,
    // As a Hunter.
    kFire, kAim, kReload, kInspect, kPrimary, kSidearm, kMelee, kNextWeapon, kPreviousWeapon,
    // As a Prop.
    kLock, kCopy, kChangeForm, kDecoy, kFlash, kTurnLeft, kTurnRight,
    kChoose1, kChoose2, kChoose3, kChoose4,
    // Settings files number these, so whatever is new goes last.
    kSlide, kFireMode,
    kCount
};
constexpr size_t kActionCount = size_t(Action::kCount);

// Which page of the controls screen an action is on. Two actions may share a key only when they are
// never used together, as Fire and Lock are.
enum class ActionGroup : uint8_t { kEveryone, kHunter, kProp };
ActionGroup group_of(Action a);
const char* name_of(Action a);       // "Lock in place"
bool fixed(Action a);                // Cannot be changed by the player.

struct KeyPair {
    Key keyboard = Key::kNone, second = Key::kNone, pad = Key::kNone;
};
using Bindings = std::array<KeyPair, kActionCount>;
Bindings standard_bindings();
// Gives `a` this key and takes it away from any action it would clash with. Returns that action, or kCount.
Action rebind(Bindings& b, Action a, Key key);

// Short name for a key as shown on a key chip: "Right click", "Esc", "L2".
const char* label_of(Key k, PadBrand brand = PadBrand::kPlayStation);

struct ControlTuning {
    float mouse_speed = 4.6f;        // 1 to 10
    float stick_speed = 5.0f;        // 1 to 10
    float aim_speed = 0.8f;          // Slower while aiming.
    bool flip_vertical = false;
    bool press_once = false;         // Aim, lock and sprint stay on until pressed again.
};

// What the player asks for during one frame of a match. The game reads this and nothing else.
struct ControlState {
    float2 move;                     // x right, y forward, each -1 to 1.
    float2 turn;                     // Radians since the last frame. x left is positive, y up is positive.
    std::bitset<kActionCount> held, pressed;  // Pressed is true for one frame.
    bool is_held(Action a) const { return held[size_t(a)]; }
    bool is_pressed(Action a) const { return pressed[size_t(a)]; }
};

// What aim help does to the right stick of a controller during one frame. play/aim_help.h works it out.
struct StickHelp {
    float slow = 1;                  // It turns at this share of its speed, unless it is pushed all the way.
    float2 follow;                   // Radians to turn along while a stick is held. Like ControlState::turn.
};

class ControlReader {
public:
    Bindings bindings = standard_bindings();
    ControlTuning tuning;

    void handle(const InputEvent& e);
    // Everything since the last call. `seconds` is the time that passed, for the sticks.
    ControlState take(float seconds, bool as_prop, bool aiming = false, const StickHelp& help = {});
    void let_go();                   // Drops everything held, for example when a menu opens.
    void crouches(bool now);         // Whether you are crouched. Going down ends a run that goes on by itself.
    Device last_device() const { return device_; }
    void set_last_device(Device d) { device_ = d; }

private:
    bool down(Action a) const;
    std::bitset<kKeyCount> down_, fresh_;
    bool runs(bool pressed, bool by_pad, bool standing);
    std::bitset<kActionCount> latched_;
    float since_sprint_ = 10;        // Seconds since Sprint was pressed.
    bool runs_on_ = false;           // Pressed twice, so it goes on by itself,
    bool until_still_ = false;       // on a controller only until the stick is let go.
    bool stopped_ = false;           // The press that ended it is still down.
    bool crouched_ = false;
    float2 look_, left_, right_;
    Device device_ = Device::kKeyboard;
};

}  // namespace ph
