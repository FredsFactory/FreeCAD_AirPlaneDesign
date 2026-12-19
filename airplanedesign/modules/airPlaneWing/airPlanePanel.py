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
"""Facade: code lives in wpgroup{Common,Object,TaskPanel,ViewProvider,Command}.
Saved documents store this module path for the Proxy and the view provider,
so every public name is re-exported here. The command that created this object
(\"Create a wing (old release)\") was removed: the class stays so that documents made with
it still open (examples/Wing-example.FCStd)."""

__title__ = "FreeCAD Airplane Design"
__author__ = "F. Nivoix"
__url__ = "https://fredsfactory.fr"

from .wpgroupCommon import freecad_imports, sys, os, root_path, WingRib, ViewProviderWingRib, PROFILE_DIR, _wingRibProfilDir  # noqa: F401
from .wpgroupObject import WPanel  # noqa: F401
from .wpgroupViewProvider import ViewProviderPanel  # noqa: F401
