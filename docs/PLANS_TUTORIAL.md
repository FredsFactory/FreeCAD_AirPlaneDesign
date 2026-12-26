# Plans tutorial / Tutoriel : un avion d'après ses trois vues

Draw an aircraft (wing, stabiliser, fin) from the three-view drawing of a real model, with the mouse. The example is a CAP 10B; the same steps work with any drawing.
*Dessiner un avion (aile, stabilisateur, dérive) d'après le trois-vues d'un modèle réel, à la souris. L'exemple est un CAP 10B ; les mêmes étapes valent pour n'importe quel dessin.*

You need the image of the drawing (PNG, JPG or BMP; a PDF has to be converted first). If the three views are on ONE sheet, **Plans > Cut a three-view sheet...** (aircraft selected) cuts it for you: draw a rectangle around the **top** view, the **nose-on** view (seen from the front) and the **profile**, turn each until the nose is to the left, check the three previews, and the plans are added. The rotation is free (a fraction of a degree straightens a crooked scan), and **Plans > Edit the three-view cut...** reopens the wizard on the same sheet if a rectangle or an angle has to be corrected (the plans are cut again: calibrate them again). You can also cut the sheet in three images yourself and add them one by one (step 1). The clicks are as good as the drawing.
*Il faut l'image du dessin (PNG, JPG ou BMP ; un PDF doit d'abord être converti). Si les trois vues sont sur UNE planche, **Plans > Découper une planche trois vues...** (avion sélectionné) la découpe : tracez un rectangle autour de la vue de **dessus**, de la vue **de face** (vue de l'avant) et du **profil**, tournez chacune jusqu'à avoir le nez à gauche, vérifiez les trois aperçus, et les plans sont ajoutés. La rotation est libre (une fraction de degré redresse un scan de travers), et **Plans > Modifier la découpe trois vues...** rouvre l'assistant sur la même planche s'il faut corriger un rectangle ou un angle (les plans sont recoupés : étalonnez-les de nouveau). Vous pouvez aussi découper la planche vous-même en trois images et les ajouter une à une (étape 1).*

The script `scripts/build_plans_example.py` does every step below from a sheet such as `examples/planes/cap10_3vues.jpg` (the pixel positions it uses are those of that sheet):

```
freecadcmd scripts/build_plans_example.py cap10_3vues.jpg cap10_from_plans.FCStd
```

## 1. The aircraft and its plans / L'avion et ses plans

**Air Plane Design > Create a Plane**, then, **with the plane selected in the tree**, **Plans > Add a plan image...** three times:

| View asked | Which drawing | Lies in |
|---|---|---|
| Top | the view from above | the plane XY (X to the right, Y up) |
| Side | the nose-on view (seen from the nose: the right wing of the aircraft is on the **left** of the drawing) | the plane YZ (Y to the left, Z up) |
| Front | the profile | the plane XZ (X to the right, Z up) |

The plans go in a group *Plans* inside the aircraft in the tree: each aircraft has its own.
*Les plans vont dans un groupe *Plans* dans l'arbre de l'avion : chaque avion a les siens.*

## 2. The scale / L'échelle

**Plans > Calibrate a plan image...**: click two points whose real distance you know, then type it (mm). Do it for each plan:

- top: the two wing tips, 8060 mm for the CAP 10B;
- nose-on: the two wing tips again (the report tells how far the two views are from each other, here 0 mm);
- profile: a length the top view also shows, for instance nose to tail: measure it on the top plan and type that length.

A plan is scaled about the first point you click, in one undo step.
*Un plan est mis à l'échelle autour du premier point cliqué, en une étape d'annulation.*

## 3. Read the wing, the stabiliser and the fin / Relever l'aile, le stabilisateur et la dérive

Open the **Wing wizard** (the plane selected) and choose the **Surface** (Wing, Stabiliser, Fin), then **Read from the plans**:

1. Give the number of panels (the wing of the example has two).
2. On the **top plan** (the view turns to it) click, from the root to the tip, the **leading edge then the trailing edge** of each station: root, junction, tip. The status line says which point is next; Escape cancels.
3. For a wing, the wizard asks whether to read the dihedral too: the view turns to the **nose-on** plan, click one point on the wing at each station, in the same order.
4. The dialog comes back with the table filled (span, chords, sweep, dihedral of each panel). Change what you want, then **Create**.

A **stabiliser** is read the same way on the top plan. A **fin** is read on the **profile** (the front plan): the span goes up, click from the foot of the fin to its tip. A stabiliser and a fin get a frame of their own, put where the root leading edge was clicked (a fin points up).
*Un stabilisateur se relève de la même façon sur le plan de dessus. Une dérive se relève sur le profil (le plan « Front ») : l'envergure monte, cliquez du pied de la dérive à son saumon. Stabilisateur et dérive ont chacun un repère, posé là où le bord d'attaque d'emplanture a été cliqué.*

To put every surface in the right place, move the plans first so that the origin of the model is where you want the root leading edge of the wing; the script does it with `planScale.moveTo` (a plan can also be moved like any object).
*Pour que chaque surface soit à sa place, déplacez d'abord les plans pour que l'origine du modèle soit au bord d'attaque d'emplanture de l'aile ; le script le fait avec `planScale.moveTo` (un plan se déplace aussi comme n'importe quel objet).*

## 4. A model of it / Une maquette

**Scale the model...** (plane selected): type `1:5`. The dimensions and the places of the structure follow, the material (rib thickness, section of the spars, slots) does not unless you say so. One undo step takes it back.
*Les dimensions et les places de la structure suivent, le matériau (épaisseur de nervure, section des longerons, fentes) non, sauf si vous le demandez. Une étape d'annulation suffit à revenir.*

## What the example gives / Ce que donne l'exemple

For the CAP 10B sheet: a two-panel wing of about 8 m with its dihedral, a stabiliser and a fin at the tail. The numbers come from the clicks, so they are as good as the drawing (a few percent). The sheet itself is not in the repository (its author keeps the rights): put your own three views in `examples/planes`.
*Les valeurs viennent des clics : elles valent le dessin (à quelques pour cent près). La planche n'est pas dans le dépôt (son auteur en garde les droits) : mettez vos propres trois vues dans `examples/planes`.*
