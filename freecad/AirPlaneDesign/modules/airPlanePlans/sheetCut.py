"""Cut a sheet that holds the three views into the plans of an aircraft (roadmap 8.3.6).

A three-view drawing is usually ONE image. ``cropImage`` cuts a rectangle out of it, mirrors it if asked (a drawing seen in a mirror, a view drawn the other way round) and turns it by ANY angle (a quarter turn for a view drawn sideways, a
fraction of a degree for a crooked scan; the corners that appear are white); ``addSheetPlans`` adds the cut views as the plans of an aircraft, in one undo step,
and keeps the sheet and the cuts in the aircraft (``sheetOf``, ``cutsOf``) so the cut can be reopened and corrected (``sheetWizard``); ``suggestBoxes`` proposes
rectangles from the blocks of ink on the sheet. The proposal is only a help: views that touch or interlock (the top and the underside of a CAP 10 do) make
one block, a fragmented drawing makes many, so the user always checks and corrects the rectangles (``sheetWizard``).

The views are named as the user sees them: ``top`` (from above), ``nose`` (the nose-on view, seen from the nose, the right wing of the aircraft on the LEFT of the drawing, up is up: the plan *side* of the model) and ``profile``
(X to the right, Z up, the plan *front* of the model).
"""

__title__ = "AirPlaneDesign - cutting a three-view sheet"

import os
import tempfile

import FreeCAD

from freecad.AirPlaneDesign.i18n import translate

from . import planImages as PI

VIEW_OF = {"top": "top", "nose": "side", "profile": "front"}  # the name the user sees -> the view of the plan
MAX_ROTATION = 360.0  # degrees, clockwise: any angle between -360 and 360
SHEET_NAME = "Sheet"


def _qt():
    from PySide import QtCore, QtGui

    return QtCore, QtGui


def loadSheet(path):
    """The image of the sheet; ``PI.PlanError`` when it cannot be read (or is a PDF)."""
    PI.imageSize(path)  # the same refusals as a plan: a PDF, a file that is not an image
    _core, gui = _qt()
    return gui.QImage(path)


def checkBox(box, size):
    """``(x0, y0, x1, y1)`` as integers inside an image of ``size`` (width, height); ``PI.PlanError`` when it is empty, tiny or outside."""
    x0, y0, x1, y1 = (int(round(v)) for v in box)
    x0, x1 = sorted((x0, x1))
    y0, y1 = sorted((y0, y1))
    if x0 < 0 or y0 < 0 or x1 > size[0] or y1 > size[1]:
        raise PI.PlanError(translate("SheetCut", "the rectangle (%d, %d)-(%d, %d) is not inside the sheet (%d x %d pixels)") % (x0, y0, x1, y1, size[0], size[1]))
    if x1 - x0 < 20 or y1 - y0 < 20:
        raise PI.PlanError(translate("SheetCut", "the rectangle is too small (%d x %d pixels): draw it around the whole view") % (x1 - x0, y1 - y0))
    return x0, y0, x1, y1


def normalRotation(rotation):
    """``rotation`` as a float of degrees in [0, 360); ``PI.PlanError`` when it is not a number or is beyond a full turn."""
    try:
        value = float(rotation)
    except (TypeError, ValueError):
        raise PI.PlanError(translate("SheetCut", "the rotation must be a number of degrees"))
    if not -MAX_ROTATION <= value <= MAX_ROTATION or value != value:
        raise PI.PlanError(translate("SheetCut", "the rotation must be between -360 and 360 degrees"))
    return value % 360.0


def normalMirror(mirror):
    """``mirror`` as ``""`` (none), ``"h"`` (left to right), ``"v"`` (top to bottom) or ``"hv"`` (both); ``PI.PlanError`` for anything else. ``None`` and ``False`` are none."""
    text = mirror or ""
    if not isinstance(text, str) or set(text) - set("hv"):
        raise PI.PlanError(translate("SheetCut", "the mirror must be h (left to right), v (top to bottom) or both"))
    return "".join(c for c in "hv" if c in text)


def splitCut(cut):
    """``(box, rotation, mirror)`` of a cut given as ``(box, rotation)`` or ``(box, rotation, mirror)``."""
    return cut[0], cut[1], normalMirror(cut[2] if len(cut) > 2 else "")


