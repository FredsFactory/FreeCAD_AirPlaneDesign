"""FreeCAD executes InitGui.py with separate globals and locals: a name assigned at module level is not
visible inside a function or method unless it is declared ``global`` at module level. Forgetting it makes
the whole workbench silently fail to load ("name 'main_smWB_Icon' is not defined" in the report view)."""
import ast
import pathlib

SOURCE = (pathlib.Path(__file__).resolve().parent.parent / "freecad" / "AirPlaneDesign" / "init_gui.py").read_text(encoding="utf-8")


def test_module_names_used_in_functions_are_declared_global():
    tree = ast.parse(SOURCE)
    declared = {n for node in tree.body if isinstance(node, ast.Global) for n in node.names}
    assigned = set()
    for node in tree.body:  # names that live in FreeCAD's *locals* (assignments, imports; functions and classes too)
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            assigned.add(node.name)
        for sub in ast.walk(node) if not isinstance(node, (ast.FunctionDef, ast.ClassDef)) else []:
            if isinstance(sub, ast.Name) and isinstance(sub.ctx, ast.Store):
                assigned.add(sub.id)
            elif isinstance(sub, (ast.Import, ast.ImportFrom)):
                assigned.update((a.asname or a.name).split(".")[0] for a in sub.names)
    missing = set()
    for func in (n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)):
        local = {a.arg for a in func.args.args} | {n.id for n in ast.walk(func) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
        for sub in ast.walk(func):
            if isinstance(sub, (ast.Import, ast.ImportFrom)):
                local.update((a.asname or a.name).split(".")[0] for a in sub.names)
        for n in ast.walk(func):
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load) and n.id in assigned and n.id not in local:
                missing.add((func.name, n.id))
    problems = sorted(m for m in missing if m[1] not in declared)
    assert not problems, "declare these names global in InitGui.py: %s" % problems
