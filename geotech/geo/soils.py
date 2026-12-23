"""Soil and rock types: short forms (Kurzzeichen) of DIN 4023 / DIN EN ISO 14688-1, their names and colours, reading
them from text, and the proposed soil group of DIN 18196. No Streamlit.

A layer is written as in German borehole logs: ``fS,u',g*`` = Feinsand, schwach schluffig, stark kiesig.
``'`` = schwach (< 15 %), nothing = 15 to 30 %, ``*`` (or an overbar) = stark (> 30 %). ``S/G`` = two main components
in about equal parts, ``mS-gS`` = Mittelsand bis Grobsand, ``A[S,g]`` = fill made of S,g.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from geo.i18n import EN, t

# colours by name after DIN 4023 (soil group -> hue); the RGB values are this app's own choice for screen and print
YELLOW, ORANGE, OLIVE, VIOLET = "#f7e463", "#f5a94a", "#a5a552", "#9a76b5"
BROWN, TOPSOIL, LILAC, GREY = "#7a5236", "#b39152", "#c79ac8", "#a9adb1"
BLUEVIOLET, DARKBLUE, LIGHTBLUE, YELLOWGREEN = "#7d80bd", "#4a7fb0", "#a8d3ea", "#bccf5a"


@dataclass(frozen=True)
class Kind:
    code: str
    name: str       # German name as main component
    adjective: str  # German adjective as secondary component ("" = main component only)
    cls: str        # G S U T H F A Mu L M(arl) K(lei) W(lake marl) X, or R for rock
    colour: str


_KINDS = [
    Kind("Y", "Blöcke", "mit Blöcken", "X", YELLOW), Kind("X", "Steine", "steinig", "X", YELLOW),
    Kind("G", "Kies", "kiesig", "G", YELLOW), Kind("gG", "Grobkies", "grobkiesig", "G", YELLOW),
    Kind("mG", "Mittelkies", "mittelkiesig", "G", YELLOW), Kind("fG", "Feinkies", "feinkiesig", "G", YELLOW),
    Kind("S", "Sand", "sandig", "S", ORANGE), Kind("gS", "Grobsand", "grobsandig", "S", ORANGE),
    Kind("mS", "Mittelsand", "mittelsandig", "S", ORANGE), Kind("fS", "Feinsand", "feinsandig", "S", ORANGE),
    Kind("U", "Schluff", "schluffig", "U", OLIVE), Kind("gU", "Grobschluff", "grobschluffig", "U", OLIVE),
    Kind("T", "Ton", "tonig", "T", VIOLET),
    Kind("H", "Torf", "humos", "H", BROWN), Kind("F", "Mudde", "organisch", "F", LILAC),
    Kind("A", "Auffüllung", "", "A", "#d5d5d5"), Kind("Mu", "Mutterboden", "", "Mu", TOPSOIL),
    Kind("L", "Verwitterungslehm", "", "L", GREY), Kind("Lx", "Hangschutt", "", "X", GREY),
    Kind("Lö", "Löss", "", "L", OLIVE), Kind("Löl", "Lösslehm", "", "L", OLIVE),
    Kind("Lg", "Geschiebelehm", "", "L", GREY), Kind("Mg", "Geschiebemergel", "", "M", BLUEVIOLET),
    Kind("Kl", "Klei", "", "K", LILAC), Kind("Wk", "Wiesenkalk", "", "W", LIGHTBLUE),
    Kind("Bk", "Braunkohle", "", "R", BROWN), Kind("Sst", "Sandstein", "", "R", ORANGE),
    Kind("Ust", "Schluffstein", "", "R", OLIVE), Kind("Tst", "Tonstein", "", "R", VIOLET),
    Kind("Mst", "Mergelstein", "", "R", BLUEVIOLET), Kind("Kst", "Kalkstein", "", "R", DARKBLUE),
    Kind("Dst", "Dolomitstein", "", "R", DARKBLUE), Kind("Ko", "Konglomerat", "", "R", YELLOW),
    Kind("Br", "Brekzie", "", "R", YELLOW), Kind("Gyst", "Gipsstein", "", "R", YELLOWGREEN),
    Kind("Ahst", "Anhydritstein", "", "R", YELLOWGREEN), Kind("Sast", "Salzgestein", "", "R", YELLOWGREEN),
    Kind("Stk", "Steinkohle", "", "R", "#5a5a5a"), Kind("Vst", "Vulkanischer Tuffstein", "", "R", "#d9a0a0"),
    Kind("Q", "Quarzit", "", "R", "#e8b8c0"), Kind("Vu", "Vulkanit", "", "R", "#c98a8a"),
    Kind("Pl", "Plutonit", "", "R", "#e39a9a"), Kind("Ma", "Massige Metamorphite", "", "R", "#c9a0b5"),
    Kind("Bl", "Blättrige Metamorphite", "", "R", "#b5a0c9"), Kind("Z", "Fels", "", "R", "#c4c4c4"),
]
KINDS = {k.code: k for k in _KINDS}
SECONDARY = {k.code.lower(): k.code for k in _KINDS if k.adjective}  # "fs" -> "fS"
SECONDARY["o"] = SECONDARY.pop("f")  # organic admixtures are written "o"

# DIN EN ISO 14688-1 short forms -> DIN 4023
_ISO = {"Bo": "Y", "Co": "X", "Gr": "G", "CGr": "gG", "MGr": "mG", "FGr": "fG", "Sa": "S", "CSa": "gS", "MSa": "mS",
        "FSa": "fS", "Si": "U", "CSi": "gU", "Cl": "T", "Or": "H"}

GRADES = {-1: "schwach", 0: "", 1: "stark"}

# States: density of coarse soils, consistency of fine soils (from soft to hard)
DENSITIES = ("sehr locker", "locker", "mitteldicht", "dicht", "sehr dicht")
CONSISTENCIES = ("breiig", "weich", "steif", "halbfest", "fest")
STATES = DENSITIES + CONSISTENCIES


@dataclass(frozen=True)
class Soil:
    mains: tuple[str, ...] = ()
    seconds: tuple[tuple[str, int], ...] = ()  # (code as in KINDS, grade -1/0/1)
    joint: str = "/"                             # "/" and, "-" to
    fill: "Soil | None" = None                   # what a fill (A) consists of
    unknown: tuple[str, ...] = field(default=(), compare=False)

    @property
    def main(self) -> str:
        return self.mains[0] if self.mains else ""

    @property
    def cls(self) -> str:
        return KINDS[self.main].cls if self.mains else ""

    @property
    def is_rock(self) -> bool:
        return self.cls == "R"

    @property
    def cohesive(self) -> bool:
        """True for fine soils (they have a consistency), False for coarse soils (they have a density)."""
        s = self.fill if self.cls == "A" and self.fill and self.fill.mains else self
        return s.cls in ("U", "T", "L", "M", "K", "F", "W", "H")

    def grade(self, *codes: str) -> int | None:
        """Highest grade of the given secondary components (by class), None when there is none."""
        found = [g for c, g in self.seconds if KINDS[c].cls in codes]
        return max(found) if found else None

    @property
    def colour(self) -> str:
        return KINDS[self.main].colour if self.mains else "#ffffff"


def _split_grade(token: str) -> tuple[str, int]:
    """Admixture with its grade: ' or 1/2 = schwach, * _ overbar or 4/5 = stark (SEP 3 digits are accepted)."""
    grade = 0
    if re.search(r"['’´`]", token):
        grade = -1
    elif re.search(r"[*_\u0304\u0305]", token):
        grade = 1
    m = re.search(r"([1-5])$", token)
    if m:
        grade = {"1": -1, "2": -1, "3": 0, "4": 1, "5": 1}[m.group(1)]
    return re.sub(r"['’´`*_\u0304\u0305\d]", "", token), grade


