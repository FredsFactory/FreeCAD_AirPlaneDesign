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

__title__ = "FreeCAD Airplane Design - wing edge"
__author__ = "F. Nivoix"
__url__ = "https://fredsfactory.fr"

from .wingCommon import FreeCAD, Part, QtCore  # noqa: F401

LEADING, TRAILING, PATH = "Leading", "Trailing", "Path"


def sourceEdge(shape, kind, index):
    """The ``index``-th edge of the leading / trailing edge or path of ``shape``.

    ``shape`` is the shape of the envelope sketch (two sets of connected
    edges: leading edge first, trailing edge second) or of the path sketch.
    """
    if kind == PATH:
        groups = Part.__sortEdges__(shape.Edges)
        what = "path"
    else:
        sets = Part.sortEdges(shape.Edges)
        if len(sets) != 2:
            raise RuntimeError(
                "the envelope must hold 2 sets of connected edges (leading and "
                "trailing edge), found %d" % len(sets)
            )
        groups = sets[0 if kind == LEADING else 1]
        what = kind.lower() + " edge"
    if index >= len(groups):
        raise RuntimeError(
            "the %s has %d segment(s), segment %d is missing"
            % (what, len(groups), index)
        )
    return groups[index]


class WingEdge:
    """One curve of a wing panel, kept linked to the sketch it comes from.

    No longer created by the wing commands (the panel curves are real,
    editable sketches, see ``makeWingSketch``); kept so documents made with it
    still open.

    Editing the envelope or the path sketch recomputes this curve, then the
    wing panel, which moves and resizes its ribs.
    """

    def __init__(self, obj, source, kind, index):
        obj.Proxy = self
        obj.addProperty(
            "App::PropertyLink",
            "Source",
            "WingEdge",
            QtCore.QT_TRANSLATE_NOOP("App::Property", "Sketch the curve comes from"),
        ).Source = source
        obj.addProperty(
            "App::PropertyEnumeration",
            "Kind",
            "WingEdge",
            QtCore.QT_TRANSLATE_NOOP("App::Property", "Leading edge, trailing edge or path"),
        )
        obj.Kind = [LEADING, TRAILING, PATH]
        obj.Kind = kind
        obj.addProperty(
            "App::PropertyInteger",
            "Index",
            "WingEdge",
            QtCore.QT_TRANSLATE_NOOP("App::Property", "Segment of the sketch (one per panel)"),
        ).Index = index

    def execute(self, obj):
        if obj.Source is None:
            raise RuntimeError("no source sketch")
        obj.Shape = sourceEdge(obj.Source.Shape, obj.Kind, int(obj.Index))

    def onDocumentRestored(self, obj):
        obj.Proxy = self


class ViewProviderWingEdge:
    def __init__(self, vobj):
        vobj.Proxy = self

    def getIcon(self):
        return ""

    def __getstate__(self):
        return None

    def __setstate__(self, state):
        return None

    def dumps(self):
        return None

    def loads(self, state):
        return None


def makeWingEdge(name, source, kind, index, doc=None):
    """Create a ``WingEdge`` labelled ``name`` (hidden: the sketch shows it)."""
    doc = doc or FreeCAD.ActiveDocument
    obj = doc.addObject("Part::FeaturePython", name)
    WingEdge(obj, source, kind, index)
    obj.Label = name
    if obj.ViewObject is not None:
        ViewProviderWingEdge(obj.ViewObject)
        obj.ViewObject.Visibility = False
    obj.recompute()  # the panel reads the shape right away
    return obj


def _geometry_matching(source, edge, tol=1e-6):
    """Index of the geometry of sketch ``source`` that is ``edge`` (global shape)."""
    middle = edge.valueAt((edge.FirstParameter + edge.LastParameter) / 2)
    for i, geo in enumerate(source.Geometry):
        shape = geo.toShape()
        shape.Placement = source.Placement.multiply(shape.Placement)
        if shape.distToShape(Part.Vertex(middle))[0] < tol:
            return i
    raise RuntimeError("%s: no geometry matches the requested edge" % source.Label)


def makeWingSketch(name, source, kind, index, doc=None):
    """Create an editable sketch holding one curve of ``source``.

    The new sketch has the same placement as ``source`` and a copy of the
    geometry of its ``index``-th leading edge / trailing edge / path segment.
    It is a normal sketch: open it, move points, add constraints. The wing
    panel depends on it and moves / resizes its ribs when it changes.
    """
    doc = doc or FreeCAD.ActiveDocument
    edge = sourceEdge(source.Shape, kind, index)
    geometry = source.Geometry[_geometry_matching(source, edge)]
    sketch = doc.addObject("Sketcher::SketchObject", name)
    sketch.Label = name
    sketch.Placement = source.Placement
    sketch.addGeometry(geometry.copy(), False)
    sketch.recompute()  # the panel reads the shape right away
    return sketch
