# The FreeCAD Airplane Design Workbench
[![Total alerts](https://img.shields.io/lgtm/alerts/g/FredsFactory/FreeCAD_AirPlaneDesign.svg?logo=lgtm&logoWidth=18)](https://lgtm.com/projects/g/FredsFactory/FreeCAD_AirPlaneDesign/alerts/) [![Language grade: Python](https://img.shields.io/lgtm/grade/python/g/FredsFactory/FreeCAD_AirPlaneDesign.svg?logo=lgtm&logoWidth=18)](https://lgtm.com/projects/g/FredsFactory/FreeCAD_AirPlaneDesign/context:python)  
A FreeCAD workbench dedicated to Airplane Design  

**Warning:** This is highly experimental code. Testers are welcome.

![AirPlaneDesign-UI-screen](resources/WingResult.png)

![WingProfile-screenshot](resources/AirplaneDesign001.png)

## Release Notes
**v0.4**: 
New Object : Plane, Wing and WingPanel. 
New Wing generator.
Naca Rib generator.

**v0.3bis**: Nacelle generator by Claude

**v0.3**: NACA Rib generator  
**v0.2**: New release with parametric objects based on a dedicated UI  
**v0.1**: Initial release based on sheet  deprecated!

**v0.001**: 11 July 2018: Initial version

## Prerequisites
* FreeCAD >= v26 (tested on 26.3)
install "Plot"  & "Curved shapes" WorkBench.

## Installation
Use the FreeCAD [Addon Manager](https://github.com/FreeCAD/FreeCAD-addons#installing) from the tools menu to install AirPlaneDesign Workbench.
You will also require Plot and CurvedShapes addons (both also available in the Addon Manager)

## Quickstart
There are various examples available. Under Windows these are in: C:\Users\USERNAME\AppData\Roaming\FreeCAD\Mod\AirPlaneDesign\examples

To create your own from scratch:
After installation a new Airplane Design menu and toolbar will be available
You must first "Create a plane" (you can give it dimensions but it won't be visible)
Ensure the plane is selected in the navigation window and select "Create/Add a wing to plane"
Ensure the wing is selected in the navigation window and select "Wing Wizard"
Click "Fill in Sheet With Example" to create the demo wing

Five ready-made wings (trapezoidal, elliptic, flying wing, polyhedral glider, built-up wing with its structure) are in [docs/exemples](docs/exemples/README.md).

The wizard remembers the settings of your last wing, and can copy and paste its table from and to a spreadsheet: see the [wing wizard tutorial](docs/WIZARD_TUTORIAL.md).

## Usage

The menu contains with the following functions:  
1. Create a rib : you can import DAT file or generate NACA Profile.
1.1 Import a DAT File
Simply copy the DAT File in the folder

![DAT folder](resources/Ribsfolder.png)
1.2 Create a Rib based on a DAT file
In the menu AiplaneDesign select create a RIB, the dialog below appears, click on the tab "Import DAT File".

![DAT folder](resources/RIBSGUI1.png)

Select in the tree the dat file you want to use and define the chord of the rib and clic OK. That's all.
You can change directly in the GUI of the object the Dat File, the chord (in mm). 

1.3 Use the NACA Generator
You can generate Naca profil 4 or 5 digits. In the menu AiplaneDesign select create a RIB, the dialog below appears, click on the tab "NACA Generator". Simply fill the NACA Number, the number of points you want to generate and the chord in mm. A preview is automatically generated. 

![RibGUI](resources/RibGUI.png)


2.Create a wing


![WingGUI](resources/WingGUI.png)

The result

![WingGUI](resources/WingResult.png)



Ability to choose the:  
* Profiles you want to import in the UI (.dat format)  
 **Note:** 2 profiles are installed with the workbench ([eppler 205](wingribprofil/e205.dat) and [eppler 207](wingribprofil/e207.dat)). If you'd like to use different profile(s), simply include said .dat file(s) in to the [`wingribprofil`](wingribprofil/) directory.
 


Nacelle feature :
<img width="1171" alt="Capture d’écran 2021-08-03 à 18 41 35" src="https://user-images.githubusercontent.com/34234759/128053909-fecf1893-7a50-4158-89cf-e6ef3cd580ff.png">


## Languages

The workbench follows FreeCAD's language (*Preferences → General → Language*): **English** (the language of the code) and **French**; German is planned. Restart FreeCAD after changing the language. To maintain the translations: `python scripts/i18n/update_translations.py` (needs `lrelease` from Qt), see [docs/I18N_PLAN.md](docs/I18N_PLAN.md).

## Wing structure

Spars (strip or tube), a wing key and combs cut the ribs and have their own bodies; double click a rib for the rib editor. See [docs/STRUCTURE_TUTORIAL.md](docs/STRUCTURE_TUTORIAL.md).

## Development: reload the code without restarting FreeCAD

After editing the Python code, use the menu entry **Air Plane Design ▸ Reload AirPlaneDesign code**, or in FreeCAD's Python console:

```python
import airplanedesign.live as live; live.reload()
```

Toolbar and menu buttons then run the new code (commands are registered through a proxy, see `airplanedesign/live.py`). Documents that are already open keep the object classes they were loaded with: re-open them to get the new object code. A change of a button's text or icon, or of the list of commands, still needs a restart. `tests/freecad/verify_all.py` (run inside FreeCAD) checks the examples, a reference document and the creation commands.

## Cavity void

* Headless cavity void (no UI, usable from `freecadcmd` scripts): `import airplanedesign.modules.airPlaneCavity.airPlaneCavity as airPlaneCavity`, then `void = airPlaneCavity.makeCavityVoid([(coords, chord, placement), ...], wall)` lofts a root->tip schedule of inward-offset section wires (e.g. `coords` from `generateNacaCoords`) into a cavity void solid ready to cut from a wing envelope.
* Runnable example: `examples/cavity-void-example.py` builds a NACA 0015 wing and cuts its cavity void (`freecadcmd examples/cavity-void-example.py` - artifacts are written to the current directory). `examples/cavity-void-example.FCStd` is a ready-made demo document: it opens with the HollowShell visible - switch on the OuterSkin or CavityVoid in the tree to see them (headless re-runs reproduce the geometry; the saved document's colors and visibility come from a GUI save).
* Cavity void from the GUI: the "Create cavity void" workbench command opens a task panel (NACA section, planform, wall thickness) when nothing is selected; select an APD wing or wing panel first and the command cavities it from its own rib schedule (wall-thickness prompt only).
* Wing Wizard: the panel table's last column, "Cavity wall" (mm), leaves a panel solid when empty or N/A; a number makes that panel hollow with that wall thickness.

## Roadmap

Detailed analysis and phased improvement plan (EN/FR): [docs/IMPROVEMENT_PLAN.md](docs/IMPROVEMENT_PLAN.md)

V0.4 :
- [X] Add NACA profil generator
- [X] Add Preview profil and sheet
- [X] Implement rib thickness and NACA finite TE by adrianinsaval
- [X] Improve wing design UI
- [X] Wing object
- [X] Wing Panel Object
- [ ] Improve RIB file selection 
- [ ] Import profil from UIUC Airfoil Database
- [ ] Add ability to translate workbench
- [ ] Tutorials

Planned next (see docs/IMPROVEMENT_PLAN.md §6–§7, wizard plan in docs/WIZARD_PLAN.md):
- [ ] Wing wizard rebuilt on the current engine, with an elliptical wing tab (plan to validate)
- [ ] Rib / profile editor and wing structure: spars, combs, wing key (plan to validate: docs/STRUCTURE_PLAN.md)
- [ ] Number of intermediate ribs per wing section, with a working rib distribution
- [x] Elliptical leading and trailing edges: menu *Planform shape...* and *New elliptic wing* (workbench menu, after a restart) — chord `c(y) = c0·sqrt(1-(y/b)^2)`, see the figure in docs/IMPROVEMENT_PLAN.md §7

![Elliptic trailing edge](docs/images/elliptic-trailing-edge.png)

V0.5 : Some ideas....
- [ ] Generate Rib from Wing
- [ ] Xfoil integration
- [ ] Increase the width of wizard dialog box so the rotation columns are visible
- [ ] Add option to Automatically generate a mirror wing for the other side
- [ ] Wing wizard remembers settings from previous wing
- [ ] Copy and paste the wing wizard table (eg to and from a spreadsheet)
- [ ] More "complete plane" example files (eg like the GordLoft_4 example)
- [ ] Fuselage design module
- [ ] Add an "open folder" or "install profile" button in the rib design dialog to make it easier to find/add extras
- [ ] ----------
- [ ] ----------

## Feedback
Feedback can be provided via the [discussion thread in english](https://forum.freecadweb.org/viewtopic.php?f=8&t=42208) or [discussion thread in french](https://forum.freecadweb.org/viewtopic.php?f=12&t=40376) on the FreeCAD forums  
Some discussions here : https://forum.freecadweb.org/viewtopic.php?f=3&t=41159&p=356564#p356564

## License
LGPLv2.1  
See [LICENSE](LICENSE) file


