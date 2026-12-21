"""Run with ``freecadcmd`` (separate process). The wing editor on wings of older releases:
a double click must never do nothing. Uses the old example documents of ``examples/``
and an offscreen Qt. Prints ``ALL OK``."""
import os
import sys
import traceback

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

import FreeCAD
import FreeCADGui

if not hasattr(FreeCADGui, "addLanguagePath"):
    FreeCADGui.addLanguagePath = lambda *a, **k: None

from PySide import QtWidgets

app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
# Creating a QApplication applies the locale of the machine (decimal comma in French) to the C library, which
# breaks the geometry computations; FreeCAD resets the numeric locale when its own interface starts: do the same.
import locale

locale.setlocale(locale.LC_NUMERIC, "C")

import airplanedesign.modules.airPlaneRib.ribProfile as RP
import airplanedesign.modules.airPlaneStructure.spar as SP
import airplanedesign.modules.airPlaneWing.wingEditor as WE
import airplanedesign.modules.airPlaneWing.wizardBuild as WB
from airplanedesign.modules.airPlaneWing.wingConvert import convertWingToSketches

failures = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + (" — %s" % (detail,) if detail and not ok else ""), flush=True)
    if not ok:
        failures.append(name)


def wings_of(doc):
    return [o for o in doc.Objects if "WingPanels" in o.PropertiesList]


try:
    # ------------------------------------------------------------ a wing too old for the editor
    doc = FreeCAD.openDocument(os.path.join(ROOT, "examples", "Plane-example.FCStd"))
    old = wings_of(doc)[0]
    check("an old wing has an empty RootRib and panels without a rib list", getattr(old, "RootRib", None) is None and "Ribs" not in old.WingPanels[0].PropertiesList)
    check("wingRoot is None and ribsOfWing is empty for it (no exception)", RP.wingRoot(old) is None and SP.ribsOfWing(old) == [])
    said = []
    WE.openWingEditor(old, None, report=lambda title, text: said.append((title, text)))
    check("opening the editor on it explains why instead of doing nothing: names the wing and the conversion",
          len(said) == 1 and old.Label in said[0][1] and "older release" in said[0][1] and "Convert" in said[0][1], said)
    FreeCAD.closeDocument(doc.Name)

    # ------------------------------------------------------------ a wing that converts: the editor opens on it
    doc = FreeCAD.openDocument(os.path.join(ROOT, "examples", "HawkerTempest.FCStd"))
    wing = wings_of(doc)[0]
    convertWingToSketches(wing)
    doc.recompute()
    lowest = min(r.Placement.Base.y for r in SP.ribsOfWing(wing))
    check("a converted wing still has an empty RootRib; wingRoot gives its lowest rib",
          getattr(wing, "RootRib", None) is None and RP.wingRoot(wing) is not None and abs(RP.wingRoot(wing).Placement.Base.y - lowest) < 1e-9)
    editor = WE.WingEditor(wing)
    tabs = [editor.tabs.tabText(i) for i in range(editor.tabs.count())]
    check("the wing editor opens on a converted wing with its four tabs and a summary", tabs == ["Profile", "Planform", "Ribs", "Structure"] and wing.Label in editor.summary.text(), (tabs, editor.summary.text()))
    editor.tabs.setCurrentIndex(3)
    check("its structure tab opens and lists nothing yet", editor.structure is not None and editor.structure.list.count() == 0)
    editor.close()
    FreeCAD.closeDocument(doc.Name)

    # ------------------------------------------------------------ whatever else goes wrong is shown, not swallowed
    doc = FreeCAD.newDocument("boom")
    new = WB.buildWing(doc, [{"span": 300, "root_chord": 200, "tip_chord": 150, "ribs": 1}], profile="NACA 2412")
    doc.recompute()
    original = WE.WingEditor

    class Broken(original):
        def __init__(self, *a, **k):
            raise RuntimeError("synthetic failure")

    WE.WingEditor = Broken
    said = []
    try:
        WE.openWingEditor(new, None, report=lambda title, text: said.append(text))
    finally:
        WE.WingEditor = original
    check("an unexpected error in the editor is reported with its message (not swallowed)", len(said) == 1 and "synthetic failure" in said[0] and new.Label in said[0], said)
    FreeCAD.closeDocument(doc.Name)
except BaseException:
    traceback.print_exc()
    print("FAILED: exception", flush=True)
    sys.exit(1)

if failures:
    print("FAILED:", failures, flush=True)
    sys.exit(1)
print("ALL OK", flush=True)
