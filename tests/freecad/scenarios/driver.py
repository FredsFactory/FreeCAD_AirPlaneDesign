"""The *driver* of the GUI scenarios (roadmap 7.10): the only place that knows how the interface looks.

A scenario says what a person does (``open_example``, ``edit_rib``, ``set_thickness``, ``apply``, ``undo``);
this module does it with real widgets found by ``objectName`` and real clicks (``QTest``). When the
interface is reshaped (0.8.1) only this file changes, the scenarios stay.

* No ``sleep``: a state is awaited by ``wait_until(condition, timeout)``, which pumps the Qt events.
* The rib editor opens the way a double click opens it (``setEdit`` of the rib, a modal dialog) when the
  interface is there; in a console session (``freecadcmd``) it is shown as an ordinary window.
* Only documents named ``APD_SCN_*`` are created, and only those are closed."""
import json
import os
import shutil
import tempfile
import time
import traceback

import FreeCAD

PREFIX = "APD_SCN_"


def gui_available():
    try:
        import FreeCADGui

        return FreeCADGui.getMainWindow() is not None
    except Exception:  # noqa: BLE001
        return False


def _qt():
    """(QtCore, QtTest, QtWidgets); a console session gets an offscreen QApplication (FreeCAD's ``PySide`` shim has
    no ``QtTest``, ``PySide6`` is the real binding)."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide import QtCore, QtWidgets
    from PySide6 import QtTest

    if QtWidgets.QApplication.instance() is None:
        import locale

        QtWidgets.QApplication([])
        locale.setlocale(locale.LC_NUMERIC, "C")  # a QApplication applies the machine's decimal comma
    return QtCore, QtTest, QtWidgets


class Verdict:
    """Steps with a pass / fail each; the result is one JSON-able dict. The screenshot is taken on failure only."""

    def __init__(self, name):
        self.name = name
        self.steps = []
        self.log = []
        self.screenshot = None

    def step(self, title, ok, detail: object = ""):
        self.steps.append({"step": title, "ok": bool(ok), "detail": "" if ok else str(detail)})
        print(("PASS " if ok else "FAIL ") + title + ("" if ok else " — %s" % (detail,)), flush=True)
        return bool(ok)

    def note(self, text):
        self.log.append(str(text))

    @property
    def failures(self):
        return [s["step"] for s in self.steps if not s["ok"]]

    def fail_snapshot(self, folder=None):
        """A screenshot of the main window, taken only when a step failed (and only with an interface)."""
        if not self.failures or not gui_available():
            return None
        try:
            import FreeCADGui

            path = os.path.join(folder or tempfile.gettempdir(), "%s-failure.png" % self.name)
            FreeCADGui.getMainWindow().grab().save(path)
            self.screenshot = path
        except Exception as exc:  # noqa: BLE001
            self.note("no screenshot: %s" % exc)
        return self.screenshot

    def result(self):
        return {"scenario": self.name, "ok": not self.failures, "checks": len(self.steps), "failures": self.failures,
                "steps": self.steps, "log": self.log, "screenshot": self.screenshot}

    def finish(self):
        self.fail_snapshot()
        print("RESULT " + json.dumps(self.result()), flush=True)
        print("ALL OK" if not self.failures else "FAILED: %s" % self.failures, flush=True)
        return not self.failures


def wait_until(condition, timeout=10.0, what="a condition"):
    """Pump the Qt events until ``condition()`` is true; raise ``TimeoutError`` after ``timeout`` seconds."""
    _core, _test, widgets = _qt()
    app = widgets.QApplication.instance()
    end = time.monotonic() + timeout
    while True:
        if app is not None:
            app.processEvents()
        value = condition()
        if value:
            return value
        if time.monotonic() > end:
            raise TimeoutError("timed out after %.0f s waiting for %s" % (timeout, what))


def find(name, root=None, timeout=5.0):
    """The widget whose ``objectName`` is ``name`` (below ``root``, or among all windows)."""
    _core, _test, widgets = _qt()

    def look():
        """The first VISIBLE widget of that name: a closed dialog can linger as a child of the main window
        (and ``findChild`` would return it)."""
        if root is not None:
            pool = [root] + root.findChildren(widgets.QWidget, name)
        else:
            pool = list(widgets.QApplication.allWidgets())
        return next((w for w in pool if w.objectName() == name and w.isVisible()), None)

    return wait_until(look, timeout, "the widget %r" % name)


def click(widget):
    """A real click (``QTest``) on the widget. A radio button or a check box only reacts on its indicator or
    its text, not on the empty part of a wide widget: click near its left edge, and make sure it took."""
    core, test, _w = _qt()
    wait_until(widget.isEnabled, 3.0, "%s to be enabled" % widget.objectName())
    checkable = widget.isCheckable() if hasattr(widget, "isCheckable") else False
    if checkable:
        point = core.QPoint(min(10, max(1, widget.width() // 2)), widget.height() // 2)
        test.QTest.mouseClick(widget, core.Qt.LeftButton, core.Qt.NoModifier, point)
    else:
        test.QTest.mouseClick(widget, core.Qt.LeftButton)
    pump()
    if checkable and widget.autoExclusive() and not widget.isChecked():
        raise RuntimeError("the click did not check %s" % (widget.objectName() or widget))


def pump(times=6):
    _core, _test, widgets = _qt()
    for _ in range(times):
        widgets.QApplication.processEvents()


# ------------------------------------------------------------------------------------------ intents
def start():
    """Activate the workbench (with an interface) and return the root of the workbench's folder."""
    import airplanedesign.paths as P

    if gui_available():
        import FreeCADGui

        FreeCADGui.activateWorkbench("AirPlaneDesignWorkbench")
        pump()
    return P.ROOT_DIR


