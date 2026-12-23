# Localisation plan: French, English, German / Plan de localisation : français, anglais, allemand

*Status (2026-12-21): French and English started. Phases 0, 1 and 2 are done and the French catalog is complete for them (372 messages); phase 3 (error and validation messages) and German are not done. English is the language of the code. Decisions taken by default, as recommended: code in English, our own extractor, English as the fallback; the German reviewer question (8.1) is still open. English first, version française plus bas.*

### Progress

| Phase | State |
|---|---|
| 0 Infrastructure | **done**: `airplanedesign/i18n.py`, loader fixed in `InitGui.py` (`addLanguagePath(<translations folder>)` + `updateLocale()`), `scripts/i18n/update_translations.py` (extract, merge, `lrelease`), `tests/test_i18n.py` (16 tests: extractor, catalog complete and in step with the code, `.qm` identical to the compiled `.ts`, every enumeration value marked, no bare text in the dialogs) |
| 1 The new dialogs | **done**: wizard, rib editor, wing editor, structure panel and its field labels, property form (enumeration values shown translated and stored in English) |
| 2 Commands, menus, older panels | **done for the commands** (each command text and tooltip uses the command name as context, which is what FreeCAD translates with) and for the old `.ui` forms; the menu and toolbar names are not translated |
| 3 Messages | **not done**: `core/profile.py`, `wizardBuild.WizardError`, `wizardtable`, planform errors, the message boxes of the older panels, the rib creation dialog and the cavity dialog still show English text |
| 4 French | **done for everything marked** (366 + 6 messages, none unfinished); German not started |
| 5 Optional | not started: the property descriptions of the structure modules (spar, comb, key: about 44), the tutorials |

Known limits: the old `dialog.ui` has French source text, so in English it still shows French; the default name of a new wing (`Wing`) is not translated; FreeCAD builds menus at startup, so a language change needs a restart (the French menus have not been checked yet: restart FreeCAD in French and look at the *Airplane Design* menu).

## 1. State of play

| What | Today |
|---|---|
| `translations/` | `AirPlaneDesign_fr.ts` and `_en.ts`: 45 messages each, all from the old `.ui` files (`resources/*.ui`); 17 of the French ones are `unfinished`; `_en.qm` is empty (16 bytes). **No German.** |
| Loading | `InitGui.py` calls `FreeCADGui.addLanguagePath(":/translations")`: a Qt resource path, but there is **no `.qrc`** and no compiled resource, so **no translation is ever loaded**. |
| Strings in the code | About 110 widget texts found by a simple scan; about 200 sentences and labels in the eight main UI modules (wing wizard, rib editor, wing editor, structure panel, property form, profile validation, wizard build, table copy); 73 `raise ...Error("...")` messages; 14 message boxes; 141 property descriptions (Property view tooltips); 8 enumeration value lists; 77 console messages (developer log). **Estimate: 500 to 650 strings**, to be measured exactly in phase 0. |
| Already translatable | 107 call sites use `translate()` / `QT_TRANSLATE_NOOP` (commands, old panels, some object properties). |
| **Not translatable** | All the dialogs written in phases 12 to 14 (wizard 33 texts, rib editor 27, wing editor 18, structure panel and its field labels 67, property form): they hold plain English text. |
| Tools on this machine | `lrelease` and `lupdate` (Homebrew Qt 6). Qt's `lupdate` does **not** read Python. FreeCAD's bundle has `pyside6-rcc` but no `lupdate` / `lrelease`. |

## 2. Goals and non-goals

* Every text a user reads in the workbench is available in **French, English and German**, following FreeCAD's language setting (*Preferences → General → Language*); any other language shows English.
* English stays the source language of the code (what the code says is what English users see, with or without any catalog).
* Non-goals (kept in English): the Python console log (`Console.Print*`), docstrings, internal identifiers, **FreeCAD property names and stored enumeration values** (documents must open the same in every language).

## 3. Approach

### 3.1 Mechanism: Qt catalogs (`.ts` → `.qm`), the standard of FreeCAD

