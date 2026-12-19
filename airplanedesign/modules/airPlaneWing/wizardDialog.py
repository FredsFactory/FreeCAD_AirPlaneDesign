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

import math

from PySide import QtCore, QtGui, QtWidgets

from .wingCommon import PROFILE_DIR, os
from . import wizardBuild as WB

COLUMNS = (
    ("span", "Span"),
    ("root_chord", "Root chord"),
    ("tip_chord", "Tip chord"),
    ("sweep", "Sweep"),
    ("dihedral", "Dihedral"),
    ("twist", "Twist"),
    ("ribs", "Ribs"),
    ("cavity", "Cavity wall"),
)
TOOLTIPS = {
    "span": "Length of the panel along the span (mm)",
    "root_chord": "Chord at the root of the panel (mm). The first panel's is yours to set; the next ones start at the tip chord of the previous panel (shared rib)",
    "tip_chord": "Chord at the tip of the panel (mm)",
    "sweep": "Shift of the tip nose towards the rear, relative to the root nose of the panel (mm)",
    "dihedral": "Height gained over the span (mm)",
    "twist": "Twist at the tip, absolute, in degrees (negative = nose down, washout)",
    "ribs": "Ribs between the root rib and the tip rib of the panel",
    "cavity": "Wall thickness of a hollow panel (mm); empty = solid panel (needs a NACA profile with enough points)",
}
EXAMPLE_ROWS = [
    {"span": 400, "root_chord": 250, "tip_chord": 200, "sweep": 30, "dihedral": 0, "twist": 0, "ribs": 2},
    {"span": 300, "tip_chord": 150, "sweep": 40, "dihedral": 60, "twist": -2, "ribs": 1},
    {"span": 200, "tip_chord": 80, "sweep": 50, "dihedral": 80, "twist": -4, "ribs": 0},
]
NEW_ROW = {"span": 200, "tip_chord": 80, "sweep": 20, "dihedral": 0, "twist": 0, "ribs": 1}
DEFAULT_PROFILE = "NACA 2412"


def _fmt(value):
    """A number as text, without a useless ``.0``."""
    if value is None:
        return ""
    value = float(value)
    return str(int(value)) if value == int(value) else ("%.4g" % value)


