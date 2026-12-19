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
################################################

__title__ = "FreeCAD airPlaneRib"
__author__ = "F. Nivoix"
__url__ = "https://fredsfactory.fr"

# No GUI import here: the cavity code (and its tests) must stay usable headless.
import FreeCAD
import Part
from FreeCAD import Vector

from airplanedesign.core import naca as _core_naca
from airplanedesign.core.naca import interpolate, linspace  # noqa: F401  (re-exported)


def naca4(number, n, finite_TE=False, half_cosine_spacing=False):
    """4 digit NACA profile as a list of ``FreeCAD.Vector`` (x, 0, z)."""
    return [
        FreeCAD.Vector(x, 0, z)
        for x, z in _core_naca.naca4(number, n, finite_TE, half_cosine_spacing)
    ]


def naca5(number, n, finite_TE=False, half_cosine_spacing=False):
    """5 digit NACA profile as a list of ``FreeCAD.Vector`` (x, 0, z)."""
    return [
        FreeCAD.Vector(x, 0, z)
        for x, z in _core_naca.naca5(number, n, finite_TE, half_cosine_spacing)
    ]




###########################
#
###########################
def generateNacaCoords(
    number,
    n,
    finite_TE,
    half_cosine_spacing,
    scale,
    posX,
    posY,
    posZ,
    rotX,
    rotY,
    rotZ,
):
    return [
        FreeCAD.Vector(x, 0, z)
        for x, z in _core_naca.naca_points(
            number, n, finite_TE, half_cosine_spacing
        )
    ]


def generateNaca(
    number,
    n=240,
    finite_TE=False,
    half_cosine_spacing=True,
    scale=1,
    posX=0,
    posY=0,
    posZ=0,
    rotX=0,
    rotY=0,
    rotZ=0,
    rot=0,
    useSpline=True,
    splitSpline=False,
):
    coords = generateNacaCoords(
        number,
        n,
        finite_TE,
        half_cosine_spacing,
        scale,
        posX,
        posY,
        posZ,
        rotX,
        rotY,
        rotZ,
    )
    if useSpline:
        if splitSpline:
            splineLower = Part.BSplineCurve()
            splineUpper = Part.BSplineCurve()
            splineUpper.interpolate(coords[: len(coords) // 2 + 1])
            splineLower.interpolate(coords[len(coords) // 2 :])
            if coords[0] != coords[-1]:
                wire = Part.Wire(
                    [
                        splineUpper.toShape(),
                        splineLower.toShape(),
                        Part.makeLine(coords[0], coords[-1]),
                    ]
                )
            else:
                wire = Part.Wire([splineUpper.toShape(), splineLower.toShape()])
        else:
            spline = Part.BSplineCurve()
            spline.interpolate(coords)
            if coords[0] != coords[-1]:
                wire = Part.Wire(
                    [spline.toShape(), Part.makeLine(coords[0], coords[-1])]
                )
            else:
                wire = Part.Wire(spline.toShape())
    else:
        # alternate solution, uses common Part Faces
        lines = []
        first_v = None
        last_v = None
        for v in coords:
            if first_v is None:
                first_v = v
            # End of if first_v is None
            # Line between v and last_v if they're not equal
            if (last_v != None) and (last_v != v):
                lines.append(Part.makeLine(last_v, v))
            # End of if (last_v != None) and (last_v != v)
            # The new last_v
            last_v = v
        # End of for v in upper
        # close the wire if needed
        if last_v != first_v:
            lines.append(Part.makeLine(last_v, first_v))
        wire = Part.Wire(lines)

    face = Part.Face(wire).scale(scale)  # Scale the foil
    # face.Placement.Rotation.Axis.x=rotX
    # face.Placement.Rotation.Axis.y=rotY
    # face.Placement.Rotation.Axis.z=rotZ
    # face.Placement.Rotation.Angle=rot

    return face, coords
