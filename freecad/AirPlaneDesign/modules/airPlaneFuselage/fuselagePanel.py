"""The **fuselage page** of the panel docked on the right (roadmap 8.7.4b; the panel is that of the wings, ``airPlaneWing.wingDock``, which shows
the page of what is selected): the list of the segments (what lies between two stations),
and the tabs *Quantities*, *Segment*, *Formers*, *Structure*, *Manufacturing*. Every change is one undo step and goes through the same code as
the facade. While it is shown, the fuselage has its handles in the 3D view and the segment chosen in the list is marked."""

__title__ = "AirPlaneDesign - fuselage panel"

import os

import FreeCAD
from PySide import QtCore, QtGui, QtWidgets

from freecad.AirPlaneDesign.core import fuselage as F
from freecad.AirPlaneDesign.i18n import QT_TRANSLATE_NOOP, translate
from freecad.AirPlaneDesign.modules.airPlanePlans import planImages as PI
from freecad.AirPlaneDesign.paths import ICONS_DIR

from . import assembly
from . import canopy as CANOPY
from . import formerView
from . import fuselageHandles as HANDLES
from . import fuselageObject as FO
from . import fuselageStructure as FS

SHAPE_NAMES = {"round": QT_TRANSLATE_NOOP("Fuselage", "Round"), "ellipse": QT_TRANSLATE_NOOP("Fuselage", "Ellipse"),
               "rectangle": QT_TRANSLATE_NOOP("Fuselage", "Rounded rectangle"), "outline": QT_TRANSLATE_NOOP("Fuselage", "Outline (.dat)")}
FIELD_NAMES = (("width", QT_TRANSLATE_NOOP("Fuselage", "Width")), ("height", QT_TRANSLATE_NOOP("Fuselage", "Height")),
               ("z", QT_TRANSLATE_NOOP("Fuselage", "Centre Z")), ("shape", QT_TRANSLATE_NOOP("Fuselage", "Shape")),
               ("corner_radius", QT_TRANSLATE_NOOP("Fuselage", "Corner")))
TABS = ("quantities", "segment", "formers", "structure", "manufacturing")
LIGHTENING_NAMES = {"none": QT_TRANSLATE_NOOP("Fuselage", "None"), "opening": QT_TRANSLATE_NOOP("Fuselage", "Central opening"),
                    "crossbars": QT_TRANSLATE_NOOP("Fuselage", "Opening with cross pieces"), "holes": QT_TRANSLATE_NOOP("Fuselage", "Round holes"),
                    "rectangle": QT_TRANSLATE_NOOP("Fuselage", "Rectangular passage")}
SECTION_NAMES = {"flat": QT_TRANSLATE_NOOP("Fuselage", "Flat"), "round": QT_TRANSLATE_NOOP("Fuselage", "Round")}
# (key, label) of the numbers of a former lightening, and which kinds use each
LIGHTENING_FIELDS = (("border", QT_TRANSLATE_NOOP("Fuselage", "Rim"), ("opening", "crossbars", "holes", "rectangle")),
                     ("bar_width", QT_TRANSLATE_NOOP("Fuselage", "Cross pieces"), ("crossbars",)),
                     ("hole_diameter", QT_TRANSLATE_NOOP("Fuselage", "Hole diameter"), ("holes",)),
                     ("passage_width", QT_TRANSLATE_NOOP("Fuselage", "Passage width"), ("rectangle",)),
                     ("passage_height", QT_TRANSLATE_NOOP("Fuselage", "Passage height"), ("rectangle",)))


REINFORCEMENT_NAMES = {"none": QT_TRANSLATE_NOOP("Fuselage", "None"), "doubler": QT_TRANSLATE_NOOP("Fuselage", "Doubler glued behind"),
                       "thick": QT_TRANSLATE_NOOP("Fuselage", "Thicker former")}
REINFORCEMENT_FIELDS = (("reinforcement_thickness", QT_TRANSLATE_NOOP("Fuselage", "Its thickness")), ("reinforcement_width", QT_TRANSLATE_NOOP("Fuselage", "Its width")))
MOTOR_FIELDS = (("holes_width", QT_TRANSLATE_NOOP("Fuselage", "Screws apart, across")), ("holes_height", QT_TRANSLATE_NOOP("Fuselage", "Screws apart, up")),
                ("screw_diameter", QT_TRANSLATE_NOOP("Fuselage", "Screw holes")), ("centre_hole", QT_TRANSLATE_NOOP("Fuselage", "Central hole")),
                ("holes_offset", QT_TRANSLATE_NOOP("Fuselage", "Motor axis height")))


def _button(text, action, context="Fuselage"):
    button = QtWidgets.QPushButton(translate(context, text))
    button.setAutoDefault(False)
    button.clicked.connect(lambda _checked=False: action())
    return button


