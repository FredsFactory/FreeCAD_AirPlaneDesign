"""Edit ONE wing panel by its numbers (roadmap 8.1.4): the model of the dock's fields, with no interface.

The numbers of a panel are the ones of a row of the wizard table, read from the three wing sketches (path, leading edge, trailing edge; one
segment per panel, joined at the junctions):

* ``root_chord``  trailing-edge X minus leading-edge X at the root of the panel (the first panel's own; the others start where the previous
  panel ends, so their root chord is the previous panel's tip chord);
* ``tip_chord``   the same at the tip;
* ``span``        length along the span (Y of the edges, X of the path);
* ``sweep``       how far the leading edge moves backwards (X) from root to tip;
* ``dihedral``    how far the tip rises (Y of the path) above the root, in mm;

and the properties of the panel: ``twist`` (``TipTwist``), ``ribs`` (``IntermediateRibs``), ``thickness`` (``RibThickness``), and ``profile``
(the airfoil of its ribs, a NACA code).

**What moves with an edit.** A span, a sweep or a dihedral moves the tip of the panel and **everything after it follows rigidly** (the later
panels keep their own span, sweep, dihedral and chords: the wing grows, it is not squeezed). A tip chord moves the junction only (the next
panel's root chord is that chord, its tip stays where it is). Only straight edges are edited: a panel of an elliptic planform (arcs) says so.

None of these functions opens a transaction: the caller wraps the edit in ``undoStep`` (``freecad/AirPlaneDesign/undo.py``), so that one edit, with the
ribs the recompute deletes and recreates, is one Undo step (measured in ``docs/SPIKE_8.1.4_UNDO.md``)."""

from freecad.AirPlaneDesign.i18n import QT_TRANSLATE_NOOP, translate

from .edgeFeature import _geometry_matching
from .panelGeometry import orientedSegments
from .panelSplit import _pointPos

GEOMETRY = ("root_chord", "tip_chord", "span", "sweep", "dihedral")
PROPERTIES = ("twist", "ribs", "thickness")
FIELDS = GEOMETRY + PROPERTIES + ("profile",)
LIMITS = {"root_chord": (1.0, 5000.0), "tip_chord": (1.0, 5000.0), "span": (1.0, 20000.0), "sweep": (-5000.0, 5000.0), "dihedral": (-5000.0, 5000.0),
          "twist": (-45.0, 45.0), "ribs": (0, 200), "thickness": (0.0, 20.0)}
LABELS = {
    "root_chord": QT_TRANSLATE_NOOP("PanelEdit", "Root chord"),
    "tip_chord": QT_TRANSLATE_NOOP("PanelEdit", "Tip chord"),
    "span": QT_TRANSLATE_NOOP("PanelEdit", "Span"),
    "sweep": QT_TRANSLATE_NOOP("PanelEdit", "Sweep"),
    "dihedral": QT_TRANSLATE_NOOP("PanelEdit", "Dihedral"),
    "twist": QT_TRANSLATE_NOOP("PanelEdit", "Twist at the tip"),
    "ribs": QT_TRANSLATE_NOOP("PanelEdit", "Intermediate ribs"),
    "thickness": QT_TRANSLATE_NOOP("PanelEdit", "Rib thickness"),
    "profile": QT_TRANSLATE_NOOP("PanelEdit", "Profile"),
}
EDGES = ("le", "te", "path")


class PanelEditError(Exception):
    """The edit cannot be done (the reason is the message); nothing was changed."""


def _sketches(wing):
    sketches = {"le": getattr(wing, "LeadingEdgeSketch", None), "te": getattr(wing, "TrailingEdgeSketch", None), "path": getattr(wing, "PathSketch", None)}
    if any(s is None for s in sketches.values()):
        raise PanelEditError(translate("PanelEdit", "%s does not hold its edges in single sketches (convert it first)") % wing.Label)
    return sketches


