#!/usr/bin/env python3
"""
THE SUNDAY ALMANAC - World Edition - Sunday 29 November 2026
============================================================
Builds a 1024x1024 museum-grade illustrated broadsheet front page (entry.png)
rendered with headless Playwright Chromium. ZERO network: the three woff2
fonts and the world map path data are read from ./assets at build time and
embedded as base64 data URIs.

S6 clean 4-band architecture: masthead, 4-story hero triad, 520px world map
with 12 large pins + four 47px regional briefs, and eight 14px-headline
illustrated hard-news cards. Every dispatch carries a status+source badge
and an explicit 29 Nov date-check. All stories verified Sunday 29 November
2026 UTC (BBC / Guardian / AJ / F24 / DW / NPR / ABC AU / CNA / NYT RSS).
"""
import base64, json, math, pathlib
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent
ASSETS = ROOT / "assets"
BUILD = ROOT / "build"
BUILD.mkdir(exist_ok=True)
OUT_PNG = ROOT / "entry.png"
PREVIEW = pathlib.Path("/tmp/news29_s6_preview_300.png")

W, H = 1024, 1024

# ---------------------------------------------------------------- palette --
BG      = "#F4EFE4"   # warm archival newsprint
INK     = "#141210"   # ink
INK2    = "#3E382F"   # secondary ink
RULE    = "#C9BFA9"   # hairlines
CRIMSON = "#B8231E"
COBALT  = "#1B4D7A"
GOLD    = "#C69128"
EMERALD = "#1E6B45"
OCEAN   = "#E7ECEE"
LANDC   = "#DDD7C5"
BORDC   = "#B9AF96"
WHITE   = "#FFFFFF"

def b64font(name):
    return base64.b64encode((ASSETS / (name + "-latin.woff2")).read_bytes()).decode()

FACES = "".join(
    "@font-face{font-family:'%s';src:url(data:font/woff2;base64,%s) format('woff2');font-display:block;}"
    % (n, b64font(n)) for n in ("playfair", "franklin", "oswald"))

# ------------------------------------------------------------------- map ---
MAPDATA = json.loads((ASSETS / "map_paths.json").read_text())
LAND_PATH = MAPDATA["land"]
BORDERS_PATH = MAPDATA["borders"]

# Native map data spans x 0..464, y 5.9..246.1 (pseudo-cylindrical, y linear
# in latitude; verified against Africa/Iberia/Borneo/Australia anchors).
# Crop: y 22..190  =>  lat ~69.6N .. -42.7S  (all continents, no Antarctica)
MY0, MY1 = 22.0, 190.0
MAP_X, MAP_Y = 24.0, 450.0            # display position of map svg
MAP_H = 188.0
MS = MAP_H / (MY1 - MY0)              # 1.11905..
MAP_W = 520.0                         # native land spans 464 * MS = 519.24

def m2d(mx, my):
    """native map coords -> display coords inside the page"""
    return (MAP_X + mx * MS, MAP_Y + (my - MY0) * MS)

# City pin positions in native map coords. The crowded Europe cluster is
# nudged just enough for crisp r=7.5 badges; each label is hand-placed so no
# label or pin touches another at r=7.5.
PINS = [
    ("1",  "MADRID",          (227.1, 65.8), CRIMSON, (-10,  16, "end")),
    ("2",  "BERN",            (247.5, 59.5), COBALT,  ( 10,  27, "start")),
    ("3",  "BRUSSELS",        (251.5, 43.0), COBALT,  ( 10,  -9, "start")),
    ("4",  "UKRAINE",         (273.5, 53.5), CRIMSON, ( 10,  -3, "start")),
    ("5",  "ISRAEL",          (286.0, 82.0), CRIMSON, ( 12,   3, "start")),
    ("6",  "SAUDI",           (295.0, 97.0), CRIMSON, ( 12,   3, "start")),
    ("7",  "KENYA/LIBYA",     (284.5, 134.5), EMERALD, ( 12,   3, "start")),
    ("8",  "DHAKA/MYANMAR",   (346.8, 90.5), GOLD,    ( 10,  19, "start")),
    ("9",  "THE HAGUE/MANILA",(237.4, 48.7), COBALT,  (-10,  -9, "end")),
    ("10", "TAIPEI",          (384.8, 89.3), COBALT,  ( 10,  -9, "start")),
    ("11", "MELBOURNE",       (403.5, 181.3), EMERALD, (-10,  -9, "end")),
    ("12", "LA / QATAR",      (88.5, 75.2),  CRIMSON, (-10,  16, "end")),
]

STATUS_COLOR = {"OFFICIAL": EMERALD, "CONFIRMED": COBALT, "REPORTED": "#9A6B12",
                "CLAIMED": CRIMSON, "UNVERIFIED CLAIM": CRIMSON}
STATUS_BG = {"OFFICIAL": "#E4EFE8", "CONFIRMED": "#E3EAF1", "REPORTED": "#F2EAD9",
             "CLAIMED": "#F5E1DF", "UNVERIFIED CLAIM": "#F5E1DF"}

# ------------------------------------------------------------- svg helpers -
def star5(cx, cy, r, fill, stroke=None, sw=0.8):
    pts = []
    for i in range(10):
        ang = math.radians(-90 + i * 36)
        rr = r if i % 2 == 0 else r * 0.42
        pts.append("%.2f,%.2f" % (cx + rr * math.cos(ang), cy + rr * math.sin(ang)))
    st = ' stroke="%s" stroke-width="%s"' % (stroke, sw) if stroke else ""
    return '<polygon points="%s" fill="%s"%s/>' % (" ".join(pts), fill, st)

def eu_stars(cx, cy, R, r, fill):
    out = []
    for k in range(12):
        a = math.radians(k * 30 - 90)
        out.append(star5(cx + R * math.cos(a), cy + R * math.sin(a), r, fill))
    return "".join(out)

def svg_open(x, y, w, h, extra="", vh=None):
    vbh = h if vh is None else vh
    par = '' if vh is None else ' preserveAspectRatio="none"'
    return ('<svg class="abs" style="left:%gpx;top:%gpx%s" width="%g" height="%g" '
            'viewBox="0 0 %g %g"%s xmlns="http://www.w3.org/2000/svg">' % (x, y, extra, w, h, w, vbh, par))

def close_svg():
    return "</svg>"

def person(cx, ground_y, ink=INK, arm="down", ballot=False):
    """bold woodcut voter silhouette ~26px tall, feet on ground_y"""
    s = '<circle cx="%g" cy="%g" r="4.6" fill="%s"/>' % (cx, ground_y - 25.4, ink)
    s += '<path d="M%g,%g q0,-4 6.4,-4 q6.4,0 6.4,4 l1.6,14.5 h-16 z" fill="%s"/>' % (cx - 8, ground_y - 20, ink)
    s += '<rect x="%g" y="%g" width="4.6" height="6.5" fill="%s"/>' % (cx - 5.4, ground_y - 6, ink)
    s += '<rect x="%g" y="%g" width="4.6" height="6.5" fill="%s"/>' % (cx + 0.8, ground_y - 6, ink)
    if arm == "up":
        s += '<path d="M%g,%g L%g,%g" stroke="%s" stroke-width="3.2" stroke-linecap="round"/>' % (
            cx - 7, ground_y - 17, cx - 15, ground_y - 28, ink)
        if ballot:
            s += '<g transform="rotate(-18 %g %g)">' % (cx - 17, ground_y - 31)
            s += '<rect x="%g" y="%g" width="13" height="9" fill="%s" stroke="%s" stroke-width="1.4"/>' % (
                cx - 23.5, ground_y - 35.5, BG, ink)
            s += '<rect x="%g" y="%g" width="13" height="2.6" fill="%s"/>' % (cx - 23.5, ground_y - 32.4, CRIMSON)
            s += "</g>"
    return s

def lion(cx, base_y, ink=INK):
    """tiny heraldic lion statue silhouette"""
    s = '<path d="M%g,%g l0,-8.5 q0,-3.4 2.6,-4.4 l-0.6,-3 2.6,1.6 q0.8,-2.6 3.4,-2.6 q2.8,0 3.6,2.6 l2.8,-1.8 -0.8,3.4 q2.4,1.2 2.4,4.2 l0,8.5 z" fill="%s"/>' % (cx, base_y, ink)
    s += '<path d="M%g,%g q3,-2 5,-0.5" stroke="%s" stroke-width="1.3" fill="none" stroke-linecap="round"/>' % (cx + 12.6, base_y - 5.5, ink)
    return s

