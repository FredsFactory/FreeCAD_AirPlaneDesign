"""Menu command of the plan images (roadmap 8.3.1): *Add a plan image...*, in the sub-menu *Plans*. It asks for the view (top, front, side)
then for the image file; a plan already there for that view is replaced, in ONE undo step."""

__title__ = "FreeCAD Airplane Design - plan images command"

import FreeCAD

from airplanedesign.i18n import QT_TRANSLATE_NOOP, translate

try:
    import FreeCADGui
except ImportError:  # pragma: no cover - no interface
    FreeCADGui = None

from . import planImages as PI

VIEW_NAMES = (
    ("top", QT_TRANSLATE_NOOP("PlanCommand", "Top (from above: X to the right, Y up)")),
    ("front", QT_TRANSLATE_NOOP("PlanCommand", "Front (X to the right, Z up)")),
    ("side", QT_TRANSLATE_NOOP("PlanCommand", "Side (right view: Y to the right, Z up)")),
)


def addPlan(doc, view, path):
    """Replace or add the plan of ``view`` with the image ``path``, in one undo step; returns the plan. ``PI.PlanError`` when it cannot be done."""
    from airplanedesign.undo import undoStep

    PI.imageSize(path)  # refuse before anything is touched
    with undoStep(doc, translate("PlanCommand", "Add a plan image")):
        PI.removePlanImage(doc, view)
        return PI.addPlanImage(doc, view, path)


class CommandAddPlanImage:
    "Add the image of a view (top, front, side) as an underlay of the model."

    def GetResources(self):
        return {
            "MenuText": QT_TRANSLATE_NOOP("airPlaneDesignPlanImage", "Add a plan image..."),
            "ToolTip": QT_TRANSLATE_NOOP("airPlaneDesignPlanImage", "Choose a view (top, front or side) then an image (PNG, JPG): it is drawn as a "
                                         "transparent underlay to draw the wing, the stabiliser and the fin from. The image is stored in the document"),
        }

    def IsActive(self):
        return FreeCAD.ActiveDocument is not None

    def Activated(self):
        from PySide import QtWidgets

        main = FreeCADGui.getMainWindow()
        labels = [translate("PlanCommand", text) for _view, text in VIEW_NAMES]
        label, ok = QtWidgets.QInputDialog.getItem(main, translate("PlanCommand", "Add a plan image"), translate("PlanCommand", "View of the plan:"), labels, 0, False)
        if not ok:
            return
        view = VIEW_NAMES[labels.index(label)][0]
        path, _filter = QtWidgets.QFileDialog.getOpenFileName(main, translate("PlanCommand", "Image of the plan"), "", translate("PlanCommand", "Images (*.png *.jpg *.jpeg *.bmp)"))
        if not path:
            return
        try:
            addPlan(FreeCAD.ActiveDocument, view, path)
        except PI.PlanError as exc:
            FreeCAD.Console.PrintError("%s\n" % exc)
            QtWidgets.QMessageBox.warning(main, translate("PlanCommand", "Add a plan image"), str(exc))


if FreeCAD.GuiUp:
    from airplanedesign.live import register

    register("airPlaneDesignPlanImage", CommandAddPlanImage())
