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

__title__ = "FreeCAD Airplane Design - split a wing panel"
__author__ = "F. Nivoix"
__url__ = "https://fredsfactory.fr"

from airplanedesign.i18n import QT_TRANSLATE_NOOP, translate
from airplanedesign.undo import undoStep
import math

from .wingCommon import FreeCAD, FreeCADGui, Part, QtCore, os, smWB_icons_path  # noqa: F401
from .edgeFeature import _geometry_matching
from .panelGeometry import orientedSegments
from .wpanelObject import WingPanel
from .wpanelViewProvider import ViewProviderPanel

try:
    import Sketcher
except ImportError:  # pragma: no cover (outside FreeCAD)
    Sketcher = None


class SplitError(Exception):
    """The panel cannot be split; the message says why."""


def _splitSegment(sketch, index, fraction, root, span=None):
    """Cut segment ``index`` of the polyline held by ``sketch`` at ``fraction`` of
    its length. The two halves stay joined by a coincident constraint (the
    Sketcher split would add a tangent one, which would keep the wing edge
    straight there). ``span``: cut where the edge is at that Y (the span of the
    path cut, so the three sketches are cut at the same station) instead of at
    ``fraction`` of its length."""
    edges = orientedSegments(sketch.Shape, root)
    if index >= len(edges):
        raise SplitError("%s has no segment %d" % (sketch.Label, index))
    edge = edges[index]
    geo_index = _geometry_matching(sketch, edge)
    kind = type(sketch.Geometry[geo_index]).__name__
    cut = _cutPoint(edge, fraction, span)
    if kind in ("ArcOfEllipse", "ArcOfCircle"):
        _splitArc(sketch, geo_index, edge, cut)
        return
    if kind != "LineSegment":
        raise SplitError(
            "%s: segment %d is a %s: only lines and arcs of ellipse or circle can be cut"
            % (sketch.Label, index, kind)
        )
    start = edge.valueAt(edge.FirstParameter)
    end = edge.valueAt(edge.LastParameter)
    local = sketch.Placement.inverse().multVec(cut)
    local.z = 0
    known = len(sketch.Constraints)
    sketch.split(geo_index, local)
    for position in range(len(sketch.Constraints) - 1, known - 1, -1):
        c = sketch.Constraints[position]
        if c.Type == "Tangent":
            ends = (c.First, c.FirstPos, c.Second, c.SecondPos)
            sketch.delConstraint(position)
            sketch.addConstraint(Sketcher.Constraint("Coincident", *ends))
    sketch.recompute()


def _pointPos(sketch, geo_index, point, tol=1e-4):
    """1 or 2: which end of geometry ``geo_index`` is at ``point`` (sketch
    coordinates). The Sketcher numbers the ends of some arcs the other way round,
    so the geometry's own StartPoint cannot be trusted for that."""
    for position in (1, 2):
        if (sketch.getPoint(geo_index, position) - point).Length < tol:
            return position
    return None


def _cutPoint(edge, fraction, span=None):
    """Point (global) where ``edge`` is cut: where it is at the span (Y) ``span``
    if it crosses it, else at ``fraction`` of its length."""
    if span is not None:
        size = 4 * edge.BoundBox.DiagonalLength + 1000
        plane = Part.Plane(FreeCAD.Vector(0, span, 0), FreeCAD.Vector(0, 1, 0)).toShape(
            -size, size, -size, size
        )
        crossings = [v.Point for v in edge.section(plane).Vertexes]
        if crossings:
            reference = edge.valueAt(edge.getParameterByLength(edge.Length * fraction))
            return min(crossings, key=lambda q: (q - reference).Length)
    return edge.valueAt(edge.getParameterByLength(edge.Length * fraction))