def cropImage(image, box, rotation=0, mirror=""):
    """The part ``box`` of the ``QImage`` ``image``, mirrored (``mirror``: ``"h"`` left to right, ``"v"`` top to bottom, ``"hv"`` both) and THEN turned ``rotation`` degrees
    clockwise (any angle). A quarter turn is exact; another angle makes the picture bigger (it has to hold the turned rectangle) and the new corners are white."""
    angle = normalRotation(rotation)
    flips = normalMirror(mirror)
    x0, y0, x1, y1 = checkBox(box, (image.width(), image.height()))
    part = image.copy(x0, y0, x1 - x0, y1 - y0)
    if flips:
        part = part.mirrored("h" in flips, "v" in flips)
    if angle == 0.0:
        return part
    core, gui = _qt()
    transform = gui.QTransform()
    transform.rotate(angle)
    if angle in (90.0, 180.0, 270.0):
        return part.transformed(transform)
    turned = part.convertToFormat(gui.QImage.Format_ARGB32).transformed(transform, core.Qt.SmoothTransformation)
    out = gui.QImage(turned.size(), gui.QImage.Format_RGB32)
    out.fill(gui.QColor(255, 255, 255))
    painter = gui.QPainter(out)
    painter.drawImage(0, 0, turned)
    painter.end()
    return out


def sheetOf(plane):
    """The object that holds the sheet inside the aircraft ``plane`` (a hidden image, the sheet embedded in the document), or None."""
    group = PI.plansGroup(plane.Document, create=False, plane=plane)
    for obj in (group.Group if group is not None else []):
        if "PlanSheet" in obj.PropertiesList:
            return obj
    return None


def cutsOf(sheet):
    """What the sheet was cut with, ``{view: (box, rotation, mirror)}`` (empty when unknown; a cut kept by an older release has no mirror)."""
    import json

    try:
        raw = json.loads(sheet.SheetCuts)
    except (ValueError, AttributeError):
        return {}
    return {view: (tuple(cut[0]), float(cut[1]), normalMirror(cut[2] if len(cut) > 2 else "")) for view, cut in raw.items() if view in VIEW_OF}


def _keepSheet(doc, plane, sheet_path, cuts, size):
    """Keep the sheet (embedded in the document) and the cuts in the aircraft, so the cut can be reopened. Inside the caller's undo step."""
    import json

    sheet = sheetOf(plane)
    if sheet is None:
        sheet = doc.addObject("Image::ImagePlane", SHEET_NAME)
        sheet.Label = translate("SheetCut", "Three-view sheet")
        sheet.addProperty("App::PropertyBool", "PlanSheet", "Plan", "Marks the sheet the plans of this aircraft were cut from")
        sheet.PlanSheet = True
        sheet.addProperty("App::PropertyString", "SheetCuts", "Plan", "The rectangle, the rotation and the mirror each view was cut with (JSON)")
        PI.plansGroup(doc, plane=plane).addObject(sheet)
    if sheet.ImageFile != sheet_path and os.path.abspath(sheet.ImageFile or "") != os.path.abspath(sheet_path):
        sheet.ImageFile = sheet_path
    sheet.XSize, sheet.YSize = 100.0, 100.0 * size[1] / size[0]
    sheet.SheetCuts = json.dumps({view: [list(checkBox(box, size)), normalRotation(rotation), normalMirror(mirror)] for view, (box, rotation, mirror) in (
        (v, splitCut(c)) for v, c in cuts.items())})
    if FreeCAD.GuiUp:
        try:
            sheet.ViewObject.Visibility = False  # a reference, not a plan: not drawn
        except Exception:  # noqa: BLE001 - cosmetic  # nosec B110
            pass
    return sheet


