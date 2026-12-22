#!/usr/bin/env python3
"""Render mind maps (JSON) to a colourful PDF, one map per page.

Usage:  python render_mindmaps.py MAPS.json OUT.pdf
        python render_mindmaps.py WORK_DIR/maps OUT.pdf
  With a directory, every *.json in it is loaded in name order (one map per file,
  or a file with a "maps" list); title/author come from WORK_DIR/book.json.

Map JSON (full description in SKILL.md):
{"title": "...", "subtitle": "...", "center": "...", "icon": "📘",
 "style": "organic" | "boxes" | "classic",          # look of the map
 "font": "hand" | "marker" | "comic" | "sans",      # optional, default depends on style
 "decor": ["🧠", "⏰"],                              # optional big decorative pictures
 "branches": [{"label": "...", "icon": "🔍", "highlight": true,
               "children": [{"label": "...", "icon": "💡", "children": [...]}]}],
 "links": [{"from": "label A", "to": "label B", "label": "="}],   # optional cross-links
 "mnemonic": {"acronym": "...", "rhyme": "...", "story": "...", "associations": [...], "questions": [...]},
 "summary": "Akapit 1...\n\nAkapit 2...", "key_points": ["...", "..."]}   # optional page before the map
Icons are emoji; only emoji listed in assets/icons.tsv are drawn.
Dependencies: reportlab, pillow (both preinstalled in Claude's sandbox).
"""
import hashlib, io, json, math, os, random, sys, textwrap, zipfile
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor, Color, white
from reportlab.platypus import Paragraph
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, '..', 'assets')
ICONS_ZIP = os.path.join(ASSETS, 'icons.dat')   # OpenMoji PNGs in one zip-format archive (skill uploads allow max 200 files)
FONTS = os.path.join(ASSETS, 'fonts')

_CMAP = {}


def _reg(name, fn):
    f = TTFont(name, os.path.join(FONTS, fn))
    pdfmetrics.registerFont(f)
    _CMAP[name] = f.face.charToGlyph


_reg('MM', 'DejaVuSans.ttf')
_reg('MM-Bold', 'DejaVuSans-Bold.ttf')
_reg('Hand', 'Kalam-Regular.ttf')
_reg('Hand-Bold', 'Kalam-Bold.ttf')
_reg('Marker', 'ArchitectsDaughter-Regular.ttf')
_reg('Comic-Bold', 'ComicNeue-Bold.ttf')
from reportlab.pdfbase.pdfmetrics import registerFontFamily
registerFontFamily('MM', normal='MM', bold='MM-Bold', italic='MM', boldItalic='MM-Bold')

# font sets: (main branch font, sub-branch font, centre font)
FONTSETS = {
    'hand': ('Hand-Bold', 'Hand', 'Hand-Bold'),
    'marker': ('Marker', 'Marker', 'Marker'),
    'comic': ('Comic-Bold', 'Comic-Bold', 'Comic-Bold'),
    'sans': ('MM-Bold', 'MM', 'MM-Bold'),
}
PALETTES = [
    ['#E53935', '#FB8C00', '#C9A100', '#43A047', '#00897B', '#1E88E5', '#5E35B1', '#D81B60'],
    ['#1565C0', '#8E24AA', '#2E7D32', '#EF6C00', '#C62828', '#00838F', '#AD1457', '#9E9D24'],
    ['#F4511E', '#3949AB', '#7CB342', '#8D6E63', '#00ACC1', '#D81B60', '#F9A825', '#5E35B1'],
    ['#26A69A', '#EC407A', '#FFA726', '#42A5F5', '#AB47BC', '#9CCC65', '#EF5350', '#78909C'],
]
MARGIN = 36
MISSING = set()


# ------------------------------------------------------------------ helpers
def darker(hexc, f=0.72):
    c = HexColor(hexc)
    return Color(c.red * f, c.green * f, c.blue * f)


def tint(hexc, f=0.88):
    c = HexColor(hexc)
    return Color(c.red + (1 - c.red) * f, c.green + (1 - c.green) * f, c.blue + (1 - c.blue) * f)


_ZIP = zipfile.ZipFile(ICONS_ZIP)
_NAMES = set(_ZIP.namelist())
_IMG = {}


def icon_path(emoji):
    """Return a drawable image for an emoji (or None if the icon set lacks it)."""
    if not emoji:
        return None
    for code in ('-'.join(f'{ord(ch):X}' for ch in emoji),
                 '-'.join(f'{ord(ch):X}' for ch in emoji if ord(ch) != 0xFE0F)):
        for cand in (code, code + '-FE0F'):
            name = cand + '.png'
            if name in _NAMES:
                if name not in _IMG:
                    _IMG[name] = ImageReader(io.BytesIO(_ZIP.read(name)))
                return _IMG[name]
    MISSING.add(emoji)
    return None


def runs(text, font):
    """Split text into [substring, font] runs, falling back to DejaVu for glyphs the font lacks."""
    cmap = _CMAP[font]
    fb = 'MM' if font in ('MM', 'Hand') else 'MM-Bold'
    out = []
    for ch in text:
        f = font if (ord(ch) in cmap or ch == ' ') else fb
        if out and out[-1][1] == f:
            out[-1][0] += ch
        else:
            out.append([ch, f])
    return out


def tw(text, font, size):
    return sum(pdfmetrics.stringWidth(s, f, size) for s, f in runs(text, font))


def draw_text(c, x, y, text, font, size):
    for s, f in runs(text, font):
        c.setFont(f, size)
        c.drawString(x, y, s)
        x += pdfmetrics.stringWidth(s, f, size)


def draw_centred(c, x, y, text, font, size):
    draw_text(c, x - tw(text, font, size) / 2, y, text, font, size)


