"""The structure of a wing: its list of elements (``wing.StructureElements``), adding and
removing them, and keeping them on the ribs a panel creates later.

An *element* is the definition object (``WingSpar``, ``WingKey``, ``WingComb``) and,
for the spar and the comb, its body (``WingSparBody``, ``WingCombBody``). The wing
lists both in ``StructureElements`` (they appear in a *Structure* folder of the tree).
"""

__title__ = "FreeCAD airPlaneStructure - wing structure"

import FreeCAD

from . import comb, spar, wingkey

DEFINITIONS = ("WingSpar", "WingKey", "WingComb")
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
    return next((o for o in (getattr(wing, "StructureElements", None) or []) if _kind(o) in BODIES
                 and (getattr(o, "Spar", None) is definition or getattr(o, "Comb", None) is definition)), None)


def _register(wing, *objects):
    addStructureProperty(wing)
    wing.StructureElements = list(wing.StructureElements) + [o for o in objects if o is not None and o not in wing.StructureElements]


def addSpar(wing, kind="strip", **kw):
    definition = spar.makeSpar(wing, kind, **kw)
    _register(wing, definition, wing.Document.getObject(definition.Name + "Body"))
    return definition


def addKey(wing, **kw):
    definition = wingkey.makeKey(wing, **kw)
    _register(wing, definition)
    return definition


def addComb(wing, **kw):
    definition = comb.makeComb(wing, **kw)
    _register(wing, definition, wing.Document.getObject(definition.Name + "Body"))
    return definition


def remove(wing, definition):
    """Remove an element: its body, then its links from the ribs and the wing, then the
    definition (in that order: removing an object that is still linked is what crashes
    FreeCAD)."""
    doc = wing.Document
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


def attachRib(wing, rib):
    """Make a rib that a panel has just created part of the structure: it is cut by
    every element that covers its span, and the bodies loft through it."""
    y = rib.Placement.Base.y
    for definition in elements(wing):
        if definition.Proxy.covers(definition, y) and definition not in rib.Cutouts:
            rib.Cutouts = list(rib.Cutouts) + [definition]
            body = bodyOf(wing, definition)
            if body is not None and rib not in body.Ribs:
                body.Ribs = list(body.Ribs) + [rib]


def addCombsAroundSpar(wing, spar, **kw):
    """Add the two combs (under and over) of a square spar; returns them."""
    bottom, top = comb.makeCombsAroundSpar(wing, spar, **kw)
    for definition in (bottom, top):
        _register(wing, definition, wing.Document.getObject(definition.Name + "Body"))
    return bottom, top
