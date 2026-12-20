"""Copy and paste of the panel table of the wing wizard, as text.

The text is tab separated, one panel per line with a header line, so it goes to and
comes from a spreadsheet unchanged. Free of any FreeCAD or Qt import (tested with pytest).
"""

import re


def _fmt(value):
    if value in (None, ""):
        return ""
    value = float(value)
    return str(int(value)) if value == int(value) else ("%.6g" % value)


def rowsToText(rows, keys, labels=None):
    """``rows`` (dicts, values numbers, numeric text or empty) as tab separated text, with a
    header line of ``labels`` (the keys when not given)."""
    header = "\t".join(labels if labels is not None else keys)
    lines = [header]
    for row in rows:
        lines.append("\t".join(_fmt(row.get(k)) for k in keys))
    return "\n".join(lines) + "\n"


def _split(line):
    if "\t" in line:
        return [c.strip() for c in line.split("\t")]
    if ";" in line:
        return [c.strip() for c in line.split(";")]
    return re.split(r"\s+", line.strip())


def _number(cell):
    """A number from text (a decimal comma is accepted); ``None`` for an empty cell; ``ValueError`` otherwise."""
    cell = cell.strip().replace(",", ".")
    if cell == "":
        return None
    return float(cell)


def textToRows(text, keys):
    """The rows of ``text`` as dicts ``{key: float or None}``. A first line that is not made of
    numbers is a header and is skipped; a line may have fewer columns than ``keys`` (the
    rest stay empty), not more. ``ValueError`` (with the line number) on a bad cell, too many
    columns, or no data."""
    lines = [ln for ln in text.replace("\r\n", "\n").replace("\r", "\n").split("\n") if ln.strip()]
    rows = []
    for number, line in enumerate(lines, 1):
        cells = _split(line)
        try:
            values = [_number(c) for c in cells]
        except ValueError:
            if number == 1:
                continue  # the header
            raise ValueError("line %d: %r is not a number" % (number, line.strip()))
        if len(values) > len(keys):
            raise ValueError("line %d: %d columns, the table has %d" % (number, len(values), len(keys)))
        rows.append({k: (values[i] if i < len(values) else None) for i, k in enumerate(keys)})
    if not rows:
        raise ValueError("nothing to paste: no panel line found")
    return rows