* One catalog per language: `translations/AirPlaneDesign_fr.ts`, `AirPlaneDesign_de.ts` (English needs none: the source text is English; `_en` is dropped or kept as an empty reference). The compiled `.qm` files are **committed**, so users and the Addon Manager need no tool.
* **Fix the loader**: `FreeCADGui.addLanguagePath(<folder of translations>)` (a plain path, no `.qrc`) then `FreeCADGui.updateLocale()`, so FreeCAD loads `AirPlaneDesign_<lang>.qm` for its current language.
* A tiny module `airplanedesign/i18n.py` exposes `translate(context, text)` (name recognised by the extractors) and `QT_TRANSLATE_NOOP`. It calls `QCoreApplication.translate` when Qt is there and returns the text unchanged otherwise, so the pure-Python `core/` modules and `pytest` keep working without Qt.

### 3.2 Marking the strings

* Widgets and messages: `translate("WingWizard", "Create")` at the moment the widget is made (so a dialog follows the language at each opening).
* Module-level tables (`COLUMNS`, `TOOLTIPS`, `SPECS` of the structure panel, `SHAPES`, `ELLIPTIC_SHAPES`...): `QT_TRANSLATE_NOOP("WingWizard", "...")` in the table, `translate(...)` where it is displayed.
* One **context per dialog or module** (`WingWizard`, `RibEditor`, `WingEditor`, `StructurePanel`, `PropertyForm`, `ProfileCheck`, `WizardBuild`, `Commands`...) so the same word can be translated differently where the sense differs.
* **No sentence built by concatenation and no f-string of a sentence**: the translator gets the whole sentence with placeholders (`"%s is not a number"`), the code formats after translating. Plurals use `%n`.
* HTML in labels (`<b>...</b>`) stays inside the translated text, translators keep the tags.
* **Enumerations**: stored values (`perpendicular`, `leading_edge`, `meanline`, `top`, `bottom`...) stay identifiers in the document; the dialogs show a translated label and keep the value as item data (`PropertyForm`, the wizard combos).
* The old `.ui` files keep their own catalog entries (the extractor reads them).

### 3.3 Tooling (developer side only)

`scripts/i18n/update_translations.py`: extracts the strings from the Python code and the `.ui` files, **merges** them into `AirPlaneDesign_fr.ts` / `_de.ts` (keeping existing translations, marking new ones `unfinished`, dropping obsolete ones), and compiles the `.qm` with `lrelease`. Extraction with `pyside6-lupdate` (`pip install PySide6-Essentials`) **or** a small AST-based extractor of our own (about 100 lines, no dependency, tested): the proposal is our own extractor, because Qt's `lupdate` does not read Python and the FreeCAD bundle has neither tool.

### 3.4 Language change

FreeCAD applies the language at startup: menus and toolbars follow after a restart; the dialogs, which are built on opening, follow at their next opening. For development, `live.reload()` is extended with `FreeCADGui.updateLocale()`.

## 4. Quality

* **Glossary first** (section 6): the aeromodelling words are agreed before any translation, in `docs/I18N_GLOSSARY.md`, because most of the German and French wording is vocabulary, not grammar.
* **Tests** (pytest, no GUI): every message of `fr` and `de` is `finished`; placeholders (`%s`, `%d`, `%1`, `%n`) are the same in source and translation; no key in a catalog the code does not use (and no marked string missing from the catalog); the `.qm` files are up to date with the `.ts` files.
* **Lint test**: an AST check that no widget text in the UI modules is a bare string (a small allow list for symbols and units).
* **Pseudo-locale** (`xx`, text shown as `[!! Span !!]`, 40 % longer): generated, loaded in the GUI check to find untranslated texts and truncated layouts before real German arrives (German is about 30 % longer than English).
* **GUI checks** (`verify_all.py`): load `fr` then `de`, open each dialog, check a sentinel text per dialog (tab names, buttons) and that no source English remains; screenshots of the three languages for the tutorials.

## 5. Phases (each ends with tests, a GUI check in `de` and `fr`, and a commit)

| Phase | Content | Size |
|---|---|---|
| **0 Infrastructure** | `i18n.py`, loader fix, `update_translations.py`, extraction of the exact count, glossary, empty `fr` / `de` catalogs, pseudo-locale, tests above | small |
| **1 The new dialogs** | wizard, rib editor, wing editor, structure panel (with its field labels), property form, enum display | the largest (about 200 strings) |
| **2 Commands, menus, older panels** | all `MenuText` / `ToolTip` (context per command), workbench name, `.ui` files, plane, nacelle, cavity, profile chooser, rib creation | medium |
| **3 Messages** | validation and error messages shown to the user (`core/profile`, `wizardBuild`, `wizardtable`, `QMessageBox` texts), pure-Python modules through `i18n.translate` | medium |
| **4 French and German** | translation of everything, French reviewed by the maintainer, German reviewed (section 8, question 1) | medium |
| **5 Optional** | the 141 property descriptions (Property view) with `QT_TRANSLATE_NOOP("App::Property", ...)`; the tutorials in French and German (`docs/fr`, `docs/de`); localized screenshots | to be decided |

