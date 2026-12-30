"""Quantities of the whole model (roadmap 8.7.3) against hand-computed references, without FreeCAD."""

import math

import pytest

from airplanedesign.core import aircraft as A
from airplanedesign.core.surface import surface_quantities


def surface(span, chord, x, symmetric=True, volume=1.0):
    half = span / 2.0 if symmetric else span
    q = surface_quantities([(0, chord), (half, chord)], symmetric=symmetric)
    q.update(x_le=float(x), volume=volume)
    return q


WING = surface(1200, 200, 100)  # area 240000, aspect ratio 6, aerodynamic centre at 150
STAB = surface(400, 100, 700)  # area 40000, aspect ratio 4, aerodynamic centre at 725
FIN = surface(150, 100, 700, symmetric=False)


def test_tail_volumes():
    q = A.model_quantities(A.combine([WING]), A.combine([STAB]), A.combine([FIN]))
    assert q["tail"]["horizontal_arm"] == pytest.approx(575)
    assert q["tail"]["horizontal_volume"] == pytest.approx(40000 * 575 / (240000 * 200))
    assert q["tail"]["vertical_volume"] == pytest.approx(15000 * 575 / (240000 * 1200))


def test_neutral_point_and_centre_of_gravity():
    a_wing, a_tail = A.lift_slope(6.0), A.lift_slope(4.0)
    weight = 0.9 * a_tail / a_wing * (1 - 2 * a_wing / (math.pi * 6)) * 40000 / 240000
    neutral = 150 + 575 * weight / (1 + weight)
    q = A.model_quantities(A.combine([WING]), A.combine([STAB]), static_margin=10)
    assert q["balance"]["neutral_point_x"] == pytest.approx(neutral)
    assert q["balance"]["cg_x"] == pytest.approx(neutral - 20)
    assert 25 < q["balance"]["cg_percent"] < 40  # where such a model is usually balanced


def test_without_tail_the_neutral_point_is_the_quarter_chord():
    q = A.model_quantities(A.combine([WING]))
    assert q["balance"]["neutral_point_percent"] == pytest.approx(25)
    assert q["tail"]["horizontal_volume"] is None and q["loading"]["wing_loading"] is None


def test_wing_loading_and_lift_slope():
    assert A.model_quantities(A.combine([WING]), mass=1200)["loading"]["wing_loading"] == pytest.approx(50.0)  # 24 dm2
    assert A.lift_slope(1e6) == pytest.approx(2 * math.pi, rel=1e-4)


def test_two_wings_add_up_and_bad_values_are_refused():
    both = A.combine([WING, surface(1200, 200, 120)])
    assert both["area"] == 480000 and both["x_le"] == 110 and both["span"] == 1200
    for arguments in ({"mass": 0}, {"mass": -5}, {"static_margin": 80}):
        with pytest.raises(ValueError):
            A.model_quantities(A.combine([WING]), **arguments)
    with pytest.raises(ValueError):
        A.model_quantities(None)
