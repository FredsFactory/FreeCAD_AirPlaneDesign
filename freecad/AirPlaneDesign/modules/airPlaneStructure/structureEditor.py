"""The structure editor: the spars, the wing key and the combs of a wing, with a
chordwise preview at the root and at the tip. Adding an element gives it sensible
defaults for this wing; its parameters are then edited in the property panel of the
element (select it in the tree)."""

__title__ = "FreeCAD airPlaneStructure - structure editor"

import FreeCAD
import FreeCADGui
from PySide import QtCore, QtGui, QtWidgets

from freecad.AirPlaneDesign.modules.airPlaneRib import ribProfile  # noqa: F401  (keeps the rib package loaded)

import os

from freecad.AirPlaneDesign import selection as SEL
from freecad.AirPlaneDesign import theme
from freecad.AirPlaneDesign.paths import ICONS_DIR
from freecad.AirPlaneDesign.i18n import QT_TRANSLATE_NOOP, translate
from freecad.AirPlaneDesign.modules.airPlaneAircraft.wizardHelp import showGuide
from freecad.AirPlaneDesign.modules.airPlaneStructure import structureHelp
from freecad.AirPlaneDesign.propertyform import PropertyForm

from . import combLightening, ribLightening
from . import structure as ST
from .spar import ribsOfWing


def describe(element):
    """One line for the list: what the element is and its main numbers, in the current language."""
    kind = type(element.Proxy).__name__
    if kind == "WingSpar":
        return translate("StructurePanel", "%s (%s): span %.0f-%.0f mm, chord %.0f-%.0f %%, %.1f x %.1f mm") % (
            element.Label, translate("PropertyValue", element.Kind), float(element.YStart), float(element.YEnd), element.StartChord, element.EndChord, float(element.Width), float(element.Height))
    if kind == "WingKey" and getattr(element, "Pivot", False):
        return translate("StructurePanel", "%s: all-moving surface, pivot of %.1f mm, %.0f mm long") % (element.Label, float(element.Diameter), float(element.Length))
    if kind == "WingKey":
        return translate("StructurePanel", "%s: diameter %.1f mm, length %.0f mm, sleeve %.1f x %.0f mm") % (
            element.Label, float(element.Diameter), float(element.Length), float(element.SleeveDiameter), float(element.SleeveLength))
    if kind == "WingLightening":
        return translate("StructurePanel", "%s: %d %s holes between %.0f and %.0f %% of the chord, span %.0f-%.0f mm, %.1f mm of material around") % (
            element.Label, element.Count, translate("PropertyValue", element.HoleShape), element.ChordFrom, element.ChordTo, float(element.YStart), float(element.YEnd), float(element.MinMaterial))
    if kind == "ControlSurface":
        return translate("StructurePanel", "%s (%s): span %.0f-%.0f mm, hinge at %.0f-%.0f %% of the chord, gap %.1f mm") % (
            element.Label, translate("PropertyValue", element.Kind), float(element.YStart), float(element.YEnd), element.StartChord, element.EndChord, float(element.Gap))
    if kind == "WingComb" and getattr(element, "Orientation", "") == "trailing_edge" and getattr(element, "BesideSpar", "none") == "none":
        return translate("StructurePanel", "%s: span %.0f-%.0f mm, %.1f mm ahead of the trailing edge, web %.1f mm thick") % (
            element.Label, float(element.YStart), float(element.YEnd), float(element.TrailingOffset), float(element.Width))
    slots = ("%.1f mm" % float(element.SlotWidth)) if float(element.SlotWidth) > 0 else translate("StructurePanel", "as wide as the ribs")
    return translate("StructurePanel", "%s: span %.0f-%.0f mm, at %.0f %% of the chord, web %.1f mm thick, slots %s, opening on the %s") % (
        element.Label, float(element.YStart), float(element.YEnd), element.ChordPosition, float(element.Width),
        slots, translate("PropertyValue", element.Side))


