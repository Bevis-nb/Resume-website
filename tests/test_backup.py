from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from resume_desktop.backup import remove_resume_backup, write_resume_backup


class LocalBackupTests(unittest.TestCase):
    def test_backup_is_atomic_id_scoped_and_updates_renamed_resume(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary) / "backups"
            resume = {"id": "resume/one", "title": "First / Draft", "basic": {"name": "林同学"}}

            first_path = write_resume_backup(directory, resume)
            self.assertTrue(first_path.exists())
            self.assertEqual(json.loads(first_path.read_text(encoding="utf-8"))["basic"]["name"], "林同学")
            self.assertEqual(list(directory.glob("*.tmp")), [])

            resume["title"] = "Final Draft"
            second_path = write_resume_backup(directory, resume)
            self.assertTrue(second_path.exists())
            self.assertNotEqual(first_path, second_path)
            self.assertFalse(first_path.exists())
            self.assertEqual(remove_resume_backup(directory, "resume/one"), 1)
            self.assertFalse(second_path.exists())

    def test_remove_does_not_touch_another_resume_backup(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            first = write_resume_backup(directory, {"id": "one", "title": "Same title"})
            second = write_resume_backup(directory, {"id": "two", "title": "Same title"})
            self.assertEqual(remove_resume_backup(directory, "one"), 1)
            self.assertFalse(first.exists())
            self.assertTrue(second.exists())


if __name__ == "__main__":
    unittest.main()
