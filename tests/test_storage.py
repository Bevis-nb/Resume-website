from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from resume_desktop.storage import ResumeRepository


class ResumeRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database_path = Path(self.temp_dir.name) / "test-resumes.sqlite3"
        self.repository = ResumeRepository(self.database_path)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_create_save_and_reopen_are_local_and_persistent(self) -> None:
        resume = self.repository.create("我的简历")
        resume["basic"]["name"] = "林同学"
        saved = self.repository.save(resume)

        reopened = ResumeRepository(self.database_path)
        loaded = reopened.get(saved["id"])
        self.assertIsNotNone(loaded)
        self.assertEqual(loaded["basic"]["name"], "林同学")
        self.assertEqual(reopened.count(), 1)
        self.assertEqual(reopened.list_resumes()[0]["title"], "我的简历")

    def test_app_settings_are_persisted_in_the_local_database(self) -> None:
        self.assertEqual(self.repository.get_setting("backup_directory", ""), "")
        self.repository.set_setting("backup_directory", "/local/backups")
        reopened = ResumeRepository(self.database_path)
        self.assertEqual(reopened.get_setting("backup_directory"), "/local/backups")

    def test_duplicate_is_independent_and_delete_removes_record(self) -> None:
        original = self.repository.create("设计师简历")
        original["basic"]["name"] = "原始内容"
        self.repository.save(original)

        duplicate = self.repository.duplicate(original["id"])
        self.assertNotEqual(duplicate["id"], original["id"])
        self.assertEqual(duplicate["basic"]["name"], "原始内容")
        duplicate["basic"]["name"] = "副本内容"
        self.repository.save(duplicate)
        self.assertEqual(self.repository.get(original["id"])["basic"]["name"], "原始内容")
        self.assertTrue(self.repository.delete(duplicate["id"]))
        self.assertFalse(self.repository.delete(duplicate["id"]))
        self.assertEqual(self.repository.count(), 1)


if __name__ == "__main__":
    unittest.main()
