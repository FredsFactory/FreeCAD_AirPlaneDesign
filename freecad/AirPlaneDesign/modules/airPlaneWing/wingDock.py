"""The dockable wing panel (roadmap 8.1.3 / 8.1.4): the panels of a wing on the left, the selected one on the right with its numbers to
edit, bound to the tree selection, and it stays open beside the tree and the 3D view (the editors are modal dialogs).

* **the selection, both ways**: selecting a wing, a panel, a rib or a structure element in the tree shows that wing and highlights the
  panel; a click in the list selects the panel in the tree;
* **editing** (8.1.4): root and tip chord, span, sweep, dihedral, twist, intermediate ribs, rib thickness and NACA profile of the selected
  panel, with *apply to the whole wing*; *Insert*, *Duplicate*, *Delete* a panel. The model is ``panelEdit.py``;
* **one edit = one undo step** (``freecad/AirPlaneDesign/undo.py``, ``docs/SPIKE_8.1.4_UNDO.md``): a gesture on a field (arrows, wheel, typing then
  Enter) holds ONE transaction open, recomputing at each change, and commits on Enter, when the field loses the focus, or after 1.5 s without a
  change (a transaction is never left open while the user does something else); it is **aborted** on Escape, when the dock is hidden, and
  when the wing or the document changes;
* **a document observer**: a deleted object, a closed document, another active document, a recompute, an Undo or a Redo redraw the values;
* **``live.reload()``**: ``shutdown()`` closes the dock before the modules are purged and ``showDock()`` opens it again;
* **an older wing** (no rib list in its panels) is shown with a message and the way to convert it, never a crash.

FreeCAD calls its observers in the middle of a transaction or a recompute: they only **schedule** a refresh on the Qt event loop."""

__title__ = "FreeCAD Airplane Design - wing dock"
__author__ = "F. Nivoix"
__url__ = "https://fredsfactory.fr"

import traceback

from PySide import QtCore, QtGui, QtWidgets

from freecad.AirPlaneDesign import selection as SEL
from freecad.AirPlaneDesign import theme
from freecad.AirPlaneDesign.i18n import QT_TRANSLATE_NOOP, translate
from freecad.AirPlaneDesign.undo import Step

from . import panelEdit as PE
from . import wingDockModel as M
from . import wingHandles as HANDLES
from .quantitiesView import QuantitiesView
from .wingCommon import FreeCAD, FreeCADGui, os, smWB_icons_path

OBJECT_NAME = "AirPlaneDesignWingDock"
LIST_WIDTH = 150  # the list of panels is this wide to start with (the handle moves it); its minimum
LIST_MIN_WIDTH = 110
IDLE_COMMIT_MS = 1500  # a preview step left open this long without a change is committed
TYPING_PREVIEW_MS = 400  # a number being typed is previewed once the typing pauses this long (and the text is a valid value in range)


def _selectedObjects():
    try:
        return [s.Object for s in FreeCADGui.Selection.getSelectionEx()]
    except Exception:  # noqa: BLE001 - no interface (a console session)
        return []


def _selectInTree(obj):
    FreeCADGui.Selection.clearSelection()
    FreeCADGui.Selection.addSelection(obj)


class _Watcher:
    """The observers FreeCAD calls (selection and document). They never touch the model: they ask the dock to refresh later."""

    def __init__(self, dock):
        self.dock = dock

    # selection
    def addSelection(self, doc, obj, sub, pnt):
        self.dock.scheduleSelection()

    def removeSelection(self, doc, obj, sub):
        self.dock.scheduleSelection()

    def setSelection(self, doc):
        self.dock.scheduleSelection()

    def clearSelection(self, doc):
        pass  # clearing keeps what is shown: the dock stays on its wing

    # document
    def slotDeletedObject(self, obj):
        self.dock.scheduleRefresh()

    def slotDeletedDocument(self, doc):
        self.dock.scheduleRefresh()

    def slotActivateDocument(self, doc):
        self.dock.scheduleRefresh(reselect=True)

    def slotRecomputedDocument(self, doc):
        self.dock.scheduleRefresh()

    def slotUndoDocument(self, doc):
        self.dock.scheduleRefresh()

    def slotRedoDocument(self, doc):
        self.dock.scheduleRefresh()


UNITS = {"root_chord": " mm", "tip_chord": " mm", "span": " mm", "sweep": " mm", "dihedral": " mm", "twist": " °", "thickness": " mm"}
DECIMALS = {"root_chord": 1, "tip_chord": 1, "span": 1, "sweep": 1, "dihedral": 1, "twist": 2, "thickness": 2}
STEPS = {"root_chord": 1.0, "tip_chord": 1.0, "span": 5.0, "sweep": 1.0, "dihedral": 1.0, "twist": 0.5, "thickness": 0.1}