# ---------------------------------------------------------------- art: spain
def art_spain(x=24, y=236, w=418, h=130):
    s = [svg_open(x, y, w, h)]
    s.append('<rect x="0.75" y="0.75" width="%g" height="%g" fill="%s" stroke="%s" stroke-width="1.5"/>' % (w - 1.5, h - 1.5, BG, INK))
    # Spanish red-gold framing bands (top)
    s.append('<rect x="2.5" y="2.5" width="%g" height="7" fill="%s"/>' % (w - 5, CRIMSON))
    s.append('<rect x="2.5" y="9.5" width="%g" height="3.5" fill="%s"/>' % (w - 5, GOLD))
    # ground line + hatch
    s.append('<line x1="8" y1="113" x2="%g" y2="113" stroke="%s" stroke-width="2.2"/>' % (w - 8, INK))
    for gx in range(16, w - 10, 13):
        s.append('<line x1="%g" y1="124.5" x2="%g" y2="117" stroke="%s" stroke-width="1"/>' % (gx, gx - 6, INK))
    # ---- Cortes (Congress of Deputies) silhouette, left ----
    # flag pole + Spanish flag
    s.append('<line x1="55" y1="112" x2="55" y2="36" stroke="%s" stroke-width="2"/>' % INK)
    s.append('<rect x="56" y="38" width="17" height="11" fill="%s" stroke="%s" stroke-width="1"/>' % (CRIMSON, INK))
    s.append('<rect x="56" y="41.7" width="17" height="3.6" fill="%s"/>' % GOLD)
    # pediment + cornice
    s.append('<polygon points="62,68 148,68 105,42" fill="%s"/>' % INK)
    s.append('<rect x="58" y="66" width="94" height="6" fill="%s"/>' % INK)
    # colonnade block with parchment column slots
    s.append('<rect x="60" y="72" width="90" height="30" fill="%s"/>' % INK)
    for i in range(6):
        s.append('<rect x="%g" y="76" width="7.4" height="22" fill="%s"/>' % (66 + i * 13.4, BG))
    # steps + flanking lions on pedestals
    for i, (sx, swd) in enumerate([(56, 98), (52, 106), (48, 114)]):
        s.append('<rect x="%g" y="%g" width="%g" height="4" fill="%s"/>' % (sx, 102 + i * 4, swd, INK))
    for lx in (68, 132):
        s.append('<rect x="%g" y="94" width="13" height="8" fill="%s"/>' % (lx - 2, INK))
        s.append(lion(lx, 94))
    # ---- ballot box, centre-right ----
    s.append('<polygon points="232,60 284,60 280,54 236,54" fill="%s"/>' % INK)
    s.append('<rect x="228" y="60" width="60" height="42" fill="%s"/>' % INK)
    s.append('<rect x="248" y="55" width="22" height="4.5" fill="%s"/>' % CRIMSON)   # slot
    s.append('<rect x="228" y="82" width="60" height="7" fill="%s"/>' % GOLD)        # gold sash
    s.append('<circle cx="258" cy="85.5" r="5.2" fill="%s" stroke="%s" stroke-width="1.4"/>' % (CRIMSON, INK))  # rosette
    # ballot card dropping into slot
    s.append('<g transform="rotate(-16 259 42)">'
             '<rect x="252" y="36" width="14.5" height="10" fill="%s" stroke="%s" stroke-width="1.6"/>'
             '<rect x="252" y="39.4" width="14.5" height="3" fill="%s"/></g>' % (BG, INK, CRIMSON))
    s.append('<line x1="277" y1="40" x2="283" y2="44" stroke="%s" stroke-width="1.4"/>' % INK)
    s.append('<line x1="280" y1="34" x2="286" y2="38" stroke="%s" stroke-width="1.4"/>' % INK)
    # ---- queue of voters from the right ----
    s.append(person(322, 113, arm="up", ballot=True))
    s.append(person(352, 113))
    s.append(person(378, 113))
    s.append(person(400, 113))
    s.append('<line x1="336" y1="86" x2="344" y2="86" stroke="%s" stroke-width="1.3"/>' % INK)
    s.append('<line x1="362" y1="86" x2="370" y2="86" stroke="%s" stroke-width="1.3"/>' % INK)
    s.append(close_svg())
    return "".join(s)

# ---------------------------------------------------------------- art: space
def art_space(x=456, y=224, w=292, h=132):
    # h 132 keeps a crisp 6px breathing gap above the caption below the border;
    # the whole starfield is lifted 12px inside the frame.
    s = [svg_open(x, y, w, h)]
    s.append('<rect x="0.75" y="0.75" width="%g" height="%g" fill="%s" stroke="%s" stroke-width="1.5"/>' % (w - 1.5, h - 1.5, COBALT, INK))
    s.append('<g transform="translate(0,-12)">')
    # scattered stars
    for (sx, sy, r) in [(24, 88, 1.6), (60, 118, 1.2), (96, 60, 1.4), (120, 30, 1.1), (150, 108, 1.3),
                        (176, 44, 1.5), (210, 118, 1.2), (236, 96, 1.5), (262, 66, 1.2), (278, 112, 1.4),
                        (36, 132, 1.1), (132, 126, 1.2), (250, 34, 1.1), (196, 22, 1.3)]:
        s.append('<circle cx="%g" cy="%g" r="%g" fill="%s" opacity="0.9"/>' % (sx, sy, r, GOLD))
    # four-point sparkles
    for (sx, sy, r) in [(80, 26, 4), (252, 120, 4.5), (36, 64, 3.5)]:
        s.append('<polygon points="%g,%g %g,%g %g,%g %g,%g" fill="%s"/>' % (sx, sy - r, sx + r * .32, sy, sx, sy + r, sx - r * .32, sy, GOLD))
        s.append('<polygon points="%g,%g %g,%g %g,%g %g,%g" fill="%s"/>' % (sx - r, sy, sx, sy + r * .32, sx + r, sy, sx, sy - r * .32, GOLD))
    # EU emblem: ring of 12 gold stars
    s.append(eu_stars(46, 34, 16.5, 3.4, GOLD))
    # crescent moon
    s.append('<circle cx="262" cy="26" r="9" fill="%s"/>' % BG)
    s.append('<circle cx="266" cy="23" r="8" fill="%s"/>' % COBALT)
    # ground / ocean strip + launch pad
    s.append('<rect x="2.5" y="126" width="%g" height="15.5" fill="#16405F"/>' % (w - 5))
    s.append('<rect x="10" y="120" width="9" height="6" fill="%s"/>' % INK)
    s.append('<line x1="14.5" y1="120" x2="14.5" y2="100" stroke="%s" stroke-width="2"/>' % INK)
    s.append('<line x1="10" y1="106" x2="19" y2="112" stroke="%s" stroke-width="1.2"/>' % INK)
    s.append('<line x1="10" y1="112" x2="19" y2="106" stroke="%s" stroke-width="1.2"/>' % INK)
    # Ariane rocket at arc start
    s.append('<g transform="rotate(24 26 118)">'
             '<rect x="22.5" y="102" width="7" height="17" rx="3" fill="%s"/>'
             '<polygon points="22.5,104 26,95 29.5,104" fill="%s"/>'
             '<polygon points="22.5,116 18,122 22.5,119" fill="%s"/>'
             '<polygon points="29.5,116 34,122 29.5,119" fill="%s"/></g>' % (BG, INK, INK, INK))
    s.append('<polygon points="20,124 26,136 32,124" fill="%s" opacity="0.9"/>' % GOLD)
    # dashed launch arc up to the capsule
    s.append('<path d="M30,126 C92,124 150,110 206,86" stroke="%s" stroke-width="2" stroke-dasharray="7 5.5" fill="none"/>' % GOLD)
    # ---- crewed capsule rising (tilted) ----
    s.append('<g transform="rotate(16 196 54)">')
    s.append('<rect x="146" y="46" width="12" height="14" fill="%s"/>' % INK)                     # trunk
    s.append('<path d="M158,62 C158,42 172,30 188,30 C200,30 208,36 212,44 L212,62 Z" fill="%s" stroke="%s" stroke-width="1.6"/>' % (BG, INK))
    s.append('<rect x="158" y="54" width="54" height="6" fill="%s"/>' % GOLD)                     # gold band
    s.append('<circle cx="172" cy="44" r="4.6" fill="%s" stroke="%s" stroke-width="1.6"/>' % (COBALT, INK))
    s.append('<circle cx="190" cy="40" r="4.6" fill="%s" stroke="%s" stroke-width="1.6"/>' % (COBALT, INK))
    # flame beneath the capsule
    s.append('<path d="M166,64 C160,74 150,80 142,96 C152,92 158,96 164,92 C168,100 178,100 180,92 C186,96 192,92 196,84 C186,78 176,72 172,64 Z" fill="%s"/>' % GOLD)
    s.append('<path d="M168,66 C164,72 158,78 154,88 C160,84 166,86 172,82 C176,88 182,86 184,80 C178,74 172,70 172,66 Z" fill="%s"/>' % CRIMSON)
    s.append("</g>")
    s.append("</g>")   # end translate(0,-12) lift group
    s.append(close_svg())
    return "".join(s)

