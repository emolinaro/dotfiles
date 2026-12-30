#!/usr/bin/env python3
"""Add newly published stable GitHub releases to CHANGELOG.md."""

import argparse
import json
import re
import subprocess
import sys
import tempfile
from datetime import date
from io import StringIO
from pathlib import Path

CHANGELOG = Path(__file__).resolve().parents[1] / "CHANGELOG.md"
ENDPOINT = "repos/emolinaro/dotfiles/releases?per_page=100"
CURATED_THROUGH = "0.4.1"
COMPONENT = r"(?:0|[1-9][0-9]*)"
VERSION = rf"{COMPONENT}(?:\.{COMPONENT}){{2}}"
ENTRY_HEADING = re.compile(rf"## \[({VERSION})\] - ")


def releases():
    data = subprocess.check_output(
        ["gh", "api", "--hostname", "github.com", "--paginate", "--slurp", ENDPOINT]
    )
    for page in json.loads(data):
        for release in page:
            if release["draft"] or release["prerelease"]:
                continue
            tag = release["tag_name"]
            if re.fullmatch("v" + VERSION, tag):
                yield tag[1:], release


def version_key(version):
    return tuple(map(int, version.split(".")))


def fence_after(line, fence):
    if fence:
        marker = fence.lstrip(" ")
        if re.fullmatch(rf" {{0,3}}{marker[0]}{{{len(marker)},}}[ \t]*", line):
            return None
        return fence
    if match := re.fullmatch(r"( {0,3})(?:(`{3,})[^`]*|(~{3,}).*)", line):
        return match[1] + (match[2] or match[3])
    return None


def nested_notes(body):
    """Keep release headings below level two, leaving fenced examples alone."""
    normalized = body.replace("\r\n", "\n").replace("\r", "\n").lstrip("\n")
    lines = normalized.removesuffix("\n").split("\n")
    headings = {}
    fence = None
    for i, line in enumerate(lines):
        fence = fence_after(line, fence)
        if not fence and (match := re.match(r" {0,3}(#{1,6})(?=[ \t]|$)", line)):
            headings[i] = len(match[1])
    shift = max(0, 3 - min(headings.values(), default=3))
    for i, level in headings.items():
        lines[i] = lines[i].replace("#", "#" * (1 + min(shift, 6 - level)), 1)
    if fence:
        lines.append(fence)
    return "\n".join(lines).rstrip("\n")


def recorded_entries(previous):
    fence = None
    offset = 0
    for line in StringIO(previous, newline=""):
        fence = fence_after(line.rstrip("\r\n"), fence)
        if not fence and (match := ENTRY_HEADING.match(line)):
            yield match[1], offset
        offset += len(line)


def render_release(version, release):
    body = release["body"]
    if not isinstance(body, str) or not body.strip():
        raise ValueError(f"Missing release notes for v{version}")
    day = date.fromisoformat(release["published_at"][:10])
    return f"## [{version}] - {day}\n\n{nested_notes(body)}\n\n"


def generate(previous, published):
    recorded = dict(recorded_entries(previous))
    if CURATED_THROUGH not in recorded:
        raise ValueError(
            f"Missing version heading for v{CURATED_THROUGH} in CHANGELOG.md"
        )
    entries = dict(published)
    cutoff = version_key(CURATED_THROUGH)
    missing = {
        version
        for version in recorded.keys() - entries.keys()
        if version_key(version) >= cutoff
    }
    if missing:
        version = max(missing, key=version_key)
        raise ValueError(f"GitHub response is missing the recorded release v{version}")
    pending = sorted(
        (
            version
            for version in entries.keys() - recorded.keys()
            if version_key(version) > cutoff
        ),
        key=version_key,
    )
    parts = []
    start = 0
    for version, offset in recorded.items():
        if not pending:
            break
        parts.append(previous[start:offset])
        start = offset
        while pending and version_key(pending[-1]) > version_key(version):
            addition = pending.pop()
            parts.append(render_release(addition, entries[addition]))
    parts.append(previous[start:])
    return "".join(parts)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument(
        "--check",
        action="store_true",
        help="exit 1 if updates are pending, without writing",
    )
    args = parser.parse_args()
    previous = CHANGELOG.read_bytes().decode("utf-8")
    updated = generate(previous, releases())
    if previous == updated:
        print("CHANGELOG.md is up to date.")
        return 0
    if args.check:
        print("New releases available. Run ./scripts/changelog.py", file=sys.stderr)
        return 1
    with tempfile.TemporaryDirectory(dir=CHANGELOG.parent) as directory:
        output = Path(directory) / CHANGELOG.name
        output.write_bytes(updated.encode("utf-8"))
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
