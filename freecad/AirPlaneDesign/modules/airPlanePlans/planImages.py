"""Image underlays of the three views of a model (roadmap 8.3.1): the plans a wing, a stabiliser and a fin are drawn from.

One ``Image::ImagePlane`` per view in a group ``Plans``: **top** (the plane XY, X to the right, Y up: the view from above), **front** (XZ, X to
the right, Z up) and **side** (YZ, the view from the FRONT of the aircraft, from the nose: Y goes to the LEFT of the drawing, Z up, so the right wing of the aircraft, the +Y
side, is on the left of the drawing as on any front view). FreeCAD **embeds** the image in the ``.FCStd`` (checked: the document
opens with the original file moved away). A PDF is accepted by the property but cannot be drawn: it is refused here, convert it to PNG or JPG.

A plan starts 1000 mm wide, centred on the origin, until the scale is calibrated (roadmap 8.3.2). ``PlanView`` and ``SourceFile`` are kept on
the object; a locked plan cannot be moved or picked by mistake (``setLocked``). Everything here works without an interface, except the
transparency and the lock of the selection, which belong to the view object.
"""

__title__ = "AirPlaneDesign - plan images"

import os

import FreeCAD

from freecad.AirPlaneDesign.i18n import QT_TRANSLATE_NOOP, translate

VIEWS = ("top", "front", "side")
GROUP = "Plans"
DEFAULT_WIDTH = 1000.0  # mm, until the plan is calibrated
DEFAULT_TRANSPARENCY = 60
FORMATS = (".png", ".jpg", ".jpeg", ".bmp")

LABELS = {"top": QT_TRANSLATE_NOOP("PlanImages", "Top plan"), "front": QT_TRANSLATE_NOOP("PlanImages", "Front plan"), "side": QT_TRANSLATE_NOOP("PlanImages", "Side plan")}


class PlanError(Exception):
    """A plan cannot be added (the message says why and what to do); nothing was changed."""


def rotationOf(view):
    """How the image plane (lying in XY, x right, y up) is turned to face ``view``."""
    if view == "top":
        return FreeCAD.Rotation()
    if view == "front":
        return FreeCAD.Rotation(FreeCAD.Vector(1, 0, 0), 90)  # image y -> +Z
    if view == "side":
        # seen from the nose (a camera at -X looking along +X, FreeCAD's *Left* view): the screen goes to -Y on the right and +Z up, the plane faces -X
        return FreeCAD.Rotation(FreeCAD.Matrix(0, 0, -1, 0, -1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 1))  # image x -> -Y, image y -> +Z, normal -> -X
    raise PlanError(translate("PlanImages", "the view must be one of: %s") % ", ".join(VIEWS))


def imageSize(path):
    """``(width, height)`` in pixels of an image file; ``PlanError`` when it cannot be read (or is a PDF)."""
    extension = os.path.splitext(path)[1].lower()
    if extension == ".pdf":
        raise PlanError(translate("PlanImages", "a PDF cannot be drawn: convert it to PNG or JPG first (%s)") % os.path.basename(path))
    if not os.path.isfile(path):
        raise PlanError(translate("PlanImages", "%s is not a file") % path)
    from PySide import QtGui

    image = QtGui.QImage(path)
    if image.isNull():
        raise PlanError(translate("PlanImages", "%s is not an image that can be read (PNG, JPG)") % os.path.basename(path))
    return image.width(), image.height()


def isPlane(obj):
    """True for the aircraft object (the group that holds the wings: it has the ``Wings`` property)."""
    return obj is not None and "Wings" in getattr(obj, "PropertiesList", ()) and hasattr(obj, "Group")


def planeOf(obj):
    """The aircraft ``obj`` belongs to: itself, the plane a wing, a panel, a rib or a plan hangs from, or None."""
    seen, todo = set(), [obj]
    while todo:
        current = todo.pop()
        if current is None or current.Name in seen:
            continue
        seen.add(current.Name)
        if isPlane(current):
            return current
        todo += list(getattr(current, "InList", []))
    return None


def planeOfSelection(selection=None):
    """The aircraft of the selection (the first selected object that belongs to one), or None."""
    if selection is None:
        import FreeCADGui

        selection = [s.Object for s in FreeCADGui.Selection.getSelectionEx()]
    for obj in selection:
        plane = planeOf(obj)
        if plane is not None:
            return plane
    return None


