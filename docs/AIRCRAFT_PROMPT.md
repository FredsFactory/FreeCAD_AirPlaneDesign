# Make a whole aircraft with Claude: a prompt skeleton

[Version française](AIRCRAFT_PROMPT.fr.md)

This document lists what to describe and gives a prompt to copy so that Claude builds an aircraft with the workbench. It follows the state of the workbench: what is not done yet is marked, with its step in the [roadmap](ROADMAP.md).

**You need:** FreeCAD with the AirPlaneDesign workbench, and either a FreeCAD MCP server connected to Claude (Claude works in the open FreeCAD), or Claude Code with `freecadcmd` (Claude writes a script, no interface). In both cases Claude goes through `airplanedesign/automation.py`.

## What to describe

What is not given takes a default value or is asked for.

| # | Element | To say | Default |
|---|---|---|---|
| 1 | **Project** | name, description, folder and name of the file | `Aircraft`, not saved |
| 2 | **Kind of aircraft and use** | trainer, aerobatic, glider, scale model; power. It helps Claude propose values, the workbench derives nothing from it | — |
| 3 | **General dimensions** | span (100 to 20,000 mm), length, or the scale and dimensions of the real aircraft; target mass (g) | span 1600 mm |
| 4 | **Three-view drawing** | path of the image, known dimensions (span, length) | proportions of the span |
| 5 | **Wing** | panels: span, chords, sweep (mm), dihedral (mm, rise of the tip), twist (°), intermediate ribs; profile; shape (straight or elliptic); incidence | aspect ratio 7, `NACA 2412` |
| 6 | **Tail** | conventional (stabiliser and fin) or V (angle); panels and profiles; position of the nose and of the roots | conventional, `NACA 0009` |
| 7 | **Moving parts** | ailerons, flaps, elevator, rudder, or all-moving; span range, hinge (% of the chord), gap, parts of the rudder that go beyond the fin | none |
| 8 | **Structure of the wing and the tail** | spars (flat or tube), wing key, combs, lightening, rib thickness | none |
| 9 | **Fuselage** | outlines or stations (width, height, height of the axis, shape of the section); wing high, middle or low; seats; propeller spinner length (`spinner`, 0 = none) and diameter (`spinner_diameter`, 0 = that of the fuselage) | plain, low wing, seats cut |
| 10 | **Structure of the fuselage** | motor former and formers (position, thickness; on the leading or trailing edge of the wing), lightening, stringers (flat or round, rigid or flexible, angle); flexible stringers follow the computed sections | motor former 4 mm, formers 3 mm with a 20 mm rim, two 5 × 5 mm stringers |
| 11 | **Manufacturing** | method of each surface, width of the tool's cut, building tabs, export folder | none |
| 12 | **Checks and deliverables** | static margin, target wing loading, CSV of the quantities, DXF, screenshots | static margin 10 % |

**Frame:** millimetres; X from the nose to the tail, Y to the right wing, Z up.

## The skeleton

Copy it, replace the `<...>` and delete the lines you do not need.

```text
Build a whole aircraft with the FreeCAD AirPlaneDesign workbench.

Working rules
- Use only the functions of airplanedesign/automation.py; read their docstrings before calling them.
- Check "ok", "warnings" and "invalid" after each call. If a function refuses, give me the reason; do not work around the workbench.
- If an important value is missing or two of them disagree, ask me. Say every value you assumed.
- Work by steps (surfaces, moving parts, structure, fuselage, manufacturing) and show me a screenshot after each.
- Do not overwrite an existing file without asking me.
- To change an aircraft already built, keep it and make a new version (build_aircraft with new_version), unless I ask to overwrite it.

Project
- Name: <name>; description: <...>
- Save in: <folder/file.FCStd>
- Kind and use: <...>
- Span: <mm>; length: <mm>; target mass: <g>
- Three-view drawing: <path of the image> (known dimensions: <...>). Read the shapes on the image and give me the values before building.

Wing
- Profile: <NACA 2412 or .dat file>; incidence: <°>; shape: <straight | elliptic>
- Panel 1: span <mm>, root chord <mm>, tip chord <mm>, sweep <mm>, dihedral <mm>, twist <°>, intermediate ribs <n>
- Panel 2: <...>

Tail
- <conventional | V, angle °>
- Stabiliser: <panels>, profile <...>
- Fin: <panels>, profile <...>

Moving parts
- Ailerons: from <mm> to <mm>, hinge <%>, gap <mm>
- Flaps: <...>
- Elevator: <... | all-moving>; rudder: <... | all-moving>, beyond the root or the tip <...>

Structure of the wing and the tail
- Spars: <flat w x h | tube ø x wall>, at <%> of the chord, from <mm> to <mm>
- Wing key: ø <mm>, length <mm>
- Combs: <...>
- Lightening: <shape, number, least material>
- Rib thickness: <mm per panel>

Fuselage
- Shape: <outlines read on the drawing | stations: x, width, height, z, section>
- Wing: <high | middle | low>; seats: <yes | no>

Structure of the fuselage
- Motor former <mm> from the nose, thickness <mm>
- Formers: <positions, or number per segment>, thickness <mm>, lightening <none | opening | crossbars | holes | rectangular passage>
- Stringers: <flat w x t | round ø>, <rigid | flexible>, angle <°>
- Motor former: drilled, four screws <width> x <height> mm, <diameter> mm, central hole <diameter> mm.
- Reinforcements at the wing and tail: <doubler glued behind | thicker former | none>; building tabs (upside down T, traditional build): <yes, width mm | no>.
- Formers to put on the leading or trailing edge of the wing: <which ones | none>.
- Hatch (beta, experimental): from <x> to <x> mm, <depth> mm deep, or none.
- Canopy (beta, experimental): top line <points x, z on the profile>, width <mm>, frames on the formers, or none.

Manufacturing
- Method: traditional build; width of cut <mm>; building tabs: <yes | no>
- Export folder: <...>

Checks and deliverables
- Static margin: <%>; target wing loading: <g/dm²>
- Give the table of the quantities and the centre of gravity; export the CSV and the DXF.
```

