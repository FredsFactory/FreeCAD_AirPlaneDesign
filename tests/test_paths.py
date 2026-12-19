import os

from airplanedesign import paths


def test_existing_path_unchanged(tmp_path):
    f = tmp_path / "x.dat"
    f.write_text("1 0\n")
    assert paths.resolve_profile_path(str(f)) == str(f)


def test_missing_absolute_path_resolved_by_basename():
    old = "/Users/someone/Library/Preferences/FreeCAD/Mod/AirPlaneDesign/wingribprofil/naca/naca2412.dat"
    fixed = paths.resolve_profile_path(old)
    assert os.path.isfile(fixed)
    assert os.path.basename(fixed) == "naca2412.dat"


def test_unknown_file_returned_unchanged():
    assert paths.resolve_profile_path("/nowhere/zzz-not-a-profile.dat") == "/nowhere/zzz-not-a-profile.dat"


def test_empty_returned_unchanged():
    assert paths.resolve_profile_path("") == ""
