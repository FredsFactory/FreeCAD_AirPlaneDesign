# Wing wizard — clean-up and redesign (phase 12) — plan to validate

*Status: plan validated on 2026-12-19 (decision A changed: remove and require conversion; B–G as recommended). Steps 12.1 to 12.4 done; 12.5 to do. English first, version française plus bas.*

## 1. What exists today (inventory, checked in the code)

| Piece | What it is | Used by | Verdict |
|---|---|---|---|
| `airPlaneDesignWPanel` · "Create a wing (old release)" · `wpgroupCommand.py` | Toolbar command that builds a `WPanel` group (`App::DocumentObjectGroupPython`) from the old table dialog | toolbar + menu | **remove the command** |
| `WPanel` class + `ViewProviderPanel` (`wpgroupObject.py`, `wpgroupViewProvider.py`, facade `airPlanePanel.py`) | the object the command made | `examples/Wing-example.FCStd` stores it (`airPlanePanel.WPanel`) | **keep as a loader** (old documents must open) |
| `airPlaneDesignWingWizard` · "Wing wizard" · `airPlaneWingWizard.py` | Current wizard: table → for every row two ribs + a lofted `WingSPanel`, optional cavity | toolbar | **rewrite** on the new engine (§3) |
| `WingSPanel` (`swpanelObject.py`, `swpanelViewProvider.py`, facade `airPlaneSWPanel.py`) | Old lofted panel with `RootRib` / `TipRib`, one per wizard row, no link to the edge sketches | the wizard only; documents made with it; the cavity code recognises it | **keep as a loader** (and for the cavity code), stop creating it |
| `swpanelCommand.py` (`airPlaneDesignSWingPanel`) | Old "add a panel" command, not in any toolbar; still reached as a fallback of the panel button when a wing has no skeleton | `wpanelCommand.py:446` | **remove**; the fallback becomes an error message ("select a wing") |
| `airPlaneWingUI.WingEditorPanel` + `resources/airPlaneDesignWingdialog.ui` | The wizard dialog (13 table columns, three of them rotations nobody uses, a *"Elliptical Wing"* tab that only holds an empty `QGraphicsView`) | old command + wizard | **replace** by the new dialog (§3) |
| `resources/dialog.ui`, `resources/selectobject.ui` | `selectobject.ui` is referenced nowhere; `dialog.ui` only in comments/old paths | — | **remove after a last grep** |
| `appendWingPanel`, `buildWingPanels`, `_lineSketch` (`wpanelCommand.py`) + the per-panel-sketch branch of the panel button | Way of working before phase 9 (one sketch per curve and panel) | wings made before phase 9, the *convert* test | **decision A** below |
| `wingTaskPanel.py` (+ `airPlaneWpanelTask.ui`) | Edit panel of the wing: shows `WingLength`, `WingRootChoord` that the new wing has not, and a table | double click on a Wing | **decision B** below |

What the examples need (from their `Document.xml`): `Wing`, `WingPanel`, `WingRib`, `Plane`, **`WPanel`** (Wing-example) — nothing else of the old code. So the *objects* stay loadable; only the *ways to create* the old objects go.

## 2. Clean-up (step 12.1) — what is deleted and what is not

Deleted: the command *Create a wing (old release)* (module, toolbar entry, menu entry, `live.py` line, facade import), `swpanelCommand.py` and the fallback that reached it, the old dialog code and `.ui`, `selectobject.ui`, and the tests that only covered them. Kept, with a comment saying why: `WPanel`, `WingSPanel`, their view providers and the facades (documents store those module paths), and the cavity code's support of `WingSPanel`.

Safety net: `verify_all.py` already opens the six examples + the cavity example (7 checks) and the shim tests cover the saved module paths; both stay green, and a new test opens a document saved with a `WingSPanel`-style fake (the cavity wizard test already builds one).

## 3. The new wizard (steps 12.2–12.5)

### 3.1 What it builds

One **wing** in the current architecture (phase 9–11): root rib, `WingPath` / `WingLeadingEdge` / `WingTrailingEdge` with **one segment per panel**, one `WingPanel` per row reading its segment, chained panels sharing their junction rib, `IntermediateRibs` per panel, `MinTipChord`, optional cavity per panel. If a Wing (or a plane) is selected, the new wing is attached to it as before. *Cancel* creates nothing (today the old code creates ribs before checking the answer).