def _segments(wing, keys=None):
    """For each edge (only ``keys`` when given), the segments root to tip as ``(sketch, geo_index, start_pos, end_pos)``; raises if one is not a
    straight line."""
    from freecad.AirPlaneDesign.modules.airPlaneRib.ribProfile import wingRoot

    root = wingRoot(wing)
    if root is None:
        raise PanelEditError(translate("PanelEdit", "%s has no rib list: it was made with an older release (convert it first)") % wing.Label)
    out = {}
    for key, sketch in _sketches(wing).items():
        if keys is not None and key not in keys:
            continue
        if key != "path" and not sketch.Placement.isIdentity():  # the path sketch is turned on purpose: its local X is the span, its local Y the rise
            raise PanelEditError(translate("PanelEdit", "%s is not in the XY plane") % sketch.Label)
        segs = []
        for edge in orientedSegments(sketch.Shape, root.Placement.Base):
            geo = _geometry_matching(sketch, edge)
            if type(sketch.Geometry[geo]).__name__ != "LineSegment":
                raise PanelEditError(translate("PanelEdit", "the edges of %s are curved (an elliptic planform): change the planform instead") % wing.Label)
            start = _pointPos(sketch, geo, sketch.Placement.inverse().multVec(edge.valueAt(edge.FirstParameter)))
            end = _pointPos(sketch, geo, sketch.Placement.inverse().multVec(edge.valueAt(edge.LastParameter)))
            segs.append((sketch, geo, start, end))
        out[key] = segs
    counts = {len(v) for v in out.values()}
    if len(counts) != 1 or counts.pop() != len(list(wing.WingPanels)):
        raise PanelEditError(translate("PanelEdit", "the sketches of %s do not hold one segment per panel (rebuild them first)") % wing.Label)
    return out


def _pt(segment, which):
    sketch, geo, start, end = segment
    return sketch.getPoint(geo, start if which == "start" else end)


def index(wing, panel):
    panels = list(wing.WingPanels)
    if panel not in panels:
        raise PanelEditError(translate("PanelEdit", "%s is not a panel of %s") % (panel.Label, wing.Label))
    return panels.index(panel)


def editableGeometry(wing):
    """``(True, None)`` when the numbers of the panels can be edited, else ``(False, reason)``."""
    try:
        _segments(wing)
    except PanelEditError as exc:
        return False, str(exc)
    return True, None


def dihedralEditable(wing):
    """``(True, None)`` when the dihedral of the panels can be edited, else ``(False, reason)``: it only needs the path sketch to be straight,
    so it still works on a wing whose leading and trailing edges are elliptic."""
    try:
        _segments(wing, ("path",))
    except PanelEditError as exc:
        return False, str(exc)
    return True, None


def dihedralOf(wing, panel):
    """The dihedral of ``panel`` (the rise of its path segment), read from the path sketch alone."""
    segs = _segments(wing, ("path",))
    i = index(wing, panel)
    return _pt(segs["path"][i], "end").y - _pt(segs["path"][i], "start").y


def _setDihedral(wing, panel, value):
    """The dihedral of ``panel`` becomes ``value``; the tip of the panel and, rigidly, everything after it rise or fall. Only the path sketch is
    read and moved: the leading and trailing edges can be curved."""
    segs = _segments(wing, ("path",))
    i = index(wing, panel)
    delta = value - dihedralOf(wing, panel)
    if abs(delta) < 1e-9:
        return False
    for j in range(i, len(segs["path"])):
        _move(segs["path"][j], "end", dy=delta)
    sketch = segs["path"][0][0]
    if sketch.solve() != 0:
        raise PanelEditError(translate("PanelEdit", "the sketch %s cannot be solved with this value") % sketch.Label)
    sketch.recompute()
    return True


def geometryOf(wing, panel):
    """The five geometry numbers of ``panel`` (a dict), read from the sketches."""
    segs = _segments(wing)
    i = index(wing, panel)
    le0, le1 = _pt(segs["le"][i], "start"), _pt(segs["le"][i], "end")
    te0, te1 = _pt(segs["te"][i], "start"), _pt(segs["te"][i], "end")
    p0, p1 = _pt(segs["path"][i], "start"), _pt(segs["path"][i], "end")
    return {"root_chord": te0.x - le0.x, "tip_chord": te1.x - le1.x, "span": le1.y - le0.y, "sweep": le1.x - le0.x, "dihedral": p1.y - p0.y}


def check(field, value):
    """Raise ``PanelEditError`` when ``value`` is out of the range of ``field``."""
    low, high = LIMITS[field]
    if not low <= value <= high:
        raise PanelEditError(translate("PanelEdit", "%s must be between %g and %g") % (translate("PanelEdit", LABELS[field]), low, high))


