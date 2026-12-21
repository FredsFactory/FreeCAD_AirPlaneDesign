"""The test net itself (roadmap step 7.0): a missing FreeCAD must not pass silently, and a
script that exits 0 without its marker must not pass either."""
import subprocess

import pytest

from freecad_runner import (
    FREECADCMD,
    assert_passes,
    freecad_available,
    freecad_required,
    needs_freecad,
    run_script,
    verdict,
)


def _result(code=0, out="", err=""):
    return subprocess.CompletedProcess(["freecadcmd"], code, out, err)


def test_freecad_is_installed_when_the_environment_requires_it():
    """Fails in the CI job (REQUIRE_FREECAD=1) when FreeCAD could not be installed,
    instead of letting every FreeCAD test skip and the job turn green."""
    if not freecad_required():
        pytest.skip("REQUIRE_FREECAD is not set")
    assert freecad_available(), "REQUIRE_FREECAD=1 but freecadcmd was not found at %s" % FREECADCMD


def test_a_clean_run_with_the_marker_passes():
    assert verdict(_result(0, "PASS a\nPASS b\nALL OK\n")) is None


def test_exit_code_zero_without_the_marker_fails():
    """freecadcmd returns 0 after an uncaught exception: the marker is what counts."""
    assert "marker" in verdict(_result(0, "Traceback...\n"))


def test_a_failed_check_fails_even_with_exit_code_zero_and_the_marker():
    problem = verdict(_result(0, "FAIL the chord — 3 != 4\nALL OK\n"))
    assert problem and "the chord" in problem


def test_a_non_zero_exit_code_fails():
    assert "exit code 2" in verdict(_result(2, "ALL OK\n"))


def test_a_custom_marker_is_honoured():
    assert verdict(_result(0, "REMOVED OK\n"), "REMOVED OK") is None
    assert verdict(_result(0, "ALL OK\n"), "REMOVED OK") is not None


@needs_freecad
def test_a_script_that_raises_in_freecadcmd_is_caught_by_the_verdict(tmp_path):
    """The real case behind the rule: an uncaught exception, exit code 0, no marker."""
    script = tmp_path / "boom.py"
    script.write_text("raise RuntimeError('deliberately broken')\n")
    result = run_script(script, timeout=120)
    assert verdict(result) is not None


@needs_freecad
def test_a_script_that_prints_the_marker_passes_in_freecadcmd(tmp_path):
    script = tmp_path / "fine.py"
    script.write_text("import FreeCAD\nprint('PASS import')\nprint('ALL OK')\n")
    assert_passes(run_script(script, timeout=120))
