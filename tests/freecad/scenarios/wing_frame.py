"""Scenario 2 (roadmap 8.0.1c): a wing in a frame of its own, moved, then edited, with a long Undo / Redo.

    activate the workbench -> open a temporary copy of HawkerTempest -> select the wing and run *Put the wing in its own
    frame* -> nothing moves -> move and rotate the frame (as the property editor does) -> the ribs follow (global = frame x
    local) -> double click a rib, 2.5 mm on that rib only, Apply -> Undo three times (thickness, move, frame) -> Redo
    three times -> every step is checked on the ribs

Run it like ``rib_thickness.py``: through the MCP bridge on a DEDICATED instance (``execute_python`` with ``exec``), or
``freecadcmd`` (a console session frames the wing with the facade). The verdict is ``RESULT {json}`` and ``ALL OK`` /
``FAILED``; the scenario touches only documents named ``APD_SCN_*`` and talks to the model through ``automation``."""
import math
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

POSITION, ANGLE = (0.0, 300.0, 40.0), 15.0  # the frame is moved there, turned about Z


def ribs_of(doc, wing):
    listing = A.list_panels(wing, document=doc.Name)
    return listing, {r["name"]: r for p in listing["panels"] for r in p["ribs"]}


def expected_global(local):
    c, s = math.cos(math.radians(ANGLE)), math.sin(math.radians(ANGLE))
    x, y, z = local
    return [c * x - s * y + POSITION[0], s * x + c * y + POSITION[1], z + POSITION[2]]


def close(a, b, tol=2e-3):
    return all(abs(u - v) <= tol for u, v in zip(a, b))


def run():
    v = D.Verdict("wing_frame")
    try:
        D.start()
        doc = D.open_example("HawkerTempest.FCStd")
        wing = "Wing"
        listing, start = ribs_of(doc, wing)
        v.step("the example opens: the wing is in the global frame", listing["ok"] and listing["frame"] is None and start, listing)
        rib = listing["panels"][0]["ribs"][1]["name"]

        D.frame_wing(doc, wing)
        listing, framed = ribs_of(doc, wing)
        v.step("the menu command puts the wing in a frame", listing["frame"] is not None, listing.get("frame"))
        frame_name = listing["frame"]
        v.step("nothing moved: every rib has the same local and global position as before",
               all(close(framed[n]["position"], r["position"]) and close(framed[n]["global_position"], r["global_position"]) for n, r in start.items()), "")

        D.move_frame(doc, frame_name, POSITION, (0, 0, 1), ANGLE)
        listing, moved = ribs_of(doc, wing)
        v.step("moved and rotated: every rib is at frame x local (the whole wing followed)",
               all(close(moved[n]["global_position"], expected_global(moved[n]["position"])) for n in moved), "")
        v.step("and the local positions did not change", all(close(moved[n]["position"], r["position"]) for n, r in start.items()), "")

        def actions(editor):
            D.choose_scope(editor, "rib")
            D.set_thickness(editor, 2.5)
            D.apply(editor)

        problem = D.edit_rib(doc.getObject(rib), actions)
        doc.recompute()
        _l, edited = ribs_of(doc, wing)
        v.step("the rib editor opens on a rib of the moved wing and applies 2.5 mm to that rib only",
               problem is None and abs(edited[rib]["thickness"] - 2.5) < 1e-6 and not [n for n, r in edited.items() if n != rib and r["thickness"]], problem)
        v.step("the ribs did not move", all(close(edited[n]["global_position"], moved[n]["global_position"]) for n in moved), "")
        check = A.check_wing(wing, document=doc.Name)
        v.step("nothing is invalid", not check["invalid"], check)

        for _ in range(3):  # thickness, move, frame
            D.undo(doc)
        listing, back = ribs_of(doc, wing)
        v.step("three Undo: the wing is in the global frame again, as at the start",
               listing["frame"] is None and all(close(back[n]["global_position"], r["global_position"]) and abs(back[n]["thickness"] - r["thickness"]) < 1e-9 for n, r in start.items()),
               listing.get("frame"))
        for _ in range(3):
            D.redo(doc)
        listing, again = ribs_of(doc, wing)
        v.step("three Redo: the frame, its placement and the thickness are back",
               listing["frame"] is not None and abs(again[rib]["thickness"] - 2.5) < 1e-6
               and all(close(again[n]["global_position"], moved[n]["global_position"]) for n in moved), listing.get("frame"))
        final = A.check_wing(wing, document=doc.Name)
        v.step("and nothing is invalid", not final["invalid"], final)
    except Exception:  # noqa: BLE001
        import traceback

        v.step("the scenario runs to its end", False, traceback.format_exc())
    finally:
        D.close_documents()
    return v


_ok = run().finish()
if "__file__" in globals():
    sys.exit(0 if _ok else 1)