def _move(segment, which, dx=0.0, dy=0.0):
    sketch, geo, start, end = segment
    pos = start if which == "start" else end
    p = sketch.getPoint(geo, pos)
    sketch.moveGeometry(geo, pos, type(p)(p.x + dx, p.y + dy, 0))


def setGeometry(wing, panel, field, value):
    """Give ``panel`` the number ``value`` for ``field`` (one of ``GEOMETRY``); see the module text for what follows. The sketches are
    solved and recomputed; the caller recomputes the document inside its undo step. Returns True when something changed."""
    value = float(value)
    check(field, value)
    if field == "dihedral":
        return _setDihedral(wing, panel, value)
    segs = _segments(wing)
    i = index(wing, panel)
    n = len(segs["le"])
    if field == "root_chord" and i != 0:
        raise PanelEditError(translate("PanelEdit", "the root chord of a panel is the tip chord of the one before it: edit that one"))
    delta = value - geometryOf(wing, panel)[field]
    if abs(delta) < 1e-9:
        return False
    if field == "tip_chord":
        _move(segs["te"][i], "end", dx=delta)
    elif field == "root_chord":
        _move(segs["te"][0], "start", dx=delta)
    elif field == "span":
        for j in range(i, n):  # the tip of this panel and, rigidly, everything after it
            _move(segs["path"][j], "end", dx=delta)
            _move(segs["le"][j], "end", dy=delta)
            _move(segs["te"][j], "end", dy=delta)
    elif field == "sweep":
        for j in range(i, n):
            _move(segs["le"][j], "end", dx=delta)
            _move(segs["te"][j], "end", dx=delta)
    elif field == "dihedral":
        for j in range(i, n):
            _move(segs["path"][j], "end", dy=delta)
    for sketch in {segs[k][0][0] for k in EDGES}:
        if sketch.solve() != 0:
            raise PanelEditError(translate("PanelEdit", "the sketch %s cannot be solved with this value") % sketch.Label)
        sketch.recompute()
    return True


def cavityWallOf(panel):
    """The wall thickness (mm) of the cavity of ``panel`` (the ``CavityWall`` its cavity outputs were made with), or None for a solid panel or a
    cavity made before the wall was kept."""
    for obj in getattr(panel, "InList", []):
        if "CavityWall" in getattr(obj, "PropertiesList", []) and getattr(obj, "Panel", None) is panel:
            return float(obj.CavityWall)
    return None


def profileSource(rib):
    """The profile of ``rib`` as the wizard reads it in its *Profile* box: ``NACA 2412``, or the path of the ``.dat`` file."""
    naca = str(getattr(rib, "NacaProfil", "") or "").strip()
    return "NACA %s" % naca if naca else str(rib.RibProfil)


def wingProfile(wing):
    """``(text, uniform)``: the profile of the wing as the wizard wants it (``profileSource`` of the root rib) and whether every rib of every
    panel has it. A wing whose ribs differ (a profile set for one panel or one rib in the Wing panel) has no single profile: the wizard has one."""
    from freecad.AirPlaneDesign.modules.airPlaneRib.ribProfile import wingRoot

    root = wingRoot(wing)
    text = profileSource(root if root is not None else list(wing.WingPanels)[0].Ribs[0])
    ribs = {r.Name: r for p in wing.WingPanels for r in p.Ribs}
    return text, all(profileSource(r) == text for r in ribs.values())


def profileOf(panel):
    """The airfoil of the first rib of ``panel``, as the dock shows it (see ``wingDockModel.profileName``)."""
    from .wingDockModel import profileOf as _profileOf

    return _profileOf(panel.Ribs[0])


def setProfile(panel, naca):
    """Give every rib of ``panel`` the NACA code ``naca`` (``ribProfile.apply`` with scope *panel*; its own undo step, joined when one is open)."""
    from freecad.AirPlaneDesign.modules.airPlaneRib import ribProfile as RP

    code = str(naca).strip().lower().replace("naca", "").replace(" ", "")
    if not (code.isdigit() and len(code) in (4, 5)):
        raise PanelEditError(translate("PanelEdit", "a NACA code is 4 or 5 digits (for example 2412), not %r") % naca)
    rib = panel.Ribs[0]
    spec = RP.specOfRib(rib)
    spec["source"], spec["naca"] = "naca", code
    RP.apply(rib, spec, "panel", chord=False)
    return True


