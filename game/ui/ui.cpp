#include "ui/ui.h"

#include <algorithm>
#include <limits>

#include "ui/spoken.h"

namespace ph {

using namespace theme;

float ease_out(float t) {
    const float u = 1 - saturate(t);
    return 1 - u * u * u;
}
float spring_out(float t) {
    const float u = saturate(t) - 1;
    return 1 + 2.70158f * u * u * u + 1.70158f * u * u;
}

WidgetId Ui::id(std::string_view name, int index) {
    uint32_t h = 2166136261u;
    for (char c : name) h = (h ^ uint8_t(c)) * 16777619u;
    h = (h ^ uint32_t(index)) * 16777619u;
    return h ? h : 1;
}

// --- Input ---

int Ui::top_layer() const {
    int top = 0;
    for (const Stop& s : stops_) top = std::max(top, s.layer);
    return top;
}

const Ui::Stop* Ui::under(float2 p) const {
    const int top = top_layer();
    for (size_t i = stops_.size(); i-- > 0;) {  // The last one drawn is on top.
        const Stop& s = stops_[i];
        if (s.layer == top && p.x >= max(s.lo.x, s.clip.x) && p.y >= max(s.lo.y, s.clip.y) && p.x < min(s.hi.x, s.clip.z) && p.y < min(s.hi.y, s.clip.w)) return &s;
    }
    return nullptr;
}

void Ui::activate(WidgetId w) {
    clicked_.push_back(w);
    tapped_[w] = now_;
}

void Ui::move_focus(int dx, int dy) {
    show_focus_ = by_hand_ = true;
    const Stop* from = nullptr;
    const int top = top_layer();
    for (const Stop& s : stops_)
        if (s.id == focus_ && s.stop && s.layer == top) from = &s;
    if (!from) {
        for (const Stop& s : stops_)
            if (s.stop && s.layer == top && (s.id == first_ || !from)) from = &s;
        focus_ = from ? from->id : 0;
        if (from) cue(Cue::kHover);
        return;
    }
    if (dx && from->steps) {
        stepped_.push_back({focus_, dx});
        return;
    }
    const Stop* best = nullptr;
    float least = std::numeric_limits<float>::max();
    for (const Stop& s : stops_) {
        if (!s.stop || s.layer != top || s.id == focus_) continue;
        const auto same = [](float4 a, float4 b) { return a.x == b.x && a.y == b.y && a.z == b.z && a.w == b.w; };
        if (!same(s.clip, from->clip)) {
            if (s.hi.x <= s.clip.x || s.lo.x >= s.clip.z || s.hi.y <= s.clip.y || s.lo.y >= s.clip.w) continue;  // Scrolled out of sight in a list.
            if (dy && (s.hi.x <= from->clip.x || s.lo.x >= from->clip.z)) continue;                            // Beside this list, so not above or below it.
        }
        // How far ahead it is, and how far off to the side. Being off to the side counts more.
        const float ahead = dx > 0 ? s.lo.x - from->hi.x : dx < 0 ? from->lo.x - s.hi.x : dy > 0 ? s.lo.y - from->hi.y : from->lo.y - s.hi.y;
        const float size = dx ? from->hi.x - from->lo.x : from->hi.y - from->lo.y;
        if (ahead < -size * 0.5f) continue;
        const float gap = dx ? max(max(s.lo.y - from->hi.y, from->lo.y - s.hi.y), 0.f) : max(max(s.lo.x - from->hi.x, from->lo.x - s.hi.x), 0.f);
        const float skew = dx ? std::fabs(s.lo.y + s.hi.y - from->lo.y - from->hi.y) : std::fabs(s.lo.x + s.hi.x - from->lo.x - from->hi.x);
        const float score = max(ahead, 0.f) + gap * 3 + skew * 0.15f;
        if (score < least) least = score, best = &s;
    }
    if (!best) return;
    focus_ = best->id;
    cue(Cue::kHover);
    sideways_ = dx != 0;
}

void Ui::step_focus(int by) {
    std::vector<WidgetId> all;
    const int top = top_layer();
    for (const Stop& s : stops_)
        if (s.stop && s.layer == top) all.push_back(s.id);
    if (all.empty()) return;
    auto at = std::find(all.begin(), all.end(), focus_);
    const int n = int(all.size());
    int i = at == all.end() ? (by > 0 ? -1 : n) : int(at - all.begin());
    focus_ = all[size_t(((i + by) % n + n) % n)];
    cue(Cue::kHover);
    show_focus_ = by_hand_ = true;
}

void Ui::handle(const InputEvent& e) {
    switch (e.what) {
        case InputEvent::What::kPointer:
            if (length(e.at - pointer_) < 0.5f) break;  // Appearing under a resting pointer is not moving it.
            if (pointer_down_ && dragging_) dragged_ = dragged_ + (e.at - pointer_);
            pointer_ = e.at;
            pointer_moved_ = by_hand_ = true;
            device_ = Device::kKeyboard;
            if (!pointer_down_) show_focus_ = false;
            break;
        case InputEvent::What::kScroll: wheel_ = wheel_ + e.by; break;
        case InputEvent::What::kSticks:
            stick_ = e.at;
            right_stick_ = length(e.by) > 0.12f ? e.by : float2();
            if (length(e.at) > 0.3f || length(e.by) > 0.3f) device_ = Device::kController;
            break;
        case InputEvent::What::kLoseFocus:
            pointer_down_ = shift_ = false;
            held_ = dragging_ = 0;
            down_.clear();
            break;
        case InputEvent::What::kLook: break;
        case InputEvent::What::kPress:
            device_ = is_pad(e.key) ? Device::kController : Device::kKeyboard;
            by_hand_ = true;
            if (!e.repeat) keys_.push_back(e.key), std::erase(down_, e.key), down_.push_back(e.key);
            switch (e.key) {
                case Key::kMouseLeft:
                    pointer_down_ = true;
                    drag_from_ = pointer_;
                    if (const Stop* s = under(pointer_)) held_ = s->id;
                    if (held_) focus_ = held_;
                    break;
                case Key::kUp: case Key::kPadUp: move_focus(0, -1); break;
                case Key::kDown: case Key::kPadDown: move_focus(0, 1); break;
                case Key::kLeft: case Key::kPadWest:
                    if (!rows_only) move_focus(-1, 0);
                    break;
                case Key::kRight: case Key::kPadEast:
                    if (!rows_only) move_focus(1, 0);
                    break;
                case Key::kPadTop:
                    if (main_) activate(main_);
                    break;
                case Key::kReturn: case Key::kSpace: case Key::kPadBottom:
                    if (e.repeat || (rows_only && e.key == Key::kSpace)) break;
                    if (e.key == Key::kReturn && main_ && top_layer() == 0) {
                        activate(main_);
                        break;
                    }
                    show_focus_ = true;
                    if (!focus_) focus_ = first_;
                    activate(focus_);
                    break;
                case Key::kTab:
                    if (!rows_only) step_focus(shift_ ? -1 : 1);
                    break;
                case Key::kShift: shift_ = true; break;
                default: break;
            }
            break;
        case InputEvent::What::kRelease:
            std::erase(down_, e.key);
            if (e.key == Key::kShift) shift_ = false;
            if (e.key == Key::kMouseLeft) {
                const Stop* s = under(pointer_);
                if (held_ && s && s->id == held_) clicked_.push_back(held_);
                pointer_down_ = false;
                held_ = dragging_ = 0;
            }
            break;
    }
}

void Ui::focus_first(WidgetId w) {
    if (asleep) return;  // A screen that is leaving must not take the focus from the one coming in.
    first_ = w;
    if (!focus_ && show_focus_) focus_ = w;
}

bool Ui::pressed(Key k) const { return !asleep && std::find(keys_.begin(), keys_.end(), k) != keys_.end(); }
bool Ui::held(Key k) const { return !asleep && std::find(down_.begin(), down_.end(), k) != down_.end(); }
std::vector<Key> Ui::take_presses() {
    std::vector<Key> k = keys_;
    keys_.clear();
    clicked_.clear();
    stepped_.clear();
    return k;
}

bool Ui::pointer_in(Rect r) const { return !asleep && r.contains(paint.to_points(pointer_)); }

float2 Ui::drag(WidgetId w, Rect r) {
    if (asleep) return {};
    if (pointer_down_ && !held_ && !dragging_ && r.contains(paint.to_points(drag_from_))) dragging_ = w;
    if (!show_focus_ && !held_ && layer_ == top_layer() && r.contains(paint.to_points(pointer_))) area_ = w;
    float2 d = right_stick_ * float2(600.f, -600.f) * seconds_;
    if (dragging_ == w) d = d + dragged_ / paint.scale(), dragged_ = {};
    return d;
}

float Ui::wheel(Rect r, bool sideways) {
    if (!pointer_in(r)) return 0;
    const float2 w = std::exchange(wheel_, {});
    return sideways && std::fabs(w.x) > std::fabs(w.y) ? w.x : w.y;
}

void Ui::begin(float seconds, float2 pixels) {
    seconds_ = seconds;
    now_ += seconds;
    layer_ = 0;
    paint.begin(pixels.x, pixels.y);
    building_.clear();
    // Holding the left stick over moves the focus again and again, slowly at first.
    const float push = rows_only ? 0 : max(std::fabs(stick_.x), std::fabs(stick_.y));
    if (push < 0.5f) {
        stick_wait_ = 0;
    } else {
        const bool first = stick_wait_ == 0;
        stick_wait_ -= seconds;
        if (first || stick_wait_ <= 0) {
            if (std::fabs(stick_.x) > std::fabs(stick_.y)) move_focus(stick_.x > 0 ? 1 : -1, 0);
            else move_focus(0, stick_.y > 0 ? -1 : 1);
            stick_wait_ = first ? 0.38f : 0.13f;
        }
    }
}

void Ui::end() {
    // A button that appears below a resting pointer makes no sound.
    if (over_ && over_ != was_over_ && pointer_moved_) cue(Cue::kHover);
    was_over_ = std::exchange(over_, 0);
    pointer_moved_ = false;
    const WidgetId area = std::exchange(area_, 0), pointed = was_over_ ? was_over_ : area;
    // Words are ready once the keys or the pointer have come to rest.
    if (words_of_ != (show_focus_ ? focus_ : pointed)) words_ = {}, words_of_ = 0;
    const bool same = words_of_ == seen_of_ && words_.name == seen_.name && words_.value == seen_.value;
    steady_ = same ? steady_ + seconds_ : 0;
    seen_ = std::exchange(words_, {});
    seen_of_ = std::exchange(words_of_, 0);
    wants_hints = false;
    stops_.swap(building_);
    clicked_.clear();
    stepped_.clear();
    keys_.clear();
    wheel_ = {};
    dragged_ = {};
    sideways_ = false;
    if (motion_.size() > 512) std::erase_if(motion_, [&](const auto& m) { return now_ - m.second.seen > 5; });
    if (tapped_.size() > 64) std::erase_if(tapped_, [&](const auto& t) { return now_ - t.second > 1; });
}

// --- Reading aloud ---

bool Ui::wants_words(WidgetId w) const {
    if (!reads || asleep) return false;
    return show_focus_ ? focus_ == w && layer_ == top_layer() : w == (over_ ? over_ : area_);
}

void Ui::name(WidgetId w, std::string_view name, std::string_view more) {
    if (!wants_words(w)) return;
    if (std::exchange(words_of_, w) != w) words_ = {};
    words_.name = name, words_.more = more;
}
void Ui::value(WidgetId w, std::string_view value, std::string_view more) {
    if (!wants_words(w)) return;
    if (std::exchange(words_of_, w) != w) words_ = {};
    words_.value = value;
    if (!more.empty()) words_.more = more;
}
void Ui::kind(WidgetId w, std::string_view kind) {
    if (!wants_words(w)) return;
    if (std::exchange(words_of_, w) != w) words_ = {};
    words_.kind = kind;
}

std::string Ui::take_words() {
    if (!seen_of_) {
        if (show_focus_ || by_hand_) said_of_ = 0;  // Coming back to the same one says it again.
        return {};
    }
    if (steady_ < (show_focus_ ? 0.05f : 0.25f)) return {};
    const bool other = seen_of_ != said_of_, renamed = seen_.name != said_.name, changed = seen_.value != said_.value;
    if (!other && !renamed && !changed) return {};
    said_ = seen_, said_of_ = seen_of_;
    // What appears under a resting pointer is not said, and neither is a button that takes its usual name back.
    if (!by_hand_ && (!show_focus_ || (!other && renamed))) return {};
    by_hand_ = false;
    std::string line;
    if (other || renamed) add_words(line, seen_.name);
    add_words(line, seen_.value, ", ");
    if (other || renamed) add_words(line, seen_.kind, ", "), add_words(line, seen_.more);
    return line;
}

// --- Building blocks ---

float Ui::glide(WidgetId w, float target, float up, float down, bool spring) {
    auto [it, fresh] = motion_.try_emplace(w);
    Motion& m = it->second;
    if (fresh || now_ - m.seen > 0.5) m = {target, target, target, 0, 0, false, now_};  // Starts where it should be.
    if (m.to != target) {
        m.from = m.value;
        m.length = target > m.to || down < 0 ? up : down;
        m.to = target;
        m.age = 0;
        m.spring = spring && !calm;
    }
    m.seen = now_;
    if (m.age < m.length) m.age += seconds_;
    const float t = m.length > 0 ? m.age / m.length : 1;
    m.value = t >= 1 ? m.to : m.from + (m.to - m.from) * (m.spring ? spring_out(t) : ease_out(t));
    return m.value;
}

Press Ui::press(WidgetId w, Rect r, bool stop, bool enabled, bool steps) {
    Press p;
    if (asleep) return p;
    if (enabled) {
        const float2 a = paint.to_pixels({r.x, r.y}), b = paint.to_pixels({r.right(), r.bottom()});
        building_.push_back({w, a, b, layer_, stop, steps, paint.clip()});
        if (paint.notes && stop) paint.notes->places.push_back({w, {a.x, a.y, b.x, b.y}, paint.clip(), paint.shapes().size()});
    }
    const bool over = enabled && layer_ == top_layer() && !show_focus_ && r.contains(paint.to_points(pointer_)) && (!held_ || held_ == w);
    auto tap = tapped_.find(w);
    const bool tapped = tap != tapped_.end() && now_ - tap->second < kPressDown;
    const bool down = enabled && ((held_ == w && over) || tapped);
    p.focused = enabled && show_focus_ && stop && focus_ == w && layer_ == top_layer();
    p.clicked = enabled && std::find(clicked_.begin(), clicked_.end(), w) != clicked_.end();
    if (over && stop) over_ = w;
    if (p.clicked && stop && !steps) cue(Cue::kPress);  // What has steps knows better what it did.
    for (auto [id, by] : stepped_)
        if (id == w) p.step += by;
    p.hover = glide(w ^ 0x9E3779B9u, over ? 1 : 0, 0.12f);
    p.down = glide(w ^ 0x7F4A7C15u, down ? 1 : 0, kPressDown, kPressUp, !down);
    p.focus = glide(w ^ 0x51ED270Bu, p.focused ? 1 : 0, 0.12f);
    p.raise = calm ? 0 : -2 * p.hover * (1 - saturate(p.down)) + 5 * p.down;
    return p;
}

void Ui::focus_ring(Rect r, float radius, float amount) {
    if (amount <= 0.01f) return;
    paint.push_opacity(amount);
    paint.box(r.grown(9), {.radius = radius + 9, .line = 4, .line_colour = kProp});
    paint.pop();
}

void Ui::paper(Rect r, float radius) {
    paint.box(r, {.fill = kPaper, .radius = radius, .top = 2, .top_colour = kWhite.with(0.7f), .shadow = {24, 60, kInk.with(0.28f)}});
}

void Ui::smoke(Rect r, float radius, float opacity, float4 corners) {
    BoxStyle s{.fill = kInk.with(solid ? 1.f : opacity), .radius = radius, .corners = corners, .line = 1.5f, .line_colour = kPaper.with(0.16f), .shadow = {8, 24, kInk.with(0.22f)}};
    s.behind = solid ? 0 : 16;
    paint.box(r, s);
}

// --- Widgets ---

void Ui::button_face(Rect r, const Press& p, const ButtonStyle& style) {
    const bool main = style.kind == ButtonKind::kMain;
    const float down = saturate(p.down);
    focus_ring(r.moved(0, p.raise * style.lip / 5), style.radius, p.focus);
    if (!style.enabled) {
        paint.box(r, {.fill = kOffFill, .radius = style.radius, .line = 3, .line_colour = kOffLine});
        return;
    }
    const Colour fill = mix(mix(main ? kSun : kPaper, main ? kSunHover : kPaperHover, p.hover), main ? kSunPressed : kPaperPressed, down);
    // The bottom of the lip stays where it is while the button goes down into it.
    BoxStyle s{.fill = fill, .radius = style.radius, .line = 3, .lip = calm ? style.lip : max(style.lip - p.raise * style.lip / 5, 0.f)};
    if (style.gloss) s.top = mix(3.f, 4.f, down), s.bottom = 4 * (1 - down), s.top_colour = mix(kGloss, kWarmShade, down);
    if (p.hover > 0.01f && down < 0.99f) s.shadow = {14, 22, kInk.with(0.25f * p.hover * (1 - down))};
    paint.box(r.moved(0, p.raise * style.lip / 5), s);
}

bool Ui::button(WidgetId w, Rect r, std::string_view label, const ButtonStyle& style) {
    const Press p = press(w, r, true, style.enabled);
    button_face(r, p, style);
    const Colour c = style.enabled ? kInk : kOffLabel;
    const TextStyle t = display(style.text, c);
    const float icon = style.icon.empty() ? 0 : style.icon_size > 0 ? style.icon_size : std::round(style.text * 1.05f);
    const float width = paint.measure(label, t) + (icon > 0 ? icon + style.gap : 0);
    float x = r.x + (r.w - width) * 0.5f;
    const float y = r.y + p.raise * style.lip / 5;
    if (icon > 0) paint.icon(style.icon, {x, y + (r.h - icon) * 0.5f, icon, icon}, c), x += icon + style.gap;
    paint.text(label, x, y + (r.h - paint.line_height(t)) * 0.5f - style.text * 0.02f, t);
    name(w, label), kind(w, "button");
    return p.clicked;
}

bool Ui::icon_button(WidgetId w, Rect r, std::string_view icon, std::string_view called) {
    const Press p = press(w, r);
    button_face(r, p, {.radius = 16, .lip = 4});
    const float s = r.w * 0.5f;
    paint.icon(icon, around(r.centre() + float2(0, p.raise * 0.8f), s, s), kInk);
    name(w, called), kind(w, "button");
    return p.clicked;
}

bool Ui::link(WidgetId w, Rect r, std::string_view label, std::string_view icon, Colour c, bool shade) {
    const Press p = press(w, r);
    focus_ring(r.grown(-5), 9, p.focus);
    if (p.hover > 0.01f || p.down > 0.01f) paint.fill(r, (shade ? kInk : c).with(shade ? 0.25f * p.hover : 0.1f * p.hover), 14);
    TextStyle t = body(18, c);
    if (shade) t.shadow = {1, 4, kInk};
    const float gap = icon.empty() ? 0 : 32, width = paint.measure(label, t) + gap;
    float x = r.x + (r.w - width) * 0.5f;
    const float y = r.y + max(p.raise, 0.f) * 0.4f;
    if (!icon.empty()) paint.icon(icon, {x, y + (r.h - 22) * 0.5f, 22, 22}, c);
    paint.text(label, x + gap, y + (r.h - paint.line_height(t)) * 0.5f, t);
    name(w, label), kind(w, "button");
    return p.clicked;
}

Ui::Tray Ui::tray_for(const std::vector<std::string_view>& labels, float text, float room) const {
    constexpr float kBeside = 20, kLeast = 8, kGap = 4;
    const float count = float(labels.size());
    for (;; text -= 0.25f) {
        float words = 0;
        for (std::string_view l : labels) words += paint.measure(l, body(text));
        const float gaps = kGap * (count + 1), beside = clamp((room - words - gaps) / (2 * count), kLeast, kBeside);
        const Tray t{text, beside, words + gaps + 2 * beside * count};
        if (t.width <= room + 0.01f || paint.text_size(text) <= 13) return t;
    }
}

int Ui::choice(WidgetId w, float x, float y, float height, const std::vector<std::string_view>& labels, int chosen, float text, Align align, float room) {
    const auto [letters, beside, width] = tray_for(labels, text, room);
    text = letters;
    if (align == Align::kRight) x -= width;
    if (align == Align::kCentre) x -= width * 0.5f;
    const Rect tray{x, y, width, height};
    const Press all = press(w, tray, true, true, true);
    const int count = int(labels.size());
    int now = chosen;
    if (all.step) now = std::clamp(chosen + all.step, 0, count - 1);
    focus_ring(tray, 16, all.focus);
    paint.box(tray, {.fill = kChoice, .radius = 16});
    // The marker slides from one choice to the next.
    float left = x + 4, marker_x = left, marker_w = 0;
    std::vector<Rect> cells;
    for (int i = 0; i < count; ++i) {
        const Rect cell{left, y + 4, paint.measure(labels[size_t(i)], body(text)) + 2 * beside, height - 8};
        cells.push_back(cell);
        if (i == chosen) marker_x = cell.x - x, marker_w = cell.w;
        left += cell.w + 4;
    }
    if (chosen >= 0) {
        const float mx = glide(w ^ 1u, marker_x, 0.2f, 0.2f), mw = glide(w ^ 2u, marker_w, 0.2f, 0.2f);
        paint.box({x + mx, y + 4, mw, height - 8}, {.fill = kPaper, .radius = 12, .line = 2, .lip = 3});
    }
    int pointed = -1;
    for (int i = 0; i < count; ++i) {
        const Rect& cell = cells[size_t(i)];
        const Press p = press(w + 17u * uint32_t(i + 1), cell, false);
        if (!show_focus_ && cell.contains(paint.to_points(pointer_))) pointed = i;
        if (i != chosen && p.hover > 0.01f) paint.fill(cell, kPaper.with(0.45f * p.hover), 12);
        const TextStyle t = body(text);
        paint.text(labels[size_t(i)], cell.x + beside, cell.y + (cell.h - paint.line_height(t)) * 0.5f, t);
        if (p.clicked) now = i;
    }
    if (now != chosen) cue(Cue::kTab);
    if (wants_words(w)) {
        // The pointer reads the choice below it, the keys the one that is set.
        const int said = pointed >= 0 ? pointed : now;
        if (said >= 0) value(w, std::string(labels[size_t(said)]) + ", " + (pointed == now ? "chosen" : place_of(said, count)));
    }
    return now;
}

bool Ui::toggle(WidgetId w, float x, float y, bool on) {
    const Rect r{x, y, 72, 40};
    const Press p = press(w, r, true, true, true);
    const bool was = on;
    if (p.clicked) on = !on;
    else if (p.step) on = p.step > 0;
    if (on != was) cue(on ? Cue::kOn : Cue::kOff);
    focus_ring(r, 20, p.focus);
    const float t = glide(w ^ 1u, on ? 1 : 0, 0.18f, 0.18f, true);
    paint.box(r, {.fill = mix(kTrack, kProp, saturate(t)), .radius = 20, .line = 3});
    paint.box({x + 4 + 32 * t, y + 4, 32, 32}, {.fill = mix(kPaper, kPaperHover, p.hover), .radius = 13, .line = 3, .lip = 2});
    value(w, on ? "on" : "off"), kind(w, "switch");
    return on;
}

float Ui::slider(WidgetId w, Rect track, float value, float low, float high, float step) {
    const Rect grab{track.x - 15, track.y - 15, track.w + 30, track.h + 30};
    const Press p = press(w, grab, true, true, true);
    const float was = value;
    if (!asleep && held_ == w) value = low + (high - low) * saturate((paint.to_points(pointer_).x - track.x) / track.w);
    else value += float(p.step) * max(step, (high - low) / 20.f);
    value = clamp(step > 0 ? low + std::round((value - low) / step) * step : value, low, high);
    if (value != was && ((!asleep && held_ == w) || p.step)) cue(Cue::kSlide);
    const float t = (value - low) / (high - low), at = track.x + track.w * t;
    paint.box(track, {.fill = kTrack, .radius = 8, .top = 2, .top_colour = kInk.with(0.18f)});
    paint.box({track.x, track.y, max(track.w * t, 14.f), track.h}, {.fill = kSun, .radius = 8, .line = 2.5f});
    const Rect thumb{at - 15, track.y - 8 + (held_ == w && !calm ? 1.f : 0.f), 30, 30};
    focus_ring(thumb, 10, p.focus);
    paint.box(thumb, {.fill = mix(kPaper, kPaperHover, p.hover), .radius = 10, .line = 3, .lip = 3});
    kind(w, "slider");
    return value;
}

bool Ui::mute_button(WidgetId w, Rect r, float2 reach, float icon, bool muted) {
    const Press p = press(w, around(r.centre(), reach.x, reach.y));
    if (p.clicked) cue(muted ? Cue::kOn : Cue::kOff);
    if (p.focus > 0.01f) paint.push_opacity(p.focus), paint.box(r.grown(7), {.radius = 19, .line = 4, .line_colour = kSun}), paint.pop();
    // Muted, it stays down.
    const Rect face = r.moved(0, muted ? 3 : saturate(p.down) * 3);
    if (muted) {
        paint.box(face, {.fill = kInk, .radius = 12, .line = 2.5f});
        paint.box(face.grown(-2.5f), {.radius = 9.5f, .line = 1.5f, .line_colour = kPaper.with(0.45f + 0.35f * p.hover)});
    } else {
        paint.box(face, {.fill = mix(kPaper, kPaperHover, p.hover), .radius = 12, .line = 2.5f, .lip = 3 * (1 - saturate(p.down))});
    }
    paint.icon(muted ? "muted" : "speaker", around(face.centre(), icon, icon), muted ? kPaper : kInk);
    value(w, muted ? "muted" : "you hear them"), kind(w, "button");
    return p.clicked;
}

// The fonts have no arrows, so chips draw their own. Every arrow is three bytes long: E2 86, then 90 to 93.
static bool has_arrows(std::string_view label) { return label.size() >= 3 && label[0] == '\xE2' && label[1] == '\x86'; }

float Ui::key_chip_width(std::string_view label, float size, float text) const {
    if (label.substr(0, 4) == "pad-") return size;
    if (has_arrows(label)) return max(size, float((label.size() + 1) / 4) * text * 1.28f - text * 0.28f + 16);
    return max(size, paint.measure(label, body(text, kInk, Font::kBodyBlack)) + 20);
}
void Ui::key_chip(float& x, float y, std::string_view label, bool pad, float size, float text) {
    const float w = key_chip_width(label, size, text);
    paint.box({x, y, w, size}, {.fill = pad ? kPadKey : kPaper, .radius = 8, .line = 2, .lip = 2});
    const Colour c = pad ? kPaper : kInk;
    if (label.substr(0, 4) == "pad-") {
        paint.icon(label, around({x + w * 0.5f, y + size * 0.5f}, size * 0.62f, size * 0.62f), c);
    } else if (has_arrows(label)) {
        const int count = int(label.size() + 1) / 4;
        for (int i = 0; i < count; ++i) {
            static const float2 ways[] = {{-1, 0}, {0, -1}, {1, 0}, {0, 1}};
            const float2 d = ways[(uint8_t(label[size_t(i) * 4 + 2]) - 0x90) & 3], side{-d.y, d.x};
            const float2 middle{x + w * 0.5f + (float(i) - float(count - 1) * 0.5f) * text * 1.28f, y + size * 0.5f}, tip = middle + d * (text * 0.4f);
            const float thick = text * 0.16f;
            paint.stroke(middle - d * (text * 0.4f), tip, thick, c);
            for (const float s : {-1.f, 1.f}) paint.stroke(tip, tip - d * (text * 0.3f) + side * (s * text * 0.3f), thick, c);
        }
    } else {
        const TextStyle t = body(text, c, Font::kBodyBlack).at(Align::kCentre);
        paint.text(label, x + w * 0.5f, y + (size - paint.line_height(t)) * 0.5f, t);
    }
    x += w;
}

void Ui::hints(float x, float y, const std::vector<Hint>& all, Align align) {
    const bool pad = device_ == Device::kController;
    const TextStyle t = on_scene(15);
    auto chip = [&](const Hint& h) {
        std::string_view k = pad ? h.pad : h.keys;
        if (brand == PadBrand::kLetters && pad) {
            if (k == "pad-cross") k = "A";
            else if (k == "pad-circle") k = "B";
            else if (k == "pad-square") k = "X";
            else if (k == "pad-triangle") k = "Y";
            else if (k == "L1 R1") k = "LB RB";
        }
        return k;
    };
    float width = -26;
    for (const Hint& h : all)
        if (!chip(h).empty()) width += key_chip_width(chip(h)) + 9 + paint.measure(h.does, t) + 26;
    if (wants_hints && !asleep)
        for (const Hint& h : all)
            if (!chip(h).empty()) add_words(hint_words, spoken_key(chip(h)) + ": " + std::string(h.does));
    if (align != Align::kLeft) x -= align == Align::kCentre ? width * 0.5f : width;
    for (const Hint& h : all) {
        if (chip(h).empty()) continue;
        key_chip(x, y, chip(h), pad);
        x += 9;
        x += paint.text(h.does, x, y + 4, t) + 26;
    }
}

void Ui::player_badge(Rect r, Colour c, bool prop, float line, float radius) {
    paint.box(r, {.fill = c, .radius = radius, .line = line});
    const float s = r.w * 0.62f;
    paint.icon(prop ? "prop" : "hunter", around(r.centre(), s, s), kInk);
}

void Ui::spinner(float2 centre, float radius, float width, float dash) {
    paint.arc(centre, radius, width, 0, 360, kLine);
    const float turn = calm ? 0 : float(std::fmod(now_ * 300, 360));
    const float run = dash / radius * 180 / kPi;
    paint.arc(centre, radius, width * 0.4375f, turn, run, kSun, width * 0.28125f);
}

float Ui::text_within(std::string_view s, float x, float y, float width, TextStyle style) {
    const float full = paint.measure(s, style);
    if (full <= width) return paint.text(s, x, y, style);
    const float height = paint.line_height(style);
    style = fitted(s, width, style);
    y += (height - paint.line_height(style)) * 0.5f;
    return paint.text(shortened(s, width, style), x, y, style);
}

TextStyle Ui::fitted(std::string_view s, float width, TextStyle style, float least) const {
    const float full = paint.measure(s, style);
    if (full <= width) return style;
    least = min(style.size, least * least / paint.text_size(least));
    style.size = max(style.size * width / full, least);
    while (style.size > least && paint.measure(s, style) > width) style.size = max(style.size - 0.25f, least);  // Larger text grows less than small text does.
    return style;
}

void Ui::two_lines(std::string_view s, float x, float y, float width, float line_step, TextStyle style) {
    while (paint.text_size(style.size) > 13 && paint.lines(s, width, style).size() > 2) style.size -= 0.5f;
    paint.paragraph(s, x, y, width, line_step, style);
}

std::string Ui::shortened(std::string_view s, float width, const TextStyle& style) const {
    std::string shorter(s);
    while (shorter.size() > 1 && paint.measure(shorter, style) > width) {
        size_t cut = shorter.size() - 1;
        if (shorter.size() > 3 && shorter.compare(shorter.size() - 3, 3, "…") == 0) cut = shorter.size() - 4;
        while (cut > 0 && (uint8_t(shorter[cut]) & 0xC0) == 0x80) --cut;
        shorter.resize(cut);
        while (!shorter.empty() && shorter.back() == ' ') shorter.pop_back();
        shorter += "…";
    }
    return shorter;
}

void Ui::dashed_box(Rect r, float radius, float width, float dash, Colour c) {
    r = r.grown(-width * 0.5f);
    radius -= width * 0.5f;
    const float side_x = r.w - 2 * radius, side_y = r.h - 2 * radius, turn = radius * kPi * 0.5f, all = 2 * (side_x + side_y) + 4 * turn;
    auto point = [&](float s) -> float2 {  // Clockwise from the start of the top edge.
        s = std::fmod(s, all);
        const float2 corners[4] = {{r.right() - radius, r.y + radius}, {r.right() - radius, r.bottom() - radius}, {r.x + radius, r.bottom() - radius}, {r.x + radius, r.y + radius}};
        for (int i = 0; i < 4; ++i) {
            const float side = i % 2 ? side_y : side_x, angle = float(i) * kPi * 0.5f;
            const float2 along(cos(angle), sin(angle)), out(sin(angle), -cos(angle));
            if (s < side) return corners[i] + out * radius + along * (s - side);
            s -= side;
            if (s < turn) {
                const float a = angle + s / radius;
                return corners[i] + float2(sin(a), -cos(a)) * radius;
            }
            s -= turn;
        }
        return corners[3];
    };
    const int count = max(int(std::round(all / (dash * 1.8f))), 4);
    const float step = all / float(count), run = step - dash * 0.8f - width * 0.6f;
    for (int i = 0; i < count; ++i) paint.stroke(point(float(i) * step), point(float(i) * step + run), width, c);
}

TextStyle Ui::on_scene(float size, Colour c, Font f) {
    TextStyle t = body(size, c, f);
    t.shadow = {1, 3, kInk.with(0.7f)};
    return t;
}
TextStyle Ui::title(float size, Colour c) {
    TextStyle t = display(size, c);
    t.outline = 0.6f;
    t.drop = size >= 40 ? 3.f : 2.f;
    if (size >= 40) t.shadow = {8, 20, kInk.with(0.5f)};
    return t;
}

}  // namespace ph
