"""Run with ``freecadcmd``. Behaviour gates for WingPanel restore, root
profile propagation and degenerate skins, on the new single-sketch layout.

* save -> reopen -> touch -> recompute keeps ribs and skin (no proxy hooks
  are asserted: upstream proxies are stateless, ``onDocumentRestored``
  migrates missing properties);
* a document saved without ``MinTipChord`` / ``IntermediateRibs`` gets them
  back on load;
* ``createRib`` takes the generated NACA code from ``NacaProfil`` (a root
  with an empty ``RibProfil`` still builds generated ribs), keeps the .dat
  branch, and creates nothing when both fields are empty;
* ``wingpshape`` / ``makeSurfaceSolid`` skip degenerate sections and refuse
  a loft with fewer than two valid ones.
Prints ``ALL OK``.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import FreeCAD
import Part

import wpanel_helper as H
from airplanedesign.modules.airPlaneWing.panelGeometry import makeSurfaceSolid

DAT = os.path.join(H.ROOT, "wingribprofil", "naca", "naca2412.dat")

# 1. save -> reopen -> TipTwist -> recompute
doc, wing, panel = H.new_wing(items=5)
ribs0 = len(panel.Ribs)
doc2 = H.save_reload(doc)
panel2 = next(o for o in doc2.Objects if hasattr(o, "TipTwist") and hasattr(o, "Ribs"))
H.check("reopened panel has its ribs and skin", len(panel2.Ribs) == ribs0 and not panel2.Shape.isNull(),
        (len(panel2.Ribs), ribs0))
panel2.TipTwist = 3.0
doc2.recompute()
H.check("reopen + TipTwist keeps ribs and skin",
        len(panel2.Ribs) >= 2 and not panel2.Shape.isNull() and not H.invalid(doc2),
        (len(panel2.Ribs), H.invalid(doc2)))
H.check("reopened TipTwist applies", [round(H.twist_of(r), 2) for r in panel2.Ribs][-1] == 3.0,
        [round(H.twist_of(r), 2) for r in panel2.Ribs])
H.close(doc2)

# 2. properties added after the first release come back on load
for prop in ("MinTipChord", "IntermediateRibs"):
    doc, wing, panel = H.new_wing(items=4)
    panel.removeProperty(prop)
    doc2 = H.save_reload(doc)
    restored = next(o for o in doc2.Objects if hasattr(o, "TipTwist") and hasattr(o, "Ribs"))
    H.check("saved without %s: property is back, document recomputes" % prop,
            prop in restored.PropertiesList and not H.invalid(doc2),
            (prop in restored.PropertiesList, H.invalid(doc2)))
    H.close(doc2)

# 3. generated root with an empty RibProfil: children still get NACA 2412
doc = FreeCAD.newDocument("wp%d" % len(FreeCAD.listDocuments()))
wing = doc.addObject("Part::FeaturePython", "Wing")
H.WO.Wing(wing, [])
H.WC.createWingSkeleton(doc, wing, profile="2412")
wing.RootRib.RibProfil = ""
doc.recompute()
panel = H.PC.buildSegmentPanel(wing, 0, items=4)
doc.recompute()
H.check("generated root with empty RibProfil: children are NACA 2412",
        all(r.NacaProfil == "2412" for r in panel.Ribs) and len(panel.Ribs) == 4,
        [(r.Name, r.NacaProfil, r.RibProfil) for r in panel.Ribs])
H.check("generated root with empty RibProfil: valid ribs and skin",
        all(not r.Shape.isNull() for r in panel.Ribs) and not panel.Shape.isNull() and not H.invalid(doc),
        H.invalid(doc))
H.close(doc)

# 4. .dat root: children keep the .dat branch
doc, wing, panel = H.new_wing(profile=DAT, items=4)
H.check(".dat root: children use the .dat file, no NACA code",
        all(r.NacaProfil == "" and r.RibProfil.endswith("naca2412.dat") for r in panel.Ribs),
        [(r.Name, r.NacaProfil, r.RibProfil) for r in panel.Ribs])
H.check(".dat root: valid ribs and skin",
        all(not r.Shape.isNull() for r in panel.Ribs) and not panel.Shape.isNull() and not H.invalid(doc),
        H.invalid(doc))
H.close(doc)

# 5. both profile fields empty: createRib creates nothing
doc, wing, panel = H.new_wing(items=4)
before = len(doc.Objects)
wing.RootRib.NacaProfil = ""
wing.RootRib.RibProfil = ""
rib = panel.Proxy.createRib(panel, 100.0, FreeCAD.Vector(0, 250, 0), FreeCAD.Vector(0, 1, 0),
                            FreeCAD.Vector(1, 0, 0), 0.0)
H.check("empty NacaProfil and RibProfil: createRib returns None, no orphan",
        rib is None and len(doc.Objects) == before, (rib, len(doc.Objects), before))
H.close(doc)

# 6. degenerate skin: a tiny section is skipped, the skin still builds
doc, wing, panel = H.new_wing(items=4)
panel.Ribs[1].Shape = Part.makeLine(FreeCAD.Vector(0, 0, 0), FreeCAD.Vector(0.0001, 0, 0))
raised = None
try:
    panel.Proxy.wingpshape(panel)
except Exception as exc:
    raised = exc
H.check("wingpshape with a degenerate rib does not raise and lofts a face",
        raised is None and not panel.Shape.isNull() and panel.Shape.isValid()
        and len(panel.Shape.Faces) >= 1,
        (raised, panel.Shape.ShapeType, len(panel.Shape.Faces)))
H.close(doc)

# 7. fewer than two valid sections: the previous shape is kept
doc, wing, panel = H.new_wing(items=4)
area = panel.Shape.Area
for rib in panel.Ribs[1:]:
    rib.Shape = Part.makeLine(FreeCAD.Vector(0, 0, 0), FreeCAD.Vector(0.0001, 0, 0))
panel.Proxy.wingpshape(panel)
H.check("wingpshape with <2 valid ribs keeps the previous shape", panel.Shape.Area == area, (panel.Shape.Area, area))
H.close(doc)

# 8. makeSurfaceSolid directly: duplicates / null / tiny sections are dropped
doc, wing, panel = H.new_wing(items=4)
sections = [r.Shape for r in panel.Ribs]
raised = None
out = only_one = None
try:
    out = makeSurfaceSolid([sections[0], sections[0], Part.Shape(), sections[1]], False)
    only_one = makeSurfaceSolid([sections[0], sections[0], Part.Shape()], False)
except Exception as exc:
    raised = exc
H.check("makeSurfaceSolid drops a duplicate and a null section and lofts a face",
        raised is None and out is not None and not out.isNull() and out.isValid()
        and len(out.Faces) >= 1,
        (raised, None if out is None else (out.ShapeType, len(out.Faces))))
H.check("makeSurfaceSolid with <2 valid sections does not loft",
        raised is None and only_one is not None and only_one.ShapeType == "Compound"
        and len(only_one.Faces) == 1 and not only_one.Solids,
        (raised, None if only_one is None else (only_one.ShapeType, len(only_one.Faces))))
H.close(doc)

# 9. unsharing a panel whose shared tip rib has no profile keeps sharing
doc, wing, panel = H.new_wing(items=4)
second = H.PC.appendSegmentPanel(wing)
doc.recompute()
tip = panel.Ribs[-1]
tip.NacaProfil = ""
tip.RibProfil = ""
second.RootRibShared = False
H.check("empty-profile shared tip: unshare is refused, sharing state stays consistent",
        second.RootRibShared is True and second.Base is tip and second.OwnRootRib is None,
        (second.RootRibShared, second.Base, second.OwnRootRib))
H.close(doc)

H.finish()