### 3.2 Dialog

Two tabs in one window, one **Create** button, a live **preview** (the existing `QGraphicsView`, drawn with a `QGraphicsScene`: planform outline, rib lines, and a read-out of half-wing area, aspect ratio and tip chord).

**Tab "Wing" (table, one row per panel):**

| Column | Meaning | Note |
|---|---|---|
| Panel | number | |
| Profile | `.dat` file or NACA code | button to pick; one profile per wing in v1 (see decision D) |
| Span | length along Y | mm |
| Root chord | first row editable, then = previous tip chord (greyed: chained panels share the rib) | |
| Tip chord | | |
| Sweep | X shift of the tip nose, relative to the root nose of the panel | replaces "X root / X tip" |
| Dihedral | height gained over the span (Z) | replaces "Z root / Z tip" |
| Twist | tip twist, degrees | |
| Ribs | **intermediate** ribs between the root and the tip rib | replaces "Ribs number" |
| Cavity wall | as today (mm, empty = solid) | kept |

Dropped: the three rotation columns (nothing in the new engine reads them) and the root/tip X, Z columns (derived). Buttons `+`, `-`, "fill with an example" stay; add "copy / paste the table" (roadmap item).

**Tab "Elliptical wing":** shape — *Elliptic (classic)*, *Elliptic trailing edge*, *Elliptic leading edge* (the three modes of `planform.applyPlanform`); root chord `c₀`, semi-span `b`, number of panels, panel split (*equal* or *finer towards the tip*, because the chord drops fastest there), intermediate ribs per panel (proposal 4; `Distribution` stays linear per panel, the panel split does the work), dihedral height, profile, cavity wall. It writes the same table (so what will be built is visible and editable) and the preview shows the ellipse with the stations. Read-out: the formula `c(y) = c₀·√(1−(y/b)²)`, `S = π·c₀·b/4` of the ideal ellipse and the area of the lofted planform.

![The Elliptical wing tab of the wizard: five panels, finer towards the tip](images/wizard-elliptical-tab.png)

### 3.3 Code layout

* `wizardBuild.py` — **no UI**: `planformFromRows(rows)` (rows → stations: y, z, nose x, chord, twist), `buildWing(doc, spec, attach_to=None)` (skeleton with N segments, panels, intermediate ribs, twist, cavities, then `applyPlanform` for an elliptic spec). Tested headless like the other engine modules.
* `wizardDialog.py` — the dialog and the preview, calling `wizardBuild`. **Built in code, not from a `.ui` file** (changed from the first plan: the table, the preview and the validation are tied together and are easier to keep right and to test in Python); the old `.ui` is removed.
* `airPlaneWingWizard.py` — becomes a thin command (`airPlaneDesignWingWizard`) opening the dialog.
* Last used values kept in the FreeCAD user parameters (roadmap item *"wizard remembers settings"*).

### 3.4 Steps (each verified in FreeCAD, then committed)

1. **12.1 Clean-up** (§2). Done when: toolbar shows the same commands minus the old one, the 7 examples open, 42 pytest + `verify_all.py` green.
2. **12.2 `wizardBuild.py` + tests** with a trapezoidal 3-row spec (sweep, dihedral, twist, 2 intermediate ribs): ribs on the path, one segment per panel (`checkWing` empty), values equal to the table, save / reload identical, cavity on one panel; an elliptic spec (analytic chords to 0.1 mm, area within 2 % of `π·c₀·b/4`).
3. **12.3 Dialog** (Wing tab, preview, validation: numbers, positive spans, messages in the dialog, not the console). Tested by opening the dialog in the GUI session, filling it by script and accepting; Cancel leaves the document unchanged.
4. **12.4 Elliptical tab** and its preview.
5. **12.5 Settings, copy / paste, README tutorial with screenshots, changelog.**

### 3.5 Risks

