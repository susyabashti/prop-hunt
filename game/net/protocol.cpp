#include "net/protocol.h"

#include <algorithm>
#include <cmath>
#include <iterator>

namespace ph {
namespace {

BitWriter begin(FromServer kind) {
    BitWriter out;
    out.bits(uint32_t(kind), 4);
    return out;
}
BitWriter begin(FromPlayer kind) {
    BitWriter out;
    out.bits(uint32_t(kind), 3);
    return out;
}

void write_loadout(BitWriter& out, const Loadout& l) {
    for (uint8_t w : l.weapon) out.bits(w, 5);
}
void read_loadout(BitReader& in, Loadout& l) {
    for (uint8_t& w : l.weapon) w = uint8_t(in.bits(5));
}
// Small letters, digits and hyphens only. Anything else becomes empty, which stands for none.
std::string read_id(BitReader& in) {
    const std::string id = in.text();
    for (char c : id)
        if (!(c >= 'a' && c <= 'z') && !(c >= '0' && c <= '9') && c != '-') return {};
    return id.size() <= 32 ? id : std::string();
}
// Most weapons are bare, and those take one bit.
void write_skin(BitWriter& out, const SkinChoice& s) {
    out.flag(!s.id.empty());
    if (s.id.empty()) return;
    out.text(s.id);
    out.bits(uint32_t(std::lround(saturate(s.wear) * 255)), 8);
    out.bits(uint32_t(clamp(float(s.pattern), 0, 999)), 10);
}
void read_skin(BitReader& in, SkinChoice& s) {
    s = {};
    if (!in.flag()) return;
    s.id = read_id(in);
    s.wear = float(in.bits(8)) / 255;
    s.pattern = std::min(int(in.bits(10)), 999);
    if (s.id.empty()) s = {};
}
void write_outfit(BitWriter& out, const Outfit& o) {
    out.text(o.hunter);
    write_skin(out, o.gloves);
    for (const SkinChoice& s : o.weapons) write_skin(out, s);
    for (uint8_t which : o.prop.which) out.bits(which, 6);
}
void read_outfit(BitReader& in, Outfit& o) {
    o.hunter = read_id(in);
    read_skin(in, o.gloves);
    for (SkinChoice& s : o.weapons) read_skin(in, s);
    for (int p = 0; p < kPropParts; ++p) {
        const uint32_t which = in.bits(6);
        o.prop.which[size_t(p)] = uint8_t(which < prop_parts(PropPart(p)).size() ? which : 0);
    }
}
void write_honours(BitWriter& out, const Honours& h) {
    out.bits(h.level, 6), out.bits(h.year, 7), out.bits(h.times, 3);
    for (Badge b : h.worn) out.bits(uint32_t(b), 8);
}
void read_honours(BitReader& in, Honours& h) {
    h.level = uint8_t(in.bits(6)), h.year = uint8_t(in.bits(7)), h.times = uint8_t(in.bits(3));
    for (Badge& b : h.worn)
        if (b = Badge(in.bits(8)); !is_badge(b)) b = Badge::kCount;
}
void write_u64(BitWriter& out, uint64_t v) {
    out.u32(uint32_t(v));
    out.u32(uint32_t(v >> 32));
}
uint64_t read_u64(BitReader& in) {
    const uint64_t low = in.u32();
    return low | uint64_t(in.u32()) << 32;
}

constexpr int kButtonBits = 16;

// `later` is the input for the step after this one. Inputs change little from one to the next.
void write_input(BitWriter& out, const Input& in, const Input& later) {
    const auto field = [&](uint32_t now, uint32_t then, int bits) {
        out.flag(now != then);
        if (now != then) out.bits(now, bits);
    };
    field(in.buttons, later.buttons, kButtonBits);
    field(uint8_t(in.right), uint8_t(later.right), 8);
    field(uint8_t(in.forward), uint8_t(later.forward), 8);
    field(in.yaw, later.yaw, 16);
    field(uint16_t(in.pitch), uint16_t(later.pitch), 16);
    field(in.choice, later.choice, 3);
    const uint32_t back = later.seen - in.seen;
    out.flag(back < 1024);
    if (back < 1024) out.bits(back, 10);
    else out.u32(in.seen);
}
void read_input(BitReader& r, Input& in, const Input& later) {
    in = later;
    if (r.flag()) in.buttons = uint16_t(r.bits(kButtonBits));
    if (r.flag()) in.right = int8_t(r.bits(8));
    if (r.flag()) in.forward = int8_t(r.bits(8));
    if (r.flag()) in.yaw = uint16_t(r.bits(16));
    if (r.flag()) in.pitch = int16_t(r.bits(16));
    if (r.flag()) in.choice = uint8_t(r.bits(3));
    in.seen = r.flag() ? later.seen - r.bits(10) : r.u32();
}

void write_place(BitWriter& out, float3 p) {
    for (float v : {p.x, p.y, p.z}) out.bits(uint32_t(int32_t(std::lround(clamp(v, -500, 500) * 256))), 18);
}
float3 read_place(BitReader& in) {
    float v[3];
    for (float& f : v) f = float(int32_t(in.bits(18) << 14) >> 14) / 256.f;
    return {v[0], v[1], v[2]};
}
void write_direction(BitWriter& out, float3 d) {
    for (float v : {d.x, d.y, d.z}) out.bits(uint32_t(std::lround((clamp(v, -1, 1) + 1) * 2047)), 12);
}
float3 read_direction(BitReader& in) {
    float v[3];
    for (float& f : v) f = float(in.bits(12)) / 2047.f - 1;
    const float3 d(v[0], v[1], v[2]);
    const float l = length(d);
    return l > 0.01f ? d / l : float3(0, 1, 0);
}

template <class T, class F>
void fields_of_row(T& r, F&& f) {
    f(r.pops), f(r.prop_hits), f(r.decoys_popped), f(r.rounds_survived), f(r.seconds_survived), f(r.shots_baited), f(r.ping_ms);
}

}  // namespace

FromPlayer kind_from_player(BitReader& in) { return FromPlayer(in.bits(3)); }
FromServer kind_from_server(BitReader& in) { return FromServer(in.bits(4)); }

Bytes write_hello(const Hello& h) {
    BitWriter out = begin(FromPlayer::kHello);
    out.u32(h.protocol);
    write_u64(out, h.token);
    out.text(h.name);
    write_loadout(out, h.loadout);
    write_outfit(out, h.outfit);
    write_honours(out, h.honours);
    return out.bytes();
}
bool read_hello(BitReader& in, Hello& h) {
    h.protocol = in.u32();
    if (h.protocol != kProtocol) return in.ok();  // The rest may mean something else.
    h.token = read_u64(in);
    h.name = in.text();
    read_loadout(in, h.loadout);
    read_outfit(in, h.outfit);
    read_honours(in, h.honours);
    return in.ok();
}

Bytes write_wish(const Wish& w) {
    BitWriter out = begin(FromPlayer::kWish);
    out.flag(w.ready), out.flag(w.rematch);
    out.bits(uint32_t(w.side + 1), 2);
    write_loadout(out, w.loadout);
    write_outfit(out, w.outfit);
    write_honours(out, w.honours);
    return out.bytes();
}
Bytes write_goodbye() { return begin(FromPlayer::kGoodbye).bytes(); }
bool read_wish(BitReader& in, Wish& w) {
    w.ready = in.flag(), w.rematch = in.flag();
    w.side = int8_t(int(in.bits(2)) - 1);
    read_loadout(in, w.loadout);
    read_outfit(in, w.outfit);
    read_honours(in, w.honours);
    return in.ok() && w.side <= 1;
}

const char* remark_id(Remark r) {
    static const char* const ids[] = {"cheating", "insults", "name", "spoiling", "avoid"};
    static_assert(std::size(ids) == size_t(Remark::kCount));
    return ids[size_t(r)];
}
Bytes write_say(const Say& s) {
    BitWriter out = begin(FromPlayer::kSay);
    out.bits(s.about, 4), out.bits(uint32_t(s.what), 3);
    return out.bytes();
}
bool read_say(BitReader& in, Say& s) {
    s.about = uint8_t(in.bits(4)), s.what = Remark(in.bits(3));
    return in.ok() && s.about < kMaxPlayers && s.what < Remark::kCount;
}

Bytes write_inputs(const InputPacket& p) {
    BitWriter out = begin(FromPlayer::kInputs);
    out.u32(p.newest);
    const bool recent = p.has_view && p.newest - p.has_view < 256;
    out.flag(recent);
    if (recent) out.bits(p.newest - p.has_view, 8);
    else out.u32(p.has_view);
    out.bits(uint32_t(p.inputs.size()), 3);
    Input later;
    later.seen = p.newest * 256;
    for (const Input& i : p.inputs) {
        write_input(out, i, later);
        later = i;
    }
    return out.bytes();
}
bool read_inputs(BitReader& in, InputPacket& p) {
    p.newest = in.u32();
    p.has_view = in.flag() ? p.newest - in.bits(8) : in.u32();
    p.inputs.resize(in.bits(3));
    Input later;
    later.seen = p.newest * 256;
    for (Input& i : p.inputs) {
        read_input(in, i, later);
        later = i;
    }
    return in.ok();
}

namespace {

Bytes finish_talk(BitWriter& out, const Talk& t) {
    out.flag(t.first);
    out.bits(t.number, 16);
    out.bits(uint32_t(t.sound.size()), 8);
    for (uint8_t b : t.sound) out.bits(b, 8);
    return out.bytes();
}

}  // namespace

Bytes write_talk(const Talk& t) {
    BitWriter out = begin(FromPlayer::kTalk);
    return finish_talk(out, t);
}
Bytes write_talk_from(const Talk& t) {
    BitWriter out = begin(FromServer::kTalk);
    out.bits(t.player, 4);
    return finish_talk(out, t);
}
bool read_talk(BitReader& in, Talk& t) {
    t.first = in.flag();
    t.number = uint16_t(in.bits(16));
    const size_t size = in.bits(8);
    if (size == 0 || size > kLargestTalk) return false;
    t.sound.resize(size);
    for (uint8_t& b : t.sound) b = uint8_t(in.bits(8));
    return in.ok();
}
bool read_talk_from(BitReader& in, Talk& t) {
    t.player = uint8_t(in.bits(4));
    return read_talk(in, t) && t.player < kMaxPlayers;
}

Bytes write_welcome(const Welcome& w) {
    BitWriter out = begin(FromServer::kWelcome);
    out.bits(w.player, 4);
    write_u64(out, w.token);
    out.bits(uint32_t(w.map), 4);
    out.bits(w.map_print, 32);
    write_rules(out, w.rules);
    return out.bytes();
}
bool read_welcome(BitReader& in, Welcome& w) {
    w.player = uint8_t(in.bits(4));
    w.token = read_u64(in);
    w.map = MapId(in.bits(4));
    w.map_print = in.bits(32);
    read_rules(in, w.rules);
    return in.ok() && w.player < kMaxPlayers && int(w.map) < kMapCount;
}

Bytes write_refused(Refusal why) {
    BitWriter out = begin(FromServer::kRefused);
    out.bits(uint32_t(why), 3);
    return out.bytes();
}
bool read_refused(BitReader& in, Refusal& why) {
    why = Refusal(in.bits(3));
    return in.ok();
}

Bytes write_roster(const Roster& roster) {
    BitWriter out = begin(FromServer::kRoster);
    for (const RosterRow& r : roster) {
        out.flag(r.present);
        if (!r.present) continue;
        out.flag(r.bot), out.flag(r.connected), out.flag(r.alive), out.flag(r.ready), out.flag(r.rematch), out.flag(r.talking), out.flag(r.known);
        out.text(r.name);
        out.bits(r.side, 1);
        out.bits(r.colour, 4);
        write_honours(out, r.honours);
        fields_of_row(r, [&](const uint16_t& v) { out.number(v); });
    }
    return out.bytes();
}
bool read_roster(BitReader& in, Roster& roster) {
    for (RosterRow& r : roster) {
        r = {};
        r.present = in.flag();
        if (!r.present) continue;
        r.bot = in.flag(), r.connected = in.flag(), r.alive = in.flag(), r.ready = in.flag(), r.rematch = in.flag(), r.talking = in.flag(), r.known = in.flag();
        r.name = clean_name(in.text());
        r.side = uint8_t(in.bits(1));
        r.colour = uint8_t(in.bits(4));
        read_honours(in, r.honours);
        fields_of_row(r, [&](uint16_t& v) { v = uint16_t(in.number()); });
    }
    return in.ok();
}

Bytes write_deeds(const RoundDeeds& d) {
    BitWriter out = begin(FromServer::kDeeds);
    out.bits(d.round, 8), out.bits(d.people, 4);
    out.flag(d.took_part), out.flag(d.won), out.flag(d.match_over), out.flag(d.match_won), out.flag(d.survived);
    out.flag(d.hid), out.flag(d.tiny), out.bits(d.feats, kBadges), out.bits(d.late_catches, 8);
    out.bits(d.seconds_hidden, 16), out.bits(d.escapes, 8), out.bits(d.decoys_shot, 8);
    const size_t weapons = std::min<size_t>(d.weapons.size(), 31);
    out.bits(uint32_t(weapons), 5);
    for (size_t i = 0; i < weapons; ++i) {
        const WeaponDeeds& w = d.weapons[i];
        out.bits(w.weapon, 5), out.bits(w.catches, 8), out.bits(w.helped, 8), out.bits(w.clean, 8);
    }
    return out.bytes();
}
bool read_deeds(BitReader& in, RoundDeeds& d) {
    d.round = uint8_t(in.bits(8)), d.people = uint8_t(in.bits(4));
    d.took_part = in.flag(), d.won = in.flag(), d.match_over = in.flag(), d.match_won = in.flag(), d.survived = in.flag();
    d.hid = in.flag(), d.tiny = in.flag(), d.feats = uint16_t(in.bits(kBadges)), d.late_catches = uint8_t(in.bits(8));
    d.seconds_hidden = uint16_t(in.bits(16)), d.escapes = uint8_t(in.bits(8)), d.decoys_shot = uint8_t(in.bits(8));
    d.weapons.resize(in.bits(5));
    for (WeaponDeeds& w : d.weapons) {
        w.weapon = uint8_t(in.bits(5)), w.catches = uint8_t(in.bits(8)), w.helped = uint8_t(in.bits(8)), w.clean = uint8_t(in.bits(8));
        if (w.weapon >= weapon_table().size()) return false;
    }
    return in.ok();
}

Bytes write_kit(int player, const Kit& kit) {
    BitWriter out = begin(FromServer::kKit);
    out.bits(uint32_t(player), 4);
    write_loadout(out, kit.loadout);
    write_outfit(out, kit.outfit);
    return out.bytes();
}
bool read_kit(BitReader& in, int& player, Kit& kit) {
    player = int(in.bits(4));
    read_loadout(in, kit.loadout);
    read_outfit(in, kit.outfit);
    return in.ok() && player < kMaxPlayers && allowed(kit.loadout);
}

void write_event(BitWriter& out, const Event& e) {
    out.bits(uint32_t(e.what), 5);
    const auto who = [&](uint8_t p) { out.bits(p < kMaxPlayers ? p : 15u, 4); };
    who(e.player);
    who(e.other);
    out.bits(uint32_t(e.hit), 2);
    out.bits(uint32_t(e.material), 4);
    const bool placed = length(e.at) > 0, aimed = length(e.direction) > 0;
    out.flag(e.detail != 0), out.flag(e.amount != 0), out.flag(e.seed != 0), out.flag(e.object != 0), out.flag(placed), out.flag(aimed);
    if (e.detail) out.bits(uint16_t(e.detail), 16);
    if (e.amount) out.bits(uint16_t(e.amount), 16);
    if (e.seed) out.number(e.seed);
    if (e.object) out.bits(e.object, 10);
    if (placed) write_place(out, e.at);
    if (aimed) write_direction(out, e.direction);
}
bool read_event(BitReader& in, Event& e) {
    const int forms = int(form_table().size()), weapons = int(weapon_table().size());
    e.what = What(in.bits(5));
    const auto who = [&] {
        const uint32_t p = in.bits(4);
        return uint8_t(p < kMaxPlayers ? p : kNobody);
    };
    e.player = who();
    e.other = who();
    e.hit = HitKind(in.bits(2));
    e.material = Material(in.bits(4));
    const bool detail = in.flag(), amount = in.flag(), seed = in.flag(), object = in.flag(), placed = in.flag(), aimed = in.flag();
    if (detail) e.detail = int16_t(in.bits(16));
    if (amount) e.amount = int16_t(in.bits(16));
    if (seed) e.seed = in.number();
    if (object) e.object = uint16_t(in.bits(10));
    if (placed) e.at = read_place(in);
    if (aimed) e.direction = read_direction(in);
    if (uint8_t(e.what) > uint8_t(What::kStageBegan) || uint8_t(e.material) > uint8_t(Material::kFlesh) || e.detail < -1) return false;
    const bool of_weapon = e.what <= What::kBlow || e.what == What::kImpact;
    return in.ok() && e.detail < (of_weapon ? weapons : forms);
}

Bytes write_events(Tick tick, const std::vector<Event>& events) {
    BitWriter out = begin(FromServer::kEvents);
    out.u32(tick);
    out.number(uint32_t(events.size()));
    for (const Event& e : events) write_event(out, e);
    return out.bytes();
}
bool read_events(BitReader& in, Tick& tick, std::vector<Event>& events) {
    tick = in.u32();
    const uint32_t count = in.number();
    if (count > 512) return false;
    for (uint32_t i = 0; i < count && in.ok(); ++i) {
        Event e;
        if (!read_event(in, e)) return false;
        events.push_back(e);
    }
    return in.ok();
}

Bytes write_replay_piece(const ReplayPieces::Piece& p) {
    BitWriter out = begin(FromServer::kReplay);
    out.bits(p.number, 8);
    out.bits(p.part, 1);
    out.flag(p.last_catch), out.flag(p.ends);
    out.bits(uint32_t(p.bytes.size()), 10);
    for (uint8_t b : p.bytes) out.bits(b, 8);
    return out.bytes();
}
bool read_replay_piece(BitReader& in, ReplayPieces::Piece& p) {
    p.number = uint8_t(in.bits(8));
    p.part = uint8_t(in.bits(1));
    p.last_catch = in.flag(), p.ends = in.flag();
    p.bytes.resize(in.bits(10));
    for (uint8_t& b : p.bytes) b = uint8_t(in.bits(8));
    return in.ok();
}

Bytes write_update(const UpdateHead& head, const View& view, const View& base) {
    BitWriter out = begin(FromServer::kUpdate);
    out.u32(head.tick);
    out.bits(head.base ? head.tick - head.base : 0u, 7);
    out.bits(uint8_t(head.lead), 8);
    write_view(out, view, base);
    return out.bytes();
}
bool read_update_head(BitReader& in, UpdateHead& head) {
    head.tick = in.u32();
    const uint32_t back = in.bits(7);
    head.base = back ? head.tick - back : 0;
    head.lead = int8_t(in.bits(8));
    return in.ok() && head.tick != 0;
}

std::string clean_name(const std::string& name) {
    std::string out;
    int letters = 0;
    bool space = false;
    for (size_t i = 0; i < name.size() && letters < 20;) {
        const uint8_t c = uint8_t(name[i]);
        const int length = c < 0x80 ? 1 : c >= 0xC2 && c < 0xE0 ? 2 : c >= 0xE0 && c < 0xF0 ? 3 : c >= 0xF0 && c < 0xF5 ? 4 : 0;
        bool good = length > 0 && i + size_t(length) <= name.size() && c >= 0x20 && c != 0x7F;
        for (int k = 1; k < length && good; ++k) good = (uint8_t(name[i + size_t(k)]) & 0xC0) == 0x80;
        // Marks that turn text around or take up no room could hide or fake a name.
        if (good && c == 0xE2 && (uint8_t(name[i + 1]) == 0x80 || uint8_t(name[i + 1]) == 0x81)) good = false;
        if (good && c == 0xC2 && uint8_t(name[i + 1]) < 0xA0) good = false;
        if (!good) {
            i += length > 0 && i + size_t(length) <= name.size() ? size_t(length) : 1;
            continue;
        }
        if (c == ' ') {
            space = !out.empty();
        } else {
            if (space) out += ' ', ++letters;
            space = false;
            out.append(name, i, size_t(length));
            ++letters;
        }
        i += size_t(length);
    }
    return out.empty() ? "Player" : out;
}

}  // namespace ph