def _splitArc(sketch, geo_index, edge, cut):
    """Cut an arc of ellipse / circle at the global point ``cut`` of ``edge``. The arc keeps its ellipse: it becomes two arcs of
    the same ellipse, joined by a coincident constraint, and what was joined to
    the ends of the arc stays joined to the same points. (The Sketcher ``split``
    garbles elliptic arcs.) Other constraints on the arc are dropped."""
    geo = sketch.Geometry[geo_index]
    shape = geo.toShape()
    inverse = sketch.Placement.inverse()
    mid = inverse.multVec(cut)
    mid.z = 0
    curve = geo.Ellipse if hasattr(geo, "Ellipse") else geo.Circle
    u = shape.Curve.parameter(mid)
    first_u, last_u = geo.FirstParameter, geo.LastParameter
    while u < first_u - 1e-9:
        u += 2 * math.pi
    while u > first_u + 2 * math.pi:
        u -= 2 * math.pi
    if not first_u < u < last_u:
        raise SplitError("%s: cannot find the cutting point on the arc" % sketch.Label)
    kind = type(geo)
    # the joins of the arc: (point, other geometry, its end); then free the arc
    joins = []
    for k in range(len(sketch.Constraints) - 1, -1, -1):
        c = sketch.Constraints[k]
        if c.Type != "Coincident" or geo_index not in (c.First, c.Second):
            continue
        if c.First == geo_index:
            joins.append((sketch.getPoint(c.First, c.FirstPos), c.Second, c.SecondPos))
        else:
            joins.append((sketch.getPoint(c.Second, c.SecondPos), c.First, c.FirstPos))
        sketch.delConstraint(k)
    first, second = kind(curve, first_u, u), kind(curve, u, last_u)
    new = sketch.addGeometry(second, False)
    geometry = list(sketch.Geometry)
    geometry[geo_index] = first
    sketch.Geometry = geometry
    for point, other, other_pos in joins:
        for half in (geo_index, new):
            position = _pointPos(sketch, half, point)
            if position is not None:
                sketch.addConstraint(Sketcher.Constraint("Coincident", half, position, other, other_pos))
                break
    cut_first = _pointPos(sketch, geo_index, mid)
    cut_second = _pointPos(sketch, new, mid)
    if cut_first is None or cut_second is None:
        raise SplitError("%s: the two halves of the arc do not meet" % sketch.Label)
    sketch.addConstraint(Sketcher.Constraint("Coincident", geo_index, cut_first, new, cut_second))
    sketch.recompute()