* The dialog is Qt: automated tests can drive it but not look at it; I will check the preview by screenshot in the live session.
* One profile per wing in v1: the old wizard allowed one per row (but the new engine's junction ribs are shared, so a profile change needs an own root rib per panel — doable, see D).
* The table → geometry map reproduces what the old table meant only approximately (rotations dropped); documented.

### 3.6 Decisions to validate (recommendation first)

* **A.** Per-panel-sketch ways of working (pre phase 9): **removed now, conversion required** (decision of 2026-12-19). `appendWingPanel`, `buildWingPanels`, `_lineSketch` and the legacy branches of the panel button are gone; on a wing made that way the panel button asks to use *Convert a wing to single sketches*. The engine still *reads* such wings (the Hawker examples), and the tests build one with `tests/freecad/legacy_wing.py`.
* **B.** `wingTaskPanel` (double click on a wing): **keep for now**; a later step replaces it by the new dialog in "edit" mode (not in this phase).
* **C.** Keep `WPanel` and `WingSPanel` as loaders **and** keep the cavity code's support of `WingSPanel` — **yes**.
* **D.** One profile per wing in v1, per-row profile (own root rib) in a later step — **yes**.
* **E.** Elliptic tab: *three* shapes (classic, trailing edge only, leading edge only) and the panel split *equal / finer towards the tip* — **yes**.
* **F.** Table columns as listed in §3.2 (rotations dropped, X/Z derived) — **yes**.
* **G.** Name of the wizard command and its toolbar position unchanged (`airPlaneDesignWingWizard`); "New elliptic wing" (menu) stays as the one-click shortcut — **yes**.

---

# Assistant de création d'aile — nettoyage et refonte (phase 12) — plan à valider

*Statut : plan validé le 2026-12-19 (décision A modifiée : supprimer et exiger la conversion ; B–G comme recommandé). Étapes 12.1 à 12.4 faites ; 12.5 à faire.*

## 1. L'existant (inventaire vérifié dans le code)

| Élément | Ce que c'est | Utilisé par | Verdict |
|---|---|---|---|
| `airPlaneDesignWPanel` · « Create a wing (old release) » · `wpgroupCommand.py` | Commande de barre d'outils qui construit un groupe `WPanel` à partir de l'ancienne table | barre d'outils + menu | **supprimer la commande** |
| Classe `WPanel` + `ViewProviderPanel` (`wpgroupObject.py`, `wpgroupViewProvider.py`, façade `airPlanePanel.py`) | l'objet que créait la commande | `examples/Wing-example.FCStd` (`airPlanePanel.WPanel`) | **garder comme chargeur** (les anciens documents doivent s'ouvrir) |
| `airPlaneDesignWingWizard` · « Wing wizard » · `airPlaneWingWizard.py` | Assistant actuel : table → pour chaque ligne deux nervures + un `WingSPanel` loftée, cavité en option | barre d'outils | **réécrire** sur le moteur actuel (§3) |
| `WingSPanel` (`swpanelObject.py`, `swpanelViewProvider.py`, façade `airPlaneSWPanel.py`) | Ancien panneau loft avec `RootRib` / `TipRib`, un par ligne, sans lien avec les sketches de bord | l'assistant seul ; les documents créés avec ; le code des cavités le reconnaît | **garder comme chargeur** (et pour les cavités), ne plus le créer |
| `swpanelCommand.py` (`airPlaneDesignSWingPanel`) | Ancienne commande « ajouter un panneau », dans aucune barre ; encore atteinte en repli par le bouton panneau quand l'aile n'a pas de squelette | `wpanelCommand.py:446` | **supprimer** ; le repli devient un message d'erreur (« sélectionnez une aile ») |
| `airPlaneWingUI.WingEditorPanel` + `resources/airPlaneDesignWingdialog.ui` | Dialogue de l'assistant (13 colonnes dont trois rotations que personne n'utilise, un onglet *« Elliptical Wing »* qui ne contient qu'un `QGraphicsView` vide) | ancienne commande + assistant | **remplacer** par le nouveau dialogue (§3) |
| `resources/dialog.ui`, `resources/selectobject.ui` | `selectobject.ui` n'est référencé nulle part ; `dialog.ui` seulement dans des commentaires / anciens chemins | — | **supprimer après un dernier grep** |
| `appendWingPanel`, `buildWingPanels`, `_lineSketch` (`wpanelCommand.py`) + la branche « un sketch par panneau » du bouton panneau | Mode de travail d'avant la phase 9 | ailes d'avant la phase 9, le test de conversion | **décision A** |
| `wingTaskPanel.py` (+ `airPlaneWpanelTask.ui`) | Panneau d'édition de l'aile : affiche `WingLength`, `WingRootChoord` que la nouvelle aile n'a pas, et une table | double clic sur une aile | **décision B** |