def setField(wing, panel, field, value, whole=False):
    """Set ``field`` of ``panel`` (or of every panel of ``wing`` when ``whole``) to ``value``. No transaction (the caller's step). Returns the
    panels changed. ``whole`` skips what makes no sense everywhere (the root chord of a panel that is not the first)."""
    panels = list(wing.WingPanels) if whole else [panel]
    changed = []
    for p in panels:
        if field in GEOMETRY:
            if field == "root_chord" and p is not panels[0] and whole:
                continue
            if setGeometry(wing, p, field, value):
                changed.append(p)
        elif field == "twist":
            check("twist", float(value))
            if abs(float(p.TipTwist) - float(value)) > 1e-9:
                p.TipTwist = float(value)
                changed.append(p)
        elif field == "ribs":
            check("ribs", int(value))
            if int(p.IntermediateRibs) != int(value):
                p.IntermediateRibs = int(value)
                changed.append(p)
        elif field == "thickness":
            check("thickness", float(value))
            if abs(float(p.RibThickness) - float(value)) > 1e-9:
                p.RibThickness = float(value)  # its ribs follow, and keep it when they are rebuilt
                changed.append(p)
        elif field == "profile":
            if setProfile(p, value):
                changed.append(p)
        else:
            raise PanelEditError("unknown field %r" % field)
    return changed


def duplicatePanel(wing, panel):
    """Add at the tip of ``wing`` a panel with the numbers of ``panel`` (span, tip chord, sweep, dihedral, twist, ribs, thickness; its root chord is
    the tip chord of the last panel, shared). ONE undo step. Returns the new panel."""
    from freecad.AirPlaneDesign.undo import undoStep

    from .wpanelCommand import PanelError, addPanel

    values = geometryOf(wing, panel)
    keep = {"twist": float(panel.TipTwist), "ribs": int(panel.IntermediateRibs), "thickness": float(panel.RibThickness)}
    with undoStep(wing.Document, translate("UndoStep", "Duplicate a panel")):
        try:
            new = addPanel(wing)
        except PanelError as exc:
            raise PanelEditError(str(exc))
        for field in ("span", "tip_chord", "sweep", "dihedral"):
            setGeometry(wing, new, field, values[field])
        for field, value in keep.items():
            setField(wing, new, field, value)
    return new


def deletePanel(wing, panel):
    """Remove ``panel`` from ``wing`` as the Delete key does (the next panel absorbs its span; from the tip, its segment goes), as ONE undo
    step. A wing keeps at least one panel. Returns the panel that remains in its place (the next one, or the previous one at the tip)."""
    from freecad.AirPlaneDesign.undo import undoStep

    panels = list(wing.WingPanels)
    i = index(wing, panel)
    if len(panels) < 2:
        raise PanelEditError(translate("PanelEdit", "a wing keeps at least one panel"))
    heir = panels[i + 1] if i + 1 < len(panels) else panels[i - 1]
    with undoStep(wing.Document, translate("UndoStep", "Delete a panel")):
        if not panel.Proxy.prepareRemoval(panel):
            raise PanelEditError(translate("PanelEdit", "%s cannot be removed (see the report view)") % panel.Label)
        wing.Document.removeObject(panel.Name)
    return heir


def rowsOf(wing):
    """The panels of ``wing`` as the rows of the wizard table (``span``, ``root_chord``, ``tip_chord``, ``sweep``, ``dihedral``, ``twist``,
    ``ribs``, ``rib_thickness``; no ``cavity``): the wizard and the Wing panel share this one panel model. Building a wing from these rows gives
    the same wing back (see ``headless_wizard_panel``). Raises ``PanelEditError`` for a wing whose edges are curved or that has no rib list."""
    rows = []
    for panel in wing.WingPanels:
        numbers = geometryOf(wing, panel)
        rows.append({
            "span": numbers["span"],
            "root_chord": numbers["root_chord"],
            "tip_chord": numbers["tip_chord"],
            "sweep": numbers["sweep"],
            "dihedral": numbers["dihedral"],
            "twist": float(panel.TipTwist),
            "ribs": int(panel.IntermediateRibs),
            "rib_thickness": float(panel.RibThickness),
        })
    return rows
