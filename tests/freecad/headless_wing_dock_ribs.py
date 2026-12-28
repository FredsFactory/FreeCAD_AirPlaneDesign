"""Run with ``freecadcmd`` (separate process). Roadmap step 8.1.5: the ribs and the structure inside the wing panel (the dock), offscreen Qt.

The rib editor and the structure editor become views of the same panel: the dock's *Ribs* tab is a list of the ribs of the selected panel, each
with a thumbnail of its airfoil, and the ``RibForm`` the rib editor dialog is made of; its *Structure* tab is the ``StructurePanel`` of the structure
editor. Checked here:

* the ribs list: the ribs of the selected panel with their chord and profile, thumbnails that draw; a rib selected in the tree is shown in the
  form, in the *Ribs* tab; a click in the list selects the rib in the tree;
* the form applies a profile to *this rib*, *its panel* or *the whole wing* as ONE undo step, the list and the thumbnails follow, one Undo gives
  it back;
* the *Structure* tab is built for the wing when shown, adds a spar as ONE undo step, follows an Undo, and is dropped when another wing is shown;
* the rib editor dialog is the same form (its attributes and object names are unchanged).

Prints ``ALL OK``."""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import FreeCAD
import FreeCADGui

if not hasattr(FreeCADGui, "addLanguagePath"):
    FreeCADGui.addLanguagePath = lambda *a, **k: None

from PySide import QtCore, QtWidgets

app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
import locale

locale.setlocale(locale.LC_NUMERIC, "C")

import undo_fingerprint as UF
import airplanedesign.modules.airPlaneRib.ribEditor as RE
import airplanedesign.modules.airPlaneStructure.structure as ST
import airplanedesign.modules.airPlaneWing.wingDock as WD
from airplanedesign import automation as A

failures = []


def check(name, ok, detail: object = ""):
    print(("PASS " if ok else "FAIL ") + name + (" — %s" % (detail,) if detail and not ok else ""), flush=True)
    if not ok:
        failures.append(name)


def settle():
    for _ in range(4):
        QtCore.QCoreApplication.sendPostedEvents(None, 0)
        app.processEvents()


ROWS = [
    {"span": 400, "root_chord": 250, "tip_chord": 200, "sweep": 30, "dihedral": 0, "twist": 0, "ribs": 2},
    {"span": 300, "root_chord": 200, "tip_chord": 150, "sweep": 40, "dihedral": 60, "twist": -2, "ribs": 1},
    {"span": 200, "root_chord": 150, "tip_chord": 80, "sweep": 50, "dihedral": 80, "twist": -4, "ribs": 0},
]


def setup(tag):
    doc = FreeCAD.newDocument("APD_DR_" + tag)
    doc.UndoMode = 1
    FreeCAD.setActiveDocument(doc.Name)
    made = A.create_wing({"rows": ROWS}, document=doc.Name)
    doc.recompute()
    dock = WD.WingDock()
    selected = []
    dock.selectInTree = lambda obj: selected.append(obj.Name)
    dock._watcher = WD._Watcher(dock)
    FreeCAD.addDocumentObserver(dock._watcher)
    dock.show()
    wing = doc.getObject(made["wing"])
    dock.followSelection([list(wing.WingPanels)[1]])
    settle()
    return doc, wing, dock, selected


def done(doc, dock):
    FreeCAD.removeDocumentObserver(dock._watcher)
    dock.hide()
    dock.deleteLater()
    FreeCAD.closeDocument(doc.Name)
    settle()


def profiles(doc, names):
    return [doc.getObject(n).NacaProfil for n in names]


# ---------------------------------------------------------------- the ribs list
doc, wing, dock, selected = setup("list")
panel2 = list(wing.WingPanels)[1]
rib_names = [r.Name for r in panel2.Ribs]
check("the Ribs tab lists the %d ribs of panel 2, each with its chord" % len(rib_names), dock.ribRows == rib_names and all("mm" in dock.ribList.item(i).text() for i in range(len(rib_names))),
      (dock.ribRows, [dock.ribList.item(i).text() for i in range(dock.ribList.count())]))
check("each rib has a thumbnail of its airfoil", all(not dock.ribList.item(i).icon().isNull() for i in range(dock.ribList.count())))
check("the form is on the first rib", dock.ribForm is not None and dock.ribForm.rib.Name == rib_names[0])
junction = panel2.Ribs[1]
dock.followSelection([junction])
settle()
check("a rib selected in the tree is shown in the Ribs tab, in the form", dock.tabs.currentWidget() is dock.ribsTab and dock.currentRib().Name == junction.Name and dock.ribForm.rib.Name == junction.Name,
      (dock.currentRib().Name if dock.currentRib() else None, dock.ribForm.rib.Name))
