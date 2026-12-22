"""Scenario 1 (roadmap 7.10): change the thickness of a rib in the rib editor, apply, undo.

    activate the workbench -> open a temporary copy of the HawkerTempest example -> double click a rib (the rib
    editor) -> thickness 2.5 mm, "This rib" -> Apply -> the rib and the recomputed wing are right ->
    ONE undo restores the initial state

Run it two ways, the same file:
  * through the MCP bridge on a DEDICATED instance (never the working session):
        execute_python_file  <repo>/tests/freecad/scenarios/rib_thickness.py
  * ``freecadcmd`` / ``FreeCAD script.py`` (an offscreen or virtual display; with no interface the rib editor
    is shown as a plain window).

The verdict is the JSON line ``RESULT {...}`` and ``ALL OK`` / ``FAILED: [...]``. Parameters (environment, to prove
the scenario can fail): ``APD_SCN_THICKNESS`` (applied, default 2.5), ``APD_SCN_EXPECT`` (what the check expects,
default the applied value), ``APD_SCN_WIDGET`` (objectName of the thickness field, default ``thicknessSpin``).
The scenario touches only documents named ``APD_SCN_*``."""
import os
import sys

try:
    HERE = os.path.dirname(os.path.abspath(__file__))
except NameError:  # exec() from the MCP bridge: no __file__
    HERE = os.environ.get("APD_SCN_DIR", "")
if not HERE:
    import FreeCAD as _F

    HERE = os.path.join(_F.getUserAppDataDir(), "Mod", "AirPlaneDesign", "tests", "freecad", "scenarios")
if HERE not in sys.path:
    sys.path.insert(0, HERE)
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import driver as D
from airplanedesign import automation as A


def run(thickness=2.5, expect=None, widget="thicknessSpin"):
    expect = thickness if expect is None else expect
    v = D.Verdict("rib_thickness")
    doc = None
    try:
        D.start()
        doc = D.open_example("HawkerTempest.FCStd")
        wing = "Wing"
        before = A.list_panels(wing, document=doc.Name)
        v.step("the example opens with panels and ribs", before["ok"] and before["panels"] and before["panels"][0]["ribs"], before)
        initial = [(r["name"], r["thickness"]) for p in before["panels"] for r in p["ribs"]]
        # the examples predate the wing sketches: what the check reports at the start is the reference
        baseline = A.check_wing(wing, document=doc.Name)
        v.step("the wing can be checked, nothing is invalid to begin with", baseline["ok"] and not baseline["invalid"], baseline)

        rib = doc.getObject(before["panels"][0]["ribs"][1]["name"])  # an inner rib of the first panel
        start = float(rib.Thickness)
        volume = rib.Shape.Volume

        def actions(editor):
            D.choose_scope(editor, "rib")
            D.set_thickness(editor, thickness, widget)
            D.apply(editor)

        problem = D.edit_rib(rib, actions)
        v.step("the rib editor opens, the fields are found by objectName and Apply is clicked", problem is None, problem)
        doc.recompute()

        after = A.list_panels(wing, document=doc.Name)
        now = {r["name"]: r["thickness"] for p in after["panels"] for r in p["ribs"]}
        v.step("the rib has the thickness that was typed (%.2f mm)" % expect, abs(now.get(rib.Name, -1) - expect) < 1e-6, now.get(rib.Name))
        others = [n for n, t in initial if n != rib.Name]
        v.step("the other ribs are unchanged", all(abs(now[n] - dict(initial)[n]) < 1e-9 for n in others), now)
        v.step("the rib is a solid of that thickness (volume grew from a plain surface)",
               rib.Shape.isValid() and (rib.Shape.Volume > volume + 1e-6 if expect > start else True), (volume, rib.Shape.Volume))
        recomputed = A.check_wing(wing, document=doc.Name)
        v.step("the recomputed wing has no new problem and nothing is invalid",
               recomputed["ok"] and recomputed["problems"] == baseline["problems"] and not recomputed["invalid"], recomputed)

        D.undo(doc)
        undone = A.list_panels(wing, document=doc.Name)
        restored = {r["name"]: r["thickness"] for p in undone["panels"] for r in p["ribs"]}
        v.step("ONE undo restores every thickness", restored == dict(initial) or all(abs(restored[n] - t) < 1e-9 for n, t in initial), restored)
        again = A.check_wing(wing, document=doc.Name)
        v.step("and the wing is as it was (same check, nothing invalid)", again["ok"] and again["problems"] == baseline["problems"] and not again["invalid"], again)
    except Exception:  # noqa: BLE001
        import traceback

        v.step("the scenario runs to its end", False, traceback.format_exc())
    finally:
        D.close_documents()
    return v


def main():
    thickness = float(os.environ.get("APD_SCN_THICKNESS", "2.5"))
    expect = os.environ.get("APD_SCN_EXPECT")
    verdict = run(thickness, float(expect) if expect else None, os.environ.get("APD_SCN_WIDGET", "thicknessSpin"))
    return verdict.finish()


_ok = main()  # freecadcmd gives the script a module name, not "__main__": always run
if "__file__" in globals():
    sys.exit(0 if _ok else 1)
