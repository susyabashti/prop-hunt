#include "play/hunter_motion.h"

#include <map>

#include "sim/actor.h"
#include "sim/swim.h"
#include "sim/weapons.h"

namespace ph {
namespace {

// The order of the bones in a pose. Each arm is the collar bone, upper arm, forearm, hand and 15 finger bones. Each leg is
// the thigh, calf, foot and ball. Side 0 is the left one, which is on the +X side: Hunters face +Z.
enum Bone : int { kPelvis, kSpine, kChestBone = 3, kNeck, kHeadBone, kEyes, kArms = 8, kWeaponBone = 46, kLegs = 47 };
constexpr int kBones = HunterPose::kBones, kChest = HunterPose::kChest, kHead = HunterPose::kHead, kLeftHand = HunterPose::kLeftHand;
constexpr int arm(int side) { return kArms + 19 * side; }
constexpr int leg(int side) { return kLegs + 4 * side; }

std::vector<std::string> bone_names() {
    std::vector<std::string> names = {"pelvis", "spine_01", "spine_02", "spine_03", "neck_01", "head", "eye_l", "eye_r"};
    for (const char* side : {"_l", "_r"}) {
        for (const char* n : {"clavicle", "upperarm", "lowerarm", "hand"}) names.push_back(std::string(n) + side);
        for (const char* finger : {"index", "middle", "ring", "pinky", "thumb"})
            for (const char* n : {"_01", "_02", "_03"}) names.push_back(std::string(finger) + n + side);
    }
    names.push_back("weapon");
    for (const char* side : {"_l", "_r"})
        for (const char* n : {"thigh", "calf", "foot", "ball"}) names.push_back(std::string(n) + side);
    return names;
}

struct Place {
    Quat turn;
    float3 at;
};
Place operator*(const Place& a, const Place& b) { return {a.turn * b.turn, a.at + rotate(a.turn, b.at)}; }
Place seen_from(const Place& a, const Place& b) { return {inverse(a.turn) * b.turn, rotate(inverse(a.turn), b.at - a.at)}; }

// A turn in half the memory: there are millions. It is off by less than 0.004 degrees, and no bone ends up a millimetre away.
struct SmallTurn {
    int16_t x = 0, y = 0, z = 0, w = 32767;
    SmallTurn(Quat q) : x(small(q.x)), y(small(q.y)), z(small(q.z)), w(small(q.w)) {}
    operator Quat() const { return {float(x) / 32767, float(y) / 32767, float(z) / 32767, float(w) / 32767}; }  // blend() makes its length 1 again.

private:
    static int16_t small(float v) { return int16_t(floor(clamp(v, -1, 1) * 32767 + 0.5f)); }
};

// One clip, with a pose at even steps in time. Reading it is a blend of two neighbours.
struct Take {
    float length = 1;
    float ready = 1;              // When the weapon can be used again.
    float drop = -1, back = -1;   // When they let go of the old magazine, and when there is one again. Negative if they never do.
    float spare = -1;             // From here until `back` the next one is on show beside the old one. Negative if it never is.
    int steps = 1;                // There is one pose more than this.
    std::vector<uint8_t> parts;   // Which parts of the pose it moves.
    std::vector<SmallTurn> turns;  // One for each of those, pose after pose.
    std::vector<float3> hips, weapon, left_hand;  // One for each pose, or empty.
    float both = 0;
    std::vector<Place> gear[3];   // Where the weapon's own moving parts are, seen from the weapon. One for each pose, or empty.

    bool moves(int part) const { return std::find(parts.begin(), parts.end(), uint8_t(part)) != parts.end(); }
};

struct WeaponMoves {
    const Take *ready = nullptr, *carry = nullptr, *sprint = nullptr, *raised = nullptr, *slide = nullptr;
    const Take *kneel = nullptr, *creep = nullptr;  // Crouched, on one knee and on the move.
    const Take* low = nullptr;    // Hanging from both hands while nothing happens.
    const Take* grip = nullptr;   // In one hand, whatever the arm does.
    const Take* aim[5] = {};      // Looking from 80 degrees down to 80 up.
    const Take *fire = nullptr, *draw = nullptr;
    // Calm, and the fast ones, as Actor::reload_style. `start` and `end` only for shell after shell.
    struct Reload {
        const Take *one = nullptr, *empty = nullptr, *start = nullptr, *end = nullptr;
    } reload[kReloadStyles];
    const Take* swing[2] = {};
};

// Which way they go, in eighths of a turn to the left. Walking backwards the legs work the other way round, so
// a Hunter goes from one half of these to the other in a moment, never slowly.
const char* const kWays[8] = {"forward", "forward-left", "left", "back-left", "back", "back-right", "right", "forward-right"};
const char* const kStyles[5] = {"walk", "jog", "run", "sneak", "crouch"};  // The last two are crouched.
constexpr float kStyleSpeed[4] = {1.8f, 3.2f, 4.6f, 6.6f};  // The last is the sprint.
constexpr float kCrouchSpeed[2] = {1.2f, 2.5f};
constexpr float kReach = 11.5f;      // How fast the joints of an arm turn at most when it has to be quick, in radians per second.
constexpr float kLegsApart = 0.42f;  // The moment in every step when both feet are off the ground, and again half a stride later.
constexpr float kAimSteps = 40;  // Degrees between the aims.
constexpr float kGetUp = 0.95f / 0.987f;  // The way over the foot ahead while they get up from a slide, for each metre up to their hips. As UP_AGAIN in slide.py.
constexpr float kGetUpInto = 0.66f;  // Where in the stride that ends. As JOINS in slide.py.
constexpr float kToOneKnee = 0.62f / 0.987f;  // The same when they come up only as far as the crouch. As INTO_CROUCH in crouch.py.
constexpr float kFromOneKnee = 0.07f;  // Where in the crouched stride the feet are as they are on one knee, the left one ahead. Half a stride later it is the right one.
constexpr float kCrouchedOnGround = 0.48f;  // How much of that stride a foot is on the ground. As `down` in gait.py. Backwards the stride runs from there to its start.
constexpr float kDownFast = 14, kUpFast = 12;  // How quickly they crouch and stand up, about 5 divided by the seconds it takes.
constexpr float kAtEase = 2.2f;  // Seconds without anything to do before they lower the weapon and stand at ease.

// Bones no clip moves. They stand half way between the two bones of a joint, or take part of the hand's turn along the
// forearm, so that skin and sleeves keep their shape. art/characters/joints.py makes them; its turns() says the same as this.
struct Helper {
    int node;                     // In the Hunter's model.
    int parent;                   // The bone it hangs from.
    int from = 0, to = 0;         // Half way between these two,
    float twist = 0;              // or, if this is not 0, so much of the turn of the hand about the forearm.
    Quat bind;                    // How it is turned in the shape the Hunter was made in, seen from the model.
};
constexpr const char* kHelpers[] = {"shoulder", "elbow", "hip", "knee", "forearm_01", "forearm_02", "wrist"};

}  // namespace

struct HunterMoves {
    std::map<std::string, Take> takes;
    const Take *idle, *stand, *gait[5][8], *sprint, *jump, *reach, *fall, *land, *dazzled;
    const Take *slide_down[2], *slide_on, *slide_up, *slide_low;  // Down with a push of the left foot, or of the right one. Up to their feet, or on one knee.
    const Take *kneel[2], *kneeling[2];  // Down on one knee and breathing there, with the left foot ahead, or the right one.
    std::vector<WeaponMoves> weapons;  // In the order of weapon_table().

