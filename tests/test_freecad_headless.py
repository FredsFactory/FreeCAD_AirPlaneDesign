"""Tests that need a real FreeCAD but no GUI: run in a separate ``freecadcmd``
process (a crash must not take pytest down).

Skipped when FreeCAD is absent, **unless** ``REQUIRE_FREECAD=1`` (the CI job that
installs FreeCAD): then a missing FreeCAD fails the run. Each script is judged on its
exit code *and* its marker, see ``freecad_runner.py``."""
from pathlib import Path

import pytest

from freecad_runner import assert_passes, needs_freecad, run_script, verdict

FREECAD_DIR = Path(__file__).resolve().parent / "freecad"


@needs_freecad
def test_removing_a_wing_panel_does_not_crash_freecad():
    assert_passes(run_script(FREECAD_DIR / "headless_panel_delete.py", timeout=180), "REMOVED OK")


@needs_freecad
def test_removing_a_panel_without_prepare_delete_no_longer_crashes():
    """Until roadmap step 7.4, skipping ``prepareDelete`` crashed FreeCAD (exit code 139): while
    FreeCAD detached the links of the panel (``Base`` among them), ``WingPanel.onChanged``
    rebuilt the ribs in the middle of the removal. It now ignores a ``Base`` that is being
    emptied, so the removal is safe on its own; ``prepareDelete`` stays as a second safety."""
    result = run_script(FREECAD_DIR / "headless_panel_delete.py", timeout=180, SKIP_PREPARE="1")
    assert_passes(result, "REMOVED OK")


@needs_freecad
def test_removing_wing_panels_from_the_tip_takes_their_segment_out():
    """tests/freecad/headless_panel_segments.py: tip panel removal (segment and
    own ribs go), refusal for a middle panel, only panel, rebuilding after."""
    assert_passes(run_script(FREECAD_DIR / "headless_panel_segments.py", timeout=300))


@needs_freecad
def test_inserting_a_panel_by_cutting_one_in_two():
    """tests/freecad/headless_panel_split.py: cut the middle / first / last panel,
    a panel with its own root rib, then remove a tip panel; refusal near an end."""
    assert_passes(run_script(FREECAD_DIR / "headless_panel_split.py", timeout=300))


@needs_freecad
def test_a_deleted_or_mis_cut_wing_sketch_is_found_and_rebuilt():
    """tests/freecad/headless_wing_repair.py: deleting the path, the leading edge or
    the trailing edge does not crash FreeCAD and ``wingRepair`` rebuilds it from the
    ribs; a path cut in another number of segments than the wing has panels too."""
    assert_passes(run_script(FREECAD_DIR / "headless_wing_repair.py", timeout=300))


@needs_freecad
def test_the_wizard_builder_builds_trapezoidal_and_elliptic_wings():
    """tests/freecad/headless_wizard_build.py: rows -> wing (stations, twist,
    intermediate ribs, cavity, save / reload), wrong rows refused without creating
    anything, elliptic wings against the analytic chords and area."""
    assert_passes(run_script(FREECAD_DIR / "headless_wizard_build.py", timeout=600))


@needs_freecad
def test_structure_elements_cut_the_ribs():
    """tests/freecad/headless_structure.py (phase 13.2): ``WingRib.Cutouts`` and the
    section protocol, on a loose rib, a wing, a dihedral wing, save / reload."""
    assert_passes(run_script(FREECAD_DIR / "headless_structure.py", timeout=600))


@needs_freecad
def test_the_wing_editor_never_fails_silently_on_older_wings():
    """tests/freecad/headless_oldwings.py: a double click on a wing of an older release explains why the
    editor cannot open (or opens it on a converted wing); any other error is reported, not swallowed."""
    assert_passes(run_script(FREECAD_DIR / "headless_oldwings.py", timeout=600))


@needs_freecad
def test_cavity_example_exports_a_freecad_document_and_step(tmp_path):
    script = Path(__file__).resolve().parents[1] / "examples" / "cavity-void-example.py"
    result = run_script(script, timeout=180, cwd=tmp_path)
    output = result.stdout + result.stderr
    assert result.returncode == 0, output
    assert "Exception while processing file" not in output, output
    for extension in ("FCStd", "step"):
        artifact = tmp_path / f"cavity-void-example.{extension}"
        assert artifact.is_file() and artifact.stat().st_size > 0, output


