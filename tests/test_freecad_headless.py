"""Tests that need a real FreeCAD but no GUI: run in a separate ``freecadcmd``
process (a crash must not take pytest down). Skipped when FreeCAD is absent."""
import os
import shutil
import subprocess
from pathlib import Path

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


@needs_freecad
def test_removing_wing_panels_from_the_tip_takes_their_segment_out():
    """tests/freecad/headless_panel_segments.py: tip panel removal (segment and
    own ribs go), refusal for a middle panel, only panel, rebuilding after."""
    script = os.path.join(os.path.dirname(__file__), "freecad", "headless_panel_segments.py")
    result = subprocess.run(
        [FREECADCMD, script], capture_output=True, text=True, timeout=300
    )
    assert result.returncode == 0, result.stdout[-1200:] + result.stderr[-800:]
    assert "ALL OK" in result.stdout, "\n".join(
        line for line in result.stdout.splitlines() if line.startswith("FAIL")
    )


@needs_freecad
def test_inserting_a_panel_by_cutting_one_in_two():
    """tests/freecad/headless_panel_split.py: cut the middle / first / last panel,
    a panel with its own root rib, then remove a tip panel; refusal near an end."""
    script = os.path.join(os.path.dirname(__file__), "freecad", "headless_panel_split.py")
    result = subprocess.run(
        [FREECADCMD, script], capture_output=True, text=True, timeout=300
    )
    assert result.returncode == 0, result.stdout[-1200:] + result.stderr[-800:]
    assert "ALL OK" in result.stdout, "\n".join(
        line for line in result.stdout.splitlines() if line.startswith("FAIL")
    )


@needs_freecad
def test_a_deleted_or_mis_cut_wing_sketch_is_found_and_rebuilt():
    """tests/freecad/headless_wing_repair.py: deleting the path, the leading edge or
    the trailing edge does not crash FreeCAD and ``wingRepair`` rebuilds it from the
    ribs; a path cut in another number of segments than the wing has panels too."""
    script = os.path.join(os.path.dirname(__file__), "freecad", "headless_wing_repair.py")
    result = subprocess.run([FREECADCMD, script], capture_output=True, text=True, timeout=300)
    assert result.returncode == 0, result.stdout[-1200:] + result.stderr[-800:]
    assert "ALL OK" in result.stdout, "\n".join(
        line for line in result.stdout.splitlines() if line.startswith("FAIL")
    )


@needs_freecad
def test_the_wizard_builder_builds_trapezoidal_and_elliptic_wings():
    """tests/freecad/headless_wizard_build.py: rows -> wing (stations, twist,
    intermediate ribs, cavity, save / reload), wrong rows refused without creating
    anything, elliptic wings against the analytic chords and area."""
    script = os.path.join(os.path.dirname(__file__), "freecad", "headless_wizard_build.py")
    result = subprocess.run([FREECADCMD, script], capture_output=True, text=True, timeout=600)
    assert result.returncode == 0, result.stdout[-1200:] + result.stderr[-800:]
    assert "ALL OK" in result.stdout, "\n".join(
        line for line in result.stdout.splitlines() if line.startswith("FAIL")
    )


@needs_freecad
def test_structure_elements_cut_the_ribs():
    """tests/freecad/headless_structure.py (phase 13.2): ``WingRib.Cutouts`` and the
    section protocol, on a loose rib, a wing, a dihedral wing, save / reload."""
    script = os.path.join(os.path.dirname(__file__), "freecad", "headless_structure.py")
    result = subprocess.run([FREECADCMD, script], capture_output=True, text=True, timeout=600)
    assert result.returncode == 0, result.stdout[-1200:] + result.stderr[-800:]
    assert "ALL OK" in result.stdout, "\n".join(
        line for line in result.stdout.splitlines() if line.startswith("FAIL")
    )


@needs_freecad
def test_the_wing_editor_never_fails_silently_on_older_wings():
    """tests/freecad/headless_oldwings.py: a double click on a wing of an older release explains why the
    editor cannot open (or opens it on a converted wing); any other error is reported, not swallowed."""
    script = os.path.join(os.path.dirname(__file__), "freecad", "headless_oldwings.py")
    result = subprocess.run([FREECADCMD, script], capture_output=True, text=True, timeout=600)
    assert result.returncode == 0, result.stdout[-1200:] + result.stderr[-800:]
    assert "ALL OK" in result.stdout, "\n".join(line for line in result.stdout.splitlines() if line.startswith("FAIL"))


@needs_freecad
def test_cavity_example_exports_a_freecad_document_and_step(tmp_path):
    script = Path(__file__).resolve().parents[1] / "examples" / "cavity-void-example.py"
    result = subprocess.run(
        [FREECADCMD, str(script)],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=180,
    )
    output = result.stdout + result.stderr
    assert result.returncode == 0, output
    assert "Exception while processing file" not in output, output
    for extension in ("FCStd", "step"):
        artifact = tmp_path / f"cavity-void-example.{extension}"
        assert artifact.is_file() and artifact.stat().st_size > 0, output
