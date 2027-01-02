"""The structure of a wing: its list of elements (``wing.StructureElements``), adding and
removing them, and keeping them on the ribs a panel creates later.

An *element* is the definition object (``WingSpar``, ``WingKey``, ``WingComb``) and,
for the spar and the comb, its body (``WingSparBody``, ``WingCombBody``). The wing
lists both in ``StructureElements`` (they appear in a *Structure* folder of the tree).
"""

__title__ = "FreeCAD airPlaneStructure - wing structure"


from freecad.AirPlaneDesign.i18n import translate
from freecad.AirPlaneDesign.modules.airPlaneRib.ribProfile import requireRoot

from . import comb, controlSurface, ribLightening, spar, wingkey

DEFINITIONS = ("WingSpar", "WingKey", "WingComb", "WingLightening", "ControlSurface")
BODIES = ("WingSparBody", "WingCombBody", "ControlSurfaceBody")


def _kind(obj):
    return type(getattr(obj, "Proxy", None)).__name__


def addStructureProperty(wing):
    """Give ``wing`` its ``Structure`` link list (old documents get it on load)."""
    if "StructureElements" not in wing.PropertiesList:
        wing.addProperty("App::PropertyLinkList", "StructureElements", "Wing", "Spars, wing key and combs of the wing")


def elements(wing):
    """The definition objects of ``wing`` (spars, keys, combs)."""
    return [o for o in (getattr(wing, "StructureElements", None) or []) if _kind(o) in DEFINITIONS]


def bodiesOf(wing, definition):
    """The solids of ``definition``: none, the body of a spar or a comb, the three of a control surface."""
    return [
        o for o in definition.InList
        if o.Document == wing.Document and _kind(o) in BODIES
        and any(getattr(o, link, None) == definition for link in ("Spar", "Comb", "Control"))
    ]


def bodyOf(wing, definition):
    """The body of a spar or a comb, whose ``Ribs`` follow the wing; None for the other elements."""
    return next((o for o in bodiesOf(wing, definition) if "Ribs" in o.PropertiesList), None)


def _register(wing, *objects):
    addStructureProperty(wing)
    wing.StructureElements = list(wing.StructureElements) + [o for o in objects if o is not None and o not in wing.StructureElements]
    from freecad.AirPlaneDesign.modules.airPlaneWing.wingFrame import syncFrame

    if any(_kind(o) == "ControlSurface" for o in elements(wing)):
        controlSurface.syncPanels(wing)  # a new spar passes through the control surfaces too

    syncFrame(wing)  # the element and its body go in the frame of the wing, if it has one (roadmap 8.0.1c)


def addSpar(wing, kind="strip", **kw):
    definition = spar.makeSpar(wing, kind, **kw)
    _register(wing, definition, bodyOf(wing, definition))
    return definition


def addKey(wing, **kw):
    definition = wingkey.makeKey(wing, **kw)
    _register(wing, definition)
    return definition


def addComb(wing, **kw):
    definition = comb.makeComb(wing, **kw)
    _register(wing, definition, bodyOf(wing, definition))
    return definition


def addLightening(wing, **kw):
    """A pattern of lightening holes in the ribs of a span range (roadmap 8.4b.2); returns it."""
    definition = ribLightening.makeLightening(wing, **kw)
    _register(wing, definition)
    return definition


PIVOT_DIAMETER = 4.0  # mm
PIVOT_CHORD = 25.0  # % of the root chord: about where the aerodynamic forces act, so that the servo has little to hold


def addAllMoving(wing, chord_position=PIVOT_CHORD, diameter=PIVOT_DIAMETER):
    """Make the stabiliser or the fin ``wing`` move as a whole (roadmap 8.6.2): a straight pivot rod at ``chord_position``
    % of the root chord, perpendicular to the root rib, that goes into the ribs. It is a wing key marked ``Pivot``."""
    if getattr(wing, "Role", "wing") not in ("stabiliser", "fin"):
        raise ValueError(translate("Structure", "only a stabiliser or a fin can move as a whole"))
    if any(getattr(o, "Pivot", False) or _kind(o) == "ControlSurface" for o in elements(wing)):
        raise ValueError(translate("Structure", "%s already has a pivot or a control surface: remove it first") % wing.Label)
    ribs = spar.distinctRibs(spar.ribsOfWing(wing))
    root = requireRoot(wing)
    x = root.Placement.Base.x + chord_position / 100.0 * float(root.Chord)
    low = root.Placement.Base.y
    reach = low
    for rib in ribs:  # as far as the pivot stays well inside the ribs, at most 40 % of the span
        if rib.Placement.Base.y > low + 0.4 * (ribs[-1].Placement.Base.y - low) + 1e-6 and reach > low:
            break
        inside = (x - rib.Placement.Base.x) / float(rib.Chord)
        if not 0.05 < inside < 0.8:
            break
        reach = rib.Placement.Base.y
    if reach - low <= 1.0:
        raise ValueError(translate("Structure", "a straight pivot at %.0f %% of the root chord does not stay inside the ribs: the sweep is too large") % chord_position)
    definition = wingkey.makeKey(wing, chord_position=chord_position, diameter=diameter, length=reach - low + float(ribs[-1].Thickness) + 1.0,
                                 sleeve_length=0.0, sleeve_diameter=diameter + 2.0, name="Pivot", orientation="perpendicular")
    definition.addProperty("App::PropertyBool", "Pivot", "WingKey", "The rod the whole surface turns on").Pivot = True
    definition.setEditorMode("Pivot", 2)
    _register(wing, definition)
    return definition


