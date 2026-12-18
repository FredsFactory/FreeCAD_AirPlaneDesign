"""pytest setup: run the pure-math tests outside FreeCAD.

If the real ``FreeCAD`` module is not importable, minimal fakes are installed
so that modules such as ``airPlaneAirFoilNaca`` and ``airPlaneAirFoil`` can be
imported. Inside FreeCAD (``FreeCAD.Vector`` real) nothing is faked.
"""
import os
import sys
import types
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


class _Vector:
    def __init__(self, x=0.0, y=0.0, z=0.0):
        self.x, self.y, self.z = float(x), float(y), float(z)

    def __eq__(self, other):
        return (self.x, self.y, self.z) == (other.x, other.y, other.z)

    def __hash__(self):
        return hash((self.x, self.y, self.z))

    @property
    def Length(self):
        return (self.x**2 + self.y**2 + self.z**2) ** 0.5

    def __repr__(self):
        return "Vector(%g, %g, %g)" % (self.x, self.y, self.z)


def _install_fakes():
    try:
        import FreeCAD  # noqa: F401

        return
    except ImportError:
        pass
    fc = mock.MagicMock(name="FreeCAD")
    fc.Vector = _Vector
    fc.Base = mock.MagicMock()
    for name in ("FreeCAD", "FreeCADGui", "Part", "Draft", "Mesh", "Sketcher"):
        mod = fc if name == "FreeCAD" else mock.MagicMock(name=name)
        sys.modules[name] = mod
    sys.modules["FreeCAD.Base"] = fc.Base


_install_fakes()
