"""Ask before a panel or a rib is deleted from the tree view.

The tree deletes the object on its own; the wing panel (dock) only learns of it afterwards, and the
model (``IntermediateRibs``, the shared junction ribs) can end up out of step with what the user sees.
The view providers' ``onDelete`` call these helpers so the user is warned and can say no.

Without an interface (``freecadcmd``, the tests) nothing is asked and the deletion goes on. A scripted
interface run sets ``AIRPLANEDESIGN_NO_CONFIRM=1`` for the same effect.
"""

__title__ = "AirPlaneDesign - confirm a deletion in the tree"

import os

from freecad.AirPlaneDesign.i18n import translate

NO_CONFIRM_ENV = "AIRPLANEDESIGN_NO_CONFIRM"


def _mainWindow():
    if os.environ.get(NO_CONFIRM_ENV):
        return None
    try:
        import FreeCADGui

        return FreeCADGui.getMainWindow()
    except Exception:
        return None


def _widgets():
    try:
        from PySide import QtWidgets

        return QtWidgets
    except ImportError:
        from PySide import QtGui

        return QtGui


def confirmDelete(title, text):
    """Ask Yes/No (No by default); True when the user accepts or when there is no interface."""
    window = _mainWindow()
    if window is None:
        return True
    box = _widgets().QMessageBox
    answer = box.warning(window, title, text, box.Yes | box.No, box.No)
    return answer == box.Yes


def informRefused(title, text):
    """Tell the user a deletion is refused (a message box when there is an interface)."""
    window = _mainWindow()
    if window is not None:
        _widgets().QMessageBox.warning(window, title, text)


def confirmPanelDelete(panel):
    """The panel is merged into the next one (or removed, from the tip): say so and ask."""
    ribs = len(list(getattr(panel, "Ribs", None) or []))
    return confirmDelete(
        translate("TreeDelete", "Delete a wing panel"),
        translate(
            "TreeDelete",
            "Delete the panel %s?\n\nIts span goes to the next panel (or the wing gets shorter if it is the "
            "last one) and its ribs (%d) are removed with it. Use Undo to get it back.\n\n"
            "To change the wing, the wing panel (dock) is the safer way.",
        )
        % (panel.Label, ribs),
    )


def confirmRibDelete(rib):
    """An intermediate or loose rib: ask."""
    return confirmDelete(
        translate("TreeDelete", "Delete a rib"),
        translate(
            "TreeDelete",
            "Delete the rib %s?\n\nThe panel will have one rib less than its Intermediate ribs setting "
            "says, until it is rebuilt (and it then brings the rib back). To change the number of ribs, use "
            "the Ribs tab of the wing panel (dock).",
        )
        % rib.Label,
    )


def refuseRibDelete(rib, reason):
    """A rib the wing is built from: it is not deleted."""
    informRefused(
        translate("TreeDelete", "Delete a rib"),
        translate(
            "TreeDelete",
            "%s is %s: it was not deleted.\n\nDelete the panel instead, or use Undo.",
        )
        % (rib.Label, reason),
    )
