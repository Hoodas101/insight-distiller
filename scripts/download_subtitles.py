#!/usr/bin/env python3
"""Download subtitles through an already-installed yt-dlp; never installs or overwrites."""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from insight_core.paths import find_symlink_component
from insight_core.urls import is_public_http_url
from insight_core.checks import ensure_utf8_console

ensure_utf8_console()


def validate_url(value):
    if not is_public_http_url(value):
        return False
    from urllib.parse import urlsplit
    host = (urlsplit(value).hostname or "").lower().rstrip(".")
    return (host == "youtube.com" or host.endswith(".youtube.com")
            or host == "youtu.be" or host == "youtube-nocookie.com"
            or host.endswith(".youtube-nocookie.com"))


def run_attempt(exe, url, work, languages, automatic=False):
    flag = "--write-auto-subs" if automatic else "--write-subs"
    cmd = [exe, "--no-warnings", "--no-playlist", "--skip-download", flag,
           "--sub-langs", languages, "--sub-format", "srt/best",
           "-o", str(work / "%(title)s.%(ext)s"), url]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=300, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return [], f"{type(exc).__name__}: {exc}"
    files = sorted([*work.glob("*.srt"), *work.glob("*.vtt")])
    if proc.returncode == 0 and files:
        return files, ""
    # Do not print URL or raw stderr; either may contain tokens or private query data.
    return [], f"yt-dlp exit={proc.returncode}; output files={len(files)}"


def download(url, output_dir="."):
    if not validate_url(url):
        return 2, "仅接受公开 YouTube http(s) URL；拒绝本地、私有或非 HTTP 地址。"
    out = Path(output_dir).expanduser()
    linked = find_symlink_component(out)
    if linked:
        return 2, f"输出路径包含符号链接组件，拒绝写入：{linked}"
    out.mkdir(parents=True, exist_ok=True)
    linked = find_symlink_component(out)
    if linked:
        return 2, f"输出路径包含符号链接组件，拒绝写入：{linked}"
    exe = shutil.which("yt-dlp")
    if not exe:
        return 2, "未找到 yt-dlp。脚本不会自动安装；请用户自行确认来源并安装，或使用本地转写/现有字幕。"

    errors = []
    # Each language attempt has a fresh directory: failed partial output can never
    # be mistaken for a successful result from a later attempt.
    with tempfile.TemporaryDirectory(prefix=".distiller-subs-", dir=out) as temp:
        base = Path(temp)
        attempts = (("zh-Hans,zh-Hant,zh,zh-CN,zh-TW", False),
                    ("en,en-US,en-GB", False),
                    ("zh-Hans,zh,en", True))
        for index, (languages, automatic) in enumerate(attempts, 1):
            work = base / f"attempt-{index}"
            work.mkdir()
            files, err = run_attempt(exe, url, work, languages, automatic)
            if err:
                errors.append(err)
            if not files:
                continue
            linked = find_symlink_component(out)
            if linked:
                return 2, f"输出路径包含符号链接组件，拒绝写入：{linked}"
            conflicts = [out / file.name for file in files if (out / file.name).exists()]
            if conflicts:
                return 3, "目标文件已存在，拒绝覆盖：" + ", ".join(path.name for path in conflicts)
            created = []
            try:
                for file in files:
                    dest = out / file.name
                    # Exclusive hard-link creation prevents a race from overwriting a new target.
                    os.link(file, dest)
                    created.append(dest)
                    file.unlink()
            except FileExistsError:
                for dest in created:
                    try:
                        dest.unlink()
                    except OSError:
                        pass
                return 3, "目标文件已存在，拒绝覆盖：" + dest.name
            except OSError as exc:
                for dest in created:
                    try:
                        dest.unlink()
                    except OSError:
                        pass
                return 1, f"字幕保存失败，已清理本次部分输出：{type(exc).__name__}"
            return 0, "本次运行生成字幕：" + ", ".join(file.name for file in files)

    recent = (" 最近错误：" + errors[-1]) if errors else ""
    return 1, "未生成新的字幕文件。旧文件不会被当作成功结果。可查看本地 yt-dlp 环境，或提供字幕/使用本地转写。" + recent


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("url", help="公开 YouTube http(s) 视频 URL")
    ap.add_argument("output_dir", nargs="?", default=".", help="输出目录（默认当前目录）")
    args = ap.parse_args(argv)
    code, message = download(args.url, args.output_dir)
    print(("✓ " if code == 0 else "✗ ") + message,
          file=sys.stdout if code == 0 else sys.stderr)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
