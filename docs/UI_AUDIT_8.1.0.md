# UI audit 8.1.0 — what the interface is today, what it costs, and what to compare

*Date 2026-12-23 · branch `v0.8.1/8.1.0-audit` · mock-ups: [`docs/mockups/8.1.0-wing-panel.html`](mockups/8.1.0-wing-panel.html). English first, version française plus bas.*

> **How the numbers were made.** The gesture counts below come from **reading the code** of the dialogs (what a person has to click, select or type), not from a measurement in the interface. They are the *minimum* for someone who knows the interface. The measure with the real driver (`tests/freecad/scenarios/driver.py`, one driver call = one gesture) is planned (§6) and will be repeated in 8.1.8 to compare *after* with *before*.
> **Convention:** a gesture is a click, a double click, a selection in the tree or in a list, or one value typed in a field. Opening a menu and choosing an item are 2 gestures, a toolbar icon is 1.

## 1. What exists today

| Where | What | How it opens | Non-modal? |
|---|---|---|---|
| Toolbar (7 icons) | Plane, Wing, Wing panel, Rib, **Wing wizard**, Nacelle, Cavity | click | — |
| Menu only (8 commands) | Convert wing, Insert a panel (cut in two), Ribs per section, Planform shape, New elliptic wing, Rebuild wing path and edges, Put the wing in its own frame, **Wing structure** | menu, on the selection | — |
| **Wing wizard** | table of panels (span, root chord, tip chord, sweep, dihedral, twist, ribs, cavity) + an elliptical wing tab + a drawing | toolbar | **no** (`exec_`) |
| **Wing editor** (double click on the wing) | 4 tabs: Profile, Planform, Ribs, Structure | double click | **no** (`exec_`) |
| **Rib editor** (double click on a rib) | profile, chord, thickness, scope (this rib / its panel / the whole wing), XFoil | double click | **no** (`exec_`) |
| **Structure** (menu, or tab of the wing editor) | spars, key, combs, preview of the cut-outs | menu | **no** (`exec_`) |
| Plane, Nacelle (double click) | task panel of FreeCAD | double click | yes (`Control.showDialog`) |
| Cavity | dialog | toolbar | no |

**Four editors of the wing (wizard, wing editor, rib editor, structure) are modal; no dock exists.** While one is open the tree, the 3D view and the other objects cannot be used. Only the plane and the nacelle use FreeCAD's task panel.

## 2. Four usage paths, counted

| # | Path | Gestures (minimum) | The steps |
|---|---|---|---|
| 1 | **A 3-panel wing from scratch** | **2** with the example table that the wizard opens with (3 panels already); **about 12** with your own dimensions | toolbar *Wing wizard* (1) · type 3 spans, 1 root chord, 3 tip chords, 3 sweeps (10 fields) · *Create* (1) |
| 2 | **Change the profile of ONE panel** | **6** | expand the wing in the tree (1), expand the panel (1), double click one of its ribs (1) · in the rib editor choose the scope *All the ribs of its panel* (1), type the NACA code (1), *OK* (1) |
| 3 | **Add an intermediate rib to one panel** | **5** | find the wing in the tree and double click it (2) · tab *Ribs* (1) · raise the spin of that panel (1) · *OK* (1) |
| 4 | **Add a spar** | **5** | select the wing (1) · menu *Wing structure...* (2) · *Add a strip spar* (1) · close (1) |
| 5 | *(not in the roadmap, added by this audit)* **Change the span of the 2nd panel** | **8 or more** | no field does it: open the sketch of the path, the leading edge and the trailing edge, select the segment, edit the constraint, three times; or rebuild the wing in the wizard |

## 3. What the audit finds

1. **The profile of one panel cannot be set from the wing editor**: its *Profile* tab is *"given to every rib of the wing"*. Path 2 goes through a rib, 6 gestures, and the rib editor then also shows the wing-wide scope.
2. **No place for the planform of a panel**: chord, span, sweep, dihedral and twist of ONE panel live in the wizard (creation only) and in the sketches. After creation, path 5 is the worst of the list. This is the core of *per-panel editing*.
3. **Everything is modal**: you cannot select a panel in the tree and see its values change in an open dialog, nor keep the editor open while checking the 3D view. Each path starts by finding the object in the tree.
4. **Tabs that move and change size**: the 4 tabs of the wing editor have different contents and the dialog resizes (the pain point of 2026-12-21).
5. **Same data, several places**: the thickness was set for the whole wing in two places (fixed in 8.0.9: per panel); the structure is a tab of the wing editor **and** a separate dialog; the ribs of a panel are in the wing editor (count) **and** in the rib editor (profile).
6. **Commands without a rule for the selection**: the 8 menu-only commands act on "the selected wing or panel" but have no icon and no common way to say what they need.
7. **Nacelle and cavity** sit in the same toolbar as the wing (separated in 8.1.1).
8. **No feedback in the 3D view** of which panel a dialog edits.

## 4. Task panel or dock — to decide

