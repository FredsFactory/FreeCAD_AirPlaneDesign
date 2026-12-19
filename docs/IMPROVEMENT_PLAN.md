# AirPlaneDesign — Improvement Plan / Plan d'amélioration

Status / Statut: **in progress / en cours** — updated as phases complete / mis à jour à chaque phase.
Sources: static reviews by ECC agents `python-reviewer` and `architect` (nothing was run inside FreeCAD; findings are not all individually verified / revues statiques, rien n'a été exécuté dans FreeCAD).

---

# English

## 1. Context
FreeCAD workbench for parametric airplane design: Plane, Wing, WingPanel, Rib (NACA or `.dat` airfoils), Nacelle, XFoil analysis, CurvedShapes for solids. ~4,000 lines of business code (`App/modules`, `App/xfoil`).

## 2. Key findings

### 2.1 Startup is fragile
- `Initialize()` (InitGui.py) imports 7 modules with no `try/except`: one failure (CurvedShapes, `FreeCAD.Plot`, xfoil binary) stops registration of all following commands.
- `App/xfoil/xfoil.py:30` loads `libxfoil.*` at import time; only a macOS `.dylib` ships, so Linux/Windows cannot load the workbench (`airPlaneRib` imports xfoil at module level, and nearly everything imports `airPlaneRib`).
- `airPlaneRib.py:48-53` imports a test fixture (`App.xfoil.test_airfoils`) and `FreeCAD.Plot` in production.
- `package.xml`: `freecadmin 0.18.0`; CurvedShapes and numpy not declared.

### 2.2 Repository hygiene and security
- `InitGui.py:87` runs `debugpy.listen(5678)` on every FreeCAD start; dev reload tooling and a "Development" toolbar are loaded in production.
- `App/.env.local` (contains a `PROXY_URL`) is untracked but **not** in `.gitignore`.
- ~20 stale, diverged duplicates at the repo root (`airPlaneWPanel.py`, `airPlaneRib.py`, `reload_*.py`, `test_*.py`, 11 `.md` guides duplicated in `scripts/docs`), some with hardcoded `/Users/...` paths.
- **Keep** root `libAeroShapes.py`: `airPlaneNacelle.py:29` imports it.
- `README.md:43` contains a leftover merge marker.

### 2.3 Functional bugs (ranked)
1. NACA 5-digit rear camber slope has the wrong sign — `airPlaneAirFoilNaca.py:297`.
2. NACA number not validated; `n<=0` gives ZeroDivisionError — `airPlaneAirFoilNaca.py:225-231,60,161`.
3. `.dat` parser: regex rejects `-0.0001` and `e-5` exponents; file never closed (`afile.close` without `()`); <3 points crashes — `airPlaneAirFoil.py:52-78`.
4. Proxies store `self.obj` (breaks reload of saved documents); no `onDocumentRestored`; `onChanged` calls `execute` during restore — `airPlaneWPanel.py:85,456-494`, also SWPanel, Wing, Plane, Nacelle.
5. `deleteAllRib` uses `.Label` instead of `.Name`; `obj.Ribs` never cleared — `airPlaneWPanel.py:610`.
6. `sumbbox` unbound without hull curves; `WingEdges.append` does not persist; `WingPanel(obj, None, …)` crash — `airPlaneWPanel.py:909,1021,1172`.
7. Editing Chord/Placement does not propagate to existing ribs (`updateRib` dead) — `airPlaneWPanel.py:895`.
8. `PathLog` never imported, so the error handler itself raises `NameError` — `airPlanePanel.py:186`, `airPlanePlane.py:101`.
9. Dead/duplicated code: `xfoilSimulation` defined twice, `createLeadingEdge`, `scaleByBoundbox`, unused rotation params, `makeRibs` ≈260 lines/7 levels deep.

### 2.4 Architecture
- Objects, ViewProviders, TaskPanels and Commands live in the same files → no headless recompute, no unit tests, no CI.
- Top-level package `App` clashes with the `import FreeCAD as App` alias, **and its module paths are pickled inside `.FCStd` files**: any move/rename requires re-export shims.
- `.ui` files loaded through `getUserAppDataDir() + "Mod/AirPlaneDesign/..."` (breaks if the folder is renamed). Only `airPlaneNacelle.py` uses a correct relative path.
- Orphan command `airPlaneDesignSWingPanel`; four classes named `CommandWPanel`.

## 3. Phases

| # | Phase | Content | Risk |
|---|-------|---------|------|
| 0 | Safety net | Record golden baseline of the example documents (volumes, bounding boxes); grep `.FCStd` `Document.xml` for Proxy module names | Low |
| 1 | Hygiene | Complete `.gitignore`; remove root duplicates (**keep `libAeroShapes.py`**); fix README | Low |
| 2 | Robust startup | Gate debugpy/dev tools behind `AIRPLANEDESIGN_DEV=1`; per-command `try/except` in `Initialize()`; lazy xfoil/Plot/CurvedShapes; `__file__`-relative `.ui` paths; update `package.xml` | Medium |
| 3 | Critical bugs | NACA sign + validation; new `.dat` parser; `sumbbox`, `PathLog`, `deleteAllRib`, `WingEdges` | Low (with tests) |
| 4 | Persistence | Remove `self.obj` from Proxies; guarded `addProperty`; `onDocumentRestored`; skip `onChanged` while `Document.Restoring` | **High** |
| 5 | Tests | Extract pure math to `core/` (no FreeCAD import); pytest + GitHub Actions; reference values for NACA 2412 / 23012 | Low |
| 6 | Split | Separate object / viewprovider / taskpanel / command; split `makeRibs`, `Activated`; delete dead code | Medium |
| 7 | Rename `App` | Only after 0–6, keep re-export shims for ≥1 release | **High** |
| 8 | Portability | Per-platform xfoil binaries or `xfoil` subprocess fallback; verify PySide6 on FreeCAD 1.x | Medium |

Target layout (phase 5–7): `core/` (pure Python), `analysis/xfoil/`, `objects/`, `viewproviders/`, `taskpanels/`, `commands/`, `compat/` (shims), `dev/`, `tests/`, `docs/`.

## 4. Open questions
- Does `FreeCAD.Plot` still exist in FreeCAD v26?
- Nacelle internals and the end of `airPlaneSWPanel.py` were not reviewed.
- Was the `PROXY_URL` ever shared or committed elsewhere? Rotate if so.

---

# Français

## 1. Contexte
Workbench FreeCAD de conception paramétrique d'avion : Plane, Wing, WingPanel, Rib (profils NACA ou `.dat`), Nacelle, analyse XFoil, CurvedShapes pour les solides. ~4 000 lignes de code métier (`App/modules`, `App/xfoil`).

## 2. Constats principaux

### 2.1 Démarrage fragile
- `Initialize()` (InitGui.py) importe 7 modules sans `try/except` : un échec (CurvedShapes, `FreeCAD.Plot`, binaire xfoil) coupe l'enregistrement de toutes les commandes suivantes.
- `App/xfoil/xfoil.py:30` charge `libxfoil.*` à l'import ; seule une `.dylib` macOS est livrée, donc Linux/Windows ne peuvent pas charger le workbench (`airPlaneRib` importe xfoil au niveau module, et presque tout importe `airPlaneRib`).
- `airPlaneRib.py:48-53` importe une fixture de test (`App.xfoil.test_airfoils`) et `FreeCAD.Plot` en production.
- `package.xml` : `freecadmin 0.18.0` ; CurvedShapes et numpy non déclarés.

### 2.2 Hygiène du dépôt et sécurité
- `InitGui.py:87` lance `debugpy.listen(5678)` à chaque démarrage de FreeCAD ; les outils de rechargement et une barre « Development » sont chargés en production.
- `App/.env.local` (contient un `PROXY_URL`) n'est pas suivi mais **absent** du `.gitignore`.
- ~20 doublons divergents à la racine (`airPlaneWPanel.py`, `airPlaneRib.py`, `reload_*.py`, `test_*.py`, 11 guides `.md` déjà dans `scripts/docs`), certains avec des chemins `/Users/...` en dur.
- **Conserver** `libAeroShapes.py` à la racine : `airPlaneNacelle.py:29` l'importe.
- `README.md:43` contient un marqueur de merge oublié.

### 2.3 Bugs fonctionnels (par priorité)
1. Pente de cambrure arrière NACA 5 chiffres : mauvais signe — `airPlaneAirFoilNaca.py:297`.
2. Numéro NACA non validé ; `n<=0` donne une division par zéro — `airPlaneAirFoilNaca.py:225-231,60,161`.
3. Parseur `.dat` : la regex rejette `-0.0001` et les exposants `e-5` ; fichier jamais fermé (`afile.close` sans `()`) ; <3 points plante — `airPlaneAirFoil.py:52-78`.
4. Les Proxy stockent `self.obj` (casse le rechargement des documents) ; pas d'`onDocumentRestored` ; `onChanged` appelle `execute` pendant la restauration — `airPlaneWPanel.py:85,456-494`, idem SWPanel, Wing, Plane, Nacelle.
5. `deleteAllRib` utilise `.Label` au lieu de `.Name` ; `obj.Ribs` jamais vidé — `airPlaneWPanel.py:610`.
6. `sumbbox` non initialisé sans courbes de coque ; `WingEdges.append` ne persiste pas ; plantage de `WingPanel(obj, None, …)` — `airPlaneWPanel.py:909,1021,1172`.
7. Modifier corde/placement ne se propage pas aux nervures existantes (`updateRib` mort) — `airPlaneWPanel.py:895`.
8. `PathLog` jamais importé : le gestionnaire d'erreur lève lui-même une `NameError` — `airPlanePanel.py:186`, `airPlanePlane.py:101`.
9. Code mort/dupliqué : `xfoilSimulation` défini deux fois, `createLeadingEdge`, `scaleByBoundbox`, paramètres de rotation inutiles, `makeRibs` ≈260 lignes sur 7 niveaux.

### 2.4 Architecture
- Objets, ViewProviders, panneaux et commandes dans les mêmes fichiers → pas de recalcul headless, pas de tests unitaires, pas de CI.
- Le package `App` entre en conflit avec l'alias `import FreeCAD as App`, **et ses chemins de module sont sérialisés dans les `.FCStd`** : tout déplacement/renommage exige des shims de ré-export.
- Les `.ui` sont chargés via `getUserAppDataDir() + "Mod/AirPlaneDesign/..."` (casse si le dossier est renommé). Seul `airPlaneNacelle.py` utilise un chemin relatif correct.
- Commande orpheline `airPlaneDesignSWingPanel` ; quatre classes nommées `CommandWPanel`.

## 3. Phases

| # | Phase | Contenu | Risque |
|---|-------|---------|--------|
| 0 | Filet de sécurité | Enregistrer une baseline des documents d'exemple (volumes, boîtes englobantes) ; chercher dans les `Document.xml` des `.FCStd` les noms de modules des Proxy | Faible |
| 1 | Hygiène | Compléter `.gitignore` ; supprimer les doublons racine (**garder `libAeroShapes.py`**) ; corriger le README | Faible |
| 2 | Démarrage robuste | debugpy/outils dev derrière `AIRPLANEDESIGN_DEV=1` ; `try/except` par commande dans `Initialize()` ; xfoil/Plot/CurvedShapes paresseux ; chemins `.ui` relatifs à `__file__` ; `package.xml` | Moyen |
| 3 | Bugs critiques | Signe NACA + validation ; nouveau parseur `.dat` ; `sumbbox`, `PathLog`, `deleteAllRib`, `WingEdges` | Faible (avec tests) |
| 4 | Persistance | Retirer `self.obj` des Proxy ; `addProperty` gardé ; `onDocumentRestored` ; ignorer `onChanged` pendant `Document.Restoring` | **Élevé** |
| 5 | Tests | Extraire le calcul pur dans `core/` (sans import FreeCAD) ; pytest + GitHub Actions ; valeurs de référence NACA 2412 / 23012 | Faible |
| 6 | Découpage | Séparer objet / vue / panneau / commande ; découper `makeRibs`, `Activated` ; supprimer le code mort | Moyen |
| 7 | Renommer `App` | Seulement après 0–6, shims de ré-export pendant ≥1 version | **Élevé** |
| 8 | Portabilité | Binaires xfoil par plateforme ou repli sous-processus ; vérifier PySide6 sur FreeCAD 1.x | Moyen |

Arborescence cible (phases 5–7) : `core/` (Python pur), `analysis/xfoil/`, `objects/`, `viewproviders/`, `taskpanels/`, `commands/`, `compat/` (shims), `dev/`, `tests/`, `docs/`.

## 4. Questions ouvertes
- `FreeCAD.Plot` existe-t-il encore dans FreeCAD v26 ?
- Les internes de la Nacelle et la fin de `airPlaneSWPanel.py` n'ont pas été relus.
- Le `PROXY_URL` a-t-il déjà été partagé ou commité ailleurs ? À renouveler le cas échéant.

---

# Execution log / Journal d'exécution

| Date | Phase | Status / Statut | Notes |
|------|-------|-----------------|-------|
| 2026-12-18 | Plan | written / rédigé | this document / ce document |
| 2026-12-18 | 0 | partial / partielle | Example `.FCStd` files reference **bare** module names (`airPlaneRib`, `airPlaneWPanel`, `airPlanePanel`, `airPlaneWing`, `airPlanePlane`), not `App.modules.*`. Root `airPlaneRib.py`, `airPlaneWPanel.py`, `airPlanePanel.py` must NOT be deleted before compatibility shims exist (phase 6/7). Golden volume/bbox baseline still to do (needs FreeCAD). / Les exemples `.FCStd` référencent des noms de modules **nus** : ne pas supprimer ces 3 fichiers racine avant les shims. Baseline volumes/bbox restant à faire (nécessite FreeCAD). |
| 2026-12-18 | 2 | done in code, untested in FreeCAD / fait, non testé dans FreeCAD | Second part: XFoil and Plot imported lazily in `xfoilSimulation()` (duplicate definition removed, test fixture import dropped); `xfoil.py` locates `libxfoil.*` lazily and raises a clear `RuntimeError` instead of an `IndexError` at import; CurvedShapes is optional at import (`CurvedShapes = None`, guard in `execute` and in the command's `Activated`, popup moved out of import time); new `App/paths.py` (computed from `__file__`, no FreeCAD import) replaces every `getUserAppDataDir() + "Mod/AirPlaneDesign/..."` and the 3 hardcoded `/Users/fredericnivoix/...` rib paths; `package.xml` now declares `CurvedShapes` and `numpy`. Not changed on purpose: `freecadmin` stays 0.18.0 (raising it drops older FreeCAD users — maintainer decision). / Seconde partie : imports paresseux XFoil/Plot, `libxfoil` cherchée à la demande, CurvedShapes optionnel à l'import, `App/paths.py` à la place des chemins `getUserAppDataDir()` et des 3 chemins `/Users/...`, dépendances déclarées dans `package.xml`. `freecadmin` laissé à 0.18.0 volontairement. |
| 2026-12-18 | 2 (part 1) | done / fait | Done in `InitGui.py`: debugpy, hot-reload and the "Development" toolbar/menu only load when `AIRPLANEDESIGN_DEV=1` (set in the VS Code task "Launch FreeCAD with Debug"); each of the 7 command modules is imported in its own `try/except` and a failure is logged with `Console.PrintError` while the other commands still load. Syntax checked only — **not yet tested inside FreeCAD**. Remaining: lazy xfoil/Plot/CurvedShapes, `__file__`-relative `.ui` paths, `package.xml`. / Fait dans `InitGui.py` : debugpy, rechargement et barre « Development » seulement avec `AIRPLANEDESIGN_DEV=1` ; chaque module de commande est importé dans son propre `try/except`. Syntaxe vérifiée seulement — **pas encore testé dans FreeCAD**. Reste : imports paresseux, chemins `.ui`, `package.xml`. |
| 2026-12-18 | 1 | partial / partielle | Done: `.gitignore` completed (`.env*`, `App/.env.local`, `.venv`, `*.pyc`, `.DS_Store`); README merge marker removed + link to this plan. **Correction:** root dev/test scripts (`task_runner.py`, `reload_*.py`, `test_*.py`, `demo_*.py`, …) are called by `.vscode/tasks.json` and `task_runner.py` — they cannot be deleted without migrating the VS Code tasks first. Not done: root duplicates removal. / Fait : `.gitignore`, marqueur de merge. **Correction :** les scripts racine sont utilisés par `.vscode/tasks.json` : migrer les tâches avant suppression. Non fait : suppression des doublons racine. |
| 2026-12-18 | 2 (verify) | verified in FreeCAD 26.3 via MCP / vérifié via MCP | Workbench activates with an empty console; the 8 commands are registered; wizard object path (2 `WingRib` + `WingSPanel`, profile `e205.dat`) recomputes: panel volume 624 503.9 mm³, bbox X 0–200, Y 0–500. Observation: `RibTip_0` stays `Touched` after recompute (to investigate in phase 4). Note: the profile argument of `WingRib` must be a `.dat` path, not a name like `naca2412`. / Le workbench s'active sans erreur, 8 commandes enregistrées, le chemin objets du wizard se recalcule. `RibTip_0` reste `Touched` (à investiguer en phase 4). |
| 2026-12-18 | 3 | mostly done, verified in FreeCAD / quasi terminée, vérifiée | `airPlaneAirFoilNaca.py`: NACA 5-digit camber slope sign fixed and branch split moved from `p` to `m` (both branches now meet at `m`); `generateNacaCoords` validates the number (4–5 digits) and `n>=1` (`ValueError`). Check NACA 23012: max camber 1.84 % at x=0.146, thickness 12.0 %, camber → 0 at the trailing edge. `airPlaneAirFoil.py`: new `.dat` regex (accepts `-0.0001`, `5.0e-5`, integers), file read in a `with`, `ValueError` if <3 points. `PathLog` → `FreeCAD.Console.PrintError` (Panel, Plane). `deleteAllRib` uses `.Name`, clears `Ribs`, no stray `removeObject("myObjectName")`. `sumbbox` initialised (copy of first bbox, `print` removed). `WingEdges` is now reassigned (persists). Not done: `WingPanel(obj, None, …)` crash; `updateRib` propagation (item 7). / Corrections NACA, parseur `.dat`, `PathLog`, `deleteAllRib`, `sumbbox`, `WingEdges`. Reste : plantage `WingPanel(obj, None, …)` et propagation `updateRib` (point 7). |
| 2026-12-18 | 5 (part 1) | done / fait | `tests/` (pytest, 19 tests, run **outside** FreeCAD thanks to fakes in `tests/conftest.py`): NACA 2412 / 23012 reference values (max camber, position, thickness), continuity of the camber line at `m`, aft slope sign (the test fails if the old sign is restored — checked), number/`n` validation, `.dat` parser (negatives, exponents, commas, headers, non-UTF-8, <3 points). `.github/workflows/tests.yml` runs them on push/PR. Run locally: `pip install pytest && python -m pytest tests`. Not done yet: extracting pure math into `core/`, tests for rib/panel geometry. / Tests pytest (19) exécutables hors FreeCAD, CI GitHub Actions. Reste : extraction vers `core/`, tests géométrie nervure/panneau. |
| 2026-12-18 | 0 + 4 (part 1) | done, verified in FreeCAD 26.3 / fait, vérifié | **Baseline** saved in `docs/baseline/examples_baseline.json` (volumes + bboxes of the 6 `examples/*.FCStd`, stored vs recomputed). **Key finding:** examples store bare module names (`airPlanePlane`, `airPlaneRib`, `airPlaneWing`, `airPlaneWPanel`, `airPlanePanel`); only `airPlaneWPanel` resolved (to a stale root duplicate), `airPlanePlane`/`airPlaneWing` did not exist and `airPlaneRib` failed on a bare import — so most example objects silently loaded **without** a working Proxy. Fix: the 5 root files are now thin **compatibility shims** re-exporting `App.modules.*` (do not delete). Also: `WingPanel` no longer uses `self.obj` (uses the `fp` argument); `WingRib.onDocumentRestored` re-attaches the proxy and adds properties missing from old documents (`NacaNbrPoint`, `finite_TE`, `useSpline`, `splitSpline`, `Thickness`, `wingkey`, `Coordinates`) and repoints airfoil `.dat` paths saved on another machine (`App.paths.resolve_profile_path`, tested); legacy `WingPanel` objects (old `RootRib/TipRib` schema, in `Plane-example`) keep their stored shape with a console warning instead of a traceback (migrating that schema to `WingSPanel` is a decision for the maintainer). Result: all 6 examples open with all proxies restored and recompute with **0 invalid objects** (was 4–6 invalid in 4 of them). Side effect to know: rib solids in `Ribs-example` change by 0.015–0.55 % because the fixed `.dat` parser now keeps points the old regex dropped. Not done: `onDocumentRestored` for Wing/Plane/SWPanel/Nacelle, `self.obj` in the ViewProviders, guard `onChanged` during `Document.Restoring`, save→reload round-trip test. / Baseline enregistrée ; les exemples référençaient des modules nus dont la plupart n'existaient pas → Proxy non fonctionnel. Les 5 fichiers racine sont désormais des shims. 6 exemples : 0 objet invalide. Reste : `onDocumentRestored` pour Wing/Plane/SWPanel/Nacelle, ViewProviders, garde `Document.Restoring`, test aller-retour enregistrement/rechargement. |
| 2026-12-18 | 4 (part 2) | done, verified in FreeCAD 26.3 / fait, vérifié | `self.obj` removed from the `Wing` and `WingSPanel` proxies; dead, already-broken `addOperation` (Panel) and `addWing` (Plane) deleted (no callers, relied on an unset `self.obj`). `onChanged` of `WingPanel` and `WingRib` now returns immediately while `Document.Restoring` (before, loading a document could delete and rebuild all ribs, or wipe `Coordinates`). **Round-trip test** (open → recompute → saveAs → reopen → recompute) on the 6 examples plus a freshly built rib/panel document: volumes identical after save/load and after recompute, 0 invalid objects, all proxies present. Remaining for phase 4: ViewProvider `self.obj = vobj` (harmless, FreeCAD pattern — left), `Wing`/`Plane`/`Nacelle` have no `onDocumentRestored` yet (no missing-property issue seen on the examples). Legacy `WingPanel` schema migration still open. / `self.obj` retiré des Proxy `Wing` et `WingSPanel` ; méthodes mortes supprimées ; `onChanged` ignoré pendant la restauration ; test aller-retour OK sur les 6 exemples. |
| 2026-12-18 | 3 (rest) | partly done / en partie fait | The wing-panel command no longer creates a broken `WingPanel(obj, None, …)` when the selection is not exactly 4 objects (Wing, root rib, path, envelope): it prints that instruction and returns (the empty-selection path is unchanged; error branch compiled and the 6 examples re-checked, but not exercised interactively). **Item 7 (`updateRib` propagation) deliberately not done:** the update branch of `makeRibs` is dead code and the real fix is a design choice — either delete and recreate the ribs on any geometry change (simple, but discards manual rib edits) or port the ~260-line creation loop to an in-place update. Needs the maintainer's decision. / La commande de panneau n'invente plus un `WingPanel` cassé quand la sélection n'est pas de 4 objets. **Point 7 non traité volontairement :** choix de conception (recréer les nervures, simple mais perd les modifications manuelles, ou mise à jour en place, ~260 lignes). |
| 2026-12-18 | 3 (item 7) | done, verified in FreeCAD 26.3 / fait, vérifié | Maintainer chose **option A**: any change of a `WingPanel` geometry property (`Base`, `Hullcurves`, `Axis`, `Items`, `OffsetStart/End`, `Twist`, edges…) deletes and recreates its ribs (`onChanged`), so ribs always match the panel; manual edits on generated ribs are not kept. Check on `HawkerTempest.FCStd` / `WingPanel0`: `OffsetStart` +20 mm → 5 ribs rebuilt, chords 349.4→343.9 / 330.2→326.1 / 311.0→308.2, no orphan ribs left, 0 invalid objects. Loading a document does not trigger a rebuild (restore guard). / Option A retenue : toute modification de la géométrie d'un `WingPanel` recrée ses nervures. Vérifié sur `HawkerTempest.FCStd`. |
| 2026-12-18 | 5 (part 2) | done, verified in FreeCAD 26.3 / fait, vérifié | Pure math extracted to **`App/core/`** (will move to top-level `core/` in phase 7): `core/naca.py` (`naca4`, `naca5`, `naca_points`, `validate_naca`, spline `interpolate`; returns `(x, z)` tuples) and `core/airfoil_dat.py` (`parse_dat_lines`, `read_dat_file`). `airPlaneAirFoilNaca.py` and `airPlaneAirFoil.readpointsonfile` are now thin wrappers that build `FreeCAD.Vector`s from them; public names unchanged. 27 pytest tests pass, including one that imports `App.core` in a subprocess with `FreeCAD`/`FreeCADGui`/`Part` blocked. In FreeCAD: 6 examples still 0 invalid, a NACA 23012 rib (80 pts, chord 200) recomputes (bbox 200.12 × 24.11 mm). Remaining in phase 5: tests for rib/panel geometry. / Calcul pur extrait dans `App/core/`, wrappers minces, 27 tests (dont isolation sans FreeCAD), vérifié dans FreeCAD. |
| 2026-12-18 | 6 (part 1) | done, verified in FreeCAD 26.3 / fait, vérifié | `WingPanel.makeRibs` (~260 lines, 7 nesting levels) split into `makeRibs` → `_createRibs` → `_createRibOnEdge` + `_ribPathLength`. Removed dead code that only fed log messages: the unused `curvebox` bounding-box block, the `planEdge`/`planLeadingedge`/normals computations and the commented-out experiments. Behaviour preserved on purpose, including the "one rib per path edge per item" loop and the persistent `plen` clamp. **Regression harness:** `docs/baseline/ribs_baseline.json` records, for the 12 panels of the Hawker Tempest examples, rib count, chords, placements, rotations and panel volume (rebuilt from scratch); after the refactor all 12 are identical. Not done in phase 6: separating objects / view providers / task panels / commands into different files, splitting `Activated`, other dead code (`createLeadingEdge`, `scaleByBoundbox`). / `makeRibs` découpée ; code mort retiré ; 12 panneaux identiques à la baseline. Reste : séparation objet/vue/panneau/commande. |
| 2026-12-18 | 6 (part 2) | partly done / en partie fait | Deleted unused `scaleByBoundbox` and `WingPanel.createLeadingEdge` (no callers anywhere in the repo); `airPlaneWPanel.py` 1055 → 967 lines. Baseline re-checked: 12/12 panels identical, 0 invalid objects in the 6 examples. **Not done on purpose:** splitting `CommandWPanel.Activated` (~170 lines): it needs an interactive 4-object selection (Wing, rib, path, envelope sketch), so it cannot be verified through the baseline; and the object / view / task panel / command file split, which should be done together with phase 7 to move files only once. / Fonctions inutilisées supprimées, baseline identique. `Activated` et la séparation en fichiers volontairement repoussés (non vérifiables par la baseline ; à faire avec la phase 7). |
| 2026-12-18 | 8 (investigation) | findings / constats | Answers to open questions, checked in FreeCAD 26.3 (macOS arm64, Python 3.13, PySide6 6.11.3): `FreeCAD.Plot` and `Plot` both import; `CurvedShapes`, `numpy` present. **XFoil does not work on Apple Silicon:** the shipped `App/xfoil/libxfoil.dylib` is **x86_64 only**; `XFoil()` fails with `OSError … incompatible architecture (have 'x86_64', need 'arm64')`. The error is caught and printed by `xfoilSimulation`, so the rest of the workbench is unaffected, but the XFoil analysis is unusable on arm64 Macs (and on Linux/Windows). The PyPI sdist `xfoil 1.1.1` does not contain the Fortran sources (they are in the GitHub repo of xfoil-python); `gfortran` and `cmake` are installed locally so an arm64 build is possible. Options: (1) build `libxfoil.arm64.dylib` from the xfoil-python sources and ship it (loader picks by architecture); (2) subprocess fallback to a system `xfoil` executable (new output parser); (3) keep as is with a clear message. Waiting for maintainer choice. / `libxfoil.dylib` est x86_64 uniquement : XFoil inutilisable sur Mac Apple Silicon. `FreeCAD.Plot` existe. Choix à faire : construire une lib arm64, repli sous-processus, ou statu quo. |
| 2026-12-18 | 8 (XFoil, option 3) | done, verified / fait, vérifié | Maintainer chose to keep the x86_64 library for now. `XFoil()` now raises a `RuntimeError` with an actionable message when the library cannot be loaded (architecture mismatch or other dlopen error) and no longer leaks the temporary copy of the library (it was left in the temp folder on every failed attempt). Verified in FreeCAD on arm64: message "…built for another processor architecture than this computer (arm64); XFoil analysis is not available here…", 0 leftover temp files. Open for later: arm64 build or subprocess fallback. / Message clair si la lib XFoil ne se charge pas ; plus de fichier temporaire laissé. Option arm64 / sous-processus reste ouverte. |
| 2026-12-18 | 7 (steps 1–4) | done on branch `phase7-rename`, verified in FreeCAD 26.3 / fait sur la branche, vérifié | Package `App` renamed to **`airplanedesign`** (`git mv`, history kept). Imports rewritten in the package, `InitGui.py`, the 5 root shims, tests and dev scripts (`from freecad_imports import App` is the FreeCAD alias, untouched). New thin **`App/` alias package** (`App/__init__.py`, `importlib` meta-path finder): any `App.<x>` import returns the *same module object* as `airplanedesign.<x>`, so documents saved with `App.modules.*` paths keep loading; a one-line warning asks to re-save. `.gitignore` → `airplanedesign/.env.local`. New `tests/data/pre-rename.FCStd` (+ `.expected.json`), made from current HEAD before the rename, and `tests/freecad/verify_all.py` (run in FreeCAD: 6 examples, pre-rename doc, save/reload, rib baseline). **Result: 10/10 checks pass** — the `App.modules.*` document loads through the alias and re-saves with `airplanedesign.modules.*`; the 6 bare-name examples load through the root shims; 12/12 rib panels identical; 31 pytest tests pass (4 new ones for the alias: identity, untouched `__spec__`, pickle of a legacy path, missing submodule). **Not yet checked: a real FreeCAD restart** (the GUI registers commands from `InitGui.py` at startup; the running session still holds the old registration). / Paquet renommé en `airplanedesign` + paquet alias `App` (même objet module). 10/10 contrôles, 31 tests. **Reste à vérifier : redémarrage réel de FreeCAD.** |
| 2026-12-18 | 6 (part 3, pilot: Rib) | done, verified in FreeCAD 26.3 / fait, vérifié | `airPlaneRib.py` (536 lines) split into `ribObject.py` (WingRib), `ribTaskPanel.py`, `ribViewProvider.py`, `ribCommand.py`; `airPlaneRib.py` is now a 40-line **facade** re-exporting every public name, because saved documents store `…airPlaneRib.airPlaneRib` for both the Proxy (`Document.xml`) **and** the view provider (`GuiDocument.xml`). Icon path now comes from `airplanedesign.paths.ICONS_DIR`. `verify_all.py` extended to check that view providers are restored too. Checks: 10/10, 12/12 rib panels, `RibTaskPanel` opens through `setEdit`, command still registered, pyflakes clean, 31 pytest. New documents write `…airPlaneRib.ribObject` as the Proxy module path. Same recipe can be applied to Wing, Plane, SWPanel, Panel, WPanel, Nacelle. / `airPlaneRib.py` découpé en 4 fichiers + façade (les documents enregistrent le chemin pour l'objet **et** la vue). Recette réutilisable pour les autres modules. |
| 2026-12-19 | 6 (part 4: WPanel) | done, verified in FreeCAD 26.3 / fait, vérifié | `airPlaneWPanel.py` (967 lines) split into `panelCommon.py` (optional CurvedShapes import, `_require_curvedshapes`, `translate`, icons), `panelGeometry.py` (`scaleByBoundbox2`, `distribute`), `wpanelObject.py` (`WingPanel`), `wpanelViewProvider.py`, `wpanelCommand.py`; `airPlaneWPanel.py` is a 41-line facade re-exporting all names (old documents and the bare `airPlaneWPanel` shim keep working). Removed the local `makeSurfaceSolid` copy: dead (`WingPanel` calls `CurvedShapes.makeSurfaceSolid`) and broken (called an undefined `makeFace`). **Bug found by pyflakes and fixed:** the orphan command `airPlaneDesignSWingPanel` (`airPlaneSWPanel.py`) called an undefined `WingPanel` — it now builds the two ribs and a `WingSPanel` (checked: panel volume 254 086 mm³, no error). Checks: `verify_all.py` 10/10 (new documents now write `…airPlaneWing.wpanelObject`), wrong-selection guard still refuses (document unchanged), 31 pytest. / `airPlaneWPanel.py` découpé en 5 fichiers + façade ; bug de la commande orpheline `airPlaneDesignSWingPanel` corrigé. |
