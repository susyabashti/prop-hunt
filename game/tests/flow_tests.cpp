// Goes from the menus into matches and back, as the app does. Run with: ctest --test-dir build
#include "check.h"
#include "net/local_link.h"
#include "progress/progress.h"
#include "ui/match_flow.h"

using namespace ph;

namespace {

using What = Request::What;

// Everything friends need to reach each other, without a real network.
struct Neighbourhood {
    std::unique_ptr<LocalNetwork> between;
    bool closed = false;

    // Hands the host a link it may own.
    struct Door : ServerLink {
        explicit Door(LocalNetwork& n) : net(n) {}
        LocalNetwork& net;
        void receive(std::vector<Happening>& out) override { net.advance(1.0 / 60), net.server().receive(out); }
        void send(PeerId p, const Bytes& b, Delivery d) override { net.server().send(p, b, d); }
        void drop(PeerId p) override { net.server().drop(p); }
        int ping_ms(PeerId p) const override { return net.server().ping_ms(p); }
    };
    MatchServices services(const char* name, uint64_t secret) {
        MatchServices s;
        s.content = PH_CONTENT;
        s.player_name = name;
        s.secret = [secret] { return secret; };
        s.open = [this](int, std::string& code) -> std::unique_ptr<ServerLink> {
            if (closed) return nullptr;
            between = std::make_unique<LocalNetwork>();
            code = "OPEN";
            return std::make_unique<Door>(*between);
        };
        s.reach = [this](const std::string& code) -> Session::Connect {
            if (code != "OPEN") return nullptr;
            return [this] { return between->join(); };
        };
        return s;
    }
};

struct Person {
    MatchFlow flow;
    Profile profile;
    ControlState controls;
    Progress progress;                          // As the app keeps it.
    int frames = 0;

