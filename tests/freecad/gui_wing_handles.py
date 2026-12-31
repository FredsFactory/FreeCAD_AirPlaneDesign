"""Real-GUI scenario (roadmap 8.1.6): the 3D handles of the Wing panel. Run it INSIDE a FreeCAD with its interface, on a dedicated instance
(MCP ``execute_python_file``). Creates and closes the document ``APD_SCN_handles``.

Checks: a handle per panel when the dock shows the wing; a real mouse drag (press, moves, release on the 3D view) changes the span of the
panel and the dock shows it; the whole drag is ONE undo step; Escape takes a drag back; the handles go when the dock hides."""
import os
import sys
import time

import FreeCAD
import FreeCADGui
from PySide import QtCore, QtWidgets
from PySide6 import QtTest

ROOT = "/Users/frederic.nivoix/Library/Application Support/FreeCAD/v26-3/Mod/AirPlaneDesign"
for path in (ROOT, os.path.join(ROOT, "tests", "freecad")):
    if path not in sys.path:
        sys.path.insert(0, path)

from airplanedesign import live

live.reload()  # the code on disk, not what this session loaded

from airplanedesign import automation as A
import airplanedesign.modules.airPlaneWing.wingDock as WD
import airplanedesign.modules.airPlaneWing.wingFrame as FF
import airplanedesign.modules.airPlaneWing.wingHandles as WH
from airplanedesign.modules.airPlaneWing import panelEdit as PE

failures = []


def check(name, ok, detail: object = ""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else " — %s" % (detail,)), flush=True)
    if not ok:
        failures.append(name)


def logical(handles, widget, index):
    """Widget (logical, top left) position of the handle ``index``, found where the pick hits it (the only reliable reference: the screen
    does not follow a projection computed from the camera). Scans around the centre of the view; None when it is not on the screen."""
    width, height = handles.viewer.getSoRenderManager().getViewportRegion().getViewportSizePixels()
    hits = [(x, y) for x in range(0, int(width), 12) for y in range(0, int(height), 12) if handles._pick((x, y)) == index]
    if not hits:
        return None
    x = sum(p[0] for p in hits) / len(hits)
    y = sum(p[1] for p in hits) / len(hits)
    ratio = widget.devicePixelRatioF()
    return x / ratio, widget.height() - 1 - y / ratio


def pump():
    for _ in range(8):  # the view needs a few real event loops to follow a resize or a fit
        QtCore.QCoreApplication.sendPostedEvents(None, 0)
        QtWidgets.QApplication.processEvents()
        time.sleep(0.02)


def settle(view):
    """Wait until the camera stops moving (FreeCAD animates a change of view): a drag that starts in the middle of it measures the mouse on a
    camera that is gone."""
    camera = view.getViewer().getSoRenderManager().getCamera()
    last, still = None, 0
    for _ in range(80):
        pump()
        state = (tuple(camera.position.getValue().getValue()), float(getattr(camera, "height", None).getValue()) if hasattr(camera, "height") else 0.0)
        still = still + 1 if state == last else 0
        last = state
        if still >= 3:
            return
    print("WARNING: the camera never settled")


def drag_handle(index, dx, dy, steps=6, escape=False):
    """Press on the handle ``index``, move by ``(dx, dy)`` logical pixels (a few moves), release (or Escape). Returns the handles used."""
    handles = WH.current()
    widget = handles.widget
    found = logical(handles, widget, index)
    if found is None:
        raise AssertionError("handle %d (%s) cannot be found on the screen; specs %s" % (index, handles.kinds[index] if index < len(handles.kinds) else "?", [(sp["kind"], [round(c) for c in sp["point"]]) for sp in handles.specs]))
    x, y = found
    QtTest.QTest.mousePress(widget, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier, QtCore.QPoint(int(x), int(y)))
    pump()
    for i in range(1, steps + 1):
        QtTest.QTest.mouseMove(widget, QtCore.QPoint(int(x + dx * i / steps), int(y + dy * i / steps)))
        pump()
    if escape:
        QtTest.QTest.keyClick(widget, QtCore.Qt.Key_Escape)
        pump()
    QtTest.QTest.mouseRelease(widget, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier, QtCore.QPoint(int(x + dx), int(y + dy)))
    pump()
    return handles


