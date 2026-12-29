"""The links of the README and of the user guides lead somewhere: a relative link names a file that exists, an ``#anchor`` a heading
that exists in the target (GitHub's rule for the slug). Roadmap 8.1.8."""
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DOCUMENTS = [ROOT / "README.md", ROOT / "docs" / "USER_GUIDE.md", ROOT / "docs" / "USER_GUIDE.fr.md", ROOT / "docs" / "LIGHTENING_TUTORIAL.md", ROOT / "docs" / "CONTROL_SURFACE_TUTORIAL.md"]
LINK = re.compile(r"\]\(([^)\s]+)\)")


def slug(heading):
    """GitHub's anchor of a heading: lower case, punctuation dropped, spaces to hyphens (accents are kept)."""
    text = re.sub(r"[`*_]", "", heading.strip().lower())
    text = re.sub(r"[^\w\s-]", "", text, flags=re.UNICODE)
    return re.sub(r"\s", "-", text)


def headings(path):
    in_code = False
    out = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("```"):
            in_code = not in_code
        match = None if in_code else re.match(r"^#{1,6}\s+(.*)$", line)
        if match:
            out.add(slug(match.group(1)))
    return out


def links(path):
    for match in LINK.finditer(path.read_text(encoding="utf-8")):
        target = match.group(1)
        if not re.match(r"^(https?:|mailto:)", target):
            yield target


@pytest.mark.parametrize("document", DOCUMENTS, ids=lambda p: p.name)
def test_every_relative_link_and_anchor_exists(document):
    broken = []
    for target in links(document):
        file_part, _, anchor = target.partition("#")
        path = (document.parent / file_part).resolve() if file_part else document
        if not path.exists():
            broken.append("%s: no such file" % target)
        elif anchor and path.suffix == ".md" and anchor not in headings(path):
            broken.append("%s: no such heading" % target)
    assert not broken, broken


def test_the_animations_of_the_readme_and_of_the_changelog_are_in_the_repository():
    assert (ROOT / "docs" / "images" / "wing-demo.gif").exists()
    assert (ROOT / "docs" / "images" / "aircraft-wizard-demo.gif").exists()
    assert "docs/images/aircraft-wizard-demo.gif" in (ROOT / "README.md").read_text(encoding="utf-8")