## The functions used

| Step | Functions |
|---|---|
| Whole aircraft | `build_aircraft`, `aircraft_spec`, `describe_plane` |
| Surfaces | `create_wing`, `apply_planform`, `set_root_incidence`, `set_wing_role`, `set_wing_symmetry`, `wrap_wing_in_frame`, `set_frame_placement`, `check_wing`, `wing_quantities` |
| Station helpers (JSON) | `station_schedule`, `section_coords_mm`, `station_point`, `station_points` |
| Panels and ribs | `list_panels`, `set_panel`, `insert_panel`, `duplicate_panel`, `delete_panel`, `set_rib`, `set_rib_thickness`, `set_panel_rib_thickness` |
| Structure and moving parts | `list_structure`, `add_spar`, `add_key`, `add_comb`, `add_lightening`, `add_control_surface`, `add_all_moving`, `set_structure`, `duplicate_structure`, `move_structure`, `remove_structure` |
| Fuselage | `create_fuselage`, `set_fuselage`, `describe_fuselage`, `fuselage_from_outlines`, `propose_fuselage_outlines`, `assemble_aircraft`, `list_fuselage_segments`, `set_fuselage_segment`, `split_fuselage_segment`, `duplicate_fuselage_segment`, `delete_fuselage_segment` |
| Formers and stringers | `create_fuselage_structure`, `describe_fuselage_structure`, `add_fuselage_former`, `set_fuselage_former`, `delete_fuselage_former`, `set_fuselage_segment_formers`, `make_fuselage_segment_former` (a former in a segment; ask before making it again), `add_fuselage_stringer`, `set_fuselage_stringer`, `delete_fuselage_stringer`, `duplicate_fuselage_former`, `move_fuselage_former`, `reinforce_fuselage_formers`, `set_fuselage_building_tabs`, `set_fuselage_hatch`, `delete_fuselage_hatch`, `set_fuselage_canopy`, `delete_fuselage_canopy`, `move_fuselage_former_to_wing`, `regenerate_fuselage_formers` (deletes and makes the formers again: ask for it explicitly), `set_fuselage_manufacturing` |
| Manufacturing | `set_manufacturing`, `make_building_tabs`, `remove_building_tabs`, `export_parts`, `export_fuselage_parts` |
| Quantities | `model_quantities`, `set_model_data`, `export_model_quantities` |

The station helpers use the workbench frame: span along Y, chord and quarter-chord sweep along X, angles in degrees, and twist interpolating linearly from the root twist to the tip twist (`TipTwist`). Non-finite numbers and non-positive chords are refused in JSON.

## Not possible yet

Leave these out of the prompt, or give them as information only.

| Subject | Step |
|---|---|
| Plank (flat plate) profiles | 8.4.4 |
| 3D printing, hot wire (files) | 8.6.7, 8.6.8 |
| Machining paths and G-code (CAM workbench) | 8.6.10 |
| Polars and aerodynamic analysis of the profiles (XFoil removed, FlexFoil to come) | 0.9.2 |
| Fuselage shell, motor, landing gear | not planned |
| Adding and scaling plan images from a script (in the wizard, with the mouse) | not planned |

## Keeping this document up to date

A feature of the roadmap is finished only when this document and its French version describe it: the element to say, its line in the skeleton, its function, and its removal from "Not possible yet". `tests/test_aircraft_prompt.py` fails when a function of the API is named in neither version.
