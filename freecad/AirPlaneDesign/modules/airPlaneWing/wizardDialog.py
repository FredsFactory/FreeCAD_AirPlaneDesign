#################################################
#
# Airfoil creation - Aircraft
#
# Copyright (c) F. Nivoix - 2019 - V0.1
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU Lesser General Public License (LGPL)
# as published by the Free Software Foundation; either version 2 of
# the License, or (at your option) any later version.
# for detail see the LICENCE text file.
#
################################################

"""The dialog of the wing wizard: a table (one row per panel), a live preview of the
planform and a read-out, then ``wizardBuild.buildWing`` does the work.

The dialog is built in code (no ``.ui`` file): the table, the preview and the
validation are tied together and are easier to keep right and to test this way.
"""

__title__ = "FreeCAD Airplane Design - wizard dialog"
__author__ = "F. Nivoix"
__url__ = "https://fredsfactory.fr"

import json
import math

from PySide import QtCore, QtGui, QtWidgets

from freecad.AirPlaneDesign.core import wizardtable
from freecad.AirPlaneDesign.i18n import QT_TRANSLATE_NOOP, translate

from .wingCommon import PROFILE_DIR, os
from . import wizardBuild as WB

COLUMNS = (
    ("span", QT_TRANSLATE_NOOP("WingWizard", "Span")),
    ("root_chord", QT_TRANSLATE_NOOP("WingWizard", "Root chord")),
    ("tip_chord", QT_TRANSLATE_NOOP("WingWizard", "Tip chord")),
    ("sweep", QT_TRANSLATE_NOOP("WingWizard", "Sweep")),
    ("dihedral", QT_TRANSLATE_NOOP("WingWizard", "Dihedral")),
    ("twist", QT_TRANSLATE_NOOP("WingWizard", "Twist")),
    ("ribs", QT_TRANSLATE_NOOP("WingWizard", "Ribs")),
    ("rib_thickness", QT_TRANSLATE_NOOP("WingWizard", "Rib thickness")),
    ("cavity", QT_TRANSLATE_NOOP("WingWizard", "Cavity wall")),
)
TOOLTIPS = {
    "span": QT_TRANSLATE_NOOP("WingWizard", "Length of the panel along the span (mm)"),
    "root_chord": QT_TRANSLATE_NOOP("WingWizard", "Chord at the root of the panel (mm). The first panel's is yours to set; the next ones start at the tip chord of the previous panel (shared rib)"),
    "tip_chord": QT_TRANSLATE_NOOP("WingWizard", "Chord at the tip of the panel (mm)"),
    "sweep": QT_TRANSLATE_NOOP("WingWizard", "Shift of the tip nose towards the rear, relative to the root nose of the panel (mm)"),
    "dihedral": QT_TRANSLATE_NOOP("WingWizard", "Height gained over the span (mm)"),
    "twist": QT_TRANSLATE_NOOP("WingWizard", "Twist at the tip, absolute, in degrees (negative = nose down, washout)"),
    "ribs": QT_TRANSLATE_NOOP("WingWizard", "Ribs between the root rib and the tip rib of the panel"),
    "rib_thickness": QT_TRANSLATE_NOOP("WingWizard", "Thickness of the ribs of the panel (mm); 0 = flat profiles. Set per panel, like in the Wing panel"),
    "cavity": QT_TRANSLATE_NOOP("WingWizard", "Wall thickness of a hollow panel (mm); empty = solid panel (needs a NACA profile with enough points)"),
}
EXAMPLE_ROWS = [
    {"span": 400, "root_chord": 250, "tip_chord": 200, "sweep": 30, "dihedral": 0, "twist": 0, "ribs": 2, "rib_thickness": 3},
    {"span": 300, "tip_chord": 150, "sweep": 40, "dihedral": 60, "twist": -2, "ribs": 1, "rib_thickness": 3},
    {"span": 200, "tip_chord": 80, "sweep": 50, "dihedral": 80, "twist": -4, "ribs": 0, "rib_thickness": 3},
]
NEW_ROW = {"span": 200, "tip_chord": 80, "sweep": 20, "dihedral": 0, "twist": 0, "ribs": 1, "rib_thickness": 3}
DEFAULT_PROFILE = "NACA 2412"
ELLIPTIC_SHAPES = (
    ("elliptic", QT_TRANSLATE_NOOP("WingWizard", "Elliptic (leading and trailing edges, quarter-chord line straight)")),
    ("elliptic_te", QT_TRANSLATE_NOOP("WingWizard", "Elliptic trailing edge (leading edge straight)")),
    ("elliptic_le", QT_TRANSLATE_NOOP("WingWizard", "Elliptic leading edge (trailing edge straight)")),
)
ELLIPTIC_SPLITS = (
    ("equal", QT_TRANSLATE_NOOP("WingWizard", "Equal spans")),
    ("tip", QT_TRANSLATE_NOOP("WingWizard", "Finer towards the tip")),
)