def _parse_iso(text: str) -> Soil | None:
    """Short forms of DIN EN ISO 14688-1, e.g. ``sagrSi``, ``fsaCl``, ``siCSa``."""
    m = re.fullmatch(r"((?:[cmf]?(?:bo|co|gr|sa|si|cl|or)'?)*)([CMF]?(?:Bo|Co|Gr|Sa|Si|Cl|Or))", text.replace(" ", ""))
    if not m:
        return None
    seconds = []
    for part in re.findall(r"[cmf]?(?:bo|co|gr|sa|si|cl|or)'?", m.group(1)):
        weak = part.endswith("'")
        p = part.rstrip("'")
        key = (p[0].upper() + p[1:].capitalize()) if len(p) == 3 else p.capitalize()
        if key in _ISO:
            seconds.append((_ISO[key], -1 if weak else 0))
    return Soil((_ISO[m.group(2)],), tuple(seconds)) if m.group(2) in _ISO else None


def parse(code: str) -> Soil:
    """Reads a short form. Parts that are not understood are listed in ``unknown``, never dropped silently."""
    text = (code or "").strip()
    if not text:
        return Soil()
    iso = _parse_iso(text)
    if iso:
        return iso
    text = text.replace("ū", "u*").replace("ḡ", "g*").replace("ō", "o*")
    m = re.fullmatch(r"A\s*[\[(:,;]\s*(.+?)\s*[\])]?", text)
    if m and m.group(1):
        inner = parse(m.group(1))
        if inner.mains:
            return Soil(("A",), (), "/", inner, inner.unknown)
        return Soil(("A",), inner.seconds, "/", None, inner.unknown)
    mains, seconds, unknown, joint = [], [], [], "/"
    for i, token in enumerate(p for p in re.split(r"[,;]\s*|\s+", text) if p):
        base, grade = _split_grade(token)
        parts = re.split(r"([/+\-])", base)
        if all(p in KINDS for p in parts[::2]):
            if mains and i:
                unknown.append(token)  # a second main component without "/" is ambiguous
                continue
            mains = parts[::2]
            joint = "-" if "-" in parts[1::2] else "/"
        elif all(p in SECONDARY for p in parts[::2]):
            seconds += [(SECONDARY[p], grade) for p in parts[::2]]
        else:
            unknown.append(token)
    return Soil(tuple(mains), tuple(seconds), joint, None, tuple(unknown))


