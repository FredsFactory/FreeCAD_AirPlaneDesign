"""Run with ``freecadcmd`` (separate process). Roadmap step 8.1.4: editing a wing panel from the dock, offscreen Qt, real wings.

Each check is a sentence of the design in ``wingDock.py`` and ``docs/SPIKE_8.1.4_UNDO.md``:

* a field edited in the dock changes the model (the numbers are checked against the wizard rows), and the other panels are not touched;
* **one gesture = one undo step**: many changes of a field (an arrow held) are ONE entry; changing to another field ends the first gesture
  (two entries); the step is committed on Enter / focus out (``editingFinished``) and after the idle delay, never left open;
* Escape and hiding the dock **abort** the step: the model is as before and no entry is left; another document becoming active too;
* one Undo gives the document back (fingerprints) and the dock redraws its values;
* *apply to the whole wing*; a NACA profile; a refused value says why and leaves nothing; an elliptic wing disables the geometry fields;
  the root chord is the first panel's only;
* Insert, Duplicate and Delete are one undo step each.

Prints ``ALL OK``."""
import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import FreeCAD
import FreeCADGui

if not hasattr(FreeCADGui, "addLanguagePath"):
    FreeCADGui.addLanguagePath = lambda *a, **k: None

from PySide import QtCore, QtGui, QtWidgets

app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
import locale

locale.setlocale(locale.LC_NUMERIC, "C")

import undo_fingerprint as UF
import airplanedesign.modules.airPlaneWing.wingDock as WD
import airplanedesign.modules.airPlaneWing.panelEdit as PE
from airplanedesign import automation as A
from airplanedesign.modules.airPlaneWing import planform as PF

failures = []


def check(name, ok, detail: object = ""):
    print(("PASS " if ok else "FAIL ") + name + (" — %s" % (detail,) if detail and not ok else ""), flush=True)
    if not ok:
        failures.append(name)


def settle(seconds=0.0):
    end = time.time() + seconds
    while True:
        for _ in range(3):
            QtCore.QCoreApplication.sendPostedEvents(None, 0)
            app.processEvents()
        if time.time() >= end:
            return
        time.sleep(0.01)


ROWS = [
    {"span": 400, "root_chord": 250, "tip_chord": 200, "sweep": 30, "dihedral": 0, "twist": 0, "ribs": 2},
    {"span": 300, "root_chord": 200, "tip_chord": 150, "sweep": 40, "dihedral": 60, "twist": -2, "ribs": 1},
    {"span": 200, "root_chord": 150, "tip_chord": 80, "sweep": 50, "dihedral": 80, "twist": -4, "ribs": 0},
]


def setup(tag):
    doc = FreeCAD.newDocument("APD_DE_" + tag)
    doc.UndoMode = 1
    FreeCAD.setActiveDocument(doc.Name)
    made = A.create_wing({"rows": ROWS}, document=doc.Name)
    doc.recompute()
    dock = WD.WingDock()
    dock.selectInTree = lambda obj: None
    dock._watcher = WD._Watcher(dock)  # what showDock() does
    FreeCAD.addDocumentObserver(dock._watcher)
    dock.show()
    wing = doc.getObject(made["wing"])
    dock.followSelection([list(wing.WingPanels)[1]])
    settle()
    return doc, wing, dock


def done(doc, dock):
    """Leave nothing behind: the observer, the dock, the document."""
    FreeCAD.removeDocumentObserver(dock._watcher)
    dock.hide()
    dock.deleteLater()
    FreeCAD.closeDocument(doc.Name)
    settle()


def span_of(doc, wing, i):
    w = doc.getObject(wing.Name)
    return PE.geometryOf(w, list(w.WingPanels)[i])["span"]


# ---------------------------------------------------------------- the split between the list of panels and the panel's tabs
doc, wing, dock = setup("split")
dock.resize(560, 620)
settle()
lw, dw = dock.list.width(), dock.detailBox.width()
check("the list of panels is narrow, the panel's tabs get the room (list <= 190 px, tabs at least 2.5 times wider)", lw <= 190 and dw >= 2.5 * lw, (lw, dw))
check("the boundary is a splitter handle between two parts that cannot be collapsed", dock.splitter.count() == 2 and not dock.splitter.childrenCollapsible())
dock.splitter.setSizes([260, 300])
settle()
check("moving the handle gives the list more room", dock.list.width() > lw + 60, (lw, dock.list.width()))
# the fonts of another system are wider: no tab may ask for so much width that the handle is stuck (it did in the CI)
check("no tab of the panel sets a large minimum width", dock.detailBox.minimumSizeHint().width() <= 300, dock.detailBox.minimumSizeHint().width())
check("the three buttons are one under the other in the list's column (same x, increasing y)", len({dock.buttons[k].geometry().x() for k in ("insert", "duplicate", "delete")}) == 1
      and dock.buttons["insert"].geometry().y() < dock.buttons["duplicate"].geometry().y() < dock.buttons["delete"].geometry().y(), [dock.buttons[k].geometry() for k in ("insert", "duplicate", "delete")])
