"""Self-contained HTML rendering for local resume preview and export."""

from __future__ import annotations

from html import escape
import re
from typing import Any

from .models import DEFAULT_GLOBAL_SETTINGS, ICON_GLYPHS, safe_image_data_uri


TEMPLATE_STYLES = {
    "classic": {"font": "Georgia, 'Noto Serif', serif", "header": "left", "rule": "solid", "accent": "#303030", "layout": "single"},
    "modern": {"font": "Arial, 'Noto Sans SC', sans-serif", "header": "left", "rule": "solid", "accent": "#5B55E8", "layout": "left-right"},
    "left-right": {"font": "Arial, 'Noto Sans SC', sans-serif", "header": "left", "rule": "blocks", "accent": "#2F6FED", "layout": "single"},
    "timeline": {"font": "Arial, 'Noto Sans SC', sans-serif", "header": "left", "rule": "timeline", "accent": "#0F766E", "layout": "single"},
    "minimalist": {"font": "Arial, 'Noto Sans SC', sans-serif", "header": "left", "rule": "minimal", "accent": "#334155", "layout": "single"},
    "elegant": {"font": "Georgia, 'Noto Serif', serif", "header": "center", "rule": "double", "accent": "#7C5C46", "layout": "single"},
    "creative": {"font": "Arial, 'Noto Sans SC', sans-serif", "header": "left", "rule": "solid", "accent": "#BE3566", "layout": "creative"},
    "editorial": {"font": "Georgia, 'Noto Serif', serif", "header": "left", "rule": "editorial", "accent": "#AB3B2D", "layout": "single"},
    "swiss": {"font": "Arial, 'Noto Sans SC', sans-serif", "header": "left", "rule": "swiss", "accent": "#D74435", "layout": "single"},
}

FIELD_ICONS = {
    "email": "✉", "phone": "☎", "birth_date": "◷", "employment_status": "▣",
    "location": "⌖", "website": "↗", "headline": "◇", "name": "•",
}

LEGACY_ICON_MAP = ICON_GLYPHS


def _e(value: Any) -> str:
    return escape(str(value or ""), quote=True)


def _safe_color(value: Any, fallback: str) -> str:
    color = str(value or "")
    if re.fullmatch(r"#[0-9a-fA-F]{6}", color):
        return color
    return fallback


def _rich(value: Any) -> str:
    """Sanitize persisted rich text to a deliberately small HTML subset."""
    text = str(value or "")
    if not text.strip():
        return ""
    allowed = {"p", "br", "strong", "b", "em", "i", "u", "ul", "ol", "li"}
    tags: list[str] = []
    def replace_tag(match: re.Match[str]) -> str:
        raw = match.group(0)
        name_match = re.match(r"</?\s*([a-zA-Z0-9]+)", raw)
        if not name_match:
            return ""
        tag = name_match.group(1).lower()
        if tag not in allowed:
            return ""
        if raw.startswith("</"):
            return f"</{tag}>"
        if tag == "br":
            return "<br>"
        tags.append(tag)
        return f"<{tag}>"
    cleaned = re.sub(r"<[^>]*>", replace_tag, text)
    cleaned = re.sub(r"\s+on[a-z]+\s*=\s*(?:\"[^\"]*\"|'[^']*'|[^\s>]+)", "", cleaned, flags=re.I)
    return cleaned.replace("javascript:", "",).strip()


def _text_or_html(record: dict[str, Any], key: str) -> str:
    rich = record.get(f"{key}_html")
    if rich and str(rich).strip():
        return _rich(rich)
    raw_text = str(record.get(key, "") or "")
    if not raw_text.strip():
        return ""
    rendered: list[str] = []
    bullet_items: list[str] = []

    def flush_bullets() -> None:
        if bullet_items:
            rendered.append("<ul class='detail-list'>" + "".join(f"<li>{item}</li>" for item in bullet_items) + "</ul>")
            bullet_items.clear()

    for line in raw_text.splitlines():
        stripped = line.strip()
        if not stripped:
            flush_bullets()
            continue
        match = re.match(r"^(?:[-*•–])\s+(.+)$", stripped)
        if match:
            bullet_items.append(_e(match.group(1)))
        else:
            flush_bullets()
            rendered.append(_e(stripped))
    flush_bullets()
    return "<br>".join(rendered)