def _toolButton(name, icon, text, tip, action):
    """A picture button as those of the structure of a wing."""
    button = QtWidgets.QToolButton()
    button.setObjectName(name)
    button.setText(text)
    button.setToolTip("%s\n%s" % (text, tip))
    button.setIcon(QtGui.QIcon(os.path.join(ICONS_DIR, "structure", icon + ".svg")))
    window = None
    if FreeCAD.GuiUp:
        import FreeCADGui

        window = FreeCADGui.getMainWindow()
    button.setIconSize(window.iconSize() if window is not None else QtCore.QSize(24, 24))
    button.setToolButtonStyle(QtCore.Qt.ToolButtonIconOnly)
    button.setAutoRaise(True)
    button.clicked.connect(lambda _checked=False: action())
    return button


class FuselagePanel(QtWidgets.QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.obj = None
        self.tracer = None
        self._loading = False
        self.currentFormer = None  # names of the former and stringer chosen in their lists
        self.currentStringer = None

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
        self.segmentFormerButton = _button(QT_TRANSLATE_NOOP("Fuselage", "Make a former"), self.makeSegmentFormer)
        self.segmentFormerButton.setToolTip(translate("Fuselage", "Make a former in the middle of the segment chosen in the list"))
        left.addWidget(self.segmentFormerButton)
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
        self.tabs.currentChanged.connect(lambda _index: self._syncHandles())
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
                            (HANDLES.WH.COLOR_ORIGIN, QT_TRANSLATE_NOOP("Fuselage", "Move")),
                            (HANDLES.COLOR_FORMER, QT_TRANSLATE_NOOP("Fuselage", "Former (tab Formers)"))):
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
        row = QtWidgets.QHBoxLayout()
        row.addWidget(QtWidgets.QLabel(translate("Fuselage", "Propeller spinner (mm)")))
        self.spinner = QtWidgets.QLineEdit()
        self.spinner.setToolTip(translate("Fuselage", "Length taken off the nose for the spinner, not part of the fuselage (0: none, a glider)"))
        self.spinner.editingFinished.connect(self._onSpinner)
        row.addWidget(self.spinner)
        layout.addLayout(row)
        row = QtWidgets.QHBoxLayout()
        row.addWidget(QtWidgets.QLabel(translate("Fuselage", "Spinner diameter (mm)")))
        self.spinnerDiameter = QtWidgets.QLineEdit()
        self.spinnerDiameter.setToolTip(translate("Fuselage", "Diameter of the back of the spinner (0: that of the fuselage there)"))
        self.spinnerDiameter.editingFinished.connect(self._onSpinnerDiameter)
        row.addWidget(self.spinnerDiameter)
        layout.addLayout(row)
        self.spinnerButton = _button(QT_TRANSLATE_NOOP("Fuselage", "Read the spinner on the plan..."), self.askSpinner)
        layout.addWidget(self.spinnerButton)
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
        self.proposeButton = _button(QT_TRANSLATE_NOOP("Fuselage", "Preposition the points on the plans..."), self.askProposal)
        layout.addWidget(self.proposeButton)
        self.ruled = QtWidgets.QCheckBox(translate("Fuselage", "Straight lines between the stations"))
        self.ruled.toggled.connect(self._onRuled)
        layout.addWidget(self.ruled)
        layout.addStretch(1)

    def _editors(self, form, rows, changed):
        """The fields ``rows`` = [(key, label, kind)] in ``form``; returns them by key. ``changed(key, value)`` on each edit."""
        out = {}
        for key, text, kind in rows:
            if isinstance(kind, dict):
                widget = QtWidgets.QComboBox()
                for value, name in kind.items():
                    widget.addItem(translate("Fuselage", name), value)
                widget.activated.connect(lambda _i, k=key, w=widget: changed(k, w.currentData()))
            elif kind is bool:
                widget = QtWidgets.QCheckBox()
                widget.clicked.connect(lambda value, k=key: changed(k, bool(value)))
            else:
                widget = QtWidgets.QLineEdit()
                widget.editingFinished.connect(lambda k=key, w=widget: self._typed(w, lambda value: changed(k, value)))
            out[key] = widget
            form.addRow(translate("Fuselage", text), widget)
        return out

    def _typed(self, widget, apply):
        if self._loading or not self.alive():
            return
        text = widget.text().replace(",", ".")
        if text == widget.property("shown"):
            return
        try:
            value = float(text)
        except ValueError:
            self.message.setText(translate("Fuselage", "'%s' is not a number") % widget.text())
            self.later()
            return
        widget.setProperty("shown", text)
        apply(value)

    def _fill(self, editors, values):
        for key, widget in editors.items():
            value = values.get(key)
            if isinstance(widget, QtWidgets.QComboBox):
                widget.setCurrentIndex(widget.findData(value))
            elif isinstance(widget, QtWidgets.QCheckBox):
                widget.setChecked(bool(value))
            else:
                text = "" if value is None else "%g" % round(value, 2)
                widget.setText(text)
                widget.setProperty("shown", text)

    def _onlyUsed(self, form, editors, values):
        """Show the numbers the chosen lightening uses."""
        for key, _text, kinds in LIGHTENING_FIELDS:
            used = values.get("lightening") in kinds
            editors[key].setVisible(used)
            form.labelForField(editors[key]).setVisible(used)

    def _formersTab(self):
        layout = self.pages["formers"]
        self.createButton = _button(QT_TRANSLATE_NOOP("Fuselage", "Create the formers and stringers"), self.createStructure)
        layout.addWidget(self.createButton)
        lightening = [("lightening", QT_TRANSLATE_NOOP("Fuselage", "Lightening"), LIGHTENING_NAMES)] + [(k, t, float) for k, t, _u in LIGHTENING_FIELDS]
        self.segmentBox = QtWidgets.QGroupBox()
        self.segmentForm = QtWidgets.QFormLayout(self.segmentBox)
        rows = [("count", QT_TRANSLATE_NOOP("Fuselage", "Formers between the ends"), float), ("thickness", QT_TRANSLATE_NOOP("Fuselage", "Thickness"), float)]
        self.segmentEdits = self._editors(self.segmentForm, rows + lightening, self.setSegmentValue)
        layout.addWidget(self.segmentBox)
        self.formerBox = QtWidgets.QGroupBox(translate("Fuselage", "Formers"))
        column = QtWidgets.QVBoxLayout(self.formerBox)
        toolbar = QtWidgets.QHBoxLayout()
        self.formerButtons = {}
        for key, icon, name, tip, action in (
                ("add", "add", QT_TRANSLATE_NOOP("Fuselage", "Add a former"), QT_TRANSLATE_NOOP("Fuselage", "Half way to the next one"), self.addFormer),
                ("duplicate", "duplicate", QT_TRANSLATE_NOOP("Fuselage", "Duplicate"), QT_TRANSLATE_NOOP("Fuselage", "A former with the same settings"), self.duplicateFormer),
                ("forward", "up", QT_TRANSLATE_NOOP("Fuselage", "Forward"), QT_TRANSLATE_NOOP("Fuselage", "Half way towards the nose"), lambda: self.moveFormer("forward")),
                ("back", "down", QT_TRANSLATE_NOOP("Fuselage", "Back"), QT_TRANSLATE_NOOP("Fuselage", "Half way towards the tail"), lambda: self.moveFormer("back")),
                ("leading", "front", QT_TRANSLATE_NOOP("Fuselage", "On the leading edge"), QT_TRANSLATE_NOOP("Fuselage", "Put the former on the leading edge of the wing"), lambda: self.formerToWing("leading")),
                ("trailing", "rear", QT_TRANSLATE_NOOP("Fuselage", "On the trailing edge"), QT_TRANSLATE_NOOP("Fuselage", "Put the former on the trailing edge of the wing"), lambda: self.formerToWing("trailing")),
                ("delete", "remove", QT_TRANSLATE_NOOP("Fuselage", "Delete"), QT_TRANSLATE_NOOP("Fuselage", "Delete the former"), self.deleteFormer)):
            if key == "delete":
                toolbar.addStretch(1)
            self.formerButtons[key] = _toolButton("former_" + key, icon, translate("Fuselage", name), translate("Fuselage", tip), action)
            toolbar.addWidget(self.formerButtons[key])
        column.addLayout(toolbar)
        self.formerList = QtWidgets.QListWidget()
        self.formerList.setMinimumHeight(120)
        self.formerList.currentRowChanged.connect(self._onFormer)
        column.addWidget(self.formerList)
        self.formerForm = QtWidgets.QFormLayout()
        rows = [("x", QT_TRANSLATE_NOOP("Fuselage", "From nose"), float), ("thickness", QT_TRANSLATE_NOOP("Fuselage", "Thickness"), float)]
        self.formerEdits = self._editors(self.formerForm, rows + lightening + [("own", QT_TRANSLATE_NOOP("Fuselage", "Its own settings"), bool)], self.setFormerValue)
        rows = [("reinforcement", QT_TRANSLATE_NOOP("Fuselage", "Reinforcement"), REINFORCEMENT_NAMES)] + [(k, t, float) for k, t in REINFORCEMENT_FIELDS]
        rows += [("motor_holes", QT_TRANSLATE_NOOP("Fuselage", "Drill for the motor"), bool)] + [(k, t, float) for k, t in MOTOR_FIELDS]
        self.formerEdits.update(self._editors(self.formerForm, rows, self.setFormerValue))
        column.addLayout(self.formerForm)
        self.formerView = formerView.FormerView()
        column.addWidget(self.formerView)
        row = QtWidgets.QHBoxLayout()
        self.reinforceKind = QtWidgets.QComboBox()
        for value, name in REINFORCEMENT_NAMES.items():
            self.reinforceKind.addItem(translate("Fuselage", name), value)
        self.reinforceKind.setCurrentIndex(1)
        row.addWidget(self.reinforceKind)
        row.addWidget(_button(QT_TRANSLATE_NOOP("Fuselage", "Reinforce at the wing and tail"), self.reinforce), 1)
        column.addLayout(row)
        self.regenerateButton = _button(QT_TRANSLATE_NOOP("Fuselage", "Make all the formers again..."), self.askRegenerate)
        column.addWidget(self.regenerateButton)
        layout.addWidget(self.formerBox)
        layout.addStretch(1)

    def _structureTab(self):
        layout = self.pages["structure"]
        self.stringerBox = QtWidgets.QGroupBox(translate("Fuselage", "Stringers"))
        column = QtWidgets.QVBoxLayout(self.stringerBox)
        self.stringerList = QtWidgets.QListWidget()
        self.stringerList.setMaximumHeight(100)
        self.stringerList.currentRowChanged.connect(self._onStringer)
        column.addWidget(self.stringerList)
        self.stringerForm = QtWidgets.QFormLayout()
        self.stringerEdits = self._editors(self.stringerForm, [
            ("section", QT_TRANSLATE_NOOP("Fuselage", "Section"), SECTION_NAMES), ("width", QT_TRANSLATE_NOOP("Fuselage", "Width"), float),
            ("thickness", QT_TRANSLATE_NOOP("Fuselage", "Thickness"), float), ("diameter", QT_TRANSLATE_NOOP("Fuselage", "Diameter"), float),
            ("rigid", QT_TRANSLATE_NOOP("Fuselage", "Rigid (straight)"), bool), ("angle_start", QT_TRANSLATE_NOOP("Fuselage", "Angle at the start"), float),
            ("angle_end", QT_TRANSLATE_NOOP("Fuselage", "Angle at the end"), float), ("symmetric", QT_TRANSLATE_NOOP("Fuselage", "On both sides"), bool)],
            self.setStringerValue)
        column.addLayout(self.stringerForm)
        row = QtWidgets.QHBoxLayout()
        row.addWidget(_button(QT_TRANSLATE_NOOP("Fuselage", "Add a stringer"), self.addStringer))
        row.addWidget(_button(QT_TRANSLATE_NOOP("Fuselage", "Delete"), self.deleteStringer))
        column.addLayout(row)
        layout.addWidget(self.stringerBox)
        self.hatchBox = QtWidgets.QGroupBox(translate("Fuselage", "Hatch (beta)"))
        form = QtWidgets.QFormLayout(self.hatchBox)
        self.hatchEdits = {}
        for key, text in (("start", QT_TRANSLATE_NOOP("Fuselage", "From nose")), ("end", QT_TRANSLATE_NOOP("Fuselage", "To")),
                          ("depth", QT_TRANSLATE_NOOP("Fuselage", "Depth"))):
            self.hatchEdits[key] = QtWidgets.QLineEdit()
            form.addRow(translate("Fuselage", text), self.hatchEdits[key])
        row = QtWidgets.QHBoxLayout()
        row.addWidget(_button(QT_TRANSLATE_NOOP("Fuselage", "Make the hatch"), self.makeHatch))
        self.removeHatchButton = _button(QT_TRANSLATE_NOOP("Fuselage", "Delete"), self.deleteHatch)
        row.addWidget(self.removeHatchButton)
        form.addRow(row)
        self.hatchBox.setToolTip(translate("Fuselage", "Experimental: check the parts before cutting them"))
        layout.addWidget(self.hatchBox)
        self.canopyBox = QtWidgets.QGroupBox(translate("Fuselage", "Canopy (beta)"))
        form = QtWidgets.QFormLayout(self.canopyBox)
        self.canopyButton = _button(QT_TRANSLATE_NOOP("Fuselage", "Read the canopy on the plans..."), self.askCanopy)
        form.addRow(self.canopyButton)
        self.canopyWidth = QtWidgets.QLineEdit()
        self.canopyWidth.editingFinished.connect(self._onCanopy)
        form.addRow(translate("Fuselage", "Width"), self.canopyWidth)
        self.canopyFrames = QtWidgets.QCheckBox(translate("Fuselage", "Frames on the formers"))
        self.canopyFrames.clicked.connect(lambda _value: self._onCanopy())
        form.addRow(self.canopyFrames)
        self.removeCanopyButton = _button(QT_TRANSLATE_NOOP("Fuselage", "Delete"), self.deleteCanopy)
        form.addRow(self.removeCanopyButton)
        self.canopyBox.setToolTip(translate("Fuselage", "Experimental: check the parts before cutting them"))
        layout.addWidget(self.canopyBox)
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
        form = QtWidgets.QFormLayout()
        self.method = QtWidgets.QComboBox()
        for value in FS.METHODS:
            self.method.addItem(translate("PropertyValue", value), value)
        self.method.activated.connect(lambda _index: self._attempt(FS.setManufacturing, self.obj, self.method.currentData()))
        form.addRow(translate("Manufacturing", "Method"), self.method)
        layout.addLayout(form)
        self.methodNote = QtWidgets.QLabel(translate("Fuselage", "3D printing and hot wire cutting will come later: only the method is kept."))
        self.methodNote.setWordWrap(True)
        layout.addWidget(self.methodNote)
        self.traditionalBox = QtWidgets.QWidget()
        column = QtWidgets.QVBoxLayout(self.traditionalBox)
        column.setContentsMargins(0, 0, 0, 0)
        self.tabBox = QtWidgets.QGroupBox(translate("Fuselage", "Building tabs"))
        row = QtWidgets.QHBoxLayout(self.tabBox)
        self.tabWidth = QtWidgets.QLineEdit("15")
        row.addWidget(QtWidgets.QLabel(translate("Fuselage", "Width")))
        row.addWidget(self.tabWidth, 1)
        row.addWidget(_button(QT_TRANSLATE_NOOP("Fuselage", "Put them"), lambda: self.buildingTabs(True)))
        row.addWidget(_button(QT_TRANSLATE_NOOP("Fuselage", "Remove them"), lambda: self.buildingTabs(False)))
        column.addWidget(self.tabBox)
        form = QtWidgets.QFormLayout()
        self.cutWidth = QtWidgets.QLineEdit("0")
        form.addRow(translate("Fuselage", "Width of the cut"), self.cutWidth)
        self.folder = QtWidgets.QLineEdit()
        self.folder.setSizePolicy(QtWidgets.QSizePolicy.Ignored, QtWidgets.QSizePolicy.Fixed)
        self.folder.setPlaceholderText(translate("Fuselage", "beside the document"))
        self.folder.editingFinished.connect(self._onFolder)
        row = QtWidgets.QHBoxLayout()
        row.addWidget(self.folder, 1)
        browse = QtWidgets.QPushButton("...")
        browse.setAutoDefault(False)
        browse.clicked.connect(lambda _checked=False: self.askFolder())
        row.addWidget(browse)
        form.addRow(translate("Manufacturing", "Export folder"), row)
        column.addLayout(form)
        self.exportButton = _button(QT_TRANSLATE_NOOP("Fuselage", "Write the DXF files"), self.export)
        column.addWidget(self.exportButton)
        layout.addWidget(self.traditionalBox)
        layout.addStretch(1)

    def _loadManufacturing(self):
        method, folder = FS.manufacturingOf(self.obj)
        self.method.setCurrentIndex(self.method.findData(method))
        self.methodNote.setVisible(method != "traditional")
        self.traditionalBox.setVisible(method == "traditional")
        if not self.folder.hasFocus():
            self.folder.setText(folder)

    def _onFolder(self):
        if not self._loading and self.alive() and self.folder.text() != FS.manufacturingOf(self.obj)[1]:
            self._attempt(lambda: FS.setManufacturing(self.obj, folder=self.folder.text()))

    def askFolder(self):
        folder = QtWidgets.QFileDialog.getExistingDirectory(self, translate("Manufacturing", "Export folder"), self.folder.text())
        if folder:
            self._attempt(lambda: FS.setManufacturing(self.obj, folder=folder))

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
        self.spinner.setText("%g" % FO.spinnerOf(self.obj))
        self.spinnerDiameter.setText("%g" % FO.spinnerDiameterOf(self.obj))
        self._loadManufacturing()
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
        formers, stringers = FS.formersOf(self.obj), FS.stringersOf(self.obj)
        self.createButton.setVisible(not (formers or stringers))
        self._loadExtras(bool(formers))
        for widget in (self.segmentBox, self.formerBox, self.stringerBox):
            widget.setVisible(bool(formers or stringers))
        self.exportButton.setEnabled(bool(formers))
        self._loading = True
        names = [o.Name for o in formers]
        if self.currentFormer not in names:
            self.currentFormer = names[0] if names else None
        self.formerList.clear()
        for o in formers:
            self.formerList.addItem(translate("Fuselage", "%s: %.0f mm, %s") % (o.Label, o.X, translate("Fuselage", LIGHTENING_NAMES[str(o.Lightening)]).lower()))
        self.formerList.setCurrentRow(names.index(self.currentFormer) if names else -1)
        names = [o.Name for o in stringers]
        if self.currentStringer not in names:
            self.currentStringer = names[0] if names else None
        self.stringerList.clear()
        for o in stringers:
            self.stringerList.addItem(translate("Fuselage", "%s: %s, %g and %g degrees") % (
                o.Label, translate("Fuselage", SECTION_NAMES[str(o.Section)]).lower(), o.AngleStart, o.AngleEnd))
        self.stringerList.setCurrentRow(names.index(self.currentStringer) if names else -1)
        self._loading = False
        self._loadSegmentFormers()
        self._loadFormer()
        self._loadStringer()

    def _loadExtras(self, structured):
        self.hatchBox.setVisible(structured)
        self.tabBox.setVisible(structured)
        self.regenerateButton.setVisible(structured)
        hatch, found = FS.hatchOf(self.obj), CANOPY.canopyOf(self.obj)
        values = FS.hatchValues(hatch) if hatch is not None else {}
        if hatch is None and structured:
            formers = FS.formersOf(self.obj)
            values = {"start": round(formers[1].X - 1.0), "end": round(formers[min(2, len(formers) - 1)].X + 10.0), "depth": 30.0} if len(formers) > 1 else {}
        for key, widget in self.hatchEdits.items():
            widget.setText("%g" % round(values[key], 2) if key in values else "")
        self.removeHatchButton.setEnabled(hatch is not None)
        data = CANOPY.values(found) if found is not None else None
        text = "%g" % round(data["width"], 2) if data else ""
        self.canopyWidth.setText(text)
        self.canopyWidth.setProperty("shown", text)
        self.canopyWidth.setEnabled(data is not None)
        self.canopyFrames.setChecked(data["frames"] if data else True)
        self.canopyFrames.setEnabled(data is not None)
        self.removeCanopyButton.setEnabled(data is not None)

    def _number(self, widget):
        try:
            return float(widget.text().replace(",", "."))
        except ValueError:
            raise ValueError(translate("Fuselage", "'%s' is not a number") % widget.text())

    def makeHatch(self):
        self._attempt(lambda: FS.setHatch(self.obj, *[self._number(self.hatchEdits[k]) for k in ("start", "end", "depth")]))

    def deleteHatch(self):
        self._attempt(FS.removeHatch, self.obj)

    def buildingTabs(self, on):
        self._attempt(lambda: FS.setBuildingTabs(self.obj, on, self._number(self.tabWidth)))

    def reinforce(self):
        self._attempt(lambda: FS.reinforceAtSurfaces(self.obj, self.reinforceKind.currentData()))

    def _onCanopy(self):
        if self._loading or not self.alive():
            return
        found = CANOPY.canopyOf(self.obj)
        if found is None:
            return
        data = CANOPY.values(found)
        if self.canopyWidth.text() != self.canopyWidth.property("shown") or self.canopyFrames.isChecked() != data["frames"]:
            self._attempt(lambda: FS.setCanopy(self.obj, data["points"], self._number(self.canopyWidth), self.canopyFrames.isChecked()))

    def askCanopy(self):
        from . import fuselageTrace

        self._read(lambda view, back, main: fuselageTrace.CanopyTracer(view, self.obj, finished=back, main=main))

    def deleteCanopy(self):
        self._attempt(FS.removeCanopy, self.obj)

    def _loadSegmentFormers(self):
        if not self.alive():
            return
        i = self.currentSegment()
        if not 0 <= i < len(FO.stationsOf(self.obj)) - 1:
            return
        formers = FS.segmentFormers(self.obj, i)
        shared = [o for o in formers if not o.Own]
        values = FS.formerValues(shared[0]) if shared else {key: None for key, *_rest in FS.FORMER_FIELDS}
        values["count"] = len(FS.insideSegment(self.obj, i))
        self._loading = True
        self.segmentBox.setTitle(translate("Fuselage", "Segment %d") % (i + 1))
        self._fill(self.segmentEdits, values)
        self._onlyUsed(self.segmentForm, self.segmentEdits, values)
        self._loading = False

    def _chosen(self, name):
        return self.obj.Document.getObject(name) if name and self.alive() else None

    def _loadFormer(self):
        obj = self._chosen(self.currentFormer)
        values = FS.formerValues(obj) if obj is not None else {}
        self._loading = True
        self._fill(self.formerEdits, values)
        self._onlyUsed(self.formerForm, self.formerEdits, values)
        shown = {key: values.get("reinforcement") not in (None, "none") for key, _text in REINFORCEMENT_FIELDS}
        shown.update({"motor_holes": bool(values.get("motor"))})
        self.formerView.setShape(None if obj is None else obj.Shape)
        shown.update({key: bool(values.get("motor") and values.get("motor_holes")) for key, _text in MOTOR_FIELDS})
        for key, used in shown.items():
            self.formerEdits[key].setVisible(used)
            self.formerForm.labelForField(self.formerEdits[key]).setVisible(used)
        for widget in self.formerEdits.values():
            widget.setEnabled(obj is not None)
        for key, button in self.formerButtons.items():
            button.setEnabled(obj is not None or key == "add")
        self._loading = False

    def _loadStringer(self):
        obj = self._chosen(self.currentStringer)
        values = FS.stringerValues(obj) if obj is not None else {}
        self._loading = True
        self._fill(self.stringerEdits, values)
        for key, used in (("width", values.get("section") == "flat"), ("thickness", values.get("section") == "flat"), ("diameter", values.get("section") == "round")):
            self.stringerEdits[key].setVisible(used)
            self.stringerForm.labelForField(self.stringerEdits[key]).setVisible(used)
        for widget in self.stringerEdits.values():
            widget.setEnabled(obj is not None)
        self._loading = False

    def _onFormer(self, row):
        if not self._loading and self.alive():
            formers = FS.formersOf(self.obj)
            self.currentFormer = formers[row].Name if 0 <= row < len(formers) else None
            self._loadFormer()
            self._select(self._chosen(self.currentFormer))
            self._syncHandles()

    def _onStringer(self, row):
        if not self._loading and self.alive():
            stringers = FS.stringersOf(self.obj)
            self.currentStringer = stringers[row].Name if 0 <= row < len(stringers) else None
            self._loadStringer()

    def _select(self, obj):
        """The former chosen in the list is selected in the tree and the view."""
        if obj is None or not FreeCAD.GuiUp:
            return
        import FreeCADGui

        FreeCADGui.Selection.clearSelection()
        FreeCADGui.Selection.addSelection(obj)

    def showPart(self, part):
        """The tab of a former or a stringer, with it chosen."""
        if FS.isStringer(part):
            self.currentStringer = part.Name
            self.tabs.setCurrentIndex(TABS.index("structure"))
        else:
            if FS.isFormer(part):
                self.currentFormer = part.Name
            self.tabs.setCurrentIndex(TABS.index("formers"))
        self.load()

    def _syncHandles(self):
        if self.tracer is not None or not self.isVisible() or not self.alive():
            return
        HANDLES.sync(self.obj, changed=self.later, refused=self.message.setText)
        if HANDLES.current() is not None:
            HANDLES.current().selectFormer(self.currentFormer if self.tabs.currentIndex() == TABS.index("formers") else None)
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
        except Exception:  # noqa: BLE001  # nosec B110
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

    def _onSpinner(self):
        if self._loading or not self.alive():
            return
        try:
            value = float(self.spinner.text().replace(",", "."))
        except ValueError:
            self.message.setText(translate("Fuselage", "'%s' is not a number") % self.spinner.text())
            self.later()
            return
        if abs(value - FO.spinnerOf(self.obj)) > 1e-9:
            self._attempt(FO.setStations, self.obj, None, None, None, value)

    def _onSpinnerDiameter(self):
        if self._loading or not self.alive():
            return
        try:
            value = float(self.spinnerDiameter.text().replace(",", "."))
        except ValueError:
            self.message.setText(translate("Fuselage", "'%s' is not a number") % self.spinnerDiameter.text())
            self.later()
            return
        if abs(value - FO.spinnerDiameterOf(self.obj)) > 1e-9:
            self._attempt(lambda: FO.setStations(self.obj, spinner_diameter=value))

    def _onRuled(self, value):
        if not self._loading and self.alive():
            self._attempt(FO.setStations, self.obj, None, value)

    def _onRow(self, _row):
        if not self._loading:
            self._loadSegment()
            self._loadSegmentFormers()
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

    def askProposal(self):
        count, ok = QtWidgets.QInputDialog.getInt(self, translate("Fuselage", "Preposition the points on the plans..."), translate("Fuselage", "Points on each line:"), 10, 3, 30)
        if not ok:
            return
        if FO.spinnerOf(self.obj) or not self.askSpinnerFirst():
            self.propose(count)
            return

        def then():
            from PySide import QtCore

            if self.alive() and FO.spinnerOf(self.obj):
                QtCore.QTimer.singleShot(0, lambda: self.propose(count))  # once this panel is gone

        self.askSpinner(then)

    def askSpinnerFirst(self):
        """Whether the spinner is to be read before the outlines, the fuselage having none."""
        answer = QtWidgets.QMessageBox.question(self, translate("Fuselage", "Preposition the points on the plans..."), translate("Fuselage", "This fuselage has no propeller spinner. Read it on the plan first, so that it is not part of the fuselage? (No: a glider, or no spinner)"))
        return answer == QtWidgets.QMessageBox.Yes

    def askSpinner(self, then=None):
        from . import fuselageTrace

        def start(view, back, main):
            def finished():
                back()
                if callable(then):
                    then()

            return fuselageTrace.SpinnerTracer(view, self.obj, finished=finished, main=main)

        self._read(start)

    def propose(self, count):
        from . import fuselageTrace

        self._read(lambda view, back, main: fuselageTrace.EndsPicker(view, self.obj, count, lambda points: self.trace(count, points), finished=back, main=main))

    def trace(self, count, proposal=None):
        from . import fuselageTrace

        self._read(lambda view, back, main: fuselageTrace.FuselageTracer(view, self.obj, count, finished=back, main=main, proposal=proposal))

    def _read(self, start):
        """``start(view, back, main window)`` reads something on the plans."""
        import FreeCADGui

        def back():
            self.tracer = None
            self.load()

        try:
            view = FreeCADGui.getDocument(self.obj.Document.Name).ActiveView
            self.tracer = start(view, back, FreeCADGui.getMainWindow())
        except ValueError as exc:
            self.message.setText(str(exc))
            return
        HANDLES.clear()  # a click on the plans must not take a ball

    def createStructure(self):
        def create():
            try:
                FS.createStructure(self.obj)
            except FS.OutsideError as exc:
                if not self.askFit(exc):
                    raise
                FS.createStructure(self.obj, fit_ends=True)

        self._attempt(create)

    def askFit(self, error):
        """Whether to move inside the formers that are not between the nose and the tail."""
        question = "%s\n%s" % (error, translate("Fuselage", "Move them automatically?"))
        return QtWidgets.QMessageBox.question(self, translate("Fuselage", "Formers"), question) == QtWidgets.QMessageBox.Yes

    def askRegenerate(self):
        question = translate("Fuselage", "All the formers are deleted and made again at the default places. Their settings (lightening, reinforcement, motor drilling) are lost. Continue?")
        if QtWidgets.QMessageBox.question(self, translate("Fuselage", "Formers"), question) == QtWidgets.QMessageBox.Yes:
            self.currentFormer = None
            self._attempt(FS.regenerateFormers, self.obj)

    def formerToWing(self, edge):
        obj = self._chosen(self.currentFormer)
        if obj is not None:
            self._attempt(FS.moveFormerToWing, obj, edge)

    def makeSegmentFormer(self):
        segment = self.currentSegment()
        try:
            exists = bool(FS.insideSegment(self.obj, segment))
        except ValueError as exc:
            self.message.setText(str(exc))
            return
        if exists:
            question = translate("Fuselage", "Segment %d has a former already. Make it again? Its own settings are lost.") % (segment + 1)
            if QtWidgets.QMessageBox.question(self, translate("Fuselage", "Formers"), question) != QtWidgets.QMessageBox.Yes:
                return

        def make():
            FS.makeSegmentFormer(self.obj, segment, exists)
            self.currentFormer = FS.insideSegment(self.obj, segment)[0].Name  # its handles are in the view at once
            self.tabs.setCurrentIndex(TABS.index("formers"))

        self._attempt(make)

    def setSegmentValue(self, key, value):
        if not self._loading and self.alive():
            value = int(value) if key == "count" else value
            self._attempt(lambda: FS.setSegmentFormers(self.obj, self.currentSegment(), **{key: value}))

    def setFormerValue(self, key, value):
        obj = self._chosen(self.currentFormer)
        if not self._loading and obj is not None:
            self._attempt(lambda: FS.setFormer(obj, **{key: value}))

    def addFormer(self):
        """Half way between the chosen former and the next one (before the last one when it is chosen)."""
        formers = FS.formersOf(self.obj)
        if len(formers) < 2:
            self.message.setText(translate("Fuselage", "create the formers first"))
            return
        i = min(max(self.formerList.currentRow(), 0), len(formers) - 2)
        a, b = formers[i], formers[i + 1]

        def add():
            self.currentFormer = FS.addFormer(self.obj, round((a.X + a.Thickness + b.X) / 2.0, 1)).Name

        self._attempt(add)

    def duplicateFormer(self):
        obj = self._chosen(self.currentFormer)
        if obj is not None:
            def add():
                self.currentFormer = FS.duplicateFormer(obj).Name

            self._attempt(add)

    def moveFormer(self, direction):
        obj = self._chosen(self.currentFormer)
        if obj is not None:
            self._attempt(FS.moveFormer, obj, direction)

    def deleteFormer(self):
        obj = self._chosen(self.currentFormer)
        if obj is not None:
            self._attempt(FS.removeFormer, obj)

    def setStringerValue(self, key, value):
        obj = self._chosen(self.currentStringer)
        if not self._loading and obj is not None:
            self._attempt(lambda: FS.setStringer(obj, **{key: value}))

    def addStringer(self):
        def add():
            self.currentStringer = FS.addStringer(self.obj, angle_start=0.0).Name

        self._attempt(add)

    def deleteStringer(self):
        obj = self._chosen(self.currentStringer)
        if obj is not None:
            self._attempt(FS.removeStringer, obj)

    def assemble(self):
        self._attempt(assembly.assemble, PI.planeOf(self.obj), self.position.currentData(), self.tail.isChecked(), self.seats.isChecked())

    def export(self):
        folder = None
        if not self.obj.Document.FileName:
            folder = QtWidgets.QFileDialog.getExistingDirectory(self, translate("Fuselage", "Write the DXF files"))
            if not folder:
                return
        try:
            self.message.setText("\n".join(FS.exportStructure(self.obj, folder, float(self.cutWidth.text().replace(",", ".") or 0))))
        except ValueError as exc:
            self.message.setText(str(exc))

    def openModelQuantities(self):
        from freecad.AirPlaneDesign.modules.airPlaneAircraft import quantitiesPanel

        quantitiesPanel.show(PI.planeOf(self.obj))

    def _showHandles(self, value):
        HANDLES.setShown(value)
        self._syncHandles()

    def _showOutline(self, value):
        HANDLES.setOutlineShown(value)
        self._syncHandles()


def current():
    """The fuselage page of the panel, or None."""
    from freecad.AirPlaneDesign.modules.airPlaneWing import wingDock

    dock = wingDock.current()
    return None if dock is None else dock.fuselagePanel


def show(obj, tab=None):
    """Show the panel (the one of the wings, docked on the right) on the fuselage ``obj``; returns its fuselage page."""
    from freecad.AirPlaneDesign.modules.airPlaneWing import wingDock

    dock = wingDock.showDock()
    dock.showFuselage(obj, tab)
    return dock.fuselagePanel
