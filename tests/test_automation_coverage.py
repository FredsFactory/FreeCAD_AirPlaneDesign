"""The rule of the project (see CLAUDE.md): what the workbench can do, a script can do through ``airplanedesign.automation``.

This test finds the operations of the workbench in the sources (the commands, the functions that open an undo step, the public
functions of the structure) and wants each of them to be declared below: the functions of the facade that cover it, ``GUI``
(nothing to do in the model) or ``TODO`` (not in the facade yet). A new operation makes it fail until it is declared.
No FreeCAD needed: the sources are read, not imported."""
import ast
import pathlib

from airplanedesign import automation as A

ROOT = pathlib.Path(__file__).resolve().parent.parent
PACKAGE = ROOT / "freecad" / "AirPlaneDesign"

GUI = "interface only: opens a panel or writes what a form holds / interface seule"
TODO = "not in the facade yet / pas encore dans la façade"

# command name -> facade functions, GUI or TODO
COMMANDS = {
    "airPlaneDesignAircraftEdit": ("aircraft_spec", "build_aircraft"),
    "airPlaneDesignAircraftWizard": ("build_aircraft",),
    "airPlaneDesignCavity": TODO,
    "airPlaneDesignConvertWing": TODO,
    "airPlaneDesignEditRib": GUI,
    "airPlaneDesignDemo": GUI,
    "airPlaneDesignEditWing": GUI,
    "airPlaneDesignEllipticWing": ("create_wing",),
    "airPlaneDesignFuselage": ("create_fuselage", "set_fuselage", "set_fuselage_segment", "split_fuselage_segment", "duplicate_fuselage_segment",
                               "delete_fuselage_segment"),
    "airPlaneDesignModelScale": TODO,
    "airPlaneDesignNacelle": TODO,
    "airPlaneDesignPlane": TODO,
    "airPlaneDesignPlanform": ("apply_planform",),
    "airPlaneDesignPlanImage": TODO,
    "airPlaneDesignPlanScale": TODO,
    "airPlaneDesignPlanSheet": TODO,
    "airPlaneDesignPlanSheetEdit": TODO,
    "airPlaneDesignPlanTurn": TODO,
    "airPlaneDesignQuantities": ("model_quantities", "set_model_data", "export_model_quantities"),
    "airPlaneDesignRebuildSketches": TODO,
    "airPlaneDesignReloadCode": GUI,
    "airPlaneDesignRibsPerSection": ("set_panel",),
    "airPlaneDesignSplitPanel": ("insert_panel",),
    "airPlaneDesignStructure": GUI,
    "airPlaneDesignWing": ("create_wing",),
    "airPlaneDesignWingDock": GUI,
    "airPlaneDesignWingFrame": ("wrap_wing_in_frame",),
    "airPlaneDesignWingPanel": TODO,
    "airPlaneDesignWingWizard": ("create_wing",),
    "airPlaneDesignWRib": TODO,
}

