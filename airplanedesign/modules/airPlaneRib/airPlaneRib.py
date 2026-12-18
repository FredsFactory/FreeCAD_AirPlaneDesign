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

__title__ = "FreeCAD airPlaneRib"
__author__ = "F. Nivoix"
__url__ = "https://fredsfactory.fr"

import freecad_imports

# Import des modules FreeCAD avec autocomplétion
try:
    # Import direct si dans FreeCAD

    import FreeCAD, FreeCADGui, os, math
    from freecad_imports import App, Gui, Vector, Console  # Pour l'autocomplétion
except ImportError:
    # Import des stubs si hors FreeCAD
    from freecad_imports import App, Gui, Vector, Console
    import os, math

from PySide import QtCore
from PySide import QtGui
from airplanedesign.paths import resolve_profile_path
from airplanedesign.paths import ui_path
from .airPlaneAirFoil import process
from .airPlaneDesignProfilUI import SelectObjectUI
from .airPlaneAirFoilNaca import generateNaca

import numpy as np

# XFoil (binaire natif) et Plot (addon) sont importés à la demande dans
# xfoilSimulation() : leur absence ne doit pas empêcher le workbench de charger.


FreeCADGui.addLanguagePath(":/translations")
# Chemin vers les icônes dans le répertoire racine du workbench (remonte 4 niveaux: airPlaneRib → modules → App → AirPlaneDesign)
smWB_icons_path = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))),
    "resources",
    "icons",
)


# Qt translation handling
def translate(context, text, disambig=None):
    return QtCore.QCoreApplication.translate(context, text, disambig)


APP_CONTEXT_PROPERTY = "App::Property"
APP_PROPERTY_BOOL = "App::PropertyBool"