check("its banner says the rib belongs to the panel", "belongs to" in dock.ribForm.banner.text(), dock.ribForm.banner.text())
selected.clear()
dock.ribList.setCurrentRow(2)
check("a click in the list of ribs selects that rib in the tree, once", selected == [rib_names[2]] and dock.ribForm.rib.Name == rib_names[2], (selected, dock.ribForm.rib.Name))
check("the thumbnail function draws a rib", RE.profileIcon(panel2.Ribs[0]) is not None)
done(doc, dock)

# ---------------------------------------------------------------- apply a profile from the form
doc, wing, dock, selected = setup("apply")
panel2 = list(wing.WingPanels)[1]
rib_names = [r.Name for r in panel2.Ribs]
all_names = [r.Name for p in wing.WingPanels for r in p.Ribs]
before = profiles(doc, rib_names)
dock.ribList.setCurrentRow(1)
form = dock.ribForm
form.panel.nacaRadio.setChecked(True)
form.panel.nacaEdit.setText("4412")
form.scopeButtons["rib"].setChecked(True)
fp0, n0 = UF.fingerprint(doc), doc.UndoCount
form.applyButton.click()
settle()
after = profiles(doc, rib_names)
check("scope this rib: only the middle rib of panel 2 is NACA 4412", after[1] == "4412" and after[0] == before[0] and after[2] == before[2], (before, after))
check("... as ONE undo entry", doc.UndoCount - n0 == 1, doc.UndoCount - n0)
check("... and the list shows the new profile", "NACA 4412" in dock.ribList.item(1).text(), dock.ribList.item(1).text())
doc.undo()
settle()
check("one Undo gives the profile back and the list follows", profiles(doc, rib_names) == before and "4412" not in dock.ribList.item(1).text() and not UF.diff(fp0, UF.fingerprint(doc)), (profiles(doc, rib_names), dock.ribList.item(1).text()))
doc.redo()
settle()

form.scopeButtons["panel"].setChecked(True)
form.panel.nacaEdit.setText("23012")
n1 = doc.UndoCount
form.applyButton.click()
settle()
check("scope its panel: every rib of panel 2 is NACA 23012, in ONE entry", all(p == "23012" for p in profiles(doc, rib_names)) and doc.UndoCount - n1 == 1, (profiles(doc, rib_names), doc.UndoCount - n1))
form.scopeButtons["wing"].setChecked(True)
form.panel.nacaEdit.setText("2412")
n2 = doc.UndoCount
form.applyButton.click()
settle()
check("scope the whole wing: every rib of the wing is NACA 2412, in ONE entry", all(p == "2412" for p in profiles(doc, all_names)) and doc.UndoCount - n2 == 1, (profiles(doc, all_names), doc.UndoCount - n2))
done(doc, dock)

# ---------------------------------------------------------------- the structure tab
doc, wing, dock, selected = setup("structure")
check("the Structure panel is not built before the tab is shown", dock.structurePanel is None)
dock.tabs.setCurrentWidget(dock.structureTab)
settle()
check("showing the Structure tab builds the structure panel for the wing", dock.structurePanel is not None and dock.structurePanel.wing is wing)
# the layout (8.1.5, adjusted): the buttons in one column on the right, short texts with tooltips, the root rib above the tip rib, no big minimum size
sp = dock.structurePanel
dock.resize(520, 640)
dock.adjustSize()
settle()
keys = list(sp.buttons)
geo = [sp.buttons[k].geometry() for k in keys] + [sp.removeButton.geometry()]
check("the buttons are in ONE column: same x, one above the other (top to bottom in the order Strip, Tube, Key, Comb, Combs, Front, Rear, Remove)",
      len({g.x() for g in geo}) == 1 and all(a.y() < b.y() for a, b in zip(geo, geo[1:])), [(g.x(), g.y()) for g in geo])