def splitPanel(panel, fraction=0.5):
    """Insert a junction in ``panel``: it is cut in two panels at ``fraction`` of
    its span.

    The wing sketches get one more segment each (the segment of the panel is
    split, the halves stay joined) and a new panel takes the root half; the
    existing panel keeps the tip half and its tip rib. A new rib appears at the
    cut, shared by the two panels. The shape of the wing does not change; the
    junction can then be moved in the sketches. Returns the new panel.
    """
    if int(getattr(panel, "Segment", -1)) < 0:
        raise SplitError("%s does not read the wing sketches (convert the wing first)" % panel.Label)
    wing = WingPanel._wingOf(panel)
    if wing is None:
        raise SplitError("%s does not belong to a wing" % panel.Label)
    if not 0.05 <= fraction <= 0.95:
        raise SplitError("the cut must be between 5 % and 95 % of the panel")
    doc = wing.Document
    panels = list(wing.WingPanels)
    position = panels.index(panel)
    segment = int(panel.Segment)
    previous = panels[position - 1] if position > 0 else None
    root_point = wing.RootRib.Placement.Base
    own_root = None
    if previous is not None and not getattr(panel, "RootRibShared", True):
        own_root = panel.OwnRootRib

    # the junction rib counts as one of the intermediate ribs: the root half
    # (new panel) gets the larger share, the tip half (this panel) the rest
    inner = max(0, int(panel.IntermediateRibs) - 1)
    new_inner, tip_inner = (inner + 1) // 2, inner // 2

    for p in panels:
        p.Proxy._suspended = True  # no rebuild while the wing is restructured
    new = None
    try:
        panel.Items = tip_inner + 2  # suspended: both properties are set by hand
        panel.IntermediateRibs = tip_inner
        path_edge = orientedSegments(wing.PathSketch.Shape, root_point)[segment]
        span = _cutPoint(path_edge, fraction).y  # the station of the new junction rib
        _splitSegment(wing.PathSketch, segment, fraction, root_point)
        for sketch in (wing.LeadingEdgeSketch, wing.TrailingEdgeSketch):
            _splitSegment(sketch, segment, fraction, root_point, span)
        for p in panels:
            if int(p.Segment) >= segment:
                p.Segment = int(p.Segment) + 1  # renumber: the cut adds a segment

        if previous is None:
            root = wing.RootRib
        elif own_root is not None:
            root = own_root
        else:
            root = previous.Ribs[-1]
        # the twist at the cut: the twists are absolute angles interpolated from the root of the panel to its tip, so the
        # junction rib keeps the angle it had (the new panel would otherwise end at 0 and the root half lose its twist)
        root_twist = panel.Proxy._rootTwist(panel)
        new = doc.addObject("Part::FeaturePython", "WingPanel%d" % segment)
        WingPanel(
            new, root, wing.PathSketch, None, wing.LeadingEdgeSketch, wing.TrailingEdgeSketch,
            200, 100, 100, 0, 0, items=new_inner + 2, segment=segment,
        )  # builds its ribs: the root one is `root`, the tip one is the new junction rib
        if new.ViewObject is not None:  # no view without the interface (scripts, tests)
            ViewProviderPanel(new.ViewObject)
        new.Proxy._suspended = True
        new.Axis = panel.Axis
        if previous is None and "RootIncidence" in panel.PropertiesList and "RootIncidence" in new.PropertiesList:
            new.RootIncidence = panel.RootIncidence  # the new panel is now the first one: it takes the incidence
            panel.RootIncidence = 0
        if "TipTwist" in panel.PropertiesList and "TipTwist" in new.PropertiesList:
            new.TipTwist = root_twist + (float(panel.TipTwist) - root_twist) * fraction
        if previous is not None:
            new.Proxy.addChainProperties(new, previous)
            if own_root is not None:
                new.RootRibShared = False
                new.OwnRootRib = own_root
        new.Proxy._suspended = False
        # build its ribs now, from the cut sketches: the root one is `root`, the
        # tip one is the new junction rib (the constructor does not always get
        # to it while the wing is being restructured)
        new.Proxy.deleteAllRib(new)
        new.Proxy.execute(new, False)
        doc.recompute()

        junction = new.Ribs[-1]
        if "PreviousPanel" not in panel.PropertiesList:
            panel.Proxy.addChainProperties(panel, new)
        panel.PreviousPanel = new
        panel.OwnRootRib = None
        panel.RootRibShared = True
        panel.Base = junction  # the tip half starts at the new rib
        wing.WingPanels = panels[:position] + [new] + panels[position:]
    finally:
        for p in panels:
            p.Proxy._suspended = False
    # the cut panel is rebuilt from its new root; the other ones only follow.
    # Its tip rib does not move: keep that very rib (it is offered back for reuse)
    old_tip = panel.Ribs[-1] if panel.Ribs else None
    if old_tip is not None:
        panel.Ribs = [r for r in panel.Ribs if r is not old_tip]
    panel.Proxy.deleteAllRib(panel)
    if old_tip is not None:
        panel.Proxy._keptRibs = list(getattr(panel.Proxy, "_keptRibs", [])) + [old_tip]
    panel.Proxy.execute(panel, False)
    from .wingFrame import syncFrame

    syncFrame(wing)  # the new panel and its ribs go in the frame of the wing, if it has one
    doc.recompute()
    if new.Ribs:
        new.Ribs[-1].Label = "WingTipRib%03d" % segment
    if getattr(wing, "StructureElements", None):
        from airplanedesign.modules.airPlaneStructure.structure import syncWing

        syncWing(wing)  # the new ribs join the spars, key and combs that cover them
    return new


