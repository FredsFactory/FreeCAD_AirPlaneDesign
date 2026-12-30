"""The curves of a smooth fuselage (docs/FUSELAGE_MODELING.md): through the stations, never past them."""

from airplanedesign.core import fuselage as F

# the stations of a fuselage with round then elliptical sections, close together at the nose
STATIONS = [F.station(x, w, h, z) for x, w, h, z in (
    (0, 0, 0, 0), (77, 89, 89, -9), (100, 127, 127, -25), (122, 139, 139, -30), (167, 194, 147, -31), (296, 208, 158, -30), (442, 210, 235, 8),
    (603, 210, 206, -1), (966, 117, 150, -20), (1213, 28, 119, -19))]


def test_the_curve_goes_through_every_station():
    sections = F.betweenStations(STATIONS, 4)
    assert len(sections) == 4 * (len(STATIONS) - 1) + 1
    for i, station in enumerate(STATIONS):
        at = [v for bay, t, v in sections if (bay, t) == (i, 0.0) or (i == len(STATIONS) - 1 and t == 1.0)]
        assert len(at) == 1
        for key in ("x", "width", "height", "z"):
            assert abs(at[0][key] - station[key]) < 1e-9


def test_the_curve_never_goes_past_the_stations():
    for bay, _t, values in F.betweenStations(STATIONS, 16):
        for key in ("width", "height", "z"):
            low, high = sorted((STATIONS[bay][key], STATIONS[bay + 1][key]))
            assert low - 1e-9 <= values[key] <= high + 1e-9, (bay, key, values[key])


def test_the_curve_is_flat_where_the_values_turn_and_straight_between_two_points():
    assert F.tangents([0, 1, 2], [0, 1, 0])[1] == 0.0
    assert F.tangents([0, 2], [1, 5]) == [2.0, 2.0]


def test_a_point_is_well_inside_only_within_the_section():
    assert F.wellInside(STATIONS, 500.0, 0.0, 0.0)
    assert F.wellInside(STATIONS, 500.0, 40.0, -80.0)  # low in the section, where a low wing is
    assert not F.wellInside(STATIONS, 500.0, 104.0, 8.0)  # at the skin
    assert not F.wellInside(STATIONS, -5.0, 0.0, 0.0) and not F.wellInside(STATIONS, 1300.0, 0.0, -19.0)
