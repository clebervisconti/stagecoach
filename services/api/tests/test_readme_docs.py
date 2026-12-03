"""README links resolve, the stack version matches, and e2e fixtures stay neutral."""

from __future__ import annotations

import json
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
README = REPO / "README.md"

LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")


def _slug(heading: str) -> str:
    text = heading.strip().lower()
    text = re.sub(r"[^\w\s-]", "", text)
    return re.sub(r"\s", "-", text)


def test_readme_relative_links_resolve():
    text = README.read_text(encoding="utf-8")
    anchors = {_slug(h) for h in re.findall(r"^#+\s+(.+)$", text, flags=re.M)}
    broken = []
    for target in LINK.findall(text):
        if re.match(r"^[a-z]+:", target):
            continue
        path, _, anchor = target.partition("#")
        if path:
            if not (REPO / path).exists():
                broken.append(target)
        elif anchor and anchor not in anchors:
            broken.append(target)
    assert broken == []


def test_readme_next_major_matches_package_json():
    pkg = json.loads((REPO / "apps" / "web" / "package.json").read_text(encoding="utf-8"))
    major = re.search(r"\d+", pkg["dependencies"]["next"]).group(0)
    readme = README.read_text(encoding="utf-8")
    assert f"Next.js {major}" in readme
    assert set(re.findall(r"Next\.js (\d+)", readme)) == {major}


# Role names only, so a public fixture never ties to a real person.
NEUTRAL_LOCAL_PARTS = {"admin", "ci", "example", "member", "owner", "speaker", "viewer"}


def test_e2e_fixture_emails_use_role_names():
    emails = []
    for path in (REPO / "apps" / "web" / "e2e").rglob("*.ts"):
        emails += re.findall(r"[\w.+-]+@[\w-]+\.[\w.-]+", path.read_text(encoding="utf-8"))
    assert emails, "expected at least one placeholder email in e2e fixtures"
    unexpected = sorted({e for e in emails if e.split("@")[0].lower() not in NEUTRAL_LOCAL_PARTS})
    assert unexpected == []