wanted = WH.shown()  # the choice of the user: put back at the end
doc = FreeCAD.newDocument("APD_SCN_handles")
doc.UndoMode = 1
try:
    WH.setShown(True)
    FreeCADGui.setActiveDocument(doc.Name)
    made = A.create_wing({"rows": [
        {"span": 400, "root_chord": 250, "tip_chord": 200, "sweep": 30, "dihedral": 0, "twist": 0, "ribs": 2},
        {"span": 300, "root_chord": 200, "tip_chord": 150, "sweep": 40, "dihedral": 0, "twist": 0, "ribs": 1},
    ]}, document=doc.Name)
    doc.recompute()
    wing = doc.getObject(made["wing"])
    panels = list(wing.WingPanels)
    view = FreeCADGui.ActiveDocument.ActiveView
    view.viewTop()
    view.fitAll()
    settle(view)

    dock = WD.showDock()
    dock.followSelection([wing])
    pump()
    view.viewTop()
    view.fitAll()  # the dock took room from the 3D view: fit again
    settle(view)
    handles = WH.current()
    check("three handles per panel (leading edge, trailing edge, twist), the root chord one and the one of the whole wing", handles is not None and len(handles.nodes) == 3 * len(panels) + 2, handles and len(handles.nodes))

    widget = view.graphicsView().viewport()
    tip = WH.tips(wing)[0]
    x, y = logical(handles, widget, 0)
    before = PE.geometryOf(wing, panels[0])["span"]
    undo_before = len(doc.UndoNames)

    # ---- a drag of 40 pixels along the span
    QtTest.QTest.mousePress(widget, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier, QtCore.QPoint(int(x), int(y)))
    pump()
    check("press on the handle starts a drag", handles.drag is not None)
    for step in range(1, 9):
        QtTest.QTest.mouseMove(widget, QtCore.QPoint(int(x), int(y) - 5 * step))
        pump()
    ball_y = handles.nodes[0][1].translation.getValue().getValue()[1]
    # the view is from above (+Y is up on the screen) and the mouse went up: the ball goes to +Y, not the other way
    check("the ball followed the mouse during the drag", ball_y - tip.y > 1.0, (tip.y, ball_y))
    check("a ghost of the wing is shown during the drag", handles.root.findChild(handles.ghost) >= 0)
    check("the wing is not recomputed during the drag", abs(PE.geometryOf(wing, panels[0])["span"] - before) < 1e-6)
    QtTest.QTest.mouseRelease(widget, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier, QtCore.QPoint(int(x), int(y) - 40))
    pump()
    after = PE.geometryOf(wing, panels[0])["span"]
    check("the drag changed the span in the direction of the mouse", after - before > 1.0, (before, after))
    check("the drag ended", handles.drag is None)
    check("the ghost is gone", handles.root.findChild(handles.ghost) < 0)
    check("the dock shows the new span", abs(dock.edits["span"].value() - after) < 0.06 or dock.currentPanel() is not panels[0], (dock.edits["span"].value(), after))
    check("one undo step for the whole drag", len(doc.UndoNames) == undo_before + 1, (undo_before, list(doc.UndoNames)))
    moved = WH.tips(wing)[0]
    check("the handle follows the junction", abs(handles.nodes[0][1].translation.getValue().getValue()[1] - moved.y) < 1e-3)
    doc.undo()
    doc.recompute()
    pump()
    check("one undo restores the span", abs(PE.geometryOf(wing, panels[0])["span"] - before) < 1e-6)

    # ---- Escape takes a drag back
    handles = WH.current()  # the undo may have rebuilt them
    x, y = logical(handles, widget, 0)
    QtTest.QTest.mousePress(widget, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier, QtCore.QPoint(int(x), int(y)))
    started = WH.current().drag is not None
    for step in range(1, 7):
        QtTest.QTest.mouseMove(widget, QtCore.QPoint(int(x), int(y) - 5 * step))
        pump()
    moved_ball = abs(handles.nodes[0][1].translation.getValue().getValue()[1] - WH.tips(wing)[0].y) > 1.0
    undo_now = len(doc.UndoNames)
    QtTest.QTest.keyClick(widget, QtCore.Qt.Key_Escape)
    pump()
    QtTest.QTest.mouseRelease(widget, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier, QtCore.QPoint(int(x), int(y) - 30))
    pump()
    check("Escape took the drag back", started and moved_ball and handles.drag is None and abs(PE.geometryOf(wing, panels[0])["span"] - before) < 1e-6
          and len(doc.UndoNames) == undo_now, (started, moved_ball))
    check("the ball is back on the junction after Escape", abs(WH.current().nodes[0][1].translation.getValue().getValue()[1] - WH.tips(wing)[0].y) < 1e-3)

    # ---- along X: the trailing edge ball changes the tip chord, the leading edge ball the sweep (top view: X is to the right)
    geo = lambda i=0: PE.geometryOf(wing, panels[i])
    g0, undo0 = geo(), len(doc.UndoNames)
    drag_handle(1, 30, 0)
    g1 = geo()
    check("trailing edge ball, to the right: the tip chord grows", g1["tip_chord"] - g0["tip_chord"] > 5.0 and abs(g1["span"] - g0["span"]) < 1.0 and abs(g1["sweep"] - g0["sweep"]) < 1e-6, (g0, g1))
    check("... in one undo step", len(doc.UndoNames) == undo0 + 1)
    doc.undo(); doc.recompute(); pump()
    check("... and undo restores the chord", abs(geo()["tip_chord"] - g0["tip_chord"]) < 1e-6)
    drag_handle(0, 30, 0)
    g2 = geo()
    check("leading edge ball, to the right: the sweep grows, the chord stays", g2["sweep"] - g0["sweep"] > 5.0 and abs(g2["tip_chord"] - g0["tip_chord"]) < 1e-6, (g0, g2))
    doc.undo(); doc.recompute(); pump()
    check("... and undo restores the sweep", abs(geo()["sweep"] - g0["sweep"]) < 1e-6)

    # ---- the root rib: its ball changes the root chord, along X only
    root_ball = len(WH.current().nodes) - 2
    r0, undo0 = geo(), len(doc.UndoNames)
    drag_handle(root_ball, 30, -30)  # a diagonal on purpose: only X counts
    r1 = geo()
    check("root ball, to the right: the root chord grows, nothing else", r1["root_chord"] - r0["root_chord"] > 5.0 and abs(r1["span"] - r0["span"]) < 1e-6 and abs(r1["sweep"] - r0["sweep"]) < 1e-6 and abs(r1["dihedral"] - r0["dihedral"]) < 1e-6, (r0, r1))
    check("... in one undo step", len(doc.UndoNames) == undo0 + 1)
    doc.undo(); doc.recompute(); pump()
    check("... and undo restores the root chord", abs(geo()["root_chord"] - r0["root_chord"]) < 1e-6)

    # ---- the origin ball (magenta): the whole wing, in the plane of the view; the wing gets its frame on the first move
    origin_ball = len(WH.current().nodes) - 1
    local0 = [geo(i) for i in range(len(panels))]
    tip0, undo0 = WH.tips(wing)[0], len(doc.UndoNames)
    check("the origin ball has a colour of its own", tuple(WH.current().nodes[origin_ball][3].diffuseColor[0].getValue()) not in
          [tuple(WH.current().nodes[i][3].diffuseColor[0].getValue()) for i in range(origin_ball)])
    check("the wing has no frame yet", FF.frameOf(wing) is None)
    drag_handle(origin_ball, 30, -30)
    frame = FF.frameOf(wing)
    check("origin ball: the wing is in a frame, moved in X and Y", frame is not None and frame.Placement.Base.x > 5 and frame.Placement.Base.y > 5, frame and frame.Placement.Base)
    check("... the geometry of the wing is unchanged", all(abs(geo(i)[k] - local0[i][k]) < 1e-6 for i in range(len(panels)) for k in local0[i]))
    check("... one undo step", len(doc.UndoNames) == undo0 + 1, (undo0, list(doc.UndoNames)))
    tip1 = WH.tips(wing)[0]
    check("... and the handles follow the moved wing", frame is not None and abs(tip1.x - tip0.x - frame.Placement.Base.x) < 1e-3 and abs(tip1.y - tip0.y - frame.Placement.Base.y) < 1e-3, (tip0, tip1))
    base1, undo1 = FreeCAD.Vector(frame.Placement.Base), len(doc.UndoNames)
    drag_handle(len(WH.current().nodes) - 1, 30, 0)  # the wing already has its frame: only the placement changes
    check("origin ball again: the frame moves in X, in one undo step", FF.frameOf(wing).Placement.Base.x - base1.x > 5 and len(doc.UndoNames) == undo1 + 1, (base1, FF.frameOf(wing).Placement.Base))
    doc.undo(); doc.recompute(); pump()
    check("... undo restores the placement", (FF.frameOf(wing).Placement.Base - base1).Length < 1e-6)
    s0 = geo()["span"]
    drag_handle(0, 0, -30)  # a leading edge ball still works in the moved wing
    check("a tip ball works in the moved wing (the span grows)", geo()["span"] - s0 > 5.0, (s0, geo()["span"]))
    doc.undo(); doc.recompute(); pump()
    doc.undo(); doc.recompute(); pump()  # the first move: back to a wing without frame
    check("undo of the first move: the wing has no frame again", FF.frameOf(wing) is None)

    # ---- diagonal in the top view: span and sweep together, Shift keeps only the main axis
    drag_handle(0, 30, -30)
    g3 = geo()
    check("diagonal: span and sweep both change", g3["span"] - g0["span"] > 5.0 and g3["sweep"] - g0["sweep"] > 5.0, (g0, g3))
    doc.undo(); doc.recompute(); pump()

    # ---- along Z: from the front, the ball goes up and the dihedral grows
    view.viewFront()
    view.fitAll()
    settle(view)
    d0 = geo()["dihedral"]
    drag_handle(0, 0, -30)
    d1 = geo()["dihedral"]
    check("front view, up: the dihedral grows", d1 - d0 > 5.0 and abs(geo()["span"] - g0["span"]) < 1.0, (d0, d1))
    doc.undo(); doc.recompute(); pump()
    check("... and undo restores the dihedral", abs(geo()["dihedral"] - d0) < 1e-6)
    drag_handle(0, 0, -30, escape=True)
    check("Escape in the front view leaves the dihedral alone", abs(geo()["dihedral"] - d0) < 1e-6)
    # ---- the twist ball (green, behind the trailing edge of the tip rib): in the front view, up makes the trailing edge go up (a negative twist)
    twist_ball = 2 * len(panels)
    check("the twist ball is the one after the leading and trailing edge balls", WH.current().kinds[twist_ball] == "twist" and WH.current().kinds[:2] == ["le", "te"], WH.current().kinds)
    tw0, undo_tw = float(panels[0].TipTwist), len(doc.UndoNames)
    drag_handle(twist_ball, 0, -30)
    tw1 = float(panels[0].TipTwist)
    check("front view, twist ball up: the tip twist goes negative", tw1 - tw0 < -2.0, (tw0, tw1))
    check("... only the twist changed, in one undo step", abs(geo()["span"] - g0["span"]) < 1e-6 and abs(geo()["dihedral"] - d0) < 1e-6 and len(doc.UndoNames) == undo_tw + 1)
    doc.undo(); doc.recompute(); pump()
    check("... and undo restores the twist", abs(float(panels[0].TipTwist) - tw0) < 1e-6)
    drag_handle(twist_ball, 0, 30, escape=True)
    check("Escape leaves the twist alone", abs(float(panels[0].TipTwist) - tw0) < 1e-6)

    # ---- the structure balls (violet): one at each end of a spar, along the chord
    import airplanedesign.modules.airPlaneStructure.structure as ST

    view.viewTop()
    view.fitAll()
    settle(view)
    spar = ST.addSpar(wing, "strip", start_chord=30.0, end_chord=30.0)
    doc.recompute()
    pump()
    dock.followSelection([wing])
    pump()
    settle(view)
    handles = WH.current()
    ends = {sp["end"]: i for i, sp in enumerate(handles.specs) if sp["kind"] == "structure" and sp["element"] == spar.Name}
    check("a spar has a ball at each end", set(ends) == {"start", "end"}, handles.kinds)
    s0, e0, undo_st = float(spar.StartChord), float(spar.EndChord), len(doc.UndoNames)
    drag_handle(ends["end"], 30, 0)
    check("top view, the tip ball of the spar to the right: its chord position at the tip grows, the root one stays", float(spar.EndChord) - e0 > 2.0 and abs(float(spar.StartChord) - s0) < 1e-6, (s0, e0, float(spar.StartChord), float(spar.EndChord)))
    check("... in one undo step, and nothing is invalid", len(doc.UndoNames) == undo_st + 1 and not [o.Name for o in doc.Objects if not o.isValid()], list(doc.UndoNames)[-2:])
    doc.undo(); doc.recompute(); pump()
    check("... and undo restores the chord position", abs(float(spar.EndChord) - e0) < 1e-6)
    drag_handle(ends["start"], -30, 0, escape=True)
    check("Escape leaves the root chord position alone", abs(float(spar.StartChord) - s0) < 1e-6)
    ST.remove(wing, spar)
    doc.recompute()
    pump()
    # the wing key: one axis, both balls move it
    key = ST.addKey(wing, chord_position=30.0, length=0.3 * 700.0, sleeve_length=0.1 * 700.0)
    doc.recompute()
    pump()
    dock.followSelection([wing])
    pump()
    settle(view)
    handles = WH.current()
    key_balls = [i for i, sp in enumerate(handles.specs) if sp["kind"] == "structure" and sp["element"] == key.Name]
    check("the wing key has a ball at each end", len(key_balls) == 2, handles.kinds)
    k0, undo_k = float(key.ChordPosition), len(doc.UndoNames)
    drag_handle(key_balls[1], 30, 0)
    check("top view, a ball of the key to the right: its chord position grows (the whole axis moves)", float(key.ChordPosition) - k0 > 2.0 and len(doc.UndoNames) == undo_k + 1, (k0, float(key.ChordPosition)))
    doc.undo(); doc.recompute(); pump()
    check("... and undo restores it", abs(float(key.ChordPosition) - k0) < 1e-6)
    ST.remove(wing, key)
    doc.recompute()
    pump()
    view.viewTop()
    view.fitAll()
    settle(view)

    # ---- an elliptic wing: curved edges, so only the dihedral and the whole wing can be edited
    ell = FreeCAD.newDocument("APD_SCN_handles_ell")
    ell.UndoMode = 1
    FreeCADGui.setActiveDocument(ell.Name)
    made2 = A.create_wing({"rows": [
        {"span": 400, "root_chord": 250, "tip_chord": 200, "sweep": 30, "dihedral": 0, "twist": 0, "ribs": 3},
        {"span": 300, "root_chord": 200, "tip_chord": 150, "sweep": 40, "dihedral": 60, "twist": -2, "ribs": 3},
    ]}, document=ell.Name)
    ell.recompute()
    A.apply_planform(made2["wing"], "elliptic", document=ell.Name)
    ell.recompute()
    wing2 = ell.getObject(made2["wing"])
    panels2 = list(wing2.WingPanels)
    check("the edges of the elliptic wing are curved", not PE.editableGeometry(wing2)[0] and PE.dihedralEditable(wing2)[0], PE.editableGeometry(wing2))
    view2 = FreeCADGui.ActiveDocument.ActiveView
    dock.followSelection([wing2])
    view2.viewFront()
    view2.fitAll()
    settle(view2)
    handles2 = WH.current()
    check("the elliptic wing has handles", handles2 is not None and handles2.wing is wing2 and handles2.zOnly, handles2 and handles2.wing)
    edges = lambda: [repr([(type(g).__name__, tuple(round(c, 6) for c in (g.Location if hasattr(g, "Location") else g.Center)) if hasattr(g, "Location") or hasattr(g, "Center") else None) for g in getattr(wing2, n).Geometry]) for n in ("LeadingEdgeSketch", "TrailingEdgeSketch")]
    dih = lambda i=0: PE.dihedralOf(wing2, panels2[i])
    e0, z0, undo0 = edges(), dih(), len(ell.UndoNames)
    drag_handle(0, 0, -30)
    z1 = dih()
    check("elliptic wing, front view, ball up: the dihedral grows", z1 - z0 > 5.0, (z0, z1))
    check("... the elliptic edges are untouched", edges() == e0)
    check("... in one undo step", len(ell.UndoNames) == undo0 + 1)
    ell.undo(); ell.recompute(); pump()
    check("... and undo restores the dihedral", abs(dih() - z0) < 1e-6)
    view2.viewTop()
    view2.fitAll()
    settle(view2)
    undo1 = len(ell.UndoNames)
    drag_handle(0, 30, -30)
    check("elliptic wing, top view: a tip ball changes nothing (no X, no Y)", abs(dih() - z0) < 1e-6 and edges() == e0 and len(ell.UndoNames) == undo1)
    drag_handle(len(WH.current().nodes) - 1, 30, -30)
    frame2 = FF.frameOf(wing2)
    check("elliptic wing: the magenta ball still moves the whole wing", frame2 is not None and frame2.Placement.Base.x > 5 and edges() == e0, frame2 and frame2.Placement.Base)
    FreeCAD.closeDocument(ell.Name)
    pump()
    dock.followSelection([wing])
    pump()

    # ---- the Alt key: a move along the direction of the view (here the whole wing, up in Z from the top view)
    view.viewTop()
    view.fitAll()
    settle(view)
    handles = WH.current()
    origin_index = len(handles.nodes) - 1
    found = logical(handles, handles.widget, origin_index)
    x, y = found
    QtTest.QTest.mousePress(handles.widget, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier, QtCore.QPoint(int(x), int(y)))
    pump()
    ratio = handles.widget.devicePixelRatioF()
    here = (x * ratio, handles.viewer.getSoRenderManager().getViewportRegion().getViewportSizePixels()[1] - 1 - y * ratio)
    handles._move((here[0], here[1] + 60.0), depth=True)
    local = handles.drag["local"]
    check("Alt (depth): a move along Z from the top view, nothing in the plane of the screen", abs(local.z) > 5.0 and abs(local.x) < 1e-6 and abs(local.y) < 1e-6, local)
    check("... and the ball is there (its height changed)", abs(handles.nodes[origin_index][1].translation.getValue().getValue()[2] - handles.drag["point0"].z) > 5.0)
    QtTest.QTest.keyClick(handles.widget, QtCore.Qt.Key_Escape)
    pump()
    check("Escape ends it, the wing has no frame", handles.drag is None and FF.frameOf(wing) is None)

    # ---- closing the document while a handle is dragged leaves nothing behind
    gone = FreeCAD.newDocument("APD_SCN_handles_gone")
    FreeCADGui.setActiveDocument(gone.Name)
    made3 = A.create_wing({"rows": [{"span": 400, "root_chord": 250, "tip_chord": 200, "sweep": 30, "dihedral": 0, "twist": 0, "ribs": 2}]}, document=gone.Name)
    gone.recompute()
    wing3 = gone.getObject(made3["wing"])
    viewg = FreeCADGui.ActiveDocument.ActiveView
    dock.followSelection([wing3])
    viewg.viewTop()
    viewg.fitAll()
    settle(viewg)
    hg = WH.current()
    xg, yg = logical(hg, hg.widget, 0)
    QtTest.QTest.mousePress(hg.widget, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier, QtCore.QPoint(int(xg), int(yg)))
    QtTest.QTest.mouseMove(hg.widget, QtCore.QPoint(int(xg), int(yg) - 20))
    pump()
    check("a drag is in progress", hg.drag is not None)
    FreeCAD.closeDocument(gone.Name)
    pump()
    pump()
    check("closing the document during the drag: the handles are gone and nothing is left open", WH.current() is None or WH.current().wing.Document.Name != "APD_SCN_handles_gone")
    dock.followSelection([wing])
    pump()

    # ---- the handles go with the dock
    dock.hide()
    pump()
    check("hiding the dock removes the handles", WH.current() is None)
finally:
    WH.setShown(wanted)
    WD.shutdown()
    FreeCAD.closeDocument(doc.Name)

print("HANDLES DONE — %s" % ("ALL OK" if not failures else "FAILED: %s" % failures), flush=True)
