"""The station table of a fuselage (roadmap 8.7.1): one row per station; each change is one undo step. In FreeCAD it is shown in a window that does not block the 3D view."""

__title__ = "AirPlaneDesign - fuselage panel"

import FreeCAD
from PySide import QtCore, QtWidgets

from airplanedesign.core import fuselage as F
from airplanedesign.i18n import QT_TRANSLATE_NOOP, translate
from airplanedesign.modules.airPlanePlans import planImages as PI

from . import assembly
from . import fuselageHandles
from . import fuselageObject as FO

# (column title, key of the station)
COLUMNS = ((QT_TRANSLATE_NOOP("Fuselage", "From nose"), "x"), (QT_TRANSLATE_NOOP("Fuselage", "Width"), "width"), (QT_TRANSLATE_NOOP("Fuselage", "Height"), "height"),
           (QT_TRANSLATE_NOOP("Fuselage", "Centre Z"), "z"), (QT_TRANSLATE_NOOP("Fuselage", "Shape"), "shape"), (QT_TRANSLATE_NOOP("Fuselage", "Corner"), "corner_radius"))
SHAPE_NAMES = {"round": QT_TRANSLATE_NOOP("Fuselage", "Round"), "ellipse": QT_TRANSLATE_NOOP("Fuselage", "Ellipse"),
               "rectangle": QT_TRANSLATE_NOOP("Fuselage", "Rounded rectangle"), "outline": QT_TRANSLATE_NOOP("Fuselage", "Outline (.dat)")}


