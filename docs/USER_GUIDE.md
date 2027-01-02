# Airplane Design user guide

*Français : [guide utilisateur](USER_GUIDE.fr.md).*

For installation and a quick start, see the [README](../README.md). This guide covers the whole workbench; the [wing wizard](WIZARD_TUTORIAL.md), [wing structure](STRUCTURE_TUTORIAL.md) and [plans](PLANS_TUTORIAL.md) tutorials go into more detail (they are in English).

## Contents

1. [The commands](#the-commands)
2. [A first wing in five steps](#a-first-wing-in-five-steps)
3. [Creating a plane](#creating-a-plane)
4. [The aircraft wizard](#the-aircraft-wizard)
5. [Creating a wing](#creating-a-wing)
6. [Changing a wing](#changing-a-wing)
7. [Wing quantities](#wing-quantities)
8. [Moving and shaping a wing with the 3D handles](#moving-and-shaping-a-wing-with-the-3d-handles)
9. [Ribs and profiles](#ribs-and-profiles)
10. [Wing structure](#wing-structure)
11. [Plans: the three views of a model](#plans-the-three-views-of-a-model)
12. [Example wings](#example-wings)
13. [Nacelles](#nacelles)
14. [Cavity voids](#cavity-voids)
15. [Languages](#languages)
16. [Documents made with an older release](#documents-made-with-an-older-release)
17. [Reloading code during development](#reloading-code-during-development)

## The commands

The **Air Plane Design** menu holds every command, in groups (the plane; create; edit; wing tools) with a sub-menu for the nacelle and one for the cavity. The commands that have an icon are in three toolbars: **Wing** (the plane, wing, panel, rib, wizard and the editors), **Nacelle** and **Cavity**.

**What an editing icon does with the selection.** *Edit the wing...* and *Wing structure...* take the wing of the selection: the wing itself, one of its panels, ribs, sketches or structure elements; with nothing selected they take the only wing of the document (and are greyed out when there are several). *Edit the rib...* takes the selected rib. An icon that does not know what to edit is greyed out, and its tooltip says what it needs. A double click on a wing or a rib still opens its editor.

| Command | What it does |
|---|---|
| **Create a Plane** | Creates a plane (a group that holds its wings, with the dimensions of the fuselage; it is not drawn). |
| **Create/Add a wing to plane** | Creates a wing with its root rib and a first panel, hung on the selected plane. |
| **Create/Add a wing panel** | Adds a panel at the tip of the selected wing. |
| **Create a Rib** | Creates a single rib from a `.dat` file or a NACA code. |
| **Show/hide the wing panel** | Shows or hides a dockable panel beside the tree and the 3D view (a double click on a wing opens it too): the panels of the selected wing on the left, the selected one on the right. Edit its **root chord** (first panel only), **tip chord**, **span**, **sweep**, **dihedral**, **twist**, **intermediate ribs**, **rib thickness** and **NACA profile**; tick *Apply to the whole wing* to give every panel the value; *Insert*, *Duplicate*, *Delete* a panel. A span, sweep or dihedral moves the tip and the later panels follow; a tip chord moves the junction only. One gesture (an arrow held, a value typed) is **one undo step**; a number you type is previewed on the wing as soon as you pause (about half a second) on a valid value, Enter confirms it, Escape cancels it. Wings with an elliptic planform are edited with *Planform shape*. The panel has three tabs: **Panel** (these numbers), **Ribs** (the ribs of the selected panel with a thumbnail of each airfoil, and the rib editor: *Apply to* this rib, its panel or the whole wing; a double click on a rib opens it) and **Structure** (the spars, wing key and combs that run along the selected panel, with the preview of the cut-outs in its root and tip ribs; untick *Only the selected panel* for the whole wing). |
| **Edit the wing...** | Opens the wing editor on the wing of the selection (see the rule above). |
| **Edit the rib...** | Opens the rib editor on the selected rib. |
| **Wing wizard** | Creates a whole wing from a table of panels, with a preview. |
| **Create a nacelle** (menu *Air Plane Design > Nacelle*; also in the *Nacelle* toolbar), **Create cavity void** | See [Nacelles](#nacelles) and [Cavity voids](#cavity-voids). |
| *Convert wing to single sketches* | Brings a wing made with an older release up to date. |
| *Insert a panel (cut the selected panel in two)* | Cuts the selected panel in two, with one more rib at the cut. |
| *Ribs per section...* | Sets the number of ribs of the selected panels (or of every panel of the selected wing). |
| *Planform shape...* | Gives the selected wing straight or elliptic leading and trailing edges. |
| *New elliptic wing* | Creates a wing with an elliptic planform. |
| *Rebuild wing path and edges* | Checks the wing sketches and rebuilds what was deleted or does not match. |
| *Put the wing in its own frame* | Puts the selected wing and everything that belongs to it (ribs, panels, structure, cavity) in a container of its own, so that the surface can be moved and rotated as a whole (move that container: its *Placement*). Nothing moves when you do it, and *Undo* takes it back. A wing that shares objects with another, or an older wing whose panels hold no ribs, is refused with the reason. |
| *Wing structure...* | Opens the spars, wing key and combs of the selected wing. |
| *Reload AirPlaneDesign code* | For development, see the end of this guide. |

## A first wing in five steps

1. Create a document and select the **Air Plane Design** workbench.
2. **Create a Plane**, then select it in the model tree.
3. Open **Wing wizard**, press **Fill with an example** if you like, then **Create**.
4. **Double-click the wing** to change its profile, planform and ribs, and to add structure.
5. **Double-click a rib** to change its profile or give it a thickness.

![A wing made with the wizard](../freecad/AirPlaneDesign/resources/WingResult.png)

## Creating a plane

Use **Create a Plane**. The plane is a group in the model tree: select it before creating a wing so that the wing is hung on it. Its fuselage dimensions are properties of the plane (**Fuselage Length**, **Height**, **Width**) and can be edited in the property view; the fuselage itself is not drawn.

## The aircraft wizard

To have Claude build the aircraft from a description, see the [prompt skeleton](AIRCRAFT_PROMPT.md).

*Air Plane Design > Aircraft wizard...* makes a whole aircraft in four pages (you can go back):

1. **The aircraft**: name, description, **target span**, the profile of the wing, of the stabiliser and of the fin (a NACA code or a `.dat` file; plank profiles are announced for later), and the tail: **conventional** (stabiliser and fin) or **V tail** (one surface turned by the angle of the V, 40 degrees by default). The same page offers the **moving parts**: ailerons and flaps on the wing, and for each tail surface *fixed*, its control surface (elevator, rudder) or *all-moving*; nothing is asked for at first. A part that cannot be made is reported after the aircraft is built.
2. **The three views** (optional; without them the surfaces take the proportions of the span: a wing of aspect ratio 7, a stabiliser of 35 % of the span, a fin of 14 %): *a* cut the three-view sheet, *b* scale the plans (click the two wing tips: the target span is the length; then the nose and the tail on the top plan and on the profile), *c* click on the profile the nose and the leading edge of the root of the wing, of the stabiliser (or V tail) and of the fin, *d, e, f* read the shape of each surface (leading and trailing edge of each station). Each step can be done again; the plans go in the tree of the aircraft, which is made when the first plan arrives.
3. **The fuselage** (ticked by default): the wing **high, in the middle or low** on it, the tail resting on it, the **seats** of the surfaces cut out, and **formers and stringers** for a traditional build (each can be left out). *Read the outlines of the fuselage...* follows the top and the bottom line on the profile, then on the top plan the **axis of the aircraft** (nose end, tail end) and one side, each line from the tip of the nose to the tail: the other side is its mirror, shown in blue with the axis, and the width is measured from the axis, even on a plan that leans; *Read the propeller spinner on the profile...* is apart: click its tip and its back, the length fills the field, which you can still change. *Preposition the points on the plans...* asks for the nose and the tail on both plans, then places the points on the drawing for you to drag (check the canopy and the tail). Without any of these the fuselage is a plain one. What cannot be made is reported after the aircraft is built. From a script: the `fuselage` key of `build_aircraft`.
4. **The generation**: a summary tells what comes from the plans and what from the proportions; *Generate the aircraft* makes the wing at the origin and the tail surfaces, **each in a frame of its own** (a container that carries its position and its direction: the wing's sits at the origin, the fin's points up, the V tail's is tilted), the tail frames at the clicked points, in one undo step. Cancel removes the aircraft the wizard made for the plans.

**Wrong point?** Click it in the list of the panel (ticked) and click it again on the plan: the panel then waits: click another point of the list, or **Resume the sequence**. Once all the points are entered they can also be **dragged** on the plan; for a wing, a stabiliser or a fin the outline is drawn (leading edge, trailing edge, chords, and the path of the wing on the nose-on plan) and follows. *Other plan* goes from one plan of the step to the other. Escape takes a drag back. The points are only collected; when all are entered, **Validate** applies the step (the scale, the main points, the shape of a surface), and a refused value is shown in the panel with the points kept.

**While you click on the plans** a small panel floats at the top right of the window: it says **which point is being entered** (*Point 2 of 8: ...*), lists all the points of the step with the done ones ticked, and has a Cancel button (Escape does the same). The same panel appears for *Calibrate a plan image* and for the shape read with the wing wizard.

**Help**: every page has a **Help** button that says what to do there (the guide of the three views follows your tail: no fin step for a V tail), and under the buttons of page 2 a line tells **which step comes next**. The dialog that cuts the sheet has its own Help button.

*Edit the aircraft...* (aircraft selected) reopens the wizard on an aircraft it made, with what it was given: change the span, the profiles, the tail or a shape and **Regenerate the aircraft**. A step of the plans run again shows **the points you had clicked**: redo the wrong ones and validate. At the end you choose: a **new aircraft** (the first one is kept, hidden, and the new one gets copies of the plans) or **overwrite** (the wing and the tail are replaced, with what you added to them; the plans stay and stay aligned). The wizard is a normal window, not a modal box: you can look at the model while it is open.

## Creating a wing

Every wing made with the menu or the toolbar (*Create a wing*, the wing wizard, *New elliptic wing*, the aircraft wizard) is put in a **frame of its own**: a container in the tree that carries the position and the direction of the surface. The wing does not move (the frame is at the origin, not turned); select the frame to move or turn the whole surface. A wing made with an older release has none: *Wing frame* adds one.

### With the wing wizard (recommended)

Select the plane (or nothing), then open **Wing wizard**. The dialog has a name, a profile (a NACA code such as `NACA 2412`, or the path of a `.dat` file; the **...** button browses), and two tabs.

![Wing wizard, Wing tab](images/wizard-wing-tab.png)

**Wing tab**: one row per panel.

| Column | Meaning |
|---|---|
| Span | length of the panel along the span (mm) |
| Root chord | chord at the root of the panel; only the first panel's is yours to set, the next ones start at the tip chord of the previous panel (they share a rib) |
| Tip chord | chord at the tip (mm) |
| Sweep | shift of the tip nose towards the rear (mm) |
| Dihedral | height gained over the span (mm) |
| Twist | twist at the tip, in degrees, absolute (negative = nose down) |
| Ribs | ribs between the root rib and the tip rib of the panel |
| Cavity wall | wall of a hollow panel (mm); empty = solid panel |

The planform and a read-out (half span, area, aspect ratio, panels and ribs) update as you type. **+** adds a panel at the tip, **-** removes the selected one, **Fill with an example** restores the demo wing. **From the selected wing** fills the table, and the *Profile* box (the NACA code or the `.dat` path), from the wing selected in the tree, to make a copy or a variation of it (a wing whose ribs have different profiles gives the root rib's, with a message), and the *Cavity wall* column from the cavities the wing was made with. **Copy table** and **Paste table** exchange the table with a spreadsheet (tab separated text; a decimal comma is accepted; a header line is optional). The wizard **remembers the settings of the last wing** (name, profile, table, elliptical tab).

![Wing wizard, Elliptical wing tab](images/wizard-elliptical-tab.png)

**Elliptical wing tab**: give the root chord, the semi-span, the shape (both edges elliptic, or only the trailing or the leading edge), the number of panels and how they are split (equal spans, or finer towards the tip), the ribs per panel, the dihedral and the twist. **Use as a table** copies the stations into the Wing tab, with straight edges, to edit them by hand.

### Step by step

**Create/Add a wing to plane** makes a wing with its root rib and one panel; select the wing and use **Create/Add a wing panel** to add panels at the tip. **New elliptic wing** does the same with an elliptic planform. A wing keeps its leading edge, trailing edge and path in **three single sketches** (one segment per panel), which you can also edit directly.

## Changing a wing

**Double-click a wing** in the tree to open the wing editor. It has four tabs; **Apply** and **OK** make the changes of the tabs you touched, one undo step each.

![Wing editor, Profile tab](images/wing-editor-profile.png)

- **Profile**: the profile (NACA code or `.dat` file) and its main settings (spline options), with a live drawing; it is given to every rib of the wing. **The thickness of the ribs is not part of it: it is set per panel**, in the *Ribs* tab (one value per panel), or from a rib with the scope *All the ribs of its panel*.
- **Planform**: *keep the current edges*, *straight*, or *elliptic* (both edges, trailing edge only, or leading edge only). The leading and trailing edge sketches are rewritten.

![Wing editor, Planform tab](images/wing-editor-planform.png)

- **Ribs**: the number of intermediate ribs of each panel, or the same number for every panel.

![Wing editor, Ribs tab](images/wing-editor-ribs.png)

- **Structure**: the spars, wing key and combs of the wing (see [Wing structure](#wing-structure)). Changes on this tab apply at once.

The menu commands do the same things on a selection: **Planform shape...**, **Ribs per section...**, **Insert a panel**. If a sketch of the wing was deleted or no longer matches the panels, **Rebuild wing path and edges** restores it from the ribs.

**The Wing panel** (*Show/hide the wing panel*, or a double click on a wing) edits the wing panel by panel, in four tabs: *Quantities* (see [Wing quantities](#wing-quantities)), *Panel*, *Ribs* and *Structure*.

![Wing panel, Panel tab](images/wing-panel-panel.png)
![Wing panel, Ribs tab](images/wing-panel-ribs.png)
![Wing panel, Structure tab](images/wing-panel-structure.png)

**Deleting a panel.** Select it and delete it. A panel in the middle (or the first one) is merged into the next: the next panel covers its span, the wing keeps its length, the junction disappears. Deleting the tip panel shortens the wing. A wing with curved edges (elliptic) refuses and says why. The root rib of the wing and the root and tip ribs of a panel are protected: delete the panel instead, or undo. In the tree, a **confirmation box** asks first (a panel goes with its ribs; *Undo* gets it back); deleting an intermediate rib asks too, and the root and tip ribs of a panel are refused with a message.

## Wing quantities

The **Quantities** tab, the first of the Wing panel, measures the planform of the wing shown:

* **the whole wing:** span, area, aspect ratio, taper (tip chord / root chord), mean chord, mean aerodynamic chord, its distance from the root along the span, and how far its leading edge is behind the root one;
* **each panel:** its span (one side), its area, its share of the area of the wing and its taper. The panel selected in the list is highlighted.

The values follow every change, and nothing is written in the document. The planform is the one seen from above: the dihedral does not change it, and the areas count both sides of a symmetric wing. The chords are measured along the chord line of the ribs, so a twisted wing has a slightly higher area than its projection (+0.04 % for 3°, +0.45 % for 10°). An older wing without a rib at its root cannot be measured: the tab says why.

## Moving and shaping a wing with the 3D handles

While the **Wing panel** shows a wing (see *Show/hide the wing panel*), balls sit above the wing in the 3D view. Drag one with the left mouse button:

![Animation: a wing, its structure, then the 3D handles used on it](images/wing-demo.gif)

| Ball | Where | What a drag does |
|---|---|---|
| **orange** | the leading edge at the tip of each panel | **along Y** the panel's *span*, **along X** its *sweep*, **along Z** its *dihedral* |
| **cyan** | the trailing edge at the tip of each panel | **along Y** the *span*, **along X** the *tip chord* (the chord of the junction rib), **along Z** the *dihedral* |
| **green** | behind the trailing edge of the tip rib of each panel, on its chord line | **the twist** at the tip of the panel: drag it **up or down in the front or the side view** (up = the trailing edge goes up, a negative twist) |
| **violet** | at each end of every spar, of every free comb and of the wing key, in the section of the first and of the last rib it crosses | **the chord position** at that end (a percentage of the local chord): drag it **along X**, in the top or front view. A comb made beside a spar follows the spar: it has no ball; the wing key has one axis: both balls move it |
| **cyan** (last but one) | the trailing edge of the root rib | **along X** the *root chord* |
| **magenta** | the leading edge of the root rib | **the whole wing**, in any direction of the view: it changes the placement of the wing's frame (an `App::Part` made on the first move), for example to place the wing against a fuselage that is not modelled yet. It changes no rib |

- A drag moves in the **plane of the view**: from above (**Top**) you get X and Y, from the front X and Z. Change the view for the third direction. Hold **Shift** to keep only the main axis of the move, **Alt** (Option) to move **along the direction of the view** instead (up on the screen brings the ball towards you): that gives the third direction without changing the view.
- While you drag, only the ball and a **ghost of the wing** (a dashed outline) move. The wing is recomputed **once, when you release the button**, and the whole drag is **one undo step** (*Ctrl+Z*). **Escape** during the drag cancels it.
- The numbers of the Wing panel follow. A value out of range (a negative chord, for instance) is refused with a message and nothing changes.
- **Elliptic wings** (curved leading and trailing edges): the shape of the ellipse is changed with *Planform shape*, so the balls only change the **dihedral**, along Z (use a side or front view: from above a tip ball does nothing); the root chord ball is not drawn. The magenta ball still moves the whole wing.
- The balls are not part of the document: they are drawn by the workbench while the Wing panel is open, and disappear when it is closed.

## Ribs and profiles

### Creating a rib

Use **Create a Rib** and choose an airfoil in the dialog:

- **Import DAT File:** select a `.dat` profile from the list and set the chord.
- **NACA Generator:** enter a 4- or 5-digit NACA number, the number of points and the chord. The dialog displays a preview.

A wrong choice (an empty selection, a folder, a wrong NACA code, too few points) is refused with a message and nothing is created.

![Rib creation dialog](../freecad/AirPlaneDesign/resources/RIBSGUI1.png)

![NACA generator](../freecad/AirPlaneDesign/resources/RibGUI.png)

The workbench includes profiles in [`wingribprofil`](../freecad/AirPlaneDesign/wingribprofil/), including [Eppler 205](../freecad/AirPlaneDesign/wingribprofil/e205.dat) and [Eppler 207](../freecad/AirPlaneDesign/wingribprofil/e207.dat). To add a profile to the list, place its `.dat` file in that directory.

### Editing a rib

**Double-click a rib** to open the rib editor.

![Rib editor](images/rib-editor.png)

- **Profile**: a NACA code (with the number of points and an optional finite trailing edge) or a `.dat` file (browse, or search the profiles shipped with the workbench).
- **Chord**, **Thickness** and **Thickness side** (`+Y`, `centered`, `-Y`): a thickness turns the flat rib into a plate; the side says where the plate lies relative to the rib plane. The thickness is set **per panel, never for the whole wing**: with the scope *This rib* it is that rib's alone (until its panel rebuilds its ribs), with *All the ribs of its panel* it becomes the *Rib thickness* of the panel (its ribs keep it when they are rebuilt; the junction rib shared with the previous panel keeps the thickness of the previous panel), with *The whole wing* the thickness fields are off. The chord of a rib that a wing panel generates is locked: the wing sets it.
- **Draw the outline as B-splines**, **One spline per side**: how the outline is drawn.
- The drawing shows the chord, the camber line and the maximum thickness; the line below it gives the thickness, the camber and their positions.
- **Apply to**: this rib, all the ribs of its panel, or the whole wing, in one undo step. A wrong setting is refused with a message and leaves the rib as it was.
- **Different airfoils at the root and at the tip**: apply another profile to the *tip rib only* (scope *this rib*, for instance NACA 4412 on a NACA 2412 wing). The ribs between them take a profile blended between the two, in proportion to where they stand, and the skin lofts smoothly from one airfoil to the other. Their editor says so: change the root rib or the tip rib, not the ones between. Apply the same airfoil to both ends again and the ribs between get back exactly that airfoil.
- **Save as .dat...** writes the profile shown (NACA or `.dat`) to a file, in the Selig format: use it to keep a NACA profile as a file, to share it, or to start from it. The editor proposes your own profiles folder (`AirPlaneDesign/profiles` in FreeCAD's user data folder, which an update of the workbench does not touch), and its search list shows the profiles you saved next to the ones shipped with the workbench.

Give the ribs a thickness (for instance 2 mm, panel by panel: the *Ribs* tab of the wing editor has one value per panel) before adding wing structure: the notches only make sense in a plate.

## Wing structure

Spars, a wing key and combs cut the ribs and have a solid body of their own, ready to be made. Open them from the **Structure** tab of the wing editor or with **Wing structure...**.

![The structure panel](images/structure-editor.png)

- **Spars**: a *strip* (rectangle) or a *tube* (rod, or hollow with a wall). Choose its place along the chord, its height in the profile (centred on the mean line, free, or flush with the top or bottom surface) and its **orientation**: *perpendicular* to the root rib (the default), *leading edge* (parallel to it) or *chord* (a percentage of the local chord).
- **Wing key**: a rod with its sleeve from the root, straight or inclined like the leading edge; it makes a round hole in the ribs it crosses.
- **Combs**: a thin web perpendicular to the ribs, slotted at each rib while the ribs are notched, so that they interlock. A comb can be placed around or beside a spar (in front or behind), can follow the profile from the bottom to the top surface, can open its slots on the top or the bottom, and can be cut in several parts with interlocking teeth.
- **Spars, combs and keys with a moving surface**: they pass through its ribs and through the ribs added at the ends of the opening. A spar or comb wholly behind the hinge is interrupted at the two gaps and its middle part goes with the surface; one that crosses the hinge is left whole, with a warning in the report view.
- **Manufacturing** (tab of the Wing panel): choose for each surface how it is made (traditional build, 3D printing, hot wire), its settings and the export folder (by default `<document>_parts` beside the document). They are saved with the document. For the traditional build, **Make the building tabs** puts legs under each rib (2 at 20 and 60 % of the chord, 10 mm wide, the lowest 5 mm high, all adjustable) whose feet lie in the plane of the flat board of the panel: build each panel on its board and cut the tabs off along the profile. The ribs are not changed. **Export the files (DXF)** writes in the export folder, at 1:1 in millimetres: the ribs (with holes, notches and tabs), the ribs of the control surfaces, the combs and strip spars unrolled, and a cut list with the rods and tubes. Layers: `CUT` (red), `MARK` (blue: where to cut the tabs off), `TEXT` (labels); the outlines are widened by half the width of the cut. For a symmetric surface cut two of each. A notch for a comb or spar under a rib goes on through the tab that stands there.
- **Comb along the trailing edge**: choose the orientation *trailing edge* in the box of the comb, then the distance ahead of the trailing edge (10 mm at first). The comb keeps that distance on every rib, whatever the taper.
- **Tail surfaces**: on a stabiliser the toolbar offers an **elevator** (hinge at 65 % of the chord) and on a fin a **rudder** (60 %), both from 8 to 95 % of the span; either can instead be **all-moving**: a straight pivot rod at 25 % of the root chord that goes into the ribs. A V tail is a stabiliser: its elevators are on both halves.
- **Ailerons and flaps**: the last two buttons of the toolbar cut one out of the wing (aileron: 55 to 95 % of the half-span, hinge at 75 % of the chord; flap: 5 to 45 %, hinge at 70 %; gap 1 mm), then edit its span, hinge and gap like any element. The ribs and the skin are cut and the moving part is a separate body. The elements are added with the **toolbar** above the list; the name of each picture is in its tooltip. The box of the selected element has **duplicate**, **move up** and **move down** on the left and the cross that removes it on the right (the order of the list counts for the lightening holes).
- **A rudder that goes beyond the fin**: in the box of the control surface, *Outline below the root* (or *above the tip*) takes stations `distance front rear; ...` in mm: the distance beyond that end, then where the part starts and ends, measured from the hinge line carried on straight (`front` negative: a balance horn). For instance `40 0 78; 90 0 68; 122 0 30`. The surface then reaches that end of the fin, whose end rib is cut at the hinge. The same works for the other control surfaces; the wing quantities do not count what is beyond. See the [control surfaces tutorial](CONTROL_SURFACE_TUTORIAL.md), or the **?** button of the selected element (each type of element has its own help).
- Select an element in the list to edit all its parameters; each change is one undo step. New ribs (when you add ribs to a panel, cut a panel, change the planform) are cut by the elements that cover them.

### Lightening the ribs and the combs

- **Ribs**: the *Lightening* button adds a pattern of holes between two positions of the chord, on a range of the span: circle, slot, rectangle with rounded corners or not, or *profile* (the default: the hole follows the outline of the rib). You set the number of holes and the **material left around a hole** (mm), to the outline, to the spars, combs and key, and between holes. A hole that would break it is reduced, or left out, and the panel says how much of the ribs is left. The wing needs ribs with a thickness (3 mm by default).
- **Combs**: in the box of a comb, *Lightening holes in the web* puts one or more holes in each bay between two ribs, with the same margin.

![A half wing with lightened ribs, a lightened comb and an aileron](images/lightened-wing.png)

The [lightening and ailerons tutorial](LIGHTENING_TUTORIAL.md) builds this wing, which is `examples/LightenedWing.FCStd`.

![A spar with a comb under and over it, a comb behind it and the wing key](images/structure-wing.png)

The [wing structure tutorial](STRUCTURE_TUTORIAL.md) describes every parameter.

## Fuselage

*Air Plane Design > Fuselage...* makes the fuselage of the aircraft and shows it in the **model panel**, docked on the right (a double-click on the fuselage does the same). It is the panel of the wings: it shows what is selected in the tree, a wing or a fuselage. A new fuselage takes the reference dimensions of the plane when they are given, else it is sized from the span.

On the left, the list of **segments** from the nose to the tail (a segment goes from one section to the next), the legend of the handles and the buttons *Insert* (cuts the segment in two), *Duplicate* (adds a segment of the same length) and *Delete*. On the right, the tabs:

- **Quantities**: length, volume, wetted area, and the quantities of the model.
- **Segment**: its length (what is behind moves) and, for the start and end sections, width, height, height of the centre, shape (round, ellipse, rounded rectangle, `.dat` outline) and corner; two neighbours share a section. A width and height of zero at one end make a point. **Read the outlines on the plans...** makes the segments again from the profile and the top plan (cut and scaled first; leave the canopy out). *Straight lines between the stations* replaces the smooth shape. The smooth shape is bands between sections computed on curves through the stations: [how the fuselage is modelled](FUSELAGE_MODELING.md).
- **Formers**: *Create the formers and stringers* builds the traditional structure. Each former and stringer is an object, **under the fuselage** in the tree; selecting one shows it in the panel. At the top, the chosen segment: the **number of formers** between its ends, their thickness and **lightening** (none, central opening, opening with cross pieces, round holes, rectangular passage) with its rim and sizes. Below, the list of the formers: position, thickness and lightening of each; a former set by hand keeps *its own settings* and its segment leaves it alone. The motor former (C0, 4 mm) is solid; nothing is built ahead of it. An opening always leaves wood under the notches, and a former too small stays solid. **Propeller spinner** (tab *Quantities*, the wizard, or `spinner` in `set_fuselage`): its length is taken off the nose and becomes an object of its own; the fuselage, its volume and its formers start behind it (0: none, a glider). With a spinner, the structure gets the **front former of the cowl** (*Cowl1*) at the spinner, apart from the **motor former** (*C0*) behind it; move each as you like. The stringers start at the motor former.
- **Structure**: the **stringers**. A *flat* (width, thickness) or *round* (diameter) section; *rigid* (a straight rod from the first former to the last) or flexible (a loft anchored on every former); placed by its **angle** around the section at the start and the end (0°: side, 90°: top), under the skin, on both sides by default. The formers are notched, or drilled when the stringer passes inside. Then the wing *high*, *middle* or *low*, the tail resting on the fuselage, the seats cut, and *Assemble*. Below: the **hatch** (*beta, experimental*; start, end, depth under the top): the top of the formers and stringers it covers is taken off and makes the part *Hatch*; the **building tabs** of all formers; the **canopy** (*beta, experimental*): *Read the canopy on the plans...* (five points along its top on the profile, then its two sides on the top view) makes a bubble standing on the fuselage, with a frame on every former it covers. **Former toolbar** (tab *Formers*): add, duplicate, move forward or back (half way to the neighbour), delete; the chosen former is selected in the tree and the 3D view, with a **green ball** to slide it. **Reinforcement**: a *doubler* (a second part glued behind, around the seats) or a *thicker former*, one by one or all at the wing and tail. **Motor drilling** (motor former): four screws in a rectangle and a central hole, at the height of the motor axis. **Building tab**: a foot under the former down to a line common to all.
- **Manufacturing**: the formers as DXF at 1:1 (`Fuselage_formers.dxf`), with the width of the cut of the tool, and the list of parts with the length of the stringers.

| ![Tab Formers](images/fuselage-panel-formers.png) | ![Tab Structure](images/fuselage-panel-structure.png) |
|---|---|
| Formers: toolbar, settings, motor drilling | Stringers, hatch, building tabs, canopy |

**Handles** (while the panel is shown): on each section an orange ball on top and underneath (height), a cyan one on one side (width), a magenta one on the other (moves the section). Drag, release: one undo step; Escape cancels, Shift keeps one axis, Alt moves along the line of sight. Right click: add or remove a section. *Outline* keeps the ghost on screen. The chosen segment is marked with a thick line.

Each change is one undo step; a shape, seats or a structure that cannot be built are refused. From a script: `create_fuselage`, `list_fuselage_segments`, `set_fuselage_segment`, `split_fuselage_segment`, `duplicate_fuselage_segment`, `delete_fuselage_segment`, `set_fuselage`, `fuselage_from_outlines`, `assemble_aircraft`, `create_fuselage_structure`, `describe_fuselage_structure`, `set_fuselage_segment_formers`, `add_fuselage_former`, `set_fuselage_former`, `delete_fuselage_former`, `add_fuselage_stringer`, `set_fuselage_stringer`, `delete_fuselage_stringer`, `export_fuselage_parts`, `duplicate_fuselage_former`, `move_fuselage_former`, `reinforce_fuselage_formers`, `set_fuselage_building_tabs`, `set_fuselage_hatch`, `delete_fuselage_hatch`, `set_fuselage_canopy`, `delete_fuselage_canopy`. Example: `examples/complete-aircraft.py`. The structure takes a few seconds to compute again after a change.

**Quantities of the model** (menu *Quantities of the model...*, or the button of the plane's panel; from a script: `model_quantities`, `set_model_data`, `export_model_quantities`). The table follows every change of the model; type the mass and the static margin at the top (kept on the plane, undoable) and *Export to CSV...* writes it. It gives: area, span, aspect ratio, mean chord and volume of the wing, stabiliser and fin; length, volume and wetted area of the fuselage; tail volume coefficients; an estimated neutral point; the centre of gravity for the static margin (from the wing root leading edge and from the nose); with a mass in grams, the wing loading. The neutral point counts the wing and the tail only, not the fuselage nor the propeller: balance a little ahead for a first flight.

Not there yet: a sketch as a section.

## Plans: the three views of a model

To draw a wing, a stabiliser and a fin from the plans of a real model, put its three views behind the 3D view as transparent underlays (menu *Air Plane Design > Plans*):

- **Cut a three-view sheet...** is the quick way when the three views are ONE image: with the aircraft selected, choose the sheet, draw a rectangle around each view (drag on the empty sheet, the wheel zooms; or click a dashed rectangle the program proposed), **drag an edge or a corner of a rectangle to resize it, its inside to move it**, turn each view until the nose is to the left (if a view is drawn the other way round or upside down, tick **Mirror left-right** or **Mirror top-bottom** first: the mirror is done before the rotation) and look at its preview; tick *I checked the previews* and the three plans are added in one undo step. The proposal only finds views that do not touch. **Suggest rectangles** draws the blocks it found in dashed grey and **numbers them**: click one to give it to the chosen view, or pick *rectangle N* in the list of a view (no click needed); the one under the mouse lights up.
- **Edit the three-view cut...** reopens the wizard on the sheet the aircraft's plans were cut from (it is kept in the document), with its rectangles and angles: correct them and the plans are cut again (a plan that was calibrated has to be calibrated again; the wizard warns you). The **rotation is free**: the +90 / -90 buttons for a view drawn sideways, then a fraction of a degree to straighten a crooked scan.
- **Turn a plan image...** turns a plan already placed (selected, or chosen) clockwise by any angle about its centre, in one undo step; its calibration turns with it.
- **Add a plan image...** needs an **aircraft selected** in the tree (or a wing, a panel or a rib of it): the plans are put in a group *Plans* inside that aircraft, each aircraft has its own. It asks for the view (**top**, **front** or **side**) then for an image (PNG, JPG, BMP; a PDF has to be converted first). The image is stored **inside the document** and shown in the group *Plans*: the top plan lies in the XY plane (X to the right, Y up), the front one in XZ (the profile of the aircraft, X to the right, Z up), the side one in YZ (the view of the aircraft **from the nose**: the right wing of the aircraft, Y positive, is on the **left** of the drawing, Z up). Adding the plan of a view that already has one replaces it, in one undo step.
- **Calibrate a plan image...** sets the scale: click **two points whose real distance you know** (the span of the wing, the length of the fuselage), then give that distance in mm. The plan is scaled about the first point, in one undo step (*Ctrl+Z*), and the factor is kept on the plan (`PlanScale`). While you pick, a left click is a pick (drag with another button to turn the view, Escape cancels).
- **Read from the plans** (button in the wing wizard): fills the table from the plans. Give the number of panels, then click on the **top** plan the leading edge, then the trailing edge, of each station from the root to the tip (root, every junction, tip; the status line says which is next); if there is a **side** plan you are then asked one click per station, which gives the dihedral. The span, chords and sweep of each panel come from the points you clicked, in millimetres: calibrate the plans first. If the stations of the two plans are far apart a message says so. Escape cancels; the dialog comes back with the table filled and you can still change any value.
- **Scale the model...** (menu *Air Plane Design*, with the aircraft selected): turns the model into a 1:n one, e.g. `1:5`. The spans, chords, sweep and dihedral, the places of the spars, combs, key and cut-outs follow, in one undo step. The **material does not**: the rib thickness, the section of the spars, the slots and the rod keep their value (balsa 3 mm stays 3 mm) unless you answer *Yes* to *Scale the material too?*. An elliptic wing, or a size that would leave the limits of the edits (a span under 1 mm), is refused and nothing changes; the wall of a cavity is not scaled: make the cavity again.
- **Cross-check**: when you calibrate a plan on a length that another calibrated plan also shows (for instance the fuselage in the top view and in the front view: both give its length along X), the report view tells how far apart the two views are, in mm and in percent.

## Example wings

[Five documents](exemples/README.md) show how different the wings can be: trapezoidal, elliptic, a flying wing with a reflexed profile, a polyhedral glider wing and a built-up wing with its structure. Each has a plane with the wing hung on it. Other example documents are in [`examples`](../examples/).

## Nacelles

The workbench also includes a nacelle generator.

![Nacelle feature](https://user-images.githubusercontent.com/34234759/128053909-fecf1893-7a50-4158-89cf-e6ef3cd580ff.png)

## Cavity voids

- With nothing selected, **Create cavity void** opens a task panel for a NACA section, planform and wall thickness. Select an Airplane Design wing or wing panel first to create a cavity from its rib schedule instead.
- In the Wing Wizard, leave the **Cavity wall** column empty or set it to `N/A` for a solid panel; enter a wall thickness in mm for a hollow panel.
- [`cavity-void-example.FCStd`](../examples/cavity-void-example.FCStd) is a ready-made document. The hollow shell is visible; toggle **OuterSkin** or **CavityVoid** in the tree to inspect them.
- [`Tail-example.FCStd`](../examples/Tail-example.FCStd) is a main wing with a **T-tail**: a fin (one surface, its span points up) and a stabiliser (a half and its mirror image), each in a frame of its own. Move the *Placement* of a frame to move the surface, double click a rib to edit it. [`tail-example.py`](../examples/tail-example.py) builds it (run it in the FreeCAD interface, so that the views are saved; `buildTail(doc, t_tail=False)` gives a conventional tail).
- [`cavity-void-example.py`](../examples/cavity-void-example.py) builds a NACA 0015 wing and cuts its cavity. Run `freecadcmd examples/cavity-void-example.py` from the repository root; the generated files are written to the current directory.

For scripts, `airplanedesign.modules.airPlaneCavity.airPlaneCavity.makeCavityVoid([(coords, chord, placement), ...], wall)` creates a cavity void solid from a root-to-tip schedule of sections.

## Languages

The workbench follows FreeCAD's language (**Preferences → General → Language**). **English** (the language of the code) and **French** are available: the wizard, the editors, the structure panel and the commands are translated; some error messages are still in English. German is planned. Restart FreeCAD after changing the language. The values stored in a document (property names, orientations...) are always in English, so a document opens the same in every language.

## Documents made with an older release

- A wing made **before the single-sketch release** (one sketch per panel) cannot be extended with panels any more: run **Convert wing to single sketches** from the menu once. The old wing creation commands and their dialog were removed; the Wing wizard replaces them.
- **Double-clicking a wing made with an older release** (the panels hold no rib list, as in the old `Plane-example` and `HawkerTempest` documents) cannot open the wing editor: a message says so and points to the conversion. A wing that was converted opens normally. Some very old wings cannot be converted; each of their ribs can still be edited by double-clicking it. If the editor ever fails for another reason, the message box shows the error and the details are in the report view.
- Older ribs, wings and structure elements keep working. A spar or a comb made before the orientation could be chosen opens in the *chord* orientation, as it was; a new one is *perpendicular* to the root rib unless you choose otherwise.
- When a wing has a dihedral on its first panel, that panel has its own tilted root rib next to the flat root rib of the wing: both are listed in the tree.

## Reloading code during development

After editing Python code, use **Air Plane Design → Reload AirPlaneDesign code**, or run this in FreeCAD's Python console:

```python
import airplanedesign.live as live
live.reload()
```

Toolbar and menu commands then run the new code. Reopen documents to load changed object classes; changes to button text, icons or the list of commands still require restarting FreeCAD. Set `AIRPLANEDESIGN_DEV=1` before starting FreeCAD to enable the additional development menu and toolbar. Run [`tests/freecad/verify_all.py`](../tests/freecad/verify_all.py) inside FreeCAD to check examples, a reference document and creation commands. The translations are maintained with `python scripts/i18n/update_translations.py` (see the [localisation plan](I18N_PLAN.md)).