# ------------------------------------------------------------- art: knesset
def art_knesset(x=760, y=197, w=240, h=46):
    s = [svg_open(x, y, w, h)]
    # Knesset silhouette (left)
    s.append('<rect x="34" y="24" width="84" height="18" fill="%s"/>' % INK)
    s.append('<polygon points="38,24 62,7 86,24" fill="%s"/>' % INK)      # sloped roof wing
    s.append('<rect x="30" y="40" width="92" height="4" fill="%s"/>' % INK)
    for i in range(5):
        s.append('<rect x="%g" y="29" width="6.6" height="9" fill="%s"/>' % (41 + i * 15.2, BG))
    # Israeli flag
    s.append('<line x1="18" y1="44" x2="18" y2="8" stroke="%s" stroke-width="1.8"/>' % INK)
    s.append('<rect x="19" y="10" width="14" height="10" fill="%s" stroke="%s" stroke-width="1"/>' % (WHITE, INK))
    s.append('<rect x="19" y="12.4" width="14" height="1.8" fill="%s"/>' % COBALT)
    s.append('<rect x="19" y="16.6" width="14" height="1.8" fill="%s"/>' % COBALT)
    s.append('<polygon points="26,12.6 23.6,17.2 28.4,17.2" fill="none" stroke="%s" stroke-width="1"/>' % COBALT)
    s.append('<polygon points="26,17.4 23.6,12.8 28.4,12.8" fill="none" stroke="%s" stroke-width="1"/>' % COBALT)
    # rotation arrows (right)
    s.append('<path d="M148,9 A26,20 0 0 1 200,15" stroke="%s" stroke-width="2" fill="none"/>' % INK)
    s.append('<polygon points="200,15 192,10 194,19" fill="%s"/>' % INK)
    s.append('<path d="M204,38 A26,20 0 0 1 152,36" stroke="%s" stroke-width="2" fill="none"/>' % INK)
    s.append('<polygon points="152,36 160,31 158,40" fill="%s"/>' % INK)
    # clasped hands
    s.append('<rect x="146" y="22" width="17" height="9" rx="2.5" fill="%s"/>' % GOLD)
    s.append('<rect x="189" y="22" width="17" height="9" rx="2.5" fill="%s"/>' % INK)
    for i, c in enumerate([GOLD, INK, GOLD, INK, GOLD]):
        s.append('<rect x="%g" y="21" width="4.6" height="11" rx="1.5" fill="%s" stroke="%s" stroke-width="0.7"/>' % (164 + i * 5.2, c, INK))
    s.append(close_svg())
    return "".join(s)

# --------------------------------------------------------------- art: quake
def art_quake(x=760, y=340, w=240, h=46):
    s = [svg_open(x, y, w, h)]
    # seismograph strip with spike (left)
    s.append('<rect x="14" y="10" width="64" height="11" fill="%s" stroke="%s" stroke-width="1.5"/>' % (WHITE, INK))
    s.append('<path d="M17,15.5 h9 l3,-6 3,11 3,-11 3,11 3,-6 h9 l2,-3 3,3 h16" stroke="%s" stroke-width="1.9" fill="none"/>' % CRIMSON)
    s.append('<circle cx="44" cy="34" r="11" fill="none" stroke="%s" stroke-width="2"/>' % INK)
    s.append('<circle cx="44" cy="34" r="3" fill="%s"/>' % INK)
    s.append('<line x1="44" y1="23" x2="44" y2="21" stroke="%s" stroke-width="2"/>' % INK)
    s.append('<line x1="14" y1="44" x2="82" y2="44" stroke="%s" stroke-width="1.6"/>' % INK)
    # LAX tower (right)
    s.append('<rect x="150" y="20" width="7" height="24" fill="%s"/>' % INK)
    s.append('<polygon points="146,20 155,20 154,13 147,15" fill="%s"/>' % INK)
    s.append('<line x1="130" y1="44" x2="212" y2="44" stroke="%s" stroke-width="1.6"/>' % INK)
    # aborted-landing dashed path bending upward
    s.append('<path d="M158,16 C176,26 192,30 208,24" stroke="%s" stroke-width="2" stroke-dasharray="5 4" fill="none"/>' % CRIMSON)
    s.append('<polygon points="208,24 200,21 202,29" fill="%s"/>' % CRIMSON)
    # jet climbing out
    s.append('<g transform="translate(196,8) rotate(-24)">'
             '<polygon points="0,16 30,0 38,4 34,12 6,19" fill="%s"/>'
             '<polygon points="6,16 -2,6 8,10" fill="%s"/>'
             '<polygon points="14,11 30,3 28,9" fill="%s"/>'
             '<polygon points="30,0 33,-5 36,2" fill="%s"/></g>' % (INK, INK, INK, INK))
    s.append('<path d="M206,12 q-2,5 -6,7" stroke="%s" stroke-width="1.4" fill="none" stroke-dasharray="3 3"/>' % INK)
    s.append(close_svg())
    return "".join(s)

# ---------------------------------------------------------- art: taiwan
# Ballot box + final tally + Taiwan island, all one crisp 46px-high vignette.
def art_taiwan(x=24, y=706, w=235, h=46):
    s = [svg_open(x, y, w, h)]
    # Taiwan island (bold woodcut leaf shape), with a white sun mark
    s.append('<path d="M31,4 C40,5 47,12 47,21 C47,31 41,40 31,44 C25,40 25,32 27,24 C28,15 28,8 31,4 Z" '
             'fill="%s" stroke="%s" stroke-width="1.5"/>' % (EMERALD, INK))
    s.append(star5(36, 21, 5.5, WHITE))
    # ballot box
    s.append('<polygon points="73,18 116,18 111,12 78,12" fill="%s"/>' % INK)
    s.append('<rect x="73" y="18" width="43" height="25" fill="%s"/>' % INK)
    s.append('<rect x="87" y="14" width="16" height="4" fill="%s"/>' % CRIMSON)
    s.append('<rect x="73" y="31" width="43" height="5" fill="%s"/>' % GOLD)
    s.append('<circle cx="94.5" cy="33.5" r="3.3" fill="%s" stroke="%s" stroke-width="1"/>' % (CRIMSON, BG))
    s.append('<g transform="rotate(-15 95 9)">'
             '<rect x="88" y="3" width="13" height="9" fill="%s" stroke="%s" stroke-width="1.3"/>'
             '<rect x="88" y="6" width="13" height="2.4" fill="%s"/></g>' % (BG, INK, EMERALD))
    # final tally sheet: DPP (emerald) doubles the KMT (cobalt) column
    s.append('<rect x="128" y="4" width="102" height="39" fill="%s" stroke="%s" stroke-width="1.5"/>' % (WHITE, INK))
    s.append('<line x1="134" y1="38" x2="224" y2="38" stroke="%s" stroke-width="1.7"/>' % INK)
    s.append('<line x1="134" y1="9" x2="196" y2="9" stroke="%s" stroke-width="1"/>' % RULE)
    s.append('<rect x="139" y="26" width="10" height="12" fill="%s" stroke="%s" stroke-width="1"/>' % (COBALT, INK))
    s.append('<rect x="155" y="23" width="10" height="15" fill="%s" stroke="%s" stroke-width="1"/>' % (GOLD, INK))
    s.append('<rect x="171" y="12" width="10" height="26" fill="%s" stroke="%s" stroke-width="1.2"/>' % (EMERALD, INK))
    s.append('<rect x="187" y="18" width="10" height="20" fill="%s" stroke="%s" stroke-width="1.2"/>' % (EMERALD, INK))
    s.append('<rect x="203" y="27" width="10" height="11" fill="%s" stroke="%s" stroke-width="1"/>' % (CRIMSON, INK))
    # upward arrow over the doubled DPP columns
    s.append('<path d="M170,20 q8,-11 18,-6" stroke="%s" stroke-width="1.6" fill="none"/>' % GOLD)
    s.append('<polygon points="188,14 181,12 184,19" fill="%s"/>' % GOLD)
    s.append(close_svg())
    return "".join(s)

