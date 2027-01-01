# Scripts Directory

Ce répertoire contient tous les scripts utilitaires, de développement et de test pour le workbench AirPlaneDesign.

## Structure

```
scripts/
├── __init__.py                 # Package principal
├── task_runner.py              # Lanceur en ligne de commande
├── utils.py                    # Utilitaires d'accès rapide
├── README.md                   # Cette documentation
├── development/                # Scripts de développement
│   ├── __init__.py
│   ├── reload_workbench.py     # Rechargement à chaud du workbench
│   ├── reload_commands.py      # Commandes UI pour rechargement
│   ├── keyboard_shortcuts.py   # Configuration raccourcis clavier
│   ├── install_debugpy.sh      # Installation du débogueur
│   ├── create_reload_icons.py  # Création icônes pour rechargement
│   ├── demo_*.py               # Scripts de démonstration
│   ├── setup_*.py/sh           # Scripts de configuration
│   └── migrate_imports.sh      # Migration des imports
├── testing/                    # Scripts de test et debug
│   ├── __init__.py
│   ├── icons/debug_icon_paths.py # Vérification chemins d'icônes
│   └── test_autocompletion.py  # Test de l'autocomplétion
└── docs/                       # Documentation détaillée
    ├── AUTOCOMPLETION_GUIDE.md # Guide autocomplétion
    ├── DEBUG_GUIDE.md          # Guide de debug
    └── MIGRATION_IMPORTS.md    # Guide migration imports
```

## Utilisation

Depuis la racine du dépôt, lancez `python3 -m scripts.task_runner help` pour afficher les tâches. Pour configurer le débogueur, voir le [guide de débogage](docs/DEBUG_GUIDE.md).

### Depuis la console FreeCAD

```python
# Accès rapide via utils.py
import scripts.utils as utils
utils.rl()                     # Recharger le workbench
utils.debug_icons()            # Debug des icônes
utils.help_scripts()           # Afficher l'aide

# Accès direct aux modules
from scripts.development import reload_workbench
reload_workbench.reload()

from scripts.testing.icons import debug_icon_paths
debug_icon_paths.debug_module_icon_paths()
```

### Depuis VS Code

Les tâches VS Code lancent les scripts depuis leurs sous-répertoires. Lancez FreeCAD avec `AIRPLANEDESIGN_DEV=1` pour activer les outils de développement supplémentaires.

## Scripts disponibles

### Développement

- **reload_workbench.py** : Système de rechargement à chaud complet
- **reload_commands.py** : Commandes FreeCAD pour rechargement via interface
- **keyboard_shortcuts.py** : Configuration des raccourcis clavier (F5, etc.)
- **create_reload_icons.py** : Création d'icônes pour les commandes de rechargement
- **demo\_\*.py** : Scripts de démonstration des fonctionnalités
- **setup\_\*.py/sh** : Scripts de configuration et installation
- **migrate_imports.sh** : Script de migration automatique des imports

### Testing

- **debug_icon_paths.py** : Vérification et debug des chemins d'icônes
- **test_autocompletion.py** : Tests de l'autocomplétion FreeCAD
- **utils.py** : Interface unifiée pour accéder facilement à tous les scripts

### Animation du README

- **readme_demo_frames.py** : s'exécute DANS FreeCAD (pont MCP, instance dédiée) ; ouvre l'exemple `test.fcstd`, montre les tronçons puis la structure, utilise les poignées 3D avec de vrais événements souris, et enregistre des images de la fenêtre
- **readme_demo_gif.py** : `python3 scripts/readme_demo_gif.py DOSSIER_IMAGES docs/images/wing-demo.gif` assemble le GIF animé légendé (Pillow)

### Documentation

- **docs/AUTOCOMPLETION_GUIDE.md** : Guide complet pour l'autocomplétion
- **docs/DEBUG_GUIDE.md** : Guide de debug et dépannage
- **docs/MIGRATION_IMPORTS.md** : Guide de migration des imports

## Ajout de nouveaux scripts

1. Placer le script dans le sous-répertoire approprié (`development/` ou `testing/`)
2. Documenter dans le `__init__.py` du sous-répertoire
3. Optionnellement ajouter un raccourci dans `utils.py`
4. Mettre à jour ce README
- **build_plans_example.py** : `freecadcmd scripts/build_plans_example.py planche.jpg avion.FCStd` construit un avion (aile avec dièdre, stabilisateur, dérive) d'après les trois vues d'une planche, comme le fait à la main le [tutoriel des plans](../docs/PLANS_TUTORIAL.md) (les positions en pixels sont celles de la planche `examples/planes/cap10_3vues.jpg`)
- **aircraft_wizard_demo_frames.py** : s'exécute DANS FreeCAD (pont MCP, instance dédiée) ; dessine sa propre planche trois vues (un avion fictif : aucun dessin d'autrui n'est publié), mène l'assistant de création d'un aéronef à travers toutes ses étapes avec les mêmes appels que les tests, et enregistre des images de la fenêtre et des panneaux flottants (`APD_DEMO_OUT`). Puis `python3 scripts/readme_demo_gif.py DOSSIER docs/images/aircraft-wizard-demo.gif 1280` assemble l'animation du CHANGELOG
- **aircraft_video_demo.py** (aussi au menu « Air Plane Design > Play the AirPlaneDesign demonstration ») : s'exécute DANS FreeCAD et joue la démonstration en direct, à filmer avec l'enregistreur d'écran du système (avion fictif, cône, aile, fuselage, couple, trappe, verrière) ; écrit les commentaires français et anglais (`commentary.md`, `.fr.srt`, `.en.srt`) dans `APD_DEMO_OUT` (par défaut `~/Movies/AirPlaneDesign-demo`) ; `APD_DEMO_SPEED=10` pour une répétition
- **voiceover.py** (macOS) : `python3 scripts/voiceover.py` fait la voix off française de la démonstration à partir de `commentary.fr.srt` (`say` puis `afconvert`) : `voiceover.fr.m4a`, à placer sous la vidéo ; `--voice Jacques`, `--offset` = instant du film où apparaît le premier sous-titre
