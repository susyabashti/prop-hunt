// The whole interface: every menu and everything shown during a match. The game gives it input and
// two descriptions of what is going on, and gets back shapes to draw and what the player asked for.
//
//   interface.handle(event);                          // As events arrive.
//   interface.update(seconds, pixels, menu, hud);     // Once per frame.
//   for (const Request& r : interface.take_requests()) ...
//   draw(interface.painter());
//
// Layout is in points on a 1440 x 900 screen (see art/screens). Menus keep that block centred. During
// a match each group keeps its distance from its own corner.
#pragma once
#include <array>
#include <functional>
#include <optional>
#include <string>
#include <unordered_map>
#include <vector>

#include "play/hunters.h"
#include "play/menu_scene.h"
#include "progress/progress.h"
#include "render/view.h"
#include "ui/belongings.h"
#include "ui/catalogue.h"
#include "ui/credits.h"
#include "ui/menu_state.h"
#include "ui/rarity.h"
#include "ui/settings.h"
#include "ui/spoken.h"
#include "ui/ui.h"

namespace ph {

bool hides(std::string_view skill);                // Hiding is one of the skills that have levels. The others are the weapons.
std::string skill_name(std::string_view skill);

enum class Screen : uint8_t { kMain, kPlay, kLobby, kLoadout, kHunters, kSettings, kPause, kMatch, kRewards, kBarrel, kYear, kAccount, kInventory, kCount };
enum class RewardsPage : uint8_t { kLevel, kWanted, kWall, kMastery, kCount };
constexpr size_t kCodeLetters = 24;               // In an invite code for the same network, without its dashes.
constexpr size_t kShortCodeLetters = 6;           // In one for a lobby on our servers.
enum class Dialog : uint8_t { kNone, kFriends, kProblem, kHello, kRename, kMacCode, kRescue, kDelete, kAvoided, kAway, kBanned, kPlayer, kChanged };  // Opens over a screen. From kHello on they are in account_page.cpp.
enum class SettingsPage : uint8_t { kGraphics, kControls, kCrosshair, kSound, kAccessibility, kCredits, kCount };

class Interface {
public:
    explicit Interface(const Atlas& atlas) : ui_(atlas) {}

    Settings settings;
    Profile profile;
    Progress progress;                            // What the player has earned. The platform adds what each round paid, and saves it.
    std::function<uint64_t()> chance;             // For what is in a barrel. Something nobody can guess.
    std::vector<Credit> credits;                  // For the page in Settings. Fill this in once, at the start.

    void handle(const InputEvent& e);
    void update(float seconds, float2 pixels, const MenuState& menu, const HudState& hud);
    const Painter& painter() const { return ui_.paint; }
    void take_notes(LayoutNotes* notes) { ui_.paint.notes = notes; }  // For the tests that look for overlaps.
    std::vector<Request> take_requests();
    Cue take_cue() { return ui_.take_cue(); }     // What the player did that has a sound. Once per frame.
    // What a voice should say now, when the player wants menus read aloud. Once per frame. See read_aloud.cpp.
    std::vector<SpokenLine> take_lines();