done(doc, dock)

# ---------------------------------------------------------------- one gesture = one undo step
doc, wing, dock = setup("gesture")
check("the dock shows panel 2 with its numbers", dock.list.currentRow() == 1 and abs(dock.edits["span"].value() - 300) < 1e-6 and abs(dock.edits["tip_chord"].value() - 150) < 1e-6)
check("the root chord is disabled for panel 2 (it is panel 1's tip chord)", not dock.edits["root_chord"].isEnabled() and dock.edits["tip_chord"].isEnabled())
fp0, n0 = UF.fingerprint(doc), doc.UndoCount
dock.edits["span"].setValue(350)
check("a change opens a step and applies the value (the span of panel 2 is 350, the others unchanged)", dock._step is not None and abs(span_of(doc, wing, 1) - 350) < 1e-3 and abs(span_of(doc, wing, 0) - 400) < 1e-3 and abs(span_of(doc, wing, 2) - 200) < 1e-3,
      (span_of(doc, wing, 0), span_of(doc, wing, 1), span_of(doc, wing, 2)))
for v in range(351, 361):  # an arrow held down: ten more changes in the same gesture
    dock.edits["span"].setValue(v)
dock.edits["span"].editingFinished.emit()
check("eleven changes of one field are ONE undo entry once committed", doc.UndoCount - n0 == 1 and dock._step is None, (doc.UndoCount - n0, dock._step))
check("the span of panel 2 is 360", abs(span_of(doc, wing, 1) - 360) < 1e-3, span_of(doc, wing, 1))
fp1 = UF.fingerprint(doc)
doc.undo()
settle()
check("one Undo gives the document back", not UF.diff(fp0, UF.fingerprint(doc)), UF.diff(fp0, UF.fingerprint(doc)))
check("and the dock redraws its field (300 again)", abs(dock.edits["span"].value() - 300) < 1e-6, dock.edits["span"].value())
doc.redo()
settle()
check("one Redo takes it forward again, the dock shows 360", not UF.diff(fp1, UF.fingerprint(doc)) and abs(dock.edits["span"].value() - 360) < 1e-6, dock.edits["span"].value())
done(doc, dock)

# ---------------------------------------------------------------- changing field ends the gesture
doc, wing, dock = setup("fields")
n0 = doc.UndoCount
dock.edits["span"].setValue(320)
dock.edits["twist"].setValue(-5.0)
dock.edits["twist"].editingFinished.emit()
check("changing to another field commits the first gesture: two entries", doc.UndoCount - n0 == 2, doc.UndoCount - n0)
check("both values are in the model", abs(span_of(doc, wing, 1) - 320) < 1e-3 and abs(float(list(doc.getObject(wing.Name).WingPanels)[1].TipTwist) - (-5.0)) < 1e-9)
done(doc, dock)

# ---------------------------------------------------------------- Escape, hide, document change abort
doc, wing, dock = setup("abort")
fp0, n0 = UF.fingerprint(doc), doc.UndoCount
dock.edits["span"].setValue(500)
check("before Escape the model has the preview", abs(span_of(doc, wing, 1) - 500) < 1e-3)
dock.keyPressEvent(QtGui.QKeyEvent(QtCore.QEvent.KeyPress, QtCore.Qt.Key_Escape, QtCore.Qt.NoModifier))
settle()
check("Escape aborts: the model is as before, no entry", dock._step is None and doc.UndoCount == n0 and not UF.diff(fp0, UF.fingerprint(doc)), (doc.UndoCount - n0, UF.diff(fp0, UF.fingerprint(doc))))
check("and the field shows 300 again with a message", abs(dock.edits["span"].value() - 300) < 1e-6 and dock.status.text() != "", (dock.edits["span"].value(), dock.status.text()))

dock.edits["tip_chord"].setValue(120)
dock.hide()
settle()
check("hiding the dock aborts the open step", dock._step is None and doc.UndoCount == n0 and not UF.diff(fp0, UF.fingerprint(doc)), (doc.UndoCount - n0, UF.diff(fp0, UF.fingerprint(doc))))
dock.show()
settle()

