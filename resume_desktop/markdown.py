"""Local Markdown export/import for portable, readable resume backups."""

from __future__ import annotations

import re
from typing import Any

from .models import html_to_text, normalize_resume

SECTION_LABELS = {
    "summary": "个人简介",
    "skills": "专业技能",
    "experience": "工作经历",
    "projects": "项目经历",
    "education": "教育经历",
    "selfEvaluation": "自我评价",
    "certificates": "证书与作品",
}


def _plain(value: Any) -> str:
    return html_to_text(value).strip()


def _lines(value: Any) -> list[str]:
    text = _plain(value)
    return [line.strip(" \t\r\n") for line in text.splitlines() if line.strip()]


def _markdown_body(value: Any) -> str:
    lines = _lines(value)
    if not lines:
        return ""
    return "\n".join(line if line.startswith(("- ", "* ", "• ")) else f"- {line}" for line in lines)


def generate_resume_markdown(resume: dict[str, Any]) -> str:
    """Export a human-readable Markdown resume from the local model."""
    basic = resume.get("basic") or {}
    lines = [f"# {basic.get('name') or '未命名'}", ""]
    headline = str(basic.get("headline") or "").strip()
    if headline:
        lines.append(f"**求职方向：** {headline}")
    contacts = []
    for label, key in (("邮箱", "email"), ("电话", "phone"), ("所在地", "location"), ("主页", "website")):
        value = str(basic.get(key) or "").strip()
        if value:
            contacts.append(f"**{label}：** {value}")
    if contacts:
        lines.append(" · ".join(contacts))
    lines.append("")

    section_values = {
        "summary": (resume.get("summary_html"), resume.get("summary")),
        "skills": (resume.get("skills_html"), resume.get("skills")),
        "experience": None,
        "projects": None,
        "education": None,
        "selfEvaluation": (resume.get("self_evaluation_html"), resume.get("self_evaluation")),
        "certificates": None,
    }
    sections = resume.get("menu_sections") or []
    for section in sorted((section for section in sections if section.get("enabled", True)), key=lambda item: item.get("order", 0)):
        section_id = section.get("id")
        title = str(section.get("title") or SECTION_LABELS.get(section_id, section_id))
        body_lines: list[str] = []

        if section_id in {"summary", "skills", "selfEvaluation"}:
            rich, plain = section_values[section_id]
            body_lines.extend(_lines(rich or plain))
        elif section_id in {"experience", "projects", "education"}:
            records = resume.get(section_id, [])
            for item in records if isinstance(records, list) else []:
                if not isinstance(item, dict) or not item.get("visible", True):
                    continue
                if section_id == "experience":
                    heading = " — ".join(part for part in (item.get("company"), item.get("position")) if part)
                elif section_id == "projects":
                    heading = " — ".join(part for part in (item.get("name"), item.get("role")) if part)
                else:
                    heading = " — ".join(part for part in (item.get("school"), item.get("degree"), item.get("major")) if part)
                date = str(item.get("date") or "").strip()
                if heading:
                    body_lines.extend([f"### {heading}{f'（{date}）' if date else ''}"])
                details = _markdown_body(item.get("description_html") or item.get("description"))
                if details:
                    body_lines.extend(details.splitlines())
                body_lines.append("")
        elif section_id == "certificates":
            certificates = resume.get("certificates", [])
            if certificates:
                body_lines.append(f"本简历包含 {len(certificates)} 张本地证书/作品图片，请使用 JSON 备份保留图片。")
        else:
            for item in (resume.get("custom_data") or {}).get(section_id, []):
                if not isinstance(item, dict) or not item.get("visible", True):
                    continue
                heading = " — ".join(part for part in (item.get("title"), item.get("subtitle")) if part)
                date = str(item.get("date_range") or "").strip()
                if heading:
                    body_lines.append(f"### {heading}{f'（{date}）' if date else ''}")
                details = _markdown_body(item.get("description_html") or item.get("description"))
                if details:
                    body_lines.extend(details.splitlines())
                body_lines.append("")

        body = "\n".join(body_lines).strip()
        if body:
            lines.extend([f"## {title}", "", body, ""])
    return "\n".join(lines).rstrip() + "\n"


def _section_kind(title: str) -> str | None:
    normalized = re.sub(r"[\s#：:]+", "", title).lower()
    aliases = {
        "个人简介": "summary",
        "简介": "summary",
        "summary": "summary",
        "专业技能": "skills",
        "技能": "skills",
        "skills": "skills",
        "工作经历": "experience",
        "工作经验": "experience",
        "experience": "experience",
        "项目经历": "projects",
        "项目经验": "projects",
        "projects": "projects",
        "教育经历": "education",
        "教育背景": "education",
        "education": "education",
        "自我评价": "selfEvaluation",
        "自我介绍": "selfEvaluation",
        "selfevaluation": "selfEvaluation",
    }
    for alias, kind in aliases.items():
        if normalized == re.sub(r"[\s#：:]+", "", alias).lower():
            return kind
    return None


