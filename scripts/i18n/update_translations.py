"""Keep the Qt translation catalogs of the workbench up to date.

    python scripts/i18n/update_translations.py                 # fr (default)
    python scripts/i18n/update_translations.py --languages fr de
    python scripts/i18n/update_translations.py --check         # nothing written; exit 1 if stale

What it does (see ``docs/I18N_PLAN.md``):

1. **Extracts** the texts: the calls ``translate("Context", "text")`` and
   ``QT_TRANSLATE_NOOP("Context", "text")`` of the Python code (found with ``ast``: Qt's
   ``lupdate`` does not read Python), and the strings of the ``resources/*.ui`` files.
2. **Merges** them into ``translations/AirPlaneDesign_<lang>.ts``: a translation that exists is
   kept, a new text is added as *unfinished*, a text the code no longer has is dropped.
3. **Compiles** each catalog to ``.qm`` with ``lrelease`` (Qt, ``brew install qt`` on macOS).

English is the source language of the code: it needs no catalog.
"""

import argparse
import ast
import os
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PACKAGE = os.path.join("freecad", "AirPlaneDesign")
TRANSLATIONS = os.path.join(ROOT, PACKAGE, "translations")
NAMES = ("translate", "QT_TRANSLATE_NOOP")
LOCALES = {"fr": "fr_FR", "de": "de_DE"}
PLACEHOLDER = re.compile(r"%\(\w+\)[sdif]|%\d+|%n|%[sdif]")


def catalog_path(language):
    return os.path.join(TRANSLATIONS, "AirPlaneDesign_%s.ts" % language)


# ------------------------------------------------------------------ extraction
def python_files(root=ROOT):
    found = []
    for folder, dirs, files in os.walk(os.path.join(root, PACKAGE)):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        found += [os.path.join(folder, f) for f in files if f.endswith(".py")]
    return sorted(f for f in found if os.path.exists(f))


def _call_name(node):
    func = node.func
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        return func.attr
    return None


def extract_python(path, root=ROOT):
    """``[(context, text, disambiguation, relative path, line), ...]`` of one Python file;
    the calls whose context or text is not a string constant are returned as the second list."""
    rel = os.path.relpath(path, root)
    with open(path, encoding="utf-8") as handle:
        tree = ast.parse(handle.read(), filename=path)
    found, skipped = [], []
    constants = {  # module-level `NAME = "text"`: a context kept in a constant is resolved
        t.id: n.value.value
        for n in tree.body if isinstance(n, ast.Assign) and isinstance(n.value, ast.Constant) and isinstance(n.value.value, str)
        for t in n.targets if isinstance(t, ast.Name)
    }

    def text_of(arg):
        if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
            return arg.value
        if isinstance(arg, ast.Name):
            return constants.get(arg.id)
        return None

    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or _call_name(node) not in NAMES:
            continue
        args = node.args
        if len(args) < 2:
            continue
        values = [text_of(a) for a in args[:3]]
        if values[0] is None or values[1] is None:
            # a text taken from a variable, an attribute or a table is deliberate (its source is marked with
            # QT_TRANSLATE_NOOP); a built string (f-string, concatenation, %) is a mistake: translate() takes the whole sentence
            if isinstance(args[1], (ast.JoinedStr, ast.BinOp, ast.Constant)) or isinstance(args[0], (ast.JoinedStr, ast.BinOp)):
                skipped.append((rel, node.lineno))
            continue
        found.append((values[0], values[1], values[2] if len(values) > 2 else None, rel, node.lineno))
    return found, skipped


def extract_ui(path, root=ROOT):
    """The texts of a Qt Designer ``.ui`` file, with the form class as the context."""
    rel = os.path.relpath(path, root)
    tree = ET.parse(path)
    context = (tree.getroot().findtext("class") or os.path.basename(path)).strip()
    found = []
    for element in tree.getroot().iter("string"):
        text = element.text or ""
        if element.get("notr") == "true" or not text.strip():
            continue
        found.append((context, text, None, rel, 0))
    return found


def extract_all(root=ROOT):
    """Every message of the workbench: ``[(context, text, disambiguation, file, line)]`` and the skipped calls."""
    messages, skipped = [], []
    for path in python_files(root):
        found, skip = extract_python(path, root)
        messages += found
        skipped += skip
    resources = os.path.join(root, PACKAGE, "resources")
    if os.path.isdir(resources):
        for name in sorted(os.listdir(resources)):
            if name.endswith(".ui"):
                messages += extract_ui(os.path.join(resources, name), root)
    return messages, skipped


