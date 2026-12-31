import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PREFIX = b"# History\n\n"
HISTORY = (
    b"## [0.4.1] - 2026-12-11\n\nCurated notes.\n\n"
    b"## [0.3.0] - 2026-12-09\n\nOlder notes.\n"
)
UP_TO_DATE = "CHANGELOG.md is up to date.\n"
PENDING = "New releases available. Run ./scripts/changelog.py\n"
UPDATED = "Updated CHANGELOG.md\n"


def release(tag, body="Notes", **flags):
    return (
        dict(
            tag_name=tag,
            published_at="2026-12-30T18:04:16Z",
            body=body,
            draft=False,
            prerelease=False,
        )
        | flags
    )


class ChangelogTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(dir=ROOT)
        self.addCleanup(directory.cleanup)
        self.checkout = Path(directory.name)
        scripts = self.checkout / "scripts"
        scripts.mkdir()
        shutil.copy2(ROOT / "scripts/changelog.py", scripts)
        self.path = self.checkout / "CHANGELOG.md"
        self.original = PREFIX + HISTORY
        self.path.write_bytes(self.original)
        gh = self.checkout / "gh"
        gh.write_text(
            f"#!{sys.executable}\n"
            """\
import os
import sys
from pathlib import Path

args = sys.argv[1:]
host = os.environ.get("GH_HOST", "github.com")
if args[1:2] == ["--hostname"]:
    host = args.pop(2)
    args.pop(1)
if host != "github.com" or args != [
    "api", "--paginate", "--slurp", "repos/emolinaro/dotfiles/releases?per_page=100"
]:
    sys.exit(f"Unexpected GitHub request: {host} {args!r}")
sys.stdout.write(Path(__file__).with_name("releases.json").read_text())
""",
            encoding="utf-8",
        )
        gh.chmod(0o755)
        self.env = os.environ | {
            "PATH": f"{self.checkout}{os.pathsep}{os.environ['PATH']}"
        }
        self.env.pop("GH_HOST", None)

    def run_generator(self, pages, *args):
        (self.checkout / "releases.json").write_text(
            json.dumps(pages), encoding="utf-8"
        )
        return subprocess.run(
            ["./scripts/changelog.py", *args],
            cwd=self.checkout,
            env=self.env,
            capture_output=True,
            text=True,
            check=False,
            timeout=10,
        )

    def assert_result(self, result, status, stdout="", stderr=""):
        self.assertEqual(result.returncode, status, result.stderr)
        self.assertEqual(result.stdout, stdout)
        self.assertEqual(result.stderr, stderr)

    def test_check_update_and_repeat(self):
        pages = [
            [
                release("v0.5.0", "## Changes\r\n\r\n~~~md\r\n# example\r\n~~~"),
                release("v1.0.0", draft=True),
                release("v2.0.0", prerelease=True),
            ],
            [
                release("v0.10.0"),
                release("v0.4.1"),
                release("v0.4.0"),
                release("nightly"),
            ],
        ]
        self.assert_result(self.run_generator(pages, "--check"), 1, stderr=PENDING)
        self.assertEqual(self.path.read_bytes(), self.original)
        self.assert_result(self.run_generator(pages), 0, stdout=UPDATED)
        expected = (
            PREFIX + b"## [0.10.0] - 2026-12-30\n\nNotes\n\n"
            b"## [0.5.0] - 2026-12-30\n\n### v0.5.0: Changes\n\n~~~md\n# example\n~~~\n\n"
            + HISTORY
        )
        self.assertEqual(self.path.read_bytes(), expected)
        for args in [(), ("--check",)]:
            self.assert_result(self.run_generator(pages, *args), 0, stdout=UP_TO_DATE)
            self.assertEqual(self.path.read_bytes(), expected)

    def test_published_notes_with_comparison_link(self):
        # Excerpt from the published v0.5.0 notes; the comparison is an inline link.
        notes = (
            "- Raised the Treehouse worktree pool limit to 25 and the no-mistakes "
            "test agent working timeout to 180 minutes.\n"
            "- Updated CLI tools and refreshed Nix package hashes.\n\n"
            "[Full comparison](https://github.com/emolinaro/dotfiles/compare/v0.4.1...v0.5.0)"
        )
        pages = [[release("v0.5.0", notes), release("v0.4.1"), release("v0.4.0")]]
        self.assert_result(self.run_generator(pages, "--check"), 1, stderr=PENDING)
        self.assertEqual(self.path.read_bytes(), self.original)
        self.assert_result(self.run_generator(pages), 0, stdout=UPDATED)
        expected = (
            PREFIX + b"## [0.5.0] - 2026-12-30\n\n" + notes.encode() + b"\n\n" + HISTORY
        )
        self.assertEqual(self.path.read_bytes(), expected)
        self.assert_result(self.run_generator(pages, "--check"), 0, stdout=UP_TO_DATE)
        self.assertEqual(self.path.read_bytes(), expected)

    def test_late_stable_releases_are_inserted_in_order(self):
        pages = [
            [release("v0.6.1"), release("v0.6.0", draft=True)],
            [release("v0.5.0"), release("v0.4.1"), release("v0.4.0")],
        ]
        self.assert_result(self.run_generator(pages), 0, stdout=UPDATED)
        first = b"## [0.6.1] - 2026-12-30\n\nNotes\n\n"
        second = b"## [0.5.0] - 2026-12-30\n\nNotes\n\n"
        self.assertEqual(self.path.read_bytes(), PREFIX + first + second + HISTORY)
        pages[0] = [
            release("v0.5.1"),
            release("v0.6.0"),
            release("v0.6.1", "Edited upstream"),
        ]
        self.assert_result(self.run_generator(pages, "--check"), 1, stderr=PENDING)
        self.assertEqual(self.path.read_bytes(), PREFIX + first + second + HISTORY)
        self.assert_result(self.run_generator(pages), 0, stdout=UPDATED)
        expected = (
            PREFIX + first + b"## [0.6.0] - 2026-12-30\n\nNotes\n\n"
            b"## [0.5.1] - 2026-12-30\n\nNotes\n\n" + second + HISTORY
        )
        self.assertEqual(self.path.read_bytes(), expected)
        self.assert_result(self.run_generator(pages, "--check"), 0, stdout=UP_TO_DATE)
        self.assertEqual(self.path.read_bytes(), expected)

    def test_fenced_notes_do_not_hide_or_supply_entries(self):
        prefix = PREFIX.replace(b"\n", b"\r\n")
        history = HISTORY.replace(b"\n", b"\r\n")
        for fence in ("````", "~~~~"):
            with self.subTest(fence=fence):
                self.path.write_bytes(prefix + history)
                notes = (
                    f"    leading code  \n\n## Changes\n\n{fence}md\n"
                    f"{fence[:-1]}\n## [9.9.9] - 2030-01-01\n"
                    f"<!-- literal -->\n[guide]: https://example.com\n {fence}\n"
                )
                pages = [[release("v0.4.1"), release("v0.5.0", notes)]]
                self.assert_result(self.run_generator(pages), 0, stdout=UPDATED)
                expected = (
                    prefix
                    + (
                        f"## [0.5.0] - 2026-12-30\n\n    leading code  \n\n"
                        f"### v0.5.0: Changes\n\n{fence}md\n{fence[:-1]}\n"
                        f"## [9.9.9] - 2030-01-01\n<!-- literal -->\n"
                        f"[guide]: https://example.com\n {fence}\n\n"
                    ).encode()
                    + history
                )
                self.assertEqual(self.path.read_bytes(), expected)
                self.assert_result(
                    self.run_generator(pages, "--check"), 0, stdout=UP_TO_DATE
                )
                self.assertEqual(self.path.read_bytes(), expected)

    def test_literal_markdown_examples_are_preserved(self):
        for notes in [
            "Fixed rendering of `Vec<T>`, `]:` and `[^`.",
            "- ~~~md\n  ## Example\n  ~~~",
            "  ```md\n  ## Example\n  ```",
            "> ~~~md\n> ## Example\n> ~~~",
        ]:
            with self.subTest(notes=notes):
                self.path.write_bytes(self.original)
                pages = [[release("v0.4.1"), release("v0.5.0", notes)]]
                self.assert_result(
                    self.run_generator(pages, "--check"), 1, stderr=PENDING
                )
                self.assertEqual(self.path.read_bytes(), self.original)
                self.assert_result(self.run_generator(pages), 0, stdout=UPDATED)
                expected = (
                    PREFIX
                    + f"## [0.5.0] - 2026-12-30\n\n{notes}\n\n".encode()
                    + HISTORY
                )
                self.assertEqual(self.path.read_bytes(), expected)
                self.assert_result(
                    self.run_generator(pages, "--check"), 0, stdout=UP_TO_DATE
                )

    def test_scoped_note_headings_preserve_historical_anchors(self):
        previous = (
            PREFIX + b"## [0.4.1] - 2026-12-11\n\n### Fixed\n\nCurated notes.\n\n"
            b"## [0.3.0] - 2026-12-09\n\n### FIXED\n\n[First](#fixed), [second](#fixed-1).\n"
        )
        self.path.write_bytes(previous)
        notes = "Fixed\n=====\n\n> ## Fixed\n\n- More  \n  fixes\n  -----\n\n## Fixed"
        pages = [[release("v0.4.1"), release("v0.5.0", notes)]]
        self.assert_result(self.run_generator(pages, "--check"), 1, stderr=PENDING)
        self.assertEqual(self.path.read_bytes(), previous)
        self.assert_result(self.run_generator(pages), 0, stdout=UPDATED)
        expected = (
            PREFIX + b"## [0.5.0] - 2026-12-30\n\n### v0.5.0: Fixed\n\n"
            b"> #### v0.5.0: Fixed\n\n- #### v0.5.0: More fixes\n\n#### v0.5.0: Fixed\n\n"
            + previous.removeprefix(PREFIX)
        )
        self.assertEqual(self.path.read_bytes(), expected)
        self.assert_result(self.run_generator(pages, "--check"), 0, stdout=UP_TO_DATE)

    def test_new_headings_cannot_take_existing_anchors(self):
        pages = [[release("v0.4.1"), release("v0.5.0", "# Fixed-1")]]
        for headings in (
            b"### v0.5.0: Fixed\n\n### v0.5.0: Fixed\n",
            b"### [0.5.0] - 2026-12-30\n",
        ):
            previous = self.original + b"\n" + headings
            for args in [("--check",), ()]:
                with self.subTest(headings=headings, args=args):
                    self.path.write_bytes(previous)
                    result = self.run_generator(pages, *args)
                    self.assertEqual(result.returncode, 1, result.stderr)
                    self.assertIn("heading anchor conflict", result.stderr)
                    self.assertEqual(self.path.read_bytes(), previous)

    def test_notes_cannot_change_existing_markdown(self):
        previous = (
            self.original
            + b"\nRead the [guide].\n\n[guide]: https://old.example/guide\n"
            b"\nOld footnote[^guide].\n\n[^guide]: Old footnote text.\n"
        )
        for notes, diagnostic in [
            ("<!--\n```sh\n-->", "raw HTML"),
            ("<details>\n\nRelease notes", "raw HTML"),
            ("```sh\necho hello", "unclosed code fence"),
            ("~~~sh\necho hello", "unclosed code fence"),
            (
                "- Example\n  ```sh\n  echo hello\n\nOutside the list.\n```",
                "unclosed code fence",
            ),
            ("[guide]: https://new.example/guide", "reference definition"),
            ("[guide]: javascript:alert(1)", "reference definition"),
            ("> [GUIDE]: https://new.example/guide", "reference definition"),
            ("[release\nnotes]: https://new.example/guide", "reference definition"),
            ("[^guide]: A footnote", "footnote syntax"),
            ("New footnote reference[^guide].", "footnote syntax"),
            ("An inline footnote.^[Footnote text.]", "footnote syntax"),
        ]:
            for args in [("--check",), ()]:
                with self.subTest(notes=notes, args=args):
                    self.path.write_bytes(previous)
                    pages = [[release("v0.4.1"), release("v0.5.0", notes)]]
                    result = self.run_generator(pages, *args)
                    self.assertEqual(result.returncode, 1, result.stderr)
                    self.assertEqual(result.stdout, "")
                    self.assertIn(
                        "Unsafe Markdown in release notes for v0.5.0", result.stderr
                    )
                    self.assertIn(diagnostic, result.stderr)
                    self.assertEqual(self.path.read_bytes(), previous)

    def test_unsafe_history_is_not_used_to_find_insertion_points(self):
        previous = (
            PREFIX + b"## [0.5.0] - 2026-12-30\n\n<!--\n```sh\n-->\n```\n\n" + HISTORY
        )
        self.path.write_bytes(previous)
        pages = [[release("v0.4.1"), release("v0.5.0"), release("v0.6.0")]]
        for args in [("--check",), ()]:
            with self.subTest(args=args):
                result = self.run_generator(pages, *args)
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertEqual(result.stdout, "")
                self.assertIn(
                    "Unsafe Markdown in CHANGELOG.md: raw HTML", result.stderr
                )
                self.assertEqual(self.path.read_bytes(), previous)

    def test_incomplete_data_preserves_history(self):
        newest = release("v0.6.0")
        middle = release("v0.5.0")
        anchor = release("v0.4.1")
        self.assert_result(
            self.run_generator([[newest, middle, anchor]]), 0, stdout=UPDATED
        )
        expected = (
            PREFIX + b"## [0.6.0] - 2026-12-30\n\nNotes\n\n"
            b"## [0.5.0] - 2026-12-30\n\nNotes\n\n" + HISTORY
        )
        ahead = release("v0.8.0")
        for page, diagnostic in [
            ([], "v0.6.0"),
            ([newest, middle], "v0.4.1"),
            ([newest, anchor, ahead], "v0.5.0"),
            (
                [newest, middle, anchor, ahead, release("v0.7.0", None)],
                "Missing release notes for v0.7.0",
            ),
            (
                [newest, middle, anchor, release("v0.7.0", published_at=None)],
                "Changelog generation failed:",
            ),
        ]:
            for args in [(), ("--check",)]:
                with self.subTest(page=page, args=args):
                    result = self.run_generator([page], *args)
                    self.assertEqual(result.returncode, 1, result.stderr)
                    self.assertEqual(result.stdout, "")
                    self.assertTrue(
                        result.stderr.startswith("Changelog generation failed:")
                    )
                    self.assertIn(diagnostic, result.stderr)
                    self.assertEqual(self.path.read_bytes(), expected)

    def test_repository_host_is_not_overridden(self):
        self.env["GH_HOST"] = "enterprise.example"
        for args in [(), ("--check",)]:
            result = self.run_generator([[release("v0.4.1")]], *args)
            self.assert_result(result, 0, stdout=UP_TO_DATE)
            self.assertEqual(self.path.read_bytes(), self.original)

    def test_check_abbreviations_are_rejected(self):
        for alias in ("--c", "--ch", "--che", "--chec"):
            with self.subTest(alias=alias):
                result = self.run_generator([[release("v0.4.1")]], alias)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertEqual(result.stdout, "")
                self.assertIn(f"unrecognized arguments: {alias}", result.stderr)
                self.assertEqual(self.path.read_bytes(), self.original)

    def test_padded_components_are_not_stable_versions(self):
        pages = [
            [
                release("v0.4.1"),
                release("v0.5.0"),
                release("v00.5.0"),
                release("v0.05.0"),
                release("v0.5.00"),
            ]
        ]
        self.assert_result(self.run_generator(pages), 0, stdout=UPDATED)
        expected = PREFIX + b"## [0.5.0] - 2026-12-30\n\nNotes\n\n" + HISTORY
        self.assertEqual(self.path.read_bytes(), expected)
        self.assert_result(self.run_generator(pages, "--check"), 0, stdout=UP_TO_DATE)
        self.assertEqual(self.path.read_bytes(), expected)


if __name__ == "__main__":
    unittest.main()
