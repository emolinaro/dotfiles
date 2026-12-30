#!/usr/bin/env python3
"""Add newly published stable GitHub releases to CHANGELOG.md."""

import argparse
import json
import re
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

CHANGELOG = Path(__file__).resolve().parents[1] / "CHANGELOG.md"
ENDPOINT = "repos/emolinaro/dotfiles/releases?per_page=100"
VERSION = r"[0-9]+\.[0-9]+\.[0-9]+"


def releases():
    data = subprocess.check_output(["gh", "api", "--paginate", "--slurp", ENDPOINT])
    for page in json.loads(data):
        for release in page:
            if release["draft"] or release["prerelease"]:
                continue
            tag = release["tag_name"]
            if re.fullmatch("v" + VERSION, tag):
                yield tag[1:], release


def version_key(version):
    return tuple(map(int, version.split(".")))


def nested_notes(body):
    """Keep release headings below level two, leaving fenced examples alone."""
    lines = body.strip().splitlines()
    headings = {}
    fence = None
    for i, line in enumerate(lines):
        if fence:
            if re.fullmatch(f" {{0,3}}{fence[0]}{{{len(fence)},}}[ \t]*", line):
                fence = None
        elif match := re.match(r" {0,3}(`{3,}|~{3,})", line):
            fence = match[1]
        elif match := re.match(r" {0,3}(#{1,6})[ \t]", line):
            headings[i] = len(match[1])
    shift = max(0, 3 - min(headings.values(), default=3))
    for i, level in headings.items():
        lines[i] = lines[i].replace("#", "#" * (1 + min(shift, 6 - level)), 1)
    return "\n".join(lines)


def generate(previous, published):
    # The newest recorded release is the boundary for the curated history.
    first = re.search(rf"^## \[({VERSION})\] - ", previous, re.MULTILINE)
    if not first:
        raise ValueError("Missing version heading in CHANGELOG.md")
    latest = first[1]
    entries = dict(published)
    if latest not in entries:
        raise ValueError(f"GitHub response is missing the current release v{latest}")
    additions = []
    for version in sorted(entries, key=version_key, reverse=True):
        if version_key(version) <= version_key(latest):
            break
        release = entries[version]
        notes = nested_notes(release["body"] or "")
        if not notes:
            raise ValueError(f"Missing release notes for v{version}")
        day = date.fromisoformat(release["published_at"][:10])
        additions.append(f"## [{version}] - {day}\n\n{notes}\n\n")
    return previous[: first.start()] + "".join(additions) + previous[first.start() :]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="exit 1 if updates are pending, without writing",
    )
    args = parser.parse_args()
    previous = CHANGELOG.read_text(encoding="utf-8")
    updated = generate(previous, releases())
    if previous == updated:
        print("CHANGELOG.md is up to date.")
        return 0
    if args.check:
        print("New releases available. Run ./scripts/changelog.py", file=sys.stderr)
        return 1
    with tempfile.TemporaryDirectory(dir=CHANGELOG.parent) as directory:
        output = Path(directory) / CHANGELOG.name
        output.write_text(updated, encoding="utf-8")
        output.replace(CHANGELOG)
    print("Updated CHANGELOG.md")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        subprocess.CalledProcessError,
    ) as error:
        sys.exit(f"Changelog generation failed: {error}")
