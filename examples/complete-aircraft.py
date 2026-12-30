"""A complete aircraft (roadmap 8.7): wing, stabiliser and fin from the aircraft wizard, a fuselage, the surfaces seated on it, then the
traditional build of the fuselage: formers and stringers, the motor drilling, reinforcements, a hatch and a canopy.

Run it from the FreeCAD macro editor, or ``freecadcmd examples/complete-aircraft.py``; ``COMPLETE_AIRCRAFT=/path/x.FCStd`` saves the document."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from airplanedesign import automation as A


def build():
    """Build it in a new document; returns ``{"ok", "document", "plane", "fuselage"}``."""
    plane = A.build_aircraft({"new_document": True, "name": "Complete aircraft", "span": 1200.0, "moving": {"wing": "aileron", "stabiliser": "elevator", "fin": "rudder"}},
                             document="CompleteAircraft")
    assert plane["ok"], plane
    document = plane["document"]
    body = A.create_fuselage(plane["plane"], document=document)
    assert body["ok"], body
    seated = A.assemble_aircraft(plane["plane"], "mid", tail=True, document=document)
    assert seated["ok"] and not seated["invalid"], seated
    return {"ok": True, "document": document, "plane": plane["plane"], "fuselage": body["fuselage"]}


def detail(made):
    """The traditional build of the fuselage of ``build``: each call is one undo step."""
    document, fuselage = made["document"], made["fuselage"]

    def done(answer):
        assert answer["ok"] and not answer["invalid"], answer
        return answer

    structure = done(A.create_fuselage_structure(fuselage, document=document))
    formers = structure["formers"]
    motor = next(f for f in formers if f["motor"])
    done(A.set_fuselage_former(motor["name"], {"motor_holes": True, "holes_width": 19, "holes_height": 25, "centre_hole": 8}, document=document))
    done(A.reinforce_fuselage_formers(fuselage, "doubler", document=document))
    done(A.set_fuselage_building_tabs(fuselage, True, document=document))
    done(A.set_fuselage_hatch(fuselage, formers[2]["x"] - 1.0, formers[-1]["x"] - 30.0, depth=25.0, document=document))
    shape = A.describe_fuselage(fuselage, document)["stations"]
    length = shape[-1]["x"]

    def top(x):
        a, b = next((a, b) for a, b in zip(shape, shape[1:]) if x <= b["x"])
        return a["z"] + a["height"] / 2 + (b["z"] + b["height"] / 2 - a["z"] - a["height"] / 2) * (x - a["x"]) / (b["x"] - a["x"])

    line = [[length * share, top(length * share) + above] for share, above in ((0.22, 2), (0.28, 30), (0.36, 38), (0.46, 3))]
    return done(A.set_fuselage_canopy(fuselage, line, 70.0, document=document))


if __name__ in ("__main__", "complete-aircraft"):
    made = build()
    detail(made)
    target = os.environ.get("COMPLETE_AIRCRAFT")
    if target:
        import FreeCAD

        FreeCAD.getDocument(made["document"]).saveAs(target)
    print("written" if target else "built", flush=True)