@needs_freecad
def test_documents_of_older_releases_open_and_get_their_missing_properties():
    """tests/freecad/headless_restore.py (roadmap 7.2): every example makes a save / reload round
    trip with identical volumes and no invalid object; ``Plane``, ``WingSPanel`` and the old
    ``WPanel`` saved without one of their properties get it back on load."""
    assert_passes(run_script(FREECAD_DIR / "headless_restore.py", timeout=900))


@needs_freecad
def test_a_panel_in_the_middle_can_be_removed_and_deleted_links_do_not_raise():
    """tests/freecad/headless_panel_merge.py (roadmap 7.4): the next panel absorbs the span of the
    removed one, curved edges are refused, a deleted root rib / junction rib / edge sketch is
    reported instead of raising, the rib view provider keeps the structural ribs."""
    assert_passes(run_script(FREECAD_DIR / "headless_panel_merge.py", timeout=900))


@needs_freecad
def test_the_ribs_between_the_root_and_the_tip_blend_their_profiles():
    """tests/freecad/headless_profile_blend.py (roadmap 7.5): equal airfoils change nothing, different ones
    blend (NACA 2412 -> 4412 gives 3 % at the middle), edits follow, the exact profile comes back, also for
    a .dat file; save / reload; chained panels; Distribution."""
    assert_passes(run_script(FREECAD_DIR / "headless_profile_blend.py", timeout=600))


@needs_freecad
def test_the_rib_editor_saves_the_profile_shown_as_a_dat_file():
    """tests/freecad/headless_save_dat.py (roadmap 7.6): *Save as .dat...* writes a Selig file that reads
    back to the same points and can be used on a rib; cancel, a wrong profile and an unwritable place are
    handled; the profile list finds the saved files."""
    assert_passes(run_script(FREECAD_DIR / "headless_save_dat.py", timeout=300))



@needs_freecad
def test_the_automation_facade_answers_in_json_and_refuses_wrong_requests():
    """tests/freecad/headless_automation.py (roadmap 7.10): create_wing / list_panels / set_rib_thickness /
    apply_planform / check_wing on real documents; one undo; a wrong request is {"ok": false}, never an exception."""
    assert_passes(run_script(FREECAD_DIR / "headless_automation.py", timeout=300))


@needs_freecad
def test_the_gui_scenario_rib_thickness_passes():
    """tests/freecad/scenarios/rib_thickness.py (roadmap 7.10): the rib editor driven by objectName and real
    clicks: thickness 2.5 mm on one rib, Apply, the rib and the wing are right, one undo restores everything."""
    assert_passes(run_script(FREECAD_DIR / "scenarios" / "rib_thickness.py", timeout=300))


@needs_freecad
def test_the_gui_scenario_fails_on_a_wrong_thickness_and_on_a_wrong_object_name():
    """The scenario must be able to fail: it is no verdict otherwise (roadmap 7.10)."""
    wrong_value = run_script(FREECAD_DIR / "scenarios" / "rib_thickness.py", timeout=300, APD_SCN_EXPECT="3.5")
    assert verdict(wrong_value) is not None and "typed" in (wrong_value.stdout or "")
    wrong_name = run_script(FREECAD_DIR / "scenarios" / "rib_thickness.py", timeout=300, APD_SCN_WIDGET="nosuchSpin")
    assert verdict(wrong_name) is not None and "FAIL the rib editor opens" in (wrong_name.stdout or "")


@needs_freecad
def test_a_lifting_surface_can_live_in_a_moved_and_rotated_part():
    """tests/freecad/spike_wing_in_part.py (roadmap 8.0.0, docs/SPIKE_8.0.0_LOCAL_FRAME.md): a wing with ribs, a spar,
    a comb and a cavity, wrapped in an App::Part, keeps its volumes and its local placements when the Part is moved
    and rotated; save / reload and undo; two wings of a real example share no object."""
    assert_passes(run_script(FREECAD_DIR / "spike_wing_in_part.py", timeout=600))


@needs_freecad
def test_the_planform_quantities_of_a_built_wing_are_those_of_its_rows():
    """tests/freecad/headless_wing_quantities.py (roadmap 8.0.6): area, span, taper, aspect ratio and MAC read from
    the ribs of a built wing equal the analytic values of its rows; the elliptic planform is within 0.5 percent of
    pi c0 s / 4; older wings and wings along another axis are refused with a message."""
    assert_passes(run_script(FREECAD_DIR / "headless_wing_quantities.py", timeout=300))


