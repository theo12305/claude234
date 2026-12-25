"""A warm two-pipe district heating network (flow and return), worked out on its own: pipe sizing, heat losses
through insulation and soil, pressure drop and pump power. No Streamlit and nothing from the borehole sizing, so the
borehole and well results stay the same.

The route is one main line from the heat plant (network inlet) with the house connections spread evenly along it.
Segment i, counted from the inlet, carries the design load of the connections beyond it with the simultaneity
factor of Winter et al. (2001). Each segment gets the smallest steel pipe (EN 253 plastic jacket pipe) that stays
at or below the maximum pressure gradient. Losses: two single pipes in one trench, insulation and soil in series
with the mutual influence of the pipes (EN 13941-1, multipole order 0).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from ghe_web.inputs import Property

# steel service pipe [DN, outer diameter mm, wall mm] and jacket outer diameter [mm] for insulation series 1, 2, 3
PIPES = ((25, 33.7, 2.6, (90, 110, 125)), (32, 42.4, 2.6, (110, 125, 140)), (40, 48.3, 2.6, (110, 125, 140)),
         (50, 60.3, 2.9, (125, 140, 160)), (65, 76.1, 2.9, (140, 160, 180)), (80, 88.9, 3.2, (160, 180, 200)),
         (100, 114.3, 3.6, (200, 225, 250)), (125, 139.7, 3.6, (225, 250, 280)), (150, 168.3, 4.0, (250, 280, 315)),
         (200, 219.1, 4.5, (315, 355, 400)), (250, 273.0, 5.0, (400, 450, 500)), (300, 323.9, 5.6, (450, 500, 560)))
SERIES = ("Insulation series 1", "Insulation series 2", "Insulation series 3")
CP = 4.19  # kJ/(kg·K), water
SURFACE_RESISTANCE = 0.0685  # m²·K/W, heat transfer at the ground surface, added to the depth as λ_soil · R_0

# The inputs, in page order. Keys start with dh_ so the typical ranges and notes of the borehole fields never apply.
BUILDINGS = (
    Property("dh_connections", "Number of house connections", 20, kind="int", min=1, max=2000, step=1,
             help="Buildings connected to the network, each with its own house substation and connection pipe."),
    Property("dh_peak_kw", "Peak heat load of the connected buildings", 300.0, "kW", min=1.0, max=1e6, step=10.0,
             help="Sum of the design heat loads of all buildings (space heating and hot water). The network is "
                  "sized for this sum times the simultaneity factor."),
    Property("dh_demand_mwh", "Annual heat demand of the connected buildings", 540.0, "MWh/yr", min=1.0, max=1e7,
             step=10.0, help="Heat delivered at the house substations per year, space heating and domestic hot water."),
)
NETWORK = (
    Property("dh_route_m", "Route length of the distribution network", 600.0, "m", min=1.0, max=1e5, step=10.0,
             help="Trench length of the main and branch lines, without the house connections. The tool treats it "
                  "as one line with the connections spread evenly along it."),
    Property("dh_service_m", "Length of each house connection", 12.0, "m", min=0.0, max=500.0, step=1.0,
             help="Trench length from the distribution line to the house substation."),
    Property("dh_T_flow", "Flow temperature", 75.0, "°C", min=30.0, max=140.0, step=1.0,
             help="Design flow temperature at the network inlet. The heat losses are worked out with the design "
                  "flow and return temperature all year, which is on the safe side for networks with a sliding "
                  "flow temperature."),
    Property("dh_T_return", "Return temperature", 45.0, "°C", min=15.0, max=100.0, step=1.0,
             help="Design return temperature at the network inlet."),
    Property("dh_series", "Insulation series", SERIES[1], kind="choice", options=SERIES,
             help="Plastic jacket pipe to EN 253 (steel service pipe, PUR insulation, PE jacket). A higher series "
                  "has a thicker insulation and lower losses."),
)
LAYING = (
    Property("dh_cover_m", "Depth of cover", 0.8, "m", min=0.3, max=3.0, step=0.1,
             help="Soil above the top of the jacket pipes."),
    Property("dh_k_soil", "Soil thermal conductivity", 1.5, "W/(m·K)", min=0.3, max=4.0, step=0.1,
             help="Of the backfill and soil around the pipes; about 1.0 for dry sand, 1.5 to 2.0 for moist soil."),
    Property("dh_T_ground", "Undisturbed soil temperature at pipe depth", 10.0, "°C", min=0.0, max=25.0, step=0.5,
             help="Yearly mean, about the mean air temperature of the site."),
)
DETAILS = (  # Simple mode: under "More options"
    Property("dh_k_ins", "Thermal conductivity of the insulation", 0.027, "W/(m·K)", min=0.015, max=0.06,
             step=0.001, help="Aged PUR foam to EN 253: at most 0.029 W/(m·K); 0.027 is a common value."),
    Property("dh_gap_m", "Clear distance between the jacket pipes", 0.15, "m", min=0.05, max=1.0, step=0.05,
             help="Between the flow and the return pipe in the trench."),
    Property("dh_R_max", "Maximum pressure gradient", 150.0, "Pa/m", min=30.0, max=500.0, step=10.0,
             help="Pipes are sized for at most this pressure loss per metre of pipe at the design flow. 100 to 200 "
                  "Pa/m are usual for distribution lines."),
    Property("dh_roughness_mm", "Pipe roughness", 0.05, "mm", min=0.001, max=1.0, step=0.01,
             help="Absolute roughness of the steel service pipe."),
    Property("dh_fittings", "Allowance for fittings and valves", 30.0, "%", min=0.0, max=100.0, step=5.0,
             help="Added to the pipe friction loss along the route."),
    Property("dh_dp_station", "Pressure loss of the house substation", 0.5, "bar", min=0.0, max=5.0, step=0.1,
             help="Heat exchanger, control valve and meter at the furthest building, incl. the differential "
                  "pressure the control valve needs."),
    Property("dh_dp_plant", "Pressure loss in the heat plant", 0.5, "bar", min=0.0, max=5.0, step=0.1,
             help="Heat generator, header and valves at the network inlet."),
    Property("dh_pump_eff", "Pump efficiency", 0.55, min=0.1, max=0.9, step=0.05,
             help="Wire-to-water efficiency of the network pump at the design point."),
)
PROPERTIES = BUILDINGS + NETWORK + LAYING + DETAILS


def defaults() -> dict:
    return {p.key: p.default for p in PROPERTIES}


def clean(values: dict | None) -> dict:
    """Saved values (project file, share link) on top of the defaults; anything unreadable falls back."""
    out = defaults()
    for p in PROPERTIES:
        v = (values or {}).get(p.key)
        if p.kind == "choice":
            out[p.key] = v if v in p.options else p.default
        elif isinstance(v, (int, float)) and not isinstance(v, bool) and not p.validate(v):
            out[p.key] = int(v) if p.kind == "int" else float(v)
    return out


def errors(v: dict) -> list[str]:
    """Problems that stop the calculation."""
    from ghe_web.i18n import t
    found = [msg for p in PROPERTIES for msg in p.validate(v[p.key])]
    if v["dh_T_flow"] - v["dh_T_return"] < 10:
        found.append(t("The flow temperature has to be at least 10 K above the return temperature."))
    if v["dh_T_return"] <= v["dh_T_ground"]:
        found.append(t("The return temperature has to be above the soil temperature."))
    return found


def simultaneity(n: int) -> float:
    """Simultaneity factor for n connections (Winter, Haslauer, Obernberger 2001, Euroheat & Power 30/10)."""
    if n <= 1:
        return 1.0
    return min(1.0, 0.449677646 + 0.551234688 / (1 + (n / 53.84382392) ** 1.762743268))


def water(T: float) -> tuple[float, float]:
    """Density [kg/m³] and kinematic viscosity [m²/s] of water at T [°C]."""
    rho = 1000.6 - 0.0128 * T ** 1.76
    mu = 2.414e-5 * 10 ** (247.8 / (T + 133.15))  # Vogel equation, Pa·s
    return rho, mu / rho


@dataclass(frozen=True)
class Pipe:
    dn: int
    d_out: float  # m, steel service pipe
    d_in: float  # m
    d_jacket: float  # m


def pipe(row: tuple, series: str) -> Pipe:
    dn, d, s, jackets = row
    return Pipe(dn, d / 1000, (d - 2 * s) / 1000, jackets[SERIES.index(series)] / 1000)


def gradient(p: Pipe, flow_m3s: float, T: float, roughness_mm: float) -> tuple[float, float]:
    """Pressure gradient [Pa/m] and velocity [m/s] (Darcy-Weisbach, Swamee-Jain for turbulent flow)."""
    rho, nu = water(T)
    v = flow_m3s / (math.pi * p.d_in ** 2 / 4)
    re = max(v * p.d_in / nu, 1.0)
    if re < 2300:
        f = 64 / re
    else:
        f = 0.25 / math.log10(roughness_mm / 1000 / (3.7 * p.d_in) + 5.74 / re ** 0.9) ** 2
    return f / p.d_in * rho * v ** 2 / 2, v


def loss_per_trench_metre(p: Pipe, v: dict) -> float:
    """Heat loss [W/m] of flow and return pipe together, per metre of trench (EN 13941-1, two single pipes)."""
    k_s, k_i = v["dh_k_soil"], v["dh_k_ins"]
    depth = v["dh_cover_m"] + p.d_jacket / 2 + k_s * SURFACE_RESISTANCE  # to the pipe centre, with the surface
    centre = p.d_jacket + v["dh_gap_m"]  # distance of the two pipe centres
    r_soil = math.log(4 * depth / p.d_jacket) / (2 * math.pi * k_s)
    r_ins = math.log(p.d_jacket / p.d_out) / (2 * math.pi * k_i)
    r_mutual = math.log(math.sqrt(1 + (2 * depth / centre) ** 2)) / (2 * math.pi * k_s)
    tg = v["dh_T_ground"]
    return (v["dh_T_flow"] + v["dh_T_return"] - 2 * tg) / (r_soil + r_ins + r_mutual)


@dataclass(frozen=True)
class Segment:
    name: str
    length: float  # m of trench
    connections: int  # connections supplied through it
    load_kw: float  # design load with simultaneity
    flow_m3h: float
    pipe: Pipe
    velocity: float  # m/s
    gradient: float  # Pa/m
    loss_w_per_m: float  # W per metre of trench, flow and return


@dataclass(frozen=True)
class Network:
    segments: tuple[Segment, ...]  # main line from the inlet, then one house connection
    service: Segment  # one house connection
    simultaneity: float
    design_load_kw: float  # at the inlet
    flow_m3h: float  # at the inlet
    loss_kw: float  # whole network, mean over the year
    loss_mwh: float
    demand_mwh: float
    fed_in_mwh: float
    loss_share: float  # of the heat fed in
    route_m: float
    trench_m: float  # route and house connections
    heat_density: float  # MWh/(m·yr) per metre of trench, house connections included
    dp_bar: float  # at the pump, worst path
    pump_kw: float  # electric, at the design point
    full_load_hours: float

    @property
    def inlet(self) -> Segment:
        return self.segments[0]


def size_pipe(load_kw: float, v: dict) -> tuple[Pipe, float, float, float]:
    """The smallest pipe at or below the maximum pressure gradient: (pipe, flow m³/s, gradient Pa/m, velocity)."""
    T = v["dh_T_flow"]
    rho, _ = water(T)
    flow = load_kw / (CP * rho * (v["dh_T_flow"] - v["dh_T_return"]))
    for row in PIPES:
        p = pipe(row, v["dh_series"])
        grad, vel = gradient(p, flow, T, v["dh_roughness_mm"])
        if grad <= v["dh_R_max"]:
            break
    return p, flow, grad, vel


def calculate(v: dict) -> Network:
    n = int(v["dh_connections"])
    per_house = v["dh_peak_kw"] / n
    step = v["dh_route_m"] / n
    segments = []
    for i in range(n):
        m = n - i  # connections beyond this segment
        load = per_house * m * simultaneity(m)
        p, flow, grad, vel = size_pipe(load, v)
        segments.append(Segment(f"{i + 1}", step, m, load, flow * 3600, p, vel, grad, loss_per_trench_metre(p, v)))
    p, flow, grad, vel = size_pipe(per_house, v)
    service = Segment("service", v["dh_service_m"], 1, per_house, flow * 3600, p, vel, grad,
                      loss_per_trench_metre(p, v))
    loss_w = sum(s.loss_w_per_m * s.length for s in segments) + n * service.loss_w_per_m * service.length
    loss_mwh = loss_w * 8760 / 1e6
    demand = v["dh_demand_mwh"]
    friction = (sum(s.gradient * s.length for s in segments) + service.gradient * service.length) * 2 \
        * (1 + v["dh_fittings"] / 100)
    dp_pa = friction + (v["dh_dp_station"] + v["dh_dp_plant"]) * 1e5
    inlet = segments[0]
    pump_kw = inlet.flow_m3h / 3600 * dp_pa / v["dh_pump_eff"] / 1000
    trench = v["dh_route_m"] + n * v["dh_service_m"]
    return Network(tuple(segments), service, simultaneity(n), inlet.load_kw, inlet.flow_m3h, loss_w / 1000, loss_mwh,
                   demand, demand + loss_mwh, loss_mwh / (demand + loss_mwh), v["dh_route_m"], trench,
                   demand / trench, dp_pa / 1e5, pump_kw, demand * 1000 / v["dh_peak_kw"])


def lines(net: Network) -> list[dict]:
    """The pipe table: consecutive segments with the same pipe joined into one line, then the house connection."""
    rows: list[dict] = []
    for s in net.segments:
        if rows and rows[-1]["DN"] == s.pipe.dn:
            r = rows[-1]
            r["to"] = s.name
            r["Length [m]"] += s.length
            r["Connections"] = f"{r['Connections'].split('–')[0]}–{s.connections}"
            r["_loss"] += s.loss_w_per_m * s.length
            r["_grad_max"] = max(r["_grad_max"], s.gradient)
            r["_v_max"] = max(r["_v_max"], s.velocity)
            continue
        rows.append({"from": s.name, "to": s.name, "DN": s.pipe.dn, "Length [m]": s.length,
                     "Connections": f"{s.connections}", "Load [kW]": s.load_kw, "Flow [m³/h]": s.flow_m3h,
                     "_v_max": s.velocity, "_grad_max": s.gradient, "_loss": s.loss_w_per_m * s.length,
                     "Jacket [mm]": s.pipe.d_jacket * 1000})
    out = []
    for r in rows:
        out.append({"Line": "main", "Segments": r["from"] if r["from"] == r["to"] else f"{r['from']}–{r['to']}",
                    "DN": r["DN"], "Jacket [mm]": r["Jacket [mm]"], "Length [m]": r["Length [m]"],
                    "Connections": r["Connections"], "Load [kW]": r["Load [kW]"], "Flow [m³/h]": r["Flow [m³/h]"],
                    "Velocity [m/s]": r["_v_max"], "Pressure gradient [Pa/m]": r["_grad_max"],
                    "Heat loss [W/m]": r["_loss"] / r["Length [m]"]})
    s = net.service
    out.append({"Line": "house connection", "Segments": "", "DN": s.pipe.dn, "Jacket [mm]": s.pipe.d_jacket * 1000,
                "Length [m]": s.length * len(net.segments), "Connections": "1", "Load [kW]": s.load_kw,
                "Flow [m³/h]": s.flow_m3h, "Velocity [m/s]": s.velocity, "Pressure gradient [Pa/m]": s.gradient,
                "Heat loss [W/m]": s.loss_w_per_m})
    return out


def loss_over_flow_temperature(v: dict) -> list[dict]:
    """Share of the heat losses for flow temperatures from 55 °C up, the return temperature and pipes as sized."""
    base = calculate(v)
    rows = []
    for tf in range(int(max(v["dh_T_return"] + 10, 50)), int(max(v["dh_T_flow"], 95)) + 1, 5):
        vv = {**v, "dh_T_flow": float(tf)}
        loss = sum(loss_per_trench_metre(s.pipe, vv) * s.length for s in base.segments) + \
            len(base.segments) * loss_per_trench_metre(base.service.pipe, vv) * base.service.length
        mwh = loss * 8760 / 1e6
        rows.append({"T": tf, "share": mwh / (base.demand_mwh + mwh) * 100, "mwh": mwh})
    return rows


@dataclass(frozen=True)
class Note:
    level: str  # "warning" or "fine"
    text: str


def notes(v: dict, net: Network) -> list[Note]:
    """Plausibility checks of the network, as warnings or fine."""
    from ghe_web.i18n import t
    found = []
    if v["dh_T_flow"] < 65:
        found.append(Note("warning", t("Below about 65 °C flow temperature, domestic hot water to DVGW W 551 (60 °C "
                                       "at the storage outlet) usually needs reheating in the house.")))
    if net.loss_share > 0.20:
        found.append(Note("warning", t("Heat losses are {x:.0f} % of the heat fed in. Usual are 10 to 20 %; "
                                           "consider a higher insulation series, a lower flow temperature or a "
                                           "shorter route.", x=net.loss_share * 100)))
    else:
        found.append(Note("fine", t("Heat losses are {x:.0f} % of the heat fed in.", x=net.loss_share * 100)))
    if net.heat_density < 0.5:
        found.append(Note("warning", t("The linear heat density is {x:.2f} MWh/(m·yr). German funding for heat "
                                           "networks has asked for at least 0.5 MWh/(m·yr).", x=net.heat_density)))
    if net.inlet.pipe.dn == PIPES[-1][0] and net.inlet.gradient > v["dh_R_max"]:
        found.append(Note("warning", t("Even DN 300 exceeds the maximum pressure gradient at the inlet. Split the "
                                       "network or raise the temperature difference.")))
    if net.full_load_hours > 4000 or net.full_load_hours < 1000:
        found.append(Note("warning", t("Annual demand and peak load give {x:,.0f} full-load hours; 1,500 to 2,500 "
                                           "are usual for residential buildings with hot water. Check both "
                                           "values.", x=net.full_load_hours)))
    return found
