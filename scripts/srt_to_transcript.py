#!/usr/bin/env python3
"""清洗 SRT/VTT 字幕；默认拒绝覆盖已有文件，且不写空转录。

支持可选增强：
- --keep-timestamps：每段段首保留 [HH:MM:SS] 起止时间戳，便于附录 A 精确溯源；
- --clean-fillers：剔除高频口水填充词并报告压缩率；
- --chunk-size N：按字数插入分段标记（=== 分段 01/NN ===），方便长访谈分块蒸馏。
"""
import argparse
import os
import re
import sys
import tempfile
from pathlib import Path

from insight_core.checks import ensure_utf8_console
from insight_core.paths import find_symlink_component

ensure_utf8_console()

TIMESTAMP_LINE = re.compile(
    r"^\s*((?:\d{1,2}:)?\d{2}:\d{2})[.,]\d{3}\s+-->\s+(?:\d{1,2}:)?\d{2}:\d{2}[.,]\d{3}"
)
FILLER_RE = re.compile(
    r"(?:^|(?<=[，,。！？\s]))(?:(?:嗯+|啊+|呃+|那个+|对吧)(?=[，,。！？\s]|$)|(?:然后呢|就是那个)[，,\s]*|就是说(?![服明话法道起白实不了得完到出来清透破辞])[，,\s]*)"
)


def _norm_ts(ts: str) -> str:
    return ts if ts.count(":") == 2 else f"00:{ts}"


def clean_srt(
    content: str,
    *,
    keep_timestamps: bool = False,
    clean_fillers: bool = False,
    chunk_size: int = 0,
) -> str:
    lines = content.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    items: list[tuple[str | None, str]] = []
    current_ts: str | None = None
    for raw in lines:
        line = raw.strip()
        if not line or line.isdigit() or line.startswith(("WEBVTT", "NOTE ", "STYLE", "REGION")):
            continue
        ts_m = TIMESTAMP_LINE.match(line)
        if ts_m:
            current_ts = _norm_ts(ts_m.group(1))
            continue
        line = re.sub(r"<[^>]+>", "", line)
        line = re.sub(r"&(?:amp|lt|gt|quot|apos);", " ", line)
        line = re.sub(r"align:.*$|position:.*$", "", line).strip()
        if clean_fillers:
            line = FILLER_RE.sub("", line)
            line = re.sub(r"[，,]{2,}", "，", line).strip("，, ")
        if line and (not items or line != items[-1][1]):
            items.append((current_ts, line))

    paragraphs: list[str] = []
    buf: list[str] = []
    para_ts: str | None = None
    for ts, line in items:
        if not buf:
            para_ts = ts
        buf.append(line)
        if len(" ".join(buf)) > 200 or re.search(r"[。！？.!?]$", line):
            body = " ".join(buf)
            paragraphs.append(f"[{para_ts}] {body}" if keep_timestamps and para_ts else body)
            buf = []
            para_ts = None
    if buf:
        body = " ".join(buf)
        paragraphs.append(f"[{para_ts}] {body}" if keep_timestamps and para_ts else body)

    if not chunk_size or chunk_size <= 0 or not paragraphs:
        return "\n\n".join(paragraphs)

    chunks: list[list[str]] = []
    cur_chunk: list[str] = []
    cur_len = 0
    for para in paragraphs:
        if cur_chunk and cur_len + len(para) > chunk_size:
            chunks.append(cur_chunk)
            cur_chunk = []
            cur_len = 0
        cur_chunk.append(para)
        cur_len += len(para)
    if cur_chunk:
        chunks.append(cur_chunk)

    total = len(chunks)
    if total == 1:
        return "\n\n".join(chunks[0])
    rendered = []
    for idx, ch in enumerate(chunks, 1):
        rendered.append(f"=== 分段 {idx:02d}/{total:02d} ===\n\n" + "\n\n".join(ch))
    return "\n\n".join(rendered)


