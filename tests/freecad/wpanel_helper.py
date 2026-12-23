"""Shared helpers for the headless WingPanel (wpanel) gates.

Run with ``freecadcmd``; the scripts that import this live next to it, so
``sys.path`` gets this directory first. Builds wings the new way only:
``createWingSkeleton`` + ``buildSegmentPanel`` (single sketches, one segment
per panel), never the old monolith.
"""
import math
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import FreeCAD
import FreeCADGui

if not hasattr(FreeCADGui, "addLanguagePath"):  # console session
    FreeCADGui.addLanguagePath = lambda *a, **k: None

import airplanedesign.modules.airPlaneWing.wingCommand as WC
import airplanedesign.modules.airPlaneWing.wpanelCommand as PC
import airplanedesign.modules.airPlaneWing.wpanelObject as PO
import airplanedesign.modules.airPlaneWing.wingObject as WO

# no view objects in a console session
PO.ViewProviderWingRib = lambda vobj: None
WC.ViewProviderWingRib = lambda vobj: None
PC.ViewProviderPanel = lambda vobj: None

failures = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + (" — %s" % (detail,) if detail and not ok else ""), flush=True)
    if not ok:
        failures.append(name)


def finish():
    print("ALL OK" if not failures else "FAILED: %s" % failures, flush=True)
    sys.exit(0 if not failures else 1)


def new_wing(profile="2412", items=5, stations=None):
    """A wing with one panel (segment 0), recomputed. Returns (doc, wing, panel)."""
    doc = FreeCAD.newDocument("wp%d" % len(FreeCAD.listDocuments()))
    wing = doc.addObject("Part::FeaturePython", "Wing")
    WO.Wing(wing, [])
    WC.createWingSkeleton(doc, wing, stations=stations, profile=profile)
    panel = PC.buildSegmentPanel(wing, 0, items=items)
    doc.recompute()
    return doc, wing, panel


def invalid(doc):
    return [o.Name for o in doc.Objects if "Invalid" in o.State]


def twist_of(rib):
    """Twist of a rib about its own normal, degrees (0 = the rib as the path orients it)."""
    rot = rib.Placement.Rotation
    normal = rot.multVec(FreeCAD.Vector(0, 1, 0))
    ref = FreeCAD.Rotation(FreeCAD.Vector(0, 1, 0), normal).multVec(FreeCAD.Vector(1, 0, 0))
    x = rot.multVec(FreeCAD.Vector(1, 0, 0))
    return math.degrees(math.atan2(normal.dot(ref.cross(x)), ref.dot(x)))


def save_reload(doc):
    path = os.path.join(tempfile.mkdtemp(), "wpanel.FCStd")
    doc.saveAs(path)
    FreeCAD.closeDocument(doc.Name)
    reloaded = FreeCAD.openDocument(path)
    reloaded.recompute()
    return reloaded


def close(doc):
    if doc is not None and doc.Name in FreeCAD.listDocuments():
        FreeCAD.closeDocument(doc.Name)