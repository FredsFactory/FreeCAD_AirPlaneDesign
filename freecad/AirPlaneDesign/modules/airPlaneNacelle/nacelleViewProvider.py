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
__title__ = "FreeCAD Airplane Design - nacelleViewProvider"
__author__ = "F. Nivoix"
__url__ = "https://fredsfactory.fr"

from .nacelleCommon import FreeCADGui, apWB_icon_xpm  # noqa: F401
from .nacelleTaskPanel import NacelleTaskPanel


class ViewProviderskNacelle:
    def __init__(self, obj):
        """Set this object to the proxy object of the actual view provider"""
        obj.addProperty(
            "App::PropertyColor", "Color", "nacelle", "Color of the nacelle sketch"
        ).Color = (1.0, 0.0, 0.0)
        obj.Proxy = self

    def getDefaultDisplayMode(self):
        """Return the name of the default display mode. It must be defined in getDisplayModes."""
        return "Flat Lines"

    def getIcon(self):
        """Return the icon in XPM format which will appear in the tree view. This method is\
            optional and if not defined a default icon is shown."""
        return apWB_icon_xpm

    def __getstate__(self):
        """When saving the document this object gets stored using Python's json module.\
            Since we have some un-serializable parts here -- the Coin stuff -- we must define this method\
            to return a tuple of all serializable objects or None."""
        return None

    def __setstate__(self, state):
        """When restoring the serialized object from document we have the chance to set some internals here.\
            Since no data were serialized nothing needs to be done here."""
        return None

    def dumps(self):
        """When saving the document this object gets stored using Python's json module.\
            Since we have some un-serializable parts here -- the Coin stuff -- we must define this method\
            to return a tuple of all serializable objects or None."""
        return None

    def loads(self, state):
        """When restoring the serialized object from document we have the chance to set some internals here.\
            Since no data were serialized nothing needs to be done here."""
        return None

    def setEdit(self, vobj, mode):
        # nacelleTaskPanel.ui
        taskd = NacelleTaskPanel(vobj)
        FreeCADGui.Control.showDialog(taskd)
        return True

    def doubleClicked(self, vobj):
        taskd = NacelleTaskPanel(vobj)
        FreeCADGui.Control.showDialog(taskd)
        return True
