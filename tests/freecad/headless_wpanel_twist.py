"""Run with ``freecadcmd``. TipTwist on the new single-sketch panels.

Upstream semantics (absolute, not relative): a panel runs from the previous
panel's TipTwist (0 for the first panel) to its own TipTwist, linearly in
span fraction, about the rib's own span axis. ``Twist`` is legacy/compat
only and is not applied. Changing TipTwist goes through ``_updateRibs`` on
recompute: the same rib objects are repositioned, not recreated.
Prints ``ALL OK``.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import FreeCAD

import wpanel_helper as H
from airplanedesign.modules.airPlaneRib.airPlaneAirFoilNaca import generateNacaCoords


def twists(panel):
    return [round(H.twist_of(r), 2) for r in panel.Ribs]


# 1. single panel: 0 -> 20 linearly, same rib objects, skin rebuilt
doc, wing, panel = H.new_wing(items=5)
check_ids = [r.Name for r in panel.Ribs]
H.check("flat build", twists(panel) == [0.0] * 5, twists(panel))
panel.TipTwist = 20.0
doc.recompute()
H.check("TipTwist=20: 0..20 linearly", twists(panel) == [0.0, 5.0, 10.0, 15.0, 20.0], twists(panel))
H.check("TipTwist change repositions the same ribs (_updateRibs)",
        [r.Name for r in panel.Ribs] == check_ids, [r.Name for r in panel.Ribs])
H.check("twisted skin is valid", panel.Shape.isValid() and not panel.Shape.isNull())
H.check("leading-edge hinge unmoved (x/z stay 0)",
        all(abs(r.Placement.Base.x) < 1e-6 and abs(r.Placement.Base.z) < 1e-6 for r in panel.Ribs),
        [tuple(r.Placement.Base) for r in panel.Ribs])
H.close(doc)

# 2. two panels: absolute TipTwist, shared junction rib agrees
doc, wing, panel = H.new_wing(items=5)
panel.TipTwist = 20.0
doc.recompute()
second = H.PC.appendSegmentPanel(wing)
doc.recompute()
H.check("second panel starts at the first panel's TipTwist (20 -> 0)",
        twists(second) == [20.0, 15.0, 10.0, 5.0, 0.0], twists(second))
H.check("junction rib is shared", panel.Ribs[-1] is second.Ribs[0])
second.TipTwist = -4.0
doc.recompute()
H.check("second TipTwist=-4: 20 -> -4 linearly", twists(second) == [20.0, 14.0, 8.0, 2.0, -4.0], twists(second))
H.check("first panel unchanged by the second panel's TipTwist",
        twists(panel) == [0.0, 5.0, 10.0, 15.0, 20.0], twists(panel))
H.close(doc)

# 3. Twist is legacy only: it must not add to TipTwist
doc, wing, panel = H.new_wing(items=5)
panel.Twist = 10.0
panel.TipTwist = 20.0
doc.recompute()
H.check("Twist=10 does not offset TipTwist (legacy only)",
        twists(panel) == [0.0, 5.0, 10.0, 15.0, 20.0], twists(panel))
H.close(doc)

# 4. twist lives on Placement only: Coordinates stay the unit-chord profile
doc, wing, panel = H.new_wing(items=5)
panel.TipTwist = -10.0
doc.recompute()
ref = generateNacaCoords("2412", 40, False, True, 1, 0, 0, 0, 0, 0, 0)
ok = all(
    len(r.Coordinates) == len(ref)
    and all(abs(p.y) < 1e-12 and -1e-9 < p.x <= 1.0 + 1e-9 for p in r.Coordinates)
    and all((p - q).Length < 1e-9 for p, q in zip(r.Coordinates, ref))
    for r in panel.Ribs
)
H.check("twisted ribs keep untwisted unit-chord Coordinates", ok)
H.check("negative TipTwist is washout (tip -10)", twists(panel)[-1] == -10.0, twists(panel))
H.close(doc)

# 5. save / reopen, then change TipTwist again
doc, wing, panel = H.new_wing(items=5)
panel.TipTwist = 15.0
doc.recompute()
doc2 = H.save_reload(doc)
panel2 = next(o for o in doc2.Objects if hasattr(o, "TipTwist") and hasattr(o, "Ribs"))
H.check("reopened panel keeps its twist", twists(panel2) == [0.0, 3.75, 7.5, 11.25, 15.0], twists(panel2))
panel2.TipTwist = 20.0
doc2.recompute()
H.check("reopen -> TipTwist 15->20 rebuilds", twists(panel2) == [0.0, 5.0, 10.0, 15.0, 20.0]
        and not panel2.Shape.isNull() and not H.invalid(doc2), (twists(panel2), H.invalid(doc2)))
H.close(doc2)

H.finish()