"""Run with ``freecadcmd`` (separate process). Roadmap step 7.2: documents of older releases.

* every example document: open -> recompute -> save -> reopen -> recompute gives no invalid
  object, every Python object keeps its proxy and the volumes are identical;
* ``Plane``, ``WingSPanel`` and ``WPanel``: a document saved *without* one of their properties
  (what an older release wrote) gets it back on load, and loads without error.

Prints ``ALL OK``."""
import collections
import glob
import os
import sys
import tempfile
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

import FreeCAD

from airplanedesign.modules.airPlanePlane.planeObject import PROPERTIES as PLANE_PROPERTIES, Plane
from airplanedesign.modules.airPlaneRib.ribObject import WingRib
from airplanedesign.modules.airPlaneWing.swpanelObject import PROPERTIES as SWPANEL_PROPERTIES, WingSPanel
from airplanedesign.modules.airPlaneWing.wpgroupObject import PROPERTIES as WPANEL_PROPERTIES

failures = []
PROFILE = os.path.join(ROOT, "freecad", "AirPlaneDesign", "wingribprofil", "naca", "naca2412.dat")


def check(name, ok, detail: object = ""):
    print(("PASS " if ok else "FAIL ") + name + (" — %s" % (detail,) if detail and not ok else ""), flush=True)
    if not ok:
        failures.append(name)


def volumes(doc):
    out = {}
    for obj in doc.Objects:
        shape = getattr(obj, "Shape", None)
        if shape is not None and not shape.isNull() and shape.Solids:
            out[obj.Name] = round(shape.Volume, 3)
    return out


def invalid(doc):
    return [o.Name for o in doc.Objects if "Invalid" in o.State]


def proxyless(doc):
    return [o.Name for o in doc.Objects if "Python" in o.TypeId and (getattr(o, "Proxy", None) is None or isinstance(o.Proxy, str))]


def save_reload(doc):
    path = os.path.join(tempfile.mkdtemp(), "doc.FCStd")
    doc.saveAs(path)
    FreeCAD.closeDocument(doc.Name)
    reloaded = FreeCAD.openDocument(path)
    reloaded.recompute()
    return reloaded


def example_round_trips():
    paths = sorted(glob.glob(os.path.join(ROOT, "examples", "*.FCStd")) + glob.glob(os.path.join(ROOT, "docs", "exemples", "*.FCStd")))
    check("there are example documents to round-trip", len(paths) >= 10, len(paths))
    classes = collections.Counter()
    for path in paths:
        name = os.path.basename(path)
        doc = FreeCAD.openDocument(path)
        doc.recompute()
        before = volumes(doc)
        bad_before, no_proxy = invalid(doc), proxyless(doc)
        classes.update(type(o.Proxy).__name__ for o in doc.Objects if "Python" in o.TypeId and not isinstance(getattr(o, "Proxy", None), str))
        again = save_reload(doc)
        after = volumes(again)
        same = set(before) == set(after) and all(abs(before[k] - after[k]) <= 1e-6 * max(1.0, abs(before[k])) for k in before)
        check("%s: no invalid object, every proxy restored, identical volumes after save / reload" % name,
              not bad_before and not invalid(again) and not no_proxy and not proxyless(again) and same,
              {"invalid": bad_before, "invalid again": invalid(again), "no proxy": no_proxy, "volumes equal": same})
        FreeCAD.closeDocument(again.Name)
    check("the examples cover the Plane and the old WPanel", classes["Plane"] > 0 and classes["WPanel"] > 0, dict(classes))


def lacking(builder, name, props, label):
    """For each property: build, remove it, save, reload, check it came back and nothing broke."""
    for prop in props:
        doc = FreeCAD.newDocument("restore")
        builder(doc)
        doc.recompute()
        doc.getObject(name).removeProperty(prop)
        again = save_reload(doc)
        restored = again.getObject(name)
        ok = prop in restored.PropertiesList and not invalid(again)
        check("%s saved without %s: the property is back and the document loads and recomputes" % (label, prop), ok,
              (prop in restored.PropertiesList, invalid(again)))
        FreeCAD.closeDocument(again.Name)


def build_plane(doc):
    obj = doc.addObject("App::DocumentObjectGroupPython", "Plane")
    Plane(obj)
    return obj


def build_swpanel(doc):
    ribs = []
    for label, y in (("R", 0), ("T", 500)):
        rib = doc.addObject("Part::FeaturePython", label)
        WingRib(rib, PROFILE, False, 0, 200 if label == "R" else 100, 0, 0, 0, 0, 0, 0)
        rib.Placement.Base = FreeCAD.Vector(0, y, 0)
        ribs.append(rib)
    obj = doc.addObject("Part::FeaturePython", "SW")
    WingSPanel(obj, ribs[0], ribs[1])
    return obj


def run():
    example_round_trips()

    doc = FreeCAD.newDocument("sw")
    panel = build_swpanel(doc)
    doc.recompute()
    check("a WingSPanel builds without the interface (it used to need a view to hide the ribs)",
          not invalid(doc) and panel.Shape.Volume != 0, (invalid(doc), panel.State))
    FreeCAD.closeDocument(doc.Name)

    lacking(build_plane, "Plane", [spec[1] for spec in PLANE_PROPERTIES], "Plane")
    lacking(build_swpanel, "SW", [spec[1] for spec in SWPANEL_PROPERTIES], "WingSPanel")

    # WPanel: only the old example documents have one
    example = os.path.join(ROOT, "examples", "Wing-example.FCStd")
    for prop in [spec[1] for spec in WPANEL_PROPERTIES]:
        doc = FreeCAD.openDocument(example)
        wpanel = next(o for o in doc.Objects if type(getattr(o, "Proxy", None)).__name__ == "WPanel")
        name = wpanel.Name
        wpanel.removeProperty(prop)
        again = save_reload(doc)
        restored = again.getObject(name)
        check("an old WPanel saved without %s: the property is back and the document loads" % prop,
              prop in restored.PropertiesList and not invalid(again), (prop in restored.PropertiesList, invalid(again)))
        FreeCAD.closeDocument(again.Name)


try:
    run()
except Exception:
    traceback.print_exc()
    print("FAILED: exception", flush=True)
    sys.exit(1)

if failures:
    print("FAILED:", failures, flush=True)
    sys.exit(1)
print("ALL OK", flush=True)
