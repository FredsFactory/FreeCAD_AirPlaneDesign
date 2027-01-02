# Adding FlexFoil to AirPlaneDesign

[Français](FLEXFOIL.fr.md)

The profile polars (*Polar...* button of the rib editor, `analyze_profile`) are computed by
[FlexFoil](https://github.com/flexcompute/flexfoil). It is **not shipped with the workbench**: install it once, by hand.
Everything else in the workbench works without it.

> FlexFoil describes itself as MIT licensed, and also as a port of XFOIL, which is GPL. This is not settled: install it for
> your own use, and do not redistribute the built files until it is. Its accuracy has not been compared with XFOIL yet.

## 1. Get a wheel

A *wheel* is the `.whl` file that holds the solver. Take one of these:

| Source | For | State |
|---|---|---|
| Artifact `flexfoil-<platform>` of the **flexfoil wheels** workflow (GitHub, *Actions*) | macOS arm64 and Intel, Windows x86_64, Linux x86_64 and arm64; Python 3.11 and later | the workflow has not been run on GitHub yet |
| [Build it yourself](#4-build-the-wheel) | your machine; Python 3.11 and later | tested on macOS arm64 |
| [PyPI](https://pypi.org/project/flexfoil/1.1.6/#files) | only a FreeCAD whose Python is the one of the file name (3.11 on macOS and Windows) | not tested with the workbench |

The Python version of your FreeCAD is shown by `import sys; print(sys.version)` in its Python console.

## 2. Install it

1. In the Python console of FreeCAD, get the folder the workbench looks into:

   ```python
   import os, FreeCAD; print(os.path.join(FreeCAD.getUserAppDataDir(), "AirPlaneDesign", "flexfoil"))
   ```

2. Extract the wheel into that folder, with any Python 3 (the one of FreeCAD will do):

   ```bash
   python -m zipfile -e flexfoil-1.1.6-<...>.whl "<folder printed above>"
   ```

   Python of FreeCAD: `/Applications/FreeCAD.app/Contents/Resources/bin/python` on macOS,
   `C:\Program Files\FreeCAD <version>\bin\python.exe` on Windows.

3. The folder must now contain a `flexfoil` folder. Nothing else to do, no restart.

FlexFoil needs `numpy`. FreeCAD for macOS has it; if your FreeCAD does not, install numpy for its Python.

If macOS blocks the library because the file was downloaded with a browser:
`xattr -dr com.apple.quarantine "<folder>"`.

**Update:** delete the folder, then extract the new wheel. **Remove:** delete the folder.

## 3. Check it

Open a rib, press *Polar...* then *Compute*. Or in the Python console:

```python
from airplanedesign import automation
automation.analyze_profile("NACA 2412", 1e6, alpha_start=5, alpha_end=5)
```

Expected: `"ok": True`, `cl` close to 0.82 and `cd` close to 0.0080.

| Message | What to do |
|---|---|
| `FlexFoil is not installed: its package is expected in ...` | extract the wheel into that folder |
| `... No module named 'flexfoil._rustfoil'` or a library that does not load | the wheel is for another platform or Python version |
| `... No module named 'numpy'` | install numpy for the Python of FreeCAD |
| `no Python interpreter found to run the solver` | set `AIRPLANEDESIGN_PYTHON` to a Python interpreter |

Two environment variables override the defaults: `AIRPLANEDESIGN_FLEXFOIL_DIR` (folder that holds the `flexfoil` package)
and `AIRPLANEDESIGN_PYTHON` (interpreter of the solver process).

## 4. Build the wheel

You need [Rust](https://rustup.rs) (tested with 1.101.0), Python 3.11 or later, and the C linker of your system (Xcode
Command Line Tools, Visual Studio Build Tools or gcc). The commands are for macOS and Linux; on Windows use Git Bash and
`venv/Scripts/` instead of `venv/bin/`. Work in an empty folder. `WORKBENCH` is the folder of AirPlaneDesign.

```bash
curl -fsSL -o flexfoil-1.1.6.tar.gz https://files.pythonhosted.org/packages/a1/54/c3cff46b9202a78c6d358356c4d6efce7569b0749996ea48084923dae627/flexfoil-1.1.6.tar.gz
shasum -a 256 flexfoil-1.1.6.tar.gz   # Linux: sha256sum
# expected: cf703b72fccc29c365dc6064a8f4608ee5f1b4889314265116edec22de8744b1
tar -xzf flexfoil-1.1.6.tar.gz

# The published Cargo.lock lists crates the sources do not hold: let cargo drop them, and check no version changed.
cp flexfoil-1.1.6/Cargo.lock published.lock
cargo metadata --format-version 1 --manifest-path flexfoil-1.1.6/Cargo.toml > /dev/null
python3 "$WORKBENCH/scripts/flexfoil/check_lock.py" published.lock flexfoil-1.1.6/Cargo.lock

python3 -m venv venv
venv/bin/pip install maturin==1.17.3
cd flexfoil-1.1.6
../venv/bin/maturin build --release --locked --features pyo3/abi3-py311 --out dist
```

The wheel is in `flexfoil-1.1.6/dist/`. `abi3-py311` makes one file that works with Python 3.11 and every later version;
the sources are not modified.

## For maintainers: a new version of FlexFoil

1. In `.github/workflows/flexfoil-wheels.yml`, change `SDIST_URL`, `SDIST_SHA256` (both given by PyPI) and `SDIST_DIR`,
   and the same values in this document and its French version.
2. Run the workflow (*Actions* → *flexfoil wheels* → *Run workflow*; GitHub shows the button once the file is on the
   default branch). Nothing is published: the wheels stay 7 days as artifacts of the run.
3. Check the polar of a reference profile before telling users to update.