def art_chip(x=765, y=852, w=235, h=46):
    s = [svg_open(x, y, w, h)]
    # microchip
    s.append('<rect x="20" y="7" width="32" height="32" rx="2.5" fill="%s"/>' % INK)
    for i in range(4):
        s.append('<rect x="%g" y="4" width="3.4" height="4" fill="%s"/>' % (24 + i * 8, INK))
        s.append('<rect x="%g" y="38" width="3.4" height="4" fill="%s"/>' % (24 + i * 8, INK))
        s.append('<rect x="4" y="%g" width="4" height="3.4" fill="%s"/>' % (11 + i * 8, INK))
        s.append('<rect x="38" y="%g" width="4" height="3.4" fill="%s"/>' % (11 + i * 8, INK))
    s.append('<rect x="29" y="16" width="14" height="14" fill="%s" stroke="%s" stroke-width="1.2"/>' % (GOLD, INK))
    # circuit traces to the Capitol
    s.append('<path d="M52,23 h16 l9,-8 h14" stroke="%s" stroke-width="2" fill="none"/>' % GOLD)
    s.append('<circle cx="91" cy="15" r="2.4" fill="%s"/>' % GOLD)
    s.append('<path d="M52,29 h22 l7,6 h10" stroke="%s" stroke-width="2" fill="none"/>' % GOLD)
    s.append('<circle cx="91" cy="35" r="2.4" fill="%s"/>' % GOLD)
    # Capitol dome silhouette
    s.append('<rect x="118" y="34" width="102" height="7" fill="%s"/>' % INK)
    s.append('<rect x="124" y="26" width="20" height="8" fill="%s"/>' % INK)
    s.append('<rect x="194" y="26" width="20" height="8" fill="%s"/>' % INK)
    s.append('<rect x="158" y="17" width="24" height="17" fill="%s"/>' % INK)
    s.append('<path d="M156,17 q14,-15 28,0 z" fill="%s"/>' % INK)
    s.append('<rect x="167" y="5" width="5" height="5.5" fill="%s"/>' % INK)
    s.append('<line x1="169.5" y1="5" x2="169.5" y2="1" stroke="%s" stroke-width="1.6"/>' % INK)
    s.append('<circle cx="169.5" cy="1.4" r="1.6" fill="%s"/>' % INK)
    s.append(close_svg())
    return "".join(s)

def art_energy(x=271, y=706, w=235, h=46):
    s = [svg_open(x, y, w, h)]
    # thermometer, mercury high
    s.append('<rect x="24" y="7" width="12" height="30" rx="6" fill="%s" stroke="%s" stroke-width="2"/>' % (WHITE, INK))
    s.append('<rect x="27" y="14" width="6" height="19" rx="3" fill="%s"/>' % CRIMSON)
    s.append('<circle cx="30" cy="39" r="6.5" fill="%s" stroke="%s" stroke-width="2"/>' % (CRIMSON, INK))
    for i in range(3):
        s.append('<line x1="39" y1="%g" x2="44" y2="%g" stroke="%s" stroke-width="1.2"/>' % (12 + i * 7, 12 + i * 7, INK))
    s.append('<polygon points="30,1 26.5,7 33.5,7" fill="%s"/>' % CRIMSON)
    # gold lightning bolt
    s.append('<polygon points="84,4 78,16 83,16 77,28 89,13 84,13 90,4" fill="%s"/>' % GOLD)
    # pylon
    s.append('<line x1="118" y1="43" x2="142" y2="9" stroke="%s" stroke-width="2.2"/>' % INK)
    s.append('<line x1="182" y1="43" x2="158" y2="9" stroke="%s" stroke-width="2.2"/>' % INK)
    s.append('<line x1="126" y1="27" x2="174" y2="27" stroke="%s" stroke-width="2"/>' % INK)
    s.append('<line x1="131" y1="19" x2="169" y2="19" stroke="%s" stroke-width="2"/>' % INK)
    s.append('<line x1="137" y1="11" x2="163" y2="11" stroke="%s" stroke-width="2"/>' % INK)
    s.append('<line x1="124" y1="34" x2="176" y2="34" stroke="%s" stroke-width="1.4"/>' % INK)
    s.append('<path d="M122,40 L150,26 L156,32 L178,16" stroke="%s" stroke-width="1.1" fill="none"/>' % INK)
    for (cx, cy) in [(126, 25.5), (174, 25.5), (131, 17.5), (169, 17.5)]:
        s.append('<circle cx="%g" cy="%g" r="1.8" fill="%s"/>' % (cx, cy + 1.8, GOLD))
    s.append('<path d="M126,29 q-12,6 -22,7" stroke="%s" stroke-width="1.1" fill="none"/>' % INK)
    s.append('<path d="M174,29 q12,6 22,7" stroke="%s" stroke-width="1.1" fill="none"/>' % INK)
    # winter wind hint
    s.append('<path d="M196,14 h20 q5,0 5,-4 t-5,-4" stroke="%s" stroke-width="1.6" fill="none"/>' % COBALT)
    s.append('<path d="M200,22 h16" stroke="%s" stroke-width="1.6"/>' % COBALT)
    s.append('<path d="M204,30 h22 q4,0 4,4" stroke="%s" stroke-width="1.6" fill="none"/>' % COBALT)
    s.append(close_svg())
    return "".join(s)

def art_server(x=271, y=852, w=235, h=46):
    s = [svg_open(x, y, w, h)]
    # server rack
    s.append('<rect x="22" y="5" width="56" height="38" rx="3" fill="%s" stroke="%s" stroke-width="2"/>' % (WHITE, INK))
    for i in range(3):
        s.append('<rect x="26" y="%g" width="48" height="8.6" rx="1" fill="%s" stroke="%s" stroke-width="1"/>' % (9.5 + i * 11, BG, INK))
        s.append('<line x1="30" y1="%g" x2="52" y2="%g" stroke="%s" stroke-width="1"/>' % (14 + i * 11, 14 + i * 11, INK))
        s.append('<line x1="30" y1="%g" x2="46" y2="%g" stroke="%s" stroke-width="1"/>' % (16.5 + i * 11, 16.5 + i * 11, INK))
        s.append('<circle cx="68" cy="%g" r="1.7" fill="%s"/>' % (14 + i * 11, [CRIMSON, GOLD, EMERALD][i]))
    # legal HALT stamp
    s.append('<g transform="rotate(-9 148 24)">')
    s.append('<rect x="84" y="13" width="128" height="22" fill="%s" stroke="%s" stroke-width="1.5"/>' % (CRIMSON, INK))
    s.append('<rect x="88" y="16.5" width="120" height="15" fill="none" stroke="%s" stroke-width="1" stroke-dasharray="4 3"/>' % WHITE)
    s.append('<text x="148" y="29.5" text-anchor="middle" font-family="oswald" font-size="12.5" letter-spacing="4" fill="%s">HALT</text>' % WHITE)
    s.append('</g>')
    s.append(close_svg())
    return "".join(s)

def art_victoria(x=24, y=852, w=235, h=46):
    s = [svg_open(x, y, w, h)]
    # Australian Parliament House: flag mast + two curved roofs
    s.append('<line x1="54" y1="44" x2="54" y2="3" stroke="%s" stroke-width="2.2"/>' % INK)
    s.append('<rect x="55" y="3" width="15" height="8" fill="%s" stroke="%s" stroke-width="1"/>' % (CRIMSON, INK))
    s.append('<path d="M12,36 Q54,16 96,34" stroke="%s" stroke-width="3" fill="none"/>' % INK)
    s.append('<path d="M20,42 Q54,24 88,40" stroke="%s" stroke-width="3" fill="none"/>' % INK)
    # 88-seat house bar chart
    s.append('<line x1="116" y1="42" x2="226" y2="42" stroke="%s" stroke-width="2"/>' % INK)
    s.append('<rect x="128" y="10" width="20" height="32" fill="%s" stroke="%s" stroke-width="1.4"/>' % (EMERALD, INK))
    s.append('<rect x="158" y="23" width="20" height="19" fill="%s" stroke="%s" stroke-width="1.4"/>' % (CRIMSON, INK))
    s.append('<rect x="188" y="31" width="20" height="11" fill="%s" stroke="%s" stroke-width="1.4"/>' % (GOLD, INK))
    s.append('<text x="138" y="7" text-anchor="middle" font-family="oswald" font-size="8.5" letter-spacing="1" fill="%s">49+</text>' % INK)
    s.append('<text x="168" y="20" text-anchor="middle" font-family="oswald" font-size="8.5" letter-spacing="1" fill="%s">26</text>' % INK)
    s.append('<line x1="116" y1="42" x2="116" y2="10" stroke="%s" stroke-width="1.4"/>' % INK)
    s.append(close_svg())
    return "".join(s)