check("the column is on the right of the list of elements", sp.buttons["strip"].geometry().x() > sp.list.geometry().right(), (sp.buttons["strip"].geometry().x(), sp.list.geometry().right()))
check("every button has a short text and a longer tooltip", all(len(b.text()) <= 16 and len(b.toolTip()) > len(b.text()) for b in list(sp.buttons.values()) + [sp.removeButton]), [(b.text(), b.toolTip()) for b in sp.buttons.values()])
hint = sp.minimumSizeHint()
check("the structure panel asks for little room (it does not make the window grow): minimum width <= 330, height <= 400", hint.width() <= 330 and hint.height() <= 400, (hint.width(), hint.height()))
tab_hint = dock.tabs.minimumSizeHint()
check("and the tab widget as a whole stays under 400 x 460", tab_hint.width() <= 400 and tab_hint.height() <= 460, (tab_hint.width(), tab_hint.height()))
ribs_hint = dock.ribsTab.minimumSizeHint()
check("the Ribs tab (its form, with the profile preview, asks 430 x 740) is in a scroll area: it asks for little, so it does not make the dock grow", ribs_hint.width() <= 330 and ribs_hint.height() <= 300, (ribs_hint.width(), ribs_hint.height()))
dock_hint = dock.minimumSizeHint()
check("the whole dock asks for at most 560 x 600 whatever the tab (it asked 756 x 1009 before)", dock_hint.width() <= 560 and dock_hint.height() <= 600, (dock_hint.width(), dock_hint.height()))
labels = sorted((i for i in sp.scene.items() if isinstance(i, QtWidgets.QGraphicsTextItem)), key=lambda i: i.pos().y())
polys = sorted((i for i in sp.scene.items() if isinstance(i, QtWidgets.QGraphicsPolygonItem) and i.polygon().boundingRect().width() > 100), key=lambda i: i.polygon().boundingRect().top())
check("the preview draws the root section above the tip section (two labels, two profiles, one under the other, the same left edge)",
      len(labels) == 2 and len(polys) >= 2 and polys[0].polygon().boundingRect().bottom() < polys[1].polygon().boundingRect().top() and abs(polys[0].polygon().boundingRect().left() - polys[1].polygon().boundingRect().left()) < 1e-6
      and labels[0].pos().y() < polys[0].polygon().boundingRect().top() < labels[1].pos().y() < polys[1].polygon().boundingRect().top(),
      ([(l.toPlainText(), round(l.pos().y())) for l in labels], [(round(q.polygon().boundingRect().top()), round(q.polygon().boundingRect().bottom())) for q in polys]))
fp0, n0, count0 = UF.fingerprint(doc), doc.UndoCount, len(ST.elements(doc.getObject(wing.Name)))
dock.structurePanel.buttons["strip"].click()
settle()
check("Add a strip spar: one more element, ONE undo entry", len(ST.elements(doc.getObject(wing.Name))) == count0 + 1 and doc.UndoCount - n0 == 1, (count0, len(ST.elements(doc.getObject(wing.Name))), doc.UndoCount - n0))
check("... and nothing is invalid", not UF.fingerprint(doc)["invalid"], UF.fingerprint(doc)["invalid"])
doc.undo()
settle()
check("one Undo takes the spar away and the panel's list follows", not UF.diff(fp0, UF.fingerprint(doc)) and dock.structurePanel.list.count() == count0, (UF.diff(fp0, UF.fingerprint(doc)), dock.structurePanel.list.count()))
other = FreeCAD.newDocument("APD_DR_other")
other.UndoMode = 1
FreeCAD.setActiveDocument(other.Name)
made2 = A.create_wing({"rows": ROWS[:1]}, document=other.Name)
other.recompute()
dock.setWing(other.getObject(made2["wing"]))
settle()
check("another wing drops the structure panel and builds a new one for it (the tab is still the Structure tab)", dock.structurePanel is not None and dock.structurePanel.wing.Document is other, dock.structurePanel)
FreeCAD.closeDocument(other.Name)
done(doc, dock)

# ---------------------------------------------------------------- a deletion and a change of selection together (what the tree does): the dock shows the deletion
doc, wing, dock, selected = setup("deleted")
panel2 = list(wing.WingPanels)[1]
gone = panel2.Ribs[1]
before_rows = len(dock.ribRows)
dock.scheduleSelection()  # the tree empties its selection ...
doc.removeObject(gone.Name)  # ... while the rib is deleted (the document observer asks for a refresh)
settle()
panel2 = list(doc.getObject(wing.Name).WingPanels)[1]
check("the rib deleted in the tree disappears from the dock's list at once (the selection update does not hide the refresh)", dock.ribRows == [r.Name for r in panel2.Ribs] and len(dock.ribRows) == before_rows - 1 and dock.ribList.count() == len(dock.ribRows), (before_rows, dock.ribRows, [r.Name for r in panel2.Ribs]))
check("nothing is left pending", not dock._pending, dock._pending)
done(doc, dock)

# ---------------------------------------------------------------- the colours follow the theme on screen (the dark FreeCAD theme is a style sheet, not the palette)
from PySide import QtGui
from airplanedesign import theme

