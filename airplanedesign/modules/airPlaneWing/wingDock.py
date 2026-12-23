"""The dockable wing panel (roadmap 8.1.3, skeleton): the panels of a wing on the left, the selected one on the right, bound to
the tree selection, and it stays open beside the tree and the 3D view (the editors are modal dialogs).

**Read-only for now**: the per-panel editing is 8.1.4, and the double click still opens the editors (the old wing editor stays one
release as a fallback). What this step settles is the part that is hard to get right later:

* **the selection, both ways**: selecting a wing, a panel, a rib or a structure element in the tree shows that wing and highlights
  the panel; a click in the list selects the panel in the tree;
* **a document observer**: a deleted object, a closed document, another active document, a recompute (the values change);
* **``live.reload()``**: the dock keeps its classes, so ``shutdown()`` closes it before the modules are purged and ``showDock()``
  opens it again (see ``airplanedesign/live.py``);
* **an older wing** (no rib list in its panels) is shown with a message and the way to convert it, never a crash.

FreeCAD calls its observers in the middle of a transaction or a recompute: they only **schedule** a refresh on the Qt event loop."""

__title__ = "FreeCAD Airplane Design - wing dock"
__author__ = "F. Nivoix"
__url__ = "https://fredsfactory.fr"

import traceback

from PySide import QtCore, QtWidgets

from airplanedesign import selection as SEL
from airplanedesign.i18n import QT_TRANSLATE_NOOP, translate

from . import wingDockModel as M
from .wingCommon import FreeCAD, FreeCADGui, os, smWB_icons_path

OBJECT_NAME = "AirPlaneDesignWingDock"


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


