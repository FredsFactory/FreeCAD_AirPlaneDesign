# -*- coding: utf-8 -*-
# ***************************************************************************
# *                                                                         *
# *   Copyright (c) 2010 Heiko Jakob <heiko.jakob@gediegos.de>        *
# *                                                                         *
# *   This program is free software; you can redistribute it and/or modify  *
# *   it under the terms of the GNU Lesser General Public License (LGPL)    *
# *   as published by the Free Software Foundation; either version 2 of     *
# *   the License, or (at your option) any later version.                   *
# *   for detail see the LICENCE text file.                                 *
# *                                                                         *
# *   This program is distributed in the hope that it will be useful,       *
# *   but WITHOUT ANY WARRANTY; without even the implied warranty of        *
# *   MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the         *
# *   GNU Library General Public License for more details.                  *
# *                                                                         *
# *   You should have received a copy of the GNU Library General Public     *
# *   License along with this program; if not, write to the Free Software   *
# *   Foundation, Inc., 59 Temple Place, Suite 330, Boston, MA  02111-1307  *
# *   USA                                                                   *
# *                                                                         *
# ***************************************************************************
# Modificaiotn by F. Nivoix to integrate
# in Airplane workbench 2019 -
# V0.1, V0.2 & V0.3
# ***************************************************************************


import FreeCAD, FreeCADGui, Part, re
from FreeCAD import Base


FreeCADGui.addLanguagePath(":/translations")


# Qt translation handling
def translate(context, text, disambig=None):
    return QtCore.QCoreApplication.translate(context, text, disambig)


#################################################
#  This module provides tools to build a
#  wing panel
#################################################
def readpointsonfile(filename):
    # The common airfoil dat format has many flavors, This code should work with almost every dialect,
    # Regex to identify data rows and throw away unused metadata
    num = r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?"
    regex = re.compile(
        r"^\s*(?P<xval>" + num + r")\s*,?\s*(?P<yval>" + num + r")\s*$"
    )
    # errors="replace": some .dat headers are not valid UTF-8
    with open(filename, "r", encoding="utf-8", errors="replace") as afile:
        lines = afile.readlines()
    coords = []
    # Collect the data for the upper and the lower side separately if possible
    for lin in lines:
        curdat = regex.match(lin)
        if curdat != None:
            x = float(curdat.group("xval"))
            y = 0  # posY
            z = float(curdat.group("yval"))
            # ignore points out of range, small tolerance for x value and arbitrary limit for y value, this is necessary because Lednicer
            # format airfoil files include a line indicating the number of coordinates in the same format of the coordinates.
            if (x < 1.01) and (z < 1) and (x > -0.01) and (z > -1):
                coords.append(FreeCAD.Vector(x, y, z))
            else:
                FreeCAD.Console.PrintWarning(
                    "Ignoring coordinates out of range -0.01<x<1.01 and/or -1<z<1. If this is a Lednicer format airfoil this is normal."
                )
        # End of if curdat != None
    # End of for lin in file

    if len(coords) < 3:
        raise ValueError(
            "Did not find enough coordinates in %r (found %d, need at least 3)"
            % (filename, len(coords))
        )
    # sometimes coords are divided in upper an lower side
    # so that x-coordinate begin new from leading or trailing edge
    # check for start coordinates in the middle of list

    if coords[0:-1].count(coords[0]) > 1:
        flippoint = coords.index(coords[0], 1)
        coords[: flippoint + 1] = coords[flippoint - 1 :: -1]

    return coords


def process(
    filename,
    scale,
    posX,
    posY,
    posZ,
    rotX,
    rotY,
    rotZ,
    rot,
    useSpline,
    splitSpline,
    coords=[],
):
    if len(coords) == 0:
        coords = readpointsonfile(filename)
    # do we use a BSpline?
    if useSpline:
        if splitSpline:  # do we split between upper and lower side?
            if coords.__contains__(
                FreeCAD.Vector(0, 0, 0)
            ):  # lgtm[py/modification-of-default-value]
                flippoint = coords.index(FreeCAD.Vector(0, 0, 0))
            else:
                lengthList = [v.Length for v in coords]
                flippoint = lengthList.index(min(lengthList))
            splineLower = Part.BSplineCurve()
            splineUpper = Part.BSplineCurve()
            splineUpper.interpolate(coords[: flippoint + 1])
            splineLower.interpolate(coords[flippoint:])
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

    # face = Part.Face(wire).scale(scale) #Scale the foil, # issue31 doesn't work with v0.18
    face = Part.Face(wire)
    myScale = Base.Matrix()  # issue31
    myScale.scale(scale, scale, scale)  # issue31
    face = face.transformGeometry(myScale)  # issue31

    face.Placement.Rotation.Axis.x = rotX
    face.Placement.Rotation.Axis.y = rotY
    face.Placement.Rotation.Axis.z = rotZ
    face.Placement.Rotation.Angle = rot

    # face.Placement(FreeCAD.Vector(0,0,0),FreeCAD.Rotation(FreeCAD.Vector(rotX,rotY,rotZ),rot))
    # face.rotate([0,0,0],FreeCAD.Vector(rotX, rotY, rotZ),rot)

    return face, coords
