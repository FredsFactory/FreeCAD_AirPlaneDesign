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
__title__ = "FreeCAD Airplane Design - nacelle common"
__author__ = "F. Nivoix"
__url__ = "https://fredsfactory.fr"

################################################



import os, math
import FreeCAD, FreeCADGui, Part
from PySide import QtCore, QtGui, QtUiTools

from . import libAeroShapes


# debug messages handling (off: they were printed in the report view at every property change)
debug = False


def debugMsg(msg, always=False):
    if debug or always:
        FreeCAD.Console.PrintMessage(msg)


# resources path, files
# Chemin vers les ressources dans le répertoire racine du workbench (remonte 4 niveaux: airPlaneNacelle → modules → App → AirPlaneDesign)
apWB_resources_path = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))),
    "resources",
)
apWB_icons_path = os.path.join(apWB_resources_path, "icons")
apWB_icon_png = os.path.join(apWB_icons_path, "nacelle.png")
apWB_icon_xpm = os.path.join(apWB_icons_path, "nacelle.xpm")
apWB_ui_file = os.path.join(apWB_resources_path, "nacelleTaskPanel.ui")
if FreeCAD.GuiUp:
    FreeCADGui.addLanguagePath(":/translations")


# --- the dialog (resources/nacelleTaskPanel.ui) <-> the nacelle properties -------------
# nacelleType values and the radio button that selects each one.
NACELLE_TYPES = {
    "Lyon": "rbLyon",
    "EllipseCos": "rbHoerner",
    "Duhamel": "rbDuhamel",
    "NACA": "rbNACA",
}


def formType(form):
    """(nacelleType, XMaxRel) chosen in the dialog; XMaxRel is only read for Hoerner."""
    for nacelle_type, radio in NACELLE_TYPES.items():
        if getattr(form, radio).isChecked():
            x_max = form.sbXMaxRel.value() if nacelle_type == "EllipseCos" else 0
            return nacelle_type, x_max
    return "NACA", 0


def setFormType(form, nacelle_type):
    """Check the radio button of ``nacelle_type`` (an unknown type falls back on NACA,
    the branch ``Nacelle.execute`` takes for it)."""
    radio = NACELLE_TYPES.get(nacelle_type, "rbNACA")
    getattr(form, radio).setChecked(True)
