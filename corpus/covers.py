# -*- coding: utf-8 -*-
"""Asarlar uçun avtomatik muqova (SVG). Rasm fayllari kerak emas."""
import math
import textwrap
import zlib

from django.utils.html import escape

# (fon, ikkinçi fon, naqş rangi, yozuv rangi)
PALETTES = [
    ("#12355b", "#1d5c8f", "#f2c14e", "#fdf6e3"),   # Samarqand zangori
    ("#7a2e1d", "#b5532f", "#f4d58d", "#fff4e0"),   # sopol / terrakota
    ("#1f4d3a", "#2f7a5a", "#e9c46a", "#f6fff8"),   # zumrad
    ("#3b2a63", "#5d4896", "#f7b267", "#f8f4ff"),   # binafşa
    ("#263238", "#455a64", "#80cbc4", "#f1f8f9"),   # kulrang-firuza
    ("#6b1d3a", "#a23b61", "#ffd6a5", "#fff5f7"),   # anor
]


def palette_for(title):
    return PALETTES[zlib.crc32((title or "").encode("utf-8")) % len(PALETTES)]


def _star(cx, cy, r, color, opacity):
    """Sekkiz uçli yulduz (ikki aylantirilgan kvadrat) — özbek naqşlarining asosiy elementi."""
    pts = []
    for k in range(16):
        ang = math.pi / 8 * k - math.pi / 2
        rad = r if k % 2 == 0 else r * 0.62
        pts.append("%.1f,%.1f" % (cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
    return '<polygon points="%s" fill="none" stroke="%s" stroke-opacity="%s" stroke-width="1.4"/>' % (
        " ".join(pts), color, opacity)


def _title_lines(title):
    clean = (title or "").replace("_", " ").strip()
    lines = textwrap.wrap(clean, width=13) or [""]
    return lines[:4]


def cover_svg(title, year=None, genre=""):
    bg1, bg2, accent, ink = palette_for(title)
    parts = []
    parts.append('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 400" width="300" height="400">')
    parts.append('<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
                 '<stop offset="0" stop-color="%s"/><stop offset="1" stop-color="%s"/></linearGradient></defs>' % (bg1, bg2))
    parts.append('<rect width="300" height="400" fill="url(#g)"/>')
    # naqş: yulduzlar tarmoği
    for row in range(6):
        for col in range(5):
            cx = 30 + col * 60 + (30 if row % 2 else 0)
            cy = 30 + row * 52
            parts.append(_star(cx, cy, 24, accent, "0.28"))
    # markaziy qalqon
    parts.append('<rect x="22" y="22" width="256" height="356" fill="none" stroke="%s" stroke-width="2.5"/>' % accent)
    parts.append('<rect x="30" y="30" width="240" height="340" fill="none" stroke="%s" stroke-opacity=".55" stroke-width="1"/>' % accent)
    parts.append('<rect x="40" y="120" width="220" height="150" rx="6" fill="%s" fill-opacity=".86"/>' % bg1)
    parts.append(_star(150, 92, 30, accent, "1"))
    parts.append('<circle cx="150" cy="92" r="6" fill="%s"/>' % accent)
    # sarlavha
    lines = _title_lines(title)
    size = 30 if max(len(l) for l in lines) <= 11 else 26
    if len(lines) >= 4:
        size = 21
    y0 = 195 - (len(lines) - 1) * (size * 0.6)
    for i, ln in enumerate(lines):
        parts.append('<text x="150" y="%.1f" text-anchor="middle" font-family="Georgia, \'Times New Roman\', serif" '
                     'font-size="%d" font-weight="bold" fill="%s">%s</text>' % (y0 + i * size * 1.2, size, ink, escape(ln)))
    sub = " · ".join(x for x in [genre, str(year) if year else ""] if x)
    if sub:
        parts.append('<text x="150" y="255" text-anchor="middle" font-family="Georgia, serif" font-size="14" '
                     'fill="%s" fill-opacity=".85">%s</text>' % (accent, escape(sub)))
    parts.append('<text x="150" y="338" text-anchor="middle" font-family="Georgia, serif" font-size="20" '
                 'letter-spacing="2" fill="%s">ĞAFUR ĞULOM</text>' % ink)
    parts.append('<line x1="90" y1="350" x2="210" y2="350" stroke="%s" stroke-width="1.5"/>' % accent)
    parts.append("</svg>")
    return "".join(parts)
