"""Tests that need a real FreeCAD but no GUI: run in a separate ``freecadcmd``
process (a crash must not take pytest down). Skipped when FreeCAD is absent."""
import os
import shutil
import subprocess

import pytest

FREECADCMD = shutil.which("freecadcmd") or (
    "/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd"
)
SCRIPT = os.path.join(os.path.dirname(__file__), "freecad", "headless_panel_delete.py")

needs_freecad = pytest.mark.skipif(
    not os.path.exists(FREECADCMD), reason="freecadcmd not found"
)


def _run(**env):
    return subprocess.run(
        [FREECADCMD, SCRIPT],
        capture_output=True,
        text=True,
        timeout=180,
        env={**os.environ, **env},
    )


@needs_freecad
def test_removing_a_wing_panel_does_not_crash_freecad():
    result = _run()
    assert result.returncode == 0, result.stdout[-800:] + result.stderr[-800:]
    assert "REMOVED OK" in result.stdout


@needs_freecad
def test_the_crash_without_prepare_delete_is_still_a_freecad_bug():
    """Documents why ``prepareDelete`` exists: if this starts passing without
    the workaround (a FreeCAD fix), the workaround can be dropped."""
    result = _run(SKIP_PREPARE="1")
    assert result.returncode != 0 and "REMOVED OK" not in result.stdout
