"""Offline, intentionally conservative proofreading helpers."""

from __future__ import annotations

from html import unescape
import re
from typing import Any

from .models import html_to_text


REPLACEMENTS = {
    "因该": ("应该", "常见错别字"),
    "必需品要": ("必须要", "可能的用词混淆"),
    "以经": ("已经", "常见错别字"),
    "在次": ("再次", "常见错别字"),
    "的确良": ("的确", "可能的多余文字"),
    "帐号": ("账号", "简体中文常见写法"),
    "简历简历": ("简历", "重复词语"),
    "能够可以": ("能够 / 可以", "表达重复，请按语义择一"),
}


def _html_to_plain(value: str) -> str:
    return html_to_text(value)


def _resume_texts(resume: dict[str, Any]) -> list[tuple[str, str]]:
    results: list[tuple[str, str]] = []
    basic = resume.get("basic") or {}
    for key in ("name", "headline", "employment_status", "birth_date", "email", "phone", "location", "website"):
        value = str(basic.get(key) or "").strip()
        if value:
            results.append(("个人资料", value))
    for key, label in (("summary", "个人简介"), ("skills", "专业技能"), ("self_evaluation", "自我评价")):
        plain = str(resume.get(key) or "")
        if not plain.strip():
            plain = _html_to_plain(str(resume.get(f"{key}_html") or ""))
        if plain.strip():
            results.append((label, plain))
    for kind, label in (("experience", "工作经历"), ("projects", "项目经历"), ("education", "教育经历")):
        for record in resume.get(kind, []) or []:
            if not isinstance(record, dict) or not record.get("visible", True):
                continue
            plain = str(record.get("description") or "")
            if not plain.strip():
                plain = _html_to_plain(str(record.get("description_html") or ""))
            if plain.strip():
                results.append((label, plain))
    for section in resume.get("menu_sections", []) or []:
        section_id = str(section.get("id") or "")
        if not section_id.startswith("custom") or not section.get("enabled", True):
            continue
        for item in (resume.get("custom_data") or {}).get(section_id, []) or []:
            if isinstance(item, dict) and item.get("visible", True):
                text = str(item.get("description") or "")
                if not text.strip():
                    text = _html_to_plain(str(item.get("description_html") or ""))
                if text.strip():
                    results.append((str(section.get("title") or "自定义内容"), text))
    return results


def check_resume(resume: dict[str, Any]) -> list[dict[str, Any]]:
    """Return low-confidence-free, offline regex findings with line numbers."""
    findings: list[dict[str, Any]] = []
    for field, raw_text in _resume_texts(resume):
        text = unescape(raw_text)
        lines = text.splitlines() or [text]
        for line_number, line in enumerate(lines, start=1):
            for source, (suggestion, reason) in REPLACEMENTS.items():
                start = 0
                while (position := line.find(source, start)) >= 0:
                    findings.append({
                        "field": field,
                        "line": line_number,
                        "text": line[max(0, position - 14): position + len(source) + 14].strip(),
                        "suggestion": suggestion,
                        "reason": reason,
                    })
                    start = position + len(source)
            for match in re.finditer(r"([，。！？、；：,.!?;:])\1+", line):
                findings.append({
                    "field": field,
                    "line": line_number,
                    "text": match.group(0),
                    "suggestion": match.group(0)[0],
                    "reason": "重复标点",
                })
            for match in re.finditer(r"\b([A-Za-z]{2,})\s+\1\b", line, flags=re.IGNORECASE):
                findings.append({
                    "field": field,
                    "line": line_number,
                    "text": match.group(0),
                    "suggestion": match.group(1),
                    "reason": "重复英文单词",
                })
    return findings


def format_resume_text(resume: dict[str, Any]) -> dict[str, Any]:
    """Return a copy with harmless whitespace and repeated spaces normalized."""
    clone = dict(resume)
    clone["basic"] = dict(resume.get("basic") or {})
    for key in ("name", "headline", "employment_status", "birth_date", "email", "phone", "location", "website"):
        clone["basic"][key] = re.sub(r"[ \t]+", " ", str(clone["basic"].get(key) or "")).strip()
    for field in ("summary", "skills", "self_evaluation"):
        if field in clone:
            clone[field] = "\n".join(re.sub(r"[ \t]+", " ", line).strip() for line in str(clone[field]).splitlines()).strip()
    for kind in ("experience", "projects", "education"):
        if isinstance(resume.get(kind), list):
            clone[kind] = [dict(record) for record in resume[kind]]
            for record in clone[kind]:
                for key in ("company", "position", "school", "name", "role", "major", "degree", "description"):
                    if key in record and not record.get(f"{key}_html"):
                        record[key] = "\n".join(
                            re.sub(r"[ \t]+", " ", line).strip()
                            for line in str(record.get(key) or "").splitlines()
                        ).strip()
    return clone