def plansGroup(doc, create=True, plane=None):
    """The group ``Plans``: the one inside the aircraft ``plane`` (so the plans are in its tree), or, without a plane, the one of the document.
    Made when ``create``."""
    if plane is not None:
        for obj in plane.Group:
            if obj.TypeId == "App::DocumentObjectGroup" and "PlansGroup" in obj.PropertiesList:
                return obj
        if not create:
            return None
        group = doc.addObject("App::DocumentObjectGroup", GROUP)
        group.Label = GROUP
        group.addProperty("App::PropertyBool", "PlansGroup", "Plan", "Marks the group of the plan images of an aircraft")
        group.PlansGroup = True
        plane.Group = list(plane.Group) + [group]
        return group
    group = doc.getObject(GROUP)
    if group is None and create:
        group = doc.addObject("App::DocumentObjectGroup", GROUP)
        group.Label = GROUP
    return group


def plans(doc, plane=None):
    """The plan images of ``doc`` (of the aircraft ``plane`` when given), as ``{view: object}`` (the last one added when a view has several)."""
    found = {}
    wanted = None
    if plane is not None:
        group = plansGroup(doc, create=False, plane=plane)
        wanted = {o.Name for o in group.Group} if group is not None else set()
    for obj in doc.Objects:
        if obj.TypeId == "Image::ImagePlane" and "PlanView" in obj.PropertiesList and (wanted is None or obj.Name in wanted):
            found[obj.PlanView] = obj
    return found


def addPlanImage(doc, view, path, width=DEFAULT_WIDTH, label=None, transparency=DEFAULT_TRANSPARENCY, plane=None):
    """Add the image ``path`` as the plan of ``view`` and return the ``Image::ImagePlane``; with ``plane`` (an aircraft) it goes in the group Plans of
    that aircraft, in its tree. The caller opens the undo step."""
    rotation = rotationOf(view)
    pixels = imageSize(path)
    if width <= 0:
        raise PlanError(translate("PlanImages", "the width must be positive"))
    owner, plane = plane, doc.addObject("Image::ImagePlane", "Plan" + view.capitalize())
    plane.ImageFile = path
    plane.XSize = float(width)
    plane.YSize = float(width) * pixels[1] / pixels[0]
    plane.Placement = FreeCAD.Placement(FreeCAD.Vector(), rotation)
    plane.Label = label or translate("PlanImages", LABELS[view])
    plane.addProperty("App::PropertyString", "PlanView", "Plan", "The view this image is the plan of: top, front or side")
    plane.PlanView = view
    plane.addProperty("App::PropertyInteger", "PixelWidth", "Plan", "Width of the image in pixels (the scale is calibrated from it)")
    plane.PixelWidth = pixels[0]
    plane.addProperty("App::PropertyInteger", "PixelHeight", "Plan", "Height of the image in pixels")
    plane.PixelHeight = pixels[1]
    plane.addProperty("App::PropertyFloat", "PlanScale", "Plan", "How much the plan was scaled since it was added (1 = as added; see planScale.calibrate)")
    plane.PlanScale = 1.0
    plane.addProperty("App::PropertyBool", "Calibrated", "Plan", "True once the scale was set from a length known in the real model")
    plane.Calibrated = False
    plane.setEditorMode("PixelWidth", 1)
    plane.setEditorMode("PixelHeight", 1)
    plane.addProperty("App::PropertyString", "SourceFile", "Plan", "Where the image came from (the image itself is stored in the document)")
    plane.SourceFile = os.path.abspath(path)
    plane.setEditorMode("PlanView", 1)
    plansGroup(doc, plane=owner).addObject(plane)
    if FreeCAD.GuiUp:
        try:
            plane.ViewObject.Transparency = int(transparency)
        except Exception:  # noqa: BLE001 - a cosmetic setting  # nosec B110
            pass
    return plane


def setLocked(plane, locked=True):
    """A locked plan cannot be moved or picked: its placement is read-only and it is not selectable in the 3D view."""
    plane.setEditorMode("Placement", 1 if locked else 0)
    if FreeCAD.GuiUp:
        try:
            plane.ViewObject.Selectable = not locked
        except Exception:  # noqa: BLE001  # nosec B110
            pass
    return plane


def removePlanImage(doc, view, plane=None):
    """Remove the plan of ``view`` (of the aircraft ``plane`` when given), and the group when it is left empty. Returns True when there was one."""
    image = plans(doc, plane).get(view)
    if image is None:
        return False
    doc.removeObject(image.Name)
    group = plansGroup(doc, create=False, plane=plane)
    if group is not None and not group.Group:
        doc.removeObject(group.Name)
    return True
