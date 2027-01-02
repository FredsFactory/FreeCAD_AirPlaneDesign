"""Roadmap step 7.3: the CurvedShapes addon is no longer a dependency.

The static checks run without FreeCAD; the build check runs in ``freecadcmd`` with the
import of the addon blocked."""
import re
from pathlib import Path

from freecad_runner import assert_passes, needs_freecad, run_script

ROOT = Path(__file__).resolve().parents[1]


def test_no_code_imports_the_addon():
    pattern = re.compile(r"^\s*(import|from)\s+CurvedShapes\b", re.MULTILINE)
    offenders = [
        str(path.relative_to(ROOT))
        for path in list((ROOT / "freecad" / "AirPlaneDesign").rglob("*.py")) + [ROOT / "freecad" / "AirPlaneDesign" / "init_gui.py"]
        if pattern.search(path.read_text(encoding="utf-8", errors="ignore"))
    ]
    assert offenders == []


def test_the_addon_is_not_declared_as_a_dependency():
    package_xml = (ROOT / "package.xml").read_text(encoding="utf-8")
    assert "<depend>CurvedShapes</depend>" not in package_xml


def test_the_skin_helpers_live_in_the_workbench():
    """makeSurfaceSolid, makeFace and getNormal were copied from the addon."""
    source = (ROOT / "freecad/AirPlaneDesign/modules/airPlaneWing/panelGeometry.py").read_text(encoding="utf-8")
    for name in ("def makeSurfaceSolid(", "def makeFace(", "def getNormal("):
        assert name in source
    assert "LGPL 2.1" in source  # the licence notice of the copied code is kept


@needs_freecad
def test_wings_are_built_with_the_addon_blocked():
    """tests/freecad/headless_no_curvedshapes.py: the wizard builder suite with
    ``import CurvedShapes`` raising ImportError."""
    assert_passes(run_script(ROOT / "tests" / "freecad" / "headless_no_curvedshapes.py", timeout=600))
