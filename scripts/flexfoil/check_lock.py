"""Check that a ``Cargo.lock`` only lost entries: ``python check_lock.py <published> <current>``.

The lock published in the sources of FlexFoil also lists crates that the sources do not hold, so ``--locked`` refuses
it as it is. cargo drops those entries; this fails if it changed or added any version on the way."""

import re
import sys


def pins(path):
    """``{(name, version, checksum)}`` of a lock file."""
    with open(path, encoding="utf-8") as lock:
        blocks = lock.read().split("[[package]]")[1:]

    def value(block, key):
        found = re.search(r'^%s = "(.*)"' % key, block, re.M)
        return found.group(1) if found else ""

    return {(value(b, "name"), value(b, "version"), value(b, "checksum")) for b in blocks}


def main(published, current):
    new = sorted(pins(current) - pins(published))
    if new or not pins(current):
        print("FAIL not in the published lock: %s" % new)
        return 1
    print("PASS %d crates, all at their published version" % len(pins(current)))
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))
