// Friends who meet through a real lobby service, over real sockets, with the same code as in the app. The tests of the
// service run this: services/lobby/players_test.go. By hand: lobby_players http://127.0.0.1:8080 content
#include <algorithm>
#include <chrono>
#include <thread>

#include "network/account.h"
#include "network/services.h"
#include "plain_http.h"
#include "tests/check.h"

using namespace ph;

namespace {

using What = Request::What;

// Everything that the app keeps for one player.
struct Person {
    std::string kept;
    OurAccount account;
    MatchFlow flow;
    Atlas no_letters;
    Interface ui{no_letters};                    // Never drawn. It has what the player carries and owns.
    Profile& profile = ui.profile;
    Progress& progress = ui.progress;
    ControlState controls;

    Person(const std::string& url, const std::string& content, const char* name, const std::string& kept_before = {}, const char* copy = "c0ffee")
        : kept(kept_before), account({url, plain_http(), nullptr, copy}, kept, [this](const std::string& now) { kept = now; }), flow(online_services(content, name, {url, plain_http(), [this] { return account.key(); }, copy})) {
        profile.team_size = 4;
        profile.maps = 1 << int(MapId::kVillage);
    }
    const MenuState& menu() const { return flow.menu(); }
    void ask(What what, int value = 0, const std::string& text = {}) { flow.answer({what, value, text}, profile); }
    void frame() {
        flow.map_on_show(flow.wanted_map(profile));
        flow.honours = progress.honours();
        flow.update(1.f / 60, controls, profile);
        account.keep_up(1.f / 60, flow, ui);
    }
    int people() const {
        int count = 0;
        for (const auto* team : {&menu().hunters, &menu().props})
            for (const MenuPlayer& p : *team) count += !p.bot;
        return count;
    }
};

using Group = std::vector<Person*>;

template <class Until>
bool wait(double seconds, const Group& people, const Until& until) {
    using Clock = std::chrono::steady_clock;
    const auto began = Clock::now();
    for (auto next = began; std::chrono::duration<double>(Clock::now() - began).count() < seconds;) {
        if (until()) return true;
        for (Person* p : people) p->frame();
        next += std::chrono::microseconds(16667);
        std::this_thread::sleep_until(next);
    }
    return until();
}

bool playing(const Person& p) { return p.flow.session() != nullptr; }

using Link = AccountState::Link;

// Gives each of them an account with the name they have.
void sign_up(const std::vector<std::pair<Person*, std::string>>& people) {
    Group all;
    for (const auto& [p, name] : people) p->account.wish(AccountWish::kMake, name), all.push_back(p);
    CHECK(wait(10, all, [&] { return std::all_of(all.begin(), all.end(), [](Person* p) { return p->account.state().link == Link::kHere; }); }), "no account: '%s'", all[0]->account.state().problem.c_str());
}

void friends(const std::string& url, const std::string& content) {
    Person ada(url, content, "Ada"), grace(url, content, "Grace"), kit(url, content, "Kit"), june(url, content, "June");
    ada.ask(What::kHostMatch);
    CHECK(wait(5, {&ada}, [&] { return !ada.menu().problem.empty(); }) && ada.menu().problem.find("Choose a name") == 0, "without an account it says '%s'", ada.menu().problem.c_str());
    sign_up({{&ada, "Ada"}, {&grace, "Grace"}, {&kit, "Kit"}, {&june, "June"}});
    ada.ask(What::kHostMatch);
    CHECK(ada.menu().opening && ada.menu().online, "nothing says that the lobby is being opened");
    ada.ask(What::kInvite);  // Pressing again must not open a second one.
    CHECK(wait(30, {&ada}, [&] { return ada.menu().in_lobby || !ada.menu().problem.empty(); }) && ada.menu().problem.empty(), "no lobby: %s", ada.menu().problem.c_str());
    const std::string code = ada.menu().invite_code;
    CHECK(code.size() == 6 && ada.menu().invite_link == url + "/j/" + code, "the code is '%s' and the link '%s'", code.c_str(), ada.menu().invite_link.c_str());
    if (code.size() != 6) return;

    // However they type it.
    std::string typed = code.substr(0, 3) + "-" + code.substr(3) + " ";
    for (char& c : typed) c = char(std::tolower(c));
    grace.ask(What::kJoinMatch, 0, typed), kit.ask(What::kJoinMatch, 0, code), june.ask(What::kJoinMatch, 0, code);
    const Group all = {&ada, &grace, &kit, &june};
    CHECK(wait(10, all, [&] {
              for (const Person* p : all)
                  if (!p->menu().in_lobby || p->people() != 4) return false;
              return true;
          }), "they do not all see each other: %d, %d, %d, %d", ada.people(), grace.people(), kit.people(), june.people());
    CHECK(june.menu().official && ada.flow.pays(), "nobody says that this match is official");
    const auto& sides = {june.menu().hunters, june.menu().props};
    CHECK(std::any_of(sides.begin(), sides.end(), [&](const auto& side) { return std::any_of(side.begin(), side.end(), [&](const MenuPlayer& p) { return p.name == ada.account.state().full_name() && p.can_report; }); }), "June does not see %s", ada.account.state().full_name().c_str());
    CHECK(june.menu().invite_code == code && !june.menu().invite_link.empty(), "a guest cannot invite others");

    Person stranger(url, content, "Stranger");
    sign_up({{&stranger, "Stranger"}});
    stranger.ask(What::kJoinMatch, 0, code == "000000" ? "111111" : "000000");
    CHECK(wait(5, {&ada, &stranger}, [&] { return !stranger.menu().problem.empty(); }) && stranger.menu().problem.find("no lobby") != std::string::npos, "a wrong code: '%s'", stranger.menu().problem.c_str());

    // Quick match fills up a lobby of friends, once the one who opened it wants that.
    CHECK(ada.menu().can_let_everyone_in && !june.menu().can_let_everyone_in && !ada.menu().everyone_may_come, "anybody can open the lobby to everyone, or nobody");
    ada.ask(What::kLetEveryoneIn, 1);
    CHECK(ada.menu().everyone_may_come && !wait(0.5, {&ada}, [] { return false; }), "nothing shows that everybody may come");
    stranger.profile.team_size = ada.profile.team_size;
    stranger.ask(What::kFindMatch);
    CHECK(wait(10, {&ada, &grace, &kit, &june, &stranger}, [&] { return stranger.menu().in_lobby && ada.people() == 5; }) && stranger.menu().invite_code == code, "a stranger does not find the lobby: '%s', %d people", stranger.menu().problem.c_str(), ada.people());
    stranger.ask(What::kLeaveMatch);
    CHECK(wait(10, all, [&] { return ada.people() == 4; }), "the stranger is still there");

    for (Person* p : all) p->ask(What::kReady, 1);
    CHECK(wait(15, all, [&] { return playing(ada) && playing(grace) && playing(kit) && playing(june); }), "the match did not start");

    // Whoever opened the lobby goes, and the others play on.
    ada.ask(What::kLeaveMatch);
    const Group rest = {&grace, &kit, &june};
    CHECK(!wait(3, rest, [&] { return !playing(grace) || !playing(kit) || !playing(june); }), "the match ended when its opener left");
    if (!playing(kit)) return;

    // Kit's connection is gone for so long that both ends give up on it. Then Kit comes back to the same place.
    const int place = kit.flow.session()->my_number();
    CHECK(!wait(9.5, {&grace, &june}, [&] { return !playing(grace) || !playing(june); }), "the others were thrown out as well");
    CHECK(wait(3, rest, [&] { return kit.flow.hud().reconnecting; }), "Kit did not notice");
    CHECK(wait(15, rest, [&] { return playing(kit) && !kit.flow.hud().reconnecting; }), "Kit did not come back: %s", kit.menu().problem.c_str());
    if (playing(kit)) CHECK(kit.flow.session()->my_number() == place, "Kit came back as somebody else");
    for (Person* p : rest) p->ask(What::kLeaveMatch);
}

// Somewhere without the internet, friends still meet on their own network.
void without_servers(const std::string& content) {
    Person ada("http://127.0.0.1:9", content, "Ada"), grace("http://127.0.0.1:9", content, "Grace");
    ada.ask(What::kHostMatch);
    CHECK(wait(20, {&ada}, [&] { return ada.menu().in_lobby; }), "no lobby at home: %s", ada.menu().problem.c_str());
    CHECK(ada.menu().invite_code.size() == 29 && ada.menu().invite_link.empty() && !ada.flow.take_note().empty(), "the code is '%s'", ada.menu().invite_code.c_str());
    grace.ask(What::kJoinMatch, 0, ada.menu().invite_code);
    CHECK(wait(10, {&ada, &grace}, [&] { return grace.menu().in_lobby; }), "nobody can join at home: %s", grace.menu().problem.c_str());
    grace.ask(What::kJoinMatch, 0, "K7QF2M");
    CHECK(wait(5, {&grace}, [&] { return !grace.menu().problem.empty(); }) && grace.menu().problem.find("do not answer") != std::string::npos, "it says '%s'", grace.menu().problem.c_str());
}

// A match that counts, from the first round to what it paid, and everything else that an account can do.
void gets_paid(const std::string& url, const std::string& content) {
    Person ada(url, content, "Ada"), other(url, content, "Ada");
    ada.account.wish(AccountWish::kMake, "#");
    CHECK(wait(5, {&ada}, [&] { return !ada.account.state().problem.empty(); }) && ada.account.state().link == Link::kNew, "anything can be a name");
    sign_up({{&ada, "Ada"}});
    CHECK(ada.progress.level == 1 && ada.progress.posters.small.size() == 1 && ada.kept.starts_with(ada.account.key() + "\n"), "a new account");

    other.account.wish(AccountWish::kUseCode, "00000 00000");
    CHECK(wait(5, {&other}, [&] { return !other.account.state().problem.empty(); }), "a wrong code worked");
    ada.account.wish(AccountWish::kMacCode);
    CHECK(wait(5, {&ada}, [&] { return ada.account.state().mac_code.size() == 10; }) && ada.account.state().mac_code_seconds > 590, "no code for another Mac");
    other.account.wish(AccountWish::kUseCode, ada.account.state().mac_code.substr(0, 5) + " " + ada.account.state().mac_code.substr(5));
    CHECK(wait(5, {&other}, [&] { return other.account.state().link == Link::kHere; }) && other.account.state().full_name() == ada.account.state().full_name() && other.account.state().macs == 2, "another Mac");

    ada.profile.team_size = 4;
    ada.ask(What::kFindMatch);
    CHECK(wait(30, {&ada}, [&] { return ada.menu().in_lobby || !ada.menu().problem.empty(); }) && ada.menu().official, "no match: %s", ada.menu().problem.c_str());
    ada.ask(What::kReady, 1);
    ada.controls.move = {0, 1};
    const bool paid = wait(45, {&ada, &other}, [&] { return ada.progress.match.rounds == 1; });
    CHECK(paid && ada.progress.match.total > 0 && (ada.progress.xp == ada.progress.match.total || ada.progress.level > 1), "%d XP for %d rounds", ada.progress.match.total, ada.progress.match.rounds);
    ada.ask(What::kLeaveMatch);
    ada.account.wish(AccountWish::kHistory);
    CHECK(wait(5, {&ada}, [&] { return ada.account.state().has_history; }) && ada.account.state().matches.size() == 1 && ada.account.state().matches[0].map == "village" && ada.account.state().matches[0].xp == ada.progress.match.total, "%zu matches in the history", ada.account.state().matches.size());

    // What is not there cannot be kept, and the game finds back to what is true.
    ada.progress.barrels = {{"level", 9}}, ada.account.order("keep 0");
    CHECK(wait(5, {&ada}, [&] { return !ada.progress.barrels_waiting(); }) && ada.account.state().link == Link::kHere, "it still shows what is not there");

    // The same Mac on another day, and then without the internet.
    Person again(url, content, "Ada", ada.kept), away("http://127.0.0.1:9", content, "Ada", ada.kept);
    CHECK(wait(5, {&again, &away}, [&] { return again.account.state().link == Link::kHere; }) && again.progress.match.total == ada.progress.match.total, "the key was lost");
    CHECK(away.account.state().link == Link::kAway && away.progress.xp == ada.progress.xp && away.account.state().full_name() == ada.account.state().full_name(), "what was last known is gone");
    away.ask(What::kFindMatch);
    CHECK(wait(10, {&away}, [&] { return away.menu().in_lobby; }) && !away.menu().official && !away.flow.pays() && away.flow.take_note().find("just for fun") != std::string::npos, "no match without the internet");

    // A copy of the game that somebody changed, or that is too old.
    Person other_copy(url, content, "Ada", ada.kept, "0badc0de");
    CHECK(wait(5, {&other_copy}, [&] { return other_copy.menu().account.unknown_copy; }) && other_copy.progress.xp == ada.progress.xp && !other_copy.kept.empty(), "another copy may play");
    other_copy.ask(What::kHostMatch);
    CHECK(wait(5, {&other_copy}, [&] { return !other_copy.menu().problem.empty(); }) && other_copy.menu().problem.find("this copy") != std::string::npos, "it says '%s'", other_copy.menu().problem.c_str());

    again.account.wish(AccountWish::kDelete);
    CHECK(wait(5, {&again}, [&] { return again.account.state().link == Link::kNew; }) && again.kept.empty() && again.progress.level == 1 && again.progress.xp == 0, "it is not deleted");
    ada.account.wish(AccountWish::kTryAgain);
    CHECK(wait(5, {&ada}, [&] { return ada.account.state().link == Link::kNew; }) && ada.kept.empty() && ada.account.state().problem.find("no longer connected") != std::string::npos, "the other Mac does not notice: link %d, kept %zu, %s", int(ada.account.state().link), ada.kept.size(), ada.account.state().problem.c_str());
}

// Two friends and a server that somebody installed. They only meet and go again, so that it can be stopped at once.
void meet(const std::string& url, const std::string& content) {
    Person ada(url, content, "Ada"), grace(url, content, "Grace");
    sign_up({{&ada, "Ada"}, {&grace, "Grace"}});
    ada.ask(What::kHostMatch);
    CHECK(wait(30, {&ada}, [&] { return ada.menu().in_lobby || !ada.menu().problem.empty(); }) && ada.menu().official, "no lobby: %s", ada.menu().problem.c_str());
    grace.ask(What::kJoinMatch, 0, ada.menu().invite_code);
    CHECK(wait(10, {&ada, &grace}, [&] { return grace.menu().in_lobby && ada.people() == 2; }), "they do not meet: %s", grace.menu().problem.c_str());
    for (Person* p : {&ada, &grace}) p->ask(What::kReady, 1);
    CHECK(wait(15, {&ada, &grace}, [&] { return playing(ada) && playing(grace); }), "the match did not start");
    for (Person* p : {&ada, &grace}) p->ask(What::kLeaveMatch);
}

}  // namespace

int main(int argc, char** argv) {
    if (argc < 3) return std::fprintf(stderr, "Usage: lobby_players URL CONTENT [paid|installed]\n"), 2;
    std::setvbuf(stdout, nullptr, _IOLBF, 0);
    if (argc > 3 && argv[3] == std::string("installed")) return meet(argv[1], argv[2]), report();
    if (argc > 3) return gets_paid(argv[1], argv[2]), report();  // Needs match servers that hurry.
    without_servers(argv[2]);
    friends(argv[1], argv[2]);
    return report();
}