    Screen screen() const { return screen_; }
    void show(Screen screen);                     // Goes there without a way back.
    void show_settings(SettingsPage page);
    struct LoadoutPlace {
        int slot = 0;                             // Of what it shows large.
        WeaponCategory category = WeaponCategory::kNone;  // Or else all weapons of this one.
        bool close = false, in_hands = false;     // A closer look, and in the player's hands.
        PropPart part = PropPart::kSmoke;         // Of their Prop,
        bool tried = false;                       // and it is being tried out.
    };
    static constexpr int kGloveSlot = kWeaponSlots, kPropSlot = kWeaponSlots + 1, kSlots = kWeaponSlots + 2;  // The Loadout has the weapons, then the gloves, then what their Prop does.
    void show_loadout(const LoadoutPlace& at);    // Goes to one place in it, without a way back.
    int loadout_slot() const { return slot_; }
    void carry(int weapon);                       // Takes it along. The Loadout is at its slot.
    bool dialog_open() const { return dialog_ != Dialog::kNone; }
    void close_dialog() { open(Dialog::kNone); }
    void show_pay(bool finished);                 // From the scores of a match to what it paid. `finished` skips the counting.
    void show_rise(float age);                    // There, so many seconds into the first new level that the match brought.
    void show_barrel(int popped, int keep = -1);  // On its screen: so many of the three are open, and one may be kept already.
    void pick_barrel(int barrel, std::string_view look = {});  // There too, before one is open. A place in barrel_kinds(), and what of it is large.
    void show_rewards(RewardsPage page);
    void show_inventory(const Wanted& wanted, int look = -1);  // And one of what it lists, large.
    void open_friends(bool join, std::string_view code = {});
    void open_account(int page);                  // 0 for who the player is, and 1 for their matches.
    void open_account(Dialog panel) { open(panel); }
    void open_hello();                            // For somebody without an account.
    void show_code_page() { has_code_ = true; }   // There, for somebody who has one on another computer.
    void open_player(int number, std::string_view name);  // What to do about somebody in this match.
    void play_kind(bool official, bool friends) { official_ = official, friends_only_ = friends; }
    void ask_reason() { reporting_ = true; }      // There, why to report them.
    // What was typed or pasted, while the player may enter a code. Other text in it is left out.
    void enter_text(std::string_view text);
    bool wants_text() const { return enters_code() || searching() || dialog_ == Dialog::kHello || dialog_ == Dialog::kRename; }
    // True while the pointer is needed. The match gets the mouse and keys otherwise.
    bool wants_pointer() const;
    bool in_match() const { return in_match_; }   // Or else in the menus, with the place of play/menu_scene.h behind them.
    // What the camera has to show in that place: your Hunter to the right of the menu, or what a page of Settings is about.
    MenuShot menu_shot() const;
    float menu_place_shown = 1;                   // How far that place has come out of the dark, from 0 to 1. The platform sets it.
    // --- The start of the game ---
    bool behind_film = false;                     // The studio's film (ui/opening.h) still covers everything. The platform sets it.
    void arrive();                                // The game then introduces itself with its logo before the main menu comes in. For the first launch.
    bool arriving() const;
    bool quiet() const;                           // Until the menu is there, nothing is read aloud and its music waits.
    // A picture that covers all of the world, if there is one, so that nobody has to draw what is behind it.
    struct Behind {
        PictureId picture = kNoPicture;
        float4 part;
    };
    Behind behind() const;
    // True while the pointer is needed for the table of scores, but the match goes on: you keep walking.
    bool borrows_pointer() const { return borrows_ && scores_ && !wants_pointer(); }
    // Whether the match must not get this event, because it was meant for a menu or the table of scores.
    bool keeps(const InputEvent& e) const;
    // The key for talking to your team is down, in a match or its lobby.
    bool talks() const { return talks_ && (in_match_ || in_lobby_); }
    // The levels whose badges are about to be shown large, or 0. See pictures_of_level.
    std::array<int, 2> large_levels() const;
    void notify(std::string message);             // A short message at the bottom of the screen.
    void set_pad_brand(PadBrand brand) { ui_.brand = brand; }
    // Takes this state as it is, without moving to the screen that would normally follow it, and
    // finishes every movement that has started. For going straight to one screen.
    void settle(const MenuState& menu, const HudState& hud) {
        in_match_ = hud.in_match, in_lobby_ = menu.in_lobby, stage_ = hud.stage, results_ = up(hud);
        age_ = dialog_age_ = 10, leaving_ = screen_, closing_ = Dialog::kNone, pay_ = false, rise_age_ = -1, signs_ = {};
    }
    void hold_scores(bool on) { scores_ = on; }

