#################################################
#
# Airfoil creation - Aircraft
#
# Copyright (c) F. Nivoix - 2019 - V0.1
#
# For FreeCAD Versions = or > 0.17 Revision xxxx
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU Lesser General Public License (LGPL)
# as published by the Free Software Foundation; either version 2 of
# the License, or (at your option) any later version.
# for detail see the LICENCE text file.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Library General Public License for more details.
#
__title__ = "FreeCAD Airplane Design - wing panel geometry"
__author__ = "F. Nivoix"
__url__ = "https://fredsfactory.fr"

# Import des modules FreeCAD avec autocomplétion
try:
    # Import direct si dans FreeCAD
    import FreeCADGui, FreeCAD
    from FreeCAD import Vector
    import Part, Draft

    # Import du module d'autocomplétion pour une meilleure expérience de développement
    from freecad_imports import App, Gui, Console
except ImportError:
    # Import des stubs si hors FreeCAD (pour l'autocomplétion VS Code)
    from freecad_imports import App, Gui, Vector, Part, Draft, Console

    FreeCAD = App  # Alias pour compatibilité
    FreeCADGui = Gui  # Alias pour compatibilité

from PySide import QtGui, QtCore
import math
import os
import WorkingPlane
import CompoundTools.Explode

import CompoundTools

from .panelCommon import CurvedShapes, epsilon


def scaleByBoundbox2(shape, boundbox, doScaleXYZ):
    basebbox = shape.BoundBox
    scalevec = Vector(1, 1, 1)
    x = shape.Placement.Base.x
    y = shape.Placement.Base.y
    z = shape.Placement.Base.z
    if doScaleXYZ[0] and basebbox.XLength > epsilon:
        scalevec.x = boundbox.XLength / basebbox.XLength
    if doScaleXYZ[1] and basebbox.YLength > epsilon:
        scalevec.y = boundbox.YLength / basebbox.YLength
    if doScaleXYZ[2] and basebbox.ZLength > epsilon:
        scalevec.z = boundbox.ZLength / basebbox.ZLength

    scalevec.x = boundbox.XLength
    scalevec.y = boundbox.YLength
    scalevec.z = boundbox.ZLength

    if scalevec.x < epsilon:
        if doScaleXYZ[0]:
            scalevec.x = epsilon
        else:
            scalevec.x = 1
    if scalevec.y < epsilon:
        if doScaleXYZ[1]:
            scalevec.y = epsilon
        else:
            scalevec.y = 1
    if scalevec.z < epsilon:
        if doScaleXYZ[2]:
            scalevec.z = epsilon
        else:
            scalevec.z = 1

    if doScaleXYZ[0]:
        x += boundbox.XMin - basebbox.XMin * scalevec.x
    if doScaleXYZ[1]:
        y += boundbox.YMin - basebbox.YMin * scalevec.y
    if doScaleXYZ[2]:
        z += boundbox.ZMin - basebbox.ZMin * scalevec.z

    return x, y, z, scalevec.x, scalevec.y, scalevec.z


def distribute(x, distribution, reverse=False):
    d = x  # default = 'linear'

    if distribution == "parabolic":
        d = x * x

    if distribution == "x³":
        d = x * x * x

    if distribution == "sinusoidal":
        d = math.sin(x * math.pi / 2)

    if distribution == "elliptic":
        d = math.sqrt(1 - x * x)

    if reverse:
        d = 1 - d

    return d


def orientedSegments(shape, near_point=None):
    """Edges of a connected polyline, in order and all pointing the same way.

    The chain starts at the end nearest to ``near_point`` (the wing root; when
    None, at the end of the first sketch geometry), and every returned edge
    starts where the previous one ends, so that distances along an edge and
    "segment i" mean the same thing whatever the orientation of the geometries
    inside the sketch.
    """
    edges = Part.__sortEdges__(shape.Edges)
    if not edges:
        return []
    start = edges[0].valueAt(edges[0].FirstParameter)
    end = edges[-1].valueAt(edges[-1].LastParameter)
    if near_point is not None and (end - near_point).Length < (start - near_point).Length:
        edges = edges[::-1]
        cursor = end
    else:
        cursor = start
    oriented = []
    for edge in edges:
        first = edge.valueAt(edge.FirstParameter)
        last = edge.valueAt(edge.LastParameter)
        if (first - cursor).Length <= (last - cursor).Length:
            oriented.append(edge)
            cursor = last
        else:
            flipped = edge.copy()
            flipped.reverse()
            oriented.append(flipped)
            cursor = first
    return oriented