class FuselagePanel(QtWidgets.QWidget):
    def __init__(self, obj, parent=None):
        super().__init__(parent)
        self.obj = obj
        self.setWindowTitle(translate("Fuselage", "Fuselage"))
        layout = QtWidgets.QVBoxLayout(self)
        hint = QtWidgets.QLabel(translate("Fuselage", "One row per station, from the nose to the tail (mm). A width and height of 0 at an end make a point. Each change is one undo step."))
        hint.setWordWrap(True)
        layout.addWidget(hint)
        self.table = QtWidgets.QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels([translate("Fuselage", title) for title, _key in COLUMNS])
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QtWidgets.QHeaderView.Stretch)
        header.setSectionResizeMode([key for _title, key in COLUMNS].index("shape"), QtWidgets.QHeaderView.ResizeToContents)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.itemChanged.connect(self._onItem)
        layout.addWidget(self.table, 1)
        buttons = QtWidgets.QHBoxLayout()
        self.buttons = {}
        for key, text, action in (("add", QT_TRANSLATE_NOOP("Fuselage", "Add a station"), self.addStation),
                                  ("remove", QT_TRANSLATE_NOOP("Fuselage", "Remove"), self.removeStation),
                                  ("outline", QT_TRANSLATE_NOOP("Fuselage", "Import an outline..."), self.askOutline)):
            button = QtWidgets.QPushButton(translate("Fuselage", text))
            button.setAutoDefault(False)
            button.clicked.connect(lambda _c=False, run=action: run())
            self.buttons[key] = button
            buttons.addWidget(button)
        layout.addLayout(buttons)
        trace = QtWidgets.QPushButton(translate("Fuselage", "Read the outlines on the plans..."))
        trace.setAutoDefault(False)
        trace.clicked.connect(lambda _c=False: self.askTrace())
        self.buttons["trace"] = trace
        layout.addWidget(trace)
        self.tracer = None
        self.handles = QtWidgets.QCheckBox(translate("Fuselage", "Handles in the 3D view (right click on one: add or remove a station)"))
        self.handles.setChecked(fuselageHandles.shown())
        self.handles.toggled.connect(self._onHandles)
        layout.addWidget(self.handles)
        self.outline = QtWidgets.QCheckBox(translate("Fuselage", "Show the outline in the 3D view"))
        self.outline.setChecked(fuselageHandles.outlineShown())
        self.outline.toggled.connect(self._onOutline)
        layout.addWidget(self.outline)
        self.ruled = QtWidgets.QCheckBox(translate("Fuselage", "Straight lines between the stations"))
        self.ruled.toggled.connect(lambda value: self.apply(ruled=value))
        layout.addWidget(self.ruled)
        self.assembly = QtWidgets.QGroupBox(translate("Fuselage", "Wing and tail on the fuselage"))
        row = QtWidgets.QHBoxLayout(self.assembly)
        row.addWidget(QtWidgets.QLabel(translate("Fuselage", "Wing:")))
        self.position = QtWidgets.QComboBox()
        for text, value in ((QT_TRANSLATE_NOOP("Fuselage", "As it is"), None), (QT_TRANSLATE_NOOP("Fuselage", "High"), "high"),
                            (QT_TRANSLATE_NOOP("Fuselage", "Middle"), "mid"), (QT_TRANSLATE_NOOP("Fuselage", "Low"), "low")):
            self.position.addItem(translate("Fuselage", text), value)
        row.addWidget(self.position)
        self.tail = QtWidgets.QCheckBox(translate("Fuselage", "Rest the tail on it"))
        self.seats = QtWidgets.QCheckBox(translate("Fuselage", "Cut the seats"))
        self.seats.setChecked(True)
        row.addWidget(self.tail)
        row.addWidget(self.seats)
        button = QtWidgets.QPushButton(translate("Fuselage", "Assemble"))
        button.setAutoDefault(False)
        button.clicked.connect(lambda _c=False: self.assemble())
        self.buttons["assemble"] = button
        row.addWidget(button)
        layout.addWidget(self.assembly)
        structure = QtWidgets.QPushButton(translate("Fuselage", "Structure (formers and stringers)..."))
        structure.setAutoDefault(False)
        structure.clicked.connect(lambda _c=False: self.openStructure())
        self.buttons["structure"] = structure
        layout.addWidget(structure)
        self.results = QtWidgets.QLabel()
        self.results.setWordWrap(True)
        layout.addWidget(self.results)
        self.message = QtWidgets.QLabel()
        self.message.setWordWrap(True)
        self.message.setStyleSheet("color: #b00020")
        layout.addWidget(self.message)
        self.load()

    def load(self):
        stations = FO.stationsOf(self.obj)
        row = self.table.currentRow()
        self.table.blockSignals(True)
        self.ruled.blockSignals(True)
        self.table.setRowCount(len(stations))
        for r, s in enumerate(stations):
            for c, (_title, key) in enumerate(COLUMNS):
                if key == "shape":
                    combo = QtWidgets.QComboBox()
                    for value in F.SHAPES:
                        combo.addItem(translate("Fuselage", SHAPE_NAMES[value]), value)
                    combo.setCurrentIndex(F.SHAPES.index(s["shape"]))
                    combo.activated.connect(lambda index, r=r: self.setValue(r, "shape", F.SHAPES[index]))
                    self.table.setCellWidget(r, c, combo)
                else:
                    self.table.setItem(r, c, QtWidgets.QTableWidgetItem("%g" % round(s[key], 2)))
        if 0 <= row < len(stations):
            self.table.setCurrentCell(row, 0)
        self.ruled.setChecked(bool(self.obj.Ruled))
        self.assembly.setVisible(PI.planeOf(self.obj) is not None)
        self.table.blockSignals(False)
        self.ruled.blockSignals(False)
        self.results.setText(translate("Fuselage", "Length %.0f mm, volume %.2f dm³, wetted area %.1f dm²")
                             % (float(self.obj.FuselageLength), self.obj.FuselageVolume.Value / 1e6, self.obj.WettedArea.Value / 1e4))
        if self.tracer is None:
            fuselageHandles.sync(self.obj, changed=self.later, refused=self.showMessage)

    def showMessage(self, text):
        self.message.setText(text)

    def later(self):
        """Reload once the running signal is over; nothing happens if the window is gone."""
        QtCore.QTimer.singleShot(0, self._reload)

    def _reload(self):
        try:
            if self.isVisible() and FreeCAD.listDocuments().get(self.obj.Document.Name) is not None:
                self.load()
        except (RuntimeError, ReferenceError):  # the widget or the fuselage is deleted
            fuselageHandles.clear()

    def _onOutline(self, value):
        fuselageHandles.setOutlineShown(value)
        fuselageHandles.sync(self.obj, changed=self.later, refused=self.showMessage)

    def _onHandles(self, value):
        fuselageHandles.setShown(value)
        fuselageHandles.sync(self.obj, changed=self.later, refused=self.showMessage)

    def apply(self, stations=None, ruled=None):
        """Write to the fuselage; a refused change is explained and the table shows again what the object holds."""
        try:
            FO.setStations(self.obj, stations, ruled)
            self.message.setText("")
        except ValueError as exc:
            self.message.setText(str(exc))
        # later: this may run inside a signal of a cell the reload replaces
        QtCore.QTimer.singleShot(0, self.load)

    def setValue(self, row, key, value):
        stations = FO.stationsOf(self.obj)
        stations[row][key] = value
        if stations[row]["shape"] == "round" and key == "height":
            stations[row]["width"] = value
        self.apply(stations)

    def _onItem(self, item):
        try:
            value = float(item.text().replace(",", "."))
        except ValueError:
            self.message.setText(translate("Fuselage", "'%s' is not a number") % item.text())
            QtCore.QTimer.singleShot(0, self.load)
            return
        self.setValue(item.row(), COLUMNS[item.column()][1], value)

    def addStation(self):
        """A new station half way to the next one (to the previous one after the last), with the mean size of its neighbours."""
        self.apply(F.insertedStation(FO.stationsOf(self.obj), self.table.currentRow()))

    def removeStation(self):
        stations = FO.stationsOf(self.obj)
        i = self.table.currentRow()
        if i < 0:
            self.message.setText(translate("Fuselage", "Select a station first."))
            return
        del stations[i]
        self.apply(stations)

    def importOutline(self, row, path):
        try:
            with open(path, encoding="utf-8", errors="replace") as handle:
                outline = F.parseOutline(handle.read())
        except (OSError, ValueError) as exc:
            self.message.setText(str(exc))
            return
        stations = FO.stationsOf(self.obj)
        stations[row].update(shape="outline", outline=outline)
        self.apply(stations)

    def openStructure(self):
        """The window of the structure, made first when the fuselage has none."""
        from . import fuselageStructure as FS
        from . import structurePanel

        try:
            obj = FS.structureOf(self.obj) or FS.createStructure(self.obj)
        except ValueError as exc:
            self.message.setText(str(exc))
            return
        structurePanel.show(obj)

    def assemble(self):
        try:
            assembly.assemble(PI.planeOf(self.obj), self.position.currentData(), self.tail.isChecked(), self.seats.isChecked())
            self.message.setText("")
        except ValueError as exc:
            self.message.setText(str(exc))
        self.load()

    def askTrace(self):
        count, ok = QtWidgets.QInputDialog.getInt(self, translate("Fuselage", "Read the outlines on the plans..."), translate("Fuselage", "Points on each line:"), 10, 3, 30)
        if ok:
            self.trace(count)

    def trace(self, count):
        """Hide the window while the points are clicked in the 3D view; it comes back after Validate or Cancel."""
        import FreeCADGui

        from . import fuselageTrace

        window = self.window()

        def back():
            self.tracer = None
            window.show()
            self.load()

        try:
            view = FreeCADGui.getDocument(self.obj.Document.Name).ActiveView
            self.tracer = fuselageTrace.FuselageTracer(view, self.obj, count, finished=back, main=FreeCADGui.getMainWindow())
        except ValueError as exc:
            self.message.setText(str(exc))
            return
        fuselageHandles.clear()  # a click on the plans must not take a ball
        window.hide()

    def askOutline(self):
        row = self.table.currentRow()
        if row < 0:
            self.message.setText(translate("Fuselage", "Select a station first."))
            return
        path, _filter = QtWidgets.QFileDialog.getOpenFileName(self, translate("Fuselage", "Import an outline..."), "", "*.dat *.txt")
        if path:
            self.importOutline(row, path)


