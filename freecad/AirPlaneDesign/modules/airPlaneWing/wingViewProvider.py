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
__title__ = "FreeCAD Airplane Design - wingViewProvider"
__author__ = "F. Nivoix"
__url__ = "https://fredsfactory.fr"

from .wingCommon import FreeCADGui, os, smWB_icons_path  # noqa: F401
from .wingEditor import openWingEditor


class ViewProviderWing:
    def __init__(self, vobj):
        vobj.Proxy = self
        self.Object = vobj.Object

    def getIcon(self):
        return os.path.join(smWB_icons_path, "wing2.xpm")

    def attach(self, vobj):
        self.Object = vobj.Object
        self.onChanged(vobj, "Base")

    def claimChildren(self):
        """Panels, the path/envelope sketches, and the root rib until a panel
        takes it over (a wing panel claims its own root rib)."""
        obj = self.Object
        children = list(obj.WingPanels) + list(obj.WingEdges) + list(getattr(obj, "StructureElements", None) or [])
        root = getattr(obj, "RootRib", None)
        if root is not None and not obj.WingPanels:
            children.append(root)
        return children

    def onDelete(self, feature, subelements):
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

    def setEdit(self, vobj, mode):
        """Double click: the wing panel (dock) on this wing; for a wing it cannot show (an older release) the old wing editor, which says why
        it cannot open it and offers the conversion. The old editor stays one release as a fallback: the menu command *Edit the wing...*."""
        from . import wingDock, wingDockModel

        wing = vobj.Object
        if wingDockModel.isReadable(wing):
            wingDock.showDock().followSelection([wing])
        else:
            openWingEditor(wing, FreeCADGui.getMainWindow())  # says why when it cannot open
        FreeCADGui.ActiveDocument.resetEdit()
        return True
