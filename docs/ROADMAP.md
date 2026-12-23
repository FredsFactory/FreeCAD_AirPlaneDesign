# AirPlaneDesign — Roadmap V0.7 → V0.8.7

*Status: **proposal to validate** (2026-12-21), reviewed adversarially (21 findings applied). Produced with the ecc `blueprint` skill. Each milestone splits into one-PR steps that can be verified alone; the detailed plan of a milestone is written in `docs/` when it starts (like `WIZARD_PLAN.md`). Starting point: release 0.6.2, [IMPROVEMENT_PLAN.md](IMPROVEMENT_PLAN.md). English first, version française plus bas.*

---

# English

## Overview

| Version | Theme | Risk | Depends on |
|---------|-------|------|------------|
| **0.7** | Close the IMPROVEMENT_PLAN, remove CurvedShapes, start the flexfoil spike | Low–Medium | — |
| **0.8.0** | Multi-surface model: wing, stabiliser and fin (local frame, symmetry, incidence) | High | 0.7 |
| **0.8.1** | UI reshape: wing, panels, ribs, structure, wizard | High | 0.8.0 |
| **0.8.3** | Three-view underlays, scale | Medium–High | 0.8.1 |
| **0.8.5** | Replace XFoil by flexfoil (Rust) | High | spike in 0.7; step 8.5.6 needs 0.8.1 |
| **0.8.7** | Fuselage and recomputation of all model quantities | High | 0.8.3 |
| *0.9 (proposed)* | German + remaining messages | Low | 0.8.7 |

Numbers 0.8.2 / 0.8.4 / 0.8.6 stay free for fixes between milestones.

**Ordering choices.** (1) The **data model comes before the UI**: the wing panel of 0.8.1 must be designed for N lifting surfaces from the start, otherwise it would be redone. That work is the new milestone 0.8.0. (2) **German goes after 0.8.7**: the UI reshape and the fuselage rewrite most texts. (3) **Phase 8 (XFoil portability) is absorbed by 0.8.5**; its spike (flexfoil go / no-go) starts in 0.7, because its fallback *is* phase 8.

## V0.7 — Close the IMPROVEMENT_PLAN

**Goal:** no open line left in the IMPROVEMENT_PLAN status table, except what is explicitly moved.

