from __future__ import annotations

import unittest

from resume_desktop.models import new_resume
from resume_desktop.proofreading import check_resume, format_resume_text


class OfflineProofreadingTests(unittest.TestCase):
    def test_local_rule_check_reports_hints_without_rewriting_content(self) -> None:
        resume = new_resume()
        resume["summary"] = "因该认真准备！！\nhello hello"

        findings = check_resume(resume)

        self.assertTrue(any(item["suggestion"] == "应该" for item in findings))
        self.assertTrue(any(item["reason"] == "重复标点" for item in findings))
        self.assertTrue(any(item["reason"] == "重复英文单词" for item in findings))
        self.assertEqual(resume["summary"], "因该认真准备！！\nhello hello")

    def test_text_formatting_returns_a_normalized_copy(self) -> None:
        resume = new_resume()
        resume["basic"]["name"] = "  林   同学  "
        resume["skills"] = "  用户 研究  \n 数据分析  "

        formatted = format_resume_text(resume)

        self.assertEqual(formatted["basic"]["name"], "林 同学")
        self.assertEqual(formatted["skills"], "用户 研究\n数据分析")
        self.assertEqual(resume["basic"]["name"], "  林   同学  ")
        self.assertEqual(resume["skills"], "  用户 研究  \n 数据分析  ")


if __name__ == "__main__":
    unittest.main()
