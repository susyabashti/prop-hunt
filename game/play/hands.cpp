#include "play/hands.h"

#include <algorithm>

#include "sim/actor.h"

namespace ph {
namespace {

bool is_hand(const ModelPart& p) { return p.name.ends_with("-arm") || p.name.ends_with("-glove"); }
bool is_magazine(const ModelPart& p) { return p.name == "magazine" || p.name == "rounds"; }
bool is_spare(const ModelPart& p) { return p.name == "spare" || p.name == "spare-rounds"; }

// When a clip has done what it is for, and the weapon can be used again.
float over(const Clip& clip) {
    for (const ClipEvent& e : clip.events)
        if (e.name == "ready") return e.time;
    return clip.length;
}

}  // namespace

Hands::Hands(Scene& scene, uint32_t model, const BendRoom* room)
    : model_(scene.models[model].model.get()), puppet_(add_puppet(scene, model, float4x4(), PuppetKind::kInHand, room)), carry_(*model_, Stance::rest(model_->nodes)), recoil_(*model_), open_nodes_(model_->nodes) {
    if (const Clip* last = model_->find_clip("fire-last")) {
        Stance end = Stance::rest(model_->nodes);
        end.mix_in(*last, last->length, 1, model_->nodes);
        for (size_t n = 0; n < open_nodes_.size(); ++n) open_nodes_[n].rest = end.joints[n];
    }
    const auto lever = std::find_if(model_->nodes.begin(), model_->nodes.end(), [](const Node& n) { return n.name == "selector"; });
    if (const Clip* over = model_->find_clip("to-auto"); over && lever != model_->nodes.end()) {
        selector_ = int(lever - model_->nodes.begin());
        Stance end = Stance::rest(model_->nodes);
        end.mix_in(*over, over->length, 1, model_->nodes);
        on_single_ = lever->rest, on_auto_ = end.joints[size_t(selector_)];
    }
    head_ = model_->find_node("head");
    // A skeleton on its own has its fingers spread. The first moment of `inspect` is where every other clip begins and ends.
    auto still = std::make_shared<Clip>();
    if (const Clip* look = model_->find_clip("inspect")) {
        still->tracks = look->tracks;
        for (Track& t : still->tracks) {
            std::vector<float> first(size_t(t.width));
            t.sample(0, first.data());
            t.between = Track::Between::kLinear;
            t.times = {0};
            t.values = std::move(first);
        }
    }
    resting_ = std::move(still);
    rest_ = Stance::rest(model_->nodes);
    rest_.mix_in(*resting_, 0, 1, model_->nodes);
    carry_ = Carry(*model_, rest_);
    rest();
}

void Hands::rest(float fade) { player_.play(*resting_, false, fade); }

float Hands::field_of_view() const {
    if (model_->held_view <= 0) return CameraPose().hand_field_of_view;
    return 2 * atan2(tan(radians(model_->held_view) / 2) * 16 / 9, 1) * 180 / kPi;
}

bool Hands::start(std::string_view name, float fade, bool can_cut_short, float from) {
    const Clip* clip = model_->find_clip(name);
    if (!clip) return false;
    open_ = empty_;
    player_.play(*clip, false, fade, from);
    without_ = spare_ = false;
    held_from_ = 0;
    shells_ = last_shell_in_ = false;
    ready_ = can_cut_short;
    return true;
}

bool Hands::shoot(bool last) {
    const char* const name = auto_ && !last && model_->find_clip("fire-auto") ? "fire-auto" : "fire";
    const Clip* clip = model_->find_clip(name);
    const bool worked = clip && std::any_of(clip->events.begin(), clip->events.end(), [](const ClipEvent& e) { return e.name == "ready"; });
    const bool shown = (last && start("fire-last", 0.03f, !worked)) || start(name, 0.03f, !worked);
    empty_ = last;
    since_shot_ = 0;
    recoil_.shot();
    return shown;
}

const Clip* Hands::reload_clip(std::string_view which) const {
    for (int style : {style_, 0})
        if (const Clip* clip = model_->find_clip(kReloadClips[style] + std::string(which))) return clip;
    return nullptr;
}

bool Hands::load(Load how, int style) {
    style_ = style >= 0 && style < kReloadStyles ? style : 0;
    rounds_left_ = how != Load::kEmpty;
    const Clip *shell = reload_clip(), *first = reload_clip("-start"), *empty = reload_clip("-empty");
    if (how == Load::kEmpty && empty) return start(empty->name, 0.12f, false);
    if (!shell || !first) return shell && start(shell->name, 0.12f, false);
    if (shells_) {
        last_shell_in_ = false;
        player_.then(*shell);
        return true;
    }
    if (how == Load::kNextShell) {
        start(shell->name, 0.12f, false);
    } else {
        start(first->name, 0.12f, false);
        player_.then(*shell);
    }
    return shells_ = true;
}

// The gun has what it was being loaded with. The hands put it back when no other shell follows.
void Hands::loaded() {
    empty_ = open_ = false;
    last_shell_in_ = shells_;
}

void Hands::act(const Event& e, const Actor& me) {
    const bool out = me.weapon().magazine > 0 && me.loaded[me.slot] == 0;
    switch (e.what) {
        case What::kDraw: empty_ = out, start("draw", 0, false); break;
        case What::kInspect: look_over(e.amount); break;
        case What::kFireMode: auto_ = e.amount, start(auto_ ? "to-auto" : "to-single", 0.06f, false); break;
        case What::kShot: shoot(out); break;
        case What::kSwing: shoot(false); break;
        case What::kReload: load(e.amount == 2 ? Load::kNextShell : e.amount == 1 ? Load::kEmpty : Load::kRoundLeft, int(e.seed)); break;
        case What::kReloaded: loaded(); break;
        default: break;
    }
}

void Hands::use(const Weapon& weapon) {
    weapon_ = &weapon;
    rounds_ = weapon.magazine;
    between_shots = 60 / weapon.shots_per_minute;
}
bool Hands::draw() { return start("draw", 0, false); }
bool Hands::fire() {
    const bool cut_in = shells_ && rounds_ > 0;
    if ((!ready_ && !cut_in) || since_shot_ < between_shots) return false;
    const bool counted = weapon_ && weapon_->magazine;
    if (counted && rounds_ == 0) {
        reload();
        return false;
    }
    if (counted) --rounds_;
    return shoot(counted && rounds_ == 0);
}
bool Hands::reload(int style) {
    if (!ready_ || shells_ || (weapon_ && rounds_ == weapon_->magazine)) return false;
    return load(weapon_ && rounds_ == 0 ? Load::kEmpty : Load::kRoundLeft, style);
}
bool Hands::inspect() { return ready_ && !shells_ && start("inspect", 0.2f, true); }
void Hands::look_over(bool show) { (show && start("show", 0.2f, true)) || start("inspect", 0.2f, true); }

void Hands::join_in(std::string_view name, float done) {
    player_ = ClipPlayer();
    empty_ = open_ = shells_ = last_shell_in_ = false;
    ready_ = true;
    since_shot_ = 100;
    const Clip* clip = name.empty() ? nullptr : model_->find_clip(name);
    if (!clip) return rest();
    join(*clip, done, 0);
}

void Hands::join(const Clip& clip, float done, float fade) {
    start(clip.name, fade, false, over(clip) * saturate(done));
    for (const ClipEvent& e : clip.events)
        if (e.time <= player_.time()) see(e);
}

void Hands::join_reload(const Actor& me) {
    style_ = min(int(me.reload_style), kReloadStyles - 1);
    const Clip* clip = me.loaded[me.slot] == 0 ? reload_clip("-empty") : nullptr;
    clip = clip ? clip : reload_clip();
    join_in(clip ? clip->name : std::string_view(), reload_done(me));
}

void Hands::agree(const Actor& me) {
    auto_ = fires_on(me);
    // Shell by shell the next one is right again.
    if (me.reload_left <= 0 || me.reload_style == style_ || shells_ || ready_ || !clip()->name.starts_with("reload")) return;
    style_ = min(int(me.reload_style), kReloadStyles - 1);
    const Clip* right = reload_clip(clip()->name.ends_with("-empty") ? "-empty" : "");
    if (right && right != clip()) join(*right, reload_done(me), 0.1f);
}

void Hands::put_selector(Stance& pose) const {
    Joint& lever = pose.joints[size_t(selector_)];
    lever = auto_ ? on_auto_ : on_single_;
    if (!clip() || !clip()->name.starts_with("to-") || player_.finished()) return;
    Stance now = rest_;
    now.mix_in(*clip(), player_.time(), 1, model_->nodes);
    lever = now.joints[size_t(selector_)];
}

void Hands::see(const ClipEvent& e) {
    if (e.name == "magazine-drop") without_ = true;
    if (e.name == "pouch" && without_) without_ = false, held_from_ = in_hand_from("magazine", e.time);
    if (e.name == "spare") spare_ = true, held_from_ = in_hand_from("spare", e.time);
    if (e.name == "swap") without_ = spare_ = false;
}

float Hands::in_hand_from(std::string_view part, float from) const {
    const int held = model_->find_node(part), hand = model_->find_node("left-wrist");
    if (held < 0 || hand < 0) return from;
    return held_from(from, 1.f / 120, [&](float time) {
        Stance now = rest_;
        now.mix_in(*clip(), time, 1, model_->nodes);
        const auto place = [&](int n) {
            float4x4 at;
            for (; n >= 0; n = model_->nodes[size_t(n)].parent) at = now.joints[size_t(n)].matrix() * at;
            return at;
        };
        return (inverse(place(hand)) * place(held)).c[3].xyz();
    });
}

bool Hands::show(std::string_view clip, float seconds) {
    player_ = ClipPlayer();
    if (!start(clip, 0, true)) return false;
    std::vector<const ClipEvent*> passed;
    player_.advance(seconds, &passed);
    for (const ClipEvent* e : passed) see(*e);
    return true;
}

void Hands::go_on_from(const Hands& other) {
    if (other.player_.finished() || !show(other.clip()->name, other.player_.time())) rest();
    carry_.go_on_from(other.carry_);
}

const std::vector<const ClipEvent*>& Hands::update(Scene& scene, const CameraPose& camera, float seconds, const float4x4& moved) {
    events_.clear();
    since_shot_ += seconds;
    // The rules say when another shell follows. If they say nothing at all, the loading was called off.
    waited_ = shells_ && player_.finished() ? waited_ + seconds : 0;
    if (last_shell_in_ || waited_ > 0.1f) {
        if (const Clip* end = reload_clip("-end")) player_.then(*end);
        shells_ = last_shell_in_ = false;
    }
    const bool reloading = clip() && clip()->name.starts_with("reload");
    player_.advance(reloading ? seconds * reload_speed : seconds, &events_);
    dropped_ = false;
    for (const ClipEvent* e : events_) {
        see(*e);
        dropped_ = dropped_ || e->name == "magazine-drop";
        if (e->name != "ready") continue;
        ready_ = true;
        if (!weapon_ || !reloading) continue;
        rounds_ = weapon_->one_at_a_time ? rounds_ + 1 : weapon_->magazine;
        loaded();
        if (weapon_->one_at_a_time && rounds_ < weapon_->magazine) load(shells_ ? Load::kNextShell : Load::kRoundLeft, style_);
    }
    ready_ = ready_ || player_.finished();
    Puppet& a = scene.puppets[puppet_];
    player_.pose(open_ ? open_nodes_ : model_->nodes, a.pose);
    if (selector_ >= 0) put_selector(a.pose);
    if (head_ >= 0) {
        const float4 q = a.pose.joints[size_t(head_)].turn;
        nod_ = {q.x, q.y, q.z, q.w};
    }
    carry_.put_on(a.pose);
    recoil_.update(seconds);
    recoil_.put_on(a.pose, aim_);
    moved_ = moved;
    a.place = inverse(seen_from(camera)) * moved;
    const bool late = player_.time() < held_from_;
    const auto shows = [&](const ModelPart& p) { return !(bare && is_hand(p)) && !((without_ || (late && !spare_)) && is_magazine(p)) && ((spare_ && !late) || !is_spare(p)); };
    show_parts(scene, puppet_, shows);
    update_puppet(scene, puppet_);
    return events_;
}

void Hands::go(const Going& now, float seconds) {
    aim_ = now.aim;
    if (!now.shows && clip()->name == "show") rest(0.25f);  // Cut short: the hands put it back together.
    if (now.runs || now.slide_for > 0) look_up();
    carry_.update(now, now.aim > 0 || !player_.finished() || since_shot_ < 0.35f, seconds);
}

Quat Hands::head() const { return nod_; }

void Hands::put_away(Scene& scene) { show_puppet(scene, puppet_, false), nod_ = {}; }

void Hands::look_up() {
    if (clip()->name == "inspect" || clip()->name == "show") rest(0.15f);
}

bool Hands::rests_at(std::string_view node, float4x4& at) const {
    int n = model_->find_node(node);
    if (n < 0) return false;
    at = float4x4();
    for (; n >= 0; n = model_->nodes[size_t(n)].parent) at = rest_.joints[size_t(n)].matrix() * at;
    return true;
}

bool Hands::is_at(const Scene& scene, std::string_view node, float4x4& at) const {
    int n = model_->find_node(node);
    if (n < 0) return false;
    at = float4x4();
    for (; n >= 0; n = model_->nodes[size_t(n)].parent) at = scene.puppets[puppet_].pose.joints[size_t(n)].matrix() * at;
    at = moved_ * at;
    return true;
}

bool Hands::let_go(const Scene& scene, LetGo& magazine) const {
    if (!dropped_ || !is_at(scene, "magazine", magazine.at)) return false;
    // The clip already carries the beginning of the fall.
    constexpr float kSoon = 0.03f;
    const int node = model_->find_node("magazine");
    const auto place = [&](float time) {
        Stance s = Stance::rest(model_->nodes);
        s.mix_in(*clip(), time, 1, model_->nodes);
        float4x4 at;
        for (int n = node; n >= 0; n = model_->nodes[size_t(n)].parent) at = s.joints[size_t(n)].matrix() * at;
        return moved_ * at;
    };
    const float4x4 now = place(player_.time()), soon = place(player_.time() + kSoon);
    const float pace = reload_speed / kSoon;
    magazine.velocity = (soon.c[3].xyz() - now.c[3].xyz()) * pace;
    magazine.spin = way_round(turn_of(now), turn_of(soon)) * pace;
    magazine.rounds = rounds_left_;
    return true;
}

}  // namespace ph
