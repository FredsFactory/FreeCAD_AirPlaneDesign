#################################################
#
# Airfoil creation - Airplane Nacelle
#
# Copyright (c) C. Guth - 2021 - V0.4
#
# For FreeCAD Versions = or > 0.19 Revision xxxx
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
"""Facade: code lives in nacelle{Common,Object,TaskPanel,ViewProvider,Command}.
Saved documents store this module path for the Proxy and the view provider,
so every public name is re-exported here."""

__title__ = "FreeCAD Airplane Design"
__author__ = "F. Nivoix"
__url__ = "https://fredsfactory.fr"

from .nacelleCommon import os, math, FreeCAD, FreeCADGui, Part, libAeroShapes, QtCore, QtGui, QtUiTools, debug, debugMsg, apWB_resources_path, apWB_icons_path, apWB_icon_png, apWB_icon_xpm, apWB_ui_file  # noqa: F401
from .nacelleObject import Nacelle  # noqa: F401
from .nacelleTaskPanel import NacelleTaskPanel  # noqa: F401
from .nacelleViewProvider import ViewProviderskNacelle  # noqa: F401
from .nacelleCommand import CommandNacelle  # noqa: F401
