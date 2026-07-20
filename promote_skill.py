#!/usr/bin/env python3
"""promote_skill.py — the SOLE code path that writes to the live skill library.

Moves an approved candidate from `.pending/<name>/` into the live library at `<root>/<name>/`
and appends one dated line to CHANGELOG.md. Deterministic and model-free (imports only the
stdlib plus the local validate_skills parser). The APPROVAL decision lives in the /skill-promote
slash command — this script only executes an already-approved move, so there is exactly one
audited writer to the blast-radius surface.

Safeguards (abort before any write on failure):
  * candidate must exist at <root>/.pending/<name>/SKILL.md
  * candidate frontmatter must be valid (name present, name == <name>, description present)
  * refuses to overwrite an existing live skill (no clobber)
  * refuses if another live skill already declares this name (collision)

Usage: promote_skill.py <name> [--root ~/.claude/skills]
"""

import argparse
import datetime
import os
import re
import shutil
import sys

# Reuse the exact frontmatter parser + discovery from the validator (same directory).
# Don't write bytecode — a __pycache__/ at the skills root would look like a stray skill.
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import validate_skills  # noqa: E402

# name MUST be a single safe kebab-case path component — the guard against path traversal.
# A candidate name can originate from an interactive step that reads unsanitized data, so an
# unvalidated `..`/absolute/`/`-bearing name could make os.path.join escape the skills root.
_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")


def safe_name(name: str) -> bool:
    return bool(name) and len(name) <= 64 and _NAME_RE.match(name) is not None


def first_clause(desc, limit=80):
    """Return a short one-line summary of a description for the CHANGELOG."""
    desc = " ".join(desc.split())  # collapse whitespace
    for sep in (" — ", " -- ", ". "):
        idx = desc.find(sep)
        if idx != -1:
            desc = desc[:idx]
            break
    if len(desc) > limit:
        desc = desc[: limit - 1].rstrip() + "…"
    return desc


def fail(msg):
    print(f"ABORT: {msg}", file=sys.stderr)
    return 1


def promote(name, root):
    root = os.path.expanduser(root)
    if not safe_name(name):
        return fail(f"unsafe name {name!r} — must be kebab-case [a-z0-9-], no slashes or '..'")
    pending_dir = os.path.join(root, ".pending", name)
    live_dir = os.path.join(root, name)
    skill_md = os.path.join(pending_dir, "SKILL.md")
    changelog = os.path.join(root, "CHANGELOG.md")

    if not os.path.isdir(pending_dir):
        return fail(f"no candidate at {pending_dir}")
    if not os.path.isfile(skill_md):
        return fail(f"candidate has no SKILL.md: {skill_md}")

    with open(skill_md, "r", encoding="utf-8") as fh:
        fields, ferr = validate_skills.parse_frontmatter(fh.read())
    if ferr:
        return fail(f"candidate frontmatter invalid: {ferr}")
    fm_name = (fields or {}).get("name", "").strip()
    fm_desc = (fields or {}).get("description", "").strip()
    if not fm_name:
        return fail("candidate frontmatter missing 'name'")
    if not fm_desc:
        return fail("candidate frontmatter missing 'description'")
    if fm_name != name:
        return fail(f"candidate 'name: {fm_name}' != requested/dir name '{name}'")

    if os.path.exists(live_dir):
        return fail(f"live skill already exists, refusing to clobber: {live_dir}")

    # Collision: does any existing live skill already declare this name?
    for other in validate_skills.discover_skills(root):
        other_md = os.path.join(root, other, "SKILL.md")
        if not os.path.isfile(other_md):
            continue
        with open(other_md, "r", encoding="utf-8") as fh:
            of, oerr = validate_skills.parse_frontmatter(fh.read())
        if not oerr and (of or {}).get("name", "").strip() == name:
            return fail(f"name collision: live skill '{other}/' already declares name '{name}'")

    # All checks passed — perform the single write.
    shutil.move(pending_dir, live_dir)

    date = datetime.date.today().isoformat()
    line = f"{date}  promote  {name}  — {first_clause(fm_desc)}\n"
    header_needed = not os.path.exists(changelog)
    with open(changelog, "a", encoding="utf-8") as fh:
        if header_needed:
            fh.write("# Skill Library Changelog\n\n")
        fh.write(line)

    print(f"PROMOTED: {name} -> {live_dir}")
    print(f"CHANGELOG += {line.strip()}")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="Promote an approved candidate to the live library.")
    parser.add_argument("name", help="candidate skill name (== its .pending/ directory basename)")
    parser.add_argument(
        "--root",
        default=os.path.expanduser("~/.claude/skills"),
        help="skills library root (default: ~/.claude/skills)",
    )
    args = parser.parse_args(argv)
    return promote(args.name, args.root)


if __name__ == "__main__":
    sys.exit(main())
