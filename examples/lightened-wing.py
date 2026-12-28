#!/usr/bin/env freecadcmd
"""Lightened wing example (roadmap 8.4b.7): a half wing with two spars flush with its surfaces, the wing key, lightening holes in
the ribs and in the web of a comb, and an aileron. Made through ``airplanedesign.automation`` only.

Run it IN THE FREECAD INTERFACE (``exec(open("examples/lightened-wing.py").read())`` in the Python console, from the workbench
folder): a document saved by ``freecadcmd`` has no view providers. It writes ``examples/LightenedWing.FCStd``, or the path given
in the ``LIGHTENED_WING`` environment variable."""
import os
import sys

import FreeCAD

HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.path.join(os.getcwd(), "examples")
if not os.path.isfile(os.path.join(HERE, "lightened-wing.py")):
    import airplanedesign.paths as _paths  # exec() from a console: the folder of the workbench

    HERE = os.path.join(_paths.ROOT_DIR, "examples")
ROOT = os.path.dirname(HERE)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from airplanedesign import automation as A


def done(answer):
    if not answer["ok"] or answer.get("invalid"):
        raise RuntimeError(answer)
    return answer


def build(name="LightenedWing"):
    doc = FreeCAD.newDocument(name)
    rows = [{"span": 600, "root_chord": 220, "tip_chord": 160, "ribs": 6}]
    wing = done(A.create_wing({"rows": rows, "profile": "NACA 2412"}, document=doc.Name))["wing"]
    for z_mode in ("top", "bottom"):
        done(A.add_spar(wing, {"start_chord": 30, "end_chord": 30, "z_mode": z_mode}, document=doc.Name))
    done(A.add_key(wing, {"chord_position": 30, "length": 200, "sleeve_length": 100}, document=doc.Name))
    comb = done(A.add_comb(wing, {"chord": 55, "orientation": "chord"}, document=doc.Name))["element"]
    done(A.set_structure(wing, comb, {"HoleShape": "profile", "MinMaterial": 3.0}, document=doc.Name))
    for chord_from, chord_to in ((6, 27), (34, 52), (59, 73)):  # one hole on each side of the spars and behind the comb
        done(A.add_lightening(wing, {"chord_from": chord_from, "chord_to": chord_to, "count": 1, "min_material": 3}, document=doc.Name))
    done(A.add_control_surface(wing, "aileron", {"y_start": 330, "y_end": 570, "start_chord": 75}, document=doc.Name))
    return doc, wing


if __name__ == "__main__" or FreeCAD.GuiUp or os.environ.get("LIGHTENED_WING"):
    if not FreeCAD.GuiUp:
        print("WARNING: no interface, the views of the objects will not be saved: run it in FreeCAD")
    document, _wing = build()
    target = os.environ.get("LIGHTENED_WING") or os.path.join(HERE, "LightenedWing.FCStd")
    document.saveAs(target)
    print("written", target)