    // --- What the menus draw live ---
    std::vector<HunterKind> hunter_kinds;         // In the order to show them. Fill this in once, at the start.
    int hunter_pictures = 0;                      // How many of them kHunterFaces and kHunterGloves show. Any after that use the same again.
    // What to draw in kHunterOnShow: a Hunter with their weapon, or a weapon alone or in the player's hands. Nothing
    // while both are -1.
    struct OnShow {
        int hunter = -1, weapon = -1;
        SkinChoice finish = {};
        bool in_hands = false;                    // As the player sees it in a match. The next three are for that.
        std::string arms = {};                    // The id of the Hunter whose they are.
        SkinChoice gloves = {};
        int looks = 0;                            // One more each time that the player wants to look it over. A Hunter greets then.
        bool shows = false;                       // The last time with the show inspection.
        float turned = 0, tilted = 0;             // Degrees, from how they are at first.
        float light = 0;                          // Degrees that the light has gone round a weapon.
        float near = 0;                           // 0 for all of it, up to 1 for a Hunter's face and chest or the middle of a weapon.
        Rect screen = {};                         // All that the picture has to fill, in points of the menu block.
        Rect room = {};                           // Where a weapon has to fit before it is turned, or the window that the hands are in.
        bool anything() const { return hunter >= 0 || weapon >= 0; }
    };
    OnShow on_show() const;
    int weapon_copies = 1;                        // The Loadout lists each weapon this often. More than once only to see how it holds many.
    int map_copies = 1;                           // The same for the maps in Play.
    float hunter_shown = 0;                       // How far that picture has faded in, from 0 to 1, or -1 when it cannot be drawn.
    bool still_pictures = true;                   // Of a weapon, until the live one is there. Off only to see what is drawn live.
    bool hunter_waits = false;                    // What on_show() asks for is not there yet.

private:
    // --- Getting around ---
    void go(Screen screen);                       // Remembers where it came from.
    void back();
    void ask(Request::What what, int value = 0, std::string text = {});
    void open(Dialog dialog);
    void draw(Screen screen);
    void backdrop(Screen screen, float weight);
    Rect settings_window() const;                 // Where the open page of Settings shows the world. Empty when it does not.
    static bool up(const HudState& hud) { return hud.stage == Stage::kMatchOver && !hud.replay.on && hud.results_age >= 0; }
    Rect whole() const;                           // The full screen, in points of the menu block.

    // --- arrival.cpp ---
    void advance_arrival(float seconds);
    bool hurry_arrival(const InputEvent& e);      // True when the event was only for this.
    float menu_arrived() const;                   // From 0 to 1.
    void arriving_logo();

    // --- menus.cpp ---
    bool header(std::string_view title);          // True when Back was pressed.
    void main_menu();
    void party();
    bool menu_row(std::string_view icon, std::string_view label, float y);
    void finding();
    // --- map_picker.cpp ---
    void play();
    void open_maps();
    void map_place();                             // The map that is pointed at, over the whole screen.
    void pick_map(int map);
    std::string words_about_kind() const;         // Official or for fun, and with whom.
    void lobby();
    void lobby_team(Rect r, bool hunters);
    void pause();

    // --- loadout.cpp ---
    void open_loadout(const LoadoutPlace& at);
    void to_bench(int slot);
    void to_category(WeaponCategory category);    // kNone is for the gloves.
    void loadout();
    void loadout_chips();
    void loadout_categories();
    int top_tabs(std::string_view ids, const std::vector<std::string_view>& names, int now);
    void loadout_hints(float shown);
    struct Scrolled {
        WidgetId focus = 0;                       // The last thing it scrolled to with the keys.
        float now = 0, to = 0;                    // How far, in points, and how far it will be.
        bool open = false;                        // It has scrolled to what the player has.
    };
    struct Tile {
        WidgetId id;
        Cutout look;
        std::string name;
        bool on;                                  // The player has it.
        NameColour paint = NameColour::kPlain;    // Of its name.
    };
    std::vector<Rect> scrolled_rows(Scrolled& at, WidgetId bar, const std::vector<WidgetId>& ids, int on, Rect window, int across, float2 size, float gap);
    int loadout_tiles(const std::vector<Tile>& all, Rect window, int across, float2 size, float gap, Rect picture, float text, const std::function<void(int, Rect, bool)>& fill = {});
    void loadout_weapons();
    // --- prop_bench.cpp ---
    void prop_bench();
    void gift_picture(const PropGift& gift, Rect r);  // As small as on a tile.
    void try_out(const PropGift& gift);           // Shows on the barrel what it does.
    void trial(float2 middle, float size);
    std::string words_about_gift(const PropGift& gift) const;
    void loadout_name(std::string_view name, std::string_view rest, NameColour paint);
    void weapon_bench();
    void glove_bench();
    void weapon_up_close(int weapon, int finish, float wear);
    void gloves_up_close(int pair);
    // A place in glove_table(), or -1 for what the chosen Hunter brought along.
    struct Pair {
        std::string name, cut, sort, about;
        Cutout look;                                // On their own.
        PictureId in_hand;                        // Around a weapon. There may be none.
    };
    Pair gloves(int pair) const;
    void showcase(const Cutout& look, Rect room, float shade_y, float shade_width);
    void live_weapon(int weapon, int finish, float wear, Rect room, float shade_y, float shade_width, float note_y);
    void held_weapon(int weapon, int finish, float wear, Rect window);
    void still_painting(float2 middle);
    void look_over(int weapon);
    void move_light();
    void turn_weapon(Rect room);                  // Dragging in this room does.
    std::string words_about_weapon(int weapon) const;
    std::string words_for_loadout() const;
    std::string words_about_gloves(int pair) const;