def draw_icon(c, path, x, y, size):
    c.drawImage(path, x, y, size, size, mask='auto', preserveAspectRatio=True, anchor='c')


def bez(p0, p1, p2, p3, t):
    u = 1 - t
    return (u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0],
            u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1])


def bez_tan(p0, p1, p2, p3, t):
    u = 1 - t
    return (3 * u * u * (p1[0] - p0[0]) + 6 * u * t * (p2[0] - p1[0]) + 3 * t * t * (p3[0] - p2[0]),
            3 * u * u * (p1[1] - p0[1]) + 6 * u * t * (p2[1] - p1[1]) + 3 * t * t * (p3[1] - p2[1]))


def ribbon(c, pts, w0, w1, col):
    """Filled tapered ribbon along a cubic bezier given by 4 points."""
    n = 28
    left, right = [], []
    for i in range(n + 1):
        t = i / n
        x, y = bez(*pts, t)
        dx, dy = bez_tan(*pts, t)
        L = math.hypot(dx, dy) or 1
        nx, ny = -dy / L, dx / L
        w = (w0 + (w1 - w0) * t) / 2
        left.append((x + nx * w, y + ny * w))
        right.append((x - nx * w, y - ny * w))
    p = c.beginPath()
    p.moveTo(*left[0])
    for q in left[1:]:
        p.lineTo(*q)
    for q in reversed(right):
        p.lineTo(*q)
    p.close()
    c.setFillColor(col)
    c.drawPath(p, stroke=0, fill=1)