dock.edits["sweep"].setValue(70)
other = FreeCAD.newDocument("APD_DE_other")
FreeCAD.setActiveDocument(other.Name)
FreeCAD.setActiveDocument(other.Name)
settle()
check("another document becoming active aborts the open step", dock._step is None and not UF.diff(fp0, UF.fingerprint(doc)), UF.diff(fp0, UF.fingerprint(doc)))
FreeCAD.closeDocument(other.Name)
done(doc, dock)

# ---------------------------------------------------------------- the idle delay commits
doc, wing, dock = setup("idle")
WD.IDLE_COMMIT_MS = 60
n0 = doc.UndoCount
dock.edits["dihedral"].setValue(90)
check("a step is open right after a change", dock._step is not None)
settle(0.4)
check("after the idle delay it is committed: one entry, no step left open", dock._step is None and doc.UndoCount - n0 == 1, (dock._step, doc.UndoCount - n0))
WD.IDLE_COMMIT_MS = 1500
done(doc, dock)

# ---------------------------------------------------------------- apply to the whole wing
doc, wing, dock = setup("whole")
n0 = doc.UndoCount
dock.whole.setChecked(True)
dock.edits["tip_chord"].setValue(100)
dock.edits["tip_chord"].editingFinished.emit()
w = doc.getObject(wing.Name)
tips = [PE.geometryOf(w, p)["tip_chord"] for p in w.WingPanels]
check("apply to the whole wing: every panel has the tip chord 100, in ONE entry", all(abs(t - 100) < 1e-3 for t in tips) and doc.UndoCount - n0 == 1, (tips, doc.UndoCount - n0))
done(doc, dock)

# ---------------------------------------------------------------- the profile
doc, wing, dock = setup("profile")
n0 = doc.UndoCount
dock.edits["profile"].setText("4415")
dock.edits["profile"].editingFinished.emit()
settle()
panel2 = list(doc.getObject(wing.Name).WingPanels)[1]
check("a NACA code in the profile field: one entry, every rib of the panel has it", doc.UndoCount - n0 == 1 and all(r.NacaProfil == "4415" for r in panel2.Ribs), (doc.UndoCount - n0, [r.NacaProfil for r in panel2.Ribs]))
check("and the field shows it as NACA 4415", dock.edits["profile"].text() == "NACA 4415", dock.edits["profile"].text())
n1 = doc.UndoCount
dock.edits["profile"].setText("hello")
dock.edits["profile"].editingFinished.emit()
check("a profile that is no NACA code: refused with a message, no entry", doc.UndoCount == n1 and "NACA" in dock.status.text(), (doc.UndoCount - n1, dock.status.text()))
done(doc, dock)

# ---------------------------------------------------------------- the root chord is panel 1's
doc, wing, dock = setup("root")
dock.list.setCurrentRow(0)
settle()
check("on panel 1 the root chord is editable", dock.edits["root_chord"].isEnabled() and abs(dock.edits["root_chord"].value() - 250) < 1e-6)
n0 = doc.UndoCount
dock.edits["root_chord"].setValue(260)
dock.edits["root_chord"].editingFinished.emit()
check("editing it is one entry and moves the root chord", doc.UndoCount - n0 == 1 and abs(PE.geometryOf(doc.getObject(wing.Name), list(doc.getObject(wing.Name).WingPanels)[0])["root_chord"] - 260) < 1e-3)
done(doc, dock)

# ---------------------------------------------------------------- Insert, Duplicate, Delete
doc, wing, dock = setup("buttons")
for key, panels_after in (("insert", 4), ("duplicate", 5), ("delete", 4)):
    fp0, n0 = UF.fingerprint(doc), doc.UndoCount
    dock.buttons[key].click()
    settle()
    count = len(list(doc.getObject(wing.Name).WingPanels))
    check("%s: ONE entry and %d panels" % (key, panels_after), doc.UndoCount - n0 == 1 and count == panels_after, (doc.UndoCount - n0, count))
    check("%s: the list shows the %d panels and nothing is invalid" % (key, panels_after), len(dock.rows) == panels_after and not UF.fingerprint(doc)["invalid"], (len(dock.rows), UF.fingerprint(doc)["invalid"]))
    fp1 = UF.fingerprint(doc)
    doc.undo()
    settle()
    check("%s: one Undo restores the document" % key, not UF.diff(fp0, UF.fingerprint(doc)), UF.diff(fp0, UF.fingerprint(doc)))
    doc.redo()
    settle()
    check("%s: one Redo takes it forward again" % key, not UF.diff(fp1, UF.fingerprint(doc)), UF.diff(fp1, UF.fingerprint(doc)))
done(doc, dock)

