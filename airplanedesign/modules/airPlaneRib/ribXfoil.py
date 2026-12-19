"""XFoil simulation of a rib profile (optional: needs the native XFoil binary and the
Plot addon)."""

import numpy as np

import FreeCAD

Console = FreeCAD.Console


def xfoilSimulation(rib):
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
    for vect in rib.Coordinates:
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

