"""The colours the model is drawn in (roadmap 0.8.4b): one place for the 3D view, so that a wing reads at a glance.

* the **skin** of the wing (its panels): light blue, 50 % transparent, so that what is inside shows through;
* the **ribs**: a blue darker than the skin;
* the **wing key** (the rod that joins the two half-wings) and its **sleeve**: two different colours.

Colours are ``(r, g, b)`` floats from 0 to 1, as FreeCAD's ``ShapeColor`` takes them; the transparency is a percentage. ``paint(view, colour, transparency)`` sets them on a view
object when it has the properties (a view object of a document made without the interface has none).
"""

__title__ = "AirPlaneDesign - colours of the model"

SKIN = (0.62, 0.80, 0.96)  # light blue
SKIN_TRANSPARENCY = 50  # %
RIB = (0.10, 0.27, 0.60)  # a blue darker than the skin
KEY = (0.90, 0.49, 0.13)  # the rod of the wing key: orange
SLEEVE = (0.15, 0.68, 0.38)  # its sleeve: green


def paint(view, colour, transparency=None):
    """Give the view object ``view`` the ``colour`` (and the ``transparency``, %), when it can take them. Returns True when it did."""
    if view is None:
        return False
    try:
        view.ShapeColor = colour
        if transparency is not None:
            view.Transparency = int(transparency)
    except (AttributeError, TypeError, ValueError):
        return False
    return True
TABS = (0.85, 0.65, 0.20)  # the building tabs, cut off once the surface is built: a light wood