# ------------------------------------------------------------------ catalogs
def read_catalog(path):
    """``{(context, source, disambiguation): (translation, finished)}`` of a ``.ts`` file."""
    if not os.path.exists(path):
        return {}
    out = {}
    for context in ET.parse(path).getroot().iter("context"):
        name = context.findtext("name")
        for message in context.iter("message"):
            translation = message.find("translation")
            text = (translation.text or "") if translation is not None else ""
            finished = translation is not None and translation.get("type") not in ("unfinished", "obsolete", "vanished")
            out[(name, message.findtext("source") or "", message.findtext("comment"))] = (text, finished and bool(text))
    return out


def merge(messages, existing):
    """The catalog content: ``[(context, [(source, comment, translation, finished, [(file, line)...])...])...]``."""
    contexts, order = {}, []
    for context, source, comment, filename, line in messages:
        if context not in contexts:
            contexts[context] = {}
            order.append(context)
        entry = contexts[context].setdefault((source, comment), [])
        entry.append((filename, line))
    result = []
    for context in sorted(order):
        items = []
        for (source, comment), places in sorted(contexts[context].items(), key=lambda kv: (kv[1][0][0], kv[1][0][1])):
            text, finished = existing.get((context, source, comment), ("", False))
            items.append((source, comment, text, finished, places))
        result.append((context, items))
    return result


def write_catalog(path, language, content):
    lines = ['<?xml version="1.0" encoding="utf-8"?>', "<!DOCTYPE TS>", '<TS version="2.1" language="%s">' % LOCALES.get(language, language)]
    for context, items in content:
        lines += ["<context>", "    <name>%s</name>" % escape(context)]
        for source, comment, text, finished, places in items:
            lines.append("    <message>")
            for filename, line in places[:3]:
                lines.append('        <location filename="../%s" line="%d"/>' % (filename.replace(os.sep, "/"), line))
            lines.append("        <source>%s</source>" % escape(source))
            if comment:
                lines.append("        <comment>%s</comment>" % escape(comment))
            lines.append("        <translation%s>%s</translation>" % ("" if finished else ' type="unfinished"', escape(text)))
            lines.append("    </message>")
        lines.append("</context>")
    lines.append("</TS>")
    with open(path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")


def placeholders(text):
    return sorted(PLACEHOLDER.findall(text))


def problems(path):
    """What is wrong in a catalog: unfinished messages and placeholders that differ from the source."""
    out = []
    for (context, source, _comment), (text, finished) in read_catalog(path).items():
        if not finished:
            out.append("unfinished: [%s] %s" % (context, source[:60]))
        elif placeholders(source) != placeholders(text):
            out.append("placeholders differ: [%s] %s" % (context, source[:60]))
    return out


def compile_catalog(path):
    tool = shutil.which("lrelease") or shutil.which("pyside6-lrelease")
    if tool is None:
        print("lrelease not found: install Qt (macOS: brew install qt); the .qm file was not rebuilt", file=sys.stderr)
        return False
    qm = os.path.splitext(path)[0] + ".qm"
    subprocess.run([tool, "-silent", path, "-qm", qm], check=True)
    return True


def update(languages, write=True, root=ROOT):
    """Bring the catalogs of ``languages`` up to date; returns the list of the ones that changed."""
    messages, skipped = extract_all(root)
    for rel, line in skipped:
        print("warning: %s:%d translate() with a text that is not a constant: not extracted" % (rel, line), file=sys.stderr)
    changed = []
    for language in languages:
        path = os.path.join(root, PACKAGE, "translations", "AirPlaneDesign_%s.ts" % language)
        content = merge(messages, read_catalog(path))
        before = open(path, encoding="utf-8").read() if os.path.exists(path) else ""
        if write:
            write_catalog(path, language, content)
            after = open(path, encoding="utf-8").read()
        else:
            tmp = path + ".new"
            write_catalog(tmp, language, content)
            after = open(tmp, encoding="utf-8").read()
            os.remove(tmp)
        if after != before:
            changed.append(language)
    return changed


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--languages", nargs="+", default=["fr"], help="catalogs to maintain (default: fr)")
    parser.add_argument("--check", action="store_true", help="write nothing; exit 1 if a catalog is stale or has problems")
    args = parser.parse_args(argv)
    os.makedirs(TRANSLATIONS, exist_ok=True)
    changed = update(args.languages, write=not args.check)
    bad = []
    for language in args.languages:
        bad += problems(catalog_path(language)) if os.path.exists(catalog_path(language)) else []
    if args.check:
        for language in changed:
            print("stale catalog: %s" % language)
        for line in bad:
            print(line)
        return 1 if changed or bad else 0
    for language in args.languages:
        compile_catalog(catalog_path(language))
        unfinished = [p for p in problems(catalog_path(language)) if p.startswith("unfinished")]
        print("%s: %d message(s), %d to translate" % (language, len(read_catalog(catalog_path(language))), len(unfinished)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