| Step | Content | Verification | Order | Status |
|------|---------|--------------|-------|---|
| 7.0 | **Make the FreeCAD tests count in CI:** a CI job that installs a pinned FreeCAD 26.x (the distribution package is too old: AppImage or conda, to verify) and runs the `freecadcmd` tests with `QT_QPA_PLATFORM=offscreen`; `REQUIRE_FREECAD=1` turns the silent `skipif` of `needs_freecad` into a failure; `verify_all.py` made path-independent (hard-coded path, line 17); every script judged by an explicit marker (`ALL OK`) **and** its exit code, never the exit code alone (`freecadcmd` returns 0 on an uncaught exception) | a deliberately broken check fails the job; the job fails when FreeCAD is absent | first | done 2026-12-21 · `v0.7/7.0-ci-freecad`, `fix/ci-node24`, `fix/ci-module-path` |
| 7.1 | **Cavity and nacelle triage:** confirm or refute "the cavity seems broken" (`tests/testCavity*.py` in `freecadcmd` — their output was inconclusive on 2026-12-21 — then in the GUI with the example); same check for the nacelle (opens, edits, recomputes); fix the cause | 4 cavity scripts print their result and pass; cavity and nacelle usable from their commands | first | done 2026-12-21 · `v0.7/7.1-cavity-nacelle` |
| 7.2 | **Phase 4 (rest):** open → recompute → save → reopen round trip for Plane, Nacelle, SWPanel **and the old `WPanel`**; add the missing properties in `onDocumentRestored` only if the round trip shows any | `verify_all.py`, 0 invalid object | after 7.1 (same nacelle code) | done 2026-12-21 · `v0.7/7.1-cavity-nacelle` (nacelle), `v0.7/7.2-restore-roundtrip` (the rest) |
| 7.3 | **Remove the CurvedShapes dependency** (≈ 1–1.5 day): copy `makeSurfaceSolid`, `makeFace`, `getNormal` into `panelGeometry.py` (LGPL-2.1 notice kept; check licence compatibility), delete the dead `updateRib`, remove the "addon missing" guards (`panelCommon`, `wpanelObject`, `wpanelCommand`, `wingCommand`, `wizardBuild`, `InitGui`), drop `<depend>CurvedShapes</depend>` | Hawker baseline 12/12 identical, `verify_all.py`, a test that fakes the absence of the addon | before 7.4 (same file) | done 2026-12-21 · `v0.7/7.3-remove-curvedshapes` |
| 7.4 | **Robust links:** the wing and the panels must survive a link turned `None` (deleted root rib or edge sketch) instead of crashing FreeCAD; GUI veto kept for the root rib (`onDelete` is a view-provider hook: `freecadcmd` never calls it, native sketches cannot carry one); **middle-panel deletion: target = allowed** (remove the segment, renumber) — to confirm | tests in `freecadcmd` for the data side, one separate GUI FreeCAD process for the veto; never in the interactive session | after 7.3 | done 2026-12-21 · `v0.7/7.4-robust-links` — checked in the real GUI 2026-12-21: delete, Undo and Redo work since 7.4.1 |
| 7.4.1 | **Fix the crash on *Redo* after merging a panel** (found by the real-GUI check of 2026-12-21, which the headless tests cannot see): *Delete* a middle panel → *Undo* → *Redo* kills FreeCAD (SIGSEGV in `App::Transaction::~Transaction()` called by `App::Document::redo`; reproduced 2 times out of 2; *Undo* alone works; deleting the **tip** panel with Undo and Redo works; two controls with no wing code — linked Python objects, and an object removed inside `onDelete` — do not crash). Narrow down what the merge changes that the tip removal does not (sketch `delGeometries` and coincident constraints, `Segment` renumbering, `Base` relinking, rib deletion order, `_suspended` / `_deleting` flags), then fix it; fall back to refusing the merge in the interface (keeping the function for scripts) if no safe sequence is found. Until then **do not use Redo after deleting a middle panel** | a real-GUI scenario *Delete → Undo → Redo* on a middle panel passes (the first scenario of 7.10 can carry it) and the document is identical after Redo | after 7.4 | done 2026-12-21 · `v0.7/7.4.1-redo-crash` |
| 7.5 | **Profile blend (N1)** between root and tip ribs when they differ | volumes and chords unchanged when profiles are equal; analytic test on two NACAs | after 7.4 | done 2026-12-22 · `v0.7/7.5-profile-blend` |
| 7.6 | **Save a profile as `.dat`** | `.dat` round trip | after 7.5 (same profile code) | done 2026-12-22 · `v0.7/7.6-save-dat` |
| 7.7 | **UIUC import** (optional, needs the network: separate PR, can move) | offline behaviour, cache | after 7.6 | | postponed 2026-12-22: end of plan, after 0.8.7 (maintainer's decision) |
| 7.8 | **`SlotOffset`:** decide first — it is documented as a cutting-plan parameter, applying it to the 3D model changes the volumes; either keep it as a cutting-plan output or add an explicit "apply to 3D" option | decision written, then volumes verified | independent | done 2026-12-22 · `v0.7/7.8-slot-offset` |
| 7.9 | **flexfoil spike** (was 8.5.1): licence, API, Python binding (PyO3 / subprocess / WASM), platforms, installation in FreeCAD's Python; written go / no-go; **if no-go, phase 8 comes back** (arm64 build or subprocess to an external `xfoil`) | decision document; NACA 2412 computed | independent | | postponed 2026-12-22: end of plan, after 0.8.7; 0.8.5 starts with it (maintainer's decision) |
| 7.10 | **First end-to-end GUI scenario:** one frozen scenario as a Python script plus a thin *driver* layer (intents such as `open_rib_editor`, `set_thickness`, `apply`, `undo`, so only the driver changes when 0.8.1 reshapes the UI): dedicated FreeCAD instance → activate the workbench → open a temporary copy of an example → double-click a rib → change its thickness → apply → check the rib and the recomputed wing → one undo restores the initial state. Widgets targeted by `objectName` (**none exist today**: add them on the rib editor), signals or states awaited with a timeout (no `sleep`), `QTest` for real clicks. The same script runs two ways: through the MCP bridge on a **dedicated** instance (never the developer's session) and as `FreeCAD script.py` under a virtual display for CI / releases. Verdict = a structured JSON result (steps, pass / fail, logs), a screenshot only on failure. Around the scenario, two layers: **(a) skills in the repository** (`skills/airplanedesign-<name>/SKILL.md`, location to confirm): instructions for an AI client plus frozen scripts `tests/freecad/scenarios/*.py` launched with `execute_python_file`; every script prints an explicit marker and returns a JSON result. **(b) An automation facade** `airplanedesign/automation.py`: stable, versioned functions returning JSON (`create_wing(spec)`, `list_panels(wing)`, `set_rib_thickness(rib, mm, scope)`, `apply_planform(wing, shape, ribs)`, and `model_quantities(plane)` once 0.8.7 exists), no Qt, tested in `freecadcmd`. Skills and scenarios call only the facade, never internal modules; contract tests pin its signatures so a refactor cannot silently break them | scenario green; a wrong `objectName` or a wrong thickness makes it fail; AI writes and diagnoses, it never decides pass / fail | after 7.0, parallel | done 2026-12-22 · `v0.7/7.10-gui-scenario` |
| 7.11 | **Hygiene:** search the *value* of the proxy URL and `.env*` files in the history (`git log --all -- '*.env*'`; searching the name `PROXY_URL` always matches), rotate the secret if found, no history rewrite promised; `package.xml`, CHANGELOG, tag 0.7.0 | CI green (including the FreeCAD job of 7.0) | last | | done 2026-12-22 (tag 0.7.0 to create once the CI is green) · `v0.7/7.11-hygiene` |
| 7.12 | **Optional — upstream extension point for `freecad-mcp-plus`:** the server has no documented way to add third-party tools (checked 2026-12-21 on its README and `AGENTS.md`; the source was not read). Read its tool registration and bridge client first, then propose on its `dev` branch (MIT) a minimal loader for external tool modules (Python entry point or a directory set by an environment variable). If accepted, ship `airplanedesign_mcp` with typed tools (`airplane_create_wing`, …) that wrap the facade of 7.10. Written go / no-go; no other step depends on it | typed tools listed by the server and returning the same JSON as the facade; works over stdio | after 7.10, optional | postponed 2026-12-22 (maintainer's decision: after the 0.8 steps that expose more) |

**Progress (one branch per step, `v0.7/<step>-<name>`; `package.xml` is at 0.7.0 since 2026-12-21):** 7.0 done on `v0.7/7.0-ci-freecad` (tests judged on exit code + marker, `REQUIRE_FREECAD=1` guard, `verify_all.py` path-independent, CI job `freecad`; the CI job itself is unproven until it has run on GitHub). **First CI run (FreeCAD 26.3.0 from conda-forge) found two things:** the checkout must be installed as a FreeCAD addon (FreeCAD 26.3 blocks, while restoring a document, the import of modules that are not from FreeCAD or from an installed addon: `module not permitted: airPlaneRib`; `-M` and a symbolic link do not help, a copy in the user `Mod` folder does — fixed on `fix/ci-module-path`, to be confirmed by a new run) and CurvedShapes is missing (stopgap: cloned into `Mod` by the job; real fix = step 7.3, which should now come right after 7.0). **7.3 done on `v0.7/7.3-remove-curvedshapes`** (CurvedShapes removed: `makeSurfaceSolid`, `makeFace`, `getNormal` copied into `panelGeometry.py`, identical loft area and volume checked against the addon; the CI clone of the addon is gone). **8.0.2 done on `v0.8.0/8.0.2-symmetry`**. **8.0.1c done on `v0.8.0/8.0.1c-commands-in-frame`**. **8.0.1b done on `v0.8.0/8.0.1b-local-frame`**. **8.0.1a done on `v0.8.0/8.0.1a-role`**. **8.0.3 done on `v0.8.0/8.0.3-root-incidence`**. **8.0.6 done on `v0.8.0/8.0.6-surface-quantities`**. **8.0.0 done on `v0.8.0/8.0.0-spike`** (GO: one `App::Part` per surface, five conditions in `docs/SPIKE_8.0.0_LOCAL_FRAME.md`). **7.11 done on `v0.7/7.11-hygiene`** (7.7 and 7.9 postponed to the end of the plan). **7.10 done on `v0.7/7.10-gui-scenario`** (the first GUI scenario, `airplanedesign/automation.py` and the `airplanedesign-rib-thickness` skill; `execute_python_file` is not safe through the bridge, use `execute_python`). **7.8 done on `v0.7/7.8-slot-offset`** (decision: an explicit `ApplySlotOffset` option of the 3D model, off by default; no cutting drawings exist to feed). **7.6 done on `v0.7/7.6-save-dat`** (*Save as .dat...* in the rib editor, into a folder of the user's own). **7.5 done on `v0.7/7.5-profile-blend`** (the ribs between the root and the tip rib blend their profiles; neutral when the airfoils are equal). **7.4 done on `v0.7/7.4-robust-links`** (a middle or first panel can be removed: the next panel absorbs its span; broken links are reported, not raised; structural ribs are protected in the interface). **7.2 done on `v0.7/7.2-restore-roundtrip`** (see the journal of the improvement plan). **7.1 done on `v0.7/7.1-cavity-nacelle`:** "the cavity seems broken" was a stale test gate (its 29 gates pass), but the **nacelle was really broken** (an invalid, empty solid for Lyon / Hoerner / Duhamel with FreeCAD 26.3, a dialog that showed Lyon and applied nothing, `quit()` on cancel): fixed and tested; the nacelle part of 7.2 (`onDocumentRestored`) is done with it. Others not started.

**Moved out:** profile thumbnails → 0.8.1 (UI); German and localisation phase 3 → 0.9.

**Exit criteria:** `verify_all.py` and pytest green **in CI, with FreeCAD installed (a missing FreeCAD fails the job)**, the first GUI scenario green, every example opens, the cavity works, no CurvedShapes or Plot needed for wings, the status table of IMPROVEMENT_PLAN updated.

**Plot** is only used by `xfoilSimulation` (`ribXfoil.py`) and disappears with XFoil in 0.8.5: no step of its own.

## V0.8.0 — Multi-surface model (wing, stabiliser, fin)

**Why first.** The engine assumes a horizontal half-wing: the span axis is fixed on Y (`_leadingEdgeAt`, rib placement, twist about Y), the edge sketches lie in the XY plane, there is no mirror (the wing is a half-wing, `SEMI_SPAN`), and ribs, panels and sketches carry absolute placements that do not follow the `Wing` placement. A vertical fin therefore cannot "reuse the engine"; it needs a frame.

| Step | Content | Verification | Status |
|------|---------|--------------|---|
| 8.0.0 | **Spike (half a day): the local frame as an `App::Part`.** A wing with its ribs, a structure element, a cavity and a `Plane` link, put in a container, moved and rotated: does everything follow, do the links stay in scope, does save / reload work, does undo work? Written go / no-go and the list of what breaks | go / no-go note in `docs/`, throw-away headless script kept as a test of the chosen design | done 2026-12-22 · GO, see `docs/SPIKE_8.0.0_LOCAL_FRAME.md` · `v0.8.0/8.0.0-spike` |
| 8.0.6 | **Single-surface quantities** in `core/` (no FreeCAD): area, span, aspect ratio, taper, mean aerodynamic chord and its position; reuse or remove the dead `WingLength`, `WingRootChoord`, `WingTipChoord` of `Wing` | analytic references; elliptic area `π·c₀·b/4` within the tolerance set by `MinTipChord` | done 2026-12-23 · `v0.8.0/8.0.6-surface-quantities` |
| 8.0.3 | **Incidence:** root incidence property (today `_rootTwist` returns 0 for the first panel) | test on the rib angle | done 2026-12-23 · `v0.8.0/8.0.3-root-incidence` |
| 8.0.1a | **Role** (*wing*, *stabiliser*, *fin*) as a property of `Wing`, and the **migration command** of old documents (a wing without role is a *wing*), **no change of geometry** | the 6 examples keep their volumes (baseline), save / reload keeps the role | done 2026-12-23 · `v0.8.0/8.0.1a-role` |
| 8.0.1b | **Local frame:** each surface in its own `App::Part` (the engine stays on a local Y span axis); migration wraps an existing wing; an old wing that cannot be converted (wizard panels, gaps) stays read-only. Depends on the go of 8.0.0 | a wing moved / rotated keeps its ribs; examples unchanged (baseline) | done 2026-12-23 · `v0.8.0/8.0.1b-local-frame` |
| 8.0.1c | **Every command respects the frame**, one test each: insert, append, planform, convert, structure, cavity, wizard, rib editor; a second GUI scenario: move a wing, check its ribs | one headless test per command and the GUI scenario, in a moved and rotated wing | done 2026-12-23 · `v0.8.0/8.0.1c-commands-in-frame` |
| 8.0.2 | **Symmetry:** property `Symmetric` per surface and a **computed** mirror of the half-surface for display and quantities (no second half stored); define the span `b` used by the formulas (**total** span) | mirrored volume = 2 × half; elliptic area test with the right factor | done 2026-12-23 · `v0.8.0/8.0.2-symmetry` |
| 8.0.4 | **Stabiliser and fin examples** built headless (T-tail, fin) | analytic positions and chords | to do |
| 8.0.5 | **`Plane` data:** it already has `fuselageLength`, `fuselageHeight`, `fuselageWidth` and `_3viewsFile` (a group without placement): decide reuse / migrate / drop; changing an object's type cannot be done in `onDocumentRestored`, so a migration command is needed (can be done in parallel: it hardly touches the wing) | decision written; old documents open | to do |

**Order of execution** (validated 2026-12-22): 8.0.0, 8.0.6, 8.0.3, 8.0.1a, 8.0.1b, 8.0.1c, 8.0.2, 8.0.4, 8.0.5. One branch (`v0.8.0/<step>-<name>`) and one PR per step; every step keeps the 6 examples at their baseline volumes and a save / reload round trip. Decision: the local frame is an `App::Part` per surface, subject to the go of 8.0.0; the mirror is computed, not stored.

**Risks.** Migration of existing documents; the placement choice affects every command (insert, append, planform, convert, structure). Old wings that cannot be converted (wizard panels, gaps) stay read-only.

## V0.8.1 — UI reshape (wing, panels, ribs, structure, wizard)

**Decisions (2026-12-21):**
- **Paradigm: a dockable, non-modal "Wing" panel + direct manipulation in the 3D view** (options 1 and 3 combined). The panel is the source of truth; the 3D view is another way to edit the same values. *To compare in 8.1.0:* a native FreeCAD task panel (`Gui.Control`) against a free dock.
- **Scope:** wing, panels, ribs, structure and wizard. Nacelle and cavity are only separated in the toolbar and menu.
- **Validation:** mock-ups and screenshots reviewed by the maintainer before each implementation, then automated GUI tests (`verify_all.py`).
- **Designed for N lifting surfaces** (wing, stabiliser, fin) thanks to 0.8.0.

**Pain points:** tree navigation; parameter entry; per-panel editing; wing-dialog tabs that move and change size from tab to tab; no toolbar icons to open the dialogs and a menu to reorganise; nacelle and cavity mixed with the wing.

| Step | Content | Verification | Order | Status |
|------|---------|--------------|-------|---|
| 8.1.0 | **Audit, mock-ups and spikes:** usage paths counted in clicks (3-panel wing, change one panel's profile, add an intermediate rib, add a spar); two mock-ups; task panel vs dock; **3D-handles spike (Coin3D), shared with the mouse picking of 8.3.4** (same selection API): written go / no-go | maintainer validates the mock-ups and the go / no-go | first | to do |
| 8.1.1 | **Toolbar and menu:** an icon per dialog; groups **Wing**, **Nacelle**, **Cavity**; menu reorganised. The editors are not commands today: define the selection rule (what each icon does with the current selection) | `test_initgui`, commands registered, screenshots | parallel | to do |
| 8.1.2 | **Tab fix** (fixed size, tabs that do not move) in the current dialogs — **throw-away work** that 8.1.5 replaces: do it only if 8.1 is likely to drag on | before / after screenshot | optional | to do |
| 8.1.3 | **Dockable wing panel (skeleton):** panel list on the left, detail on the right, non-modal, bound to the tree selection; double click opens it on the right panel / rib; tree with readable labels and icons. Must handle: a **document observer** (deleted objects, closing, switching document), **`live.reload()`** (a dock would keep old classes), **old wings not converted** (read-only with a message) | selection ↔ panel both ways | after 8.1.0 | to do |
| 8.1.4 | **Per-panel editing:** chord, span, sweep, dihedral, twist, profile, intermediate ribs; *apply to the whole wing*; duplicate / insert / delete a panel (middle deletion from 7.4); live preview; **undo grouping** (`_createRibs` creates and deletes objects during the recompute, so "one undo step per change" needs a transaction strategy) | analytic chords; undo tested | after 8.1.3 | to do |
| 8.1.5 | **Ribs and structure inside the panel:** rib editor and Structure tab become views of the same panel; profile thumbnails | rib and structure checks carried over | after 8.1.4 | to do |
| 8.1.6 | **3D handles** if 8.1.0 says go (junctions, end chords); otherwise highlight the selected panel and edit in the Sketcher | handles move the same values as the panel | after 8.1.3 | to do |
| 8.1.7 | **Wizard:** its table and the panel share one panel model; the wizard creates the wing then opens the panel | existing wizard checks + parity | after 8.1.4 | to do |
| 8.1.8 | **GUI tests, screenshots, guides:** usage scenarios for the dock (selection ↔ panel, per-panel editing, undo) added to the real-GUI suite of 7.10 through the same driver, `objectName` convention applied to every new widget; EN / FR screenshots; `USER_GUIDE.md` and `.fr.md` | scenarios green; links checked | last | to do |

**Risks.** Coin3D handles (hence the spike); a dock must survive document close and session restore; `live.reload` does not cover new icons or menu entries (restart FreeCAD); every text moves, the French catalogue is redone at the end (`update_translations.py --check`).

**Still open:** should every modal dialog disappear? ambition of the handles; keep the old wing editor for a few releases as a fallback?

## V0.8.3 — Three-view underlays and scale

**Goal:** build the lifting surfaces of a real model from its plans (top, front, side) placed as underlays.

| Step | Content | Verification | Status |
|------|---------|--------------|---|
| 8.3.1 | **Image underlays:** one image per view, oriented projection plane, transparency, lock, "Plans" group in the tree. *To verify:* FreeCAD's `Image::ImagePlane` probably embeds the image in the `.FCStd` rather than keeping a path, and PDF is probably not supported (convert on import) | saved / reopened document with images | to do |
| 8.3.2 | **Scale:** two-point calibration with a known length (span, fuselage length), a factor per view, cross-check between views with the difference displayed | synthetic image of known size | to do |
| 8.3.3 | **Picking on the underlay:** click the points (root, junctions, tip, leading / trailing edges) to fill the wizard table for the **wing, stabiliser and fin** (surfaces from 0.8.0); reuses the selection API validated in 8.1.0 | measured wing against known dimensions | to do |
| 8.3.4 | **Model scale:** command "scale the model" (1:n model), consistent with rib thicknesses and slots | a rescaled model keeps its ratios | to do |
| 8.3.5 | **Example and guide:** an aircraft (wing + stabiliser + fin) built from three views | example document + tutorial | to do |

**Open:** image formats (PNG / JPG / PDF / SVG); model origin (nose? root leading edge?); one multi-view image or three files.

## V0.8.5 — Replace XFoil by flexfoil (Rust)

**Facts.** `libxfoil.dylib` is x86_64 only. Only the rib editor calls XFoil (`ribEditor.py:358` → `ribXfoil.py`), and `xfoilSimulation` computes **a single point** (alpha 0, three Reynolds numbers), not a polar. **No XFoil test runs in pytest or CI**, so there is no existing reference. `airplanedesign/xfoil/` is GPL-3 inside an LGPL-2.1 workbench: removing it also fixes that inconsistency. Nothing is assumed about flexfoil before the spike (7.9).

| Step | Content | Verification | Status |
|------|---------|--------------|---|
| 8.5.1 | *(7.9 postponed to here)* spike and go / no-go | decision document | to do |
| 8.5.2 | **`analysis/` abstraction:** `Analyzer` interface (real polar over alpha, Cl / Cd / Cm, Reynolds, Mach); write a **characterisation test of the current XFoil first** (it is missing) | new tests, behaviour recorded | to do |
| 8.5.3 | **flexfoil backend** behind the interface; lazy loading, clear message if missing | polar of a reference profile | to do |
| 8.5.4 | **Parity** against a reference that exists: an external `xfoil` executable or published polars (not the x86_64 library, which does not run on arm64); differences and tolerances documented | table of differences in `docs/baseline/` | to do |
| 8.5.5 | **Distribution:** wheels or binaries per platform, or install on demand (the Addon Manager does not install wheels); offline behaviour; `package.xml` | tested on macOS arm64 and one other platform | to do |
| 8.5.6 | **XFoil removal:** delete `libxfoil.dylib`, `airplanedesign/xfoil/` and dead code; rib-editor button on `Analyzer` (needs the reshaped editor of 0.8.1) | no reference to `libxfoil`; `verify_all.py` green | to do |

**Risks.** Shipping a Rust binary in a FreeCAD workbench; results will not equal XFoil's (decide the acceptable difference *before* removing it); if the spike is negative, fall back to phase 8.

## V0.8.7 — Fuselage and recomputation of the model quantities

| Step | Content | Verification | Status |
|------|---------|--------------|---|
| 8.7.1 | **Fuselage:** sections by stations (round, ellipse, rounded rectangle, `.dat` section), loft, station table or sketch; common frame with the plane and the surfaces of 0.8.0; reuse or migrate the `Plane` properties decided in 8.0.5 | volume and wetted area against analytic shapes | to do |
| 8.7.2 | **Plane integration:** wing position (high, mid, low), incidence (0.8.0), dihedral, tail on the fuselage; wing ↔ fuselage junctions | complete aircraft example | to do |
| 8.7.3 | **Model quantities** (list below), built on the single-surface functions of 8.0.6 | analytic tests | to do |
| 8.7.4 | **Cascade recomputation:** any change (chord, panel, scale, fuselage) updates the quantities; table in the Plane panel; CSV export | one parameter changed → quantities changed, nothing "touched" | to do |
| 8.7.5 | **Example, guide, screenshots** | links checked | to do |

**Proposed quantities (to validate):** wing area, total span, aspect ratio, mean aerodynamic chord and position, taper, stabiliser and fin areas and volumes, tail volume coefficients, fuselage length, volume and wetted area, approximate neutral point; with an entered mass: wing loading and centre of gravity (point masses or density: to define). *To decide:* how far to go in aerodynamics (the polar of 0.8.5 can feed an estimated lift) and the expected precision.

**Risks.** Cascade recomputation slows heavy documents → on demand or cached; wing ↔ fuselage booleans are fragile.

## V0.9 (proposed) — Full localisation

German; localisation phase 3 (messages of `core/profile`, `wizardBuild`, planform, older panels); menu check after a restart; FR / DE screenshots. At the end so texts are translated once.

## Cross-cutting rules

- Every step is verified in FreeCAD (`tests/freecad/verify_all.py`, `headless_*.py`) and by pytest, then committed; destructive tests only run in `freecadcmd`.
- **Three test levels** (the AI helps write and diagnose tests but never decides a verdict or where to click): (1) pytest without FreeCAD — calculations, data validation, imports — on every PR; (2) `freecadcmd` + offscreen Qt — forms, buttons, signals, validation, recompute — on every PR, in a CI job that installs FreeCAD and fails if it is absent; (3) real FreeCAD GUI, driven by the MCP bridge or `FreeCAD script.py` on a dedicated instance — workbench activation, menus, tree double-click, selection ↔ dock sync, 3D interaction — a small suite, before releases. Test the real path without depending on pixels: commands by identifier, widgets by `objectName`, `QTest` for real clicks, waits on a signal or state with a timeout, check both the UI and the document (e.g. after *Apply*: chord changed, wing recomputed, one *Undo* restores the state). Screenshots for failures and visual review only.
- Existing documents keep opening: `onDocumentRestored`, facades and alias kept; migrations are explicit commands.
- **Tests and plan follow every change:** every step row carries its status and date (*to do*, *in progress*, *done YYYY-MM-DD · branch*), updated in the same PR as the step; after each modification (step, fix or refactor) the tests are built or corrected *in the same PR* — a new test for new behaviour, a fixed or removed test when behaviour changes on purpose, never a test left red or skipped to get through — and the plans are updated before the PR is closed: the status table and execution log of [IMPROVEMENT_PLAN.md](IMPROVEMENT_PLAN.md), this roadmap (step state, decisions taken, risks met), the milestone plan in `docs/` and the CHANGELOG. A step is not done until its tests pass and the plans say so.
- **The FreeCAD MCP server is part of the development and test process**, on a **dedicated FreeCAD instance** (never the maintainer's working session — closing or purging modules there already cost a document once): (1) *while developing* — run a change in the real GUI (`execute_python_file`, `gui_run_command`, `gui_state`), read the report view (`get_console_log`), check the document (`validate_document`), take screenshots (`get_screenshot`) for visual review; (2) *as level 3 of the test pyramid* — launch the frozen scenarios of 7.10 and collect their structured result. Rules: scripts return an explicit marker and a JSON result (the exit code of a tool call proves nothing); destructive tests (deleting ribs or sketches, anything that may crash FreeCAD) stay in `freecadcmd`; modal dialogs are driven with the pattern already used (`gui_run_command` with a timer, recorded in the plan's log); what is found by hand through MCP and is worth keeping becomes a scenario or a test in the same PR. Check the installed server first (`get_mcp_server_environment`): the one used in development exposes `draft_*` and `spreadsheet_*` tools that the public README does not list, so it may be another version or a fork. Mouse mode and video recording of the GUI driver are Linux-only; on macOS only the default Qt mode is available. FreeCAD asks for permission before running AI-written code, so unattended CI uses `FreeCAD script.py`, not the MCP bridge.
- **Version and date in `package.xml` at every new version:** the `<version>` and the `<date>` tags are updated together, in the PR that starts the version (the number follows the roadmap: 0.7.0, 0.8.1, 0.8.3…; the date is the day of the work, set again to the release day when the version is tagged), and the newest heading of the CHANGELOG carries the same number (`tests/test_package_version.py` checks that the two agree and that the date is valid). The Addon Manager shows these two tags: a version that is not bumped is not offered as an update.
- Restart FreeCAD after any command, icon or menu change.
- One branch per milestone (`feature/v0.7`, `feature/multi-surface`, `feature/ui-reshape`…), tag on exit, bilingual CHANGELOG.

## Decisions to confirm

1. Order and dependencies, including the new 0.8.0, German in 0.9 and phase 8 absorbed by 0.8.5.
2. 0.7 content, in particular middle-panel deletion allowed (7.4), `SlotOffset` (7.8), UIUC import optional (7.7).
3. 8.0.1: container (`App::Part`) or propagated placement.
4. Task panel or free dock (8.1.0); ambition of the 3D handles.
5. Model quantities and the aerodynamic level (8.7.3).
6. Underlay formats and model origin (0.8.3).
7. CI for FreeCAD (7.0): GitHub-hosted runner with a pinned AppImage / conda, or a self-hosted macOS runner; and whether the real-GUI suite (7.10) runs on every PR or only before releases.
8. Skills location and format (7.10), and whether to pursue the upstream extension point (7.12) or keep the facade only.

---

# Français

## Vue d'ensemble

| Version | Thème | Risque | Dépend de |
|---------|-------|--------|-----------|
| **0.7** | Solder l'IMPROVEMENT_PLAN, retirer CurvedShapes, lancer le spike flexfoil | Faible–Moyen | — |
| **0.8.0** | Modèle multi-surfaces : aile, stabilisateur et dérive (repère local, symétrie, incidence) | Élevé | 0.7 |
| **0.8.1** | Refonte de l'UI : aile, tronçons, nervures, structure, assistant | Élevé | 0.8.0 |
| **0.8.3** | Plans 3 vues en calque, échelle | Moyen–Élevé | 0.8.1 |
| **0.8.5** | Remplacer XFoil par flexfoil (Rust) | Élevé | spike en 0.7 ; l'étape 8.5.6 exige la 0.8.1 |
| **0.8.7** | Fuselage et recalcul de toutes les grandeurs du modèle | Élevé | 0.8.3 |
| *0.9 (proposé)* | Allemand + messages restants | Faible | 0.8.7 |

Les numéros 0.8.2 / 0.8.4 / 0.8.6 restent libres pour les correctifs entre jalons.

**Choix d'ordre.** (1) **Le modèle de données passe avant l'UI** : le panneau « Aile » de la 0.8.1 doit être conçu d'emblée pour N surfaces portantes, sinon il serait refait ; c'est le nouveau jalon 0.8.0. (2) **L'allemand passe après la 0.8.7** : la refonte de l'UI et le fuselage réécrivent la plupart des textes. (3) **La phase 8 (portabilité XFoil) est absorbée par la 0.8.5** ; son spike (go / no-go flexfoil) démarre dès la 0.7, parce que son repli *est* la phase 8.

## V0.7 — Solder l'IMPROVEMENT_PLAN

**Objectif :** plus aucune ligne ouverte dans le tableau d'état de l'IMPROVEMENT_PLAN, sauf ce qui est explicitement déplacé.

| Étape | Contenu | Vérification | Ordre | État |
|-------|---------|--------------|-------|---|
| 7.0 | **Faire compter les tests FreeCAD en CI :** un job CI qui installe un FreeCAD 26.x épinglé (le paquet de la distribution est trop ancien : AppImage ou conda, à vérifier) et lance les tests `freecadcmd` avec `QT_QPA_PLATFORM=offscreen` ; `REQUIRE_FREECAD=1` transforme le `skipif` silencieux de `needs_freecad` en échec ; `verify_all.py` rendu indépendant du chemin (chemin en dur, ligne 17) ; chaque script jugé sur un marqueur explicite (`ALL OK`) **et** son code de retour, jamais le code seul (`freecadcmd` renvoie 0 sur une exception non rattrapée) | un contrôle volontairement cassé fait échouer le job ; le job échoue si FreeCAD est absent | d'abord | faite 2026-12-21 · `v0.7/7.0-ci-freecad`, `fix/ci-node24`, `fix/ci-module-path` |
| 7.1 | **Triage cavité et nacelle :** confirmer ou infirmer « la cavité semble cassée » (`tests/testCavity*.py` dans `freecadcmd` — leur sortie était non concluante le 21/12/2026 — puis dans l'interface avec l'exemple) ; même contrôle pour la nacelle (s'ouvre, s'édite, se recalcule) ; corriger la cause | les 4 scripts de cavité affichent leur résultat et passent ; cavité et nacelle utilisables depuis leurs commandes | d'abord | faite 2026-12-21 · `v0.7/7.1-cavity-nacelle` |
| 7.2 | **Phase 4 (reste) :** aller-retour ouvrir → recalculer → enregistrer → rouvrir pour Plane, Nacelle, SWPanel **et l'ancien `WPanel`** ; n'ajouter des propriétés dans `onDocumentRestored` que si l'aller-retour en révèle | `verify_all.py`, 0 objet invalide | après 7.1 (même code nacelle) | faite 2026-12-21 · `v0.7/7.1-cavity-nacelle` (nacelle), `v0.7/7.2-restore-roundtrip` (le reste) |
| 7.3 | **Retirer la dépendance à CurvedShapes** (≈ 1 à 1,5 jour) : copier `makeSurfaceSolid`, `makeFace`, `getNormal` dans `panelGeometry.py` (mention LGPL-2.1 conservée ; vérifier la compatibilité de licence), supprimer `updateRib` (code mort), retirer les gardes « addon absent » (`panelCommon`, `wpanelObject`, `wpanelCommand`, `wingCommand`, `wizardBuild`, `InitGui`), retirer `<depend>CurvedShapes</depend>` | baseline Hawker 12/12 identique, `verify_all.py`, un test qui simule l'absence de l'addon | avant 7.4 (même fichier) | faite 2026-12-21 · `v0.7/7.3-remove-curvedshapes` |
| 7.4 | **Liens robustes :** l'aile et les panneaux doivent survivre à un lien devenu `None` (nervure racine ou sketch de bord supprimé) sans planter FreeCAD ; veto en interface conservé pour la nervure racine (`onDelete` est un hook du ViewProvider : `freecadcmd` ne l'appelle jamais, les sketches natifs ne peuvent pas en porter) ; **suppression d'un panneau du milieu : cible = autorisée** (retirer le segment, renuméroter) — à confirmer | tests `freecadcmd` pour la partie données, un processus FreeCAD interface séparé pour le veto ; jamais dans la session interactive | après 7.3 | faite 2026-12-21 · `v0.7/7.4-robust-links` — vérifié en interface réelle le 2026-12-21 : supprimer, Annuler et Rétablir fonctionnent depuis la 7.4.1 |
| 7.4.1 | **Corriger le plantage au *Rétablir* après la fusion d'un panneau** (trouvé par la vérification en interface réelle du 21/12/2026, invisible pour les tests sans interface) : *Supprimer* un panneau du milieu → *Annuler* → *Rétablir* fait planter FreeCAD (SIGSEGV dans `App::Transaction::~Transaction()` appelé par `App::Document::redo` ; reproduit 2 fois sur 2 ; *Annuler* seul fonctionne ; supprimer le panneau **de bout** avec Annuler et Rétablir fonctionne ; deux témoins sans code d'aile — objets Python liés, objet supprimé dans `onDelete` — ne plantent pas). Isoler ce que la fusion change et que la suppression du bout ne change pas (`delGeometries` et contraintes coïncidentes du sketch, renumérotation de `Segment`, rattachement de `Base`, ordre de suppression des nervures, drapeaux `_suspended` / `_deleting`), puis corriger ; à défaut de séquence sûre, refuser la fusion dans l'interface (la fonction reste pour les scripts). D'ici là, **ne pas utiliser Rétablir après la suppression d'un panneau du milieu** | un scénario en interface réelle *Supprimer → Annuler → Rétablir* sur un panneau du milieu passe (le premier scénario de 7.10 peut le porter) et le document est identique après Rétablir | après 7.4 | faite 2026-12-21 · `v0.7/7.4.1-redo-crash` |
| 7.5 | **Mélange de profils (N1)** entre nervures d'emplanture et de saumon quand elles diffèrent | volumes et cordes inchangés si les profils sont égaux ; test analytique sur deux NACA | après 7.4 | faite 2026-12-22 · `v0.7/7.5-profile-blend` |
| 7.6 | **Enregistrer un profil en `.dat`** | aller-retour `.dat` | après 7.5 (même code profil) | faite 2026-12-22 · `v0.7/7.6-save-dat` |
| 7.7 | **Import UIUC** (optionnel, demande le réseau : PR séparée, peut être déplacée) | comportement hors ligne, cache | après 7.6 | | reportée 2026-12-22 : fin de plan, après la 0.8.7 (décision du mainteneur) |
| 7.8 | **`SlotOffset` :** trancher d'abord — il est documenté comme paramètre de plan de découpe, l'appliquer au modèle 3D change les volumes ; soit le garder comme sortie de plan de découpe, soit ajouter une option explicite « appliquer au 3D » | décision écrite, puis volumes vérifiés | indépendant | faite 2026-12-22 · `v0.7/7.8-slot-offset` |
| 7.9 | **Spike flexfoil** (ex-8.5.1) : licence, API, liaison Python (PyO3 / sous-processus / WASM), plateformes, installation dans le Python de FreeCAD ; go / no-go écrit ; **si no-go, la phase 8 revient** (build arm64 ou sous-processus vers un `xfoil` externe) | document de décision ; NACA 2412 calculé | indépendant | | reportée 2026-12-22 : fin de plan, après la 0.8.7 ; la 0.8.5 commence par elle (décision du mainteneur) |
| 7.10 | **Premier scénario GUI de bout en bout :** un scénario figé en script Python plus une fine couche *pilote* (intentions `open_rib_editor`, `set_thickness`, `apply`, `undo` : seul le pilote change quand la 0.8.1 refond l'UI) : instance FreeCAD dédiée → activer l'atelier → ouvrir une copie temporaire d'un exemple → double-cliquer une nervure → changer son épaisseur → appliquer → vérifier la nervure et l'aile recalculée → un seul Annuler restaure l'état initial. Widgets ciblés par `objectName` (**aucun n'existe aujourd'hui** : à ajouter sur l'éditeur de nervure), signaux ou états attendus avec délai maximal (pas de `sleep`), `QTest` pour les vrais clics. Le même script se lance de deux façons : par le pont MCP sur une instance **dédiée** (jamais la session du développeur) et en `FreeCAD script.py` sous écran virtuel pour la CI / les releases. Verdict = un résultat JSON structuré (étapes, réussite / échec, logs), une capture seulement en cas d'échec. Autour du scénario, deux couches : **(a) des skills dans le dépôt** (`skills/airplanedesign-<nom>/SKILL.md`, emplacement à confirmer) : consignes pour un client IA plus scripts figés `tests/freecad/scenarios/*.py` lancés avec `execute_python_file` ; chaque script affiche un marqueur explicite et renvoie un résultat JSON. **(b) Une façade d'automatisation** `airplanedesign/automation.py` : fonctions stables et versionnées qui renvoient du JSON (`create_wing(spec)`, `list_panels(wing)`, `set_rib_thickness(rib, mm, scope)`, `apply_planform(wing, shape, ribs)`, et `model_quantities(plane)` quand la 0.8.7 existera), sans Qt, testées dans `freecadcmd`. Skills et scénarios n'appellent que la façade, jamais les modules internes ; des tests de contrat figent ses signatures pour qu'une refactorisation ne les casse pas en silence | scénario vert ; un `objectName` faux ou une mauvaise épaisseur le fait échouer ; l'IA écrit et diagnostique, elle ne décide jamais du verdict | après 7.0, parallèle | faite 2026-12-22 · `v0.7/7.10-gui-scenario` |
| 7.11 | **Hygiène :** chercher la *valeur* de l'URL proxy et les fichiers `.env*` dans l'historique (`git log --all -- '*.env*'` ; chercher le nom `PROXY_URL` trouve toujours quelque chose), renouveler le secret si trouvé, aucune réécriture d'historique promise ; `package.xml`, CHANGELOG, tag 0.7.0 | CI verte (job FreeCAD de 7.0 compris) | dernière | | faite 2026-12-22 (étiquette 0.7.0 à créer quand la CI sera verte) · `v0.7/7.11-hygiene` |
| 7.12 | **Optionnel — point d'extension en amont pour `freecad-mcp-plus` :** le serveur n'a pas de moyen documenté d'ajouter des outils tiers (vérifié le 21/12/2026 sur son README et `AGENTS.md` ; le code source n'a pas été lu). Lire d'abord son enregistrement d'outils et son client de pont, puis proposer sur sa branche `dev` (MIT) un chargeur minimal de modules d'outils externes (point d'entrée Python ou répertoire donné par une variable d'environnement). Si accepté, livrer `airplanedesign_mcp` avec des outils typés (`airplane_create_wing`, …) qui enveloppent la façade de 7.10. Go / no-go écrit ; aucune autre étape n'en dépend | outils typés listés par le serveur et renvoyant le même JSON que la façade ; fonctionne en stdio | après 7.10, optionnelle | reportée 2026-12-22 (décision du mainteneur : après les étapes 0.8 qui exposent davantage) |

**Avancement (une branche par étape, `v0.7/<étape>-<nom>` ; `package.xml` est à 0.7.0 depuis le 21/12/2026) :** 7.0 faite sur `v0.7/7.0-ci-freecad` (tests jugés sur code de retour + marqueur, garde `REQUIRE_FREECAD=1`, `verify_all.py` indépendant du chemin, job CI `freecad` ; le job CI lui-même n'est pas prouvé tant qu'il n'a pas tourné sur GitHub). **Le premier run CI (FreeCAD 26.3.0 de conda-forge) a révélé deux choses :** le dépôt doit être installé comme addon FreeCAD (FreeCAD 26.3 bloque, à la restauration d'un document, l'import des modules qui ne viennent ni de FreeCAD ni d'un addon installé : `module not permitted: airPlaneRib` ; `-M` et un lien symbolique n'y font rien, une copie dans le dossier `Mod` utilisateur si — corrigé sur `fix/ci-module-path`, à confirmer par un nouveau run) et CurvedShapes manque (palliatif : cloné dans `Mod` par le job ; vrai correctif = étape 7.3, qui devrait maintenant venir juste après 7.0). **7.3 faite sur `v0.7/7.3-remove-curvedshapes`** (CurvedShapes retiré : `makeSurfaceSolid`, `makeFace`, `getNormal` copiées dans `panelGeometry.py`, aire et volume de la loft identiques à ceux de l'addon ; le clone de l'addon en CI disparaît). **8.0.2 faite sur `v0.8.0/8.0.2-symmetry`**. **8.0.1c faite sur `v0.8.0/8.0.1c-commands-in-frame`**. **8.0.1b faite sur `v0.8.0/8.0.1b-local-frame`**. **8.0.1a faite sur `v0.8.0/8.0.1a-role`**. **8.0.3 faite sur `v0.8.0/8.0.3-root-incidence`**. **8.0.6 faite sur `v0.8.0/8.0.6-surface-quantities`**. **8.0.0 faite sur `v0.8.0/8.0.0-spike`** (GO : un `App::Part` par surface, cinq conditions dans `docs/SPIKE_8.0.0_LOCAL_FRAME.md`). **7.11 faite sur `v0.7/7.11-hygiene`** (7.7 et 7.9 reportées en fin de plan). **7.10 faite sur `v0.7/7.10-gui-scenario`** (le premier scénario d'interface, `airplanedesign/automation.py` et le skill `airplanedesign-rib-thickness` ; `execute_python_file` n'est pas sûr par le pont, utiliser `execute_python`). **7.8 faite sur `v0.7/7.8-slot-offset`** (décision : une option explicite `ApplySlotOffset` du modèle 3D, désactivée par défaut ; il n'existe pas de plans de découpe à alimenter). **7.6 faite sur `v0.7/7.6-save-dat`** (*Enregistrer en .dat...* dans l'éditeur de nervure, dans un dossier propre à l'utilisateur). **7.5 faite sur `v0.7/7.5-profile-blend`** (les nervures entre la racine et le bout mélangent leurs profils ; neutre quand les profils sont égaux). **7.4 faite sur `v0.7/7.4-robust-links`** (un panneau du milieu ou le premier peut être supprimé : le suivant absorbe son envergure ; les liens cassés sont signalés, pas levés ; les nervures de structure sont protégées dans l'interface). **7.2 faite sur `v0.7/7.2-restore-roundtrip`** (voir le journal du plan d'amélioration). **7.1 faite sur `v0.7/7.1-cavity-nacelle` :** « la cavité semble cassée » était un contrôle de test périmé (ses 29 contrôles passent), mais **la nacelle était réellement cassée** (solide vide et invalide pour Lyon / Hoerner / Duhamel avec FreeCAD 26.3, panneau qui affichait Lyon et n'appliquait rien, `quit()` à l'annulation) : corrigée et testée ; la partie nacelle de 7.2 (`onDocumentRestored`) est faite avec. Les autres ne sont pas commencées.

**Déplacé :** miniatures de profils → 0.8.1 (UI) ; allemand et phase 3 de la localisation → 0.9.

**Critères de sortie :** `verify_all.py` et pytest verts **en CI, FreeCAD installé (l'absence de FreeCAD fait échouer le job)**, le premier scénario GUI vert, tous les exemples s'ouvrent, la cavité fonctionne, ni CurvedShapes ni Plot nécessaires pour les ailes, tableau d'état de l'IMPROVEMENT_PLAN à jour.

**Plot** n'est utilisé que par `xfoilSimulation` (`ribXfoil.py`) et disparaît avec XFoil en 0.8.5 : pas d'étape propre.

## V0.8.0 — Modèle multi-surfaces (aile, stabilisateur, dérive)

**Pourquoi d'abord.** Le moteur suppose une demi-aile horizontale : l'axe d'envergure est figé sur Y (`_leadingEdgeAt`, placement des nervures, vrillage autour de Y), les sketches de bord sont dans le plan XY, il n'y a pas de miroir (l'aile est une demi-aile, `SEMI_SPAN`), et nervures, panneaux et sketches ont des placements absolus qui ne suivent pas le placement de `Wing`. Une dérive verticale ne peut donc pas « réutiliser le moteur » : il lui faut un repère.

| Étape | Contenu | Vérification | État |
|-------|---------|--------------|---|
| 8.0.0 | **Spike (une demi-journée) : le repère local en `App::Part`.** Une aile avec ses nervures, un élément de structure, une cavité et un lien `Plane`, mis dans un conteneur, déplacés et tournés : tout suit-il, les liens restent-ils dans la portée, l'enregistrement / rechargement et l'annulation fonctionnent-ils ? Go / no-go écrit et liste de ce qui casse | note go / no-go dans `docs/`, script headless jetable gardé comme test du design retenu | faite 2026-12-22 · GO, voir `docs/SPIKE_8.0.0_LOCAL_FRAME.md` · `v0.8.0/8.0.0-spike` |
| 8.0.6 | **Grandeurs d'une surface** dans `core/` (sans FreeCAD) : surface, envergure, allongement, effilement, corde moyenne aérodynamique et sa position ; réutiliser ou retirer `WingLength`, `WingRootChoord`, `WingTipChoord` de `Wing` (jamais calculées) | références analytiques ; surface elliptique `π·c₀·b/4` dans la tolérance fixée par `MinTipChord` | faite 2026-12-23 · `v0.8.0/8.0.6-surface-quantities` |
| 8.0.3 | **Incidence :** propriété d'incidence à l'emplanture (aujourd'hui `_rootTwist` renvoie 0 pour le premier panneau) | test sur l'angle de nervure | faite 2026-12-23 · `v0.8.0/8.0.3-root-incidence` |
| 8.0.1a | **Rôle** (*aile*, *stabilisateur*, *dérive*) comme propriété de `Wing`, et **commande de migration** des anciens documents (une aile sans rôle est une *aile*), **sans changement de géométrie** | les 6 exemples gardent leurs volumes (baseline), l'enregistrement / rechargement garde le rôle | faite 2026-12-23 · `v0.8.0/8.0.1a-role` |
| 8.0.1b | **Repère local :** chaque surface dans son propre `App::Part` (le moteur reste sur un axe d'envergure Y local) ; la migration enveloppe une aile existante ; une ancienne aile non convertible (panneaux d'assistant, trous) reste en lecture seule. Dépend du go de la 8.0.0 | une aile déplacée / tournée garde ses nervures ; exemples inchangés (baseline) | faite 2026-12-23 · `v0.8.0/8.0.1b-local-frame` |
| 8.0.1c | **Chaque commande respecte le repère**, un test chacune : insertion, ajout, forme en plan, conversion, structure, cavité, assistant, éditeur de nervure ; un deuxième scénario GUI : déplacer une aile, vérifier ses nervures | un test headless par commande et le scénario GUI, dans une aile déplacée et tournée | faite 2026-12-23 · `v0.8.0/8.0.1c-commands-in-frame` |
| 8.0.2 | **Symétrie :** propriété `Symmetric` par surface et miroir de la demi-surface pour l'affichage et le calcul ; définir l'envergure `b` des formules (envergure **totale**) | volume miroir = 2 × demi ; test de surface elliptique avec le bon facteur | faite 2026-12-23 · `v0.8.0/8.0.2-symmetry` |
| 8.0.4 | **Exemples de stabilisateur et de dérive** construits en headless (empennage en T, dérive) | positions et cordes analytiques | à faire |
| 8.0.5 | **Données de `Plane` :** il a déjà `fuselageLength`, `fuselageHeight`, `fuselageWidth` et `_3viewsFile` (un groupe sans placement) : décider réutiliser / migrer / abandonner ; changer le type d'un objet est impossible dans `onDocumentRestored`, donc une commande de migration (peut se faire en parallèle : elle touche peu l'aile) | décision écrite ; anciens documents ouverts | à faire |

**Ordre d'exécution** (validé le 22/12/2026) : 8.0.0, 8.0.6, 8.0.3, 8.0.1a, 8.0.1b, 8.0.1c, 8.0.2, 8.0.4, 8.0.5. Une branche (`v0.8.0/<étape>-<nom>`) et une PR par étape ; chaque étape garde les 6 exemples à leurs volumes de baseline et un aller-retour enregistrer / recharger. Décision : le repère local est un `App::Part` par surface, sous réserve du go de la 8.0.0 ; le miroir est calculé, pas stocké.

**Risques.** Migration des documents existants ; le choix du placement touche toutes les commandes (insertion, ajout, forme en plan, conversion, structure). Les anciennes ailes non convertibles (panneaux d'assistant, trous) restent en lecture seule.

## V0.8.1 — Refonte de l'UI (aile, tronçons, nervures, structure, assistant)

**Décisions (21/12/2026) :**
- **Paradigme : un panneau « Aile » ancrable non modal + manipulation directe dans la vue 3D** (options 1 et 3 combinées). Le panneau est la source de vérité ; la vue 3D est une autre façon d'éditer les mêmes valeurs. *À comparer en 8.1.0 :* un panneau de tâches FreeCAD natif (`Gui.Control`) contre un dock libre.
- **Périmètre :** aile, tronçons, nervures, structure et assistant. Nacelle et cavité : seulement séparées dans la barre d'outils et le menu.
- **Validation :** maquettes et captures revues par le mainteneur avant chaque implémentation, puis tests GUI automatisés (`verify_all.py`).
- **Conçu pour N surfaces portantes** (aile, stabilisateur, dérive) grâce à la 0.8.0.

**Irritants :** navigation dans l'arbre ; saisie des paramètres ; édition par tronçon ; onglets de la fenêtre d'aile qui se déplacent et changent de taille ; pas d'icônes de barre d'outils pour ouvrir les dialogues et menu à réorganiser ; nacelle et cavité mélangées avec l'aile.

| Étape | Contenu | Vérification | Ordre | État |
|-------|---------|--------------|-------|---|
| 8.1.0 | **Audit, maquettes et spikes :** parcours d'usage comptés en clics (aile à 3 tronçons, changer le profil d'un tronçon, ajouter une nervure intermédiaire, poser un longeron) ; deux maquettes ; panneau de tâches contre dock ; **spike des poignées 3D (Coin3D), mutualisé avec le relevé à la souris de 8.3.3** (même API de sélection) : go / no-go écrit | le mainteneur valide maquettes et go / no-go | d'abord | à faire |
| 8.1.1 | **Barre d'outils et menu :** une icône par dialogue ; groupes **Aile**, **Nacelle**, **Cavité** ; menu réorganisé. Les éditeurs ne sont pas des commandes aujourd'hui : définir la règle de sélection (ce que fait chaque icône selon la sélection) | `test_initgui`, commandes enregistrées, captures | parallèle | à faire |
| 8.1.2 | **Correctif d'onglets** (taille fixe, onglets qui ne bougent plus) dans les dialogues actuels — **travail jetable** que remplace 8.1.5 : à ne faire que si la 8.1 risque de traîner | capture avant / après | optionnel | à faire |
| 8.1.3 | **Panneau Aile ancrable (squelette) :** liste des tronçons à gauche, détail à droite, non modal, lié à la sélection de l'arbre ; double-clic ouvre le bon tronçon / la bonne nervure ; arbre aux libellés lisibles et icônes. Doit gérer : un **observateur de document** (objets supprimés, fermeture, changement de document), **`live.reload()`** (un dock garderait les anciennes classes), **anciennes ailes non converties** (lecture seule avec message) | sélection ↔ panneau dans les deux sens | après 8.1.0 | à faire |
| 8.1.4 | **Édition par tronçon :** corde, envergure, flèche, dièdre, vrillage, profil, nervures intermédiaires ; *appliquer à toute l'aile* ; dupliquer / insérer / supprimer un tronçon (suppression du milieu issue de 7.4) ; aperçu en direct ; **regroupement d'annulation** (`_createRibs` crée et supprime des objets pendant le recompute : « un pas d'annulation par modification » demande une stratégie de transaction) | cordes analytiques ; annulation testée | après 8.1.3 | à faire |
| 8.1.5 | **Nervures et structure dans le panneau :** l'éditeur de nervure et l'onglet Structure deviennent des vues du même panneau ; miniatures de profils | checks nervure et structure repris | après 8.1.4 | à faire |
| 8.1.6 | **Poignées 3D** si 8.1.0 dit go (jonctions, cordes d'extrémité) ; sinon mise en évidence du tronçon sélectionné et édition dans le Sketcher | les poignées modifient les mêmes valeurs que le panneau | après 8.1.3 | à faire |
| 8.1.7 | **Assistant :** son tableau et le panneau partagent le même modèle de tronçons ; l'assistant crée l'aile puis ouvre le panneau | checks de l'assistant + parité | après 8.1.4 | à faire |
| 8.1.8 | **Tests GUI, captures, guides :** scénarios d'usage du dock (sélection ↔ panneau, édition par tronçon, annulation) ajoutés à la suite GUI réelle de 7.10 via le même pilote, convention `objectName` appliquée à chaque nouveau widget ; captures EN / FR ; `USER_GUIDE.md` et `.fr.md` | scénarios verts ; liens vérifiés | dernière | à faire |

**Risques.** Poignées Coin3D (d'où le spike) ; un dock doit survivre à la fermeture du document et à la restauration de session ; `live.reload` ne couvre pas les nouvelles icônes ni entrées de menu (redémarrer FreeCAD) ; tous les textes bougent, le catalogue français est refait à la fin (`update_translations.py --check`).

**Encore ouvert :** faut-il faire disparaître tous les dialogues modaux ? ambition des poignées ; garder l'ancien éditeur d'aile quelques versions en secours ?

## V0.8.3 — Plans 3 vues en calque et échelle

**Objectif :** construire les surfaces portantes d'un modèle réel à partir de ses plans (dessus, face, côté) posés en calque.

| Étape | Contenu | Vérification | État |
|-------|---------|--------------|---|
| 8.3.1 | **Calques d'images :** une image par vue, plan de projection orienté, transparence, verrouillage, groupe « Plans » dans l'arbre. *À vérifier :* `Image::ImagePlane` de FreeCAD embarque probablement l'image dans le `.FCStd` au lieu de garder un chemin, et le PDF n'est probablement pas pris en charge (conversion à l'import) | document enregistré / rouvert avec images | à faire |
| 8.3.2 | **Échelle :** étalonnage par deux points et une longueur connue (envergure, longueur de fuselage), facteur par vue, vérification croisée entre vues avec écart affiché | image synthétique de dimensions connues | à faire |
| 8.3.3 | **Relevé sur le calque :** cliquer les points (emplanture, jonctions, saumon, bords d'attaque et de fuite) pour remplir le tableau de l'assistant de l'**aile, du stabilisateur et de la dérive** (surfaces de la 0.8.0) ; réutilise l'API de sélection validée en 8.1.0 | aile relevée comparée à des cotes connues | à faire |
| 8.3.4 | **Échelle du modèle :** commande « mettre le modèle à l'échelle » (maquette 1:n), cohérente avec épaisseurs de nervures et fentes | un modèle redimensionné garde ses rapports | à faire |
| 8.3.5 | **Exemple et guide :** un avion (aile + stabilisateur + dérive) construit sur trois vues | document d'exemple + tutoriel | à faire |

**Ouvert :** formats d'image (PNG / JPG / PDF / SVG) ; origine du modèle (nez ? bord d'attaque de l'emplanture ?) ; une image multi-vues ou trois fichiers.

## V0.8.5 — Remplacer XFoil par flexfoil (Rust)

**Faits.** `libxfoil.dylib` est x86_64 seulement. Seul l'éditeur de nervure appelle XFoil (`ribEditor.py:358` → `ribXfoil.py`), et `xfoilSimulation` calcule **un seul point** (alpha 0, trois Reynolds), pas une polaire. **Aucun test XFoil ne tourne dans pytest ni en CI** : il n'existe donc aucune référence. `airplanedesign/xfoil/` est en GPL-3 dans un workbench LGPL-2.1 : le retirer règle aussi cette incohérence. Rien n'est supposé sur flexfoil avant le spike (7.9).

| Étape | Contenu | Vérification | État |
|-------|---------|--------------|---|
| 8.5.1 | *(7.9 reportée ici)* spike et go / no-go | document de décision | à faire |
| 8.5.2 | **Abstraction `analysis/` :** interface `Analyzer` (vraie polaire sur alpha, Cl / Cd / Cm, Reynolds, Mach) ; écrire d'abord un **test de caractérisation du XFoil actuel** (il manque) | nouveaux tests, comportement enregistré | à faire |
| 8.5.3 | **Backend flexfoil** derrière l'interface ; chargement paresseux, message clair s'il manque | polaire d'un profil de référence | à faire |
| 8.5.4 | **Parité** contre une référence qui existe : un exécutable `xfoil` externe ou des polaires publiées (pas la bibliothèque x86_64, qui ne tourne pas sur arm64) ; écarts et tolérances documentés | tableau d'écarts dans `docs/baseline/` | à faire |
| 8.5.5 | **Distribution :** roues ou binaires par plateforme, ou installation à la demande (l'Addon Manager n'installe pas de roues) ; comportement hors ligne ; `package.xml` | testé sur macOS arm64 et une autre plateforme | à faire |
| 8.5.6 | **Retrait de XFoil :** supprimer `libxfoil.dylib`, `airplanedesign/xfoil/` et le code mort ; bouton de l'éditeur de nervure branché sur `Analyzer` (demande l'éditeur refondu de la 0.8.1) | plus aucune référence à `libxfoil` ; `verify_all.py` vert | à faire |

**Risques.** Distribuer un binaire Rust dans un workbench FreeCAD ; les résultats ne seront pas ceux de XFoil (décider l'écart acceptable *avant* de le retirer) ; si le spike est négatif, repli sur la phase 8.

## V0.8.7 — Fuselage et recalcul des grandeurs du modèle

| Étape | Contenu | Vérification | État |
|-------|---------|--------------|---|
| 8.7.1 | **Fuselage :** sections par stations (rond, ellipse, rectangle arrondi, section `.dat`), loft, tableau de stations ou sketch ; repère commun avec le plan et les surfaces de la 0.8.0 ; réutiliser ou migrer les propriétés de `Plane` décidées en 8.0.5 | volume et surface mouillée contre des formes analytiques | à faire |
| 8.7.2 | **Intégration au plan :** position de l'aile (haute, médiane, basse), incidence (0.8.0), dièdre, empennage sur le fuselage ; raccords aile ↔ fuselage | exemple d'avion complet | à faire |
| 8.7.3 | **Grandeurs du modèle** (liste ci-dessous), construites sur les fonctions d'une surface de 8.0.6 | tests analytiques | à faire |
| 8.7.4 | **Recalcul en cascade :** toute modification (corde, tronçon, échelle, fuselage) met à jour les grandeurs ; tableau dans le panneau Plan ; export CSV | un paramètre modifié → grandeurs changées, rien « touché » | à faire |
| 8.7.5 | **Exemple, guide, captures** | liens vérifiés | à faire |

**Grandeurs proposées (à valider) :** surface alaire, envergure totale, allongement, corde moyenne aérodynamique et position, effilement, surfaces et volumes du stabilisateur et de la dérive, coefficients de volume d'empennage, longueur, volume et surface mouillée du fuselage, foyer approché ; avec une masse saisie : charge alaire et centre de gravité (masses ponctuelles ou densité : à définir). *À trancher :* jusqu'où aller en aérodynamique (la polaire de la 0.8.5 peut alimenter une portance estimée) et la précision attendue.

**Risques.** Le recalcul en cascade ralentit les documents lourds → à la demande ou en cache ; les booléens aile ↔ fuselage sont fragiles.

## V0.9 (proposé) — Localisation complète

Allemand ; phase 3 de la localisation (messages de `core/profile`, `wizardBuild`, forme en plan, anciens panneaux) ; vérification des menus après redémarrage ; captures FR / DE. À la fin, pour ne traduire qu'une fois.

## Règles transverses

- Chaque étape est vérifiée dans FreeCAD (`tests/freecad/verify_all.py`, `headless_*.py`) et par pytest, puis commitée ; les tests destructifs ne tournent que dans `freecadcmd`.
- **Trois niveaux de test** (l'IA aide à écrire et diagnostiquer les tests, elle ne décide jamais du verdict ni de l'endroit où cliquer) : (1) pytest sans FreeCAD — calculs, validation des données, imports — à chaque PR ; (2) `freecadcmd` + Qt hors écran — formulaires, boutons, signaux, validation, recompute — à chaque PR, dans un job CI qui installe FreeCAD et échoue s'il est absent ; (3) vrai FreeCAD GUI, piloté par le pont MCP ou `FreeCAD script.py` sur une instance dédiée — activation de l'atelier, menus, double-clic dans l'arbre, synchronisation sélection ↔ dock, interaction 3D — une petite suite, avant les releases. Tester le vrai parcours sans dépendre des pixels : commandes par identifiant, widgets par `objectName`, `QTest` pour les vrais clics, attentes sur un signal ou un état avec délai maximal, vérifier l'interface et le document (ex. après *Appliquer* : corde changée, aile recalculée, un seul *Annuler* restaure l'état). Captures pour les échecs et la revue visuelle seulement.
- Les documents existants continuent de s'ouvrir : `onDocumentRestored`, façades et alias conservés ; les migrations sont des commandes explicites.
- **Les tests et le plan suivent chaque modification :** chaque ligne d'étape porte son état et sa date (*à faire*, *en cours*, *faite AAAA-MM-JJ · branche*), mis à jour dans la même PR que l'étape ; après chaque modification (étape, correctif ou refactorisation), les tests sont construits ou corrigés *dans la même PR* — un nouveau test pour un nouveau comportement, un test corrigé ou retiré quand le comportement change volontairement, jamais un test laissé rouge ou ignoré pour passer — et les plans sont mis à jour avant de fermer la PR : le tableau d'état et le journal d'exécution de [IMPROVEMENT_PLAN.md](IMPROVEMENT_PLAN.md), cette roadmap (état des étapes, décisions prises, risques rencontrés), le plan du jalon dans `docs/` et le CHANGELOG. Une étape n'est terminée que lorsque ses tests passent et que les plans le disent.
- **Le serveur MCP de FreeCAD fait partie du processus de développement et de test**, sur une **instance FreeCAD dédiée** (jamais la session de travail du mainteneur — fermer un document ou purger les modules dans celle-ci a déjà coûté un document) : (1) *pendant le développement* — exécuter un changement dans la vraie interface (`execute_python_file`, `gui_run_command`, `gui_state`), lire la vue rapport (`get_console_log`), vérifier le document (`validate_document`), prendre des captures (`get_screenshot`) pour la revue visuelle ; (2) *comme niveau 3 de la pyramide de tests* — lancer les scénarios figés de 7.10 et recueillir leur résultat structuré. Règles : les scripts renvoient un marqueur explicite et un résultat JSON (le code de sortie d'un appel d'outil ne prouve rien) ; les tests destructifs (suppression de nervures ou de sketches, tout ce qui peut planter FreeCAD) restent dans `freecadcmd` ; les dialogues modaux se pilotent avec le motif déjà utilisé (`gui_run_command` avec un minuteur, consigné dans le journal du plan) ; ce qui est trouvé à la main via MCP et mérite d'être gardé devient un scénario ou un test dans la même PR. Vérifier d'abord le serveur installé (`get_mcp_server_environment`) : celui utilisé en développement expose des outils `draft_*` et `spreadsheet_*` que le README public ne liste pas, c'est donc peut-être une autre version ou un fork. Le mode souris et l'enregistrement vidéo du pilote d'interface sont réservés à Linux ; sur macOS, seul le mode Qt par défaut existe. FreeCAD demande une permission avant d'exécuter du code écrit par l'IA : la CI sans surveillance utilise `FreeCAD script.py`, pas le pont MCP.
- **Version et date de `package.xml` à chaque nouvelle version :** les balises `<version>` et `<date>` sont modifiées ensemble, dans la PR qui ouvre la version (le numéro suit la roadmap : 0.7.0, 0.8.1, 0.8.3…; la date est celle du travail, remise au jour de la sortie quand la version est taguée), et le titre le plus récent du CHANGELOG porte le même numéro (`tests/test_package_version.py` vérifie que les deux concordent et que la date est valide). Le gestionnaire d'extensions affiche ces deux balises : une version non incrémentée n'est pas proposée comme mise à jour.
- Redémarrer FreeCAD après tout changement de commande, d'icône ou de menu.
- Une branche par jalon (`feature/v0.7`, `feature/multi-surface`, `feature/ui-reshape`…), tag à la sortie, CHANGELOG bilingue.

## Décisions à confirmer

1. L'ordre et les dépendances, dont le nouveau jalon 0.8.0, l'allemand en 0.9 et la phase 8 absorbée par la 0.8.5.
2. Contenu de la 0.7, notamment la suppression d'un panneau du milieu autorisée (7.4), `SlotOffset` (7.8), l'import UIUC optionnel (7.7).
3. 8.0.1 : conteneur (`App::Part`) ou placement propagé.
4. Panneau de tâches ou dock libre (8.1.0) ; ambition des poignées 3D.
5. Grandeurs du modèle et niveau d'aérodynamique (8.7.3).
6. Formats de calque et origine du modèle (0.8.3).
7. CI pour FreeCAD (7.0) : runner GitHub avec AppImage / conda épinglé, ou runner macOS auto-hébergé ; et la suite GUI réelle (7.10) à chaque PR ou seulement avant les releases.
8. Emplacement et format des skills (7.10), et choix entre poursuivre le point d'extension en amont (7.12) ou garder seulement la façade.
