import pytest

from airplanedesign.modules.airPlaneRib import airPlaneAirFoilNaca as naca


def _split(coords):
    """coords run TE -> LE (upper) -> TE (lower); return (upper LE->TE, lower LE->TE)."""
    half = len(coords) // 2
    upper = coords[: half + 1][::-1]
    lower = coords[half:]
    return upper, lower


def _camber_and_thickness(number, n=200):
    upper, lower = _split(naca.naca5(number, n, False, True) if len(number) == 5
                          else naca.naca4(number, n, False, True))
    camber = [(u.x, (u.z + l.z) / 2) for u, l in zip(upper, lower)]
    thickness = max(u.z - l.z for u, l in zip(upper, lower))
    return camber, thickness


def test_naca2412_reference():
    camber, thickness = _camber_and_thickness("2412")
    assert thickness == pytest.approx(0.12, abs=2e-3)
    zmax = max(z for _, z in camber)
    xmax = [x for x, z in camber if z == zmax][0]
    assert zmax == pytest.approx(0.02, abs=1e-3)
    assert xmax == pytest.approx(0.4, abs=0.02)


def test_naca23012_reference():
    camber, thickness = _camber_and_thickness("23012")
    assert thickness == pytest.approx(0.12, abs=2e-3)
    zmax = max(z for _, z in camber)
    xmax = [x for x, z in camber if z == zmax][0]
    assert zmax == pytest.approx(0.018, abs=1e-3)
    assert xmax == pytest.approx(0.15, abs=0.02)


def test_naca5_camber_decreases_after_max_and_ends_at_zero():
    camber, _ = _camber_and_thickness("23012")
    aft = [z for x, z in camber if x > 0.3]
    assert all(a >= b - 1e-9 for a, b in zip(aft, aft[1:]))  # monotonic decrease
    assert camber[-1][1] == pytest.approx(0.0, abs=1e-4)


def test_naca5_camber_line_continuous_at_m():
    camber, _ = _camber_and_thickness("23012", n=400)
    jumps = [abs(b[1] - a[1]) for a, b in zip(camber, camber[1:])]
    assert max(jumps) < 2e-3


def test_symmetric_naca0012_has_no_camber():
    camber, _ = _camber_and_thickness("0012")
    assert all(abs(z) < 1e-9 for _, z in camber)


@pytest.mark.parametrize("bad", ["", "24", "abc", "2412x", "123456", "24.2"])
def test_invalid_number_rejected(bad):
    with pytest.raises(ValueError):
        naca.generateNacaCoords(bad, 50, False, True, 1, 0, 0, 0, 0, 0, 0)


@pytest.mark.parametrize("n", [0, -5])
def test_invalid_point_count_rejected(n):
    with pytest.raises(ValueError):
        naca.generateNacaCoords("2412", n, False, True, 1, 0, 0, 0, 0, 0, 0)


def test_naca5_aft_camber_slope_is_negative():
    """Aft of x=m the camber line falls, so the upper surface point shifts
    rearwards (xu > xl) because xu = x - yt*sin(theta) with theta < 0."""
    upper, lower = _split(naca.naca5("23012", 200, False, True))
    aft = [(u, l) for u, l in zip(upper, lower) if 0.4 < u.x < 0.95]
    assert aft
    assert all(u.x > l.x for u, l in aft)


def test_naca4_camber_line_switches_at_the_max_camber_position():
    """The 4 digit camber line is two parabolas that meet at x = p (tenths of
    the chord); this was once switched at the camber value by mistake, which
    bent every cambered profile by up to 1 % of the chord."""
    upper, lower = _split(naca.naca4("4412", 200, False, True))
    camber = [(u.x, (u.z + l.z) / 2) for u, l in zip(upper, lower)]
    zmax = max(z for _, z in camber)
    xmax = [x for x, z in camber if z == zmax][0]
    assert zmax == pytest.approx(0.04, abs=2e-3)
    assert xmax == pytest.approx(0.4, abs=0.01)  # p = 4 -> 0.4 of the chord
    # the analytic camber of the front parabola, away from the surface offset
    for x, z in camber:
        if 0.15 < x < 0.3:
            assert z == pytest.approx(0.04 / 0.4**2 * x * (2 * 0.4 - x), abs=2.5e-3)