## 6. Glossary: first draft for the maintainer to correct

| English | Français | Deutsch |
|---|---|---|
| wing / half-wing / panel | aile / demi-aile / tronçon | Flügel / Halbflügel / Flügelabschnitt |
| rib | nervure | Rippe |
| spar (strip / tube) | longeron (plat / tube) | Holm (Leiste / Rohr) |
| wing key / sleeve | clé d'aile / fourreau | Flächenverbinder (Steckung) / Hülse |
| comb / web / slot / notch / teeth | peigne / âme / fente / encoche / dents | Rippenkamm / Steg / Schlitz / Aussparung / Zähne |
| span / semi-span | envergure / demi-envergure | Spannweite / Halbspannweite |
| chord / root / tip | corde / emplanture / bout d'aile | Profiltiefe / Flügelwurzel / Flügelspitze |
| leading / trailing edge | bord d'attaque / bord de fuite | Nasenleiste (Vorderkante) / Endleiste (Hinterkante) |
| sweep / dihedral / twist (washout) | flèche / dièdre / vrillage | Pfeilung / V-Form / Schränkung |
| planform / elliptic | forme en plan / elliptique | Grundriss / elliptisch |
| profile (airfoil) / thickness / camber | profil / épaisseur / cambrure | Profil / Dicke / Wölbung |
| mean line / upper / lower surface | ligne moyenne / extrados / intrados | Skelettlinie / Oberseite / Unterseite |
| skin / cavity (hollow) | peau / évidement | Beplankung / Hohlraum |
| perpendicular / flush | perpendiculaire / à fleur | senkrecht / bündig |
| clearance / offset | jeu / décalage | Spiel / Versatz |
| plane / fuselage | avion / fuselage | Flugzeug / Rumpf |

## 7. Risks

* **Volume**: 500 to 650 strings; German and French drafts by an assistant are a first pass, they need a native review (German: aeromodelling vocabulary).
* **Layout**: German texts are longer; the dialogs have fixed-width buttons and tables, so phase 1 includes a layout pass.
* **Behaviour regressions**: marking strings touches every dialog; the existing GUI checks (25 to 29) are the safety net and are run in English, `fr`, `de` and pseudo-locale.
* **Documents**: nothing stored changes (property names and enumeration values stay English), so a document made in one language opens in every other.

## 8. Decisions needed from the maintainer

1. **German reviewer**: who validates the German? Without one, German ships as a draft flagged *unfinished* until reviewed.
2. **Source language of the code**: keep English (recommended) or switch to French.
3. **Scope**: dialogs, menus and messages first (phases 0 to 4). Include the property descriptions and the French and German tutorials (phase 5) now or later?
4. **Extractor**: our own small AST extractor (recommended, no dependency) or `pyside6-lupdate` as a development dependency?
5. **Fallback**: a FreeCAD language other than fr, de, en shows English. OK?
6. **Glossary**: please correct section 6 before the translation phase.

---

# Version française

*Statut : proposition, rien d'implémenté, en attente des décisions du mainteneur (section 8).*

## 1. État des lieux