# ---------------------------------------------------------------- delete is refused when only one panel is left
only = FreeCAD.newDocument("APD_DE_one")
only.UndoMode = 1
FreeCAD.setActiveDocument(only.Name)
one = A.create_wing({"rows": ROWS[:1]}, document=only.Name)
only.recompute()
dock = WD.WingDock()
dock.selectInTree = lambda obj: None
dock.show()
dock.followSelection([only.getObject(one["wing"])])
settle()
check("with one panel the Delete button is disabled", not dock.buttons["delete"].isEnabled())
FreeCAD.closeDocument(only.Name)
settle()

# ---------------------------------------------------------------- an elliptic wing: curved edges
doc, wing, dock = setup("ell")
PF.changePlanform(doc.getObject(wing.Name), "elliptic", 2)
dock.followSelection([doc.getObject(wing.Name)])
dock.setWing(doc.getObject(wing.Name))
settle()
check("an elliptic wing disables the geometry fields (tooltip says why) and keeps twist, ribs, thickness, profile",
      not any(dock.edits[f].isEnabled() for f in PE.GEOMETRY) and all(dock.edits[f].isEnabled() for f in ("twist", "ribs", "thickness", "profile")) and "curved" in dock.edits["span"].toolTip(),
      (dock.edits["span"].isEnabled(), dock.edits["span"].toolTip()))
n0 = doc.UndoCount
dock.edits["ribs"].setValue(3)
dock.edits["ribs"].editingFinished.emit()
check("and the ribs can still be edited, one entry", doc.UndoCount - n0 == 1, doc.UndoCount - n0)
done(doc, dock)

# ---------------------------------------------------------------- typing is previewed after a pause
doc, wing, dock = setup("typing")
from PySide6 import QtTest

dock.edits["span"].setFocus()
fp0, n0 = UF.fingerprint(doc), doc.UndoCount
field = dock.edits["span"]
field.lineEdit().selectAll()
QtTest.QTest.keyClicks(field.lineEdit(), "345")
check("typing 345 does not recompute at each key (nothing yet: the pause has not passed)", dock._step is None and abs(span_of(doc, wing, 1) - 300) < 1e-3, (dock._step, span_of(doc, wing, 1)))
for _ in range(20):
    QtTest.QTest.qWait(50)
    settle()
check("after the pause the wing follows the typed value (the span of panel 2 is 345) in an open undo step, with no Enter", dock._step is not None and abs(span_of(doc, wing, 1) - 345) < 1e-3, (dock._step, span_of(doc, wing, 1)))
check("the box still shows what was typed (it was not rewritten while typing)", field.lineEdit().text().startswith("345"), field.lineEdit().text())
dock.keyPressEvent(QtGui.QKeyEvent(QtCore.QEvent.KeyPress, QtCore.Qt.Key_Escape, QtCore.Qt.NoModifier))
settle()
check("Escape takes the typed preview back: the model is as before, no entry", dock._step is None and doc.UndoCount == n0 and not UF.diff(fp0, UF.fingerprint(doc)), (doc.UndoCount - n0, UF.diff(fp0, UF.fingerprint(doc))))
field.lineEdit().selectAll()
QtTest.QTest.keyClicks(field.lineEdit(), "0")
for _ in range(20):
    QtTest.QTest.qWait(50)
    settle()
check("a text that is not a value in range (0 mm of span, the minimum is 1) is not applied", dock._step is None and abs(span_of(doc, wing, 1) - 300) < 1e-3, (dock._step, span_of(doc, wing, 1)))
field.lineEdit().selectAll()
QtTest.QTest.keyClicks(field.lineEdit(), "360")
for _ in range(20):
    QtTest.QTest.qWait(50)
    settle()
field.editingFinished.emit()
settle()
check("Enter after the preview commits it: ONE entry, the span is 360", dock._step is None and doc.UndoCount - n0 == 1 and abs(span_of(doc, wing, 1) - 360) < 1e-3, (doc.UndoCount - n0, span_of(doc, wing, 1)))
done(doc, dock)

# ---------------------------------------------------------------- the box of the legend shows or hides the handles
before = WD.HANDLES.shown()
doc, wing, dock = setup("legend")
dock.legend.setChecked(False)
hidden = not WD.HANDLES.shown()
dock.legend.setChecked(True)
check("the box beside the title of the legend hides and shows the handles, and the choice is kept", hidden and WD.HANDLES.shown(), (hidden, WD.HANDLES.shown()))
WD.HANDLES.setShown(before)  # the test writes the preference of the user: put it back
done(doc, dock)

print("ALL OK" if not failures else "FAILED: %s" % failures, flush=True)
os._exit(0 if not failures else 1)  # ``freecadcmd`` aborts in sys.exit once a Qt widget was deleted offscreen: the verdict is printed