SPECS = {
    "WingSpar": [
        ("Kind", QT_TRANSLATE_NOOP("StructureFields", "Kind")), ("YStart", QT_TRANSLATE_NOOP("StructureFields", "Starts at (span)")), ("YEnd", QT_TRANSLATE_NOOP("StructureFields", "Ends at (span)")),
        ("StartChord", QT_TRANSLATE_NOOP("StructureFields", "Chord position at the start (%)")), ("EndChord", QT_TRANSLATE_NOOP("StructureFields", "Chord position at the end (%)")),
        ("Orientation", QT_TRANSLATE_NOOP("StructureFields", "Orientation")), ("Position", QT_TRANSLATE_NOOP("StructureFields", "Distance behind the root leading edge")), ("RootX", QT_TRANSLATE_NOOP("StructureFields", "X of the root leading edge")),
        ("Width", QT_TRANSLATE_NOOP("StructureFields", "Width (strip) / diameter (tube)")), ("Height", QT_TRANSLATE_NOOP("StructureFields", "Height (strip)")), ("Wall", QT_TRANSLATE_NOOP("StructureFields", "Wall of the tube (0 = solid rod)")),
        ("ZMode", QT_TRANSLATE_NOOP("StructureFields", "Height in the profile")), ("ZOffset", QT_TRANSLATE_NOOP("StructureFields", "Free: centre above the mean line / flush: inset")),
        ("Clearance", QT_TRANSLATE_NOOP("StructureFields", "Clearance in the ribs")),
    ],
    "ControlSurface": [
        ("Kind", QT_TRANSLATE_NOOP("StructureFields", "Kind")), ("YStart", QT_TRANSLATE_NOOP("StructureFields", "Starts at (span)")), ("YEnd", QT_TRANSLATE_NOOP("StructureFields", "Ends at (span)")),
        ("StartChord", QT_TRANSLATE_NOOP("StructureFields", "Chord position at the start (%)")), ("EndChord", QT_TRANSLATE_NOOP("StructureFields", "Chord position at the end (%)")),
        ("Gap", QT_TRANSLATE_NOOP("StructureFields", "Gap")),
        ("Below", QT_TRANSLATE_NOOP("StructureFields", "Outline below the root (distance front rear; ...)")),
        ("Above", QT_TRANSLATE_NOOP("StructureFields", "Outline above the tip (distance front rear; ...)")),
    ],
    "WingKey": [
        ("Orientation", QT_TRANSLATE_NOOP("StructureFields", "Orientation")), ("ChordPosition", QT_TRANSLATE_NOOP("StructureFields", "Chord position of the axis (%, orientation chord)")),
        ("SlopeX", QT_TRANSLATE_NOOP("StructureFields", "Slope of the leading edge (X per mm of span)")),
        ("YStart", QT_TRANSLATE_NOOP("StructureFields", "Starts at (span)")), ("Length", QT_TRANSLATE_NOOP("StructureFields", "Length")), ("Diameter", QT_TRANSLATE_NOOP("StructureFields", "Rod diameter")),
        ("SleeveLength", QT_TRANSLATE_NOOP("StructureFields", "Sleeve length (0 = none)")), ("SleeveDiameter", QT_TRANSLATE_NOOP("StructureFields", "Sleeve diameter")),
        ("X", QT_TRANSLATE_NOOP("StructureFields", "Axis position along the chord (global X)")), ("Z", QT_TRANSLATE_NOOP("StructureFields", "Axis height (global Z)")), ("Clearance", QT_TRANSLATE_NOOP("StructureFields", "Clearance in the ribs")),
    ],
    "WingComb": [
        ("YStart", QT_TRANSLATE_NOOP("StructureFields", "Starts at (span)")), ("YEnd", QT_TRANSLATE_NOOP("StructureFields", "Ends at (span)")),
        ("ChordPosition", QT_TRANSLATE_NOOP("StructureFields", "Chord position at the start (%)")), ("ChordPositionEnd", QT_TRANSLATE_NOOP("StructureFields", "Chord position at the end (%, -1 = same)")),
        ("Orientation", QT_TRANSLATE_NOOP("StructureFields", "Orientation")), ("Position", QT_TRANSLATE_NOOP("StructureFields", "Distance behind the root leading edge")), ("RootX", QT_TRANSLATE_NOOP("StructureFields", "X of the root leading edge")), ("TrailingOffset", QT_TRANSLATE_NOOP("StructureFields", "Distance ahead of the trailing edge (orientation trailing edge)")),
        ("BesideSpar", QT_TRANSLATE_NOOP("StructureFields", "Beside its spar (front / rear: follows the spar)")),
        ("ChordOffset", QT_TRANSLATE_NOOP("StructureFields", "Shift along the chord (mm, - = towards the leading edge)")),
        ("Width", QT_TRANSLATE_NOOP("StructureFields", "Web thickness")),
        ("LowerRef", QT_TRANSLATE_NOOP("StructureFields", "Bottom edge follows")), ("LowerOffset", QT_TRANSLATE_NOOP("StructureFields", "Bottom edge offset")),
        ("UpperRef", QT_TRANSLATE_NOOP("StructureFields", "Top edge follows")), ("UpperOffset", QT_TRANSLATE_NOOP("StructureFields", "Top edge offset")),
        ("Side", QT_TRANSLATE_NOOP("StructureFields", "Slots open on")), ("SlotDepth", QT_TRANSLATE_NOOP("StructureFields", "Slot depth (0 = a third of the web)")),
        ("SlotWidth", QT_TRANSLATE_NOOP("StructureFields", "Slot width (0 = as wide as each rib)")), ("SlotOffset", QT_TRANSLATE_NOOP("StructureFields", "Slot offset (extra width on each side, for the fit)")), ("ApplySlotOffset", QT_TRANSLATE_NOOP("StructureFields", "Apply the slot offset to the 3D model")),
        ("Clearance", QT_TRANSLATE_NOOP("StructureFields", "Clearance in the ribs")),
        ("SplitAt", QT_TRANSLATE_NOOP("StructureFields", "Cut the comb at (span, mm)")), ("Teeth", QT_TRANSLATE_NOOP("StructureFields", "Join the parts with teeth")),
        ("TeethCount", QT_TRANSLATE_NOOP("StructureFields", "Number of teeth")), ("TeethDepth", QT_TRANSLATE_NOOP("StructureFields", "Tooth depth (0 = half of the web)")),
        ("HoleShape", QT_TRANSLATE_NOOP("StructureFields", "Lightening holes in the web (shape)")), ("HolesPerBay", QT_TRANSLATE_NOOP("StructureFields", "Holes between two ribs")),
        ("HoleHeightFraction", QT_TRANSLATE_NOOP("StructureFields", "Height of a hole (% of the web; not for the profile shape)")),
        ("HoleCornerRadius", QT_TRANSLATE_NOOP("StructureFields", "Corner radius of the holes (rounded rectangle and profile)")),
        ("MinMaterial", QT_TRANSLATE_NOOP("StructureFields", "Material left around a hole (mm)")),
    ],
    "WingLightening": [
        ("YStart", QT_TRANSLATE_NOOP("StructureFields", "Starts at (span)")), ("YEnd", QT_TRANSLATE_NOOP("StructureFields", "Ends at (span)")),
        ("ChordFrom", QT_TRANSLATE_NOOP("StructureFields", "First hole starts at (% of the chord)")), ("ChordTo", QT_TRANSLATE_NOOP("StructureFields", "Last hole ends at (% of the chord)")),
        ("Count", QT_TRANSLATE_NOOP("StructureFields", "Holes in a rib")), ("HoleShape", QT_TRANSLATE_NOOP("StructureFields", "Shape of the holes")),
        ("HeightFraction", QT_TRANSLATE_NOOP("StructureFields", "Height of a hole (% of the thickness of the rib; not for the profile shape)")), ("CornerRadius", QT_TRANSLATE_NOOP("StructureFields", "Corner radius (rounded rectangle and profile)")),
        ("MinMaterial", QT_TRANSLATE_NOOP("StructureFields", "Material left around a hole (mm)")),
    ],
    "WingCutout": [
        ("ChordPosition", QT_TRANSLATE_NOOP("StructureFields", "Chord position (%)")), ("HoleShape", QT_TRANSLATE_NOOP("StructureFields", "Shape of the hole")), ("CornerRadius", QT_TRANSLATE_NOOP("StructureFields", "Corner radius (rounded rectangle)")), ("Width", QT_TRANSLATE_NOOP("StructureFields", "Width")), ("Height", QT_TRANSLATE_NOOP("StructureFields", "Height")), ("HeightOffset", QT_TRANSLATE_NOOP("StructureFields", "Height above the chord line (%)")),
    ],
}


