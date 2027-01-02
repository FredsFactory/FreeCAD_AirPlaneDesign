# Airplane Design Workbench

The Airplane Design Workbench is an external [FreeCAD](https://www.freecad.org/) workbench for designing airplane components, including wings, ribs and nacelles.

> **Warning:** This workbench is experimental. Testers and feedback are welcome.

![The Airplane Design Workbench in FreeCAD: a three-panel wing with its ribs and structure in the 3D view, and the Wing panel docked on the right (here its Ribs tab)](freecad/AirPlaneDesign/resources/FreeCADScreenshot.png)

### In motion

![Animation: a three-panel wing appears panel by panel, then a tube spar, two strip spars and two combs, then the 3D handles move the span, the tip chord, the sweep and the whole wing, each drag undone with one Ctrl+Z](docs/images/wing-demo.gif)

*The three panels, then the structure (three spars, one of them a tube, and two combs), then the 3D handles: orange = leading edge, cyan = trailing edge, magenta = the whole wing. Recorded on a three-panel example wing: its panels and structure elements are shown one after the other, the handles are used with real mouse events, and every drag is one undo step. `scripts/readme_demo_frames.py` and `scripts/readme_demo_gif.py` redo the recording.*

### A whole aircraft from its three views

![Animation of the aircraft wizard: the aircraft (name, span, profiles, tail), cutting a three-view sheet, scaling the plans, the main points, the shape of the wing with a point redone, of the stabiliser and of the fin, the summary and the generated aircraft](docs/images/aircraft-wizard-demo.gif)

*The aircraft wizard, step by step: describe the aircraft, cut the three-view sheet (numbered proposals, one resizable rectangle per view, rotation and mirror, checked previews), scale the plans on the span, click the main points and the shape of each surface (a wrong point is redone from the list), then generate the wing and the tail, each in its own frame. A guide panel says which point is being entered. Recorded on an invented aircraft drawn by `scripts/aircraft_wizard_demo_frames.py`.*

## Features

- Create planes, wings and wing panels, including elliptical wing planforms.
- Generate ribs from NACA 4- or 5-digit profiles or import `.dat` airfoils.
- Design wing structures with spars, combs and a wing key.
- Create hollow wing panels and cavity voids.
- Build a whole aircraft (wing, stabiliser and fin, or a V tail) from its three views with the aircraft wizard: cut the three-view sheet, scale the plans, click the shape of each surface.
- Build nacelles and explore the included example documents.

## Requirements

- FreeCAD 26.0 or newer (tested on FreeCAD 26.3).
- Python's NumPy package (the CurvedShapes addon is no longer needed).

## Installation

1. In FreeCAD, open **Tools → Addon manager**.
2. Install **AirplaneDesign**.
3. Ensure NumPy is available to FreeCAD's Python environment, then restart FreeCAD and select **Airplane Design** from the workbench selector.

See the [FreeCAD Addon Manager documentation](https://github.com/FreeCAD/FreeCAD-addons#installing) for more information.

## Getting started

1. Create a FreeCAD document and select the Airplane Design workbench.
2. Use **Create a Plane**, then select the plane in the model tree.
3. Open **Wing Wizard**, choose or fill in the example settings, and select **Create**. (Or open the **Aircraft wizard** to build the wing and the tail from a three-view drawing.)
4. Double-click the resulting wing or a rib in the tree to edit it.

See the [user guide](docs/USER_GUIDE.md) for ribs, profiles, cavity voids and development tools. More examples and tutorials:

- [Installing FlexFoil for the profile polars](docs/FLEXFOIL.md) ([français](docs/FLEXFOIL.fr.md))
- [Wing wizard tutorial](docs/WIZARD_TUTORIAL.md)
- [Plans tutorial: an aircraft from its three views](docs/PLANS_TUTORIAL.md)
- [Wing structure tutorial](docs/STRUCTURE_TUTORIAL.md)
- [Five example wings](docs/exemples/README.md)
- [Additional FreeCAD examples](examples/)

## Languages

The workbench follows FreeCAD's language setting (**Preferences → General → Language**). English and French are available; some messages remain in English. Restart FreeCAD after changing the language. See the [translation plan](docs/I18N_PLAN.md) for translation maintenance.

## Development and releases

See the [changelog](CHANGELOG.md) for release notes, the [development tools](scripts/README.md) for testing and debugging, the [improvement plan](docs/IMPROVEMENT_PLAN.md) for development history, and the [roadmap](docs/ROADMAP.md) for the planned versions (0.7 to 0.8.7). Scripts and AI clients use the stable [automation facade](freecad/AirPlaneDesign/automation.py) (see the [skill](skills/airplanedesign-rib-thickness/SKILL.md)); the GUI scenarios are in `tests/freecad/scenarios/`.

## Feedback

Join the FreeCAD forum discussions in [English](https://forum.freecadweb.org/viewtopic.php?f=8&t=42208) or [French](https://forum.freecadweb.org/viewtopic.php?f=12&t=40376).

## License

Licensed under the [GNU Lesser General Public License, version 2.1](LICENSE) or any later version.
The NACA profile generator (`airplanedesign/core/naca.py`) is under the [MIT License](LICENSE-MIT).