def _parse_contact_line(text: str, resume: dict[str, Any]) -> None:
    basic = resume["basic"]
    mappings = {
        "求职方向": "headline",
        "职位": "headline",
        "邮箱": "email",
        "电话": "phone",
        "所在地": "location",
        "主页": "website",
    }
    for label, value in re.findall(r"\*\*([^*：:]+)[：:]\*\*\s*([^|·]+)", text):
        key = mappings.get(label.strip())
        if key:
            basic[key] = value.strip()


def _parse_record(lines: list[str], kind: str) -> dict[str, Any] | None:
    if not lines:
        return None
    title = ""
    role = ""
    date = ""
    descriptions = []
    for index, line in enumerate(lines):
        if line.startswith("### ") and not title:
            heading = line[4:].strip()
            match = re.match(r"(.+?)(?:（([^）]+)）)?$", heading)
            heading_text = match.group(1).strip() if match else heading
            date = match.group(2).strip() if match and match.group(2) else ""
            parts = [part.strip() for part in re.split(r"\s+—\s+", heading_text) if part.strip()]
            title = parts[0] if parts else heading_text
            role = parts[1] if len(parts) > 1 else ""
        elif line.startswith(("- ", "* ", "• ")):
            descriptions.append(line[2:].strip())
        elif index > 0 and line.strip():
            descriptions.append(line.strip())
    if not title and not descriptions:
        return None
    common = {
        "id": str(__import__("uuid").uuid4()),
        "date": date,
        "description": "\n".join(descriptions),
        "visible": True,
    }
    if kind == "experience":
        return {**common, "company": title, "position": role}
    if kind == "projects":
        return {**common, "name": title, "role": role, "link": "", "link_label": ""}
    return {**common, "school": title, "degree": role, "major": "", "gpa": ""}


def import_markdown_resume(markdown: str) -> dict[str, Any]:
    """Parse this app's Markdown export and common heading-based resumes."""
    if not markdown.strip():
        raise ValueError("Markdown 文件没有内容。")
    lines = [line.rstrip() for line in markdown.splitlines()]
    resume = normalize_resume({"title": "导入的简历", "basic": {}})
    basic = resume["basic"]
    current_kind: str | None = None
    section_buffer: list[str] = []
    records: dict[str, list[dict[str, Any]]] = {"experience": [], "projects": [], "education": []}

    def flush_section() -> None:
        nonlocal section_buffer, current_kind
        if current_kind in {"experience", "projects", "education"}:
            chunks: list[list[str]] = []
            current: list[str] = []
            for line in section_buffer:
                if line.startswith("### ") and current:
                    chunks.append(current)
                    current = [line]
                else:
                    current.append(line)
            if current:
                chunks.append(current)
            for chunk in chunks:
                record = _parse_record(chunk, current_kind)
                if record:
                    records[current_kind].append(record)
        elif current_kind in {"summary", "skills", "selfEvaluation"}:
            text = "\n".join(line for line in section_buffer if line.strip())
            if current_kind == "summary":
                resume["summary"] = text
            elif current_kind == "skills":
                resume["skills"] = text
            else:
                resume["self_evaluation"] = text
        section_buffer = []

    for index, line in enumerate(lines):
        if line.startswith("# ") and not basic.get("name"):
            basic["name"] = line[2:].strip()
            continue
        if line.startswith("## "):
            flush_section()
            current_kind = _section_kind(line[3:].strip())
            section_buffer = []
            continue
        if current_kind is None:
            _parse_contact_line(line, resume)
        else:
            section_buffer.append(line)
    flush_section()
    for kind, values in records.items():
        resume[kind] = values
    resume["menu_sections"] = [
        section for section in resume["menu_sections"]
        if section["id"] not in {"experience", "projects", "education", "skills", "summary", "selfEvaluation"}
    ]
    for section_id, title in (
        ("skills", "专业技能"),
        ("experience", "工作经历"),
        ("projects", "项目经历"),
        ("education", "教育经历"),
        ("summary", "个人简介"),
        ("selfEvaluation", "自我评价"),
    ):
        resume["menu_sections"].append(
            {"id": section_id, "title": title, "icon": "•", "enabled": True, "order": len(resume["menu_sections"])}
        )
    resume["title"] = (basic.get("name") or "导入的简历") + " · Markdown 导入"
    return resume
