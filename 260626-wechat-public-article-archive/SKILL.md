---
name: wechat-public-article-archive
description: Convert publicly accessible WeChat Official Account articles from mp.weixin.qq.com into Markdown plus localized images, or maintain the Chrome capture plugin that saves WeChat articles locally and/or syncs them to Feishu cloud docs. Use when the user provides WeChat article URLs for conversion, asks about the WeChat capture extension, or asks to adjust local ZIP / Feishu sync behavior.
author: ChatGPT for Jane
version: 0.2.2
tags:
  - wechat
  - 微信公众号
  - mp.weixin.qq.com
  - markdown
  - images
  - archive
  - aipkm
  - obsidian
  - rag
  - agent-skill
---

# WeChat Public Article Archive Skill

## Purpose

Use this skill to convert publicly accessible WeChat Official Account articles into a structured local archive:

```text
<output-dir>/
  converted/
    <article-title-or-safe-folder>/
      <article-title>.md
      images/
        img_001.png
        img_002.jpg
      metadata.json
      conversion.log
  conversion_report.md
```

The conversion backend is `jackwener/wechat-article-to-markdown`, which fetches `mp.weixin.qq.com/s/...` articles, extracts metadata, converts WeChat HTML to Markdown, downloads images into `images/`, and rewrites Markdown image links.

It also covers the current Chrome extension business logic:

- `仅保存到本地`: download a ZIP containing Markdown, localized images, and metadata. After download, the popup should offer local actions: show the downloaded file in the file manager and copy the local path.
- `仅同步到飞书`: create a Feishu cloud document only. It must not download a local ZIP.
- `本地 + 飞书`: create both outputs. The popup should not show four action buttons at once; use a result switcher with `飞书` actions (open doc, copy doc URL) and `本地` actions (show file, copy local path).
- If Feishu sync fails in `本地 + 飞书`, keep the local ZIP result visible and report Feishu as failed. If Feishu sync fails in `仅同步到飞书`, the operation should fail instead of returning a fake success.
- Do not offer "sync then auto-delete local ZIP" as a normal option. It conflicts with the meaning of `本地 + 飞书`; if local output is requested, preserve it.
- Do not keep a separate "capture then auto-sync to Feishu" toggle. The three save modes are explicit; local-only should stay local-only unless the user manually syncs from the popup result.
- The popup should visibly expose the active save mode and allow switching between `本地`, `飞书`, and `两者`; switching mode must persist to `chrome.storage.local.saveConfig` immediately.
- The popup owns the high-frequency `同步图片` switch. Default is on. When off, Feishu sync should remove Markdown image lines and send no image payload; local ZIP output is unaffected.
- Feishu sync should return a cloud-doc URL to the popup. The popup must support both opening the URL and copying it.

## When to use

Use this skill when the user asks to:

- Save a public WeChat article as Markdown.
- Convert one or more WeChat article URLs into Markdown with local images.
- Prepare WeChat articles for private knowledge-base ingestion, Obsidian, AIPKM, RAG, summarization, or tagging.
- Let an agent do the execution instead of requiring the user to install tools locally.
- Maintain or debug the WeChat capture Chrome extension, especially save modes, image capture, local ZIP download, Feishu sync, or popup/options UX.

## Do not use this skill when

- The URL is not publicly accessible.
- The task requires bypassing login, paywalls, verification, captcha, private permissions, or platform access control.
- The user asks to redistribute a third-party article as a public asset without permission.
- The request is better handled as summary, citation extraction, outline, or commentary instead of full archival conversion.

For third-party copyrighted articles, preserve original source metadata and keep full-text output private unless the user confirms they have rights to reuse it. For shareable outputs, prefer summary, notes, tags, small excerpts, and the original URL.

## Inputs

Accept one of these:

1. A single URL:

```bash
python scripts/convert_wechat_article.py --url "https://mp.weixin.qq.com/s/xxxxxxxx" --output-dir ./wechat_archive
```

2. A text file with one URL per line:

```bash
python scripts/convert_wechat_article.py --url-file ./examples/urls.sample.txt --output-dir ./wechat_archive
```

Supported URL format:

```text
https://mp.weixin.qq.com/s/...
http://mp.weixin.qq.com/s/...
```