def art_icc(x=518, y=706, w=235, h=46):
    s = [svg_open(x, y, w, h)]
    # courtroom bench rule
    s.append('<line x1="8" y1="43" x2="227" y2="43" stroke="%s" stroke-width="2.2"/>' % INK)
    # scales of justice: upright, beam, chains and two pans
    s.append('<line x1="58" y1="42" x2="58" y2="9" stroke="%s" stroke-width="2.6"/>' % INK)
    s.append('<circle cx="58" cy="7" r="3" fill="%s" stroke="%s" stroke-width="1.2"/>' % (GOLD, INK))
    s.append('<line x1="24" y1="14" x2="94" y2="14" stroke="%s" stroke-width="2.6"/>' % INK)
    for bx, pan in ((24, EMERALD), (94, CRIMSON)):
        s.append('<line x1="%g" y1="14" x2="%g" y2="24" stroke="%s" stroke-width="1.4"/>' % (bx - 7, bx - 7, INK))
        s.append('<line x1="%g" y1="14" x2="%g" y2="24" stroke="%s" stroke-width="1.4"/>' % (bx + 7, bx + 7, INK))
        s.append('<line x1="%g" y1="14" x2="%g" y2="20" stroke="%s" stroke-width="1.1"/>' % (bx, bx, INK))
        s.append('<path d="M%g,24 h18 l-3,8 h-12 z" fill="%s" stroke="%s" stroke-width="1.6"/>' % (bx - 9, pan, INK))
        s.append('<line x1="%g" y1="24" x2="%g" y2="24" stroke="%s" stroke-width="2"/>' % (bx - 9, bx + 9, INK))
    # gavel, angled over its sound block
    s.append('<g transform="rotate(-27 166 21)">'
             '<rect x="132" y="12" width="22" height="16" rx="2.5" fill="%s" stroke="%s" stroke-width="1.8"/>'
             '<rect x="153" y="16.5" width="40" height="7" rx="3.5" fill="%s"/>'
             '</g>' % (CRIMSON, INK, INK))
    s.append('<rect x="176" y="35" width="42" height="7" rx="2" fill="%s" stroke="%s" stroke-width="1.6"/>' % (GOLD, INK))
    s.append('<path d="M166,31 l8,-6 M161,34 l5,-7" stroke="%s" stroke-width="1.5" stroke-linecap="round"/>' % CRIMSON)
    s.append(close_svg())
    return "".join(s)

# ---------------------------------------------------------- art: pacific
def art_pacific(x=765, y=852, w=235, h=46):
    s = [svg_open(x, y, w, h)]
    # Pacific globe with seismic crack + ocean swell
    s.append('<circle cx="32" cy="24" r="18.5" fill="%s" stroke="%s" stroke-width="1.8"/>' % (OCEAN, INK))
    s.append('<path d="M14,16 q18,7 36,0 M14,24 q18,7 36,0 M18,33 q14,5 28,0" stroke="%s" stroke-width="1" fill="none"/>' % COBALT)
    s.append('<path d="M32,6 q-10,5 -7,13 q2,7 -7,9 q-4,1 -4,4" stroke="%s" stroke-width="1.1" fill="none"/>' % LANDC)
    s.append('<path d="M23,10 l4,5 -5,3 6,5 -3,5" stroke="%s" stroke-width="1.8" fill="none"/>' % CRIMSON)
    # seismic wave + island dots
    for r, op in ((15, 0.35), (10, 0.55), (6, 0.8)):
        s.append('<path d="M56,39 A%g,%g 0 0 1 %g,%g" stroke="%s" stroke-width="1.8" fill="none" opacity="%g"/>' % (
            r, r * 0.7, 56 + r * 1.5, 39 - r * 0.5, GOLD, op))
    s.append('<circle cx="93" cy="17" r="2.2" fill="%s"/>' % EMERALD)
    s.append('<circle cx="100" cy="23" r="1.5" fill="%s"/>' % EMERALD)
    s.append('<path d="M82,37 h16 l-3,-5 h-10 z" fill="%s" stroke="%s" stroke-width="1"/>' % (GOLD, INK))
    # WWC football
    s.append('<circle cx="198" cy="24" r="16" fill="%s" stroke="%s" stroke-width="1.8"/>' % (WHITE, INK))
    s.append('<polygon points="198,15 204,19 202,26 194,26 192,19" fill="%s"/>' % INK)
    for a in range(5):
        ang = math.radians(-90 + a * 72)
        s.append('<line x1="198" y1="24" x2="%g" y2="%g" stroke="%s" stroke-width="1.2"/>' % (
            198 + 15 * math.cos(ang), 24 + 15 * math.sin(ang), INK))
    s.append('<path d="M218,9 q7,7 0,15" stroke="%s" stroke-width="1.6" fill="none"/>' % COBALT)
    s.append(close_svg())
    return "".join(s)

def art_sport(x=765, y=706, w=235, h=46):
    s = [svg_open(x, y, w, h)]
    # chequered flag on pole
    s.append('<line x1="16" y1="44" x2="16" y2="5" stroke="%s" stroke-width="2.2"/>' % INK)
    s.append('<polygon points="17,6 58,10 58,29 17,33" fill="%s" stroke="%s" stroke-width="1.5"/>' % (WHITE, INK))
    for r in range(3):
        for c in range(3):
            if (r + c) % 2 == 0:
                s.append('<polygon points="%g,%g %g,%g %g,%g %g,%g" fill="%s"/>' % (
                    17 + c * 13.7, 6 + r * 7.7 + c * 1.05,
                    17 + (c + 1) * 13.7, 6 + r * 7.7 + (c + 1) * 1.05,
                    17 + (c + 1) * 13.7, 6 + (r + 1) * 7.7 + (c + 1) * 1.05,
                    17 + c * 13.7, 6 + (r + 1) * 7.7 + c * 1.05, INK))
    # football crest
    s.append('<path d="M84,7 h26 v14 q0,10 -13,16 q-13,-6 -13,-16 z" fill="%s" stroke="%s" stroke-width="1.8"/>' % (CRIMSON, GOLD))
    s.append('<circle cx="97" cy="19" r="7" fill="%s" stroke="%s" stroke-width="1.4"/>' % (WHITE, INK))
    s.append('<polygon points="97,15 100.5,17.5 99.2,21.5 94.8,21.5 93.5,17.5" fill="%s"/>' % INK)
    for i in range(5):
        a = math.radians(90 + i * 72)
        s.append('<line x1="97" y1="19" x2="%g" y2="%g" stroke="%s" stroke-width="1.1"/>' % (
            97 + 6.4 * math.cos(a), 19 - 6.4 * math.sin(a), INK))
    # golf: ball on tee with flight arc
    s.append('<path d="M146,36 L152,36 L149,29 z" fill="%s"/>' % INK)
    s.append('<circle cx="149" cy="26" r="4.6" fill="%s" stroke="%s" stroke-width="1.4"/>' % (WHITE, INK))
    s.append('<path d="M154,20 C162,8 174,4 186,7" stroke="%s" stroke-width="1.8" stroke-dasharray="4 3.5" fill="none"/>' % GOLD)
    # cricket stumps + ball (NZ lead India)
    for i in range(3):
        s.append('<line x1="%g" y1="44" x2="%g" y2="13" stroke="%s" stroke-width="2.4"/>' % (206 + i * 7, 206 + i * 7, INK))
    s.append('<rect x="203.5" y="10.5" width="19" height="2.6" rx="1.2" fill="%s"/>' % INK)
    s.append('<circle cx="219" cy="21" r="3" fill="%s" stroke="%s" stroke-width="1"/>' % (CRIMSON, INK))
    s.append(close_svg())
    return "".join(s)

# -------------------------------------------------------------- map band ---
def map_band():
    s = [svg_open(MAP_X, MAP_Y, MAP_W, MAP_H)]
    # ocean
    s.append('<rect x="0" y="0" width="%g" height="%g" fill="%s"/>' % (MAP_W, MAP_H, OCEAN))
    # parallels (straight in pseudo-cylindrical projections)
    g = '<g transform="scale(%.6f) translate(0,%.1f)">' % (MS, -MY0)
    for lat in (60, 30, 0, -30):
        py = 126.04 - 1.4924 * lat
        if MY0 < py < MY1:
            g += '<line x1="0" y1="%.1f" x2="464" y2="%.1f" stroke="#C6D2D6" stroke-width="0.55"/>' % (py, py)
    g += ('<path d="%s" fill="%s" stroke="#A89D82" stroke-width="0.5"/>' % (LAND_PATH, LANDC))
    g += '<path d="%s" fill="none" stroke="%s" stroke-width="0.45" opacity="0.9"/>' % (BORDERS_PATH, BORDC)
    g += "</g>"
    s.append(g)
    # map frame
    s.append('<rect x="0.75" y="0.75" width="%g" height="%g" fill="none" stroke="%s" stroke-width="1.5"/>' % (MAP_W - 1.5, MAP_H - 1.5, INK))

    # pins + labels (SVG-LOCAL coordinates: mx*MS, (my-MY0)*MS; unscaled text)
    for num, city, (mx, my), col, (dx, dy, anc) in PINS:
        lx, ly = mx * MS, (my - MY0) * MS
        tx, ty = lx + dx, ly + dy
        maxw = 96
        s.append('<text data-maplbl="%s" x="%g" y="%g" text-anchor="%s" font-family="oswald" font-weight="700" '
                 'font-size="9.2" letter-spacing="0.35" fill="%s" stroke="%s" stroke-width="2.8" '
                 'paint-order="stroke" data-maxw="%g">%s</text>' % (city, tx, ty, anc, INK, OCEAN, maxw, city))
    # big crisp pin badges on top of labels
    for num, city, (mx, my), col, _ in PINS:
        lx, ly = mx * MS, (my - MY0) * MS
        s.append('<circle cx="%g" cy="%g" r="10.6" fill="%s" opacity="0.24"/>' % (lx, ly, col))
        s.append('<circle cx="%g" cy="%g" r="7.5" fill="%s" stroke="%s" stroke-width="1.5"/>' % (lx, ly, col, INK))
        s.append('<text x="%g" y="%g" text-anchor="middle" font-family="oswald" font-weight="700" font-size="10.4" fill="%s">%s</text>'
                 % (lx, ly + 3.6, WHITE, num))
    s.append(close_svg())
    return "".join(s)