class WizardDialog(QtWidgets.QDialog):
    """Create a wing: edit the panels in the table, look at the planform, press Create."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Wing wizard")
        self.resize(880, 640)
        self._loading = False

        outer = QtWidgets.QVBoxLayout(self)
        head = QtWidgets.QHBoxLayout()
        head.addWidget(QtWidgets.QLabel("Name"))
        self.nameEdit = QtWidgets.QLineEdit("Wing")
        head.addWidget(self.nameEdit, 1)
        head.addWidget(QtWidgets.QLabel("Profile"))
        self.profileEdit = QtWidgets.QLineEdit(DEFAULT_PROFILE)
        self.profileEdit.setToolTip("A NACA code (NACA 2412) or the path of a .dat file")
        head.addWidget(self.profileEdit, 2)
        self.browseButton = QtWidgets.QPushButton("...")
        self.browseButton.setFixedWidth(32)
        self.browseButton.clicked.connect(self.browseProfile)
        head.addWidget(self.browseButton)
        outer.addLayout(head)

        self.table = QtWidgets.QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels([label for _key, label in COLUMNS])
        for column, (key, _label) in enumerate(COLUMNS):
            self.table.horizontalHeaderItem(column).setToolTip(TOOLTIPS[key])
        self.table.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.Stretch)
        self.table.setMinimumHeight(170)
        self.table.itemChanged.connect(self._itemChanged)
        outer.addWidget(self.table)

        buttons = QtWidgets.QHBoxLayout()
        self.addButton = QtWidgets.QPushButton("+")
        self.addButton.setToolTip("Add a panel at the tip")
        self.removeButton = QtWidgets.QPushButton("-")
        self.removeButton.setToolTip("Remove the selected panel")
        self.exampleButton = QtWidgets.QPushButton("Fill with an example")
        self.addButton.clicked.connect(self.addRow)
        self.removeButton.clicked.connect(self.removeRow)
        self.exampleButton.clicked.connect(self.fillExample)
        for b in (self.addButton, self.removeButton, self.exampleButton):
            buttons.addWidget(b)
        buttons.addStretch(1)
        outer.addLayout(buttons)

        self.scene = QtWidgets.QGraphicsScene(self)
        self.view = QtWidgets.QGraphicsView(self.scene)
        self.view.setMinimumHeight(230)
        self.view.setRenderHint(QtGui.QPainter.Antialiasing)
        outer.addWidget(self.view, 1)
        self.readout = QtWidgets.QLabel("")
        self.readout.setWordWrap(True)
        outer.addWidget(self.readout)

        self.buttonBox = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel)
        self.buttonBox.button(QtWidgets.QDialogButtonBox.Ok).setText("Create")
        self.buttonBox.accepted.connect(self.accept)
        self.buttonBox.rejected.connect(self.reject)
        outer.addWidget(self.buttonBox)

        self.setRows(EXAMPLE_ROWS)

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

    def browseProfile(self):
        start = os.path.join(PROFILE_DIR, "naca")
        name, _filter = QtWidgets.QFileDialog.getOpenFileName(self, "Profile", start, "Profiles (*.dat)")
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
        """The first problem of the table (text), or None."""
        try:
            WB.normalizeRows(self.rows())
        except WB.WizardError as exc:
            return str(exc)
        if not self.profileEdit.text().strip():
            return "the profile is empty"
        return None

    def refresh(self):
        """Redraw the planform and the read-out from the table."""
        self.scene.clear()
        problem = self.error()
        if problem:
            self.readout.setText("<span style='color:#c0392b'>%s</span>" % problem)
            return
        rows = WB.normalizeRows(self.rows())
        stations = WB.stationsFromRows(rows)
        self._draw(rows, stations)
        area = WB.planformArea(rows)
        half_span = stations[-1][0]
        aspect = (2 * half_span) ** 2 / (2 * area)
        self.readout.setText(
            "Half span %.0f mm · root chord %.0f mm · tip chord %.0f mm · half-wing area %.1f dm² · aspect ratio %.2f · %d panel(s), %d rib(s)"
            % (half_span, stations[0][3], stations[-1][3], area / 1e4, aspect, len(rows), 1 + sum(r["ribs"] + 1 for r in rows))
        )

    def _draw(self, rows, stations):
        """Top view of the half wing: root on the left, span to the right, nose up."""
        width, height = 760.0, 200.0
        xs = [x for _y, _z, x, _c in stations] + [x + c for _y, _z, x, c in stations]
        extent_x = max(max(xs) - min(min(xs), 0.0), 1.0)
        scale = min(width / max(stations[-1][0], 1.0), height / extent_x)
        x0 = min(min(xs), 0.0)
        text = self.palette().color(QtGui.QPalette.WindowText)
        fill = QtGui.QColor(text)
        fill.setAlpha(40)
        outline = QtGui.QPen(text)
        outline.setWidthF(1.6)
        thin = QtGui.QPen(text)
        thin.setWidthF(0.6)

        def point(y, x):
            return QtCore.QPointF(y * scale, (x - x0) * scale)

        top = [point(y, x) for y, _z, x, _c in stations]
        bottom = [point(y, x + c) for y, _z, x, c in stations]
        polygon = QtGui.QPolygonF(top + bottom[::-1])
        self.scene.addPolygon(polygon, outline, QtGui.QBrush(fill))
        # ribs: the stations and the intermediate ribs of each panel
        for index, row in enumerate(rows):
            a, b = stations[index], stations[index + 1]
            for k in range(row["ribs"] + 1):
                t = k / float(row["ribs"] + 1)
                y = a[0] + (b[0] - a[0]) * t
                x = a[2] + (b[2] - a[2]) * t
                c = a[3] + (b[3] - a[3]) * t
                self.scene.addLine(QtCore.QLineF(point(y, x), point(y, x + c)), thin if k else outline)
        tip = stations[-1]
        self.scene.addLine(QtCore.QLineF(point(tip[0], tip[2]), point(tip[0], tip[2] + tip[3])), outline)
        self.scene.setSceneRect(self.scene.itemsBoundingRect().adjusted(-10, -10, 10, 10))
        self.view.fitInView(self.scene.sceneRect(), QtCore.Qt.KeepAspectRatio)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.scene.items():
            self.view.fitInView(self.scene.sceneRect(), QtCore.Qt.KeepAspectRatio)

    # ------------------------------------------------------------------ result
    def spec(self):
        """What ``wizardBuild.buildWing`` needs: ``rows``, ``profile``, ``name``,
        ``planform`` (None here: the table is the wing)."""
        return {
            "rows": self.rows(),
            "profile": self.profileEdit.text().strip() or None,
            "name": self.nameEdit.text().strip() or None,
            "planform": None,
        }

    def accept(self):
        problem = self.error()
        if problem:
            QtWidgets.QMessageBox.warning(self, "Wing wizard", problem)
            return  # stay open: nothing is created from a wrong table
        super().accept()