class WingRib:

    def __init__(
        self,
        obj,
        _profil,
        _nacagene,
        _nacaNbrPoint,
        _chord=100,
        _x=0,
        _y=0,
        _z=0,
        _xrot=0,
        _yrot=0,
        _zrot=0,
        _rot=0,
        _thickness=0,
        _useSpline=True,
        _finite_TE=False,
        _splitSpline=False,
    ):
        """Rib properties"""
        obj.Proxy = self
        obj.addProperty(
            "App::PropertyFile",
            "RibProfil",
            "Rib",
            QtCore.QT_TRANSLATE_NOOP(APP_CONTEXT_PROPERTY, "Profil type"),
        ).RibProfil = _profil
        if _nacagene == True:
            obj.addProperty(
                "App::PropertyString",
                "NacaProfil",
                "NacaProfil",
                QtCore.QT_TRANSLATE_NOOP(APP_CONTEXT_PROPERTY, "Naca Profil"),
            ).NacaProfil = _profil
        else:
            obj.addProperty(
                "App::PropertyString",
                "NacaProfil",
                "NacaProfil",
                QtCore.QT_TRANSLATE_NOOP(APP_CONTEXT_PROPERTY, "Naca Profil"),
            ).NacaProfil = ""

        obj.addProperty(
            "App::PropertyInteger",
            "NacaNbrPoint",
            "NacaProfil",
            QtCore.QT_TRANSLATE_NOOP(APP_CONTEXT_PROPERTY, "Naca Number of Points"),
        ).NacaNbrPoint = _nacaNbrPoint
        obj.addProperty(
            APP_PROPERTY_BOOL,
            "finite_TE",
            "NacaProfil",
            QtCore.QT_TRANSLATE_NOOP(
                APP_CONTEXT_PROPERTY, "Use a finite thickness at TE"
            ),
        ).finite_TE = _finite_TE
        obj.addProperty(
            APP_PROPERTY_BOOL,
            "useSpline",
            "Rib",
            QtCore.QT_TRANSLATE_NOOP(APP_CONTEXT_PROPERTY, "use Spline"),
        ).useSpline = _useSpline
        obj.addProperty(
            APP_PROPERTY_BOOL,
            "splitSpline",
            "Rib",
            QtCore.QT_TRANSLATE_NOOP(
                APP_CONTEXT_PROPERTY, "split spline in lower and upper side"
            ),
        ).splitSpline = _splitSpline
        obj.addProperty(
            "App::PropertyLength",
            "Chord",
            "Rib",
            QtCore.QT_TRANSLATE_NOOP(APP_CONTEXT_PROPERTY, "Chord"),
        ).Chord = _chord
        obj.addProperty(
            "App::PropertyLength",
            "Thickness",
            "Rib",
            QtCore.QT_TRANSLATE_NOOP(APP_CONTEXT_PROPERTY, "Thickness"),
        ).Thickness = _thickness
        obj.addProperty(
            "App::PropertyLength",
            "wingkey",
            "Rib",
            QtCore.QT_TRANSLATE_NOOP(APP_CONTEXT_PROPERTY, "Wing Key"),
        )
        obj.addProperty(
            "App::PropertyVectorList",
            "Coordinates",
            "Rib",
            "Vector list that defines the airfoil's geometry",
        ).Coordinates = []

        obj.Placement = FreeCAD.Placement(
            FreeCAD.Vector(_x, _y, _z),
            FreeCAD.Rotation(FreeCAD.Vector(_xrot, _yrot, _zrot), _rot),
            FreeCAD.Vector(0, 0, 0),
        )

        # List Geometry to edit list of points

    # Properties added after the first release, with their defaults. Documents
    # saved by older versions do not have them.
    _OPTIONAL_PROPERTIES = (
        ("App::PropertyInteger", "NacaNbrPoint", "NacaProfil", 0),
        (APP_PROPERTY_BOOL, "finite_TE", "NacaProfil", False),
        (APP_PROPERTY_BOOL, "useSpline", "Rib", True),
        (APP_PROPERTY_BOOL, "splitSpline", "Rib", False),
        ("App::PropertyLength", "Thickness", "Rib", 0),
        ("App::PropertyLength", "wingkey", "Rib", 0),
        ("App::PropertyVectorList", "Coordinates", "Rib", []),
    )

    def onDocumentRestored(self, fp):
        """Re-attach the proxy and add properties missing from old documents."""
        fp.Proxy = self
        for ptype, name, group, default in self._OPTIONAL_PROPERTIES:
            if name not in fp.PropertiesList:
                fp.addProperty(ptype, name, group, "")
                setattr(fp, name, default)
        # profile saved with an absolute path from another install
        fixed = resolve_profile_path(fp.RibProfil)
        if fixed != fp.RibProfil:
            FreeCAD.Console.PrintWarning(
                "%s: profile %s not found, using %s\n"
                % (fp.Name, fp.RibProfil, fixed)
            )
            fp.RibProfil = fixed

    def onChanged(self, fp, prop):
        """Do something when a property has changed"""
        if fp.Document is None or fp.Document.Restoring:
            return
        if (str(prop) == "RibProfil") and (
            fp.PropertiesList.__contains__("Coordinates")
        ):
            print("Rib onChanged:")
            fp.Coordinates = []
        if str(prop) == "wingkey":
            print("Clef d'aile")

    def execute(self, fp):
        #   Do something when doing a recomputation, this method is mandatory
        # print("--------  Rib execute  --------")

        if fp.NacaProfil == "":
            face, fp.Coordinates = process(
                fp.RibProfil,
                fp.Chord,
                fp.Placement.Base.x,
                fp.Placement.Base.y,
                fp.Placement.Base.z,
                fp.Placement.Rotation.Axis.x,
                fp.Placement.Rotation.Axis.y,
                fp.Placement.Rotation.Axis.z,
                math.degrees(fp.Placement.Rotation.Angle),
                fp.useSpline,
                fp.splitSpline,
                fp.Coordinates,
            )
        else:
            face, fp.Coordinates = generateNaca(
                fp.NacaProfil,
                fp.NacaNbrPoint,
                fp.finite_TE,
                True,
                fp.Chord,
                fp.Placement.Base.x,
                fp.Placement.Base.y,
                fp.Placement.Base.z,
                fp.Placement.Rotation.Axis.x,
                fp.Placement.Rotation.Axis.y,
                fp.Placement.Rotation.Axis.z,
                math.degrees(fp.Placement.Rotation.Angle),
                fp.useSpline,
                fp.splitSpline,
            )
        # FreeCAD.Console.PrintMessage("After Rib generation\n")
        # Xfoil
        fp.Placement = FreeCAD.Placement(
            FreeCAD.Vector(
                fp.Placement.Base.x, fp.Placement.Base.y, fp.Placement.Base.z
            ),
            FreeCAD.Rotation(
                FreeCAD.Vector(
                    fp.Placement.Rotation.Axis.x,
                    fp.Placement.Rotation.Axis.y,
                    fp.Placement.Rotation.Axis.z,
                ),
                math.degrees(fp.Placement.Rotation.Angle),
            ),
        )  # , FreeCAD.Vector(0,0,0))
        if fp.Thickness != 0:
            fp.Shape = face.extrude(FreeCAD.Vector(0, fp.Thickness, 0))
            print("f")
        else:
            # fp.Shape = Part.Face(Part.Wire(fp.Coordinates))
            fp.Shape = face
        # fp.Placement=FreeCAD.Placement(FreeCAD.Vector(0,0,0),FreeCAD.Rotation(FreeCAD.Vector(fp.Placement.Rotation.Axis.x,fp.Placement.Rotation.Axis.y,fp.Placement.Rotation.Axis.z),fp.Placement.Rotation.Angle))


