"""The files of a traditional build (roadmap 8.6.6): 1:1 DXF drawings of the flat parts of a surface and a list of what to cut.

* ribs, with their holes and notches, and their building tabs when they were made (the cut line between rib and tab is on MARK);
* the ribs of the control surfaces and the ribs added at the ends of their openings;
* combs and strip spars, seen from the front and unrolled along their length; rods and tubes are only listed.

Every outline is moved out by half the width of the cut (``CutWidth``), so that the part has its true size. A half surface is modelled: for a
symmetric surface the list asks for two of each part (a flat part turned over is the part of the other half)."""

__title__ = "AirPlaneDesign - manufacturing files"

import bisect
import math
import os

import FreeCAD
import Part

from freecad.AirPlaneDesign.i18n import translate
from freecad.AirPlaneDesign.modules.airPlaneStructure import structure as ST
from freecad.AirPlaneDesign.modules.airPlaneStructure.spar import distinctRibs, ribsOfWing

from . import buildingTabs as BT
from . import dxf
from . import manufacturing as MF

SHEET_WIDTH = 1000.0  # mm: the parts of a drawing are laid out in rows no wider than this
GAP = 8.0  # mm between two parts
TEXT_HEIGHT = 4.0
TOLERANCE = 0.02  # mm: curves are drawn as polylines this close to them


def _face(wires):
    """The face (with holes) bounded by closed ``wires`` of the plane XY."""
    return Part.makeFace(wires, "Part::FaceMakerBullseye")


def _wire(points):
    clean = [points[0]]
    for p in points[1:]:
        if (p - clean[-1]).Length > 1e-4:
            clean.append(p)
    if (clean[0] - clean[-1]).Length <= 1e-4:
        clean.pop()
    return Part.makePolygon(clean + clean[:1]) if len(clean) >= 3 else None


def _flatten(face, mapping):
    """``face`` redrawn in the plane XY, each point of its wires through ``mapping(point) -> (u, v)``."""
    wires = []
    for wire in face.Wires:
        points = []
        for edge in Part.__sortEdges__(wire.Edges):
            if type(edge.Curve).__name__ in ("Line", "LineSegment"):
                part = [v.Point for v in edge.Vertexes]
            else:
                part = edge.discretize(Deflection=TOLERANCE)
            if points and (part[-1] - points[-1]).Length < (part[0] - points[-1]).Length:
                part = part[::-1]
            elif not points and len(wire.Edges) > 1:
                second = Part.__sortEdges__(wire.Edges)[1].Vertexes
                if min((part[0] - v.Point).Length for v in second) < min((part[-1] - v.Point).Length for v in second):
                    part = part[::-1]
            points += part
        flat = _wire([FreeCAD.Vector(*mapping(p), 0) for p in points])
        if flat is not None:
            wires.append(flat)
    return _face(wires) if wires else None


def _union(faces):
    faces = [face for f in faces if f is not None for face in f.Faces]  # a flattened side may be several faces
    if not faces:
        return []
    if len(faces) == 1:
        return faces
    return faces[0].fuse(faces[1:]).removeSplitter().Faces


def _sides(shape, axis):
    """For each solid of ``shape`` (or each face when it has none) its largest face square to ``axis``."""
    groups = [s.Faces for s in shape.Solids] if shape.Solids else [[f] for f in shape.Faces]
    out = []
    for faces in groups:
        square = [f for f in faces if abs(f.normalAt(*f.Surface.parameter(f.CenterOfMass)).dot(axis)) > 0.99]
        if square:
            out.append(max(square, key=lambda f: f.Area))
    return out


def _compensate(face, half):
    """``face`` with its outer outline moved out by ``half`` and its holes in by the same: what to cut to keep the size."""
    if half <= 0:
        return face
    outer = face.OuterWire
    try:
        grown = Part.Face(outer).makeOffset2D(half, join=2)
        for hole in face.Wires:
            if not hole.isSame(outer):
                grown = grown.cut(Part.Face(hole).makeOffset2D(-half, join=2))
        return max(grown.Faces, key=lambda f: f.Area)
    except Exception as error:  # noqa: BLE001 - a part drawn at its nominal size is better than no part, but it is said
        FreeCAD.Console.PrintWarning(translate("Manufacturing", "a part could not be widened by the cut: it is drawn at its nominal size (%s)\n") % error)
        return face


def _openings(rib, top):
    """Rectangles (rib frame, XY) to take out of a tab: under each spar or comb that comes through the lower surface there, the notch of the
    rib goes on through the tab, so that it can still be slid in. ``top``: the points of the lower surface above the tab."""
    out = []
    bottom = min(z for _x, z in top)
    for element in getattr(rib, "Cutouts", None) or []:
        if type(element.Proxy).__name__ not in ("WingSpar", "WingComb"):
            continue
        for face in element.Proxy.ribSection(element, rib):
            box = face.BoundBox
            if box.XMax <= top[0][0] or box.XMin >= top[-1][0]:
                continue
            x = min(max((box.XMin + box.XMax) / 2.0, top[0][0]), top[-1][0])
            surface = min(top, key=lambda p: abs(p[0] - x))[1]
            if box.ZMin > surface + 0.5:  # it stays inside the profile
                continue
            x0, x1, z0, z1 = box.XMin, box.XMax, bottom - 1000.0, surface + 0.5
            points = [FreeCAD.Vector(px, pz, 0) for px, pz in ((x0, z0), (x1, z0), (x1, z1), (x0, z1))]
            out.append(Part.Face(Part.makePolygon(points + points[:1])))
    return out