    // --- rewards.cpp ---
    void level_picture(int level, Rect r, float opacity = 1);
    void xp_bar(Rect r, float part, float line, Colour behind);
    void rarity_glow(Rarity r, float2 at, float strength);
    void glow(Colour light, float2 at, float2 size);  // Behind something that shines.
    void rarity_marks(Rarity r, float x, float y, Align align, bool scene = false);
    void tick(float2 at);                         // Yellow, at the corner of something that is chosen or done.
    void hunter_face(int hunter, Rect r, float radius);  // -1 for one that nobody knows yet.
    bool barrel_button(Rect r, bool main = true);
    void level_card();                            // In the main menu.
    struct PayLine {
        std::string words;
        int xp;
    };
    struct PayCard {
        const char *icon, *title;
        std::vector<PayLine> lines = {};
        int sum = 0;
    };
    std::array<PayCard, 3> pay_cards() const;
    void match_pay(const HudState& hud);
    void after_match(const HudState& hud, bool aside);
    void rewards();
    void to_rewards(RewardsPage page);
    void level_page();
    void level_track();
    // --- barrels.cpp ---
    void open_box();
    void take_surprise();
    std::vector<std::string> carried() const;     // The ids of the three weapons.
    void take_barrel(int barrel);
    void make_ready();
    void wait_for_barrel();
    void next_box();
    void barrel();
    void choose_barrel();
    bool show_inside(int barrel);                 // True while the keys are at one of the things.
    std::vector<Item> inside(int barrel) const;
    void offered();
    bool closed_barrel(WidgetId id, Rect r, float later, const Cutout& look);
    void pop_barrel(int which);
    void keep_prize(int which);
    void kept_prize(const Item& item);
    void new_hunter();
    void inspect(const Item& item, WidgetId from);  // Something that is in a barrel, large, before any is opened.
    void inspected();
    bool hunter_out() const;                      // One stands there, because they came out of a barrel or are looked at.
    int hunter_with(std::string_view id) const;   // A place in `hunter_kinds`, or -1.
    std::string title_of(const Item& item) const;  // "MP5 | Emerald", "Hunter | The Lookout".
    void item_picture(const Item& item, Rect room, float shelf);
    std::string words_for_barrel() const;
    void put_on(int weapon, int look, float wear);  // A skin, and the weapon with it. Below 0 they are gloves.
    void wear(const Item& item);
    void flying_pieces(float2 from, float age, int which);
    std::string words_about(const Item& item) const;
    std::string words_for_pay() const;            // In read_aloud.cpp, like the next one.
    std::string words_for_rewards() const;

    // --- inventory.cpp ---
    bool enters_code() const { return dialog_ == Dialog::kFriends && joining_ && !in_lobby_; }
    bool searching() const { return things_.typing && screen_ == Screen::kInventory && dialog_ == Dialog::kNone; }
    void open_inventory();
    void sort_things();
    bool has_on(const Belonging& b) const;
    bool types_in_search(const InputEvent& e);
    void type_search(std::string_view text);
    void stop_typing(bool to_tiles);
    void search_field();
    void inventory();
    void inventory_filters();
    void empty_inventory();
    void thing_tile(const Belonging& b, Rect r, bool on);
    void look_at_thing(int thing);                // A place in things_.all.
    void thing_up_close(const Belonging& b);
    std::string words_about_thing(const Belonging& b) const;
    std::string words_for_inventory() const;
    void painted_words(std::string_view name, std::string_view rest, float x, float y, float room, const TextStyle& style, NameColour paint, Align align = Align::kLeft);

    // --- level_up.cpp ---
    static constexpr float kPayCounting = 1.3f;   // Seconds that the XP take to run into the bar, for each level that they reach.
    void changing_badge(const Cutout& old, const Cutout& next, float2 at, float size, float age, float seat);
    void rise(Rect home);
    void watch_weapon_levels(const HudState& hud);
    void weapon_sign(float y);

