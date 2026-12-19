# Profile editor and wing structure (spars, combs, wing key) — phase 13 — plan to validate

*Status: plan only, nothing implemented. Branch: `feature/structure-and-profile-editor` (created from the tip of `feature/rib-sections-and-elliptic-edges`, so it contains phases 10–12). English first, version française plus bas.*

## 1. What exists today (inventory, checked in the code)

| Piece | What it is | Limits |
|---|---|---|
| `WingRib` (`ribObject.py`) | One rib = **one face** (the airfoil outline) from a `.dat` file or a generated NACA 4/5 profile; `Chord`, `Thickness` (extrusion along Y, 0 = flat face), `useSpline`, `splitSpline`, `finite_TE`, `NacaNbrPoint`, `Coordinates` | no cut-outs, no holes: a rib cannot receive a spar, a joiner or a comb |
| `wingkey` property on `WingRib` | a length declared "for the wing key" | **declared and read by nothing**: a placeholder |
| `RibTaskPanel` + `resources/ribTaskPanel.ui` | Edit panel of **one** rib: thickness, chord, spline, file name, NACA fields, a table of coordinates, a small view, an XFoil button | OK applies only thickness, chord, spline and the file name: **the NACA number, the number of points and finite TE shown in the dialog are not applied** (and debug prints with "-bug-" are left); no live preview of what is typed; only one rib at a time |
| `SelectObjectUI` (`airPlaneDesignProfilUI.py` + `selectRibProfil.ui`) | Tree of the profile folder with a zoomable preview, used when a rib is created | no search, no thickness / camber read-out, no preview of the chord, a handful of profiles (7 files + NACA / Eppler / AG folders) |
| Wing, panels | ribs, edges, path, planform, cavity (hollow shell) | **no structure**: nothing between the ribs; the cavity is a shell of the whole panel, not spars |

## 2. Goals

