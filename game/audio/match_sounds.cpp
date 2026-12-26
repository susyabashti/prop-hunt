#include "audio/match_sounds.h"

#include <algorithm>
#include <cstring>
#include <iterator>

#include "sim/slide.h"

namespace ph {
namespace {

// When each part of a weapon is heard while it reloads, in seconds from the start, the same as in the
// weapon's animations. With a round still in the gun the hands do less.
constexpr float kNever = -1;
struct Handling {
    const char* part;
    float loaded, empty;
};
struct Sounding {
    const char* folder;
    std::vector<Handling> reload;
    float start = 0;                 // Before the first shell.
    bool pump = false, hull = false, melee = false;
};

const Sounding& sounding(int weapon) {
    static const std::vector<Sounding> all = [] {
        std::vector<Sounding> v;
        for (const Weapon& w : weapon_table()) {
            const std::string_view id = w.id;
            Sounding s{w.id, {}};
            // The MP5's handle is locked back before the magazine goes, and slapped home after.
            if (id == "mp5") s.reload = {{"bolt-back", kNever, 0.42f}, {"magazine-release", 0.32f, 0.75f}, {"magazine-out", 0.46f, 0.89f}, {"magazine-in", 1.36f, 1.79f}, {"bolt-home", kNever, 2.22f}};
            if (id == "m4a1-s") s.reload = {{"magazine-release", 0.40f, 0.40f}, {"magazine-out", 0.56f, 0.56f}, {"magazine-in", 1.52f, 1.52f}, {"bolt-home", kNever, 2.095f}};
            if (id == "ak-47") s.reload = {{"magazine-release", 0.40f, 0.40f}, {"magazine-out", 0.60f, 0.60f}, {"magazine-hook", 1.44f, 1.44f}, {"magazine-in", 1.60f, 1.60f}, {"bolt-back", kNever, 2.27f}, {"bolt-home", kNever, 2.34f}};
            if (id == "remington-870") s.reload = {{"shell-in", 0.30f, 0.30f}}, s.pump = s.hull = true;  // Each shell.
            if (id == "desert-eagle") s.reload = {{"magazine-release", 0.20f, 0.20f}, {"magazine-out", 0.28f, 0.28f}, {"magazine-in", 1.14f, 1.14f}, {"slide-home", kNever, 1.625f}};
            s.start = w.reload_start;
            s.melee = w.slot == WeaponSlot::kMelee;
            v.push_back(std::move(s));
        }
        return v;
    }();
    return all[size_t(clamp(float(weapon), 0, float(all.size() - 1)))];
}

const char* material_name(Material m) {
    static const char* const names[] = {"stone", "wood", "metal", "ceramic", "glass", "fabric", "rubber", "plaster", "water", "flesh"};
    return names[size_t(m) % std::size(names)];
}

// Five kinds of ground are enough for steps.
const char* ground_name(Material m) {
    switch (m) {
        case Material::kWood: return "wood";
        case Material::kMetal: return "metal";
        case Material::kFabric:
        case Material::kRubber: return "soft";
        case Material::kWater: return "water";
        default: return "stone";
    }
}

const char* size_name(int tier) { return tier == 1 ? "large" : tier == 2 ? "medium" : "tiny"; }

float to_db(float share) { return 20 * std::log10(max(share, 0.001f)); }

constexpr float kHushFor = 1.6f;     // Seconds after the last whistle begins.
constexpr float kHush = 0.56f;       // 5 dB. The spec asks for 4 to 6.
constexpr float kChaseReach = 25;    // Metres.
constexpr int kImpactsAFrame = 6;
constexpr int kKnocksAFrame = 2;

}  // namespace

const std::string& zone_sound(const MapFile& map, float3 at) {
    static const std::string outside = "plaza";
    for (const MapZone& z : map.zones)
        if (at.x >= z.lo.x && at.y >= z.lo.y && at.z >= z.lo.z && at.x <= z.hi.x && at.y <= z.hi.y && at.z <= z.hi.z) return z.sound;
    return outside;
}

float MatchSounds::random() {
    random_ ^= random_ << 13;
    random_ ^= random_ >> 17;
    random_ ^= random_ << 5;
    return float(random_ >> 8) / 16777216.f;
}

void MatchSounds::begin(const MapFile& map) {
    end();
    map_ = &map;
    for (const MapLamp& l : map.lamps)
        if (l.flicker) voices_.keep("places/lantern", l.at);
    for (const MapSound& s : map.sounds) voices_.keep("places/" + s.sound, s.at);
}

void MatchSounds::end() {
    voices_.silence(0.3f);
    mixer_.stop(bed_, 0.6f);
    mixer_.set_muffle(0);
    bed_ = 0;
    map_ = nullptr;
    room_ = nullptr;
    room_age_ = 10;
    beds_ = music_level_ = 1;
    hush_ = muffled_ = until_knock_ = 0;
    knocks_ = 0;
    landed_.clear();
    stage_ = Stage::kWaiting;
    last_whistle_in_ = -1;
    whistles_.clear();
    for (Shooter& s : shooters_) s = {};
    for (Slider& s : sliders_) s = {};
}

// Mine in my own head, someone else's where it happened.
void MatchSounds::own_or_at(const MatchMoment& now, const Event& e, const std::string& id, How how) {
    if (int(e.player) == now.me) voices_.play(id, how);
    else voices_.play_at(id, e.at, how);
}

void MatchSounds::shot(const MatchMoment& now, const Event& e) {
    const Sounding& w = sounding(e.detail);
    const std::string folder = std::string("weapons/") + w.folder;
    const bool mine = int(e.player) == now.me;
    const bool inside = zone_sound(now.map, e.at) != "plaza" && zone_sound(now.map, e.at) != "harbor";
    const std::string echo = folder + (inside ? "/tail-inside" : "/tail-open");
    const float distance = length(e.at - now.eye);

    voices_.call_off(1 + int(e.player));  // Whatever the hands were doing.

    // A burst has one echo. Each shot takes it over from the one before.
    Shooter& s = shooters_[std::min<size_t>(e.player, std::size(shooters_) - 1)];
    if (s.since < 0.35f) voices_.stop(s.echo, 0.18f);
    s.since = 0;
    if (mine) {
        voices_.play(folder + "/fire", {.db = -3, .room = 0.3f});
        s.echo = voices_.play(echo, {.db = -5, .room = 0});
    } else {
        // Far away the crack is gone and the rumble is left.
        const float away = smoothstep(12, 42, distance);
        voices_.play_at(folder + "/fire", e.at, {.db = to_db(1 - 0.7f * away), .room = 0.5f});
        s.echo = voices_.play_at(echo, e.at, {.db = -2, .room = 0.2f});
        if (away > 0.05f) voices_.play_at(folder + "/distant", e.at, {.db = -8 + to_db(away), .room = 0.2f});
        // One that passes close by is heard passing.
        const float along = dot(now.eye - e.at, e.direction);
        const float3 closest = e.at + e.direction * along;
        if (along > 3 && length(closest - now.eye) < 1.4f && voices_.blocked(e.at) < 0.4f) voices_.play_at("weapons/near-miss", closest, {});
    }

    const float3 right = normalize(cross(e.direction, {0, 1, 0}));
    float falls = 0.5f + 0.14f * random();
    if (w.pump) {
        const int owner = 1 + int(e.player);
        own_or_at(now, e, folder + "/pump-back", {.db = mine ? -2.f : 0.f, .after = 0.24f, .owner = owner});
        own_or_at(now, e, folder + "/pump-home", {.db = mine ? -2.f : 0.f, .after = 0.53f, .owner = owner});
        falls += 0.34f;
    }
    if (distance < 9) {
        const float3 lands = e.at + right * (0.9f + 0.5f * random()) - float3(0, kHunterEye - 0.05f, 0);
        const Material ground = ground_under(now.solids, lands);
        const char* on = ground == Material::kWater ? "soft" : ground_name(ground);
        voices_.play_at(std::string("weapons/cases/") + (w.hull ? "hull-" : "brass-") + on, lands, {.after = falls});
    }
}

void MatchSounds::reload(const MatchMoment& now, const Event& e) {
    const Sounding& w = sounding(e.detail);
    const int owner = 1 + int(e.player);
    // In the frenzy hands are quicker.
    const float pace = now.frenzy ? 1 / Rules{}.frenzy_reload : 1;
    const auto move = [&](std::string_view part, float at) {
        own_or_at(now, e, std::string("weapons/").append(w.folder).append("/").append(part), {.after = at * pace, .owner = owner, .side = part.starts_with("magazine") ? -0.12f : 0.08f});
    };
    bool& began_empty = shooters_[std::min<size_t>(e.player, std::size(shooters_) - 1)].began_empty;
    if (e.what == What::kReloaded) {
        // An empty shotgun gets its first shell into the barrel at the end. The next shell calls this off again.
        if (w.pump && began_empty) move("pump-back", 0.28f), move("pump-home", 0.55f);
        return;
    }
    voices_.call_off(owner);
    if (e.amount != 2) began_empty = e.amount == 1;
    const float lead = e.amount == 2 ? 0 : w.start;
    for (const Handling& h : w.reload)
        if (const float at = began_empty ? h.empty : h.loaded; at >= 0) move(h.part, at + lead);
}

void MatchSounds::impact(const MatchMoment& now, const Event& e) {
    const bool mine = int(e.player) == now.me;
    if (impacts_++ < kImpactsAFrame) {
        const bool blow = sounding(e.detail).melee;
        // My own shot covers most of what it hits, so that comes forward a little.
        voices_.play_at(std::string("impacts/") + material_name(e.material) + (blow ? "/blow" : "/shot"), e.at, {.db = mine ? 2.f : 0.f});
    }
    if (mine) {
        if (int(e.hit) > best_hit_) best_hit_ = int(e.hit), best_at_ = e.at;
    } else if (e.hit == HitKind::kProp) {
        voices_.play_at("hits/living", e.at, {.db = -4});
    }
    if (e.hit == HitKind::kProp && length(e.at - now.eye) < kChaseReach) music_.chase();
    if (e.hit == HitKind::kPop && length(e.at - now.eye) < kChaseReach) music_.end_chase();
}

// Quiet taps with the sounds of blows: the lighter the thing, the higher and the softer.
void MatchSounds::knock(float3 at, Material material, float speed, float grams) {
    if (until_knock_ > 0 || knocks_ >= kKnocksAFrame) return;
    if (length(at - voices_.ears().at) > 14) return;
    ++knocks_;
    const float light = saturate(std::log2(3000 / max(grams, 5.f)) / 9);
    voices_.play_at(std::string("impacts/") + material_name(material) + "/blow", at, {.db = -9 - 9 * light - 10 * (1 - saturate(speed / 5)), .pitch = mix(1, 1.9f, light)});
}

void MatchSounds::magazine_lands(float3 at, float speed, float grams) {
    if (landed_.size() < size_t(kKnocksAFrame)) landed_.push_back({at, speed, grams});
}

void MatchSounds::step(const MatchMoment& now, const Event& e) {
    const std::string ground = ground_name(ground_under(now.solids, e.at));
    const bool hunter = e.detail == 0;
    const std::string body = std::string("props/") + size_name(e.detail) + "/";
    How how;
    if (e.what == What::kFootstep) {
        how.db = to_db(clamp(float(e.amount) / 100, 0.2f, 1));
        own_or_at(now, e, hunter ? "steps/" + ground : body + ground, how);
    } else if (e.what == What::kSlide) {
        go_down(now, e, ground);
    } else if (e.what == What::kLand) {
        how.db = -9 * saturate((700 - float(e.amount)) / 500);
        own_or_at(now, e, hunter ? "steps/land-" + ground : body + "land", how);
    } else {
        how.db = hunter ? 0 : -2;
        how.pitch = hunter ? 1 : 1.12f;
        own_or_at(now, e, hunter ? "steps/jump" : body + ground, how);
    }
}

void MatchSounds::go_down(const MatchMoment& now, const Event& e, const std::string& ground) {
    Slider& s = sliders_[std::min<size_t>(e.player, std::size(sliders_) - 1)];
    s.start = int(e.player) == now.me ? voices_.play("steps/slide-" + ground) : voices_.play_at("steps/slide-" + ground, e.at);
}

// The scrape goes on for as long as the slide does, and gets quieter and lower with the speed.
void MatchSounds::slides(const MatchMoment& now, float seconds) {
    constexpr float kFull = 7.1f;        // Metres per second at the start of a slide, where it sounds as recorded.
    for (const OnFoot& h : now.hunters) {
        if (h.player < 0 || h.player >= int(std::size(sliders_))) continue;
        Slider& s = sliders_[size_t(h.player)];
        s.goes_on = h.sliding;
        if ((!h.sliding && s.since < 0) || !h.grounded) continue;
        const bool mine = h.player == now.me;
        const std::string id = std::string("steps/slide-") + ground_name(ground_under(now.solids, h.at));
        if (!h.sliding) {
            if (mine) voices_.play(id + "-up");
            else voices_.play_at(id + "-up", h.at);
        } else if (s.since >= Slide().hip) {
            const float share = clamp(h.speed / kFull, 0.3f, 1.25f);
            voices_.go_on(h.player, id + "-on", h.at, mine, {.db = to_db(share), .pitch = 0.72f + 0.28f * share});
        }
    }
    for (Slider& s : sliders_) {
        if (s.goes_on) s.since = max(s.since, 0) + seconds;
        else if (s.since >= 0) {         // Cut short by a jump, say. Then a hip still in the air must not be heard to land.
            voices_.stop(s.start, s.since < Slide().hip ? 0.03f : 0.15f);
            s = {};
        }
        s.goes_on = false;
    }
}

void MatchSounds::hear_event(const MatchMoment& now, const Event& e) {
    const bool mine = int(e.player) == now.me;
    const int owner = 1 + int(e.player);
    switch (e.what) {
        case What::kShot: return shot(now, e);
        case What::kImpact: return impact(now, e);
        case What::kReload:
        case What::kReloaded: return reload(now, e);
        case What::kFootstep:
        case What::kLand:
        case What::kSlide:
        case What::kJump: return step(now, e);
        case What::kSwing: return own_or_at(now, e, std::string("weapons/") + sounding(e.detail).folder + "/swing");
        case What::kDryFire: return own_or_at(now, e, std::string("weapons/") + sounding(e.detail).folder + "/dry");
        case What::kDraw:
            voices_.call_off(owner);     // Whatever the hands were doing.
            return own_or_at(now, e, std::string("weapons/") + sounding(e.detail).folder + "/draw");
        case What::kInspect:
            if (sounding(e.detail).melee) return own_or_at(now, e, std::string("weapons/") + sounding(e.detail).folder + "/spin", {.after = 0.25f, .owner = owner});
            own_or_at(now, e, "weapons/turn-over", {.after = 0.3f, .owner = owner});
            return own_or_at(now, e, "weapons/turn-over", {.after = 1.7f, .owner = owner});
        case What::kWinded: return;  // Breathing follows the breath that is left, not this moment.
        case What::kLocked: return own_or_at(now, e, "moments/lock");
        case What::kUnlocked: return own_or_at(now, e, "moments/unlock");
        case What::kFormChange: return own_or_at(now, e, "moments/change");
        case What::kDecoyDropped: return own_or_at(now, e, "moments/decoy-placed");
        case What::kFlashUsed: return own_or_at(now, e, "moments/flash", {.db = soften_flashes ? -6.f : 0.f});
        case What::kNoRoom:
            if (mine) voices_.play("moments/no-room");
            return;
        case What::kWhistle: return whistles_.push_back(e);
        case What::kPropHurt:
            if (!mine) return;
            voices_.play("moments/hurt", {.side = 0.6f * sin(now.hud.prop.hurt_from)});
            return music_.chase();
        case What::kPropPopped:
        case What::kDecoyPopped: {
            voices_.play_at(e.what == What::kPropPopped ? "moments/prop-popped" : "moments/decoy-popped", e.at);
            if (e.detail < 0 || size_t(e.detail) >= form_table().size()) return;
            const Material made_of = form_table()[size_t(e.detail)].sound;
            if (made_of == Material::kStone || made_of >= Material::kPlaster) return;   // Nothing like that comes apart.
            return (void)voices_.play_at(std::string("impacts/") + material_name(made_of) + "/break", e.at, {.db = -2});
        }
        case What::kBlinded:
            if (mine) return (void)voices_.play("moments/ears-ringing", {.db = to_db(float(e.amount) / 100) - (soften_flashes ? 12.f : 0.f)});
            return (void)voices_.play_at("moments/hunter-blinded", e.at);
        case What::kBlow:
        case What::kStageBegan: return;
    }
}

// They all whistle at once. A short wait between them lets the ear tell them apart. Who goes first is
// up to chance, so the order says nothing about who is who.
void MatchSounds::whistles() {
    if (whistles_.empty()) return;
    static const char* const names[kWhistles] = {"fweet-fweet", "yoo-hoo", "fwip-hoo-fweeoo", "fweeoo-whit", "our-tune", "over-here"};
    const auto mixed = [](const Event& e) { return (e.seed * 2654435761u) ^ uint32_t(e.detail) * 40503u; };
    std::sort(whistles_.begin(), whistles_.end(), [&](const Event& a, const Event& b) { return mixed(a) < mixed(b); });
    float after = 0;
    for (const Event& e : whistles_) {
        const std::string id = std::string("whistles/") + names[size_t(e.detail) % size_t(kWhistles)];
        // 3 to 6% higher or lower, as the spec asks.
        const float off = 0.03f + 0.03f * float(e.seed >> 1 & 127) / 127;
        const How how{.pitch = e.seed & 1 ? 1 + off : 1 / (1 + off), .exact = true, .after = after};
        voices_.play_at(id, e.at, how);
        after += 0.3f;
    }
    whistles_.clear();
    hush_ = after + kHushFor;
}

void MatchSounds::clocks(const MatchMoment& now) {
    const HudState& hud = now.hud;
    // True once, when a countdown passes a whole second.
    const auto passes = [&](float before, float after, int second) { return before > float(second) && after <= float(second) && before - after < 0.9f; };
    const bool same = hud.stage == stage_;
    const bool waits = hud.stage == Stage::kWaiting || (hud.stage == Stage::kHiding && hud.team == Team::kHunters);
    if (same && waits)
        for (int s = 1; s <= 3; ++s)
            if (passes(last_seconds_, hud.seconds_left, s)) voices_.play("interface/countdown", {.take = 3 - s});
    if (same && hud.stage == Stage::kFrenzy)
        for (int s = 1; s <= 10; ++s)
            if (passes(last_seconds_, hud.seconds_left, s)) voices_.play("moments/last-ten", {.db = 2, .pitch = exp2(float(10 - s) * 0.5f / 12), .exact = true, .take = s});
    if (hud.team == Team::kProps && hud.alive)
        for (int s = 1; s <= 3; ++s)
            if (passes(last_whistle_in_, hud.prop.whistle_in, s)) voices_.play("moments/whistle-soon", {.db = 4, .take = 3 - s});
    last_seconds_ = hud.seconds_left;
    last_whistle_in_ = hud.prop.whistle_in;
}

void MatchSounds::place(const MatchMoment& now, float seconds) {
    room_age_ += seconds;
    const RoomSound& here = room_sound(zone_sound(now.map, now.eye));
    if (&here != room_ && (room_age_ > 0.5f || !room_)) {   // Standing in a doorway is not a flicker.
        room_ = &here;
        room_age_ = 0;
        mixer_.set_room(here);
        mixer_.stop(bed_, 1.2f);
        bed_ = 0;
        until_ambient_ = 2 + 4 * random();
    }
    if (!mixer_.playing(bed_)) bed_ = voices_.play(room_->bed);

    // Now and then something creaks, drips or calls, somewhere around.
    if ((until_ambient_ -= seconds) > 0) return;
    struct Around {
        const char* room;
        const char* id;
        float share, near, far, up, every;
    };
    static const Around things[] = {
        {"plaza", "places/bell", 0.3f, 30, 45, 12, 16}, {"plaza", "places/creak", 1, 8, 16, 2, 12},
        {"interior", "places/creak", 1, 3, 9, 2, 9}, {"stone", "places/drip", 1, 3, 10, 1, 3},
        {"attic", "places/creak", 0.65f, 4, 12, 2, 7}, {"attic", "places/spring-toy", 1, 5, 14, 0, 12},
        {"harbor", "places/gull", 0.5f, 18, 40, 12, 9}, {"harbor", "places/rigging", 0.8f, 8, 20, 5, 8}, {"harbor", "places/creak", 1, 5, 14, 0, 8}};
    float roll = random();
    for (const Around& a : things) {
        if (std::string_view(a.room) != room_->name) continue;
        if (roll > a.share) continue;
        const float turn = random() * 2 * kPi, away = mix(a.near, a.far, random());
        voices_.play_at(a.id, now.eye + float3(cos(turn) * away, a.up * random(), sin(turn) * away));
        until_ambient_ = a.every * (0.6f + 0.9f * random());
        return;
    }
    until_ambient_ = 5;
}

void MatchSounds::pick_music(const MatchMoment& now) {
    using S = Music::Scene;
    const HudState& hud = now.hud;
    S scene = S::kSilence;
    switch (hud.stage) {
        case Stage::kWaiting: scene = S::kMenu; break;
        case Stage::kHiding: scene = S::kHiding; break;
        case Stage::kHunt: scene = S::kHunt; break;
        case Stage::kFrenzy: scene = S::kFrenzy; break;
        case Stage::kRoundOver: scene = hud.round_end.won ? S::kRoundWon : S::kRoundLost; break;
        case Stage::kMatchOver: scene = hud.won_match ? S::kMatchWon : S::kMatchLost; break;
    }
    music_.update(scene, hud.stage_age);
}

void MatchSounds::update(const MatchMoment& now, float seconds) {
    if (now.hud.stage != stage_) {
        // A new round begins in silence, and nothing half done goes on.
        if (now.hud.stage == Stage::kHiding)
            for (int p = 0; p < 33; ++p) voices_.call_off(1 + p);
        if (now.hud.stage != Stage::kFrenzy && now.hud.stage != Stage::kHunt) hush_ = 0;
    }
    for (Shooter& s : shooters_) s.since += seconds;
    best_hit_ = -1;
    impacts_ = 0;
    // A heap of apples is a rumble, and not a drum roll of 60 a second.
    until_knock_ = knocks_ > 0 ? 0.045f : max(0, until_knock_ - seconds);
    knocks_ = 0;
    for (const Landed& l : landed_) {
        const char* ground = ground_name(ground_under(now.solids, l.at));
        const bool soft = !std::strcmp(ground, "soft") || !std::strcmp(ground, "water");
        // One with rounds in it is heavier: louder and lower. The small bounces at the end are hardly there.
        const float full = saturate((l.grams - 150) / 350);
        voices_.play_at(soft ? "weapons/magazine-lands-soft" : "weapons/magazine-lands-hard", l.at, {.db = -20 * (1 - saturate(l.speed / 4)) + 2 * full, .pitch = mix(1.06f, 0.9f, full)});
    }
    landed_.clear();
    pick_music(now);                 // First, so that a hit in the same frame can start the chase.
    for (const Event& e : now.events) hear_event(now, e);
    slides(now, seconds);
    whistles();
    if (best_hit_ >= 0) {
        // The answer to my own shots: one for each frame, the best there was.
        const HitKind hit = HitKind(best_hit_);
        if (hit == HitKind::kProp) voices_.play_at("hits/living", best_at_, {.db = 1});
        else voices_.play(hit == HitKind::kPop ? "hits/pop" : hit == HitKind::kDecoy ? "hits/decoy" : "hits/scenery");
    }
    clocks(now);
    place(now, seconds);
    stage_ = now.hud.stage;

    // Beds and music step back for the whistles, quickly, and come back slowly.
    hush_ = max(0, hush_ - seconds);
    const float to = hush_ > 0 ? kHush : 1;
    music_level_ += (to - music_level_) * (1 - exp(-seconds / (to < music_level_ ? 0.04f : 0.35f)));
    const float bed_to = min(to, now.hud.stage == Stage::kFrenzy ? kHush : 1);
    beds_ += (bed_to - beds_) * (1 - exp(-seconds / (bed_to < beds_ ? 0.04f : 0.35f)));

    const float blind = now.hud.team == Team::kHunters ? saturate(now.hud.hunter.blinded) : 0;
    const float muffle = pow(blind, 0.7f) * (soften_flashes ? 0.5f : 1);
    if (abs(muffle - muffled_) > 0.01f || (muffle == 0 && muffled_ != 0)) mixer_.set_muffle(muffled_ = muffle);
}

}  // namespace ph
