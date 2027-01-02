"""JSON-safe station helpers of the automation facade: pure math, no FreeCAD needed.

The helpers return plain dicts/lists/numbers only (``json.dumps`` accepts them);
no live ``FreeCAD.Placement`` or ``Wire`` is ever returned. The laws follow the
workbench frame: span along Y, chord and quarter-chord sweep along X, angles
in degrees, and twist interpolating linearly from the root twist to the tip
twist (the panel ``TipTwist`` convention). Non-finite numbers and non-positive
chords are refused in JSON, not by raising.
"""
import json
import math
import sys

from airplanedesign import automation as A


def _plain(value):
    """True when ``value`` is built only from dict/list/str/int/float/bool/None."""
    if isinstance(value, dict):
        return all(isinstance(k, str) and _plain(v) for k, v in value.items())
    if isinstance(value, (list, tuple)):
        return all(_plain(v) for v in value)
    return value is None or isinstance(value, (str, int, float, bool))


def test_station_schedule_laws():
    cr, ct, semi = 4000.0, 2000.0, 20000.0
    root_twist, tip_twist, sweep = 5.0, -2.0, 20.0
    answer = A.station_schedule(cr, ct, semi, root_twist, tip_twist, sweep, 5)
    assert answer["ok"] is True
    assert json.dumps(answer) and _plain(answer)
    stations = answer["stations"]
    assert len(stations) == 5
    for i, s in enumerate(stations):
        f = semi * i / 4.0
        assert abs(s["station_mm"] - f) < 1e-9
        assert abs(s["chord_mm"] - (cr + (ct - cr) * f / semi)) < 1e-9
        assert abs(s["twist_deg"] - (root_twist + (tip_twist - root_twist) * f / semi)) < 1e-12
        assert abs(s["x_ref_mm"] - math.tan(math.radians(sweep)) * f) < 1e-9
        assert s["sign"] == 1.0
    ends = A.station_schedule(cr, ct, semi, root_twist, tip_twist, sweep)
    assert len(ends["stations"]) == 2
    assert ends["stations"][0]["chord_mm"] == cr
    assert ends["stations"][1]["chord_mm"] == ct
    assert ends["stations"][0]["twist_deg"] == root_twist
    assert ends["stations"][1]["twist_deg"] == tip_twist


def test_station_schedule_refuses_bad_input_in_json():
    bad = [
        A.station_schedule(4000.0, 2000.0, 20000.0, 5.0, -2.0, 20.0, 1),
        A.station_schedule(4000.0, 2000.0, 0.0, 5.0, -2.0, 20.0),
        A.station_schedule(4000.0, 2000.0, -1.0, 5.0, -2.0, 20.0),
        A.station_schedule(0.0, 2000.0, 20000.0, 5.0, -2.0, 20.0),
        A.station_schedule(4000.0, -1.0, 20000.0, 5.0, -2.0, 20.0),
        A.station_schedule(math.inf, 2000.0, 20000.0, 5.0, -2.0, 20.0),
        A.station_schedule(4000.0, 2000.0, 20000.0, math.nan, -2.0, 20.0),
        A.station_schedule(4000.0, 2000.0, 20000.0, 5.0, -2.0, math.inf),
        A.station_schedule(4000.0, 2000.0, 20000.0, 5.0, -2.0, 20.0, math.inf),
        A.station_schedule(4000.0, 2000.0, 20000.0, 5.0, -2.0, 20.0, math.nan),
        A.station_schedule(4000.0, 2000.0, sys.float_info.max, 5.0, -2.0, 89.999999),
    ]
    for answer in bad:
        assert answer["ok"] is False and isinstance(answer["error"], str)
        json.dumps(answer, allow_nan=False)


def test_section_coords_mm_hand_parity_and_seam_dedupe():
    loop = [(1.0, 0.0), (0.5, 0.05), (0.0, 0.0), (0.5, -0.05), (1.0, 0.0)]
    want = [(3000.0, 0.0), (1000.0, 200.0), (-1000.0, 0.0), (1000.0, -200.0)]
    answer = A.section_coords_mm(loop, 4000.0)
    assert answer["ok"] is True and json.dumps(answer) and _plain(answer)
    assert len(answer["points"]) == 4, "TE seam duplicate not dropped"
    for (gu, gv), (wu, wv) in zip(answer["points"], want):
        assert abs(gu - wu) < 1e-9 and abs(gv - wv) < 1e-9
    assert len(A.section_coords_mm(loop[:-1], 4000.0)["points"]) == 4
    for bad in (A.section_coords_mm(loop, 0.0),
                A.section_coords_mm(loop, -1.0),
                A.section_coords_mm(loop, math.inf),
                A.section_coords_mm(loop, math.nan),
                A.section_coords_mm([(math.inf, 0.0)], 4000.0),
                A.section_coords_mm([(1.0, math.nan)], 4000.0)):
        assert bad["ok"] is False and isinstance(bad["error"], str)
        json.dumps(bad)


def test_station_point_frame_law_starboard_and_port():
    for station, x_ref, twist, sign in ((0.0, 0.0, 30.0, 1.0),
                                        (14000.0, 3000.0, -6.0, -1.0)):
        for u, v in ((12345.6, 2345.6), (-9876.5, -4321.0)):
            answer = A.station_point(station, x_ref, twist, sign, u, v)
            assert answer["ok"] is True and json.dumps(answer) and _plain(answer)
            ref = [x_ref + u * math.cos(math.radians(twist))
                   + v * math.sin(math.radians(twist)),
                   sign * station,
                   -u * math.sin(math.radians(twist))
                   + v * math.cos(math.radians(twist))]
            assert all(abs(a - b) < 1e-9 for a, b in zip(answer["point"], ref))


def test_station_point_refuses_non_finite_in_json():
    for bad in (A.station_point(math.inf, 0.0, 0.0, 1.0, 0.0, 0.0),
                A.station_point(0.0, math.nan, 0.0, 1.0, 0.0, 0.0),
                A.station_point(0.0, 0.0, math.inf, 1.0, 0.0, 0.0),
                A.station_point(0.0, 0.0, 0.0, math.nan, 0.0, 0.0),
                A.station_point(0.0, 0.0, 0.0, 1.0, math.inf, 0.0),
                A.station_points(0.0, 0.0, 0.0, 1.0, [(0.0, math.nan)]),
                A.station_point(0.0, 0.0, 45.0, 1.0, sys.float_info.max,
                                sys.float_info.max),
                A.section_coords_mm([(2.0, 0.0)], sys.float_info.max)):
        assert bad["ok"] is False and isinstance(bad["error"], str)
        json.dumps(bad, allow_nan=False)


def test_station_points_maps_every_pair_in_order():
    pairs = [(1000.0, 0.0), (0.0, 1000.0), (-1000.0, 0.0), (0.0, -1000.0)]
    answer = A.station_points(14000.0, 3000.0, -6.0, -1.0, pairs)
    assert answer["ok"] is True and json.dumps(answer) and _plain(answer)
    assert len(answer["points"]) == len(pairs)
    for (u, v), point in zip(pairs, answer["points"]):
        assert point == A.station_point(14000.0, 3000.0, -6.0, -1.0, u, v)["point"]
    assert A.station_points(0.0, 0.0, 0.0, 1.0, [])["points"] == []
