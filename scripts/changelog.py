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
from itertools import accumulate
from pathlib import Path

from markdown_it import MarkdownIt
from mdit_py_plugins.footnote import footnote_plugin

CHANGELOG = Path(__file__).resolve().parents[1] / "CHANGELOG.md"
ENDPOINT = "repos/emolinaro/dotfiles/releases?per_page=100"
CURATED_THROUGH = "0.4.1"
COMPONENT = r"(?:0|[1-9][0-9]*)"
VERSION = rf"{COMPONENT}(?:\.{COMPONENT}){{2}}"
ENTRY_HEADING = re.compile(rf"## \[({VERSION})\] - ")
MARKDOWN = MarkdownIt("commonmark").enable(["table", "strikethrough"])
MARKDOWN.use(footnote_plugin, always_match_refs=True)
MARKDOWN.validateLink = lambda _url: True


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


def markdown_headings(text, source, env):
    error = f"Unsafe Markdown in {source}"
    boundary = text.count("\n") + 2
    tokens = MARKDOWN.parse(text + "\n\n## Changelog entry boundary\n", env)
    if any(
        part.type in {"html_block", "html_inline"}
        for token in tokens
        for part in (token, *(token.children or ()))
    ):
        raise ValueError(f"{error}: raw HTML")
    headings = [
        (token, tokens[i + 1])
        for i, token in enumerate(tokens)
        if token.type == "heading_open"
    ]
    if not any(token.map[0] == boundary and token.level == 0 for token, _ in headings):
        raise ValueError(f"{error}: unclosed code fence")
    return [(token, inline) for token, inline in headings if token.map[0] < boundary]


def normalize_newlines(text):
    return text.replace("\r\n", "\n").replace("\r", "\n")


def nested_notes(body, version):
    notes = normalize_newlines(body).strip("\n")
    env = {}
    source = f"release notes for v{version}"
    headings = markdown_headings(notes, source, env)
    # The plugin can initialize empty footnote maps in notes without footnotes.
    footnotes = env.get("footnotes", {})
    if env.get("references") or footnotes.get("refs") or footnotes.get("list"):
        raise ValueError(
            f"Unsafe Markdown in {source}: reference definition or footnote syntax"
        )
    lines = notes.split("\n")
    shift = max(0, 3 - min((int(token.tag[1]) for token, _ in headings), default=3))
    for token, inline in reversed(headings):
        start, end = token.map
        line = lines[start]
        prefix = "#" * min(int(token.tag[1]) + shift, 6) + f" v{version}:"
        if token.markup.startswith("#"):
            column = line.index("#")
            lines[start] = line[:column] + prefix + line[column + len(token.markup) :]
        else:
            first = inline.content.split("\n", 1)[0].rstrip()
            if not first or not line.rstrip().endswith(first):
                raise ValueError(
                    f"Unsafe Markdown in {source}: unrecognized Setext heading"
                )
            indent = line.rstrip()[: -len(first)]
            title = re.sub(r"[ \t]*\n[ \t]*", " ", inline.content)
            if re.search(r"(?:^|[ \t])#+$", title):
                title += " #"
            lines[start:end] = [f"{indent}{prefix} {title}"]
    return "\n".join(lines)


def recorded_entries(previous, headings):
    lines = list(StringIO(previous, newline=""))
    offsets = list(accumulate(map(len, lines), initial=0))
    for token, _ in headings:
        line = token.map[0]
        if token.level == 0 and token.markup == "##":
            if match := ENTRY_HEADING.match(lines[line]):
                yield match[1], offsets[line]


def anchor_keys(headings):
    keys = set()
    for _, inline in headings:
        text = "".join(
            child.content
            for child in inline.children or ()
            if child.type in {"text", "code_inline"}
        )
        if key := re.sub(r"[^a-z0-9]", "", text.lower()):
            keys.add(key)
    return keys


def anchor_conflict(first, second):
    base, candidate = sorted((first, second), key=len)
    return candidate == base or (
        candidate.startswith(base) and candidate[len(base) :].isdigit()
    )


def render_release(version, release):
    body = release["body"]
    if not isinstance(body, str) or not body.strip():
        raise ValueError(f"Missing release notes for v{version}")
    day = date.fromisoformat(release["published_at"][:10])
    return f"## [{version}] - {day}\n\n{nested_notes(body, version)}\n\n"


def generate(previous, published):
    history_env = {}
    history_headings = markdown_headings(
        normalize_newlines(previous), CHANGELOG.name, history_env
    )
    recorded = dict(recorded_entries(previous, history_headings))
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
    occupied = anchor_keys(history_headings)
    parts = []
    start = 0
    for version, offset in recorded.items():
        if not pending:
            break
        parts.append(previous[start:offset])
        start = offset
        while pending and version_key(pending[-1]) > version_key(version):
            addition = pending.pop()
            entry = render_release(addition, entries[addition])
            env = {"references": history_env.get("references", {}).copy()}
            keys = anchor_keys(markdown_headings(entry, f"release v{addition}", env))
            if any(anchor_conflict(key, old) for key in keys for old in occupied):
                raise ValueError(f"Release v{addition} has a heading anchor conflict")
            occupied.update(keys)
            parts.append(entry)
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
