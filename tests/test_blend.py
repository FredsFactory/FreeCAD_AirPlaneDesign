"""Blending two airfoils (roadmap 7.5): ``airplanedesign.core.blend``, no FreeCAD."""
import pytest

from airplanedesign.core import blend
from airplanedesign.core.naca import naca_points


def _flat(points):
    return [value for point in points for value in point]


def _max_camber_and_thickness(points):
    upper, lower = blend._split(points)
    camber = max((z + blend._z_at(lower, x)) / 2 for x, z in upper)
    thickness = max(z - blend._z_at(lower, x) for x, z in upper)
    return camber, thickness


def test_the_selig_order_is_recognised():
    assert blend.has_selig_order(naca_points("2412", 60))
    assert not blend.has_selig_order([(0.0, 0.0), (0.5, 0.1), (1.0, 0.0)])  # too few points
    assert not blend.has_selig_order(sorted(naca_points("2412", 60), key=lambda p: p[0]))  # leading edge first


def test_blending_a_profile_with_itself_returns_it_exactly():
    profile = naca_points("2412", 80)
    for t in (0.0, 0.3, 1.0):
        assert blend.blend_profiles(profile, profile, t) == [(float(x), float(z)) for x, z in profile]


def test_the_ends_are_the_two_profiles():
    a, b = naca_points("2412", 80), naca_points("4412", 80)
    assert _flat(blend.blend_profiles(a, b, 0.0)) == pytest.approx(_flat(a))
    assert _flat(blend.blend_profiles(a, b, 1.0)) == pytest.approx(_flat(b))


def test_the_middle_of_2412_and_4412_has_3_percent_camber_and_the_same_thickness():
    """Camber is linear in the first digit: 2 % and 4 % give 3 %; both are 12 % thick."""
    a, b = naca_points("2412", 120), naca_points("4412", 120)
    camber, thickness = _max_camber_and_thickness(blend.blend_profiles(a, b, 0.5))
    camber_a, thickness_a = _max_camber_and_thickness(a)
    camber_b, _ = _max_camber_and_thickness(b)
    assert camber == pytest.approx((camber_a + camber_b) / 2, abs=1e-5)
    assert camber == pytest.approx(0.03, abs=2e-3)
    assert thickness == pytest.approx(thickness_a, abs=2e-3)


def test_the_thickness_follows_the_blend_between_a_thin_and_a_thick_profile():
    a, b = naca_points("0008", 120), naca_points("0016", 120)
    _, thickness = _max_camber_and_thickness(blend.blend_profiles(a, b, 0.25))
    assert thickness == pytest.approx(0.08 + 0.25 * 0.08, abs=2e-3)


def test_profiles_with_different_point_counts_are_resampled():
    a, b = naca_points("2412", 60), naca_points("4412", 140)
    mixed = blend.blend_profiles(a, b, 0.5)
    assert blend.has_selig_order(mixed)
    camber, thickness = _max_camber_and_thickness(mixed)
    assert camber == pytest.approx(0.03, abs=3e-3)
    assert thickness == pytest.approx(0.12, abs=3e-3)
    assert mixed[0][0] == pytest.approx(1.0, abs=1e-6) and mixed[-1][0] == pytest.approx(1.0, abs=1e-6)


def test_the_fraction_is_clamped():
    a, b = naca_points("2412", 80), naca_points("4412", 80)
    assert _flat(blend.blend_profiles(a, b, -3)) == pytest.approx(_flat(blend.blend_profiles(a, b, 0)))
    assert _flat(blend.blend_profiles(a, b, 7)) == pytest.approx(_flat(blend.blend_profiles(a, b, 1)))


def test_a_profile_in_another_order_is_refused():
    a = naca_points("2412", 80)
    lednicer = sorted(a, key=lambda p: p[0])  # leading edge first: not the Selig order
    with pytest.raises(ValueError):
        blend.blend_profiles(a, lednicer, 0.5)
