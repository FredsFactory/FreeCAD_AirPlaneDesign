#################################################
#
# Airfoil creation - Aircraft
#
# Copyright (c) F. Nivoix - 2019 - V0.1
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU Lesser General Public License (LGPL)
# as published by the Free Software Foundation; either version 2 of
# the License, or (at your option) any later version.
# for detail see the LICENCE text file.
#
################################################

__title__ = "FreeCAD Airplane Design - check and rebuild the wing sketches"
__author__ = "F. Nivoix"
__url__ = "https://fredsfactory.fr"

from freecad.AirPlaneDesign.i18n import QT_TRANSLATE_NOOP, translate
from freecad.AirPlaneDesign.undo import undoStep
from .wingCommon import FreeCAD, FreeCADGui, Part, QtCore, os, smWB_icons_path  # noqa: F401
from .panelGeometry import orientedSegments

try:
    import Sketcher
except ImportError:  # pragma: no cover (outside FreeCAD)
    Sketcher = None

# (wing property, name of the sketch, panel property it feeds)
SKETCHES = (
    ("PathSketch", "WingPath", "Path"),
    ("LeadingEdgeSketch", "WingLeadingEdge", "LeadingEdge"),
    ("TrailingEdgeSketch", "WingTrailingEdge", "TrailingEdge"),
)


class RepairError(Exception):
    """The wing sketches cannot be checked / rebuilt (reason in the message)."""


def _alive(obj):
    """False for a link that is None or points at an object removed from its document."""
    if obj is None:
        return False
    try:
        return obj.Document is not None and obj.Document.getObject(obj.Name) is not None
    except Exception:  # a deleted object raises when touched
        return False


def _root(wing):
    rib = getattr(wing, "RootRib", None)
    if _alive(rib):
        return rib
    panels = list(getattr(wing, "WingPanels", []) or [])
    if panels and panels[0].Ribs:
        return panels[0].Ribs[0]
    raise RepairError("%s has no root rib" % wing.Label)


def checkWing(wing):
    """The problems of the wing sketches, as a list of ``(property, message)``:
    a sketch that is missing, or that holds another number of segments than the
    wing has panels (one segment per panel is expected, and ``Segment`` i of the
    panel i). Empty when the wing is coherent."""
    panels = list(wing.WingPanels)
    problems = []
    root_rib = getattr(wing, "RootRib", None)
    if root_rib is not None and not _alive(root_rib):
        problems.append(("RootRib", "the root rib of %s was deleted: undo the deletion (Ctrl+Z)" % wing.Label))
    for panel in panels:
        if "Base" in panel.PropertiesList and "Ribs" in panel.PropertiesList and panel.Base is None:
            problems.append(("Base", "%s has lost its root rib (Base): undo the deletion (Ctrl+Z)" % panel.Label))
    try:
        root = _root(wing).Placement.Base
    except (RepairError, ReferenceError):
        return problems
    for prop, label, _panel_prop in SKETCHES:
        sketch = getattr(wing, prop, None)
        if not _alive(sketch):
            problems.append((prop, "%s is missing" % label))
            continue
        count = len(orientedSegments(sketch.Shape, root))
        if count != len(panels):
            problems.append(
                (prop, "%s has %d segment(s) for %d panel(s)" % (sketch.Label, count, len(panels)))
            )
    for index, panel in enumerate(panels):
        if int(getattr(panel, "Segment", -1)) != index:
            problems.append(("Segment", "%s reads segment %d, expected %d" % (panel.Label, int(panel.Segment), index)))
    return problems


def _stations(wing):
    """Origin and chord of the root rib and of the tip rib of every panel: where
    the wing really is, whatever happened to the sketches."""
    panels = list(wing.WingPanels)
    if not panels:
        raise RepairError("%s has no panel" % wing.Label)
    ribs = [_root(wing)]
    for panel in panels:
        if not panel.Ribs:
            raise RepairError("%s has no rib: rebuild the panel first" % panel.Label)
        ribs.append(panel.Ribs[-1])
    return [(r.Placement.Base, float(r.Chord)) for r in ribs]


def _fill(sketch, points):
    """Replace the geometry of ``sketch`` by the polyline through ``points``
    (sketch coordinates), one line per pair, joined by coincident constraints."""
    sketch.deleteAllGeometry()
    for a, b in zip(points[:-1], points[1:]):
        sketch.addGeometry(Part.LineSegment(a, b), False)
    for index in range(len(points) - 2):
        sketch.addConstraint(Sketcher.Constraint("Coincident", index, 2, index + 1, 1))
    sketch.recompute()