    // --- badges.cpp ---
    void badge_picture(const Cutout& badge, Rect r, float opacity = 1);
    void name_card(Rect r);
    void badge_wall();
    void mastery_page();
    void pointed_words(std::string_view words);
    struct News {                                 // What a match brought, on a card.
        std::string name, what;
        Cutout badge;
        bool hunter = false;                      // Their face rather than a badge.
        int who = -1;
        std::optional<PropGift> gift = {};        // Or that.
        int poster = -1;                          // Or the portrait of this kind of poster.
    };
    std::vector<News> news_of_match() const;
    void news_cards(float y);
    bool year_button(Rect r);
    int year() const { return badge_year(menu_.today); }
    int next_time() const;                        // Which one it would be this year.
    Cutout next_year_badge() const { return year_badge(year(), next_time()); }
    void year_screen();
    std::string words_for_mastery(std::string_view what) const;
    std::string words_about_badge(Badge b) const;
    std::string words_about_year() const;         // On its own screen, before they take it.

    // --- posters.cpp ---
    void open_posters();
    void wanted_page();
    void poster(const Poster& one, int which, float2 at);
    void poster_piece(int kind, Rect r);
    std::string words_about_poster(const Poster& one) const;

    // --- hunter_picker.cpp ---
    std::vector<int> hunters_to_choose() const;   // Places in `hunter_kinds`.
    void open_picker();
    void look_at(int hunter);
    void hunter_picker();
    void hunter_list();
    void hunter_card(int hunter, Rect r, const Press& press, float picture);
    void hunter_details(const HunterKind& h);
    void turn_hunter(Rect room);                  // Dragging in this room does.
    void hunter_place();                          // Everything behind the panels, with the Hunter.

    // --- dialogs.cpp ---
    void draw_dialog();
    bool friends();                               // These return true when the player is done with them.
    bool problem();
    void code_boxes(Rect r, std::string_view letters, bool typing);
    void short_code_boxes(Rect r, std::string_view letters, bool typing);
    bool short_so_far() const { return menu_.online && code_.size() <= kShortCodeLetters; }
    bool whole_code() const { return code_.size() == kCodeLetters || (menu_.online && code_.size() == kShortCodeLetters); }
    static std::string code_with_dashes(std::string_view letters);

    // --- account_page.cpp ---
    void order(std::string what);
    void wish(AccountWish what, std::string text = {});
    bool may_enter();
    void follow_account();
    bool typing_name() const;
    void type(std::string_view text);
    void untype();
    void official_mark(float x, float y);
    bool pays() const { return !menu_.account.ours() || menu_.official; }  // This match does.
    std::string words_about_online() const;
    void online_sign();
    void text_line(Rect r, std::string_view text, std::string_view empty, float size);
    Rect account_panel(std::string_view title, float width, float height, bool& close, bool closes = true);
    bool account_button(Rect panel, std::string_view label, bool enabled);
    bool account_question(std::string_view title, std::string_view words, std::string_view does, std::string_view other, bool& pressed, bool& pressed_other);
    bool hello();                                 // Like friends(), these return true when the player is done with them.
    bool account_code();
    bool servers_away();
    bool turned_away();
    void changed_copy();
    bool delete_account();
    bool avoided_players();
    bool somebody();
    void play_for_fun();
    void account_screen();
    void account_page();
    void matches_page();
    std::string words_for_account() const;

    // --- settings_screen.cpp ---
    void settings_screen();
    void graphics_page();
    void controls_page();
    void crosshair_page();
    void sound_page();
    void accessibility_page();
    void credits_page();                          // In credits_page.cpp.
    void licence(const Credit& c, Rect r, bool turn_page);
    void row(float x, float y, float width, std::string_view label, std::string_view note, bool line = true, float height = 78, float beside = 0);  // `beside` is what the words leave free on the right.
    void toggle_row(float x, float y, float width, std::string_view label, std::string_view note, bool& value, bool line = true);
    void slider_row(float x, float y, float width, std::string_view label, std::string_view note, float& value, float low, float high, float step, float track, const char* format, float shown = 1,
                    bool line = true, float height = 78);
    int choice_row(float x, float y, float width, std::string_view label, std::string_view note, const std::vector<std::string_view>& options, int value, bool line = true, float text = 15,
                   float height = 78);
    void list_button(WidgetId id, Rect r, std::string_view label, const std::vector<std::string>& options, int& value);
    void key_row(float y, std::string_view label, std::initializer_list<Action> actions, std::string_view keyboard = {}, std::string_view pad = {}, bool line = true);