class RibTaskPanel:
    """A TaskPanel for the Rib"""

    def __init__(self, vobj):
        self.obj = vobj
        path_to_ui = ui_path("ribTaskPanel.ui")
        self.form = FreeCADGui.PySideUic.loadUi(path_to_ui)
        self.update(vobj)
        self.form.xfoilSimulation.clicked.connect(self.xfoilSimulation)

    def isAllowedAlterSelection(self):
        return True

    def isAllowedAlterView(self):
        return True

    def getStandardButtons(self):
        return int(QtGui.QDialogButtonBox.Ok)

    def updateGraphicsViewRib(self):
        # coords=_coords
        fp = self.obj.Object
        coords = fp.Coordinates

        for row_number, row_data in enumerate(coords):
            self.form.profilTable.insertRow(row_number)
            for col_number, data in enumerate(row_data):
                self.form.profilTable.setItem(
                    row_number, col_number, QtGui.QTableWidgetItem(str(data))
                )

        scale = self.form.chord.value() * 2
        scene = QtGui.QGraphicsScene()
        self.form.ribView.setScene(scene)

        points = []
        first_v = None
        last_v = None
        for v in coords:
            if first_v is None:
                first_v = v
            # End of if first_v is None
            # Line between v and last_v if they're not equal
            if (last_v != None) and (last_v != v):
                points.append(QtCore.QPointF(last_v.x * scale, -last_v.z * scale))
                points.append(QtCore.QPointF(v.x * scale, -v.z * scale))
            # End of if (last_v != None) and (last_v != v)
            # The new last_v
            last_v = v

        # End of for v in upper
        # close the wire if needed
        if last_v != first_v:
            points.append(QtCore.QPointF(last_v.x * scale, -last_v.z * scale))
            points.append(QtCore.QPointF(first_v.x * scale, -first_v.z * scale))
        item = QtGui.QGraphicsPolygonItem(QtGui.QPolygonF(points))
        item.setPen(QtGui.QPen(QtCore.Qt.blue))
        scene.addItem(item)
        self.form.ribView.setFocus()
        self.form.ribView.show()
        return

    def update(self, vobj):
        "fills the dialog with rib properties"

        self.form.thickness.setValue(vobj.Object.Thickness)
        self.form.chord.setValue(vobj.Object.Chord)
        self.form.kingOfLines.setChecked(vobj.Object.useSpline)

        self.form.fileName.setText(vobj.Object.RibProfil)

        self.form.NACANumber.setText(vobj.Object.NacaProfil)
        self.form.nacaNbrPoint.setValue(vobj.Object.NacaNbrPoint)
        self.form.finite_TE.setChecked(vobj.Object.finite_TE)

        for row_number, row_data in enumerate(vobj.Object.Coordinates):
            self.form.profilTable.insertRow(row_number)
            for col_number, data in enumerate(row_data):
                self.form.profilTable.setItem(
                    row_number, col_number, QtGui.QTableWidgetItem(str(data))
                )
        self.updateGraphicsViewRib()

    def accept(self):
        """Update properties of Rib"""
        print("Update properties of Rib")
        fp = self.obj.Object
        fp.Thickness = self.form.thickness.value()
        fp.Chord = self.form.chord.value()
        fp.useSpline = self.form.kingOfLines.isChecked()

        print("-bug-------------------------------")
        fp.RibProfil = self.form.fileName.text()
        print(self.form.fileName.text())
        print("-bug-------------------------------")

        FreeCAD.ActiveDocument.recompute()
        FreeCADGui.ActiveDocument.resetEdit()
        return True

    def xfoilSimulation(self):
        # Imports paresseux : XFoil (binaire natif, macOS uniquement pour
        # l'instant) et Plot (addon) sont optionnels.
        try:
            from airplanedesign.xfoil.xfoil import XFoil
            from airplanedesign.xfoil.model import Airfoil
        except Exception as e:
            Console.PrintError(f"AirPlaneDesign: XFoil unavailable: {e}\n")
            return
        try:
            import Plot
        except ImportError:
            try:
                import FreeCAD.Plot as Plot
            except ImportError:
                Console.PrintError(
                    "AirPlaneDesign: the Plot workbench addon is required "
                    "to display XFoil results.\n"
                )
                return

        xx = []
        yy = []
        for vect in self.obj.Object.Coordinates:
            xx.append(vect[0])
            yy.append(vect[2])

        try:
            xf = XFoil()
        except Exception as e:
            Console.PrintError(f"AirPlaneDesign: cannot start XFoil: {e}\n")
            return
        xf.airfoil = Airfoil(np.array(xx), np.array(yy))

        xf.max_iter = 40
        # Cl=Cz coefficients de portance
        # Cd =Cx coefficients de trainée
        # Cm coefficients de moment
        for i in [100000, 200000, 500000]:
            xf.Re = i
            cl, cd, cm, cp = xf.a(0)
            print("cl", cl)
            # trainée / portance
            Plot.plot(cl, cd)

    def retranslateUi(self, TaskPanel):
        # TaskPanel.setWindowTitle(QtGui.QApplication.translate("draft", "Faces", None))
        self.addButton.setText(QtGui.QApplication.translate("draft", "Update", None))


