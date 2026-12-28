"""The tabs of the older dialogs do not move and do not resize the dialog (roadmap 8.1.2, optional): the wing editor and the wing wizard keep the same
size and the same place of the tab bar from one tab to the next. Offscreen Qt, in ``freecadcmd``; prints ``ALL OK``."""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

import FreeCAD
import FreeCADGui

if not hasattr(FreeCADGui, "addLanguagePath"):
    FreeCADGui.addLanguagePath = lambda *a, **k: None

from PySide import QtCore, QtWidgets

app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
from airplanedesign import automation as A
import airplanedesign.modules.airPlaneWing.wizardDialog as WD
from airplanedesign.modules.airPlaneWing.wingEditor import WingEditor

failures = []


def check(name, ok, detail: object = ""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else " - %s" % (detail,)), flush=True)
    if not ok:
        failures.append(name)


def settle():
    for _ in range(6):
        QtCore.QCoreApplication.sendPostedEvents(None, 0)
        app.processEvents()


doc = FreeCAD.newDocument("dialog_tabs")
made = A.create_wing({"rows": [{"span": 400, "root_chord": 250, "tip_chord": 200, "sweep": 30, "dihedral": 0, "twist": 0, "ribs": 2}]}, document=doc.Name)
doc.recompute()
wing = doc.getObject(made["wing"])
store = type("NoStore", (), {"get": lambda self: None, "set": lambda self, state: None})()

for name, dialog in (("the wing editor", WingEditor(wing)), ("the wing wizard", WD.WizardDialog(store=store))):
    dialog.show()
    settle()
    seen = []
    for i in range(dialog.tabs.count()):
        dialog.tabs.setCurrentIndex(i)
        settle()
        place = dialog.tabs.tabBar().mapTo(dialog, QtCore.QPoint(0, 0))
        seen.append((dialog.width(), dialog.height(), place.x(), place.y()))
    check("%s: %d tabs, the same size and the same place of the tab bar on every one" % (name, dialog.tabs.count()), len(set(seen)) == 1 and dialog.tabs.count() > 1, seen)
    dialog.close()
    dialog.deleteLater()

FreeCAD.closeDocument(doc.Name)
print("ALL OK" if not failures else "FAILED: %s" % failures, flush=True)
os._exit(0 if not failures else 1)  # ``freecadcmd`` aborts in sys.exit once a Qt widget was deleted offscreen: the verdict is printed
