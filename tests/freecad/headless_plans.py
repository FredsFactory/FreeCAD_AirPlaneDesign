"""Image underlays of the three views (roadmap 8.3.1), in ``freecadcmd``: the orientation of each plan, its size from the image, the group,
the refusals (PDF, a file that is not an image), the lock, the removal, and the image kept inside the saved document.

    freecadcmd tests/freecad/headless_plans.py        # prints PASS / FAIL lines and ALL OK
"""
import os
import sys
import tempfile

import FreeCAD
from PySide import QtGui

ROOT = "/Users/frederic.nivoix/Library/Application Support/FreeCAD/v26-3/Mod/AirPlaneDesign"
try:
    ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
except NameError:
    pass
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from airplanedesign.modules.airPlanePlans import planImages as PI

failures = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else " - %s" % (detail,)), flush=True)
    if not ok:
        failures.append(name)


def near(a, b, tol=1e-9):
    return (a - b).Length < tol


folder = tempfile.mkdtemp(prefix="apd_plans_")
png, jpg, pdf, text = (os.path.join(folder, n) for n in ("plan.png", "plan.jpg", "plan.pdf", "notes.png"))
image = QtGui.QImage(400, 200, QtGui.QImage.Format_RGB32)
image.fill(QtGui.QColor(230, 230, 230))
image.save(png)
image.save(jpg)
open(pdf, "wb").write(b"%PDF-1.4\n")
open(text, "w").write("this is not an image")

X, Y, Z = FreeCAD.Vector(1, 0, 0), FreeCAD.Vector(0, 1, 0), FreeCAD.Vector(0, 0, 1)
doc = FreeCAD.newDocument("plans")

# ---- orientation: the image x and y, and the normal, in the world
for view, (ex, ey, ez) in {"top": (X, Y, Z), "front": (X, Z, -Y), "side": (Y, Z, X)}.items():
    rotation = PI.rotationOf(view)
    check("%s: image x, y and normal go where the view says" % view, near(rotation.multVec(X), ex) and near(rotation.multVec(Y), ey) and near(rotation.multVec(Z), ez), (rotation.multVec(X), rotation.multVec(Y), rotation.multVec(Z)))

# ---- adding
top = PI.addPlanImage(doc, "top", png)
front = PI.addPlanImage(doc, "front", jpg, width=800.0)
doc.recompute()
check("the size follows the image (400 x 200 px: twice as wide as high)", abs(top.XSize.Value - 1000.0) < 1e-6 and abs(top.YSize.Value - 500.0) < 1e-6, (top.XSize, top.YSize))
check("a given width is used", abs(front.XSize.Value - 800.0) < 1e-6 and abs(front.YSize.Value - 400.0) < 1e-6)
check("the plans are in the group Plans", PI.plansGroup(doc, create=False) is not None and set(PI.plansGroup(doc).Group) == {top, front})
check("PlanView and SourceFile are kept", top.PlanView == "top" and front.PlanView == "front" and top.SourceFile == png)
check("plans() finds them by view", PI.plans(doc) == {"top": top, "front": front})
check("the plane of the front plan is turned", near(front.Placement.Rotation.multVec(Y), Z))

# ---- refusals
for name, path, view in (("a PDF", pdf, "top"), ("a text file named like an image", text, "top"), ("a missing file", os.path.join(folder, "nothing.png"), "top"), ("an unknown view", png, "back")):
    before = len(doc.Objects)
    try:
        PI.addPlanImage(doc, view, path)
        check("%s is refused" % name, False, "no error")
    except PI.PlanError as exc:
        check("%s is refused, with a reason, and nothing is added" % name, len(doc.Objects) == before and str(exc), exc)

# ---- lock
PI.setLocked(top, True)
check("a locked plan has a read-only placement", "ReadOnly" in top.getEditorMode("Placement"), top.getEditorMode("Placement"))
PI.setLocked(top, False)
check("... and an unlocked one is editable again", "ReadOnly" not in top.getEditorMode("Placement"))

# ---- the image is stored in the document
path = os.path.join(folder, "with_plans.FCStd")
doc.saveAs(path)
FreeCAD.closeDocument(doc.Name)
os.rename(png, png + ".moved")
os.rename(jpg, jpg + ".moved")
reopened = FreeCAD.openDocument(path)
stored = PI.plans(reopened)
check("reopened with the source files moved away: the plans and their images are there", set(stored) == {"top", "front"} and all(os.path.exists(o.ImageFile) for o in stored.values()), {k: o.ImageFile for k, o in stored.items()})
check("... with their size and view", abs(stored["top"].XSize.Value - 1000.0) < 1e-6 and stored["front"].PlanView == "front")

# ---- removal
check("removing a plan", PI.removePlanImage(reopened, "front") and set(PI.plans(reopened)) == {"top"})
check("removing a plan that is not there says so", PI.removePlanImage(reopened, "side") is False)
check("removing the last plan removes the empty group", PI.removePlanImage(reopened, "top") and PI.plansGroup(reopened, create=False) is None)
FreeCAD.closeDocument(reopened.Name)

print("PLANS DONE - %s" % ("ALL OK" if not failures else "FAILED: %s" % failures), flush=True)
