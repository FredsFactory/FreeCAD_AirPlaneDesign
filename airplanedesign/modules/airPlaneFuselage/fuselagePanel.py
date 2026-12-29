"""The **fuselage page** of the panel docked on the right (roadmap 8.7.4b; the panel is that of the wings, ``airPlaneWing.wingDock``, which shows
the page of what is selected): the list of the segments (what lies between two stations),
and the tabs *Quantities*, *Segment*, *Formers*, *Structure*, *Manufacturing*. Every change is one undo step and goes through the same code as
the facade. While it is shown, the fuselage has its handles in the 3D view and the segment chosen in the list is marked."""

__title__ = "AirPlaneDesign - fuselage panel"

import FreeCAD
from PySide import QtCore, QtWidgets

from airplanedesign.core import fuselage as F
from airplanedesign.i18n import QT_TRANSLATE_NOOP, translate
from airplanedesign.modules.airPlanePlans import planImages as PI

from . import assembly
from . import fuselageHandles as HANDLES
from . import fuselageObject as FO
from . import fuselageStructure as FS

SHAPE_NAMES = {"round": QT_TRANSLATE_NOOP("Fuselage", "Round"), "ellipse": QT_TRANSLATE_NOOP("Fuselage", "Ellipse"),
               "rectangle": QT_TRANSLATE_NOOP("Fuselage", "Rounded rectangle"), "outline": QT_TRANSLATE_NOOP("Fuselage", "Outline (.dat)")}
FIELD_NAMES = (("width", QT_TRANSLATE_NOOP("Fuselage", "Width")), ("height", QT_TRANSLATE_NOOP("Fuselage", "Height")),
               ("z", QT_TRANSLATE_NOOP("Fuselage", "Centre Z")), ("shape", QT_TRANSLATE_NOOP("Fuselage", "Shape")),
               ("corner_radius", QT_TRANSLATE_NOOP("Fuselage", "Corner")))
TABS = ("quantities", "segment", "formers", "structure", "manufacturing")


def _button(text, action, context="Fuselage"):
    button = QtWidgets.QPushButton(translate(context, text))
    button.setAutoDefault(False)
    button.clicked.connect(lambda _checked=False: action())
    return button