* **A.** A better rib / profile editing UI: edit a profile with a live preview, apply it to one rib, to a panel or to the whole wing, see where the structure will go.
* **B.** Structural elements on the wing: **spars** (longerons), **combs** (peignes) and a **wing key** (clé d'aile, the joiner between the two half-wings), generated from the wing, following its ribs, with the matching **cut-outs in the ribs**.

My reading of the words (to confirm, decision 1): *longeron* = a spar running along the span (a strip or a tube at a chosen chord position, possibly a box of two flanges and a web); *peigne* = a comb: a strip with one slot per rib, the ribs sit in the slots (it locks the ribs at their stations, typically along the leading or trailing edge); *clé d'aile* = a tube or rod (carbon, aluminium) running through the root ribs, fixed in a sleeve in one half-wing and plugged in the other.

## 3. Design

### 3.1 The engine: structure elements cut the ribs

Today the ribs are independent faces. The central idea: a **structure element knows its cross-section at any rib plane**, and each rib subtracts the sections of the elements that cross it.

* `WingRib` gets a `Cutouts` link list (the structure elements that cut it) and its `execute` subtracts, from the profile face, the 2-D section of each element in the rib plane (planar face booleans: robust and cheap). A rib with a `Thickness` is then a slotted plate ready to cut.
* A structure element (`WingSpar`, `WingKey`, `WingComb`) is a `Part::FeaturePython` with its own solid, built **from the ribs of the panels it spans** (their origins, chords, orientations): the same data the panels already read. Changing a rib moves the element; changing the element re-cuts the ribs (a dependency chain, no cycles: elements read rib *placements*, ribs read element *sections* computed from the same stations, not from each other's shapes).
* Everything is optional: a wing without structure is exactly what it is today (the Hawker baseline must stay identical).

### 3.2 The elements

| Element | Parameters | Solid | Cut-out in the ribs |
|---|---|---|---|
| **Spar** (longeron) | span range (panel i → j), chord position at the start and at the end (% of the chord, or from the leading edge in mm), type (strip, tube, I-beam later), width, height (or diameter), web thickness, optional clearance | swept through the rib stations at that chord fraction, following twist and dihedral; height clipped to the airfoil (top / bottom read from the profile at that chord fraction) | the section of the spar in each rib plane (+ clearance) |
| **Wing key** (clé d'aile) | diameter, length, chord position and height offset, from which rib to which rib (root side), sleeve (outer diameter, length), gap to the mirror wing | a rod and, optionally, its sleeve, along the root axis (path direction at the root) | a round hole in every rib it crosses; replaces the placeholder `wingkey` |
| **Comb** (peigne) | line (leading edge, trailing edge or a chord position), width, depth of the slots, rib thickness + clearance, which ribs | a strip along the line with one slot per rib, at each rib's station and orientation | a matching notch in the ribs, where the strip passes |

### 3.3 The editing UI

* **Rib editor** (replaces `RibTaskPanel` and the profile chooser, one dialog or task panel): profile source (a NACA code with live validation, a `.dat` file from a searchable list with a thumbnail, later UIUC import), chord, thickness, number of points, finite trailing edge, spline options; a **preview** that draws the outline with the chord line, the camber line, the maximum thickness, and an overlay of the structure elements at this rib (spar sections, key hole, comb notch); a read-out (thickness %, camber %, position of the maximum); **Apply to**: this rib / all the ribs of the panel / the whole wing; the XFoil button stays. The NACA fields are applied (fixing today's bug).
* **Structure editor** (a dialog opened from the wing, also a tab of the wizard later): the list of elements of the wing (add / remove / edit), the parameters of the selected one, a chordwise preview at the root and at the tip with all the elements, and a spanwise preview (top view).
* In the tree: a **Structure** folder under the wing holds the elements.

## 4. Steps (each verified in FreeCAD, then committed)

1. **13.1 Rib editor.** Dialog with live preview and read-out, NACA and `.dat` applied for real, apply to rib / panel / wing, debug prints removed. Tests: apply NACA 4412 to a panel → every rib has the profile and the right thickness / camber; save / reload; examples still open.
2. **13.2 Cut-out engine.** `Cutouts` on the ribs, 2-D subtraction, a test element (a plain rectangle) to prove the chain: area of the rib = profile area − section area, no touched object, rebuilding a panel keeps the links.
3. **13.3 Spar.** Strip and tube; chord position, span range, clipping to the airfoil; cut-outs. Tests: the section of the spar in a rib plane equals its width × height; the solid length equals the path length of the span range; twist and dihedral; save / reload; a spar across two panels (junction rib shared).
4. **13.4 Wing key.** Rod + sleeve + holes in the root ribs; replaces `wingkey`. Tests: the hole diameter, the number of ribs crossed, the key axis along the path at the root.
5. **13.5 Comb.** Slotted strip along the leading edge / trailing edge / chord line, notches in the ribs. Tests: one slot per rib at the right station, slot width = rib thickness + clearance.
6. **13.6 Structure editor and integration** (tree folder, wizard tab, convert / planform / insert-a-panel interplay: cutting a panel must keep the elements spanning it, appending a panel must extend an element that reaches the tip, deleting a panel must trim them).
7. **13.7 Documentation**: tutorial with screenshots; optional later: parts list and flat export (DXF / SVG) of the ribs with their cut-outs for laser cutting.

## 5. Risks

* **Booleans and recompute time**: one 2-D cut per rib and element is cheap, but a wing with 100 ribs and 3 elements recomputes 300 cuts; a recompute budget will be measured at 13.2 (and the cuts skipped when nothing changed, as the ribs already do).
* **Following a twisted, swept, dihedral wing**: the elements are built from the rib placements, so they follow; a long spar through a bend is a polyline of straight pieces between ribs unless smoothed (decision 5).
* **Interplay with the existing machinery**: intermediate ribs are reused when their number changes, junction ribs are shared, a panel can be cut or appended: each of those must keep the `Cutouts` links. Covered by extending the existing chained-panel tests.
* **Hollow panels (cavity)** and spars: a cavity shell and a spar overlap; v1 keeps them separate (documented), no automatic subtraction.
* The words (decision 1): if *peigne* means something else, step 13.5 changes.

## 6. Decisions to validate (recommendation first)

1. **Definitions** as in §2 (longeron = spar along the span, peigne = slotted strip holding the ribs, clé d'aile = joiner tube through the root ribs) — *please confirm, especially "peigne"*.
2. **Engine**: the ribs subtract the sections of the structure elements (cut-outs in the ribs), rather than generating loose solids only — **yes**.
3. **Spar types in v1**: strip (rectangular) and tube; I-beam / box in a later step — **yes**.
4. **Positioning**: chord fraction (%) at the start and the end of the span range, with an optional absolute offset — **yes**.
5. **Long elements through a bend**: straight pieces between ribs in v1, smoothing later — **yes**.
6. **Wing key**: rod + optional sleeve + holes in the root ribs of **one** half-wing, the mirror half-wing getting the matching holes later when a mirror feature exists — **yes**.
7. **UI**: one *Rib editor* dialog and one *Structure editor* dialog (not docked panels), a *Structure* folder in the tree — **yes**.
8. **Export** (flat DXF / SVG with cut-outs): outside this phase, listed as a follow-up — **yes**.

---

# Éditeur de profils et structure de l'aile (longerons, peignes, clé d'aile) — phase 13 — plan à valider

*Statut : plan seul, rien n'est implémenté. Branche : `feature/structure-and-profile-editor` (créée depuis la pointe de `feature/rib-sections-and-elliptic-edges`, elle contient donc les phases 10 à 12).*

## 1. L'existant (inventaire vérifié dans le code)

| Élément | Ce que c'est | Limites |
|---|---|---|
| `WingRib` (`ribObject.py`) | Une nervure = **une face** (le contour du profil) venant d'un fichier `.dat` ou d'un profil NACA 4/5 chiffres généré ; `Chord`, `Thickness` (extrusion selon Y, 0 = face plate), `useSpline`, `splitSpline`, `finite_TE`, `NacaNbrPoint`, `Coordinates` | ni découpes ni trous : une nervure ne peut recevoir ni longeron, ni clé, ni peigne |
| Propriété `wingkey` de `WingRib` | une longueur déclarée « pour la clé d'aile » | **déclarée et lue par rien** : un emplacement réservé |
| `RibTaskPanel` + `resources/ribTaskPanel.ui` | Panneau d'édition d'**une** nervure : épaisseur, corde, spline, nom de fichier, champs NACA, table des coordonnées, petite vue, bouton XFoil | OK n'applique que l'épaisseur, la corde, la spline et le nom de fichier : **le numéro NACA, le nombre de points et le bord de fuite fini affichés ne sont pas appliqués** (et des `print` de débogage « -bug- » traînent) ; pas d'aperçu en direct de ce qu'on tape ; une seule nervure à la fois |
| `SelectObjectUI` (`airPlaneDesignProfilUI.py` + `selectRibProfil.ui`) | Arbre du dossier de profils avec aperçu zoomable, utilisé à la création d'une nervure | pas de recherche, pas de lecture d'épaisseur / cambrure, pas d'aperçu de la corde, une poignée de profils (7 fichiers + dossiers NACA / Eppler / AG) |
| Aile, panneaux | nervures, bords, chemin, forme en plan, cavité (coque creuse) | **aucune structure** : rien entre les nervures ; la cavité est une coque du panneau entier, pas des longerons |

## 2. Objectifs

* **A.** Une meilleure IHM d'édition des nervures / profils : éditer un profil avec aperçu en direct, l'appliquer à une nervure, à un panneau ou à toute l'aile, voir où ira la structure.
* **B.** Des éléments de structure sur l'aile : **longerons**, **peignes** et **clé d'aile** (la jonction entre les deux demi-ailes), générés à partir de l'aile, qui suivent ses nervures, avec les **découpes** correspondantes dans les nervures.

Ma lecture des mots (à confirmer, décision 1) : *longeron* = un longeron qui court selon l'envergure (une planche ou un tube à une position de corde choisie, éventuellement un caisson de deux semelles et une âme) ; *peigne* = une bande avec une fente par nervure, les nervures s'y logent (elle les bloque à leur station, typiquement le long du bord d'attaque ou de fuite) ; *clé d'aile* = un tube ou une tige (carbone, aluminium) qui traverse les nervures d'emplanture, fixée dans un fourreau dans une demi-aile et enfichée dans l'autre.

## 3. Conception

### 3.1 Le moteur : les éléments de structure découpent les nervures

Aujourd'hui les nervures sont des faces indépendantes. L'idée centrale : un **élément de structure connaît sa section dans n'importe quel plan de nervure**, et chaque nervure soustrait les sections des éléments qui la traversent.

* `WingRib` reçoit une liste de liens `Cutouts` (les éléments de structure qui la découpent) et son `execute` soustrait de la face du profil la section 2D de chaque élément dans le plan de la nervure (booléens sur faces planes : robustes et peu coûteux). Une nervure avec `Thickness` devient une plaque fendue, prête à découper.
* Un élément de structure (`WingSpar`, `WingKey`, `WingComb`) est un `Part::FeaturePython` avec son propre solide, construit **à partir des nervures des panneaux qu'il couvre** (leurs origines, cordes, orientations) : les mêmes données que lisent déjà les panneaux. Modifier une nervure déplace l'élément ; modifier l'élément redécoupe les nervures (une chaîne de dépendances, sans cycle : les éléments lisent les *placements* des nervures, les nervures lisent les *sections* des éléments calculées sur les mêmes stations, pas leurs formes mutuelles).
* Tout est optionnel : une aile sans structure est exactement ce qu'elle est aujourd'hui (la base Hawker doit rester identique).

### 3.2 Les éléments

| Élément | Paramètres | Solide | Découpe dans les nervures |
|---|---|---|---|
| **Longeron** | étendue en envergure (panneau i → j), position de corde au début et à la fin (% de corde, ou depuis le bord d'attaque en mm), type (planche, tube, double T plus tard), largeur, hauteur (ou diamètre), épaisseur d'âme, jeu optionnel | balayé à travers les stations de nervures à cette fraction de corde, suit le vrillage et le dièdre ; hauteur limitée au profil (extrados / intrados lus dans le profil à cette fraction de corde) | la section du longeron dans chaque plan de nervure (+ jeu) |
| **Clé d'aile** | diamètre, longueur, position de corde et décalage de hauteur, de quelle nervure à quelle nervure (côté emplanture), fourreau (diamètre extérieur, longueur), jeu avec la demi-aile symétrique | une tige et, en option, son fourreau, selon l'axe de l'emplanture (direction du chemin à l'emplanture) | un trou rond dans chaque nervure traversée ; remplace l'emplacement `wingkey` |
| **Peigne** | ligne (bord d'attaque, bord de fuite ou une position de corde), largeur, profondeur des fentes, épaisseur de nervure + jeu, quelles nervures | une bande le long de la ligne avec une fente par nervure, à la station et selon l'orientation de chacune | une encoche correspondante dans les nervures, là où passe la bande |

### 3.3 L'IHM d'édition

* **Éditeur de nervure** (remplace `RibTaskPanel` et le sélecteur de profils, un dialogue ou panneau de tâche) : source du profil (un code NACA avec validation en direct, un fichier `.dat` pris dans une liste avec recherche et vignette, plus tard l'import UIUC), corde, épaisseur, nombre de points, bord de fuite fini, options de spline ; un **aperçu** qui dessine le contour avec la ligne de corde, la ligne de cambrure, l'épaisseur maximale, et la superposition des éléments de structure à cette nervure (sections de longerons, trou de clé, encoche de peigne) ; une lecture (épaisseur %, cambrure %, position du maximum) ; **Appliquer à** : cette nervure / toutes les nervures du panneau / toute l'aile ; le bouton XFoil reste. Les champs NACA sont appliqués (ce qui corrige le défaut actuel).
* **Éditeur de structure** (un dialogue ouvert depuis l'aile, plus tard aussi un onglet de l'assistant) : la liste des éléments de l'aile (ajouter / retirer / éditer), les paramètres de l'élément sélectionné, un aperçu en coupe à l'emplanture et au bout avec tous les éléments, et un aperçu en vue de dessus.
* Dans l'arbre : un dossier **Structure** sous l'aile contient les éléments.

## 4. Étapes (chacune vérifiée dans FreeCAD, puis commitée)

1. **13.1 Éditeur de nervure.** Dialogue avec aperçu et lecture en direct, NACA et `.dat` réellement appliqués, appliquer à nervure / panneau / aile, `print` de débogage retirés. Tests : appliquer un NACA 4412 à un panneau → chaque nervure a le profil, l'épaisseur et la cambrure justes ; enregistrement / rechargement ; les exemples s'ouvrent toujours.
2. **13.2 Moteur de découpes.** `Cutouts` sur les nervures, soustraction 2D, un élément de test (un simple rectangle) pour prouver la chaîne : aire de la nervure = aire du profil − aire de la section, aucun objet « touché », reconstruire un panneau conserve les liens.
3. **13.3 Longeron.** Planche et tube ; position de corde, étendue en envergure, limitation au profil ; découpes. Tests : la section du longeron dans un plan de nervure vaut largeur × hauteur ; la longueur du solide vaut celle du chemin sur l'étendue ; vrillage et dièdre ; enregistrement / rechargement ; un longeron sur deux panneaux (nervure de jonction partagée).
4. **13.4 Clé d'aile.** Tige + fourreau + trous dans les nervures d'emplanture ; remplace `wingkey`. Tests : diamètre du trou, nombre de nervures traversées, axe de la clé selon le chemin à l'emplanture.
5. **13.5 Peigne.** Bande fendue le long du bord d'attaque / de fuite / d'une ligne de corde, encoches dans les nervures. Tests : une fente par nervure à la bonne station, largeur de fente = épaisseur de nervure + jeu.
6. **13.6 Éditeur de structure et intégration** (dossier dans l'arbre, onglet de l'assistant, interactions avec convertir / forme en plan / insérer un panneau : couper un panneau doit conserver les éléments qui le couvrent, ajouter un panneau doit prolonger un élément qui va jusqu'au bout, supprimer un panneau doit les raccourcir).
7. **13.7 Documentation** : tutoriel avec captures ; plus tard en option : liste de pièces et export à plat (DXF / SVG) des nervures avec leurs découpes pour la découpe laser.

## 5. Risques

* **Booléens et temps de recalcul** : une coupe 2D par nervure et par élément est peu coûteuse, mais une aile de 100 nervures avec 3 éléments recalcule 300 coupes ; un budget de recalcul sera mesuré à la 13.2 (et les coupes sautées quand rien ne change, comme le font déjà les nervures).
* **Suivre une aile vrillée, en flèche, avec dièdre** : les éléments sont construits à partir des placements des nervures, donc ils suivent ; un long longeron à travers un coude est une polyligne de morceaux droits entre nervures tant qu'on ne lisse pas (décision 5).
* **Interactions avec la machinerie existante** : les nervures intermédiaires sont réutilisées quand leur nombre change, les nervures de jonction sont partagées, un panneau peut être coupé ou ajouté : chacun doit conserver les liens `Cutouts`. Couvert en étendant les tests existants de panneaux chaînés.
* **Panneaux creux (cavité)** et longerons : une coque de cavité et un longeron se recouvrent ; la v1 les garde séparés (documenté), sans soustraction automatique.
* Les mots (décision 1) : si *peigne* désigne autre chose, l'étape 13.5 change.

## 6. Décisions à valider (recommandation en premier)

1. **Définitions** comme au §2 (longeron = longeron selon l'envergure, peigne = bande fendue qui retient les nervures, clé d'aile = tube de jonction à travers les nervures d'emplanture) — *à confirmer, surtout « peigne »*.
2. **Moteur** : les nervures soustraient les sections des éléments de structure (découpes dans les nervures), plutôt que de générer seulement des solides libres — **oui**.
3. **Types de longeron en v1** : planche (rectangulaire) et tube ; double T / caisson dans une étape ultérieure — **oui**.
4. **Positionnement** : fraction de corde (%) au début et à la fin de l'étendue, avec un décalage absolu optionnel — **oui**.
5. **Longs éléments à travers un coude** : morceaux droits entre nervures en v1, lissage plus tard — **oui**.
6. **Clé d'aile** : tige + fourreau optionnel + trous dans les nervures d'emplanture d'**une** demi-aile, la demi-aile symétrique recevant les trous correspondants quand une fonction miroir existera — **oui**.
7. **IHM** : un dialogue *Éditeur de nervure* et un dialogue *Éditeur de structure* (pas de panneaux ancrés), un dossier *Structure* dans l'arbre — **oui**.
8. **Export** (DXF / SVG à plat avec découpes) : hors de cette phase, listé comme suite — **oui**.
