#################################################
#
# Airfoil creation - Aircraft
#
# Copyright (c) F. Nivoix - 2018 - V0.1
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
# ------------------------------------------------------
# AirPlaneDesign
# ------------------------------------------------------

import path_locator

import freecad_imports

# Import des modules FreeCAD avec autocomplétion
try:
    import FreeCAD as App, FreeCADGui as Gui
    from freecad_imports import Vector, Console, Workbench
except ImportError:
    from freecad_imports import (
        App,
        Gui,
        Vector,
        Console,
        FreeCAD,
        FreeCADGui,
        Workbench,
    )

from PySide import QtCore
import os


def setup_debug():
    """Configuration du débogueur VS Code pour FreeCAD"""
    try:
        import debugpy

        # Port pour le débogage
        debug_port = 5678

        # Vérifier si debugpy est déjà en écoute
        if not debugpy.is_client_connected():
            # Configurer debugpy
            debugpy.configure(python="python")

            # Démarrer le serveur de débogage
            debugpy.listen(("localhost", debug_port))

            print(f"🔧 Debug server started on port {debug_port}")
            print("📋 Instructions to connect:")
            print("   1. In VS Code, open the Command Palette (Cmd+Shift+P)")
            print(
                "   2. Type 'Python: Attach using Process ID' or use the launch.json configuration"
            )
            print("   3. Or use 'Python: Attach to Local Process' and select FreeCAD")
            print("⏳ Waiting for debugger to connect...")

            # Optionnel : attendre la connexion (décommentez si nécessaire)
            # debugpy.wait_for_client()
            # print("✅ Débogueur VS Code connecté à FreeCAD")
        else:
            print("✅ Débogueur déjà connecté")

    except ImportError:
        print("⚠️ debugpy n'est pas installé. Installez-le avec : pip install debugpy")
        print("⚠️ debugpy is not installed. Install it with: pip install debugpy")
    except Exception as e:
        print(f"⚠️ Erreur lors de l'initialisation du débogueur : {e}")


# Outils de développement (debugpy, rechargement à chaud, raccourcis) :
# désactivés par défaut, activés seulement avec AIRPLANEDESIGN_DEV=1
# (ex. la tâche VS Code "Launch FreeCAD with Debug").
DEV_MODE = os.environ.get("AIRPLANEDESIGN_DEV") == "1"

if DEV_MODE:
    # Démarrer le débogage
    setup_debug()

    # Importer le module de rechargement pour le développement
    try:
        import scripts.development.reload_workbench as reload_workbench

        print("🔄 Module de rechargement disponible")
        print(
            "💡 Tapez 'reload_workbench.reload()' ou 'reload_workbench.rl()' dans la console pour recharger"
        )

        # Configurer les raccourcis clavier
        import scripts.development.keyboard_shortcuts

    except Exception as e:
        print(f"⚠️ Module de rechargement non disponible : {e}")

# Qt translation handling
# from DraftGui import translate
# from DraftGui import utf8_decode
# the catalogs are plain files (translations/AirPlaneDesign_<lang>.qm), not a Qt resource: FreeCAD loads
# the one of its current language (fr; English is the language of the code and needs none)
FreeCADGui.addLanguagePath(os.path.join(os.path.dirname(path_locator.__file__), "translations"))
FreeCADGui.updateLocale()


smWBpath = os.path.dirname(path_locator.__file__)
smWB_icons_path = os.path.join(smWBpath, "resources", "icons")
global main_smWB_Icon  # lgtm[py/redundant-global-declaration]
main_smWB_Icon = os.path.join(smWB_icons_path, "appicon.svg")

# def QT_TRANSLATE_NOOP(scope, text):
#    return text


# Qt translation handling
def translate(context, text, disambig=None):
    return QtCore.QCoreApplication.translate(context, text, disambig)


class AirPlaneDesignWorkbench(Workbench):
    def __init__(self):
        self.__class__.Icon = main_smWB_Icon
        self.__class__.MenuText = "AirPlaneDesign"
        self.__class__.ToolTip = "A description of my workbench"

    def Initialize(self):
        def QT_TRANSLATE_NOOP(scope, text):
            return text

        # FreeCAD exécute InitGui.py dans un espace de noms séparé : les noms
        # définis au niveau du module ne sont pas visibles ici, d'où ces imports
        # locaux.
        import importlib
        import os
        import FreeCAD

        dev_mode = os.environ.get("AIRPLANEDESIGN_DEV") == "1"

        # "This function is executed when FreeCAD starts"
        # Chaque module enregistre sa commande à l'import. Un échec d'import
        # (CurvedShapes absent, binaire xfoil manquant...) ne doit pas empêcher
        # les autres commandes de se charger.
        # (module, commande) — l'ordre définit celui de la barre d'outils.
        from airplanedesign.live import (
            COMMAND_MODULES,
            MENU_MODULES,
            register_reload_command,
        )

        modules = COMMAND_MODULES

        self.comList = []
        for module_name, command in modules:
            try:
                importlib.import_module(module_name)
                self.comList.append(command)
            except Exception as e:
                FreeCAD.Console.PrintError(
                    f"AirPlaneDesign: cannot load {module_name} "
                    f"(command {command} disabled): {e}\n"
                )

        # commands that only live in the menu
        menu_only = []
        for module_name, command in MENU_MODULES:
            try:
                importlib.import_module(module_name)
                menu_only.append(command)
            except Exception as e:
                FreeCAD.Console.PrintError(
                    f"AirPlaneDesign: cannot load {module_name} "
                    f"(command {command} disabled): {e}\n"
                )

        # creates a new toolbar with your commands
        self.appendToolbar(
            QT_TRANSLATE_NOOP("AirPlaneDesign", "Air Plane Design"), self.comList
        )

        # creates a new menu (with "Reload AirPlaneDesign code": see airplanedesign/live.py)
        register_reload_command()
        self.appendMenu(
            [QT_TRANSLATE_NOOP("AirPlaneDesign", "Air Plane Design")],
            self.comList + menu_only + ["airPlaneDesignReloadCode"],
        )

        # Outils de développement : uniquement avec AIRPLANEDESIGN_DEV=1
        self.devComList = []
        if dev_mode:
            try:
                from scripts.development import reload_commands

                # S'assurer que les commandes sont enregistrées
                if hasattr(reload_commands, "register_commands"):
                    reload_commands.register_commands()

                self.devComList = ["ReloadWorkbench", "ToggleAutoReload"]
                print("🔧 Commandes de rechargement chargées")
            except Exception as e:
                print(f"⚠️ Commandes de rechargement non disponibles : {e}")

        if self.devComList:
            self.appendToolbar(
                QT_TRANSLATE_NOOP("AirPlaneDesign", "Development"), self.devComList
            )
            self.appendMenu(
                [QT_TRANSLATE_NOOP("AirPlaneDesign", "Development")], self.devComList
            )

    def Activated(self):
        # This function is executed when the workbench is activated
        return

    def Deactivated(self):
        # This function is executed when the workbench is deactivated
        return

    def ContextMenu(self, recipient):
        # This is executed whenever the user right-clicks on screen
        # "recipient" will be either "view" or "tree"
        self.appendContextMenu(
            "AirPlaneDesignInitPlane", self.comList
        )  # add commands to the context menu

    def GetClassName(self):
        # this function is mandatory if this is a full python workbench
        return "Gui::PythonWorkbench"


Gui.addWorkbench(AirPlaneDesignWorkbench())