def _mergeSegment(sketch, index, root):
    """Delete segment ``index`` of the polyline held by ``sketch``; the next segment now starts
    where the deleted one started (so the polyline stays connected and the rest of it does not
    move). The new segment is joined to its neighbours by coincident constraints. Only straight
    segments are handled; anything else raises ``SplitError`` before the sketch is touched."""
    edges = orientedSegments(sketch.Shape, root)
    if index + 1 >= len(edges):
        raise SplitError("%s has no segment %d to merge into" % (sketch.Label, index + 1))
    ids = {}
    for position in (index - 1, index, index + 1, index + 2):
        if 0 <= position < len(edges):
            ids[position] = _geometry_matching(sketch, edges[position])
    for position in (index, index + 1):
        kind = type(sketch.Geometry[ids[position]]).__name__
        if kind != "LineSegment":
            raise SplitError(
                "%s: segment %d is a %s: only straight edges can be merged (redraw the "
                "planform afterwards with the Planform shape command)" % (sketch.Label, position, kind)
            )
    inverse = sketch.Placement.inverse()
    start = edges[index].valueAt(edges[index].FirstParameter)
    end = edges[index + 1].valueAt(edges[index + 1].LastParameter)
    a, b = inverse.multVec(start), inverse.multVec(end)
    a.z = b.z = 0
    new = sketch.addGeometry(Part.LineSegment(a, b))
    removed = sorted((ids[index], ids[index + 1]), reverse=True)
    sketch.delGeometries(removed)

    def after(i):  # geometry ids above a deleted one move down
        return i - sum(1 for r in removed if r < i)

    new = after(new)
    before_id = after(ids[index - 1]) if index - 1 in ids else None
    next_id = after(ids[index + 2]) if index + 2 in ids else None
    if before_id is not None:
        sketch.addConstraint(Sketcher.Constraint(
            "Coincident", before_id, _pointPos(sketch, before_id, a), new, _pointPos(sketch, new, a)))
    if next_id is not None:
        sketch.addConstraint(Sketcher.Constraint(
            "Coincident", new, _pointPos(sketch, new, b), next_id, _pointPos(sketch, next_id, b)))
    sketch.recompute()