def _section_enabled(resume: dict[str, Any], section_id: str, default: bool = True) -> bool:
    sections = resume.get("menu_sections") or []
    for section in sections:
        if section.get("id") == section_id:
            return bool(section.get("enabled", default))
    return default


def _section_title(resume: dict[str, Any], section_id: str, fallback: str) -> str:
    for section in resume.get("menu_sections") or []:
        if section.get("id") == section_id:
            return str(section.get("title") or fallback)
    return fallback


def _ordered_contact_fields(basic: dict[str, Any]) -> list[dict[str, Any]]:
    defaults = [
        {"key": "email", "label": "电子邮箱", "visible": True, "order": 0},
        {"key": "phone", "label": "联系电话", "visible": True, "order": 1},
        {"key": "birth_date", "label": "出生年月", "visible": True, "order": 2},
        {"key": "employment_status", "label": "求职状态", "visible": True, "order": 3},
        {"key": "location", "label": "所在地", "visible": True, "order": 4},
        {"key": "website", "label": "个人主页", "visible": True, "order": 5},
    ]
    configured = basic.get("field_order") or defaults
    return sorted(
        [field for field in configured if isinstance(field, dict)],
        key=lambda field: int(field.get("order", 999)),
    )


def _basic_field_visible(basic: dict[str, Any], key: str) -> bool:
    for field in _ordered_contact_fields(basic):
        if field.get("key") == key:
            return bool(field.get("visible", True))
    return True


def _photo_html(basic: dict[str, Any]) -> str:
    data_uri = safe_image_data_uri(basic.get("photo"))
    config = basic.get("photo_config") or {}
    if not data_uri or not config.get("visible", True):
        return ""
    try:
        width = max(24, min(240, int(config.get("width", 90))))
        height = max(24, min(240, int(config.get("height", 120))))
    except (TypeError, ValueError):
        width, height = 90, 120
    radius_mode = config.get("border_radius", "none")
    radius = {"none": 0, "medium": 10, "full": 999}.get(radius_mode, config.get("custom_border_radius", 0))
    try:
        radius = max(0, min(120, int(radius)))
    except (TypeError, ValueError):
        radius = 0
    if radius_mode == "full":
        radius = 999
    return f'<img class="portrait" src="{data_uri}" style="width:{width}px;height:{height}px;border-radius:{radius}px" alt="个人头像">'


def _contact_markup(resume: dict[str, Any], settings: dict[str, Any]) -> str:
    basic = resume.get("basic") or {}
    fields = _ordered_contact_fields(basic)
    custom = basic.get("custom_fields") or []
    known_values = {
        "email": basic.get("email"), "phone": basic.get("phone"), "birth_date": basic.get("birth_date"),
        "employment_status": basic.get("employment_status"), "location": basic.get("location"), "website": basic.get("website"),
    }
    icon_map = basic.get("icons") or {}
    rows: list[str] = []
    if settings.get("use_icon_mode", False):
        for field in fields:
            key = str(field.get("key") or "")
            if key in {"name", "headline"}:
                continue
            value = str(known_values.get(key) or "").strip()
            if not value or not field.get("visible", True):
                continue
            icon = str(icon_map.get(key) or FIELD_ICONS.get(key, "•"))
            icon = LEGACY_ICON_MAP.get(icon.casefold(), icon)
            label = str(field.get("label") or key)
            display_label = bool(field.get("display_label", False))
            rows.append(
                f'<div class="contact-item"><span class="contact-icon">{_e(icon)}</span>'
                f'<span>{_e(label + "：" if display_label else "")}{_e(value)}</span></div>'
            )
        for field in custom:
            if not isinstance(field, dict) or not field.get("visible", True) or not str(field.get("value") or "").strip():
                continue
            icon = str(field.get("icon") or "⌘")
            icon = LEGACY_ICON_MAP.get(icon.casefold(), icon)
            label = str(field.get("label") or "")
            prefix = f"{label}：" if field.get("display_label", field.get("displayLabel", False)) else ""
            rows.append(f'<div class="contact-item"><span class="contact-icon">{_e(icon)}</span><span>{_e(prefix + str(field.get("value")))}</span></div>')
    else:
        for field in fields:
            key = str(field.get("key") or "")
            if key in {"name", "headline"}:
                continue
            value = str(known_values.get(key) or "").strip()
            if not value or not field.get("visible", True):
                continue
            label = str(field.get("label") or key)
            rows.append(f'<div class="contact-item">{_e(label)}：{_e(value)}</div>')
        for field in custom:
            if not isinstance(field, dict) or not field.get("visible", True) or not str(field.get("value") or "").strip():
                continue
            label = str(field.get("label") or "联系方式")
            rows.append(f'<div class="contact-item">{_e(label)}：{_e(field.get("value"))}</div>')
    return "".join(rows)


