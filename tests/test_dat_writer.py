"""Saving a profile as a ``.dat`` file (roadmap 7.6): ``core.airfoil_dat.format_dat`` / ``write_dat_file``."""
import pytest

from airplanedesign import paths
from airplanedesign.core import profile
from airplanedesign.core.airfoil_dat import format_dat, parse_dat_lines, read_dat_file, write_dat_file
from airplanedesign.core.naca import naca_points


def _flat(points):
    return [v for p in points for v in p]


def test_the_file_is_a_name_line_then_one_row_per_point():
    points = naca_points("2412", 40)
    lines = format_dat("NACA 2412", points).splitlines()
    assert lines[0] == "NACA 2412"
    assert len(lines) == 1 + len(points)
    x, z = lines[1].split()
    assert float(x) == pytest.approx(points[0][0], abs=5e-7) and float(z) == pytest.approx(points[0][1], abs=5e-7)
    assert format_dat("NACA 2412", points).endswith("\n")


@pytest.mark.parametrize("code,finite", [("2412", False), ("0012", False), ("23012", False), ("4412", True)])
def test_what_is_written_is_read_back(code, finite):
    points = naca_points(code, 80, finite)
    read, ignored = parse_dat_lines(format_dat("profile", points).splitlines())
    assert ignored == 0
    assert len(read) == len(points)
    assert _flat(read) == pytest.approx(_flat(points), abs=5e-7)


def test_a_file_on_disk_round_trips_and_the_folder_is_created(tmp_path):
    points = naca_points("2412", 60)
    target = tmp_path / "mine" / "deeper" / "my-profile.dat"
    assert write_dat_file(str(target), "My profile", points) == str(target)
    read, _ignored = read_dat_file(str(target))
    assert _flat(read) == pytest.approx(_flat(points), abs=5e-7)


def test_the_name_cannot_break_the_file():
    text = format_dat("two\nlines   and   spaces", naca_points("2412", 10))
    assert text.splitlines()[0] == "two lines and spaces"
    assert format_dat("", naca_points("2412", 10)).splitlines()[0] == "profile"


def test_fewer_than_three_points_are_refused(tmp_path):
    with pytest.raises(ValueError):
        format_dat("x", [(0.0, 0.0), (1.0, 0.0)])
    with pytest.raises(ValueError):
        write_dat_file(str(tmp_path / "x.dat"), "x", [])
    assert not (tmp_path / "x.dat").exists()


def test_the_name_of_a_profile_comes_from_its_spec():
    assert profile.profile_name({"source": "naca", "naca": " 2412 "}) == "NACA 2412"
    assert profile.profile_name({"source": "dat", "dat": "/some/where/e205.dat"}) == "e205"
    assert profile.profile_name({"source": "dat", "dat": ""}) == "profile"


def test_a_profile_saved_from_a_spec_is_the_profile_of_the_spec(tmp_path):
    spec = {"source": "naca", "naca": "23012", "points": 50, "finite_te": False, "dat": "", "use_spline": True,
            "split_spline": False, "thickness": 0.0, "thickness_side": "+Y"}
    points = profile.points(spec)
    saved = write_dat_file(str(tmp_path / "p.dat"), profile.profile_name(spec), points)
    again = profile.points({**spec, "source": "dat", "dat": saved})
    assert _flat(again) == pytest.approx(_flat(points), abs=5e-7)


def test_a_missing_profile_is_looked_for_in_the_folder_of_the_saved_profiles(tmp_path, monkeypatch):
    saved = tmp_path / "AirPlaneDesign" / "profiles"
    write_dat_file(str(saved / "mine.dat"), "mine", naca_points("2412", 20))
    monkeypatch.setattr(paths, "user_profile_dir", lambda: str(saved))
    assert paths.resolve_profile_path("/elsewhere/mine.dat") == str(saved / "mine.dat")


def test_the_folder_of_the_saved_profiles_is_outside_the_workbench():
    folder = paths.user_profile_dir()
    assert folder.endswith("profiles") and "AirPlaneDesign" in folder
    assert not folder.startswith(paths.ROOT_DIR)
