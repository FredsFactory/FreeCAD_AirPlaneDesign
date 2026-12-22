# Spike 8.0.0 — the local frame of a lifting surface as an `App::Part`

*Date 2026-12-22 · branch `v0.8.0/8.0.0-spike` · script `tests/freecad/spike_wing_in_part.py` (25 checks). English first, version française plus bas.*

## Decision: **GO** — one `App::Part` per lifting surface, with five conditions

**Question.** The engine builds a half-wing along +Y with absolute placements, and `Wing` does not use its own placement. Can a surface live in an `App::Part` that is moved and rotated, without touching the engine?

**What was measured** (`freecadcmd`, then the real GUI):

| Question | Answer |
|---|---|
| Wing, panels, ribs, sketches, spar, comb (bodies) and cavity put in one `Part` | accepted; every volume unchanged; nothing invalid |
| `Part` moved and rotated (including 90° about X: the span points up, as for a fin) | volumes unchanged; the **local** rib placements unchanged (the engine keeps working in its own frame); `rib.getGlobalPlacement()` = frame × local, gap 0 mm |
| Forced recompute (`touch`) of every object of the moved wing | same volumes, nothing invalid |
| A `Plane` outside the `Part` linking the wing inside it; `Plane.Group = [Part]` | accepted by FreeCAD, no scope error |
| Save / reload; undo of a move of the `Part` | placement kept; local geometry kept; undo restores |
| A real example (`HawkerTempest`, 2 wings, 34 ribs) | each wing wrapped alone: no volume changes, no invalid object, global placement follows; **the two wings share no object** |
| Real GUI: double click on a rib of a wrapped, moved wing; thickness 2.5 mm on that rib; one Undo | the editor opens on the right rib, only that rib changes, one Undo restores everything, nothing invalid |

**Why it works.** The engine reads and writes `Placement` and sketches in the frame of the wing; an `App::Part` applies its placement above that, so the engine never sees it.

## The five conditions for 8.0.1b / 8.0.1c

1. **Membership is a closure over the links, not "everything in the document".** Follow `OutList` and `InList` from the `Wing`, **but never through a `Plane`** (it links every wing: following it joins all the wings into one). The spar, comb and cavity bodies are only reached through their links to the ribs.
2. **The cavity outputs have no link.** `CavityVoid`, `HollowShell` (`Shell`) and `OuterSkin` (`Skin`) are plain frozen `Part::Feature` shapes with no `Proxy` and no link at all; only their label ends with `(WingPanel0)`. They are found by that convention today; in a moved frame they would stay behind. **8.0.1b gives them a link** (a property to their panel, set by the wizard and by the migration), and the closure uses it.
3. **Creation commands must add what they create to the `Part`.** A comb created after the wrapping lands outside it (`WingComb001`, `WingCombBody001`). Every command (insert, append, planform, convert, structure, cavity, wizard) needs a helper "the container of this wing" and must put its new objects there. This is the work of 8.0.1c, one test per command.
4. **A `Part` has its own origin** (an `App::Origin` with its axes and planes): they are not wing members and must not be moved.
5. **A wing without a `Part` is a wing in the global frame** (identity). The migration only wraps; old documents never change geometry.

## Not covered (kept for the following steps)

The 3D look of a wrapped wing was not inspected (the screenshot of the instance was not usable); appending a panel and the wizard inside a moved `Part`; the mirror (8.0.2); a `Plane` that moves its wings.

---

## Version française

**Décision : GO** — un `App::Part` par surface portante, avec cinq conditions.

**Question.** Le moteur construit une demi-aile le long de +Y avec des placements absolus, et `Wing` n'utilise pas son propre placement. Une surface peut-elle vivre dans un `App::Part` déplacé et tourné, sans toucher au moteur ?

**Mesuré** (`freecadcmd`, puis interface réelle) : aile, panneaux, nervures, croquis, longeron, peigne et cavité mis dans un `Part` : acceptés, volumes inchangés, rien d'invalide. `Part` déplacé et tourné (dont 90° autour de X : l'envergure monte, comme pour une dérive) : volumes inchangés, placements **locaux** des nervures inchangés, placement global = repère × local (écart 0 mm). Recalcul forcé de tous les objets : identique. Un `Plane` extérieur qui lie l'aile placée dans le `Part` : accepté, sans erreur de portée. Enregistrer / recharger et Annuler le déplacement : corrects. Exemple réel `HawkerTempest` (2 ailes, 34 nervures) : chaque aile enveloppée seule, volumes identiques, **les deux ailes ne partagent aucun objet**. Interface réelle : double-clic sur une nervure d'une aile déplacée, 2,5 mm sur cette nervure seule, un seul Annuler restaure tout.

**Pourquoi ça marche.** Le moteur lit et écrit `Placement` et croquis dans le repère de l'aile ; un `App::Part` applique son placement au-dessus, le moteur ne le voit jamais.

**Les cinq conditions pour 8.0.1b / 8.0.1c**

1. **L'appartenance est une fermeture par les liens**, pas « tout le document » : suivre `OutList` et `InList` depuis `Wing`, **mais jamais à travers un `Plane`** (il lie toutes les ailes : le suivre les réunit).
2. **Les sorties de cavité n'ont aucun lien.** `CavityVoid`, `HollowShell`, `OuterSkin` sont des formes figées sans `Proxy` ni lien ; seule leur étiquette finit par `(WingPanel0)`. Dans un repère déplacé elles resteraient en arrière. **La 8.0.1b leur donne un lien** vers leur panneau (posé par l'assistant et par la migration).
3. **Les commandes de création doivent ajouter ce qu'elles créent au `Part`.** Un peigne créé après l'enveloppement atterrit dehors. Il faut un utilitaire « le conteneur de cette aile » et un test par commande (8.0.1c).
4. **Un `Part` a sa propre origine** (une `App::Origin` avec ses axes et plans) : ce ne sont pas des membres de l'aile, il ne faut pas les déplacer.
5. **Une aile sans `Part` est une aile dans le repère global** (identité) : la migration enveloppe seulement, aucune géométrie ne change.

**Non couvert** : l'aspect 3D d'une aile enveloppée (la capture de l'instance était inexploitable) ; l'ajout d'un panneau et l'assistant dans un `Part` déplacé ; le miroir (8.0.2) ; un `Plane` qui déplace ses ailes.
