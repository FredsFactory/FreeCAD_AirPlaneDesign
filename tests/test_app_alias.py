"""The deprecated ``App`` package must alias ``airplanedesign`` (same objects)."""
import pickle
import sys

import airplanedesign.core.naca as real_naca


def test_alias_serves_the_same_module_object():
    import App.core.naca as alias_naca

    assert alias_naca is real_naca
    assert sys.modules["App.core.naca"] is sys.modules["airplanedesign.core.naca"]


def test_real_spec_is_not_clobbered():
    import App.core.naca  # noqa: F401

    assert real_naca.__spec__.name == "airplanedesign.core.naca"
    assert real_naca.__name__ == "airplanedesign.core.naca"


def test_pickle_resolves_legacy_path():
    # what an old document stores: module "App.core.naca", name "naca4"
    import App.core.naca

    legacy = b"cApp.core.naca\nnaca4\n."  # protocol 0: GLOBAL opcode
    assert pickle.loads(legacy) is real_naca.naca4
    assert pickle.loads(pickle.dumps(real_naca.naca4)) is real_naca.naca4


def test_missing_submodule_still_raises():
    import importlib

    import pytest

    with pytest.raises(ModuleNotFoundError):
        importlib.import_module("App.core.does_not_exist")
