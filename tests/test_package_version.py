"""Roadmap rule: every new version updates ``<version>`` and ``<date>`` of package.xml (the
Addon Manager shows them) together with the heading of the CHANGELOG."""
import datetime
import re
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ET.parse(ROOT / "package.xml").getroot()
CHANGELOG = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")


def _field(name):
    return PACKAGE.findtext("{https://wiki.freecad.org/Package_Metadata}%s" % name)


def _version():
    return _field("version")


def _date():
    return _field("date")


def _newest_heading():
    """(version, date or None) of the first ``## X.Y.Z`` heading of the CHANGELOG."""
    match = re.search(r"^## (\d+\.\d+\.\d+)(?:\s+[—-]\s+(\d{4}-\d{2}-\d{2}))?", CHANGELOG, re.MULTILINE)
    assert match, "the CHANGELOG has no '## X.Y.Z' heading"
    return match.group(1), match.group(2)


def test_the_version_is_a_triplet():
    assert re.fullmatch(r"\d+\.\d+\.\d+", _version() or ""), _version()


def test_the_date_is_an_iso_date():
    datetime.date.fromisoformat(_date() or "")


def test_the_changelog_heading_matches_the_package_version():
    version, _ = _newest_heading()
    assert version == _version(), "package.xml says %s, the newest CHANGELOG heading %s" % (_version(), version)


def test_the_changelog_date_matches_the_package_date_when_it_has_one():
    _, date = _newest_heading()
    if date:
        assert date == _date(), "package.xml <date> %s, CHANGELOG heading %s" % (_date(), date)
