"""The structure of a wing: its list of elements (``wing.StructureElements``), adding and
removing them, and keeping them on the ribs a panel creates later.

An *element* is the definition object (``WingSpar``, ``WingKey``, ``WingComb``) and,
for the spar and the comb, its body (``WingSparBody``, ``WingCombBody``). The wing
lists both in ``StructureElements`` (they appear in a *Structure* folder of the tree).
"""

__title__ = "FreeCAD airPlaneStructure - wing structure"

import FreeCAD

from . import comb, ribLightening, spar, wingkey

DEFINITIONS = ("WingSpar", "WingKey", "WingComb", "WingLightening")
BODIES = ("WingSparBody", "WingCombBody")


def _kind(obj):
    return type(getattr(obj, "Proxy", None)).__name__


def addStructureProperty(wing):
    """Give ``wing`` its ``Structure`` link list (old documents get it on load)."""
    if "StructureElements" not in wing.PropertiesList:
        wing.addProperty("App::PropertyLinkList", "StructureElements", "Wing", "Spars, wing key and combs of the wing")


def elements(wing):
    """The definition objects of ``wing`` (spars, keys, combs)."""
    return [o for o in (getattr(wing, "StructureElements", None) or []) if _kind(o) in DEFINITIONS]


def bodyOf(wing, definition):
    return next(
        (
            o for o in definition.InList
            if o.Document == wing.Document and _kind(o) in BODIES
            and (getattr(o, "Spar", None) == definition or getattr(o, "Comb", None) == definition)
        ),
        None,
    )


def _register(wing, *objects):
    addStructureProperty(wing)
    wing.StructureElements = list(wing.StructureElements) + [o for o in objects if o is not None and o not in wing.StructureElements]
    from airplanedesign.modules.airPlaneWing.wingFrame import syncFrame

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
    body = bodyOf(wing, definition)
    wing.StructureElements = [o for o in wing.StructureElements if o is not definition and o is not body]
    if body is not None:
        body.Ribs = []
        doc.removeObject(body.Name)
    for rib in list(definition.InList):
        if "Cutouts" in rib.PropertiesList:
            rib.Cutouts = [c for c in rib.Cutouts if c is not definition]
    doc.removeObject(definition.Name)
    doc.recompute()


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
