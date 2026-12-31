"""
Your own revision sheets (coach/pages.py): file names, what is accepted, progress kept on the server.
"""

import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from coach import pages  # noqa: E402

PAGE = ('<!DOCTYPE html><html><head><title>Planning  des fêtes</title>'
        '<meta name="coach:topics" content="made-madeni, give-receive|bad/id"></head><body>hi</body></html>')


class Pages(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cwd = os.getcwd()
        os.chdir(self.tmp.name)

    def tearDown(self):
        os.chdir(self.cwd)
        self.tmp.cleanup()

    def test_slug(self):
        self.assertEqual(pages.slug("Planning japonais (v2).HTML"), "planning-japonais-v2")
        self.assertEqual(pages.slug("../../etc/passwd"), "passwd")
        self.assertEqual(pages.slug("日本語.html"), "page")
        self.assertFalse(pages.valid("../x"))
        self.assertTrue(pages.valid("planning-noel"))

    def test_add_list_and_replace_keeps_progress(self):
        page = pages.add("Planning Noel.html", PAGE)
        self.assertEqual(page, {"name": "planning-noel", "title": "Planning des fêtes"})
        pages.save_state("planning-noel", {"done": {"a": True}})
        pages.add("planning-noel.html", PAGE.replace("hi", "v2"))
        self.assertEqual(pages.load_state("planning-noel"), {"done": {"a": True}})
        self.assertEqual(pages.list_pages(), [{"name": "planning-noel", "title": "Planning des fêtes",
                                                "topics": ["made-madeni", "give-receive"]}])

    def test_refuses_what_is_not_a_page(self):
        with self.assertRaises(ValueError):
            pages.add("x.html", "just text")
        with self.assertRaises(ValueError):
            pages.add("x.html", "")
        with self.assertRaises(FileNotFoundError):
            pages.save_state("missing", {})

    def test_delete_removes_the_progress_too(self):
        pages.add("a.html", PAGE)
        pages.save_state("a", {"x": 1})
        pages.delete("a")
        self.assertEqual(pages.list_pages(), [])
        self.assertIsNone(pages.load_state("a"))


if __name__ == "__main__":
    unittest.main()
