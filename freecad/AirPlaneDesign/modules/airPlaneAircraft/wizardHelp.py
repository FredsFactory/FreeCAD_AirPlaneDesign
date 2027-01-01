"""The guides of the wizards (roadmap 0.8.4): what to do at each step, in words, and what comes next.

``aircraftGuide(page)`` is the text of the Help button of a page of the aircraft wizard (0: the aircraft, 1: the three views, 2: the generation), ``sheetGuide()`` the one of
the dialog that cuts the sheet, ``nextStep(done, tail)`` which step of page 2 to do next (the hint under the buttons), ``showGuide`` a window with the text. The texts are
HTML and go through ``translate``, so the French guide is in the catalog.
"""

__title__ = "AirPlaneDesign - wizard guides"

from freecad.AirPlaneDesign.i18n import translate

ORDER = ("sheet", "scale", "points", "wing", "tail", "fin")  # the steps of page 2 in the order they are done


def nextStep(done, tail):
    """The first step of page 2 not done yet, or None when all are (``done``: the keys of the steps done; a V tail has no fin step)."""
    for key in ORDER:
        if key == "fin" and tail == "v":
            continue
        if key not in done:
            return key
    return None


def nextHint(done, tail):
    """The sentence under the buttons of page 2: what to do now."""
    hints = {
        "sheet": translate("WizardHelp", "Next: a. cut the three-view sheet (or add your own plans first with Plans > Add a plan image...)."),
        "scale": translate("WizardHelp", "Next: b. scale the plans: click the two wing tips on the top plan, then the nose and the tail."),
        "points": translate("WizardHelp", "Next: c. click on the profile the nose and the leading edge of the root of each surface."),
        "wing": translate("WizardHelp", "Next (optional): d. read the shape of the wing, station by station."),
        "tail": translate("WizardHelp", "Next (optional): e. read the shape of the stabiliser or of the V tail."),
        "fin": translate("WizardHelp", "Next (optional): f. read the shape of the fin."),
    }
    key = nextStep(done, tail)
    if key is None:
        return translate("WizardHelp", "All the steps are done: click Next to see the summary.")
    return hints[key] + " " + translate("WizardHelp", "You can click Next at any time: what is not read takes the proportions of the span.")


def stepExplanation(key):
    """A few words on how to do the step ``key`` of page 2, for the panel that stays on the screen while the points are clicked."""
    texts = {
        "scale": translate("WizardHelp", "Click the two ends of a length you know: the two wing tips (the span of page 1), so that the plan is scaled to it. Then the nose and the end of the tail on the top plan and on the profile: the profile takes the length measured on the top plan. The wheel zooms, a drag with another button turns the view."),
        "points": translate("WizardHelp", "On the profile, click where the nose is, then where the front edge of the wing meets the fuselage, then the same for the stabiliser (or V tail) and for the fin. Only the position along the fuselage and the height count."),
        "wing": translate("WizardHelp", "For each station, from the root to the tip, click the front edge (leading edge) then the rear edge (trailing edge) of the wing on the plan. The root is on the axis of the fuselage; a junction is where the wing changes shape."),
        "tail": translate("WizardHelp", "Click the front edge (leading edge) then the rear edge (trailing edge) of the surface at its root and at its tip, on the top plan."),
        "fin": translate("WizardHelp", "On the profile, click the front edge (leading edge) then the rear edge (trailing edge) of the fin at its foot and at its tip."),
        "fuselage": translate("WizardHelp", "Follow the top then the bottom line of the fuselage on the profile, then one side on the top plan, each from the very tip of the nose to the tail, with more points where it bends. Leave the canopy out. The wheel zooms."),
    }
    return texts.get(key, "")