@needs_freecad
def test_the_manufacturing_method_is_kept_with_the_surface():
    """tests/freecad/headless_manufacturing.py: the method and its settings on the wing, without recompute, one undo each, kept by a
    save and reload; the export folder, the part names and the Manufacturing tab."""
    assert_passes(run_script(FREECAD_DIR / "headless_manufacturing.py", timeout=600))


@needs_freecad
def test_an_aileron_and_a_flap_are_cut_out_of_a_wing():
    """tests/freecad/headless_control_surface.py (roadmap 8.6.1): the wing and the moving part add up to the whole less the
    gap, ribs close the ends, lightening keeps its margin, removal and undo give the wing back, wrong requests are refused."""
    assert_passes(run_script(FREECAD_DIR / "headless_control_surface.py", timeout=600))


@needs_freecad
def test_the_root_incidence_sets_the_angle_of_the_root_rib_and_survives_split_merge_undo_reload():
    """tests/freecad/headless_root_incidence.py (roadmap 8.0.3): RootIncidence of the first panel sets the angle of the
    root rib, the ribs between interpolate to TipTwist, the next panels are untouched; undo / redo, save / reload,
    an old document, split and merge of the first panel, the facade function."""
    assert_passes(run_script(FREECAD_DIR / "headless_root_incidence.py", timeout=300))


@needs_freecad
def test_a_lifting_surface_has_a_role_and_an_old_document_is_a_wing():
    """tests/freecad/headless_wing_role.py (roadmap 8.0.1a): Wing.Role (wing / stabiliser / fin), buildWing(role=),
    the facade, the migration of a document saved before the property, and the example documents unchanged."""
    assert_passes(run_script(FREECAD_DIR / "headless_wing_role.py", timeout=600))


@needs_freecad
def test_a_lifting_surface_can_be_put_in_a_frame_of_its_own():
    """tests/freecad/headless_wing_frame.py (roadmap 8.0.1b): wrapWing puts a wing, its ribs, structure and cavity
    outputs in an App::Part without changing a shape, in one undo step; moving the frame leaves the local geometry;
    old cavity outputs are linked from their label; wings that cannot be framed are refused; the examples; the facade."""
    assert_passes(run_script(FREECAD_DIR / "headless_wing_frame.py", timeout=900))


@needs_freecad
def test_every_command_puts_what_it_creates_in_the_frame_of_the_wing():
    """tests/freecad/headless_commands_in_frame.py (roadmap 8.0.1c): the same operation on twin wings, one in the global
    frame and one in a moved and rotated frame: append / cut / merge a panel, planform, ribs per section, incidence and
    twist, rib editor, spar, comb, key, cavity, rebuilt sketches, converted older wing, the wizard with a frame."""
    assert_passes(run_script(FREECAD_DIR / "headless_commands_in_frame.py", timeout=1200))


@needs_freecad
def test_the_gui_scenario_wing_frame_passes():
    """tests/freecad/scenarios/wing_frame.py (roadmap 8.0.1c): frame a wing with the menu command, move it, edit a rib in
    the rib editor, three Undo and three Redo, every step checked on the ribs."""
    assert_passes(run_script(FREECAD_DIR / "scenarios" / "wing_frame.py", timeout=300))


@needs_freecad
def test_a_surface_is_a_half_and_its_computed_mirror():
    """tests/freecad/headless_wing_symmetry.py (roadmap 8.0.2): Symmetric / ShowMirror, the computed mirror of the panels
    (its volume is the volume of the half, it follows every change, also in a moved frame), the total span and area of the
    quantities, a whole elliptic wing, old documents and the examples unchanged, undo, the facade."""
    assert_passes(run_script(FREECAD_DIR / "headless_wing_symmetry.py", timeout=900))


@needs_freecad
def test_the_tail_example_has_the_analytic_positions_and_chords():
    """tests/freecad/headless_tail_example.py (roadmap 8.0.4): a main wing, a fin and a stabiliser (T-tail and conventional
    tail) built without an interface: position and chord of every rib, roles, symmetry, frames, quantities, the computed
    mirror, and examples/Tail-example.FCStd identical to a fresh build."""
    assert_passes(run_script(FREECAD_DIR / "headless_tail_example.py", timeout=900))


@needs_freecad
def test_the_data_of_a_plane_is_kept_and_described():
    """tests/freecad/headless_plane_data.py (roadmap 8.0.5, docs/DECISION_8.0.5_PLANE_DATA.md): every Plane of the examples
    opens, recomputes, saves and reloads with its fuselage reference dimensions, views file, wings and group; a plane saved
    without the properties gets them back; describe_plane reads them (and refuses what is not a plane)."""
    assert_passes(run_script(FREECAD_DIR / "headless_plane_data.py", timeout=600))


