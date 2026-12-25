"""Cut a sheet that holds the three views into the plans of an aircraft (roadmap 8.3.6).

A three-view drawing is usually ONE image. ``cropImage`` cuts a rectangle out of it and turns it in steps of 90 degrees (the top view is often drawn
sideways: the plans want the nose to the left); ``addSheetPlans`` adds the cut views as the plans of an aircraft, in one undo step; ``suggestBoxes`` proposes
rectangles from the blocks of ink on the sheet. The proposal is only a help: views that touch or interlock (the top and the underside of a CAP 10 do) make
one block, a fragmented drawing makes many, so the user always checks and corrects the rectangles (``sheetWizard``).

The views are named as the user sees them: ``top`` (from above), ``nose`` (the nose-on view: Y to the right, Z up, the plan *side* of the model) and ``profile``
(X to the right, Z up, the plan *front* of the model).
"""

__title__ = "AirPlaneDesign - cutting a three-view sheet"

import os
import tempfile

from airplanedesign.i18n import translate

from . import planImages as PI

VIEW_OF = {"top": "top", "nose": "side", "profile": "front"}  # the name the user sees -> the view of the plan
ROTATIONS = (0, 90, 180, 270)  # degrees, clockwise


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


def cropImage(image, box, rotation=0):
    """The part ``box`` of the ``QImage`` ``image``, turned ``rotation`` degrees clockwise (0, 90, 180, 270)."""
    if rotation not in ROTATIONS:
        raise PI.PlanError(translate("SheetCut", "the rotation must be 0, 90, 180 or 270 degrees"))
    x0, y0, x1, y1 = checkBox(box, (image.width(), image.height()))
    part = image.copy(x0, y0, x1 - x0, y1 - y0)
    if rotation:
        _core, gui = _qt()
        transform = gui.QTransform()
        transform.rotate(rotation)
        part = part.transformed(transform)
    return part


def addSheetPlans(doc, plane, sheet_path, cuts, folder=None):
    """Cut the sheet and add each cut view as the plan of the aircraft ``plane`` (a plan already there for that view is replaced), as ONE undo step.
    ``cuts``: ``{view: (box, rotation)}`` with ``view`` in ``VIEW_OF`` (``top``, ``nose``, ``profile``). Returns ``{view: plan object}``. Every cut is checked
    before anything is touched."""
    from airplanedesign.undo import undoStep

    unknown = [v for v in cuts if v not in VIEW_OF]
    if unknown:
        raise PI.PlanError(translate("SheetCut", "unknown view %s (top, nose or profile)") % unknown[0])
    if not cuts:
        raise PI.PlanError(translate("SheetCut", "no view to cut: draw a rectangle around at least one view"))
    sheet = loadSheet(sheet_path)
    folder = folder or tempfile.mkdtemp(prefix="apd_sheet_")
    stem = os.path.splitext(os.path.basename(sheet_path))[0]
    crops = {}
    for view, (box, rotation) in cuts.items():
        crop = cropImage(sheet, box, rotation)  # raises before the document is touched
        path = os.path.join(folder, "%s_%s.png" % (stem, view))
        if not crop.save(path):
            raise PI.PlanError(translate("SheetCut", "cannot write %s") % path)
        crops[view] = (path, box, rotation)
    added = {}
    with undoStep(doc, translate("SheetCut", "Cut a three-view sheet")):
        for view, (path, box, rotation) in crops.items():
            PI.removePlanImage(doc, VIEW_OF[view], plane)
            plan = PI.addPlanImage(doc, VIEW_OF[view], path, plane=plane)
            plan.SourceFile = "%s %s rotation %d" % (os.path.abspath(sheet_path), list(checkBox(box, (sheet.width(), sheet.height()))), rotation)
            added[view] = plan
    return added


def suggestBoxes(path, max_side=300, ink=225, gap=3, min_fraction=0.008):
    """Rectangles proposed from the blocks of ink of the sheet, the biggest first, as ``(x0, y0, x1, y1)`` in the pixels of the sheet. The sheet is
    reduced to ``max_side`` pixels, what is darker than ``ink`` (0-255) is ink, strokes closer than ``gap`` reduced pixels are joined, and a block smaller than
    ``min_fraction`` of the sheet (a logo, a title) is dropped. A starting point only: touching views make one block."""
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