class ViewProviderWingRib:
    def __init__(self, obj):
        """Set this object to the proxy object of the actual view provider"""
        obj.Proxy = self

    def getDefaultDisplayMode(self):
        """Return the name of the default display mode. It must be defined in getDisplayModes."""
        return "Flat Lines"

    def getIcon(self):
        """Return the icon in XPM format which will appear in the tree view. This method is\
            optional and if not defined a default icon is shown."""
        return os.path.join(smWB_icons_path, "rib.xpm")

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
        taskd = RibTaskPanel(vobj)
        FreeCADGui.Control.showDialog(taskd)
        return True


class CommandWingRib:
    "the WingPanel command definition"

    def GetResources(self):
        iconpath = os.path.join(smWB_icons_path, "rib.svg")
        return {
            "Pixmap": iconpath,
            "MenuText": QtCore.QT_TRANSLATE_NOOP("Create_a_Rib", "Create a Rib"),
        }

    def IsActive(self):
        return not FreeCAD.ActiveDocument is None

    def Activated(self):
        editor = SelectObjectUI()
        editor.setupUi()
        r = editor.form.exec_()
        if r:
            if editor.form.NACANumber.text() == "":
                b = editor.filePath
                a = FreeCAD.ActiveDocument.addObject("Part::FeaturePython", "wrib")
                WingRib(
                    a,
                    b,
                    False,
                    0,
                    editor.form.chord.value(),
                    0,
                    0,
                    0,
                    1,
                    0,
                    0,
                    0,
                    editor.form.thickness.value(),
                    editor.form.useSpline.isChecked(),
                    _splitSpline=editor.form.splitSpline.isChecked(),
                )
                ViewProviderWingRib(a.ViewObject)
            else:
                b = editor.form.NACANumber
                a = FreeCAD.ActiveDocument.addObject("Part::FeaturePython", "wrib")
                WingRib(
                    a,
                    b.text(),
                    True,
                    int(editor.form.nacaNbrPoint.value()),
                    editor.form.chord.value(),
                    0,
                    0,
                    0,
                    1,
                    0,
                    0,
                    0,
                    editor.form.thickness.value(),
                    editor.form.useSpline.isChecked(),
                    editor.form.finite_TE.isChecked(),
                    editor.form.splitSpline.isChecked(),
                )
                ViewProviderWingRib(a.ViewObject)
            FreeCAD.ActiveDocument.recompute()
        else:
            FreeCAD.Console.PrintMessage("Rib creation canceled")


if FreeCAD.GuiUp:
    # Register the FreeCAD command
    FreeCADGui.addCommand("airPlaneDesignWRib", CommandWingRib())
