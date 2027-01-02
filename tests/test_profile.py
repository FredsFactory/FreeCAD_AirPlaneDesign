"""Pure-Python profile specification, validation, points and statistics."""
import pytest

from airplanedesign.core import profile


def naca(code="2412", points=50, **kw):
    return dict(source="naca", naca=code, points=points, finite_te=False, **kw)


def test_naca2412_statistics():
    stats = profile.stats(profile.points(naca()))
    assert stats["thickness"] == pytest.approx(0.12, abs=1e-3)
    assert stats["x_thickness"] == pytest.approx(0.30, abs=0.03)
    assert stats["camber"] == pytest.approx(0.02, abs=1e-3)
    assert stats["x_camber"] == pytest.approx(0.40, abs=0.03)
    assert stats["n"] == 101


def test_symmetric_profile_has_no_camber():
    stats = profile.stats(profile.points(naca("0015")))
    assert abs(stats["camber"]) < 1e-9
    assert stats["thickness"] == pytest.approx(0.15, abs=1e-3)


@pytest.mark.parametrize(
    "spec, fragment",
    [
        (naca("abc"), "4 or 5 digit"),
        (naca("0000"), "no thickness"),
        (naca("2400"), "no thickness"),
        (naca("23000"), "no thickness"),
        (naca(points=2), "at least 5"),
        (dict(source="dat", dat=""), "choose"),
        (dict(source="dat", dat="/nonexistent/foo.dat"), "does not exist"),
        (dict(source="other"), "source"),
        (naca(thickness=-1), "negative"),
        (naca(thickness_side="up"), "side"),
    ],
)
def test_validation_says_why(spec, fragment):
    assert fragment in profile.validate(spec)


def test_valid_specs_pass_and_points_refuses_wrong_ones():
    assert profile.validate(naca()) is None
    assert profile.validate(naca(thickness=3, thickness_side="centered")) is None
    with pytest.raises(ValueError):
        profile.points(naca("0000"))


def test_dat_profile(tmp_path):
    import os

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    path = os.path.join(root, "freecad", "AirPlaneDesign", "wingribprofil", "naca", "naca2412.dat")
    spec = dict(source="dat", dat=path)
    assert profile.validate(spec) is None
    stats = profile.stats(profile.points(spec))
    assert stats["thickness"] == pytest.approx(0.12, abs=5e-3)