def _selectedWing():
    """The wing of the tree selection (``freecad.AirPlaneDesign.selection``), or None."""
    try:
        import FreeCAD
        import FreeCADGui

        from freecad.AirPlaneDesign import selection as SEL

        wing, _reason = SEL.wingFor([s.Object for s in FreeCADGui.Selection.getSelectionEx()], FreeCAD.ActiveDocument.Objects if FreeCAD.ActiveDocument else ())
        return wing
    except Exception:  # noqa: BLE001 - no interface or no document
        return None


PARAM_PATH = "User parameter:BaseApp/Preferences/Mod/AirPlaneDesign/Wizard"


class ParamStore:
    """The settings of the wizard in the FreeCAD user parameters (one JSON string)."""

    def get(self):
        import FreeCAD

        try:
            return json.loads(FreeCAD.ParamGet(PARAM_PATH).GetString("state", ""))
        except ValueError:
            return None

    def set(self, state):
        import FreeCAD

        FreeCAD.ParamGet(PARAM_PATH).SetString("state", json.dumps(state))


def _fmt(value):
    """A number as text, without a useless ``.0``."""
    if value is None:
        return ""
    value = float(value)
    return str(int(value)) if value == int(value) else ("%.4g" % value)


class WizardDialog(QtWidgets.QDialog):
    """Create a wing: edit the panels in the table, look at the planform, press Create."""

    def __init__(self, parent=None, store=None):
        super().__init__(parent)
        self.store = store if store is not None else ParamStore()
        self.setWindowTitle(translate("WingWizard", "Wing wizard"))
        self.resize(880, 640)
        self._loading = False

        outer = QtWidgets.QVBoxLayout(self)
        head = QtWidgets.QHBoxLayout()
        head.addWidget(QtWidgets.QLabel(translate("WingWizard", "Name")))
        self.nameEdit = QtWidgets.QLineEdit("Wing")
        head.addWidget(self.nameEdit, 1)
        head.addWidget(QtWidgets.QLabel(translate("WingWizard", "Surface")))
        self.roleCombo = QtWidgets.QComboBox()
        for role, text in (("wing", QT_TRANSLATE_NOOP("WingWizard", "Wing")), ("stabiliser", QT_TRANSLATE_NOOP("WingWizard", "Stabiliser")), ("fin", QT_TRANSLATE_NOOP("WingWizard", "Fin"))):
            self.roleCombo.addItem(translate("WingWizard", text), role)
        self.roleCombo.setToolTip(translate("WingWizard", "What the surface is for. A stabiliser and a fin get a frame of their own (a fin points up); read from the plans they are put where they were clicked"))
        head.addWidget(self.roleCombo)
        self.placement = None  # where the plans put the surface (set by *Read from the plans*)
        self.roleCombo.currentIndexChanged.connect(lambda _i: setattr(self, "placement", None))  # another surface: the old place no longer fits
        head.addWidget(QtWidgets.QLabel(translate("WingWizard", "Profile")))
        self.profileEdit = QtWidgets.QLineEdit(DEFAULT_PROFILE)
        self.profileEdit.setToolTip(translate("WingWizard", "A NACA code (NACA 2412) or the path of a .dat file"))
        head.addWidget(self.profileEdit, 2)
        self.browseButton = QtWidgets.QPushButton("...")
        self.browseButton.setFixedWidth(32)
        self.browseButton.clicked.connect(self.browseProfile)
        head.addWidget(self.browseButton)
        outer.addLayout(head)

        self.tabs = QtWidgets.QTabWidget()
        table_page = QtWidgets.QWidget()
        table_layout = QtWidgets.QVBoxLayout(table_page)
        table_layout.setContentsMargins(4, 4, 4, 4)
        self.tabs.addTab(table_page, translate("WingWizard", "Wing"))
        self.tabs.addTab(self._ellipticPage(), translate("WingWizard", "Elliptical wing"))
        self.tabs.currentChanged.connect(lambda _i: self.refresh())
        outer.addWidget(self.tabs)

        self.table = QtWidgets.QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels([translate("WingWizard", label) for _key, label in COLUMNS])
        for column, (key, _label) in enumerate(COLUMNS):
            self.table.horizontalHeaderItem(column).setToolTip(translate("WingWizard", TOOLTIPS[key]))
        self.table.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.Stretch)
        self.table.setMinimumHeight(150)
        self.table.itemChanged.connect(self._itemChanged)
        table_layout.addWidget(self.table)

        buttons = QtWidgets.QHBoxLayout()
        self.addButton = QtWidgets.QPushButton("+")
        self.addButton.setToolTip(translate("WingWizard", "Add a panel at the tip"))
        self.removeButton = QtWidgets.QPushButton("-")
        self.removeButton.setToolTip(translate("WingWizard", "Remove the selected panel"))
        self.exampleButton = QtWidgets.QPushButton(translate("WingWizard", "Fill with an example"))
        self.fromWingButton = QtWidgets.QPushButton(translate("WingWizard", "From the selected wing"))
        self.fromWingButton.setToolTip(translate("WingWizard", "Fill the table with the panels of the wing (or the panel, rib...) selected in the tree: the same numbers the Wing panel shows"))
        self.selectedWing = _selectedWing  # replaced by the tests
        self.fromPlansButton = QtWidgets.QPushButton(translate("WingWizard", "Read from the plans"))
        self.fromPlansButton.setToolTip(translate("WingWizard", "Click the leading and the trailing edge of each station of the wing (root, junctions, tip) on the top plan, and the stations on the side plan for the dihedral: the table is filled with what you clicked. The plans (menu Plans) must be added and calibrated first"))
        self.copyButton = QtWidgets.QPushButton(translate("WingWizard", "Copy table"))
        self.copyButton.setToolTip(translate("WingWizard", "Copy the table to the clipboard as tab separated text (a spreadsheet can paste it)"))
        self.pasteButton = QtWidgets.QPushButton(translate("WingWizard", "Paste table"))
        self.pasteButton.setToolTip(translate("WingWizard", "Replace the table with the text of the clipboard: one panel per line, columns separated by tabs or semicolons"))
        self.copyButton.clicked.connect(self.copyTable)
        self.pasteButton.clicked.connect(self.pasteTable)
        self.addButton.clicked.connect(self.addRow)
        self.removeButton.clicked.connect(self.removeRow)
        self.exampleButton.clicked.connect(self.fillExample)
        self.fromWingButton.clicked.connect(self.loadSelectedWing)
        self.fromPlansButton.clicked.connect(self.readFromPlans)
        for b in (self.addButton, self.removeButton, self.exampleButton, self.fromWingButton, self.fromPlansButton, self.copyButton, self.pasteButton):
            buttons.addWidget(b)
        buttons.addStretch(1)
        table_layout.addLayout(buttons)

        self.scene = QtWidgets.QGraphicsScene(self)
        self.view = QtWidgets.QGraphicsView(self.scene)
        self.view.setMinimumHeight(230)
        self.view.setRenderHint(QtGui.QPainter.Antialiasing)
        outer.addWidget(self.view, 1)
        self.readout = QtWidgets.QLabel("")
        self.readout.setWordWrap(True)
        outer.addWidget(self.readout)

        self.buttonBox = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel)
        self.buttonBox.button(QtWidgets.QDialogButtonBox.Ok).setText(translate("WingWizard", "Create"))
        self.buttonBox.accepted.connect(self.accept)
        self.buttonBox.rejected.connect(self.reject)
        outer.addWidget(self.buttonBox)

        self.setRows(EXAMPLE_ROWS)
        self.restore()

    # ------------------------------------------------------------------ settings
    def state(self):
        """Everything worth remembering: name, profile, the table, the elliptical tab, the tab shown."""
        return {
            "name": self.nameEdit.text(),
            "profile": self.profileEdit.text(),
            "tab": self.tabs.currentIndex(),
            "rows": self.rows(),
            "elliptic": {
                "shape": self.shapeCombo.currentData(), "c0": self.c0Spin.value(), "b": self.bSpin.value(),
                "panels": self.panelsSpin.value(), "split": self.splitCombo.currentData(), "ribs": self.ellRibsSpin.value(),
                "dihedral": self.ellDihedralSpin.value(), "twist": self.ellTwistSpin.value(), "cavity": self.ellCavitySpin.value(),
            },
        }

    def setState(self, state):
        """Put remembered settings in the dialog; anything missing or wrong is left as it is."""
        self.nameEdit.setText(str(state.get("name", self.nameEdit.text())))
        self.profileEdit.setText(str(state.get("profile", self.profileEdit.text())))
        rows = state.get("rows")
        if isinstance(rows, list) and rows:
            def number(v):
                try:
                    return float(str(v).replace(",", "."))
                except ValueError:
                    return None
            self.setRows([{k: number(r.get(k, "")) for k, _l in COLUMNS} for r in rows if isinstance(r, dict)])
        e = state.get("elliptic") or {}
        for combo, key in ((self.shapeCombo, "shape"), (self.splitCombo, "split")):
            index = combo.findData(e.get(key))
            if index >= 0:
                combo.setCurrentIndex(index)
        for spin, key in ((self.c0Spin, "c0"), (self.bSpin, "b"), (self.panelsSpin, "panels"), (self.ellRibsSpin, "ribs"),
                          (self.ellDihedralSpin, "dihedral"), (self.ellTwistSpin, "twist"), (self.ellCavitySpin, "cavity")):
            if isinstance(e.get(key), (int, float)):
                spin.setValue(e[key])
        tab = state.get("tab")
        if tab in (0, 1):
            self.tabs.setCurrentIndex(tab)
        self.refresh()

    def restore(self):
        """Start from the settings of the last wing, if there are any."""
        state = self.store.get()
        if isinstance(state, dict):
            try:
                self.setState(state)
            except (TypeError, ValueError, AttributeError):
                pass  # unreadable settings: keep the example

    def remember(self):
        try:
            self.store.set(self.state())
        except Exception:  # nosec B110
            pass  # not being able to remember must never stop a wing from being created

    # ------------------------------------------------------------------ copy / paste
    def copyTable(self):
        keys = [k for k, _l in COLUMNS]
        text = wizardtable.rowsToText(self.rows(), keys, [translate("WingWizard", label) for _k, label in COLUMNS])
        QtWidgets.QApplication.clipboard().setText(text)

    def pasteTable(self):
        keys = [k for k, _l in COLUMNS]
        try:
            rows = wizardtable.textToRows(QtWidgets.QApplication.clipboard().text(), keys)
        except ValueError as exc:
            QtWidgets.QMessageBox.warning(self, translate("WingWizard", "Wing wizard"), translate("WingWizard", "Cannot paste: %s") % exc)
            return
        self.setRows(rows)
        self.tabs.setCurrentIndex(0)

    # ------------------------------------------------------------------ elliptical tab
    def _ellipticPage(self):
        page = QtWidgets.QWidget()
        form = QtWidgets.QFormLayout(page)

        def spin(minimum, maximum, value, decimals=1, step=10.0, suffix=""):
            box = QtWidgets.QDoubleSpinBox()
            box.setRange(minimum, maximum)
            box.setDecimals(decimals)
            box.setSingleStep(step)
            box.setValue(value)
            if suffix:
                box.setSuffix(suffix)
            box.valueChanged.connect(lambda _v: self.refresh())
            return box

        self.shapeCombo = QtWidgets.QComboBox()
        for key, label in ELLIPTIC_SHAPES:
            self.shapeCombo.addItem(translate("WingWizard", label), key)
        self.shapeCombo.currentIndexChanged.connect(lambda _i: self.refresh())
        self.c0Spin = spin(1, 100000, 250.0, suffix=" mm")
        self.bSpin = spin(1, 1000000, 1000.0, suffix=" mm")
        self.panelsSpin = QtWidgets.QSpinBox()
        self.panelsSpin.setRange(1, 24)
        self.panelsSpin.setValue(4)
        self.panelsSpin.valueChanged.connect(lambda _v: self.refresh())
        self.splitCombo = QtWidgets.QComboBox()
        for key, label in ELLIPTIC_SPLITS:
            self.splitCombo.addItem(translate("WingWizard", label), key)
        self.splitCombo.currentIndexChanged.connect(lambda _i: self.refresh())
        self.ellRibsSpin = QtWidgets.QSpinBox()
        self.ellRibsSpin.setRange(0, WB.MAX_RIBS)
        self.ellRibsSpin.setValue(4)
        self.ellRibsSpin.valueChanged.connect(lambda _v: self.refresh())
        self.ellDihedralSpin = spin(-1000000, 1000000, 0.0, suffix=" mm")
        self.ellTwistSpin = spin(-WB.MAX_TWIST, WB.MAX_TWIST, 0.0, decimals=2, step=0.5, suffix=" °")
        self.ellCavitySpin = spin(0, 1000, 0.0, decimals=2, step=0.5, suffix=" mm")
        self.ellCavitySpin.setSpecialValueText(translate("WingWizard", "solid"))
        form.addRow(translate("WingWizard", "Shape"), self.shapeCombo)
        form.addRow(translate("WingWizard", "Root chord c₀"), self.c0Spin)
        form.addRow(translate("WingWizard", "Semi-span b"), self.bSpin)
        form.addRow(translate("WingWizard", "Panels"), self.panelsSpin)
        form.addRow(translate("WingWizard", "Panel split"), self.splitCombo)
        form.addRow(translate("WingWizard", "Ribs between the root and tip rib of each panel"), self.ellRibsSpin)
        form.addRow(translate("WingWizard", "Dihedral (height of the tip)"), self.ellDihedralSpin)
        form.addRow(translate("WingWizard", "Twist at the tip"), self.ellTwistSpin)
        form.addRow(translate("WingWizard", "Cavity wall"), self.ellCavitySpin)
        formula = QtWidgets.QLabel(
            translate("WingWizard", "Chord c(y) = c₀·√(1 − (y/b)²): c₀ at the root, closing to a point at the tip (kept at 1 % of c₀, 1 mm at least). "
            "An ideal ellipse has a half-wing area of π·c₀·b/4.")
        )
        formula.setWordWrap(True)
        formula.setMinimumHeight(52)
        form.addRow(formula)
        self.useButton = QtWidgets.QPushButton(translate("WingWizard", "Use as a table (straight panels)"))
        self.useButton.setToolTip(translate("WingWizard", "Copy the stations of this wing into the Wing tab, to edit them there; the edges are then straight between the stations"))
        self.useButton.clicked.connect(self.useAsTable)
        form.addRow(self.useButton)
        return page

    def isElliptic(self):
        return self.tabs.currentIndex() == 1

    def ellipticRows(self):
        """Rows of the elliptical tab (``WizardError`` if its numbers are wrong)."""
        cavity = self.ellCavitySpin.value()
        return WB.ellipticRows(
            self.c0Spin.value(),
            self.bSpin.value(),
            self.panelsSpin.value(),
            shape=self.shapeCombo.currentData(),
            split=self.splitCombo.currentData(),
            ribs=self.ellRibsSpin.value(),
            dihedral=self.ellDihedralSpin.value(),
            twist=self.ellTwistSpin.value(),
            cavity=cavity if cavity > 0 else None,
        )

    def useAsTable(self):
        """Put the stations of the elliptical wing in the table and show it."""
        try:
            rows = self.ellipticRows()
        except WB.WizardError as exc:
            QtWidgets.QMessageBox.warning(self, translate("WingWizard", "Wing wizard"), str(exc))
            return
        self.setRows([{k: v for k, v in r.items() if k != "root_chord" or i == 0} for i, r in enumerate(rows)])
        self.tabs.setCurrentIndex(0)

    # ------------------------------------------------------------------ table
    def setRows(self, rows):
        """Fill the table with ``rows`` (dicts, see ``wizardBuild``)."""
        self._loading = True
        try:
            self.table.setRowCount(0)
            for row in rows:
                self._appendRow(row)
            self._chainRoots()
        finally:
            self._loading = False
        self.refresh()

    def _appendRow(self, row):
        index = self.table.rowCount()
        self.table.insertRow(index)
        for column, (key, _label) in enumerate(COLUMNS):
            value = row.get(key)
            self.table.setItem(index, column, QtWidgets.QTableWidgetItem(_fmt(value)))
        self.table.setVerticalHeaderItem(index, QtWidgets.QTableWidgetItem("%d" % (index + 1)))

    def _chainRoots(self):
        """Root chord of panel i = tip chord of panel i-1 (shared rib): shown, not editable."""
        keys = [k for k, _l in COLUMNS]
        root_col, tip_col = keys.index("root_chord"), keys.index("tip_chord")
        for index in range(self.table.rowCount()):
            item = self.table.item(index, root_col)
            if index == 0:
                item.setFlags(item.flags() | QtCore.Qt.ItemIsEditable)
                continue
            previous = self.table.item(index - 1, tip_col)
            item.setText(previous.text() if previous is not None else "")
            item.setFlags(item.flags() & ~QtCore.Qt.ItemIsEditable)
            # shown greyed and italic (a brush from the palette can end up white on white)
            grey = QtGui.QColor(self.palette().color(QtGui.QPalette.Text))
            grey.setAlpha(140)
            item.setForeground(QtGui.QBrush(grey))
            font = item.font()
            font.setItalic(True)
            item.setFont(font)

    def _itemChanged(self, _item):
        if self._loading:
            return
        self._loading = True
        try:
            self._chainRoots()
        finally:
            self._loading = False
        self.refresh()

    def addRow(self):
        self._loading = True
        try:
            self._appendRow(dict(NEW_ROW))
            self._chainRoots()
        finally:
            self._loading = False
        self.refresh()

    def removeRow(self):
        if self.table.rowCount() <= 1:
            return  # a wing needs a panel
        row = self.table.currentRow()
        self.table.removeRow(row if row >= 0 else self.table.rowCount() - 1)
        for index in range(self.table.rowCount()):
            self.table.setVerticalHeaderItem(index, QtWidgets.QTableWidgetItem("%d" % (index + 1)))
        self._loading = True
        try:
            self._chainRoots()
        finally:
            self._loading = False
        self.refresh()

    def fillExample(self):
        self.setRows(EXAMPLE_ROWS)

    def loadWing(self, wing):
        """Fill the table with the panels of ``wing``: the model the Wing panel edits (``panelEdit.rowsOf``). Raises ``PanelEditError`` for a wing it
        cannot read (curved edges, an older release)."""
        from .panelEdit import cavityWallOf, rowsOf, wingProfile

        rows = rowsOf(wing)
        for row, panel in zip(rows, wing.WingPanels):
            row["cavity"] = cavityWallOf(panel)  # None: a solid panel
        text, uniform = wingProfile(wing)
        self.setRows(rows)
        self.profileEdit.setText(text)  # the profile of the wing too: a .dat path is not lost
        return uniform

    def loadSelectedWing(self):
        from .panelEdit import PanelEditError

        wing = self.selectedWing()
        if wing is None:
            QtWidgets.QMessageBox.information(self, translate("WingWizard", "Wing wizard"), translate("WingWizard", "Select a wing (or one of its panels or ribs) in the tree first."))
            return
        try:
            if not self.loadWing(wing):
                QtWidgets.QMessageBox.information(self, translate("WingWizard", "Wing wizard"), translate("WingWizard", "The ribs of %s do not all have the same profile: the wizard has one profile for the whole wing, it keeps the one of the root rib. The Wing panel sets a profile per panel or per rib.") % wing.Label)
        except PanelEditError as exc:
            QtWidgets.QMessageBox.information(self, translate("WingWizard", "Wing wizard"), str(exc))

    def readFromPlans(self):
        """Fill the table from clicks on the plans (roadmap 8.3.3): the dialog steps aside while the 3D view is clicked, then comes back with the rows."""
        import FreeCAD
        import FreeCADGui

        from freecad.AirPlaneDesign.modules.airPlanePlans import planImages as PI
        from freecad.AirPlaneDesign.modules.airPlanePlans.planTrace import PlanformTracer, surfacePlacement, surfacePlans

        doc = FreeCAD.ActiveDocument
        found = PI.plans(doc, PI.planeOfSelection()) if doc is not None else {}
        title = translate("WingWizard", "Read from the plans")
        role = self.roleCombo.currentData()
        try:
            main_plan, side, axis = surfacePlans(found, role)
        except PI.PlanError:
            QtWidgets.QMessageBox.information(self, title, translate("WingWizard", "The plan this surface is read on is not in the document (a wing and a stabiliser: the top plan; a fin: the front plan): add it first (menu Air Plane Design > Plans > Add a plan image...), then calibrate it."))
            return
        if not main_plan.Calibrated:
            QtWidgets.QMessageBox.information(self, title, translate("WingWizard", "The top plan is not calibrated: the dimensions read from it are those of its guessed scale. Calibrate it first (menu Plans > Calibrate a plan image...) for real millimetres."))
        panels, ok = QtWidgets.QInputDialog.getInt(self, title, translate("WingWizard", "Number of panels to read:"), max(2, self.table.rowCount() or 3), 1, 20)
        if not ok:
            return
        if side is not None:
            answer = QtWidgets.QMessageBox.question(self, title, translate("WingWizard", "Also read the dihedral on the side plan? (one more click per station)"), QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No)
            side = side if answer == QtWidgets.QMessageBox.Yes else None
        view = FreeCADGui.ActiveDocument.ActiveView
        main = FreeCADGui.getMainWindow()
        self.hide()

        def back():
            main.statusBar().clearMessage()
            self.show()
            self.raise_()

        def done(rows, report):
            self.setRows(rows)
            origin = report["origin"]
            self.placement = surfacePlacement(role, origin) if (role != "wing" or origin.Length > 1e-6) else None
            back()
            gaps = [g for g in report["station_y_gap"] if g > 0.02 * max(r["span"] for r in rows)]
            if gaps:
                QtWidgets.QMessageBox.information(self, title, translate("WingWizard", "The stations of the side plan are up to %.1f mm away from those of the top plan: check that both plans are calibrated and aligned.") % max(gaps))

        self.tracer = PlanformTracer(view, main_plan, panels, side, axis=axis, done=done, prompt=lambda text: main.statusBar().showMessage(text) if text else main.statusBar().clearMessage(), cancelled=back)

    def browseProfile(self):
        start = os.path.join(PROFILE_DIR, "naca")
        name, _filter = QtWidgets.QFileDialog.getOpenFileName(self, translate("WingWizard", "Profile"), start, translate("WingWizard", "Profiles (*.dat)"))
        if name:
            self.profileEdit.setText(name)

    def rows(self):
        """The table as a list of dicts of text (empty cell = ``""``): what
        ``wizardBuild.normalizeRows`` validates. A decimal comma is accepted."""
        out = []
        for index in range(self.table.rowCount()):
            row = {}
            for column, (key, _label) in enumerate(COLUMNS):
                item = self.table.item(index, column)
                row[key] = (item.text() if item is not None else "").strip().replace(",", ".")
            out.append(row)
        return out

    # ------------------------------------------------------------------ preview
    def error(self):
        """The first problem of the current tab (text), or None."""
        try:
            if self.isElliptic():
                WB.normalizeRows(self.ellipticRows())
            else:
                WB.normalizeRows(self.rows())
        except WB.WizardError as exc:
            return str(exc)
        if not self.profileEdit.text().strip():
            return translate("WingWizard", "the profile is empty")
        return None

    def refresh(self):
        """Redraw the planform and the read-out from the current tab."""
        if not hasattr(self, "scene") or not hasattr(self, "table"):
            return  # still being built
        self.scene.clear()
        problem = self.error()
        if problem:
            self.readout.setText("<span style='color:#c0392b'>%s</span>" % problem)
            return
        elliptic = self.isElliptic()
        rows = WB.normalizeRows(self.ellipticRows() if elliptic else self.rows())
        stations = WB.stationsFromRows(rows)
        outline = None
        if elliptic:
            outline = WB.ellipticOutline(self.c0Spin.value(), self.bSpin.value(), self.shapeCombo.currentData())
        self._draw(rows, stations, outline)
        area = WB.planformArea(rows)
        half_span = stations[-1][0]
        aspect = (2 * half_span) ** 2 / (2 * area)
        text = (
            translate("WingWizard", "Half span %.0f mm · root chord %.0f mm · tip chord %.0f mm · half-wing area %.1f dm² · aspect ratio %.2f · %d panel(s), %d rib(s)")
            % (half_span, stations[0][3], stations[-1][3], area / 1e4, aspect, len(rows), 1 + sum(r["ribs"] + 1 for r in rows))
        )
        if elliptic:
            ideal = math.pi * self.c0Spin.value() * self.bSpin.value() / 4.0
            text += translate("WingWizard", " · ideal ellipse %.1f dm² (the panels reach %.1f %%)") % (ideal / 1e4, 100.0 * area / ideal)
        self.readout.setText(text)

    def _draw(self, rows, stations, outline=None):
        """Top view of the half wing: root on the left, span to the right, nose up.
        ``outline``: ``(chord, nose)`` functions of the span, drawn as smooth edges
        (elliptic wing) instead of the straight lines between the stations."""
        width, height = 760.0, 200.0
        xs = [x for _y, _z, x, _c in stations] + [x + c for _y, _z, x, c in stations]
        extent_x = max(max(xs) - min(min(xs), 0.0), 1.0)
        scale = min(width / max(stations[-1][0], 1.0), height / extent_x)
        x0 = min(min(xs), 0.0)
        text = self.palette().color(QtGui.QPalette.WindowText)
        fill = QtGui.QColor(text)
        fill.setAlpha(40)
        edge = QtGui.QPen(text)
        edge.setWidthF(1.6)
        thin = QtGui.QPen(text)
        thin.setWidthF(0.6)

        def point(y, x):
            return QtCore.QPointF(y * scale, (x - x0) * scale)

        if outline is None:
            top = [point(y, x) for y, _z, x, _c in stations]
            bottom = [point(y, x + c) for y, _z, x, c in stations]
        else:
            chord, nose = outline
            span = stations[-1][0]
            ys = [span * k / 80.0 for k in range(81)]
            top = [point(y, nose(y)) for y in ys]
            bottom = [point(y, nose(y) + chord(y)) for y in ys]
        self.scene.addPolygon(QtGui.QPolygonF(top + bottom[::-1]), edge, QtGui.QBrush(fill))
        # ribs: the stations and the intermediate ribs of each panel
        for index, row in enumerate(rows):
            a, b = stations[index], stations[index + 1]
            for k in range(row["ribs"] + 1):
                t = k / float(row["ribs"] + 1)
                y = a[0] + (b[0] - a[0]) * t
                if outline is None:
                    x = a[2] + (b[2] - a[2]) * t
                    c = a[3] + (b[3] - a[3]) * t
                else:
                    x, c = outline[1](y), outline[0](y)
                self.scene.addLine(QtCore.QLineF(point(y, x), point(y, x + c)), thin if k else edge)
        tip = stations[-1]
        self.scene.addLine(QtCore.QLineF(point(tip[0], tip[2]), point(tip[0], tip[2] + tip[3])), edge)
        self.scene.setSceneRect(self.scene.itemsBoundingRect().adjusted(-10, -10, 10, 10))
        self.view.fitInView(self.scene.sceneRect(), QtCore.Qt.KeepAspectRatio)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.scene.items():
            self.view.fitInView(self.scene.sceneRect(), QtCore.Qt.KeepAspectRatio)

    # ------------------------------------------------------------------ result
    def spec(self):
        """What ``wizardBuild.buildWing`` needs: ``rows``, ``profile``, ``name``,
        ``planform``: None for the table (the wing is the polyline through its
        stations), the shape for the elliptical tab (the edges are redrawn as arcs)."""
        elliptic = self.isElliptic()
        return {
            "rows": self.ellipticRows() if elliptic else self.rows(),
            "profile": self.profileEdit.text().strip() or None,
            "name": self.nameEdit.text().strip() or None,
            "planform": self.shapeCombo.currentData() if elliptic else None,
            "role": self.roleCombo.currentData() if self.roleCombo.currentData() != "wing" else None,
            "placement": self.placement,
        }

    def accept(self):
        problem = self.error()
        if problem:
            QtWidgets.QMessageBox.warning(self, translate("WingWizard", "Wing wizard"), problem)
            return  # stay open: nothing is created from a wrong table
        self.remember()
        super().accept()
