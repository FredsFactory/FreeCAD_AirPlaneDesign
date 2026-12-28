"""Run with ``freecadcmd`` (separate process). Roadmap step 7.1: the nacelle.

* every nacelle type builds a valid solid of the right size (FreeCAD 26.3 returned an
  invalid solid of volume 0 for Lyon, Hoerner and Duhamel through ``Part::Revolution``);
* editing a property recomputes, the polygon variant builds, the angle is honoured;
* save / reload keeps the object, and a document saved before the ``revolve`` property
  existed still opens;
* the dialog shows the type of the nacelle (it always showed Lyon) and *OK* applies the
  fields (it applied nothing); cancelling the command creates nothing and does not quit.

Uses an offscreen Qt. Prints ``ALL OK``."""
import math
import os
import sys
import tempfile
import traceback
import types

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

import FreeCAD
import FreeCADGui

if not hasattr(FreeCADGui, "addLanguagePath"):
    FreeCADGui.addLanguagePath = lambda *a, **k: None

from PySide import QtUiTools, QtWidgets

app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
import locale

locale.setlocale(locale.LC_NUMERIC, "C")  # a QApplication applies the machine's decimal comma

from airplanedesign.modules.airPlaneNacelle import nacelleCommand, nacelleTaskPanel
from airplanedesign.modules.airPlaneNacelle.nacelleObject import Nacelle

failures = []
LENGTH, DIAMETER = 800.0, 150.0
ELLIPSOID = math.pi / 6.0 * LENGTH * DIAMETER**2  # volume of the ellipsoid of the same envelope
TYPES = (("Lyon", 0.0), ("EllipseCos", 0.4), ("Duhamel", 0.0), ("NACA", 0.0))


def check(name, ok, detail: object = ""):
    print(("PASS " if ok else "FAIL ") + name + (" — %s" % (detail,) if detail and not ok else ""), flush=True)
    if not ok:
        failures.append(name)


def make(doc, nacelle_type, x_max=0.0, **kw):
    obj = doc.addObject("Part::FeaturePython", "Nacelle")
    Nacelle(obj, kw.get("length", LENGTH), kw.get("diameter", DIAMETER), nacelle_type, x_max,
            kw.get("points", 40), kw.get("spline", True), kw.get("revolve", True), kw.get("angle", 360.0))
    return obj


def solid_ok(obj):
    shape = obj.Shape
    return (not shape.isNull()) and shape.ShapeType == "Solid" and shape.isValid() and shape.Volume > 0


