#!/usr/bin/env python3
"""validate_skills.py — deterministic, model-free validator for the native skill library.

Scans the LIVE skills at the top level of a skills root (default ~/.claude/skills) and
checks every skill against the SKILL.md contract. Makes ZERO model calls and imports
nothing beyond the Python standard library — the frontmatter parser is hand-rolled so
there is no PyYAML (or any other) dependency.

Contract enforced (hard errors -> non-zero exit + printed offender list):
  * each non-dot top-level directory must contain a SKILL.md
  * SKILL.md must open with a `---`-fenced YAML frontmatter block
  * frontmatter must define non-empty `name` and `description`
  * frontmatter `name` must equal the directory basename (kebab-case convention)
  * no two skills may declare the same `name` (collision)

Advisory (printed WARN section, does NOT affect exit code):
  * description-overlap candidates via a simple deterministic Jaccard heuristic

Dot-prefixed dirs (.pending, .curation, ...) and all root-level files
(README.md, CHANGELOG.md, *.py, *.sh) are ignored — only live skills are validated.

Output has stable section headers (ERRORS / WARN: OVERLAP / OK) so /curate can consume it.
Exit 0 iff there are zero hard errors.
"""

import argparse
import os
import sys

# Overlap heuristic knobs (deterministic; no randomness).
OVERLAP_THRESHOLD = 0.4
MIN_TOKEN_LEN = 3
STOPWORDS = frozenset("""
a an and are as at be by for from has have in into is it its of on or that the
this to use used using when with without you your should skill use-when about
""".split())


def parse_frontmatter(text):
    """Parse a leading ---fenced--- YAML frontmatter block with single-line key: value pairs.

    Returns (fields_dict, error_str). error_str is None on success. Deliberately minimal:
    handles the SKILL.md contract (name + description, single-line, optionally quoted) and
    reports a clear error rather than guessing on malformed input.
    """
    # Normalize newlines; do not strip leading blank lines — a valid frontmatter starts at line 1.
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None, "missing opening '---' frontmatter fence"

    fields = {}
    closed = False
    for i in range(1, len(lines)):
        line = lines[i]
        if line.strip() == "---":
            closed = True
            break
        if not line.strip():
            continue
        if ":" not in line:
            # A non key:value line inside frontmatter (e.g. a stray continuation). Ignore it
            # rather than crash; the required keys are validated below.
            continue
        key, _, value = line.partition(":")
        key = key.strip()
        value = value.strip()
        # Strip a single matching pair of surrounding quotes.
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1].strip()
        if key and key not in fields:
            fields[key] = value

    if not closed:
        return None, "missing closing '---' frontmatter fence"
    return fields, None


def tokenize(desc):
    """Lowercase, split on non-alphanumeric, drop stopwords and short tokens. Returns a set."""
    out = set()
    token = []
    for ch in desc.lower():
        if ch.isalnum():
            token.append(ch)
        else:
            if token:
                w = "".join(token)
                if len(w) >= MIN_TOKEN_LEN and w not in STOPWORDS:
                    out.add(w)
                token = []
    if token:
        w = "".join(token)
        if len(w) >= MIN_TOKEN_LEN and w not in STOPWORDS:
            out.add(w)
    return out


def jaccard(a, b):
    if not a or not b:
        return 0.0
    inter = len(a & b)
    union = len(a | b)
    return inter / union if union else 0.0


def discover_skills(root):
    """Return a sorted list of top-level directory names that are candidate live skills."""
    names = []
    for entry in sorted(os.listdir(root)):
        # Skip staging/reports (.pending, .curation), other dotdirs, and tooling artifacts
        # like __pycache__. Skill names are kebab-case and never start with '.' or '_'.
        if entry.startswith(".") or entry.startswith("_"):
            continue
        if os.path.isdir(os.path.join(root, entry)):
            names.append(entry)
    return names


def validate(root):
    """Return (errors, warnings, ok_names). errors is a list of offender strings."""
    errors = []
    warnings = []
    ok = []  # list of (name, description_tokens) for valid skills
    seen_names = {}  # declared name -> dir it came from (collision detection)

    for dirname in discover_skills(root):
        skill_md = os.path.join(root, dirname, "SKILL.md")
        if not os.path.isfile(skill_md):
            errors.append(f"{dirname}/: missing SKILL.md")
            continue
        try:
            with open(skill_md, "r", encoding="utf-8") as fh:
                text = fh.read()
        except OSError as exc:
            errors.append(f"{dirname}/SKILL.md: cannot read ({exc})")
            continue

        fields, ferr = parse_frontmatter(text)
        if ferr:
            errors.append(f"{dirname}/SKILL.md: {ferr}")
            continue

        name = fields.get("name", "").strip()
        desc = fields.get("description", "").strip()

        skill_errs = []
        if not name:
            skill_errs.append("missing/empty 'name'")
        if not desc:
            skill_errs.append("missing/empty 'description'")
        if name and name != dirname:
            skill_errs.append(f"'name: {name}' != directory '{dirname}'")

        if skill_errs:
            errors.append(f"{dirname}/SKILL.md: " + "; ".join(skill_errs))
            # Still record the declared name for collision detection if present.

        if name:
            if name in seen_names:
                errors.append(
                    f"name collision: '{name}' declared by both "
                    f"'{seen_names[name]}/' and '{dirname}/'"
                )
            else:
                seen_names[name] = dirname

        if not skill_errs:
            ok.append((dirname, tokenize(desc)))

    # Advisory overlap pass over the VALID skills only.
    for i in range(len(ok)):
        for j in range(i + 1, len(ok)):
            score = jaccard(ok[i][1], ok[j][1])
            if score >= OVERLAP_THRESHOLD:
                warnings.append(
                    f"{ok[i][0]} <-> {ok[j][0]}  (description Jaccard {score:.2f})"
                )

    return errors, warnings, [n for n, _ in ok]


def main(argv=None):
    parser = argparse.ArgumentParser(description="Validate the native skill library (model-free).")
    parser.add_argument(
        "--root",
        default=os.path.expanduser("~/.claude/skills"),
        help="skills library root (default: ~/.claude/skills)",
    )
    args = parser.parse_args(argv)
    root = os.path.expanduser(args.root)

    if not os.path.isdir(root):
        print(f"ERRORS (1):\n  - root does not exist: {root}")
        return 1

    errors, warnings, ok = validate(root)

    if errors:
        print(f"ERRORS ({len(errors)}):")
        for e in errors:
            print(f"  - {e}")
    if warnings:
        print(f"WARN: OVERLAP ({len(warnings)}):")
        for w in warnings:
            print(f"  - {w}")
    print(f"OK ({len(ok)}): {', '.join(ok) if ok else '(no valid skills)'}")

    if errors:
        print(f"\nFAIL: {len(errors)} hard error(s). Library is not clean.")
        return 1
    print("\nPASS: library is clean." + (f" ({len(warnings)} overlap warning(s) — advisory)" if warnings else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
