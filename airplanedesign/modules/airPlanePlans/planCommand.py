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


def addPlan(doc, view, path, plane=None):
    """Replace or add the plan of ``view`` with the image ``path``, in one undo step; returns the plan. With ``plane`` (an aircraft) the plan goes
    in the group Plans of its tree. ``PI.PlanError`` when it cannot be done."""
    from airplanedesign.undo import undoStep

    PI.imageSize(path)  # refuse before anything is touched
    with undoStep(doc, translate("PlanCommand", "Add a plan image")):
        PI.removePlanImage(doc, view, plane)
        return PI.addPlanImage(doc, view, path, plane=plane)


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
        plane = PI.planeOfSelection()
        if plane is None:
            QtWidgets.QMessageBox.information(main, translate("PlanCommand", "Add a plan image"), translate("PlanCommand", "Select an aircraft (or something of it: a wing, a panel...) in the tree first: the plans are added to its tree."))
            return
        labels = [translate("PlanCommand", text) for _view, text in VIEW_NAMES]
        label, ok = QtWidgets.QInputDialog.getItem(main, translate("PlanCommand", "Add a plan image"), translate("PlanCommand", "View of the plan:"), labels, 0, False)
        if not ok:
            return
        view = VIEW_NAMES[labels.index(label)][0]
        path, _filter = QtWidgets.QFileDialog.getOpenFileName(main, translate("PlanCommand", "Image of the plan"), "", translate("PlanCommand", "Images (*.png *.jpg *.jpeg *.bmp)"))
        if not path:
            return
        try:
            addPlan(FreeCAD.ActiveDocument, view, path, plane)
        except PI.PlanError as exc:
            FreeCAD.Console.PrintError("%s\n" % exc)
            QtWidgets.QMessageBox.warning(main, translate("PlanCommand", "Add a plan image"), str(exc))


VIEW_COMMANDS = {"top": "viewTop", "front": "viewFront", "side": "viewRight"}
_active = {"picker": None}  # the picker waiting for clicks (kept alive here)


def calibrate(doc, plane, a, b, real_mm):
    """Calibrate ``plane`` on the points ``a`` and ``b`` and ``real_mm``, in one undo step; returns ``(factor, checks)`` where ``checks`` is the
    cross-check of this plan with the other calibrated ones (``planScale.crossCheckWith``)."""
    from airplanedesign.undo import undoStep

    from . import planScale as PS

    with undoStep(doc, translate("PlanCommand", "Calibrate a plan image")):
        factor = PS.calibrate(plane, a, b, real_mm)
    return factor, PS.crossCheckWith(doc, plane)


def describe(checks, view):
    """The cross-check lines for the report view: ``view`` is the plan that was just calibrated."""
    return [translate("PlanCommand", "Along %s the %s plan says %.1f mm and the %s plan says %.1f mm: difference %+.1f mm (%+.2f %%)")
            % (c["axis"], c["view"], c["length_b"], view, c["length_a"], c["difference_mm"], c["difference_percent"]) for c in checks]


def turnPlan(doc, plane, degrees):
    """Turn the plan ``degrees`` clockwise about its centre (any angle), in one undo step."""
    from airplanedesign.undo import undoStep

    from . import planScale as PS

    with undoStep(doc, translate("PlanCommand", "Turn a plan image")):
        PS.turn(plane, degrees)
    return plane


class CommandTurnPlan:
    "Turn a plan image by any angle, to straighten a crooked scan."

    def GetResources(self):
        return {
            "MenuText": QT_TRANSLATE_NOOP("airPlaneDesignPlanTurn", "Turn a plan image..."),
            "ToolTip": QT_TRANSLATE_NOOP("airPlaneDesignPlanTurn", "Turn the selected plan image (or the one you choose) clockwise by any angle, about its centre, to "
                                         "straighten a crooked scan: 0.5 degree is enough to see. One undo step; its calibration turns with it"),
        }

    def IsActive(self):
        from . import planImages as PI

        return FreeCAD.ActiveDocument is not None and bool(PI.plans(FreeCAD.ActiveDocument))

    def Activated(self):
        from PySide import QtWidgets

        from . import planImages as PI

        doc = FreeCAD.ActiveDocument
        main = FreeCADGui.getMainWindow()
        title = translate("PlanCommand", "Turn a plan image")
        plan = next((o for o in FreeCADGui.Selection.getSelection() if o.TypeId == "Image::ImagePlane" and "PlanView" in o.PropertiesList), None)
        if plan is None:
            found = PI.plans(doc, PI.planeOfSelection())
            views = [v for v in PI.VIEWS if v in found]
            if not views:
                QtWidgets.QMessageBox.information(main, title, translate("PlanCommand", "There is no plan image to turn: add one first."))
                return
            labels = [translate("PlanCommand", dict(VIEW_NAMES)[v]) for v in views]
            label, ok = QtWidgets.QInputDialog.getItem(main, title, translate("PlanCommand", "Plan to turn:"), labels, 0, False)
            if not ok:
                return
            plan = found[views[labels.index(label)]]
        degrees, ok = QtWidgets.QInputDialog.getDouble(main, title, translate("PlanCommand", "Angle (degrees, clockwise; negative = counter-clockwise):"), 1.0, -360.0, 360.0, 2)
        if ok:
            turnPlan(doc, plan, degrees)
            doc.recompute()


