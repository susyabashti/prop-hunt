#include "ui/hunter_show.h"

#include <chrono>

namespace ph {
namespace {
constexpr float kFadeIn = 0.22f, kFadeOut = 0.12f;  // Seconds.
}

StageView picker_view(const Interface::OnShow& on_show, float head) {
    constexpr float kMiddle = 704, kFeet = 846, kFace = 372, kHigh = 900;  // Points of the 1440 x 900 layout.
    constexpr float kFar = 2.36f, kCloser = 1.15f, kEye = 0.95f;           // Metres from top to bottom, and how much closer it comes.
    const float near = on_show.near, points = kHigh * (1 + kCloser * near) / kFar;  // For each metre.
    StageView v;
    v.turned = on_show.turned - 14;  // A little to the side looks more at ease.
    v.eye = mix(kEye, head - 0.12f, near);
    const float level = mix(kFeet - kEye * kHigh / kFar, kFace, near);  // Where that height is on the screen.
    const Rect& all = on_show.screen;
    v.left = (all.x - kMiddle) / points, v.right = (all.right() - kMiddle) / points;
    v.top = v.eye + (level - all.y) / points, v.bottom = v.eye + (level - all.bottom()) / points;
    return v;
}

WeaponStageView weapon_view(const Interface::OnShow& on_show, float3 size) {
    constexpr float kCloser = 1.35f;
    const Rect &all = on_show.screen, &room = on_show.room;
    const float points = min(room.w / size.z, room.h / size.y) * (1 + kCloser * on_show.near);  // For each metre.
    const float2 middle = room.centre();
    return {on_show.turned, on_show.tilted, on_show.light, (all.x - middle.x) / points, (all.right() - middle.x) / points,
            (middle.y - all.bottom()) / points, (middle.y - all.y) / points};
}

HandsStageView hands_view(const Interface::OnShow& on_show, float reach) {
    constexpr float kFromAbove = 0.7f;
    const Rect &all = on_show.screen, &window = on_show.room;
    // As wide as the usual screen. The window is lower than that, so most of what is left out is the sky above.
    const float height = window.w * 9 / 16, points = height / (2 * reach);  // For each metre, one metre from the eye.
    const float2 middle{window.centre().x, window.y + height * 0.5f - (height - window.h) * kFromAbove};
    return {on_show.light, (all.x - middle.x) / points, (all.right() - middle.x) / points, (middle.y - all.bottom()) / points, (middle.y - all.y) / points};
}

StageView portrait_view(float head) {
    constexpr float kWide = 374;
    StageView v = picker_view({.hunter = 0, .turned = -9, .near = 0.74f, .screen = {510, 70, kWide, kWide * kHunterFaceSize.y / kHunterFaceSize.x}}, head);
    v.weapon = false;
    return v;
}

void HunterShow::load(const Interface& ui, const Wanted& what) {
    loading_ = std::make_unique<Loading>();
    loading_->what = what;
    loading_->thread = std::thread([this, l = loading_.get(), kind = what.hunter < 0 ? HunterKind() : ui.hunter_kinds[size_t(what.hunter)]] {
        const Wanted& w = l->what;
        if (w.hunter >= 0) l->stage = HunterStage::load(content_, kind, w.weapon, w.finish, l->error);
        else if (w.in_hands) l->stage = HandsStage::load(content_, w.weapon, w.finish, w.gloves, w.arms, l->error, w.caught);
        else l->stage = WeaponStage::load(content_, w.weapon, w.finish, l->error, w.caught);
        if (l->stage && !l->stop) l->prepared = prepare_(*l->stage, l->stop, l->error);
        l->done = true;
    });
}

void HunterShow::let_go() {
    if (loading_) {
        loading_->stop = true;
        loading_->thread.join();
        loading_ = nullptr;
    }
    now_ = {};
    stage_ = nullptr;
    shown_ = failed_ = {};
    fade_ = 0;
    first_ = true;
}

void HunterShow::update(Interface& ui, float seconds) {
    Interface::OnShow on_show = ui.on_show();
    move_ = {};
    const auto moves = [&](Handled what) { move_ = {what, shown_.weapon}, heard_ = what != Handled::kPutAway; };
    if (!on_show.in_hands) {
        if (on_show.looks > looks_ && stage_ && on_show.hunter >= 0 && shown_.hunter == on_show.hunter && !ui.settings.reduce_motion) stage_->greet();
        looks_ = on_show.looks;
    }
    if (!on_show.anything()) {
        if (heard_) moves(Handled::kPutAway);
        // Whatever is still loading is told to stop at once, and left to do so in its own time.
        if (loading_) loading_->stop = true;
        if (!loading_ || loading_->done) let_go();
        now_ = {};
        ui.hunter_shown = 0, ui.hunter_waits = false;
        return;
    }
    Wanted wanted{on_show.hunter, on_show.weapon, on_show.finish, on_show.caught};
    if (on_show.in_hands) wanted.in_hands = true, wanted.arms = on_show.arms, wanted.gloves = on_show.gloves;

    if (loading_ && !(loading_->what == wanted)) loading_->stop = true;
    // The same weapon stays while its next finish is painted, and then simply has it.
    const bool repainted = stage_ && shown_.hunter < 0 && wanted.hunter < 0 && shown_.weapon == wanted.weapon && shown_.in_hands == wanted.in_hands;
    if (loading_ && loading_->done && (loading_->stop || !stage_ || fade_ == 0 || repainted)) {
        loading_->thread.join();
        const std::unique_ptr<Loading> ready = std::move(loading_);
        if (ready->stop) {
            // Someone else is wanted by now.
        } else if (!ready->prepared) {
            failed_ = wanted;
            ui.notify(!ready->error.empty() ? ready->error : wanted.hunter < 0 ? "This weapon could not be shown" : "This Hunter could not be shown");
        } else {
            now_ = {ready->stage.get(), ready->prepared, {}};
            const bool goes_on = repainted && wanted.in_hands;
            if (goes_on) static_cast<HandsStage&>(*ready->stage).go_on_from(static_cast<const HandsStage&>(*stage_));
            stage_ = std::move(ready->stage);
            shown_ = wanted;
            if (!first_ && !goes_on && looks_ == on_show.looks && !ui.settings.reduce_motion) {
                stage_->greet();
                if (wanted.in_hands) moves(Handled::kDrawn);
            }
            first_ = false;
            seconds = 0;
        }
    }
    if (!loading_ && !(shown_ == wanted) && !(failed_ == wanted)) load(ui, wanted);

    if (stage_) {
        const bool stays = shown_ == wanted || (repainted && !(failed_ == wanted));
        fade_ = stays ? min(1.f, fade_ + seconds / kFadeIn) : max(0.f, fade_ - seconds / kFadeOut);
        if (!stays && heard_) moves(Handled::kPutAway);
        if (stays && looks_ != on_show.looks) {
            looks_ = on_show.looks;
            static_cast<HandsStage&>(*stage_).look_over(on_show.shows);
            moves(on_show.shows ? Handled::kShown : Handled::kInspected);
        }
        stage_->advance(seconds);
        if (stays) view_ = on_show;  // What leaves does not turn back first.
        view_.screen = on_show.screen;
        if (shown_.in_hands) {
            auto& hands = static_cast<HandsStage&>(*stage_);
            now_.light = hands.show(hands_view(view_, hands.reach()));
            const Rect &all = view_.screen, &window = view_.room;
            now_.seen = {(window.x - all.x) / all.w, (window.y - all.y) / all.h, window.w / all.w, window.h / all.h};
        } else if (shown_.hunter < 0) {
            auto& weapon = static_cast<WeaponStage&>(*stage_);
            now_.light = weapon.show(weapon_view(view_, weapon.size()));
        } else {
            auto& hunter = static_cast<HunterStage&>(*stage_);
            now_.light = hunter.show(picker_view(view_, hunter.head()));
        }
    }
    ui.hunter_shown = failed_ == wanted ? -1 : fade_;
    ui.hunter_waits = !(shown_ == wanted) && !(failed_ == wanted);
}

void HunterShow::settle(Interface& ui) {
    for (update(ui, 0); ui.on_show().anything() && (loading_ || (ui.hunter_shown >= 0 && ui.hunter_shown < 1)); update(ui, kFadeIn))
        while (loading_ && !loading_->done) std::this_thread::sleep_for(std::chrono::milliseconds(2));
}

}  // namespace ph
