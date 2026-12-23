from ghe_web.i18n import t
from ghe_web.inputs.base import Property, Section, Variant
from ghe_web.inputs.registry import register

register(Section(
    key="limits",
    group="Design",
    system="closed",
    label="Temperature limits",
    order=70,
    help="Allowed fluid temperatures. The minimum and maximum apply to the average fluid temperature in the "
         "boreholes (mean of inlet and outlet), as in GHEtool and EED; the heat pump outlet limit applies to the "
         "coldest point of the circuit, the fluid leaving the heat pump and entering the borefield at peak "
         "extraction.",
    variants=(
        Variant(
            key="average_fluid",
            label="Average fluid temperature",
            properties=(
                Property("T_min", "Minimum average fluid temperature", 0.0, "°C", min=-20.0, max=30.0, step=0.5,
                         help="Lowest allowed mean of the borefield inlet and outlet temperature at peak "
                              "extraction."),
                Property("T_max", "Maximum average fluid temperature", 17.0, "°C", min=0.0, max=60.0, step=0.5,
                         help="Highest allowed mean of the borefield inlet and outlet temperature at peak "
                              "injection."),
                Property("T_min_inlet", "Minimum heat pump outlet temperature", -3.0, "°C", min=-20.0, max=30.0,
                         step=0.5, help="Lowest allowed temperature of the fluid leaving the heat pump (evaporator "
                                        "outlet), which is the fluid entering the borefield, at peak extraction. The "
                                        "sizing keeps both this limit and the minimum average fluid temperature. Not "
                                        "used with a measured borehole resistance (no pipe and flow, so no inlet "
                                        "temperature)."),
            ),
            checks=(lambda v: None if v["T_max"] > v["T_min"]
                    else t("The maximum fluid temperature must be above the minimum."),),
            build=lambda v: v,
        ),
    ),
))
