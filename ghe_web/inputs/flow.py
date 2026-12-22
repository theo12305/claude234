from GHEtool import ConstantDeltaTFlowRate, ConstantFlowRate

from ghe_web.inputs.base import Property, Section, Variant
from ghe_web.inputs.registry import register

PUMP = (
    Property("pump_efficiency", "Pump efficiency", 35.0, "%", min=5.0, max=90.0, step=1.0,
             help="Wire-to-water efficiency of the circulation pump (motor and pump together). "
                  "Small brine circulators reach 25 to 40 %, large pumps 50 to 70 %. Only used for the "
                  "pump power and pump energy in the results."),
    Property("pump_hours", "Pump running hours per year", 4000.0, "h", min=0.0, max=8760.0, step=100.0,
             help="How long the borefield pump runs in a year, roughly the heat pump's running hours. "
                  "Use 8760 if it runs all year. Only used for the pump energy in the results."),
)
SERIES = Property("series_factor", "Boreholes in series", 1, kind="int", min=1, max=10, step=1,
                  help="Number of boreholes connected one after the other in each circuit. 1 = all boreholes in "
                       "parallel. In series, each borehole carries the flow of its whole circuit.")


register(Section(
    key="flow",
    group="Borehole",
    system="closed",
    label="Flow rate",
    order=50,
    variants=(
        Variant(
            key="constant_per_borehole",
            label="Constant flow per borehole",
            properties=(
                Property("mfr", "Mass flow rate per borehole", 0.6, "kg/s", min=0.01, max=5.0, step=0.01),
                SERIES,
            ) + PUMP,
            build=lambda v: ConstantFlowRate(mfr=v["mfr"], series_factor=int(v["series_factor"])),
        ),
        Variant(
            key="constant_field",
            label="Constant flow for the whole borefield",
            help="The flow rate of the circulation pump; it is shared equally by the boreholes (or circuits in "
                 "series).",
            properties=(
                Property("mfr_field", "Mass flow rate of the borefield", 7.2, "kg/s", min=0.01, max=500.0,
                         step=0.1),
                SERIES,
            ) + PUMP,
            build=lambda v: ConstantFlowRate(mfr=v["mfr_field"], flow_per_borehole=False,
                                             series_factor=int(v["series_factor"])),
        ),
        Variant(
            key="delta_t",
            label="Constant temperature difference",
            help="The flow follows the load so that the fluid warms up (extraction) or cools down (injection) by the "
                 "design temperature difference between inlet and outlet of the borefield, as with a speed-"
                 "controlled pump. Pressure drop and Reynolds number are given at the peak load.",
            properties=(
                Property("delta_t_extraction", "Temperature difference in extraction", 3.0, "K", min=0.5, max=10.0,
                         step=0.5, help="Outlet minus inlet temperature of the borefield in heating. Heat pumps "
                                        "are usually designed for 3 to 4 K on the source side."),
                Property("delta_t_injection", "Temperature difference in injection", 3.0, "K", min=0.5, max=10.0,
                         step=0.5),
                Property("min_flow_percentage", "Minimum flow rate", 10.0, "% of max.", min=1.0, max=100.0,
                         step=1.0, help="The flow never drops below this share of the largest flow, so it does "
                                        "not go to zero at small loads."),
                SERIES,
            ) + PUMP,
            build=lambda v: ConstantDeltaTFlowRate(delta_temp_extraction=v["delta_t_extraction"],
                                                   delta_temp_injection=v["delta_t_injection"],
                                                   min_flow_percentage=v["min_flow_percentage"],
                                                   series_factor=int(v["series_factor"])),
        ),
    ),
))