* `translations/` : `AirPlaneDesign_fr.ts` et `_en.ts`, 45 messages chacun, tous issus des anciens `.ui` (17 français `unfinished`, `_en.qm` vide). **Pas d'allemand.**
* **Aucune traduction n'est jamais chargée** : `InitGui.py` pointe vers `:/translations`, une ressource Qt qui n'existe pas (pas de `.qrc`).
* Dans le code : environ 110 textes de widgets repérés, **environ 200 phrases et libellés dans les huit modules d'interface principaux**, 73 messages d'erreur, 14 boîtes de message, 141 descriptions de propriétés, 77 messages console (journal développeur). **Estimation : 500 à 650 textes**, mesurés exactement en phase 0.
* **Les dialogues des phases 12 à 14 (assistant, éditeurs de nervure et d'aile, panneau de structure, formulaire de propriétés) ne sont pas traduisibles** : texte anglais écrit en dur.
* Outils : `lrelease` et `lupdate` (Homebrew) ; le `lupdate` de Qt ne lit pas le Python ; le paquet FreeCAD n'a ni l'un ni l'autre.

## 2. Objectifs

Tout texte lu par l'utilisateur existe en français, anglais et allemand, selon la langue de FreeCAD ; une autre langue affiche l'anglais. L'anglais reste la langue source du code. Hors périmètre : journal console, docstrings, identifiants, **noms de propriétés FreeCAD et valeurs d'énumération enregistrées** (un document s'ouvre à l'identique dans toutes les langues).

## 3. Approche

1. **Catalogues Qt** (`.ts` → `.qm`), le standard de FreeCAD : `AirPlaneDesign_fr.ts`, `_de.ts` ; les `.qm` compilés sont **versionnés** (aucun outil côté utilisateur).
2. **Corriger le chargement** : `addLanguagePath(<dossier translations>)` puis `updateLocale()`.
3. **Module `airplanedesign/i18n.py`** : `translate(contexte, texte)` et `QT_TRANSLATE_NOOP` ; repli sur le texte d'origine sans Qt, pour que `core/` et `pytest` fonctionnent.
4. **Marquage** : un contexte par dialogue ou module ; aucune phrase construite par concaténation ni f-string (phrases entières avec marqueurs `%s`, formatage après traduction, pluriels `%n`) ; tables au niveau du module avec `QT_TRANSLATE_NOOP`, traduites à l'affichage.
5. **Énumérations** : la valeur stockée reste un identifiant, le dialogue affiche un libellé traduit et garde la valeur en donnée.
6. **Outil de développement** `scripts/i18n/update_translations.py` : extrait, **fusionne** dans les `.ts` (conserve l'existant, marque les nouveautés `unfinished`, retire l'obsolète), compile avec `lrelease`. Proposition : notre propre extracteur AST (environ 100 lignes, sans dépendance, testé).
7. **Changement de langue** : au redémarrage de FreeCAD pour les menus ; à la prochaine ouverture pour les dialogues.

## 4. Qualité

Glossaire validé **avant** de traduire (`docs/I18N_GLOSSARY.md`). Tests pytest : tout est `finished`, marqueurs identiques entre source et traduction, catalogue cohérent avec le code, `.qm` à jour. Test de lint : aucun texte de widget en chaîne brute. **Pseudo-locale** (`[!! Span !!]`, 40 % plus long) pour repérer textes non traduits et mises en page tronquées (l'allemand est environ 30 % plus long). Contrôles GUI en `fr`, `de` et pseudo-locale pour chaque dialogue.

## 5. Phases (chacune finit par des tests, un contrôle GUI en `de` et `fr`, un commit)

0 Infrastructure (petite) · 1 Les nouveaux dialogues (la plus grosse, environ 200 textes) · 2 Commandes, menus, anciens panneaux et `.ui` · 3 Messages d'erreur et de validation · 4 Traductions française et allemande relues · 5 Optionnel : descriptions de propriétés (Property view), tutoriels en français et allemand.

## 6. Glossaire

Voir le tableau de la version anglaise (section 6) : premier jet à corriger par le mainteneur avant la phase 4.

## 7. Risques

Volume (500 à 650 textes, brouillons à relire par un locuteur natif, surtout le vocabulaire aéromodélisme allemand) ; mise en page (textes allemands plus longs) ; régressions (les contrôles GUI 25 à 29 sont le filet de sécurité) ; documents inchangés (noms de propriétés et valeurs d'énumération restent en anglais).

## 8. Décisions à prendre

1. **Qui relit l'allemand ?** Sinon il reste « brouillon » (`unfinished`) jusqu'à relecture.
2. **Langue source du code** : anglais (recommandé) ou français.
3. **Périmètre** : dialogues, menus et messages d'abord (phases 0 à 4) ; descriptions de propriétés et tutoriels FR/DE (phase 5) maintenant ou plus tard ?
4. **Extracteur** : le nôtre (recommandé) ou `pyside6-lupdate` en dépendance de développement ?
5. **Repli** : une langue autre que fr, de, en affiche l'anglais. D'accord ?
6. **Glossaire** : à corriger avant la phase de traduction.
