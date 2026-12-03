"""Original, film-aware pen-and-ink strips. Rendering needs only the stdlib."""

from __future__ import annotations

import base64
import html
import itertools
import json
import math
import random
import re
from functools import lru_cache
from pathlib import Path

PAPER = "#fffdf7"
INK = "#24221f"
FONT_DIR = Path(__file__).resolve().parent.parent / "assets" / "fonts"


@lru_cache(maxsize=1)
def _font():
    data = base64.b64encode((FONT_DIR / "patrick-hand.woff2").read_bytes()).decode(
        "ascii"
    )
    widths = json.loads(
        (FONT_DIR / "patrick-hand-widths.json").read_text(encoding="utf-8")
    )
    return data, widths


def _measure(text, size=19):
    return sum(_font()[1].get(c, 0.65) for c in text) * size


def _wrap(text, width, size=19):
    """Wrap using the embedded font's advance widths; never truncate."""
    lines, line = [], ""
    for word in text.split():
        candidate = (line + " " + word).strip()
        if line and _measure(candidate, size) > width:
            lines.append(line)
            line = word
        else:
            line = candidate
    if line:
        lines.append(line)
    return lines or [""]


def _text(x, y, lines, size=19, anchor="start", css="", line_height=None):
    spans = "".join(
        f'<tspan x="{x:.1f}" dy="{0 if i == 0 else line_height or size * 1.22:.1f}">{html.escape(line)}</tspan>'
        for i, line in enumerate(lines)
    )
    return f'<text class="{css}" x="{x:.1f}" y="{y:.1f}" font-size="{size}" text-anchor="{anchor}">{spans}</text>'


def _path(d, fill="none", stroke=1.8, extra=""):
    return f'<path d="{d}" fill="{fill}" stroke-width="{stroke}" {extra}/>'


def _line(rng, x1, y1, x2, y2, stroke=1.8):
    dx, dy = x2 - x1, y2 - y1
    length = math.hypot(dx, dy) or 1
    wobble = rng.uniform(-0.8, 0.8)
    return _path(
        f"M{x1:.2f},{y1:.2f} Q{(x1 + x2) / 2 - dy / length * wobble:.2f},{(y1 + y2) / 2 + dx / length * wobble:.2f} {x2:.2f},{y2:.2f}",
        stroke=stroke,
    )


def _poly(rng, points, fill="none", close=False, stroke=1.8):
    if close:
        points = points + [points[0]]
    d = f"M{points[0][0]:.2f},{points[0][1]:.2f}"
    for (x1, y1), (x2, y2) in itertools.pairwise(points):
        jitter = rng.uniform(-0.5, 0.5)
        d += f" Q{(x1 + x2) / 2 + jitter:.2f},{(y1 + y2) / 2 - jitter:.2f} {x2:.2f},{y2:.2f}"
    return _path(d + (" Z" if close else ""), fill, stroke)


def _circle(rng, x, y, r, fill="none", stroke=1.8):
    """Continuous curves give a drawn circle, rather than a jagged polygon."""
    ry, k = r * rng.uniform(0.96, 1.04), 0.5523
    return _path(
        f"M{x + r:.2f},{y:.2f} "
        f"C{x + r:.2f},{y + ry * k:.2f} {x + r * k:.2f},{y + ry:.2f} {x:.2f},{y + ry:.2f} "
        f"C{x - r * k:.2f},{y + ry:.2f} {x - r:.2f},{y + ry * k:.2f} {x - r:.2f},{y:.2f} "
        f"C{x - r:.2f},{y - ry * k:.2f} {x - r * k:.2f},{y - ry:.2f} {x:.2f},{y - ry:.2f} "
        f"C{x + r * k:.2f},{y - ry:.2f} {x + r:.2f},{y - ry * k:.2f} {x + r:.2f},{y:.2f} Z",
        fill,
        stroke,
    )


def _label(x, y, text, size=12, anchor="middle"):
    return _text(x, y, [text], size, anchor, "annotation")


def _arrow(rng, points, dashed=False):
    body = _poly(rng, points, stroke=1.2)
    if dashed:
        body = body.replace(
            'stroke-width="1.2"', 'stroke-width="1.2" stroke-dasharray="4 5"'
        )
    x, y = points[-1]
    px, py = points[-2]
    a = math.atan2(y - py, x - px)
    head = [
        (x - 7 * math.cos(a - 0.45), y - 7 * math.sin(a - 0.45)),
        (x, y),
        (x - 7 * math.cos(a + 0.45), y - 7 * math.sin(a + 0.45)),
    ]
    return body + _poly(rng, head, stroke=1.2)