def mergePanelIntoNext(panel):
    """Take ``panel`` out of the wing from the middle (or the root): the **next panel absorbs its
    span** (the inverse of ``splitPanel``).

    The three wing sketches lose the segment of ``panel`` and the next segment now starts where it
    started; the later panels do not move and are renumbered. The next panel keeps its tip rib and
    its intermediate-rib count, starts at the root rib the removed panel started from, and gets
    its other ribs rebuilt. The ribs only ``panel`` used are deleted. ``panel`` itself is left in
    the document with no rib, for the caller to remove (the view provider does it). Raises
    ``SplitError`` (nothing changed) when this cannot be done. Returns the panel that absorbed it.
    """
    if int(getattr(panel, "Segment", -1)) < 0:
        raise SplitError("%s does not read the wing sketches (convert the wing first)" % panel.Label)
    wing = WingPanel._wingOf(panel)
    if wing is None:
        raise SplitError("%s does not belong to a wing" % panel.Label)
    panels = list(wing.WingPanels)
    position = panels.index(panel)
    if position == len(panels) - 1:
        raise SplitError("%s is the tip panel: removing it shortens the wing" % panel.Label)
    following = panels[position + 1]
    previous = panels[position - 1] if position > 0 else None
    segment = int(panel.Segment)
    root_point = wing.RootRib.Placement.Base
    sketches = (wing.PathSketch, wing.LeadingEdgeSketch, wing.TrailingEdgeSketch)
    doc = wing.Document

    # refuse before touching anything: every sketch must have straight segments here
    for sketch in sketches:
        edges = orientedSegments(sketch.Shape, root_point)
        if segment + 1 >= len(edges):
            raise SplitError("%s has %d segment(s): the wing sketches and the panels disagree" % (sketch.Label, len(edges)))
        for index in (segment, segment + 1):
            kind = type(sketch.Geometry[_geometry_matching(sketch, edges[index])]).__name__
            if kind != "LineSegment":
                raise SplitError(
                    "%s: segment %d is a %s: only straight edges can be merged (redraw the "
                    "planform afterwards with the Planform shape command)" % (sketch.Label, index, kind)
                )

    start = wing.RootRib if previous is None else previous.Ribs[-1]
    old_tip = panel.Ribs[-1]
    own_ribs = list(panel.Ribs)
    for p in panels:
        p.Proxy._suspended = True  # no rebuild while the wing is restructured
    # the removed panel stays in the document until the caller removes it: it must not rebuild
    # (it would create new ribs nobody owns) when the document is recomputed below
    panel.Proxy._deleting = True
    try:
        for sketch in sketches:
            _mergeSegment(sketch, segment, root_point)
        keeps_own_root = (
            "OwnRootRib" in following.PropertiesList
            and following.OwnRootRib is not None
            and not following.RootRibShared
        )
        if not keeps_own_root:
            following.Base = start
        if "PreviousPanel" in following.PropertiesList:
            following.PreviousPanel = previous
        if previous is None and "RootIncidence" in panel.PropertiesList and "RootIncidence" in following.PropertiesList:
            following.RootIncidence = panel.RootIncidence  # the next panel becomes the first: it keeps the incidence
        following.Ribs = [r for r in following.Ribs if r is not old_tip]
        for p in panels:
            if int(p.Segment) > segment:
                p.Segment = int(p.Segment) - 1
        wing.WingPanels = [p for p in panels if p is not panel]
        # the removed panel lets go of its ribs, then the ones only it used are deleted
        panel.Ribs = []
        if "OwnRootRib" in panel.PropertiesList:
            panel.OwnRootRib = None
        panel.Base = start
        for rib in own_ribs:
            if rib is start or rib is wing.RootRib:
                continue
            if any(rib is other.Base or rib in other.Ribs for other in wing.WingPanels):
                continue
            doc.removeObject(rib.Name)
    finally:
        for p in panels:
            p.Proxy._suspended = False
    # the absorbing panel is rebuilt from its new root; its tip rib stays the same object
    tip = following.Ribs[-1] if following.Ribs else None
    if tip is not None:
        following.Ribs = [r for r in following.Ribs if r is not tip]
    following.Proxy.deleteAllRib(following)
    if tip is not None:
        following.Proxy._keptRibs = list(getattr(following.Proxy, "_keptRibs", [])) + [tip]
    following.Proxy.execute(following, False)
    doc.recompute()
    if getattr(wing, "StructureElements", None):
        from airplanedesign.modules.airPlaneStructure.structure import syncWing

        syncWing(wing)
    return following


def insertPanel(panel, fraction=0.5):
    """The work of the menu command: ``splitPanel`` as ONE undo step (it used to leave none: *Insert a panel* could not be undone)."""
    with undoStep(panel.Document, translate("UndoStep", "Insert a panel")):
        return splitPanel(panel, fraction)


class CommandSplitPanel:
    "Menu command: cut the selected wing panel in two."

    def GetResources(self):
        return {
            "Pixmap": os.path.join(smWB_icons_path, "panel.png"),
            "MenuText": QT_TRANSLATE_NOOP("airPlaneDesignSplitPanel", "Insert a panel (cut the selected panel in two)"),
            "ToolTip": QT_TRANSLATE_NOOP("airPlaneDesignSplitPanel", "Cut the selected wing panel in the middle: one more panel, one "
            "more rib, the wing keeps its shape; move the junction in the wing sketches"),
        }

    def IsActive(self):
        return FreeCAD.ActiveDocument is not None

    def Activated(self):
        selection = FreeCADGui.Selection.getSelectionEx()
        panel = selection[0].Object if len(selection) == 1 else None
        if panel is None or not hasattr(panel, "Segment"):
            FreeCAD.Console.PrintError("Insert a panel: select one wing panel\n")
            return
        try:
            new = insertPanel(panel)
        except SplitError as exc:
            FreeCAD.Console.PrintError("Insert a panel: %s\n" % exc)
            return
        FreeCAD.Console.PrintMessage(
            "Insert a panel: %s cut in two, new panel %s\n" % (panel.Label, new.Label)
        )


if FreeCAD.GuiUp:
    from airplanedesign.live import register

    register("airPlaneDesignSplitPanel", CommandSplitPanel())
