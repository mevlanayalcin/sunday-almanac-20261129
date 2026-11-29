#!/usr/bin/env python3
"""
THE SUNDAY ALMANAC - World Edition - Sunday 29 November 2026
============================================================
Builds a 1024x1024 museum-grade illustrated broadsheet front page (entry.png)
rendered with headless Playwright Chromium. ZERO network: the three woff2
fonts and the world map path data are read from ./assets at build time and
embedded as base64 data URIs.

All stories verified Sunday 29 November 2026 UTC (BBC / Guardian / AJ / F24 /
DW / NPR / ABC AU / CNA / NYT RSS).
"""
import base64, json, math, pathlib
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent
ASSETS = ROOT / "assets"
BUILD = ROOT / "build"
BUILD.mkdir(exist_ok=True)
OUT_PNG = ROOT / "entry.png"
PREVIEW = pathlib.Path("/tmp/news29_s4_preview_300.png")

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
MAP_X, MAP_Y = 24.0, 466.0            # display position of map svg
MAP_H = 160.0
MS = MAP_H / (MY1 - MY0)              # 0.95238..
MAP_W = 464.0 * MS                    # 441.9

def m2d(mx, my):
    """native map coords -> display coords inside the page"""
    return (MAP_X + mx * MS, MAP_Y + (my - MY0) * MS)

# City pin positions in native map coords (verified on land via the ASCII
# geography probes: Iberia / Ukraine plain / Levant coast / Bengal delta /
# Taiwan island / Victoria coast / U.S. West Coast).
PINS = [
    ("1", "MADRID",      (227.1, 65.8), CRIMSON, "below-left"),
    ("2", "BRUSSELS",    (237.4, 50.2), COBALT,  "above-left"),
    ("3", "BERN",        (244.5, 57.5), COBALT,  "right"),
    ("4", "UKRAINE",     (273.5, 53.5), CRIMSON, "above-right"),
    ("5", "LIBYA",       (254.0, 82.0), GOLD,    "below-left"),
    ("6", "SAUDI",       (293.0, 95.0), CRIMSON, "below-right"),
    ("7", "KENYA",       (284.5, 134.5), EMERALD, "right"),
    ("8", "DHAKA",       (346.8, 90.5), GOLD,    "above-right"),
    ("9", "MYANMAR",     (358.0, 102.5), CRIMSON, "below-left"),
    ("10", "TAIPEI",     (384.8, 89.3), COBALT,  "right"),
    ("11", "MELBOURNE",  (403.5, 181.3), EMERALD, "above-left"),
    ("12", "LA",         (88.5, 75.2),  CRIMSON, "below-left"),
]

