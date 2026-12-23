"""One undo step per edit (roadmap 8.1.4; the measurements are in ``docs/SPIKE_8.1.4_UNDO.md``).

``with undoStep(doc, "label"): ...`` opens a transaction, runs the edit, **recomputes**, and commits: one Undo takes everything back
(the ribs a recompute deletes and recreates belong to the step because the recompute runs before the commit). On any exception the
transaction is **aborted**, the first writes are taken back and no entry is left.

**Re-entrant**: FreeCAD transactions do not nest (an ``openTransaction`` inside an open one closes the first: two entries, and an Undo
that takes back only the inner edit). A step opened while another one of the same document is open just runs inside it, so a command
that calls another command, or an editor that calls a function with its own step, still makes ONE entry.

A live preview holds one step open for the length of a gesture: ``step = Step(doc, "label"); step.begin()``, then ``step.refresh()`` at each
change (a recompute), then ``step.commit()`` on release or ``step.abort()`` on Escape. Never leave a step open when the user stops
interacting: it would swallow the next unrelated edit.

Only the transaction API of the document is used (``openTransaction``, ``commitTransaction``, ``abortTransaction``, ``recompute``, ``Name``),
so the tests run on a fake."""

_open = {}  # document name -> the Step that opened its transaction


class Step:
    """One undo step of ``doc``. Use it with ``with``, or by hand for a live preview (``begin`` / ``refresh`` / ``commit`` / ``abort``)."""

    def __init__(self, doc, label, recompute=True):
        self.doc, self.label, self.recompute = doc, label, recompute
        self.state = "new"  # new -> open | inner -> done
        self.owner = None

    def begin(self):
        """Open the transaction, or join the one already open on this document. Returns True when this step opened it."""
        if self.state != "new":
            raise RuntimeError("the undo step %r was already begun" % self.label)
        outer = _open.get(self.doc.Name)
        if outer is not None:
            self.state, self.owner = "inner", outer
            return False
        self.doc.openTransaction(self.label)
        _open[self.doc.Name] = self
        self.state = "open"
        return True

    def refresh(self):
        """A step of a live preview: bring the model up to date (the transaction stays open)."""
        if self.state == "open":
            self.doc.recompute()

    def commit(self):
        """Recompute (so that what the recompute deletes or creates is part of the step), then commit. A no-op for a joined step."""
        if self.state == "inner":
            self.state = "done"
            return
        if self.state != "open":
            raise RuntimeError("the undo step %r is not open" % self.label)
        try:
            if self.recompute:
                self.doc.recompute()
        except BaseException:
            self.abort()
            raise
        _open.pop(self.doc.Name, None)
        self.state = "done"
        self.doc.commitTransaction()

    def abort(self):
        """Take back everything written since ``begin``, leave no entry. A joined step cannot abort alone: the exception it lets through aborts the
        outer one."""
        if self.state == "inner":
            self.state = "done"
            return
        if self.state != "open":
            return
        _open.pop(self.doc.Name, None)
        self.state = "done"
        self.doc.abortTransaction()

    def __enter__(self):
        self.begin()
        return self

    def __exit__(self, exc_type, exc, tb):
        if exc_type is None:
            self.commit()
        else:
            self.abort()
        return False


def undoStep(doc, label, recompute=True):
    """``with undoStep(doc, label):`` see the module text."""
    return Step(doc, label, recompute)


def inStep(doc):
    """True while an undo step of ``doc`` is open."""
    return doc.Name in _open
