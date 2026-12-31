"""JSON-safe station helpers of the automation facade: pure math, no FreeCAD needed.

The helpers return plain dicts/lists/numbers only (``json.dumps`` accepts them);
no live ``FreeCAD.Placement`` or ``Wire`` is ever returned. The laws are the
station-frame laws: linear chord root->tip, linear twist washout to zero at
the tip, quarter-chord sweep as the y offset, and the twisted frame mapping
``(u, v) -> [sign * station, y_ref + u * cos(twist) + v * sin(twist),
-u * sin(twist) + v * cos(twist)]``.
"""
import json
import math

from airplanedesign import automation as A


def _plain(value):
    """True when ``value`` is built only from dict/list/str/int/float/bool/None."""
    if isinstance(value, dict):
        return all(isinstance(k, str) and _plain(v) for k, v in value.items())
    if isinstance(value, (list, tuple)):
        return all(_plain(v) for v in value)
    return value is None or isinstance(value, (str, int, float, bool))


def test_station_schedule_laws():
    cr, ct, semi, tw0, sw = 4000.0, 2000.0, 20000.0, 0.10, 0.35
    answer = A.station_schedule(cr, ct, semi, tw0, sw, 5)
    assert answer["ok"] is True
    assert json.dumps(answer) and _plain(answer)
    stations = answer["stations"]
    assert len(stations) == 5
    for i, s in enumerate(stations):
        f = semi * i / 4.0
        assert abs(s["station_mm"] - f) < 1e-9
        assert abs(s["chord_mm"] - (cr + (ct - cr) * f / semi)) < 1e-9
        assert abs(s["twist_rad"] - tw0 * (1.0 - f / semi)) < 1e-12
        assert abs(s["y_ref_mm"] - math.tan(sw) * f) < 1e-9
        assert s["sign"] == 1.0
    ends = A.station_schedule(cr, ct, semi, tw0, sw)
    assert len(ends["stations"]) == 2
    assert ends["stations"][0]["chord_mm"] == cr
    assert ends["stations"][1]["chord_mm"] == ct
    assert abs(ends["stations"][1]["twist_rad"]) < 1e-15


def test_station_schedule_refuses_bad_input_in_json():
    for answer in (A.station_schedule(4000.0, 2000.0, 20000.0, 0.10, 0.35, 1),
                   A.station_schedule(4000.0, 2000.0, 0.0, 0.10, 0.35),
                   A.station_schedule(4000.0, 2000.0, -1.0, 0.10, 0.35)):
        assert answer["ok"] is False and isinstance(answer["error"], str)
        json.dumps(answer)


def test_section_coords_mm_hand_parity_and_seam_dedupe():
    loop = [(1.0, 0.0), (0.5, 0.05), (0.0, 0.0), (0.5, -0.05), (1.0, 0.0)]
    want = [(3000.0, 0.0), (1000.0, 200.0), (-1000.0, 0.0), (1000.0, -200.0)]
    answer = A.section_coords_mm(loop, 4000.0)
    assert answer["ok"] is True and json.dumps(answer) and _plain(answer)
    assert len(answer["points"]) == 4, "TE seam duplicate not dropped"
    for (gu, gv), (wu, wv) in zip(answer["points"], want):
        assert abs(gu - wu) < 1e-9 and abs(gv - wv) < 1e-9
    assert len(A.section_coords_mm(loop[:-1], 4000.0)["points"]) == 4
    assert A.section_coords_mm(loop, 0.0)["ok"] is False


def test_station_point_frame_law_starboard_and_port():
    for station, y_ref, twist, sign in ((0.0, 0.0, 0.35, 1.0),
                                        (14000.0, 3000.0, -0.06, -1.0)):
        for u, v in ((12345.6, 2345.6), (-9876.5, -4321.0)):
            answer = A.station_point(station, y_ref, twist, sign, u, v)
            assert answer["ok"] is True and json.dumps(answer) and _plain(answer)
            ref = [sign * station,
                   y_ref + u * math.cos(twist) + v * math.sin(twist),
                   -u * math.sin(twist) + v * math.cos(twist)]
            assert all(abs(a - b) < 1e-9 for a, b in zip(answer["point"], ref))


def test_station_points_maps_every_pair_in_order():
    pairs = [(1000.0, 0.0), (0.0, 1000.0), (-1000.0, 0.0), (0.0, -1000.0)]
    answer = A.station_points(14000.0, 3000.0, -0.06, -1.0, pairs)
    assert answer["ok"] is True and json.dumps(answer) and _plain(answer)
    assert len(answer["points"]) == len(pairs)
    for (u, v), point in zip(pairs, answer["points"]):
        assert point == A.station_point(14000.0, 3000.0, -0.06, -1.0, u, v)["point"]
    assert A.station_points(0.0, 0.0, 0.0, 1.0, [])["points"] == []
