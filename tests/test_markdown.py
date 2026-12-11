from __future__ import annotations

import unittest

from resume_desktop.markdown import generate_resume_markdown, import_markdown_resume
from resume_desktop.models import new_resume


class MarkdownResumeTests(unittest.TestCase):
    def test_export_and_import_preserve_core_resume_content(self) -> None:
        resume = new_resume()
        resume["basic"].update({"name": "林同学", "headline": "产品经理", "email": "lin@example.com"})
        resume["summary"] = "关注用户体验\n持续改进产品"
        resume["skills"] = "用户研究\n数据分析"
        resume["experience"] = [
            {
                "id": "work-1",
                "company": "示例科技",
                "position": "产品经理",
                "date": "2022.01 — 至今",
                "description": "推动新功能上线\n提升留存率",
                "visible": True,
            }
        ]

        markdown = generate_resume_markdown(resume)
        restored = import_markdown_resume(markdown)

        self.assertEqual(restored["basic"]["name"], "林同学")
        self.assertEqual(restored["basic"]["headline"], "产品经理")
        self.assertEqual(restored["basic"]["email"], "lin@example.com")
        self.assertIn("关注用户体验", restored["summary"])
        self.assertEqual(restored["experience"][0]["company"], "示例科技")
        self.assertEqual(restored["experience"][0]["date"], "2022.01 — 至今")
        self.assertIn("提升留存率", restored["experience"][0]["description"])


if __name__ == "__main__":
    unittest.main()