def _person(rng, x, floor=182, pose="stand", hair="bob", facing=1, tilt=0):
    """Articulated shoulders, elbows and knees make the gesture readable."""
    sitting = pose in ("sit", "slump")
    cy, hip = (-69, -28) if sitting else (-99, -42)
    neck, shoulder = cy + 12, cy + 23
    lean = 9 if pose in ("slump", "run") else 0
    out = [
        _circle(rng, lean, cy, 11.5, PAPER),
        _poly(rng, [(lean, neck), (lean / 2, hip - 17), (0, hip)]),
    ]
    if hair == "bob":
        out += [
            _path(
                f"M{lean - 11},{cy + 5} C{lean - 18},{cy - 25} {lean + 15},{cy - 24} {lean + 13},{cy + 13} L{lean + 17},{cy + 24}",
                stroke=2.4,
            ),
            _path(f"M{lean - 11},{cy - 3} L{lean - 15},{cy + 23}", stroke=2.4),
        ]
    elif hair == "tuft":
        out.append(
            _poly(
                rng,
                [
                    (lean - 9, cy - 9),
                    (lean - 5, cy - 16),
                    (lean, cy - 11),
                    (lean + 5, cy - 16),
                    (lean + 10, cy - 8),
                ],
            )
        )
    elif hair == "bun":
        out += [
            _circle(rng, lean - 10, cy - 11, 5, INK),
            _path(
                f"M{lean - 10},{cy - 4} Q{lean - 2},{cy - 21} {lean + 10},{cy - 5}",
                stroke=2.6,
            ),
        ]
    arms = {
        "stand": [
            [(lean, shoulder), (-13, shoulder + 17), (-15, shoulder + 30)],
            [(lean, shoulder), (13, shoulder + 16), (16, shoulder + 29)],
        ],
        "talk": [
            [(lean, shoulder), (-13, shoulder + 17), (-15, shoulder + 30)],
            [(lean, shoulder), (18, shoulder + 8), (30, shoulder - 7)],
        ],
        "think": [
            [(lean, shoulder), (-15, shoulder + 18), (8, shoulder + 20)],
            [(lean, shoulder), (17, shoulder + 10), (10, cy + 9)],
        ],
        "shrug": [
            [(lean, shoulder), (-17, shoulder + 9), (-28, shoulder - 4)],
            [(lean, shoulder), (17, shoulder + 9), (28, shoulder - 4)],
        ],
        "reach": [
            [(lean, shoulder), (-19, shoulder - 16), (-29, shoulder - 31)],
            [(lean, shoulder), (18, shoulder - 15), (29, shoulder - 33)],
        ],
        "run": [
            [(lean, shoulder), (-10, shoulder + 13), (-26, shoulder + 4)],
            [(lean, shoulder), (22, shoulder - 8), (28, shoulder - 22)],
        ],
        "sit": [
            [(lean, shoulder), (-12, shoulder + 19), (10, hip - 5)],
            [(lean, shoulder), (19, shoulder + 16), (27, hip - 4)],
        ],
        "slump": [
            [(lean, shoulder), (24, shoulder + 14), (28, hip - 5)],
            [(lean, shoulder), (20, shoulder + 3), (15, cy + 8)],
        ],
    }
    out.extend(_poly(rng, points) for points in arms.get(pose, arms["stand"]))
    if sitting:
        legs = [
            [(0, hip), (26, hip + 2), (30, 0), (38, 0)],
            [(0, hip), (-10, hip + 15), (-15, 0), (-8, 0)],
        ]
    elif pose == "run":
        legs = [
            [(0, hip), (-20, hip + 21), (-34, hip + 15)],
            [(0, hip), (20, hip + 18), (10, 0), (18, 0)],
        ]
    else:
        legs = [
            [(0, hip), (-8, hip + 22), (-15, 0), (-9, 0)],
            [(0, hip), (9, hip + 23), (17, 0), (23, 0)],
        ]
    out.extend(_poly(rng, leg) for leg in legs)
    return f'<g class="character" transform="translate({x} {floor}) rotate({tilt}) scale({facing} 1)">{"".join(out)}</g>'


def _sofa(rng, x=110, y=160, width=138):
    return "".join(
        [
            _path(
                f"M{x - 5},{y} L{x - 5},{y - 24} Q{x + width / 2},{y - 32} {x + width + 5},{y - 24} L{x + width + 5},{y}",
                PAPER,
            ),
            _poly(
                rng,
                [
                    (x - 12, y - 9),
                    (x, y - 9),
                    (x + 3, y + 14),
                    (x + width - 3, y + 14),
                    (x + width, y - 9),
                    (x + width + 12, y - 9),
                    (x + width + 12, y + 28),
                    (x - 12, y + 28),
                ],
                PAPER,
                True,
            ),
            _line(rng, x + width / 2, y + 14, x + width / 2, y + 27, 1),
            _line(rng, x - 6, y + 28, x - 6, y + 34),
            _line(rng, x + width + 6, y + 28, x + width + 6, y + 34),
        ]
    )


def _rat(rng, x, y):
    return "".join(
        [
            _path(f"M{x - 8},{y + 5} Q{x - 29},{y + 16} {x - 25},{y + 2}", stroke=1.2),
            _path(
                f"M{x - 11},{y + 5} Q{x - 12},{y - 9} {x + 4},{y - 5} L{x + 13},{y + 1} L{x + 4},{y + 6} Z",
                PAPER,
            ),
            _circle(rng, x + 1, y - 6, 4, PAPER),
            _circle(rng, x + 7, y - 1, 0.8, INK, 0.8),
            _line(rng, x - 4, y + 5, x - 6, y + 9, 1),
            _line(rng, x + 2, y + 5, x + 4, y + 8, 1),
        ]
    )


