#!/usr/bin/env python3
"""Agent wrapper for wechat-article-to-markdown.

This wrapper keeps the original backend isolated, adds metadata/logs, and
produces a stable output contract for AI agents.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, List, Optional, Tuple

BACKEND = "wechat-article-to-markdown"
SUPPORTED_RE = re.compile(r"^https?://mp\.weixin\.qq\.com/s/[A-Za-z0-9_\-]+")


@dataclass
class ConversionResult:
    source_url: str
    status: str
    backend: str
    created_at: str
    output_path: Optional[str]
    markdown_files: List[str]
    image_count: int
    failure_class: Optional[str]
    notes: List[str]
    log_file: Optional[str]
    command_returncode: Optional[int]


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def safe_name(value: str, fallback: str = "wechat_article") -> str:
    value = re.sub(r"[\\/:*?\"<>|\s]+", "_", value.strip())
    value = re.sub(r"_+", "_", value).strip("._")
    return value[:120] or fallback


def read_urls(args: argparse.Namespace) -> List[str]:
    urls: List[str] = []
    if args.url:
        urls.append(args.url.strip())
    if args.url_file:
        for line in Path(args.url_file).read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            urls.append(line)
    # Preserve order, de-duplicate.
    seen = set()
    unique = []
    for url in urls:
        if url not in seen:
            seen.add(url)
            unique.append(url)
    return unique


def classify_failure(text: str) -> str:
    t = text.lower()
    if "api.github.com" in t or "failed to resolve" in t or "name or service not known" in t:
        return "browser_runtime_download_blocked"
    if "captcha" in t or "verify" in t or "login" in t or "环境异常" in text or "验证" in text:
        return "wechat_access_control"
    if "command not found" in t or "no such file or directory" in t:
        return "dependency_missing"
    if "timed out" in t or "timeout" in t:
        return "timeout"
    return "unknown_error"


def ensure_backend(auto_install: bool) -> Tuple[bool, List[str]]:
    notes: List[str] = []
    if shutil.which(BACKEND):
        return True, notes
    if not auto_install:
        return False, ["Backend CLI not found and auto-install is disabled."]

    uv = shutil.which("uv")
    pipx = shutil.which("pipx")

    if uv:
        cmd = [uv, "tool", "install", BACKEND]
    elif pipx:
        cmd = [pipx, "install", BACKEND]
    else:
        return False, ["Backend CLI not found; neither uv nor pipx is available."]

    notes.append(f"Installing backend with: {' '.join(cmd)}")
    proc = subprocess.run(cmd, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=600)
    notes.append(proc.stdout[-4000:])
    if proc.returncode != 0:
        return False, notes

    return shutil.which(BACKEND) is not None, notes


def copy_tree_unique(src: Path, dst_parent: Path, fallback_slug: str) -> Path:
    name = safe_name(src.name, fallback=fallback_slug)
    dst = dst_parent / name
    if dst.exists():
        suffix = 2
        while (dst_parent / f"{name}_{suffix}").exists():
            suffix += 1
        dst = dst_parent / f"{name}_{suffix}"
    shutil.copytree(src, dst)
    return dst


def inspect_article_dir(article_dir: Path) -> Tuple[List[str], int, List[str]]:
    md_files = sorted(str(p.relative_to(article_dir)) for p in article_dir.glob("*.md"))
    images_dir = article_dir / "images"
    image_files = []
    if images_dir.exists():
        for ext in ("*.png", "*.jpg", "*.jpeg", "*.gif", "*.webp", "*.svg"):
            image_files.extend(images_dir.glob(ext))
    notes: List[str] = []
    if not md_files:
        notes.append("No markdown file found in converted article directory.")
    else:
        for rel in md_files:
            md_path = article_dir / rel
            if md_path.stat().st_size == 0:
                notes.append(f"Markdown file is empty: {rel}")
    if images_dir.exists() and not image_files:
        notes.append("images directory exists but contains no common image files.")
    return md_files, len(image_files), notes


def convert_one(url: str, output_dir: Path, auto_install: bool, timeout: int) -> ConversionResult:
    created_at = now_iso()
    if not SUPPORTED_RE.match(url):
        return ConversionResult(
            source_url=url,
            status="failed",
            backend=BACKEND,
            created_at=created_at,
            output_path=None,
            markdown_files=[],
            image_count=0,
            failure_class="unsupported_url",
            notes=["Only public https://mp.weixin.qq.com/s/... URLs are supported."],
            log_file=None,
            command_returncode=None,
        )

    ok, install_notes = ensure_backend(auto_install=auto_install)
    if not ok:
        return ConversionResult(
            source_url=url,
            status="failed",
            backend=BACKEND,
            created_at=created_at,
            output_path=None,
            markdown_files=[],
            image_count=0,
            failure_class="dependency_missing",
            notes=install_notes,
            log_file=None,
            command_returncode=None,
        )

    run_id = f"run_{int(time.time())}_{safe_name(url.rsplit('/', 1)[-1], 'article')}"
    run_dir = output_dir / "_runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    log_path = run_dir / "conversion.log"

    cmd = [BACKEND, url]
    stdout = ""
    returncode: Optional[int] = None
    try:
        proc = subprocess.run(
            cmd,
            cwd=run_dir,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=timeout,
        )
        stdout = proc.stdout or ""
        returncode = proc.returncode
    except subprocess.TimeoutExpired as exc:
        stdout = (exc.stdout or "") + "\nTIMEOUT: command exceeded timeout."
        returncode = None
    except Exception as exc:  # noqa: BLE001 - agent wrapper should capture all execution failures.
        stdout = f"EXCEPTION: {type(exc).__name__}: {exc}"
        returncode = None

    if install_notes:
        stdout = "\n".join(install_notes) + "\n" + stdout
    log_path.write_text(stdout, encoding="utf-8")

    raw_output = run_dir / "output"
    converted_root = output_dir / "converted"
    converted_root.mkdir(parents=True, exist_ok=True)

    article_dirs = [p for p in raw_output.iterdir() if p.is_dir()] if raw_output.exists() else []
    if not article_dirs:
        return ConversionResult(
            source_url=url,
            status="failed",
            backend=BACKEND,
            created_at=created_at,
            output_path=None,
            markdown_files=[],
            image_count=0,
            failure_class=("no_output_detected" if returncode == 0 else classify_failure(stdout)),
            notes=["No output/<article-title> directory was detected after running backend."],
            log_file=str(log_path),
            command_returncode=returncode,
        )

    # If backend returns multiple folders, keep all but report the first as primary.
    primary_paths: List[Path] = []
    all_notes: List[str] = []
    all_md_files: List[str] = []
    image_count = 0
    for idx, src_dir in enumerate(sorted(article_dirs, key=lambda p: p.stat().st_mtime)):
        copied = copy_tree_unique(src_dir, converted_root, fallback_slug=f"article_{idx+1}")
        md_files, img_count, notes = inspect_article_dir(copied)
        primary_paths.append(copied)
        all_md_files.extend([str(Path(copied.name) / rel) for rel in md_files])
        image_count += img_count
        all_notes.extend(notes)

    primary = primary_paths[0]
    status = "success"
    failure_class = None
    if not all_md_files:
        status = "failed"
        failure_class = "no_markdown_detected"
    elif all_notes:
        status = "partial"
        failure_class = "quality_check_warning"

    result = ConversionResult(
        source_url=url,
        status=status,
        backend=BACKEND,
        created_at=created_at,
        output_path=str(primary),
        markdown_files=all_md_files,
        image_count=image_count,
        failure_class=failure_class,
        notes=all_notes,
        log_file=str(log_path),
        command_returncode=returncode,
    )

    # Copy log and write metadata into each converted article directory.
    for p in primary_paths:
        try:
            shutil.copy2(log_path, p / "conversion.log")
        except Exception:
            pass
        (p / "metadata.json").write_text(json.dumps(asdict(result), ensure_ascii=False, indent=2), encoding="utf-8")

    return result


def write_report(results: List[ConversionResult], output_dir: Path) -> None:
    lines = ["# WeChat Article Conversion Report", "", f"Generated: {now_iso()}", ""]
    success = sum(1 for r in results if r.status == "success")
    partial = sum(1 for r in results if r.status == "partial")
    failed = sum(1 for r in results if r.status == "failed")
    lines += [f"Summary: {success} success, {partial} partial, {failed} failed.", ""]
    for i, r in enumerate(results, 1):
        lines.append(f"## {i}. {r.status.upper()}")
        lines.append("")
        lines.append(f"- Source URL: {r.source_url}")
        lines.append(f"- Output path: {r.output_path or '-'}")
        lines.append(f"- Markdown files: {', '.join(r.markdown_files) if r.markdown_files else '-'}")
        lines.append(f"- Image count: {r.image_count}")
        lines.append(f"- Failure class: {r.failure_class or '-'}")
        lines.append(f"- Log file: {r.log_file or '-'}")
        if r.notes:
            lines.append("- Notes:")
            for note in r.notes:
                lines.append(f"  - {note}")
        lines.append("")
    (output_dir / "conversion_report.md").write_text("\n".join(lines), encoding="utf-8")
    (output_dir / "conversion_results.json").write_text(
        json.dumps([asdict(r) for r in results], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Convert public WeChat articles to Markdown + local images.")
    parser.add_argument("--url", help="Single public WeChat article URL.")
    parser.add_argument("--url-file", help="Text file containing one URL per line.")
    parser.add_argument("--output-dir", default="./wechat_archive", help="Output directory.")
    parser.add_argument("--no-auto-install", action="store_true", help="Do not install backend automatically.")
    parser.add_argument("--timeout", type=int, default=360, help="Timeout seconds per URL.")
    args = parser.parse_args(argv)

    urls = read_urls(args)
    if not urls:
        print("No URLs supplied. Use --url or --url-file.", file=sys.stderr)
        return 2

    output_dir = Path(args.output_dir).expanduser().resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    results = [
        convert_one(url, output_dir=output_dir, auto_install=not args.no_auto_install, timeout=args.timeout)
        for url in urls
    ]
    write_report(results, output_dir)

    print(f"Report: {output_dir / 'conversion_report.md'}")
    print(f"Results JSON: {output_dir / 'conversion_results.json'}")
    if any(r.status == "failed" for r in results):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