@needs_freecad
def test_the_gui_scenario_tail_example_runs_without_an_interface_for_what_does_not_need_one():
    """tests/freecad/scenarios/tail_example.py (roadmap 8.0.5): the example opens, its plane and surfaces are as described, the
    rib editor of a rib of the vertical fin applies and one undo restores it (the views of the objects and the task panel of the
    plane are checked only with an interface: see the real-GUI run in the plan)."""
    assert_passes(run_script(FREECAD_DIR / "scenarios" / "tail_example.py", timeout=300))


@needs_freecad
def test_the_thickness_of_the_ribs_is_set_per_panel_and_not_for_the_whole_wing():
    """tests/freecad/headless_panel_thickness.py: RibThickness per panel (kept when the ribs are rebuilt, the junction rib
    belongs to the panel before it), the rib editor scopes, the wing editor's thickness per panel, the facade, the wizard
    row key, old documents and the examples unchanged."""
    assert_passes(run_script(FREECAD_DIR / "headless_panel_thickness.py", timeout=900))


@needs_freecad
def test_the_selection_rule_of_the_editing_commands_holds_on_real_objects():
    """tests/freecad/headless_edit_commands.py: the wing, a panel, a rib, a structure element give the wing (global frame and own
    frame), the rib command takes only a rib, nothing selected takes the only wing, and the toolbars and the menu name only
    commands that exist."""
    assert_passes(run_script(FREECAD_DIR / "headless_edit_commands.py", timeout=600))


@needs_freecad
def test_the_wing_dock_follows_the_selection_and_the_documents():
    """tests/freecad/headless_wing_dock.py: what the dockable wing panel shows (chords, span, ribs), the selection both ways, the
    document observer (recompute, other document, deleted wing, closed document), an older wing, and shutdown (live.reload)."""
    assert_passes(run_script(FREECAD_DIR / "headless_wing_dock.py", timeout=600))


@needs_freecad
def test_every_menu_command_that_writes_is_one_undo_step():
    """tests/freecad/headless_menu_undo.py: insert / add a panel, ribs per section, planform, elliptic wing, create a plane / wing, rebuild,
    convert: ONE undo entry, one Undo and one Redo restore the whole document; a failing command leaves nothing."""
    assert_passes(run_script(FREECAD_DIR / "headless_menu_undo.py", timeout=900))


@needs_freecad
def test_one_wing_panel_is_edited_by_its_numbers_in_one_undo_step():
    """tests/freecad/headless_panel_edit.py: chords, span, sweep, dihedral, twist, ribs, thickness and NACA profile of ONE panel (what follows
    rigidly, what moves only the junction), apply to the whole wing, refused values, curved edges, one undo entry per edit."""
    assert_passes(run_script(FREECAD_DIR / "headless_panel_edit.py", timeout=900))


@needs_freecad
def test_the_wing_dock_edits_a_panel_in_one_undo_step_per_gesture():
    """tests/freecad/headless_wing_dock_edit.py: a field of the dock changes the model, one gesture is ONE undo step (committed on Enter / focus
    out / idle), Escape, hiding and another document abort it, apply to the whole wing, the profile, Insert / Duplicate / Delete, an elliptic wing."""
    assert_passes(run_script(FREECAD_DIR / "headless_wing_dock_edit.py", timeout=900))


@needs_freecad
def test_the_ribs_and_the_structure_are_views_of_the_wing_panel():
    """tests/freecad/headless_wing_dock_ribs.py: the ribs list with thumbnails, the shared RibForm (this rib / its panel / the whole wing, one undo
    step), the structure tab (a spar in one step, Undo, another wing), and the rib editor dialog being the same form."""
    assert_passes(run_script(FREECAD_DIR / "headless_wing_dock_ribs.py", timeout=900))


@needs_freecad
def test_the_wizard_and_the_wing_panel_share_one_panel_model():
    """tests/freecad/headless_wizard_panel.py: rows -> wing -> rows parity (rib thickness too), a panel edit is a table edit, the wizard creates the
    wing in one undo step, the Rib thickness column, From the selected wing."""
    assert_passes(run_script(FREECAD_DIR / "headless_wizard_panel.py", timeout=900))


