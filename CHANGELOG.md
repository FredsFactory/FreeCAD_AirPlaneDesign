# Changelog

## 0.5.0 — 2026-12-19

### ⚠ Breaking / à noter
- **Requires FreeCAD 26 or newer** (tested on 26.3, macOS arm64). / **FreeCAD 26 minimum.**
- The Python package `App` is now **`airplanedesign`**. Documents saved by earlier versions still open (a deprecated `App` alias and the bare module names keep working); re-save them to write the new module paths. Do not `import App.…` in new code. / Le paquet `App` devient `airplanedesign` ; les anciens documents s'ouvrent encore, réenregistrez-les.
- Changing a wing panel's geometry (hull curves, axis, offsets, number of items, twist…) now **rebuilds its ribs**; manual edits made on generated ribs are not kept. / Modifier la géométrie d'un panneau recrée ses nervures.

### Fixed / Corrigé
- The toolbar button "Create/Add a wing panel" did nothing useful with a single Wing selected (it tried to build a panel without ribs or hull curves and failed). It now adds a default panel (root rib, tip rib, lofted panel) to the selected Wing; with 4 objects selected (Wing, root rib, path, envelope) it works as before. Wing wizard / default panel no longer leave the tip rib "touched after recompute". / Le bouton « panneau d'aile » ajoute un panneau par défaut à l'aile sélectionnée.
- Wing panel ribs are now placed at the same *fraction* of the path and of the leading edge. Before, one absolute distance was applied to both curves, so when their lengths differ (dihedral, sweep) ribs missed the leading/trailing edges by up to 7 mm, the tip rib could stop short of the end of the path (13 mm of dihedral lost on one panel) and the last ribs of a short path were stacked on top of each other. Ribs already stored in a document keep their old position until the panel is rebuilt. / Les nervures sont placées à la même fraction du chemin et du bord d'attaque.
- NACA 5-digit airfoils: wrong sign of the aft camber slope and discontinuous camber line (formula switched at `p` instead of `m`).
- Invalid NACA numbers and point counts raise a clear error instead of `ZeroDivisionError`.
- `.dat` airfoil parser: negative values (`-0.0001`), exponents (`5.0e-5`), comma separators, non-UTF-8 headers; clear error when fewer than 3 points.
- Documents: proxies restored on load (`self.obj` removed), missing properties added to old documents, airfoil paths saved on another machine re-pointed, no rebuild while a document is loading, legacy `WingPanel` objects keep their stored shape.
- Example documents: most objects previously loaded without a working proxy; all six now open and recompute with no invalid object.
- Wing panel command refuses a wrong selection instead of creating a broken object; `deleteAllRib`, `sumbbox`, `WingEdges`, the error handlers of Panel/Plane (`PathLog`), the orphan "SW wing panel" command and editing a Nacelle no longer crash.
- XFoil: a clear message when the bundled library cannot load (it is x86_64 only, so XFoil analysis is unavailable on Apple Silicon); no more leaked temporary files.
- Much quieter console when opening documents.

### Changed / Modifié
- Startup is robust: debugpy, hot-reload and the "Development" toolbar only load with `AIRPLANEDESIGN_DEV=1`; each command module is imported separately so one failure no longer hides the others; CurvedShapes, XFoil and Plot are optional at import.
- Resource paths are computed from the package location (no more `Mod/AirPlaneDesign/...` strings).
- Code layout: each module split into object / task panel / view provider / command, with compatibility facades; pure maths in `airplanedesign/core` (no FreeCAD import).
- `package.xml` declares `CurvedShapes` and `numpy`.

### Added / Ajouté
- Creating a wing now also creates its skeleton: a root rib (NACA 2412, chord 200), a path sketch (`WingPath`, 500 mm along Y) and an envelope sketch (`WingEnvelope`: leading and trailing edge), linked to the wing (new `RootRib` property, `WingEdges`) and shown under it in the tree. The four objects (Wing, root rib, path, envelope) are preselected in the order the panel command expects, so the wing panel button works right away; with just the Wing selected it uses its skeleton. Edit the two sketches to shape the wing (several connected segments = several panels). / Création d'une aile : nervure racine, chemin et enveloppe prépositionnés et présélectionnés.
- `tests/` (pytest, 31 tests, run without FreeCAD) and a GitHub Actions workflow; `tests/freecad/verify_all.py` to run inside FreeCAD (examples, reference document, rib baseline, save/reload).
- `docs/IMPROVEMENT_PLAN.md` and `docs/PHASE7_PLAN.md` (English/Français).
