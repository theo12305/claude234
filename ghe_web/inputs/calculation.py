from ghe_web.inputs.base import Property, Section, Variant
from ghe_web.inputs.registry import register

register(Section(
    key="calculation",
    group="Design",
    system="closed",
    label="Calculation",
    order=75,
    variants=(
        Variant(
            key="size",
            label="Size the borehole length",
            help="Finds the shortest borehole length that keeps the fluid within the temperature limits.",
            properties=(),
            build=lambda v: {"mode": "size"},
        ),
        Variant(
            key="size_count",
            label="Size the number of boreholes",
            help="Finds the smallest number of boreholes whose required length stays within a maximum length, e.g. "
                 "99 m to stay below the 100 m of the mining law or the limit of the water authority. A rectangular "
                 "field keeps its spacing and roughly its proportions and gets more rows and columns; an irregular "
                 "field (site plan) uses as many of its positions as needed, in their order.",
            properties=(
                Property("H_max", "Maximum borehole length", 99.0, "m", min=20.0, max=1000.0, step=1.0,
                         help="Borehole length (without the buried depth) that the sizing may not exceed."),
            ),
            build=lambda v: {"mode": "size_count", "H_max": v["H_max"]},
        ),
        Variant(
            key="check",
            label="Check a given length",
            help="Uses the borehole length from the Borefield section as it is and shows the temperatures, "
                 "e.g. to check an existing field or a design from another tool.",
            properties=(),
            build=lambda v: {"mode": "check"},
        ),
    ),
))