## Prerequisites

The wrapper can install the backend automatically when `uv` or `pipx` exists.

Preferred install path:

```bash
uv tool install wechat-article-to-markdown
```

Fallback:

```bash
pipx install wechat-article-to-markdown
```

The backend may need to download or launch a browser runtime through Camoufox/Playwright. If the environment blocks GitHub, browser runtime download may fail. In that case, report the failure precisely and do not claim the article was converted.

For the Chrome extension:

- The extension itself can be loaded in Chrome on macOS or Windows.
- API-direct Feishu sync can work on Windows after App ID / App Secret are configured.
- The current `companion/install.sh` is macOS-specific because it installs a `launchd` service. Windows local `lark-cli` companion support requires a separate PowerShell/service startup path.
- The extension must include host permissions for WeChat image CDNs such as `mmbiz.qpic.cn`; otherwise local and Feishu image output can silently become zero images.

## Execution protocol for agents

1. Confirm the URL is a public `mp.weixin.qq.com/s/...` article URL.
2. Create an isolated workspace. Do not run inside the user's existing notes folder directly.
3. Run the wrapper from this skill package:

```bash
python scripts/convert_wechat_article.py --url "<WECHAT_ARTICLE_URL>" --output-dir "<OUTPUT_DIR>"
```

4. Inspect `conversion_report.md`.
5. Verify that each successful item contains:
   - one `.md` file,
   - an `images/` directory,
   - `metadata.json`,
   - `conversion.log`.
6. Return only the resulting archive path or zipped artifact to the user. Do not paste a third-party full article into chat.
7. If conversion fails, report the exact failure class using the table below.

## Failure classification

| Failure signal | Classification | Agent response |
|---|---|---|
| URL does not contain `mp.weixin.qq.com/s/` | `unsupported_url` | Ask for a public WeChat article URL. |
| DNS/API error for `api.github.com` | `browser_runtime_download_blocked` | Explain that Camoufox/Playwright runtime download was blocked by network/DNS. |
| captcha, verify, login, `环境异常` | `wechat_access_control` | Explain that the page requires verification or access control and cannot be bypassed. |
| command not found, no uv/pipx | `dependency_missing` | Install via uv/pipx if allowed; otherwise return install commands. |
| no `output/<article-title>` folder after command | `no_output_detected` | Return logs and avoid claiming success. |
| Markdown exists but images folder empty | `partial_image_download` | Report partial success and preserve the Markdown. |

## Output contract

For each converted article, write `metadata.json` with at least:

```json
{
  "source_url": "https://mp.weixin.qq.com/s/...",
  "status": "success|failed|partial",
  "backend": "wechat-article-to-markdown",
  "created_at": "ISO-8601 timestamp",
  "markdown_files": ["article.md"],
  "image_count": 0,
  "failure_class": null,
  "notes": []
}
```

Also write a top-level `conversion_report.md` summarizing all URLs, status, output paths, image counts, and failure reasons.

## Quality checks

After conversion, check:

- Markdown file is non-empty.
- Image links in Markdown use relative paths like `images/img_001.png`.
- `images/` exists if the article contains images.
- Source URL and conversion time are preserved.
- No generated file is placed outside the requested output directory.

For extension changes, also check:

- `仅同步到飞书` does not call `chrome.downloads.download`.
- Any mode that downloads locally returns enough data for `chrome.downloads.show(downloadId)` and path copying.
- `本地 + 飞书` uses a result switcher, not a flat row of four buttons.
- Feishu failures are surfaced as failures or partial success, not silently treated as complete.
- `仅保存到本地` does not auto-sync through a hidden behavior setting.
- Changing the save mode in settings or popup persists immediately; do not require changing another field to trigger storage writes.
- Turning off `同步图片` affects only Feishu sync, not the local ZIP archive.

## Example final response to user

Use a concise response like:

```text
已完成。成功转换 1 篇，输出为 Markdown + 本地 images 目录。下载：<archive.zip>
```

If failed:

```text
没有完成转换。失败原因是 browser_runtime_download_blocked：当前环境无法访问 api.github.com 下载 Camoufox 浏览器运行时。项目本身已安装，失败发生在真实网页抓取阶段。
```