# ------------------------------------------------------------------ page ---
def pill(x, y, text, color, w=None):
    sty = "" if w is None else "width:%gpx;" % w
    return ('<div class="abs pill" style="left:%gpx;top:%gpx;background:%s;%s">%s</div>'
            % (x, y, color, sty, text))

def txt(x, y, w, h, cls, content, style="", fid=None, fitw=None, fith=None, name=None):
    a = ""
    if fid: a += ' id="%s"' % fid
    if name: a += ' data-name="%s"' % name
    if fitw is not None: a += ' data-fitw="%g"' % fitw
    if fith is not None: a += ' data-fith="%g"' % fith
    return '<div class="abs %s" style="left:%gpx;top:%gpx;width:%gpx;height:%gpx;%s"%s>%s</div>' % (
        cls, x, y, w, h, style, a, content)

def vline(x, y0, y1, color=RULE, wpx=1):
    return '<div class="abs" style="left:%gpx;top:%gpx;width:%gpx;height:%gpx;background:%s"></div>' % (
        x, y0, wpx, y1 - y0, color)

def hline(x0, x1, y, color=INK, hpx=1):
    return '<div class="abs" style="left:%gpx;top:%gpx;width:%gpx;height:%gpx;background:%s"></div>' % (
        x0, y, x1 - x0, hpx, color)

def badge(status, src=""):
    """Small, crisp status + source badge used on every dispatch."""
    base = status.split(" / ")[0].strip()
    col = STATUS_COLOR.get(status, STATUS_COLOR.get(base, INK2))
    bg = STATUS_BG.get(status, STATUS_BG.get(base, "#EFE8D8"))
    label = status + ((" · " + src) if src else "")
    return ('<span class="badge" style="color:%s;background:%s;">%s</span>'
            % (col, bg, label))


