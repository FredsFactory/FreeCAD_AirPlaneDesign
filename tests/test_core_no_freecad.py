"""``airplanedesign.core`` must stay importable without FreeCAD."""
import subprocess
import sys

import pytest

from airplanedesign.core import airfoil_dat, naca


def test_core_imports_without_freecad():
    import os
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    code = (
        "import sys\n"
        "sys.path.insert(0, %r)\n" % root +
        "class Block:\n"
        "    def find_spec(self, name, path=None, target=None):\n"
        "        if name.split('.')[0] in ('FreeCAD','FreeCADGui','Part'):\n"
        "            raise ImportError('blocked ' + name)\n"
        "sys.meta_path.insert(0, Block())\n"
        # a FreeCAD installed beside this Python (conda, as in CI) ships a ``freecad`` package that imports FreeCAD and comes
        # before the ``freecad`` folder of the workbench: stand in for it, so that only the imports of core are tested
        "import types\n"
        "freecad = types.ModuleType('freecad')\n"
        "freecad.__path__ = [%r]\n" % os.path.join(root, "freecad") +
        "sys.modules['freecad'] = freecad\n"
        "import airplanedesign.core.naca, airplanedesign.core.airfoil_dat\n"
        "assert 'FreeCAD' not in sys.modules\n"
        "print(len(airplanedesign.core.naca.naca_points('2412', 20)))\n"
    )
    out = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip() == "41"


def test_naca_points_are_tuples_and_closed_profile():
    pts = naca.naca_points("2412", 50)
    assert all(len(p) == 2 for p in pts)
    assert pts[0][0] == pytest.approx(1.0) and pts[-1][0] == pytest.approx(1.0)
    assert min(p[0] for p in pts) == pytest.approx(0.0, abs=1e-12)


def test_parse_dat_lines_counts_ignored_rows():
    pts, ignored = airfoil_dat.parse_dat_lines(
        ["Lednicer", "17. 17.", "1.0 0.0", "0.5 0.05", "0.0 0.0"]
    )
    assert len(pts) == 3 and ignored == 1


def test_parse_dat_lines_too_few():
    with pytest.raises(ValueError):
        airfoil_dat.parse_dat_lines(["t", "1.0 0.0"])
