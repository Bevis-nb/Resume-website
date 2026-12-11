"""Resume data helpers and compatibility with the former web application.

Only Python's standard library is used here. Rich text is sanitized locally,
legacy JSON is normalized without network access, and every new resume starts
without sample personal data.
"""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
from html import escape
from html.parser import HTMLParser
import re
from typing import Any
from uuid import uuid4

SCHEMA_VERSION = 2
VALID_TEMPLATES = {
    "classic",
    "modern",
    "left-right",
    "timeline",
    "minimalist",
    "elegant",
    "creative",
    "editorial",
    "swiss",
}

DEFAULT_BASIC_FIELDS = [
    {"id": "name", "key": "name", "label": "姓名", "visible": True},
    {"id": "headline", "key": "headline", "label": "职位", "visible": True},
    {"id": "employment_status", "key": "employment_status", "label": "状态", "visible": True},
    {"id": "birth_date", "key": "birth_date", "label": "生日", "visible": True},
    {"id": "email", "key": "email", "label": "邮箱", "visible": True},
    {"id": "phone", "key": "phone", "label": "电话", "visible": True},
    {"id": "location", "key": "location", "label": "所在地", "visible": True},
    {"id": "website", "key": "website", "label": "个人主页", "visible": True},
]

DEFAULT_MENU_SECTIONS = [
    {"id": "basic", "title": "基本信息", "icon": "👤", "enabled": True, "order": 0},
    {"id": "summary", "title": "个人简介", "icon": "📝", "enabled": True, "order": 1},
    {"id": "skills", "title": "专业技能", "icon": "⚡", "enabled": True, "order": 2},
    {"id": "experience", "title": "工作经历", "icon": "💼", "enabled": True, "order": 3},
    {"id": "projects", "title": "项目经历", "icon": "🚀", "enabled": True, "order": 4},
    {"id": "education", "title": "教育经历", "icon": "🎓", "enabled": True, "order": 5},
    {"id": "selfEvaluation", "title": "自我评价", "icon": "💬", "enabled": True, "order": 6},
    {"id": "certificates", "title": "证书与作品", "icon": "🏆", "enabled": False, "order": 7},
]

DEFAULT_GLOBAL_SETTINGS = {
    "theme_color": "#5B55E8",
    "font_family": "Noto Sans SC",
    "base_font_size": 10,
    "page_padding": 32,
    "paragraph_spacing": 8,
    "line_height": 1.45,
    "section_spacing": 14,
    "header_size": 24,
    "subheader_size": 12,
    "use_icon_mode": True,
    "center_subtitle": True,
    "flexible_header_layout": True,
    "auto_one_page": False,
    "page_break_lines_visible": True,
    "dark_mode": False,
}

ICON_GLYPHS = {
    "award": "🏅", "book": "📘", "bookmark": "🔖", "briefcase": "💼",
    "building": "🏢", "building2": "🏢", "calendarrange": "📅", "camera": "📷",
    "clock": "◷", "code": "⌨", "cpu": "▣", "database": "▤",
    "facebook": "f", "filecheck": "✓", "filetext": "▤", "filter": "▽",
    "flag": "⚑", "foldergit2": "📁", "gitbranch": "⎇", "github": "◉",
    "globe": "🌐", "graduationcap": "🎓", "heart": "♥", "instagram": "◎",
    "languages": "文", "layers": "▱", "library": "📚", "lightbulb": "💡",
    "link": "🔗", "linkedin": "in", "mail": "✉", "mappin": "⌖",
    "medal": "🥇", "messagesquare": "💬", "messagessquares": "🗨",
    "music": "♫", "palette": "🎨", "phone": "☎", "rocket": "🚀",
    "school": "🏫", "searchicon": "⌕", "send": "➤", "settings": "⚙",
    "share2": "↗", "smartphone": "▣", "star": "★", "target": "◎",
    "terminal": ">_", "thumbsup": "👍", "trophy": "🏆", "twitter": "𝕏",
    "user": "👤", "wallet": "▣", "zap": "⚡",
    "calendar": "◷",
}

