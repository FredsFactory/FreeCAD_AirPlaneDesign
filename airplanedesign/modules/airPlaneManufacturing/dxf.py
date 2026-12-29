"""A minimal ASCII DXF (R12) writer: closed polylines, open polylines and texts on layers, in millimetres at 1:1. Nothing of FreeCAD."""

__title__ = "AirPlaneDesign - DXF writer"

LAYERS = {"CUT": 1, "MARK": 5, "TEXT": 7}  # AutoCAD colour numbers: red, blue, black / white


def _pairs(*values):
    return "".join("%s\n%s\n" % (code, value) for code, value in values)


def document(polylines, texts):
    """``polylines``: ``[(layer, [(x, y), ...], closed), ...]``; ``texts``: ``[(layer, x, y, height, text), ...]``."""
    out = [_pairs((0, "SECTION"), (2, "HEADER"), (9, "$INSUNITS"), (70, 4), (0, "ENDSEC")),
           _pairs((0, "SECTION"), (2, "TABLES"), (0, "TABLE"), (2, "LAYER"), (70, len(LAYERS)))]
    out += [_pairs((0, "LAYER"), (2, name), (70, 0), (62, colour), (6, "CONTINUOUS")) for name, colour in LAYERS.items()]
    out.append(_pairs((0, "ENDTAB"), (0, "ENDSEC"), (0, "SECTION"), (2, "ENTITIES")))
    for layer, points, closed in polylines:
        out.append(_pairs((0, "POLYLINE"), (8, layer), (66, 1), (70, 1 if closed else 0)))
        out += [_pairs((0, "VERTEX"), (8, layer), (10, "%.4f" % x), (20, "%.4f" % y)) for x, y in points]
        out.append(_pairs((0, "SEQEND"), (8, layer)))
    out += [_pairs((0, "TEXT"), (8, layer), (10, "%.4f" % x), (20, "%.4f" % y), (40, "%.2f" % height), (1, text)) for layer, x, y, height, text in texts]
    out.append(_pairs((0, "ENDSEC"), (0, "EOF")))
    return "".join(out)
