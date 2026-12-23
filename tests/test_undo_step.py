"""``airplanedesign.undo``: one undo step per edit, re-entrant, aborted on error (roadmap 8.1.4). On a fake document that records the calls,
so the order (recompute BEFORE commit) and the counts are checked exactly; the real FreeCAD behaviour is in ``headless_menu_undo.py``."""
import pytest

from airplanedesign import undo as U


class FakeDoc:
    def __init__(self, name="D"):
        self.Name = name
        self.calls = []

    def openTransaction(self, label):
        self.calls.append(("open", label))

    def commitTransaction(self):
        self.calls.append(("commit",))

    def abortTransaction(self):
        self.calls.append(("abort",))

    def recompute(self):
        self.calls.append(("recompute",))


@pytest.fixture(autouse=True)
def clean():
    U._open.clear()
    yield
    U._open.clear()


def test_one_step_opens_recomputes_then_commits_in_that_order():
    doc = FakeDoc()
    with U.undoStep(doc, "edit"):
        doc.calls.append(("write",))
    assert doc.calls == [("open", "edit"), ("write",), ("recompute",), ("commit",)]


def test_the_recompute_can_be_skipped():
    doc = FakeDoc()
    with U.undoStep(doc, "edit", recompute=False):
        pass
    assert doc.calls == [("open", "edit"), ("commit",)]


def test_an_exception_aborts_without_recompute_or_commit_and_propagates():
    doc = FakeDoc()
    with pytest.raises(ValueError):
        with U.undoStep(doc, "edit"):
            doc.calls.append(("write",))
            raise ValueError("boom")
    assert doc.calls == [("open", "edit"), ("write",), ("abort",)]
    assert not U.inStep(doc)


def test_a_failing_recompute_aborts_the_step():
    doc = FakeDoc()

    def failing():
        doc.calls.append(("recompute",))
        raise RuntimeError("recompute failed")

    doc.recompute = failing
    with pytest.raises(RuntimeError):
        with U.undoStep(doc, "edit"):
            pass
    assert doc.calls == [("open", "edit"), ("recompute",), ("abort",)]
    assert not U.inStep(doc)


def test_a_step_inside_a_step_joins_it_one_open_one_commit():
    doc = FakeDoc()
    with U.undoStep(doc, "outer"):
        with U.undoStep(doc, "inner"):
            doc.calls.append(("write",))
        assert U.inStep(doc)  # the inner exit did not close the outer
    assert doc.calls == [("open", "outer"), ("write",), ("recompute",), ("commit",)]
    assert not U.inStep(doc)


def test_an_exception_in_the_inner_step_aborts_the_outer_once():
    doc = FakeDoc()
    with pytest.raises(KeyError):
        with U.undoStep(doc, "outer"):
            with U.undoStep(doc, "inner"):
                raise KeyError("x")
    assert doc.calls == [("open", "outer"), ("abort",)]
    assert not U.inStep(doc)


def test_an_exception_caught_inside_the_outer_step_still_commits_it():
    """The inner step failed but the caller handled it: the outer step goes on and commits what was written."""
    doc = FakeDoc()
    with U.undoStep(doc, "outer"):
        try:
            with U.undoStep(doc, "inner"):
                raise KeyError("x")
        except KeyError:
            pass
    assert doc.calls == [("open", "outer"), ("recompute",), ("commit",)]


def test_two_documents_are_independent():
    a, b = FakeDoc("A"), FakeDoc("B")
    with U.undoStep(a, "a"):
        with U.undoStep(b, "b"):
            assert U.inStep(a) and U.inStep(b)
    assert a.calls == [("open", "a"), ("recompute",), ("commit",)]
    assert b.calls == [("open", "b"), ("recompute",), ("commit",)]


def test_a_second_step_after_the_first_is_a_new_entry():
    doc = FakeDoc()
    with U.undoStep(doc, "one"):
        pass
    with U.undoStep(doc, "two"):
        pass
    assert [c for c in doc.calls if c[0] == "open"] == [("open", "one"), ("open", "two")]


def test_a_live_preview_refreshes_many_times_in_one_transaction_then_commits():
    doc = FakeDoc()
    step = U.Step(doc, "preview")
    assert step.begin() is True
    for _ in range(3):
        step.refresh()
    step.commit()
    assert doc.calls == [("open", "preview")] + [("recompute",)] * 3 + [("recompute",), ("commit",)]
    assert not U.inStep(doc)


def test_a_live_preview_aborted_leaves_no_entry():
    doc = FakeDoc()
    step = U.Step(doc, "preview")
    step.begin()
    step.refresh()
    step.abort()
    assert doc.calls == [("open", "preview"), ("recompute",), ("abort",)]
    assert not U.inStep(doc)
    step.abort()  # harmless the second time
    assert doc.calls.count(("abort",)) == 1


def test_a_preview_started_inside_a_step_joins_it_and_cannot_abort_alone():
    doc = FakeDoc()
    with U.undoStep(doc, "outer"):
        step = U.Step(doc, "preview")
        assert step.begin() is False
        step.abort()  # joined: nothing to abort on its own
        assert U.inStep(doc)
    assert doc.calls == [("open", "outer"), ("recompute",), ("commit",)]


def test_a_step_cannot_be_begun_twice_or_committed_before_it_is_open():
    doc = FakeDoc()
    step = U.Step(doc, "x")
    with pytest.raises(RuntimeError):
        step.commit()
    step.begin()
    with pytest.raises(RuntimeError):
        step.begin()
    step.abort()
