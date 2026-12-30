# The wing as its own container (roadmap 9.0) — first analysis

*2026-12-29, isolated experiment on branch `v0.8.7/8.7.4b-fuselage-panel`, nothing changed in the workbench. **To be done again when step 9.0.1 starts**: the code will have moved. English first, version française plus bas.*

## Question

Each lifting surface lives in an `App::Part` that carries its position (decision [8.0.0](SPIKE_8.0.0_LOCAL_FRAME.md)). Can the `Wing` object carry it itself, and the `App::Part` go away?

## First answer: feasible, with work and a migration

Putting a placement on the `Wing` alone is not enough: it does not reach the ribs, sketches and structure, which are separate objects. The `Wing` must **become a container**: `wing.addExtension("App::GeoFeatureGroupExtensionPython")` (and `Gui::ViewProviderGeoFeatureGroupExtensionPython` on its view), on the existing object, without creating it again.

**Seen to work** (`freecadcmd`, then a dedicated FreeCAD with its interface): the extension is saved and restored; a moved and turned wing takes its content with it, volumes and local positions unchanged; add a spar, change and cut a panel, symmetry, DXF export, building tabs; converting a wing that is in an `App::Part` keeps the global position of the ribs, and the tree shows the content under `Wing`; undo brings the `App::Part` back.

**What must change**

1. The links of the wing to its own content become child links (`App::PropertyLinkChild`, `App::PropertyLinkListChild`): `WingPanels`, `WingEdges`, `StructureElements`, `RootRib`, the sketches.
2. `wingFrame.frameOf`, `adopt` and `syncFrame` accept a wing as the container and never put the wing in itself (as they are, they do, and FreeCAD reports cyclic dependencies).
3. The `Surface` link of the building tabs becomes `App::PropertyLinkHidden`: it made the last cycle.
4. Every place that expects an `App::Part`: about twenty source files and at most fifteen test files.
5. A migration of existing documents.

**Reservations**

- Just after the conversion **the 3D view is empty** until the document is reopened.
- After an undo the wing keeps the (empty) extension.
- Cutting a panel printed "links are out of scope" warnings on a rib and a panel.
- **Not tried:** 3D handles, Wing panel, fuselage seats, aircraft wizard, model scaling, cavity, real old documents. The display was checked by the size of the scene, not by eye.

**Gain:** one level less in the tree. **Cost:** a migration of every existing document.

## To do again in 9.0.1

Repeat the experiment on the code of the day; try what was not tried; open a set of real documents of earlier versions; find how to have the view right without reopening; decide **go / no-go**.

---

## Version française

*Premier essai isolé du 29/12/2026, rien n'a été changé dans l'atelier. **Analyse à refaire au début de l'étape 9.0.1.***

**Question.** Chaque surface portante vit dans un `App::Part` qui porte sa position (décision 8.0.0). L'objet `Wing` peut-il la porter lui-même ?

**Première réponse : faisable, avec du travail et une migration.** Un placement sur la seule aile ne se propage pas aux nervures, croquis et structure. L'aile doit **devenir un conteneur** par ajout d'une extension sur l'objet existant, sans le recréer.

**Constaté :** enregistrement et réouverture ; contenu qui suit l'aile déplacée, volumes et positions locales inchangés ; longeron, modification et découpe de tronçon, symétrie, DXF, talons ; conversion d'une aile déjà dans un `App::Part` sans changement des positions ; annulation qui ramène l'`App::Part`.

**À changer :** les liens de l'aile vers son contenu en liens enfants ; `frameOf`, `adopt`, `syncFrame` (l'aile s'ajoute aujourd'hui à elle-même, d'où des cycles) ; le lien `Surface` des talons en lien caché ; les endroits qui attendent un `App::Part` (une vingtaine de fichiers, quinze tests au plus) ; une migration des documents.

**Réserves :** vue 3D vide après la conversion jusqu'à la réouverture ; extension vide qui reste après annulation ; avertissements « hors périmètre » à la découpe d'un tronçon ; **non essayés :** poignées, panneau Aile, logements du fuselage, assistant, mise à l'échelle, cavité, vrais anciens documents.

**Gain :** un niveau de moins dans l'arbre. **Coût :** une migration de tous les documents.
