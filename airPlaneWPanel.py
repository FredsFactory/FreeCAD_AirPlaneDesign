"""Compatibility shim — do not add code here.

Saved .FCStd documents store this bare module name for their Proxy classes.
The maintained code lives in freecad.AirPlaneDesign.modules.airPlaneWing.airPlaneWPanel; this file only re-exports it so old
documents keep loading (see docs/IMPROVEMENT_PLAN.md, phase 0/4/7).
"""
from freecad.AirPlaneDesign.modules.airPlaneWing.airPlaneWPanel import *  # noqa: F401,F403
