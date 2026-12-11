# ✨ Magic Resume Desktop

Magic Resume Desktop is a **fully local** resume editor built with Python and PySide6. It needs no account, browser, or application server. Resumes and images stay in a local SQLite database; editing, preview, proofreading, import, and export run on-device.

## Features

- 🖥️ Native UI, live preview, autosave, undo/redo, and multiple local resumes; optional JSON mirroring to a chosen folder on this device
- 📝 Summary, skills, work/projects/education, custom sections and entries, certificates, and portfolio images
- ✍️ Rich text (bold, italic, underline, ordered/unordered lists), profile photos, contact fields, icons, and field ordering
- 🎨 Nine local templates plus theme color, typography, line-height, page padding, and spacing controls
- 🔎 Offline rule-based proofreading and conservative text formatting; no content is sent to a cloud service
- 📄 Export A4/long-page PDF, long PNG, Markdown, and local print
- 🔁 Import/export JSON; import Markdown, text, and text-extractable PDFs, including legacy Magic Resume web data
- 🔐 No cloud AI, network API, or remote-image loading. Web features that depend on hosted AI proofreading/polishing are intentionally not connected; scanned PDFs need local OCR before importing their text

## Run

Python 3.10 or later is required. The app uses PySide6 Essentials (without Qt WebEngine); Node.js, pnpm, Docker, and a browser are not required.

### Windows

```powershell
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

You can also install the dependency and launch `start.bat`.

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

Alternatively:

```bash
python -m resume_desktop
```

Optional editable install:

```bash
pip install -e .
magic-resume
```

## Local data

On first launch, the app creates `resumes.sqlite3` in the user's application data directory:

- Windows: `%LOCALAPPDATA%\MagicResume\resumes.sqlite3`
- macOS: `~/Library/Application Support/MagicResume/resumes.sqlite3`
- Linux: `$XDG_DATA_HOME/magic-resume/resumes.sqlite3`, or `~/.local/share/magic-resume/resumes.sqlite3` when `XDG_DATA_HOME` is unset

Use **Open local data folder** in the sidebar to open that directory. **Set local backup folder** mirrors each resume to an individual JSON file on this device; this is one-way and does not merge changes made in that folder. You can also import JSON manually; import creates a new local resume and does not modify the source file.

## Development and tests

```bash
python -m unittest discover -s tests -v
```

The desktop data model, SQLite storage, and resume preview use local Python code and make no network requests. The former Web/Node source remains in the repository as a migration reference; the current desktop entry point is `main.py` / `python -m resume_desktop`. Running it does not start the old web service or read the web app's environment variables.

## License

See [LICENSE](LICENSE) for the project's license and use restrictions.