def open_example(name="Wing-example.FCStd"):
    """Open a temporary copy of an example (the original is never touched), named ``APD_SCN_<name>``."""
    import airplanedesign.paths as P

    folder = tempfile.mkdtemp(prefix="apd_scn_")
    target = os.path.join(folder, PREFIX + os.path.splitext(name)[0] + ".FCStd")
    shutil.copy(os.path.join(P.ROOT_DIR, "examples", name), target)
    doc = FreeCAD.openDocument(target)
    FreeCAD.setActiveDocument(doc.Name)
    doc.recompute()
    doc.UndoMode = 1
    return doc


def close_documents():
    """Close the documents of the scenarios (``APD_SCN_*``) and nothing else."""
    for name in [n for n in FreeCAD.listDocuments() if n.startswith(PREFIX)]:
        FreeCAD.closeDocument(name)


def first_rib(doc, index=0):
    ribs = [o for o in doc.Objects if type(getattr(o, "Proxy", None)).__name__ == "WingRib"]
    ribs.sort(key=lambda r: r.Placement.Base.y)
    return ribs[index]


def _editor_of(rib, widgets):
    """What a double click on ``rib`` showed: the rib editor dialog, or the form of the *Ribs* tab of the Wing panel once it is on that rib."""
    for w in widgets.QApplication.allWidgets():
        if not w.isVisible():
            continue
        if w.objectName() == "ribEditor":
            return w
        if w.objectName() == "wingDockRibForm" and (w.rib.Document.Name, w.rib.Name) == (rib.Document.Name, rib.Name):
            return w
    return None


def edit_rib(rib, actions, timeout=30.0):
    """Edit ``rib`` as a double click does, run ``actions(editor)``, and close what the double click opened. With an interface that is the *Ribs* tab of the
    Wing panel (the dialog for a wing the panel cannot show); in a console session, the dialog.

    ``actions`` runs once the editor is shown; whatever it leaves open in a dialog is cancelled. Exceptions of
    ``actions`` are returned (not raised through Qt's event loop)."""
    core, _test, widgets = _qt()
    outcome = {"error": None, "ran": False, "dialogs": []}
    started = time.monotonic()

    def watch():
        """A message box nobody expects must not hang the verdict: read it, close it, report it. The editor
        itself is closed when the scenario takes longer than ``timeout``."""
        for w in widgets.QApplication.topLevelWidgets():
            if isinstance(w, widgets.QMessageBox) and w.isVisible():
                outcome["dialogs"].append(w.text())
                w.reject()
            elif w.objectName() == "ribEditor" and w.isVisible() and time.monotonic() - started > timeout:
                outcome["dialogs"].append("timed out after %.0f s" % timeout)
                w.reject()

    for stale in [w for w in widgets.QApplication.topLevelWidgets() if w.objectName() == "ribEditor" and not w.isVisible()]:
        stale.deleteLater()  # left by an earlier run
    watcher = core.QTimer()
    watcher.setInterval(200)
    watcher.timeout.connect(watch)
    watcher.start()

    def run():
        try:
            editor = wait_until(lambda: _editor_of(rib, widgets), timeout, "the rib editor (dialog, or Ribs tab of the Wing panel)")
            outcome["ran"] = True
            if editor.rib is not rib:  # the editor must be on THE rib of the scenario
                raise RuntimeError("the rib editor opened on %s of %s, not on %s of %s" % (
                    editor.rib.Name, editor.rib.Document.Name, rib.Name, rib.Document.Name))
            actions(editor)
        except Exception:  # noqa: BLE001
            outcome["error"] = traceback.format_exc()
        finally:
            for w in widgets.QApplication.topLevelWidgets():
                if w.objectName() == "ribEditor" and w.isVisible():
                    w.reject()

    if gui_available() and FreeCADGui_active_document(rib):
        import FreeCADGui

        from airplanedesign.modules.airPlaneWing import wingDock

        docked = wingDock.current() is not None and wingDock.current().isVisible()
        core.QTimer.singleShot(0, run)
        # the interface's active document is not always the one opened from a script: name it
        FreeCADGui.setActiveDocument(rib.Document.Name)
        FreeCADGui.getDocument(rib.Document.Name).setEdit(rib.Name)  # the dialog is modal (returns when it closes), the Wing panel is not
        pump()  # ... so with the panel the actions have still to run
        if not docked and wingDock.current() is not None:
            wingDock.current().close()  # it was not there before: leave the interface as it was
            pump()
    else:
        from airplanedesign.modules.airPlaneRib.ribEditor import RibEditor

        editor = RibEditor(rib)
        editor.show()
        run()
    watcher.stop()
    if not outcome["ran"] and outcome["error"] is None:
        outcome["error"] = "the rib editor never opened"
    if outcome["dialogs"]:
        outcome["error"] = ((outcome["error"] + "\n") if outcome["error"] else "") + "unexpected dialog(s): " + " | ".join(outcome["dialogs"])
    return outcome["error"]