    // --- hud.cpp ---
    void match(const HudState& hud);
    void breath_line(const Rect& panel, const HudBreath& breath);
    void key_strip(float y, const std::vector<Hint>& keys);
    void mode_mark(const Rect& r, bool full_auto);
    void weapon_name(const HudWeapon& held, float y);
    void prompt(Action action, const char* words);
    void clock(const HudState& hud);
    void feed(const HudState& hud);
    void team_list(const HudState& hud, bool above_health = false);
    void hunter_waiting(const HudState& hud);
    void hunter_hud(const HudState& hud);
    void prop_choosing(const HudState& hud);
    void prop_hud(const HudState& hud);
    void prop_popped(const HudState& hud);
    void aiming(const HudHunter& h, bool frenzy);
    void blinding(const HudHunter& h);
    void aim_point(float2 centre, bool open, float spread_points, bool frenzy);
    void hit_mark(float2 centre, const HudHitMark& mark);
    void sound_marks(const HudState& hud, float2 centre);
    void sound_mark(float2 centre, float direction, float nearness, float opacity, HudSound::What what, float radius);
    void frenzy_banner(const HudState& hud);
    bool hunters_wait() const;
    std::string player_name(const HudState& hud, const std::string& name, bool& you) const;
    float chip(float x, float y, std::string_view text, std::string_view icon, Colour fill, Colour label, Align align = Align::kCentre, float height = 46);

    // --- replay.cpp ---
    void replay(const HudState& hud);

    // --- results.cpp ---
    void scores(const HudState& hud);
    void round_over(const HudState& hud);
    void match_over(const HudState& hud);
    void score_table(Rect r, const HudState& hud, Team team, bool whole_match, Colour fill, std::string_view title);
    struct Honour {
        const char* what;
        const HudPlayer* player = nullptr;        // Nobody, if nobody did it.
        std::string did;
    };
    static std::array<Honour, 3> honours(const HudState& hud);  // Three small ones, for either team.
    void win_boxes(float x, float y, int wins, int needed, bool from_right);

    const theme::TeamColours& team_colours(bool hunters) const { return theme::kTeamColours[settings.team_colours == 2 ? 2 : settings.team_colours == 1 ? 1 : 0][hunters ? 0 : 1]; }

    // --- read_aloud.cpp ---
    struct Place {                                // What is open. Whenever this changes, the player hears where they are.
        Screen screen = Screen::kCount;
        Dialog dialog = Dialog::kNone;
        int part[4] = {};                         // Such as the round and the stage in a match.
        bool operator==(const Place&) const = default;
    };
    void speak(std::string words, bool at_once = false);
    void read_aloud();
    std::string words_for_replay(const HudState& hud) const;
    void read_place(const Place& before);         // Whatever is open now, from its title on.
    std::string words_for_place() const;
    std::string words_for_lobby() const;
    std::string words_for_stage(const HudState& hud) const;
    void read_menu_news();
    void read_match_news(const HudState& hud);
    void read_scores(const HudState& hud, bool whole_match);

    // --- Groups that keep their place on any screen shape ---
    // Points inside are measured on the 1440 x 900 reference. `side` says which part of the real screen
    // stands still: -1 left or top, 0 the middle, 1 right or bottom.
    void anchor(int side_x, int side_y, float needs_width = 0);
    float scale_for(float needs_width) const;     // How much larger text makes a group that needs that much room.
    void release() { ui_.paint.pop(); }

    Ui ui_;
    std::vector<Request> requests_;
    Screen screen_ = Screen::kMain, leaving_ = Screen::kMain;
    std::vector<Screen> trail_;
    std::function<void()> then_;                  // How this screen is left, once it is drawn whole. What it draws after leaving would be missing for a frame.
    float age_ = 10, leaving_age_ = 10;           // Seconds since this screen came in and the last one went.
    float2 pixels_ = {1440, 900};
    float arrival_ = 100;                         // Seconds since the film opened onto the game.
    bool in_match_ = false, in_lobby_ = false;
    Stage stage_ = Stage::kWaiting;
    bool results_ = false;                        // The match is over and its results are up.
    MenuState menu_;
    const HudState* hud_ = nullptr;

    Dialog dialog_ = Dialog::kNone, closing_ = Dialog::kNone;
    float dialog_age_ = 10, closing_age_ = 10;
    bool joining_ = false;                        // The page for entering a code is open.
    std::string code_;                            // Entered so far, without dashes.
    float copied_age_ = 100;
    bool copied_link_ = false;                    // Rather than the code.
    std::string problem_, problem_title_;