def rebuildWingSketches(wing, force=False):
    """Make the path, leading edge and trailing edge sketches of ``wing``
    coherent with its panels: each one holds one segment per panel, joined end to
    start, and panel *i* reads segment *i*.

    What is wrong is rebuilt from the ribs (their origins and chords are the
    truth): a sketch that was deleted is created again (same name, same plane as
    the wing command makes it), one with the wrong number of segments is
    rewritten as the polyline through the ribs (lines: a curve is lost). Sketches
    that are fine are left alone unless ``force``. Returns the list of what was
    rebuilt (property names).
    """
    problems = checkWing(wing)
    wrong = {prop for prop, _msg in problems}
    if not problems and not force:
        return []
    stations = _stations(wing)
    doc = wing.Document
    V = FreeCAD.Vector
    panels = list(wing.WingPanels)
    for panel in panels:
        panel.Proxy._suspended = True  # one rebuild at the end, not one per link
    rebuilt = []
    try:
        for prop, label, panel_prop in SKETCHES:
            if not (force or prop in wrong):
                continue
            sketch = getattr(wing, prop, None)
            if not _alive(sketch):
                sketch = doc.addObject("Sketcher::SketchObject", label)
                sketch.Label = label
                if prop == "PathSketch":  # same plane as the wing command: sketch x = span Y, y = height Z
                    sketch.Placement = FreeCAD.Placement(V(0, 0, 0), FreeCAD.Rotation(0.5, 0.5, 0.5, 0.5))
                setattr(wing, prop, sketch)
            inverse = sketch.Placement.inverse()
            if prop == "PathSketch":
                points = [inverse.multVec(V(0, base.y, base.z)) for base, _c in stations]
            elif prop == "LeadingEdgeSketch":
                points = [inverse.multVec(V(base.x, base.y, 0)) for base, _c in stations]
            else:
                points = [inverse.multVec(V(base.x + chord, base.y, 0)) for base, chord in stations]
            for p in points:
                p.z = 0
            _fill(sketch, points)
            rebuilt.append(prop)
        edges = [getattr(wing, prop) for prop, _l, _p in SKETCHES]
        others = [e for e in (wing.WingEdges or []) if _alive(e) and e not in edges]
        wing.WingEdges = edges + others
        for index, panel in enumerate(panels):
            panel.Segment = index
            panel.Path, panel.LeadingEdge, panel.TrailingEdge = edges
            panel.Hullcurves = [edges[1], edges[2]]
    finally:
        for panel in panels:
            panel.Proxy._suspended = False
    for panel in panels:
        panel.Proxy.deleteAllRib(panel, reuse_intermediate=True)
        panel.Proxy.execute(panel, False)
    from .wingFrame import syncFrame

    syncFrame(wing)  # the sketches that were recreated go in the frame of the wing, if it has one
    doc.recompute()
    return rebuilt


def repairWing(wing):
    """The work of the menu command: ``rebuildWingSketches`` as ONE undo step. Returns the list of what was rebuilt."""
    with undoStep(wing.Document, translate("UndoStep", "Rebuild wing path and edges")):
        return rebuildWingSketches(wing)


class CommandRebuildSketches:
    "Menu command: check the wing sketches and rebuild what is wrong or missing."

    def GetResources(self):
        return {
            "Pixmap": os.path.join(smWB_icons_path, "wing2.png"),
            "MenuText": QT_TRANSLATE_NOOP("airPlaneDesignRebuildSketches", "Rebuild wing path and edges"),
            "ToolTip": QT_TRANSLATE_NOOP("airPlaneDesignRebuildSketches", "Check that the path, leading edge and trailing edge sketches hold one segment "
            "per panel, and rebuild from the ribs what was deleted or does not match"),
        }

    def IsActive(self):
        return FreeCAD.ActiveDocument is not None

    def Activated(self):
        from .wpanelObject import WingPanel

        wing = None
        for s in FreeCADGui.Selection.getSelectionEx():
            wing = s.Object if hasattr(s.Object, "WingPanels") else WingPanel._wingOf(s.Object)
        if wing is None:
            FreeCAD.Console.PrintError("Rebuild wing path and edges: select a wing (or one of its panels)\n")
            return
        try:
            problems = checkWing(wing)
            if not problems:
                FreeCAD.Console.PrintMessage("%s: path and edges are coherent with its %d panel(s)\n" % (wing.Label, len(wing.WingPanels)))
                return
            for _prop, message in problems:
                FreeCAD.Console.PrintWarning("%s: %s\n" % (wing.Label, message))
            done = repairWing(wing)
        except RepairError as exc:
            FreeCAD.Console.PrintError("Rebuild wing path and edges: %s\n" % exc)
            return
        FreeCAD.Console.PrintMessage("%s: rebuilt %s from the ribs\n" % (wing.Label, ", ".join(done)))


if FreeCAD.GuiUp:
    from freecad.AirPlaneDesign.live import register

    register("airPlaneDesignRebuildSketches", CommandRebuildSketches())