def aircraftGuide(page, tail="conventional"):
    """The guide of ``page`` of the aircraft wizard, as HTML."""
    if page == 0:
        return "<h3>%s</h3><ul><li>%s</li><li>%s</li><li>%s</li><li>%s</li></ul><p>%s</p>" % (
            translate("WizardHelp", "1. The aircraft"),
            translate("WizardHelp", "<b>Name</b> and <b>description</b>: they go on the aircraft in the tree."),
            translate("WizardHelp", "<b>Target span</b>: the wing tip to wing tip, in mm. The plans are scaled on it and, without plans, the wing and the tail are drawn in proportion to it."),
            translate("WizardHelp", "<b>Profiles</b>: a NACA code such as <code>NACA 2412</code> (four digits) or the path of a <code>.dat</code> file. Plank (flat plate) profiles will come later."),
            translate("WizardHelp", "<b>Tail</b>: <i>conventional</i> is a stabiliser and a fin; <i>V tail</i> is one surface on each side, tilted by the <b>angle of the V</b> (about 35 to 45 degrees)."),
            translate("WizardHelp", "Click <b>Next</b>. If you have no drawing of the aircraft you can go straight to the end: it will be made from proportions and you can change every surface afterwards."),
        )
    if page == 2:
        return "<h3>%s</h3><ul><li>%s</li><li>%s</li><li>%s</li><li>%s</li></ul>" % (
            translate("WizardHelp", "3. The fuselage"),
            translate("WizardHelp", "<b>Make the fuselage</b>: the wing is put high, in the middle or low on it and the tail rests on it."),
            translate("WizardHelp", "<b>Seats</b>: what the wing and the tail take is cut out of the fuselage."),
            translate("WizardHelp", "<b>Formers and stringers</b>: the traditional structure, to adjust afterwards in the panel."),
            translate("WizardHelp", "<b>Read the outlines</b> (optional): the shape of the drawing, from the profile and the top plan. Without them the fuselage is a plain one."),
        )
    if page == 1:
        fin = "" if tail == "v" else "<li><b>f. %s</b> %s</li>" % (translate("WizardHelp", "Shape of the fin."), translate("WizardHelp", "On the <i>profile</i>, from the foot of the fin to its tip."))
        stab = translate("WizardHelp", "Shape of the V tail.") if tail == "v" else translate("WizardHelp", "Shape of the stabiliser.")
        stab_text = translate("WizardHelp", "On the <i>top plan</i>, like the wing (one panel is enough). For a V tail the top view shows the halves shortened by the angle: the program corrects it.")
        return ("<h3>%s</h3><p>%s</p><ol type='a'>"
                "<li><b>%s</b> %s</li><li><b>%s</b> %s</li><li><b>%s</b> %s</li><li><b>%s</b> %s</li><li><b>e. %s</b> %s</li>%s</ol><p>%s</p><p>%s</p>") % (
            translate("WizardHelp", "2. The three views"),
            translate("WizardHelp", "All of this page is optional. Every button hides the wizard while you click in the 3D view; the line at the bottom of the window says which point is next and <b>Escape</b> cancels the step. A step can be done again."),
            translate("WizardHelp", "a. Cut the three-view sheet."), translate("WizardHelp", "Choose the image of the drawing, draw a rectangle around each view (or choose a numbered proposal), turn each view until the nose is to the left, tick that you checked the previews. If you already have one image per view, add them with Plans &gt; Add a plan image... instead."),
            translate("WizardHelp", "b. Scale the plans."), translate("WizardHelp", "Click the two wing tips on the top plan (the span of page 1 is the length), then on the nose-on plan if there is one, then the nose and the end of the tail on the top plan and on the profile."),
            translate("WizardHelp", "c. Main points."), translate("WizardHelp", "On the <i>profile</i>, click: the nose; the leading edge of the root of the wing; the leading edge of the root of the stabiliser (or V tail); of the fin. The <i>root leading edge</i> is where the front edge of a surface meets the axis of the fuselage."),
            translate("WizardHelp", "d. Shape of the wing."), translate("WizardHelp", "Give the number of panels (2 for a wing that is straight then tapered), then on the <i>top plan</i> click, from the root to the tip and for each station (root, junctions, tip) the <b>leading edge</b> then the <b>trailing edge</b>; then one point on the wing at each station on the nose-on plan, for the dihedral."),
            stab, stab_text,
            fin,
            translate("WizardHelp", "<b>Order</b>: a, b and c are done before d, e and f, because the shapes are measured in millimetres on scaled plans."),
            translate("WizardHelp", "Reopen this wizard later with Edit the aircraft... if a point was badly clicked: the other steps are kept."),
        )
    return "<h3>%s</h3><ul><li>%s</li><li>%s</li><li>%s</li><li>%s</li></ul>" % (
        translate("WizardHelp", "4. The generation"),
        translate("WizardHelp", "The summary says, for each surface, its profile, its panels and whether its shape was <i>read on the plans</i> or comes from the <i>proportions of the span</i>."),
        translate("WizardHelp", "<b>Generate the aircraft</b> makes the plane with its wing at the origin and the tail surfaces in frames of their own at the points you clicked, in one undo step (Ctrl+Z takes everything back)."),
        translate("WizardHelp", "The plans are then moved so that they sit on the model: the root leading edge of the wing at the origin."),
        translate("WizardHelp", "<b>Back</b> changes anything; <b>Cancel</b> before the end removes the aircraft made for the plans."),
    )