    explicit Person(MatchServices s) : flow(std::move(s)) {}
    void ask(What what, int value = 0, const char* text = "") {
        flow.answer({what, value, text}, profile);
        if (flow.running() && flow.running()->hosted()) flow.running()->hosted()->stop_clock();
    }
    void frame() {
        if (flow.running() && flow.running()->hosted()) flow.running()->hosted()->step();
        flow.map_on_show(flow.wanted_map(profile));
        flow.honours = progress.honours();
        flow.update(1.f / 60, controls, profile);
        for (const RoundDeeds& d : flow.take_deeds()) progress.add(d, 20000);
        controls.pressed.reset();
        controls.turn = {};
    }
    const MenuPlayer* you() const {
        for (const auto* team : {&flow.menu().hunters, &flow.menu().props})
            for (const MenuPlayer& p : *team)
                if (p.you) return &p;
        return nullptr;
    }
};

template <class Until>
bool wait(float seconds, std::initializer_list<Person*> people, const Until& until) {
    for (int i = 0; i < int(seconds * 60); ++i) {
        if (until()) return true;
        for (Person* p : people) p->frame();
    }
    return until();
}

void alone() {
    Neighbourhood n;
    Person p(n.services("Ada", 5));
    p.profile.team_size = 5;
    const MenuState& menu = p.flow.menu();
    CHECK(!menu.in_lobby && !p.flow.hud().in_match && p.flow.wanted_map(p.profile) == MapId::kVillage, "a match is there before anyone asked");
    p.ask(What::kFindMatch);
    CHECK(!p.flow.take_note().empty() && p.flow.take_note().empty(), "nothing says who you play with, or it says so twice");
    CHECK(wait(3, {&p}, [&] { return menu.in_lobby && menu.hunters.size() == 5 && menu.props.size() == 5; }), "the lobby did not fill up");
    CHECK(!menu.finding && menu.team_size == 5 && menu.rounds_to_win == 4 && menu.starts_in < 0 && menu.invite_code.empty(), "the lobby says something wrong");
    CHECK(p.you() && !p.you()->ready && p.you()->note == "MP5, Desert Eagle", "you should not be ready, with your weapons below your name: %s", p.you() ? p.you()->note.c_str() : "");

    const Team first = menu.your_team;
    p.ask(What::kSwapTeam);
    CHECK(wait(1, {&p}, [&] { return menu.your_team != first; }) && menu.hunters.size() == 5 && menu.props.size() == 5, "changing teams did not work");
    CHECK(!wait(7, {&p}, [&] { return menu.starts_in >= 0; }), "it starts without you");
    p.ask(What::kReady, 1);
    CHECK(p.flow.menu().in_lobby && wait(1, {&p}, [&] { return menu.starts_in > 3; }) && p.you()->ready, "the countdown did not start");
    p.ask(What::kReady, 0);
    CHECK(wait(1, {&p}, [&] { return menu.starts_in < 0; }), "the countdown did not stop");
    p.ask(What::kReady, 1);
    CHECK(wait(8, {&p}, [&] { return p.flow.session() != nullptr; }), "the match did not start");
    const HudState& hud = p.flow.hud();
    CHECK(!menu.in_lobby && hud.in_match && hud.stage == Stage::kHiding && hud.team != first && hud.players.size() == 10, "the first round looks wrong");

    // Another Hunter, chosen while the match goes on.
    const auto hunter = [&] { return p.flow.session()->kit(p.flow.session()->my_number()).outfit.hunter; };
    CHECK(hunter() == p.profile.hunter, "you are %s and not %s", hunter().c_str(), p.profile.hunter.c_str());
    p.profile.hunter = p.profile.hunter == "nonna" ? "tinker" : "nonna";
    p.ask(What::kLoadoutChanged, 4);
    CHECK(wait(1, {&p}, [&] { return hunter() == p.profile.hunter; }), "you are still %s", hunter().c_str());

    // The keys arrive. A Prop picks a form, a Hunter another weapon.
    p.profile.finish[p.profile.loadout.weapon[0]] = 0;
    p.ask(What::kLoadoutChanged);
    CHECK(p.flow.controls_a_prop() == (hud.team == Team::kProps), "the keys are for the wrong side");
    if (hud.team == Team::kProps) {
        const int wanted = hud.prop.offered[2];
        p.controls.pressed[size_t(Action::kChoose3)] = true;
        CHECK(wait(1, {&p}, [&] { return p.flow.hud().prop.form == wanted; }), "picking a form did not work");
    } else {
        p.controls.pressed[size_t(Action::kSidearm)] = true;
        CHECK(wait(1, {&p}, [&] { return p.flow.hud().hunter.held == 1; }), "switching weapons did not work");
    }
    p.ask(What::kLeaveMatch);
    p.frame();
    CHECK(!menu.in_lobby && !p.flow.hud().in_match && !p.flow.running(), "leaving did not work");
    CHECK(menu.problem.empty(), "leaving is not a problem: %s", menu.problem.c_str());
}

// Nobody starts before the map is there.
void slow_to_load() {
    Neighbourhood n;
    Person p(n.services("Ada", 5));
    p.profile.maps = 1 << int(MapId::kVillage);
    p.ask(What::kFindMatch);
    p.ask(What::kReady, 1);
    const auto run = [&](int frames) {
        for (int i = 0; i < frames; ++i) p.flow.running()->hosted()->step(), p.flow.update(1.f / 60, p.controls, p.profile);
    };
    run(60 * 8);
    CHECK(p.flow.menu().in_lobby && p.flow.menu().starts_in < 0 && p.you()->ready, "it should wait for the map");
    p.flow.map_on_show(MapId::kHarbor);
    run(60 * 8);
    CHECK(p.flow.menu().in_lobby && !p.flow.session(), "that is another map");
    p.flow.map_on_show(p.flow.wanted_map(p.profile));
    run(60 * 6);
    CHECK(p.flow.session() && !p.flow.menu().in_lobby, "it should have started");
}

void friends() {
    Neighbourhood n;
    Person host(n.services("Ada", 5)), guest(n.services("Grace", 6));
    guest.ask(What::kJoinMatch, 0, "nonsense");
    CHECK(!guest.flow.menu().problem.empty() && !guest.flow.menu().finding, "a wrong code should be explained");
    host.profile.team_size = 4;
    host.profile.friends_map = int(MapId::kWorkshop);
    host.ask(What::kInvite);
    CHECK(host.flow.menu().invite_code == "OPEN", "there is no invite code");
    guest.ask(What::kJoinMatch, 0, "OPEN");
    CHECK(guest.flow.menu().finding && guest.flow.menu().problem.empty(), "the guest should be on the way");
    const auto people = [](const MenuState& m) {
        int count = 0;
        for (const auto* team : {&m.hunters, &m.props})
            for (const MenuPlayer& p : *team) count += p.note != "Computer player";
        return count;
    };
    CHECK(wait(4, {&host, &guest}, [&] { return guest.flow.menu().in_lobby && people(guest.flow.menu()) == 2 && people(host.flow.menu()) == 2; }), "they do not see each other");
    CHECK(guest.flow.menu().map == MapId::kWorkshop && guest.flow.wanted_map(guest.profile) == MapId::kWorkshop, "the guest is on another map");
    CHECK(guest.flow.menu().your_team != host.flow.menu().your_team, "two people should start on different sides");
    guest.ask(What::kInvite);
    CHECK(guest.flow.menu().invite_code.empty() && !guest.flow.take_note().empty(), "a guest cannot give out codes");

    // Only somebody on your own side can be heard, so only they can be muted.
    const auto grace = [&] {
        for (const auto* team : {&host.flow.menu().hunters, &host.flow.menu().props})
            for (const MenuPlayer& p : *team)
                if (!p.you && !p.bot) return p;
        return MenuPlayer{};
    };
    host.ask(What::kMute, grace().number);
    CHECK(!wait(0.2f, {&host, &guest}, [&] { return grace().muted || grace().can_mute; }), "a player of the other team was muted");
    guest.ask(What::kSwapTeam);
    CHECK(wait(2, {&host, &guest}, [&] { return grace().can_mute; }), "a teammate cannot be muted");
    host.ask(What::kMute, grace().number);
    CHECK(wait(1, {&host, &guest}, [&] { return grace().muted; }), "muting does nothing");

    host.ask(What::kReady, 1);
    CHECK(!wait(2, {&host, &guest}, [&] { return host.flow.menu().starts_in >= 0; }), "it should wait for the guest");
    guest.ask(What::kReady, 1);
    CHECK(wait(8, {&host, &guest}, [&] { return host.flow.session() && guest.flow.session(); }), "the match did not start");

    // The guest leaves on purpose, and a computer player takes over at once.
    guest.ask(What::kLeaveMatch);
    CHECK(wait(2, {&host}, [&] {
              int bots = 0;
              for (const HudPlayer& p : host.flow.hud().players) bots += p.bot;
              return bots == 7;
          }), "the guest's place was not filled");

    // Back again, and this time the host goes.
    guest.ask(What::kJoinMatch, 0, "OPEN");
    CHECK(wait(4, {&host, &guest}, [&] { return guest.flow.session() != nullptr; }), "coming back did not work");
    for (const HudPlayer& p : host.flow.hud().players) CHECK(!p.muted, "%s is muted from the start", p.name.c_str());
    host.ask(What::kLeaveMatch);
    CHECK(wait(2, {&guest}, [&] { return !guest.flow.running(); }) && guest.flow.menu().problem.find("host") != std::string::npos, "the guest should hear why: %s", guest.flow.menu().problem.c_str());

    n.closed = true;
    host.ask(What::kHostMatch);
    CHECK(!host.flow.running() && !host.flow.menu().problem.empty(), "without a network there is nothing to join");
}

// A lobby with computer players becomes one for friends without leaving the map.
void invite_from_lobby() {
    Neighbourhood n;
    Person p(n.services("Ada", 5));
    p.profile.maps = 1 << int(MapId::kHarbor);
    p.ask(What::kFindMatch);
    CHECK(wait(3, {&p}, [&] { return p.flow.menu().in_lobby; }), "no lobby");
    p.ask(What::kInvite);
    CHECK(p.flow.menu().invite_code == "OPEN" && wait(3, {&p}, [&] { return p.flow.menu().in_lobby; }) && p.flow.menu().map == MapId::kHarbor, "inviting from the lobby did not work");
}

// To the end, once more, and to the end without.
void again() {
    Neighbourhood n;
    Person p(n.services("Ada", 5));
    p.ask(What::kFindMatch);
    p.ask(What::kReady, 1);
    CHECK(wait(8, {&p}, [&] { return p.flow.session() != nullptr; }), "the match did not start");
    const auto finish = [&] {
        // Every Prop is found at once in each round.
        for (int round = 0; round < 7 && p.flow.hud().stage != Stage::kMatchOver; ++round) {
            wait(40, {&p}, [&] { return p.flow.hud().stage == Stage::kHunt; });
            Match& m = p.flow.running()->hosted()->server().match();
            for (int i = 0; i < kMaxPlayers; ++i)
                if (m.players()[size_t(i)].actor.team == Team::kProps) m.players()[size_t(i)].actor.alive = false;
            wait(3, {&p}, [&] { return p.flow.hud().stage == Stage::kRoundOver || p.flow.hud().stage == Stage::kMatchOver; });
        }
        return p.flow.hud().stage == Stage::kMatchOver;
    };
    CHECK(finish(), "the match has no end");
    // The first match always brings the first level and with it a barrel, whatever happened in it.
    CHECK(p.progress.match.over && p.progress.matches == 1 && p.progress.level == 2 && p.progress.barrels_waiting() == 1, "level %d and %d barrels after %d matches", p.progress.level, p.progress.barrels_waiting(), p.progress.matches);
    const auto shown = [&] {
        for (const HudPlayer& h : p.flow.hud().players)
            if (h.you) return int(h.honours.level);
        return -1;
    };
    CHECK(wait(1, {&p}, [&] { return shown() == 2; }), "the others see level %d", shown());
    for (const HudPlayer& h : p.flow.hud().players) CHECK(h.you || h.honours == Honours(), "a computer player has level %d", h.honours.level);
    p.ask(What::kPlayAgain, 1);
    CHECK(wait(6, {&p}, [&] { return p.flow.menu().in_lobby; }) && p.you()->ready, "nobody went back to the lobby");
    CHECK(wait(8, {&p}, [&] { return p.flow.session() != nullptr; }) && p.flow.hud().round == 1, "the second match did not start");
    CHECK(finish(), "the second match has no end");
    CHECK(p.progress.matches == 2, "%d matches", p.progress.matches);
    CHECK(wait(50, {&p}, [&] { return p.flow.menu().in_lobby; }) && !p.you()->ready, "you should not be ready again by yourself");
    CHECK(!wait(7, {&p}, [&] { return p.flow.menu().starts_in >= 0; }), "it starts without you");
    p.ask(What::kReady, 1);
    CHECK(wait(8, {&p}, [&] { return p.flow.session() != nullptr; }), "the third match did not start");
}

}  // namespace

int main() {
    alone();
    slow_to_load();
    friends();
    invite_from_lobby();
    again();
    return report();
}
