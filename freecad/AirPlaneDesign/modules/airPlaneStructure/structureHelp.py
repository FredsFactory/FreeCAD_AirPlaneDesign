"""The help of the Structure tab: one short guide for each type of element, behind the help button of the selected element. HTML through ``translate``,
so it follows the language of FreeCAD. The long version about control surfaces is ``docs/CONTROL_SURFACE_TUTORIAL.md``."""

__title__ = "AirPlaneDesign - structure guides"

from freecad.AirPlaneDesign.i18n import translate

EXAMPLE = "40 0 78; 90 0 68; 122 0 30"  # the rudder of the tutorial


def _page(title, intro, items):
    return "<h3>%s</h3><p>%s</p><ul>%s</ul>" % (title, intro, "".join("<li>%s</li>" % item for item in items))


def _spar():
    return _page(translate("StructureHelp", "Spar"), translate("StructureHelp", "A strip or a tube along the span, through the ribs, which are cut for it."), [
        translate("StructureHelp", "<b>Starts at</b> / <b>Ends at</b>: its range along the span; <b>Chord position</b> at the start and at the end (%)."),
        translate("StructureHelp", "<b>Orientation</b>: at a percentage of the chord, straight, or following the leading edge."),
        translate("StructureHelp", "<b>Width</b> (or diameter of a tube), <b>Height</b> of a strip, <b>Wall</b> of a tube (0 = solid rod)."),
        translate("StructureHelp", "<b>Height in the profile</b>: centred on the mean line, free, or flush with the top or the bottom."),
        translate("StructureHelp", "<b>Clearance</b>: the room left around it in the ribs."),
        translate("StructureHelp", "With a spar selected, the toolbar can add a comb in front of it, behind it, or one under and one over a strip."),
    ])


def _key(element):
    if getattr(element, "Pivot", False):
        return _page(translate("StructureHelp", "All-moving surface"), translate("StructureHelp", "The whole surface turns on a straight rod at a quarter of the root chord."), [
            translate("StructureHelp", "<b>Rod diameter</b> and <b>Length</b>: the ribs the rod crosses are drilled for it."),
            translate("StructureHelp", "The skin is not cut. Remove the pivot to get the ribs back."),
            translate("StructureHelp", "An all-moving surface has no other control surface."),
        ])
    return _page(translate("StructureHelp", "Wing key"), translate("StructureHelp", "A rod that joins the wing to the fuselage or to the other wing, in a sleeve glued in the ribs."), [
        translate("StructureHelp", "<b>Orientation</b>: straight, inclined like the leading edge, or through a percentage of the chord."),
        translate("StructureHelp", "<b>Starts at</b> and <b>Length</b> along the span; <b>Rod diameter</b>; diameter and length of the <b>sleeve</b>."),
    ])


def _comb():
    return _page(translate("StructureHelp", "Comb"), translate("StructureHelp", "A web along the span that holds the ribs: the comb and the ribs are slotted into each other."), [
        translate("StructureHelp", "<b>Orientation</b>: at a percentage of the chord, straight, following the leading edge or the trailing edge. The fields that are not used are greyed."),
        translate("StructureHelp", "<b>Bottom</b> and <b>top edge</b>: follow the profile or its mean line, with an offset."),
        translate("StructureHelp", "<b>Slots</b>: depth, width and fit; <b>Side</b> says from which edge they open."),
        translate("StructureHelp", "<b>Split</b>: cut a long comb in parts, joined by teeth."),
        translate("StructureHelp", "<b>Holes</b>: lighten the web, keeping at least the material asked."),
    ])


def _lightening():
    return _page(translate("StructureHelp", "Lightening"), translate("StructureHelp", "Holes in the ribs, to make them lighter. The panel says how much material is left."), [
        translate("StructureHelp", "<b>Span</b> and <b>chord</b> ranges: where the holes are."),
        translate("StructureHelp", "<b>Count</b>, <b>shape</b>, <b>height</b> and corner radius of the holes."),
        translate("StructureHelp", "<b>Material around</b>: never less than this is left around a hole and around the spars."),
    ])


def _cutout():
    return _page(translate("StructureHelp", "Cut-out"), translate("StructureHelp", "One hole through the ribs, for a cable or a tube."), [
        translate("StructureHelp", "<b>Chord position</b> and <b>height</b> above the chord line: where it is."),
        translate("StructureHelp", "<b>Shape</b>, <b>width</b>, <b>height</b> and corner radius."),
    ])


def _control(element):
    basic = _page(translate("StructureHelp", "Control surface"), translate("StructureHelp", "The part behind the hinge line: its skin and ribs are cut out of the wing, and ribs close the two ends."), [
        translate("StructureHelp", "<b>Starts at</b> / <b>Ends at</b>: its range along the span."),
        translate("StructureHelp", "<b>Chord position</b> at the start and at the end: the hinge line (% of the chord)."),
        translate("StructureHelp", "<b>Gap</b>: the room at the hinge line and at each end."),
    ])
    if str(getattr(element, "Kind", "")) != "rudder":
        return basic + "<p>%s</p>" % translate("StructureHelp", "A surface that reaches the root or the tip can go beyond it, with <b>Outline below the root</b> or <b>above the tip</b>.")
    return basic + "<h3>%s</h3><p>%s</p><ol><li>%s</li><li>%s</li><li>%s</li></ol><p><code>%s</code></p><ul><li>%s</li><li>%s</li><li>%s</li></ul>" % (
        translate("StructureHelp", "A part that goes beyond the fin"),
        translate("StructureHelp", "Most rudders go on under the fin, or carry a horn above it. Give that part its own outline:"),
        translate("StructureHelp", "Set the hinge first: the outline is measured from it."),
        translate("StructureHelp", "In <b>Outline below the root</b> (or <b>above the tip</b>), type one station per group, the groups separated by <b>;</b>"),
        translate("StructureHelp", "A station is <b>distance front rear</b> in mm: the distance beyond that end of the surface, then where the part starts and ends, measured from the hinge line carried on straight. Press Enter."),
        EXAMPLE,
        translate("StructureHelp", "<b>front</b> = 0 starts at the hinge; a negative front reaches ahead of it (balance horn)."),
        translate("StructureHelp", "The distances grow from the end of the surface; the rear is behind the front and behind the hinge."),
        translate("StructureHelp", "Empty the field to remove the part. The wing quantities do not count it."),
    )


def elementGuide(element):
    """The help of the type of ``element``, as HTML; empty for an unknown type."""
    kind = type(element.Proxy).__name__
    if kind == "ControlSurface":
        return _control(element)
    if kind == "WingKey":
        return _key(element)
    pages = {"WingSpar": _spar, "WingComb": _comb, "WingLightening": _lightening, "WingCutout": _cutout}
    return pages[kind]() if kind in pages else ""
