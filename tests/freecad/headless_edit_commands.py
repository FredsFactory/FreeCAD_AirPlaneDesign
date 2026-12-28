"""Run with ``freecadcmd`` (separate process). Roadmap step 8.1.1: the selection rule of the editing commands, on REAL objects.

``tests/test_selection.py`` states the rule on fakes; here the same sentences are checked on a wing built by the facade, in the
global frame and in a frame of its own (a rib then also has the ``App::Part`` in its ``InList``), with a spar:

* a wing, each panel, each rib (root rib and junction ribs included), the spar definition and its body all give the wing;
* the rib command takes only a rib; a sketch of the wing or the frame is not a wing part;
* nothing selected takes the wing when the document has exactly one, and refuses with two;
* the toolbars and the menu list only commands that exist in the code (a typo would silently hide an icon).

Prints ``ALL OK``."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

import FreeCAD
import FreeCADGui

if not hasattr(FreeCADGui, "addLanguagePath"):
    FreeCADGui.addLanguagePath = lambda *a, **k: None

import airplanedesign.live as live
import airplanedesign.modules.airPlaneStructure.structure as ST
from airplanedesign import automation as A
from airplanedesign import selection as SEL

failures = []


def check(name, ok, detail: object = ""):
    print(("PASS " if ok else "FAIL ") + name + (" — %s" % (detail,) if detail and not ok else ""), flush=True)
    if not ok:
        failures.append(name)


ROWS = [
    {"span": 400, "root_chord": 250, "tip_chord": 200, "sweep": 30, "dihedral": 0, "twist": 0, "ribs": 2},
    {"span": 300, "root_chord": 200, "tip_chord": 150, "sweep": 40, "dihedral": 60, "twist": -2, "ribs": 1},
    {"span": 200, "root_chord": 150, "tip_chord": 80, "sweep": 50, "dihedral": 80, "twist": -4, "ribs": 0},
]


def build(name, framed):
    doc = FreeCAD.newDocument(name)
    made = A.create_wing({"rows": ROWS, "framed": framed}, document=doc.Name)
    doc.recompute()
    return doc, doc.getObject(made["wing"])


def verify(label, doc, wing):
    panels = list(wing.WingPanels)
    ribs = []
    for p in panels:
        ribs += [r for r in p.Ribs if r not in ribs]
    spar = ST.addSpar(wing)
    doc.recompute()
    members = [spar] + [b for b in doc.Objects if "Spar" in b.PropertiesList and getattr(b, "Spar", None) == spar]
    check("%s: the wing and each of its %d panels give the wing" % (label, len(panels)), all(SEL.wingFor([o]) == (wing, None) for o in [wing] + panels), [o.Label for o in panels])
    check("%s: each of the %d ribs (root rib and shared junction ribs included) gives the wing" % (label, len(ribs)), all(SEL.wingFor([r]) == (wing, None) for r in ribs),
          [r.Label for r in ribs if SEL.wingFor([r])[0] is not wing])
    check("%s: the spar definition and its body give the wing (%d objects)" % (label, len(members)), len(members) >= 2 and all(SEL.wingFor([o]) == (wing, None) for o in members),
          [o.Label for o in members if SEL.wingFor([o])[0] is not wing])
    check("%s: the rib command takes a rib and nothing else" % label, all(SEL.ribFor([r]) == (r, None) for r in ribs) and all(SEL.ribFor([o]) == (None, SEL.NOT_A_RIB) for o in [wing, panels[0], spar]))
    sketches = [o for o in doc.Objects if o.TypeId == "Sketcher::SketchObject" and wing in o.InList]
    check("%s: the path and edge sketches the wing links belong to it (%d)" % (label, len(sketches)), len(sketches) == 3 and all(SEL.wingFor([s]) == (wing, None) for s in sketches), [s.Label for s in sketches])
    stranger = doc.addObject("Sketcher::SketchObject", "APD_Stranger")
    doc.recompute()
    check("%s: a sketch that no wing links is not a wing part (nothing is opened by mistake)" % label, SEL.wingFor([stranger]) == (None, SEL.NOT_A_WING_PART))
    doc.removeObject(stranger.Name)
    check("%s: nothing selected takes the only wing of the document" % label, SEL.wingFor([], doc.Objects) == (wing, None))
    check("%s: nothing is invalid" % label, not [o.Name for o in doc.Objects if "Invalid" in o.State])


doc1, wing1 = build("APD_SEL_plain", False)
verify("global frame", doc1, wing1)
doc2, wing2 = build("APD_SEL_framed", True)
check("the second wing is in a frame of its own", wing2.getParentGeoFeatureGroup() is not None and wing2.getParentGeoFeatureGroup().TypeId == "App::Part")
verify("own frame", doc2, wing2)

# two wings in one document: nothing selected is ambiguous, a selected part still decides. ``doc2`` is the active document here:
# the second wing is built in ``doc1`` by name (it used to fail, its ribs were created in the active document)
check("the active document is not the one the second wing is built in", FreeCAD.ActiveDocument.Name == doc2.Name)
extra = A.create_wing({"rows": ROWS[:1]}, document=doc1.Name)
check("a wing can be built in a document that is not the active one", extra.get("ok") and not extra.get("invalid"), extra)
doc1.recompute()
new_panel = doc1.getObject(extra["panels"][0])
check("that wing has all its ribs (%d), each in its own document" % (ROWS[0]["ribs"] + 2),
      len(new_panel.Ribs) == ROWS[0]["ribs"] + 2 and all(r.Document is doc1 for r in new_panel.Ribs), [r.Label for r in new_panel.Ribs])
check("two wings and nothing selected: refused (no guess)", SEL.wingFor([], doc1.Objects) == (None, SEL.NO_SELECTION))
check("two wings, a panel of the second selected: the second", SEL.wingFor([doc1.getObject(extra["panels"][0])], doc1.Objects)[0] is doc1.getObject(extra["wing"]))

# every command of the toolbars and the menu is a command of the code
known = {c for _m, c in live.COMMAND_MODULES + live.MENU_MODULES}
listed = {c for _n, cs in live.TOOLBARS for c in cs} | {c for g in live.MENU_GROUPS for c in live._commands(g)} | {c for _n, cs in live.MENU_SUBMENUS for c in cs}
check("the toolbars and the menu name only commands that exist (and the code has none that is unreachable)", listed == known, sorted(listed ^ known))

# the editing commands are importable without an interface and read the same rule
import airplanedesign.modules.airPlaneWing.editCommands as EC

check("the two editing commands exist with an icon, a text and a tooltip", all({"Pixmap", "MenuText", "ToolTip"} <= set(c().GetResources()) for c in (EC.CommandEditWing, EC.CommandEditRib)))
check("their icons are files", all(os.path.isfile(c().GetResources()["Pixmap"]) for c in (EC.CommandEditWing, EC.CommandEditRib)))

for d in (doc1, doc2):
    FreeCAD.closeDocument(d.Name)
print("ALL OK" if not failures else "FAILED: %s" % failures, flush=True)
sys.exit(0 if not failures else 1)