| | FreeCAD task panel (`Gui.Control.showDialog`) | Free dock (`QDockWidget`) |
|---|---|---|
| Fits the platform | yes, same look as the plane and the nacelle | no precedent in this workbench; common in FreeCAD add-ons |
| Open while working in the tree and the 3D view | the panel lives in the *Tasks* tab of the combo view; **one task at a time**, and the tree is one tab away | **yes**, next to the tree and the 3D view |
| Width | narrow column (the combo view): a panel list **and** a detail pane do not fit side by side | as wide as you dock it: list on the left, detail on the right (the 8.1.3 design) |
| Selection bound to the tree | possible (`SelectionObserver`) | possible, same code |
| Closing | the task ends with OK / Cancel: **an edit-in-place, not a view** | persists; must survive document close and `live.reload()` (a cost, listed in the roadmap) |
| Undo / one change = one step | same strategy needed | same |
| **Recommendation** | fallback for narrow screens | **the dock**: it is the only one where the panel is a *view* of the model that stays beside the 3D view, which is what the chosen paradigm says. The task panel stays the form of the object-specific editors (plane, nacelle). |

## 5. Mock-ups (to validate)

[`docs/mockups/8.1.0-wing-panel.html`](mockups/8.1.0-wing-panel.html) shows the same wing in two variants, open it in a browser: **A — the dock** (panel list on the left, detail on the right, "apply to the whole wing", rib thickness per panel, structure of the panel, a thumbnail of the profile) and **B — the task panel** (one narrow column, sections that fold). Both show the **per-panel planform** that path 5 lacks. The fields are the real ones of today (`Chord`, `TipTwist`, `RibThickness`, `IntermediateRibs`, profile, structure). *They are pictures: nothing is wired.* Captures: [A — dock](mockups/8.1.0-A-dock.png), [B — task panel](mockups/8.1.0-B-task-panel.png).

**With the dock, the paths become:** 1 → toolbar + *Create* (2) then the panel opens by itself · 2 → select the panel in the tree or in the list (1), type the NACA code (1) · 3 → select the panel (1), raise *Intermediate ribs* (1) · 4 → select the panel (1), *Add a strip spar* in its *Structure* section (1) · 5 → select the panel (1), type the span (1). *About 2 gestures instead of 5 to 8, because the panel is already open on the right object.*

## 6. The spikes (need the FreeCAD interface, not done yet)

| Spike | What to build | Go / no-go criterion |
|---|---|---|
| **Dock** | a throw-away `QDockWidget` bound to the tree selection, in the real GUI | survives closing a document, switching document and `live.reload()`; selection ↔ panel both ways |
| **3D handles (Coin3D)** | a draggable marker at one panel junction, in the 3D view, that changes the span of the panel | the drag moves the value to within 1 mm; **one drag = one undo step**; it survives a recompute and a save / reload; it works in a **moved frame** (8.0.1b: local ↔ global); it can share its picking with the mouse picking of 8.3.4 |
| **Measure** | the paths 1 to 5 above, driven by `driver.py` | the gesture counts of §2 confirmed or corrected |

## 7. Questions for the maintainer

1. **Dock or task panel** — do you validate the recommendation (dock; task panel kept for plane and nacelle)?
2. **Should every modal dialog disappear**, or do the wizard (creation) and the structure keep a dialog? *My view: the wizard stays a dialog, it is a creation form; the wing editor, rib editor and structure become views of the dock.*
3. **Ambition of the handles**: junctions and end chords only, or also the twist and the dihedral? *My view: junctions and end chords first.*
4. **Keep the old wing editor** for a few releases as a fallback (menu entry), or remove it when the dock is complete? *My view: keep it one release, flagged as deprecated.*
5. **Wording**: *panel* (the current catalogue) or *tronçon* in French?

## 8. Decisions of the maintainer (2026-12-23)

The maintainer validated the plan: the **dock** (task panel kept for the plane and the nacelle), the **wizard stays a dialog** and the wing, rib and structure editors become views of the dock, the **handles start with junctions and end chords**, the **old wing editor is kept one release** flagged as deprecated. **Wording: in French a wing panel (`WingPanel`) is a *tronçon*** (never *panneau*); *panneau* stays for the interface panels (*panneau de tâche*, *panneau de structure*, the *panneau Aile* dock). The French catalogue, the user guide and the glossary were changed accordingly. The spikes (§6) are still to run.

---

## Version française

