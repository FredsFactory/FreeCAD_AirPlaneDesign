"""Public name of the workbench for scripts (``from airplanedesign import automation``) and for the documents saved
before the package moved to ``freecad/AirPlaneDesign``. The code is there: do not add any here."""
from freecad.AirPlaneDesign import _alias

__path__ = _alias.install(__name__)