def build_html():
    P = []  # page pieces

    # ================= MASTHEAD =================
    P.append(hline(24, 1000, 3, INK, 1.2))
    P.append(txt(24, 5, 382, 18, "oz caps ink",
                 "WORLD EDITION · 12 HARD-NEWS DISPATCHES · ALL 6 CONTINENTS",
                 style="letter-spacing:1.05px;font-size:9.0px;line-height:18px;white-space:nowrap;",
                 name="topleft", fitw=382))
    P.append(txt(360, 5, 460, 18, "oz caps ink",
                 '<span style="color:%s">● OFFICIAL</span> · '
                 '<span style="color:%s">● CONFIRMED</span> · '
                 '<span style="color:%s">● REPORTED</span> · '
                 '<span style="color:%s">● CLAIMED</span>' % (EMERALD, COBALT, GOLD, CRIMSON),
                 style="letter-spacing:.35px;font-size:8.7px;text-align:center;line-height:18px;white-space:nowrap;",
                 name="epikey", fitw=460))
    P.append(txt(826, 5, 174, 18, "oz caps ink tar", "VOL. MMXXVI · NO. 333",
                 style="letter-spacing:1.45px;font-size:9.0px;line-height:18px;",
                 name="vol", fitw=174))
    P.append(hline(24, 1000, 24, INK, 1.2))
    # title row with flanking rules + crimson diamonds
    P.append('<div class="abs" style="left:24px;top:24px;width:976px;height:60px;display:flex;align-items:center">'
             '<div class="flank"></div>'
             '<div class="masttitle" data-name="mast" data-fitw="720">THE SUNDAY ALMANAC</div>'
             '<div class="flank"></div></div>')
    # date ribbon
    P.append('<div class="abs banner" style="left:24px;top:84px;width:976px;height:26px">'
             '<span data-name="banner" data-fitw="940">SUNDAY, 29 NOVEMBER 2026</span></div>')
    P.append(txt(24, 112, 976, 14, "fr caps ink",
                 "SPAIN SNAP ELECTION · TAIWAN FINAL COUNT · VICTORIA LANDSLIDE · "
                 "PAKISTAN TROOPS TO SAUDI · ZAPORIZHZHIA STRIKES · LA M5.0 QUAKE",
                 style="letter-spacing:.72px;font-size:10.5px;text-align:center;white-space:nowrap;line-height:14px;",
                 name="subhead", fitw=976))
    P.append(hline(24, 1000, 128, INK, 1))
    P.append(hline(24, 1000, 131, INK, 2))

    # ================= TOP FEATURE TRIAD =================
    P.append(vline(450, 134, 418))
    P.append(vline(754, 134, 418))

    # ---- LEFT LEAD: SPAIN ----
    P.append(pill(24, 134, "EUROPE · ELECTION", CRIMSON))
    P.append(txt(318, 140, 124, 12, "oz caps", badge("CONFIRMED", "BBC"),
                 style="text-align:right;line-height:12px;", name="tag-spain", fitw=124))
    P.append(txt(24, 158, 418, 70, "pf hl", "Spain Votes in High-Stakes<br>Snap Election",
                 name="hl-spain", fitw=418, fith=70))
    P.append(art_spain(24, 234, 418, 130))
    P.append(txt(24, 368, 418, 16, "oz caps",
                 "SÁNCHEZ VS FEIJÓO · VOX EYES FIRST CABINET ROLE",
                 style="color:%s;letter-spacing:1.25px;font-size:11px;line-height:16px;white-space:nowrap;" % CRIMSON,
                 name="cap-spain", fitw=418))
    P.append(txt(24, 386, 418, 32, "fr deck",
                 "Polls open across Spain after housing-law deadlock; conservative bloc "
                 "and far-right Vox eye power.",
                 style="line-height:1.28em;", name="deck-spain", fith=32))

    # ---- CENTER: SPACE ----
    P.append(pill(456, 134, "SCIENCE · SPACE", COBALT))
    P.append(txt(642, 140, 106, 12, "oz caps", badge("OFFICIAL", "GDN/ESA"),
                 style="text-align:right;line-height:12px;", name="tag-space", fitw=106))
    P.append(txt(456, 158, 292, 64, "pf hl2", "Europe Weighs €10B<br>Human Spaceflight",
                 name="hl-space", fitw=292, fith=64))
    P.append(art_space(456, 224, 292, 132))
    P.append(txt(456, 362, 292, 16, "oz caps", "FIRST INDEPENDENT ASTRONAUT PROGRAMME",
                 style="color:%s;letter-spacing:1.15px;font-size:10.5px;line-height:16px;white-space:nowrap;" % COBALT,
                 name="cap-space", fitw=292))
    P.append(txt(456, 382, 292, 36, "fr deck2",
                 "Ministers vote on Europe's first crewed spaceflight programme to cut "
                 "U.S. reliance.", name="deck-space", fith=36))

    # ---- RIGHT: two hard-news cards ----
    # Card A - Middle East
    P.append(hline(760, 1000, 134, GOLD, 2.5))
    P.append(pill(760, 137, "MIDDLE EAST", GOLD))
    P.append(txt(890, 142, 110, 12, "oz caps", badge("CONFIRMED", "BBC/F24"),
                 style="text-align:right;line-height:12px;", name="tag-israel", fitw=110))
    P.append(txt(760, 159, 240, 36, "fr hlS", "NETANYAHU, EISENKOT<br>OPEN COALITION TALKS",
                 name="hl-il", fitw=240, fith=36))
    P.append(art_knesset(760, 197, 240, 46))
    P.append(txt(760, 246, 240, 28, "fr deckS",
                 "Rivals meet Sunday on rotating premiership; 8 EU states urge Q1 2027 PA vote.",
                 name="deck-il", fith=28))
    # Card B - Americas quake
    P.append(hline(760, 1000, 278, CRIMSON, 2.5))
    P.append(pill(760, 281, "AMERICAS · QUAKES", CRIMSON))
    P.append(txt(892, 286, 108, 12, "oz caps", badge("CONFIRMED", "USGS"),
                 style="text-align:right;line-height:12px;", name="tag-quake", fitw=108))
    P.append(txt(760, 303, 240, 36, "fr hlS", "M5.0 QUAKE SHAKES LA;<br>LAX JET ABORTS",
                 name="hl-quake", fitw=240, fith=36))
    P.append(art_quake(760, 340, 240, 46))
    P.append(txt(760, 389, 240, 29, "fr deckS",
                 "40+ aftershocks hit S. California; Delta jet aborts landing.",
                 name="deck-quake", fith=29))

    # ================= WORLD DISPATCH MAP BAND =================
    P.append(hline(24, 1000, 419, INK, 1))
    P.append(hline(24, 1000, 422, INK, 3))
    P.append('<div class="abs" style="left:24px;top:426px;width:9px;height:15px;background:%s"></div>' % CRIMSON)
    P.append(txt(40, 424, 300, 20, "pf bandtitle", "World Dispatch",
                 style="font-size:17px;line-height:18px;", name="maptitle", fitw=300))
    P.append(txt(520, 428, 480, 12, "oz caps ink tar",
                 "12 PINNED STORIES · ALL 6 CONTINENTS · 29 NOV 2026 UTC",
                 style="letter-spacing:1.05px;font-size:9px;line-height:12px;", name="mapsub", fitw=480))
    P.append(map_band())

    # ---- four large regional briefs (47px rows, zero micro-wire) ----
    regional = [
        ("6", "SAUDI / YEMEN", "OFFICIAL", "F24/AJ", CRIMSON,
         "Pakistan sends troops to Saudi Arabia",
         "Military confirms deployment Sunday as coalition hits Houthi missile sites."),
        ("4", "UKRAINE / LIBYA", "CONFIRMED / CLAIMED", "AJ", CRIMSON,
         "Russian bombs kill 3 in Zaporizhzhia",
         "Moscow claims village (unverified); Zelenskyy affirms Libya's sovereignty."),
        ("2", "SWITZERLAND", "CONFIRMED", "AJ", COBALT,
         "Swiss vote on easing arms-export rules",
         "Referendum debates loosening strict neutrality over conflict-zone weapons."),
        ("7", "AFRICA & S. ASIA", "REPORTED", "BBC/CNA", EMERALD,
         "Kenya youth bid; Dhaka clash kills 1",
         "Rising critic challenges Ruto; Pakistan collapse toll hits 15; Myanmar ICJ protest."),
    ]
    for ri, (num, city, status, src, col, title, deck) in enumerate(regional):
        ry = 450 + ri * 47
        P.append(hline(556, 1000, ry, RULE, 0.8))
        P.append('<div class="abs mapnum" style="left:558px;top:%gpx;width:20px;height:20px;background:%s">%s</div>'
                 % (ry + 3, col, num))
        P.append(txt(586, ry + 2, 206, 12, "oz caps", city,
                     style="letter-spacing:.72px;font-size:9.4px;line-height:12px;white-space:nowrap;",
                     name="rcity%d" % ri, fitw=206))
        P.append(txt(798, ry + 2, 202, 12, "oz caps", badge(status, src),
                     style="text-align:right;line-height:12px;", name="rtag%d" % ri, fitw=202))
        P.append(txt(586, ry + 14, 414, 15, "fr maphead", title,
                     style="font-size:12.5px;line-height:15px;font-weight:700;white-space:nowrap;",
                     name="rhead%d" % ri, fitw=414))
        P.append(txt(586, ry + 30, 414, 14, "fr mapdeck", deck,
                     style="font-size:10.5px;line-height:14px;white-space:nowrap;",
                     name="rdeck%d" % ri, fitw=414))
    P.append(hline(556, 1000, 638, RULE, 0.8))

    # ================= LOWER 4-COLUMN ILLUSTRATED HARD-NEWS GRID =================
    P.append(hline(24, 1000, 642, INK, 1))
    P.append(hline(24, 1000, 645, INK, 3))
    cols = [
        ("ASIA-PACIFIC ELECTIONS", EMERALD, [
            ("TAIWAN DPP DOUBLES<br>LOCAL STRONGHOLDS", art_taiwan,
             "Final Sunday count: DPP doubles seats; KMT holds Taipei.", "OFFICIAL", "BBC/Gdn"),
            ("VICTORIA LABOR SUFFERS<br>LANDSLIDE LOSS", art_victoria,
             "Coalition wins 49+ of 88 seats, ending 12-yr Labor rule.", "OFFICIAL", "Gdn"),
        ]),
        ("ENERGY &amp; TECH", COBALT, [
            ("IEA WARNS OF HARSH<br>WINTER ENERGY SPIKE", art_energy,
             "Fatih Birol warns pre-war gas system will not return.", "OFFICIAL", "BBC/IEA"),
            ("GOOGLE HALTS BELGIAN<br>AI DATA CENTRE", art_server,
             "Environmental and permit ruling halts construction.", "CONFIRMED", "BBC"),
        ]),
        ("JUSTICE &amp; ECONOMY", CRIMSON, [
            ("DUTERTE ICC TRIAL<br>SET TO OPEN", art_icc,
             "Ex-Philippine leader, 81, faces crimes-against-humanity trial.", "OFFICIAL", "Gdn"),
            ("NVIDIA CEO FACES<br>CONGRESS SCRUTINY", art_chip,
             "Export controls and China probes intensify on Jensen Huang.", "REPORTED", "CNA"),
        ]),
        ("GLOBAL SPORT &amp; SEISMIC", GOLD, [
            ("QATAR F1: RUSSELL POLE ·<br>ALAVÉS 2-1 REAL", art_sport,
             "2-stop tyre cap at Lusail; Bellingham red; Aus PGA winner.", "CONFIRMED", "AJ/BBC"),
            ("PACIFIC QUAKES &amp;<br>WWC QUALIFIERS", art_pacific,
             "USGS: M5.4 Indonesia, M5.1 NZ &amp; Vanuatu; Mexico 4-2 &amp; Canada 4-0 reach WWC.",
             "OFFICIAL", "USGS/AJ"),
        ]),
    ]
    colx = [24, 271, 518, 765]
    for ci, (sect, col, stories) in enumerate(cols):
        x = colx[ci]
        P.append('<div class="abs" style="left:%gpx;top:648px;width:8px;height:8px;background:%s"></div>' % (x, col))
        P.append(txt(x + 14, 647, 221, 15, "oz caps", sect,
                     style="color:%s;letter-spacing:1.55px;font-size:10.8px;line-height:15px;" % col,
                     name="sect%d" % ci, fitw=221))
        P.append(hline(x + 14, x + 235, 661, col, 1.2))
        if ci > 0:
            P.append(vline(x - 9, 648, 958))
        for si, (head, art_fn, deck, status, src) in enumerate(stories):
            gy = 666 if si == 0 else 812
            P.append(txt(x, gy, 235, 40, "fr hlG", head,
                         style="font-size:14px;line-height:1.16em;",
                         name="gh%d-%d" % (ci, si), fitw=235, fith=40))
            P.append(art_fn(x, gy + 42, 235, 46))
            P.append(txt(x, gy + 92, 235, 48, "fr deckG",
                         deck + "<br>" + badge(status, src),
                         style="font-size:11px;line-height:1.22em;",
                         name="gd%d-%d" % (ci, si), fith=48))
        if ci < 3:
            P.append(hline(x + 235, x + 247, 648, RULE, 0.8))
    P.append(hline(24, 1000, 808, RULE, 0.8))
    P.append(hline(24, 1000, 962, INK, 1))
    P.append(hline(24, 1000, 965, INK, 2))

    # ================= DATE-CHECK + FOOTER =================
    P.append('<div class="abs datecheck" style="left:24px;top:968px;width:976px;height:24px">'
             '<span data-name="datecheck" data-fitw="960"><b>DATE-CHECK (29 NOV 2026 UTC):</b> '
             'All 12 dispatches occurred or finalised on 29 Nov · '
             '<b>EXCLUDED 28 NOV:</b> Myanmar wedding strike · Argentina Falklands oil ruling · '
             'Gaza clinic strike</span></div>')
    P.append('<div class="abs footer" style="left:0px;top:994px;width:1024px;height:30px">'
             '<span data-name="footer" data-fitw="980">THE SUNDAY ALMANAC · SUNDAY, 29 NOVEMBER 2026 UTC · '
             'GLOBAL EDITION · ALL SIX CONTINENTS · SOURCED &amp; DATE-CHECKED</span></div>')

    css = """
* { margin:0; padding:0; box-sizing:border-box; }
html,body { width:1024px; height:1024px; background:#F4EFE4; overflow:hidden; }
.abs { position:absolute; }
.pf  { font-family:'playfair',serif; color:#141210; }
.fr  { font-family:'franklin',sans-serif; }
.oz  { font-family:'oswald',sans-serif; }
.caps{ text-transform:uppercase; }
.ink { color:#141210; }
.tar { text-align:right; }
.badge { font-family:'oswald',sans-serif; font-size:9.2px; letter-spacing:.2px; line-height:10px;
         height:12px; display:inline-block; padding:0 4.5px; border-radius:6px; white-space:nowrap;
         border:1px solid rgba(20,18,16,.10); vertical-align:top; }
.pill { display:inline-flex; align-items:center; height:20px; padding:0 8px;
        color:#fff; font-family:'oswald',sans-serif; font-size:9.4px; letter-spacing:1.3px;
        text-transform:uppercase; white-space:nowrap; }
.masttitle { font-family:'playfair',serif; font-size:47px; height:60px; line-height:60px; color:#141210;
             letter-spacing:1.5px; white-space:nowrap; padding:0 22px; }
.flank { flex:1 1 auto; height:1.4px; background:#141210; position:relative; }
.flank::after { content:''; position:absolute; top:-3.4px; width:8px; height:8px; background:#B8231E;
                transform:rotate(45deg); }
.flank:first-child::after { right:-2px; }
.flank:last-child::after  { left:-2px; }
.banner { background:#B8231E; color:#fff; display:flex; align-items:center; justify-content:center; }
.banner span { font-family:'oswald',sans-serif; font-size:20px; letter-spacing:5px; white-space:nowrap; }
.hl  { font-size:28px; line-height:1.2em; letter-spacing:0.2px; white-space:nowrap; }
.hl2 { font-size:24px; line-height:1.25em; letter-spacing:0.2px; white-space:nowrap; }
.hlS { font-size:15px; line-height:1.2em; letter-spacing:0.2px; font-weight:700; white-space:nowrap; }
.hlG { font-size:14px; line-height:1.16em; letter-spacing:0.2px; font-weight:700; white-space:nowrap; }
.deck  { font-size:12.5px; line-height:1.28em; color:#3E382F; }
.deck2 { font-size:12px; line-height:1.25em; color:#3E382F; }
.deckS { font-size:11px; line-height:1.25em; color:#3E382F; }
.deckG { font-size:11px; line-height:1.22em; color:#3E382F; }
.bandtitle { font-size:17px; line-height:18px; letter-spacing:0.3px; }
.mapnum { border-radius:50%; color:#fff; text-align:center; font-family:'oswald',sans-serif;
          font-size:10.5px; line-height:20px; font-weight:700; border:1px solid #141210; }
.datecheck { background:#EAE2D0; border:1px solid #C9BFA9; display:flex; align-items:center;
             justify-content:center; }
.datecheck span { color:#3E382F; font-family:'franklin',sans-serif; font-size:10px;
                  letter-spacing:.02px; white-space:nowrap; }
.datecheck b { color:#141210; font-family:'oswald',sans-serif; font-weight:700; letter-spacing:.35px; }
.footer { background:#141210; display:flex; align-items:center; justify-content:center; }
.footer span { color:#F4EFE4; font-family:'oswald',sans-serif; font-size:10px; letter-spacing:2.0px;
               white-space:nowrap; }
"""

    fit_js = """
window.__report = { overflows: [], labels: {}, fontsizes: {} };
async function runFit() {
  try { await document.fonts.ready; } catch (e) {}
  try { await document.fonts.load("12px playfair"); await document.fonts.load("12px franklin"); await document.fonts.load("12px oswald"); } catch (e) {}
  document.querySelectorAll('[data-fitw]').forEach(el => {
    const maxw = parseFloat(el.dataset.fitw);
    let fs = parseFloat(getComputedStyle(el).fontSize), it = 0;
    while (el.scrollWidth > maxw + 0.5 && fs > 6 && it++ < 80) { fs -= 0.5; el.style.fontSize = fs + 'px'; }
  });
  document.querySelectorAll('[data-fith]').forEach(el => {
    const maxh = parseFloat(el.dataset.fith);
    let fs = parseFloat(getComputedStyle(el).fontSize), it = 0;
    while (el.scrollHeight > maxh + 0.5 && fs > 6 && it++ < 80) { fs -= 0.5; el.style.fontSize = fs + 'px'; }
  });
  document.querySelectorAll('svg text[data-maxw]').forEach(t => {
    const maxw = parseFloat(t.dataset.maxw);
    let fs = parseFloat(t.getAttribute('font-size')), it = 0;
    while (t.getComputedTextLength() > maxw && fs > 5 && it++ < 60) { fs -= 0.25; t.setAttribute('font-size', fs); }
  });
  document.querySelectorAll('[data-fitw],[data-fith]').forEach(el => {
    const nm = el.dataset.name || (el.id || '?');
    if (el.scrollWidth > el.clientWidth + 1 || el.scrollHeight > el.clientHeight + 1)
      window.__report.overflows.push({ name: nm, sw: el.scrollWidth, cw: el.clientWidth,
                                       sh: el.scrollHeight, ch: el.clientHeight });
    window.__report.fontsizes[nm] = parseFloat(getComputedStyle(el).fontSize);
  });
  document.querySelectorAll('svg [data-maplbl]').forEach(t => {
    const b = t.getBBox();
    window.__report.labels[t.dataset.maplbl] = [b.x, b.y, b.width, b.height];
  });
  window.__fitdone = true;
}
runFit();
"""

    html = ("<!doctype html><html><head><meta charset='utf-8'>"
            "<style>" + FACES + css + "</style></head><body>"
            "<div id='stage' style='position:relative;width:1024px;height:1024px;background:#F4EFE4'>"
            + "".join(P) + "</div>"
            "<script>" + fit_js + "</script></body></html>")
    (BUILD / "entry.html").write_text(html)
    return html