    // The account.
    bool official_ = true;                        // What the player wants to play next. Without servers of ours it means nothing.
    std::string typed_;                           // A name, or a code without spaces.
    bool has_code_ = false;                       // Rather than a name, for somebody new.
    bool greeted_ = false;                        // Once is enough, until they want something that takes an account.
    std::optional<Request> after_hello_;          // And this is what they wanted.
    AccountWish wished_ = AccountWish::kForgetCodes;
    float asked_age_ = 100;                       // Seconds since.
    std::string sent_name_;                       // The name before they changed it.
    int who_ = -1;                                // Somebody in this match.
    std::string who_name_;
    bool reporting_ = false;
    bool left_changed_ = false;
    int reason_ = 0;
    int account_page_ = 0, avoided_page_ = 0;

    // What each menu remembers.
    bool friends_only_ = false;
    struct MapsOnShow {
        int now = 0, was = 0, next = 0;           // The map that fills the screen, the one it covers, and the one that comes after it.
        float age = 100;                          // Seconds since it began to show.
        uint32_t kept = 0;                        // What was picked before "Any map".
        Scrolled scrolled;
    } maps_;
    Scrolled history_;                            // The matches of an account.
    int slot_ = 0;
    struct Carry {                                // The rest of the Loadout.
        WeaponCategory category = WeaponCategory::kNone;  // Its weapons are on show, as tiles.
        bool close = false;                       // Nothing but the thing itself is.
        Scrolled scrolled;                        // Its tiles.
    } carry_;
    PropPart prop_part_ = PropPart::kSmoke;       // The one on show.
    struct Trial {
        PropGift what;
        float age = 100;                          // Seconds since it began.
        int times = 0;
    } trial_;
    struct Things {                               // The inventory.
        std::vector<Belonging> all;
        std::vector<int> shown;                   // Places in it.
        Wanted wanted, made_for;                  // What the player asks for, and what `shown` was made for.
        bool made = false, typing = false;
        int look = -1;                            // The one that is large.
        std::array<int, 4> has = {-1, -1, -1, -1};  // How much they had when `all` was made.
    } things_;
    struct Named {                                // The weapon in the hands of a Hunter, whose name shows for a moment.
        int weapon = -1;
        std::string finish;
        double since = -100;
    } named_;
    struct Hop {
        uint32_t shows = 0;
        float age = 1;                            // Seconds since it began to show that.
    };
    bool pay_ = false;                            // After a match: what it paid, instead of the scores.
    float pay_age_ = 0;                           // Of the counting in this level.
    float rise_age_ = -1;                         // Of that. Below 0 when there is none.
    int pay_level_ = 0;                           // The one the bar has come to.
    int pay_step_ = -1;                           // How many notes of the counting were heard. -1 before it has begun.
    struct Sign {                                 // A weapon has reached a level, or hiding has.
        std::string skill;
        int from, to;
    };
    struct Signs {
        std::vector<Sign> next;                   // The first is on show, when `age` is not below 0.
        float age = -1, rest = 0;                 // Seconds on show, and until it may come.
        int round = -1;
        std::unordered_map<std::string, int> before;  // XP of each weapon when the round began.
        std::unordered_map<std::string, int> told;    // Levels the player knows about.
    } signs_;
    RewardsPage rewards_page_ = RewardsPage::kLevel;
    struct Track {                                // The row of levels.
        bool open = false;
        int look = 1;                             // The level the keys are at.
        float at = 0, to = 0;                     // How far it is scrolled, in points, and will be.
    } track_;
    struct Wall {                                 // Of wanted posters.
        float age = 0;                            // Seconds since it opened.
        std::vector<int> fresh;                   // Kinds of those that get their stamp now.
    } wall_;
    struct Box {                                  // An opened barrel, and the three smaller ones in it.
        int barrel = -1;                          // A place in barrel_kinds(). -1 for the skin of a weapon level.
        std::string surprise{};                   // The weapon that this one is for.
        std::array<float, 3> age = {-1, -1, -1};  // Seconds since each was popped.
        float all = -1;                           // Since the last of them, while they pop by themselves.
        float clock = 0, kept_age = 0;
        std::optional<Item> kept{};
        int comes = -1;                           // A Hunter is among the three: a place in `hunter_kinds`.
        float asked = -1;                         // Seconds since our servers were asked what is in it, or below 0.
        WidgetId focus = 0;                       // While they pick a barrel.
        std::optional<Item> looks_at{};           // What is in one, large.
        WidgetId from = 0;                        // Where the keys go back to after that.
    } box_;
    int looked_at_ = -1;                          // The barrel that they looked at last.
    std::unordered_map<WidgetId, Hop> hops_;      // Of the things on the left.
    float last_chance_ = 0, last_chance_to_ = 0;  // How far the row of weapons is scrolled while Hunters wait, and will be.
    int last_chance_held_ = -1;                   // The weapon it last scrolled to.
    bool in_hands_ = false;                       // A closer look shows it in the player's hands.
    int looks_ = 0;                               // How often a weapon was to be looked over there.
    // The weapon that is drawn live, and how the player turned it, in degrees.
    OnShow on_bench_;
    struct Bench {
        float turned = 0, tilted = 0, light = 0;
        float spin = 0, light_spin = 0;           // Degrees in a second.
        float near = 0, near_to = 0;
        float waited = 0;                         // Seconds.
        float looked = 100;                       // Seconds since it was last looked over.
        bool shows = false;                       // That was the show inspection.
    } bench_;
    struct Picker {
        int hunter = 0;                           // The one on show, a place in `hunter_kinds`.
        float turned = 0, spin = 0;               // Degrees, and degrees in a second.
        float near = 0, near_to = 0;
        float list = 0, list_to = 0;              // How far the list is scrolled, in points.
        float waited = 0;                         // Seconds since this one was asked for. Negative before the first frame.
    } picker_;
    SettingsPage page_ = SettingsPage::kGraphics;
    int controls_tab_ = 0;
    struct Reading {
        int credit = 0;
        const void* laid_out = nullptr;           // The credit the lines are of.
        float size = 0, height = 0;               // Of the letters, and of all lines together.
        std::vector<std::pair<float, std::string_view>> lines;  // With the height each stands at.
        float at = 0, to = 0;                     // How far it is scrolled, in points, and will be.
        float list = 0, list_to = 0;              // The same for the list beside it.
    } reading_;
    Action waiting_ = Action::kCount;             // The action whose key is being chosen.
    bool waiting_second_ = false;
    struct OpenList {
        WidgetId id = 0;
        Rect at;
        std::vector<std::string> options;
        int* value = nullptr;
        float opened = 0;
    } list_;
    std::string note_;
    float note_age_ = 100;

