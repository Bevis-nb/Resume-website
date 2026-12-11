"""Local JSON mirroring for optional resume-folder backups."""

from __future__ import annotations

import json
from pathlib import Path
import re
from typing import Any

from .models import safe_filename


def _safe_resume_id(resume_id: Any) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_-]", "_", str(resume_id or "resume"))[:96]
    return cleaned or "resume"


def write_resume_backup(directory: str | Path, resume: dict[str, Any]) -> Path:
    """Atomically mirror one resume as a local JSON file and prune its old title.

    A stable, sanitized ID suffix distinguishes resumes with the same title.
    No URL or network access is involved.
    """
    destination = Path(directory).expanduser()
    destination.mkdir(parents=True, exist_ok=True)
    resume_id = _safe_resume_id(resume.get("id"))
    title = Path(safe_filename(str(resume.get("title") or "我的简历"), "json")).stem
    target = destination / f"{title}--{resume_id}.json"
    temporary = target.with_name(f".{target.name}.tmp")
    payload = json.dumps(resume, ensure_ascii=False, indent=2) + "\n"
    temporary.write_text(payload, encoding="utf-8")
    temporary.replace(target)
    for stale in destination.glob(f"*--{resume_id}.json"):
        if stale != target:
            try:
                stale.unlink()
            except OSError:
                pass
    return target


def remove_resume_backup(directory: str | Path, resume_id: Any) -> int:
    """Remove only JSON backup files carrying the selected resume ID suffix."""
    destination = Path(directory).expanduser()
    safe_id = _safe_resume_id(resume_id)
    removed = 0
    for backup in destination.glob(f"*--{safe_id}.json"):
        backup.unlink(missing_ok=True)
        removed += 1
    return removed
