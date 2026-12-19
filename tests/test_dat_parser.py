import pytest

from airplanedesign.modules.airPlaneRib import airPlaneAirFoil as foil


def _write(tmp_path, text):
    f = tmp_path / "p.dat"
    f.write_text(text, encoding="utf-8")
    return str(f)


def test_negative_and_exponent_values_are_kept(tmp_path):
    f = _write(tmp_path, "HEADER\n1.0 0.0\n0.5 0.05\n0.0 0.0\n0.00001 -0.0001\n5.0e-5 -2.5e-3\n1.0 0.0\n")
    pts = foil.readpointsonfile(f)
    assert len(pts) == 6
    assert any(p.z == pytest.approx(-0.0001) for p in pts)
    assert any(p.x == pytest.approx(5e-5) and p.z == pytest.approx(-2.5e-3) for p in pts)


def test_comma_separated(tmp_path):
    f = _write(tmp_path, "1.0, 0.0\n0.5, 0.05\n0.0, 0.0\n")
    assert len(foil.readpointsonfile(f)) == 3


def test_header_text_ignored(tmp_path):
    f = _write(tmp_path, "NACA 2412 airfoil\n1.0 0.0\n0.5 0.05\n0.0 0.0\n")
    assert len(foil.readpointsonfile(f)) == 3


def test_too_few_points_raises(tmp_path):
    f = _write(tmp_path, "title\n1.0 0.0\n")
    with pytest.raises(ValueError):
        foil.readpointsonfile(f)


def test_non_utf8_header_does_not_crash(tmp_path):
    f = tmp_path / "p.dat"
    f.write_bytes(b"\xe9\xe8 profil\n1.0 0.0\n0.5 0.05\n0.0 0.0\n")
    assert len(foil.readpointsonfile(str(f))) == 3