class CommandCalibratePlan:
    "Set the scale of a plan image from a length known in the real model."

    def GetResources(self):
        return {
            "MenuText": QT_TRANSLATE_NOOP("airPlaneDesignPlanScale", "Calibrate a plan image..."),
            "ToolTip": QT_TRANSLATE_NOOP("airPlaneDesignPlanScale", "Click two points on a plan image whose real distance you know (the span, the length of the "
                                         "fuselage), then give that distance: the plan is scaled to it. A plan calibrated on a length that another plan also shows is "
                                         "checked against it (the difference is written in the report view)"),
        }

    def IsActive(self):
        from . import planImages as PI

        return FreeCAD.ActiveDocument is not None and bool(PI.plans(FreeCAD.ActiveDocument))

    def Activated(self):
        from PySide import QtWidgets

        from . import planImages as PI
        from .planPicker import PlanPicker

        doc = FreeCAD.ActiveDocument
        main = FreeCADGui.getMainWindow()
        plane = PI.planeOfSelection()
        found = PI.plans(doc, plane)
        views = [v for v in PI.VIEWS if v in found]
        if len(views) == 1:
            view = views[0]
        else:
            labels = [translate("PlanCommand", dict(VIEW_NAMES)[v]) for v in views]
            label, ok = QtWidgets.QInputDialog.getItem(main, translate("PlanCommand", "Calibrate a plan image"), translate("PlanCommand", "Plan to calibrate:"), labels, 0, False)
            if not ok:
                return
            view = views[labels.index(label)]
        plane = found[view]
        gui_view = FreeCADGui.ActiveDocument.ActiveView
        getattr(gui_view, VIEW_COMMANDS[view])()  # look at the plan straight on
        gui_view.fitAll()
        main.statusBar().showMessage(translate("PlanCommand", "Click two points on the plan whose real distance you know (Escape cancels)"))

        from .pickGuide import PickGuide

        guide = PickGuide(main, translate("PlanCommand", "Calibrate a plan image"),
                          [translate("PlanCommand", "%s: the first end of a length you know") % plane.Label, translate("PlanCommand", "%s: the other end of that length") % plane.Label],
                          translate("PlanCommand", "Click two points whose real distance you know (the span of the wing, the length of the fuselage): you will type that distance next. The wheel zooms."),
                          cancel=lambda: _active["picker"] is not None and _active["picker"].cancel())

        def done(points):
            guide.close()
            main.statusBar().clearMessage()
            _active["picker"] = None
            length, ok = QtWidgets.QInputDialog.getDouble(main, translate("PlanCommand", "Calibrate a plan image"),
                                                          translate("PlanCommand", "Real distance between the two points (mm):"), 1000.0, 0.001, 1.0e6, 3)
            if not ok:
                return
            try:
                factor, checks = calibrate(doc, plane, points[0], points[1], length)
            except PI.PlanError as exc:
                FreeCAD.Console.PrintError("%s\n" % exc)
                QtWidgets.QMessageBox.warning(main, translate("PlanCommand", "Calibrate a plan image"), str(exc))
                return
            FreeCAD.Console.PrintMessage(translate("PlanCommand", "%s: scaled by %.4f (the plan is now %.0f mm wide)") % (plane.Label, factor, plane.XSize.Value) + "\n")
            for line in describe(checks, plane.PlanView):
                FreeCAD.Console.PrintMessage(line + "\n")

        def cancelled():
            guide.close()
            main.statusBar().clearMessage()
            _active["picker"] = None

        _active["picker"] = PlanPicker(gui_view, plane, 2, done, cancelled, onPoint=lambda i, p: guide.setCurrent(i + 1))


if FreeCAD.GuiUp:
    from airplanedesign.live import register

    register("airPlaneDesignPlanImage", CommandAddPlanImage())
    register("airPlaneDesignPlanScale", CommandCalibratePlan())
    register("airPlaneDesignPlanTurn", CommandTurnPlan())
