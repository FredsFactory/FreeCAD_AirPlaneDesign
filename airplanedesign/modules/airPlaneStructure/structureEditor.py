"""The structure editor: the spars, the wing key and the combs of a wing, with a
chordwise preview at the root and at the tip. Adding an element gives it sensible
defaults for this wing; its parameters are then edited in the property panel of the
element (select it in the tree)."""

__title__ = "FreeCAD airPlaneStructure - structure editor"

import FreeCAD
import FreeCADGui
from PySide import QtCore, QtGui, QtWidgets

from airplanedesign.modules.airPlaneRib import ribProfile  # noqa: F401  (keeps the rib package loaded)

from . import structure as ST
from .spar import ribsOfWing


def describe(element):
    kind = type(element.Proxy).__name__
    if kind == "WingSpar":
        return "%s (%s): span %.0f-%.0f mm, chord %.0f-%.0f %%, %.1f x %.1f mm" % (
            element.Label, element.Kind, float(element.YStart), float(element.YEnd), element.StartChord, element.EndChord, float(element.Width), float(element.Height))
    if kind == "WingKey":
        return "%s: diameter %.1f mm, length %.0f mm, sleeve %.1f x %.0f mm" % (
            element.Label, float(element.Diameter), float(element.Length), float(element.SleeveDiameter), float(element.SleeveLength))
    return "%s: span %.0f-%.0f mm, at %.0f %% of the chord, web %.1f mm thick, slots %s opening on the %s" % (
        element.Label, float(element.YStart), float(element.YEnd), element.ChordPosition, float(element.Width),
        "%.1f mm" % float(element.SlotWidth) if float(element.SlotWidth) > 0 else "as wide as the ribs", element.Side)