def _plain_section(title: str, body: str, section_class: str = "") -> str:
    if not body.strip():
        return ""
    css = f"section resume-section {section_class}".strip()
    return f'<section class="{css}"><h2>{_e(title)}</h2><div class="section-body">{body}</div></section>'


def _entry_head_markup(title: Any, subtitle: Any, meta: str, settings: dict[str, Any]) -> str:
    title_html = f"<h3>{_e(title)}</h3>" if str(title or "").strip() else ""
    subtitle_text = str(subtitle or "").strip()
    if settings.get("center_subtitle"):
        flexible = bool(settings.get("flexible_header_layout", True))
        title_width, subtitle_width = ("42%", "34%") if flexible else ("50%", "25%")
        meta_width = "24%" if flexible else "25%"
        subtitle_html = f'<td class="entry-subtitle-cell" width="{subtitle_width}">{_e(subtitle_text)}</td>'
        title_cell = f'<td class="entry-title-cell" width="{title_width}">{title_html}</td>'
        meta_cell = f'<td class="entry-meta" width="{meta_width}" align="right">{meta}</td>'
        return f'<table class="entry-head" width="100%" cellspacing="0" cellpadding="0"><tbody><tr>{title_cell}{subtitle_html}{meta_cell}</tr></tbody></table>'

    title_width = "70%" if settings.get("flexible_header_layout", True) else "60%"
    meta_cell = f'<td class="entry-meta" width="{100 - int(title_width[:-1])}%" align="right">{meta}</td>'
    subtitle_html = f'<div class="entry-subtitle">{_e(subtitle_text)}</div>' if subtitle_text else ""
    return (
        f'<table class="entry-head" width="100%" cellspacing="0" cellpadding="0"><tbody><tr>'
        f'<td class="entry-title-cell" width="{title_width}">{title_html}</td>{meta_cell}'
        f'</tr></tbody></table>{subtitle_html}'
    )


def _render_collection(
    kind: str,
    title: str,
    records: list[Any],
    settings: dict[str, Any],
) -> str:
    entries: list[str] = []
    for record in records:
        if not isinstance(record, dict) or not record.get("visible", True):
            continue
        title_text = record.get({"experience": "company", "projects": "name", "education": "school"}[kind]) or ""
        subtitle = record.get({"experience": "position", "projects": "role", "education": "degree"}[kind]) or ""
        date = record.get("date") or ""
        location = record.get("location") or ""
        if kind == "education" and record.get("major"):
            subtitle = " · ".join(filter(None, (str(subtitle), str(record.get("major")))))
        if kind == "education" and record.get("gpa"):
            date = " · ".join(filter(None, (str(date), f"GPA {record['gpa']}")))
        if kind == "projects" and record.get("link"):
            link_label = str(record.get("link_label") or record.get("link") or "项目链接")
            subtitle = " · ".join(filter(None, (str(subtitle), link_label)))
        meta = " · ".join(_e(value) for value in (date, location) if value)
        desc = _text_or_html(record, "description")
        header = _entry_head_markup(title_text, subtitle, meta, settings)
        entries.append(
            f'<article class="entry">{header}'
            f'<div class="entry-description">{desc}</div>'
            '</article>'
        )
    if not entries:
        return ""
    return f'<section class="resume-section collection-section"><h2>{_e(title)}</h2>{"".join(entries)}</section>'