probe = QtWidgets.QWidget()
probe.resize(60, 40)
probe.setStyleSheet("background-color: #2d2d30;")
probe.show()
settle()
check("on a dark style sheet the drawing colour is light, whatever the palette says", theme.foreground(probe).lightness() > 180 and theme.background(probe).lightness() < 80, (theme.foreground(probe).name(), theme.background(probe).name()))
probe.setStyleSheet("background-color: #f4f4f4;")
settle()
check("and on a light one it is dark", theme.foreground(probe).lightness() < 80, theme.foreground(probe).name())
probe.close()
probe.deleteLater()
doc, wing, dock, selected = setup("theme")
dock.show()
settle()
dock.tabs.setCurrentWidget(dock.ribsTab)
settle()
check("the scroll area of the Ribs form does not fill its widget with the palette's Window colour (white under FreeCAD's dark theme: the light text was invisible on it)",
      not dock.ribForm.autoFillBackground() and not dock.ribScroll.viewport().autoFillBackground(), (dock.ribForm.autoFillBackground(), dock.ribScroll.viewport().autoFillBackground()))
dock.tabs.setCurrentWidget(dock.structureTab)
settle()
check("nor does the scroll area of the structure parameters", not dock.structurePanel.form.autoFillBackground() and not dock.structurePanel.form.parentWidget().parentWidget().autoFillBackground(),
      (dock.structurePanel.form.autoFillBackground(),))
done(doc, dock)

# ---------------------------------------------------------------- the dialog is the same form
doc, wing, dock, selected = setup("dialog")
rib = list(wing.WingPanels)[0].Ribs[1]
editor = RE.RibEditor(rib)
check("the rib editor dialog is a RibForm with the same attributes and object names",
      isinstance(editor.form, RE.RibForm) and set(editor.scopeButtons) == {"rib", "panel", "wing"} and editor.findChild(QtWidgets.QPushButton, "okButton") is not None
      and editor.findChild(QtWidgets.QPushButton, "applyButton") is not None and editor.findChild(QtWidgets.QRadioButton, "scopeRib") is not None and editor.nacaEdit is editor.panel.nacaEdit and "belongs to" in editor.banner.text())
editor.close()
editor.deleteLater()
done(doc, dock)

# ---------------------------------------------------------------- the structure tab follows the selected panel (8.1.x)
doc, wing, dock, selected = setup("panel_structure")
panels = list(wing.WingPanels)
ys = [[round(r.Placement.Base.y) for r in p.Ribs] for p in panels]
whole = ST.addSpar(wing, "strip", start_chord=30.0, end_chord=30.0)
first = ST.addSpar(wing, "strip", y_start=0.0, y_end=float(ys[0][-1]), start_chord=45.0, end_chord=45.0, name="SparFirst")
last = ST.addSpar(wing, "strip", y_start=float(ys[2][0]), y_end=float(ys[2][-1]), start_chord=60.0, end_chord=60.0, name="SparLast")
doc.recompute()
dock.tabs.setCurrentWidget(dock.structureTab)
settle()
sp = dock.structurePanel


def shown():
    return sorted(sp.list.item(i).data(QtCore.Qt.UserRole) for i in range(sp.list.count()))


dock.list.setCurrentRow(1)
settle()
check("panel 2 (the middle one): only the spar of the whole wing, and the tick box is shown", shown() == sorted([whole.Name]) and sp.onlyPanel.isVisibleTo(sp), (shown(), whole.Name))
dock.list.setCurrentRow(0)
settle()
check("panel 1: the spar of the whole wing and the one of panel 1 (the one of panel 3 is not there)", shown() == sorted([whole.Name, first.Name]), (shown(), first.Name))
dock.list.setCurrentRow(2)
settle()
check("panel 3: the spar of the whole wing and the one of panel 3 (a spar that only touches the junction is not of panel 2)", shown() == sorted([whole.Name, last.Name]), (shown(), last.Name))
polys = sorted((i for i in sp.scene.items() if isinstance(i, QtWidgets.QGraphicsPolygonItem) and i.polygon().boundingRect().width() > 100), key=lambda i: i.polygon().boundingRect().top())
check("the preview still draws a root and a tip section for the panel", len(polys) >= 2)
check("every element of the list has a thumbnail (the airfoil and its cut-out)", sp.list.count() > 0 and all(not sp.list.item(i).icon().isNull() for i in range(sp.list.count())), [sp.list.item(i).icon().isNull() for i in range(sp.list.count())])
sp.onlyPanel.setChecked(False)
settle()
check("the tick box off: the whole wing again (three elements)", len(shown()) == 3, shown())
sp.onlyPanel.setChecked(True)
settle()
check("... and on again: the panel's elements", shown() == sorted([whole.Name, last.Name]), shown())
done(doc, dock)

print("ALL OK" if not failures else "FAILED: %s" % failures, flush=True)
os._exit(0 if not failures else 1)  # ``freecadcmd`` aborts in sys.exit once a Qt widget was deleted offscreen: the verdict is printed
