"""Scenario 3 (roadmap 8.0.5): an example document opened in the interface is EDITABLE, not only well formed.

    open a temporary copy of Tail-example -> every object that can be double clicked has its Python view (the plane, the three
    wings, the ribs) -> the task panel of the plane opens on the dimensions it holds, 1500 / 160 / 130 mm typed there reach the
    plane -> the rib editor opens on a rib of the vertical fin -> one Undo

A document saved by ``freecadcmd`` has none of those views: a double click then opens nothing (found in 8.0.4 for the wings and
in 8.0.5 for the plane). The checks on the views are made with an interface only; with ``freecadcmd`` the rest is run.

Run it like the other scenarios (``execute_python`` with ``exec`` on a DEDICATED instance, or ``freecadcmd``). The verdict is
``RESULT {json}`` and ``ALL OK`` / ``FAILED``; documents named ``APD_SCN_*`` only; the model through ``automation``."""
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


def view_name(obj):
    proxy = getattr(obj.ViewObject, "Proxy", None) if obj.ViewObject is not None else None
    return type(proxy).__name__


def run():
    v = D.Verdict("tail_example")
    try:
        D.start()
        doc = D.open_example("Tail-example.FCStd")
        plane = next(o for o in doc.Objects if type(getattr(o, "Proxy", None)).__name__ == "Plane")
        described = A.describe_plane(plane.Name, document=doc.Name)
        v.step("the example opens: a plane with three surfaces (wing, fin, stabiliser) and no invalid object",
               described["ok"] and [w["role"] for w in described["wings"]] == ["wing", "fin", "stabiliser"]
               and not A.check_wing(described["wings"][0]["name"], document=doc.Name)["invalid"], described)

        if D.gui_available():
            kinds = {}
            for o in doc.Objects:
                kinds.setdefault(type(getattr(o, "Proxy", None)).__name__, set()).add(view_name(o))
            wanted = {"Plane": "ViewProviderPlane", "Wing": "ViewProviderWing", "WingRib": "ViewProviderWingRib", "WingPanel": "ViewProviderPanel"}
            missing = {k: sorted(kinds.get(k, [])) for k, w in wanted.items() if kinds.get(k) != {w}}
            v.step("every object you can double click has its Python view (a document saved without an interface has none)", not missing, missing)

            dialog = D.open_plane_panel(doc, plane.Name)
            v.step("a double click on the plane opens its task panel", dialog is not None, "nothing opened")
            if dialog is not None:
                length, height, width = (D.find(n) for n in ("fuselageLength", "fuselageHeight", "fuselageWidth"))
                v.step("the panel shows the dimensions of the plane (0 in the example)", float(length.value()) == described["fuselage"]["length"], length.value())
                length.setValue(1500.0)
                height.setValue(160.0)
                width.setValue(130.0)
                D.close_panel(accept=True)
                after = A.describe_plane(plane.Name, document=doc.Name)
                v.step("1500 / 160 / 130 mm typed in the panel reach the plane", after["fuselage"] == {"length": 1500.0, "height": 160.0, "width": 130.0}, after["fuselage"])

        fin = next(w for w in described["wings"] if w["role"] == "fin")
        listing = A.list_panels(fin["name"], document=doc.Name)
        ribs = sorted((r for p in listing["panels"] for r in p["ribs"]), key=lambda r: r["position"][1])
        rib = ribs[2]["name"]
        before = {r["name"]: r["global_position"] for r in ribs}

        def actions(editor):
            D.choose_scope(editor, "rib")
            D.set_thickness(editor, 2.0)
            D.apply(editor)

        problem = D.edit_rib(doc.getObject(rib), actions)
        doc.recompute()
        after_ribs = {r["name"]: r for p in A.list_panels(fin["name"], document=doc.Name)["panels"] for r in p["ribs"]}
        v.step("the rib editor opens on a rib of the vertical fin and applies 2 mm to that rib only, nothing moves",
               problem is None and [n for n, r in after_ribs.items() if r["thickness"]] == [rib]
               and all(max(abs(a - b) for a, b in zip(after_ribs[n]["global_position"], before[n])) < 1e-6 for n in before), problem)
        D.undo(doc)
        v.step("one Undo restores the rib", not any(r["thickness"] for p in A.list_panels(fin["name"], document=doc.Name)["panels"] for r in p["ribs"]))
    except Exception:  # noqa: BLE001
        import traceback

        v.step("the scenario runs to its end", False, traceback.format_exc())
    finally:
        D.close_documents()
    return v


_ok = run().finish()
if "__file__" in globals():
    sys.exit(0 if _ok else 1)