class _Watch:
    """Keeps the table and the balls up to date after undo, redo or a change made elsewhere."""

    def __init__(self, panel):
        self.panel = panel

    def slotUndoDocument(self, _doc):
        self.panel.later()

    slotRedoDocument = slotUndoDocument

    def slotRecomputedDocument(self, _doc):
        self.panel.later()


_window = {"dialog": None}


def show(obj, parent=None):
    """The table of ``obj`` in a window of its own, not modal (the task pane is too narrow for its columns). One at a time; returns it."""
    old = _window["dialog"]
    if old is not None:
        try:
            old.close()
        except RuntimeError:  # already deleted by Qt
            pass
    if parent is None and FreeCAD.GuiUp:
        import FreeCADGui

        parent = FreeCADGui.getMainWindow()
    dialog = QtWidgets.QDialog(parent)
    dialog.setWindowTitle(translate("Fuselage", "Fuselage") + " - " + obj.Label)
    dialog.setWindowModality(QtCore.Qt.NonModal)
    layout = QtWidgets.QVBoxLayout(dialog)
    layout.setContentsMargins(0, 0, 0, 0)
    panel = FuselagePanel(obj)
    layout.addWidget(panel)
    watch = _Watch(panel)
    FreeCAD.addDocumentObserver(watch)

    def closed(_result=0):
        FreeCAD.removeDocumentObserver(watch)
        fuselageHandles.clear()

    dialog.finished.connect(closed)
    close = QtWidgets.QPushButton(translate("Fuselage", "Close"))
    close.setAutoDefault(False)  # Enter in a cell must not close the window
    close.clicked.connect(dialog.close)
    layout.addWidget(close)
    dialog.resize(680, 480)
    dialog.show()
    panel.load()  # now visible: the balls
    _window["dialog"] = dialog
    return dialog