# "module:function" that opens an undo step, or public function of the structure -> the same
OPERATIONS = {
    "aircraftSpec:buildAircraft": ("build_aircraft",),
    "aircraftSpec:newVersion": ("build_aircraft",),
    "aircraftWizard:makeWizard": GUI,
    "airPlaneCavityGui:CommandCavityVoid.Activated": TODO,
    "airPlaneCavityGui:CommandCavityVoid._cavityFromSelection": TODO,
    "airPlaneWingWizard:createFromSpec": ("create_wing",),
    "buildingTabs:makeTabs": ("make_building_tabs",),
    "buildingTabs:removeTabs": ("remove_building_tabs",),
    "assembly:assemble": ("assemble_aircraft",),
    "fuselageStructure:_change": ("regenerate_fuselage_formers", "move_fuselage_former_to_wing", "duplicate_fuselage_former","move_fuselage_former", "reinforce_fuselage_formers", "set_fuselage_building_tabs", "set_fuselage_hatch", "delete_fuselage_hatch", "set_fuselage_canopy", "delete_fuselage_canopy", "create_fuselage_structure", "add_fuselage_former", "set_fuselage_former", "delete_fuselage_former", "set_fuselage_segment_formers", "add_fuselage_stringer", "set_fuselage_stringer", "delete_fuselage_stringer"),
    "fuselageStructure:setManufacturing": ("set_fuselage_manufacturing",),
    "fuselageObject:createFuselage": ("create_fuselage",),
    "fuselageObject:setStations": ("set_fuselage",),
    "modelQuantities:setModelData": ("set_model_data",),
    "manufacturing:setExportFolder": ("set_manufacturing",),
    "manufacturing:setMethod": ("set_manufacturing",),
    "manufacturingPanel:SettingsForm.commit": GUI,
    "modelScale:scaleModel": TODO,
    "nacelleCommand:CommandNacelle.Activated": TODO,
    "nacelleTaskPanel:NacelleTaskPanel.accept": TODO,
    "panelEdit:deletePanel": ("delete_panel",),
    "panelEdit:duplicatePanel": ("duplicate_panel",),
    "panelRibs:applyRibsPerSection": ("set_panel",),
    "panelSplit:insertPanel": ("insert_panel",),
    "planCommand:addPlan": TODO,
    "planCommand:calibrate": TODO,
    "planCommand:turnPlan": TODO,
    "planeCommand:createPlane": TODO,
    "planform:changePlanform": ("apply_planform",),
    "planform:newEllipticWing": ("create_wing",),
    "propertyform:PropertyForm.commit": GUI,
    "ribCommand:CommandWingRib.Activated": TODO,
    "ribProfile:apply": ("set_rib", "set_rib_thickness"),
    "sheetCut:addSheetPlans": TODO,
    "structure:addAllMoving": ("add_all_moving",),
    "structure:addComb": ("add_comb",),
    "structure:addCombBesideSpar": TODO,
    "structure:addCombsAroundSpar": TODO,
    "structure:addControlSurface": ("add_control_surface",),
    "structure:addKey": ("add_key",),
    "structure:addLightening": ("add_lightening",),
    "structure:addSpar": ("add_spar",),
    "structure:duplicate": ("duplicate_structure",),
    "structure:move": ("move_structure",),
    "structure:remove": ("remove_structure",),
    "structureEditor:StructurePanel.add": GUI,
    "structureEditor:StructurePanel.duplicateSelected": ("duplicate_structure",),
    "structureEditor:StructurePanel.moveSelected": ("move_structure",),
    "structureEditor:StructurePanel.removeSelected": ("remove_structure",),
    "undo:Step.begin": GUI,
    "wingCommand:createWing": ("create_wing",),
    "wingConvert:convertWing": TODO,
    "wingDock:WingDock._onProfile": ("set_panel",),
    "wingEditor:WingEditor.applyNow": GUI,
    "wingFrame:wrapWing": ("wrap_wing_in_frame",),
    "wingRepair:repairWing": TODO,
    "wpanelCommand:addPanel": TODO,
}

# public functions of structure.py that are not operations of their own: they read, or keep the links up to date
STRUCTURE_INTERNAL = {"addStructureProperty", "elements", "bodiesOf", "bodyOf", "setRibCutout", "syncRib", "syncWing"}


def _sources():
    for path in sorted(PACKAGE.rglob("*.py")):
        if path.name != "automation.py":
            yield path, ast.parse(path.read_text(encoding="utf-8"))


def _called(node):
    return getattr(node.func, "attr", getattr(node.func, "id", ""))


def _commands():
    """The names given to ``register`` and those of the command lists of ``live.py``."""
    found = set()
    for path, tree in _sources():
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and _called(node) == "register" and node.args and isinstance(node.args[0], ast.Constant):
                found.add(node.args[0].value)
            if path.name == "live.py" and isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") in ("COMMAND_MODULES", "MENU_MODULES"):
                found.update(name for _module, name in ast.literal_eval(node.value))
    return found


def _operations():
    found = set()

    def visit(module, node, prefix):
        for child in node.body:
            if isinstance(child, ast.ClassDef):
                visit(module, child, prefix + child.name + ".")
            elif isinstance(child, ast.FunctionDef):
                opens = any(isinstance(n, ast.Call) and _called(n) in ("undoStep", "openTransaction") for n in ast.walk(child))
                public = module == "structure" and not prefix and not child.name.startswith("_") and child.name not in STRUCTURE_INTERNAL
                if opens or public:
                    found.add("%s:%s%s" % (module, prefix, child.name))

    for path, tree in _sources():
        visit(path.stem, tree, "")
    return found


def _check(found, declared, what):
    missing, stale = sorted(found - set(declared)), sorted(set(declared) - found)
    assert not missing, "new %s without a declaration in %s: add it to the facade (airplanedesign/automation.py), see CLAUDE.md: %s" % (what, __file__, missing)
    assert not stale, "%s declared here but gone from the sources: %s" % (what, stale)
    for name, cover in declared.items():
        if cover not in (GUI, TODO):
            assert isinstance(cover, tuple) and cover and set(cover) <= set(A.__all__), (name, cover)


def test_every_command_is_covered_by_the_facade_or_declared():
    _check(_commands(), COMMANDS, "command")


def test_every_operation_on_the_model_is_covered_by_the_facade_or_declared():
    _check(_operations(), OPERATIONS, "operation")
