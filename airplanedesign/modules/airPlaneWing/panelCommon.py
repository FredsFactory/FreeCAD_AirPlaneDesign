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
__title__ = "FreeCAD Airplane Design - wing panel common"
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

# CurvedShapes est un addon externe. Son absence ne doit pas empêcher le
# workbench de se charger : les commandes qui en dépendent le signalent
# à l'utilisation (voir _require_curvedshapes).
try:
    import CurvedShapes

    epsilon = CurvedShapes.epsilon
except ImportError:
    CurvedShapes = None
    epsilon = 1e-6  # valeur de repli, inutilisée tant que l'addon est absent

def _require_curvedshapes():
    """Return True if CurvedShapes is available, else tell the user and
    open the Addon Manager."""
    if CurvedShapes is not None:
        return True
    FreeCAD.Console.PrintError(
        "AirPlaneDesign: the 'CurvedShapes' addon is required for wing panels.\n"
    )
    if FreeCAD.GuiUp:
        msg_box = QtGui.QMessageBox()
        msg_box.setIcon(QtGui.QMessageBox.Critical)
        msg_box.setWindowTitle("Dependency Error")
        msg_box.setText("The 'CurvedShapes' module is required but not found.")
        msg_box.setInformativeText(
            "Please install the 'CurvedShapes' addon to continue."
        )
        msg_box.setStandardButtons(QtGui.QMessageBox.Ok)
        msg_box.exec_()
        FreeCADGui.runCommand("Std_AddonMgr", 0)
    return False


from airplanedesign.paths import ICONS_DIR as smWB_icons_path  # noqa: F401


# Qt translation handling
def translate(context, text, disambig=None):
    return QtCore.QCoreApplication.translate(context, text, disambig)