def text_on_curve(c, pts, text, font, size, offset, col):
    """Draw text along a bezier (each character follows the curve), centred, `offset` above it."""
    n = 200
    samples = [bez(*pts, i / n) for i in range(n + 1)]
    acc = [0.0]
    for a, b in zip(samples, samples[1:]):
        acc.append(acc[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    total = acc[-1]
    s = max(0.0, (total - tw(text, font, size)) / 2)
    c.setFillColor(col)
    j = 0
    for ch, f in [(ch, f) for r, f in runs(text, font) for ch in r]:
        cw = pdfmetrics.stringWidth(ch, f, size)
        mid = s + cw / 2
        while j < n and acc[j + 1] < mid:
            j += 1
        t = min(1.0, j / n)
        x, y = bez(*pts, t)
        dx, dy = bez_tan(*pts, t)
        ang = math.atan2(dy, dx)
        nx, ny = -math.sin(ang), math.cos(ang)
        c.saveState()
        c.translate(x + nx * offset, y + ny * offset)
        c.rotate(math.degrees(ang))
        c.setFont(f, size)
        c.drawString(-cw / 2, 0, ch)
        c.restoreState()
        s += cw


def starburst(c, cx, cy, rx, ry, col='#FFEB3B', edge='#F9A825'):
    p = c.beginPath()
    k = 18
    for i in range(2 * k):
        a = math.pi * i / k
        r = 1.0 if i % 2 == 0 else 0.8
        x, y = cx + rx * r * math.cos(a), cy + ry * r * math.sin(a)
        (p.moveTo if i == 0 else p.lineTo)(x, y)
    p.close()
    c.setFillColor(HexColor(col))
    c.setStrokeColor(HexColor(edge))
    c.setLineWidth(1.2)
    c.drawPath(p, stroke=1, fill=1)


def overlap(a, b, pad=4):
    return not (a[2] + pad <= b[0] or b[2] + pad <= a[0] or a[3] + pad <= b[1] or b[3] + pad <= a[1])


# ------------------------------------------------------------------ sub-branch nodes (depth >= 2)
SUB_FS = {2: 13, 3: 11, 4: 10}
SUB_ICON = {2: 24, 3: 18, 4: 15}
SUB_WRAP = {2: 22, 3: 28, 4: 32}
SUB_XGAP = {2: 30, 3: 24, 4: 20}
SUB_VGAP = {2: 7, 3: 4, 4: 3}


class Node:
    def __init__(self, d, depth, color, font, boxed):
        self.label = str(d.get('label', '')).strip()
        self.icon = icon_path(d.get('icon'))
        self.highlight = bool(d.get('highlight'))
        self.depth = min(depth, 4)
        self.color = color
        self.font = font
        self.boxed = boxed
        self.fs = SUB_FS[self.depth] + (1.5 if font.startswith('Hand') else 0)
        self.children = [Node(c, depth + 1, color, font, boxed) for c in d.get('children', []) or []]
        self.lines = textwrap.wrap(self.label, SUB_WRAP[self.depth]) or ['']
        self.text_w = max(tw(l, font, self.fs) for l in self.lines)
        self.isz = SUB_ICON[self.depth] if self.icon else 0
        pad = 14 if boxed else 8
        self.w = self.text_w + (self.isz + 6 if self.icon else 0) + pad
        self.h_self = max(len(self.lines) * self.fs * 1.2 + (12 if boxed else 6), self.isz + (8 if boxed else 4))

    def measure(self):
        kids = sum(c.measure() for c in self.children) + SUB_VGAP.get(self.depth + 1, 3) * max(0, len(self.children) - 1)
        self.h = max(self.h_self, kids)
        return self.h

    def place(self, x_in, y_center, side):
        self.side = side
        self.x_in = x_in
        self.x_out = x_in + side * self.w
        self.y = y_center if self.boxed else y_center - self.h_self / 2 + 3
        total = sum(c.h for c in self.children) + SUB_VGAP.get(self.depth + 1, 3) * max(0, len(self.children) - 1)
        top = y_center + total / 2
        for ch in self.children:
            ch.place(self.x_out + side * SUB_XGAP.get(ch.depth, 20), top - ch.h / 2, side)
            top -= ch.h + SUB_VGAP.get(ch.depth, 3)

    def rect(self):
        x0, x1 = sorted((self.x_in, self.x_out))
        if self.boxed:
            return (x0, self.y - self.h_self / 2, x1, self.y + self.h_self / 2)
        return (x0, self.y - 4, x1, self.y + self.h_self)

    def all(self):
        yield self
        for ch in self.children:
            yield from ch.all()

    def anchor(self):
        r = self.rect()
        return ((r[0] + r[2]) / 2, (r[1] + r[3]) / 2)


def draw_sub(c, n, px, py, style):
    col = HexColor(n.color)
    if style == 'boxes':
        c.setStrokeColor(HexColor('#37474F'))
        c.setLineWidth(1.6 if n.depth == 2 else 1.1)
        p = c.beginPath()
        dx = (n.x_in - px) * 0.5
        p.moveTo(px, py)
        p.curveTo(px + dx, py, n.x_in - dx, n.y, n.x_in, n.y)
        c.drawPath(p, stroke=1, fill=0)
        x0, y0, x1, y1 = n.rect()
        c.setFillColor(HexColor('#FFF59D') if n.highlight else tint(n.color, 0.78 if n.depth == 2 else 0.9))
        c.setStrokeColor(col)
        c.setLineWidth(1.4)
        c.roundRect(x0, y0, x1 - x0, y1 - y0, 7, stroke=1, fill=1)
        tl = x0 + 7 + (n.isz + 6 if n.icon and n.side < 0 else 0)
        ty = n.y + (len(n.lines) - 1) * n.fs * 0.6 - n.fs * 0.35
        for i, line in enumerate(n.lines):
            c.setFillColor(HexColor('#263238'))
            draw_text(c, tl, ty - i * n.fs * 1.2, line, n.font, n.fs)
        if n.icon:
            ix = x1 - 4 - n.isz if n.side > 0 else x0 + 4
            draw_icon(c, n.icon, ix, n.y - n.isz / 2, n.isz)
        for ch in n.children:
            draw_sub(c, ch, x1 if n.side > 0 else x0, n.y, style)
        return
    # organic / classic: the word sits on its own line
    w0, w1 = {2: (6, 2.8), 3: (3, 1.7), 4: (1.8, 1.1)}[n.depth]
    dx = (n.x_in - px) * 0.5
    ribbon(c, [(px, py), (px + dx, py), (n.x_in - dx, n.y), (n.x_in, n.y)], w0, w1, col)
    c.setStrokeColor(col)
    c.setLineWidth(w1)
    c.setLineCap(1)
    c.line(n.x_in, n.y, n.x_out, n.y)
    tl = n.x_in + 4 if n.side > 0 else n.x_out + 4 + (n.isz + 6 if n.icon else 0)
    base = n.y + w1 / 2 + 3
    if n.highlight:
        hh = n.fs * len(n.lines) * 0.6
        starburst(c, tl + n.text_w / 2, base + hh - 2, n.text_w / 2 + 16, hh + 12)
    for i, line in enumerate(reversed(n.lines)):
        c.setFillColor(darker(n.color) if n.depth == 2 else HexColor('#263238'))
        draw_text(c, tl, base + i * n.fs * 1.2, line, n.font, n.fs)
    if n.icon:
        ix = n.x_in + 4 + n.text_w + 6 if n.side > 0 else n.x_out + 4
        draw_icon(c, n.icon, ix, base - 2, n.isz)
    for ch in n.children:
        draw_sub(c, ch, n.x_out, n.y, style)


# ------------------------------------------------------------------ radial layout (organic, boxes)
class Branch:
    pass


def layout_radial(mp, style, fontset, rnd):
    main_font, sub_font, centre_font = fontset
    palette = list(mp.get('palette') or rnd.choice(PALETTES))
    boxed = style == 'boxes'
    ctext = mp.get('center') or mp.get('title', '')
    cfs = 26 if centre_font.startswith('Hand') else 22
    clines = textwrap.wrap(ctext, 16) or ['']
    cw = max(tw(l, centre_font, cfs) for l in clines)
    cicon = icon_path(mp.get('icon'))
    cisz = 110
    ch = len(clines) * cfs * 1.15 + (cisz + 4 if cicon else 0)
    half_w = max(cw, cisz) / 2 + 18
    centre = dict(lines=clines, fs=cfs, w=cw, h=ch, icon=cicon, isz=cisz,
                  R=max(half_w + 8, ch / 2 + 18), rect=(-half_w, -ch / 2 - 14, half_w, ch / 2 + 14))

    branches = []
    for i, b in enumerate(mp.get('branches', [])):
        br = Branch()
        br.label = str(b.get('label', '')).strip()
        br.text = br.label.upper() if (style == 'organic' and len(br.label) <= 22) else br.label
        br.color = b.get('color') or palette[i % len(palette)]
        br.icon = icon_path(b.get('icon'))
        br.highlight = bool(b.get('highlight'))
        br.fs = 19 if style == 'organic' else 15
        br.font = main_font
        br.tw = tw(br.text, main_font, br.fs)
        br.isz = (60 if style == 'organic' else 30) if br.icon else 0
        br.kids = [Node(k, 2, br.color, sub_font, boxed) for k in b.get('children', []) or []]
        for k in br.kids:
            k.measure()
        br.kh = sum(k.h for k in br.kids) + SUB_VGAP[2] * max(0, len(br.kids) - 1)
        br.weight = max(1.0, br.kh / 40) ** 0.75
        branches.append(br)

    W = sum(b.weight for b in branches) or 1
    start = 72 + rnd.uniform(-10, 10)
    acc = 0
    placed = [centre['rect']]
    for br in branches:
        theta = start - (acc + br.weight / 2) / W * 360
        acc += br.weight
        best = None
        for dth in (0, 8, -8, 16, -16, 24, -24):
            th = math.radians(theta + dth)
            side = 1 if math.cos(th) >= 0 else -1
            r_min = centre['R'] + (60 if boxed else br.tw + 50)
            r = r_min
            res = None
            while r < r_min + 2500:
                res = try_place(br, th, r, side, centre, style)
                if not any(overlap(a, b) for a in res['rects'] for b in placed):
                    break
                r += 12
            if best is None or r < best[0] - 40:
                best = (r, res)
            if dth == 0 and r < r_min + 60:
                break
        br.__dict__.update(best[1])
        # re-run placement so children coordinates match the chosen spot
        br.__dict__.update(try_place(br, best[1]['th'], best[0], best[1]['side'], centre, style))
        placed += br.rects
    return centre, branches, placed


def try_place(br, th, r, side, centre, style):
    cx, cy = math.cos(th), math.sin(th)
    P1 = (r * cx, r * cy)
    start = (centre['R'] * 0.45 * cx, centre['R'] * 0.45 * cy)
    rects, box = [], None
    if style == 'boxes':
        bw = br.tw + 26 + (br.isz + 6 if br.icon else 0)
        bh = max(br.fs * 1.4 + 14, br.isz + 10)
        bx0 = P1[0] if side > 0 else P1[0] - bw
        box = (bx0, P1[1] - bh / 2, bx0 + bw, P1[1] + bh / 2)
        rects.append(box)
        attach = (box[2] if side > 0 else box[0], P1[1])
    else:
        attach = P1
    top = attach[1] + br.kh / 2
    for k in br.kids:
        k.place(attach[0] + side * 34, top - k.h / 2, side)
        top -= k.h + SUB_VGAP[2]
        for n in k.all():
            rects.append(n.rect())
    L = math.hypot(P1[0] - start[0], P1[1] - start[1])
    wave = 0.16 * L
    nx, ny = -cy, cx
    s = 1 if side > 0 else -1
    c1 = (start[0] + cx * L * 0.35 + nx * wave * s, start[1] + cy * L * 0.35 + ny * wave * s)
    c2 = (P1[0] - cx * L * 0.30 - nx * wave * s * 0.6 - side * 25, P1[1] - cy * L * 0.30 - ny * wave * s * 0.6)
    pts = [start, c1, c2, P1]
    if style == 'organic':
        for i in range(2, 10):       # space taken by the label written along the curve
            x, y = bez(*pts, i / 10)
            rects.append((x - br.fs * 0.8, y - br.fs * 0.8, x + br.fs * 0.8, y + br.fs * 1.5))
    else:
        for i in range(3, 9):
            x, y = bez(*pts, i / 10)
            rects.append((x - 8, y - 8, x + 8, y + 8))
    icon_rect = None
    if br.icon and style == 'organic':
        mx, my = bez(*pts, 0.6)
        dx, dy = bez_tan(*pts, 0.6)
        Lt = math.hypot(dx, dy) or 1
        ox, oy = dy / Lt, -dx / Lt           # below the text
        if side < 0:
            ox, oy = -ox, -oy
        d = br.isz * 0.72 + 8
        ix, iy = mx + ox * d, my + oy * d
        icon_rect = (ix - br.isz / 2, iy - br.isz / 2, ix + br.isz / 2, iy + br.isz / 2)
        rects.append(icon_rect)
    return dict(P1=P1, pts=pts, side=side, rects=rects, attach=attach, icon_rect=icon_rect, box=box, th=th)


def draw_radial(c, mp, style, centre, branches, fontset):
    main_font, sub_font, centre_font = fontset
    for br in branches:
        col = HexColor(br.color)
        pts = br.pts
        if style == 'organic':
            ribbon(c, pts, 24, 7, col)
            tp = pts if br.side > 0 else pts[::-1]      # left side: reverse so text reads left-to-right
            if br.highlight:
                mx, my = bez(*pts, 0.55)
                starburst(c, mx, my + 14, br.tw / 2 + 24, br.fs + 12)
            text_on_curve(c, tp, br.text, br.font, br.fs, 8, darker(br.color, 0.8))
            if br.icon_rect:
                r = br.icon_rect
                draw_icon(c, br.icon, r[0], r[1], r[2] - r[0])
        else:   # boxes: dark trunk, coloured label box
            ribbon(c, pts, 28, 12, HexColor('#263238'))
            x0, y0, x1, y1 = br.box
            c.setFillColor(HexColor('#FFEB3B') if br.highlight else col)
            c.setStrokeColor(HexColor('#263238'))
            c.setLineWidth(2.5)
            c.roundRect(x0, y0, x1 - x0, y1 - y0, 12, stroke=1, fill=1)
            c.setFillColor(HexColor('#263238') if br.highlight else white)
            tl = x0 + 13 + (br.isz + 6 if br.icon and br.side < 0 else 0)
            draw_text(c, tl, (y0 + y1) / 2 - br.fs * 0.35, br.text, br.font, br.fs)
            if br.icon:
                ix = x1 - 6 - br.isz if br.side > 0 else x0 + 6
                draw_icon(c, br.icon, ix, (y0 + y1) / 2 - br.isz / 2, br.isz)
        for k in br.kids:
            draw_sub(c, k, br.attach[0], br.attach[1], style)
    R = centre['R']
    if style == 'organic':
        c.setFillColor(HexColor('#FFFFFF'))
        c.setStrokeColor(HexColor('#FFD54F'))
        c.setLineWidth(6)
        c.circle(0, 0, R, stroke=1, fill=1)
    else:
        x0, y0, x1, y1 = centre['rect']
        c.setFillColor(HexColor('#FFF8E1'))
        c.setStrokeColor(HexColor('#263238'))
        c.setLineWidth(5)
        c.roundRect(x0 - 6, y0 - 6, x1 - x0 + 12, y1 - y0 + 12, 26, stroke=1, fill=1)
    y = centre['h'] / 2
    if centre['icon']:
        draw_icon(c, centre['icon'], -centre['isz'] / 2, y - centre['isz'], centre['isz'])
        y -= centre['isz'] + 4
    c.setFillColor(HexColor('#263238'))
    for l in centre['lines']:
        y -= centre['fs']
        draw_centred(c, 0, y + 4, l, centre_font, centre['fs'])
        y -= centre['fs'] * 0.15


def compute_links(mp, branches):
    out = []
    links = mp.get('links') or []
    if not links:
        return out
    index = {}
    for br in branches:
        if br.box:
            index[br.label.lower()] = br.box
        else:
            x, y = bez(*br.pts, 0.55)
            index[br.label.lower()] = (x - 14, y - 14, x + 14, y + 14)
        for k in br.kids:
            for n in k.all():
                index.setdefault(n.label.lower(), n.rect())
    for ln in links:
        ra, rb = index.get(str(ln.get('from', '')).lower()), index.get(str(ln.get('to', '')).lower())
        if not ra or not rb:
            print('Nie znaleziono węzła dla powiązania:', ln.get('from'), '→', ln.get('to'))
            continue
        a = ((ra[0] + ra[2]) / 2, (ra[1] + ra[3]) / 2)
        b = ((rb[0] + rb[2]) / 2, (rb[1] + rb[3]) / 2)
        mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        dx, dy = b[0] - a[0], b[1] - a[1]
        nx, ny = -dy * 0.15, dx * 0.15
        if (mx + nx) ** 2 + (my + ny) ** 2 < mx ** 2 + my ** 2:   # bow away from the centre
            nx, ny = -nx, -ny
        ctrl = (mx + nx, my + ny)
        q1 = (a[0] + (ctrl[0] - a[0]) * 0.66, a[1] + (ctrl[1] - a[1]) * 0.66)
        q2 = (b[0] + (ctrl[0] - b[0]) * 0.66, b[1] + (ctrl[1] - b[1]) * 0.66)
        def inside(pt, r, pad=3):
            return r[0] - pad <= pt[0] <= r[2] + pad and r[1] - pad <= pt[1] <= r[3] + pad
        full = (a, q1, q2, b)
        t0 = next((i / 100 for i in range(101) if not inside(bez(*full, i / 100), ra)), 0)
        t1 = next((i / 100 for i in range(100, -1, -1) if not inside(bez(*full, i / 100), rb)), 1)
        if t1 - t0 < 0.1:
            continue
        # sub-curve between t0 and t1 (approximate by resampling control points)
        a, b = bez(*full, t0), bez(*full, t1)
        ta, tb = bez_tan(*full, t0), bez_tan(*full, t1)
        k = (t1 - t0) / 3
        q1 = (a[0] + ta[0] * k, a[1] + ta[1] * k)
        q2 = (b[0] - tb[0] * k, b[1] - tb[1] * k)
        out.append(dict(pts=(a, q1, q2, b), label=ln.get('label'), both=ln.get('both', True)))
    return out


ORANGE = '#FF7043'


def draw_link_lines(c, links):
    for ln in links:
        a, q1, q2, b = ln['pts']
        c.setStrokeColor(HexColor(ORANGE))
        c.setLineWidth(2.2)
        c.setDash(6, 4)
        p = c.beginPath()
        p.moveTo(*a)
        p.curveTo(*q1, *q2, *b)
        c.drawPath(p, stroke=1, fill=0)
        c.setDash()
        ends = [(b, q2), (a, q1)] if ln['both'] else [(b, q2)]
        for (px, py), (qx, qy) in ends:
            ang = math.atan2(py - qy, px - qx)
            c.setFillColor(HexColor(ORANGE))
            p = c.beginPath()
            p.moveTo(px, py)
            p.lineTo(px - 12 * math.cos(ang - 0.4), py - 12 * math.sin(ang - 0.4))
            p.lineTo(px - 12 * math.cos(ang + 0.4), py - 12 * math.sin(ang + 0.4))
            p.close()
            c.drawPath(p, stroke=0, fill=1)


def draw_link_labels(c, links):
    for ln in links:
        if not ln['label']:
            continue
        lx, ly = bez(*ln['pts'], 0.5)
        w = tw(ln['label'], 'Hand-Bold', 13) + 14
        c.setFillColor(HexColor('#FFFFFF'))
        c.setStrokeColor(HexColor(ORANGE))
        c.setLineWidth(1.2)
        c.roundRect(lx - w / 2, ly - 9, w, 21, 9, stroke=1, fill=1)
        c.setFillColor(HexColor('#BF360C'))
        draw_centred(c, lx, ly - 3, ln['label'], 'Hand-Bold', 13)


def place_decor(mp, placed, bbox):
    """Find free spots (corners first) for big decorative pictures."""
    out, size = [], 80
    x0, y0, x1, y1 = bbox
    cands = [(gx, gy) for gx in range(int(x0), int(x1 - size), 16) for gy in range(int(y0), int(y1 - size), 16)]
    cands.sort(key=lambda p: -((p[0] + size / 2) ** 2 + (p[1] + size / 2) ** 2))
    for emo in mp.get('decor') or []:
        ip = icon_path(emo)
        if not ip:
            continue
        for gx, gy in cands:
            r = (gx, gy, gx + size, gy + size)
            if not any(overlap(r, q, 10) for q in placed):
                out.append((ip, r))
                placed.append(r)
                break
    return out


# ------------------------------------------------------------------ classic (left/right balanced tree)
def layout_classic(mp, fontset, rnd):
    main_font, sub_font, centre_font = fontset
    palette = list(mp.get('palette') or rnd.choice(PALETTES))
    nodes = []
    for i, b in enumerate(mp.get('branches', [])):
        col = b.get('color') or palette[i % len(palette)]
        n = Node({'label': b.get('label', ''), 'icon': b.get('icon')}, 2, col, main_font, False)
        n.fs = 17
        n.isz = 32 if n.icon else 0
        n.lines = textwrap.wrap(n.label, 18) or ['']
        n.text_w = max(tw(l, main_font, n.fs) for l in n.lines)
        n.w = n.text_w + (n.isz + 6 if n.icon else 0) + 8
        n.h_self = max(len(n.lines) * n.fs * 1.2 + 6, n.isz + 4)
        n.children = [Node(c, 3, col, sub_font, False) for c in b.get('children', []) or []]
        nodes.append(n)
    for n in nodes:
        n.measure()
    total = sum(n.h for n in nodes)
    right, acc = [], 0
    for n in nodes:
        if acc < total / 2 or not right:
            right.append(n)
            acc += n.h
        else:
            break
    left = nodes[len(right):][::-1]
    ctext = mp.get('center') or mp.get('title', '')
    cfs = 20
    clines = textwrap.wrap(ctext, 18) or ['']
    cw = max(tw(l, centre_font, cfs) for l in clines)
    cicon = icon_path(mp.get('icon'))
    rx = max(cw / 2 + 26, 90)
    ry = (len(clines) * cfs * 1.2 + (60 if cicon else 0)) / 2 + 22
    for side, group in ((1, right), (-1, left)):
        tot = sum(n.h for n in group) + 26 * max(0, len(group) - 1)
        top = tot / 2
        for n in group:
            cy = top - n.h / 2
            n.place(side * (rx + 70 + 0.18 * abs(cy)), cy, side)
            top -= n.h + 26
    rects = [(-rx, -ry, rx, ry)]
    for n in nodes:
        rects += [m.rect() for m in n.all()]
    return dict(nodes=nodes, rx=rx, ry=ry, clines=clines, cfs=cfs, cicon=cicon), rects


def draw_classic(c, L, fontset):
    main_font, sub_font, centre_font = fontset
    for n in L['nodes']:
        col = HexColor(n.color)
        sx, sy = n.side * L['rx'] * 0.82, n.y * 0.12
        dx = (n.x_in - sx) * 0.5
        ribbon(c, [(sx, sy), (sx + dx, sy), (n.x_in - dx, n.y), (n.x_in, n.y)], 16, 6, col)
        c.setStrokeColor(col)
        c.setLineWidth(6)
        c.setLineCap(1)
        c.line(n.x_in, n.y, n.x_out, n.y)
        tl = n.x_in + 4 if n.side > 0 else n.x_out + 4 + (n.isz + 6 if n.icon else 0)
        base = n.y + 6
        for i, line in enumerate(reversed(n.lines)):
            c.setFillColor(darker(n.color))
            draw_text(c, tl, base + i * n.fs * 1.2, line, main_font, n.fs)
        if n.icon:
            ix = n.x_in + 4 + n.text_w + 6 if n.side > 0 else n.x_out + 4
            draw_icon(c, n.icon, ix, base - 2, n.isz)
        for ch in n.children:
            draw_sub(c, ch, n.x_out, n.y, 'classic')
    rx, ry = L['rx'], L['ry']
    c.setFillColor(HexColor('#FFFFFF'))
    c.setStrokeColor(HexColor('#37474F'))
    c.setLineWidth(3)
    c.ellipse(-rx, -ry, rx, ry, stroke=1, fill=1)
    y = ry - 18
    if L['cicon']:
        draw_icon(c, L['cicon'], -27, y - 54, 54)
        y -= 60
    c.setFillColor(HexColor('#263238'))
    for l in L['clines']:
        y -= L['cfs']
        draw_centred(c, 0, y, l, centre_font, L['cfs'])
        y -= L['cfs'] * 0.2


# ------------------------------------------------------------------ page
def mnemonic_cols(m):
    cols = []
    if m.get('acronym'):
        cols.append(('🔤', 'Akronim', esc(m['acronym'])))
    if m.get('rhyme'):
        cols.append(('🎵', 'Rymowanka', esc(m['rhyme']).replace('\n', '<br/>')))
    if m.get('story'):
        cols.append(('📖', 'Historyjka', esc(m['story']).replace('\n', '<br/>')))
    for key, emo, title in (('associations', '🔗', 'Skojarzenia'), ('questions', '❓', 'Sprawdź się')):
        if m.get(key):
            v = m[key] if isinstance(m[key], list) else [m[key]]
            cols.append((emo, title, '<br/>'.join('• ' + esc(x) for x in v)))
    return cols


def esc(s):
    return str(s).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def glossary_block(entries, page_w):
    """Glossary panel: entries flow into 2-3 balanced columns."""
    items = []
    for e in entries:
        if isinstance(e, dict):
            term, d = e.get('term', ''), e.get('def') or e.get('definition', '')
        else:
            term, d = (str(e).split(':', 1) + [''])[:2]
        if term:
            items.append((str(term).strip(), str(d).strip()))
    if not items:
        return None
    ncol = 3 if len(items) >= 9 or page_w > 1300 else 2
    inner = page_w - 2 * MARGIN - 24
    col_w = (inner - 16 * (ncol - 1)) / ncol
    st = ParagraphStyle('g', fontName='MM', fontSize=9.8, leading=12.6, textColor=HexColor('#263238'), spaceAfter=4)
    paras = []
    for t, d in items:
        p = Paragraph(f'<b>{esc(t)}</b>' + (f' — {esc(d)}' if d else ''), st)
        _, h = p.wrap(col_w, 10000)
        paras.append((p, h + 4))
    # greedy balanced split keeping order
    total = sum(h for _, h in paras)
    target = total / ncol
    cols, cur, acc = [], [], 0
    for p, h in paras:
        if cur and acc + h / 2 > target and len(cols) < ncol - 1:
            cols.append(cur)
            cur, acc = [], 0
        cur.append((p, h))
        acc += h
    cols.append(cur)
    body_h = max(sum(h for _, h in col) for col in cols)
    return dict(cols=cols, col_w=col_w, h=body_h + 52, n=len(items))


def draw_glossary(c, g, y0, page_w):
    colr = '#5E35B1'
    c.setFillColor(tint(colr, 0.93))
    c.setStrokeColor(HexColor(colr))
    c.setLineWidth(1.5)
    c.roundRect(MARGIN, y0, page_w - 2 * MARGIN, g['h'] - 10, 10, stroke=1, fill=1)
    ip = icon_path('📚')
    top = y0 + g['h'] - 10
    if ip:
        draw_icon(c, ip, MARGIN + 10, top - 30, 22)
    c.setFillColor(darker(colr))
    draw_text(c, MARGIN + 38, top - 23, f"Słowniczek pojęć ({g['n']})", 'MM-Bold', 12)
    x = MARGIN + 12
    for col in g['cols']:
        y = top - 40
        for p, h in col:
            p.drawOn(c, x, y - h + 4)
            y -= h
        x += g['col_w'] + 16


def render_summary(c, mp, book, page_no):
    """Chapter summary on its own A4 page(s), placed right before the chapter's map.
    Returns the number of pages used."""
    from reportlab.platypus import Frame, KeepTogether, Spacer
    W, H = 595, 842
    m = 54
    base = ParagraphStyle('s', fontName='MM', fontSize=11, leading=16.5, textColor=HexColor('#263238'),
                          spaceAfter=8, alignment=4)
    head = ParagraphStyle('h', fontName='MM-Bold', fontSize=12.5, leading=16, textColor=HexColor('#5E35B1'),
                          spaceBefore=6, spaceAfter=6)
    pt = ParagraphStyle('p', parent=base, leftIndent=14, bulletIndent=2, spaceAfter=4, alignment=0)
    text = mp['summary'] if isinstance(mp['summary'], str) else '\n\n'.join(mp['summary'])
    story = [Paragraph(esc(par).replace('\n', '<br/>'), base) for par in text.split('\n\n') if par.strip()]
    if mp.get('key_points'):
        story.append(Spacer(1, 6))
        story.append(Paragraph('Najważniejsze wnioski', head))
        story += [Paragraph(esc(k), pt, bulletText='✔') for k in mp['key_points']]
    words = len(text.split())
    pages = 0
    while story or pages == 0:
        c.setPageSize((W, H))
        c.setFillColor(HexColor('#FFFDF7'))
        c.rect(0, 0, W, H, stroke=0, fill=1)
        top = H - m
        if pages == 0:
            ip = icon_path(mp.get('icon'))
            if ip:
                draw_icon(c, ip, m, top - 44, 44)
            c.setFillColor(HexColor('#78909C'))
            draw_text(c, m + (54 if ip else 0), top - 12, 'Streszczenie', 'MM-Bold', 11)
            c.setFillColor(HexColor('#37474F'))
            title_lines = textwrap.wrap(mp.get('title', ''), 52) or ['']
            y = top - 32
            for l in title_lines:
                draw_text(c, m + (54 if ip else 0), y, l, 'MM-Bold', 17)
                y -= 21
            c.setFillColor(HexColor('#90A4AE'))
            draw_text(c, m + (54 if ip else 0), y - 2,
                      f"{mp.get('subtitle', '')}{' · ' if mp.get('subtitle') else ''}ok. {max(1, round(words / 200))} min czytania",
                      'MM', 9.5)
            top = y - 22
            c.setStrokeColor(HexColor('#FFD54F'))
            c.setLineWidth(3)
            c.line(m, top + 6, W - m, top + 6)
        f = Frame(m, m + 14, W - 2 * m, top - m - 14, leftPadding=0, rightPadding=0, topPadding=6, bottomPadding=0)
        f.addFromList(story, c)
        c.setFillColor(HexColor('#90A4AE'))
        draw_text(c, m, m - 14, f"{book.get('title', '')} · {book.get('author', '')}", 'MM', 8)
        tail = str(page_no + pages)
        draw_text(c, W - m - tw(tail, 'MM', 8), m - 14, tail, 'MM', 8)
        if pages == 0:
            key = f's{page_no}'
            c.bookmarkPage(key)
            c.addOutlineEntry('Streszczenie: ' + mp.get('title', ''), key, level=0)
        c.showPage()
        pages += 1
        if pages > 6:
            break
    return pages


def render_map(c, mp, book, page_no, map_index):
    style = mp.get('style') or ('organic' if map_index % 3 != 2 else 'boxes')
    if style not in ('organic', 'boxes', 'classic'):
        style = 'organic'
    font_key = mp.get('font') or {'organic': 'hand', 'boxes': 'comic', 'classic': 'sans'}[style]
    fontset = FONTSETS.get(font_key, FONTSETS['hand'])
    seed = int(hashlib.md5((mp.get('title', '') + str(map_index)).encode()).hexdigest()[:8], 16)
    rnd = random.Random(seed)

    branches, centre, L = [], None, None
    if style == 'classic':
        L, placed = layout_classic(mp, fontset, rnd)
    else:
        centre, branches, placed = layout_radial(mp, style, fontset, rnd)
    xs = [r[0] for r in placed] + [r[2] for r in placed]
    ys = [r[1] for r in placed] + [r[3] for r in placed]
    links = compute_links(mp, branches) if branches else []
    for curve in [br.pts for br in branches] + [ln['pts'] for ln in links]:
        for t in range(11):
            x, y = bez(*curve, t / 10)
            xs.append(x)
            ys.append(y)
    bbox = [min(xs) - 10, min(ys) - 10, max(xs) + 10, max(ys) + 10]
    decor = []
    if mp.get('decor'):
        decor = place_decor(mp, list(placed), (bbox[0] - 40, bbox[1] - 40, bbox[2] + 40, bbox[3] + 40))
        for _, r in decor:
            bbox = [min(bbox[0], r[0]), min(bbox[1], r[1]), max(bbox[2], r[2]), max(bbox[3], r[3])]
    mx0, my0, mx1, my1 = bbox
    map_w, map_h = mx1 - mx0, my1 - my0

    header_h = 46
    page_w = max(map_w + 2 * MARGIN, 842)
    cols = mnemonic_cols(mp.get('mnemonic') or {})
    pstyle = ParagraphStyle('m', fontName='MM', fontSize=10.5, leading=14, textColor=HexColor('#263238'))
    paras, panel_h = [], 0
    if cols:
        col_w = (page_w - 2 * MARGIN - 12 * (len(cols) - 1)) / len(cols)
        for emo, title, html in cols:
            p = Paragraph(html, pstyle)
            _, h = p.wrap(col_w - 16, 10000)
            paras.append((emo, title, p, h))
        panel_h = max(h for *_, h in paras) + 48
    footer_h = 22
    gloss = glossary_block(mp.get('glossary') or [], page_w)
    gloss_h = gloss['h'] if gloss else 0
    footer_h += gloss_h
    page_h = max(header_h + map_h + panel_h + footer_h + 2 * MARGIN, 595)
    c.setPageSize((page_w, page_h))
    c.setFillColor(HexColor('#FFFDF7'))
    c.rect(0, 0, page_w, page_h, stroke=0, fill=1)
    c.setFillColor(HexColor('#37474F'))
    draw_text(c, MARGIN, page_h - MARGIN - 14, mp.get('title', ''), 'MM-Bold', 18)
    if mp.get('subtitle'):
        c.setFillColor(HexColor('#78909C'))
        draw_text(c, MARGIN, page_h - MARGIN - 32, mp['subtitle'], 'MM', 11)

    ox = page_w / 2 - (mx0 + mx1) / 2
    oy = ((page_h - MARGIN - header_h) + (MARGIN + footer_h + panel_h)) / 2 - (my0 + my1) / 2
    c.saveState()
    c.translate(ox, oy)
    for ip, r in decor:
        draw_icon(c, ip, r[0], r[1], r[2] - r[0])
    if style == 'classic':
        draw_classic(c, L, fontset)
    else:
        draw_link_lines(c, links)
        draw_radial(c, mp, style, centre, branches, fontset)
        draw_link_labels(c, links)
    c.restoreState()

    if paras:
        col_w = (page_w - 2 * MARGIN - 12 * (len(paras) - 1)) / len(paras)
        x, y0 = MARGIN, MARGIN + footer_h
        pal = PALETTES[0]
        for i, (emo, title, para, h) in enumerate(paras):
            colr = pal[(i * 3 + 1) % len(pal)]
            c.setFillColor(tint(colr, 0.9))
            c.setStrokeColor(HexColor(colr))
            c.setLineWidth(1.5)
            c.roundRect(x, y0, col_w, panel_h - 8, 10, stroke=1, fill=1)
            ip = icon_path(emo)
            if ip:
                draw_icon(c, ip, x + 8, y0 + panel_h - 36, 22)
            c.setFillColor(darker(colr))
            draw_text(c, x + 36, y0 + panel_h - 29, title, 'MM-Bold', 12)
            para.drawOn(c, x + 8, y0 + panel_h - 42 - h)
            x += col_w + 12

    if gloss:
        draw_glossary(c, gloss, MARGIN + 18, page_w)
    c.setFillColor(HexColor('#90A4AE'))
    draw_text(c, MARGIN, MARGIN - 8, f"{book.get('title', '')} · {book.get('author', '')}", 'MM', 8)
    tail = f'{page_no}  ·  Ikony: OpenMoji (CC BY-SA 4.0)'
    draw_text(c, page_w - MARGIN - tw(tail, 'MM', 8), MARGIN - 8, tail, 'MM', 8)
    key = f'm{page_no}'
    c.bookmarkPage(key)
    c.addOutlineEntry(mp.get('title', f'Mapa {page_no}'), key, level=0)
    c.showPage()


def load(src):
    if os.path.isdir(src):
        data = {'maps': []}
        meta = os.path.join(src, '..', 'book.json')
        if os.path.exists(meta):
            b = json.load(open(meta, encoding='utf-8'))
            data['title'], data['author'] = b.get('title', ''), b.get('author', '')
        for fn in sorted(f for f in os.listdir(src) if f.endswith('.json')):
            d = json.load(open(os.path.join(src, fn), encoding='utf-8'))
            if 'maps' in d:
                data['maps'] += d['maps']
                data.setdefault('title', d.get('title', ''))
            else:
                data['maps'].append(d)
        return data
    return json.load(open(src, encoding='utf-8'))


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    data = load(sys.argv[1])
    if not data.get('maps'):
        sys.exit('Brak map do narysowania.')
    c = canvas.Canvas(sys.argv[2])
    c.setTitle(f"Mapy myśli – {data.get('title', '')}")
    c.setAuthor(data.get('author', ''))
    page = 1
    for i, mp in enumerate(data['maps']):
        if mp.get('summary'):
            page += render_summary(c, mp, data, page)
        render_map(c, mp, data, page, i)
        page += 1
    c.showOutline()
    c.save()
    print(f"Zapisano {len(data['maps'])} map do {sys.argv[2]}")
    if MISSING:
        print('Brak ikon dla (pominięte):', ' '.join(sorted(MISSING)))


if __name__ == '__main__':
    main()
