"""A complete aircraft (roadmap 8.7.2): wing, stabiliser and fin from the aircraft wizard, a fuselage, the surfaces seated on it.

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


if __name__ in ("__main__", "complete-aircraft"):
    made = build()
    target = os.environ.get("COMPLETE_AIRCRAFT")
    if target:
        import FreeCAD

        FreeCAD.getDocument(made["document"]).saveAs(target)
    print("written" if target else "built", flush=True)