class WingDock(QtWidgets.QDockWidget):
    def __init__(self, parent=None):
        super().__init__(translate("WingDock", "Wing"), parent)
        self.setObjectName(OBJECT_NAME)
        self.wing = None
        self.rows = []
        self._syncing = False
        self._pending = None  # "selection" | "refresh" | "reselect": the coalesced work waiting for the event loop
        self.selectInTree = _selectInTree  # replaced by the tests
        self.selectedObjects = _selectedObjects

        body = QtWidgets.QWidget()
        outer = QtWidgets.QVBoxLayout(body)
        self.header = QtWidgets.QLabel("")
        self.header.setStyleSheet("font-weight: bold")
        self.message = QtWidgets.QLabel("")
        self.message.setWordWrap(True)
        outer.addWidget(self.header)
        outer.addWidget(self.message)
        split = QtWidgets.QHBoxLayout()
        self.list = QtWidgets.QListWidget()
        self.list.setObjectName("wingDockPanels")
        self.list.setMinimumWidth(170)
        self.list.currentRowChanged.connect(self._onRow)
        split.addWidget(self.list, 2)
        self.detailBox = QtWidgets.QGroupBox("")
        form = QtWidgets.QFormLayout(self.detailBox)
        self.values = {}
        for key, text in (
            ("root_chord", QT_TRANSLATE_NOOP("WingDock", "Root chord")),
            ("tip_chord", QT_TRANSLATE_NOOP("WingDock", "Tip chord")),
            ("span", QT_TRANSLATE_NOOP("WingDock", "Span")),
            ("profile", QT_TRANSLATE_NOOP("WingDock", "Profile")),
            ("ribs", QT_TRANSLATE_NOOP("WingDock", "Intermediate ribs")),
            ("thickness", QT_TRANSLATE_NOOP("WingDock", "Rib thickness")),
        ):
            label = QtWidgets.QLabel("")
            label.setObjectName("wingDock_" + key)
            label.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)
            self.values[key] = label
            form.addRow(translate("WingDock", text), label)
        split.addWidget(self.detailBox, 3)
        outer.addLayout(split, 1)
        self.setWidget(body)
        self.setMinimumWidth(420)
        self.showNothing()

    # ------------------------------------------------------------------ what is shown
    def showNothing(self, text=None):
        self.wing = None
        self.rows = []
        self._syncing = True
        self.list.clear()
        self._syncing = False
        self.header.setText("")
        self.message.setText(text if text is not None else translate("WingDock", "Select a wing, a wing panel or a rib to see its panels."))
        self.detailBox.setTitle("")
        for label in self.values.values():
            label.setText("")
        self.detailBox.setEnabled(False)

    def setWing(self, wing, panel=None):
        """Show ``wing``; ``panel`` (a panel object of that wing) is highlighted, else the current one stays."""
        keep = panel.Name if panel is not None else self._currentName()
        self.wing = wing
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
            for label in self.values.values():
                label.setText("")
            self.detailBox.setEnabled(False)
            return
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
        self._showRow(self.list.currentRow())

    def _currentName(self):
        i = self.list.currentRow()
        return self.rows[i]["name"] if 0 <= i < len(self.rows) else None

    def _showRow(self, i):
        if not 0 <= i < len(self.rows):
            self.detailBox.setEnabled(False)
            return
        row = self.rows[i]
        self.detailBox.setEnabled(True)
        self.detailBox.setTitle("%d · %s" % (row["index"], row["label"]))
        self.values["root_chord"].setText("%.1f mm" % row["root_chord"])
        self.values["tip_chord"].setText("%.1f mm" % row["tip_chord"])
        self.values["span"].setText("%.1f mm" % row["span"])
        self.values["profile"].setText(row["profile"])
        self.values["ribs"].setText(str(row["ribs"]))
        self.values["thickness"].setText("%.2f mm" % row["thickness"] if row["thickness"] else translate("WingDock", "none (flat profiles)"))

    def currentPanel(self):
        name = self._currentName()
        return self.wing.Document.getObject(name) if self.wing is not None and name else None

    # ------------------------------------------------------------------ the selection, both ways
    def _onRow(self, i):
        """A click in the list selects the panel in the tree."""
        self._showRow(i)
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
            wing, _reason = SEL.wingFor(objects)
            if wing is not None:
                self.setWing(wing, M.panelOf(objects, wing))
            return
        if self.wing is not None and M.isAlive(self.wing):
            return
        doc = FreeCAD.ActiveDocument
        wing, _reason = SEL.wingFor([], doc.Objects) if doc is not None else (None, None)
        self.setWing(wing) if wing is not None else self.showNothing()

    def refresh(self, reselect=False):
        """After a deletion, a recompute or a change of document: drop what no longer exists, redraw the values."""
        if self.wing is not None and (not M.isAlive(self.wing) or (reselect and self.wing.Document is not FreeCAD.ActiveDocument)):
            self.showNothing()  # deleted, or another document became active: follow that one
        elif self.wing is not None:
            self.setWing(self.wing)
        if reselect or self.wing is None:
            self.followSelection([])

    # ------------------------------------------------------------------ scheduled work (observers)
    def _schedule(self, what):
        order = {"refresh": 0, "reselect": 1, "selection": 2}
        if self._pending is None:
            QtCore.QTimer.singleShot(0, self._run)
        if self._pending is None or order[what] > order[self._pending]:
            self._pending = what

    def scheduleSelection(self):
        if not self._syncing and self.isVisible():
            self._schedule("selection")

    def scheduleRefresh(self, reselect=False):
        if self.isVisible():
            self._schedule("reselect" if reselect else "refresh")

    def _run(self):
        what, self._pending = self._pending, None
        try:
            if what == "selection":
                self.followSelection()
            elif what:
                self.refresh(reselect=what == "reselect")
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
        except Exception:  # noqa: BLE001 - no selection without an interface: the dock then follows the documents only
            pass
        FreeCAD.addDocumentObserver(watcher)
        _state["dock"], _state["watcher"] = dock, watcher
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
    if dock is None:
        return False
    was = dock.isVisible()
    for remove in (lambda: FreeCADGui.Selection.removeObserver(watcher), lambda: FreeCAD.removeDocumentObserver(watcher)):
        try:
            remove()
        except Exception:  # noqa: BLE001 - already gone, or no selection without an interface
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
            "MenuText": QT_TRANSLATE_NOOP("airPlaneDesignWingDock", "Wing panel"),
            "ToolTip": QT_TRANSLATE_NOOP("airPlaneDesignWingDock", "Show or hide the wing panel: the panels of the selected wing, bound to the tree selection"),
        }

    def IsActive(self):
        return True

    def Activated(self):
        toggleDock()


if FreeCAD.GuiUp:
    from airplanedesign.live import register

    register("airPlaneDesignWingDock", CommandWingDock())
