# Example wings / Ailes d'exemple

Five wings built with the wing wizard (and, for the last one, the structure panel), to show
how different the wings you can create are. Open them in FreeCAD with the AirPlaneDesign
workbench installed; double click a wing for the wing editor, a rib for the rib editor.
*Cinq ailes construites avec l'assistant d'aile (et, pour la dernière, le panneau de structure).*

Each document is built the way the workbench is used: a **plane** is created first (*Create a Plane*, with the dimensions of its fuselage), then the wing wizard builds the wing hung on that plane, so the tree shows `plane` → `Wing` → its panels, ribs and structure.

All dimensions are in mm, for one half-wing (the semi-span is the sum of the panel spans).

| File | What it shows | Panels | Ribs | Semi-span | Profile | Structure |
|---|---|---|---|---|---|---|
| `01-trapezoidal-sport-wing.FCStd` | the classic trapezoidal wing: taper 250 → 80 mm, sweep, dihedral and washout (twist 0, -2, -4°) | 3 | 7 | 900 | NACA 2412 | a wing key (straight, 300 mm, with its sleeve) in ribs without thickness |
| `02-elliptic-wing.FCStd` | the **Elliptical wing** tab: both edges on one ellipse (root chord 280, semi-span 900), six panels finer towards the tip, 3 ribs each, dihedral 60 mm, washout -2.5° | 6 | 26 | 900 | NACA 2213 | **2 spars** (a strip spar at 25 % of the chord, perpendicular to the root rib, and a tube spar that follows the leading edge), **2 combs** (behind the first, in front of the second), a wing key; 2 mm ribs |
| `03-flying-wing-reflex.FCStd` | a swept flying wing: root chord 420, sweep 220 + 200 mm, washout -1.5° then -4°, a **reflexed** `.dat` profile (`ag40d-02r`) | 2 | 8 | 800 | AG40d-02r | **2 spars** (strip at 25 %, tube at 62 % of the local chord), **2 combs**, a wing key **inclined like the leading edge**; 2 mm ribs |
| `04-polyhedral-glider.FCStd` | a high aspect ratio glider wing: five panels, **polyhedral** (the dihedral grows from 0 to 150 mm towards the tip), chord 160 → 55 mm | 5 | 17 | 1650 | NACA 4412 | a wing key (400 mm, 10 mm rod) |
| `05-built-up-wing-structure.FCStd` | the **structure**: 2 mm ribs, a strip spar (28 % of the chord, perpendicular to the root rib) with a comb under and over it and a comb behind it, a wing key, and a hollow tube spar that follows the leading edge with a comb in front of it | 2 | 10 | 800 | NACA 2412 | **2 spars**, **4 combs**, a wing key |

Every file has a wing key. Wings 02, 03 and 05 have two spars and two or more combs; 01 and 04 have the key only, to show the skin of a wing without ribs cut.

## How they were made / Comment ils ont été faits

All five were made with the workbench itself, the normal way (driven through the MCP server): a new document, **Create a Plane**, the plane selected and **Wing Wizard** (the settings of the wizard filled in, then *Create*), then, for `02`, `03` and `05`, the **rib editor** on the root rib (*thickness 2 mm*, polygon outline, *Apply to: the whole wing*), and the **Structure** tab of the wing editor (its buttons and its fields: spars, combs beside or around a spar, wing key); `01` and `04` get their wing key from that tab. A picture of each is next to the file (without the skin for `02`, `03` and `05`, to show the structure). `generate_examples.py` rebuilds equivalent documents by script.

## Notes

* `03` uses the profile file `wingribprofil/ag40d-02r.dat` of the workbench: the path is stored in the
  document, so on another installation use *Rib editor → File (.dat)* to point to the same file.
* `02`, `03` and `05` show their structure inside the skin: hide the panels (*Space* on `WingPanel0`, `WingPanel1`...) to see
  the ribs, spars, combs and key; `01` and `04` have only the key, which is inside the skin. The structure is in the folder of the
  wing in the tree; the *Structure* tab of the wing editor edits it.
* They are all valid documents (every object recomputes without error); the surfaces of the panels
  are lofted by the CurvedShapes addon, which must be installed.

## Regenerate them / Les régénérer

`generate_examples.py` rebuilds the five documents (and a `.png` of each when FreeCAD runs with its
interface). Run it in FreeCAD's Python console:

```python
exec(open("<path to>/docs/exemples/generate_examples.py").read())
```

or with `freecadcmd generate_examples.py` (documents only, no pictures).