> **Comment les chiffres ont été obtenus.** Les comptes de gestes viennent de la **lecture du code** des dialogues (ce qu'il faut cliquer, sélectionner ou taper), pas d'une mesure dans l'interface. C'est le *minimum* pour quelqu'un qui connaît l'interface. La mesure avec le vrai pilote (`driver.py`, un appel = un geste) est prévue (§6) et sera refaite en 8.1.8 pour comparer *après* et *avant*.
> **Convention :** un geste est un clic, un double-clic, une sélection dans l'arbre ou une liste, ou une valeur tapée dans un champ. Ouvrir un menu et choisir une entrée font 2 gestes, une icône de la barre d'outils 1.

**Aujourd'hui.** Barre d'outils de 7 icônes (Plan, Aile, Tronçon, Nervure, **Assistant d'aile**, Nacelle, Cavité) ; 8 commandes de menu seulement (Convertir, Insérer un tronçon, Nervures par section, Forme en plan, Nouvelle aile elliptique, Reconstruire le chemin et les bords, Mettre l'aile dans son repère, **Structure de l'aile**). L'assistant, l'éditeur d'aile (4 onglets : Profil, Forme en plan, Nervures, Structure), l'éditeur de nervure et la structure sont **tous modaux** (`exec_`) ; aucun dock n'existe ; seuls le plan et la nacelle utilisent le panneau de tâche de FreeCAD.

**Quatre parcours comptés** : (1) une aile à 3 tronçons : **2 gestes** avec le tableau d'exemple de l'assistant, **environ 12** avec ses propres cotes ; (2) changer le profil d'UN tronçon : **6** (dérouler l'aile et le tronçon dans l'arbre, double-clic sur une nervure, portée *Toutes les nervures de son panneau*, code NACA, OK) ; (3) ajouter une nervure intermédiaire : **5** ; (4) poser un longeron : **5** ; (5) *ajouté par l'audit* : changer l'envergure du 2e tronçon : **8 ou plus** (aucun champ ne le permet : il faut passer par les croquis ou refaire l'aile).

**Constats** : le profil d'un tronçon n'est pas réglable depuis l'éditeur d'aile (son onglet Profil vaut pour toute l'aile) ; aucune place pour la forme en plan d'un tronçon (corde, envergure, flèche, dièdre, vrillage) après la création ; tout est modal, donc rien ne se règle avec l'arbre et la vue 3D sous les yeux ; onglets qui bougent et changent de taille ; mêmes données à plusieurs endroits (épaisseur : corrigé en 8.0.9 ; structure : onglet **et** dialogue ; nervures : éditeur d'aile **et** de nervure) ; commandes de menu sans règle de sélection ni icône ; nacelle et cavité mélangées à l'aile ; aucun retour dans la vue 3D du tronçon édité.

**Panneau de tâche ou dock** (tableau du §4) : **je recommande le dock** : c'est le seul qui reste à côté de l'arbre et de la vue 3D comme une *vue* du modèle (le paradigme choisi), assez large pour une liste de tronçons à gauche et un détail à droite ; son coût est son cycle de vie (fermeture de document, `live.reload()`). Le panneau de tâche reste la forme des éditeurs propres à un objet (plan, nacelle) et le repli pour les petits écrans.

**Maquettes** : [`docs/mockups/8.1.0-wing-panel.html`](mockups/8.1.0-wing-panel.html), à ouvrir dans un navigateur (captures : [A](mockups/8.1.0-A-dock.png), [B](mockups/8.1.0-B-task-panel.png)) : **A — le dock** et **B — le panneau de tâche**, avec la forme en plan **par tronçon** qui manque au parcours 5. Ce sont des images : rien n'est branché. Avec le dock, les parcours deviennent : 1 → 2 gestes puis le panneau s'ouvre seul · 2 → 2 · 3 → 2 · 4 → 2 · 5 → 2 (au lieu de 5 à 8, car le panneau est déjà ouvert sur le bon objet).

**Les spikes** (il faut l'interface de FreeCAD, pas encore faits) : un dock jetable lié à la sélection de l'arbre (survit à la fermeture et au changement de document et à `live.reload()`) ; une **poignée 3D (Coin3D)** au raccord de deux tronçons qui règle l'envergure (à 1 mm près, **un glissement = un pas d'annulation**, survit au recalcul et à l'enregistrement, fonctionne **dans un repère déplacé**, partage la sélection à la souris de la 8.3.4) ; la **mesure** des parcours 1 à 5 avec le pilote.

**Questions** : (1) dock ou panneau de tâche ? (2) tous les dialogues modaux doivent-ils disparaître ? *Mon avis : l'assistant reste un dialogue (formulaire de création) ; éditeur d'aile, de nervure et structure deviennent des vues du dock.* (3) ambition des poignées : raccords et cordes d'extrémité d'abord ? (4) garder l'ancien éditeur d'aile une version, marqué obsolète ? (5) « panneau » (catalogue actuel) ou « tronçon » en français ?

**Décisions du mainteneur (2026-12-23)** : plan validé (dock ; l'assistant reste un dialogue ; éditeurs d'aile, de nervure et structure deviennent des vues du dock ; poignées sur les raccords et cordes d'extrémité d'abord ; ancien éditeur d'aile gardé une version, marqué obsolète). **Vocabulaire : en français un `WingPanel` est un *tronçon*** (jamais *panneau*) ; *panneau* reste pour les panneaux de l'interface (*panneau de tâche*, *panneau de structure*, le dock *panneau Aile*). Catalogue français, guide utilisateur et glossaire mis à jour. Les spikes (§6) restent à faire.
