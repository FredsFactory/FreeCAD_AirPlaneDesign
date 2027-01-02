# Conformity to the FreeCAD addon rules (roadmap 9.1)

*Audit given by the maintainer on 2026-12-30, about the state of `v0.8.7/8.7.4b-fuselage-panel`, against the rules of the `freecad-addons` skill. **To be done again when step 9.1.1 starts.** English first, version française plus bas.*

## Audit of 2027-01-01 (step 9.1.1), version 0.9.2

Done with the rules of the `freecad-addons` skill. The sections after this one are the audit of 2026-12-30.

| Point | State |
|---|---|
| GPL code and compiled library (XFoil) | fixed, removed |
| `package.xml`: namespace, author, SPDX licences, root icon, Python, raw readme, bug tracker | fixed |
| `package.xml`: maintainer e-mail `@fredsfactory.fr` is not valid | **open, for the maintainer** |
| `SECURITY.md` | added; private vulnerability reporting must be enabled on GitHub |
| `sys.path` changed by the workbench | fixed (the examples, run by hand, still do it) |
| `getGlobalPlacement()` in the workbench | fixed (`airplanedesign/placement.py`; `scripts/aircraft_video_demo.py` still uses it) |
| `resource.qrc`, `__del__`, `.gitattributes`, `PySide6` import order | fixed |
| Silent `except` (Bandit B110, 21) | intentional, marked `# nosec`, behaviour unchanged |
| Ruff | configured in `pyproject.toml`; unused imports remain inside `try` blocks |
| Drawing colours in `sheetWizard.py` | kept |
| Layout `freecad/AirPlaneDesign/` (9.1.6) | done; `App`, `airplanedesign` and the root modules remain as aliases for saved documents and scripts |

## Audit du 01/01/2027 (étape 9.1.1), version 0.9.2

Fait avec les règles de la compétence `freecad-addons`.

| Point | État |
|---|---|
| Code GPL et bibliothèque compilée (XFoil) | réglé, retirés |
| `package.xml` : espace de noms, auteur, licences SPDX, icône, Python, readme brut, suivi des tickets | réglé |
| `package.xml` : le courriel du mainteneur `@fredsfactory.fr` n'est pas valide | **ouvert, au mainteneur** |
| `SECURITY.md` | ajouté ; le signalement privé est à activer sur GitHub |
| `sys.path` modifié par l'atelier | réglé (les exemples, lancés à la main, le font encore) |
| `getGlobalPlacement()` dans l'atelier | réglé (`airplanedesign/placement.py` ; `scripts/aircraft_video_demo.py` l'utilise encore) |
| `resource.qrc`, `__del__`, `.gitattributes`, ordre des imports `PySide6` | réglé |
| `except` muets (Bandit B110, 21) | voulus, marqués `# nosec`, comportement inchangé |
| Ruff | configuré dans `pyproject.toml` ; des imports inutilisés restent dans des blocs `try` |
| Couleurs de dessin de `sheetWizard.py` | conservées |
| Disposition `freecad/AirPlaneDesign/` (9.1.6) | faite ; `App`, `airplanedesign` et les modules de la racine restent comme alias pour les documents et les scripts |

## Overall: partial

The behaviour is mostly sound. The layout is the old one, and the licence and the manifest would probably block an admission to the Addon Index.

| Domain | Level |
|---|---|
| Security, network, startup | good |
| Undo, saving of documents | good (checked by sampling) |
| Tests and CI | good |
| `package.xml` | partial |
| Layout of the module | not conforming (old layout) |
| Licences and binaries | not conforming |
| Governance | partial |

*Checked again on 2026-12-30:* the `.dylib` (x86_64), the GPL-3 header of `xfoil.py`, the three `sys.path` changes, the content of `package.xml`, the absence of `SECURITY.md` and `.gitattributes`, the three `getGlobalPlacement()`. *Not reproduced:* the two failing translation tests (the 17 translation tests pass). The other figures (Ruff, Bandit) were not checked.

*2027-01-01:* XFoil is removed from the repository, which settles findings 1 and 2 below.

## Findings

**High**