LEGEND = [
    ("1", "MADRID", CRIMSON, "Spain snap election", "CONFIRMED", "BBC"),
    ("2", "BRUSSELS", COBALT, "Google halts AI centre", "CONFIRMED", "BBC"),
    ("3", "BERN", COBALT, "Swiss arms-export vote", "CONFIRMED", "AJ"),
    ("4", "UKRAINE", CRIMSON, "Zaporizhzhia strikes kill 3; Moscow village capture", "CLAIMED", "AJ"),
    ("5", "LIBYA", GOLD, "Zelenskyy respects Libya's sovereignty after ship hits", "REPORTED", "AJ"),
    ("6", "SAUDI/YEMEN", CRIMSON, "Pakistan sends troops to Saudi; Houthi strikes", "OFFICIAL", "F24"),
    ("7", "KENYA", EMERALD, "Youth star challenges Ruto", "REPORTED", "BBC"),
    ("8", "DHAKA/PAK.", GOLD, "Clash kills 1; collapse 15", "REPORTED", "CNA"),
    ("9", "MYANMAR", CRIMSON, "ICJ Rohingya ruling protest", "CONFIRMED", "AJ"),
    ("10", "TAIPEI", COBALT, "Taiwan final count: DPP doubles seats; KMT holds Taipei", "OFFICIAL", "BBC"),
    ("11", "MELBOURNE", EMERALD, "Coalition ends Labor rule", "OFFICIAL", "GDN"),
    ("12", "LA / MEXICO", CRIMSON, "M5.0 LA quake (40+ aftershocks); MEX 4-2 Haiti WWC", "CONFIRMED", "USGS/AJ"),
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
def art_spain(w=420, h=130):
    s = [svg_open(24, 252, w, h)]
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
def art_space(w=292, h=132):
    # h shortened 144 -> 132 (bottom edge now y=368) so the caption below gets
    # a crisp 6px breathing gap off the box border; art lifted 12px inside.
    s = [svg_open(456, 236, w, h)]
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
def art_knesset(w=240, h=50):
    s = [svg_open(760, 210, w, h)]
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
def art_quake(w=240, h=46):
    s = [svg_open(760, 366, w, h)]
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

# -------------------------------------------------------------- art: spot 1
def art_bank(w=235, h=46):
    s = [svg_open(24, 690, w, 32, vh=46)]
    # facade: pediment + colonnade + steps
    s.append('<polygon points="12,24 60,24 36,6" fill="%s"/>' % INK)
    s.append('<rect x="12" y="24" width="48" height="12" fill="%s"/>' % INK)
    for i in range(4):
        s.append('<rect x="%g" y="27" width="5.4" height="7" fill="%s"/>' % (16.5 + i * 10.8, BG))
    s.append('<rect x="10" y="36" width="52" height="3.2" fill="%s"/>' % INK)
    s.append('<rect x="8" y="39.2" width="56" height="3.2" fill="%s"/>' % INK)
    # FDIC-style shield
    s.append('<path d="M74,7 h24 v13 q0,10 -12,15 q-12,-5 -12,-15 z" fill="%s" stroke="%s" stroke-width="1.6"/>' % (CRIMSON, INK))
    s.append(star5(86, 19, 6, WHITE))
    # CLOSED sign
    s.append('<line x1="150" y1="2" x2="150" y2="14" stroke="%s" stroke-width="1.1"/>' % INK)
    s.append('<line x1="182" y1="2" x2="182" y2="14" stroke="%s" stroke-width="1.1"/>' % INK)
    s.append('<rect x="136" y="14" width="60" height="17" fill="%s" stroke="%s" stroke-width="1.6"/>' % (WHITE, INK))
    s.append('<text x="166" y="26.5" text-anchor="middle" font-family="oswald" font-size="10.5" letter-spacing="2.5" fill="%s">CLOSED</text>' % CRIMSON)
    # padlock (shifted 12 units left so it clears the column divider)
    s.append('<path d="M210,20 v-5 a6,6 0 0 1 12,0 v5" stroke="%s" stroke-width="2.6" fill="none"/>' % INK)
    s.append('<rect x="205" y="20" width="22" height="15" rx="2.5" fill="%s" stroke="%s" stroke-width="1.6"/>' % (GOLD, INK))
    s.append('<circle cx="216" cy="26.5" r="2.2" fill="%s"/>' % INK)
    s.append(close_svg())
    return "".join(s)

def art_chip(w=235, h=46):
    s = [svg_open(24, 778, w, 32, vh=46)]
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

def art_energy(w=235, h=46):
    s = [svg_open(271, 690, w, 32, vh=46)]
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

def art_server(w=235, h=46):
    s = [svg_open(271, 778, w, 32, vh=46)]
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

def art_victoria(w=235, h=46):
    s = [svg_open(518, 690, w, 32, vh=46)]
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

def art_icc(w=235, h=46):
    s = [svg_open(518, 778, w, 32, vh=46)]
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

def art_surf(w=235, h=46):
    s = [svg_open(765, 690, w, 32, vh=46)]
    # leaning longboard
    s.append('<g transform="rotate(-17 52 26)">')
    s.append('<rect x="8" y="19" width="88" height="13" rx="6.5" fill="%s" stroke="%s" stroke-width="1.8"/>' % (BG, INK))
    s.append('<rect x="10" y="23.5" width="84" height="4" fill="%s"/>' % CRIMSON)
    s.append('<line x1="30" y1="25.5" x2="74" y2="25.5" stroke="%s" stroke-width="1" opacity="0.7"/>' % GOLD)
    s.append('</g>')
    s.append('<path d="M12,43 q10,-6 20,0" stroke="%s" stroke-width="1.6" fill="none"/>' % INK)
    s.append('<path d="M26,44 q8,-5 16,0" stroke="%s" stroke-width="1.6" fill="none"/>' % INK)
    # vinyl record
    s.append('<circle cx="132" cy="24" r="17" fill="%s" stroke="%s" stroke-width="1.6"/>' % (INK, INK))
    for r in (6, 9.5, 13):
        s.append('<circle cx="132" cy="24" r="%g" fill="none" stroke="%s" stroke-width="0.9" opacity="0.75"/>' % (r, BG))
    s.append('<circle cx="132" cy="24" r="5" fill="%s"/>' % GOLD)
    s.append('<circle cx="132" cy="24" r="1.3" fill="%s"/>' % BG)
    # sound arcs
    for i, r in enumerate((21, 26, 31)):
        s.append('<path d="M%g,%g A%g,%g 0 0 1 %g,%g" stroke="%s" stroke-width="2" fill="none"/>' % (
            150, 24 - r * 0.32, r, r, 150 + r * 0.94, 24 - r * 0.1, CRIMSON))
    # sun
    s.append(star5(214, 12, 6.5, GOLD, stroke=INK, sw=1.1))
    s.append(close_svg())
    return "".join(s)

def art_sport(w=235, h=46):
    s = [svg_open(765, 778, w, 32, vh=46)]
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
    for num, city, (mx, my), col, placement in PINS:
        lx, ly = mx * MS, (my - MY0) * MS
        if city == "BRUSSELS":
            lx, ly = lx - 1.6, ly - 1.2
        elif city == "BERN":
            lx, ly = lx + 1.6, ly + 1.2
        if placement == "above-left":
            tx, ty, anc = lx - 10, ly - 10, "end"
        elif placement == "above-right":
            tx, ty, anc = lx + 10, ly - 9, "start"
        elif placement == "below-left":
            tx, ty, anc = lx - 10, ly + 16, "end"
        elif placement == "below-right":
            tx, ty, anc = lx + 10, ly + 15, "start"
        else:  # right
            tx, ty, anc = lx + 12, ly + 3, "start"
        if city == "BERN":
            ty = ly + 13
        elif city == "SAUDI":
            ty = ly + 14
        elif city == "MYANMAR":
            ty = ly + 19
        elif city == "DHAKA":
            ty = ly - 12
        maxw = 84 if anc == "start" else 88
        s.append('<text data-maplbl="%s" x="%g" y="%g" text-anchor="%s" font-family="oswald" font-weight="700" '
                 'font-size="7.8" letter-spacing="0.5" fill="%s" stroke="%s" stroke-width="2.2" '
                 'paint-order="stroke" data-maxw="%g">%s</text>' % (city, tx, ty, anc, INK, OCEAN, maxw, city))
        # pin: soft halo + compact solid badge + white numeral
        s.append('<circle cx="%g" cy="%g" r="6.8" fill="%s" opacity="0.30"/>' % (lx, ly, col))
        s.append('<circle cx="%g" cy="%g" r="4.8" fill="%s" stroke="%s" stroke-width="1.3"/>' % (lx, ly, col, INK))
        s.append('<text x="%g" y="%g" text-anchor="middle" font-family="oswald" font-weight="700" font-size="8.5" fill="%s">%s</text>'
                 % (lx, ly + 2.9, WHITE, num))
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

def build_html():
    P = []  # page pieces

    # ================= MASTHEAD =================
    P.append(hline(24, 1000, 8, INK, 1.2))
    P.append(txt(24, 11, 360, 14, "oz caps ink", "WORLD EDITION · 40 VERIFIED DISPATCHES · 8 REGIONS · 14 BEATS",
                 style="letter-spacing:1.7px;font-size:9.2px;line-height:14px;white-space:nowrap;", name="topleft", fitw=360))
    P.append(txt(370, 9, 440, 14, "oz caps ink", '<span style="color:#1E6B45">● OFFICIAL</span> · '
                 '<span style="color:#1B4D7A">● CONFIRMED</span> · '
                 '<span style="color:#C69128">● REPORTED</span> · '
                 '<span style="color:#B8231E">● CLAIMED</span>',
                 style="letter-spacing:.45px;font-size:8.4px;text-align:center;line-height:14px;white-space:nowrap;",
                 name="epikey", fitw=440))
    P.append(txt(820, 11, 180, 14, "oz caps ink tar", "VOL. MMXXVI · NO. 333",
                 style="letter-spacing:1.7px;font-size:9.2px;line-height:14px;", name="vol", fitw=180))
    P.append(hline(24, 1000, 25, INK, 1.2))
    # title row with flanking rules + crimson diamonds
    P.append('<div class="abs" style="left:24px;top:27px;width:976px;height:60px;display:flex;align-items:center">'
             '<div class="flank"></div>'
             '<div class="masttitle" data-name="mast" data-fitw="720">THE SUNDAY ALMANAC</div>'
             '<div class="flank"></div></div>')
    # date banner
    P.append('<div class="abs banner" style="left:24px;top:89px;width:976px;height:26px">'
             '<span data-name="banner" data-fitw="940">SUNDAY, 29 NOVEMBER 2026</span></div>')
    P.append(txt(24, 117, 970, 16, "fr caps ink", "SPAIN SNAP ELECTION · SWISS ARMS VOTE · EUROPE €10B SPACE VOTE · "
                 "ISRAEL COALITION TALKS · LA M5.0 QUAKE · PAKISTAN TROOPS TO SAUDI",
                 style="letter-spacing:1.05px;font-size:10.1px;text-align:center;white-space:nowrap;line-height:16px;", name="subhead", fitw=970))
    # masthead close: double rule
    P.append(hline(24, 1000, 136, INK, 1))
    P.append(hline(24, 1000, 139, INK, 3))

    # ================= HERO TRIAD =================
    # column separators
    P.append(vline(450, 148, 440))
    P.append(vline(754, 148, 440))

    # ---- LEFT LEAD: SPAIN ----
    P.append(pill(24, 148, "EUROPE · SNAP ELECTION", CRIMSON))
    P.append(txt(330, 154, 114, 10, "oz caps", '<span style="color:%s">CONFIRMED</span> · '
                 '<span style="color:%s">BBC/GDN</span>' % (COBALT, INK),
                 style="font-family:oswald;font-size:8.5px;letter-spacing:1px;text-align:right;line-height:10px;",
                 name="tag-spain", fitw=114))
    P.append(txt(24, 172, 420, 78, "pf hl", "Spain Votes in High-Stakes<br>Snap Election",
                 name="hl-spain", fitw=420, fith=78))
    P.append(art_spain())
    P.append(txt(24, 382, 420, 16, "oz caps", "SÁNCHEZ vs FEIJÓO · VOX COALITION IN PLAY",
                 style="color:%s;letter-spacing:1.6px;font-size:10.5px;line-height:16px;" % CRIMSON, name="cap-spain", fitw=420))
    P.append(txt(24, 401, 420, 37, "fr deck", "Polls open across Spain after a housing-law deadlock; "
                 "the conservative bloc and far-right Vox eye power.",
                 style="line-height:1.3em;", name="deck-spain", fith=37))

    # ---- CENTER: SPACE ----
    P.append(pill(456, 148, "SCIENCE · SPACE", COBALT))
    P.append(txt(642, 154, 106, 10, "oz caps", '<span style="color:%s">OFFICIAL</span> · '
                 '<span style="color:%s">GDN/ESA</span>' % (EMERALD, EMERALD),
                 style="font-family:oswald;font-size:8.5px;letter-spacing:1px;text-align:right;line-height:10px;",
                 name="tag-space", fitw=106))
    P.append(txt(456, 172, 292, 60, "pf hl2", "Europe Weighs €10B<br>Human Spaceflight",
                 name="hl-space", fitw=292, fith=60))
    P.append(art_space())
    P.append(txt(456, 374, 292, 16, "oz caps", "FIRST INDEPENDENT ASTRONAUT PROGRAMME",
                 style="color:%s;letter-spacing:1.5px;font-size:10px;line-height:16px;" % COBALT, name="cap-space", fitw=292))
    P.append(txt(456, 392, 292, 40, "fr deck2", "Ministers vote on the continent&#8217;s first independent "
                 "astronaut programme.", name="deck-space", fith=40))

    # ---- RIGHT: two breaking cards ----
    # Card A - Middle East
    P.append(hline(760, 1000, 144, GOLD, 2.5))
    P.append(pill(760, 148, "MIDDLE EAST", GOLD))
    P.append(txt(895, 154, 105, 10, "oz caps", '<span style="color:%s">CONFIRMED</span> · '
                 '<span style="color:%s">F24/BBC</span>' % (COBALT, INK),
                 style="font-family:oswald;font-size:8.5px;letter-spacing:1px;text-align:right;line-height:10px;",
                 name="tag-israel", fitw=105))
    P.append(txt(760, 170, 240, 40, "fr hlS", "NETANYAHU, EISENKOT<br>OPEN COALITION TALKS",
                 name="hl-il", fitw=240, fith=40))
    P.append(art_knesset())
    P.append(txt(760, 262, 240, 31, "fr deckS", "Rivals meet Sunday to break the deadlock via a "
                 "rotating premiership.", name="deck-il", fith=32))
    # Card B - Americas quake
    P.append(hline(760, 1000, 298, CRIMSON, 2.5))
    P.append(pill(760, 302, "AMERICAS · M5.0", CRIMSON))
    P.append(txt(895, 300, 105, 10, "oz caps", '<span style="color:%s">CONFIRMED</span> · '
                 '<span style="color:%s">USGS/BBC</span>' % (COBALT, INK),
                 style="font-family:oswald;font-size:8.5px;letter-spacing:1px;text-align:right;line-height:10px;",
                 name="tag-quake", fitw=105))
    P.append(txt(760, 326, 240, 40, "fr hlS", "M5.0 QUAKE SHAKES LA;<br>LAX FLIGHT ABORTS",
                 name="hl-quake", fitw=240, fith=40))
    P.append(art_quake())
    P.append(txt(760, 413, 240, 25, "fr deckS", "40+ aftershocks rattle Southern California; "
                 "Delta jet aborts landing.", style="line-height:1.15em;", name="deck-quake", fith=25))

    # ================= WORLD DISPATCH MAP BAND =================
    P.append(hline(24, 1000, 440, INK, 1))
    P.append(hline(24, 1000, 443, INK, 3))
    P.append('<div class="abs" style="left:24px;top:445px;width:9px;height:15px;background:%s"></div>' % CRIMSON)
    P.append(txt(40, 444, 300, 20, "pf bandtitle", "World Dispatch",
                 style="font-size:17px;line-height:18px;", name="maptitle", fitw=300))
    P.append(txt(520, 448, 480, 12, "oz caps ink tar", "12 PINNED DISPATCHES · ALL 6 CONTINENTS · 29 NOV 2026 UTC",
                 style="letter-spacing:1.35px;font-size:8.8px;line-height:12px;", name="mapsub", fitw=480))
    P.append(map_band())
    # legend: 12 entries in two clean six-row columns, with full status pills
    legend_row_h = [23, 23, 23, 33, 23, 31]
    for lx, entries in ((478, LEGEND[:6]), (744, LEGEND[6:])):
        ry = 466
        for i, (num, city, col, desc, status, src) in enumerate(entries):
            tagcol = STATUS_COLOR[status]
            tagbg = STATUS_BG[status]
            tag = ('<span class="lgtag" style="color:%s;background:%s;">%s &#183; %s</span>'
                   % (tagcol, tagbg, status, src))
            if city == "UKRAINE":
                block = ('<span class="lgcity" style="color:%s">%s</span><br>'
                         '<span class="lghead">Zaporizhzhia strikes kill 3 '
                         '<span class="lgtag" style="color:%s;background:%s;">CONFIRMED</span>;</span><br>'
                         '<span class="lghead">Moscow village capture (unverified)</span> %s'
                         % (col, city, EMERALD, STATUS_BG["CONFIRMED"], tag))
            elif city == "LA / MEXICO":
                block = ('<span class="lgcity" style="color:%s">%s</span><br>'
                         '<span class="lghead">M5.0 LA quake (40+ aftershocks);</span><br>'
                         '<span class="lghead">MEX 4-2 Haiti WWC</span> %s'
                         % (col, city, tag))
            else:
                block = ('<span class="lgcity" style="color:%s">%s</span><br>'
                         '<span class="lghead">%s</span> %s'
                         % (col, city, desc, tag))
            P.append('<div class="abs lgrow2" style="left:%gpx;top:%gpx;width:256px;height:%gpx">'
                     '<span class="lgnum2" style="background:%s">%s</span>'
                     '<span class="lgblock" data-name="lg%s" data-fitw="234">%s</span></div>'
                     % (lx, ry, legend_row_h[i] - 1, col, num, num, block))
            if i < 5:
                P.append(hline(lx, lx + 256, ry + legend_row_h[i] - 0.5, RULE, 0.8))
            ry += legend_row_h[i]
    P.append(vline(738, 466, 626, RULE, 0.8))

    # ================= LOWER ILLUSTRATED GRID =================
    P.append(hline(24, 1000, 630, INK, 1))
    P.append(hline(24, 1000, 633, INK, 3))
    cols = [
        ("ECONOMY &amp; TECH", CRIMSON, [
            ("U.S. SHUTS UNITED<br>FIDELITY BANK", art_bank(),
             "7th U.S. bank closure of 2026, the largest since 2024 <b>(OFFICIAL · FDIC)</b>."),
            ("NVIDIA CEO FACES<br>CONGRESS SCRUTINY", art_chip(),
             "Export controls and China probes intensify on Jensen Huang <b>(REPORTED · CNA)</b>."),
        ]),
        ("ENERGY &amp; EUROPE", COBALT, [
            ("IEA WARNS OF HARSH<br>WINTER ENERGY SPIKE", art_energy(),
             "Fatih Birol warns pre-war gas system won&#8217;t return <b>(OFFICIAL · BBC/IEA)</b>."),
            ("GOOGLE HALTS BELGIAN<br>AI DATA CENTRE", art_server(),
             "Environmental and permit clash pauses construction <b>(CONFIRMED · BBC)</b>."),
        ]),
        ("ASIA-PACIFIC &amp; JUSTICE", EMERALD, [
            ("VICTORIA LABOR SUFFERS<br>LANDSLIDE LOSS", art_victoria(),
             "Coalition wins 49+ of 88 seats, ending 12-yr rule <b>(OFFICIAL · Gdn)</b>."),
            ("DUTERTE ICC TRIAL<br>SET TO OPEN", art_icc(),
             "81-year-old Duterte faces crimes-against-humanity trial <b>(OFFICIAL · Gdn/AJ)</b>."),
        ]),
        ("CULTURE &amp; SPORT", GOLD, [
            ("BEACH BOYS CO-FOUNDER<br>MIKE LOVE DIES, 85", art_surf(),
             "Voice of &#8220;Good Vibrations&#8221; &amp; &#8220;California Girls&#8221; dies <b>(CONFIRMED · F24)</b>."),
            ("QATAR F1: RUSSELL POLE ·<br>ALAVÉS 2-1 REAL", art_sport(),
             "Bellingham sent off; NZ lead India; Aus PGA winner <b>(CONFIRMED · AJ/BBC)</b>."),
        ]),
    ]
    colx = [24, 271, 518, 765]
    for ci, (sect, col, stories) in enumerate(cols):
        x = colx[ci]
        P.append('<div class="abs" style="left:%gpx;top:638px;width:8px;height:8px;background:%s"></div>' % (x, col))
        P.append(txt(x + 14, 637, 221, 15, "oz caps", sect,
                     style="color:%s;letter-spacing:1.8px;font-size:10.5px;line-height:15px;" % col,
                     name="sect%d" % ci, fitw=221))
        P.append(hline(x + 14, x + 235, 652, col, 1.2))
        if ci > 0:
            P.append(vline(x - 6, 637, 834))
        for si, (head, art, deck) in enumerate(stories):
            hy = 656 if si == 0 else 749
            hh = 30 if si == 0 else 28
            dy = 723 if si == 0 else 811
            P.append(txt(x, hy, 235, hh, "fr hlG", head,
                         style="font-size:11.5px;line-height:1.2em;",
                         name="gh%d-%d" % (ci, si), fitw=235, fith=hh))
            P.append(art)
            P.append(txt(x, dy, 235, 22, "fr deckG", deck,
                         style="font-size:9.2px;line-height:1.18em;",
                         name="gd%d-%d" % (ci, si), fith=22))
        P.append(hline(x, x + 235, 746, RULE, 0.8))

    # ================= GLOBAL WIRE + UTC TIMELINE =================
    P.append(hline(24, 1000, 838, INK, 1))
    P.append(hline(24, 1000, 840, INK, 3))
    milestones = ["00:15 LA M5.0 Quake", "02:17 Taiwan Count", "04:00 Duterte ICC",
                  "05:44 Swiss Arms Vote", "08:04 Spain Polls", "09:15 Israel Talks",
                  "10:27 Pak-Saudi Troops", "10:50 Zaporizhzhia"]
    tline = '<span style="color:%s;font-weight:700;letter-spacing:1px;">29 NOV UTC:</span>' % CRIMSON
    for i, m in enumerate(milestones):
        tline += '<span style="color:%s;margin:0 3px;">&#8594;</span><span>%s</span>' % (GOLD, m)
    P.append(txt(24, 836, 976, 22, "oz", tline,
                 style="background:#EBE4D4;border:1px solid #C9BFA9;border-radius:11px;display:flex;"
                       "align-items:center;justify-content:center;gap:4px;font-size:9.1px;"
                       "letter-spacing:.25px;white-space:nowrap;line-height:20px;",
                 name="wiretime", fitw=974))
    wire_cols = [
        [("ESTONIA", "PM seeks EU ban on Russian athletes", "REPORTED", "Gdn"),
         ("IRELAND", "Row erupts over peacekeeping 'triple lock'", "REPORTED", "BBC"),
         ("UK/PENS.", "£233m Tata transfer halts teacher pensions", "REPORTED", "Gdn"),
         ("UK/MEDIA", "Labour considers Netflix licence fee", "REPORTED", "Gdn"),
         ("MIDEAST", "8 EU states urge PA vote in Q1 2027", "OFFICIAL", "AJ"),
         ("W. BANK", "Settlers assault Spanish reporter", "REPORTED", "AJ")],
        [("BEIJING", "China insists on 'reunification' post-vote", "OFFICIAL", "AJ"),
         ("SYDNEY", "Bondi hero Ahmed al-Ahmed wins Cross of Valour", "OFFICIAL", "AJ"),
         ("SEISMIC", "M5.4 Indonesia, M5.3 Mid-Atl, M5.1 NZ & Vanuatu", "OFFICIAL", "USGS"),
         ("AFRICA", "Senegal's Sima nets 5 for Lens; Kenya youth bid", "CONFIRMED", "F24"),
         ("MEXICO", "UN expert Albanese lands; Costa Rica bars entry", "CONFIRMED", "DW"),
         ("LATAM", "Press freedom warnings across Latin America", "REPORTED", "AJ")],
        [("TENNIS", "GB's Leon Smith ends Davis Cup captaincy", "OFFICIAL", "BBC"),
         ("QATAR F1", "FIA mandates 2 pit stops (27-lap tyre cap)", "OFFICIAL", "ABC"),
         ("CRICKET", "Rising Stars Asia Cup final: Pak A vs SL A", "CONFIRMED", "AJ"),
         ("FOOTBALL", "Canada 4-0 Panama, Mexico 4-2 Haiti qualify WWC", "OFFICIAL", "AJ"),
         ("FOOTBALL", "Arsenal–Man City clash; Liverpool derby revival", "CONFIRMED", "BBC"),
         ("U.S./LAW", "Minneapolis driver, 51, dies from Nov 14 attack", "CONFIRMED", "AJ")],
    ]
    for ci, entries in enumerate(wire_cols):
        x = 24 + ci * 332
        for ri, (city, text, status, src) in enumerate(entries):
            y = 860 + ri * 18.5
            tagcol = STATUS_COLOR[status]
            tagbg = STATUS_BG[status]
            line = ('<b>%s</b> · %s <span class="wiretag" style="color:%s;background:%s;">%s · %s</span>'
                    % (city, text, tagcol, tagbg, status, src))
            P.append('<div class="abs wireline" style="left:%gpx;top:%gpx;width:312px;height:18.5px;" '
                     'data-name="wire%d-%d" data-fitw="312">%s</div>' % (x, y, ci, ri, line))
    P.append(vline(348, 860, 972))
    P.append(vline(680, 860, 972))

    # ================= DATE-CHECK + FOOTER =================
    P.append('<div class="abs datecheck" style="left:24px;top:974px;width:976px;height:19px">'
             '<span data-name="datecheck" data-fitw="960"><b>DATE-CHECK (29 NOV 2026 UTC):</b> '
             'Every dispatch occurred or was first reported on 29 Nov UTC · '
             '<b>EXCLUDED PRIOR-DAY (28 NOV):</b> Myanmar wedding strike · '
             'Argentina Falklands oil ruling · Gaza MSF clinic strike</span></div>')
    P.append('<div class="abs footer" style="left:0px;top:994px;width:1024px;height:30px">'
             '<span data-name="footer" data-fitw="980">THE SUNDAY ALMANAC · 29 NOVEMBER 2026 UTC · '
             '40 VERIFIED DISPATCHES · 8 REGIONS · 14 BEATS · ZERO UNVERIFIED CLAIMS AS FACT</span></div>')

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
.pill { display:inline-flex; align-items:center; height:20px; padding:0 11px;
        color:#fff; font-family:'oswald',sans-serif; font-size:10px; letter-spacing:2.4px;
        text-transform:uppercase; white-space:nowrap; }
.masttitle { font-family:'playfair',serif; font-size:47px; line-height:60px; color:#141210;
             letter-spacing:1.5px; white-space:nowrap; padding:0 22px; }
.flank { flex:1 1 auto; height:1.4px; background:#141210; position:relative; }
.flank::after { content:''; position:absolute; top:-3.4px; width:8px; height:8px; background:#B8231E;
                transform:rotate(45deg); }
.flank:first-child::after { right:-2px; }
.flank:last-child::after  { left:-2px; }
.banner { background:#B8231E; color:#fff; display:flex; align-items:center; justify-content:center; }
.banner span { font-family:'oswald',sans-serif; font-size:20px; letter-spacing:5px; white-space:nowrap; }
.hl  { font-size:30px; line-height:1.24em; letter-spacing:0.2px; }
.hl2 { font-size:22px; line-height:1.28em; letter-spacing:0.2px; }
.hlS { font-size:14.5px; line-height:1.26em; letter-spacing:0.2px; font-weight:700; }
.hlG { font-size:13px; line-height:1.28em; letter-spacing:0.2px; font-weight:700; }
.deck  { font-size:13px; line-height:1.44em; color:#3E382F; }
.deck2 { font-size:12.5px; line-height:1.42em; color:#3E382F; }
.deckS { font-size:10.5px; line-height:1.4em; color:#3E382F; }
.deckG { font-size:11px; line-height:1.38em; color:#3E382F; }
.bandtitle { font-size:21px; line-height:26px; letter-spacing:0.4px; }
.lgrow { display:flex; align-items:center; }
.lgnum { flex:0 0 auto; width:17px; height:17px; border-radius:50%; color:#fff; text-align:center;
         font-family:'oswald',sans-serif; font-size:10.5px; line-height:17px; margin-right:9px; }
.lgtext { white-space:nowrap; font-size:10.5px; color:#3E382F; overflow:hidden; }
.lgtext b { color:#141210; letter-spacing:0.4px; }
.lgrow2 { display:flex; align-items:center; }
.lgnum2 { flex:0 0 16px; width:16px; height:16px; border-radius:50%; color:#fff; text-align:center;
          font-family:'oswald',sans-serif; font-size:9px; line-height:16px; margin-right:7px; }
.lgblock { flex:1 1 auto; min-width:0; white-space:nowrap; overflow:hidden; font-size:9.2px;
           line-height:1.1em; }
.lgcity { font-family:'oswald',sans-serif; font-size:1.05em; font-weight:700; letter-spacing:.45px;
          color:#141210; line-height:1.1em; }
.lghead { font-family:'franklin',sans-serif; font-size:1em; color:#3E382F; line-height:1.1em; }
.lgtag { font-family:'oswald',sans-serif; font-size:.9em; letter-spacing:.3px; line-height:1.1em;
         display:inline-block; padding:0 3px; border-radius:6px; }
.wireline { font-family:'franklin',sans-serif; font-size:9.2px; line-height:18.5px; color:#3E382F;
            white-space:nowrap; overflow:hidden; }
.wireline b { font-family:'oswald',sans-serif; font-size:9.0px; letter-spacing:.65px; color:#141210; }
.wiretag { font-family:'oswald',sans-serif; font-size:8.0px; letter-spacing:.15px;
           display:inline-block; padding:0 2px; border-radius:5px; line-height:1.25; vertical-align:1px; }
.datecheck { background:#EAE2D0; border:1px solid #C9BFA9; display:flex; align-items:center;
             justify-content:center; }
.datecheck span { color:#3E382F; font-family:'franklin',sans-serif; font-size:8.8px;
                  letter-spacing:.2px; white-space:nowrap; }
.datecheck b { color:#141210; font-family:'oswald',sans-serif; font-weight:700; letter-spacing:.45px; }
.footer { background:#141210; display:flex; align-items:center; justify-content:center; }
.footer span { color:#F4EFE4; font-family:'oswald',sans-serif; font-size:10px; letter-spacing:2.6px;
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
        pin_boxes = {c: (p[0] - 9, p[1] - 9, 18, 18) for c, p in pin_pos.items()}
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
                if (cx - ppx) ** 2 + (cy - ppy) ** 2 < 6.8 ** 2:
                    bad.append(("LBL/PIN", cn, pn))
        # pin vs pin (circle distance)
        pn_ = list(pin_pos.items())
        for i in range(len(pn_)):
            for j in range(i + 1, len(pn_)):
                d2 = (pn_[i][1][0] - pn_[j][1][0]) ** 2 + (pn_[i][1][1] - pn_[j][1][1]) ** 2
                if d2 < 9.6 ** 2:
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

        # 300px thumbnail preview (for legibility inspection)
        pg2 = browser.new_page(viewport={"width": W, "height": H}, device_scale_factor=300.0 / 1024)
        pg2.goto((BUILD / "entry.html").as_uri())
        pg2.wait_for_function("window.__fitdone === true", timeout=20000)
        pg2.wait_for_timeout(120)
        pg2.screenshot(path=PREVIEW, clip={"x": 0, "y": 0, "width": W, "height": H})
        browser.close()

    # ---- PIL verification ----
    from PIL import Image
    im = Image.open(OUT_PNG)
    assert im.size == (1024, 1024), "bad size %s" % (im.size,)
    im = im.convert("RGB")
    prev = Image.open(PREVIEW).convert("RGB")
    if prev.size != (300, 300):
        prev = prev.resize((300, 300), Image.LANCZOS)
        prev.save(PREVIEW)
    sz = OUT_PNG.stat().st_size
    print("entry.png: %dx%d, %d bytes (%.1f KiB)" % (im.size[0], im.size[1], sz, sz / 1024))
    assert sz <= 900 * 1024, "PNG too big: %d" % sz
    print("preview: %s (%d bytes)" % (PREVIEW, PREVIEW.stat().st_size))
    print("OK")

if __name__ == "__main__":
    main()
