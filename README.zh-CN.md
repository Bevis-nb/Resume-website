# ✨ Magic Resume Desktop

Magic Resume Desktop 是一个**完全本地运行**的简历编辑器，使用 Python 与 PySide6 构建。无需账号、浏览器或应用服务器；简历和图片保存在本机 SQLite 数据库中，导入、预览、校对与导出都在本机完成。

## 功能

- 🖥️ 原生桌面界面、实时预览、自动保存、撤销 / 重做和多份简历管理；可选将简历自动镜像为本机文件夹中的 JSON 备份
- 📝 个人简介、技能、工作 / 项目 / 教育经历、自定义模块与条目、证书和作品图片
- ✍️ 富文本编辑（粗体、斜体、下划线、有序 / 无序列表）；支持头像、联系方式字段、图标和显示顺序
- 🎨 9 种本地模板、主题色、字号、字体、行距、页边距与模块间距设置
- 🔎 离线规则校对和安全的文字格式整理；不会把简历发送到云端，也不会自动改写
- 📄 导出 A4 / 长页 PDF、长页 PNG、Markdown；支持本机打印
- 🔁 导入 / 导出 JSON，导入 Markdown、文本和可提取文本的 PDF；可读取旧版 Magic Resume 网页数据
- 🔐 编辑和导出过程不调用云端 AI、网络 API 或远程图片。为遵守本地运行要求，Web 版依赖云端的 AI 润色 / 语法服务未接入；扫描版 PDF 目前需要先在本机 OCR，再导入文本

## 启动

需要 Python 3.10 或更新版本。桌面端使用 PySide6 Essentials（不包含 Qt WebEngine），不需要 Node.js、pnpm、Docker 或浏览器。

### Windows

```powershell
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

也可以先安装依赖后双击 `start.bat`。

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

也可以通过模块启动：

```bash
python -m resume_desktop
```

开发安装（可选）：

```bash
pip install -e .
magic-resume
```

## 本机数据位置

应用首次启动会在用户数据目录中创建 `resumes.sqlite3`：

- Windows：`%LOCALAPPDATA%\MagicResume\resumes.sqlite3`
- macOS：`~/Library/Application Support/MagicResume/resumes.sqlite3`
- Linux：`$XDG_DATA_HOME/magic-resume/resumes.sqlite3`；未设置时为 `~/.local/share/magic-resume/resumes.sqlite3`

侧边栏的“打开本地数据文件夹”可直接打开该目录；“设置本地备份文件夹”可将每份简历自动镜像为独立 JSON 文件。此备份是单向本机写入，不会自动合并文件夹中的更改；也可手动导入 JSON，导入会创建新的简历，不会覆盖原文件。

## 开发与测试

```bash
python -m unittest discover -s tests -v
```

核心数据模型、SQLite 存储和简历预览仅使用本地 Python 代码，不会发起网络请求。旧版 Web/Node 源码仍保留在仓库中用于迁移参考；当前桌面端入口是 `main.py` / `python -m resume_desktop`，运行时不启动旧网页服务，也不读取网页端环境变量。

## 协议

项目协议及使用限制请查看 [LICENSE](LICENSE)。