def addControlSurface(wing, kind="aileron", **kw):
    """Cut an aileron or a flap out of ``wing`` (roadmap 8.6.1); returns its definition."""
    definition, bodies = controlSurface.makeControlSurface(wing, kind, **kw)
    _register(wing, definition, *bodies)
    return definition


def remove(wing, definition):
    """Remove an element: its body, then its links from the ribs and the wing, then the
    definition (in that order: removing an object that is still linked is what crashes
    FreeCAD)."""
    doc = wing.Document
    for other in list(definition.InList):
        if getattr(other, "Spar", None) == definition and "BesideSpar" in other.PropertiesList:
            # a comb standing beside this spar keeps the place it has now
            other.ChordOffset = other.Proxy.offsetOf(other)
            other.ChordPosition = other.Proxy.chordAt(other, float(other.YStart))
            other.ChordPositionEnd = other.Proxy.chordAt(other, float(other.YEnd))
            other.BesideSpar = "none"
            other.Spar = None
    bodies = bodiesOf(wing, definition)
    wing.StructureElements = [o for o in wing.StructureElements if o is not definition and o not in bodies]
    for body in bodies:
        for links in ("Ribs", "Panels"):
            if links in body.PropertiesList:
                setattr(body, links, [])
        doc.removeObject(body.Name)
    # the control surfaces let go of what is removed (and a removed one lets go of the panels, spars and combs)
    controlSurface.syncPanels(wing, [o for o in elements(wing) if _kind(o) == "ControlSurface"])
    for rib in list(definition.InList):
        if "Cutouts" in rib.PropertiesList:
            rib.Cutouts = [c for c in rib.Cutouts if c is not definition]
    doc.removeObject(definition.Name)
    doc.recompute()


def move(wing, definition, other):
    """Swap ``definition`` and ``other`` (two elements of ``wing``) in the list of the structure. The order matters: a lightening
    keeps its margin to what comes before it, so the cut-outs of the ribs take the new order too."""
    items = list(wing.StructureElements)
    a, b = items.index(definition), items.index(other)
    items[a], items[b] = items[b], items[a]
    wing.StructureElements = items
    order = elements(wing)
    for rib in spar.ribsOfWing(wing):
        cutouts = list(rib.Cutouts)
        # the cut-outs that are not elements of the wing (a single cut-out made by a script) stay first
        wanted = [c for c in cutouts if c not in order] + [e for e in order if e in cutouts]
        if wanted != cutouts:
            rib.Cutouts = wanted


# the properties of an element that are not its settings
_NOT_COPIED = ("OwningWing",)


def duplicate(wing, definition):
    """A second element with the settings of ``definition``, after it in the list; returns it. A control surface cannot share
    the span of another: its copy goes to the free part of the span (``ValueError`` when there is none)."""
    kind = _kind(definition)
    if getattr(definition, "Pivot", False):
        raise ValueError(translate("Structure", "a surface that moves as a whole has one pivot only"))
    if kind == "ControlSurface":
        y_start, y_end = controlSurface.freeSpan(wing, float(definition.YEnd) - float(definition.YStart))
        return addControlSurface(wing, definition.Kind, y_start=y_start, y_end=y_end, start_chord=definition.StartChord,
                                 end_chord=definition.EndChord, gap=float(definition.Gap))
    copy = {"WingSpar": addSpar, "WingKey": addKey, "WingComb": addComb, "WingLightening": addLightening}[kind](wing)
    for name in definition.PropertiesList:
        if definition.getGroupOfProperty(name) in ("", "Base") or name in _NOT_COPIED:
            continue
        value = getattr(definition, name)
        if getattr(copy, name) != value:
            setattr(copy, name, value)
    syncWing(wing)  # the ribs it covers, now that it has its settings
    return copy


def setRibCutout(rib, definition, covered):
    cutouts = list(rib.Cutouts)
    if covered == (definition in cutouts):
        return
    if covered:
        cutouts.append(definition)
    else:
        cutouts.remove(definition)
    rib.Cutouts = cutouts


def syncRib(wing, rib):
    """Keep the cutouts and loft links of a new or repositioned rib in sync."""
    y = rib.Placement.Base.y
    for definition in elements(wing):
        covered = definition.Proxy.covers(definition, y)
        setRibCutout(rib, definition, covered)
        body = bodyOf(wing, definition)
        if body is not None and covered != (rib in body.Ribs):
            body.Ribs = [*body.Ribs, rib] if covered else [r for r in body.Ribs if r != rib]


def syncWing(wing):
    """Synchronise every rib of the wing with the structure (after an operation that
    creates ribs before the wing knows their panel, such as cutting a panel in two),
    then recompute. Elements and bodies drop ribs that no longer exist by themselves."""
    if not getattr(wing, "StructureElements", None):
        return
    for rib in spar.ribsOfWing(wing):
        syncRib(wing, rib)
    controlSurface.syncPanels(wing)
    for definition in elements(wing):
        body = bodyOf(wing, definition)
        if body is not None:
            body.Ribs = [r for r in body.Ribs if r in spar.ribsOfWing(wing)]
    wing.Document.recompute()


def addCombsAroundSpar(wing, spar, **kw):
    """Add the two combs (under and over) of a square spar; returns them."""
    bottom, top = comb.makeCombsAroundSpar(wing, spar, **kw)
    for definition in (bottom, top):
        if definition is not None:
            _register(wing, definition, bodyOf(wing, definition))
    return bottom, top


def addCombBesideSpar(wing, spar, where="front", **kw):
    """Add a full-height comb in front of (``"front"``) or behind (``"rear"``) a spar; returns it."""
    definition = comb.makeCombBesideSpar(wing, spar, where, **kw)
    _register(wing, definition, bodyOf(wing, definition))
    return definition