def ribParts(wing):
    """``[(name, [faces], [marks]), ...]`` for the ribs of ``wing``, in their own frame: x along the chord, y up."""
    withTabs = BT.tabsOf(wing) is not None
    owner = {}  # rib name -> panel number (the inner one for a junction rib), 1 based
    for number, panel in enumerate(wing.WingPanels, 1):
        for rib in panel.Ribs:
            owner.setdefault(rib.Name, number)
    legs = {}
    if withTabs:
        where, width = BT.positions(wing), float(wing.TabWidth)
        for number, panel in enumerate(wing.WingPanels, 1):
            made = BT.panelTabs(wing, panel)
            if made is None:
                continue
            normal, level = made[0], made[1]
            for rib in distinctRibs(panel.Ribs):
                if owner[rib.Name] != number or not len(rib.Coordinates):
                    continue
                across = normal.dot(rib.Placement.Rotation.multVec(FreeCAD.Vector(0, 0, 1)))
                along = normal.dot(rib.Placement.Rotation.multVec(FreeCAD.Vector(1, 0, 0)))
                start = normal.dot(rib.Placement.Base)
                for percent in where:
                    top = BT._lower(rib, width, percent)
                    foot = [(x, (level - start - x * along) / across) for x in (top[0][0], top[-1][0])]
                    # a little into the profile, so that the tab and the rib make one outline
                    outline = [FreeCAD.Vector(x, z, 0) for x, z in foot + [(x, z + 0.3) for x, z in top[::-1]]]
                    leg = _face([_wire(outline)])
                    for slot in _openings(rib, top):
                        leg = leg.cut(slot)
                    legs.setdefault(rib.Name, []).extend((face, []) for face in leg.Faces)
                    legs[rib.Name].append((None, [(x, z) for x, z in top]))
    out, count = [], {}
    for rib in distinctRibs(ribsOfWing(wing)):
        number = owner.get(rib.Name, 1)
        inverse = rib.Placement.inverse()

        def local(p, inverse=inverse):
            q = inverse.multVec(p)
            return q.x, q.z

        axis = rib.Placement.Rotation.multVec(FreeCAD.Vector(0, 1, 0))
        faces = [_flatten(f, local) for f in _sides(rib.Shape, axis)]
        tabs = legs.get(rib.Name, [])
        faces = _union(faces + [t[0] for t in tabs])  # (a None is left out)
        if faces:
            count[number] = count.get(number, 0) + 1
            out.append((MF.partName(wing, "rib", count[number], panel=number), faces, [t[1] for t in tabs if t[1]]))
    return out


def surfaceRibParts(wing):
    """The ribs of the control surfaces and the ribs added at the ends of their openings."""
    out = []
    Y = FreeCAD.Vector(0, 1, 0)
    for definition in ST.elements(wing):
        for body in ST.bodiesOf(wing, definition):
            if getattr(body, "Part", "") in ("ribs", "closing"):
                what = definition.Label + ("_rib" if body.Part == "ribs" else "_end")
                for number, face in enumerate(_sides(body.Shape, Y), 1):
                    out.append((MF.partName(wing, what, number), _union([_flatten(face, lambda p: (p.x, p.z))]), []))
    return out


def _unroller(ribs, chordwise):
    """``mapping(point) -> (length along the line of the element, height)``; ``chordwise(rib)`` is where the element passes a rib (rib frame)."""
    line = [rib.Placement.multVec(FreeCAD.Vector(chordwise(rib), 0, 0)) for rib in distinctRibs(ribs)]
    ys, lengths = [p.y for p in line], [0.0]
    for a, b in zip(line, line[1:]):
        lengths.append(lengths[-1] + math.hypot(b.x - a.x, b.y - a.y))

    def mapping(p):
        i = min(max(bisect.bisect_right(ys, p.y) - 1, 0), len(ys) - 2)
        return lengths[i] + (p.y - ys[i]) / (ys[i + 1] - ys[i]) * (lengths[i + 1] - lengths[i]), p.z

    return mapping