def _render_custom_section(
    resume: dict[str, Any],
    section: dict[str, Any],
    settings: dict[str, Any],
) -> str:
    section_id = str(section.get("id") or "")
    if not section_id.startswith("custom") or not section.get("enabled", True):
        return ""
    entries = []
    custom_data = resume.get("custom_data") or {}
    for record in custom_data.get(section_id, []) or []:
        if not isinstance(record, dict) or not record.get("visible", True):
            continue
        title = record.get("title") or ""
        subtitle = record.get("subtitle") or ""
        date = _e(record.get("date_range") or "")
        description = _text_or_html(record, "description")
        header = _entry_head_markup(title, subtitle, date, settings)
        entries.append(
            f'<article class="entry">{header}'
            f'<div class="entry-description">{description}</div></article>'
        )
    if not entries:
        return ""
    return f'<section class="resume-section"><h2>{_e(section.get("title") or "自定义模块")}</h2>{"".join(entries)}</section>'


def _render_certificates(certificates: list[Any], title: str = "证书与作品") -> str:
    figures = []
    for certificate in certificates:
        if not isinstance(certificate, dict):
            continue
        data_uri = safe_image_data_uri(certificate.get("url"))
        if not data_uri:
            continue
        width = certificate.get("width", 100)
        try:
            width = max(10, min(100, int(width)))
        except (TypeError, ValueError):
            width = 100
        figures.append(f'<img class="certificate-image" style="width:{width}%" src="{data_uri}" alt="证书或作品图片">')
    if not figures:
        return ""
    return f'<section class="resume-section"><h2>{_e(title)}</h2><div class="certificate-gallery">{"".join(figures)}</div></section>'


