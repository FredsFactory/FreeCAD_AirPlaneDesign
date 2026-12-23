#!/usr/bin/env freecadcmd
"""Tail example (roadmap 8.0.4): a main wing with a fin and a stabiliser, each in a frame of its own. Run it IN THE
FREECAD INTERFACE (for example ``exec(open("examples/tail-example.py").read())`` in the Python console, from the workbench
folder): a document saved by ``freecadcmd`` has no view providers, and a double click on a rib would then open nothing.
Without the interface it still builds the document (the tests do) and warns.

It writes ``examples/Tail-example.FCStd`` (a T-tail: the stabiliser stands on top of the fin). The numbers are in
``airplanedesign/modules/airPlanePlane/tailExample.py``; ``buildTail(doc, t_tail=False)`` gives a conventional tail, with the
stabiliser on the axis of the fuselage. Move the frame of a surface (its *Placement*) to place it, edit its ribs as any wing."""
import os
import sys

import FreeCAD

HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.path.join(os.getcwd(), "examples")
if not os.path.isdir(HERE) or not os.path.isfile(os.path.join(HERE, "tail-example.py")):
    import airplanedesign.paths as _paths  # exec() from a console: the folder of the workbench

    HERE = os.path.join(_paths.ROOT_DIR, "examples")
ROOT = os.path.dirname(HERE)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from airplanedesign.modules.airPlanePlane.tailExample import buildTail

if not FreeCAD.GuiUp:
    print("WARNING: no interface, the views of the objects (rib editor on a double click...) will not be saved: run it in FreeCAD")
doc = FreeCAD.newDocument("Tail-example")
buildTail(doc, t_tail=True)
target = os.path.join(HERE, "Tail-example.FCStd")
doc.saveAs(target)
print("written", target)