1. Licence of XFOIL: `airplanedesign/xfoil/xfoil.py` is GPL-3.0-or-later, `package.xml` declares LGPL-2.1 only, the text of the GPL is not given.
2. Compiled code in the repository: `airplanedesign/xfoil/libxfoil.dylib` (980 KB), x86_64 only, so probably not loaded by an arm64 FreeCAD (not tried).
3. `sys.path` changed in `wingCommon.py`, `swpanelCommon.py`, `wpgroupCommon.py`.

Findings 1 and 2 go away with [step 8.5.6](ROADMAP.md) (XFoil replaced by flexfoil) if it is done first.

**Medium**

- Manifest: maintainer e-mail not valid; `LGPL-2.1` while the headers say "version 2 or later"; no root `<icon>`, `xmlns`, `<author>`, `<pythonmin>`; the readme URL is the HTML page, not the raw file.
- Layout: `InitGui.py` at the root, no `freecad/AirPlaneDesign/`, resources at the root (tolerated, not advised).
- No `SECURITY.md`.
- `getGlobalPlacement()`, not advised with links: `automation.py`, `fuselageHandles.py`, `fuselageObject.py`.
- `tests/test_freecad_headless.py` was not run by the audit.

**Low**

- Ruff (not configured): 94 unused imports, 4 unused variables.
- Bandit: 21 low findings, no medium or high; at least 20 are `try/except/pass` that hide errors.
- Colours written in the code (`pickGuide.py`, `sheetWizard.py`, `wingDock.py`).
- `resources/icons/resource.qrc` points outside the repository; `__del__` in `xfoil.py`; no `.gitattributes` to leave tests and scripts out of an archive.
- Two isolated `PySide6` imports to look at (`i18n.py`, `qtcompat.py`).

**Conforming:** no network or subprocess call in the workbench; the debugger only starts with `AIRPLANEDESIGN_DEV=1`, locally; Qt through `PySide`; one undo step per change; compatibility modules for old `.FCStd`; icon under 16 KB; CI with and without FreeCAD.

## Order

1. XFOIL: remove it, make it a separate module or dependency, or declare the GPL with its text. **A licence decision of the maintainer.**
2. Manifest and `SECURITY.md`.
3. Remove the three `sys.path` changes.
4. Move to `freecad/` only in a dedicated step: the paths of the classes are saved in the documents, a wrong migration breaks existing files.

---

## Version française

*Audit fourni par le mainteneur le 30/12/2026. **À refaire au début de l'étape 9.1.1.***

**Niveau global : partiel.** Comportement plutôt sain ; structure à l'ancien format ; la licence et le manifeste bloqueraient probablement une admission à l'Addon Index.

*Revérifié le 30/12/2026 :* le `.dylib` x86_64, l'en-tête GPL-3 de `xfoil.py`, les trois `sys.path`, `package.xml`, l'absence de `SECURITY.md` et `.gitattributes`, les `getGlobalPlacement()`. *Non reproduit :* les deux échecs de traduction (les 17 tests passent). Les chiffres Ruff et Bandit n'ont pas été vérifiés.

*01/01/2027 :* XFoil est retiré du dépôt, ce qui règle les constats 1 et 2.

**Priorité haute :** licence GPL-3 de XFOIL non déclarée ; binaire `libxfoil.dylib` recopié dans le dépôt (les deux disparaissent avec l'étape 8.5.6 si elle est faite avant) ; `sys.path` modifié dans trois fichiers.

**Priorité moyenne :** manifeste (e-mail, identifiant de licence, icône, `xmlns`, `<author>`, `<pythonmin>`, URL du readme) ; structure `freecad/` ; `SECURITY.md` ; `getGlobalPlacement()`.

**Priorité basse :** imports et variables inutilisés, `try/except/pass`, couleurs codées en dur, `resource.qrc`, `__del__`, `.gitattributes`, imports `PySide6`.

**Ordre :** 1. XFOIL (décision de licence du mainteneur) ; 2. manifeste et `SECURITY.md` ; 3. `sys.path` ; 4. migration `freecad/` dans une étape dédiée.
