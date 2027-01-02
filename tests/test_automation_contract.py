"""The automation facade is a contract (roadmap 7.10): scenarios and skills depend on these names, parameters and
results. A change here is a change of ``API_VERSION`` (and of the skills), never an accident of a refactoring.
No FreeCAD needed: the module imports it lazily."""
import ast
import inspect
import json
import pathlib
import re

from airplanedesign import automation as A

ROOT = pathlib.Path(__file__).resolve().parent.parent

CONTRACT = {
    "create_wing": "(spec, document=None)",
    "list_panels": "(wing, document=None)",
    "set_rib_thickness": "(rib, mm, scope='rib', side=None, document=None)",
    "apply_planform": "(wing, shape, ribs=None, document=None)",
    "check_wing": "(wing, document=None)",
    "wing_quantities": "(wing, symmetric=None, document=None)",  # added in 0.8.0 (None: the Symmetric property of the wing)
    "set_root_incidence": "(wing, degrees, document=None)",  # added in 0.8.0
    "set_wing_role": "(wing, role, document=None)",  # added in 0.8.0
    "wrap_wing_in_frame": "(wing, document=None)",  # added in 0.8.0
    "set_wing_symmetry": "(wing, symmetric, show_mirror=None, document=None)",  # added in 0.8.0
    "describe_plane": "(plane, document=None)",  # added in 0.8.0
    "set_panel_rib_thickness": "(panel, mm, document=None)",  # added in 0.8.0
    "set_frame_placement": "(wing, position=(0.0, 0.0, 0.0), axis=(0.0, 0.0, 1.0), angle=0.0, document=None)",  # added in 0.8.0
    "build_aircraft": "(spec, plane=None, document=None, new_version=False)",  # added in 0.8.6, as all the ones below
    "list_structure": "(wing, document=None)",
    "add_spar": "(wing, options=None, document=None)",
    "add_key": "(wing, options=None, document=None)",
    "add_comb": "(wing, options=None, document=None)",
    "add_lightening": "(wing, options=None, document=None)",
    "add_control_surface": "(wing, kind='aileron', options=None, document=None)",
    "add_all_moving": "(wing, options=None, document=None)",
    "set_structure": "(wing, element, values, document=None)",
    "remove_structure": "(wing, element, document=None)",
    "set_manufacturing": "(wing, method=None, settings=None, export_folder=None, document=None)",
    "make_building_tabs": "(wing, document=None)",
    "export_parts": "(wing, document=None)",
    "aircraft_spec": "(plane, document=None)",
    "set_panel": "(wing, panel, values, whole=False, document=None)",
    "insert_panel": "(panel, fraction=0.5, document=None)",
    "duplicate_panel": "(wing, panel, document=None)",
    "delete_panel": "(wing, panel, document=None)",
    "set_rib": "(rib, values, scope='rib', document=None)",
    "duplicate_structure": "(wing, element, document=None)",
    "move_structure": "(wing, element, offset, document=None)",
    "remove_building_tabs": "(wing, document=None)",
    "create_fuselage": "(plane=None, options=None, document=None)",
    "set_fuselage": "(fuselage, values, document=None)",
    "describe_fuselage": "(fuselage, document=None)",
    "fuselage_from_outlines": "(top, bottom, side, plane=None, stations=10, document=None, axis=None, spinner=None)",
    "propose_fuselage_outlines": "(plane, ends, count=10, document=None, spinner=0.0)",
    "assemble_aircraft": "(plane, wing_position=None, tail=False, seats=True, document=None)",
    "create_fuselage_structure": "(fuselage, options=None, document=None)",
    "describe_fuselage_structure": "(fuselage, document=None)",
    "duplicate_fuselage_former": "(former, document=None)",
    "move_fuselage_former": "(former, direction, document=None)",
    "regenerate_fuselage_formers": "(fuselage, lightening='opening', document=None)",
    "move_fuselage_former_to_wing": "(former, edge, document=None)",
    "set_fuselage_manufacturing": "(fuselage, method=None, folder=None, document=None)",
    "reinforce_fuselage_formers": "(fuselage, kind='doubler', values=None, document=None)",
    "set_fuselage_building_tabs": "(fuselage, on=True, width=15.0, document=None)",
    "set_fuselage_hatch": "(fuselage, start, end, depth=30.0, document=None)",
    "delete_fuselage_hatch": "(fuselage, document=None)",
    "set_fuselage_canopy": "(fuselage, points, width, frames=True, document=None)",
    "delete_fuselage_canopy": "(fuselage, document=None)",
    "add_fuselage_former": "(fuselage, x, values=None, document=None)",
    "set_fuselage_former": "(former, values, document=None)",
    "delete_fuselage_former": "(former, document=None)",
    "set_fuselage_segment_formers": "(fuselage, segment, values, document=None)",
    "make_fuselage_segment_former": "(fuselage, segment, replace=False, document=None)",
    "add_fuselage_stringer": "(fuselage, values=None, document=None)",
    "set_fuselage_stringer": "(stringer, values, document=None)",
    "delete_fuselage_stringer": "(stringer, document=None)",
    "export_fuselage_parts": "(fuselage, folder=None, cut_width=0.0, document=None)",
    "model_quantities": "(plane, mass=None, static_margin=None, document=None)",
    "set_model_data": "(plane, mass=None, static_margin=None, document=None)",
    "export_model_quantities": "(plane, path, document=None)",
    "list_fuselage_segments": "(fuselage, document=None)",
    "set_fuselage_segment": "(fuselage, segment, values, document=None)",
    "split_fuselage_segment": "(fuselage, segment, document=None)",
    "duplicate_fuselage_segment": "(fuselage, segment, document=None)",
    "delete_fuselage_segment": "(fuselage, segment, document=None)",
    "station_schedule": "(root_chord_mm, tip_chord_mm, half_span_mm, root_twist_deg, tip_twist_deg, sweep_deg, n_stations=2)",  # station helpers, API_VERSION 2 (signatures/result keys changed)
    "section_coords_mm": "(coords, chord_mm)",
    "station_point": "(station_mm, x_ref_mm, twist_deg, sign, u, v)",
    "station_points": "(station_mm, x_ref_mm, twist_deg, sign, points)",
}


