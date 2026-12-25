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

StageView portrait_view(float head) {
    constexpr float kWide = 374;
    StageView v = picker_view({.hunter = 0, .turned = -9, .near = 0.74f, .screen = {510, 70, kWide, kWide * kHunterFaceSize.y / kHunterFaceSize.x}}, head);
    v.weapon = false;
    return v;
}

void HunterShow::load(const Interface& ui, const Wanted& what) {
    loading_ = std::make_unique<Loading>();
    loading_->what = what;
    loading_->thread = std::thread([this, l = loading_.get(), kind = ui.hunter_kinds[size_t(what.hunter)]] {
        l->stage = HunterStage::load(content_, kind, l->what.weapon, l->what.finish, l->error);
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
    if (on_show.hunter < 0) {
        // Whatever is still loading is told to stop at once, and left to do so in its own time.
        if (loading_) loading_->stop = true;
        if (!loading_ || loading_->done) let_go();
        now_ = {};
        ui.hunter_shown = 0;
        return;
    }
    const int weapon = ui.profile.loadout.weapon[0], finish = ui.profile.finish[weapon];
    Wanted wanted{on_show.hunter, weapon, {}};
    if (finish >= 0) wanted.finish = {.id = finish_table()[size_t(finish)].id, .wear = ui.profile.wear[weapon]};

    if (loading_ && !(loading_->what == wanted)) loading_->stop = true;
    if (loading_ && loading_->done && (loading_->stop || !stage_ || fade_ == 0)) {
        loading_->thread.join();
        const std::unique_ptr<Loading> ready = std::move(loading_);
        if (ready->stop) {
            // Someone else is wanted by now.
        } else if (!ready->prepared) {
            failed_ = wanted;
            ui.notify(ready->error.empty() ? "This Hunter could not be shown" : ready->error);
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
        fade_ = shown_ == wanted ? min(1.f, fade_ + seconds / kFadeIn) : max(0.f, fade_ - seconds / kFadeOut);
        stage_->advance(seconds);
        if (shown_ == wanted) turned_ = on_show.turned;
        on_show.turned = turned_;  // Those who leave do not turn back first.
        now_.light = stage_->show(picker_view(on_show, stage_->head()));
    }
    ui.hunter_shown = failed_ == wanted ? -1 : fade_;
}

void HunterShow::settle(Interface& ui) {
    for (update(ui, 0); ui.on_show().hunter >= 0 && (loading_ || (ui.hunter_shown >= 0 && ui.hunter_shown < 1)); update(ui, kFadeIn))
        while (loading_ && !loading_->done) std::this_thread::sleep_for(std::chrono::milliseconds(2));
}

}  // namespace ph
