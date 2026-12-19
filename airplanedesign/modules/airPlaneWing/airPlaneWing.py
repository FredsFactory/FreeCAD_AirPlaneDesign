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
"""Facade: code lives in wing{Common,Object,TaskPanel,ViewProvider,Command}.
Saved documents store this module path for the Proxy and the view provider,
so every public name is re-exported here."""

__title__ = "FreeCAD Airplane Design"
__author__ = "F. Nivoix"
__url__ = "https://fredsfactory.fr"

from .wingCommon import sys, os, root_path, freecad_imports, Units, QtCore, QtGui, PROFILE_DIR, ui_path, smWB_icons_path, translate, _wingRibProfilDir  # noqa: F401
from .wingObject import Wing  # noqa: F401
from .wingTaskPanel import WingTaskPanel  # noqa: F401
from .wingViewProvider import ViewProviderWing  # noqa: F401
from .wingCommand import CommandWing  # noqa: F401