    float3 at[kBones];                 // Where each bone starts, seen from its parent.
    int parent[kBones];
    int node[kBones];                  // In the Hunter's model. The weapon has none.
    Place root;                        // What the pelvis hangs from.
    HunterPose quiet;                  // The stance: ready for anything, with a weapon up.
    Quat spine[kHeadBone + 1];         // The same from the pelvis to the head, seen from the model.
    Place feet[2][2];                  // Left and right, in the stance and when they stand at ease.
    float leg_length[2];
    float get_up, to_one_knee;         // How far they are carried on while they get up from a slide, in metres, and into the crouch.
    std::vector<Helper> helpers;       // Of older models, none.
    Quat bind[kBones];                 // How each bone is turned in the shape the Hunter was made in, seen from the model.
    float3 forearm[2];                 // Along each forearm in that shape.
    float3 heel[2];                    // Where a heel meets the ground, seen from the foot.
    std::vector<int> blinks;           // Which expressions close the eyes.
    Stance rest;
};

namespace {

void mix_in(HunterPose& p, const Take& t, float time, float amount, float turned = 0) {
    if (amount <= 0) return;
    const float at = clamp(time / t.length, 0, 1) * float(t.steps);
    const int i = std::min(int(at), t.steps - 1);
    const float k = at - float(i);
    const size_t n = t.parts.size();
    const SmallTurn *a = &t.turns[size_t(i) * n], *b = a + n;
    const Quat all = turned_by(turned);
    for (size_t j = 0; j < n; ++j) {
        Quat q = blend(a[j], b[j], k);
        if (t.parts[j] == kPelvis && turned != 0) q = all * q;
        Quat& out = p.turn[t.parts[j]];
        out = amount >= 1 ? q : blend(out, q, amount);
    }
    const auto move = [&](const std::vector<float3>& from, float3& to, bool spin) {
        if (from.empty()) return;
        const float3 v = mix(from[size_t(i)], from[size_t(i) + 1], k);
        to = mix(to, spin ? rotate(all, v) : v, amount);
    };
    move(t.hips, p.hips, turned != 0);
    move(t.weapon, p.weapon, false);
    move(t.left_hand, p.left_hand, false);
    if (!t.left_hand.empty()) p.both = mix(p.both, t.both, amount);
}

void mix_in(HunterPose& p, const HunterPose& q, float amount) {
    if (amount <= 0) return;
    for (size_t i = 0; i < p.turn.size(); ++i) p.turn[i] = blend(p.turn[i], q.turn[i], amount);
    p.hips = mix(p.hips, q.hips, amount);
    p.weapon = mix(p.weapon, q.weapon, amount);
    p.left_hand = mix(p.left_hand, q.left_hand, amount);
    p.both = mix(p.both, q.both, amount);
}

// One moving part of the weapon in this clip. The next magazine starts in the hand while the last one still falls: nothing goes from one to the other.
Joint gear_at(const Take& t, size_t part, float time) {
    const std::vector<Place>& all = t.gear[part];
    if (all.empty()) return {};
    const float at = clamp(time / t.length, 0, 1) * float(t.steps);
    const int i = std::min(int(at), t.steps - 1);
    const Place &a = all[size_t(i)], &b = all[size_t(i) + 1];
    float k = at - float(i);
    if (length(b.at - a.at) > 0.15f) k = k < 0.5f ? 0.f : 1.f;
    const Quat q = blend(a.turn, b.turn, k);
    return {mix(a.at, b.at, k), {q.x, q.y, q.z, q.w}};
}

float round_and_round(float time, float length) { return time - length * floor(time / length); }
float towards(float value, float goal, float step) { return value < goal ? min(value + step, goal) : max(value - step, goal); }
float ease(float t) { return smoothstep(0, 1, t); }
Quat part_of(Quat q, float amount) { return blend(Quat{}, q, amount); }
Quat looking_up(float angle) { return around({1, 0, 0}, -angle); }
float angle_of(Quat q) { return 2 * acos(min(abs(q.w), 1.f)); }

// Bends a limb of two bones until its end is at `goal`, or as near as it gets. It keeps bending the way it bends now.
void reach_for(Place& upper, Place& lower, Place& end, float3 goal, float3 hinge) {
    const float3 u = lower.at - upper.at, l = end.at - lower.at, d = goal - upper.at;
    const float a = length(u), b = length(l), far = clamp(length(d), abs(a - b) + 0.001f, (a + b) * 0.9999f);
    float3 n = cross(u, l);
    if (length(n) < 0.002f * a * b) n = hinge;
    const float now = acos(clamp(dot(u, l) / (a * b), -1, 1)), wanted = acos(clamp((far * far - a * a - b * b) / (2 * a * b), -1, 1));
    const Quat bend = around(n, wanted - now);
    lower.turn = bend * lower.turn;
    end.at = lower.at + rotate(bend, l);
    const Quat swing = between(normalize(end.at - upper.at), normalize(d));
    lower.at = upper.at + rotate(swing, lower.at - upper.at);
    end.at = upper.at + rotate(swing, end.at - upper.at);
    upper.turn = swing * upper.turn, lower.turn = swing * lower.turn;
}

// Where a hand is, seen from the chest.
Place hand_of(const HunterMoves& m, const HunterPose& p, int side) {
    Place hand;
    for (int i = 0; i < 4; ++i) hand = hand * Place{p.turn[size_t(arm(side) + i)], m.at[arm(side) + i]};
    return hand;
}

// Where the arms take the chest, seen from the hips of a Hunter who stands quietly.
Place chest_of(const HunterMoves& m, const HunterPose& p) {
    const Quat bent = p.turn[kChest];
    return {bent * m.spine[kChestBone], rotate(m.spine[0], m.at[kSpine]) + rotate(part_of(bent, 0.30f) * m.spine[1], m.at[2]) + rotate(part_of(bent, 0.62f) * m.spine[2], m.at[kChestBone])};
}

// Bends an arm until its hand is there.
void lead_hand(const HunterMoves& m, HunterPose& p, int side, const Place& goal) {
    Place limb[4];
    for (int i = 0; i < 4; ++i) limb[i] = (i ? limb[i - 1] : Place{}) * Place{p.turn[size_t(arm(side) + i)], m.at[arm(side) + i]};
    reach_for(limb[1], limb[2], limb[3], goal.at, {0, 1, 0});
    limb[3].turn = goal.turn;
    for (int i = 1; i < 4; ++i) p.turn[size_t(arm(side) + i)] = inverse(limb[i - 1].turn) * limb[i].turn;
}

}  // namespace

std::shared_ptr<const HunterMoves> read_hunter_moves(const Model& model, const Model& moves, std::string& error) {
    auto out = std::make_shared<HunterMoves>();
    HunterMoves& m = *out;
    const std::vector<std::string> names = bone_names();
    std::vector<int> part_of_node(moves.nodes.size(), -1);
    for (int i = 0; i < kBones; ++i) {
        const int n = moves.find_node(names[size_t(i)]);
        m.node[i] = model.find_node(names[size_t(i)]);
        if (n < 0 || (m.node[i] < 0 && i != kWeaponBone)) {
            error = "The Hunter has no bone called " + names[size_t(i)];
            return nullptr;
        }
        part_of_node[size_t(n)] = i;
        m.at[i] = moves.nodes[size_t(n)].rest.move;
        const int up = moves.nodes[size_t(n)].parent;
        m.parent[i] = up < 0 ? -1 : part_of_node[size_t(up)];
        if (m.parent[i] < 0 && i != kPelvis) {
            error = names[size_t(i)] + " does not hang from the bone it should";
            return nullptr;
        }
    }
    const auto turn_of = [](const Joint& j) { return Quat{j.turn.x, j.turn.y, j.turn.z, j.turn.w}; };
    for (int n = moves.nodes[size_t(moves.find_node("pelvis"))].parent; n >= 0; n = moves.nodes[size_t(n)].parent)
        m.root = Place{turn_of(moves.nodes[size_t(n)].rest), moves.nodes[size_t(n)].rest.move} * m.root;

    const auto shape = [&](int node) {
        Place p;
        for (int n = node; n >= 0; n = model.nodes[size_t(n)].parent) p = Place{turn_of(model.nodes[size_t(n)].rest), model.nodes[size_t(n)].rest.move} * p;
        return p;
    };
    m.get_up = kGetUp * shape(m.node[leg(0)]).at.y, m.to_one_knee = kToOneKnee * shape(m.node[leg(0)]).at.y;
    for (int i = 0; i < kBones; ++i)
        if (m.node[i] >= 0) m.bind[i] = shape(m.node[i]).turn;
    for (int side = 0; side < 2; ++side) {
        const int a = arm(side), l = leg(side);
        const Place foot = shape(m.node[l + 2]);
        m.heel[side] = rotate(inverse(foot.turn), float3(foot.at.x, 0, foot.at.z - 0.045f) - foot.at);
        m.forearm[side] = normalize(shape(m.node[a + 3]).at - shape(m.node[a + 2]).at);
        const Helper all[] = {{0, a, a, a + 1}, {0, a + 1, a + 1, a + 2}, {0, kPelvis, kPelvis, l}, {0, l, l, l + 1}, {0, a + 2, 0, 0, 0.5f}, {0, a + 2, 0, 0, 1}, {0, a + 2, a + 2, a + 3}};
        for (size_t i = 0; i < std::size(all); ++i) {
            Helper h = all[i];
            h.node = model.find_node(std::string(kHelpers[i]) + (side ? "_r" : "_l"));
            if (h.node < 0) continue;
            h.bind = shape(h.node).turn;
            m.helpers.push_back(h);
        }
    }

    const int gear[3] = {moves.find_node("feed"), moves.find_node("action"), moves.find_node("spare")};

    // Reads one clip at even steps. Bones it does not move are left out.
    const auto read = [&](const Clip& clip) {
        Take t;
        t.length = t.ready = max(clip.length, 0.001f);
        for (const ClipEvent& e : clip.events) {
            if (e.name == "ready") t.ready = e.time;
            if (e.name == "magazine-drop") t.drop = e.time;
            if (e.name == "spare") t.spare = e.time;
            if (e.name == "swap" || (e.name == "pouch" && t.back < 0)) t.back = e.time;
        }
        size_t keys = 1;
        for (const Track& track : clip.tracks) keys = std::max(keys, track.times.size());
        t.steps = keys <= 1 ? 1 : std::max(1, int(t.length * (t.length > 3 ? 30.f : 60.f) + 0.5f));
        const Track *turns[kBones] = {}, *moved[kBones] = {}, *gear_turns[3] = {}, *gear_moves[3] = {};
        for (const Track& track : clip.tracks) {
            for (int i = 0; i < 3; ++i)
                if (track.node == gear[i]) (track.part == Track::Part::kTurn ? gear_turns : gear_moves)[i] = &track;
            const int part = part_of_node[size_t(track.node)];
            if (part < 0) continue;
            if (track.part == Track::Part::kTurn) turns[part] = &track;
            if (track.part == Track::Part::kMove) moved[part] = &track;
        }
        for (int i = 0; i < kBones; ++i)
            if (turns[i]) t.parts.push_back(uint8_t(i));
        std::vector<float3> held;  // Where the next magazine is, seen from the left hand.
        const bool trunk = turns[kChestBone] != nullptr;
        const bool hands = turns[arm(0)] && turns[arm(1)] && turns[kWeaponBone];
        if (trunk) t.parts.push_back(kChest), t.parts.push_back(kHead);
        if (hands) t.parts.push_back(kLeftHand);
        t.turns.reserve(size_t(t.steps + 1) * t.parts.size());  // No more than that, because it stays.
        for (int s = 0; s <= t.steps; ++s) {
            const float time = t.length * float(s) / float(t.steps);
            HunterPose p = m.quiet;
            float v[4];
            for (int i = 0; i < kBones; ++i) {
                if (turns[i]) turns[i]->sample(time, v), p.turn[size_t(i)] = unit(Quat{v[0], v[1], v[2], v[3]});
                if (moved[i] && i == kPelvis) moved[i]->sample(time, v), p.hips = m.root.at + rotate(m.root.turn, {v[0], v[1], v[2]});
                if (moved[i] && i == kWeaponBone) moved[i]->sample(time, v), p.weapon = {v[0], v[1], v[2]};
            }
            if (turns[kPelvis]) p.turn[kPelvis] = m.root.turn * p.turn[kPelvis];
            if (trunk) {
                const Quat chest = p.turn[0] * p.turn[1] * p.turn[2] * p.turn[3];
                p.turn[kChest] = chest * inverse(m.spine[kChestBone]);
                p.turn[kHead] = chest * p.turn[kNeck] * p.turn[kHeadBone] * inverse(m.spine[kHeadBone]);
            }
            Place left;
            if (hands) {
                left = seen_from(hand_of(m, p, 1) * Place{p.turn[kWeaponBone], p.weapon}, hand_of(m, p, 0));
                p.turn[kLeftHand] = left.turn;
                t.left_hand.push_back(left.at);
            }
            if (moved[kPelvis]) t.hips.push_back(p.hips);
            if (moved[kWeaponBone]) t.weapon.push_back(p.weapon);
            for (uint8_t part : t.parts) t.turns.push_back(p.turn[part]);
            for (int i = 0; i < 3; ++i) {
                if (!gear_turns[i] || !gear_moves[i]) continue;
                Place g;
                gear_turns[i]->sample(time, v), g.turn = unit(Quat{v[0], v[1], v[2], v[3]});
                gear_moves[i]->sample(time, v), g.at = {v[0], v[1], v[2]};
                t.gear[i].push_back(g);
                if (hands && i == (t.spare < 0 ? 0 : 2)) held.push_back(seen_from(left, g).at);
            }
        }
        // The next magazine is not on show before it is in the hand.
        float& shows = t.spare < 0 ? t.back : t.spare;
        if (t.drop >= 0 && !held.empty()) shows = held_from(shows, t.length / float(t.steps), [&](float time) { return held[size_t(clamp(time / t.length, 0, 1) * float(t.steps))]; });
        return t;
    };

    // The stance comes first, because the others are measured from it.
    const Clip* quiet = moves.find_clip("stand");
    if (!quiet) {
        error = "The Hunter's movements have no clip called stand";
        return nullptr;
    }
    mix_in(m.quiet, read(*quiet), 0, 1);
    m.quiet.turn[kChest] = m.quiet.turn[kHead] = Quat{};
    m.spine[0] = m.quiet.turn[0];
    for (int i = 1; i <= kHeadBone; ++i) m.spine[i] = m.spine[i - 1] * m.quiet.turn[size_t(i)];
    for (int side = 0; side < 2; ++side) {
        m.leg_length[side] = length(m.at[leg(side) + 1]) + length(m.at[leg(side) + 2]);
    }
    for (const Clip& clip : moves.clips) m.takes[clip.name] = read(clip);

    const auto find = [&](const std::string& name, bool needed = true) -> const Take* {
        const auto t = m.takes.find(name);
        if (t != m.takes.end()) return &t->second;
        if (needed && error.empty()) error = "The Hunter's movements have no clip called " + name;
        return nullptr;
    };
    error.clear();
    m.idle = find("idle"), m.stand = find("stand"), m.sprint = find("sprint"), m.jump = find("jump"), m.reach = find("reach");
    m.fall = find("fall"), m.land = find("land"), m.dazzled = find("dazzled");
    for (int s = 0; s < 5; ++s)
        for (int w = 0; w < 8; ++w) m.gait[s][w] = find(std::string(kStyles[s]) + "-" + kWays[w]);
    m.slide_down[0] = find("slide-down-left"), m.slide_down[1] = find("slide-down-right"), m.slide_on = find("slide-on"), m.slide_up = find("slide-up");
    m.slide_low = find("slide-low"), m.kneel[0] = find("kneel-left"), m.kneel[1] = find("kneel-right"), m.kneeling[0] = find("kneeling-left"), m.kneeling[1] = find("kneeling-right");
    for (const Weapon& weapon : weapon_table()) {
        const std::string id = std::string("-") + weapon.id;
        WeaponMoves w;
        const bool melee = weapon.slot() == WeaponSlot::kMelee, one_hand = weapon.slot() != WeaponSlot::kPrimary;
        w.ready = find("ready" + id);
        if (one_hand) w.grip = find("grip" + id);
        else w.low = find("low" + id), w.sprint = find("sprint" + id), w.raised = find("raised" + id);
        if (melee) {
            w.swing[0] = find("swing" + id);
            w.swing[1] = find("swing-2" + id, false);
            if (!w.swing[1]) w.swing[1] = w.swing[0];
        } else {
            w.kneel = find("kneel" + id), w.creep = find("creep" + id);
            w.carry = find("carry" + id), w.slide = find("slide" + id), w.fire = find("fire" + id), w.draw = find("draw" + id);
            const char* const steps[5] = {"-down-80", "-down-40", "", "-up-40", "-up-80"};
            for (int i = 0; i < 5; ++i) w.aim[i] = find("aim" + id + steps[i]);
            for (int i = 0; i <= weapon.fast_reloads; ++i) {
                const std::string name = kReloadClips[i];
                WeaponMoves::Reload& r = w.reload[i];
                r.one = find(name + id), r.empty = find(name + "-empty" + id, !weapon.one_at_a_time);
                if (weapon.one_at_a_time) r.start = find(name + "-start" + id), r.end = find(name + "-end" + id);
            }
        }
        m.weapons.push_back(w);
    }
    if (!error.empty()) return nullptr;
    HunterPose at_ease = m.quiet;
    mix_in(at_ease, *m.idle, 0, 1);
    for (int side = 0; side < 2; ++side)
        for (int calm = 0; calm < 2; ++calm) {
            const HunterPose& p = calm ? at_ease : m.quiet;
            Place& foot = m.feet[side][calm] = {p.turn[kPelvis], p.hips};
            for (int i = 0; i < 3; ++i) foot = foot * Place{p.turn[size_t(leg(side) + i)], m.at[leg(side) + i]};
        }
    for (auto& [name, t] : m.takes)  // The left hand is on the weapon, except on the ones made for one hand.
        t.both = name.ends_with("-karambit") || name.ends_with("-mallet") || name.starts_with("grip-") || name.starts_with("raised-") ? 0.f : 1.f;

    m.rest = Stance::rest(model.nodes);
    std::vector<bool> seen(model.nodes.size());
    for (const ModelPart& part : model.parts)
        for (size_t i = 0; i < part.expressions.size() && !seen[size_t(part.node)]; ++i)
            if (part.expressions[i] == "blink") seen[size_t(part.node)] = true, m.blinks.push_back(m.rest.first_expression[size_t(part.node)] + int(i));
    return out;
}

HunterMotion::HunterMotion(std::shared_ptr<const HunterMoves> moves) : moves_(std::move(moves)), stance_(moves_->rest) {}

// Goes on to another movement of the arms, blending out of whatever they do now.
void HunterMotion::start(Doing what, float blend_seconds, float from) {
    now_.doing = what;
    now_.doing_for = from;
    now_.dropped = false;
    now_.arms_before = now_.arms;
    now_.change = 0;
    now_.change_takes = now_.fresh ? 0 : blend_seconds;
}

bool HunterMotion::let_go(LetGo& magazine) const {
    if (lets_go_) magazine = magazine_;
    return lets_go_;
}

void HunterMotion::act(const Event& e) {
    State& s = now_;
    const bool shells = moves_->weapons[s.weapon].reload[0].start != nullptr;
    const bool reloading = s.doing >= Doing::kReload;
    switch (e.what) {
        case What::kShot:
            s.shots = {0, s.shots[0], s.shots[1]};
            if (reloading || s.doing == Doing::kDraw) start(Doing::kNothing, 0.06f);
            break;
        case What::kSwing:
            s.other_swing = s.doing == Doing::kSwing && !s.other_swing;
            start(Doing::kSwing, 0.06f);
            break;
        case What::kReload: {
            const int style = std::min(int(e.seed), weapon_table()[s.weapon].fast_reloads);
            if (e.amount == 2 && shells) {
                const Take* empty = moves_->weapons[s.weapon].reload[s.style].empty;
                const bool loaded = s.doing == Doing::kReload && empty && s.doing_for > empty->ready - 0.15f;  // One is in, and the next follows at once.
                s.style = style;
                if (reloading && !loaded) ++s.shells_waiting;
                else start(Doing::kShell, 0.15f);
                break;
            }
            s.emptied = e.amount == 1;
            if (reloading && s.doing_for < 0.4f && s.style == style) break;  // It had already shown in the figure.
            s.style = style;
            s.shells_waiting = 0, s.last_shell_in = false;
            start(shells && !(s.emptied && moves_->weapons[s.weapon].reload[style].empty) ? Doing::kShellsStart : Doing::kReload, s.slide_arms > 0 ? 0.2f : 0.12f);  // From the ground the hand has further to go.
            break;
        }
        case What::kReloaded: s.last_shell_in = true; break;
        case What::kJump: s.jumped = true; break;
        default: break;
    }
}

void HunterMotion::update(const Client::Figure& figure, float seconds, const Ground& ground) {
    seconds = clamp(seconds, 0, 0.1f);
    Client::Figure f = figure;
    f.weapon = uint8_t(std::min(size_t(f.weapon), moves_->weapons.size() - 1));
    const bool afloat = Swim().carries(f.wet, 1.75f, Swim().hunter, f.grounded, f.velocity.y);
    now_.swim = now_.fresh ? (afloat ? 1.f : 0.f) : towards(now_.swim, afloat ? 1.f : 0.f, seconds / (afloat ? 0.35f : 0.22f));
    if (afloat) f.crouching = f.sliding = false;
    follow(f, seconds);
    slide(f, seconds);
    crouch(f, seconds);
    const HunterPose body = legs_and_body(f, seconds);
    const HunterPose arms = hold(f, body, seconds);
    put_together(f, body, arms, seconds, ground);
    face(seconds);
    now_.fresh = false;
}

// From the figure to what drives the movement: smooth speeds, and how long it has been since anything happened.
void HunterMotion::follow(const Client::Figure& f, float seconds) {
    State& s = now_;
    const float3 flat(f.velocity.x, 0, f.velocity.z);
    const float facing = f.yaw + kPi;
    if (s.fresh) {
        s.facing = facing, s.pitch = f.pitch, s.going = flat, s.weapon = f.weapon;
        s.aim = f.aiming ? 1.f : 0.f, s.dazzled = f.dazzled ? 1.f : 0.f;
        s.dice = 0x9e3779b9u * (f.player + 1u);
        s.clock = roll() * moves_->idle->length;  // So that a row of Hunters does not breathe as one.
        s.next_blink = 0.5f + 3 * roll();
        s.stride = roll();
        if (!f.grounded) s.air = 1, s.air_for = 1;
    }
    s.at = f.position;
    const float turned = wrap_angle(facing - s.facing), looked = abs(turned) + abs(f.pitch - s.pitch);
    s.facing = facing, s.pitch = f.pitch;
    s.hips_behind -= turned;  // Their hips stay as they were in the world.
    s.going = mix(s.going, flat, 1 - exp(-12 * seconds));
    s.clock += seconds;
    // It starts before nothing is left, and takes a while to calm down.
    const float tired = f.winded ? 1 : 0.8f * saturate(1 - f.breath / 0.6f);
    s.tired = towards(s.tired, tired, seconds / (tired > s.tired ? 0.6f : 2.5f));
    s.panting = round_and_round(s.panting + seconds * mix(0.45f, 0.75f, s.tired), 1);

    if (!f.grounded) {
        if (s.air_for == 0 && f.velocity.y > 3) s.jumped = true;
        s.air_for += seconds;
        s.falling = max(-f.velocity.y, 0);
    } else {
        if (s.air > 0.3f && s.air_for > 0 && s.swim <= 0) s.landed_for = 0, s.landed_hard = saturate(s.falling / 7);
        s.air_for = 0;
        if (s.air == 0) s.jumped = false;
    }
    // Down a flight of stairs they leave the ground again and again, for a moment only.
    const bool flying = !f.grounded && s.swim <= 0 && (s.jumped || s.air_for > 0.14f);
    s.air = towards(s.air, flying ? 1.f : 0.f, seconds / (flying ? (s.jumped ? 0.07f : 0.20f) : 0.10f));
    s.landed_for += seconds;

    const bool still_looking = looked > radians(18) * seconds;
    s.still_facing = still_looking ? 0 : s.still_facing + seconds;
    const bool busy = still_looking || length(s.going) > 0.2f || f.aiming || f.reloading || f.dazzled || f.crouching || !f.grounded || s.doing != Doing::kNothing || s.shots[0] < 0.6f;
    s.calm = busy ? 0 : s.calm + seconds;
    s.relaxed = towards(s.relaxed, s.calm > kAtEase ? 1.f : 0.f, seconds / (s.calm > 0 ? 1.5f : 0.28f));
    s.dazzled = towards(s.dazzled, f.dazzled ? 1.f : 0.f, seconds / (f.dazzled ? 0.12f : 0.35f));
    s.dazzled_for = s.dazzled > 0 ? s.dazzled_for + seconds : 0;
}

// Down to the ground out of a run, along it, and up again.
void HunterMotion::slide(const Client::Figure& f, float seconds) {
    State& s = now_;
    const float speed = length(s.going);
    if (f.sliding && !s.sliding) {
        // The foot on the ground pushes off. Late in a step it has done so already.
        const float step = round_and_round(s.stride + 0.08f, 0.5f);
        s.pushed = round_and_round(s.stride + 0.08f, 1) < 0.5f ? 0 : 1;
        s.slide_for = s.fresh ? moves_->slide_down[0]->length : clamp((step - 0.25f) * 0.25f, 0, 0.05f);
        s.slid = 0, s.risen = -1;
        if (s.fresh) s.slide = s.slide_arms = 1;
    } else if (!f.sliding && s.sliding) {
        s.risen = s.rising_for = 0;
        s.to_a_knee = f.crouching;
        if (s.to_a_knee) s.crouch = 1, s.crouch_speed = 0, s.knee = 1;
    }
    s.sliding = f.sliding;
    if (max(s.slide, s.slide_arms) == 0 && !s.sliding) return;

    const float3 way = rotate(inverse(turned_by(s.facing)), s.going);
    const float left = speed > 0.3f ? atan2(way.x, way.z) : s.slide_way, most = radians(75);
    // Looking back over the shoulder, the hips stay on the side where they are.
    const float goal = abs(left) > radians(140) ? (s.slide_way < 0 ? -most : most) : clamp(left, -most, most);
    s.slide_way = s.slide == 0 || s.fresh ? goal : towards(s.slide_way, goal, 9 * seconds);
    s.slide_for += seconds, s.slid += speed * seconds;
    if (s.sliding) {
        s.slide = towards(s.slide, 1, seconds / 0.16f);
        s.slide_arms = towards(s.slide_arms, 1, seconds / 0.24f);
    } else if (!f.grounded) {
        s.risen = -1;
        s.slide = towards(s.slide, 0, seconds / 0.30f);  // Up into a jump.
        s.slide_arms = towards(s.slide_arms, 0, seconds / 0.30f);
    } else {
        // By the way they make, so that the foot ahead stands still on the ground.
        if (s.risen < 0) s.risen = s.rising_for = 0;
        s.rising_for += seconds;
        s.risen += clamp(s.to_a_knee ? min(speed, length(float2(f.velocity.x, f.velocity.z))) : speed, 2.4f, 5.f) * seconds;
        const float way_up = s.to_a_knee ? moves_->to_one_knee : moves_->get_up;
        s.slide = min(s.slide, 1 - smoothstep(0.6f, 1, s.risen / way_up));
        s.slide_arms = towards(s.slide_arms, 0, seconds / 0.24f);
        if (s.risen > way_up && s.slide_arms == 0) s.risen = -1;
    }
}

// Down on one knee and up again. It can turn round at any time, so it is a spring and not a clip that plays.
void HunterMotion::crouch(const Client::Figure& f, float seconds) {
    State& s = now_;
    const float goal = f.crouching ? 1.f : 0.f, before = s.crouch;
    if (s.fresh) s.crouch = goal, s.crouch_speed = 0;
    else if (s.to_a_knee && s.risen >= 0 && s.slide >= 1) s.crouch = 1, s.crouch_speed = 0;  // First up from the ground.
    else if (!f.sliding) {
        const float quick = f.crouching ? kDownFast : kUpFast, off = s.crouch - goal, push = s.crouch_speed + quick * off, fade = exp(-quick * seconds);
        s.crouch = goal + (off + push * seconds) * fade;
        s.crouch_speed = (s.crouch_speed - quick * push * seconds) * fade;
        if (abs(s.crouch - goal) < 0.004f && abs(s.crouch_speed) < 0.1f) s.crouch = goal, s.crouch_speed = 0;
    } else {
        s.crouch = towards(s.crouch, 0, seconds / 0.2f), s.crouch_speed = 0;
    }
    s.crouch = saturate(s.crouch);
    if (s.crouch > 0) s.other_way = s.knee == 1 ? 1.f : 0.f;
    else s.other_way = towards(s.other_way, 0, seconds / 0.45f);
    if (before == 0 && s.crouch > 0 && s.moving == 0 && s.other_way == 0) s.knee = 0;
    s.shuffle = s.fresh ? 0 : mix(s.shuffle, s.turning || s.feet[size_t(1 - s.knee)].stepping >= 0 ? 1.f : 0.f, 1 - exp(-14 * seconds));
}

// The crouch of someone who stays where they are.
void HunterMotion::kneel(HunterPose& body) const {
    const HunterMoves& m = *moves_;
    const State& s = now_;
    if (s.crouch <= 0 && s.other_way <= 0) return;
    const Take &down = *m.kneel[s.knee], &there = *m.kneeling[s.knee];
    HunterPose low = body;
    mix_in(low, down, s.crouch * (1 - 0.08f * s.shuffle) * down.length, 1);
    mix_in(low, there, round_and_round(s.clock, there.length), smoothstep(0.9f, 1, s.crouch) * (1 - s.shuffle));
    // From the left foot ahead they go down out of the stance itself. With the right one ahead they have to change their feet once they are up.
    mix_in(body, low, s.knee == 1 ? ease(s.other_way) : smoothstep(0, 0.25f, s.crouch));
}

void HunterMotion::lie_down(HunterPose& body) const {
    const HunterMoves& m = *moves_;
    const State& s = now_;
    if (s.slide <= 0) return;
    const float speed = length(s.going);
    const Take &down = *m.slide_down[s.pushed], &on = *m.slide_on, &up = s.to_a_knee ? *m.slide_low : *m.slide_up;
    HunterPose low = body;
    mix_in(low, down, s.slide_for, 1, s.slide_way);
    mix_in(low, on, 1 - smoothstep(3.4f, 6.4f, speed), smoothstep(down.length - 0.15f, down.length, s.slide_for), s.slide_way);
    // The ground is not smooth.
    const float rough = saturate(speed / 6) * smoothstep(0.2f, 0.3f, s.slide_for) * (s.risen < 0 ? 1.f : 0.f), d = 2 * kPi * s.slid;
    const float bump = rough * (0.6f * sin(d / 0.61f) + 0.4f * sin(d / 0.37f + 1)), after = rough * (0.6f * sin(d / 0.61f - 1.1f) + 0.4f * sin(d / 0.37f - 0.6f));
    low.hips.y += 0.005f * bump;
    if (s.risen >= 0) {
        // Getting up starts from the slowest slide. What they are away from that is gone within a moment.
        HunterPose slow = body, rise = body;
        mix_in(slow, on, on.length, 1, s.slide_way), mix_in(rise, up, s.risen / (s.to_a_knee ? m.to_one_knee : m.get_up) * up.length, 1, s.slide_way);
        const float left = 1 - smoothstep(0, 0.16f, s.rising_for);
        for (size_t i = 0; i < low.turn.size(); ++i) low.turn[i] = rise.turn[i] * part_of(inverse(slow.turn[i]) * low.turn[i], left);
        low.hips = rise.hips + (low.hips - slow.hips) * left;
    }
    // They lean back from where they slide to, wherever they look.
    const Quat way = turned_by(s.slide_way);
    low.turn[kChest] = way * low.turn[kChest] * around({1, 0, 0}, radians(1.3f) * after) * inverse(way);
    mix_in(body, low, ease(s.slide));
}

// Standing, walking, running, in the air: the whole body, with empty hands.
HunterPose HunterMotion::legs_and_body(const Client::Figure& f, float seconds) {
    const HunterMoves& m = *moves_;
    State& s = now_;
    HunterPose body = m.quiet;
    mix_in(body, *m.stand, round_and_round(s.clock, m.stand->length), 1 - 0.6f * s.aim);
    mix_in(body, *m.idle, round_and_round(s.clock, m.idle->length), ease(s.relaxed));
    kneel(body);

    const float speed = length(s.going) * (1 - s.swim);  // In the water they don't walk.
    const float before = s.moving;
    // Slower than a walk, the steps get smaller.
    const float moving = speed < 0.12f ? 0 : sqrt(saturate(speed / mix(kStyleSpeed[0], kCrouchSpeed[0], s.crouch)));
    s.moving = s.crouch > 0 && !s.fresh ? towards(s.moving, moving, seconds / (moving > s.moving ? 0.14f : 0.22f)) : moving;  // From one knee the legs have further to go than from the stance.
    if (s.moving > 0) {
        const float3 way = rotate(inverse(turned_by(s.facing)), s.going);
        const float left = atan2(way.x, way.z);  // Which way they go, to the left of where they look.
        if (s.backwards ? abs(left) < radians(103) : abs(left) > radians(122)) s.backwards = !s.backwards;
        const float back = s.backwards ? 1.f : 0.f;
        if (before == 0 && !s.fresh) {
            // Standing, the right foot goes first. From one knee it is the foot behind, or the one ahead if they go back.
            if (s.crouch < 0.5f) s.stride = 0.3f;
            else s.stride = round_and_round((s.backwards ? kCrouchedOnGround - kFromOneKnee : kFromOneKnee) + (s.knee == 1 ? 0.5f : 0.f), 1);
        }
        s.back = s.fresh || before == 0 ? back : towards(s.back, back, seconds / 0.26f);

        const float usual = speed / weapon_table()[f.weapon].speed;
        const float sprint = !s.backwards && !f.aiming && abs(left) < radians(68) ? smoothstep(5.1f, 5.9f, usual) : 0.f;
        s.raise = sprints_.raised(sprint > 0 || s.sprinting > 0, f.player);
        s.sprinting = s.fresh ? sprint : towards(s.sprinting, sprint, seconds / 0.16f);

        struct Part {
            const Take* take;
            float share, stride, turned;
        } parts[17];
        int count = 0;
        const float low = s.crouch;
        const auto add = [&](const Take* take, float share, float speed_of, float turned) {
            if (share > 0.001f) parts[count++] = {take, share, speed_of * take->length, turned};
        };
        const float fast = clamp(speed, kStyleSpeed[0], kStyleSpeed[2]);
        const int style = fast < kStyleSpeed[1] ? 0 : 1;
        const float faster = (fast - kStyleSpeed[style]) / (kStyleSpeed[style + 1] - kStyleSpeed[style]);
        const float hurried = saturate((speed - kCrouchSpeed[0]) / (kCrouchSpeed[1] - kCrouchSpeed[0]));
        for (int half = 0; half < 2; ++half) {
            const float share = (half ? s.back : 1 - s.back) * (1 - s.sprinting);
            // Counted in eighths of a turn from straight ahead or straight back. The hips make up for what no clip covers.
            const float eighths = (half ? wrap_angle(left - kPi) : left) / radians(45), most = half ? 1.f : 2.f;
            const float k = clamp(eighths, -most, most), rest = clamp(eighths - k, -0.5f, 0.5f) * radians(45);
            const float first = min(floor(k), most - 1);
            const int from = int(first) + (half ? 4 : 8);
            for (int side = 0; side < 2; ++side)
                for (int st = 0; st < 2; ++st) {
                    const int way_to = (from + side) % 8;
                    const float part = share * (side ? k - first : 1 - (k - first));
                    add(m.gait[style + st][way_to], part * (1 - low) * (st ? faster : 1 - faster), kStyleSpeed[style + st], rest);
                    add(m.gait[3 + st][way_to], part * low * (st ? hurried : 1 - hurried), kCrouchSpeed[st], rest);
                }
        }
        add(m.sprint, s.sprinting, kStyleSpeed[3], clamp(left, -radians(50), radians(50)));

        float all = 0, stride = 0;
        for (int i = 0; i < count; ++i) all += parts[i].share, stride += parts[i].share * parts[i].stride;
        stride *= s.moving / all;
        float step = speed * seconds / stride;
        // Off the ground the legs swing on until they are far apart, and wait like that for the next step.
        if (s.air_for > 0) step = min(step, round_and_round(kLegsApart - s.stride, 0.5f) * min(9 * seconds, 1.f));
        s.stride = round_and_round(s.stride + step, 1);
        // Getting up from a slide ends in the middle of a step.
        if (s.risen >= 0 && s.slide >= 1) s.stride = round_and_round(s.to_a_knee ? 0.5f + kFromOneKnee - (m.to_one_knee - s.risen) / stride : kGetUpInto - (m.get_up - s.risen) / stride, 1);
        HunterPose stepping = body;
        float so_far = 0;
        for (int i = 0; i < count; ++i) so_far += parts[i].share, mix_in(stepping, *parts[i].take, s.stride * parts[i].take->length, parts[i].share / so_far, parts[i].turned);
        mix_in(body, stepping, mix(s.moving, ease(s.moving), s.crouch));
        // Whichever foot is ahead when they stop stays there.
        if (s.moving >= 1 && !(s.to_a_knee && s.risen >= 0)) s.knee = round_and_round((s.backwards ? kCrouchedOnGround - s.stride : s.stride) + 0.25f, 1) < 0.5f ? 0 : 1;
    } else {
        s.sprinting = 0;
        sprints_.raised(false, f.player);
    }

    if (s.air > 0) {
        HunterPose up = body;
        const float jump = m.jump->length, reach = m.reach->length, t = s.air_for > 0 ? s.air_for : jump + reach;
        if (s.jumped && t < jump) mix_in(up, *m.jump, t, 1);
        else if (s.jumped && t < jump + reach) mix_in(up, *m.reach, t - jump, 1);
        else mix_in(up, *m.reach, reach, 1), mix_in(up, *m.fall, round_and_round(t, m.fall->length), s.jumped ? smoothstep(jump + reach, jump + reach + 0.3f, t) : 1.f);
        // Whoever jumps at a run leaps, with one leg ahead.
        const float leap = s.moving > 0 ? smoothstep(2.5f, 5.5f, speed) * (1 - s.back) : 0.f;
        mix_in(body, up, ease(s.air) * (1 - 0.7f * leap));
    }
    if (s.landed_for < m.land->length)
        mix_in(body, *m.land, s.landed_for, s.landed_hard * (1 - s.moving) * (1 - ease(s.air)) * (1 - smoothstep(m.land->length - 0.15f, m.land->length, s.landed_for)));
    lie_down(body);
    swim(body, f, seconds);
    return body;
}

// The water carries them. On the spot the legs tread it like the blades of an egg beater. On the way they lie on it and
// kick, the flatter the faster, with the chest and the head up so that they can see and shoot.
void HunterMotion::swim(HunterPose& body, const Client::Figure& f, float seconds) {
    const HunterMoves& m = *moves_;
    State& s = now_;
    if (s.swim <= 0) {
        s.lean = {}, s.flat = 0;
        return;
    }
    const float3 way = rotate(inverse(turned_by(s.facing)), s.going);
    const float speed = length(way), go = smoothstep(0.3f, 2.4f, speed), dives = smoothstep(0.6f, 1.8f, -f.velocity.y);
    // Backwards and to the side they stay more upright.
    const float2 lies = float2(way.x * radians(26), way.z * (way.z > 0 ? radians(58) : radians(18))) * (go / max(speed, 0.01f)) + float2(0, radians(22) * dives);
    s.lean = s.fresh ? lies : s.lean + (lies - s.lean) * (1 - exp(-5 * seconds));
    s.flat = s.fresh ? max(go, dives) : mix(s.flat, max(go, dives), 1 - exp(-6 * seconds));
    s.kick = round_and_round(s.kick + seconds * mix(0.85f, mix(1.7f, 2.3f, smoothstep(2.6f, 3.5f, speed)), max(go, 0.6f * dives)), 1);
    const float angle = length(s.lean);
    const Quat tilt = angle > 1e-4f ? around({s.lean.y / angle, 0, -s.lean.x / angle}, angle) : Quat{};

    HunterPose wet = m.quiet;
    wet.turn[kPelvis] = tilt * m.quiet.turn[kPelvis];
    // The chest stays where it is, and the hips come up behind it.
    const float3 to_chest = rotate(m.spine[0], m.at[kSpine]) + rotate(m.spine[1], m.at[2]) + rotate(m.spine[2], m.at[kChestBone]);
    wet.hips = m.quiet.hips + to_chest - rotate(tilt, to_chest) + float3(0, 0.012f * sin(4 * kPi * s.kick) * (1 - go), 0);
    wet.turn[kChest] = part_of(tilt, 0.42f), wet.turn[kHead] = part_of(tilt, 0.12f);
    // Short ones float higher, or they would see and breathe nothing but water.
    wet.hips.y += clamp(1.25f - m.quiet.hips.y - to_chest.y, 0, 0.3f);
    const float flat = s.flat;
    for (int side = 0; side < 2; ++side) {
        const float out = side ? -1.f : 1.f, t = 2 * kPi * (s.kick + 0.5f * float(side));
        // Angles from straight down: thigh, shin and foot. Behind them is positive, and so is a foot that points down.
        const float thigh = mix(radians(-46) + radians(13) * sin(t), radians(17) * sin(t), flat);
        const float shin = mix(radians(30) + radians(30) * sin(t + 1.9f), thigh + radians(13) + radians(13) * sin(t - 1.1f), flat);
        const float foot = shin + mix(radians(12) + radians(22) * sin(t + 2.6f), radians(48) + radians(10) * sin(t - 1.6f), flat);
        const float wide = mix(radians(24) + radians(7) * cos(t), radians(3), flat), turned = mix(radians(16) * cos(t + 1.9f), 0, flat);
        const auto swung = [&](float bent, float aside) { return tilt * around({0, 0, 1}, out * aside) * around({1, 0, 0}, bent); };
        Quat was = m.quiet.turn[kPelvis], now = wet.turn[kPelvis];
        const Quat goal[3] = {swung(thigh, wide), swung(shin, wide - turned), swung(foot, wide - turned)};
        for (int i = 0; i < 3; ++i) {
            const size_t part = size_t(leg(side) + i);
            was = was * m.quiet.turn[part];
            // How a leg stands in the stance is taken out, all but how the foot points outwards.
            const float3 along = i < 2 ? normalize(rotate(was, m.at[leg(side) + i + 1])) : float3(0, -1, 0);
            const Quat next = goal[i] * between(along, {0, -1, 0}) * was;
            wet.turn[part] = inverse(now) * next;
            now = next;
        }
    }
    const HunterPose before = body;  // The arms have their own way with the water.
    mix_in(body, wet, ease(s.swim));
    for (int i = kArms; i < kWeaponBone + 1; ++i) body.turn[size_t(i)] = before.turn[size_t(i)];
    body.weapon = before.weapon, body.left_hand = before.left_hand, body.both = before.both;
}

// The weapon is in the right hand, above the water, and the left one pulls: out ahead, round to the side and back in.
void HunterMotion::stroke(HunterPose& arms, float seconds, bool busy) {
    const HunterMoves& m = *moves_;
    State& s = now_;
    const float free = s.swim > 0.5f && !busy ? 1.f : 0.f;
    s.free_arm = s.fresh ? free : towards(s.free_arm, free, seconds / (free > 0 ? 0.35f : 0.18f));
    if (s.free_arm <= 0) return;
    const float speed = length(s.going), go = smoothstep(0.3f, 2.2f, speed);
    s.stroke = round_and_round(s.stroke + seconds * mix(0.55f, mix(0.80f, 1.15f, smoothstep(2.6f, 3.5f, speed)), go), 1);
    // The pull takes longer than the way back.
    const float t = s.stroke + 0.08f * sin(2 * kPi * s.stroke), a = 2 * kPi * t, big = m.leg_length[0] / 0.9f;
    const float3 pulls(0.33f - 0.20f * cos(a), 0.02f - 0.16f * sin(a), 0.38f + 0.26f * cos(a + 0.4f));
    const float3 sculls(0.36f + 0.12f * cos(a), -0.20f + 0.03f * sin(2 * a), 0.26f + 0.05f * sin(a));
    const float3 at = mix(sculls, pulls, go) * big;
    // Fingers ahead, and the palm the way it pushes.
    const Quat chest = m.spine[kChestBone];
    Place hand = hand_of(m, m.quiet, 0);
    const float3 fingers = normalize(mix(float3(0.45f, -0.25f, 0.9f), float3(0.1f + 0.35f * sin(a), -0.30f, 0.9f), go));
    const float3 palm = normalize(mix(float3(-0.25f * cos(a), -1, 0), float3(0.55f, -0.75f, -0.35f), go * saturate(0.5f + 0.5f * sin(a))));
    // How that hand lies in the stance: along the middle finger, and out of the palm.
    const float3 along = normalize(m.at[arm(0) + 4 + 3]), across = normalize(m.at[arm(0) + 4] - m.at[arm(0) + 4 + 9]), down = normalize(cross(along, across));
    const auto frame = [](float3 x, float3 y) {  // Of these two directions.
        x = normalize(x);
        const float3 z = normalize(cross(x, y));
        const Quat first = between({1, 0, 0}, x);
        const float3 now = rotate(first, {0, 0, 1});
        return around(x, atan2(dot(cross(now, z), x), dot(now, z))) * first;
    };
    // The chest leans over the water, and the arms reach along it.
    const Quat level = looking_up(0.42f * s.lean.y);
    hand.turn = inverse(chest) * level * frame(fingers, palm) * inverse(frame(along, down));
    hand.at = rotate(inverse(chest), rotate(level, at));
    HunterPose swims = arms;
    // The right one keeps the muzzle out of it.
    const Quat up = inverse(chest) * looking_up(0.42f * s.lean.y + radians(26) + radians(3) * sin(a)) * chest;
    const float3 shoulder = m.at[arm(1)] + rotate(arms.turn[size_t(arm(1))], m.at[arm(1) + 1]);
    const Place held = hand_of(m, arms, 1);
    lead_hand(m, swims, 1, {up * held.turn, shoulder + rotate(up, held.at - shoulder) + rotate(inverse(chest), float3(0, 0.05f, 0.02f) * big)});
    lead_hand(m, swims, 0, hand);
    swims.both = 0;
    mix_in(arms, swims, ease(s.free_arm));
}

// What the arms do with the weapon, and how that turns the chest and the head.
HunterPose HunterMotion::hold(const Client::Figure& f, const HunterPose& body, float seconds) {
    const HunterMoves& m = *moves_;
    State& s = now_;
    for (float& t : s.shots) t += seconds;
    bool other_weapon = false;
    if (f.weapon != s.weapon) {
        s.weapon = f.weapon;
        s.shots = {10, 10, 10};
        s.aim = 0;
        other_weapon = true;
        start(m.weapons[f.weapon].draw ? Doing::kDraw : Doing::kNothing, 0.12f);
    }
    const WeaponMoves& w = m.weapons[s.weapon];
    const Weapon& rules = weapon_table()[s.weapon];

    // What the figure says counts. The events only set the timing.
    if (f.reloading && s.doing < Doing::kReload && s.doing != Doing::kDraw && s.shots[0] > 0.1f && w.reload[0].one) {
        s.shells_waiting = 0, s.last_shell_in = false;
        s.style = 0, s.emptied = f.empty;
        const Take& take = f.empty && w.reload[0].empty ? *w.reload[0].empty : *w.reload[0].one;
        const float missed = s.fresh ? 0.35f * take.ready : 0.f;
        const bool shells = w.reload[0].start && &take == w.reload[0].one;
        start(shells ? Doing::kShellsStart : Doing::kReload, s.slide_arms > 0 ? 0.2f : 0.12f, shells ? 0 : missed);
    }
    const auto take_of = [&](Doing what) -> const Take* {
        const WeaponMoves::Reload& r = w.reload[s.style];
        switch (what) {
            case Doing::kDraw: return w.draw;
            case Doing::kSwing: return w.swing[s.other_swing ? 1 : 0];
            case Doing::kReload: return s.emptied && r.empty ? r.empty : r.one;
            case Doing::kShellsStart: return r.start;
            case Doing::kShell: return r.one;
            case Doing::kShellsEnd: return r.end;
            default: return nullptr;
        }
    };
    const Take* doing = take_of(s.doing);
    if (!doing) s.doing = Doing::kNothing;
    else {
        s.doing_for += seconds;
        const float over = s.doing_for - doing->length;
        if (s.doing == Doing::kReload && !f.reloading && s.doing_for > 0.3f && s.doing_for < doing->ready - 0.2f) start(Doing::kNothing, 0.18f);
        else if (s.doing == Doing::kShellsStart || s.doing == Doing::kShell) {
            if (!f.reloading && !s.last_shell_in && s.doing_for > 0.3f) start(Doing::kShellsEnd, 0.1f);  // Called off.
            else if (over >= 0) {
                if (s.doing == Doing::kShellsStart) start(Doing::kShell, 0, over);
                else if (s.shells_waiting > 0) --s.shells_waiting, start(Doing::kShell, 0, min(over, 0.05f));
                else if (s.last_shell_in) start(Doing::kShellsEnd, 0, min(over, 0.05f));
                else if (over > 0.35f) start(Doing::kShell, 0.05f);  // The news of the next one got lost.
            }
        } else if (over >= 0) start(Doing::kNothing, 0.18f);
        doing = take_of(s.doing);
    }

    // Up at the eye while they aim, and for a moment after a shot from the hip.
    const bool shooting = w.fire && s.shots[0] < max(0.45f, w.fire->length);
    const bool aiming = w.aim[0] && (f.aiming || shooting) && s.doing == Doing::kNothing && !f.dazzled;
    s.aim = towards(s.aim, aiming ? 1.f : 0.f, seconds / (!aiming ? 0.22f : s.slide_arms > 0.5f ? 0.18f : shooting ? 0.07f : max(rules.aim_time, 0.05f)));
    if (!w.aim[0]) s.aim = 0;  // Nothing to aim with, whatever the figure says.

    HunterPose loose = body;  // Arms as they swing or hang, with the weapon in the right hand.
    loose.turn[kChest] = loose.turn[kHead] = Quat{};
    loose.both = 0;
    if (w.grip) mix_in(loose, *w.grip, 0, 1);
    HunterPose arms = loose;
    const float time = round_and_round(s.clock, m.idle->length), relaxed = ease(s.relaxed);
    const float busy_legs = max(s.moving * s.moving, s.air);
    s.swinging = s.fresh ? busy_legs : towards(s.swinging, busy_legs, seconds / 0.25f);
    const float moving = ease(s.swinging), stride = s.stride;
    mix_in(arms, *w.ready, 0, 1);
    if (w.low) {
        mix_in(arms, *w.low, time, relaxed);
        for (int part : {kChest, kHead}) arms.turn[size_t(part)] = part_of(arms.turn[size_t(part)], 1 - relaxed);
    } else {
        mix_in(arms, loose, relaxed);
    }
    if (w.carry) mix_in(arms, *w.carry, stride * w.carry->length, moving);
    else mix_in(arms, loose, moving * (1 - 0.75f * s.crouch));  // Crouched, the hands stay up in front of them.
    if (w.kneel) {
        HunterPose low = arms;
        mix_in(low, *w.kneel, 0, 1), mix_in(low, *w.creep, stride * w.creep->length, moving);
        mix_in(arms, low, s.crouch);
    }
    // A weapon is heavy: it takes longer to come up beside the head than the legs take to get going.
    const float raised = w.raised && s.raise ? s.sprinting : 0.f;
    s.raised = s.fresh ? raised : towards(s.raised, raised, seconds / (raised > s.raised ? 0.32f : 0.24f));
    if (!w.sprint) mix_in(arms, loose, s.sprinting);
    else if (!s.raise) mix_in(arms, *w.sprint, stride * w.sprint->length, s.sprinting);
    if (w.raised) mix_in(arms, *w.raised, stride * w.raised->length, ease(s.raised));
    if (s.slide_arms > 0) {
        const HunterPose up = arms;
        HunterPose down = arms;
        mix_in(down, loose, 1);  // One hand on the ground,
        if (w.slide) mix_in(down, *w.slide, s.slide_for, 1);  // and the weapon in the other.
        const float amount = ease(s.slide_arms);
        mix_in(arms, down, amount);
        // Coming up on one knee, the weapon goes the straight way to the shoulder. By their joints alone the arms would dip it into the knee ahead.
        if (w.slide && s.to_a_knee && !s.sliding && amount < 1) {
            const Place there = hand_of(m, up, 1), here = hand_of(m, down, 1);
            lead_hand(m, arms, 1, {blend(there.turn, here.turn, amount), mix(there.at, here.at, amount)});
        }
    }
    stroke(arms, seconds, aiming || shooting || doing || f.dazzled);
    if (s.aim > 0) {
        const float up = clamp(f.pitch * 180 / kPi / kAimSteps, -2, 2) + 2;
        const int i = std::min(int(up), 3);
        HunterPose aimed = arms;
        mix_in(aimed, *w.aim[i], 0, 1);
        mix_in(aimed, *w.aim[i + 1], 0, up - float(i));
        mix_in(arms, aimed, ease(s.aim));
    }
    if (doing) {
        // These clips begin and end in the resting hold of someone who stands. Crouched, that would point the weapon at the ground for a moment.
        const float left = doing->length - s.doing_for;
        float away = 1;
        if (s.doing == Doing::kReload || s.doing == Doing::kShellsStart) away *= smoothstep(0, 0.28f, s.doing_for);
        if (s.doing == Doing::kReload || s.doing == Doing::kShellsEnd) away *= smoothstep(0.05f, 0.45f, left);
        if (s.doing == Doing::kDraw) away = smoothstep(0, doing->length, left);
        mix_in(arms, *doing, s.doing_for, w.kneel ? mix(1, away, s.crouch) : 1);
    }
    const Take* working = doing ? doing : w.fire && s.shots[0] < w.fire->length ? w.fire : nullptr;
    for (size_t i = 0; i < gear_.size(); ++i) gear_[i] = working ? gear_at(*working, i, doing ? s.doing_for : s.shots[0]) : Joint{};
    // Shot empty, some weapons stand open until they are loaded: those whose reload begins like that.
    if (f.empty && w.reload[0].empty && s.doing < Doing::kReload)
        if (const Joint open = gear_at(*w.reload[0].empty, 1, 0); length(open.move) > 0.01f) gear_[1] = open;
    // Whoever comes into sight later than that has none in the hand, and nobody saw it fall.
    without_ = doing && doing->drop >= 0 && s.doing_for >= doing->drop && s.doing_for < doing->back;
    spare_ = doing && doing->spare >= 0 && s.doing_for >= doing->spare && s.doing_for < doing->back;
    lets_go_ = without_ && !s.dropped && s.doing_for - doing->drop < 0.1f;
    s.dropped = s.dropped || without_;
    if (lets_go_) {
        // The clip already carries the beginning of the fall, but there the weapon turns away under it, and a quick reload
        // flicks it just then. So it is measured beside the hips, as the chest turns too, less what the weapon did last, which comes on top.
        constexpr float kSoon = 0.03f, kAgo = 1.f / 60;
        const auto weapon = [&](float time) {
            HunterPose p = arms;
            mix_in(p, *doing, time, 1);
            return chest_of(m, p) * hand_of(m, p, 1) * Place{p.turn[kWeaponBone], p.weapon};
        };
        const auto place = [](const Joint& j) { return Place{{j.turn.x, j.turn.y, j.turn.z, j.turn.w}, j.move}; };
        const Place now = weapon(s.doing_for), at = place(gear_[0]);
        const Place soon = seen_from(now, weapon(s.doing_for + kSoon) * place(gear_at(*doing, 0, s.doing_for + kSoon)));
        const Place ago = seen_from(now, weapon(max(s.doing_for - kAgo, 0)) * at);
        magazine_.at = gear_[0].matrix();
        magazine_.velocity = (soon.at - at.at) / kSoon - (at.at - ago.at) / kAgo;
        magazine_.spin = way_round(at.turn, soon.turn) / kSoon - way_round(ago.turn, at.turn) / kAgo;
        magazine_.rounds = !s.emptied;
    }
    s.both_hands = towards(s.both_hands, doing && s.doing != Doing::kSwing ? 1.f : 0.f, seconds / 0.15f);

    if (s.change < s.change_takes) {
        HunterPose from = s.arms_before;
        if (other_weapon || s.doing == Doing::kDraw) {  // The old weapon is gone at once.
            from.turn[kWeaponBone] = arms.turn[kWeaponBone], from.weapon = arms.weapon;
            from.turn[kLeftHand] = arms.turn[kLeftHand], from.left_hand = arms.left_hand;
            from.both = 0;
        }
        mix_in(from, arms, ease(s.change / s.change_takes));
        arms = from;
        s.change += seconds;
    }
    s.arms = arms;

    // Every shot kicks. Quick ones add up.
    if (w.fire && s.aim > 0) {
        const Take &fire = *w.fire, &aim = *w.aim[2];
        for (float since : s.shots) {
            if (since >= fire.length) continue;
            HunterPose rest = arms, kicked = arms;
            mix_in(rest, aim, 0, 1);
            mix_in(kicked, fire, since, 1);
            const float much = ease(s.aim);
            for (uint8_t part : fire.parts) {
                const Quat change = part == kChest || part == kHead ? kicked.turn[part] * inverse(rest.turn[part]) : inverse(rest.turn[part]) * kicked.turn[part];
                arms.turn[part] = part == kChest || part == kHead ? part_of(change, much) * arms.turn[part] : arms.turn[part] * part_of(change, much);
            }
            arms.weapon += (kicked.weapon - rest.weapon) * much;
            arms.left_hand += (kicked.left_hand - rest.left_hand) * much;
        }
    }
    if (s.dazzled > 0) {
        const float much = ease(s.dazzled);
        mix_in(arms, *m.dazzled, round_and_round(s.dazzled_for, m.dazzled->length), much);
        arms.both *= 1 - much;
    }
    return arms;
}

// One body out of the legs, the chest, the head and the arms, with the feet on the ground and the left hand on the weapon.
void HunterMotion::put_together(const Client::Figure& f, HunterPose body, const HunterPose& arms, float seconds, const Ground& ground) {
    const HunterMoves& m = *moves_;
    State& s = now_;
    const float busy = max(max(max(s.moving, max(s.air, s.swim)), max(s.slide, s.crouch)), s.landed_for < m.land->length ? 1.f : 0.f), relaxed = ease(s.relaxed), aim = ease(s.aim);
    Quat turn[kBones];
    float3 at[kBones];

    // Standing, the feet stay where they are while the Hunter looks around. When they have turned far enough, or stay
    // turned, the hips come after and the feet follow step by step.
    const bool standing = f.grounded && s.swim <= 0 && s.air < 0.5f && s.slide < 0.5f && length(s.going) < 0.45f;
    if (standing) {
        if (abs(s.hips_behind) > radians(42) || (abs(s.hips_behind) > radians(9) && s.still_facing > 0.4f)) s.turning = true;
        if (abs(s.hips_behind) < radians(1.5f)) s.turning = false;
        if (s.turning) s.hips_behind *= exp(-8 * seconds);
        s.hips_behind = clamp(s.hips_behind, -radians(70), radians(70));
    } else {
        s.turning = false;
        s.hips_behind = s.fresh ? 0 : clamp(s.hips_behind, -radians(90), radians(90)) * exp(-14 * seconds);
    }
    const Quat hips = turned_by(s.hips_behind);
    turn[kPelvis] = hips * body.turn[kPelvis];
    at[kPelvis] = rotate(hips, body.hips);
    // Landing on the run only shows in the knees.
    if (s.landed_for < 0.4f) at[kPelvis].y -= 0.085f * s.landed_hard * s.moving * (1 - s.slide) * smoothstep(0, 0.09f, s.landed_for) * (1 - smoothstep(0.09f, 0.4f, s.landed_for));

    // On a slope they lie along the ground.
    const float3 along = rotate(turned_by(s.facing + s.slide_way), {0, 0, 1});
    if (ground && s.slide > 0 && f.grounded) {
        const float rise = clamp(ground(s.at + along * 0.7f) - ground(s.at - along * 0.3f), -0.6f, 0.6f);
        s.slope = s.fresh ? rise : mix(s.slope, rise, 1 - exp(-12 * seconds));
    } else {
        s.slope *= exp(-12 * seconds);
    }
    const float slope = s.slope * ease(s.slide);
    if (slope != 0) {
        const Quat tilt = around(rotate(turned_by(s.slide_way), {1, 0, 0}), -atan2(slope, 1));
        turn[kPelvis] = tilt * turn[kPelvis], at[kPelvis] = rotate(tilt, at[kPelvis]);
    }

    const auto hang = [&](int bone, Quat local) {
        const int up = m.parent[bone];
        turn[bone] = turn[up] * local;
        at[bone] = at[up] + rotate(turn[up], m.at[bone]);
    };
    // Where the legs would go by themselves, and where the feet belong in the world.
    const Quat facing = turned_by(s.facing);
    Place goal[2];
    for (int side = 0; side < 2; ++side) {
        for (int i = 0; i < 3; ++i) hang(leg(side) + i, body.turn[size_t(leg(side) + i)]);
        goal[side] = {facing * turn[leg(side) + 2], s.at + rotate(facing, at[leg(side) + 2])};
    }
    bool corrected = s.landed_for < 0.4f;
    const bool planted_now = standing && !s.standing;
    const int calm = s.calm > kAtEase ? 1 : 0;
    for (int side = 0; side < 2; ++side) {
        Foot &foot = s.feet[size_t(side)], &other = s.feet[size_t(1 - side)];
        const Place& stands = m.feet[side][calm];
        // For whoever stays where they are.
        const Place own = s.crouch > 0 ? goal[side] : Place{facing * hips * stands.turn, s.at + rotate(facing * hips, stands.at)};
        // While they go down on one knee or up from there, one foot stays and the other follows the clip.
        const bool changing = s.crouch > 0 && s.crouch < 1, led = standing && changing && side != s.knee;
        if (ground && f.grounded) {
            const float lift = clamp(ground(standing && foot.stepping < 0 && !s.fresh ? foot.at : goal[side].at) - s.at.y - slope * dot(goal[side].at - s.at, along), -0.45f, 0.45f);
            foot.lift = s.fresh ? lift : mix(foot.lift, lift, 1 - exp(-18 * seconds));
        } else {
            foot.lift *= exp(-12 * seconds);
        }
        if (s.fresh) foot.at = standing ? own.at : goal[side].at, foot.turn = standing ? own.turn : goal[side].turn, foot.stepping = -1;
        if (!standing) {
            if (s.standing) {  // Leaving the spot: the feet join the stride within a moment.
                foot.slip = foot.at - goal[side].at;
                foot.slip_turn = foot.turn * inverse(goal[side].turn);
            }
            const float fade = exp(-13 * seconds);
            foot.slip *= fade, foot.slip_turn = part_of(foot.slip_turn, fade);
            foot.at = goal[side].at + foot.slip, foot.turn = foot.slip_turn * goal[side].turn;
            foot.stepping = -1;
        } else if (led) {
            if (!foot.led) foot.slip = foot.at - own.at, foot.slip_turn = foot.turn * inverse(own.turn);
            const float fade = exp(-13 * seconds);
            foot.slip *= fade, foot.slip_turn = part_of(foot.slip_turn, fade);
            foot.at = own.at + foot.slip, foot.turn = foot.slip_turn * own.turn;
            foot.stepping = -1;
        } else {
            const float off = length(float2(foot.at.x - own.at.x, foot.at.z - own.at.z)), above = foot.at.y - own.at.y;
            const float turned = angle_of(foot.turn * inverse(own.turn));
            // On one knee they put up with more before they move a foot.
            const float most = mix(0.045f, side == s.knee ? 0.07f : 0.13f, s.crouch), most_turned = radians(mix(13, 28, s.crouch));
            if (foot.stepping < 0 && !changing && (off > most || turned > most_turned || above > 0.02f)) {
                // One after the other, the one that is further off first. A foot in the air comes down in any case.
                const float other_turned = angle_of(other.turn * inverse(s.crouch > 0 ? goal[1 - side].turn : facing * hips * m.feet[1 - side][calm].turn));
                const bool first = turned > other_turned + 0.02f || (turned > other_turned - 0.02f && (s.hips_behind < 0) == (side == 0));
                const bool alone = other.stepping < 0 ? first || off > most : other.stepping > 0.17f;
                if ((planted_now && above > 0.02f) || alone) foot.stepping = 0, foot.from = foot.at, foot.from_turn = foot.turn;
            }
            if (foot.stepping >= 0) {
                constexpr float kStep = 0.27f;
                foot.stepping += seconds;
                const float t = saturate(foot.stepping / kStep), k = ease(t);
                const float high = min(0.03f + 0.35f * off, 0.075f) * sin(kPi * t);
                foot.at = mix(foot.from, own.at, k) + float3(0, high, 0);
                foot.turn = blend(foot.from_turn, own.turn, k);
                if (t >= 1) foot.stepping = -1, foot.at = own.at, foot.turn = own.turn;
            }
            foot.at.y = foot.stepping >= 0 ? foot.at.y : own.at.y;
        }
        foot.led = led;
        goal[side] = seen_from({facing, s.at}, {foot.turn, foot.at + float3(0, foot.lift, 0)});
        if ((s.slide > 0 || s.crouch > 0) && f.grounded) {  // Neither the ball nor the heel goes through the ground on the way down and up.
            const float under = min(rotate(goal[side].turn, m.at[leg(side) + 3]).y - 0.025f, rotate(goal[side].turn, m.heel[side]).y);
            goal[side].at.y = max(goal[side].at.y, slope * dot(rotate(facing, goal[side].at), along) + foot.lift - under);
        }
        const Place now = {turn[leg(side) + 2], at[leg(side) + 2]};
        corrected = corrected || length(goal[side].at - now.at) > 0.0005f || angle_of(goal[side].turn * inverse(now.turn)) > 0.003f;
    }
    s.standing = standing;
    // Crouched, the back is upright while they aim on the move, and it rises before the hips come down when they stop. So the hips go lower and further over the feet.
    if (const float upright = s.crouch * mix(16 * s.moving * s.moving * (1 - s.moving) * (1 - s.moving), ease(s.moving), aim); upright > 0) {
        at[kPelvis] += float3(0, -0.055f, 0.045f * aim) * (upright * m.leg_length[0] / 0.9f);
        corrected = true;
    }
    if (corrected) {
        // As low as the further foot needs.
        float lower = 0;
        for (int side = 0; side < 2; ++side) {
            const float3 hip = at[kPelvis] + rotate(turn[kPelvis], m.at[leg(side)]), d = goal[side].at - hip;
            const float reach = m.leg_length[side] * 0.9985f, across = d.x * d.x + d.z * d.z;
            if (across < reach * reach) lower = max(lower, hip.y - goal[side].at.y - sqrt(reach * reach - across));
        }
        at[kPelvis].y -= min(lower, 0.4f);
        for (int side = 0; side < 2; ++side) {
            Place limb[3];
            for (int i = 0; i < 3; ++i) hang(leg(side) + i, body.turn[size_t(leg(side) + i)]), limb[i] = {turn[leg(side) + i], at[leg(side) + i]};
            // The knee points half the way that the foot does.
            const Quat twist = goal[side].turn * inverse(limb[2].turn);
            const float spin = 2 * atan2(twist.y, twist.w);
            reach_for(limb[0], limb[1], limb[2], goal[side].at, rotate(turn[kPelvis], {1, 0, 0}));
            const Quat follow = around(limb[2].at - limb[0].at, -0.5f * wrap_angle(spin));
            limb[1].at = limb[0].at + rotate(follow, limb[1].at - limb[0].at);
            limb[0].turn = follow * limb[0].turn, limb[1].turn = follow * limb[1].turn;
            limb[2].turn = goal[side].turn;
            for (int i = 0; i < 3; ++i) turn[leg(side) + i] = limb[i].turn, at[leg(side) + i] = limb[i].at;
        }
    }
    for (int side = 0; side < 2; ++side) hang(leg(side) + 3, body.turn[size_t(leg(side) + 3)]);

    // The chest goes with the legs, turned by what the arms need. Aiming, it hardly moves.
    const float bow = f.pitch * (1 - aim) * (s.doing == Doing::kSwing ? 0.45f : 0.24f);
    const Quat with_legs = part_of(body.turn[kChest], mix(mix(0.45f, 1, relaxed), 1, busy) * (1 - 0.85f * aim) * (1 - (0.55f * s.slide + 0.6f * s.crouch) * s.both_hands));
    // Out of breath the chest heaves and the shoulders go up with it. In is quicker than out.
    const float air_in = sin(2 * kPi * s.panting + 0.45f * sin(2 * kPi * s.panting)), heaves = ease(s.tired) * (1 - s.slide) * mix(1, 0.4f, aim) * air_in;
    const Quat chest = looking_up(bow + radians(1.9f) * heaves) * with_legs * arms.turn[kChest] * m.spine[kChestBone];
    const Quat free = looking_up(f.pitch * 0.78f) * part_of(body.turn[kHead], mix(mix(0.25f, 1, relaxed), 1, busy)) * arms.turn[kHead] * m.spine[kHeadBone];
    const Quat at_the_stock = chest * inverse(arms.turn[kChest] * m.spine[kChestBone]) * arms.turn[kHead] * m.spine[kHeadBone];
    const Quat head = blend(free, at_the_stock, aim);
    Quat carried[kHeadBone + 1];
    carried[0] = turn[kPelvis];
    for (int i = 1; i <= kHeadBone; ++i) carried[i] = carried[i - 1] * m.quiet.turn[size_t(i)];
    const Quat bent = chest * inverse(carried[kChestBone]);
    // Half way between the two, but down to the stock while they aim.
    const Quat between_both = blend(chest * inverse(m.spine[kChestBone]), head * inverse(m.spine[kHeadBone]), 0.5f) * m.spine[kNeck];
    const Quat neck = blend(between_both, chest * arms.turn[kNeck], aim);
    const Quat trunk[] = {part_of(bent, 0.30f) * carried[1], part_of(bent, 0.62f) * carried[2], chest, neck, head};
    for (int i = kSpine; i <= kHeadBone; ++i) hang(i, inverse(turn[m.parent[i]]) * trunk[i - 1]);
    for (int side = 0; side < 2; ++side) hang(kEyes + side, part_of(body.turn[size_t(kEyes + side)], relaxed));

    // Breath moves the arms a little, however still they are held.
    const float breath = sin(2 * kPi * s.clock / 3.5f), slow = sin(2 * kPi * s.clock / 5.6f + 1);
    const float alive = (1 - relaxed) * (1 - s.moving) * mix(1, 0.35f, aim);
    const Quat sway = around({1, 0, 0}, radians(0.8f) * breath * alive) * around({0, 1, 0}, radians(0.7f) * slow * alive);
    for (int side = 1; side >= 0; --side) {
        const int a = arm(side);
        hang(a, arms.turn[size_t(a)]);
        const Quat level = turn[a], shrug = around(rotate(turn[kChestBone], {0, 0, 1}), radians(side == 0 ? 3.5f : -3.5f) * heaves);
        turn[a] = shrug * level;
        hang(a + 1, inverse(turn[a]) * sway * level * arms.turn[size_t(a + 1)]);
        hang(a + 2, arms.turn[size_t(a + 2)]);
        hang(a + 3, arms.turn[size_t(a + 3)]);
        if (side == 1) {
            turn[kWeaponBone] = turn[a + 3] * arms.turn[kWeaponBone];
            at[kWeaponBone] = at[a + 3] + rotate(turn[a + 3], arms.weapon);
        } else if (arms.both < 0.999f && s.slide > 0 && at[a + 3].y < 0.07f) {  // On the ground, not in it.
            Place limb[3];
            for (int i = 0; i < 3; ++i) limb[i] = {turn[a + 1 + i], at[a + 1 + i]};
            reach_for(limb[0], limb[1], limb[2], {at[a + 3].x, mix(at[a + 3].y, 0.07f, ease(s.slide)), at[a + 3].z}, rotate(turn[kChestBone], {0, 1, 0}));
            for (int i = 0; i < 3; ++i) turn[a + 1 + i] = limb[i].turn, at[a + 1 + i] = limb[i].at;
        }
        if (side == 0 && arms.both > 0.001f) {
            const Place wanted = Place{turn[kWeaponBone], at[kWeaponBone]} * Place{arms.turn[kLeftHand], arms.left_hand};
            Place limb[3];
            for (int i = 0; i < 3; ++i) limb[i] = {turn[a + 1 + i], at[a + 1 + i]};
            reach_for(limb[0], limb[1], limb[2], mix(limb[2].at, wanted.at, arms.both), rotate(turn[kChestBone], {0, 1, 0}));
            limb[2].turn = blend(limb[2].turn, wanted.turn, arms.both);
            for (int i = 0; i < 3; ++i) turn[a + 1 + i] = limb[i].turn, at[a + 1 + i] = limb[i].at;
        }
        if (side == 0) {
            // A hand that lets go of the weapon or comes back to it does so no faster than an arm can turn.
            s.reaching = !s.fresh && (s.reaching || (arms.both > 0.001f && arms.both < 0.999f));
            Quat joint[3];
            for (int i = 0; i < 3; ++i) joint[i] = inverse(turn[a + i]) * turn[a + 1 + i];
            bool there = true;
            for (int i = 0; i < 3 && s.reaching; ++i) {
                const float off = angle_of(inverse(s.left_arm[size_t(i)]) * joint[i]), most = kReach * seconds;
                if (off > most) joint[i] = blend(s.left_arm[size_t(i)], joint[i], most / off), there = false;
            }
            for (int i = 0; i < 3; ++i) {
                if (s.reaching) hang(a + 1 + i, joint[i]);
                s.left_arm[size_t(i)] = joint[i];
            }
            if (there) s.reaching = false;
        }
        for (int i = 4; i < 19; ++i) hang(a + i, arms.turn[size_t(a + i)]);
    }
    weapon_place_ = to_matrix(turn[kWeaponBone], at[kWeaponBone]);

    for (int i = 0; i < kBones; ++i) {
        if (m.node[i] < 0) continue;
        Joint& j = stance_.joints[size_t(m.node[i])];
        const Quat q = inverse(i == kPelvis ? m.root.turn : turn[m.parent[i]]) * turn[i];
        j.turn = {q.x, q.y, q.z, q.w};
        if (i == kPelvis) j.move = rotate(inverse(m.root.turn), at[kPelvis] - m.root.at);
    }

    // The helpers follow, each turned from the shape the Hunter was made in as the bones around it are.
    const auto since = [&](int bone) { return turn[bone] * inverse(m.bind[bone]); };
    Quat twist[2];
    for (int side = 0; side < 2; ++side) {
        const Quat q = inverse(since(arm(side) + 2)) * since(arm(side) + 3);
        const float3 axis = m.forearm[side];
        const float part = q.x * axis.x + q.y * axis.y + q.z * axis.z;
        twist[side] = part * part + q.w * q.w < 1e-8f ? Quat{} : unit({axis.x * part, axis.y * part, axis.z * part, q.w});
    }
    for (const Helper& h : m.helpers) {
        const int side = h.parent == arm(1) + 2 ? 1 : 0;
        Quat now;
        if (h.twist > 0) now = since(h.parent) * part_of(twist[side], h.twist);
        else {
            Quat from = since(h.from);
            if (h.parent == arm(side) + 2) from = from * twist[side];  // The wrist: the end of the forearm has turned with the hand already.
            now = blend(from, since(h.to), 0.5f);
        }
        Joint& j = stance_.joints[size_t(h.node)];
        const Quat q = inverse(turn[h.parent]) * now * h.bind;
        j.turn = {q.x, q.y, q.z, q.w};
    }
}

// They blink every few seconds, and squeeze their eyes shut against a flash.
void HunterMotion::face(float seconds) {
    State& s = now_;
    s.blink += seconds;
    if (s.blink > s.next_blink) s.blink = 0, s.next_blink = 1.2f + 4.2f * roll();
    const float shut = smoothstep(0, 0.06f, s.blink) * (1 - smoothstep(0.09f, 0.21f, s.blink));
    for (int i : moves_->blinks) stance_.expressions[size_t(i)] = max(shut, 0.9f * ease(s.dazzled));
}

// A number from 0 to 1.
float HunterMotion::roll() {
    now_.dice ^= now_.dice << 13, now_.dice ^= now_.dice >> 17, now_.dice ^= now_.dice << 5;
    return float(now_.dice >> 8) / float(1 << 24);
}

}  // namespace ph