# ------------------------------------------------------------------ render -
def rects_overlap(a, b, pad=1.0):
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    return (ax - pad < bx + bw + pad and bx - pad < ax + aw + pad and
            ay - pad < by + bh + pad and by - pad < ay + ah + pad)

def main():
    build_html()
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--disable-lcd-text", "--force-color-profile=srgb"])
        page = browser.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
        page.goto((BUILD / "entry.html").as_uri())
        page.wait_for_function("window.__fitdone === true", timeout=20000)
        page.wait_for_timeout(120)
        rep = page.evaluate("window.__report")

        # ---- diagnostics ----
        print("== fitted font sizes ==")
        for k, v in sorted(rep["fontsizes"].items()):
            print("   %-12s %.1fpx" % (k, v))
        if rep["overflows"]:
            print("!! OVERFLOWS:")
            for o in rep["overflows"]:
                print("   ", o)
        else:
            print("== no text overflows ==")

        # map label collision check (labels vs labels, labels vs pins)
        pin_pos = {}
        for num, city, (mx, my), col, _ in PINS:
            pin_pos[city] = m2d(mx, my)
        labs = {k: (v[0] + MAP_X, v[1] + MAP_Y, v[2], v[3]) for k, v in rep["labels"].items()}
        bad = []
        # label vs label (rects)
        ln = list(labs.items())
        for i in range(len(ln)):
            for j in range(i + 1, len(ln)):
                if rects_overlap(ln[i][1], ln[j][1], pad=0.0):
                    bad.append(("LBL/LBL", ln[i][0], ln[j][0]))
        # label vs pin (rect vs circle)
        for cn, (lx, ly, lw_, lh_) in ln:
            for pn, (ppx, ppy) in pin_pos.items():
                if pn == cn:
                    continue
                cx = min(max(ppx, lx), lx + lw_); cy = min(max(ppy, ly), ly + lh_)
                if (cx - ppx) ** 2 + (cy - ppy) ** 2 < 8.4 ** 2:
                    bad.append(("LBL/PIN", cn, pn))
        # pin vs pin (circle distance)
        pn_ = list(pin_pos.items())
        for i in range(len(pn_)):
            for j in range(i + 1, len(pn_)):
                d2 = (pn_[i][1][0] - pn_[j][1][0]) ** 2 + (pn_[i][1][1] - pn_[j][1][1]) ** 2
                if d2 < 15.2 ** 2:
                    bad.append(("PIN/PIN", pn_[i][0], pn_[j][0]))
        if bad:
            print("!! MAP COLLISIONS:", bad)
        else:
            print("== no map label/pin collisions ==")
        # labels inside map bounds?
        for name, (x, y, w_, h_) in labs.items():
            if x < MAP_X or y < MAP_Y or x + w_ > MAP_X + MAP_W or y + h_ > MAP_Y + MAP_H:
                print("!! label out of map bounds:", name, (x, y, w_, h_))

        page.screenshot(path=str(OUT_PNG), clip={"x": 0, "y": 0, "width": W, "height": H})
        browser.close()

    # ---- PIL verification + 300px LANCZOS preview ----
    from PIL import Image
    im = Image.open(OUT_PNG)
    assert im.size == (1024, 1024), "bad size %s" % (im.size,)
    im = im.convert("RGB")
    prev = im.resize((300, 300), Image.LANCZOS)
    prev.save(PREVIEW)
    sz = OUT_PNG.stat().st_size
    print("entry.png: %dx%d, %d bytes (%.1f KiB)" % (im.size[0], im.size[1], sz, sz / 1024))
    assert sz <= 900 * 1024, "PNG too big: %d" % sz
    print("preview: %s (%d bytes)" % (PREVIEW, PREVIEW.stat().st_size))
    print("OK")

if __name__ == "__main__":
    main()
