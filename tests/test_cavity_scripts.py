"""The cavity gate scripts ``tests/testCavity*.py`` and the nacelle suite, run in ``freecadcmd``.

Roadmap step 7.1. The four cavity scripts are stand-alone gate reports (they print
``N/N gates pass`` and exit 1 when a gate fails); they were never run by pytest, which is how
a stale gate went unnoticed. A run passes only when the exit code is 0, **every** gate passed
and no line starts with ``FAIL``."""
import re
from pathlib import Path

import pytest

from freecad_runner import assert_passes, needs_freecad, run_script

TESTS = Path(__file__).resolve().parent


def _gates_marker(result):
    """``"N/N gates pass"`` when all the gates passed, else a marker that cannot match."""
    match = re.search(r"(\d+)/(\d+) gates pass", result.stdout or "")
    if match and match.group(1) == match.group(2) and int(match.group(1)) > 0:
        return match.group(0)
    return "ALL GATES PASS (not printed: some gate failed or the script crashed)"


@needs_freecad
@pytest.mark.parametrize("script", ["testCavityDoc.py", "testCavityVoid.py", "testCavitySchedule.py", "testCavityWizard.py"])
def test_cavity_gates_all_pass(script):
    result = run_script(TESTS / script, timeout=600)
    assert_passes(result, _gates_marker(result))


def test_gates_marker_needs_every_gate():
    class Result:
        def __init__(self, text):
            self.stdout = text

    assert _gates_marker(Result("11/11 gates pass")) == "11/11 gates pass"
    assert "not printed" in _gates_marker(Result("10/11 gates pass"))
    assert "not printed" in _gates_marker(Result("0/0 gates pass"))
    assert "not printed" in _gates_marker(Result("Traceback"))


@needs_freecad
def test_the_nacelle_builds_edits_saves_and_its_dialog_applies():
    """tests/freecad/headless_nacelle.py: valid solids for the four types (FreeCAD 26.3 made
    three of them invalid through Part::Revolution), the dialog and the command."""
    assert_passes(run_script(TESTS / "freecad" / "headless_nacelle.py", timeout=600))
