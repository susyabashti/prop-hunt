// The page of Settings that names everyone whose work is in the game.
#include <algorithm>
#include <cmath>

#include "ui/interface.h"
#include "ui/spoken.h"

namespace ph {

using namespace theme;

void Interface::credits_page() {
    Painter& p = ui_.paint;
    ui_.paper({296, 128, 600, 660});
    std::vector<std::string_view> groups;
    for (const Credit& c : credits)
        if (groups.empty() || groups.back() != c.group) groups.push_back(c.group);
    if (credits.empty()) {
        p.text("The list is missing", 326, 164, body(18));
        return;
    }
    int& now = reading_.credit;
    const int before = now;

    const int group = int(std::find(groups.begin(), groups.end(), credits[size_t(now)].group) - groups.begin());
    int wanted = ui_.choice(Ui::id("credits-group"), 326, 155, 50, groups, group, 16);
    ui_.name(Ui::id("credits-group"), "Group");
    bool stepped = false, turn_page = false;

    // As many as fit are on show, between the groups and the line at the bottom. The others scroll.
    constexpr float kRow = 74, kStep = 86, kRoom = 14, kPeek = 34;  // Room for the lines around a row, and for a bit of the next one.
    const int rows = int(std::count_if(credits.begin(), credits.end(), [&](const Credit& c) { return c.group == groups[size_t(group)]; }));
    const Rect list{300, 210, 592, 518};
    const float all = kStep * float(rows) - (kStep - kRow) + 2 * kRoom, most = max(all - list.h, 0.f);
    const auto showing = [&](int row, float from) {  // As little scrolling as shows this one whole.
        const float top = kStep * float(row);
        return clamp(clamp(from, top + kRow + 2 * kRoom + kPeek - list.h, top - kPeek), 0.f, most);
    };
    Reading& at = reading_;
    at.list_to = clamp(at.list_to, 0.f, most), at.list = clamp(at.list, 0.f, most);
    if (const float wheel = ui_.wheel({296, 128, 600, 660}); wheel != 0) at.list = at.list_to = clamp(at.list - wheel, 0.f, most);

    p.push_clip(list);
    float y = list.y + kRoom - at.list;
    int row = 0, now_row = 0;
    for (int i = 0; i < int(credits.size()); ++i) {
        const Credit& c = credits[size_t(i)];
        if (c.group != groups[size_t(group)]) continue;
        const Rect r{326, y, 540, kRow};
        const Press press = ui_.press(Ui::id("credit", i), r, true, true, true);
        if (press.clicked) ui_.cue(Cue::kPress);
        if (press.clicked || press.focused) turn_page = press.clicked && press.focused, now = i;
        if (press.step) wanted = std::clamp(group + press.step, 0, int(groups.size()) - 1), stepped = wanted != group;
        const bool on = now == i;
        const float move = on ? press.raise * 0.8f : 0;
        if (on) {
            ui_.button_face(r, press, {.radius = 18, .lip = 4});
        } else {
            ui_.focus_ring(r, 18, press.focus);
            p.fill(r, mix(kWell, kChoice, press.hover), 18);
        }
        const TextStyle kind = body(15).at(Align::kRight);
        const float w = p.text(c.in_short, r.right() - 21, y + 27 + move, kind);
        ui_.text_within(c.name, r.x + 21, y + 14 + move, r.w - 58 - w, display(21));
        ui_.text_within(c.use, r.x + 21, y + 39 + move, r.w - 58 - w, body(15, kMute, Font::kBody));
        if (ui_.wants_words(Ui::id("credit", i))) {
            std::string more = c.use + ". By " + c.by;
            add_words(more, c.licence);
            ui_.name(Ui::id("credit", i), c.name, more);
        }
        if (now == i) now_row = row;
        y += kStep, ++row;
    }
    p.pop();
    if (most > 0) {
        // The last bit fades out while there is more below.
        const float more = saturate((most - at.list) / 40);
        p.box({list.x, list.bottom() - 40, list.w - 20, 40}, {.fill = kPaper.with(0), .fill_low = kPaper.with(more), .smooth = true});
        const Rect bar{878, list.y + kRoom, 8, list.h - 2 * kRoom};
        const float length = max(bar.h * list.h / all, 28.f), room = bar.h - length;
        const WidgetId id = Ui::id("credits-bar");
        const float pulled = ui_.drag(id, {bar.x - 8, bar.y, 26, bar.h}).y;
        if (ui_.dragging(id)) at.list = at.list_to = clamp(at.list + pulled * most / room, 0.f, most);
        p.fill(bar, kWell, 4);
        p.box({bar.x, bar.y + room * at.list / most, bar.w, length}, {.fill = kMute, .radius = 4, .smooth = true});
    }
    if (now != before) at.list_to = showing(now_row, at.list_to);
    at.list = ui_.calm ? at.list_to : at.list + (at.list_to - at.list) * (1 - ph::exp(-16 * ui_.seconds()));
    ui_.rule(326, 730, 540);
    p.text("A Fistful of Props", 326, 749, body(15));
    p.text("Version " PH_VERSION, 866, 749, body(15, kMute).at(Align::kRight));

    if (now != before) reading_.at = reading_.to = 0;
    licence(credits[size_t(now)], {920, 128, 480, 660}, turn_page);
    ui_.hints(40, 842, {{"↑ ↓", "↑ ↓", "Move"}, {"← →", "← →", "Next group"}, {ui_.focus() == Ui::id("credit", now) ? "Return" : "Scroll", "Right stick", "Read on"}, {"Q E", "L1 R1", "Switch page"}, {"Esc", "pad-circle", "Go back"}});

    if (wanted == group) return;
    reading_.list = reading_.list_to = 0;
    now = int(std::find_if(credits.begin(), credits.end(), [&](const Credit& c) { return c.group == groups[size_t(wanted)]; }) - credits.begin());
    reading_.at = reading_.to = 0;
    if (stepped) ui_.cue(Cue::kTab), ui_.set_focus(Ui::id("credit", now));
}

void Interface::licence(const Credit& c, Rect r, bool turn_page) {
    Painter& p = ui_.paint;
    Reading& t = reading_;
    ui_.paper(r);
    const float x = r.x + 28, wide = r.w - 56;
    ui_.text_within(c.name, x, r.y + 23, wide, display(30));
    float y = r.y + 63 + p.paragraph(c.by, x, r.y + 63, wide, 22, body(16));  // All of the names, on as many lines as it takes.
    p.text(c.licence, x, y + 3, body(15, kMute));
    std::string_view address = c.url;
    if (address.starts_with("https://")) address.remove_prefix(8);
    if (address.ends_with("/")) address.remove_suffix(1);
    ui_.text_within(address, x, y + 27, wide, body(15, kMute, Font::kBody));
    y += 63;
    const Rect page{x, y, 412, r.bottom() - y};
    ui_.rule(x, page.y - 2, r.w - 38);

    // A licence can be long, so its lines are only broken again when something changed.
    const TextStyle letters = body(15, kInk, Font::kBody);
    const float step = 22.5f, size = p.text_size(15);
    if (t.laid_out != &c || t.size != size) {
        t.laid_out = &c, t.size = size, t.lines.clear();
        float down = 16;
        for (const std::string& paragraph : c.text) {
            for (std::string_view line : p.lines(paragraph, page.w, letters)) t.lines.push_back({down, line}), down += step;
            down += 12;
        }
        t.height = down - 12 + 40;
    }

    const float most = max(t.height - page.h, 0.f);
    const Rect bar{r.right() - 18, page.y + 14, 8, page.h - 28};
    const float turned = ui_.wheel(r), was = t.to;
    t.to -= turned;
    // Dragging the bar covers all of the text. The stick moves the text itself.
    const float moved = ui_.drag(Ui::id("licence-bar"), {bar.x - 8, page.y, 26, page.h}).y;
    t.to += moved * (ui_.device() == Device::kController ? 1 : t.height / page.h);
    if (turn_page) t.to = t.to >= most - 1 ? 0 : t.to + page.h - 3 * step;  // From the top again after the last one.
    t.to = clamp(t.to, 0.f, most);
    if (turn_page) {  // The first press also reads it aloud, from the top. The next one ends that.
        speak("", true);
        if (was == 0)
            for (const std::string& paragraph : c.text) speak(paragraph);
    }
    if (ui_.calm || turned != 0 || moved != 0) t.at = t.to;
    else t.at += (t.to - t.at) * (1 - ph::exp(-18 * ui_.seconds()));

    p.push_clip({page.x, page.y, page.w + 8, page.h});
    for (const auto& [down, line] : t.lines) {
        const float at = page.y + down - t.at;
        if (at > page.y - step && at < page.bottom()) p.text(line, page.x, at, letters);
    }
    p.pop();
    if (most <= 0) return;
    p.box({page.x, page.bottom() - 44, page.w + 8, 44}, {.fill = kPaper.with(0), .fill_low = kPaper, .smooth = true});
    p.fill(bar, kWell, 4);
    const float length = max(bar.h * page.h / t.height, 28.f);
    p.box({bar.x, bar.y + (bar.h - length) * t.at / most, bar.w, length}, {.fill = kMute, .radius = 4, .smooth = true});
}

}  // namespace ph
