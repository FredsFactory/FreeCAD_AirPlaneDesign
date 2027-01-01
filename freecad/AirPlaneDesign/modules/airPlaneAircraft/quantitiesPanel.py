"""The quantities of the model in a table (roadmap 8.7.4): it follows every change of the model (recompute, undo, redo) without writing anything;
the mass and the static margin are kept on the plane (one undo step); CSV export."""

__title__ = "AirPlaneDesign - quantities window"

import os

import FreeCAD
from PySide import QtCore, QtWidgets

from freecad.AirPlaneDesign.i18n import QT_TRANSLATE_NOOP, translate
from freecad.AirPlaneDesign.paths import ICONS_DIR

from . import modelQuantities as MQ


class QuantitiesPanel(QtWidgets.QWidget):
    def __init__(self, plane, parent=None):
        super().__init__(parent)
        self.plane = plane
        layout = QtWidgets.QVBoxLayout(self)
        form = QtWidgets.QHBoxLayout()
        self.mass, self.margin = QtWidgets.QLineEdit(), QtWidgets.QLineEdit()
        for text, edit in ((QT_TRANSLATE_NOOP("Aircraft", "Mass (g):"), self.mass), (QT_TRANSLATE_NOOP("Aircraft", "Static margin (%):"), self.margin)):
            form.addWidget(QtWidgets.QLabel(translate("Aircraft", text)))
            form.addWidget(edit)
            edit.editingFinished.connect(self._onData)
        layout.addLayout(form)
        self.table = QtWidgets.QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels([translate("Aircraft", "Quantity"), translate("Aircraft", "Value"), translate("Aircraft", "Unit")])
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QtWidgets.QHeaderView.Stretch)
        header.setSectionResizeMode(1, QtWidgets.QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QtWidgets.QHeaderView.ResizeToContents)
        layout.addWidget(self.table, 1)
        note = QtWidgets.QLabel(translate("Aircraft", "The neutral point is an estimate from the wing and the tail alone: balance a little ahead for a first flight."))
        note.setWordWrap(True)
        layout.addWidget(note)
        self.button = QtWidgets.QPushButton(translate("Aircraft", "Export to CSV..."))
        self.button.setAutoDefault(False)
        self.button.clicked.connect(lambda _c=False: self.askExport())
        layout.addWidget(self.button)
        self.message = QtWidgets.QLabel()
        self.message.setWordWrap(True)
        layout.addWidget(self.message)
        self.timer = QtCore.QTimer(self)  # several recomputes in a row: one reading
        self.timer.setSingleShot(True)
        self.timer.setInterval(200)
        self.timer.timeout.connect(self.load)
        self.load()

    def load(self):
        try:
            mass, margin = MQ.modelData(self.plane)
            rows = MQ.table(MQ.modelQuantities(self.plane))
        except (ValueError, ReferenceError, RuntimeError) as exc:  # no wing, or the plane is being removed
            self.table.setRowCount(0)
            self.message.setText(str(exc))
            return
        self.message.setText("")
        if not self.mass.hasFocus():
            self.mass.setText("" if mass is None else "%g" % mass)
        if not self.margin.hasFocus():
            self.margin.setText("%g" % margin)
        self.table.setRowCount(len(rows))
        self.table.clearSpans()
        for r, (group, name, value, unit) in enumerate(rows):
            if name is None:  # a title row
                item = QtWidgets.QTableWidgetItem(group)
                font = item.font()
                font.setBold(True)
                item.setFont(font)
                self.table.setItem(r, 0, item)
                self.table.setSpan(r, 0, 1, 3)
                continue
            for c, text in enumerate((name, value, unit)):
                item = QtWidgets.QTableWidgetItem(text)
                if c == 1:
                    item.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.table.setItem(r, c, item)

    def _onData(self):
        try:
            text = self.mass.text().strip().replace(",", ".")
            MQ.setModelData(self.plane, float(text) if text else 0.0, float(self.margin.text().replace(",", ".")))
        except ValueError as exc:
            self.message.setText(str(exc))
            return
        self.load()

    def askExport(self):
        start = os.path.splitext(self.plane.Document.FileName)[0] + "_quantities.csv" if self.plane.Document.FileName else "quantities.csv"
        path, _filter = QtWidgets.QFileDialog.getSaveFileName(self, translate("Aircraft", "Export to CSV..."), start, "*.csv")
        if path:
            self.export(path)

    def export(self, path):
        try:
            self.message.setText(MQ.exportCsv(self.plane, path))
        except ValueError as exc:
            self.message.setText(str(exc))


class _Watch:
    def __init__(self, panel):
        self.panel = panel

    def _later(self, *_args):
        try:
            self.panel.timer.start()
        except RuntimeError:  # the window is gone
            pass

    slotRecomputedDocument = slotUndoDocument = slotRedoDocument = _later


_window = {"dialog": None}


def show(plane, parent=None):
    """The window of the quantities of ``plane``, not modal, one at a time."""
    old = _window["dialog"]
    if old is not None:
        try:
            old.close()
        except RuntimeError:
            pass
    if parent is None and FreeCAD.GuiUp:
        import FreeCADGui

        parent = FreeCADGui.getMainWindow()
    dialog = QtWidgets.QDialog(parent)
    dialog.setWindowTitle(translate("Aircraft", "Quantities of the model") + " - " + plane.Label)
    dialog.setWindowModality(QtCore.Qt.NonModal)
    layout = QtWidgets.QVBoxLayout(dialog)
    layout.setContentsMargins(0, 0, 0, 0)
    panel = QuantitiesPanel(plane)
    layout.addWidget(panel)
    close = QtWidgets.QPushButton(translate("Aircraft", "Close"))
    close.setAutoDefault(False)
    close.clicked.connect(dialog.close)
    layout.addWidget(close)
    watch = _Watch(panel)
    FreeCAD.addDocumentObserver(watch)
    dialog.finished.connect(lambda _r=0: FreeCAD.removeDocumentObserver(watch))
    dialog.resize(440, 640)
    dialog.show()
    _window["dialog"] = dialog
    return dialog


def planeFor(doc, selection=()):
    """The plane of the selection, else the only (first) plane of the document; ``ValueError`` when there is none."""
    from freecad.AirPlaneDesign.modules.airPlanePlans import planImages as PI

    planes = [p for p in (o if PI.isPlane(o) else PI.planeOf(o) for o in selection) if p is not None] or [o for o in doc.Objects if PI.isPlane(o)]
    if not planes:
        raise ValueError(translate("Aircraft", "there is no aircraft in the document"))
    return planes[0]


class CommandQuantities:
    def GetResources(self):
        return {"Pixmap": os.path.join(ICONS_DIR, "quantities.svg"), "MenuText": QT_TRANSLATE_NOOP("airPlaneDesignQuantities", "Quantities of the model..."),
                "ToolTip": QT_TRANSLATE_NOOP("airPlaneDesignQuantities", "Areas, tail volumes, centre of gravity and wing loading of the aircraft")}

    def IsActive(self):
        return FreeCAD.ActiveDocument is not None

    def Activated(self):
        import FreeCADGui

        try:
            show(planeFor(FreeCAD.ActiveDocument, FreeCADGui.Selection.getSelection()))
        except ValueError as exc:
            QtWidgets.QMessageBox.warning(FreeCADGui.getMainWindow(), translate("Aircraft", "Quantities of the model"), str(exc))


if FreeCAD.GuiUp:
    from freecad.AirPlaneDesign.live import register

    register("airPlaneDesignQuantities", CommandQuantities())