    // Reading aloud. Mostly what was said last, to notice what is new.
    struct Aloud {
        bool on = false, started = false;
        Place place;
        float open = 0;                           // Seconds since it opened.
        bool hints = false, page = false;         // Its keys are still to be named, or its other page.
        bool replay = false, headline = false;    // A replay is on. The headline of these results was read before it.
        int party = 0, ready = 0;
        float ready_steady = 0;
        int countdown = -1;                       // Whole seconds.
        Team team = Team::kNone;
        // In a match.
        int form = -1, health = 0, health_said = 0, changes = 0, decoys = 0, flashes = 0, held = 0, seconds = 0;
        float health_steady = 0, scores_open = 0;
        bool locked = false, denied = false, whistle_soon = false, low = false, full_auto = false, inspecting = false, reconnecting = false, scores = false;
        int dazzled = 0;
        std::string watching;
        std::vector<HudFeedRow> feed;
    } aloud_;
    std::vector<SpokenLine> lines_;

    // Match.
    static constexpr double kModeShown = 1.6;  // Seconds that the interface names what the trigger does.
    struct { bool selector = false, full_auto = false; int weapon = -1; double since = -10; } mode_;
    bool scores_ = false, talks_ = false;
    bool borrows_ = false;                        // There is somebody in the table of scores to mute.
    bool covered_ = false;                        // Hunters wait, so nothing on screen may show the map.
    int last_form_ = -1;
    float form_age_ = 10;
    int last_held_ = 0;
};

// Shared by the menus and the match.
std::string clock_text(float seconds);            // 2:41
float scatter(uint32_t a, uint32_t b);            // Always the same for the same two numbers, from 0 to 1.
constexpr Colour kConfetti[] = {rgb(0xffc23c), rgb(0x22a699), rgb(0xef5a2b), rgb(0x4a7fd6), rgb(0xf2b3bd)};
std::string grouped(int n);                       // 12,650

}  // namespace ph
