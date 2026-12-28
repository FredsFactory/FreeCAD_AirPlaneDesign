"""Spars (longerons): a strip or a tube running along the span at a chosen chord
position, cutting the ribs it crosses.

Two objects, to keep the dependencies acyclic:

* ``WingSpar`` -- the *definition* (parameters only, no link to any rib). The ribs
  list it in ``Cutouts`` and ask it for its section in their own frame.
* ``WingSparBody`` -- the solid. It links the definition and the ribs it runs
  through (so it is recomputed after them) and lofts the sections between them.
"""

__title__ = "FreeCAD airPlaneStructure - spar"

import math

import FreeCAD
import Part

from .view import attachView
from . import orientation as OR

from airplanedesign.core import profile as core

KINDS = ("strip", "tube")


def _mean_line_z(coordinates, x):
    """Height of the mean line of a profile (unit chord, ``Coordinates`` of a rib) at ``x``."""
    pts = [(v.x, v.z) for v in coordinates]
    i = min(range(len(pts)), key=lambda k: pts[k][0])
    upper, lower = sorted(pts[: i + 1]), sorted(pts[i:])
    ux, uz = [p[0] for p in upper], [p[1] for p in upper]
    lx, lz = [p[0] for p in lower], [p[1] for p in lower]
    return (core._interp(ux, uz, x) + core._interp(lx, lz, x)) / 2.0


ZMODES = ("meanline", "free", "top", "bottom")


def _addZProperties(obj, mode="meanline", offset=0.0):
    obj.addProperty("App::PropertyEnumeration", "ZMode", "Spar", "Height of the spar in the profile: centred on the mean line, free (centre above the mean line), or flush with the top or the bottom surface")
    obj.ZMode = list(ZMODES)
    obj.ZMode = mode
    obj.addProperty("App::PropertyDistance", "ZOffset", "Spar", "free: height of the centre above the mean line (mm, may be negative); top / bottom: how far the spar is inside the surface (0 = flush)").ZOffset = offset


def _z_limits(coordinates, x):
    """Lower and upper surface heights of a profile (unit chord) at ``x``."""
    pts = [(v.x, v.z) for v in coordinates]
    i = min(range(len(pts)), key=lambda k: pts[k][0])
    upper, lower = sorted(pts[: i + 1]), sorted(pts[i:])
    lo = core._interp([p[0] for p in lower], [p[1] for p in lower], x)
    hi = core._interp([p[0] for p in upper], [p[1] for p in upper], x)
    return min(lo, hi), max(lo, hi)