def sheetGuide():
    """The guide of the dialog that cuts a three-view sheet, as HTML."""
    return "<h3>%s</h3><ol><li>%s</li><li>%s</li><li>%s</li><li>%s</li><li>%s</li></ol><p>%s</p>" % (
        translate("WizardHelp", "Cutting a three-view sheet"),
        translate("WizardHelp", "Choose a view on the right (top, nose-on, profile): it is the <b>chosen view</b>."),
        translate("WizardHelp", "Give it a rectangle: <b>drag</b> on the empty sheet, or click <b>Suggest rectangles</b> and click a numbered dashed rectangle (or choose its number in the list of the view). The wheel zooms."),
        translate("WizardHelp", "Adjust it: drag an <b>edge</b> or a <b>corner</b> to resize, the <b>inside</b> to move. Keep the whole view inside and as little as possible of the others."),
        translate("WizardHelp", "<b>Turn</b> the view until the preview is the right way up: <b>the nose to the left</b> for the top view and the profile, for the nose-on view (seen from the nose) the right wing of the aircraft is on the LEFT of the drawing. The +90 / -90 buttons are quarter turns; the box takes any angle (a crooked scan needs half a degree). If a view is drawn the other way round (the nose to the right) or upside down, tick <b>Mirror left-right</b> or <b>Mirror top-bottom</b>: the mirror is done before the rotation."),
        translate("WizardHelp", "Look at the three previews, tick <b>I checked the previews</b>, then <b>Add the plans</b>."),
        translate("WizardHelp", "Views that touch make one block in the proposal: draw those rectangles yourself. You can reopen this dialog later with Plans &gt; Edit the three-view cut..."),
    )


def showGuide(parent, title, html, keep):
    """Show ``html`` in a small window that does not block the wizard (not modal: a modal dialog and a wizard that hides itself do not go together). ``keep``: a list
    that holds the window so that it is not collected. Returns the window."""
    from PySide import QtCore, QtWidgets

    window = QtWidgets.QDialog(parent)
    window.setWindowTitle(title)
    window.setWindowModality(QtCore.Qt.NonModal)
    window.resize(560, 520)
    layout = QtWidgets.QVBoxLayout(window)
    browser = QtWidgets.QTextBrowser()
    browser.setHtml(html)
    layout.addWidget(browser)
    close = QtWidgets.QPushButton(translate("WizardHelp", "Close"))
    close.clicked.connect(window.close)
    layout.addWidget(close)
    window.setAttribute(QtCore.Qt.WA_DeleteOnClose)
    keep.append(window)
    window.destroyed.connect(lambda _o=None, w=window: keep.remove(w) if w in keep else None)
    window.show()
    window.raise_()
    return window