Ce dont les exemples ont besoin (d'après leur `Document.xml`) : `Wing`, `WingPanel`, `WingRib`, `Plane`, **`WPanel`** (Wing-example) — rien d'autre de l'ancien code. Les *objets* restent donc chargeables ; seuls les *moyens de créer* les anciens objets disparaissent.

## 2. Nettoyage (étape 12.1)

Supprimés : la commande *Create a wing (old release)* (module, entrée de barre d'outils et de menu, ligne de `live.py`, import de la façade), `swpanelCommand.py` et le repli qui y menait, l'ancien code de dialogue et son `.ui`, `selectobject.ui`, et les tests qui ne couvraient que cela. Conservés, avec un commentaire disant pourquoi : `WPanel`, `WingSPanel`, leurs view providers et les façades (les documents stockent ces chemins de module), et la prise en charge de `WingSPanel` par le code des cavités.

Filet de sécurité : `verify_all.py` ouvre déjà les six exemples + celui des cavités (7 contrôles) et les tests de façades couvrent les chemins de module enregistrés ; les deux restent verts, et un nouveau test ouvre un document de style `WingSPanel` (le test des cavités en construit déjà un).

## 3. Le nouvel assistant (étapes 12.2 à 12.5)

### 3.1 Ce qu'il construit

Une **aile** dans l'architecture actuelle (phases 9–11) : nervure d'emplanture, `WingPath` / `WingLeadingEdge` / `WingTrailingEdge` avec **un segment par panneau**, un `WingPanel` par ligne qui lit son segment, panneaux chaînés partageant leur nervure de jonction, `IntermediateRibs` par panneau, `MinTipChord`, cavité optionnelle par panneau. Si une aile (ou un avion) est sélectionné, la nouvelle aile y est rattachée comme avant. *Annuler* ne crée rien (aujourd'hui l'ancien code crée des nervures avant de vérifier la réponse).

### 3.2 Dialogue

Deux onglets dans une fenêtre, un bouton **Créer**, un **aperçu** en direct (le `QGraphicsView` existant, dessiné avec une `QGraphicsScene` : contour en plan, traits de nervures, et lecture de la surface de la demi-aile, de l'allongement et de la corde de bout).

**Onglet « Wing » (table, une ligne par panneau) :**

| Colonne | Sens | Remarque |
|---|---|---|
| Panel | numéro | |
| Profile | fichier `.dat` ou code NACA | bouton de choix ; un profil par aile en v1 (voir décision D) |
| Span | longueur selon Y | mm |
| Root chord | éditable pour la première ligne, ensuite = corde de bout du précédent (grisée : les panneaux chaînés partagent la nervure) | |
| Tip chord | | |
| Sweep | décalage X du nez de bout par rapport au nez d'emplanture du panneau | remplace « X root / X tip » |
| Dihedral | hauteur gagnée sur l'envergure (Z) | remplace « Z root / Z tip » |
| Twist | vrillage de bout, degrés | |
| Ribs | nervures **intermédiaires** entre l'emplanture et le saumon | remplace « Ribs number » |
| Cavity wall | comme aujourd'hui (mm, vide = plein) | conservée |

Retirées : les trois colonnes de rotation (rien dans le nouveau moteur ne les lit) et les colonnes X, Z root/tip (déduites). Les boutons `+`, `-`, « remplir avec un exemple » restent ; on ajoute « copier / coller la table » (point de la feuille de route).

**Onglet « Elliptical wing » :** forme — *Elliptique (classique)*, *Bord de fuite elliptique*, *Bord d'attaque elliptique* (les trois modes de `planform.applyPlanform`) ; corde d'emplanture `c₀`, demi-envergure `b`, nombre de panneaux, découpage (*égal* ou *plus fin vers le bout*, car la corde chute le plus vite là), nervures intermédiaires par panneau (proposition 4 ; `Distribution` reste linéaire par panneau, c'est le découpage qui travaille), hauteur de dièdre, profil, paroi de cavité. Il remplit la même table (on voit et on peut éditer ce qui sera construit) et l'aperçu montre l'ellipse avec les stations. Lecture : la formule `c(y) = c₀·√(1−(y/b)²)`, `S = π·c₀·b/4` de l'ellipse idéale et la surface de la forme en plan loftée.

![Onglet Elliptical wing de l'assistant : cinq panneaux, plus fins vers le bout](images/wizard-elliptical-tab.png)

### 3.3 Organisation du code

* `wizardBuild.py` — **sans interface** : `planformFromRows(rows)` (lignes → stations : y, z, x du nez, corde, vrillage), `buildWing(doc, spec, attach_to=None)` (squelette à N segments, panneaux, nervures intermédiaires, vrillage, cavités, puis `applyPlanform` pour une spec elliptique). Testé sans interface comme les autres modules moteur.
* `wizardDialog.py` — le dialogue et l'aperçu, qui appellent `wizardBuild`. **Construit en code, sans fichier `.ui`** (changé par rapport au premier plan : la table, l'aperçu et la validation sont liés et plus faciles à tenir justes et à tester en Python) ; l'ancien `.ui` est supprimé.
* `airPlaneWingWizard.py` — devient une commande mince (`airPlaneDesignWingWizard`) qui ouvre le dialogue.
* Dernières valeurs gardées dans les paramètres utilisateur FreeCAD (point de la feuille de route *« l'assistant se souvient des réglages »*).

### 3.4 Étapes (chacune vérifiée dans FreeCAD, puis commitée)

1. **12.1 Nettoyage** (§2). Fait quand : la barre d'outils montre les mêmes commandes moins l'ancienne, les 7 exemples s'ouvrent, 42 pytest + `verify_all.py` verts.
2. **12.2 `wizardBuild.py` + tests** avec une spec trapézoïdale à 3 lignes (flèche, dièdre, vrillage, 2 nervures intermédiaires) : nervures sur le chemin, un segment par panneau (`checkWing` vide), valeurs égales à la table, enregistrement / rechargement identiques, cavité sur un panneau ; une spec elliptique (cordes analytiques à 0,1 mm, surface à 2 % de `π·c₀·b/4`).
3. **12.3 Dialogue** (onglet Wing, aperçu, validation : nombres, envergures positives, messages dans le dialogue et non dans la console). Testé en ouvrant le dialogue dans la session graphique, en le remplissant par script et en validant ; Annuler laisse le document inchangé.
4. **12.4 Onglet elliptique** et son aperçu.
5. **12.5 Réglages, copier / coller, tutoriel README avec captures, changelog.**

### 3.5 Risques

* Le dialogue est du Qt : les tests automatiques le pilotent mais ne le voient pas ; je vérifierai l'aperçu par capture d'écran dans la session graphique.
* Un profil par aile en v1 : l'ancien assistant en permettait un par ligne (mais dans le nouveau moteur les nervures de jonction sont partagées, donc changer de profil demande une nervure d'emplanture propre par panneau — faisable, voir D).
* La correspondance table → géométrie ne reproduit que de façon approchée ce que signifiait l'ancienne table (rotations abandonnées) ; documenté.

### 3.6 Décisions à valider (recommandation en premier)

* **A.** Mode « un sketch par panneau » (avant la phase 9) : **supprimé maintenant, conversion exigée** (décision du 2026-12-19). `appendWingPanel`, `buildWingPanels`, `_lineSketch` et les branches anciennes du bouton panneau ont disparu ; sur une aile faite ainsi, le bouton panneau demande d'utiliser *Convert a wing to single sketches*. Le moteur *lit* toujours ces ailes (les exemples Hawker), et les tests en construisent une avec `tests/freecad/legacy_wing.py`.
* **B.** `wingTaskPanel` (double clic sur une aile) : **garder pour l'instant** ; une étape ultérieure le remplace par le nouveau dialogue en mode « édition » (hors de cette phase).
* **C.** Garder `WPanel` et `WingSPanel` comme chargeurs **et** la prise en charge de `WingSPanel` par le code des cavités — **oui**.
* **D.** Un profil par aile en v1, un par ligne (nervure d'emplanture propre) dans une étape ultérieure — **oui**.
* **E.** Onglet elliptique : *trois* formes (classique, bord de fuite seul, bord d'attaque seul) et découpage *égal / plus fin vers le bout* — **oui**.
* **F.** Colonnes de la table comme en §3.2 (rotations abandonnées, X/Z déduits) — **oui**.
* **G.** Nom de la commande de l'assistant et position dans la barre d'outils inchangés (`airPlaneDesignWingWizard`) ; « New elliptic wing » (menu) reste le raccourci en un clic — **oui**.
