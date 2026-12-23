"""Planform quantities of a lifting surface (roadmap 8.0.6): ``core.surface``, against analytic references."""
import math

import pytest

from airplanedesign.core.surface import SurfaceError, elliptic_stations, surface_quantities


def test_a_rectangular_wing():
    q = surface_quantities([(0, 200), (500, 200)])
    assert q["semi_span"] == 500 and q["span"] == 1000
    assert q["area"] == pytest.approx(200 * 1000)
    assert q["aspect_ratio"] == pytest.approx(5.0)  # b / c
    assert q["taper"] == 1.0
    assert q["mean_chord"] == pytest.approx(200)
    assert q["mac"] == pytest.approx(200)
    assert q["mac_y"] == pytest.approx(250)  # half of the semi-span
    assert q["mac_x_le"] == 0.0


@pytest.mark.parametrize("root,taper,semi", [(250.0, 0.4, 600.0), (300.0, 1.0, 400.0), (180.0, 0.0, 700.0), (100.0, 0.75, 50.0)])
def test_a_trapezoid_follows_the_textbook_formulas(root, taper, semi):
    q = surface_quantities([(0, root), (semi, root * taper)])
    half = semi * root * (1 + taper) / 2
    assert q["area"] == pytest.approx(2 * half)
    assert q["taper"] == pytest.approx(taper)
    assert q["mac"] == pytest.approx(2.0 / 3.0 * root * (1 + taper + taper ** 2) / (1 + taper))
    assert q["mac_y"] == pytest.approx(semi / 3.0 * (1 + 2 * taper) / (1 + taper))
    assert q["aspect_ratio"] == pytest.approx((2 * semi) ** 2 / (2 * half))


def test_the_sweep_moves_the_leading_edge_of_the_mac_not_its_size():
    straight = surface_quantities([(0, 250), (600, 100)])
    swept = surface_quantities([(0, 250, 0), (600, 100, 120)])  # 120 mm of sweep at the tip
    assert swept["area"] == pytest.approx(straight["area"]) and swept["mac"] == pytest.approx(straight["mac"])
    root, tip, s, shift = 250.0, 100.0, 600.0, 120.0
    # integral of c(u) * x(u) with c = root - (root - tip) u and x = shift u, over the half area
    expected = root * shift * s * (0.5 - (1 - tip / root) / 3.0) / (s * (root + tip) / 2.0)
    assert swept["mac_x_le"] == pytest.approx(expected)


def test_a_surface_in_several_panels_is_the_sum_of_its_panels():
    q = surface_quantities([(0, 250), (400, 200), (700, 120), (900, 60)])
    parts = [(400, 250, 200), (300, 200, 120), (200, 120, 60)]
    assert q["area"] == pytest.approx(2 * sum(h * (a + b) / 2 for h, a, b in parts))
    assert q["span"] == 1800


def test_the_stations_may_start_away_from_the_axis():
    # a surface that starts at y = 100 (a fuselage between the two halves): the span is counted from the root station
    q = surface_quantities([(100, 200), (500, 100)], symmetric=False)
    assert q["semi_span"] == 400 and q["span"] == 400
    assert q["area"] == pytest.approx(400 * 150)
    assert q["mac_y"] == pytest.approx(400 / 3.0 * (1 + 2 * 0.5) / (1 + 0.5))


def test_one_half_or_the_whole_surface():
    half = surface_quantities([(0, 200), (500, 100)], symmetric=False)
    whole = surface_quantities([(0, 200), (500, 100)], symmetric=True)
    assert whole["area"] == pytest.approx(2 * half["area"]) and whole["span"] == pytest.approx(2 * half["span"])
    assert whole["mac"] == pytest.approx(half["mac"]) and whole["mac_y"] == pytest.approx(half["mac_y"])
    assert whole["aspect_ratio"] == pytest.approx(whole["span"] ** 2 / whole["area"])
    assert half["aspect_ratio"] == pytest.approx(half["span"] ** 2 / half["area"])


@pytest.mark.parametrize("count,tolerance", [(21, 1.2e-3), (101, 6e-5), (401, 5e-6)])
def test_an_elliptic_planform_converges_to_the_ellipse(count, tolerance):
    """Half area pi*c0*s/4, mean aerodynamic chord 8*c0/(3*pi), at 4*s/(3*pi) from the root. The tip chord floor
    (1 % of the root chord, like MinTipChord) adds less than 1e-4 of the area, below the polyline error."""
    c0, s = 250.0, 600.0
    q = surface_quantities(elliptic_stations(c0, s, count), symmetric=False)
    assert q["area"] == pytest.approx(math.pi * c0 * s / 4, rel=tolerance)
    assert q["mac"] == pytest.approx(8 * c0 / (3 * math.pi), rel=max(tolerance, 5e-3))
    assert q["mac_y"] == pytest.approx(4 * s / (3 * math.pi), rel=max(tolerance, 2e-3))
    assert q["tip_chord"] == pytest.approx(0.01 * c0)


def test_a_whole_elliptic_wing_has_twice_the_area_of_the_half_and_the_total_span():
    """The span of the formulas is the TOTAL one (roadmap 8.0.2): a whole ellipse of semi-span s and root chord c0 has the
    area pi*c0*s/2 and the aspect ratio 8*s/(pi*c0)."""
    c0, s = 250.0, 600.0
    whole = surface_quantities(elliptic_stations(c0, s, 401), symmetric=True)
    half = surface_quantities(elliptic_stations(c0, s, 401), symmetric=False)
    assert whole["area"] == pytest.approx(math.pi * c0 * s / 2, rel=5e-6)
    assert whole["span"] == pytest.approx(2 * s) and half["span"] == pytest.approx(s)
    assert whole["aspect_ratio"] == pytest.approx(8 * s / (math.pi * c0), rel=1e-5)
    assert half["area"] * 2 == pytest.approx(whole["area"])
    assert whole["mac"] == pytest.approx(half["mac"]) and whole["mac_y"] == pytest.approx(half["mac_y"])


def test_the_floor_of_the_tip_chord_is_a_choice_of_the_caller():
    free = surface_quantities(elliptic_stations(250, 600, 101, min_tip_chord=0.0), symmetric=False)
    floored = surface_quantities(elliptic_stations(250, 600, 101, min_tip_chord=25.0), symmetric=False)
    assert free["tip_chord"] == 0.0 and free["taper"] == 0.0
    assert floored["area"] > free["area"]


@pytest.mark.parametrize(
    "stations",
    [[], [(0, 100)], [(0, 100), (0, 80)], [(0, 100), (-5, 80)], [(0, 0), (500, 100)], [(0, 100), (500, -1)],
     [(0, 100), (float("nan"), 80)], [(0, "a"), (500, 80)], [(0, 100, 1, 2), (500, 80)]],
)
def test_a_wrong_description_is_refused_with_a_message(stations):
    with pytest.raises(SurfaceError):
        surface_quantities(stations)


def test_a_closed_tip_is_allowed_but_a_wrong_ellipse_is_not():
    assert surface_quantities([(0, 100), (500, 0)])["taper"] == 0.0
    with pytest.raises(SurfaceError):
        elliptic_stations(0, 100)


def test_the_module_does_not_import_freecad():
    import airplanedesign.core.surface as module

    imports = [line for line in open(module.__file__).read().splitlines() if line.startswith(("import ", "from "))]
    assert imports == ["import math"]
