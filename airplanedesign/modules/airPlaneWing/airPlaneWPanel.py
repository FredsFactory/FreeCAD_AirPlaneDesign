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

"""Facade: the wing panel code lives in wpanelObject / wpanelViewProvider /
wpanelCommand / panelGeometry / panelCommon. Documents saved before the split
store *this* module path (``airplanedesign.modules.airPlaneWing.airPlaneWPanel``,
or the bare ``airPlaneWPanel``) for the Proxy and the view provider, so every
public name is re-exported here."""

__title__ = "FreeCAD Airplane Design"
__author__ = "F. Nivoix"
__url__ = "https://fredsfactory.fr"

from .panelCommon import (  # noqa: F401
    CurvedShapes,
    _require_curvedshapes,
    epsilon,
    smWB_icons_path,
    translate,
)
from .panelGeometry import distribute, scaleByBoundbox2  # noqa: F401
from .wpanelObject import WingPanel, _wingRibProfilDir  # noqa: F401
from .wpanelViewProvider import ViewProviderPanel  # noqa: F401
from .wpanelCommand import CommandWPanel  # noqa: F401  (registers the command)
