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
FENCE_START = re.compile(r"( {0,3})(?:(`{3,})[^`]*|(~{3,}).*)")
HTML_START = re.compile(r"<(?:[!?]|/?[a-zA-Z][a-zA-Z0-9-]*(?=\s|[>/]|$))")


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


def markdown_lines(lines, source, *, release_notes=False):
    error = f"Unsafe Markdown in {source}"
    fence = None
    for raw in lines:
        line = raw.rstrip("\r\n")
        if fence:
            if re.fullmatch(rf" {{0,3}}{fence[0]}{{{len(fence)},}}[ \t]*", line):
                fence = None
        elif match := FENCE_START.fullmatch(line):
            if match[1]:
                raise ValueError(f"{error}: indented opening code fence")
            fence = match[2] or match[3]
        else:
            if HTML_START.search(line):
                raise ValueError(f"{error}: raw HTML outside fenced code")
            if release_notes and ("]:" in line or "[^" in line):
                raise ValueError(f"{error}: reference definition or footnote syntax")
            yield raw, True
            continue
        yield raw, False
    if fence:
        raise ValueError(f"{error}: unclosed code fence")


def nested_notes(body, version):
    """Keep release headings below level two, leaving fenced examples alone."""
    normalized = body.replace("\r\n", "\n").replace("\r", "\n").strip("\n")
    lines = normalized.split("\n")
    headings = {}
    for i, (line, prose) in enumerate(
        markdown_lines(lines, f"release notes for v{version}", release_notes=True)
    ):
        if prose and (match := re.match(r" {0,3}(#{1,6})(?=[ \t]|$)", line)):
            headings[i] = len(match[1])
    shift = max(0, 3 - min(headings.values(), default=3))
    for i, level in headings.items():
        lines[i] = lines[i].replace("#", "#" * (1 + min(shift, 6 - level)), 1)
    return "\n".join(lines)


def recorded_entries(previous):
    offset = 0
    for line, prose in markdown_lines(StringIO(previous, newline=""), CHANGELOG.name):
        if prose and (match := ENTRY_HEADING.match(line)):
            yield match[1], offset
        offset += len(line)


def render_release(version, release):
    body = release["body"]
    if not isinstance(body, str) or not body.strip():
        raise ValueError(f"Missing release notes for v{version}")
    day = date.fromisoformat(release["published_at"][:10])
    return f"## [{version}] - {day}\n\n{nested_notes(body, version)}\n\n"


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
