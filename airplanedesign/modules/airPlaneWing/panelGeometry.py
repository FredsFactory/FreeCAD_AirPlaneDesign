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

from .panelCommon import epsilon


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


# ---------------------------------------------------------------------------
# Skin and normal helpers.
#
# Taken from the CurvedShapes workbench (https://github.com/chbergmann/CurvedShapesWorkbench),
# adapted for AirPlaneDesign (the addon is no longer a dependency).
#   __author__ = "Christian Bergmann"
#   __license__ = "LGPL 2.1"
# ---------------------------------------------------------------------------


def _usableSections(wires):
    """The sections that can be lofted: a null or empty one is dropped, and so is a section that coincides with the one
    before it (the loft would collapse on it). Returns ``(sections, dropped)``."""
    kept, dropped = [], 0
    for wire in wires:
        if wire is None or wire.isNull() or not wire.Edges:
            dropped += 1
            continue
        if kept:
            previous = kept[-1]
            box, other = previous.BoundBox, wire.BoundBox
            same_box = all(abs(a - b) < 1e-9 for a, b in zip((box.XMin, box.YMin, box.ZMin, box.XMax, box.YMax, box.ZMax),
                                                              (other.XMin, other.YMin, other.ZMin, other.XMax, other.YMax, other.ZMax)))
            if same_box and abs(previous.Length - wire.Length) < 1e-9 and previous.distToShape(wire)[0] < 1e-9:
                dropped += 1
                continue
        kept.append(wire)
    return kept, dropped


def makeSurfaceSolid(ribs, solid, maxDegree=5, maxLoftSize=16):
    """Loft a surface (or a closed solid) through the profile of every rib.

    A null section, or one that coincides with its neighbour, is dropped (with a warning); under two usable sections the
    loft is refused (``None``) instead of being attempted. A loft over many sections is split into pieces of at most
    ``maxLoftSize`` ribs: OCCT gets slow and inaccurate on long lofts."""
    surfaces = []

    wiribs = []
    for r in ribs:
        if r is None or r.isNull():
            wiribs.append(None)  # dropped below with the other sections that cannot be lofted
            continue
        if len(r.Wires) > 0:
            wiribs += r.Wires
        else:
            try:
                wiribs.append(Part.Wire(r.Edges))
            except Exception:
                FreeCAD.Console.PrintError(
                    "AirPlaneDesign: cannot make a wire. Creation of surface is not possible!\n"
                )
                return

    wiribs, dropped = _usableSections(wiribs)
    if dropped:
        FreeCAD.Console.PrintWarning("AirPlaneDesign: %d null or coincident section(s) left out of the loft\n" % dropped)
    if len(wiribs) < 2:
        FreeCAD.Console.PrintError("AirPlaneDesign: a surface needs at least two usable sections, %d found\n" % len(wiribs))
        return None

    try:
        # st: number of segments; si: ribs per full loft; sm: number of full lofts;
        # s0: first rib of the final shorter piece(s); s1: where that final part is
        # split in two when it is still longer than maxLoftSize.
        st = len(wiribs) - 1
        si = st
        sm = 0
        if maxLoftSize > 0:
            sm = (st // maxLoftSize) - 1
            si = maxLoftSize
        s0 = sm * si
        if s0 < 0:
            s0 = 0
        s2 = st - s0
        s1 = s0
        if s2 > maxLoftSize and maxLoftSize > 0:
            s1 = s0 + (s2 // 2)
        for s in range(0, sm):
            loft = Part.makeLoft(wiribs[s * si : (s + 1) * si + 1], False, False, False, maxDegree)
            surfaces += loft.Faces
        if s1 > s0:
            loft = Part.makeLoft(wiribs[s0 : s1 + 1], False, False, False, maxDegree)
            surfaces += loft.Faces
        loft = Part.makeLoft(wiribs[s1 : st + 1], False, False, False, maxDegree)
        surfaces += loft.Faces
    except Exception:
        FreeCAD.Console.PrintError("AirPlaneDesign: creation of surface is not possible!\n")
        return Part.makeCompound(wiribs)

    if solid:
        face1 = makeFace(ribs[0])
        if face1:
            surfaces.append(face1)
        face2 = makeFace(ribs[len(ribs) - 1])
        if face2:
            surfaces.append(face2)

        try:
            shell = Part.makeShell(surfaces)
            if face1 and face2:
                try:
                    return Part.makeSolid(shell)
                except Exception:
                    FreeCAD.Console.PrintError("AirPlaneDesign: creating solid failed!\n")

        except Exception:
            FreeCAD.Console.PrintError("AirPlaneDesign: creating shell failed!\n")

    if len(surfaces) == 1:
        return surfaces[0]
    elif len(surfaces) > 1:
        return Part.makeCompound(surfaces)


def makeFace(rib):
    """Planar face of a closed rib profile, or ``None`` (with a message)."""
    if len(rib.Wires) == 1:
        wire = rib.Wires[0]
    else:
        wire = Part.Wire(rib.Edges)

    if wire.isClosed():
        try:
            return Part.makeFace(wire, "Part::FaceMakerSimple")
        except Exception:
            FreeCAD.Console.PrintError(
                "AirPlaneDesign: cannot make a face from the base shape. Cannot draw solid\n"
            )
    else:
        FreeCAD.Console.PrintError(
            "AirPlaneDesign: the base shape is not closed. Cannot draw solid\n"
        )

    return None


def getNormal(obj):
    """Normal of the plane of a rib (or of any flat object)."""
    if hasattr(obj, "Dir"):
        return obj.Dir
    else:
        bbox = obj.Shape.BoundBox
        if bbox.XLength < epsilon:
            return Vector(1.0, 0.0, 0.0)
        elif bbox.YLength < epsilon:
            return Vector(0.0, 1.0, 0.0)
        elif bbox.ZLength < epsilon:
            return Vector(0.0, 0.0, 1.0)
        return obj.Placement.Rotation.multVec(Vector(0, 0, 1))