def run():
    doc = FreeCAD.newDocument("nacelle_check")

    # ---- every type builds a valid solid of the right size
    built = {}
    for nacelle_type, x_max in TYPES:
        obj = make(doc, nacelle_type, x_max)
        doc.recompute()
        built[nacelle_type] = obj
        box, volume = obj.Shape.BoundBox, obj.Shape.Volume
        check("%s: a valid solid, not the empty one FreeCAD 26.3 gave through Part::Revolution" % nacelle_type,
              solid_ok(obj), (obj.Shape.ShapeType, obj.Shape.isValid(), volume))
        check("%s: length %s and diameter %s" % (nacelle_type, LENGTH, DIAMETER),
              abs(box.XLength - LENGTH) < 1.0 and abs(box.YLength - DIAMETER) < 3.0 and abs(box.ZLength - DIAMETER) < 3.0,
              (box.XLength, box.YLength, box.ZLength))
        check("%s: volume within 25 %% below the ellipsoid of the same envelope" % nacelle_type,
              0.75 * ELLIPSOID < volume < 1.02 * ELLIPSOID, (volume, ELLIPSOID))
        check("%s: nothing invalid or touched" % nacelle_type, obj.State == ["Up-to-date"], obj.State)

    # ---- editing recomputes
    lyon = built["Lyon"]
    before = lyon.Shape.Volume
    lyon.nacelleDiameter = 200.0
    doc.recompute()
    ratio = lyon.Shape.Volume / before
    check("editing the diameter 150 -> 200 recomputes (volume x %.2f, expected x 1.78)" % ratio,
          solid_ok(lyon) and abs(ratio - (200.0 / 150.0) ** 2) < 0.02 * (200.0 / 150.0) ** 2, ratio)
    lyon.nacelleDiameter = DIAMETER
    lyon.nacelleAngle = 180.0
    doc.recompute()
    check("a revolution of 180 degrees gives half of the volume",
          solid_ok(lyon) and abs(lyon.Shape.Volume / before - 0.5) < 0.01, lyon.Shape.Volume / before)
    lyon.nacelleAngle = 360.0

    poly = make(doc, "Lyon", spline=False, points=60)
    doc.recompute()
    check("the polygon variant (no spline) builds a valid solid", solid_ok(poly), poly.Shape.ShapeType)

    # ---- older layout: the object is only the profile (a Part::Revolution revolves it)
    old = make(doc, "NACA", revolve=False)
    doc.recompute()
    check("the older layout still gives the profile face", old.Shape.ShapeType == "Face", old.Shape.ShapeType)

    # ---- save / reload, also a document saved before the new properties existed
    legacy = make(doc, "Lyon", revolve=False)
    legacy.removeProperty("revolve")
    legacy.removeProperty("nacelleAngle")
    doc.recompute()
    path = os.path.join(tempfile.mkdtemp(), "nacelles.FCStd")
    names = {k: v.Name for k, v in built.items()}
    legacy_name = legacy.Name
    doc.saveAs(path)
    FreeCAD.closeDocument(doc.Name)
    reloaded = FreeCAD.openDocument(path)
    reloaded.recompute()
    again = reloaded.getObject(names["Lyon"])
    check("reload: the proxy is back and the solid is valid again",
          type(again.Proxy).__name__ == "Nacelle" and solid_ok(again), type(again.Proxy).__name__)
    check("reload: the four types are valid solids", all(solid_ok(reloaded.getObject(n)) for n in names.values()))
    old_again = reloaded.getObject(legacy_name)
    check("reload of a nacelle saved before `revolve` existed: the property is added (False) and the profile kept",
          old_again.revolve is False and old_again.nacelleAngle == 360.0 and old_again.Shape.ShapeType == "Face",
          (old_again.PropertiesList, old_again.Shape.ShapeType))
    FreeCAD.closeDocument(reloaded.Name)

    # ---- the dialog
    ui = types.SimpleNamespace(loadUi=lambda f: QtUiTools.QUiLoader().load(f))
    stub_gui = types.SimpleNamespace(PySideUic=ui, ActiveDocument=types.SimpleNamespace(resetEdit=lambda: None))
    real_gui = nacelleTaskPanel.FreeCADGui
    nacelleTaskPanel.FreeCADGui = stub_gui
    try:
        doc = FreeCAD.newDocument("nacelle_dialog")
        radios = {"Lyon": "rbLyon", "EllipseCos": "rbHoerner", "Duhamel": "rbDuhamel", "NACA": "rbNACA"}
        first = None
        for nacelle_type, x_max in TYPES:
            obj = make(doc, nacelle_type, x_max)
            first = first or obj
            doc.recompute()
            panel = nacelleTaskPanel.NacelleTaskPanel(types.SimpleNamespace(Object=obj))
            shown = [name for name in radios.values() if getattr(panel.form, name).isChecked()]
            check("the dialog shows the type %s (it showed Lyon for all of them)" % nacelle_type,
                  shown == [radios[nacelle_type]], shown)
            check("the dialog shows the length and diameter of the %s nacelle" % nacelle_type,
                  abs(panel.form.sbLength.value() - LENGTH) < 1e-6 and abs(panel.form.sbDiameter.value() - DIAMETER) < 1e-6)

        target = first
        panel = nacelleTaskPanel.NacelleTaskPanel(types.SimpleNamespace(Object=target))
        panel.form.sbLength.setValue(1000.0)
        panel.form.sbDiameter.setValue(200.0)
        panel.form.rbDuhamel.setChecked(True)
        panel.form.sbNbPoints.setValue(30)
        panel.form.cbSpline.setChecked(False)
        check("OK returns True", panel.accept() is True)
        check("OK applied the dialog (length, diameter, type, points, polygon)",
              abs(float(target.nacelleLength) - 1000.0) < 1e-6 and abs(float(target.nacelleDiameter) - 200.0) < 1e-6
              and target.nacelleType == "Duhamel" and target.nbPoints == 30 and target.useSpline is False,
              (float(target.nacelleLength), float(target.nacelleDiameter), target.nacelleType, target.nbPoints, target.useSpline))
        check("OK recomputed a valid solid of the new size",
              solid_ok(target) and abs(target.Shape.BoundBox.XLength - 1000.0) < 1.0, target.Shape.BoundBox.XLength)
        FreeCAD.closeDocument(doc.Name)
    finally:
        nacelleTaskPanel.FreeCADGui = real_gui

    # ---- the command
    doc = FreeCAD.newDocument("nacelle_command")
    value = lambda v: types.SimpleNamespace(value=lambda: v)
    checked = lambda flag: types.SimpleNamespace(isChecked=lambda: flag)
    form = types.SimpleNamespace(
        exec_=lambda: 0,
        rbLyon=checked(True), rbHoerner=checked(False), rbDuhamel=checked(False), rbNACA=checked(False),
        sbXMaxRel=value(0.4), sbLength=value(700.0), sbDiameter=value(120.0), sbNbPoints=value(40),
        sbAngle=value(360.0), cbSpline=checked(True),
    )
    real_tools = nacelleCommand.QtUiTools
    nacelleCommand.QtUiTools = types.SimpleNamespace(QUiLoader=lambda: types.SimpleNamespace(load=lambda f: form))
    try:
        command = nacelleCommand.CommandNacelle()
        quit_called = False
        try:
            command.Activated()
        except SystemExit:
            quit_called = True
        check("cancelling the dialog creates nothing and does not quit FreeCAD",
              not quit_called and not doc.Objects, [o.Name for o in doc.Objects])
        form.exec_ = lambda: 1
        command.Activated()
        check("OK creates ONE nacelle object, a valid solid (no Part::Revolution any more)",
              len(doc.Objects) == 1 and solid_ok(doc.Objects[0]), [o.TypeId for o in doc.Objects])
    finally:
        nacelleCommand.QtUiTools = real_tools
        FreeCAD.closeDocument(doc.Name)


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