def test_the_public_functions_and_their_parameters_are_pinned():
    assert A.API_VERSION == 2
    assert sorted(A.__all__) == sorted(list(CONTRACT) + ["API_VERSION"])
    for name, signature in CONTRACT.items():
        assert str(inspect.signature(getattr(A, name))) == signature, name


def test_the_facade_has_no_qt_and_imports_freecad_only_when_called():
    tree = ast.parse((ROOT / "airplanedesign" / "automation.py").read_text())
    top = [n for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom))]
    names = " ".join(ast.dump(n) for n in top)
    assert "FreeCAD" not in names and "PySide" not in names
    assert "PySide" not in (ROOT / "airplanedesign" / "automation.py").read_text()


def test_a_request_without_freecad_is_refused_in_json_not_raised():
    for answer in (A.list_panels("Wing"), A.set_rib_thickness("Rib", 1.0), A.check_wing("Wing"), A.apply_planform("Wing", "elliptic"), A.create_wing({})):
        assert answer["ok"] is False and isinstance(answer["error"], str)
        json.dumps(answer)


def test_scenarios_and_skills_call_only_the_facade():
    """A scenario reaches the workbench through ``airplanedesign.automation`` (state) and ``driver`` (interface),
    nothing else; a skill names only the facade."""
    for script in (ROOT / "tests" / "freecad" / "scenarios").glob("*.py"):
        if script.name == "driver.py":
            continue
        for node in ast.walk(ast.parse(script.read_text())):
            if isinstance(node, ast.ImportFrom) and (node.module or "").startswith("airplanedesign"):
                assert node.module == "airplanedesign" and [a.name for a in node.names] == ["automation"], (script.name, node.module)
            if isinstance(node, ast.Import):
                assert not any(a.name.startswith("airplanedesign") for a in node.names), script.name
    for skill in (ROOT / "skills").glob("*/SKILL.md"):
        text = skill.read_text()
        assert not re.search(r"airplanedesign\.modules", text), skill
        assert text.startswith("---\nname: " + skill.parent.name + "\n"), skill