class WingDock(QtWidgets.QDockWidget):
    def __init__(self, parent=None):
        super().__init__(translate("WingDock", "Wing"), parent)
        self.setObjectName(OBJECT_NAME)
        self.wing = None
        self.rows = []
        self.editable = (True, None)  # whether the geometry fields can be edited (straight edges), and why not
        self._syncing = False
        self._loading = False  # the widgets are being filled from the model: their signals are not edits
        self._pending = set()  # {"selection", "refresh", "reselect"}: the coalesced work waiting for the event loop (all of it runs: none hides another)
        self._step = None  # the open undo step of a gesture on a field
        self._ribLoading = False
        self._stepField = None
        self.selectInTree = _selectInTree  # replaced by the tests
        self.selectedObjects = _selectedObjects
        self._idle = QtCore.QTimer(self)
        self._idle.setSingleShot(True)
        self._idle.timeout.connect(self._commitPreview)

        body = QtWidgets.QWidget()
        outer = QtWidgets.QVBoxLayout(body)
        self.header = QtWidgets.QLabel("")
        self.header.setStyleSheet("font-weight: bold")
        self.message = QtWidgets.QLabel("")
        self.message.setWordWrap(True)
        outer.addWidget(self.header)
        outer.addWidget(self.message)
        # the list of panels on the left, the panel's tabs on the right, with a handle to move the boundary (the list is narrow by default)
        split = QtWidgets.QSplitter(QtCore.Qt.Horizontal)
        split.setObjectName("wingDockSplitter")
        split.setChildrenCollapsible(False)
        self.splitter = split
        leftWidget = QtWidgets.QWidget()

        left = QtWidgets.QVBoxLayout(leftWidget)
        left.setContentsMargins(0, 0, 4, 0)
        self.list = QtWidgets.QListWidget()
        self.list.setObjectName("wingDockPanels")
        self.list.setMinimumWidth(LIST_MIN_WIDTH)
        self.list.currentRowChanged.connect(self._onRow)
        left.addWidget(self.list, 1)
        left.addWidget(self._handleLegend())
        buttons = QtWidgets.QVBoxLayout()  # one under the other: the list column can stay narrow
        self.buttons = {}
        for key, text, tip in (
            ("insert", QT_TRANSLATE_NOOP("WingDock", "Insert"), QT_TRANSLATE_NOOP("WingDock", "Cut the selected panel in two (one more panel and rib; the wing keeps its shape)")),
            ("duplicate", QT_TRANSLATE_NOOP("WingDock", "Duplicate"), QT_TRANSLATE_NOOP("WingDock", "Add at the tip a panel with the numbers of the selected one")),
            ("delete", QT_TRANSLATE_NOOP("WingDock", "Delete"), QT_TRANSLATE_NOOP("WingDock", "Remove the selected panel (the next one absorbs its span)")),
        ):
            button = QtWidgets.QPushButton(translate("WingDock", text))
            button.setObjectName("wingDock_" + key)
            button.setToolTip(translate("WingDock", tip))
            button.clicked.connect(lambda _checked=False, k=key: self._panelButton(k))
            self.buttons[key] = button
            buttons.addWidget(button)
        left.addLayout(buttons)
        split.addWidget(leftWidget)

        self.detailBox = QtWidgets.QGroupBox("")
        detail = QtWidgets.QVBoxLayout(self.detailBox)
        self.tabs = QtWidgets.QTabWidget()
        self.tabs.setObjectName("wingDockTabs")
        self.tabs.setStyleSheet("QTabWidget::tab-bar { alignment: left; }")  # macOS centres the tabs otherwise
        self.quantities = QuantitiesView()  # the first tab, the one the panel opens on
        self.tabs.addTab(self.quantities, translate("WingDock", "Quantities"))
        panelTab = self.panelTab = QtWidgets.QWidget()
        panelLayout = QtWidgets.QVBoxLayout(panelTab)
        form = QtWidgets.QFormLayout()
        self.edits = {}
        for field in PE.GEOMETRY + ("twist", "ribs", "thickness", "profile"):
            widget = self._makeEdit(field)
            widget.setObjectName("wingDockEdit_" + field)
            self.edits[field] = widget
            form.addRow(translate("PanelEdit", PE.LABELS[field]), widget)
        panelLayout.addLayout(form)
        self.whole = QtWidgets.QCheckBox(translate("WingDock", "Apply to the whole wing"))
        self.whole.setObjectName("wingDockWhole")
        self.whole.setToolTip(translate("WingDock", "Off: only the selected panel changes. On: every panel of the wing gets the value you enter"))
        panelLayout.addWidget(self.whole)
        panelLayout.addStretch(1)
        self.tabs.addTab(panelTab, translate("WingDock", "Panel"))

        # the ribs of the panel (the rib editor, as a view of the panel) and the structure of the wing (the structure editor): since 8.1.5
        self.ribsTab = QtWidgets.QWidget()
        ribsLayout = QtWidgets.QVBoxLayout(self.ribsTab)
        self.ribList = QtWidgets.QListWidget()
        self.ribList.setObjectName("wingDockRibs")
        self.ribList.setMaximumHeight(120)
        self.ribList.setSizePolicy(QtWidgets.QSizePolicy.Ignored, QtWidgets.QSizePolicy.Preferred)
        self.ribList.setIconSize(QtCore.QSize(56, 22))
        self.ribList.currentRowChanged.connect(self._onRib)
        ribsLayout.addWidget(self.ribList)
        self.ribForm = None  # a RibForm, made when the first rib is shown
        # the form (with its profile preview) asks for ~430 x 740 px: in a scroll area of free size, so that the tab does not make the dock grow
        self.ribScroll = QtWidgets.QScrollArea()
        self.ribScroll.setWidgetResizable(True)
        self.ribScroll.setMinimumHeight(120)
        self.ribScroll.setSizePolicy(QtWidgets.QSizePolicy.Ignored, QtWidgets.QSizePolicy.Expanding)
        ribsLayout.addWidget(self.ribScroll, 1)
        self.ribRows = []
        self.tabs.addTab(self.ribsTab, translate("WingDock", "Ribs"))
        self.structureTab = QtWidgets.QWidget()
        self.structureLayout = QtWidgets.QVBoxLayout(self.structureTab)
        self.structurePanel = None  # a StructurePanel, made when the tab is shown for a wing
        self._structureWing = None
        self.tabs.addTab(self.structureTab, translate("WingDock", "Structure"))
        self.manufacturingTab = QtWidgets.QScrollArea()  # how the surface is made (roadmap 8.6.4); it scrolls rather than make the dock grow
        self.manufacturingTab.setWidgetResizable(True)
        self.manufacturingTab.setMinimumHeight(120)
        self.manufacturingBody = QtWidgets.QWidget()
        self.manufacturingTab.setWidget(self.manufacturingBody)
        self.manufacturingLayout = QtWidgets.QVBoxLayout(self.manufacturingBody)
        self.manufacturingLayout.setContentsMargins(0, 0, 0, 0)
        self.manufacturingPanel = None  # a ManufacturingPanel, made when the tab is shown for a wing
        self.tabs.addTab(self.manufacturingTab, translate("WingDock", "Manufacturing"))
        self.tabs.currentChanged.connect(self._tabChanged)
        detail.addWidget(self.tabs, 1)
        self.status = QtWidgets.QLabel("")
        self.status.setWordWrap(True)
        self.status.setStyleSheet("color: #b00020")
        detail.addWidget(self.status)
        split.addWidget(self.detailBox)
        split.setStretchFactor(0, 1)  # extra room goes to the panel's tabs, not to the list
        split.setStretchFactor(1, 4)
        split.setSizes([LIST_WIDTH, 4 * LIST_WIDTH])
        outer.addWidget(split, 1)
        # one panel for what is selected: the page of the wings, and that of the fuselage (roadmap 8.7.4b), made when one is shown
        self.pages = QtWidgets.QStackedWidget()
        self.wingPage = body
        self.pages.addWidget(body)
        self.fuselagePanel = None
        self.setWidget(self.pages)
        self.setMinimumWidth(460)
        self.showNothing()

    def _handleLegend(self):
        """What each ball on the wing in the 3D view does, by its colour."""
        legend = QtWidgets.QGroupBox(translate("WingDock", "Handles"))
        legend.setObjectName("wingDockLegend")
        legend.setCheckable(True)  # the box beside the title shows or hides the balls
        legend.setChecked(HANDLES.shown())
        legend.setToolTip(translate("WingDock", "Show the handles in the 3D view"))
        legend.toggled.connect(self._showHandles)
        self.legend = legend
        layout = QtWidgets.QVBoxLayout(legend)
        layout.setContentsMargins(4, 2, 4, 2)
        layout.setSpacing(0)
        for key, color, text, tip in (
            ("le", HANDLES.COLOR_LE, QT_TRANSLATE_NOOP("WingDock", "Leading edge"),
             QT_TRANSLATE_NOOP("WingDock", "At the tip of each panel. Along the span: span of the panel; along the chord: sweep; up and down: dihedral")),
            ("te", HANDLES.COLOR_TE, QT_TRANSLATE_NOOP("WingDock", "Trailing edge"),
             QT_TRANSLATE_NOOP("WingDock", "At the tip of each panel. Along the span: span; along the chord: tip chord (root chord at the root); up and down: dihedral")),
            ("twist", HANDLES.COLOR_TWIST, QT_TRANSLATE_NOOP("WingDock", "Twist"),
             QT_TRANSLATE_NOOP("WingDock", "Behind the tip rib of each panel: move it up or down to twist the tip")),
            ("origin", HANDLES.COLOR_ORIGIN, QT_TRANSLATE_NOOP("WingDock", "Move wing"),
             QT_TRANSLATE_NOOP("WingDock", "At the leading edge of the root: moves the whole wing")),
            ("structure", HANDLES.COLOR_STRUCTURE, QT_TRANSLATE_NOOP("WingDock", "Spar / comb"),
             QT_TRANSLATE_NOOP("WingDock", "At the two ends of a spar, a comb or a key: their position along the chord")),
        ):
            label = QtWidgets.QLabel('<span style="color:#%02x%02x%02x">&#9679;</span> ' % tuple(int(round(255 * c)) for c in color) + translate("WingDock", text))
            label.setObjectName("wingDockLegend_" + key)
            label.setWordWrap(True)
            label.setToolTip("%s\n%s" % (translate("WingDock", tip), translate("WingDock", "Shift: along the main direction only. Escape: cancel the move.")))
            layout.addWidget(label)
        return legend

    def _showHandles(self, value):
        HANDLES.setShown(value)
        HANDLES.sync(self.wing)

    def _makeEdit(self, field):
        if field == "profile":
            widget = QtWidgets.QLineEdit()
            widget.setPlaceholderText("NACA 2412")
            widget.editingFinished.connect(self._onProfile)
            return widget
        low, high = PE.LIMITS[field]
        if field == "ribs":
            widget = QtWidgets.QSpinBox()
            widget.setRange(int(low), int(high))
        else:
            widget = QtWidgets.QDoubleSpinBox()
            widget.setRange(low, high)
            widget.setDecimals(DECIMALS[field])
            widget.setSingleStep(STEPS[field])
            widget.setSuffix(UNITS[field])
        widget.setKeyboardTracking(False)  # no recompute at each key: arrows and wheel apply at each step, typing after a pause (below), Enter / focus out at once
        widget.valueChanged.connect(lambda value, f=field: self._onChange(f, value))
        widget.editingFinished.connect(self._commitPreview)
        # typing: the wing follows once the typing pauses, but only for a text that is a whole valid value in range ("2" on the way to "250" is not
        # one, and the box would round it up while the user is still typing)
        pause = QtCore.QTimer(widget)
        pause.setSingleShot(True)
        pause.setInterval(TYPING_PREVIEW_MS)

        def previewTyped(w=widget):
            if w.validate(w.lineEdit().text(), 0)[0] == QtGui.QValidator.State.Acceptable:
                w.interpretText()  # emits valueChanged: the same path as an arrow, in the gesture's open undo step

        pause.timeout.connect(previewTyped)
        widget.lineEdit().textEdited.connect(lambda _text, t=pause: t.start())
        return widget

    # ------------------------------------------------------------------ what is shown
    def _clearValues(self):
        self._loading = True
        for field, widget in self.edits.items():
            widget.blockSignals(True)
            widget.clear() if field == "profile" else widget.setValue(widget.minimum())
            widget.blockSignals(False)
        self._loading = False

    # ------------------------------------------------------------------ the pages
    def showFuselage(self, obj, tab=None):
        """Show the page of the fuselage ``obj``."""
        from freecad.AirPlaneDesign.modules.airPlaneFuselage.fuselagePanel import FuselagePanel

        self.showNothing()  # no wing in the panel, no ball on a wing
        if self.fuselagePanel is None:
            self.fuselagePanel = FuselagePanel()
            self.pages.addWidget(self.fuselagePanel)
        self.pages.setCurrentWidget(self.fuselagePanel)
        self.setWindowTitle(translate("Fuselage", "Fuselage"))
        self.fuselagePanel.showFuselage(obj, tab)

    def showWingPage(self):
        self.pages.setCurrentWidget(self.wingPage)
        self.setWindowTitle(translate("WingDock", "Wing"))

    def showingFuselage(self):
        return self.fuselagePanel is not None and self.pages.currentWidget() is self.fuselagePanel and self.fuselagePanel.alive()

    def showNothing(self, text=None):
        self._abortPreview()
        HANDLES.sync(None)
        self.wing = None
        self.rows = []
        self._syncing = True
        self.list.clear()
        self._syncing = False
        self.header.setText("")
        self.message.setText(text if text is not None else translate("WingDock", "Select a wing, a wing panel or a rib to see its panels."))
        self.status.setText("")
        self.detailBox.setTitle("")
        self._clearValues()
        self._clearRibsAndStructure()
        self.detailBox.setEnabled(False)
        for button in self.buttons.values():
            button.setEnabled(False)

    def _clearRibsAndStructure(self):
        self.quantities.clear()
        self._ribLoading = True
        self.ribList.clear()
        self._ribLoading = False
        self.ribRows = []
        if self.ribForm is not None:
            self.ribForm.setVisible(False)
        self._dropStructure()

    def setWing(self, wing, panel=None):
        """Show ``wing``; ``panel`` (a panel object of that wing) is highlighted, else the current one stays."""
        self.showWingPage()
        if wing is not self.wing:
            self._commitPreview()
        keep = panel.Name if panel is not None else self._currentName()
        self.wing = wing
        self.status.setText("")
        if not M.isReadable(wing):
            self.rows = []
            self._syncing = True
            self.list.clear()
            self._syncing = False
            self.header.setText(wing.Label)
            self.message.setText(
                translate("WingDock", "%s was made with an older release (no rib list in its panels): the panel cannot show it. "
                          "Use the menu Air Plane Design > Convert wing to single sketches (some very old wings cannot be converted).") % wing.Label
            )
            self.detailBox.setTitle("")
            self._clearValues()
            self._clearRibsAndStructure()
            self.detailBox.setEnabled(False)
            for button in self.buttons.values():
                button.setEnabled(False)
            HANDLES.sync(None)
            return
        if wing is not self._structureWing:
            self._dropStructure()
        self.editable = PE.editableGeometry(wing)
        self.rows = M.summaries(wing)
        self.header.setText("%s · %s" % (wing.Label, translate("WingDock", "%d panel(s)") % len(self.rows)))
        self.message.setText("")
        self._syncing = True
        self.list.clear()
        for row in self.rows:
            self.list.addItem(M.title(row))
        names = [r["name"] for r in self.rows]
        self.list.setCurrentRow(names.index(keep) if keep in names else 0)
        self._syncing = False
        for key in ("insert", "duplicate"):
            self.buttons[key].setEnabled(True)
        self.buttons["delete"].setEnabled(len(self.rows) > 1)
        self._showRow(self.list.currentRow())
        self.quantities.show_wing(wing, self.list.currentRow())
        HANDLES.sync(wing)

    def _update(self, skip=None):
        """Redraw from the model without rebuilding the list when the panels are the same (so the selection and the focus stay)."""
        wing = self.wing
        if wing is None or not M.isAlive(wing):
            return
        if not M.isReadable(wing) or [r["name"] for r in M.summaries(wing)] != [r["name"] for r in self.rows]:
            self.setWing(wing)
            return
        self.rows = M.summaries(wing)
        self.header.setText("%s · %s" % (wing.Label, translate("WingDock", "%d panel(s)") % len(self.rows)))
        for i, row in enumerate(self.rows):
            self.list.item(i).setText(M.title(row))
        self._showRow(self.list.currentRow(), skip=skip)
        self.quantities.show_wing(wing, self.list.currentRow())
        HANDLES.sync(wing)

    def _currentName(self):
        i = self.list.currentRow()
        return self.rows[i]["name"] if 0 <= i < len(self.rows) else None

    def _showRow(self, i, skip=None):
        if not 0 <= i < len(self.rows):
            self.detailBox.setEnabled(False)
            return
        row = self.rows[i]
        panel = self.wing.Document.getObject(row["name"])
        ok, why = self.editable
        geometry = PE.geometryOf(self.wing, panel) if ok else {}
        values = dict(geometry, twist=float(panel.TipTwist), ribs=int(panel.IntermediateRibs), thickness=float(panel.RibThickness), profile=row["profile"])
        self.detailBox.setEnabled(True)
        self.detailBox.setTitle("%d · %s" % (row["index"], row["label"]))
        self._loading = True
        for field, widget in self.edits.items():
            if field == skip:
                continue
            widget.blockSignals(True)
            if field in values:
                widget.setText(str(values[field])) if field == "profile" else widget.setValue(values[field])
            widget.blockSignals(False)
            if field in PE.GEOMETRY:
                enabled = ok and not (field == "root_chord" and i != 0)
                widget.setEnabled(enabled)
                widget.setToolTip(translate("PanelEdit", "the root chord of a panel is the tip chord of the one before it: edit that one") if ok and field == "root_chord" and i != 0 else (why or ""))
        self._loading = False
        self.buttons["delete"].setEnabled(len(self.rows) > 1)
        self._updateRibs()
        if self.tabs.currentWidget() is self.structureTab:
            self._ensureStructure()
        elif self.tabs.currentWidget() is self.manufacturingTab:
            self._ensureManufacturing()

    def currentPanel(self):
        name = self._currentName()
        return self.wing.Document.getObject(name) if self.wing is not None and name else None

    # ------------------------------------------------------------------ the ribs and the structure (8.1.5)
    def _currentRibName(self):
        i = self.ribList.currentRow()
        return self.ribRows[i] if 0 <= i < len(self.ribRows) else None

    def currentRib(self):
        name = self._currentRibName()
        return self.wing.Document.getObject(name) if self.wing is not None and name else None

    def _ribText(self, rib):
        return "%s · %.1f mm · %s" % (rib.Label, float(rib.Chord), M.profileOf(rib))

    def _updateRibs(self, keep=None):
        """The ribs of the selected panel, each with a thumbnail of its airfoil; the list is kept (and the form with what is being typed) when the
        ribs are the same."""
        from freecad.AirPlaneDesign.modules.airPlaneRib import ribEditor as RE

        color = theme.foreground(self.ribList.viewport())  # thumbnails that read on the list's real background
        panel = self.currentPanel()
        ribs = list(panel.Ribs) if panel is not None and "Ribs" in panel.PropertiesList else []
        names = [r.Name for r in ribs]
        keep = keep or self._currentRibName()
        if names == self.ribRows:
            for i, rib in enumerate(ribs):
                self.ribList.item(i).setText(self._ribText(rib))
                icon = RE.profileIcon(rib, color=color)
                if icon is not None:
                    self.ribList.item(i).setIcon(icon)
            return
        self._ribLoading = True
        self.ribList.clear()
        for rib in ribs:
            item = QtWidgets.QListWidgetItem(self._ribText(rib))
            icon = RE.profileIcon(rib, color=color)
            if icon is not None:
                item.setIcon(icon)
            self.ribList.addItem(item)
        self.ribRows = names
        self.ribList.setCurrentRow(names.index(keep) if keep in names else (0 if names else -1))
        self._ribLoading = False
        self._showRib(self.ribList.currentRow())

    def _showRib(self, i):
        rib = self.wing.Document.getObject(self.ribRows[i]) if self.wing is not None and 0 <= i < len(self.ribRows) else None
        if rib is None:
            if self.ribForm is not None:
                self.ribForm.setVisible(False)
            return
        if self.ribForm is None:
            from freecad.AirPlaneDesign.modules.airPlaneRib.ribEditor import RibForm

            self.ribForm = RibForm(rib, buttons=True)
            self.ribForm.setObjectName("wingDockRibForm")
            self.ribScroll.setWidget(self.ribForm)
            self.ribForm.setAutoFillBackground(False)  # QScrollArea.setWidget turns it on: the palette's Window is white (invisible light text on it), the theme's is not
            self.ribScroll.viewport().setAutoFillBackground(False)
            self.ribForm.applyButton.clicked.connect(self._afterRibApply)  # after the form's own applyNow (one undo step)
        else:
            self.ribForm.setRib(rib)
        self.ribForm.setVisible(True)

    def _onRib(self, i):
        """A click in the list of ribs shows that rib in the form and selects it in the tree."""
        if self._ribLoading:
            return
        self._commitPreview()
        self._showRib(i)
        rib = self.currentRib()
        if rib is not None and not self._syncing:
            self._syncing = True
            try:
                self.selectInTree(rib)
            finally:
                self._syncing = False

    def _afterRibApply(self):
        self._update()

    def showRib(self, rib):
        """Show ``rib`` in the *Ribs* tab (the tree selected it, or the rib was double clicked)."""
        if rib.Name not in self.ribRows:
            return
        self._ribLoading = True
        self.ribList.setCurrentRow(self.ribRows.index(rib.Name))
        self._ribLoading = False
        self._showRib(self.ribList.currentRow())
        self.tabs.setCurrentWidget(self.ribsTab)

    def _dropStructure(self):
        if self.structurePanel is not None:
            self.structureLayout.removeWidget(self.structurePanel)
            self.structurePanel.deleteLater()
        self.structurePanel = None
        self._structureWing = None

    def _ensureStructure(self):
        """The *Structure* tab holds the structure editor's own widget, built for the wing when the tab is shown."""
        if self.wing is None or not M.isAlive(self.wing) or not M.isReadable(self.wing):
            return
        if self.structurePanel is not None and self._structureWing is self.wing:
            self.structurePanel.setPanel(self.currentPanel())  # the panel may have changed: its elements and its ribs
            return
        self._dropStructure()
        from freecad.AirPlaneDesign.modules.airPlaneStructure import structure as ST
        from freecad.AirPlaneDesign.modules.airPlaneStructure.structureEditor import StructurePanel

        ST.addStructureProperty(self.wing)
        self.structurePanel = StructurePanel(self.wing)
        self.structureLayout.addWidget(self.structurePanel)
        self._structureWing = self.wing
        self.structurePanel.setPanel(self.currentPanel())

    def _ensureManufacturing(self):
        """The *Manufacturing* tab, built for the wing when the tab is shown (nothing is written in the document)."""
        if self.wing is None or not M.isAlive(self.wing):
            return
        if self.manufacturingPanel is not None and self.manufacturingPanel.wing is self.wing:
            self.manufacturingPanel.refresh()
            return
        if self.manufacturingPanel is not None:
            self.manufacturingLayout.removeWidget(self.manufacturingPanel)
            self.manufacturingPanel.deleteLater()
        from freecad.AirPlaneDesign.modules.airPlaneManufacturing.manufacturingPanel import ManufacturingPanel

        self.manufacturingPanel = ManufacturingPanel(self.wing)
        self.manufacturingLayout.addWidget(self.manufacturingPanel)

    def _tabChanged(self, i):
        self._commitPreview()
        if self.tabs.widget(i) is self.structureTab:
            self._ensureStructure()
        elif self.tabs.widget(i) is self.manufacturingTab:
            self._ensureManufacturing()
        elif self.tabs.widget(i) is self.ribsTab:
            self._updateRibs()  # the thumbnails again, with the colour that reads on the list now that it is shown

    # ------------------------------------------------------------------ editing: one gesture = one undo step
    def _say(self, text):
        self.status.setText(text)

    def _onChange(self, field, value):
        """A field changed (an arrow, the wheel, Enter after typing): apply it inside the gesture's open undo step."""
        if self._loading or self.wing is None or not M.isAlive(self.wing):
            return
        panel = self.currentPanel()
        if panel is None:
            return
        try:
            if self._step is not None and self._stepField != field:
                self._commitPreview()
            if self._step is None:
                self._step = Step(self.wing.Document, translate("WingDock", "Edit panel: %s") % translate("PanelEdit", PE.LABELS[field]))
                self._step.begin()
                self._stepField = field
            PE.setField(self.wing, panel, field, value, whole=self.whole.isChecked())
            self._step.refresh()
            self._say("")
            self._idle.start(IDLE_COMMIT_MS)
            self._update(skip=field)
        except PE.PanelEditError as exc:
            self._abortPreview()
            self._say(str(exc))
        except Exception as exc:  # noqa: BLE001 - say it, never raise into Qt
            FreeCAD.Console.PrintError("Wing panel: %s\n" % traceback.format_exc())
            self._abortPreview()
            self._say(str(exc))

    def _onProfile(self):
        """The profile field: one step on Enter / focus out (no preview, a NACA code is only valid once complete)."""
        if self._loading or self.wing is None or not M.isAlive(self.wing):
            return
        panel = self.currentPanel()
        text = self.edits["profile"].text().strip()
        if panel is None or not text or M.profileName(text) == PE.profileOf(panel):
            return
        from freecad.AirPlaneDesign.undo import undoStep

        try:
            with undoStep(self.wing.Document, translate("WingDock", "Edit panel: %s") % translate("PanelEdit", PE.LABELS["profile"])):
                PE.setField(self.wing, panel, "profile", text, whole=self.whole.isChecked())
            self._say("")
        except PE.PanelEditError as exc:
            self._say(str(exc))
        except Exception as exc:  # noqa: BLE001
            FreeCAD.Console.PrintError("Wing panel: %s\n" % traceback.format_exc())
            self._say(str(exc))
        self._update()

    def _commitPreview(self):
        """End the gesture: recompute and commit the open step (a no-op when none is open)."""
        self._idle.stop()
        step, self._step, self._stepField = self._step, None, None
        if step is None:
            return
        try:
            step.commit()
        except Exception as exc:  # noqa: BLE001 - the step aborted itself
            self._say(str(exc))
        self._update()

    def _abortPreview(self):
        """Take back the open step (Escape, hiding, another wing or document): the model is as before the gesture."""
        self._idle.stop()
        step, self._step, self._stepField = self._step, None, None
        if step is not None:
            step.abort()
            if self.wing is not None and not M.isAlive(self.wing):
                doc = FreeCAD.getDocument(step.doc.Name) if step.doc.Name in FreeCAD.listDocuments() else None
                self.wing = doc.getObject(self.wing.Name) if doc is not None and doc.getObject(self.wing.Name) is not None else None
            if self.wing is not None:
                self._update()

    def keyPressEvent(self, event):
        if event.key() == QtCore.Qt.Key_Escape and self._step is not None:
            self._abortPreview()
            self._say(translate("WingDock", "Edit cancelled"))
            return
        super().keyPressEvent(event)

    def hideEvent(self, event):
        self._abortPreview()
        HANDLES.sync(None)
        super().hideEvent(event)

    def _panelButton(self, key):
        """Insert, Duplicate, Delete: each is ONE undo step (the functions open it)."""
        if self.wing is None or not M.isAlive(self.wing):
            return
        self._commitPreview()
        panel = self.currentPanel()
        if panel is None:
            return
        from .panelSplit import SplitError, insertPanel

        try:
            if key == "insert":
                target = insertPanel(panel)
            elif key == "duplicate":
                target = PE.duplicatePanel(self.wing, panel)
            else:
                target = PE.deletePanel(self.wing, panel)
            self._say("")
        except (PE.PanelEditError, SplitError) as exc:
            self._say(str(exc))
            return
        except Exception as exc:  # noqa: BLE001
            FreeCAD.Console.PrintError("Wing panel: %s\n" % traceback.format_exc())
            self._say(str(exc))
            return
        self.setWing(self.wing, target)
        self.selectInTree(target)

    # ------------------------------------------------------------------ the selection, both ways
    def _onRow(self, i):
        """A click in the list selects the panel in the tree."""
        self._commitPreview()
        if self.wing is not None and self.rows:
            self._showRow(i)
            self.quantities.highlight(i)
        if self._syncing or not 0 <= i < len(self.rows) or self.wing is None:
            return
        panel = self.wing.Document.getObject(self.rows[i]["name"])
        if panel is not None:
            self._syncing = True
            try:
                self.selectInTree(panel)
            finally:
                self._syncing = False

    def followSelection(self, objects=None):
        """Show the wing of the selection and highlight its panel. With nothing selected the dock keeps its wing, or takes the
        only wing of the active document."""
        objects = self.selectedObjects() if objects is None else objects
        if objects:
            for obj in objects:
                kind = type(getattr(obj, "Proxy", None)).__name__
                part = kind in ("FuselageFormer", "FuselageStringer", "FuselageStructure")
                body = obj if kind == "Fuselage" else getattr(obj, "Fuselage", None) if part else None
                if body is not None:
                    if not self.showingFuselage() or self.fuselagePanel.obj is not body:
                        self.showFuselage(body)
                    if part:
                        self.fuselagePanel.showPart(obj)
                    return
            wing, _reason = SEL.wingFor(objects)
            if wing is not None:
                self.setWing(wing, M.panelOf(objects, wing))
                rib = next((o for o in objects if SEL.isRib(o)), None)
                if rib is not None:
                    self.showRib(rib)
            return
        if self.showingFuselage():
            return
        if self.wing is not None and M.isAlive(self.wing):
            return
        doc = FreeCAD.ActiveDocument
        wing, _reason = SEL.wingFor([], doc.Objects) if doc is not None else (None, None)
        self.setWing(wing) if wing is not None else self.showNothing()

    def refresh(self, reselect=False):
        """After a deletion, a recompute, an Undo or a change of document: drop what no longer exists, redraw the values."""
        if self.showingFuselage():
            if not (reselect and self.fuselagePanel.obj.Document is not FreeCAD.ActiveDocument):
                return  # the page follows its fuselage by itself
            self.showWingPage()
        if reselect and self._step is not None:
            self._abortPreview()  # another document became active: the gesture is over
        if self.wing is not None and not M.isAlive(self.wing):
            self.showNothing()
        elif self.wing is not None and reselect and self.wing.Document is not FreeCAD.ActiveDocument:
            self.showNothing()  # another document became active: follow that one
        elif self.wing is not None:
            self._update()
        if reselect or self.wing is None:
            self.followSelection([])

    # ------------------------------------------------------------------ scheduled work (observers)
    def _schedule(self, what):
        if not self._pending:
            QtCore.QTimer.singleShot(0, self._run)
        self._pending.add(what)

    def scheduleSelection(self):
        if not self._syncing and self.isVisible():
            self._schedule("selection")

    def scheduleRefresh(self, reselect=False):
        if self.isVisible():
            self._schedule("reselect" if reselect else "refresh")

    def _run(self):
        what, self._pending = self._pending, set()
        try:
            if "selection" in what:
                self.followSelection()
            if what:  # a deletion and a change of selection arrive together (the tree empties the selection): both must be shown
                self.refresh(reselect="reselect" in what)
        except Exception:  # noqa: BLE001 - an observer must never raise into FreeCAD
            FreeCAD.Console.PrintError("Wing panel: %s\n" % traceback.format_exc())


