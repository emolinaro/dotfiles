import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import changelog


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
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "CHANGELOG.md"
        self.original = "# History\n\n## [0.4.1] - 2026-12-11\n\nCurated notes.\n"
        self.path.write_text(self.original)

    def run_generator(self, pages, *args):
        with (
            patch.object(changelog, "CHANGELOG", self.path),
            patch("sys.argv", ["changelog.py", *args]),
            patch("subprocess.check_output", return_value=json.dumps(pages)),
        ):
            return changelog.main()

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
        self.assertEqual(self.run_generator(pages, "--check"), 1)
        self.assertEqual(self.path.read_text(), self.original)
        self.assertEqual(self.run_generator(pages), 0)
        expected = (
            "# History\n\n## [0.10.0] - 2026-12-30\n\nNotes\n\n"
            "## [0.5.0] - 2026-12-30\n\n### Changes\n\n~~~md\n# example\n~~~\n\n"
            "## [0.4.1] - 2026-12-11\n\nCurated notes.\n"
        )
        self.assertEqual(self.path.read_text(), expected)
        self.assertEqual(self.run_generator(pages, "--check"), 0)
        self.assertEqual(self.run_generator(pages), 0)
        self.assertEqual(self.path.read_text(), expected)

    def test_incomplete_data_preserves_history(self):
        for page in [
            [],
            [release("v0.5.0")],
            [release("v0.4.1"), release("v0.5.0", None)],
        ]:
            with self.assertRaises(ValueError):
                self.run_generator([page])
            self.assertEqual(self.path.read_text(), self.original)


if __name__ == "__main__":
    unittest.main()
