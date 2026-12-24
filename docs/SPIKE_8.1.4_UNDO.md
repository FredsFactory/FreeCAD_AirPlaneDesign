# Spike 8.1.4 — one undo step per edit of a wing panel

*Date 2026-12-23 · branch `v0.8.1/8.1.4-spike` · script `tests/freecad/spike_undo_grouping.py` (46 checks, run in `freecadcmd` and in the real interface). English first, version française plus bas.*

## Decision: **GO** — a transaction around each edit gives exactly one Undo step, with four rules

**Question.** The per-panel editor of 8.1.4 changes a panel by its properties (`IntermediateRibs`, `TipTwist`, `RibThickness`) or by the geometry (the segments of the path, leading-edge and trailing-edge sketches), and the recompute **deletes and recreates the ribs**. Can one edit be one Undo step, and does that one Undo give back *everything*?

**How it was measured.** Every state is a *fingerprint*: the names of all objects, per rib the chord, placement and thickness, per panel its rib list and parameters, every sketch point, and the shape of each panel and of the wing. Edit → Undo → compare with the state before; Redo → compare with the state after. After an Undo the objects are fetched again by name (Undo may recreate them). In the interface the Undo / Redo buttons are the `Std_Undo` / `Std_Redo` commands.

| Case (3-panel wing, panel 2 edited) | Undo entries | One Undo restores | One Redo restores |
|---|---|---|---|
| intermediate ribs 1 → 3 | 1 | yes | yes |
| tip twist −2 → −5 | 1 | yes | yes |
| rib thickness 0 → 2.5 | 1 | yes | yes |
| tip chord +20 (trailing-edge point) | 1 | yes | yes |
| span +50 (path + leading edge + trailing edge, three sketches) | 1 | yes | yes |
| dihedral +20 (path point) | 1 | yes | yes |
| three of these in one transaction | 1 | yes | yes |
| **live preview**: 8 changes, each with its recompute, in ONE transaction | 1 | yes | — |
| edit, recompute, **abortTransaction** (cancel the preview) | 0 | yes (state back) | — |
| an edit that **raises** after a first write, aborted | 0 | yes (first write too) | — |
| chain of 4 different edits: Undo ×4, Redo ×4 | 4 | each step | each step |
| a new edit after 2 Undo | — | the Redo stack is cleared (as everywhere in FreeCAD) | — |
| **insert a panel** inside a transaction | 1 | yes | yes |
| **delete a middle panel** inside a transaction, Undo / Redo ×3 (the sequence that crashed FreeCAD in 7.4.1) | 1 | yes, no crash | yes |

Same result in `freecadcmd` and in the real interface (46 checks each). Nothing is ever invalid. A recompute after one edit of a 3-panel wing takes **0.02 s** in `freecadcmd` and **0.07 – 0.09 s** in the interface (0.3 s on the very first run of the session), so a live preview that recomputes on every step is feasible on such a wing; a large wing is to be measured in 8.1.4.

**What is NOT free.**

* **Without a transaction there is nothing to undo.** The same edit made by a script, or by a command that opens no transaction, leaves **0 entries**.
* **The menu command *Insert a panel* is not undoable today**: run for real in the interface, `airPlaneDesignSplitPanel` adds a panel and **0 undo entries**. Looking for `openTransaction` in the modules that define commands: none in `panelSplit`, `panelRibs` (*Ribs per section*), `planform` (*Planform*, *Elliptic wing*), `wingConvert`, `wingRepair` (*Rebuild*), `wingCommand`, `wpanelCommand` (create wing, add a panel), `ribCommand`, `planeCommand`, `nacelleCommand` (to be confirmed one by one in 8.1.4: the one run for real is *Insert a panel*). The wizard, the frame, the cavity, the structure editor and the wing editor do open one.
* **Transactions do not nest.** `openTransaction` while one is open closes the first one: outer + inner gave **2 entries**, and one Undo took back only the inner edit. A function that opens its own transaction and is called from an editor that has already opened one would split the step in two.
* **A shape read back by Undo / Redo in the interface differs a little**: its bounding box moves by up to **0.03 mm** on a plain wing and **0.18 mm** seen later with modified profiles (the box of a surface comes from its poles), its **area is identical**. Harmless, but a test must compare the area strictly and the box loosely (0.5 mm), or it fails on a correct Undo.

## The four rules for 8.1.4

1. **One helper, `undoStep(doc, label)`** (a context manager): open the transaction, run the edit, **recompute**, commit; on any exception **abort** (the first writes are taken back, no entry is left). **Re-entrant**: a depth counter per document, so a call made inside an open step just runs inside it (no second `openTransaction`). Every write path of the dock goes through it, and so do the menu commands that write without one (*Insert a panel* first).
2. **Commit after the recompute**, inside the same step: the ribs are deleted and recreated by the recompute, and their creation and deletion belong to the step only if the recompute runs before `commitTransaction`.
3. **A live preview keeps ONE transaction open while the gesture lasts** (typing in a field, dragging a handle), recomputing at each step; **commit** on release / Enter, **abort** on Esc. Never leave a transaction open when the user stops interacting: it would swallow the next unrelated edit. The dock aborts an open preview when it loses focus, is hidden, or the document changes (a design rule, to be tested in 8.1.4, not measured here).
4. **Tests compare fingerprints, not eyeballs**, with the area strict and the bounding box loose (the script is the model).

## Not covered