HIGHLIGHT = "#ff9d2e"  # the colour of the selected element in the preview (the others are red)
ICON_SIZE = 24  # px: the pictures of the toolbar when FreeCAD has no main window to say its own size


class StructurePanel(QtWidgets.QWidget):
    """The structure of a wing: its elements, the buttons that add and remove them, the
    parameters of the selected one and a preview of the cut-outs. Shown by the *Wing
    structure* dialog and by the *Structure* tab of the wing editor. Every change applies
    at once (one undo step)."""

    def __init__(self, wing, parent=None):
        super().__init__(parent)
        self.wing = wing
        self.panel = None  # the wing panel the list is limited to (the Wing panel sets it): None = the whole wing
        outer = QtWidgets.QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self.onlyPanel = QtWidgets.QCheckBox(translate("StructurePanel", "Only the selected panel"))
        self.onlyPanel.setToolTip(translate("StructurePanel", "Show the elements that run along the selected panel, and its own root and tip ribs in the preview; untick for the whole wing"))
        self.onlyPanel.setChecked(True)
        self.onlyPanel.setVisible(False)
        self.onlyPanel.toggled.connect(lambda _on: self.refresh())
        outer.addWidget(self.onlyPanel)
        ignore = QtWidgets.QSizePolicy.Ignored  # the big children give their size to the window, not the other way round: the tab does not grow it
        # ---- a toolbar of pictures (their names are in the tooltips), then the list of elements
        # one row: a surface shows only the moving parts it can have (see ``_showForRole``)
        toolbar = QtWidgets.QHBoxLayout()
        toolbar.setSpacing(0)
        self.buttons = {}
        for key, label, tip in (
            ("strip", QT_TRANSLATE_NOOP("StructurePanel", "Strip spar"), QT_TRANSLATE_NOOP("StructurePanel", "Add a strip spar")),
            ("tube", QT_TRANSLATE_NOOP("StructurePanel", "Tube spar"), QT_TRANSLATE_NOOP("StructurePanel", "Add a tube spar")),
            ("key", QT_TRANSLATE_NOOP("StructurePanel", "Wing key"), QT_TRANSLATE_NOOP("StructurePanel", "Add the wing key")),
            (None, None, None),
            ("comb", QT_TRANSLATE_NOOP("StructurePanel", "Comb"), QT_TRANSLATE_NOOP("StructurePanel", "Add a comb")),
            ("combs", QT_TRANSLATE_NOOP("StructurePanel", "Combs around"), QT_TRANSLATE_NOOP("StructurePanel", "Add combs around the selected spar")),
            ("front", QT_TRANSLATE_NOOP("StructurePanel", "Comb in front"), QT_TRANSLATE_NOOP("StructurePanel", "Add a comb in front of the selected spar")),
            ("rear", QT_TRANSLATE_NOOP("StructurePanel", "Comb behind"), QT_TRANSLATE_NOOP("StructurePanel", "Add a comb behind the selected spar")),
            (None, None, None),
            ("lightening", QT_TRANSLATE_NOOP("StructurePanel", "Lightening"), QT_TRANSLATE_NOOP("StructurePanel", "Add a pattern of lightening holes in the ribs, keeping the material you set around each hole")),
            (None, None, None),
            ("aileron", QT_TRANSLATE_NOOP("StructurePanel", "Aileron"), QT_TRANSLATE_NOOP("StructurePanel", "Cut an aileron out of the outer part of the wing")),
            ("flap", QT_TRANSLATE_NOOP("StructurePanel", "Flap"), QT_TRANSLATE_NOOP("StructurePanel", "Cut a flap out of the inner part of the wing")),
            ("elevator", QT_TRANSLATE_NOOP("StructurePanel", "Elevator"), QT_TRANSLATE_NOOP("StructurePanel", "Cut an elevator out of the stabiliser")),
            ("rudder", QT_TRANSLATE_NOOP("StructurePanel", "Rudder"), QT_TRANSLATE_NOOP("StructurePanel", "Cut a rudder out of the fin")),
            ("allmoving", QT_TRANSLATE_NOOP("StructurePanel", "All-moving"), QT_TRANSLATE_NOOP("StructurePanel", "The whole surface moves: a straight pivot rod at a quarter of the root chord")),
        ):
            if key is None:
                line = QtWidgets.QFrame()
                line.setFrameShape(QtWidgets.QFrame.VLine)
                line.setFrameShadow(QtWidgets.QFrame.Sunken)
                toolbar.addWidget(line)
                continue
            b = self._toolButton(key, translate("StructurePanel", label), translate("StructurePanel", tip))
            self.buttons[key] = b
            b.clicked.connect(lambda _c=False, k=key: self.add(k))
            toolbar.addWidget(b)
        toolbar.addStretch(1)
        outer.addLayout(toolbar)
        self.list = QtWidgets.QListWidget()
        self.list.setMinimumHeight(60)
        self.list.setMaximumHeight(130)
        self.list.setIconSize(QtCore.QSize(56, 24))
        self.list.setSizePolicy(ignore, QtWidgets.QSizePolicy.Preferred)
        outer.addWidget(self.list)
        self.combBox = QtWidgets.QGroupBox(translate("StructurePanel", "Selected element"))
        box_layout = QtWidgets.QVBoxLayout(self.combBox)
        # the cross that removes the selected element belongs to it: at the top right of its box
        self.removeButton = self._toolButton("remove", translate("StructurePanel", "Remove"), translate("StructurePanel", "Remove the selected element"))
        self.removeButton.clicked.connect(self.removeSelected)
        element_bar = QtWidgets.QHBoxLayout()  # on the left what keeps the element, on the right the cross
        element_bar.setSpacing(0)
        self.editButtons = {}
        for key, label, tip, action in (
            ("duplicate", QT_TRANSLATE_NOOP("StructurePanel", "Duplicate"), QT_TRANSLATE_NOOP("StructurePanel", "Add a copy of the selected element, with the same settings"), self.duplicateSelected),
            ("up", QT_TRANSLATE_NOOP("StructurePanel", "Move up"), QT_TRANSLATE_NOOP("StructurePanel", "Move the selected element up in the list"), lambda: self.moveSelected(-1)),
            ("down", QT_TRANSLATE_NOOP("StructurePanel", "Move down"), QT_TRANSLATE_NOOP("StructurePanel", "Move the selected element down in the list"), lambda: self.moveSelected(1)),
        ):
            button = self._toolButton(key, translate("StructurePanel", label), translate("StructurePanel", tip))
            button.clicked.connect(lambda _c=False, run=action: run())
            self.editButtons[key] = button
            element_bar.addWidget(button)
        element_bar.addStretch(1)
        # the help of the type of the selected element, set apart from the cross
        self.guides = []  # the open help windows
        self.helpButton = self._toolButton("help", translate("StructurePanel", "Help"), translate("StructurePanel", "Help on this type of element"))
        self.helpButton.clicked.connect(lambda _c=False: self.showHelp())
        element_bar.addWidget(self.helpButton)
        separator = QtWidgets.QFrame()
        separator.setFrameShape(QtWidgets.QFrame.VLine)
        separator.setFrameShadow(QtWidgets.QFrame.Sunken)
        element_bar.addWidget(separator)
        element_bar.addWidget(self.removeButton)
        box_layout.addLayout(element_bar)
        self.form = PropertyForm(onChange=self.refresh, context="StructureFields")
        scroll = QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.form)
        self.form.setAutoFillBackground(False)  # QScrollArea.setWidget turns it on: the palette's Window is white, the theme's is not
        scroll.viewport().setAutoFillBackground(False)
        scroll.setMinimumHeight(110)
        scroll.setSizePolicy(ignore, QtWidgets.QSizePolicy.Expanding)
        box_layout.addWidget(scroll)
        self.remaining = QtWidgets.QLabel()  # for a lightening: how much of the ribs is left, live
        self.remaining.setWordWrap(True)
        self.remaining.setStyleSheet("font-weight: bold;")
        self.remaining.setSizePolicy(ignore, QtWidgets.QSizePolicy.Preferred)
        self.remaining.hide()
        box_layout.addWidget(self.remaining)
        outer.addWidget(self.combBox, 3)
        hint = QtWidgets.QLabel(translate("StructurePanel", "Select an element in the list to edit its parameters; each change is one undo step."))
        hint.setWordWrap(True)
        hint.setSizePolicy(ignore, QtWidgets.QSizePolicy.Preferred)
        outer.addWidget(hint)
        # ---- the cut-outs: the root rib above, the tip rib below
        self.scene = QtWidgets.QGraphicsScene(self)
        self.view = QtWidgets.QGraphicsView(self.scene)
        self.view.setMinimumHeight(84)  # 120, then 108 (the tick box *Only the selected panel*), then 84 (the button *Lightening*): the panel keeps asking for at most 400 px; the preview fits its frame
        self.view.setSizePolicy(ignore, QtWidgets.QSizePolicy.Expanding)
        self.view.setRenderHint(QtGui.QPainter.Antialiasing)
        outer.addWidget(self.view, 3)
        self.list.itemSelectionChanged.connect(self._selectionChanged)
        self.list.itemClicked.connect(lambda _item: self._showInTree())  # also when the element is already the current one
        self.refresh()

    def _toolButton(self, key, name, tip):
        """A button of the toolbar: a picture only; its name (kept as the text, for accessibility) and what it does are the tooltip."""
        button = QtWidgets.QToolButton()
        button.setObjectName("structure_" + key)
        button.setText(name)
        button.setToolTip("%s\n%s" % (name, tip))
        button.setIcon(QtGui.QIcon(os.path.join(ICONS_DIR, "structure", key + ".svg")))
        window = FreeCADGui.getMainWindow() if FreeCAD.GuiUp else None
        button.setIconSize(window.iconSize() if window is not None else QtCore.QSize(ICON_SIZE, ICON_SIZE))  # as FreeCAD's toolbars
        button.setToolButtonStyle(QtCore.Qt.ToolButtonIconOnly)
        button.setAutoRaise(True)
        return button

    def showHelp(self):
        """The guide of the type of the selected element, in a window that does not block the panel."""
        element = self.selected()
        if element is None:
            return None
        return showGuide(self, translate("StructurePanel", "Help - Structure"), structureHelp.elementGuide(element), self.guides)

    def _showForRole(self):
        """The buttons of the moving parts that the surface can have: aileron and flap (wing), elevator (stabiliser), rudder (fin),
        all-moving (stabiliser, fin)."""
        role = str(getattr(self.wing, "Role", "wing"))
        for key, roles in (("aileron", ("wing",)), ("flap", ("wing",)), ("elevator", ("stabiliser",)), ("rudder", ("fin",)), ("allmoving", ("stabiliser", "fin"))):
            self.buttons[key].setVisible(role in roles)

    def showEvent(self, event):
        super().showEvent(event)
        self._draw()  # again once it is on screen: the colours are read from what is shown

    def selected(self):
        item = self.list.currentItem()
        return self.wing.Document.getObject(item.data(QtCore.Qt.UserRole)) if item is not None else None

    def _selectionChanged(self):
        """The selected element changes: its fields, and its colour in the preview under the list."""
        self.showComb()
        self._draw()
        self._showInTree()

    def _showInTree(self):
        """Select the element of the list in FreeCAD's tree (and so in the 3D view) too."""
        element = self.selected()
        if element is not None:
            self.selectInTree(element)

    def selectInTree(self, element):
        if not FreeCAD.GuiUp:
            return
        FreeCADGui.Selection.clearSelection()
        FreeCADGui.Selection.addSelection(element)

    def showComb(self):
        """Show the parameters of the selected element (spar, key, comb or cut-out)."""
        element = self.selected()
        specs = SPECS.get(type(element.Proxy).__name__) if element is not None else None
        self.combBox.setVisible(bool(specs))
        row = self.list.currentRow()
        self.editButtons["up"].setEnabled(row > 0)
        self.editButtons["down"].setEnabled(0 <= row < self.list.count() - 1)
        if specs:
            if element is self.form.obj:
                self.form.load()  # same element: keep the fields (this may run inside one of their own signals)
            else:
                self.form.setObject(element, specs)
            self._greyUnused(element)
        self._showRemaining(element)

    def _greyUnused(self, element):
        """Grey the position fields a comb does not read in its orientation: changing them would not move it."""
        if type(element.Proxy).__name__ != "WingComb":
            return
        orientation = str(getattr(element, "Orientation", "chord"))
        used = {"chord": ("ChordPosition", "ChordPositionEnd"), "perpendicular": ("Position", "RootX"), "leading_edge": ("Position",), "trailing_edge": ("TrailingOffset",)}
        for name in ("ChordPosition", "ChordPositionEnd", "Position", "RootX", "TrailingOffset"):
            if name in self.form.widgets:
                self.form.widgets[name].setEnabled(name in used.get(orientation, ()))

    def _showRemaining(self, element):
        """For a lightening, say how much material is left in the ribs it lightens (after the last recompute), and what could not be made as asked."""
        kind = type(element.Proxy).__name__ if element is not None else ""
        if kind == "WingComb" and combLightening.active(element):
            module, where = combLightening, translate("StructurePanel", "Material left in the web of the comb: %.0f %% (%d holes)")
        elif kind == "WingLightening":
            module, where = ribLightening, translate("StructurePanel", "Material left in the ribs: %.0f %% (%d holes)")
        else:
            self.remaining.hide()
            return
        fraction = module.remainingFraction(element)
        if fraction is None:
            self.remaining.hide()
            return
        rows = module.report(element)
        reduced, left_out = sum(r["reduced"] for r in rows), sum(r["left_out"] for r in rows)
        text = where % (100.0 * fraction, sum(r["holes"] for r in rows))
        if reduced or left_out:
            text += " - " + translate("StructurePanel", "%d reduced and %d left out to keep the material around them") % (reduced, left_out)
        self.remaining.setText(text)
        self.remaining.show()

    def _defaults(self):
        ribs = ribsOfWing(self.wing)
        from freecad.AirPlaneDesign.modules.airPlaneRib.ribProfile import wingRoot

        chord = float(wingRoot(self.wing).Chord)
        return chord, max(r.Placement.Base.y for r in ribs)

    def add(self, key):
        known = {e.Name for e in ST.elements(self.wing)}
        chord, span = self._defaults()
        self.wing.Document.openTransaction(translate("StructurePanel", "Add structure"))
        try:
            if key == "strip":
                ST.addSpar(self.wing, "strip", start_chord=30.0, end_chord=30.0)  # a square 5 x 5 mm, following the chord
            elif key == "tube":
                ST.addSpar(self.wing, "tube", start_chord=30.0, end_chord=30.0, width=0.04 * chord, wall=0.5)  # following the chord
            elif key == "key":
                ST.addKey(self.wing, chord_position=30.0, length=0.3 * span, sleeve_length=0.1 * span)  # 5 mm rod, following the chord
            elif key == "lightening":
                ST.addLightening(self.wing, chord_from=0.0, chord_to=85.0, count=3)  # three rounded holes from the leading edge to a rear spar, 3 mm of material around
            elif key in ("aileron", "flap", "elevator", "rudder", "allmoving"):
                try:
                    ST.addAllMoving(self.wing) if key == "allmoving" else ST.addControlSurface(self.wing, key)
                except ValueError as error:
                    self.wing.Document.abortTransaction()
                    QtWidgets.QMessageBox.warning(self, translate("StructurePanel", "Structure"), str(error))
                    return
            elif key in ("front", "rear"):
                spar = self.selected()
                if spar is None or type(spar.Proxy).__name__ != "WingSpar":
                    self.wing.Document.abortTransaction()
                    QtWidgets.QMessageBox.warning(self, translate("StructurePanel", "Structure"), translate("StructurePanel", "Select a spar in the list first: the comb stands beside it."))
                    return
                ST.addCombBesideSpar(self.wing, spar, key)
            elif key == "combs":
                item = self.list.currentItem()
                spar = self.wing.Document.getObject(item.data(QtCore.Qt.UserRole)) if item is not None else None
                if spar is None or type(spar.Proxy).__name__ != "WingSpar" or spar.Kind != "strip":
                    self.wing.Document.abortTransaction()
                    QtWidgets.QMessageBox.warning(self, translate("StructurePanel", "Structure"), translate("StructurePanel", "Select a strip spar in the list first: the two combs (under and over) enclose it."))
                    return
                ST.addCombsAroundSpar(self.wing, spar)
            else:
                ST.addComb(self.wing, chord=60.0)
            self.wing.Document.recompute()
        except Exception:
            self.wing.Document.abortTransaction()
            raise
        self.wing.Document.commitTransaction()
        self._showNew(known)

    def _showNew(self, known):
        """Show and select what was just made: an element that the filter *Only the selected panel* hides (a key at the root while another panel is selected) would
        look as if it had not been created, so the filter is lifted."""
        created = [e for e in ST.elements(self.wing) if e.Name not in known]
        if created and self.onlyPanel.isChecked() and not all(e in self._elements() for e in created):
            self.onlyPanel.blockSignals(True)
            self.onlyPanel.setChecked(False)
            self.onlyPanel.blockSignals(False)
        self.refresh()
        for row in range(self.list.count()):
            if created and self.list.item(row).data(QtCore.Qt.UserRole) == created[-1].Name:
                self.list.setCurrentRow(row)
                break

    def _select(self, element):
        for row in range(self.list.count()):
            if self.list.item(row).data(QtCore.Qt.UserRole) == element.Name:
                self.list.setCurrentRow(row)
                break

    def moveSelected(self, step):
        """Swap the selected element with its neighbour in the list shown (``step`` -1 up, +1 down); one undo step."""
        element, row = self.selected(), self.list.currentRow()
        if element is None or not 0 <= row + step < self.list.count():
            return
        other = self.wing.Document.getObject(self.list.item(row + step).data(QtCore.Qt.UserRole))
        self.wing.Document.openTransaction(translate("StructurePanel", "Move structure"))
        ST.move(self.wing, element, other)
        self.wing.Document.recompute()
        self.wing.Document.commitTransaction()
        self.refresh()
        self._select(element)

    def duplicateSelected(self):
        element = self.selected()
        if element is None:
            return
        known = {e.Name for e in ST.elements(self.wing)}
        self.wing.Document.openTransaction(translate("StructurePanel", "Duplicate structure"))
        try:
            ST.duplicate(self.wing, element)
            self.wing.Document.recompute()
        except ValueError as error:
            self.wing.Document.abortTransaction()
            QtWidgets.QMessageBox.warning(self, translate("StructurePanel", "Structure"), str(error))
            return
        except Exception:
            self.wing.Document.abortTransaction()
            raise
        self.wing.Document.commitTransaction()
        self._showNew(known)

    def removeSelected(self):
        item = self.list.currentItem()
        if item is None:
            return
        element = self.wing.Document.getObject(item.data(QtCore.Qt.UserRole))
        if element is not None:
            self.wing.Document.openTransaction(translate("StructurePanel", "Remove structure"))
            ST.remove(self.wing, element)
            self.wing.Document.commitTransaction()
        self.refresh()

    def _icon(self, element):
        """A thumbnail of ``element``: the airfoil of the first rib it crosses and its cut-out in it, in red (a ``QIcon``, or None)."""
        width, height = 56, 24
        try:
            rib = next(r for r in ribsOfWing(self.wing) if element.Proxy.ribSection(element, r))
            coords = list(rib.Coordinates)
            faces = element.Proxy.ribSection(element, rib)
            chord = float(rib.Chord)
        except Exception:  # noqa: BLE001 - a thumbnail is never worth an error
            return None
        if not coords or chord <= 0:
            return None
        pixmap = QtGui.QPixmap(width, height)
        pixmap.fill(QtCore.Qt.transparent)
        painter = QtGui.QPainter(pixmap)
        painter.setRenderHint(QtGui.QPainter.Antialiasing)
        scale = (width - 4) / chord
        zs = [v.z * chord for v in coords]
        centre = (max(zs) + min(zs)) / 2.0
        point = lambda x, z: QtCore.QPointF(2 + x * scale, height / 2.0 - (z - centre) * scale)
        painter.setPen(QtGui.QPen(theme.foreground(self.list.viewport()), 1.2))
        painter.drawPolygon(QtGui.QPolygonF([point(v.x * chord, v.z * chord) for v in coords]))
        painter.setPen(QtGui.QPen(QtGui.QColor("#c0392b"), 1.2))
        for face in faces:
            painter.drawPolygon(QtGui.QPolygonF([point(v.x, v.z) for v in face.OuterWire.discretize(Deflection=0.1)]))
        painter.end()
        return QtGui.QIcon(pixmap)

    def setPanel(self, panel):
        """Limit the list and the preview to ``panel`` (a wing panel object), or to the whole wing with None."""
        self.panel = panel
        self.onlyPanel.setVisible(panel is not None)
        self.refresh()

    def _panelRange(self):
        """``(y_start, y_end, ribs)`` of the panel the list is limited to, or None for the whole wing."""
        if self.panel is None or not self.onlyPanel.isChecked() or not getattr(self.panel, "Ribs", None):
            return None
        ribs = sorted(self.panel.Ribs, key=lambda r: r.Placement.Base.y)
        return ribs[0].Placement.Base.y, ribs[-1].Placement.Base.y, ribs

    def _elements(self):
        """The elements shown: all of them, or those that run along the panel (a strict overlap: one that only touches the junction is not
        of this panel)."""
        elements = ST.elements(self.wing)
        limit = self._panelRange()
        if limit is None:
            return elements
        y0, y1, ribs = limit
        ys = [r.Placement.Base.y for r in ribs]
        middles = [(a + b) / 2.0 for a, b in zip(ys, ys[1:])] or ys
        shown = []
        for element in elements:
            try:
                start = float(element.YStart)
                # a wing key has a start and a length, no end
                end = float(element.YEnd) if "YEnd" in element.PropertiesList else start + float(element.Length)
                crosses = min(end, y1) - max(start, y0) > 1e-6
            except (AttributeError, TypeError, ValueError):
                crosses = any(element.Proxy.covers(element, y) for y in middles)
            if crosses:
                shown.append(element)
        return shown

    def refresh(self):
        self._showForRole()
        current = self.list.currentRow()
        self.list.blockSignals(True)  # rebuilding the list must not trigger anything
        try:
            self.list.clear()
            for element in self._elements():
                item = QtWidgets.QListWidgetItem(describe(element))
                item.setData(QtCore.Qt.UserRole, element.Name)
                icon = self._icon(element)
                if icon is not None:
                    item.setIcon(icon)
                self.list.addItem(item)
            if 0 <= current < self.list.count():
                self.list.setCurrentRow(current)
        finally:
            self.list.blockSignals(False)
        self.showComb()
        self._draw()

    def _cutRib(self, element, shown, ribs):
        """A rib that ``element`` cuts, to draw it when it cuts none of ``shown``: the middle one of those it runs along, else None."""
        if element is None or any(element.Proxy.ribSection(element, r) for r in shown):
            return None
        along = sorted((r for r in ribs if element.Proxy.covers(element, r.Placement.Base.y)), key=lambda r: r.Placement.Base.y)
        middle = len(along) // 2
        return next((r for r in along[middle:] + along[:middle] if element.Proxy.ribSection(element, r)), None)

    def _draw(self):
        """The root and tip sections, the root one above the tip one: the profile, and each element's cut-out in the rib. When the selected
        element reaches neither of them, the section of a rib it cuts comes between them."""
        self.scene.clear()
        ribs = ribsOfWing(self.wing)
        limit = self._panelRange()
        if limit is not None:  # the root and the tip of the panel, not those of the wing
            ribs = [r for r in ribs if limit[0] - 1e-6 <= r.Placement.Base.y <= limit[1] + 1e-6] or ribs
            ribs.sort(key=lambda r: r.Placement.Base.y)
        text = theme.foreground(self.view.viewport())  # reads on what the view really shows (see theme.py)
        pen = QtGui.QPen(text)
        pen.setWidthF(1.4)
        accent = QtGui.QPen(QtGui.QColor("#c0392b"))
        accent.setWidthF(1.2)
        chosen = self.selected()  # the element selected in the list is drawn in another colour, thicker and filled
        highlight = QtGui.QPen(QtGui.QColor(HIGHLIGHT))
        highlight.setWidthF(2.4)
        fill = QtGui.QColor(HIGHLIGHT)
        fill.setAlpha(90)
        width = 360.0
        scale = width / max(float(ribs[0].Chord), 1.0)
        y = 0.0  # the top of the next section: the root section first, the tip section below it
        sections = [(translate("StructurePanel", "Root"), ribs[0]), (translate("StructurePanel", "Tip"), max(ribs, key=lambda r: r.Placement.Base.y))]
        cut = self._cutRib(chosen, [rib for _name, rib in sections], ribs)
        if cut is not None:
            sections.insert(1, (translate("StructurePanel", "Rib at %.0f mm") % cut.Placement.Base.y, cut))
        for name, rib in sections:
            coords = list(rib.Coordinates)
            if not coords:
                continue
            chord = float(rib.Chord)
            points = [(v.x * chord * scale, -v.z * chord * scale) for v in coords]
            top, bottom = min(py for _px, py in points), max(py for _px, py in points)
            dy = y - top
            self.scene.addPolygon(QtGui.QPolygonF([QtCore.QPointF(px, py + dy) for px, py in points]), pen)
            label = self.scene.addText(name)
            label.setDefaultTextColor(text)
            label.setPos(-4, y - 26)
            for element in ST.elements(self.wing):
                for face in element.Proxy.ribSection(element, rib):
                    pts = [QtCore.QPointF(v.x * scale, -v.z * scale + dy) for v in face.OuterWire.discretize(Deflection=0.1)]
                    if len(pts) >= 3:
                        picked = chosen is not None and element.Name == chosen.Name
                        shape = self.scene.addPolygon(QtGui.QPolygonF(pts), highlight if picked else accent, QtGui.QBrush(fill) if picked else QtGui.QBrush())
                        shape.setData(0, element.Name)
                        if picked:
                            shape.setZValue(1)  # on top of the others
            y = bottom + dy + 50
        self.scene.setSceneRect(self.scene.itemsBoundingRect().adjusted(-10, -10, 10, 10))
        self.view.fitInView(self.scene.sceneRect(), QtCore.Qt.KeepAspectRatio)