def _scene_for(film, review):
    subject, words = (film + " " + review).casefold(), review.casefold()
    if "imitation game" in words and "shutter island" in words:
        return "remix"
    # Recognizable film subjects take priority over incidental words in a review.
    film_themes = [
        ("duel", r"gladiator|karate|bāhubali"),
        ("desert", r"dune"),
        ("voyage", r"odyssey"),
        ("traps", r"home alone"),
        ("numbers", r"rain man"),
        ("grid", r"tron"),
        ("web", r"spider-man"),
        ("hotel", r"grand budapest"),
        ("winter", r"clashing through the snow"),
        ("feelings", r"the intern|fireflies|manchester"),
        ("rewatch", r"ratatouille"),
        (
            "space",
            r"martian|interstellar|hail mary|star wars|empire strikes|avatar",
        ),
        ("time", r"tenet|50 first dates"),
        ("theory", r"beautiful mind|angry men|detectives"),
        ("finance", r"margin call|shopaholic|materialists|devil wears"),
        ("lab", r"frankenstein|mickey 17|bugonia|big hero|disclosure"),
        ("magic", r"harry potter|spirited away|wonka"),
        (
            "action",
            r"^f1$|driver|dhurandhar|basterds",
        ),
        (
            "romance",
            r"pride|prejudice|call me by your name|pretty woman|wuthering|bridget",
        ),
    ]
    for name, pattern in film_themes:
        if re.search(pattern, film.casefold()):
            return name
    themes = [
        ("rewatch", r"ratatouille|comfort|rewatch|again and again|every.*week"),
        (
            "space",
            r"martian|interstellar|hail mary|star wars|dune|odyssey|space|planet",
        ),
        ("time", r"tenet|time travel|beginning|timeline"),
        (
            "theory",
            r"beautiful mind|angry men|detectiv|mystery|plot twist|theor|confus",
        ),
        ("journey", r"pather panchali|train|journey|terminal"),
        (
            "feelings",
            r"fireflies|manchester|cried|crying|tears|gut wrench|heartbreak|buried alone",
        ),
        (
            "music",
            r"la la land|whiplash|soundtrack|music|michael|yesterday|soul|unknown|coco",
        ),
        ("action", r"\bf1\b|driver|gladiator|spider-man|karate|action|stunt|fight"),
        (
            "romance",
            r"pride|prejudice|romance|romantic|rom\s?com|yearning|wuthering|bridget",
        ),
    ]
    for name, pattern in themes:
        if re.search(pattern, subject):
            return name
    return (
        "expectations"
        if re.search(r"meh|boring|ugly|disappoint|waste|terrible", words)
        else "cinema"
    )


STAGING = {
    "rewatch": (55, 145, 113),
    "journey": (45, 79, 82),
    "space": (18, 118, 82),
    "time": (8, 171, 82),
    "theory": (17, 65, 82),
    "feelings": (8, 148, 113),
    "music": (8, 98, 82),
    "action": (33, 167, 82),
    "expectations": (10, 121, 82),
    "romance": (10, 101, 82),
    "cinema": (17, 92, 82),
    "finance": (8, 68, 82),
    "lab": (18, 75, 82),
    "magic": (8, 92, 82),
    "duel": (15, 90, 82),
    "desert": (10, 78, 82),
    "voyage": (5, 107, 65),
    "traps": (10, 91, 65),
    "numbers": (15, 74, 82),
    "grid": (15, 155, 88),
    "web": (0, 170, 82),
    "hotel": (0, 76, 82),
    "winter": (10, 84, 82),
    "remix": (15, 58, 82),
}


