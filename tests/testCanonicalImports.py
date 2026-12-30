#!/usr/bin/env freecadcmd
#################################################
#
# Canonical-module import regression - Aircraft
#
# Copyright (c) RedxHerring - 2026 - V0.1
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
"""Gate test for the canonical headless module paths.  Run from the repo
root, NO arguments:

    freecadcmd tests/testCanonicalImports.py

Headless consumers (freecadcmd scripts) import the maintained code by
its canonical ``airplanedesign.modules.*`` path; there are no top-level
re-export shims for these three modules.  This gate pins that contract:
all three canonical modules import headless, resolve to their files
under ``airplanedesign/modules/`` in this tree, and expose the symbols
consumers call.

Plain asserts + printed summary; non-zero exit on failure (freecadcmd 1.1.4
returns 0 on an uncaught exception, so the failure path calls sys.exit(1)
explicitly).
"""
__title__ = "FreeCAD canonical-module import tests"
__author__ = "RedxHerring"
__url__ = "https://fredsfactory.fr"

import os
import sys
import traceback

try:  # stream the gate report even when piped - and do not lose it on exit(1)
    sys.stdout.reconfigure(line_buffering=True)
except AttributeError:
    pass

# uninstalled checkout: the workbench root is the parent of tests/
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

# GUI modules already loaded before the imports under test: FreeCAD 26.3's
# freecadcmd registers FreeCADGui at start-up, so the check is on what the
# imports ADD.
_GUI_NAMES = ('PySide', 'FreeCADGui')
_GUI_BEFORE = {m for m in _GUI_NAMES if m in sys.modules}

import airplanedesign.modules.airPlaneRib.airPlaneAirFoilNaca as airPlaneAirFoilNaca
import airplanedesign.modules.airPlaneCavity.airPlaneCavity as airPlaneCavity
import airplanedesign.modules.airPlaneStation.airPlaneStation as airPlaneStation

# captured right after importing the modules under test, before any other
# workbench import can muddy sys.modules
PURITY_OK = not ({m for m in _GUI_NAMES if m in sys.modules} - _GUI_BEFORE)


def gatePurity():
    assert PURITY_OK, "canonical-module imports pulled in the GUI"


def gateCanonicalFiles():
    expected = {
        airPlaneAirFoilNaca: os.path.join(
            "airplanedesign", "modules", "airPlaneRib", "airPlaneAirFoilNaca.py"),
        airPlaneCavity: os.path.join(
            "airplanedesign", "modules", "airPlaneCavity", "airPlaneCavity.py"),
        airPlaneStation: os.path.join(
            "airplanedesign", "modules", "airPlaneStation", "airPlaneStation.py"),
    }
    for mod, rel in expected.items():
        f = os.path.realpath(mod.__file__)
        assert f == os.path.join(os.path.realpath(ROOT), rel), \
            "%s loaded from %s, not %s" % (mod.__name__, f, rel)


def gateSymbols():
    for name in ("generateNacaCoords", "generateNaca", "naca4", "naca5"):
        assert hasattr(airPlaneAirFoilNaca, name), \
            "airPlaneAirFoilNaca lacks %s" % name
    for name in ("offsetProfileCoords", "offsetSectionWire",
                 "maxFeasibleWall", "makeCavityVoid"):
        assert hasattr(airPlaneCavity, name), \
            "airPlaneCavity lacks %s" % name
    for name in ("Station", "linearSchedule", "sectionCoordsMm",
                 "periodicWire"):
        assert hasattr(airPlaneStation, name), \
            "airPlaneStation lacks %s" % name


def gateSmoke():
    # one call per module through the canonical imports only
    coords = airPlaneAirFoilNaca.generateNacaCoords(
        "0012", 40, False, True, 1, 0, 0, 0, 0, 0, 0)
    assert len(coords) == 81, \
        "generateNacaCoords returned %d points, expected 81" % len(coords)
    ends = airPlaneStation.linearSchedule(4000.0, 2000.0, 20000.0, 0.10, 0.35)
    assert len(ends) == 2 and ends[0].chordMm == 4000.0 \
        and ends[1].chordMm == 2000.0, \
        "linearSchedule default ends do not carry root/tip chord"
    wire = airPlaneCavity.offsetSectionWire(coords, 4000.0, 20.0)
    assert len(wire.Edges) == 3 and wire.isValid() and wire.isClosed(), \
        "airPlaneCavity wire is not the 3-edge closed wire"


def main():
    gates = [
        ("import purity (no new PySide / FreeCADGui)", gatePurity),
        ("canonical modules resolve to airplanedesign/modules/* in-tree",
         gateCanonicalFiles),
        ("consumer symbols exposed on all three canonical modules",
         gateSymbols),
        ("one smoke call per canonical module", gateSmoke),
    ]
    failed = []
    for name, fn in gates:
        try:
            fn()
            print("PASS  %s" % name)
        except AssertionError as err:
            failed.append(name)
            print("FAIL  %s: %s" % (name, err))
    print("%d/%d gates pass" % (len(gates) - len(failed), len(gates)))
    if failed:
        sys.stdout.flush()
        sys.exit(1)


try:  # freecadcmd can return 0 after an uncaught exception: never let it eat the failure
    main()
except SystemExit:
    raise
except Exception:
    traceback.print_exc()
    sys.stdout.flush()
    sys.exit(1)