def stripParts(wing, kind):
    """The combs (``kind`` "WingComb") or the strip spars ("WingSpar"), seen from the front and unrolled."""
    out = []
    for definition in ST.elements(wing):
        if type(definition.Proxy).__name__ != kind or (kind == "WingSpar" and definition.Kind == "tube"):
            continue
        body = ST.bodyOf(wing, definition)
        if body is None or body.Shape.isNull():
            continue
        ribs = distinctRibs([r for r in body.Ribs if definition.Proxy.covers(definition, r.Placement.Base.y)])
        if len(ribs) < 2:
            continue
        if kind == "WingComb":
            mapping = _unroller(ribs, lambda rib, d=definition: d.Proxy._frame(d, rib)[0])
        else:
            mapping = _unroller(ribs, lambda rib, d=definition: d.Proxy.localX(d, rib))
        number = 0
        # one solid per bay, joined again here; a comb split on purpose keeps its parts (their teeth would otherwise be merged)
        groups = body.Shape.SubShapes if list(getattr(definition, "SplitAt", None) or []) else [body.Shape]
        for group in groups:
            front = [f for f in group.Faces if f.normalAt(*f.Surface.parameter(f.CenterOfMass)).x < -0.7]
            for face in _union([_flatten(f, mapping) for f in front]):
                number += 1
                out.append((MF.partName(wing, definition.Label, number), [face], []))
    return out


def rods(wing):
    """``[(name, what), ...]`` of the round stock: tube spars and wing keys, cut to length, not drawn."""
    out = []
    for definition in ST.elements(wing):
        kind = type(definition.Proxy).__name__
        if kind == "WingSpar" and definition.Kind == "tube":
            body = ST.bodyOf(wing, definition)
            length = body.Shape.BoundBox.YLength if body is not None else float(definition.YEnd) - float(definition.YStart)
            out.append((MF.partName(wing, definition.Label), "tube %.1f mm, wall %.1f mm, length %.0f mm" % (float(definition.Width), float(definition.Wall), length)))
        elif kind == "WingKey":
            out.append((MF.partName(wing, definition.Label), "rod %.1f mm, length %.0f mm" % (float(definition.Diameter), float(definition.Length))))
    return out


def layout(parts, half):
    """``(polylines, texts)`` of ``parts`` widened by ``half`` and laid out in rows."""
    polylines, texts = [], []
    x = y = row = 0.0
    for name, faces, marks in parts:
        wide = [_compensate(f, half) for f in faces]
        box = Part.makeCompound(wide).BoundBox
        room = max(box.XLength, 0.7 * TEXT_HEIGHT * len(name))  # a small part takes the room of its label, so that labels do not overlap
        if x > 0 and x + room > SHEET_WIDTH:
            x, y, row = 0.0, y + row + GAP + TEXT_HEIGHT, 0.0
        dx, dy = x - box.XMin, y - box.YMin
        for face in wide:
            for wire in face.Wires:
                points = []
                for edge in Part.__sortEdges__(wire.Edges):
                    part = [v.Point for v in edge.Vertexes] if type(edge.Curve).__name__ in ("Line", "LineSegment") else edge.discretize(Deflection=TOLERANCE)
                    if points and (part[-1] - points[-1]).Length < (part[0] - points[-1]).Length:
                        part = part[::-1]
                    points += part[1:] if points and (part[0] - points[-1]).Length < 1e-4 else part
                polylines.append(("CUT", [(p.x + dx, p.y + dy) for p in points], True))
        polylines += [("MARK", [(px + dx, pz + dy) for px, pz in mark], False) for mark in marks]
        texts.append(("TEXT", x, y + box.YLength + 1.0, TEXT_HEIGHT, name))
        x += room + GAP
        row = max(row, box.YLength)
    return polylines, texts


def exportParts(wing):
    """Write the files of ``wing`` in its export folder; returns their paths. ``ValueError`` when nothing can be written."""
    if MF.method(wing) != "traditional":
        raise ValueError(translate("Manufacturing", "the DXF files are for the traditional build"))
    folder = MF.exportFolder(wing)
    half = float(wing.CutWidth) / 2.0
    drawings = (("ribs", ribParts(wing)), ("surface_ribs", surfaceRibParts(wing)), ("combs", stripParts(wing, "WingComb")), ("spars", stripParts(wing, "WingSpar")))
    try:
        os.makedirs(folder, exist_ok=True)
        written = []
        symmetric = bool(getattr(wing, "Symmetric", True)) and str(getattr(wing, "Role", "wing")) != "fin"
        listing = ["%s - quantity of each: %d%s" % (wing.Label, 2 if symmetric else 1, " (both halves)" if symmetric else "")]
        for what, parts in drawings:
            if not parts:
                continue
            path = os.path.join(folder, MF.partName(wing, what) + ".dxf")
            with open(path, "w", encoding="ascii") as stream:
                stream.write(dxf.document(*layout(parts, half)))
            written.append(path)
            listing += ["", os.path.basename(path)] + ["  " + name for name, _faces, _marks in parts]
        stock = rods(wing)
        if stock:
            listing += ["", "to cut to length"] + ["  %s: %s" % item for item in stock]
        path = os.path.join(folder, MF.partName(wing, "parts") + ".txt")
        with open(path, "w", encoding="utf-8") as stream:
            stream.write("\n".join(listing) + "\n")
        written.append(path)
    except OSError as error:
        raise ValueError(translate("Manufacturing", "the files could not be written: %s") % error)
    return written
