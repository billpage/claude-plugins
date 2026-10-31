#!/usr/bin/env python3
"""Check that README.md and the manifests agree with the skill folders.

    python3 tools/check_catalogue.py

Exit status 1 and a list of problems if:
- a skill folder (with SKILL.md) is missing from the README skill table, or the
  table names a skill with no folder;
- a bundled file (anything under a skill folder except SKILL.md) is missing from
  the README "Where things are" table, or the table names a file that is absent;
- the SKILL.md frontmatter name differs from its folder name;
- the description in marketplace.json differs from the one in plugin.json.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILLS = ROOT / "plugins" / "research" / "skills"
problems = []

readme = (ROOT / "README.md").read_text()

folders = sorted(d.name for d in SKILLS.iterdir() if (d / "SKILL.md").is_file())

# skill table: rows "| `name` | purpose |" before the "Where things are" heading
head = readme.split("## Where things are")[0]
listed = re.findall(r"^\| `([a-z0-9-]+)` \|", head, flags=re.M)
for n in folders:
    if n not in listed:
        problems.append(f"skill folder '{n}' is not in the README skill table")
for n in listed:
    if n not in folders:
        problems.append(f"README skill table names '{n}', which has no folder")

# frontmatter name == folder name
for n in folders:
    m = re.search(r'^name:\s*"?([^"\n]+)"?\s*$', (SKILLS / n / "SKILL.md").read_text(), flags=re.M)
    if not m or m.group(1).strip() != n:
        problems.append(f"{n}/SKILL.md: frontmatter name is {m.group(1) if m else 'missing'}")

# bundled files
section = readme.split("## Where things are")[1].split("\n## ")[0]
rows = re.findall(r"^\| `([^`]+)` \| `([a-z0-9-]+)` \|", section, flags=re.M)
listed_files = {(skill, path) for path, skill in rows}
actual = set()
for n in folders:
    for f in (SKILLS / n).rglob("*"):
        if f.is_file() and f.name != "SKILL.md" and "__pycache__" not in f.parts:
            actual.add((n, str(f.relative_to(SKILLS / n))))
for skill, path in sorted(actual - listed_files):
    problems.append(f"bundled file {skill}/{path} is not in the README file table")
for skill, path in sorted(listed_files - actual):
    problems.append(f"README file table names {skill}/{path}, which does not exist")

# manifests
mk = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text())
pj = json.loads((ROOT / "plugins" / "research" / ".claude-plugin" / "plugin.json").read_text())
if mk["plugins"][0]["description"] != pj["description"]:
    problems.append("marketplace.json and plugin.json descriptions differ")

if problems:
    print("\n".join(problems))
    sys.exit(1)
print(f"ok: {len(folders)} skills, {len(actual)} bundled files, manifests agree")