class WingSpar:
    """Proxy of the ``WingSpar`` definition."""

    def __init__(self, obj, kind="strip", y_start=0.0, y_end=100.0, start_chord=30.0, end_chord=30.0,
                 width=6.0, height=4.0, wall=0.0, clearance=0.0, z_mode="meanline", z_offset=0.0,
                 orientation=None, position=0.0, root_x=0.0):
        obj.Proxy = self
        obj.addProperty("App::PropertyEnumeration", "Kind", "Spar", "Strip (rectangle) or tube")
        obj.Kind = list(KINDS)
        obj.Kind = kind
        obj.addProperty("App::PropertyLength", "YStart", "Spar", "Span position where the spar starts (mm, along Y)").YStart = y_start
        obj.addProperty("App::PropertyLength", "YEnd", "Spar", "Span position where the spar ends (mm, along Y)").YEnd = y_end
        obj.addProperty("App::PropertyFloat", "StartChord", "Spar", "Chord position at the start of the spar (% of the chord)").StartChord = start_chord
        obj.addProperty("App::PropertyFloat", "EndChord", "Spar", "Chord position at the end of the spar (% of the chord)").EndChord = end_chord
        obj.addProperty("App::PropertyLength", "Width", "Spar", "Size along the chord (strip) or outer diameter (tube), mm").Width = width
        obj.addProperty("App::PropertyLength", "Height", "Spar", "Size across the profile (strip), mm").Height = height
        obj.addProperty("App::PropertyLength", "Wall", "Spar", "Wall of a tube (0 = a solid rod), mm").Wall = wall
        obj.addProperty("App::PropertyLength", "Clearance", "Spar", "Extra room cut in the ribs around the spar, mm").Clearance = clearance
        _addZProperties(obj, z_mode, z_offset)
        OR.addOrientationProperties(obj, orientation, position, root_x)

    def onDocumentRestored(self, obj):
        if "ZMode" not in obj.PropertiesList:  # a spar saved before the height could be chosen
            _addZProperties(obj)
        OR.addLegacyOrientation(obj)  # a spar saved before the orientation could be chosen: a % of the chord

    def execute(self, obj):
        pass  # parameters only

    def onChanged(self, obj, prop):
        doc = obj.Document
        if prop not in ("YStart", "YEnd") or doc is None or doc.Restoring or doc.Transacting:
            return
        wing = getattr(obj, "OwningWing", None)
        if wing is None:
            # Spars saved before OwningWing was added can be found via the wing's link.
            wing = next((o for o in obj.InList if "StructureElements" in o.PropertiesList), None)
        if wing is None:
            return
        from .structure import bodyOf, setRibCutout

        covered = []
        for rib in ribsOfWing(wing):
            inside = self.covers(obj, rib.Placement.Base.y)
            setRibCutout(rib, obj, inside)
            if inside:
                covered.append(rib)
        body = bodyOf(wing, obj)
        if body is not None and list(body.Ribs) != covered:
            body.Ribs = covered

    # ---- geometry shared by the cut-outs and the body
    def chordPosition(self, obj, y):
        """Chord position (% of the chord) of the spar at span ``y``."""
        span = float(obj.YEnd) - float(obj.YStart)
        t = 0.0 if span == 0 else min(1.0, max(0.0, (y - float(obj.YStart)) / span))
        return obj.StartChord + (obj.EndChord - obj.StartChord) * t

    def covers(self, obj, y, tolerance=1e-6):
        return float(obj.YStart) - tolerance <= y <= float(obj.YEnd) + tolerance

    def halfHeight(self, obj):
        """Half of the size of the spar across the profile."""
        return (float(obj.Width) if obj.Kind == "tube" else float(obj.Height)) / 2.0

    def centreHeight(self, obj, rib, fraction):
        """Height of the centre of the spar in the rib's own frame, from ``ZMode``."""
        coords = rib.Coordinates
        if not len(coords):
            return 0.0
        chord = float(rib.Chord)
        mode = getattr(obj, "ZMode", "meanline")
        offset = float(getattr(obj, "ZOffset", 0.0))
        if mode == "top":
            return _z_limits(coords, fraction)[1] * chord - offset - self.halfHeight(obj)
        if mode == "bottom":
            return _z_limits(coords, fraction)[0] * chord + offset + self.halfHeight(obj)
        mean = _mean_line_z(coords, fraction) * chord
        return mean + offset if mode == "free" else mean

    def localX(self, obj, rib):
        """X of the centre of the spar in the rib's own frame, from its ``Orientation``."""
        return OR.localX(obj, rib, self.chordPosition(obj, rib.Placement.Base.y))

    def _outline(self, obj, rib, grow=0.0):
        """Closed outline (list of local points) of the spar in the rib's own frame."""
        chord = float(rib.Chord)
        cx = self.localX(obj, rib)
        zc = self.centreHeight(obj, rib, OR.fractionOf(cx, rib))
        w = float(obj.Width) + 2 * grow
        if obj.Kind == "tube":
            r = w / 2.0
            return [(cx + r * math.cos(a), zc + r * math.sin(a)) for a in [2 * math.pi * k / 48 for k in range(48)]]
        h = float(obj.Height) + 2 * grow
        return [(cx - w / 2, zc - h / 2), (cx + w / 2, zc - h / 2), (cx + w / 2, zc + h / 2), (cx - w / 2, zc + h / 2)]

    def ribSection(self, obj, rib):
        """The section the rib must subtract (spar + clearance), in the rib's own frame;
        nothing if the rib is outside the span range."""
        if not self.covers(obj, rib.Placement.Base.y):
            return []
        pts = [FreeCAD.Vector(x, 0, z) for x, z in self._outline(obj, rib, float(obj.Clearance))]
        return [Part.Face(Part.makePolygon(pts + [pts[0]]))]

    def sectionWire(self, obj, rib, grow=0.0):
        """The outline of the spar in the rib's plane, in global coordinates (a closed wire)."""
        pts = [rib.Placement.multVec(FreeCAD.Vector(x, 0, z)) for x, z in self._outline(obj, rib, grow)]
        return Part.makePolygon(pts + [pts[0]])

    def __getstate__(self):
        return None

    def __setstate__(self, state):
        return None

    def dumps(self):
        return None

    def loads(self, state):
        return None


