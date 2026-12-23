"""Uplift (limit state UPL, DIN EN 1997-1, DIN 1054): a layer of low permeability under an excavation above confined water, and
a structure in groundwater. No Streamlit."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from geo.calc.trace import FACTORS, WATER, Check, Refusal, Soil, Trace, cuts, layer_at, need, stress
from geo.calc.wall import kach, kagh
from geo.i18n import num, t


@dataclass
class Result:
    checks: list[Check]
    trace: Trace
    notes: list[str]
    head_allowed: float | None = None   # m below ground: the confined level at which mu = 1
    depth_allowed: float | None = None  # m: the excavation depth at which mu = 1
    figure: dict = field(default_factory=dict)


def balance(dst: float, stb: float, g_dst: float, g_stb: float) -> float:
    """Utilisation of the balance dst * g_dst <= stb * g_stb."""
    return dst * g_dst / (stb * g_stb) if stb > 0 else 99.0


def _weights(layers: list[Soil], a: float, b: float) -> list[tuple[float, float, str, float]]:
    """Total weight of water-filled soil between two depths: (top, bottom, layer, unit weight). Of the moist and the saturated unit
    weight the smaller one counts."""
    out = []
    for la in layers:
        z0, z1 = max(la.top, a), min(la.bottom, b)
        if z1 - z0 > 1e-9:
            need(la, "gamma", "gamma_sub")
            out.append((z0, z1, la.name, min(la.gamma, la.gamma_sub + WATER)))
    return out


def bases(layers: list[Soil], pit: float) -> list[float]:
    """Layer boundaries below the excavation at which water can press from below. The most likely one comes first: the base of the
    first cohesive layer above a layer without cohesion."""
    marks = [(a.bottom, a.cohesive and not b.cohesive) for a, b in zip(layers, layers[1:]) if a.bottom > pit + .01]
    return [z for z, ok in marks if ok] + [z for z, ok in marks if not ok]


def layer(layers: list[Soil], pit: float, base: float, head: float, situation: str = "BS-T", flood: float = 0.0) -> Result:
    """``base``: depth of the underside on which the water presses; ``head``: confined water level; ``flood``: water kept in the
    excavation above its bottom. Depths in m below ground."""
    if not 0 < pit < base:
        raise Refusal(t("Die Baugrubensohle muss über der Unterkante der dichten Schicht liegen."))
    if layers[-1].bottom < base - 1e-6:
        raise Refusal(t("Die Erkundung reicht nicht bis zur Unterkante der dichten Schicht."))
    f, tr = FACTORS[situation], Trace()
    u = max(0.0, base - head) * WATER
    tr.head(t("Einwirkung: Wasserdruck von unten"))
    tr.add("u_k", f"{num(WATER, 1)} · ({num(base)} − {num(head)})", u, "kN/m²", 1)
    tr.head(t("Gewicht über der Unterkante"))
    g = 0.0
    parts = _weights(layers, pit, base)
    for a, b, name, gamma in parts:
        g += (b - a) * gamma
        tr.add(f"{name} {num(a)}–{num(b)} m", f"{num(gamma, 1)} · {num(b - a)}", (b - a) * gamma, "kN/m²", 1)
    if flood:
        g += flood * WATER
        tr.add(t("Wasser in der Baugrube"), f"{num(WATER, 1)} · {num(flood)}", flood * WATER, "kN/m²", 1)
    tr.add("G_stb,k", "Σ", g, "kN/m²", 1)
    tr.head(t("Nachweis"))
    mu = balance(u, g, f["u_dst"], f["u_stb"])
    tr.add("μ", f"{num(f['u_dst'])} · {num(u, 1)} / ({num(f['u_stb'])} · {num(g, 1)})", mu)
    allowed = base - g * f["u_stb"] / f["u_dst"] / WATER
    # deepest excavation: weight is taken away from the top until the balance is reached
    rest, deepest = u * f["u_dst"] / f["u_stb"] - flood * WATER, 0.0
    for a, b, _, gamma in reversed(_weights(layers, 0.0, base)):
        if rest <= (b - a) * gamma:
            deepest = b - max(rest, 0.0) / gamma
            break
        rest -= (b - a) * gamma
    tr.add(t("zulässiger Druckspiegel"), t("μ = 1, unter Gelände"), allowed, "m"), tr.add(t("zulässige Aushubtiefe"), t("μ = 1, unter Gelände"), deepest, "m")
    notes = [t("Ohne Wandreibung und Scherfestigkeit der Schicht gerechnet, also für eine breite Baugrube."),
             t("Der Druckspiegel im unteren Grundwasserleiter kann höher liegen als das freie Grundwasser: mit einer Messstelle in dieser Schicht prüfen.")]
    under = layer_at(layers, base + .01) if layers[-1].bottom > base else None
    over = layer_at(layers, base - .01)
    if under is not None and not over.cohesive:
        notes.append(t("„{name}“ ist nicht bindig: Der Nachweis setzt eine dichte Schicht über der gewählten Unterkante voraus.", name=over.name))
    if mu > 1:
        notes.append(t("Abhilfe: Druckspiegel durch Entspannungsbrunnen auf mindestens {z:.2f} m unter Gelände absenken, weniger tief ausheben oder "
                       "unter Wasser ausheben.", z=allowed))
    return Result([Check(t("Aufschwimmen der dichten Schicht (UPL)"), mu, f"{num(f['u_dst'] * u, 1)} ≤ {num(f['u_stb'] * g, 1)} kN/m²")], tr, notes,
                  allowed, max(deepest, 0.0), {"u": u, "g": g, "parts": parts})


def friction(layers: list[Soil], water: float | None, depth: float, share: float = 2 / 3) -> float:
    """Vertical part of the active earth pressure on a wall of 1 m width down to ``depth`` [kN/m], without minimum pressure."""
    total = 0.0
    for a, b, la, _ in cuts(layers, water, 0.0, depth):
        need(la, "phi", "c")
        if la.phi <= 0:
            continue
        delta = share * la.phi
        k, kc = kagh(la.phi, delta), kach(la.phi, delta)
        e0, e1 = (stress(layers, water, z) * k - la.c * kc for z in (a, b))
        if e1 <= 0:
            continue
        force = (e0 + e1) / 2 * (b - a) if e0 >= 0 else e1 * e1 / (e1 - e0) / 2 * (b - a)
        total += force * math.tan(math.radians(delta))
    return total


def structure(layers: list[Soil], water: float, a: float, b: float, depth: float, weight: float, situation: str = "BS-P",
              use_friction: bool = False, eta: float = .8) -> Result:
    """A watertight box a x b with its base at ``depth``. ``weight``: smallest permanent weight [kN], ``water``: design level."""
    if min(a, b, depth) <= 0 or weight < 0:
        raise Refusal(t("Abmessungen müssen größer als 0 sein."))
    f, tr, notes = FACTORS[situation], Trace(), []
    u = max(0.0, depth - water) * WATER
    force = u * a * b
    tr.head(t("Auftrieb"))
    tr.add("A_k", f"{num(WATER, 1)} · ({num(depth)} − {num(water)}) · {num(a)} · {num(b)}", force, "kN", 1)
    tr.head(t("Haltende Kräfte"))
    tr.add("G_stb,k", t("kleinstes ständiges Gewicht, eingegeben"), weight, "kN", 1)
    shear = 0.0
    if use_friction:
        if layers[-1].bottom < depth - 1e-6:
            raise Refusal(t("Die Erkundung reicht nicht bis zur Bauwerkssohle."))
        per = friction(layers, water, depth)
        shear = eta * per * 2 * (a + b)
        tr.add("T_k", f"{num(eta)} · {num(per, 1)} · 2 · ({num(a)} + {num(b)})", shear, "kN", 1)
        notes.append(t("Wandreibung aus aktivem Erddruck mit δ = 2/3 φ'. Sie darf nur angesetzt werden, wenn der Boden dauerhaft gegen die Wand drückt."))
    tr.head(t("Nachweis"))
    mu = balance(force, weight + shear, f["u_dst"], f["u_stb"])
    tr.add("μ", f"{num(f['u_dst'])} · {num(force, 1)} / ({num(f['u_stb'])} · {num(weight + shear, 1)})", mu)
    lack = max(0.0, force * f["u_dst"] / f["u_stb"] - weight - shear)
    tr.add(t("fehlendes Gewicht"), t("bis μ = 1"), lack, "kN", 1)
    notes.append(t("Der Bauzustand ohne Aufbau und Einbauten ist oft maßgebend: das Gewicht dieses Zustands eingeben."))
    if lack:
        notes.append(t("Abhilfe: dickere Sohle, Sporn mit Bodenauflast, Zugpfähle oder Flutung. Zugpfähle brauchen einen eigenen Nachweis."))
    allowed = depth - (weight + shear) * f["u_stb"] / f["u_dst"] / WATER / (a * b)
    return Result([Check(t("Aufschwimmen des Bauwerks (UPL)"), mu, f"{num(f['u_dst'] * force, 0)} ≤ {num(f['u_stb'] * (weight + shear), 0)} kN")], tr, notes,
                  allowed, None, {"u": u, "force": force, "shear": shear, "lack": lack})
