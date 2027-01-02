"""Localisation: the translate() helper, the extractor, and the French catalog (docs/I18N_PLAN.md)."""
import ast
import os
import shutil
import subprocess
import sys
import textwrap

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "scripts", "i18n"))
import update_translations as U  # noqa: E402

from airplanedesign import i18n  # noqa: E402

UI_MODULES = [
    "freecad/AirPlaneDesign/modules/airPlaneWing/wizardDialog.py",
    "freecad/AirPlaneDesign/modules/airPlaneWing/wingEditor.py",
    "freecad/AirPlaneDesign/modules/airPlaneRib/ribEditor.py",
    "freecad/AirPlaneDesign/modules/airPlaneStructure/structureEditor.py",
    "freecad/AirPlaneDesign/propertyform.py",
    "freecad/AirPlaneDesign/analysis/polarDialog.py",
]
ENUM_NAMES = {"SIDES", "KINDS", "ZMODES", "REFS", "BESIDE", "ORIENTATIONS", "KEY_ORIENTATIONS"}


# ---------------------------------------------------------------- translate()
def test_translate_returns_the_english_text_without_a_catalog():
    assert i18n.translate("WingWizard", "Create") == "Create"
    assert i18n.QT_TRANSLATE_NOOP("WingWizard", "Create") == "Create"


# ---------------------------------------------------------------- the extractor
def project(tmp_path, source, ui=None):
    (tmp_path / "freecad" / "AirPlaneDesign").mkdir(parents=True)
    (tmp_path / "freecad" / "AirPlaneDesign" / "init_gui.py").write_text("")
    (tmp_path / "freecad" / "AirPlaneDesign" / "m.py").write_text(textwrap.dedent(source))
    if ui:
        (tmp_path / "freecad" / "AirPlaneDesign" / "resources").mkdir()
        (tmp_path / "freecad" / "AirPlaneDesign" / "resources" / "f.ui").write_text(ui)
    return str(tmp_path)


def test_extractor_finds_translate_noop_and_resolves_constants(tmp_path):
    root = project(tmp_path, '''
        from airplanedesign.i18n import QT_TRANSLATE_NOOP, translate
        CTX = "Shared"
        TABLE = (QT_TRANSLATE_NOOP("Dlg", "Span"), QT_TRANSLATE_NOOP(CTX, "Chord"))
        def show(x):
            return translate("Dlg", "%s is not a number") % x, translate("Dlg", x), translate("Dlg", "A") + "b"
    ''')
    messages, skipped = U.extract_all(root)
    found = {(c, t) for c, t, _d, _f, _l in messages}
    assert found == {("Dlg", "Span"), ("Shared", "Chord"), ("Dlg", "%s is not a number"), ("Dlg", "A")}
    assert skipped == []  # a text taken from a variable is deliberate


def test_extractor_reports_a_sentence_built_by_hand(tmp_path):
    root = project(tmp_path, '''
        from airplanedesign.i18n import translate
        def show(x):
            return translate("Dlg", "bad " + x), translate("Dlg", f"also {x}")
    ''')
    _messages, skipped = U.extract_all(root)
    assert len(skipped) == 2


def test_extractor_reads_ui_files_with_the_form_class_as_context(tmp_path):
    ui = """<?xml version="1.0"?><ui version="4.0"><class>MyForm</class><widget class="QDialog" name="MyForm">
    <property name="windowTitle"><string>Title</string></property>
    <property name="objectName"><string notr="true">skip</string></property></widget></ui>"""
    messages, _ = U.extract_all(project(tmp_path, "x = 1\n", ui))
    assert {(c, t) for c, t, *_ in messages} == {("MyForm", "Title")}


def test_merge_keeps_translations_marks_new_unfinished_and_drops_obsolete():
    messages = [("A", "kept", None, "f.py", 1), ("A", "new", None, "f.py", 2)]
    existing = {("A", "kept", None): ("gardé", True), ("A", "gone", None): ("parti", True)}
    content = dict(U.merge(messages, existing))["A"]
    by_source = {source: (text, finished) for source, _c, text, finished, _p in content}
    assert by_source == {"kept": ("gardé", True), "new": ("", False)}


def test_placeholders_are_compared():
    assert U.placeholders("%s has %d (%.1f %%)") == U.placeholders("%s a %d (%.1f %%)")
    assert U.placeholders("%s") != U.placeholders("%s %s")


# ---------------------------------------------------------------- the real catalog
def test_french_catalog_is_complete_and_consistent():
    assert U.problems(U.catalog_path("fr")) == []


def test_french_catalog_is_up_to_date_with_the_code():
    assert U.update(["fr"], write=False) == [], "run python scripts/i18n/update_translations.py"


def test_every_extracted_text_is_in_the_catalog():
    catalog = U.read_catalog(U.catalog_path("fr"))
    messages, _ = U.extract_all()
    missing = {(c, t) for c, t, d, _f, _l in messages if (c, t, d) not in catalog}
    assert not missing, sorted(missing)[:5]


def test_compiled_catalog_matches_the_source_catalog(tmp_path):
    tool = shutil.which("lrelease") or shutil.which("pyside6-lrelease")
    if tool is None:
        pytest.skip("lrelease is not installed")
    out = tmp_path / "AirPlaneDesign_fr.qm"
    subprocess.run([tool, "-silent", U.catalog_path("fr"), "-qm", str(out)], check=True)
    committed = os.path.join(ROOT, "freecad", "AirPlaneDesign", "translations", "AirPlaneDesign_fr.qm")
    assert out.read_bytes() == open(committed, "rb").read(), "the .qm is not the compiled .ts: rerun the update script"


def test_every_enumeration_value_is_marked_for_translation():
    catalog = U.read_catalog(U.catalog_path("fr"))
    marked = {source for (context, source, _c) in catalog if context == "PropertyValue"}
    values = set()
    folder = os.path.join(ROOT, "freecad", "AirPlaneDesign", "modules", "airPlaneStructure")
    for name in os.listdir(folder):
        if not name.endswith(".py"):
            continue
        tree = ast.parse(open(os.path.join(folder, name), encoding="utf-8").read())
        for node in tree.body:
            if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id in ENUM_NAMES for t in node.targets):
                values |= {e.value for e in ast.walk(node.value) if isinstance(e, ast.Constant) and isinstance(e.value, str)}
    assert values and values <= marked, sorted(values - marked)


# ---------------------------------------------------------------- lint: no bare text in the dialogs
WIDGETS = {"QLabel", "QPushButton", "QGroupBox", "QCheckBox", "QRadioButton"}
TEXT_METHODS = {"setWindowTitle", "setToolTip", "setText", "setPlaceholderText", "setSpecialValueText", "addTab"}
ALLOWED = {"", " mm", " °", "mm", "°", "...", "+", "-", "Wing"}  # units, symbols and the default name of a new wing


def bare_texts(path):
    tree = ast.parse(open(os.path.join(ROOT, path), encoding="utf-8").read())
    out = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        name = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", None)
        if name in WIDGETS:
            args = node.args[:1]
        elif name in TEXT_METHODS:
            args = node.args[-1:] if name == "addTab" else node.args[:1]
        else:
            continue
        for arg in args:
            if isinstance(arg, ast.Constant) and isinstance(arg.value, str) and arg.value not in ALLOWED:
                out.append((path, node.lineno, arg.value))
    return out


@pytest.mark.parametrize("path", UI_MODULES)
def test_no_bare_widget_text_in_the_dialogs(path):
    # the HTML wrappers of an error message are markup, not text
    found = [b for b in bare_texts(path) if "<span" not in b[2] and "<b>" not in b[2]]
    assert found == [], found