# ---------------------------------------------------------------------- one dock per session
_state = {"dock": None, "watcher": None}


def current():
    return _state["dock"]


def showDock(parent=None):
    """Create the dock (once), add it beside the 3D view, show it on the selection. Returns it."""
    dock = _state["dock"]
    if dock is None:
        try:
            mw = parent if parent is not None else FreeCADGui.getMainWindow()
        except Exception:  # noqa: BLE001 - no main window (a console session)
            mw = None
        dock = WingDock(mw)
        if mw is not None:
            mw.addDockWidget(QtCore.Qt.RightDockWidgetArea, dock)
        watcher = _Watcher(dock)
        try:
            FreeCADGui.Selection.addObserver(watcher)
        except Exception:  # noqa: BLE001 - no selection without an interface: the dock then follows the documents only  # nosec B110
            pass
        FreeCAD.addDocumentObserver(watcher)
        _state["dock"], _state["watcher"] = dock, watcher
        HANDLES.onChange(dock._update)
    dock.show()
    dock.raise_()
    dock.followSelection()
    return dock


def toggleDock():
    dock = _state["dock"]
    if dock is not None and dock.isVisible():
        dock.hide()
        return dock
    return showDock()


def shutdown():
    """Remove the dock and its observers (before ``live.reload()`` purges the modules, and in tests). Returns True when it was
    visible, so that the reload can open it again."""
    dock, watcher = _state["dock"], _state["watcher"]
    _state["dock"] = _state["watcher"] = None
    HANDLES.onChange(None)
    HANDLES.clear()
    if dock is None:
        return False
    was = dock.isVisible()
    try:
        dock._abortPreview()
        if dock.fuselagePanel is not None:
            dock.fuselagePanel.shutdown()
    except Exception:  # noqa: BLE001 - a dock in a bad state must still be removed  # nosec B110
        pass
    for remove in (lambda: FreeCADGui.Selection.removeObserver(watcher), lambda: FreeCAD.removeDocumentObserver(watcher)):
        try:
            remove()
        except Exception:  # noqa: BLE001 - already gone, or no selection without an interface  # nosec B110
            pass
    try:
        parent = dock.parentWidget()
        if parent is not None and hasattr(parent, "removeDockWidget"):
            parent.removeDockWidget(dock)
        dock.close()
        dock.deleteLater()
    except RuntimeError:  # the C++ widget is already deleted
        pass
    return was


class CommandWingDock:
    "Show or hide the wing panel (dockable, beside the tree and the 3D view)."

    def GetResources(self):
        return {
            "Pixmap": os.path.join(smWB_icons_path, "wing.png"),
            "MenuText": QT_TRANSLATE_NOOP("airPlaneDesignWingDock", "Show/hide the model panel"),
            "ToolTip": QT_TRANSLATE_NOOP("airPlaneDesignWingDock", "Show or hide the panel of what is selected in the tree: a wing or a fuselage"),
        }

    def IsActive(self):
        return True

    def Activated(self):
        toggleDock()


if FreeCAD.GuiUp:
    from freecad.AirPlaneDesign.live import register

    register("airPlaneDesignWingDock", CommandWingDock())
