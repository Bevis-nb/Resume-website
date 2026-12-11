from __future__ import annotations

import unittest

from resume_desktop.models import (
    SCHEMA_VERSION,
    extract_resume_payload,
    html_to_text,
    new_resume,
    normalize_resume,
)
from resume_desktop.preview import render_resume_html


class ResumeModelTests(unittest.TestCase):
    def test_new_resume_is_blank_and_has_stable_schema(self) -> None:
        resume = new_resume()
        self.assertEqual(resume["schema_version"], SCHEMA_VERSION)
        self.assertEqual(resume["basic"]["name"], "")
        self.assertEqual(resume["experience"], [])
        self.assertEqual(resume["template"], "modern")

    def test_html_to_text_preserves_list_items(self) -> None:
        value = "<div><ul><li>产品规划</li><li>提升留存率</li></ul></div>"
        self.assertEqual(html_to_text(value), "• 产品规划\n• 提升留存率")

    def test_legacy_web_resume_is_mapped_to_desktop_fields(self) -> None:
        legacy = {
            "id": "legacy-id",
            "title": "产品简历",
            "templateId": "modern",
            "basic": {
                "name": "林同学",
                "title": "产品经理",
                "email": "lin@example.com",
                "customFields": [{"label": "个人网站", "value": "lin.example"}],
            },
            "selfEvaluationContent": "<p>关注用户体验</p>",
            "skillContent": "<ul><li>用户研究</li><li>数据分析</li></ul>",
            "experience": [
                {
                    "id": "work-1",
                    "company": "示例科技",
                    "position": "产品经理",
                    "date": "2022.01 — 至今",
                    "details": "<ul><li>推动新功能上线</li></ul>",
                }
            ],
            "education": [
                {
                    "school": "香港大学",
                    "major": "信息系统",
                    "degree": "硕士",
                    "startDate": "2018.09",
                    "endDate": "2020.06",
                }
            ],
            "projects": [],
        }
        normalized = normalize_resume(legacy)
        self.assertEqual(normalized["id"], "legacy-id")
        self.assertEqual(normalized["basic"]["headline"], "产品经理")
        self.assertEqual(normalized["basic"]["website"], "lin.example")
        self.assertEqual(normalized["summary"], "关注用户体验")
        self.assertEqual(normalized["self_evaluation"], "关注用户体验")
        self.assertFalse(next(section for section in normalized["menu_sections"] if section["id"] == "summary")["enabled"])
        self.assertEqual(normalized["skills"], "• 用户研究\n• 数据分析")
        self.assertEqual(normalized["experience"][0]["description"], "• 推动新功能上线")
        self.assertEqual(normalized["education"][0]["date"], "2018.09 — 2020.06")

    def test_preview_rejects_imported_css_and_template_injection(self) -> None:
        resume = new_resume()
        resume["template"] = 'modern\"><img src="http://example.invalid'
        resume["basic"]["layout"] = "left; background-image:url(http://example.invalid)"
        resume["global_settings"]["font_family"] = "Arial; background-image:url(http://example.invalid)"
        rendered = render_resume_html(resume)
        self.assertNotIn("http://example.invalid", rendered)
        self.assertIn('class="resume-page template-modern', rendered)
        normalized = normalize_resume({
            "template": 'modern\"><img src="http://example.invalid',
            "basic": {"layout": "left; background-image:url(http://example.invalid)"},
            "globalSettings": {"fontFamily": "Arial; background-image:url(http://example.invalid)"},
        })
        self.assertEqual(normalized["basic"]["layout"], "left")
        self.assertEqual(normalized["global_settings"]["font_family"], "Noto Sans SC")

    def test_preview_respects_module_order_and_visibility(self) -> None:
        resume = new_resume()
        resume["summary"] = "个人价值"
        resume["skills"] = "数据分析"
        for index, section in enumerate(resume["menu_sections"]):
            if section["id"] == "skills":
                section["order"] = 1
            elif section["id"] == "summary":
                section["order"] = 2
            else:
                section["order"] = index + 3
        rendered = render_resume_html(resume)
        self.assertLess(rendered.index("专业技能"), rendered.index("个人简介"))
        next(section for section in resume["menu_sections"] if section["id"] == "summary")["enabled"] = False
        rendered = render_resume_html(resume)
        self.assertNotIn("<h2>个人简介</h2>", rendered)
        resume["basic"]["name"] = "林同学"
        next(section for section in resume["menu_sections"] if section["id"] == "basic")["enabled"] = False
        rendered = render_resume_html(resume)
        self.assertNotIn("林同学", rendered)

    def test_store_dump_import_prefers_active_resume(self) -> None:
        first = {"id": "old", "title": "旧"}
        active = {"id": "active", "title": "当前"}
        payload = {
            "state": {
                "activeResumeId": "active",
                "resumes": {"old": first, "active": active},
            },
            "version": 0,
        }
        self.assertEqual(extract_resume_payload(payload), active)

    def test_preview_escapes_user_content_and_renders_sections(self) -> None:
        resume = new_resume()
        resume["basic"].update({"name": "<script>alert(1)</script>", "headline": "设计师"})
        resume["experience"] = [
            {
                "id": "1",
                "company": "示例公司",
                "position": "体验设计师",
                "date": "2021 — 2025",
                "description": "- 负责体验设计\n- 提升转化率",
            }
        ]
        rendered = render_resume_html(resume)
        self.assertIn("示例公司", rendered)
        self.assertIn("<ul class='detail-list'>", rendered)
        self.assertNotIn("<script>alert(1)</script>", rendered)
        self.assertIn("&lt;script&gt;", rendered)
        self.assertNotIn("http://", rendered)


if __name__ == "__main__":
    unittest.main()
