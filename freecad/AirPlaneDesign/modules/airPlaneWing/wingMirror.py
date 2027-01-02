"""The mirror of a half-surface (roadmap 8.0.2): a wing is modelled as ONE half, and a symmetric surface is that half and
its mirror image about the plane of the root rib. The mirror is computed, never stored as a second set of objects: it is
the ``Shape`` of the ``Wing`` object when ``Symmetric`` and ``ShowMirror`` are on, and nothing else changes.

All in the local frame of the wing (``wingFrame``): the root plane is the one through the root rib, normal to the span
axis Y."""

__title__ = "FreeCAD Airplane Design - wing mirror"

from .wingCommon import FreeCAD, Part


def rootY(wing):
    """The span position of the root rib of ``wing`` (the plane of symmetry)."""
    ribs = [r for p in wing.WingPanels if "Ribs" in p.PropertiesList for r in p.Ribs]
    root = getattr(wing, "RootRib", None)
    if root is not None:
        ribs.append(root)
    return min((r.Placement.Base.y for r in ribs), default=0.0)


def mirroredShape(wing):
    """The mirror image of the panels of ``wing`` about its root plane, as one compound; None when no panel has a shape.
    The panels are not fused: the compound holds one mirrored shape per panel (volume of the whole = sum)."""
    plane_point = FreeCAD.Vector(0, rootY(wing), 0)
    normal = FreeCAD.Vector(0, 1, 0)
    shapes = []
    for panel in wing.WingPanels:
        shape = getattr(panel, "Shape", None)
        if shape is None or shape.isNull():
            continue
        shapes.append(shape.mirror(plane_point, normal))
    # the moving part of an elevator (or aileron, flap) is on the two halves too
    for body in getattr(wing, "StructureElements", None) or []:
        if getattr(body, "Part", None) == "skin" and "Control" in body.PropertiesList and not body.Shape.isNull():
            shapes.append(body.Shape.mirror(plane_point, normal))
    return Part.makeCompound(shapes) if shapes else None


def wanted(wing):
    """True when the wing must show its mirror image."""
    return bool(getattr(wing, "Symmetric", False)) and bool(getattr(wing, "ShowMirror", False))


def updateMirror(wing, owned=False):
    """Make ``wing.Shape`` the mirror image when it is wanted. ``owned``: the shape of the wing is a mirror THIS code set
    (it may then be cleared); a shape that was stored in an older document is never touched (other objects, such as a
    ``Part::Mirroring`` of the example ``Plane-example``, read it). Returns the new ``owned``."""
    shape = mirroredShape(wing) if wanted(wing) else None
    if shape is not None:
        wing.Shape = shape
        return True
    if owned and not wing.Shape.isNull():
        wing.Shape = Part.Shape()
    return False