@needs_freecad
@pytest.mark.parametrize("script", ["headless_plans.py", "headless_plan_scale.py", "headless_plan_trace.py", "headless_model_scale.py", "headless_sheet_cut.py", "headless_aircraft_wizard.py"])
def test_the_plans_and_the_model_scale_hold(script):
    """Roadmap 8.3: the plan images of an aircraft (8.3.1), their scale (8.3.2), the planform read off them (8.3.3) and the 1:n scale of the model (8.3.4)."""
    assert_passes(run_script(FREECAD_DIR / script, timeout=600))


@needs_freecad
def test_the_lightening_holes_keep_the_remaining_material():
    """Roadmap 8.4b.1 (tests/freecad/headless_lightening.py): circle, oblong, rounded rectangle and rectangle holes, the margin of remaining material (outline, obstacles,
    other holes), a hole reduced or refused, the remaining fraction, and a WingCutout of each shape in a rib (saved, reopened, a document of before keeps its rectangle)."""
    assert_passes(run_script(FREECAD_DIR / "headless_lightening.py", timeout=600))


@needs_freecad
def test_the_lightening_pattern_of_the_ribs_keeps_the_margin():
    """Roadmap 8.4b.2 (tests/freecad/headless_rib_lightening.py): a WingLightening on a wing with a spar: the holes keep MinMaterial to the outline, the spar slot and each other,
    a span range, a rib with a thickness, save / reopen, remove."""
    assert_passes(run_script(FREECAD_DIR / "headless_rib_lightening.py", timeout=900))


@needs_freecad
def test_the_lightening_is_in_the_structure_panel():
    """Roadmap 8.4b.4 (tests/freecad/headless_lightening_panel.py, offscreen Qt): the Lightening button, the list, the fields, the line of remaining material, undo, remove."""
    assert_passes(run_script(FREECAD_DIR / "headless_lightening_panel.py", timeout=900))


@needs_freecad
def test_a_comb_is_cut_at_the_edges_of_the_wing():
    """tests/freecad/headless_comb_envelope.py: a comb whose line leaves a tapered, swept wing keeps its position and its orientation and is cut where it meets the leading
    edge or the trailing edge; a comb inside is not touched; the body stays valid."""
    assert_passes(run_script(FREECAD_DIR / "headless_comb_envelope.py", timeout=600))


@needs_freecad
def test_a_new_wing_has_the_defaults_of_0_8_4b_thick_ribs_visible_root_rib_and_colours():
    """tests/freecad/headless_default_look.py: ribs of 3 mm, the first rib visible, the lightening of the profile shape from 0 %, the skin light blue at 50 %, the ribs a darker
    blue, the wing key and its sleeve in two colours."""
    assert_passes(run_script(FREECAD_DIR / "headless_default_look.py", timeout=600))


@needs_freecad
def test_the_web_of_a_comb_can_be_lightened_keeping_the_margin():
    """Roadmap 8.4b.3 (tests/freecad/headless_comb_lightening.py): holes in the web of a comb, one or more between two ribs: circle, oblong, rounded rectangle, rectangle, profile; the
    margin to the edges of the bay and between holes; reduced or left out; teeth, the edge of the wing, save / reopen, a comb of before."""
    assert_passes(run_script(FREECAD_DIR / "headless_comb_lightening.py", timeout=900))


@needs_freecad
def test_a_lightening_is_made_again_only_when_what_it_depends_on_changes():
    """tests/freecad/headless_lightening_reuse.py: a change of an element redoes it and what is after it, not the lightenings before it; a spar redoes them all."""
    assert_passes(run_script(FREECAD_DIR / "headless_lightening_reuse.py", timeout=600))


@needs_freecad
def test_abnormal_data_is_refused_with_a_message():
    """tests/freecad/headless_degenerate_inputs.py: a hull curve without edge, an empty sketch to continue, structure elements on a wing without root rib."""
    assert_passes(run_script(FREECAD_DIR / "headless_degenerate_inputs.py", timeout=600))


@needs_freecad
def test_the_lightened_wing_example_builds(tmp_path):
    """examples/lightened-wing.py (roadmap 8.4b.7), the wing of the lightening tutorial."""
    target = tmp_path / "LightenedWing.FCStd"
    assert_passes(run_script(FREECAD_DIR.parents[1] / "examples" / "lightened-wing.py", timeout=300, LIGHTENED_WING=str(target)), "written")
    assert target.exists()


@needs_freecad
def test_the_fuselage_is_built_from_its_stations():
    """Roadmap 8.7.1: volume and wetted area against analytic shapes, the facade, the station table, the scaling."""
    assert_passes(run_script(FREECAD_DIR / "headless_fuselage.py", timeout=1200), "ALL OK")