ICON_OPTIONS = [
    ("👤", "人物"), ("✉", "邮箱"), ("☎", "电话"), ("⌖", "地点"),
    ("◷", "日期"), ("↗", "链接"), ("▣", "工作"), ("⌘", "自定义"),
    ("🎓", "教育"), ("🏅", "荣誉"), ("💻", "技术"), ("💬", "沟通"),
    ("📁", "项目"), ("🏆", "奖项"), ("🎨", "创意"), ("📷", "相机"),
    ("♥", "兴趣"), ("🔗", "社交链接"), ("⚙", "设置"), ("📚", "图书"),
]


def now_iso() -> str:
    """Return a timezone-aware timestamp suitable for local persistence."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def new_resume(title: str = "我的简历") -> dict[str, Any]:
    """Create a clean resume that has all web editor modules available."""
    timestamp = now_iso()
    return {
        "schema_version": SCHEMA_VERSION,
        "id": str(uuid4()),
        "title": title,
        "created_at": timestamp,
        "updated_at": timestamp,
        "template": "modern",
        "basic": {
            "name": "",
            "headline": "",
            "employment_status": "",
            "birth_date": "",
            "email": "",
            "phone": "",
            "location": "",
            "website": "",
            "layout": "left",
            "icons": {},
            "field_order": deepcopy(DEFAULT_BASIC_FIELDS),
            "custom_fields": [],
            "photo": "",
            "photo_config": {
                "width": 90,
                "height": 120,
                "aspect_ratio": "1:1",
                "border_radius": "none",
                "custom_border_radius": 0,
                "visible": True,
            },
            # Kept only for lossless migration; the offline app never fetches
            # contribution graphs or uses GitHub access tokens.
            "github_username": "",
            "github_contributions_visible": False,
        },
        "summary": "",
        "summary_html": "",
        "skills": "",
        "skills_html": "",
        "self_evaluation": "",
        "self_evaluation_html": "",
        "experience": [],
        "projects": [],
        "education": [],
        "certificates": [],
        "menu_sections": deepcopy(DEFAULT_MENU_SECTIONS),
        "custom_data": {},
        "global_settings": deepcopy(DEFAULT_GLOBAL_SETTINGS),
    }


class _HTMLTextExtractor(HTMLParser):
    """Small local HTML-to-text converter for old rich-text fields."""

    _BLOCK_TAGS = {
        "address", "blockquote", "br", "dd", "div", "dl", "dt", "h1", "h2",
        "h3", "h4", "li", "ol", "p", "pre", "section", "tr", "ul",
    }

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        if tag == "li":
            self.parts.append("\n• ")
        elif tag == "br":
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag == "li":
            self.parts.append("\n")
        elif tag in self._BLOCK_TAGS and tag != "br":
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        self.parts.append(data)


class _RichHTMLSanitizer(HTMLParser):
    """Allow basic formatting while dropping remote resources and active HTML."""

    ALLOWED_TAGS = {
        "a", "b", "blockquote", "br", "code", "del", "div", "em", "i",
        "li", "ol", "p", "s", "strong", "u", "ul",
    }
    VOID_TAGS = {"br"}
    SKIP_CONTENT_TAGS = {"iframe", "object", "script", "style", "svg"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.stack: list[tuple[str, str]] = []
        self.skip_depth = 0

    @staticmethod
    def _styled_tag(tag: str, attrs: list[tuple[str, str | None]]) -> str:
        if tag != "span":
            return tag if tag in _RichHTMLSanitizer.ALLOWED_TAGS else ""
        style = " ".join(value or "" for key, value in attrs if key.lower() == "style").lower()
        if "font-weight" in style and any(weight in style for weight in ("bold", "600", "700", "800", "900")):
            return "strong"
        if "font-style" in style and "italic" in style:
            return "em"
        if "text-decoration" in style and "underline" in style:
            return "u"
        return ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        if self.skip_depth:
            if tag in self.SKIP_CONTENT_TAGS:
                self.skip_depth += 1
            return
        if tag in self.SKIP_CONTENT_TAGS:
            self.skip_depth = 1
            return
        output_tag = self._styled_tag(tag, attrs)
        if not output_tag:
            return
        if output_tag == "br":
            self.parts.append("<br>")
            return
        self.parts.append(f"<{output_tag}>")
        self.stack.append((tag, output_tag))

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if self.skip_depth:
            if tag in self.SKIP_CONTENT_TAGS:
                self.skip_depth = max(0, self.skip_depth - 1)
            return
        for index in range(len(self.stack) - 1, -1, -1):
            original_tag, output_tag = self.stack[index]
            if original_tag == tag:
                self.parts.append(f"</{output_tag}>")
                del self.stack[index:]
                return

    def handle_data(self, data: str) -> None:
        if not self.skip_depth:
            self.parts.append(escape(data))

    def result(self) -> str:
        while self.stack:
            _original, output_tag = self.stack.pop()
            self.parts.append(f"</{output_tag}>")
        return "".join(self.parts)


def html_to_text(value: Any) -> str:
    """Convert rich text saved by the web app into plain text."""
    if value is None:
        return ""
    text = str(value)
    if not re.search(r"</?[a-zA-Z][^>]*>", text):
        return text.strip()
    parser = _HTMLTextExtractor()
    try:
        parser.feed(text)
        parser.close()
        text = "".join(parser.parts)
    except Exception:
        text = re.sub(r"<[^>]*>", " ", text)
    cleaned_lines = []
    for line in text.replace("\xa0", " ").splitlines():
        line = re.sub(r"[ \t]+", " ", line).strip()
        if line:
            cleaned_lines.append(line)
    return "\n".join(cleaned_lines).strip()


def sanitize_rich_html(value: Any) -> str:
    """Return a tiny safe formatting subset suitable for Qt rich-text widgets.

    All attributes are discarded, including href/src/style. In particular, a
    resume cannot cause an editor or preview to retrieve remote images/fonts.
    """
    if value is None:
        return ""
    text = str(value)
    if not text.strip():
        return ""
    if not re.search(r"</?[a-zA-Z][^>]*>", text):
        lines = [escape(line) for line in text.splitlines()]
        return "<p>" + "<br>".join(lines) + "</p>" if lines else ""
    parser = _RichHTMLSanitizer()
    try:
        parser.feed(text)
        parser.close()
        return parser.result()
    except Exception:
        return escape(html_to_text(text)).replace("\n", "<br>")


def safe_image_data_uri(value: Any) -> str:
    """Accept only embedded raster image data; never return a remote URL."""
    text = str(value or "").strip()
    match = re.fullmatch(
        r"data:(image/(?:png|jpeg|jpg|webp|gif));base64,([A-Za-z0-9+/=\r\n]+)",
        text,
        flags=re.IGNORECASE,
    )
    if not match:
        return ""
    payload = re.sub(r"\s+", "", match.group(2))
    return f"data:{match.group(1).lower()};base64,{payload}"


def _text(value: Any, default: str = "") -> str:
    if value is None or isinstance(value, (dict, list, tuple)):
        return default
    return str(value).strip()


def _record_list(value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, dict)]


def _date_range(item: dict[str, Any]) -> str:
    direct = _text(item.get("date") or item.get("dateRange") or item.get("date_range"))
    if direct:
        return direct
    start = _text(item.get("startDate") or item.get("start_date"))
    end = _text(item.get("endDate") or item.get("end_date"))
    if start and end:
        return f"{start} — {end}"
    return start or end


def _website_from_legacy_fields(basic: dict[str, Any]) -> str:
    direct = _text(basic.get("website") or basic.get("url"))
    if direct:
        return direct
    fields = basic.get("customFields") or basic.get("custom_fields")
    if isinstance(fields, list):
        for item in fields:
            if not isinstance(item, dict):
                continue
            label = _text(item.get("label")).lower()
            if any(key in label for key in ("网站", "主页", "website", "portfolio", "个人主页")):
                return _text(item.get("value"))
    return ""


def _normalize_field_key(key: Any) -> str:
    value = _text(key)
    return {
        "title": "headline",
        "employementStatus": "employment_status",
        "employmentStatus": "employment_status",
        "birthDate": "birth_date",
    }.get(value, value)


def _normalize_global_settings(raw: Any) -> dict[str, Any]:
    settings = deepcopy(DEFAULT_GLOBAL_SETTINGS)
    if not isinstance(raw, dict):
        return settings
    aliases = {
        "themeColor": "theme_color",
        "fontFamily": "font_family",
        "baseFontSize": "base_font_size",
        "pagePadding": "page_padding",
        "paragraphSpacing": "paragraph_spacing",
        "lineHeight": "line_height",
        "sectionSpacing": "section_spacing",
        "headerSize": "header_size",
        "subheaderSize": "subheader_size",
        "useIconMode": "use_icon_mode",
        "centerSubtitle": "center_subtitle",
        "flexibleHeaderLayout": "flexible_header_layout",
        "autoOnePage": "auto_one_page",
        "pageBreakLinesVisible": "page_break_lines_visible",
        "darkMode": "dark_mode",
    }
    for key, value in raw.items():
        normalized = aliases.get(key, key)
        if normalized in settings and value is not None:
            settings[normalized] = value
    font_family = _text(settings.get("font_family"), DEFAULT_GLOBAL_SETTINGS["font_family"])
    if not re.fullmatch(r"[\w .'-]{1,80}", font_family, flags=re.UNICODE):
        font_family = DEFAULT_GLOBAL_SETTINGS["font_family"]
    settings["font_family"] = font_family
    try:
        settings["base_font_size"] = max(8, min(24, int(settings["base_font_size"])))
        settings["page_padding"] = max(0, min(100, int(settings["page_padding"])))
        settings["paragraph_spacing"] = max(0, min(50, int(settings["paragraph_spacing"])))
        settings["section_spacing"] = max(0, min(100, int(settings["section_spacing"])))
        settings["header_size"] = max(12, min(42, int(settings["header_size"])))
        settings["subheader_size"] = max(9, min(28, int(settings["subheader_size"])))
        settings["line_height"] = max(1.0, min(2.0, float(settings["line_height"])))
    except (TypeError, ValueError):
        return deepcopy(DEFAULT_GLOBAL_SETTINGS)
    return settings


def _normalize_photo_config(raw: Any) -> dict[str, Any]:
    config = {
        "width": 90,
        "height": 120,
        "aspect_ratio": "1:1",
        "border_radius": "none",
        "custom_border_radius": 0,
        "visible": True,
    }
    if not isinstance(raw, dict):
        return config
    aliases = {
        "aspectRatio": "aspect_ratio",
        "borderRadius": "border_radius",
        "customBorderRadius": "custom_border_radius",
    }
    for key, value in raw.items():
        key = aliases.get(key, key)
        if key in config and value is not None:
            config[key] = value
    for key in ("width", "height", "custom_border_radius"):
        try:
            config[key] = max(0, min(240, int(config[key])))
        except (TypeError, ValueError):
            config[key] = 0 if key == "custom_border_radius" else (90 if key == "width" else 120)
    if config["aspect_ratio"] not in {"1:1", "4:3", "3:4", "16:9", "custom"}:
        config["aspect_ratio"] = "1:1"
    if config["border_radius"] not in {"none", "medium", "full", "custom"}:
        config["border_radius"] = "none"
    config["visible"] = bool(config["visible"])
    return config


def _normalize_menu_sections(raw: Any) -> list[dict[str, Any]]:
    if not isinstance(raw, list):
        return deepcopy(DEFAULT_MENU_SECTIONS)
    sections = []
    for index, item in enumerate(raw):
        if not isinstance(item, dict):
            continue
        section_id = _text(item.get("id"))
        if not section_id:
            continue
        sections.append(
            {
                "id": section_id,
                "title": _text(item.get("title"), section_id) or section_id,
                "icon": _text(item.get("icon"), "•") or "•",
                "enabled": bool(item.get("enabled", True)),
                "order": index,
            }
        )
    if not any(section["id"] == "basic" for section in sections):
        sections.insert(0, deepcopy(DEFAULT_MENU_SECTIONS[0]))
    for index, section in enumerate(sections):
        section["order"] = index
    return sections


def normalize_resume(raw: Any) -> dict[str, Any]:
    """Normalize native or legacy-web data into the desktop resume schema."""
    if not isinstance(raw, dict):
        raise ValueError("简历 JSON 顶层必须是对象。")
    legacy_basic = raw.get("basic")
    if not isinstance(legacy_basic, dict):
        legacy_basic = {}

    base = new_resume(_text(raw.get("title"), "我的简历") or "我的简历")
    base.update(
        {
            "id": _text(raw.get("id")) or base["id"],
            "created_at": _text(raw.get("created_at") or raw.get("createdAt")) or base["created_at"],
            "updated_at": _text(raw.get("updated_at") or raw.get("updatedAt")) or base["updated_at"],
        }
    )
    template = _text(raw.get("template") or raw.get("templateId"), "modern").lower()
    base["template"] = template if template in VALID_TEMPLATES else "modern"

    custom_fields = legacy_basic.get("custom_fields") or legacy_basic.get("customFields") or []
    normalized_custom_fields = []
    if isinstance(custom_fields, list):
        for item in custom_fields:
            if not isinstance(item, dict):
                continue
            normalized_custom_fields.append(
                {
                    "id": _text(item.get("id")) or str(uuid4()),
                    "label": _text(item.get("label")),
                    "value": _text(item.get("value")),
                    "icon": _text(item.get("icon"), "⌘") or "⌘",
                    "visible": bool(item.get("visible", True)),
                    "display_label": bool(item.get("display_label", item.get("displayLabel", False))),
                }
            )

    field_order_source = legacy_basic.get("field_order") or legacy_basic.get("fieldOrder")
    field_order = []
    if isinstance(field_order_source, list):
        for item in field_order_source:
            if not isinstance(item, dict):
                continue
            key = _normalize_field_key(item.get("key"))
            if key:
                field_order.append(
                    {
                        "id": _text(item.get("id"), key) or key,
                        "key": key,
                        "label": _text(item.get("label"), key) or key,
                        "visible": bool(item.get("visible", True)),
                    }
                )
    if not field_order:
        field_order = deepcopy(DEFAULT_BASIC_FIELDS)

    icons = legacy_basic.get("icons")
    if not isinstance(icons, dict):
        icons = {}
    normalized_icons = {_normalize_field_key(key): _text(value) for key, value in icons.items()}
    basic_layout = _text(legacy_basic.get("layout"), "left") or "left"
    if basic_layout not in {"left", "center", "right"}:
        basic_layout = "left"

    base["basic"] = {
        "name": _text(legacy_basic.get("name")),
        "headline": _text(legacy_basic.get("headline") or legacy_basic.get("title")),
        "employment_status": _text(
            legacy_basic.get("employment_status")
            or legacy_basic.get("employementStatus")
            or legacy_basic.get("employmentStatus")
        ),
        "birth_date": _text(legacy_basic.get("birth_date") or legacy_basic.get("birthDate")),
        "email": _text(legacy_basic.get("email")),
        "phone": _text(legacy_basic.get("phone")),
        "location": _text(legacy_basic.get("location")),
        "website": _website_from_legacy_fields(legacy_basic),
        "layout": basic_layout,
        "icons": normalized_icons,
        "field_order": field_order,
        "custom_fields": normalized_custom_fields,
        "photo": safe_image_data_uri(legacy_basic.get("photo")),
        "photo_config": _normalize_photo_config(
            legacy_basic.get("photo_config") or legacy_basic.get("photoConfig")
        ),
        "github_username": _text(legacy_basic.get("github_username") or legacy_basic.get("githubUseName")),
        "github_contributions_visible": False,
    }

    has_explicit_summary = any(
        raw.get(key) is not None
        for key in ("summary", "summaryContent", "summary_html", "summaryHtml")
    )
    summary_value = raw.get("summary")
    if summary_value is None:
        summary_value = raw.get("summaryContent")
    if summary_value is None:
        # Preserve older exports that used only the self-evaluation field, but
        # disable the extra desktop summary module below to avoid duplicate output.
        summary_value = raw.get("selfEvaluationContent")
    summary_html = raw.get("summary_html") or raw.get("summaryHtml")
    if summary_html is None and isinstance(summary_value, str) and re.search(r"</?[a-zA-Z][^>]*>", summary_value):
        summary_html = summary_value
    base["summary"] = html_to_text(summary_value)
    base["summary_html"] = sanitize_rich_html(summary_html)

    skills = raw.get("skills")
    skills_html = raw.get("skills_html") or raw.get("skillsHtml")
    if isinstance(skills, list):
        skill_lines = []
        for skill in skills:
            name = _text(skill.get("name")) if isinstance(skill, dict) else _text(skill)
            if name:
                skill_lines.append(name)
        base["skills"] = "\n".join(skill_lines)
    elif skills is not None:
        base["skills"] = html_to_text(skills)
        if skills_html is None and isinstance(skills, str) and re.search(r"</?[a-zA-Z][^>]*>", skills):
            skills_html = skills
    else:
        skill_source = raw.get("skillContent")
        base["skills"] = html_to_text(skill_source)
        if skills_html is None:
            skills_html = skill_source
    base["skills_html"] = sanitize_rich_html(skills_html)

    self_evaluation = raw.get("self_evaluation")
    if self_evaluation is None:
        self_evaluation = raw.get("selfEvaluationContent")
    self_evaluation_html = raw.get("self_evaluation_html") or raw.get("selfEvaluationHtml")
    if self_evaluation_html is None and isinstance(self_evaluation, str) and re.search(r"</?[a-zA-Z][^>]*>", self_evaluation):
        self_evaluation_html = self_evaluation
    base["self_evaluation"] = html_to_text(self_evaluation)
    base["self_evaluation_html"] = sanitize_rich_html(self_evaluation_html)

    normalized_experience = []
    for item in _record_list(raw.get("experience")):
        description_value = item.get("description") or item.get("details")
        description_html = item.get("description_html") or item.get("descriptionHtml")
        if description_html is None and isinstance(description_value, str) and re.search(r"</?[a-zA-Z][^>]*>", description_value):
            description_html = description_value
        normalized_experience.append(
            {
                "id": _text(item.get("id")) or str(uuid4()),
                "company": _text(item.get("company")),
                "position": _text(item.get("position") or item.get("role")),
                "date": _date_range(item),
                "location": _text(item.get("location")),
                "description": html_to_text(description_value),
                "description_html": sanitize_rich_html(description_html),
                "visible": bool(item.get("visible", True)),
            }
        )
    base["experience"] = normalized_experience

    normalized_projects = []
    for item in _record_list(raw.get("projects")):
        description_value = item.get("description") or item.get("details")
        description_html = item.get("description_html") or item.get("descriptionHtml")
        if description_html is None and isinstance(description_value, str) and re.search(r"</?[a-zA-Z][^>]*>", description_value):
            description_html = description_value
        normalized_projects.append(
            {
                "id": _text(item.get("id")) or str(uuid4()),
                "name": _text(item.get("name") or item.get("title")),
                "role": _text(item.get("role") or item.get("subtitle")),
                "date": _date_range(item),
                "link": _text(item.get("link") or item.get("url")),
                "link_label": _text(item.get("link_label") or item.get("linkLabel")),
                "description": html_to_text(description_value),
                "description_html": sanitize_rich_html(description_html),
                "visible": bool(item.get("visible", True)),
            }
        )
    base["projects"] = normalized_projects

    normalized_education = []
    for item in _record_list(raw.get("education")):
        description_value = item.get("description")
        description_html = item.get("description_html") or item.get("descriptionHtml")
        if description_html is None and isinstance(description_value, str) and re.search(r"</?[a-zA-Z][^>]*>", description_value):
            description_html = description_value
        normalized_education.append(
            {
                "id": _text(item.get("id")) or str(uuid4()),
                "school": _text(item.get("school")),
                "degree": _text(item.get("degree")),
                "major": _text(item.get("major")),
                "gpa": _text(item.get("gpa")),
                "date": _date_range(item),
                "description": html_to_text(description_value),
                "description_html": sanitize_rich_html(description_html),
                "visible": bool(item.get("visible", True)),
            }
        )
    base["education"] = normalized_education

    certificates = raw.get("certificates")
    normalized_certificates = []
    for item in _record_list(certificates):
        image_data = safe_image_data_uri(item.get("url") or item.get("data"))
        if image_data:
            try:
                width = max(10, min(100, int(item.get("width", 100))))
            except (TypeError, ValueError):
                width = 100
            normalized_certificates.append(
                {"id": _text(item.get("id")) or str(uuid4()), "url": image_data, "width": width}
            )
    base["certificates"] = normalized_certificates

    menu_source = raw.get("menu_sections") or raw.get("menuSections")
    base["menu_sections"] = _normalize_menu_sections(menu_source)
    if not has_explicit_summary:
        for section in base["menu_sections"]:
            if section.get("id") == "summary":
                section["enabled"] = False

    custom_source = raw.get("custom_data") or raw.get("customData")
    normalized_custom_data: dict[str, list[dict[str, Any]]] = {}
    if isinstance(custom_source, dict):
        for section_id, items in custom_source.items():
            if not isinstance(items, list):
                continue
            normalized_items = []
            for item in items:
                if not isinstance(item, dict):
                    continue
                description_value = item.get("description")
                description_html = item.get("description_html") or item.get("descriptionHtml")
                if description_html is None and isinstance(description_value, str) and re.search(r"</?[a-zA-Z][^>]*>", description_value):
                    description_html = description_value
                normalized_items.append(
                    {
                        "id": _text(item.get("id")) or str(uuid4()),
                        "title": _text(item.get("title")),
                        "subtitle": _text(item.get("subtitle")),
                        "date_range": _text(item.get("date_range") or item.get("dateRange")),
                        "description": html_to_text(description_value),
                        "description_html": sanitize_rich_html(description_html),
                        "visible": bool(item.get("visible", True)),
                    }
                )
            normalized_custom_data[str(section_id)] = normalized_items
    base["custom_data"] = normalized_custom_data
    base["global_settings"] = _normalize_global_settings(
        raw.get("global_settings") or raw.get("globalSettings")
    )
    return base


def extract_resume_payload(payload: Any) -> dict[str, Any]:
    """Find one resume in a direct export or persisted web-store JSON dump."""
    if isinstance(payload, list):
        candidates = [item for item in payload if isinstance(item, dict)]
        if not candidates:
            raise ValueError("没有找到可导入的简历。")
        return candidates[0]
    if not isinstance(payload, dict):
        raise ValueError("无法识别此文件中的简历数据。")

    state = payload.get("state")
    if isinstance(state, dict):
        stored = state.get("resumes")
        active_id = _text(state.get("activeResumeId") or state.get("currentResumeId"))
        if isinstance(stored, dict) and stored:
            if active_id and isinstance(stored.get(active_id), dict):
                return stored[active_id]
            candidates = [item for item in stored.values() if isinstance(item, dict)]
            if candidates:
                return max(candidates, key=lambda item: _text(item.get("updatedAt") or item.get("updated_at")))
        if isinstance(stored, list) and stored:
            candidates = [item for item in stored if isinstance(item, dict)]
            if candidates:
                return candidates[0]
        if "resumes" in state:
            raise ValueError("此简历库中没有可导入的简历。")

    stored = payload.get("resumes")
    if isinstance(stored, dict) and stored:
        candidates = [item for item in stored.values() if isinstance(item, dict)]
        if candidates:
            return max(candidates, key=lambda item: _text(item.get("updatedAt") or item.get("updated_at")))
    if isinstance(stored, list) and stored:
        candidates = [item for item in stored if isinstance(item, dict)]
        if candidates:
            return candidates[0]
    if "resumes" in payload:
        raise ValueError("此简历库中没有可导入的简历。")
    return payload


def clone_resume(resume: dict[str, Any], title: str | None = None) -> dict[str, Any]:
    """Return a deep copy with a fresh local identity and timestamps."""
    clone = deepcopy(resume)
    timestamp = now_iso()
    clone["id"] = str(uuid4())
    clone["title"] = title or f"{_text(resume.get('title'), '我的简历')} 副本"
    clone["created_at"] = timestamp
    clone["updated_at"] = timestamp
    return clone


def safe_filename(title: str, suffix: str) -> str:
    """Make a portable filename without changing the displayed resume title."""
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", title).strip(" .")
    return f"{cleaned or '我的简历'}.{suffix.lstrip('.')}"