* A **very large wing** (many panels, many ribs): the preview speed is to be measured on one.
* **Undo of the dock itself** (what it shows after an Undo): it redraws on the recompute and the transaction signals, to be checked in 8.1.4 with the dock open.
* The **view providers' icons and labels** during Undo (8.1.3 shows none yet).
* Commands other than *Insert a panel* that write without a transaction: listed by search, not run.

---

## Version française

**Décision : GO** — une transaction autour de chaque modification donne exactement un pas d'annulation, avec quatre règles.

**Question.** L'éditeur par tronçon de la 8.1.4 modifie un tronçon par ses propriétés (`IntermediateRibs`, `TipTwist`, `RibThickness`) ou par la géométrie (les segments des croquis chemin, bord d'attaque et bord de fuite), et le recalcul **supprime et recrée les nervures**. Une modification peut-elle être un seul pas d'annulation, qui rend *tout* ?

**Mesure.** Chaque état est une *empreinte* : noms de tous les objets, corde / placement / épaisseur de chaque nervure, liste de nervures et paramètres de chaque tronçon, chaque point des croquis, forme de chaque tronçon et de l'aile. Modifier → Annuler → comparer à l'état d'avant ; Rétablir → comparer à l'état d'après. Dans l'interface, les boutons sont les commandes `Std_Undo` / `Std_Redo`.

**Résultats** (aile à 3 tronçons, tronçon 2 modifié) : nervures intermédiaires, torsion, épaisseur, corde de bout, **envergure** (les trois croquis), dièdre, et trois de ces modifications ensemble : **1 entrée** d'annulation, un seul Annuler et un seul Rétablir rendent l'état. **Aperçu en direct** : 8 changements avec leur recalcul dans UNE transaction = 1 entrée. **Annulation de l'aperçu** (`abortTransaction`) : l'état revient, 0 entrée ; idem pour une modification qui **échoue** à mi-chemin (la première écriture est reprise). Chaîne de 4 modifications : Annuler ×4 puis Rétablir ×4 rendent chaque état ; une nouvelle modification après deux Annuler vide la pile de Rétablir. **Insérer** un tronçon et **supprimer** un tronçon du milieu dans une transaction : 1 entrée, et la suite Annuler / Rétablir ×3 qui faisait planter FreeCAD en 7.4.1 passe. Même résultat en `freecadcmd` et dans l'interface réelle (46 vérifications chacun), rien d'invalide. Un recalcul d'une aile à 3 tronçons prend **0,02 s** en console et **0,07 – 0,09 s** dans l'interface : un aperçu qui recalcule à chaque pas est jouable ; une grande aile reste à mesurer.

**Ce qui n'est pas gratuit.**

* **Sans transaction, rien à annuler** : 0 entrée.
* **La commande de menu *Insérer un tronçon* n'est pas annulable aujourd'hui** : lancée pour de bon dans l'interface, elle ajoute un tronçon et **0 entrée**. Par recherche de `openTransaction` dans les modules de commandes : aucune dans `panelSplit`, `panelRibs` (*Nervures par section*), `planform` (*Forme en plan*, *Aile elliptique*), `wingConvert`, `wingRepair` (*Reconstruire*), `wingCommand`, `wpanelCommand` (créer une aile, ajouter un tronçon), `ribCommand`, `planeCommand`, `nacelleCommand` (à confirmer une par une en 8.1.4 ; celle lancée pour de bon est *Insérer un tronçon*). L'assistant, le repère, la cavité, l'éditeur de structure et l'éditeur d'aile en ouvrent une.
* **Les transactions ne s'imbriquent pas** : ouvrir une transaction pendant qu'une autre est ouverte ferme la première (extérieure + intérieure = **2 entrées**, et un Annuler ne reprend que l'intérieure).
* **Une forme relue par Annuler / Rétablir dans l'interface diffère un peu** : sa boîte englobante bouge jusqu'à **0,03 mm** sur une aile simple et **0,18 mm** vus plus tard avec des profils modifiés, son **aire est identique**. Un test doit comparer l'aire strictement et la boîte largement (0,5 mm).

**Les quatre règles pour la 8.1.4.**
1. **Une seule aide `undoStep(doc, libellé)`** (gestionnaire de contexte) : ouvrir, modifier, **recalculer**, valider ; au moindre échec **annuler la transaction**. **Réentrante** (compteur de profondeur par document) : un appel fait dans un pas ouvert s'y exécute sans ouvrir de seconde transaction. Tous les chemins d'écriture du dock l'utilisent, ainsi que les commandes de menu qui écrivent sans transaction (*Insérer un tronçon* d'abord).
2. **Valider après le recalcul**, dans le même pas : la création et la suppression des nervures n'appartiennent au pas que si le recalcul a lieu avant `commitTransaction`.
3. **Un aperçu en direct garde UNE transaction ouverte pendant le geste** (saisie, glissement), en recalculant à chaque pas ; **valider** au relâchement / Entrée, **annuler** sur Échap. Ne jamais laisser une transaction ouverte quand l'utilisateur ne fait plus rien : elle avalerait la modification suivante. Le dock annule un aperçu ouvert quand il perd le focus, est masqué ou que le document change (règle de conception, à tester en 8.1.4, non mesurée ici).
4. **Les tests comparent des empreintes**, aire stricte et boîte large (le script en est le modèle).

**Non couvert** : une très grande aile (vitesse de l'aperçu) ; ce que montre le dock lui-même après un Annuler (à vérifier en 8.1.4 dock ouvert) ; les icônes et libellés de l'arbre pendant l'annulation ; les autres commandes sans transaction, listées par recherche et non lancées.
