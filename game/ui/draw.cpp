#include "ui/draw.h"

#include <algorithm>

namespace ph {

uint32_t next_character(std::string_view s, size_t& at) {
    const uint8_t first = uint8_t(s[at++]);
    int more = first >= 0xF0 ? 3 : first >= 0xE0 ? 2 : first >= 0xC0 ? 1 : 0;
    uint32_t c = more == 3 ? first & 7u : more == 2 ? first & 15u : more == 1 ? first & 31u : first;
    for (; more > 0 && at < s.size() && (uint8_t(s[at]) & 0xC0) == 0x80; --more) c = c << 6 | (uint8_t(s[at++]) & 63u);
    return c;
}

void Painter::begin(float width, float height) {
    shapes_.clear();
    before_.clear();
    pixels_ = {width, height};
    now_ = {};
    now_.clip = {0, 0, width, height};
    if (notes) notes->clear();
}

void Painter::note(std::string_view text, bool icon, float2 lo, float2 hi, size_t first) {
    const float2 a = place(lo), b = place(hi);
    notes->words.push_back({std::string(text), icon, {min(a.x, b.x), min(a.y, b.y), max(a.x, b.x), max(a.y, b.y)}, now_.clip, now_.opacity, first, shapes_.size()});
}

int Painter::least_blur() const {
    const auto covers = [&](const UiShape& s) {  // A veil whose hole, if any, is off the screen.
        return s.kind == PH_UI_VEIL && s.turn.w > 0 && s.turn.z >= 1 && (s.rect.x + s.rect.z < -1 || s.rect.y + s.rect.w < -1) &&
               s.clip.x <= 0 && s.clip.y <= 0 && s.clip.z >= pixels_.x && s.clip.w >= pixels_.y;
    };
    const auto last = std::find_if(shapes_.rbegin(), shapes_.rend(), covers);
    if (last == shapes_.rend()) return 0;
    float least = last->extra.x;
    for (auto s = shapes_.rbegin(); s != last; ++s)
        if (s->turn.w > 0) least = min(least, s->extra.x);
    return int(least);
}

float2 Painter::place(float2 p) const {
    p = p * now_.scale;
    return {now_.origin.x + p.x * now_.cosine - p.y * now_.sine, now_.origin.y + p.x * now_.sine + p.y * now_.cosine};
}
float2 Painter::to_pixels(float2 point) const { return place(point); }
float2 Painter::to_points(float2 pixel) const {
    const float2 d = pixel - now_.origin;
    return float2(d.x * now_.cosine + d.y * now_.sine, -d.x * now_.sine + d.y * now_.cosine) / now_.scale;
}

void Painter::push(float2 origin, float scale) {
    before_.push_back(now_);
    now_.origin = place(origin);
    now_.scale *= scale;
}
void Painter::push_turn(float2 pivot, float degrees, float scale) {
    const float2 at = place(pivot);
    before_.push_back(now_);
    const float c = cos(radians(degrees)), s = sin(radians(degrees)), c0 = now_.cosine, s0 = now_.sine;
    now_.cosine = c0 * c - s0 * s;
    now_.sine = s0 * c + c0 * s;
    now_.scale *= scale;
    now_.origin = {0, 0};
    now_.origin = at - place(pivot);
}
void Painter::push_opacity(float opacity) {
    before_.push_back(now_);
    now_.opacity *= saturate(opacity);
}
void Painter::push_clip(Rect r) {
    before_.push_back(now_);
    const float2 a = place({r.x, r.y}), b = place({r.right(), r.bottom()});
    now_.clip = {max(now_.clip.x, a.x), max(now_.clip.y, a.y), min(now_.clip.z, b.x), min(now_.clip.w, b.y)};
}
void Painter::pop() {
    now_ = before_.back();
    before_.pop_back();
}

UiShape& Painter::add(uint32_t kind, Rect r, bool snap) {
    UiShape s{};
    float2 a = place({r.x, r.y}), b = place({r.right(), r.bottom()});
    if (snap && now_.sine == 0) a = {std::round(a.x), std::round(a.y)}, b = {max(a.x, std::round(b.x)), max(a.y, std::round(b.y))};
    const float2 centre = (a + b) * 0.5f;
    const float2 half = now_.sine == 0 ? (b - a) * 0.5f : float2(r.w, r.h) * (0.5f * now_.scale);
    s.rect = {centre.x, centre.y, half.x, half.y};
    s.turn = {now_.cosine, now_.sine, now_.opacity, 0};
    s.clip = now_.clip;
    s.kind = kind;
    shapes_.push_back(s);
    return shapes_.back();
}

void Painter::shadow(Rect r, float radius, Shadow shadow, bool cut) {
    if (shadow.colour.a <= 0) return;
    const float k = now_.scale;
    UiShape& s = add(PH_UI_SHADOW, r.moved(0, shadow.y), false);
    s.form = float4(min(radius, min(r.w, r.h) * 0.5f) * k);
    s.edge.y = shadow.blur * 0.5f * k;
    s.extra = cut ? float4(0, -shadow.y * k, r.w * 0.5f * k, r.h * 0.5f * k) : float4(0, 0, -1e5f, -1e5f);
    s.fill = shadow.colour.packed();
}

void Painter::box(Rect r, const BoxStyle& style) {
    if (r.w <= 0 || r.h <= 0) return;
    const float k = now_.scale, most = min(r.w, r.h) * 0.5f;
    const float4 corners = style.corners.x >= 0 ? style.corners : float4(style.radius);
    const float4 radii = float4(min(corners.x, most), min(corners.y, most), min(corners.z, most), min(corners.w, most)) * k;
    shadow(r, corners.x, style.shadow);
    if (style.lip != 0) {
        UiShape& s = add(PH_UI_BOX, r.moved(0, style.lip), !style.smooth);
        s.form = radii;
        s.fill = s.fill_low = style.line_colour.packed();
    }
    UiShape& s = add(PH_UI_BOX, r, !style.smooth);
    s.form = radii;
    s.edge = {style.line * k, 0, style.top * k, style.bottom * k};
    s.fill = style.fill.packed();
    s.fill_low = style.fill_low.a >= 0 ? style.fill_low.packed() : s.fill;
    s.line = style.line_colour.packed();
    s.top = style.top_colour.packed();
    s.bottom = style.bottom_colour.packed();
    s.sideways = style.sideways ? 1 : 0;
    if (style.behind > 0) {
        // The blurred copies halve in size each time. Pick the one closest to the blur asked for.
        s.turn.w = 1;
        s.extra = {clamp(std::round(std::log2(max(style.behind * k, 1.f)) - 1.f), 0, 5), style.behind_brightness, style.behind_colour, 0};
    }
}

void Painter::veil(Colour fill, float behind, float brightness, float colour, Rect hole, float hole_radius) {
    if (hole.w <= 0) hole = {-9999, -9999, 1, 1};
    const float k = now_.scale;
    UiShape& s = add(PH_UI_VEIL, hole, true);
    s.form = float4(hole_radius * k);
    s.fill = s.fill_low = fill.packed();
    if (behind > 0) {
        s.turn.w = 1;
        s.extra = {clamp(std::round(std::log2(max(behind * k, 1.f)) - 1.f), 0, 5), brightness, colour, 0};
    }
}

void Painter::glow(Rect r, float blur, float spread, Colour c, float radius) {
    if (c.a <= 0) return;
    UiShape& s = add(PH_UI_GLOW, r, false);
    s.form = float4(max(radius - spread, 0.f) * now_.scale);
    s.edge = {spread * now_.scale, blur * 0.5f * now_.scale, 0, 0};
    s.fill = c.packed();
}

void Painter::stroke(float2 a, float2 b, float width, Colour c, float outline, Colour outline_colour) {
    const float2 d = b - a;
    const float l = length(d), angle = ph::atan2(d.y, d.x) * 180 / kPi;
    push_turn((a + b) * 0.5f, angle);
    const float2 m = (a + b) * 0.5f;
    if (outline > 0) box(around(m, l + width + 2 * outline, width + 2 * outline), {.fill = outline_colour, .radius = 99, .smooth = true});
    box(around(m, l + width, width), {.fill = c, .radius = 99, .smooth = true});
    pop();
}

void Painter::arc(float2 centre, float radius, float width, float from, float run, Colour c, float outline, Colour outline_colour) {
    const float reach = radius + width * 0.5f, k = now_.scale;
    UiShape& s = add(PH_UI_ARC, around(centre, reach * 2, reach * 2), false);
    s.form = {radius * k, width * 0.5f * k, radians(from), radians(run >= 359.9f ? 360 : run)};
    s.edge.x = outline * k;
    s.fill = c.packed();
    s.line = outline_colour.packed();
}

void Painter::icon(std::string_view name, Rect r, Colour c, float grow) {
    const IconId id = atlas_.find_icon(name);
    if (!id) return;
    const AtlasIcon& i = atlas_.icon(id);
    UiShape& s = add(PH_UI_LETTER, {r.x + i.lo.x * r.w, r.y + i.lo.y * r.h, (i.hi.x - i.lo.x) * r.w, (i.hi.y - i.lo.y) * r.h}, false);
    s.form = {i.uv_lo.x, i.uv_lo.y, i.uv_hi.x, i.uv_hi.y};
    s.edge.x = grow * now_.scale;
    s.extra.x = 2 * kAtlasReach * r.w * now_.scale;
    s.fill = c.packed();
    if (notes && c.a > 0) note(name, true, {r.x + (i.lo.x + kAtlasReach) * r.w, r.y + (i.lo.y + kAtlasReach) * r.h}, {r.x + (i.hi.x - kAtlasReach) * r.w, r.y + (i.hi.y - kAtlasReach) * r.h}, shapes_.size() - 1);
}

void Painter::picture(PictureId id, Rect r, float opacity, float radius, float4 part) {
    UiShape& s = add(PH_UI_PICTURE, r, true);
    s.form = float4(radius * now_.scale);
    s.extra = part;
    s.fill = theme::kWhite.with(opacity).packed();
    s.picture = id;
}
void Painter::silhouette(PictureId id, Rect r, Colour c, float4 part) {
    UiShape& s = add(PH_UI_PICTURE, r, true);
    s.extra = part;
    s.fill = c.packed();
    s.picture = id | 1u << 31;
}
void Painter::tinted(PictureId id, Rect r, Colour c, float4 part) {
    UiShape& s = add(PH_UI_PICTURE, r, false);
    s.extra = part;
    s.fill = c.packed();
    s.picture = id | 1u << 30;
}

float Painter::text_size(float size) const { return size < 21 ? min(size * small_text_, 21.f) : size; }

float Painter::lay_out(std::string_view s, const TextStyle& style, std::vector<Letter>& out) const {
    const float size = text_size(style.size);
    out.clear();
    float x = 0;
    uint32_t before = 0;
    for (size_t at = 0; at < s.size();) {
        const uint32_t c = next_character(s, at);
        if (before) x += atlas_.kerning(style.font, before, c) * size;
        const AtlasGlyph& g = atlas_.glyph(style.font, c);
        out.push_back({&g, x});
        x += g.advance * size + style.spacing;
        before = c;
    }
    return x;
}

float Painter::measure(std::string_view s, const TextStyle& style) const { return lay_out(s, style, letters_); }
float Painter::line_height(const TextStyle& style) const { return std::round(atlas_.ascent(style.font) * style.size) + std::round(atlas_.descent(style.font) * style.size); }

float Painter::text(std::string_view text, float x, float y, const TextStyle& style) {
    const float width = lay_out(text, style, letters_);
    const size_t first = shapes_.size();
    if (style.align != Align::kLeft) x -= style.align == Align::kCentre ? width * 0.5f : width;
    const float size = text_size(style.size);
    float base = y + std::round(atlas_.ascent(style.font) * style.size);
    if (size != style.size) base += (atlas_.ascent(style.font) - atlas_.descent(style.font)) * (size - style.size) * 0.5f;  // Keeps the middle of the line where it was.
    if (now_.sine == 0) base = (std::round(now_.origin.y + base * now_.scale) - now_.origin.y) / now_.scale;  // Sharper on whole pixels.
    auto pass = [&](float dy, Colour c, float grow, float soft) {
        for (const Letter& l : letters_) {
            const AtlasGlyph& g = *l.glyph;
            if (g.uv_hi.x <= g.uv_lo.x) continue;
            UiShape& s = add(PH_UI_LETTER, {x + l.x + g.lo.x * size, base + dy + g.lo.y * size, (g.hi.x - g.lo.x) * size, (g.hi.y - g.lo.y) * size}, false);
            s.form = {g.uv_lo.x, g.uv_lo.y, g.uv_hi.x, g.uv_hi.y};
            s.edge = {grow * now_.scale, soft * now_.scale, 0, 0};
            s.extra.x = 2 * kAtlasReach * size * now_.scale;
            s.fill = c.packed();
        }
    };
    if (style.shadow.colour.a > 0) {
        // The atlas only knows about the space close to each letter. A wider blur would melt the letters
        // into one soft bar anyway, so that is what is drawn.
        const float soft = style.shadow.blur * 0.5f, reach = kAtlasReach * size - style.outline;
        if (soft <= reach * 0.75f) pass(style.shadow.y, style.shadow.colour, style.outline, max(soft, 0.01f));
        else shadow(Rect{x, base - 0.6f * size, width, 0.62f * size}.grown(style.outline), size * 0.25f, {style.shadow.y, style.shadow.blur, style.shadow.colour.with(style.outline > 1 ? 0.9f : 0.75f)}, false);
    }
    if (style.drop != 0) pass(style.drop, style.drop_colour, style.outline, 0);
    if (style.outline > 0) pass(0, style.outline_colour, style.outline, 0);
    // Light letters look thinner than dark ones when they are only a few pixels high.
    const bool light = style.colour.g > 0.6f;
    pass(0, style.colour, light && style.outline == 0 ? 0.16f * saturate((28 - size * now_.scale) / 10) / now_.scale : 0, 0);
    if (notes && style.colour.a > 0) {
        float2 lo(1e6f, 1e6f), hi(-1e6f, -1e6f);
        for (const Letter& l : letters_) {
            const AtlasGlyph& g = *l.glyph;
            if (g.uv_hi.x <= g.uv_lo.x) continue;
            lo = {min(lo.x, x + l.x + (g.lo.x + kAtlasReach) * size), min(lo.y, base + (g.lo.y + kAtlasReach) * size)};
            hi = {max(hi.x, x + l.x + (g.hi.x - kAtlasReach) * size), max(hi.y, base + (g.hi.y - kAtlasReach) * size)};
        }
        const float edge = style.outline;
        if (lo.x < hi.x) note(text, false, {lo.x - edge, lo.y - edge}, {hi.x + edge, hi.y + edge + style.drop}, first);
    }
    return width;
}

float Painter::digits_width(std::string_view s, float size) {
    float w = 0;
    for (char c : s) w += (c >= '0' && c <= '9' ? 0.56f : 0.28f) * size;
    return w;
}
float Painter::digits(std::string_view s, float x, float y, const TextStyle& style) {
    const float width = digits_width(s, style.size);
    float at = style.align == Align::kLeft ? x : style.align == Align::kRight ? x - width : x - width * 0.5f;
    const size_t before = notes ? notes->words.size() : 0;
    for (char c : s) {
        const float cell = (c >= '0' && c <= '9' ? 0.56f : 0.28f) * style.size;
        text({&c, 1}, at + cell * 0.5f, y, style.at(Align::kCentre));
        at += cell;
    }
    if (notes && notes->words.size() > before) {  // One word, not one for each digit.
        LayoutNotes::Words& all = notes->words[before];
        for (size_t i = before + 1; i < notes->words.size(); ++i) {
            const LayoutNotes::Words& w = notes->words[i];
            all.text += w.text, all.end = w.end;
            all.box = {min(all.box.x, w.box.x), min(all.box.y, w.box.y), max(all.box.z, w.box.z), max(all.box.w, w.box.w)};
        }
        notes->words.erase(notes->words.begin() + long(before) + 1, notes->words.end());
    }
    return width;
}

std::vector<std::string_view> Painter::lines(std::string_view s, float width, const TextStyle& style) const {
    std::vector<std::string_view> all;
    size_t start = 0, last_space = std::string_view::npos;
    for (size_t at = 0; at <= s.size(); ++at) {
        const bool end = at == s.size();
        if (!end && s[at] != ' ' && s[at] != '\n') continue;
        if (last_space != std::string_view::npos && last_space > start && measure(s.substr(start, at - start), style) > width) {
            all.push_back(s.substr(start, last_space - start));
            start = last_space + 1;
        }
        last_space = at;
        if (end || s[at] == '\n') all.push_back(s.substr(start, at - start)), start = at + 1;
    }
    return all;
}

float Painter::paragraph(std::string_view s, float x, float y, float width, float line_step, const TextStyle& style) {
    const float top = y;
    for (std::string_view line : lines(s, width, style)) text(line, x, y, style), y += line_step;
    return y - top;
}

}  // namespace ph
