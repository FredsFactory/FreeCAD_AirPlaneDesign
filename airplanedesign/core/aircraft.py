"""Quantities of the whole model (roadmap 8.7.3). Pure Python, no FreeCAD; lengths mm, areas mm2, masses g.

Built on the planform quantities of each surface (``core.surface``): tail volume coefficients, an **approximate** neutral point, the centre of
gravity for a static margin, and the wing loading when a mass is given.

The neutral point is that of the wing and the tail alone: aerodynamic centres at the quarter of the mean aerodynamic chords, lift slopes
``2 pi A / (2 + sqrt(A2 + 4))``, downwash ``2 a_w / (pi A_w)``, tail efficiency ``TAIL_EFFICIENCY``. The fuselage (which moves it forward),
the nacelles and the propeller are not counted: take the first flight with the centre of gravity a little ahead."""

import math

__all__ = ["combine", "lift_slope", "model_quantities"]

TAIL_EFFICIENCY = 0.9
STATIC_MARGIN = 10.0  # % of the mean aerodynamic chord


def lift_slope(aspect_ratio):
    """Per radian, of a straight surface of this aspect ratio (Helmbold)."""
    return 2.0 * math.pi * aspect_ratio / (2.0 + math.sqrt(aspect_ratio ** 2 + 4.0))


def combine(surfaces):
    """One surface out of several of the same role (a biplane, twin fins): areas and volumes add, the span is the largest, the mean chord and
    the positions are weighted by the areas. None for none. Each is the dict of ``surface_quantities`` with ``x_le`` (x of the leading edge of
    its mean chord, in the model) and ``volume``."""
    surfaces = list(surfaces)
    if not surfaces:
        return None
    area = sum(s["area"] for s in surfaces)

    def weighted(key):
        return sum(s[key] * s["area"] for s in surfaces) / area

    span = max(s["span"] for s in surfaces)
    one = surfaces[0]
    return {"area": area, "span": span, "aspect_ratio": one["aspect_ratio"] if len(surfaces) == 1 else span * span / area,
            "root_chord": weighted("root_chord"), "tip_chord": weighted("tip_chord"), "taper": weighted("taper"), "mac": weighted("mac"),
            "mac_y": weighted("mac_y"), "x_le": weighted("x_le"), "volume": sum(s["volume"] for s in surfaces)}


def model_quantities(wing, stabiliser=None, fin=None, mass=None, static_margin=STATIC_MARGIN):
    """``{"tail", "balance", "loading"}`` of a model whose surfaces are combined (``combine``). Without a wing there is nothing to say
    (``ValueError``); what needs a missing tail is None."""
    if wing is None:
        raise ValueError("the model has no wing")
    if mass is not None and not mass > 0:
        raise ValueError("the mass must be positive")
    if not -20.0 <= static_margin <= 50.0:
        raise ValueError("the static margin is a percentage of the mean chord, between -20 and 50")
    mac = wing["mac"]
    ac = wing["x_le"] + 0.25 * mac
    tail = {"horizontal_arm": None, "horizontal_volume": None, "vertical_arm": None, "vertical_volume": None}
    neutral = ac
    if stabiliser is not None:
        arm = stabiliser["x_le"] + 0.25 * stabiliser["mac"] - ac
        tail["horizontal_arm"] = arm
        tail["horizontal_volume"] = stabiliser["area"] * arm / (wing["area"] * mac)
        a_wing = lift_slope(wing["aspect_ratio"])
        downwash = 2.0 * a_wing / (math.pi * wing["aspect_ratio"])
        weight = TAIL_EFFICIENCY * lift_slope(stabiliser["aspect_ratio"]) / a_wing * max(0.0, 1.0 - downwash) * stabiliser["area"] / wing["area"]
        neutral = ac + arm * weight / (1.0 + weight)
    if fin is not None:
        arm = fin["x_le"] + 0.25 * fin["mac"] - ac
        tail["vertical_arm"] = arm
        tail["vertical_volume"] = fin["area"] * arm / (wing["area"] * wing["span"])
    centre = neutral - static_margin / 100.0 * mac

    def percent(x):
        return 100.0 * (x - wing["x_le"]) / mac

    return {
        "tail": tail,
        "balance": {"neutral_point_x": neutral, "neutral_point_percent": percent(neutral), "cg_x": centre, "cg_percent": percent(centre),
                    "static_margin": static_margin},
        "loading": {"mass": mass, "wing_loading": None if mass is None else mass / (wing["area"] / 1e4)},  # g/dm2
    }
