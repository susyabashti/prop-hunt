#include "input/controls.h"

namespace ph {
namespace {

constexpr float kMouseTurn = 0.0022f;     // Radians for one point of mouse travel at the standard speed.
constexpr float kStandardMouse = 4.6f, kStandardStick = 5.0f;
constexpr float kStickTurn = 3.2f;        // Radians a second at the standard speed, stick fully over.
constexpr float kStickRest = 0.12f;       // Sticks rarely return to exactly the middle.
constexpr float kTwice = 0.35f;           // Seconds between two presses that count as one after the other.

struct ActionInfo {
    const char* name;
    ActionGroup group;
    bool fixed;
    KeyPair keys;
};
const ActionInfo kActions[kActionCount] = {
    {"Move forward", ActionGroup::kEveryone, false, {Key::kW, Key::kUp, Key::kNone}},
    {"Move back", ActionGroup::kEveryone, false, {Key::kS, Key::kDown, Key::kNone}},
    {"Move left", ActionGroup::kEveryone, false, {Key::kA, Key::kLeft, Key::kNone}},
    {"Move right", ActionGroup::kEveryone, false, {Key::kD, Key::kRight, Key::kNone}},
    {"Jump", ActionGroup::kEveryone, false, {Key::kSpace, Key::kNone, Key::kPadBottom}},
    {"Sprint", ActionGroup::kEveryone, false, {Key::kShift, Key::kNone, Key::kPadL3}},
    {"Talk to your team", ActionGroup::kEveryone, false, {Key::kV, Key::kNone, Key::kPadUp}},
    {"See the scores", ActionGroup::kEveryone, false, {Key::kTab, Key::kNone, Key::kPadOptions}},
    {"Pause", ActionGroup::kEveryone, true, {Key::kEscape, Key::kNone, Key::kPadMenu}},

    {"Fire", ActionGroup::kHunter, false, {Key::kMouseLeft, Key::kNone, Key::kPadR2}},
    {"Aim", ActionGroup::kHunter, false, {Key::kMouseRight, Key::kNone, Key::kPadL2}},
    {"Reload", ActionGroup::kHunter, false, {Key::kR, Key::kNone, Key::kPadLeft}},
    {"Inspect your weapon", ActionGroup::kHunter, false, {Key::kF, Key::kNone, Key::kPadDown}},
    {"Primary weapon", ActionGroup::kHunter, false, {Key::k1, Key::kNone, Key::kPadWest}},
    {"Sidearm", ActionGroup::kHunter, false, {Key::k2, Key::kNone, Key::kPadEast}},
    {"Melee", ActionGroup::kHunter, false, {Key::k3, Key::kNone, Key::kPadR3}},
    {"Next weapon", ActionGroup::kHunter, false, {Key::kWheelDown, Key::kNone, Key::kPadTop}},
    {"Previous weapon", ActionGroup::kHunter, false, {Key::kWheelUp, Key::kNone, Key::kNone}},

    {"Lock in place", ActionGroup::kProp, false, {Key::kMouseRight, Key::kNone, Key::kPadL2}},
    {"Copy the prop you point at", ActionGroup::kProp, false, {Key::kE, Key::kNone, Key::kPadLeft}},
    {"Change to a random prop", ActionGroup::kProp, false, {Key::kR, Key::kNone, Key::kPadTop}},
    {"Drop a decoy", ActionGroup::kProp, false, {Key::kQ, Key::kNone, Key::kPadL1}},
    {"Flash", ActionGroup::kProp, false, {Key::kG, Key::kNone, Key::kPadR1}},
    {"Turn left on the spot", ActionGroup::kProp, false, {Key::kZ, Key::kNone, Key::kPadWest}},
    {"Turn right on the spot", ActionGroup::kProp, false, {Key::kX, Key::kNone, Key::kPadEast}},
    {"First prop", ActionGroup::kProp, true, {Key::k1, Key::kNone, Key::kNone}},
    {"Second prop", ActionGroup::kProp, true, {Key::k2, Key::kNone, Key::kNone}},
    {"Third prop", ActionGroup::kProp, true, {Key::k3, Key::kNone, Key::kNone}},
    {"Fourth prop", ActionGroup::kProp, true, {Key::k4, Key::kNone, Key::kNone}},

    {"Crouch and slide", ActionGroup::kHunter, false, {Key::kC, Key::kNone, Key::kPadRight}},
    {"Single shots or full auto", ActionGroup::kHunter, false, {Key::kB, Key::kNone, Key::kPadL1}},
};
const ActionInfo& info(Action a) { return kActions[size_t(a) < kActionCount ? size_t(a) : 0]; }

bool can_clash(Action a, Action b) {
    const ActionGroup x = group_of(a), y = group_of(b);
    return a != b && (x == y || x == ActionGroup::kEveryone || y == ActionGroup::kEveryone);
}

float2 stick(float2 v) {
    const float l = length(v);
    if (l < kStickRest) return {};
    return v * (min((l - kStickRest) / (1 - kStickRest), 1.f) / l);
}

}  // namespace

ActionGroup group_of(Action a) { return info(a).group; }
const char* name_of(Action a) { return info(a).name; }
bool fixed(Action a) { return info(a).fixed; }

Bindings standard_bindings() {
    Bindings b;
    for (size_t i = 0; i < kActionCount; ++i) b[i] = kActions[i].keys;
    return b;
}

Action rebind(Bindings& b, Action a, Key key) {
    if (key == Key::kNone || fixed(a)) return Action::kCount;
    Action lost = Action::kCount;
    for (size_t i = 0; i < kActionCount; ++i) {
        if (!can_clash(a, Action(i))) continue;
        KeyPair& k = b[i];
        if (k.keyboard != key && k.second != key && k.pad != key) continue;
        if (fixed(Action(i))) return Action(i);  // Escape always pauses, so nothing else can have it.
        if (k.keyboard == key) k.keyboard = k.second, k.second = Key::kNone;
        if (k.second == key) k.second = Key::kNone;
        if (k.pad == key) k.pad = Key::kNone;
        lost = Action(i);
    }
    KeyPair& mine = b[size_t(a)];
    if (is_pad(key)) mine.pad = key;
    else mine.keyboard = key, mine.second = mine.second == key ? Key::kNone : mine.second;
    return lost;
}

const char* label_of(Key k, PadBrand brand) {
    static const char* const letters[] = {"A", "B", "C", "D", "E", "F", "G", "H", "I", "J", "K", "L", "M", "N", "O", "P", "Q", "R", "S", "T", "U", "V", "W", "X", "Y", "Z",
                                          "0", "1", "2", "3", "4", "5", "6", "7", "8", "9"};
    if (k >= Key::kA && k <= Key::k9) return letters[size_t(k) - size_t(Key::kA)];
    const bool shapes = brand == PadBrand::kPlayStation;
    switch (k) {
        case Key::kSpace: return "Space";
        case Key::kReturn: return "Return";
        case Key::kEscape: return "Esc";
        case Key::kTab: return "Tab";
        case Key::kDelete: return "Delete";
        case Key::kShift: return "Shift";
        case Key::kControl: return "Control";
        case Key::kOption: return "Option";
        case Key::kCommand: return "Command";
        case Key::kCapsLock: return "Caps Lock";
        case Key::kUp: case Key::kPadUp: return "↑";
        case Key::kDown: case Key::kPadDown: return "↓";
        case Key::kLeft: case Key::kPadWest: return "←";
        case Key::kRight: case Key::kPadEast: return "→";
        case Key::kMinus: return "-";
        case Key::kEqual: return "=";
        case Key::kLeftBracket: return "[";
        case Key::kRightBracket: return "]";
        case Key::kSemicolon: return ";";
        case Key::kQuote: return "'";
        case Key::kComma: return ",";
        case Key::kPeriod: return ".";
        case Key::kSlash: return "/";
        case Key::kBackslash: return "\\";
        case Key::kGrave: return "`";
        case Key::kMouseLeft: return "Click";
        case Key::kMouseRight: return "Right click";
        case Key::kMouseMiddle: return "Middle click";
        case Key::kMouse4: return "Mouse 4";
        case Key::kMouse5: return "Mouse 5";
        case Key::kWheelUp: return "Wheel up";
        case Key::kWheelDown: return "Wheel down";
        // The interface draws the four shapes as icons with these names.
        case Key::kPadBottom: return shapes ? "pad-cross" : "A";
        case Key::kPadRight: return shapes ? "pad-circle" : "B";
        case Key::kPadLeft: return shapes ? "pad-square" : "X";
        case Key::kPadTop: return shapes ? "pad-triangle" : "Y";
        case Key::kPadL1: return shapes ? "L1" : "LB";
        case Key::kPadR1: return shapes ? "R1" : "RB";
        case Key::kPadL2: return shapes ? "L2" : "LT";
        case Key::kPadR2: return shapes ? "R2" : "RT";
        case Key::kPadL3: return "L3";
        case Key::kPadR3: return "R3";
        case Key::kPadMenu: return "Menu";
        case Key::kPadOptions: return shapes ? "Create" : "View";
        default: return "None";
    }
}

void ControlReader::handle(const InputEvent& e) {
    switch (e.what) {
        case InputEvent::What::kPress:
            device_ = is_pad(e.key) ? Device::kController : Device::kKeyboard;
            if (e.repeat || down_[size_t(e.key)]) break;
            fresh_.set(size_t(e.key));
            if (e.key != Key::kWheelUp && e.key != Key::kWheelDown) down_.set(size_t(e.key));  // A wheel is never held.
            break;
        case InputEvent::What::kRelease: down_.reset(size_t(e.key)); break;
        case InputEvent::What::kLook:
            look_ = look_ + e.by;
            device_ = Device::kKeyboard;
            break;
        case InputEvent::What::kScroll:
            if (std::fabs(e.by.y) > 0.5f) fresh_.set(size_t(e.by.y > 0 ? Key::kWheelUp : Key::kWheelDown));
            break;
        case InputEvent::What::kSticks:
            left_ = stick(e.at);
            right_ = stick(e.by);
            if (length(left_) + length(right_) > 0) device_ = Device::kController;
            break;
        case InputEvent::What::kLoseFocus: let_go(); break;
        case InputEvent::What::kPointer: break;
    }
}

bool ControlReader::down(Action a) const {
    const KeyPair& k = bindings[size_t(a)];
    auto is = [&](Key key) { return key != Key::kNone && (down_[size_t(key)] || fresh_[size_t(key)]); };
    return is(k.keyboard) || is(k.second) || is(k.pad);
}

// Held down, Sprint lasts as long as the key is down. Pressed twice in a row it goes on until the next press. On a
// controller one press is enough, and letting go of the stick ends it too, because nobody can hold a stick down for long.
bool ControlReader::runs(bool pressed, bool by_pad, bool standing) {
    if (pressed && runs_on_) {
        runs_on_ = false;
        stopped_ = true;
        since_sprint_ = 10;
    } else if (pressed && (by_pad || since_sprint_ < kTwice)) {
        runs_on_ = true;
        until_still_ = by_pad;
        since_sprint_ = 10;
    } else if (pressed) {
        since_sprint_ = 0;
    }
    if (!down(Action::kSprint)) stopped_ = false;
    if (until_still_ && standing && !pressed) runs_on_ = until_still_ = false;
    return runs_on_ || (down(Action::kSprint) && !stopped_);
}

void ControlReader::crouches(bool now) {
    if (now && !crouched_) {
        runs_on_ = until_still_ = false;
        latched_.reset(size_t(Action::kSprint));
    }
    crouched_ = now;
}

ControlState ControlReader::take(float seconds, bool as_prop, bool aiming, const StickHelp& help) {
    ControlState s;
    since_sprint_ = min(10.f, since_sprint_ + seconds);
    for (size_t i = 0; i < kActionCount; ++i) {
        const Action a = Action(i);
        if (group_of(a) == (as_prop ? ActionGroup::kHunter : ActionGroup::kProp)) {
            latched_.reset(i);
            continue;
        }
        const KeyPair& k = bindings[i];
        bool pressed = false;
        for (Key key : {k.keyboard, k.second, k.pad}) pressed = pressed || (key != Key::kNone && fresh_[size_t(key)]);
        s.pressed.set(i, pressed);
        const bool latches = tuning.press_once && (a == Action::kAim || a == Action::kLock || a == Action::kSprint);
        if (latches && pressed) latched_.flip(i);
        if (!latches) latched_.reset(i);
        s.held.set(i, latches ? latched_[i] : down(a));
    }
    auto pair = [&](Action a) { return s.is_held(a) ? 1.f : 0.f; };
    s.move = float2(pair(Action::kRight) - pair(Action::kLeft), pair(Action::kForward) - pair(Action::kBack)) + left_;
    if (length(s.move) > 1) s.move = s.move / length(s.move);
    const bool standing = length(s.move) < 0.1f;
    if (tuning.press_once) {
        if (standing) latched_.reset(size_t(Action::kSprint));  // Standing still ends a sprint.
        runs_on_ = stopped_ = false;
    } else {
        const Key pad_key = bindings[size_t(Action::kSprint)].pad;
        s.held.set(size_t(Action::kSprint), runs(s.is_pressed(Action::kSprint), pad_key != Key::kNone && fresh_[size_t(pad_key)], standing));
    }

    const float slow = aiming ? tuning.aim_speed : 1.f, mouse = kMouseTurn * tuning.mouse_speed / kStandardMouse;
    const float l = length(right_);  // Gentle near the middle, for fine aim.
    const float pad = kStickTurn * tuning.stick_speed / kStandardStick * seconds * mix(help.slow, 1.f, smoothstep(0.75f, 1.f, l));
    s.turn = {-look_.x * mouse - right_.x * l * pad, -look_.y * mouse + right_.y * l * pad * 0.7f};
    s.turn = s.turn * slow;
    if (tuning.flip_vertical) s.turn.y = -s.turn.y;
    if (l > 0.05f || length(left_) > 0.2f) s.turn = s.turn + help.follow;
    look_ = {};
    fresh_.reset();
    return s;
}

void ControlReader::let_go() {
    down_.reset();
    fresh_.reset();
    latched_.reset();
    runs_on_ = until_still_ = stopped_ = false;
    since_sprint_ = 10;
    look_ = left_ = right_ = {};
}

}  // namespace ph