class StructureEditor(QtWidgets.QDialog):
    def __init__(self, wing, parent=None):
        super().__init__(parent)
        self.wing = wing
        self.setWindowTitle("Structure - %s" % wing.Label)
        self.resize(720, 560)
        outer = QtWidgets.QVBoxLayout(self)
        self.list = QtWidgets.QListWidget()
        outer.addWidget(self.list)
        row = QtWidgets.QHBoxLayout()
        self.buttons = {}
        for key, label in (("strip", "Add a strip spar"), ("tube", "Add a tube spar"), ("key", "Add the wing key"), ("comb", "Add a comb"), ("combs", "Add combs around the selected spar")):
            b = QtWidgets.QPushButton(label)
            self.buttons[key] = b
            b.clicked.connect(lambda _c=False, k=key: self.add(k))
            row.addWidget(b)
        self.removeButton = QtWidgets.QPushButton("Remove")
        self.removeButton.clicked.connect(self.removeSelected)
        row.addWidget(self.removeButton)
        outer.addLayout(row)
        self.combBox = QtWidgets.QGroupBox("Selected comb")
        form = QtWidgets.QFormLayout(self.combBox)
        self.fields = {}
        for prop, label, tip in (
            ("SlotDepth", "Slot depth (mm)", "0 = half of the web height (the default)"),
            ("SlotWidth", "Slot width (mm)", "0 = as wide as each rib"),
            ("SlotOffset", "Slot offset (mm)", "extra width on each side for the cutting fit (stored, not drawn yet)"),
        ):
            box = QtWidgets.QDoubleSpinBox()
            box.setRange(0.0, 1000.0)
            box.setDecimals(2)
            box.setSuffix(" mm")
            box.setToolTip(tip)
            box.editingFinished.connect(lambda p=prop: self.setCombValue(p))
            self.fields[prop] = box
            form.addRow(label, box)
        self.splitEdit = QtWidgets.QLineEdit()
        self.splitEdit.setPlaceholderText("e.g. 250, 500 (empty = one piece)")
        self.splitEdit.setToolTip("Span positions (mm) where the comb is cut in separate parts")
        self.splitEdit.editingFinished.connect(self.setSplit)
        form.addRow("Cut the comb at (mm)", self.splitEdit)
        self.teethBox = QtWidgets.QCheckBox("Join the parts with teeth")
        self.teethBox.toggled.connect(lambda on: self.setCombProperty("Teeth", bool(on)))
        form.addRow(self.teethBox)
        self.teethCount = QtWidgets.QSpinBox()
        self.teethCount.setRange(1, 20)
        self.teethCount.editingFinished.connect(lambda: self.setCombProperty("TeethCount", self.teethCount.value()))
        form.addRow("Number of teeth", self.teethCount)
        self.teethDepth = QtWidgets.QDoubleSpinBox()
        self.teethDepth.setRange(0.0, 1000.0)
        self.teethDepth.setSuffix(" mm")
        self.teethDepth.setToolTip("0 = half of the web height")
        self.teethDepth.editingFinished.connect(lambda: self.setCombProperty("TeethDepth", self.teethDepth.value()))
        form.addRow("Tooth depth", self.teethDepth)
        outer.addWidget(self.combBox)
        hint = QtWidgets.QLabel("Select an element in the tree to edit its other parameters (chord position, size, span range...).")
        hint.setWordWrap(True)
        outer.addWidget(hint)
        self.scene = QtWidgets.QGraphicsScene(self)
        self.view = QtWidgets.QGraphicsView(self.scene)
        self.view.setMinimumHeight(220)
        self.view.setRenderHint(QtGui.QPainter.Antialiasing)
        outer.addWidget(self.view, 1)
        close = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Close)
        close.rejected.connect(self.reject)
        close.accepted.connect(self.accept)
        outer.addWidget(close)
        self.list.itemSelectionChanged.connect(self.showComb)
        self.refresh()

    def selected(self):
        item = self.list.currentItem()
        return self.wing.Document.getObject(item.data(QtCore.Qt.UserRole)) if item is not None else None

    def showComb(self):
        """Fill the comb fields from the selected element (they are only for a comb)."""
        element = self.selected()
        is_comb = element is not None and type(element.Proxy).__name__ == "WingComb"
        self.combBox.setVisible(is_comb)
        if is_comb:
            for prop, box in self.fields.items():
                box.blockSignals(True)
                box.setValue(float(getattr(element, prop)))
                box.blockSignals(False)
            self.splitEdit.setText(", ".join("%g" % v for v in element.SplitAt))
            for widget, prop in ((self.teethBox, "Teeth"), (self.teethCount, "TeethCount"), (self.teethDepth, "TeethDepth")):
                widget.blockSignals(True)
                value = getattr(element, prop)
                if prop == "Teeth":
                    widget.setChecked(bool(value))
                else:
                    widget.setValue(float(value) if prop == "TeethDepth" else int(value))
                widget.blockSignals(False)

    def setCombProperty(self, prop, value):
        element = self.selected()
        if element is None or type(element.Proxy).__name__ != "WingComb" or getattr(element, prop) == value:
            return
        self.wing.Document.openTransaction("Comb " + prop)
        setattr(element, prop, value)
        self.wing.Document.commitTransaction()
        self.wing.Document.recompute()
        self.refresh()

    def setSplit(self):
        """Read the cut positions: numbers separated by commas or spaces; anything else is refused."""
        try:
            values = sorted(float(t) for t in self.splitEdit.text().replace(";", ",").replace(" ", ",").split(",") if t.strip())
        except ValueError:
            QtWidgets.QMessageBox.warning(self, "Structure", "The cut positions are numbers in mm separated by commas, for instance 250, 500.")
            self.showComb()
            return
        self.setCombProperty("SplitAt", values)

    def setCombValue(self, prop):
        element = self.selected()
        if element is None or type(element.Proxy).__name__ != "WingComb":
            return
        value = self.fields[prop].value()
        if abs(float(getattr(element, prop)) - value) < 1e-9:
            return
        self.wing.Document.openTransaction("Comb " + prop)
        setattr(element, prop, value)
        self.wing.Document.commitTransaction()
        self.wing.Document.recompute()
        self.refresh()

    def _defaults(self):
        ribs = ribsOfWing(self.wing)
        chord = float(self.wing.RootRib.Chord)
        return chord, max(r.Placement.Base.y for r in ribs)

    def add(self, key):
        chord, span = self._defaults()
        self.wing.Document.openTransaction("Add structure")
        try:
            if key == "strip":
                ST.addSpar(self.wing, "strip", start_chord=30.0, end_chord=30.0, width=0.03 * chord, height=0.02 * chord)
            elif key == "tube":
                ST.addSpar(self.wing, "tube", start_chord=30.0, end_chord=30.0, width=0.04 * chord, wall=0.5)
            elif key == "key":
                ST.addKey(self.wing, chord_position=30.0, diameter=0.04 * chord, length=0.3 * span, sleeve_length=0.1 * span, sleeve_diameter=0.05 * chord)
            elif key == "combs":
                item = self.list.currentItem()
                spar = self.wing.Document.getObject(item.data(QtCore.Qt.UserRole)) if item is not None else None
                if spar is None or type(spar.Proxy).__name__ != "WingSpar" or spar.Kind != "strip":
                    self.wing.Document.abortTransaction()
                    QtWidgets.QMessageBox.warning(self, "Structure", "Select a strip spar in the list first: the two combs (under and over) enclose it.")
                    return
                ST.addCombsAroundSpar(self.wing, spar)
            else:
                ST.addComb(self.wing, chord=60.0)
            self.wing.Document.recompute()
        except Exception:
            self.wing.Document.abortTransaction()
            raise
        self.wing.Document.commitTransaction()
        self.refresh()

    def removeSelected(self):
        item = self.list.currentItem()
        if item is None:
            return
        element = self.wing.Document.getObject(item.data(QtCore.Qt.UserRole))
        if element is not None:
            self.wing.Document.openTransaction("Remove structure")
            ST.remove(self.wing, element)
            self.wing.Document.commitTransaction()
        self.refresh()

    def refresh(self):
        current = self.list.currentRow()
        self.list.blockSignals(True)  # rebuilding the list must not trigger anything
        try:
            self.list.clear()
            for element in ST.elements(self.wing):
                item = QtWidgets.QListWidgetItem(describe(element))
                item.setData(QtCore.Qt.UserRole, element.Name)
                self.list.addItem(item)
            if 0 <= current < self.list.count():
                self.list.setCurrentRow(current)
        finally:
            self.list.blockSignals(False)
        self.showComb()
        self._draw()

    def _draw(self):
        """The root and tip sections: the profile, and each element's cut-out in the rib."""
        self.scene.clear()
        ribs = ribsOfWing(self.wing)
        text = self.palette().color(QtGui.QPalette.WindowText)
        pen = QtGui.QPen(text)
        pen.setWidthF(1.4)
        accent = QtGui.QPen(QtGui.QColor("#c0392b"))
        accent.setWidthF(1.2)
        width = 360.0
        for column, rib in enumerate((ribs[0], max(ribs, key=lambda r: r.Placement.Base.y))):
            coords = list(rib.Coordinates)
            if not coords:
                continue
            chord = float(rib.Chord)
            scale = width / max(float(ribs[0].Chord), 1.0)
            dx = column * (width + 40)
            poly = QtGui.QPolygonF([QtCore.QPointF(dx + v.x * chord * scale, -v.z * chord * scale) for v in coords])
            self.scene.addPolygon(poly, pen)
            for element in ST.elements(self.wing):
                for face in element.Proxy.ribSection(element, rib):
                    pts = [QtCore.QPointF(dx + v.x * scale, -v.z * scale)
                           for v in face.OuterWire.discretize(Deflection=0.1)]
                    if len(pts) >= 3:
                        self.scene.addPolygon(QtGui.QPolygonF(pts), accent)
        self.scene.setSceneRect(self.scene.itemsBoundingRect().adjusted(-10, -10, 10, 10))
        self.view.fitInView(self.scene.sceneRect(), QtCore.Qt.KeepAspectRatio)


class CommandStructure:
    "Menu command: the structure (spars, wing key, combs) of the selected wing."

    def GetResources(self):
        return {"MenuText": "Wing structure...", "ToolTip": "Add or remove spars, the wing key and combs of the selected wing; they cut the ribs"}

    def IsActive(self):
        return FreeCAD.ActiveDocument is not None

    def Activated(self):
        wing = None
        for s in FreeCADGui.Selection.getSelectionEx():
            obj = s.Object
            wing = obj if "WingPanels" in obj.PropertiesList else next((w for w in obj.InList if "WingPanels" in w.PropertiesList), None)
        if wing is None:
            FreeCAD.Console.PrintError("Wing structure: select a wing\n")
            return
        ST.addStructureProperty(wing)
        StructureEditor(wing, FreeCADGui.getMainWindow()).exec_()


if FreeCAD.GuiUp:
    from airplanedesign.live import register

    register("airPlaneDesignStructure", CommandStructure())
