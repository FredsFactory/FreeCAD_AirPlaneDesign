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
__title__ = "FreeCAD Airplane Design - wing panel view provider"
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

from airplanedesign import colors

from .panelCommon import smWB_icons_path


class ViewProviderPanel:
    def __init__(self, vobj):
        vobj.Proxy = self
        self.Object = vobj.Object
        colors.paint(vobj, colors.SKIN, colors.SKIN_TRANSPARENCY)  # the skin of the wing: light blue, 50 % transparent

    def getIcon(self):
        return os.path.join(smWB_icons_path, "panel.xpm")

    def attach(self, vobj):
        self.Object = vobj.Object
        self.onChanged(vobj, "Base")

    def claimChildren(self):
        """Objects shown under the panel in the tree view."""
        obj = self.Object
        if hasattr(obj, "RootRib") or hasattr(obj, "TipRib"):
            # Legacy WingPanel (documents saved by old releases, e.g.
            # Plane-example): the panel is lofted between a root and a tip rib.
            return [r for r in (obj.TipRib, obj.RootRib) if r]
        names = ("Base", "Path", "LeadingEdge", "TrailingEdge")
        if int(getattr(obj, "Segment", -1)) >= 0:
            names = ("Base",)  # the wing-level sketches are shown under the wing
        children = [getattr(obj, name, None) for name in names]
        children = [c for c in children if c] + list(getattr(obj, "Ribs", None) or [])
        return [c for i, c in enumerate(children) if c not in children[:i]]

    def onDelete(self, feature, subelements):
        # the proxy unlinks what crashes FreeCAD, and takes the panel's segment
        # out of the wing sketches (see WingPanel.prepareRemoval)
        from airplanedesign import treeDelete

        panel = feature.Object
        if not treeDelete.confirmPanelDelete(panel):
            return False
        proxy = getattr(panel, "Proxy", None)
        if proxy is not None and hasattr(proxy, "prepareRemoval"):
            return bool(proxy.prepareRemoval(panel))
        return True

    def onChanged(self, fp, prop):
        pass

    def __getstate__(self):
        return None

    def __setstate__(self, state):
        return None

    def dumps(self):
        return None

    def loads(self, state):
        return None
