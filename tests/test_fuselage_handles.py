"""What a drag of a fuselage handle does to a station (roadmap 8.7.7), without FreeCAD."""

from airplanedesign.core import fuselage as F

STATIONS = F.checkStations([{"x": 0, "width": 0, "height": 0}, {"x": 100, "width": 60, "height": 80, "shape": "ellipse"}, {"x": 300, "width": 50, "shape": "round"}])


def bottom(s):
    return s["z"] - s["height"] / 2.0


def top(s):
    return s["z"] + s["height"] / 2.0


def test_top_and_bottom_move_one_line_only():
    before = STATIONS[1]
    raised = F.draggedStation(STATIONS, 1, "top", dz=10)
    assert top(raised) == top(before) + 10 and bottom(raised) == bottom(before)
    lowered = F.draggedStation(STATIONS, 1, "bottom", dz=-10)
    assert bottom(lowered) == bottom(before) - 10 and top(lowered) == top(before)


def test_side_is_symmetric_and_round_stays_round():
    assert F.draggedStation(STATIONS, 1, "side", dy=5)["width"] == 70
    s = F.draggedStation(STATIONS, 2, "side", dy=5)
    assert s["width"] == s["height"] == 60
    assert F.draggedStation(STATIONS, 2, "top", dz=4)["width"] == 54


def test_move_stays_between_the_neighbours_and_sizes_stay_positive():
    assert F.draggedStation(STATIONS, 1, "move", dx=1000)["x"] == 299
    assert F.draggedStation(STATIONS, 1, "move", dx=-1000)["x"] == 1
    assert F.draggedStation(STATIONS, 1, "top", dz=-500)["height"] == 1


def test_inserted_station_is_between_two():
    out = F.insertedStation(STATIONS, 1)
    assert [s["x"] for s in out] == [0, 100, 200, 300]
    F.checkStations(out)
    assert len(F.insertedStation(STATIONS, len(STATIONS) - 1)) == 4
