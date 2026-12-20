"""Copy and paste of the wizard's panel table as text."""
import pytest

from airplanedesign.core import wizardtable as wt

KEYS = ["span", "root_chord", "tip_chord", "sweep", "dihedral", "twist", "ribs", "cavity"]
LABELS = ["Span", "Root chord", "Tip chord", "Sweep", "Dihedral", "Twist", "Ribs", "Cavity wall"]
ROWS = [
    {"span": 400, "root_chord": 250, "tip_chord": 200, "sweep": 30, "dihedral": 0, "twist": 0, "ribs": 2, "cavity": None},
    {"span": 300.5, "root_chord": 200, "tip_chord": 150, "sweep": 40, "dihedral": 60, "twist": -2.5, "ribs": 1},
]


def test_round_trip():
    text = wt.rowsToText(ROWS, KEYS, LABELS)
    assert text.splitlines()[0] == "\t".join(LABELS)
    back = wt.textToRows(text, KEYS)
    assert [r["span"] for r in back] == [400.0, 300.5]
    assert back[1]["twist"] == -2.5
    assert back[0]["cavity"] is None and back[1]["cavity"] is None


def test_header_is_optional():
    assert len(wt.textToRows("400\t250\t200\t30\t0\t0\t2\t\n", KEYS)) == 1


def test_decimal_comma_and_semicolons():
    rows = wt.textToRows("Span;Root;Tip\n400,5;250;200\n", KEYS)
    assert rows[0]["span"] == 400.5 and rows[0]["tip_chord"] == 200.0 and rows[0]["sweep"] is None


def test_spaces_separate_columns():
    assert wt.textToRows("400 250 200", KEYS)[0]["tip_chord"] == 200.0


def test_windows_line_ends_and_blank_lines():
    assert len(wt.textToRows("Span\tRoot\r\n\r\n400\t250\r\n300\t200\r\n", KEYS)) == 2


def test_too_many_columns():
    with pytest.raises(ValueError, match="line 1"):
        wt.textToRows("1\t2\t3\t4\t5\t6\t7\t8\t9", KEYS)


def test_bad_cell_names_its_line():
    with pytest.raises(ValueError, match="line 3"):
        wt.textToRows("Span\tRoot\n400\t250\n40x\t250\n", KEYS)


def test_nothing_to_paste():
    with pytest.raises(ValueError):
        wt.textToRows("Span\tRoot\n\n", KEYS)
    with pytest.raises(ValueError):
        wt.textToRows("", KEYS)
