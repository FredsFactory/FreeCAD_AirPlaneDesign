"""The guide of the control surfaces, behind the help button of the Structure tab (roadmap 8.6.11). HTML through ``translate``, so the French guide is in
the catalog; the long version with the example is ``docs/CONTROL_SURFACE_TUTORIAL.md``."""

__title__ = "AirPlaneDesign - structure guide"

from airplanedesign.i18n import translate


def controlSurfaceGuide():
    """How to make a control surface, and one that goes beyond the fin, as HTML."""
    return ("<h3>%s</h3><ol><li>%s</li><li>%s</li></ol><h3>%s</h3><p>%s</p><ol><li>%s</li><li>%s</li><li>%s</li></ol>"
            "<p><code>40 0 78; 90 0 68; 122 0 30</code></p><ul><li>%s</li><li>%s</li><li>%s</li></ul>") % (
        translate("StructureHelp", "Control surfaces"),
        translate("StructureHelp", "Press <b>Aileron</b> / <b>Flap</b> (wing), <b>Elevator</b> (stabiliser) or <b>Rudder</b> (fin) in the toolbar."),
        translate("StructureHelp", "Select it in the list, then set where it starts and ends along the span, the <b>chord position</b> of its hinge (%) and its gap."),
        translate("StructureHelp", "A part that goes beyond the fin"),
        translate("StructureHelp", "Most rudders go on under the fin, or carry a horn above it. Give that part its own outline:"),
        translate("StructureHelp", "Set the hinge first: the outline is measured from it."),
        translate("StructureHelp", "In <b>Outline below the root</b> (or <b>above the tip</b>), type one station per group, the groups separated by <b>;</b>"),
        translate("StructureHelp", "A station is <b>distance front rear</b> in mm: the distance beyond that end of the surface, then where the part starts and ends, measured from the hinge line carried on straight. Press Enter."),
        translate("StructureHelp", "<b>front</b> = 0 starts at the hinge; a negative front reaches ahead of it (balance horn)."),
        translate("StructureHelp", "The distances grow from the end of the surface; the rear is behind the front and behind the hinge."),
        translate("StructureHelp", "Empty the field to remove the part. The wing quantities do not count it."),
    )
