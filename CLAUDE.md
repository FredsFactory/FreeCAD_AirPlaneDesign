# AirPlaneDesign — project rules / règles du projet

## Every feature has an API / Toute fonctionnalité a une API

Whatever the workbench can do from its interface, a script must be able to do through `airplanedesign/automation.py`. A feature is
finished only when its facade function is there.
Tout ce que l'atelier fait depuis son interface, un script doit pouvoir le faire par `airplanedesign/automation.py`. Une
fonctionnalité n'est terminée que lorsque sa fonction de façade existe.

A facade function / Une fonction de façade :

- takes names and plain values, returns a JSON `dict` with `"ok"`, never raises; no Qt / reçoit des noms et des valeurs simples,
  rend un `dict` JSON avec `"ok"`, ne lève jamais d'exception ; sans Qt ;
- is one undo step, and leaves nothing half applied when refused / fait une seule étape d'annulation, et ne laisse rien à moitié
  fait quand elle refuse ;
- is listed in `__all__`, pinned in `tests/test_automation_contract.py`, checked on a real document in
  `tests/freecad/headless_automation.py` / est listée, figée par le test de contrat et vérifiée sur un vrai document ;
- changes `API_VERSION` only when an existing name, parameter or result key changes / ne change `API_VERSION` que si l'existant
  change.

`tests/test_automation_coverage.py` enforces it: a new command or a new operation on the model fails the tests until it is declared
there with the functions that cover it. `TODO` is the list of what is still missing: do not add to it for a new feature without the
maintainer's agreement.
`tests/test_automation_coverage.py` la fait respecter : une nouvelle commande ou opération sur le modèle fait échouer les tests tant
qu'elle n'y est pas déclarée. `TODO` est la liste de ce qui manque encore : ne pas y ajouter une nouvelle fonctionnalité sans l'accord
du mainteneur.

## The prompt skeleton follows the roadmap / Le squelette de prompt suit la feuille de route

`docs/AIRCRAFT_PROMPT.md` and `.fr.md` are updated with each feature: what to describe, its line in the skeleton, its function, and
what is still not possible. `tests/test_aircraft_prompt.py` checks that every function of the API is named.
`docs/AIRCRAFT_PROMPT.md` et `.fr.md` sont mis à jour à chaque fonctionnalité : l'élément à décrire, sa ligne dans le squelette, sa
fonction, et ce qui n'est pas encore possible. `tests/test_aircraft_prompt.py` vérifie que chaque fonction de l'API y est citée.