def _film_scene(rng, name, stage, hair, second):
    """Subject-specific visual jokes for older films in the archive."""
    line = lambda *a: _line(rng, *a)
    poly = lambda points, **kw: _poly(rng, points, **kw)
    circle = lambda *a, **kw: _circle(rng, *a, **kw)
    person = lambda x, **kw: _person(rng, x, hair=hair, **kw)
    out = []
    if name == "duel":
        out = [
            person(90, pose="talk"),
            _person(rng, 244, pose="talk", hair=second, facing=-1),
            line(120, 99, 187, 55),
            line(214, 99, 158, 54),
            line(119, 93, 128, 108),
            line(207, 108, 220, 93),
            _path("M158,48 l6,-10 M175,48 l5,-8 M169,40 v-9", stroke=1),
            line(30, 189, 310, 189, 0.9),
            _label(174, 213, "peer review, but louder."),
        ]
        for x in [38, 59, 286, 307]:
            out.append(_path(f"M{x},167 v-18 q7,-7 14,0 v18", stroke=0.8))
    elif name == "desert":
        out = [
            _path("M13,180 Q74,140 158,171 Q240,122 328,177", stroke=1.1),
            _path("M17,195 Q105,167 183,195 Q258,180 326,195", stroke=0.8),
            person(78, pose="think" if not stage else "reach"),
            _path(
                "M215,168 C180,150 187,102 217,90 C247,75 283,101 282,136 L273,166",
                PAPER,
                1.5,
            ),
            _path(
                "M217,90 C187,105 197,151 223,155 C250,160 269,129 253,106 C244,93 228,91 217,90 Z",
                PAPER,
                1.3,
            ),
            _path(
                "M218,101 C204,111 205,135 222,142 C240,146 251,127 243,115 C236,105 225,101 218,101 Z",
                INK,
                1,
            ),
            _arrow(rng, [(299, 92), (285, 106), (268, 116)], True),
            _label(265, 70, "public transport"),
            _label(89, 211, "walk without rhythm."),
        ]
        for x in range(130, 185, 13):
            out.append(_path(f"M{x},180 l4,2", stroke=1.1))
        for x, y in [
            (213, 101),
            (201, 115),
            (206, 137),
            (223, 150),
            (247, 137),
            (254, 117),
        ]:
            out.append(line(x, y, 227 + (x - 227) * 0.77, 123 + (y - 123) * 0.77, 0.9))
    elif name == "voyage":
        out = [
            person(107, floor=164, pose="think"),
            _path("M48,156 Q164,164 296,146 L275,179 Q163,199 69,178 Z", PAPER, 1.5),
            line(185, 43, 185, 162),
            _path("M191,49 Q250,79 264,127 Q223,115 191,130 Z", PAPER, 1.2),
            _path("M185,48 L150,132 L180,130", stroke=1),
            _arrow(
                rng,
                [
                    (25, 134),
                    (22, 83),
                    (48, 58),
                    (70, 81),
                    (60, 108),
                    (38, 100),
                    (47, 80),
                ],
                True,
            ),
            _label(77, 37, "one quick trip"),
            _label(218, 214, "estimated arrival: eventually."),
        ]
        for x in [20, 71, 122, 173, 224, 275]:
            out.append(_path(f"M{x},196 q12,-7 25,0 q12,7 25,0", stroke=0.8))
    elif name == "traps":
        out = [
            _path("M224,187 V51 H308 V187 M231,187 V58 H300 V187", stroke=1.2),
            circle(290, 123, 2, fill=INK),
            person(91, floor=164, pose="think" if not stage else "talk"),
            line(35, 188, 316, 188, 0.9),
            line(197, 38, 197, 105),
            poly(
                [(186, 106), (207, 106), (204, 129), (189, 129)], close=True, fill=PAPER
            ),
            _path("M186,108 q10,-10 21,0", stroke=0.9),
            _arrow(rng, [(190, 143), (170, 167), (146, 177)], True),
            _label(188, 30, "home security"),
            _label(200, 212, "installation was the fun part."),
        ]
        for x, y in [(134, 180), (150, 182), (171, 181)]:
            circle_svg = circle(x, y, 3, stroke=1)
            out.append(circle_svg)
        out += [
            poly(
                [(50, 166), (111, 166), (111, 174), (50, 174)], close=True, fill=PAPER
            ),
            line(62, 174, 62, 188),
            line(100, 174, 100, 188),
        ]
    elif name == "numbers":
        out = [
            person(74, pose="think"),
            _person(rng, 290, pose="shrug", hair=second, facing=-1),
            _path("M118,136 L247,136 L265,165 L106,165 Z", PAPER, 1.2),
            line(114, 165, 111, 192),
            line(255, 165, 258, 192),
            _label(186, 91, "246."),
            _label(187, 213, "the arithmetic checks out."),
        ]
        for i in range(46):
            x, y = 129 + (i % 10) * 11 + rng.uniform(-3, 3), 143 + (i // 10) * 3
            out.append(line(x, y, x + rng.uniform(-5, 5), y + 5, 0.65))
    elif name == "grid":
        out = [
            person(155, floor=157, pose="sit"),
            circle(115, 174, 21, stroke=2),
            circle(229, 174, 21, stroke=2),
            poly(
                [(114, 170), (137, 143), (174, 143), (194, 166), (229, 170)], stroke=2
            ),
            _path("M92,172 H20 M92,178 H20 M192,165 l8,-15 l10,1", stroke=1.2),
            _label(170, 45, "a very expensive screensaver"),
            _label(259, 209, "no brakes. great music."),
        ]
        if stage:
            bike = "".join(out[:5])
            out[:5] = [f'<g transform="translate({12 * min(stage, 2)} 0)">{bike}</g>']
        for y in [192, 198]:
            out.append(line(12, y, 327, y, 0.6))
        for x in [22, 79, 136, 193, 250, 307]:
            out.append(line(170, 184, x, 198, 0.55))
    elif name == "web":
        out = [
            poly(
                [(14, 215), (14, 158), (61, 158), (61, 215)],
                close=True,
                fill=PAPER,
                stroke=1,
            ),
            poly(
                [(118, 215), (118, 188), (216, 188), (216, 215)],
                close=True,
                fill=PAPER,
                stroke=1,
            ),
            poly(
                [(267, 215), (267, 126), (325, 126), (325, 215)],
                close=True,
                fill=PAPER,
                stroke=1,
            ),
            person(170, floor=188, pose="reach"),
            line(199, 79, 296, 18, 0.8),
            _label(99, 33, "commuting, improved."),
        ]
        for x in [277, 296, 315]:
            out.append(line(296, 18, x, 83, 0.65))
        out += [_path("M285,54 Q295,46 305,54 M279,73 Q296,63 314,73", stroke=0.65)]
        for x in [24, 43, 277, 300]:
            for y in [170, 191]:
                out.append(
                    poly(
                        [(x, y), (x + 9, y), (x + 9, y + 10), (x, y + 10)],
                        close=True,
                        stroke=0.6,
                    )
                )
    elif name == "hotel":
        out = [
            poly(
                [(135, 179), (135, 74), (306, 74), (306, 179)], close=True, stroke=1.1
            ),
            _path("M126,74 L153,46 H288 L315,74 Z", PAPER, 1.1),
            _label(222, 38, "GRAND BUDAPEST"),
            _path("M204,179 V143 Q221,119 238,143 V179", stroke=1),
            person(76, pose="talk" if not stage else "shrug"),
            _path("M60,68 h31 l-4,-9 H66 Z", PAPER, 1),
            line(25, 190, 323, 190, 0.8),
            _label(227, 212, "aspect ratio negotiable."),
        ]
        for x in [151, 184, 246, 279]:
            for y in [87, 113, 146]:
                out.append(
                    poly(
                        [(x, y), (x + 13, y), (x + 13, y + 16), (x, y + 16)],
                        close=True,
                        stroke=0.8,
                    )
                )
        for x, y in [(99, 164), (114, 173)]:
            out += [
                poly(
                    [(x, y), (x + 21, y), (x + 21, y + 17), (x, y + 17)],
                    close=True,
                    fill=PAPER,
                    stroke=1,
                ),
                _path(f"M{x + 6},{y} v-5 h9 v5", stroke=1),
            ]
    elif name == "winter":
        out = [
            person(84, pose="shrug"),
            circle(230, 163, 28, fill=PAPER),
            circle(230, 122, 18, fill=PAPER),
            _path("M204,106 h51 M213,106 V85 H246 V106", PAPER, 1),
            circle(224, 119, 1.2, fill=INK),
            circle(236, 119, 1.2, fill=INK),
            poly(
                [(231, 125), (250, 128), (231, 131)], close=True, fill=PAPER, stroke=0.9
            ),
            line(206, 147, 188, 136),
            line(254, 146, 271, 132),
            poly(
                [(259, 86), (300, 86), (300, 117), (259, 117)],
                close=True,
                fill=PAPER,
                stroke=1,
            ),
            _label(280, 107, "½", size=20),
            line(280, 117, 272, 137, 1),
            _path("M17,193 Q66,182 119,193 T221,193 T326,193", stroke=0.8),
            _label(226, 213, "a cold review."),
        ]
        for x, y in [(40, 49), (146, 66), (181, 104), (310, 155), (287, 40)]:
            out += [line(x - 3, y, x + 3, y, 0.7), line(x, y - 3, x, y + 3, 0.7)]
    elif name == "remix":
        out = [
            person(58, pose="shrug"),
            poly([(109, 42), (216, 42), (216, 81), (109, 81)], close=True, stroke=1),
            poly([(230, 42), (331, 42), (331, 81), (230, 81)], close=True, stroke=1),
            _label(162, 66, "The Imitation Game", size=12),
            _label(280, 66, "Shutter Island", size=12),
            _arrow(rng, [(162, 84), (214, 114)]),
            _arrow(rng, [(280, 84), (245, 114)]),
            circle(235, 125, 8, fill=PAPER),
            _path("M209,139 Q218,112 229,138", PAPER, 1),
            _path("M202,138 H267 L258,164 H216 Z", PAPER, 1.3),
            line(202, 138, 191, 125),
            circle(220, 173, 6),
            circle(254, 173, 6),
            _label(237, 205, "results may vary."),
            line(27, 188, 98, 188, 0.8),
        ]
    return "".join(out)


def _scene(rng, name, stage, hair, second, film):
    """A 340 × 216 stage. Props and gestures develop between panels."""
    if name in {
        "duel",
        "desert",
        "voyage",
        "traps",
        "numbers",
        "grid",
        "web",
        "hotel",
        "winter",
        "remix",
    }:
        return _film_scene(rng, name, stage, hair, second)
    out = []
    line = lambda *args: _line(rng, *args)
    poly = lambda pts, **kw: _poly(rng, pts, **kw)
    circle = lambda *args, **kw: _circle(rng, *args, **kw)
    person = lambda x, **kw: _person(rng, x, hair=hair, **kw)
    if name == "rewatch":
        out += [
            _sofa(rng),
            poly([(30, 103), (91, 105), (91, 150), (30, 148)], close=True),
            line(60, 150, 60, 169),
            line(43, 169, 78, 169),
            _rat(rng, 62, 130)
            if "ratatouille" in film.casefold()
            else _path("M43,136 Q60,111 80,132", stroke=1.2),
            person(145, pose="sit", facing=-1),
            _person(rng, 217, pose="slump" if stage else "sit", hair=second, facing=-1),
            _arrow(rng, [(279, 157), (298, 135), (288, 106), (259, 101)], True),
            _label(291, 85, "repeat."),
            line(24, 194, 305, 194, 0.9),
        ]
        for i in range(2 + min(stage, 4) * 2):
            out.append(
                poly(
                    [
                        (265 + i * 2, 182 - i * 4),
                        (285 + i * 2, 181 - i * 4),
                        (285 + i * 2, 185 - i * 4),
                        (265 + i * 2, 186 - i * 4),
                    ],
                    close=True,
                    fill=PAPER,
                    stroke=1,
                )
            )
        if "ratatouille" in film.casefold():
            # The comfort film has quietly become a weekly therapy appointment.
            out = [
                _sofa(rng, x=155, width=136),
                person(207, pose="sit", facing=-1),
                poly(
                    [(49, 145), (111, 145), (111, 152), (49, 152)],
                    close=True,
                    fill=PAPER,
                ),
                line(58, 152, 54, 191),
                line(103, 152, 108, 191),
                _rat(rng, 78, 135),
                _path(
                    "M70,128 v-9 q-7,-10 1,-12 q5,-10 11,-2 q12,-2 10,9 l-5,3 v11 Z",
                    PAPER,
                    1,
                ),
                poly(
                    [(100, 134), (115, 128), (122, 142), (107, 148)],
                    close=True,
                    fill=PAPER,
                    stroke=1,
                ),
                _label(88, 84, "same time next week?"),
                _arrow(rng, [(300, 143), (314, 116), (298, 97), (272, 97)], True),
                line(29, 195, 323, 195, 0.8),
                _label(203, 212, "emotional support rat."),
            ]
    elif name == "space":
        out += [
            _path("M20,182 Q171,150 322,183", stroke=1.2),
            circle(255, 72, 38, fill=PAPER, stroke=1.3),
            _path("M221,60 Q253,69 286,56 M223,83 Q251,95 287,78", stroke=0.8),
            person(118, pose="reach" if stage else "think"),
            circle(118, 83, 19, stroke=1),
            poly(
                [(88, 116), (100, 114), (101, 148), (88, 151)], close=True, fill=PAPER
            ),
            _arrow(rng, [(152, 148), (178, 122), (204, 121)], True),
            _label(185, 111, "home?"),
            _label(250, 201, "a reasonable distance"),
        ]
        for sx, sy in [(47, 72), (185, 38), (313, 115), (77, 38), (315, 38)]:
            out += [
                line(sx - 3, sy, sx + 3, sy, 0.8),
                line(sx, sy - 3, sx, sy + 3, 0.8),
            ]
        for i in range(3 + min(stage, 5)):
            out.append(_path(f"M{153 + i * 13},{175 + i % 2 * 3} l4,1", stroke=1.6))
    elif name == "time":
        out += [
            person(171, pose="think" if not stage else "shrug"),
            _arrow(rng, [(40, 84), (105, 59), (171, 48), (251, 60), (291, 88)]),
            _arrow(rng, [(294, 111), (258, 133), (222, 137)], True),
            _arrow(rng, [(116, 137), (79, 131), (42, 108)], True),
            _label(170, 28, "chronology, allegedly"),
            _label(47, 105, "end"),
            _label(288, 105, "start"),
            line(118, 187, 216, 187, 0.9),
        ]
        if stage:
            out.append(
                _arrow(
                    rng,
                    [
                        (155, 150),
                        (143, 130),
                        (153, 106),
                        (183, 102),
                        (198, 122),
                        (183, 145),
                    ],
                    True,
                )
            )
    elif name == "theory":
        out += [
            poly([(106, 37), (308, 40), (307, 146), (105, 144)], close=True),
            line(128, 146, 120, 185),
            line(286, 146, 295, 185),
            person(65, pose="think" if not stage else "talk"),
            _label(207, 61, "working theory"),
        ]
        nodes = [(135, 88), (194, 81), (271, 93), (162, 119), (235, 125)]
        for i, (x, y) in enumerate(nodes):
            out.append(circle(x, y, 7, stroke=1))
            for nx, ny in nodes[i + 1 : i + 2 + min(stage, 2)]:
                out.append(line(x + 7, y, nx - 7, ny, 0.8))
        out += [
            _label(
                237, 169, "seems perfectly clear." if not stage else "okay. new theory."
            ),
            line(30, 188, 313, 188, 0.8),
        ]
    elif name == "journey":
        out += [
            line(12, 183, 326, 183, 1.1),
            line(12, 193, 326, 193, 0.7),
            _path("M13,112 Q39,80 65,110 Q90,81 116,110", stroke=0.8),
            poly([(170, 125), (170, 73), (307, 73), (314, 126)], close=True),
            line(170, 112, 312, 112, 1),
            circle(192, 132, 10),
            circle(290, 132, 10),
        ]
        for x in [183, 218, 253, 288]:
            out.append(
                poly(
                    [(x, 84), (x + 17, 84), (x + 17, 103), (x, 103)],
                    close=True,
                    stroke=1,
                )
            )
        out += [
            person(79, pose="stand" if not stage else "talk"),
            _person(rng, 128, hair=second, facing=-1),
            _label(244, 160, "somewhere, eventually."),
        ]
        for x in range(20, 325, 19):
            out.append(line(x, 193, x - 4, 200, 0.7))
    elif name == "feelings":
        out += [
            line(79, 157, 212, 157),
            line(79, 165, 212, 165),
            line(87, 145, 204, 145),
            line(89, 134, 203, 134),
            line(90, 165, 87, 189),
            line(202, 165, 207, 189),
            person(148, pose="slump", floor=184),
            _path(
                "M268,187 Q264,124 279,63 M270,120 L245,95 M273,99 L299,79", stroke=2.3
            ),
            _path("M244,95 Q225,63 254,45 Q276,24 302,48 Q328,55 314,79", stroke=1),
            poly([(48, 168), (72, 168), (72, 187), (48, 187)], close=True),
            _path("M56,169 l-3,-11 l10,4 l5,-8 l-2,14", PAPER, 1),
            line(22, 190, 324, 190, 0.8),
            _label(89, 212, "emotional baggage goes here."),
        ]
        for i in range(min(stage, 4) + 1):
            x = 222 + i * 12
            out.append(
                poly(
                    [(x, 183), (x + 4, 178), (x + 10, 185), (x + 6, 189), (x - 2, 188)],
                    stroke=0.8,
                )
            )
    elif name == "music":
        out += [
            circle(223, 112, 58, fill=INK),
            circle(223, 112, 19, fill=PAPER, stroke=1),
            circle(223, 112, 3, fill=INK),
            person(98, pose="run" if stage else "reach", tilt=-9),
            line(40, 188, 303, 188, 0.9),
            _label(227, 202, "the soundtrack understood."),
        ]
        for x, y in [(44, 71), (143, 44), (308, 95)]:
            out += [
                _path(f"M{x},{y} v-18 l11,-3 v17 M{x},{y - 17} l11,-3", stroke=1.3),
                circle(x - 3, y + 1, 3, fill=INK, stroke=0.6),
                circle(x + 8, y - 2, 3, fill=INK, stroke=0.6),
            ]
        for r in [31, 47]:
            out.append(
                _path(
                    f"M{223 + r},112 A{r},{r} 0 0 0 223,{112 - r}",
                    stroke=0.6,
                    extra=f'stroke="{PAPER}"',
                )
            )
    elif name == "action":
        out += [
            person(166, pose="sit", floor=157),
            _path(
                "M89,167 L108,145 L131,145 L140,165 L193,163 L210,143 L236,148 L260,170 L275,173 L275,182 L87,182 Z",
                PAPER,
            ),
            circle(120, 181, 15, fill=PAPER),
            circle(244, 181, 15, fill=PAPER),
            circle(120, 181, 5),
            circle(244, 181, 5),
            line(92, 153, 78, 149),
            line(77, 143, 78, 161),
            _arrow(rng, [(218, 166), (254, 153), (289, 124)]),
            _label(258, 106, "physics (optional)"),
            line(27, 198, 318, 198, 0.9),
        ]
        for x, y in [(64, 113), (80, 143), (58, 167)]:
            out.append(line(x, y, x + 31, y - 4, 0.9))
        if stage:
            out += [
                _path("M268,186 l8,-16 l8,17 l-16,0 Z", PAPER, 1),
                _label(278, 207, "minor obstacle"),
            ]
    elif name == "finance":
        out += [
            _arrow(rng, [(131, 165), (131, 48)]),
            _arrow(rng, [(131, 165), (310, 165)]),
            _label(211, 37, "a perfectly sound investment"),
            poly(
                [
                    (143, 139),
                    (172, 119),
                    (197, 123),
                    (226, 83),
                    (249, 104),
                    (268, 62),
                    (290, 154),
                ],
                stroke=1.3,
            ),
            _label(292, 180, "oops."),
            person(68, pose="think" if not stage else "shrug"),
            line(23, 190, 316, 190, 0.8),
        ]
        for x, y in [(173, 180), (201, 183), (229, 181)]:
            out += [
                poly(
                    [(x, y), (x + 19, y), (x + 19, y + 15), (x, y + 15)],
                    close=True,
                    fill=PAPER,
                    stroke=1,
                ),
                _path(f"M{x + 5},{y} v-7 q5,-6 10,0 v7", stroke=1),
            ]
    elif name == "lab":
        out += [
            person(75, pose="think" if not stage else "shrug"),
            poly(
                [(145, 156), (311, 156), (311, 164), (145, 164)], close=True, fill=PAPER
            ),
            line(155, 164, 150, 192),
            line(299, 164, 304, 192),
            _path(
                "M214,74 l-4,35 l-30,36 q-4,10 8,10 h67 q11,0 5,-10 l-29,-36 l-4,-35 Z",
                PAPER,
                1.5,
            ),
            _path(
                "M199,129 q21,9 47,0 l13,19 q3,6 -6,6 h-64 q-8,0 -4,-6 Z", stroke=0.9
            ),
            circle(219, 140, 4, stroke=1),
            circle(231, 120, 3, stroke=1),
            circle(216, 98, 2, stroke=1),
            _label(223, 42, "what could possibly go wrong?"),
            line(30, 194, 320, 194, 0.8),
        ]
        if stage:
            out += [
                _path("M274,65 l-9,17 l12,-3 l-6,17", stroke=1),
                _label(294, 111, "ah."),
            ]
    elif name == "magic":
        out += [
            person(92, pose="talk" if not stage else "reach"),
            _path("M205,185 V67 Q240,30 278,67 V185 Z", PAPER, 1.5),
            _path("M213,181 V72 Q241,43 270,72 V181", stroke=0.8),
            _path("M225,155 l10,-19 l10,14 l13,-30 l12,35 Z", stroke=1),
            _label(240, 207, "disbelief: suspended"),
            line(36, 187, 312, 187, 0.8),
        ]
        for x, y in [(168, 92), (298, 80), (186, 43), (296, 143)]:
            out += [line(x - 4, y, x + 4, y, 1), line(x, y - 4, x, y + 4, 1)]
    elif name == "expectations":
        out += [
            _arrow(rng, [(31, 184), (31, 35)]),
            _arrow(rng, [(31, 184), (312, 184)]),
            _label(94, 30, "expectations"),
            _label(292, 203, "runtime"),
            poly(
                [(47, 59), (120, 60), (179, 62), (203, 104), (243, 154), (300, 173)],
                stroke=1.4,
            ),
            person(121, pose="shrug" if stage else "think", floor=178),
            _label(272, 147, "oh."),
        ]
    elif name == "romance":
        out += [
            person(101, pose="talk" if not stage else "reach"),
            _person(rng, 252, pose="think", hair=second, facing=-1),
            _path("M172,91 C137,69 151,48 170,64 C189,43 212,64 172,91 Z", PAPER, 1.4),
            _arrow(rng, [(170, 104), (170, 133), (206, 149)], True),
            _label(172, 32, "a very normal reaction"),
            line(43, 188, 300, 188, 0.8),
        ]
        if stage:
            out.append(
                _path(
                    "M172,91 C94,42 134,7 170,47 C205,5 254,47 172,91 Z",
                    stroke=0.8,
                    extra='stroke-dasharray="3 5"',
                )
            )
    else:
        out += [
            poly([(251, 45), (308, 45), (308, 188), (251, 188)], close=True),
            poly(
                [(258, 51), (300, 51), (300, 180), (258, 180)], close=True, stroke=0.8
            ),
            _label(280, 37, "EXIT"),
            circle(294, 120, 2, fill=INK, stroke=1),
            person(92, pose="talk" if not stage else "shrug"),
            _person(
                rng, 196, pose="think" if not stage else "stand", hair=second, facing=-1
            ),
            line(31, 190, 317, 190, 0.8),
            _label(153, 212, "after the credits."),
        ]
    return "".join(out)


def _beats(review):
    """Each word appears in exactly one beat; short reviews get one panel."""
    chunks, current = [], []
    for word in review.split():
        current.append(word)
        count = len(" ".join(current))
        if count >= 130 and (re.search(r"[.!?…]$", word) or count >= 210):
            chunks.append(" ".join(current))
            current = []
    if current:
        if chunks and len(" ".join(current)) < 55:
            chunks[-1] += " " + " ".join(current)
        else:
            chunks.append(" ".join(current))
    return chunks or [""]


def render_comic(
    *,
    comic_id: int,
    title: str,
    film: str,
    year: str,
    rating_stars: str,
    review_text: str,
    stacked: bool = False,
) -> tuple[str, str]:
    rng = random.Random(comic_id * 9973 + 17)
    scene = _scene_for(film, review_text)
    beats = _beats(review_text)
    columns = 1 if stacked or len(beats) == 1 else 2
    width = 376 if stacked else 760
    padding, gutter = 18, 16
    panel_w = (width - 2 * padding - gutter * (columns - 1)) / columns
    art_scale = min(1.45, (panel_w - 12) / 340)
    cast = rng.sample(["bob", "tuft", "bun", "plain"], 2)
    heading_lines = _wrap(
        f"#{comic_id:03d} / {film}" + (f" ({year})" if year else ""), width - 50, 19
    )
    header_h = 25 + len(heading_lines) * 24 + (23 if rating_stars else 0)
    blocks, y = [], header_h
    for row in range(0, len(beats), columns):
        row_beats = beats[row : row + columns]
        lines = [_wrap(beat, panel_w - 48) for beat in row_beats]
        crop_top, speaker_x, head_y = STAGING[scene]
        speech_h = max(len(part) for part in lines) * 24 + 22
        panel_h = speech_h + (216 - crop_top) * art_scale + 24
        for col, part in enumerate(lines):
            index = row + col
            x = padding + col * (panel_w + gutter)
            frame = _poly(
                rng,
                [
                    (x, y),
                    (x + panel_w, y),
                    (x + panel_w, y + panel_h),
                    (x, y + panel_h),
                ],
                close=True,
                stroke=1.15,
            )
            text = _text(x + 24, y + 31, part, css="review", line_height=24)
            art_x, art_y = (
                x + (panel_w - 340 * art_scale) / 2,
                y + speech_h - crop_top * art_scale,
            )
            art = _scene(rng, scene, index, *cast, film)
            if scene == "rewatch" and "ratatouille" in film.casefold():
                speaker_x = 207
            pointer_x, pointer_y = (
                art_x + speaker_x * art_scale,
                art_y + (head_y - 22) * art_scale,
            )
            pointer = _path(
                f"M{pointer_x - 12:.1f},{pointer_y - 20:.1f} q5,9 9,15", stroke=1.1
            )
            blocks.append(
                f'<g class="panel" data-scene="{scene}">{frame}{text}{pointer}'
                f'<g transform="translate({art_x:.2f} {art_y:.2f}) scale({art_scale:.4f})">{art}</g></g>'
            )
        y += panel_h + gutter
    height = math.ceil(y + 10)
    font_data, _ = _font()
    source = html.escape(
        json.dumps(
            {"review_text": review_text, "renderer_version": 3}, ensure_ascii=False
        )
    )
    description = html.escape(review_text).replace("\r", "&#13;").replace("\n", "&#10;")
    heading = _text(padding + 4, 28, heading_lines, size=19, line_height=24)
    if rating_stars:
        heading += _text(
            padding + 4,
            28 + len(heading_lines) * 24,
            [rating_stars],
            size=15,
            css="rating",
        )
    svg = (
        f'<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" '
        f'role="img" aria-labelledby="comic-title comic-description">'
        f'<title id="comic-title">{html.escape(title)}</title>'
        f'<desc id="comic-description">{description}</desc><metadata>{source}</metadata>'
        f'<defs><style>@font-face{{font-family:Patrick;src:url(data:font/woff2;base64,{font_data}) format("woff2")}}'
        f"text{{font-family:Patrick,cursive;fill:{INK};stroke:none}} .annotation{{fill:#615c54}} .rating{{fill:#746b58}}</style></defs>"
        f'<rect width="100%" height="100%" fill="{PAPER}"/>'
        f'<g stroke="{INK}" stroke-linecap="round" stroke-linejoin="round">{heading}{"".join(blocks)}</g></svg>\n'
    )
    sentences = re.split(r"(?<=[.!?…])\s+", review_text.strip())
    alt = max(
        (s for s in sentences if 0 < len(s) <= 200),
        key=len,
        default=review_text[:200] or title,
    )
    return svg, alt
