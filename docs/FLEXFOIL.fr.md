# Intégrer FlexFoil à AirPlaneDesign

[English](FLEXFOIL.md)

Les polaires de profils (bouton *Polaire...* de l'éditeur de nervure, `analyze_profile`) sont calculées par
[FlexFoil](https://github.com/flexcompute/flexfoil). Il **n'est pas livré avec l'atelier** : on l'installe une fois, à la
main. Tout le reste de l'atelier fonctionne sans lui.

> FlexFoil se déclare sous licence MIT, et se présente aussi comme un portage de XFOIL, qui est sous GPL. Le point n'est
> pas tranché : installez-le pour votre propre usage, et ne redistribuez pas les fichiers compilés tant qu'il ne l'est pas.
> Sa précision n'a pas encore été comparée à celle de XFOIL.

## 1. Obtenir un wheel

Un *wheel* est le fichier `.whl` qui contient le solveur. Prenez l'une de ces sources :

| Source | Pour | État |
|---|---|---|
| Artefact `flexfoil-<plateforme>` du workflow **flexfoil wheels** (GitHub, *Actions*) | macOS arm64 et Intel, Windows x86_64, Linux x86_64 et arm64 ; Python 3.11 et plus | le workflow n'a pas encore été lancé sur GitHub |
| [Le compiler vous-même](#4-compiler-le-wheel) | votre machine ; Python 3.11 et plus | testé sur macOS arm64 |
| [PyPI](https://pypi.org/project/flexfoil/1.1.6/#files) | seulement un FreeCAD dont le Python est celui du nom du fichier (3.11 sous macOS et Windows) | non testé avec l'atelier |

La version de Python de votre FreeCAD s'affiche avec `import sys; print(sys.version)` dans sa console Python.

## 2. L'installer

1. Dans la console Python de FreeCAD, affichez le dossier où l'atelier le cherche :

   ```python
   import os, FreeCAD; print(os.path.join(FreeCAD.getUserAppDataDir(), "AirPlaneDesign", "flexfoil"))
   ```

2. Décompressez le wheel dans ce dossier, avec n'importe quel Python 3 (celui de FreeCAD convient) :

   ```bash
   python -m zipfile -e flexfoil-1.1.6-<...>.whl "<dossier affiché ci-dessus>"
   ```

   Python de FreeCAD : `/Applications/FreeCAD.app/Contents/Resources/bin/python` sous macOS,
   `C:\Program Files\FreeCAD <version>\bin\python.exe` sous Windows.

3. Le dossier doit maintenant contenir un dossier `flexfoil`. Rien d'autre à faire, pas de redémarrage.

FlexFoil a besoin de `numpy`. FreeCAD pour macOS le contient ; sinon, installez numpy pour le Python de votre FreeCAD.

Si macOS bloque la bibliothèque parce que le fichier a été téléchargé avec un navigateur :
`xattr -dr com.apple.quarantine "<dossier>"`.

**Mettre à jour :** supprimez le dossier, puis décompressez le nouveau wheel. **Désinstaller :** supprimez le dossier.

## 3. Vérifier

Ouvrez une nervure, cliquez sur *Polaire...* puis *Calculer*. Ou dans la console Python :

```python
from airplanedesign import automation
automation.analyze_profile("NACA 2412", 1e6, alpha_start=5, alpha_end=5)
```

Résultat attendu : `"ok": True`, `cl` proche de 0,82 et `cd` proche de 0,0080.

| Message | Que faire |
|---|---|
| `FlexFoil is not installed: its package is expected in ...` | décompresser le wheel dans ce dossier |
| `... No module named 'flexfoil._rustfoil'` ou une bibliothèque qui ne se charge pas | le wheel est destiné à une autre plateforme ou version de Python |
| `... No module named 'numpy'` | installer numpy pour le Python de FreeCAD |
| `no Python interpreter found to run the solver` | définir `AIRPLANEDESIGN_PYTHON` avec le chemin d'un interpréteur Python |

Deux variables d'environnement remplacent les valeurs par défaut : `AIRPLANEDESIGN_FLEXFOIL_DIR` (dossier qui contient le
paquet `flexfoil`) et `AIRPLANEDESIGN_PYTHON` (interpréteur du processus de calcul).

## 4. Compiler le wheel

Il faut [Rust](https://rustup.rs) (testé avec 1.101.0), Python 3.11 ou plus, et l'éditeur de liens C de votre système (Xcode
Command Line Tools, Visual Studio Build Tools ou gcc). Les commandes sont pour macOS et Linux ; sous Windows, utilisez Git
Bash et `venv/Scripts/` au lieu de `venv/bin/`. Travaillez dans un dossier vide. `WORKBENCH` est le dossier
d'AirPlaneDesign.

```bash
curl -fsSL -o flexfoil-1.1.6.tar.gz https://files.pythonhosted.org/packages/a1/54/c3cff46b9202a78c6d358356c4d6efce7569b0749996ea48084923dae627/flexfoil-1.1.6.tar.gz
shasum -a 256 flexfoil-1.1.6.tar.gz   # Linux : sha256sum
# attendu : cf703b72fccc29c365dc6064a8f4608ee5f1b4889314265116edec22de8744b1
tar -xzf flexfoil-1.1.6.tar.gz

# Le Cargo.lock publié liste des paquets absents des sources : cargo les retire, puis on vérifie qu'aucune version n'a changé.
cp flexfoil-1.1.6/Cargo.lock published.lock
cargo metadata --format-version 1 --manifest-path flexfoil-1.1.6/Cargo.toml > /dev/null
python3 "$WORKBENCH/scripts/flexfoil/check_lock.py" published.lock flexfoil-1.1.6/Cargo.lock

python3 -m venv venv
venv/bin/pip install maturin==1.17.3
cd flexfoil-1.1.6
../venv/bin/maturin build --release --locked --features pyo3/abi3-py311 --out dist
```

Le wheel est dans `flexfoil-1.1.6/dist/`. `abi3-py311` produit un seul fichier qui fonctionne avec Python 3.11 et toutes les
versions suivantes ; les sources ne sont pas modifiées.

## Pour les mainteneurs : une nouvelle version de FlexFoil

1. Dans `.github/workflows/flexfoil-wheels.yml`, changez `SDIST_URL`, `SDIST_SHA256` (tous deux donnés par PyPI) et
   `SDIST_DIR`, ainsi que les mêmes valeurs dans ce document et sa version anglaise.
2. Lancez le workflow (*Actions* → *flexfoil wheels* → *Run workflow* ; GitHub affiche le bouton une fois le fichier sur la
   branche par défaut). Rien n'est publié : les wheels restent 7 jours en artefacts de l'exécution.
3. Vérifiez la polaire d'un profil de référence avant de demander aux utilisateurs de mettre à jour.
