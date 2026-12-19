# Phase 7 — Rename the `App` package / Renommer le paquet `App`

Status / Statut: **plan only — no code changed / plan seul — aucun code modifié**. Needs maintainer approval before execution / à valider avant exécution.

---

# English

## Why
`App` collides with the ubiquitous alias `import FreeCAD as App` (shadowing, misleading autocompletion) and is a generic top-level name that other addons may also use. Target name: **`airplanedesign`** (lower case, unique, importable).

## What makes it risky
Saved `.FCStd` files store the module path of each Proxy class. Two families exist today:

| Family | Example | Produced by |
|---|---|---|
| Legacy (bare) | `airPlaneRib`, `airPlaneWPanel`, `airPlaneWing`, `airPlanePlane`, `airPlanePanel` | the 6 `examples/*.FCStd`, user files from before the tree move |
| Current | `App.modules.airPlaneRib.airPlaneRib` (checked in a freshly saved document) | every document saved since the move to `App/modules` |

After the rename **both** must keep loading, and new documents must write the new path.

## Inventory (measured)
- ~35 files import from `App.` (13 production modules, `InitGui.py`, `libAeroShapes.py`, 5 root shims, `freecad_imports.py`, tests, ~12 dev scripts).
- Pickled module paths: `App.modules.{airPlaneRib.airPlaneRib, airPlaneWing.airPlaneWPanel|airPlaneSWPanel|airPlanePanel|airPlaneWing, airPlanePlane.airPlanePlane, airPlaneNacelle.airPlaneNacelle}` + the 5 bare names.
- Safety net already in place: `docs/baseline/examples_baseline.json` (volumes/bboxes), `docs/baseline/ribs_baseline.json` (12 panels), round-trip procedure (open → recompute → saveAs → reopen), 27 pytest tests, shims at the repo root.

## Steps (each ends green: pytest + baseline + round trip, then one commit)
1. **Add the new package next to the old one.** `git mv App airplanedesign`; create a **new** `App/` that only contains shims: `App/__init__.py` installs a `sys.modules` alias map (`App.modules.X.Y` → `airplanedesign.modules.X.Y`, `App.paths`, `App.core.*`, `App.xfoil.*`) via a small `importlib` meta-path finder, so the *same module object* is served under both names (pickle needs identity: a class must not exist twice).
2. **Rewrite imports** `from App.… ` → `from airplanedesign.…` (mechanical, `sed` + review), including `InitGui.py`, `libAeroShapes.py`, tests, dev scripts. Rename the alias clash in `freecad_imports.py`.
3. **Re-point the 5 bare shims** at `airplanedesign.modules.*` (they already re-export; only the import line changes).
4. **Verify**: pytest; open the 6 examples → 0 invalid, volumes equal to baseline; rib rebuild equals `ribs_baseline.json`; a document saved **before** the rename (keep a copy made from the current HEAD, e.g. `tests/data/pre-rename.FCStd`) must open, recompute and re-save; a document saved **after** must contain `airplanedesign.…` and no `App.`.
5. **Move `core/`** out of the package to top level only if wanted (it has no FreeCAD import); optional, separate commit.
6. **Keep the `App` alias shim for ≥ 1 release**, log a one-line deprecation warning when it is used by a legacy document, remove it in a later release.

## Rollback
Everything lands in separate commits on a branch (`phase7-rename`); revert = `git revert` of the series. Do not merge before step 4 passes on FreeCAD 26.x.

## Test data to create first (before touching code)
- `tests/data/pre-rename.FCStd`: wing + ribs + panel saved from current HEAD (covers the `App.modules.*` family).
- Keep the 6 examples (cover the bare family).

## Not in scope
Splitting objects / view providers / task panels / commands into files (phase 6 remainder) — do it **after** the rename, in the new package, with shims for the old module paths (same alias mechanism), so files move only once more.

## Decisions needed
1. ~~Name~~ **Decided: `airplanedesign`.**
2. ~~Minimum FreeCAD version~~ **Decided: latest only (26.x, tested on 26.3).** `package.xml` `freecadmin` and README updated; no older-version testing needed.
3. OK to commit `tests/data/pre-rename.FCStd` (binary, small)?

---

# Français

## Pourquoi
`App` entre en conflit avec l'alias courant `import FreeCAD as App` et c'est un nom de premier niveau trop générique. Nom cible : **`airplanedesign`**.

## Le risque
Les `.FCStd` enregistrent le chemin de module de chaque classe Proxy. Deux familles existent : **nue** (`airPlaneRib`, … : les 6 exemples et les anciens fichiers) et **courante** (`App.modules.airPlaneRib.airPlaneRib` : tout document enregistré depuis le déplacement vers `App/modules`, vérifié sur un document fraîchement enregistré). Après le renommage, **les deux** doivent continuer à s'ouvrir et les nouveaux documents doivent écrire le nouveau chemin.

## Inventaire
~35 fichiers importent `App.` ; filet de sécurité déjà en place : baselines (`examples_baseline.json`, `ribs_baseline.json`), test aller-retour, 27 tests pytest, shims racine.

## Étapes (chacune se termine au vert : pytest + baseline + aller-retour, puis un commit)
1. `git mv App airplanedesign` ; recréer un `App/` ne contenant que des shims : un chercheur `importlib` sert **le même objet module** sous les deux noms (pickle exige l'identité des classes).
2. Réécrire les imports `App.` → `airplanedesign.` (mécanique + relecture).
3. Repointer les 5 shims nus.
4. Vérifier : pytest ; 6 exemples sans objet invalide et volumes = baseline ; nervures = `ribs_baseline.json` ; un document enregistré **avant** le renommage s'ouvre, se recalcule et se réenregistre ; un document enregistré **après** ne contient plus `App.`.
5. (Optionnel) sortir `core/` au premier niveau.
6. Garder le shim `App` ≥ 1 version avec avertissement, puis le retirer.

## Retour arrière
Commits séparés sur une branche `phase7-rename` ; `git revert` de la série.

## À créer avant de toucher au code
`tests/data/pre-rename.FCStd` (aile + nervures + panneau enregistrés depuis HEAD).

## Hors périmètre
Séparation objet/vue/panneau/commande : **après** le renommage, dans le nouveau paquet, avec le même mécanisme d'alias.

## Décisions à prendre
1. Nom : **décidé, `airplanedesign`.** 2. Version minimale : **décidé, dernière version uniquement (26.x).** 3. Accord pour commiter `tests/data/pre-rename.FCStd` (binaire, petit) ?
