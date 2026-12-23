# Decision 8.0.5 — the data of a `Plane`

*Date 2026-12-23 · branch `v0.8.0/8.0.5-plane-data` · test `tests/freecad/headless_plane_data.py`. English first, version française plus bas.*

## Decision: **keep the type, keep the properties, name them for what they are**; no migration command now

| Item | Decision | Why |
|---|---|---|
| Type of `Plane` (`App::DocumentObjectGroupPython` with the `Plane` proxy) | **unchanged** | It is a plain group with no placement and no shape: exactly what the container of an aircraft has to be. Changing the type of an object is impossible in `onDocumentRestored`, so it would need a migration command **and** buy nothing today. |
| `Wings` (link list) | **kept**, it is the list of the lifting surfaces | Every example has it; the wizard, `create_wing` and `buildTail` fill it. A wing in a frame (8.0.1b) stays linked: a link from a group to an object in an `App::Part` is accepted (spike 8.0.0). |
| `fuselageLength`, `fuselageHeight`, `fuselageWidth` | **kept as reference dimensions** of the fuselage, read by nothing | They are `0` in all 5 `Plane` objects of the 7 example documents; only the task panel of the plane edits them. Dropping them would delete the data of any document where the maintainer typed values; keeping them costs nothing. The fuselage of **0.8.7** is an object of its own that **starts from them** (a command, *Create the fuselage from the plane data*, belongs to 0.8.7: that is where a migration is needed). |
| `_3viewsFile` | **kept** for the three-view underlays of **0.8.3** | Empty in all examples. The three views already exist in some documents as `ImagePlane` objects in the `Group` of the plane (`HawkerTempest2*`): 0.8.3 decides how they and this file relate. |

**What 8.0.5 adds**: `automation.describe_plane(plane)` (read only: the wings with role, symmetry and frame, the fuselage reference dimensions, the
three-views file, the group), and the test that pins the behaviour: every `Plane` of the examples opens, recomputes, saves and reloads with its values.
`model_quantities(plane)` (0.8.7) will extend it.

**Measured** (7 example documents, 5 planes): fuselage dimensions `0 / 0 / 0` and `_3viewsFile` empty in every plane; `Wings` and `Group` hold the wings
(`Plane-example`: 3 wings, 2 `Part::Mirroring` and a box in the group).

---

## Version française

**Décision : garder le type, garder les propriétés, dire ce qu'elles sont** ; pas de commande de migration maintenant.

- **Type de `Plane`** (`App::DocumentObjectGroupPython`, proxy `Plane`) : **inchangé**. C'est un groupe sans placement ni forme, exactement ce que doit être le conteneur d'un avion. Changer le type d'un objet est impossible dans `onDocumentRestored` : cela demanderait une commande de migration **et** n'apporterait rien aujourd'hui.
- **`Wings`** : **gardée**, c'est la liste des surfaces portantes (remplie par l'assistant, `create_wing`, `buildTail`). Une aile dans un repère (8.0.1b) reste liée.
- **`fuselageLength`, `fuselageHeight`, `fuselageWidth`** : **gardées comme dimensions de référence** du fuselage, lues par rien. Elles valent `0` dans les 5 `Plane` des 7 exemples ; seul le panneau de tâche du plan les édite. Les supprimer effacerait les valeurs d'un document où le mainteneur en a saisi ; les garder ne coûte rien. Le fuselage de la **0.8.7** est un objet à part qui **part d'elles** (une commande « Créer le fuselage à partir des données du plan » appartient à la 0.8.7 : c'est là qu'une migration est nécessaire).
- **`_3viewsFile`** : **gardée** pour les plans trois vues de la **0.8.3**. Vide dans tous les exemples ; les trois vues existent déjà dans certains documents comme objets `ImagePlane` dans le groupe du plan (`HawkerTempest2*`) : la 0.8.3 décide de leur lien avec ce fichier.

**Ce que la 8.0.5 ajoute** : `automation.describe_plane(plane)` (lecture seule : les ailes avec rôle, symétrie et repère, les dimensions de référence du fuselage, le fichier trois vues, le groupe) et le test qui fige le comportement : chaque `Plane` des exemples s'ouvre, se recalcule, s'enregistre et se recharge avec ses valeurs.