class StructureEditor(QtWidgets.QDialog):
    """The *Wing structure* dialog: a ``StructurePanel`` and a Close button."""

    def __init__(self, wing, parent=None):
        super().__init__(parent)
        self.setWindowTitle(translate("StructurePanel", "Structure - %s") % wing.Label)
        self.resize(720, 560)
        outer = QtWidgets.QVBoxLayout(self)
        self.panel = StructurePanel(wing)
        outer.addWidget(self.panel, 1)
        close = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Close)
        close.rejected.connect(self.reject)
        close.accepted.connect(self.accept)
        outer.addWidget(close)

    def __getattr__(self, name):
        # the widgets and methods (list, buttons, form, add, refresh...) live in the panel
        panel = self.__dict__.get("panel")
        if panel is None or name.startswith("__"):
            raise AttributeError(name)
        return getattr(panel, name)


class CommandStructure:
    "Toolbar and menu command: the structure (spars, wing key, combs) of the selected wing."

    def GetResources(self):
        # FreeCAD translates MenuText / ToolTip with the name of the command as the context
        return {
            "Pixmap": os.path.join(ICONS_DIR, "panel.png"),
            "MenuText": QT_TRANSLATE_NOOP("airPlaneDesignStructure", "Wing structure..."),
            "ToolTip": QT_TRANSLATE_NOOP("airPlaneDesignStructure", "Add or remove spars, the wing key and combs of the selected wing; they cut the ribs"),
        }

    def _wing(self):
        doc = FreeCAD.ActiveDocument
        if doc is None:
            return None, SEL.NO_SELECTION
        return SEL.wingFor([s.Object for s in FreeCADGui.Selection.getSelectionEx()], doc.Objects)

    def IsActive(self):
        return self._wing()[0] is not None

    def Activated(self):
        wing, _reason = self._wing()
        if wing is None:
            FreeCAD.Console.PrintError(translate("StructurePanel", "Wing structure: select a wing") + "\n")
            return
        ST.addStructureProperty(wing)
        StructureEditor(wing, FreeCADGui.getMainWindow()).exec_()


if FreeCAD.GuiUp:
    from freecad.AirPlaneDesign.live import register

    register("airPlaneDesignStructure", CommandStructure())
