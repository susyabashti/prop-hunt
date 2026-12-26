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
        if (l->what.hunter < 0) l->stage = WeaponStage::load(content_, l->what.weapon, l->what.finish, l->error);
        else l->stage = HunterStage::load(content_, kind, l->what.weapon, l->what.finish, l->error);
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
    if (!on_show.anything()) {
        // Whatever is still loading is told to stop at once, and left to do so in its own time.
        if (loading_) loading_->stop = true;
        if (!loading_ || loading_->done) let_go();
        now_ = {};
        ui.hunter_shown = 0, ui.hunter_waits = false;
        return;
    }
    const Wanted wanted{on_show.hunter, on_show.weapon, on_show.finish};

    if (loading_ && !(loading_->what == wanted)) loading_->stop = true;
    // The same weapon stays while its next finish is painted, and then simply has it.
    const bool repainted = stage_ && shown_.hunter < 0 && wanted.hunter < 0 && shown_.weapon == wanted.weapon;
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
            stage_ = std::move(ready->stage);
            shown_ = wanted;
            if (!first_ && !ui.settings.reduce_motion) stage_->greet();
            first_ = false;
            seconds = 0;
        }
    }
    if (!loading_ && !(shown_ == wanted) && !(failed_ == wanted)) load(ui, wanted);

    if (stage_) {
        const bool stays = shown_ == wanted || (repainted && !(failed_ == wanted));
        fade_ = stays ? min(1.f, fade_ + seconds / kFadeIn) : max(0.f, fade_ - seconds / kFadeOut);
        stage_->advance(seconds);
        if (stays) view_ = on_show;  // What leaves does not turn back first.
        view_.screen = on_show.screen;
        if (shown_.hunter < 0) {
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
