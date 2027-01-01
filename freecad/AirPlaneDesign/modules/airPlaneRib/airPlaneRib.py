#################################################
#
# Airfoil creation - Aircraft
#
# Copyright (c) F. Nivoix - 2019 - V0.3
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

"""Facade: the rib code lives in ribObject / ribEditor / ribViewProvider /
ribCommand. Documents saved before the split store *this* module path
(``freecad.AirPlaneDesign.modules.airPlaneRib.airPlaneRib``) for their classes, so
every public name is re-exported here."""

__title__ = "FreeCAD airPlaneRib"
__author__ = "F. Nivoix"
__url__ = "https://fredsfactory.fr"

from freecad.AirPlaneDesign.paths import ICONS_DIR as smWB_icons_path  # noqa: F401
from .ribObject import (  # noqa: F401
    APP_CONTEXT_PROPERTY,
    APP_PROPERTY_BOOL,
    WingRib,
    translate,
)
from .ribEditor import RibEditor  # noqa: F401
from .ribViewProvider import ViewProviderWingRib  # noqa: F401
from .ribCommand import CommandWingRib  # noqa: F401  (registers the command)