def FreeCADGui_active_document(rib):
    try:
        import FreeCADGui

        return FreeCADGui.getDocument(rib.Document.Name) is not None
    except Exception:  # noqa: BLE001
        return False


def set_thickness(editor, mm, widget="thicknessSpin"):
    spin = find(widget, editor)
    spin.setValue(float(mm))
    pump()
    return spin


def choose_scope(editor, scope):
    click(find("scope" + scope.capitalize(), editor))


def apply(editor):
    """*Apply*: the button of the dialog (found by its name), or the form's own button in the Wing panel."""
    click(getattr(editor, "applyButton", None) or find("applyButton", editor))


def undo(doc):
    import FreeCADGui

    if gui_available():
        FreeCADGui.runCommand("Std_Undo", 0)
        pump()
    else:
        doc.undo()
    doc.recompute()


def select(doc, name):
    """Select an object the way a click in the tree does (with an interface; nothing in a console session)."""
    if not gui_available():
        return
    import FreeCADGui

    FreeCADGui.Selection.clearSelection()
    FreeCADGui.Selection.addSelection(doc.Name, name)
    pump()


def frame_wing(doc, wing_name):
    """*Put the wing in its own frame*: the real menu command on a real selection; in a console session, the facade."""
    if gui_available():
        import FreeCADGui

        select(doc, wing_name)
        FreeCADGui.runCommand("airPlaneDesignWingFrame", 0)
        pump()
    else:
        from airplanedesign import automation

        automation.wrap_wing_in_frame(wing_name, document=doc.Name)
    doc.recompute()


def move_frame(doc, frame_name, position, axis, angle):
    """Type a new Placement on the frame, in its own transaction, as the property editor does."""
    import FreeCAD

    part = doc.getObject(frame_name)
    doc.openTransaction("Edit property")
    part.Placement = FreeCAD.Placement(FreeCAD.Vector(*position), FreeCAD.Rotation(FreeCAD.Vector(*axis), angle))
    doc.commitTransaction()
    doc.recompute()
    pump()


def redo(doc):
    import FreeCADGui

    if gui_available():
        FreeCADGui.runCommand("Std_Redo", 0)
        pump()
    else:
        doc.redo()
    doc.recompute()


def open_plane_panel(doc, plane_name):
    """Double click on a plane: its task panel (a dock, not a modal dialog). Returns the dialog, or None when nothing opened."""
    if not gui_available():
        return None
    import FreeCADGui

    FreeCADGui.getDocument(doc.Name).setEdit(plane_name)
    pump()
    return FreeCADGui.Control.activeTaskDialog()


def close_panel(accept=False):
    """Close the task panel that is open, applying it or not."""
    if not gui_available():
        return
    import FreeCADGui

    dialog = FreeCADGui.Control.activeTaskDialog()
    if dialog is not None and accept:
        dialog.accept()
    FreeCADGui.Control.closeDialog()
    pump()