def render_resume_html(
    resume: dict[str, Any],
    preview_scale: float = 1.0,
    page_mode: bool = False,
) -> str:
    """Render a complete standalone resume document with all CSS inline."""
    basic = resume.get("basic") or {}
    settings = {**DEFAULT_GLOBAL_SETTINGS, **(resume.get("global_settings") or {})}
    template_id = str(resume.get("template") or "modern").lower()
    if template_id not in TEMPLATE_STYLES:
        template_id = "modern"
    style = TEMPLATE_STYLES[template_id]
    accent = _safe_color(settings.get("theme_color"), style["accent"])
    font_value = str(settings.get("font_family") or "").strip()
    font = f'"{font_value}"' if re.fullmatch(r"[\w .'-]{1,80}", font_value, flags=re.UNICODE) else style["font"]
    try:
        base_size = max(8, min(24, float(settings.get("base_font_size", 10)) * preview_scale))
        header_size = max(12, min(48, float(settings.get("header_size", 24)) * preview_scale))
        subheader_size = max(9, min(28, float(settings.get("subheader_size", 12)) * preview_scale))
        line_height = max(1.0, min(2.0, float(settings.get("line_height", 1.45))))
        section_spacing = max(0, min(100, float(settings.get("section_spacing", 14)))) * preview_scale
        paragraph_spacing = max(0, min(50, float(settings.get("paragraph_spacing", 8)))) * preview_scale
        page_padding = max(0, min(100, float(settings.get("page_padding", 32)))) * preview_scale
    except (TypeError, ValueError):
        base_size, header_size, subheader_size, line_height = 10, 24, 12, 1.45
        section_spacing, paragraph_spacing, page_padding = 14, 8, 32

    name_visible = _basic_field_visible(basic, "name")
    headline_visible = _basic_field_visible(basic, "headline")
    name = str(basic.get("name") or "你的姓名").strip() if name_visible else ""
    headline = str(basic.get("headline") or "").strip() if headline_visible else ""
    name_html = f"<h1>{_e(name)}</h1>" if name else ""
    headline_html = f'<div class="headline">{_e(headline)}</div>' if headline else ""
    header_align = str(basic.get("layout") or style["header"])
    if header_align not in {"left", "center", "right"}:
        header_align = style["header"]
    photo = _photo_html(basic)
    contact = _contact_markup(resume, settings)

    header = (
        '<header class="resume-header">'
        f'<div class="header-copy">{name_html}'
        f'{headline_html}<div class="contact-list">{contact}</div></div>{photo}</header>'
    )

    layout = "left-right" if template_id == "modern" else style["layout"]
    sections: list[str] = []
    sidebar_sections: list[str] = []
    section_titles = {
        "summary": "个人简介",
        "skills": "专业技能",
        "experience": "工作经历",
        "projects": "项目经历",
        "education": "教育经历",
        "selfEvaluation": "自我评价",
        "certificates": "证书与作品",
    }
    raw_sections = resume.get("menu_sections") or []
    if not raw_sections:
        raw_sections = [
            {"id": section_id, "title": title, "enabled": True, "order": index}
            for index, (section_id, title) in enumerate(section_titles.items())
        ]
    ordered_sections = sorted(
        (section for section in raw_sections if isinstance(section, dict)),
        key=lambda section: int(section.get("order", 0)),
    )

    def add_section_markup(section_id: str, markup: str) -> None:
        target = sidebar_sections if template_id == "modern" and section_id == "education" else sections
        target.append(markup)

    for section in ordered_sections:
        section_id = str(section.get("id") or "")
        if not section.get("enabled", True) or section_id == "basic":
            continue
        section_title = str(section.get("title") or section_titles.get(section_id, "自定义模块"))
        if section_id == "summary":
            summary = _text_or_html({"summary": resume.get("summary"), "summary_html": resume.get("summary_html")}, "summary")
            add_section_markup(section_id, _plain_section(section_title, summary))
        elif section_id == "skills":
            skills = _text_or_html({"skills": resume.get("skills"), "skills_html": resume.get("skills_html")}, "skills")
            add_section_markup(section_id, _plain_section(section_title, skills, "skills-section"))
        elif section_id in {"experience", "projects", "education"}:
            add_section_markup(section_id, _render_collection(section_id, section_title, resume.get(section_id, []), settings))
        elif section_id == "selfEvaluation":
            self_evaluation = _text_or_html(
                {"self_evaluation": resume.get("self_evaluation") or resume.get("summary"), "self_evaluation_html": resume.get("self_evaluation_html")},
                "self_evaluation",
            )
            add_section_markup(section_id, _plain_section(section_title, self_evaluation))
        elif section_id == "certificates":
            add_section_markup(section_id, _render_certificates(resume.get("certificates", []) or [], section_title))
        elif section_id.startswith("custom"):
            add_section_markup(section_id, _render_custom_section(resume, section, settings))

    section_html = "".join(sections)
    sidebar_section_html = "".join(sidebar_sections)
    page_classes = [f"template-{template_id}", f"header-{header_align}", f"layout-{layout}"]
    if settings.get("flexible_header_layout"):
        page_classes.append("flex-header")
    if settings.get("center_subtitle"):
        page_classes.append("center-subtitle")
    if settings.get("page_break_lines_visible") and not page_mode:
        page_classes.append("show-page-guide")
    basic_enabled = _section_enabled(resume, "basic", True)
    if not basic_enabled or (not contact and not photo):
        page_classes.append("no-contact")

    if template_id == "modern":
        modern_name = (
            f'<h1 style="color:#ffffff;font-size:{header_size:.2f}pt;line-height:1.18;margin:0 0 5px">{_e(name)}</h1>'
            if name else ""
        )
        modern_headline = (
            f'<div class="headline" style="color:#ffffff;font-size:{subheader_size:.2f}pt">{_e(headline)}</div>'
            if headline else ""
        )
        modern_profile = (
            f'<header class="modern-profile" style="text-align:{header_align};">{photo}'
            f'{modern_name}{modern_headline}<div class="contact-list">{contact}</div></header>'
            if basic_enabled else ""
        )
        body_content = (
            '<table class="modern-columns" width="100%" cellspacing="0" cellpadding="0"><tbody><tr>'
            f'<td class="modern-sidebar" width="33%" valign="top" style="width:33%;vertical-align:top;background-color:{accent};color:#ffffff;padding:16px">'
            f'{modern_profile}{sidebar_section_html}</td>'
            '<td class="modern-main" width="67%" valign="top" style="width:67%;vertical-align:top;background-color:#ffffff;color:#202631;padding:4px 16px">'
            f'{section_html}</td></tr></tbody></table>'
        )
    else:
        body_content = f"{header if basic_enabled else ''}{section_html}"

    css = f"""
    * {{ box-sizing: border-box; }}
    html, body {{ margin:0; padding:0; background:{'#ffffff' if page_mode else '#eceff4'}; color:#202631; font-family:{font}; font-size:{base_size:.2f}pt; line-height:{line_height:.2f}; }}
    body {{ padding:{'0' if page_mode else '22px'}; }}
    .resume-page {{ position:relative; width:{'100%' if page_mode else '794px'}; min-height:{'0' if page_mode else '1123px'}; max-width:{'none' if page_mode else '100%'}; margin:{'0' if page_mode else '0 auto'}; background:white; padding:{page_padding:.1f}px; box-shadow:{'none' if page_mode else '0 5px 25px rgba(24,35,56,.12)'}; overflow:hidden; }}
    .resume-page::after {{ content:""; display:block; clear:both; }}
    .resume-header {{ position:relative; display:flex; align-items:flex-start; gap:22px; justify-content:space-between; padding:0 0 17px; border-bottom:2px solid {accent}; text-align:{header_align}; }}
    .header-copy {{ flex:1; min-width:0; }}
    h1 {{ color:{accent}; font-size:{header_size:.2f}pt; line-height:1.18; margin:0 0 5px; font-weight:700; letter-spacing:.01em; }}
    .headline {{ color:#485265; font-size:{subheader_size:.2f}pt; margin:0 0 9px; }}
    .contact-list {{ display:flex; flex-wrap:wrap; gap:4px 13px; justify-content:{'center' if header_align == 'center' else 'flex-start'}; color:#566174; font-size:.94em; }}
    .contact-item {{ display:inline-flex; align-items:center; gap:4px; overflow-wrap:anywhere; }}
    .contact-icon {{ color:{accent}; font-weight:700; }}
    .portrait {{ flex:0 0 auto; object-fit:cover; border:2px solid rgba(32,38,49,.09); }}
    .modern-columns {{ width:100%; table-layout:fixed; border-collapse:collapse; }}
    .modern-sidebar {{ width:33%; background-color:{accent}; color:#ffffff; vertical-align:top; padding:16px; }}
    .modern-main {{ width:67%; background-color:#ffffff; color:#202631; vertical-align:top; padding:4px 16px; }}
    .modern-profile {{ padding-bottom:14px; border-bottom:1px solid rgba(255,255,255,.38); color:#ffffff; }}
    .modern-profile .portrait {{ display:block; margin:0 auto 12px; }}
    .modern-profile .contact-list {{ display:block; color:#ffffff; text-align:left; }}
    .modern-profile .contact-item {{ display:block; margin:5px 0; color:#ffffff; overflow-wrap:anywhere; }}
    .modern-profile .contact-icon {{ color:#ffffff; }}
    .modern-sidebar .resume-section > h2 {{ color:#ffffff; border-color:rgba(255,255,255,.45); border-left:0; padding-left:0; }}
    .modern-sidebar h3, .modern-sidebar .entry-subtitle, .modern-sidebar .entry-subtitle-cell, .modern-sidebar .entry-meta, .modern-sidebar .entry-description {{ color:#ffffff; }}
    .modern-sidebar .entry-meta {{ text-align:left; }}
    .resume-section {{ margin-top:{section_spacing:.1f}px; break-inside:auto; }}
    .resume-section > h2 {{ color:{accent}; font-size:{subheader_size:.2f}pt; line-height:1.25; margin:0 0 7px; padding:0 0 4px; border-bottom:1px solid #d9dee7; font-weight:700; }}
    .section-body {{ white-space:normal; overflow-wrap:anywhere; }}
    .section-body p, .entry-description p {{ margin:0 0 {paragraph_spacing:.1f}px; }}
    .section-body p:last-child, .entry-description p:last-child {{ margin-bottom:0; }}
    .section-body ul, .section-body ol, .entry-description ul, .entry-description ol {{ margin:3px 0; padding-left:22px; }}
    ul.detail-list {{ list-style:disc; }}
    ul.detail-list li {{ padding-left:1px; margin:2px 0; }}
    .entry {{ margin:0 0 {paragraph_spacing:.1f}px; break-inside:avoid; }}
    .entry:last-child {{ margin-bottom:0; }}
    table.entry-head {{ width:100%; table-layout:fixed; border-collapse:collapse; margin:0 0 2px; }}
    .entry-head td {{ vertical-align:top; padding:0; }}
    h3 {{ font-size:1.02em; margin:0; color:#242a35; }}
    .entry-subtitle, .entry-subtitle-cell {{ color:#5b6472; }}
    .entry-subtitle-cell {{ text-align:center; }}
    .entry-meta {{ color:#737e8d; font-size:.91em; text-align:right; white-space:normal; }}
    .entry-description {{ margin-top:4px; overflow-wrap:anywhere; }}
    .entry-description:empty {{ display:none; }}
    .certificate-gallery {{ display:flex; flex-wrap:wrap; align-items:flex-start; gap:8px; }}
    .certificate-image {{ height:auto; max-height:360px; object-fit:contain; }}
    .layout-left-right .resume-header {{ border-bottom:0; padding-bottom:15px; }}
    .layout-left-right .resume-header::before {{ content:""; position:absolute; z-index:0; inset:-{page_padding:.1f}px -{page_padding:.1f}px auto; height:185px; background:{accent}; opacity:.1; }}
    .layout-left-right .resume-header > * {{ position:relative; z-index:1; }}
    .layout-left-right .resume-header h1 {{ color:{accent}; }}
    .layout-left-right .resume-section h2 {{ border-bottom:0; border-left:4px solid {accent}; padding:2px 0 2px 8px; }}
    .layout-left-right .contact-list {{ display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); justify-content:start; }}
    .layout-creative .resume-header {{ padding:18px; margin:-{page_padding:.1f}px -{page_padding:.1f}px 15px; background:{accent}; color:white; }}
    .layout-creative .resume-header h1, .layout-creative .resume-header .headline, .layout-creative .resume-header .contact-list, .layout-creative .contact-icon {{ color:white; }}
    .layout-creative .resume-section h2 {{ border-bottom:2px solid {accent}; }}
    .template-classic .resume-header {{ border-bottom:3px double {accent}; }}
    .template-classic .resume-section h2 {{ font-family:Georgia,serif; letter-spacing:.04em; }}
    .template-left-right .resume-section h2 {{ display:block; padding:5px 8px; background:{accent}; color:white; border:0; }}
    .template-timeline .entry {{ position:relative; border-left:2px solid {accent}33; padding-left:12px; }}
    .template-timeline .entry::before {{ content:""; position:absolute; left:-6px; top:5px; width:8px; height:8px; border-radius:50%; background:{accent}; }}
    .template-minimalist .resume-header {{ border-bottom:1px solid #e5e7eb; }}
    .template-minimalist .resume-section h2 {{ text-transform:uppercase; letter-spacing:.09em; border:0; }}
    .template-elegant .resume-header {{ border-bottom:3px double {accent}; }}
    .template-elegant .resume-header h1, .template-elegant .resume-header .headline {{ font-family:Georgia,serif; }}
    .template-elegant .resume-section h2 {{ font-family:Georgia,serif; }}
    .template-editorial .resume-header h1 {{ font-size:{header_size * 1.2:.2f}pt; letter-spacing:-.04em; }}
    .template-editorial .resume-section h2 {{ border-bottom:2px solid #202631; text-transform:uppercase; letter-spacing:.08em; }}
    .template-swiss .resume-header {{ border-bottom:5px solid {accent}; }}
    .template-swiss .resume-section h2 {{ border:0; background:#f1f3f5; padding:4px 7px; box-shadow:5px 0 0 {accent}; }}
    .header-center .resume-header {{ text-align:center; }}
    .header-center .resume-header {{ align-items:center; }}
    .header-center .contact-list {{ justify-content:center; }}
    .header-right .resume-header {{ text-align:right; }}
    .header-right .contact-list {{ justify-content:flex-end; }}
    .header-right .resume-header {{ flex-direction:row-reverse; }}
    .no-contact .resume-header {{ align-items:center; }}
    .resume-page.show-page-guide {{ background-image:linear-gradient(to bottom, transparent 1122px, #ff707033 1122px, #ff707033 1124px, transparent 1124px); background-size:100% 1123px; }}
    @media print {{ html, body {{ background:white; }} body {{ padding:0; }} .resume-page {{ width:auto; min-height:0; max-width:none; margin:0; box-shadow:none; padding:{page_padding:.1f}px; }} .resume-page.show-page-guide {{ background-image:none; }} }}
    """
    return (
        "<!DOCTYPE html><html lang=\"zh-Hans\"><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\"><style>"
        f"{css}</style></head><body><main class=\"resume-page {' '.join(page_classes)}\">"
        f"{body_content}</main></body></html>"
    )
