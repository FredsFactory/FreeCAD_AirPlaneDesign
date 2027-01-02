"""analyze_profile on a real document (roadmap 8.5.3). The real engine is used when it is installed
(``AIRPLANEDESIGN_FLEXFOIL_DIR``), else only the refusal is checked."""
import json
import os

import FreeCAD

from airplanedesign import automation as A
from airplanedesign.analysis import analyzer

failures = []


def check(name, ok, detail=""):
    print("%s %s %s" % ("PASS" if ok else "FAIL", name, "" if ok else detail))
    if not ok:
        failures.append(name)


ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
doc = FreeCAD.openDocument(os.path.join(ROOT, "examples", "Ribs-example.FCStd"))
doc.recompute()
rib = next(o for o in doc.Objects if type(getattr(o, "Proxy", None)).__name__ == "WingRib")
before = [(o.Name, o.State) for o in doc.Objects]
undos = doc.UndoCount
answer = A.analyze_profile(rib.Name, 500000, 0.0, 4.0, 2.0, document=doc.Name)
json.dumps(answer, allow_nan=False)
if os.path.isdir(os.path.join(analyzer.engine_dir(), "flexfoil")):
    check("the polar of a rib is computed", answer["ok"] and len(answer["points"]) + len(answer["failed"]) == 3, answer)
    check("the lift grows with alpha", answer["ok"] and [p["cl"] for p in answer["points"]] == sorted(p["cl"] for p in answer["points"]), answer)
    naca = A.analyze_profile("NACA 2412", 1e6, 5.0, 5.0)
    check("NACA 2412 at 5 degrees has a plausible lift and drag",
          naca["ok"] and 0.75 < naca["points"][0]["cl"] < 0.9 and 0.005 < naca["points"][0]["cd"] < 0.012, naca)
else:
    print("INFO FlexFoil is not installed: only the refusal is checked")
    check("without the engine the request is refused", not answer["ok"] and "FlexFoil" in answer["error"], answer)
check("the analysis changes nothing in the document", [(o.Name, o.State) for o in doc.Objects] == before and doc.UndoCount == undos)
check("an unknown rib is refused", not A.analyze_profile("NoSuchRib", 5e5, document=doc.Name)["ok"])
FreeCAD.closeDocument(doc.Name)
print("PASS" if not failures else "FAIL %d check(s)" % len(failures))