class WingSparBody:
    """Proxy of the ``WingSparBody`` solid: the spar lofted through the ribs."""

    def __init__(self, obj, spar, ribs):
        obj.Proxy = self
        obj.addProperty("App::PropertyLink", "Spar", "Spar", "The spar definition").Spar = spar
        obj.addProperty("App::PropertyLinkList", "Ribs", "Spar", "The ribs the spar runs through").Ribs = ribs

    def execute(self, obj):
        from .controlSurface import splitMember  # here: controlSurface imports spar

        spar = obj.Spar
        ribs = distinctRibs([r for r in obj.Ribs if spar.Proxy.covers(spar, r.Placement.Base.y)])
        if len(ribs) < 2:
            obj.Shape = Part.Shape()
            return
        outer_wires = [spar.Proxy.sectionWire(spar, r) for r in ribs]
        if spar.Kind == "tube" and float(spar.Wall) > 0:
            # a hollow tube without a boolean (cutting two lofts is slow): the outer and
            # the inner lateral surfaces, closed by an annulus at each end, sewn into a solid
            inner_wires = [spar.Proxy.sectionWire(spar, r, -float(spar.Wall)) for r in ribs]
            faces = list(Part.makeLoft(outer_wires, False, True).Faces)
            for face in Part.makeLoft(inner_wires, False, True).Faces:
                face.reverse()  # the inner surface looks into the hole
                faces.append(face)
            for k in (0, -1):
                ring = Part.Face(Part.Face(outer_wires[k]).cut(Part.Face(inner_wires[k])).Faces[0])
                faces.append(ring)
            shell = Part.Shell(faces)
            shell.sewShape()
            solid = Part.Solid(shell)
            solid.fix(1e-6, 1e-6, 1e-6)
            if solid.Volume < 0:
                solid.reverse()
            obj.Shape = splitMember(obj, spar, solid)
            return
        obj.Shape = splitMember(obj, spar, Part.makeLoft(outer_wires, True, True))

    def __getstate__(self):
        return None

    def __setstate__(self, state):
        return None

    def dumps(self):
        return None

    def loads(self, state):
        return None


def distinctRibs(ribs):
    """``ribs`` sorted along the span without two sections on the same plane: a first panel with a
    dihedral has its own tilted root rib next to the flat ``RootRib`` of the wing (same span
    position); a body lofted through both would be degenerate, so the later one (the panel's) is kept."""
    ordered = sorted(ribs, key=lambda r: r.Placement.Base.y)  # stable: the wing's root rib stays first
    out = []
    for rib in ordered:
        if out and abs(rib.Placement.Base.y - out[-1].Placement.Base.y) < 1e-6:
            out[-1] = rib
        else:
            out.append(rib)
    return out


def ribsOfWing(wing):
    """Every rib of ``wing`` once (junction ribs are shared), root rib included."""
    found = []
    root = getattr(wing, "RootRib", None)
    if root is not None:
        found.append(root)
    for panel in wing.WingPanels:
        for rib in getattr(panel, "Ribs", None) or []:  # an older panel holds no rib list
            if rib not in found:
                found.append(rib)
    return found


DEFAULT_SPAR_SIZE = 5.0  # mm: a new strip spar is a square of 5 x 5 mm
DEFAULT_SPAR_ORIENTATION = "chord"  # what a new spar gets (roadmap: structure defaults)


def makeSpar(wing, kind="strip", y_start=None, y_end=None, start_chord=30.0, end_chord=30.0, width=DEFAULT_SPAR_SIZE,
             height=DEFAULT_SPAR_SIZE, wall=0.0, clearance=0.0, name="WingSpar", z_mode="meanline", z_offset=0.0,
             orientation=DEFAULT_SPAR_ORIENTATION):
    """Create a spar on ``wing`` between the spans ``y_start`` and ``y_end`` (the whole
    wing by default): the definition, its body, and ``Cutouts`` on every rib in range.
    Returns the definition."""
    doc = wing.Document
    position, root_x = OR.rootReference(wing, start_chord)  # refuses a wing without root rib, before anything is made
    ribs = ribsOfWing(wing)
    ys = [r.Placement.Base.y for r in ribs]
    y_start = min(ys) if y_start is None else y_start
    y_end = max(ys) if y_end is None else y_end
    spar = doc.addObject("Part::FeaturePython", name)
    attachView(spar)
    WingSpar(spar, kind, y_start, y_end, start_chord, end_chord, width, height, wall, clearance, z_mode, z_offset,
             orientation, position, root_x)
    covered = [r for r in ribs if spar.Proxy.covers(spar, r.Placement.Base.y)]
    for rib in covered:
        rib.Cutouts = list(rib.Cutouts) + [spar]
    body = doc.addObject("Part::FeaturePython", name + "Body")
    attachView(body)
    WingSparBody(body, spar, covered)
    # A reverse link to the wing must not create a recompute dependency cycle.
    spar.addProperty("App::PropertyLinkHidden", "OwningWing", "Spar", "Wing whose ribs the spar may cover")
    spar.OwningWing = wing
    spar.setEditorMode("OwningWing", 2)
    return spar