def to_code(soil: Soil) -> str:
    if soil.fill:
        return f"A[{to_code(soil.fill)}]"
    low = {v: k for k, v in SECONDARY.items()}
    parts = [soil.joint.join(soil.mains)] if soil.mains else []
    parts += [low[c] + {-1: "'", 0: "", 1: "*"}[g] for c, g in soil.seconds]
    return ",".join(parts)


def describe(soil: Soil) -> str:
    """The soil in words: "Sand, kiesig, schwach schluffig"."""
    if not soil.mains:
        return ""
    if soil.fill:
        return f"{t('Auffüllung')} ({describe(soil.fill)})"
    word = t(" bis ") if soil.joint == "-" else t(" und ")
    parts = [word.join(t(KINDS[c].name) for c in soil.mains)]
    for c, g in soil.seconds:
        parts.append((t(GRADES[g]) + " " if g else "") + t(KINDS[c].adjective))
    return ", ".join(parts)


_WORDS = sorted(((k.name.lower(), k.code) for k in _KINDS), key=lambda w: -len(w[0]))
_WORDS = [("oberboden", "Mu"), ("lößlehm", "Löl"), ("löß", "Lö"), ("faulschlamm", "F"), ("seekreide", "Wk"),
          ("schlick", "Kl"), ("hanglehm", "L"), ("lehm", "L"), ("mergel", "Mg"), ("geschiebelehm", "Lg"),
          ("granit", "Pl"), ("basalt", "Vu"), ("gneis", "Ma"), ("schiefer", "Bl"), ("tuffstein", "Vst")] + _WORDS
_WORDS.sort(key=lambda w: -len(w[0]))
_ADJ = sorted([(k.adjective, k.code) for k in _KINDS if k.adjective] + [("torfig", "H"), ("humushaltig", "H")],
              key=lambda w: -len(w[0]))
# the same words in English, so that an English log is read as well
_plain = lambda word: re.sub(r"\s*\(.*\)", "", EN[word]).lower()  # noqa: E731
_WORDS = sorted(dict([*_WORDS, *((_plain(k.name), k.code) for k in _KINDS), ("made ground", "A"), ("glacial till", "Lg"), ("till", "Lg"), ("loam", "L"),
                      ("marl", "Mg"), ("marsh clay", "Kl"), ("granite", "Pl"), ("gneiss", "Ma"), ("schist", "Bl"), ("shale", "Tst"), ("coal", "Stk")]).items(), key=lambda w: -len(w[0]))
_ADJ = sorted(dict([*_ADJ, *((_plain(k.adjective), k.code) for k in _KINDS if k.adjective), ("peaty", "H")]).items(), key=lambda w: -len(w[0]))
_WEAK, _STRONG = ("sehr schwach", "schwach", "very slightly", "slightly"), ("sehr stark", "stark", "very")