class FuselagePanel(QtWidgets.QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.obj = None
        self.tracer = None
        self._loading = False
        self.formersPanel = None

        outer = QtWidgets.QVBoxLayout(self)
        self.header = QtWidgets.QLabel("")
        self.header.setStyleSheet("font-weight: bold")
        outer.addWidget(self.header)
        split = QtWidgets.QSplitter(QtCore.Qt.Horizontal)
        split.setChildrenCollapsible(False)

        leftWidget = QtWidgets.QWidget()
        left = QtWidgets.QVBoxLayout(leftWidget)
        left.setContentsMargins(0, 0, 4, 0)
        self.list = QtWidgets.QListWidget()
        self.list.setMinimumWidth(125)
        self.list.currentRowChanged.connect(self._onRow)
        left.addWidget(self.list, 1)
        left.addWidget(self._legend())
        self.buttons = {}
        for key, text, action in (("insert", QT_TRANSLATE_NOOP("Fuselage", "Insert"), self.insertSegment),
                                  ("duplicate", QT_TRANSLATE_NOOP("Fuselage", "Duplicate"), self.duplicateSegment),
                                  ("delete", QT_TRANSLATE_NOOP("Fuselage", "Delete"), self.deleteSegment)):
            self.buttons[key] = _button(text, action)
            left.addWidget(self.buttons[key])
        split.addWidget(leftWidget)

        self.tabs = QtWidgets.QTabWidget()
        self.tabs.setStyleSheet("QTabWidget::tab-bar { alignment: left; }")
        self.pages = {}
        for key, title in zip(TABS, (QT_TRANSLATE_NOOP("Fuselage", "Quantities"), QT_TRANSLATE_NOOP("Fuselage", "Segment"),
                                     QT_TRANSLATE_NOOP("Fuselage", "Formers"), QT_TRANSLATE_NOOP("Fuselage", "Structure"),
                                     QT_TRANSLATE_NOOP("Fuselage", "Manufacturing"))):
            page = QtWidgets.QWidget()
            self.pages[key] = QtWidgets.QVBoxLayout(page)
            scroll = QtWidgets.QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setWidget(page)
            self.tabs.addTab(scroll, translate("Fuselage", title))
        split.addWidget(self.tabs)
        split.setStretchFactor(1, 4)
        split.setSizes([135, 400])
        outer.addWidget(split, 1)
        self.message = QtWidgets.QLabel("")
        self.message.setWordWrap(True)
        self.message.setStyleSheet("color: #b00020")
        outer.addWidget(self.message)

        self._quantitiesTab()
        self._segmentTab()
        self._formersTab()
        self._structureTab()
        self._manufacturingTab()
        self.tabs.setCurrentIndex(TABS.index("segment"))
        for edit in self.findChildren(QtWidgets.QLineEdit):
            edit.setMinimumWidth(40)  # the columns share the width of the dock instead of pushing it out of sight
        for combo in self.findChildren(QtWidgets.QComboBox):
            combo.setSizeAdjustPolicy(QtWidgets.QComboBox.AdjustToMinimumContentsLengthWithIcon)
            combo.setMinimumContentsLength(6)
        self.setMinimumWidth(520)

        self.timer = QtCore.QTimer(self)  # several recomputes in a row: one reading
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.load)
        FreeCAD.addDocumentObserver(self)

    # ------------------------------------------------------------------ the parts
    def _legend(self):
        box = QtWidgets.QGroupBox(translate("Fuselage", "Handles"))
        box.setCheckable(True)
        box.setChecked(HANDLES.shown())
        box.toggled.connect(self._showHandles)
        self.legend = box
        layout = QtWidgets.QVBoxLayout(box)
        layout.setContentsMargins(4, 2, 4, 2)
        layout.setSpacing(0)
        for color, text in ((HANDLES.WH.COLOR_LE, QT_TRANSLATE_NOOP("Fuselage", "Height")), (HANDLES.WH.COLOR_TE, QT_TRANSLATE_NOOP("Fuselage", "Width")),
                            (HANDLES.WH.COLOR_ORIGIN, QT_TRANSLATE_NOOP("Fuselage", "Move"))):
            label = QtWidgets.QLabel('<span style="color:#%02x%02x%02x">&#9679;</span> ' % tuple(int(round(255 * c)) for c in color) + translate("Fuselage", text))
            label.setToolTip(translate("Fuselage", "Right click on a ball: add or remove a station. Shift: one axis only. Escape: cancel the move."))
            layout.addWidget(label)
        self.outline = QtWidgets.QCheckBox(translate("Fuselage", "Outline"))
        self.outline.setToolTip(translate("Fuselage", "Show the outline in the 3D view"))
        self.outline.setChecked(HANDLES.outlineShown())
        self.outline.toggled.connect(self._showOutline)
        layout.addWidget(self.outline)
        return box

    def _quantitiesTab(self):
        layout = self.pages["quantities"]
        self.results = QtWidgets.QLabel("")
        self.results.setWordWrap(True)
        layout.addWidget(self.results)
        self.modelButton = _button(QT_TRANSLATE_NOOP("Aircraft", "Quantities of the model..."), self.openModelQuantities, "Aircraft")
        layout.addWidget(self.modelButton)
        layout.addStretch(1)

    def _segmentTab(self):
        layout = self.pages["segment"]
        grid = QtWidgets.QGridLayout()
        grid.addWidget(QtWidgets.QLabel(translate("Fuselage", "Length")), 0, 0)
        self.length = QtWidgets.QLineEdit()
        self.length.editingFinished.connect(lambda: self._onNumber("length", self.length))
        grid.addWidget(self.length, 0, 1, 1, 2)
        for c, text in enumerate((QT_TRANSLATE_NOOP("Fuselage", "Start"), QT_TRANSLATE_NOOP("Fuselage", "End")), 1):
            grid.addWidget(QtWidgets.QLabel(translate("Fuselage", text)), 1, c)
        self.edits = {}
        for r, (name, text) in enumerate(FIELD_NAMES, 2):
            grid.addWidget(QtWidgets.QLabel(translate("Fuselage", text)), r, 0)
            for c, end in enumerate(("start", "end"), 1):
                key = "%s_%s" % (end, name)
                if name == "shape":
                    widget = QtWidgets.QComboBox()
                    for value in F.SHAPES:
                        widget.addItem(translate("Fuselage", SHAPE_NAMES[value]), value)
                    widget.activated.connect(lambda index, k=key: self.setValue(k, F.SHAPES[index]))
                else:
                    widget = QtWidgets.QLineEdit()
                    widget.editingFinished.connect(lambda k=key, w=widget: self._onNumber(k, w))
                self.edits[key] = widget
                grid.addWidget(widget, r, c)
        layout.addLayout(grid)
        row = QtWidgets.QHBoxLayout()
        self.importEnd = QtWidgets.QComboBox()
        self.importEnd.addItem(translate("Fuselage", "Start"), "start")
        self.importEnd.addItem(translate("Fuselage", "End"), "end")
        row.addWidget(self.importEnd)
        row.addWidget(_button(QT_TRANSLATE_NOOP("Fuselage", "Import an outline..."), self.askOutline), 1)
        layout.addLayout(row)
        self.traceButton = _button(QT_TRANSLATE_NOOP("Fuselage", "Read the outlines on the plans..."), self.askTrace)
        layout.addWidget(self.traceButton)
        self.ruled = QtWidgets.QCheckBox(translate("Fuselage", "Straight lines between the stations"))
        self.ruled.toggled.connect(self._onRuled)
        layout.addWidget(self.ruled)
        layout.addStretch(1)

    def _formersTab(self):
        layout = self.pages["formers"]
        self.createButton = _button(QT_TRANSLATE_NOOP("Fuselage", "Create the formers and stringers"), self.createStructure)
        layout.addWidget(self.createButton)
        self.formersLayout = QtWidgets.QVBoxLayout()
        layout.addLayout(self.formersLayout, 1)

    def _structureTab(self):
        layout = self.pages["structure"]
        box = self.assembly = QtWidgets.QGroupBox(translate("Fuselage", "Wing and tail on the fuselage"))
        form = QtWidgets.QFormLayout(box)
        self.position = QtWidgets.QComboBox()
        for text, value in ((QT_TRANSLATE_NOOP("Fuselage", "As it is"), None), (QT_TRANSLATE_NOOP("Fuselage", "High"), "high"),
                            (QT_TRANSLATE_NOOP("Fuselage", "Middle"), "mid"), (QT_TRANSLATE_NOOP("Fuselage", "Low"), "low")):
            self.position.addItem(translate("Fuselage", text), value)
        form.addRow(translate("Fuselage", "Wing:"), self.position)
        self.tail = QtWidgets.QCheckBox(translate("Fuselage", "Rest the tail on it"))
        self.seats = QtWidgets.QCheckBox(translate("Fuselage", "Cut the seats"))
        self.seats.setChecked(True)
        form.addRow(self.tail)
        form.addRow(self.seats)
        form.addRow(_button(QT_TRANSLATE_NOOP("Fuselage", "Assemble"), self.assemble))
        layout.addWidget(box)
        layout.addStretch(1)

    def _manufacturingTab(self):
        layout = self.pages["manufacturing"]
        hint = QtWidgets.QLabel(translate("Fuselage", "Traditional build: the formers as DXF files at 1:1 and the list of the parts."))
        hint.setWordWrap(True)
        layout.addWidget(hint)
        self.exportButton = _button(QT_TRANSLATE_NOOP("Fuselage", "Write the DXF files"), self.export)
        layout.addWidget(self.exportButton)
        layout.addStretch(1)

    # ------------------------------------------------------------------ showing
    def alive(self):
        try:
            return self.obj is not None and self.obj.Document is not None and self.obj.Document.getObject(self.obj.Name) is not None
        except (ReferenceError, RuntimeError):
            return False

    def showFuselage(self, obj, tab=None):
        if obj is not self.obj:
            self.obj = obj
            self.list.setCurrentRow(-1)
        if tab is not None:
            self.tabs.setCurrentIndex(TABS.index(tab))
        self.load()

    def currentSegment(self):
        return self.list.currentRow()

    def load(self):
        if not self.alive():
            self.obj = None
            self.header.setText(translate("Fuselage", "No fuselage selected"))
            self.list.clear()
            self.tabs.setEnabled(False)
            self._dropFormers()
            HANDLES.clear()
            return
        self.tabs.setEnabled(True)
        self._loading = True
        stations = FO.stationsOf(self.obj)
        segments = F.segmentsOf(stations)
        row = min(max(self.list.currentRow(), 0), len(segments) - 1)
        self.header.setText(translate("Fuselage", "%s: %d segments") % (self.obj.Label, len(segments)))
        self.list.clear()
        for i, s in enumerate(segments):
            self.list.addItem(translate("Fuselage", "%d: %.0f mm") % (i + 1, s["length"]))
        self.list.setCurrentRow(row)
        self.ruled.setChecked(bool(self.obj.Ruled))
        self.results.setText(translate("Fuselage", "Length %.0f mm, volume %.2f dm³, wetted area %.1f dm²")
                             % (float(self.obj.FuselageLength), self.obj.FuselageVolume.Value / 1e6, self.obj.WettedArea.Value / 1e4))
        plane = PI.planeOf(self.obj)
        self.assembly.setVisible(plane is not None)
        self.modelButton.setVisible(plane is not None)
        self._loading = False
        self._loadSegment()
        self._loadFormers()
        self._syncHandles()

    def _loadSegment(self):
        if not self.alive():
            return
        segments = F.segmentsOf(FO.stationsOf(self.obj))
        i = self.currentSegment()
        if not 0 <= i < len(segments):
            return
        self._loading = True
        segment = segments[i]
        self.length.setText("%g" % round(segment["length"], 2))
        for key, widget in self.edits.items():
            if isinstance(widget, QtWidgets.QComboBox):
                widget.setCurrentIndex(F.SHAPES.index(segment[key]))
            else:
                widget.setText("%g" % round(segment[key], 2))
        self._loading = False

    def _loadFormers(self):
        structure = FS.structureOf(self.obj)
        self.createButton.setVisible(structure is None)
        self.exportButton.setEnabled(structure is not None)
        if structure is None:
            self._dropFormers()
        elif self.formersPanel is None or self.formersPanel.obj is not structure:
            from .structurePanel import StructurePanel

            self._dropFormers()
            self.formersPanel = StructurePanel(structure)
            self.formersPanel.buttons["export"].hide()  # it is in the Manufacturing tab
            for line in self.formersPanel.findChildren(QtWidgets.QLineEdit):
                line.setMinimumWidth(40)
            self.formersLayout.addWidget(self.formersPanel)
        else:
            self.formersPanel.load()

    def _dropFormers(self):
        if self.formersPanel is not None:
            self.formersLayout.removeWidget(self.formersPanel)
            self.formersPanel.setParent(None)
            self.formersPanel.deleteLater()
            self.formersPanel = None

    def _syncHandles(self):
        if self.tracer is not None or not self.isVisible() or not self.alive():
            return
        HANDLES.sync(self.obj, changed=self.later, refused=self.message.setText)
        if HANDLES.current() is not None:
            HANDLES.current().select(self.currentSegment())

    def later(self):
        """Read the fuselage again once the running signal is over."""
        try:
            self.timer.start(0)
        except RuntimeError:  # the panel is gone
            pass

    # ------------------------------------------------------------------ what the document tells
    def _changed(self, doc):
        if self.obj is not None and (not self.alive() or doc is self.obj.Document):
            self.later()

    def slotRecomputedDocument(self, doc):
        self._changed(doc)

    slotUndoDocument = slotRedoDocument = slotRecomputedDocument

    def slotDeletedObject(self, obj):
        if obj is self.obj:
            HANDLES.clear()
            self.obj = None
            self.later()

    def slotDeletedDocument(self, doc):
        if self.obj is not None and self.obj.Document is doc:
            HANDLES.clear()
            self.obj = None
            self.later()

    def showEvent(self, event):
        super().showEvent(event)
        self.later()

    def hideEvent(self, event):
        HANDLES.clear()
        super().hideEvent(event)

    def shutdown(self):
        HANDLES.clear()
        try:
            FreeCAD.removeDocumentObserver(self)
        except Exception:  # noqa: BLE001
            pass

    # ------------------------------------------------------------------ edits
    def _attempt(self, action, *arguments):
        """Run a change; a refused one is explained, and the panel shows what the fuselage holds."""
        self.message.setText("")
        try:
            action(*arguments)
        except ValueError as exc:
            self.message.setText(str(exc))
        self.later()

    def setValue(self, key, value):
        if self._loading or not self.alive():
            return
        i = self.currentSegment()
        if F.segmentsOf(FO.stationsOf(self.obj))[i][key] != value:
            self._attempt(FO.editSegments, self.obj, F.setSegment, i, key, value)

    def _onNumber(self, key, widget):
        if self._loading or not self.alive():
            return
        try:
            value = float(widget.text().replace(",", "."))
        except ValueError:
            self.message.setText(translate("Fuselage", "'%s' is not a number") % widget.text())
            self.later()
            return
        shown = F.segmentsOf(FO.stationsOf(self.obj))[self.currentSegment()][key]
        if abs(value - round(shown, 2)) > 1e-9:  # the field only holds two decimals: leaving it must not round the model
            self.setValue(key, value)

    def _onRuled(self, value):
        if not self._loading and self.alive():
            self._attempt(FO.setStations, self.obj, None, value)

    def _onRow(self, _row):
        if not self._loading:
            self._loadSegment()
            if HANDLES.current() is not None:
                HANDLES.current().select(self.currentSegment())

    def insertSegment(self):
        self._attempt(FO.editSegments, self.obj, F.splitSegment, self.currentSegment())

    def duplicateSegment(self):
        self._attempt(FO.editSegments, self.obj, F.duplicateSegment, self.currentSegment())

    def deleteSegment(self):
        self._attempt(FO.editSegments, self.obj, F.removeSegment, self.currentSegment())

    def importOutline(self, end, path):
        try:
            with open(path, encoding="utf-8", errors="replace") as handle:
                outline = F.parseOutline(handle.read())
        except (OSError, ValueError) as exc:
            self.message.setText(str(exc))
            return
        stations = FO.stationsOf(self.obj)
        stations[self.currentSegment() + (1 if end == "end" else 0)].update(shape="outline", outline=outline)
        self._attempt(FO.setStations, self.obj, stations)

    def askOutline(self):
        path, _filter = QtWidgets.QFileDialog.getOpenFileName(self, translate("Fuselage", "Import an outline..."), "", "*.dat *.txt")
        if path:
            self.importOutline(self.importEnd.currentData(), path)

    def askTrace(self):
        count, ok = QtWidgets.QInputDialog.getInt(self, translate("Fuselage", "Read the outlines on the plans..."), translate("Fuselage", "Points on each line:"), 10, 3, 30)
        if ok:
            self.trace(count)

    def trace(self, count):
        import FreeCADGui

        from . import fuselageTrace

        def back():
            self.tracer = None
            self.load()

        try:
            view = FreeCADGui.getDocument(self.obj.Document.Name).ActiveView
            self.tracer = fuselageTrace.FuselageTracer(view, self.obj, count, finished=back, main=FreeCADGui.getMainWindow())
        except ValueError as exc:
            self.message.setText(str(exc))
            return
        HANDLES.clear()  # a click on the plans must not take a ball

    def createStructure(self):
        self._attempt(FS.createStructure, self.obj)

    def assemble(self):
        self._attempt(assembly.assemble, PI.planeOf(self.obj), self.position.currentData(), self.tail.isChecked(), self.seats.isChecked())

    def export(self):
        structure = FS.structureOf(self.obj)
        folder = None
        if not (structure.ExportFolder or structure.Document.FileName):
            folder = QtWidgets.QFileDialog.getExistingDirectory(self, translate("Fuselage", "Write the DXF files"))
            if not folder:
                return
        try:
            self.message.setText("\n".join(FS.exportStructure(structure, folder)))
        except ValueError as exc:
            self.message.setText(str(exc))

    def openModelQuantities(self):
        from airplanedesign.modules.airPlaneAircraft import quantitiesPanel

        quantitiesPanel.show(PI.planeOf(self.obj))

    def _showHandles(self, value):
        HANDLES.setShown(value)
        self._syncHandles()

    def _showOutline(self, value):
        HANDLES.setOutlineShown(value)
        self._syncHandles()


def current():
    """The fuselage page of the panel, or None."""
    from airplanedesign.modules.airPlaneWing import wingDock

    dock = wingDock.current()
    return None if dock is None else dock.fuselagePanel


def show(obj, tab=None):
    """Show the panel (the one of the wings, docked on the right) on the fuselage ``obj``; returns its fuselage page."""
    from airplanedesign.modules.airPlaneWing import wingDock

    dock = wingDock.showDock()
    dock.showFuselage(obj, tab)
    return dock.fuselagePanel
