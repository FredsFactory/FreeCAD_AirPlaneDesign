"""Profile analysis (roadmap 8.5.2, 8.5.3): the polar of a profile, computed by FlexFoil in a process of its own.

The engine is replaced here by a small fake ``flexfoil`` package: what is tested is the request, the process and the
answer, not the aerodynamics (``tests/freecad/headless_analysis.py`` runs the real engine when it is installed)."""
import json
import pathlib
import textwrap

import pytest

from airplanedesign import automation as A
from airplanedesign.analysis import analyzer as N

A_DAT = pathlib.Path(__file__).resolve().parents[1] / "freecad" / "AirPlaneDesign" / "wingribprofil" / "naca" / "naca2412.dat"

FAKE = '''
    import time

    class _Point:
        def __init__(self, alpha, converged, cl):
            self.alpha, self.converged = alpha, converged
            self.cl, self.cd, self.cm = cl, 0.01 + alpha * alpha * 1e-4, -0.05
            self.x_tr_upper, self.x_tr_lower = 0.3, 0.9

    class _Foil:
        def polar(self, alpha, Re, mach, ncrit, store):
            print("noise printed by the engine")
            assert store is False
            if Re == 666:
                raise RuntimeError("engine blew up")
            if Re == 777:
                time.sleep(30)
            points = [_Point(a, a != 2.0, float("nan") if a == 2.0 else 0.1 * a) for a in alpha]
            return type("Polar", (), {"results": points})()

    def from_coordinates(x, y):
        return _Foil()
'''


@pytest.fixture
def engine(tmp_path, monkeypatch):
    package = tmp_path / "flexfoil"
    package.mkdir()
    (package / "__init__.py").write_text(textwrap.dedent(FAKE))
    monkeypatch.setenv(N.ENGINE_ENV, str(tmp_path))
    return tmp_path


def test_polar_of_a_naca_profile(engine):
    answer = A.analyze_profile("NACA 2412", 500000, 0.0, 4.0, 1.0)
    json.dumps(answer, allow_nan=False)
    assert answer["ok"], answer
    assert answer["profile"] == "NACA 2412" and answer["reynolds"] == 500000.0
    assert [p["alpha"] for p in answer["points"]] == [0.0, 1.0, 3.0, 4.0]
    assert answer["failed"] == [2.0]  # a point that did not converge gives no value at all
    assert answer["cl_max"] == pytest.approx(0.4) and answer["cd_min"] == pytest.approx(0.01)
    assert set(answer["points"][0]) == {"alpha", "cl", "cd", "cm", "x_tr_upper", "x_tr_lower"}


def test_a_dat_file_is_analysed(engine):
    answer = A.analyze_profile(str(A_DAT), 200000, 0.0, 1.0, 1.0)
    assert answer["ok"] and answer["profile"] == "naca2412", answer


def test_without_the_engine_the_request_is_refused_with_where_to_put_it(tmp_path, monkeypatch):
    monkeypatch.setenv(N.ENGINE_ENV, str(tmp_path / "nowhere"))
    answer = A.analyze_profile("2412", 500000)
    assert not answer["ok"] and "FlexFoil" in answer["error"] and "nowhere" in answer["error"]


@pytest.mark.parametrize("arguments, word", [
    (("2412", 0), "Reynolds"),
    (("2412", 5e5, 4.0, 0.0), "alpha"),
    (("2412", 5e5, 0.0, 4.0, 0.0), "step"),
    (("2412", 5e5, -90.0, 90.0, 0.1), "points"),
    (("2412", 5e5, 0.0, 1.0, 1.0, 1.5), "Mach"),
    (("2400", 5e5), "thickness"),
    (("no such profile", 5e5), "profile"),
])
def test_a_wrong_request_is_refused(engine, arguments, word):
    answer = A.analyze_profile(*arguments)
    assert not answer["ok"] and word in answer["error"], answer


def test_an_engine_error_is_reported(engine):
    answer = A.analyze_profile("2412", 666)
    assert not answer["ok"] and "engine blew up" in answer["error"]


def test_an_engine_that_does_not_answer_is_stopped(engine):
    analyzer = N.FlexFoilAnalyzer(timeout=1)
    with pytest.raises(N.AnalysisError, match="more than 1 s"):
        analyzer.polar([(1.0, 0.0), (0.5, 0.1), (0.0, 0.0), (0.5, -0.1), (1.0, 0.0)], 777, [0.0])


def test_the_alphas_include_both_ends():
    assert N.sweep(-1.0, 1.0, 0.5) == [-1.0, -0.5, 0.0, 0.5, 1.0]
    assert N.sweep(0.0, 0.0, 1.0) == [0.0]
    assert N.sweep(0.0, 1.0, 0.4) == [0.0, 0.4, 0.8]


SQUARE = [(1.0, 0.0), (0.5, 0.1), (0.0, 0.0), (0.5, -0.1), (1.0, 0.0)]


def test_the_solver_reports_its_progress_by_packets(engine):
    """What the dialog follows: one line per packet of angles, with the results of that packet, then the whole answer."""
    import subprocess

    job = N.job(SQUARE, 5e5, N.sweep(0.0, 5.0, 1.0), chunk=4)
    run = subprocess.run(job.argv, input=job.request, env=job.env, capture_output=True, text=True, timeout=30)
    lines = [N.read_line(line) for line in run.stdout.splitlines()]
    lines = [line for line in lines if line is not None]  # the engine may print anything else
    assert [(line["progress"], line["total"]) for line in lines[:-1]] == [(4, 6), (6, 6)]
    assert [p["alpha"] for p in lines[0]["points"]] == [0.0, 1.0, 3.0] and lines[0]["failed"] == [2.0]
    result = N.result(lines[-1], run.returncode, run.stderr)
    assert [p["alpha"] for p in result["points"]] == [0.0, 1.0, 3.0, 4.0, 5.0] and result["failed"] == [2.0]


def test_a_line_that_is_not_of_the_solver_is_ignored():
    for text in ("", "noise", "[1, 2]", "{not json", '{"something": 1}'):
        assert N.read_line(text) is None


def test_a_solver_that_ends_without_an_answer_is_an_error():
    with pytest.raises(N.AnalysisError, match="boom"):
        N.result(None, 1, "trace\nboom")


def test_the_reynolds_number_of_a_chord_at_a_speed():
    assert N.reynolds_number(200.0, 12.0) == pytest.approx(164384, rel=1e-3)