def clean_vtt(
    content: str,
    *,
    keep_timestamps: bool = False,
    clean_fillers: bool = False,
    chunk_size: int = 0,
) -> str:
    return clean_srt(
        content,
        keep_timestamps=keep_timestamps,
        clean_fillers=clean_fillers,
        chunk_size=chunk_size,
    )


def convert(
    input_path,
    output_path=None,
    force=False,
    *,
    keep_timestamps: bool = False,
    clean_fillers: bool = False,
    chunk_size: int = 0,
):
    inp = Path(input_path)
    if not inp.is_file():
        raise FileNotFoundError(f"输入文件不存在: {inp}")
    out = Path(output_path) if output_path else inp.with_name(inp.stem + "_transcript.txt")
    if inp.resolve() == out.resolve():
        raise ValueError("输入与输出路径相同，拒绝覆盖字幕原件")
    linked = find_symlink_component(out)
    if linked:
        raise ValueError(f"输出路径包含符号链接组件，拒绝写入: {linked}")
    if out.exists() and not force:
        raise FileExistsError(f"输出已存在，未覆盖: {out}（如确需覆盖，显式使用 --force）")
    text = inp.read_text(encoding="utf-8-sig")
    fn = clean_vtt if inp.suffix.lower() == ".vtt" or text.startswith("WEBVTT") else clean_srt
    result = fn(
        text,
        keep_timestamps=keep_timestamps,
        clean_fillers=clean_fillers,
        chunk_size=chunk_size,
    )
    if not result.strip():
        raise ValueError("未提取到字幕文本；未创建输出文件")
    out.parent.mkdir(parents=True, exist_ok=True)
    linked = find_symlink_component(out)
    if linked:
        raise ValueError(f"输出路径包含符号链接组件，拒绝写入: {linked}")
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", newline="\n", dir=out.parent,
            prefix=".transcript-", suffix=".tmp", delete=False,
        ) as f:
            tmp = Path(f.name)
            f.write(result)
            f.flush()
            os.fsync(f.fileno())
        if force:
            os.replace(tmp, out)
            tmp = None
        else:
            os.link(tmp, out)
            tmp.unlink()
            tmp = None
    finally:
        if tmp and tmp.exists():
            tmp.unlink()
    return result


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input", help="输入 .srt 或 .vtt")
    ap.add_argument("output", nargs="?", help="输出文件；默认 <输入名>_transcript.txt")
    ap.add_argument("--keep-timestamps", action="store_true", help="每段段首保留 [HH:MM:SS] 时间戳锚点")
    ap.add_argument("--clean-fillers", action="store_true", help="剔除高频口水填充词")
    ap.add_argument("--chunk-size", type=int, default=0, help="按字数插入分段标记（0 表示不切片）")
    ap.add_argument("--force", action="store_true", help="显式允许原子替换已有输出")
    a = ap.parse_args(argv)
    if a.chunk_size < 0:
        print("✗ --chunk-size 不能为负数", file=sys.stderr)
        return 2
    try:
        raw_len = Path(a.input).stat().st_size if Path(a.input).is_file() else 0
        result = convert(
            a.input, a.output, a.force,
            keep_timestamps=a.keep_timestamps,
            clean_fillers=a.clean_fillers,
            chunk_size=a.chunk_size,
        )
    except (OSError, UnicodeError, ValueError) as e:
        print(f"✗ {e}", file=sys.stderr)
        return 1
    out = Path(a.output) if a.output else Path(a.input).with_name(Path(a.input).stem + "_transcript.txt")
    para_cnt = len([x for x in result.split("\n\n") if x.strip() and not x.startswith("=== 分段 ")])
    extra = ""
    if raw_len > 0:
        saved = max(0.0, round((1 - len(result.encode("utf-8")) / raw_len) * 100, 1))
        extra = f"  体积压缩: {saved}%"
    print(f"✓ 转换完成: {out}\n  字符数: {len(result)}  段落数: {para_cnt}{extra}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
