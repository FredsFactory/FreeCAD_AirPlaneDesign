#################################################
#
# Airfoil creation - Aircraft
#
# Copyright (c) F. Nivoix - 2019 - V0.4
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
"""Facade: code lives in plane{Common,Object,TaskPanel,ViewProvider,Command}.
Saved documents store this module path for the Proxy and the view provider,
so every public name is re-exported here."""

__title__ = "FreeCAD Airplane Design"
__author__ = "F. Nivoix"
__url__ = "https://fredsfactory.fr"

from .planeCommon import FreeCAD, FreeCADGui, os, QtCore, QtGui, ui_path, translate, smWB_icons_path  # noqa: F401
from .planeObject import Plane  # noqa: F401
from .planeTaskPanel import PlaneTaskPanel  # noqa: F401
from .planeViewProvider import ViewProviderPlane  # noqa: F401
from .planeCommand import CommandPlane  # noqa: F401