def addSheetPlans(doc, plane, sheet_path, cuts, folder=None):
    """Cut the sheet and add each cut view as the plan of the aircraft ``plane`` (a plan already there for that view is replaced), as ONE undo step.
    ``cuts``: ``{view: (box, rotation)}`` or ``{view: (box, rotation, mirror)}`` with ``view`` in ``VIEW_OF`` (``top``, ``nose``, ``profile``); the rotation is any angle in
    degrees, the mirror ``""``, ``"h"``, ``"v"`` or ``"hv"`` (applied before the rotation). The sheet and the
    cuts are kept in the aircraft (``sheetOf``). Returns ``{view: plan object}``. Every cut is checked before anything is touched."""
    from freecad.AirPlaneDesign.undo import undoStep

    unknown = [v for v in cuts if v not in VIEW_OF]
    if unknown:
        raise PI.PlanError(translate("SheetCut", "unknown view %s (top, nose or profile)") % unknown[0])
    if not cuts:
        raise PI.PlanError(translate("SheetCut", "no view to cut: draw a rectangle around at least one view"))
    sheet = loadSheet(sheet_path)
    folder = folder or tempfile.mkdtemp(prefix="apd_sheet_")
    stem = os.path.splitext(os.path.basename(sheet_path))[0]
    crops = {}
    for view, cut in cuts.items():
        box, rotation, mirror = splitCut(cut)
        crop = cropImage(sheet, box, rotation, mirror)  # raises before the document is touched
        path = os.path.join(folder, "%s_%s.png" % (stem, view))
        if not crop.save(path):
            raise PI.PlanError(translate("SheetCut", "cannot write %s") % path)
        crops[view] = (path, box, rotation, mirror)
    added = {}
    with undoStep(doc, translate("SheetCut", "Cut a three-view sheet")):
        for view, (path, box, rotation, mirror) in crops.items():
            PI.removePlanImage(doc, VIEW_OF[view], plane)
            plan = PI.addPlanImage(doc, VIEW_OF[view], path, plane=plane)
            plan.SourceFile = "%s %s rotation %g%s" % (os.path.abspath(sheet_path), list(checkBox(box, (sheet.width(), sheet.height()))), normalRotation(rotation), " mirror " + mirror if mirror else "")
            added[view] = plan
        _keepSheet(doc, plane, sheet_path, cuts, (sheet.width(), sheet.height()))
    return added


def suggestBoxes(path, max_side=600, ink=225, gap=0, min_fraction=0.02):
    """Rectangles proposed from the blocks of ink of the sheet, the biggest first, as ``(x0, y0, x1, y1)`` in the pixels of the sheet. The sheet is
    reduced to ``max_side`` pixels, what is darker than ``ink`` (0-255) is ink, strokes closer than ``gap`` reduced pixels are joined (0: only strokes that touch;
    a bigger gap merges views that are close, tried on real sheets: 3 at 300 pixels made ONE block, 0 at 600 pixels found the four views of a CAP 10 sheet), and a
    block smaller than ``min_fraction`` of the sheet (a logo, a title) is dropped. A starting point only: views that really touch make one block."""
    core, gui = _qt()
    sheet = loadSheet(path)
    width, height = sheet.width(), sheet.height()
    k = max(1.0, max(width, height) / float(max_side))
    small = sheet.convertToFormat(gui.QImage.Format_Grayscale8).scaled(max(1, int(width / k)), max(1, int(height / k)), core.Qt.IgnoreAspectRatio, core.Qt.SmoothTransformation)
    w, h = small.width(), small.height()
    dark = [[gui.qGray(small.pixel(x, y)) < ink for x in range(w)] for y in range(h)]
    joined = [[False] * w for _ in range(h)]
    for y in range(h):
        row = dark[y]
        for x in range(w):
            if row[x]:
                for yy in range(max(0, y - gap), min(h, y + gap + 1)):
                    line = joined[yy]
                    for xx in range(max(0, x - gap), min(w, x + gap + 1)):
                        line[xx] = True
    seen = [[False] * w for _ in range(h)]
    boxes = []
    for y in range(h):
        for x in range(w):
            if not joined[y][x] or seen[y][x]:
                continue
            todo, x0, y0, x1, y1 = [(x, y)], x, y, x, y
            seen[y][x] = True
            while todo:
                cx, cy = todo.pop()
                x0, y0, x1, y1 = min(x0, cx), min(y0, cy), max(x1, cx), max(y1, cy)
                for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                    if 0 <= nx < w and 0 <= ny < h and joined[ny][nx] and not seen[ny][nx]:
                        seen[ny][nx] = True
                        todo.append((nx, ny))
            if (x1 - x0 + 1) * (y1 - y0 + 1) >= min_fraction * w * h:
                boxes.append((int(x0 * k), int(y0 * k), min(width, int((x1 + 1) * k)), min(height, int((y1 + 1) * k))))
    return sorted(boxes, key=lambda b: -(b[2] - b[0]) * (b[3] - b[1]))