def from_text(text: str) -> Soil:
    """Reads a description in words ("Feinsand, stark schluffig") or, when it is one, a short form."""
    raw = (text or "").strip()
    if not raw:
        return Soil()
    direct = parse(raw)
    if direct.mains and not direct.unknown:
        return direct
    mains, seconds, fill = [], [], False
    joint = "/"
    for chunk in re.split(r"[,;()\n]", raw.lower()):
        rest = chunk.strip()
        for word, code in _ADJ:
            m = re.search(rf"({'|'.join(_WEAK + _STRONG)})?\s*\b{word}(e[rsnm]?)?\b", rest)
            if m:
                g = m.group(1) or ""
                if code not in [c for c, _ in seconds]:
                    seconds.append((code, -1 if g in _WEAK else 1 if g in _STRONG else 0))
                rest = rest[:m.start()] + " " + rest[m.end():]
        found = []
        for word, code in _WORDS:
            m = re.search(rf"\b{word}\b", rest)
            if m:
                found.append((m.start(), code))
                rest = rest[:m.start()] + "#" * (m.end() - m.start()) + rest[m.end():]
        found.sort()
        for _, code in found:
            if code == "A":
                fill = True
            elif not mains or (len(found) > 1 and len(mains) < 2):
                mains.append(code)
        if len(found) > 1 and re.search(" bis | to ", chunk):
            joint = "-"
    soil = Soil(tuple(mains), tuple(seconds), joint)
    if fill:
        return Soil(("A",), (), "/", soil) if mains else Soil(("A",), tuple(seconds))
    return soil if mains else Soil()


def suggest_group(soil: Soil) -> str:
    """The likely soil group of DIN 18196 for a short form, as a proposal. Only sieving and Atterberg limits
    (geo/lab.py) determine the group. "" when there is no sensible proposal (rock, unknown)."""
    if soil.cls == "A":
        inner = suggest_group(soil.fill) if soil.fill else ""
        return f"[{inner}]" if inner else "A"
    fine = soil.grade("U", "T")
    clay = soil.grade("T")
    organic = soil.grade("H", "F")
    if soil.cls == "R" or not soil.mains:
        return ""
    if soil.cls in ("G", "S", "X"):
        letter = "G" if soil.cls in ("G", "X") else "S"
        if organic is not None and organic >= 0:
            return "OH"
        if fine is None:
            graded = len({KINDS[c].cls for c in soil.mains} | {KINDS[c].cls for c, g in soil.seconds if g >= 0}) > 1
            return letter + ("W" if graded else "E")
        silt = soil.grade("U")
        second = "T" if clay is not None and (silt is None or clay > silt) else "U"
        total = sum({-1: 10, 0: 22, 1: 35}[g] for c, g in soil.seconds if KINDS[c].cls in "UT")
        return letter + second + ("*" if total > 15 else "")
    if soil.cls == "U":
        if organic is not None and organic >= 0:
            return "OU"
        return "TL" if clay is not None and clay >= 0 else "UL"
    if soil.cls == "T":
        if organic is not None and organic >= 0:
            return "OT"
        return "TL" if soil.grade("U", "S") is not None and soil.grade("U", "S") >= 0 else "TM"
    return {"L": "UL" if soil.main in ("Lö", "Löl") else "TL", "M": "TL", "K": "OT", "H": "HN", "F": "F",
            "Mu": "OH", "W": "OK"}[soil.cls]


GROUPS = ("GE", "GW", "GI", "SE", "SW", "SI", "GU", "GT", "GU*", "GT*", "SU", "ST", "SU*", "ST*", "UL", "UM", "UA",
          "TL", "TM", "TA", "OU", "OT", "OH", "OK", "HN", "HZ", "F", "A")

# frost susceptibility class of ZTV E-StB by soil group
FROST = {**dict.fromkeys(("GW", "GI", "GE", "SW", "SI", "SE"), "F1"),
         **dict.fromkeys(("TA", "OT", "OH", "OK", "ST", "GT", "SU", "GU"), "F2"),
         **dict.fromkeys(("TL", "TM", "UL", "UM", "UA", "OU", "ST*", "GT*", "SU*", "GU*"), "F3")}
