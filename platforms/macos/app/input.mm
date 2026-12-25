#import "app/input.h"

#import <Carbon/Carbon.h>
#import <GameController/GameController.h>

namespace ph {

Key key_for(unsigned short code) {
    switch (code) {
        case kVK_ANSI_A: return Key::kA;
        case kVK_ANSI_B: return Key::kB;
        case kVK_ANSI_C: return Key::kC;
        case kVK_ANSI_D: return Key::kD;
        case kVK_ANSI_E: return Key::kE;
        case kVK_ANSI_F: return Key::kF;
        case kVK_ANSI_G: return Key::kG;
        case kVK_ANSI_H: return Key::kH;
        case kVK_ANSI_I: return Key::kI;
        case kVK_ANSI_J: return Key::kJ;
        case kVK_ANSI_K: return Key::kK;
        case kVK_ANSI_L: return Key::kL;
        case kVK_ANSI_M: return Key::kM;
        case kVK_ANSI_N: return Key::kN;
        case kVK_ANSI_O: return Key::kO;
        case kVK_ANSI_P: return Key::kP;
        case kVK_ANSI_Q: return Key::kQ;
        case kVK_ANSI_R: return Key::kR;
        case kVK_ANSI_S: return Key::kS;
        case kVK_ANSI_T: return Key::kT;
        case kVK_ANSI_U: return Key::kU;
        case kVK_ANSI_V: return Key::kV;
        case kVK_ANSI_W: return Key::kW;
        case kVK_ANSI_X: return Key::kX;
        case kVK_ANSI_Y: return Key::kY;
        case kVK_ANSI_Z: return Key::kZ;
        case kVK_ANSI_0: case kVK_ANSI_Keypad0: return Key::k0;
        case kVK_ANSI_1: case kVK_ANSI_Keypad1: return Key::k1;
        case kVK_ANSI_2: case kVK_ANSI_Keypad2: return Key::k2;
        case kVK_ANSI_3: case kVK_ANSI_Keypad3: return Key::k3;
        case kVK_ANSI_4: case kVK_ANSI_Keypad4: return Key::k4;
        case kVK_ANSI_5: case kVK_ANSI_Keypad5: return Key::k5;
        case kVK_ANSI_6: case kVK_ANSI_Keypad6: return Key::k6;
        case kVK_ANSI_7: case kVK_ANSI_Keypad7: return Key::k7;
        case kVK_ANSI_8: case kVK_ANSI_Keypad8: return Key::k8;
        case kVK_ANSI_9: case kVK_ANSI_Keypad9: return Key::k9;
        case kVK_Space: return Key::kSpace;
        case kVK_Return: case kVK_ANSI_KeypadEnter: return Key::kReturn;
        case kVK_Escape: return Key::kEscape;
        case kVK_Tab: return Key::kTab;
        case kVK_Delete: return Key::kDelete;
        case kVK_Shift: case kVK_RightShift: return Key::kShift;
        case kVK_Control: case kVK_RightControl: return Key::kControl;
        case kVK_Option: case kVK_RightOption: return Key::kOption;
        case kVK_Command: case kVK_RightCommand: return Key::kCommand;
        case kVK_CapsLock: return Key::kCapsLock;
        case kVK_UpArrow: return Key::kUp;
        case kVK_DownArrow: return Key::kDown;
        case kVK_LeftArrow: return Key::kLeft;
        case kVK_RightArrow: return Key::kRight;
        case kVK_ANSI_Minus: return Key::kMinus;
        case kVK_ANSI_Equal: return Key::kEqual;
        case kVK_ANSI_LeftBracket: return Key::kLeftBracket;
        case kVK_ANSI_RightBracket: return Key::kRightBracket;
        case kVK_ANSI_Semicolon: return Key::kSemicolon;
        case kVK_ANSI_Quote: return Key::kQuote;
        case kVK_ANSI_Comma: return Key::kComma;
        case kVK_ANSI_Period: return Key::kPeriod;
        case kVK_ANSI_Slash: return Key::kSlash;
        case kVK_ANSI_Backslash: return Key::kBackslash;
        case kVK_ANSI_Grave: return Key::kGrave;
        default: return Key::kNone;
    }
}

Key mouse_button(NSInteger n) {
    static const Key keys[] = {Key::kMouseLeft, Key::kMouseRight, Key::kMouseMiddle, Key::kMouse4, Key::kMouse5};
    return n >= 0 && n < 5 ? keys[n] : Key::kNone;
}

void PadReader::read(const Tell& tell) {
    GCController* controller = GCController.current;
    GCExtendedGamepad* pad = controller.extendedGamepad;
    uint32_t down = 0;
    if (pad) {
        brand_ = [controller.productCategory containsString:@"Dual"] ? PadBrand::kPlayStation : PadBrand::kLetters;
        GCControllerButtonInput* const buttons[] = {pad.buttonA, pad.buttonB, pad.buttonX, pad.buttonY, pad.dpad.up, pad.dpad.down, pad.dpad.left, pad.dpad.right,
                                                    pad.leftShoulder, pad.rightShoulder, pad.leftTrigger, pad.rightTrigger, pad.leftThumbstickButton, pad.rightThumbstickButton, pad.buttonMenu, pad.buttonOptions};
        for (int i = 0; i < 16; ++i) down |= uint32_t(buttons[i].pressed ? 1 : 0) << i;
    }
    for (uint32_t i = 0; i < 16; ++i)
        if ((down ^ down_) >> i & 1) tell({.what = down >> i & 1 ? InputEvent::What::kPress : InputEvent::What::kRelease, .key = Key(uint32_t(Key::kPadBottom) + i)});
    down_ = down;
    InputEvent sticks{.what = InputEvent::What::kSticks};
    if (pad) {
        sticks.at = {pad.leftThumbstick.xAxis.value, pad.leftThumbstick.yAxis.value};
        sticks.by = {pad.rightThumbstick.xAxis.value, pad.rightThumbstick.yAxis.value};
    }
    const bool moved = length(sticks.at) + length(sticks.by) > 0.01f;
    if (moved || moved_) tell(sticks);  // Once more when they return to the middle.
    moved_ = moved;
}

}  // namespace ph
