#include "net/view.h"

#include <algorithm>
#include <cmath>
#include <type_traits>

namespace ph {
namespace {

// Visits every field, so reading, writing and comparing can never disagree about the list.
template <class A, class F>
void fields_of(A& a, F&& f) {
    f(a.team), f(a.alive);
    f(a.motion.position.x), f(a.motion.position.y), f(a.motion.position.z);
    f(a.motion.velocity.x), f(a.motion.velocity.y), f(a.motion.velocity.z), f(a.motion.grounded);
    f(a.yaw), f(a.pitch), f(a.held), f(a.stride), f(a.breath), f(a.winded);
    for (auto& w : a.loadout.weapon) f(w);
    f(a.slot);
    for (auto& n : a.loaded) f(n);
    f(a.fire_wait), f(a.full_auto), f(a.mode_left), f(a.reload_left), f(a.reload_style), f(a.fast_reloads), f(a.fight), f(a.draw_left), f(a.swing_left), f(a.inspect_for), f(a.showing), f(a.aim);
    f(a.kicked.x), f(a.kicked.y), f(a.kicking.x), f(a.kicking.y), f(a.countered.x), f(a.countered.y), f(a.shot_heat), f(a.burst), f(a.since_shot), f(a.shots);
    f(a.blind), f(a.slowed), f(a.blind_from);
    f(a.slide_for), f(a.low), f(a.slide_asked), f(a.slide_wait), f(a.crouched), f(a.crouch), f(a.crouch_held);
    f(a.form), f(a.turn.x), f(a.turn.y), f(a.turn.z), f(a.turn.w), f(a.locked), f(a.lock_waiting), f(a.hung);
    f(a.rest.position.x), f(a.rest.position.y), f(a.rest.position.z);
    f(a.rest.turn.x), f(a.rest.turn.y), f(a.rest.turn.z), f(a.rest.turn.w);
    f(a.chosen), f(a.changes), f(a.decoys), f(a.flashes);
    for (auto& n : a.offered) f(n);
    f(a.next_random), f(a.pause), f(a.no_room), f(a.health);
}

template <class R, class F>
void fields_of_rules(R& r, F&& f) {
    f(r.team_size), f(r.wins_needed), f(r.waiting_seconds), f(r.hiding_seconds), f(r.hunt_seconds), f(r.frenzy_seconds);
    f(r.round_over_seconds), f(r.match_over_seconds), f(r.last_catch_seconds), f(r.whistle_every_min), f(r.whistle_every_max);
    f(r.form_changes), f(r.decoys), f(r.flashes), f(r.decoy_health), f(r.copy_reach), f(r.action_pause);
    f(r.flash_radius), f(r.blind_seconds), f(r.slow_seconds), f(r.slow_speed), f(r.frenzy_speed), f(r.frenzy_reload);
    f(r.furthest_rewind), f(r.loose_fill), f(r.companions);
}

template <class R, class F>
void fields_of_round(R& r, F&& f) {
    f(r.stage), f(r.stage_began), f(r.stage_ends), f(r.round_ends), f(r.round), f(r.wins[0]), f(r.wins[1]), f(r.hunting_side);
    f(r.whistle_at), f(r.whistle_from), f(r.winner), f(r.match_winner), f(r.last_prop), f(r.found_by), f(r.last_form);
    f(r.ticks_to_spare), f(r.props_left), f(r.props_total), f(r.popped_at), f(r.popped_by), f(r.popped_form);
    f(r.decoys_shot), f(r.shots_missed);
}

template <class T>
uint32_t raw(T v) {
    if constexpr (std::is_same_v<T, float>) return std::bit_cast<uint32_t>(v);
    else if constexpr (std::is_same_v<T, bool>) return v;
    else if constexpr (std::is_enum_v<T>) return uint32_t(v);
    else return uint32_t(std::make_unsigned_t<T>(v));
}
template <class T>
void from_raw(T& v, uint32_t bits) {
    if constexpr (std::is_same_v<T, float>) v = std::bit_cast<float>(bits);
    else if constexpr (std::is_same_v<T, bool>) v = bits != 0;
    else v = T(bits);
}
template <class T>
constexpr int width() {
    if constexpr (std::is_same_v<T, bool>) return 1;
    else return int(sizeof(T) * 8);
}

template <class T, class Visit>
void write_changes(BitWriter& out, const T& now, const T& base, Visit&& visit) {
    uint32_t before[96];
    int n = 0;
    visit(base, [&](const auto& v) { before[n++] = raw(v); });
    n = 0;
    visit(now, [&](const auto& v) {
        const bool changed = raw(v) != before[n++];
        out.flag(changed);
        if (changed) out.bits(raw(v), width<std::decay_t<decltype(v)>>());
    });
}
template <class T, class Visit>
void read_changes(BitReader& in, T& now, Visit&& visit) {
    visit(now, [&](auto& v) {
        if (in.flag()) from_raw(v, in.bits(width<std::decay_t<decltype(v)>>()));
    });
}

const auto actor_fields = [](auto& a, auto&& f) { fields_of(a, f); };
const auto round_fields = [](auto& r, auto&& f) { fields_of_round(r, f); };

// Whole numbers that are often close to what they were.
void write_near(BitWriter& out, int32_t now, int32_t before) {
    const int32_t d = now - before;
    if (d == 0) {
        out.bits(0, 2);
    } else if (d >= -64 && d < 64) {
        out.bits(1, 2);
        out.bits(uint32_t(d + 64), 7);
    } else if (d >= -1024 && d < 1024) {
        out.bits(2, 2);
        out.bits(uint32_t(d + 1024), 11);
    } else {
        out.bits(3, 2);
        out.bits(uint32_t(now), 20);
    }
}
int32_t read_near(BitReader& in, int32_t before) {
    switch (in.bits(2)) {
        case 0: return before;
        case 1: return before + int32_t(in.bits(7)) - 64;
        case 2: return before + int32_t(in.bits(11)) - 1024;
        default: return int32_t(in.bits(20) << 12) >> 12;
    }
}

void write_turn(BitWriter& out, uint64_t turn) {
    out.bits(uint32_t(turn), 32);
    out.bits(uint32_t(turn >> 32), 3);
}
uint64_t read_turn(BitReader& in) {
    const uint64_t low = in.bits(32);
    return low | uint64_t(in.bits(3)) << 32;
}

void write_pose(BitWriter& out, const GridPose& now, const GridPose& base) {
    write_near(out, now.x, base.x);
    write_near(out, now.y, base.y);
    write_near(out, now.z, base.z);
    out.flag(now.turn != base.turn);
    if (now.turn != base.turn) write_turn(out, now.turn);
}
void read_pose(BitReader& in, GridPose& pose) {
    pose.x = read_near(in, pose.x);
    pose.y = read_near(in, pose.y);
    pose.z = read_near(in, pose.z);
    if (in.flag()) pose.turn = read_turn(in);
}

// Two lists sorted by the same key: what is gone, new or different.
template <class T, class Key, class Write>
void write_list(BitWriter& out, const std::vector<T>& now, const std::vector<T>& base, int key_bits, Key key, Write write) {
    size_t i = 0, j = 0;
    while (i < now.size() || j < base.size()) {
        const uint32_t a = i < now.size() ? key(now[i]) : ~0u, b = j < base.size() ? key(base[j]) : ~0u;
        if (a == b && now[i] == base[j]) {
            ++i, ++j;
            continue;
        }
        out.flag(true);
        out.bits(min(a, b), key_bits);
        out.flag(b < a);
        if (b < a) {
            ++j;
            continue;
        }
        write(now[i], a == b ? base[j] : T{});
        j += a == b;
        ++i;
    }
    out.flag(false);
}
template <class T, class Key, class SetKey, class Read>
bool read_list(BitReader& in, std::vector<T>& list, int key_bits, size_t most, Key key, SetKey set_key, Read read) {
    while (in.flag()) {
        const uint32_t k = in.bits(key_bits);
        const bool gone = in.flag();
        if (!in.ok()) return false;
        auto it = std::lower_bound(list.begin(), list.end(), k, [&](const T& t, uint32_t v) { return key(t) < v; });
        const bool here = it != list.end() && key(*it) == k;
        if (gone) {
            if (!here) return false;
            list.erase(it);
            continue;
        }
        if (!here) {
            if (list.size() >= most) return false;
            it = list.insert(it, T{});
            set_key(*it, k);
        }
        if (!read(*it)) return false;
    }
    return in.ok();
}

}  // namespace

SeenHunter from_outside(int player, const Actor& a) {
    SeenHunter h;
    h.player = uint8_t(player);
    h.x = int32_t(std::lround(a.motion.position.x * kGridPerMetre));
    h.y = int32_t(std::lround(a.motion.position.y * kGridPerMetre));
    h.z = int32_t(std::lround(a.motion.position.z * kGridPerMetre));
    Input way;
    way.set_look(a.yaw, a.pitch);
    h.yaw = way.yaw;
    h.pitch = way.pitch;
    h.weapon = a.loadout.weapon[a.slot];
    h.aiming = a.aim > 0.5f;
    h.grounded = a.motion.grounded;
    h.reloading = a.reload_left > 0;
    h.dazzled = a.blind > 0;
    h.sliding = a.slide_for > 0;
    h.crouching = a.crouched;
    h.winded = a.winded;
    h.breath = uint8_t(std::lround(a.breath * 15));
    h.empty = a.weapon().magazine > 0 && a.loaded[a.slot] == 0;
    return h;
}

const SeenObject* View::object(uint16_t id) const {
    const auto it = std::lower_bound(objects.begin(), objects.end(), id, [](const SeenObject& o, uint16_t v) { return o.id < v; });
    return it != objects.end() && it->id == id ? &*it : nullptr;
}

bool same(const Actor& a, const Actor& b) {
    uint32_t values[96];
    int n = 0;
    bool equal = true;
    fields_of(a, [&](const auto& v) { values[n++] = raw(v); });
    n = 0;
    fields_of(b, [&](const auto& v) { equal = values[n++] == raw(v) && equal; });
    return equal;
}

int objects_that_differ(const std::vector<SeenObject>& a, const std::vector<SeenObject>& b) {
    int n = 0;
    size_t i = 0, j = 0;
    while (i < a.size() || j < b.size()) {
        if (j == b.size() || (i < a.size() && a[i].id < b[j].id)) ++i, ++n;
        else if (i == a.size() || b[j].id < a[i].id) ++j, ++n;
        else n += !(a[i++] == b[j++]);
    }
    return n;
}

void write_view(BitWriter& out, const View& view, const View& base) {
    out.flag(!(view.round == base.round));
    if (!(view.round == base.round)) write_changes(out, view.round, base.round, round_fields);
    write_list(out, view.objects, base.objects, 10, [](const SeenObject& o) { return uint32_t(o.id); }, [&](const SeenObject& o, const SeenObject& b) {
        out.flag(o.form != b.form);
        if (o.form != b.form) out.bits(o.form, 8);
        out.flag(o.smoke != b.smoke);
        if (o.smoke != b.smoke) out.bits(o.smoke, 6);
        write_pose(out, o.pose, b.pose);
    });
    write_list(out, view.hunters, base.hunters, 4, [](const SeenHunter& h) { return uint32_t(h.player); }, [&](const SeenHunter& h, const SeenHunter& b) {
        write_near(out, h.x, b.x);
        write_near(out, h.y, b.y);
        write_near(out, h.z, b.z);
        out.flag(h.yaw != b.yaw || h.pitch != b.pitch);
        if (h.yaw != b.yaw || h.pitch != b.pitch) out.bits(h.yaw, 16), out.bits(uint16_t(h.pitch), 16);
        const bool rest = h.weapon != b.weapon || h.aiming != b.aiming || h.grounded != b.grounded || h.reloading != b.reloading || h.dazzled != b.dazzled || h.sliding != b.sliding ||
                          h.crouching != b.crouching || h.winded != b.winded || h.breath != b.breath || h.empty != b.empty;
        out.flag(rest);
        if (rest) out.bits(h.weapon, 5), out.flag(h.aiming), out.flag(h.grounded), out.flag(h.reloading), out.flag(h.dazzled), out.flag(h.sliding), out.flag(h.crouching), out.flag(h.winded), out.bits(h.breath, 4), out.flag(h.empty);
    });
    write_list(out, view.mates, base.mates, 4, [](const SeenMate& m) { return uint32_t(m.player); }, [&](const SeenMate& m, const SeenMate&) {
        out.bits(m.object, 10);
        out.bits(uint16_t(m.health), 16);
    });
    const bool me = !same(view.me, base.me);
    out.flag(me);
    if (me) write_changes(out, view.me, base.me, actor_fields);
    out.bits(view.my_object, 10);
}

bool read_view(BitReader& in, View& view, const View& base) {
    const Tick tick = view.tick;
    view = base;
    view.tick = tick;
    if (in.flag()) read_changes(in, view.round, round_fields);
    const int forms = int(form_table().size()), weapons = int(weapon_table().size());
    bool ok = read_list(in, view.objects, 10, 1023, [](const SeenObject& o) { return uint32_t(o.id); }, [](SeenObject& o, uint32_t k) { o.id = uint16_t(k); }, [&](SeenObject& o) {
        if (in.flag()) o.form = uint16_t(in.bits(8));
        if (in.flag()) o.smoke = uint8_t(in.bits(6));
        read_pose(in, o.pose);
        return o.form < forms && o.smoke < prop_parts(PropPart::kSmoke).size();
    });
    ok = ok && read_list(in, view.hunters, 4, kMaxPlayers, [](const SeenHunter& h) { return uint32_t(h.player); }, [](SeenHunter& h, uint32_t k) { h.player = uint8_t(k); }, [&](SeenHunter& h) {
        h.x = read_near(in, h.x);
        h.y = read_near(in, h.y);
        h.z = read_near(in, h.z);
        if (in.flag()) h.yaw = uint16_t(in.bits(16)), h.pitch = int16_t(in.bits(16));
        if (in.flag()) h.weapon = uint8_t(in.bits(5)), h.aiming = in.flag(), h.grounded = in.flag(), h.reloading = in.flag(), h.dazzled = in.flag(), h.sliding = in.flag(), h.crouching = in.flag(), h.winded = in.flag(), h.breath = uint8_t(in.bits(4)), h.empty = in.flag();
        return h.weapon < weapons && h.player < kMaxPlayers;
    });
    ok = ok && read_list(in, view.mates, 4, kMaxPlayers, [](const SeenMate& m) { return uint32_t(m.player); }, [](SeenMate& m, uint32_t k) { m.player = uint8_t(k); }, [&](SeenMate& m) {
        m.object = uint16_t(in.bits(10));
        m.health = int16_t(in.bits(16));
        return m.player < kMaxPlayers;
    });
    if (!ok) return false;
    if (in.flag()) read_changes(in, view.me, actor_fields);
    view.my_object = uint16_t(in.bits(10));
    // These are used to look things up, so they must be real.
    const Actor& me = view.me;
    for (uint8_t w : me.loadout.weapon) ok = ok && w < weapons;
    ok = ok && me.slot < kWeaponSlots && me.form >= -1 && me.form < forms && me.next_random < forms && uint8_t(me.team) <= uint8_t(Team::kProps);
    for (int16_t f : me.offered) ok = ok && f < forms;
    if (me.alive && me.team == Team::kProps) ok = ok && me.form >= 0;
    ok = ok && view.round.stage <= uint8_t(Stage::kMatchOver) && view.round.hunting_side < 2 && view.round.last_form < forms && view.round.popped_form < forms;
    return ok && in.ok();
}

void write_rules(BitWriter& out, const Rules& rules) {
    fields_of_rules(rules, [&](const auto& v) { out.u32(raw(v)); });
}
void read_rules(BitReader& in, Rules& rules) {
    fields_of_rules(rules, [&](auto& v) { from_raw(v, in.u32()); });
}

}  // namespace ph
