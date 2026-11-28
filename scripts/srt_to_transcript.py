#!/usr/bin/env python3
"""清洗 SRT/VTT 字幕；默认拒绝覆盖已有文件，且不写空转录。"""
import argparse
import os
import re
import sys
import tempfile
from pathlib import Path
from insight_core.paths import find_symlink_component
from insight_core.checks import ensure_utf8_console

ensure_utf8_console()

def clean_srt(content: str) -> str:
    lines = content.replace('\r\n', '\n').replace('\r', '\n').split('\n')
    texts = []
    timestamp = re.compile(r'^\s*(?:\d{2}:)?\d{2}:\d{2}[.,]\d{3}\s+-->\s+(?:\d{2}:)?\d{2}:\d{2}[.,]\d{3}')
    for raw in lines:
        line = raw.strip()
        if not line or line.isdigit() or timestamp.match(line) or line.startswith(('WEBVTT', 'NOTE ', 'STYLE', 'REGION')):
            continue
        line = re.sub(r'<[^>]+>', '', line)
        line = re.sub(r'&(?:amp|lt|gt|quot|apos);', ' ', line)
        line = re.sub(r'align:.*$|position:.*$', '', line).strip()
        if line and (not texts or line != texts[-1]): texts.append(line)
    paragraphs, current = [], []
    for line in texts:
        current.append(line)
        if len(' '.join(current)) > 200 or re.search(r'[。！？.!?]$', line):
            paragraphs.append(' '.join(current)); current = []
    if current: paragraphs.append(' '.join(current))
    return '\n\n'.join(paragraphs)


def clean_vtt(content: str) -> str:
    return clean_srt(content)


def convert(input_path, output_path=None, force=False):
    inp = Path(input_path)
    if not inp.is_file(): raise FileNotFoundError(f'输入文件不存在: {inp}')
    out = Path(output_path) if output_path else inp.with_name(inp.stem + '_transcript.txt')
    if inp.resolve() == out.resolve(): raise ValueError('输入与输出路径相同，拒绝覆盖字幕原件')
    linked = find_symlink_component(out)
    if linked: raise ValueError(f'输出路径包含符号链接组件，拒绝写入: {linked}')
    if out.exists() and not force: raise FileExistsError(f'输出已存在，未覆盖: {out}（如确需覆盖，显式使用 --force）')
    text = inp.read_text(encoding='utf-8-sig')
    result = clean_vtt(text) if inp.suffix.lower() == '.vtt' or text.startswith('WEBVTT') else clean_srt(text)
    if not result.strip(): raise ValueError('未提取到字幕文本；未创建输出文件')
    out.parent.mkdir(parents=True, exist_ok=True)
    linked = find_symlink_component(out)
    if linked: raise ValueError(f'输出路径包含符号链接组件，拒绝写入: {linked}')
    tmp = None
    try:
        with tempfile.NamedTemporaryFile('w', encoding='utf-8', newline='\n', dir=out.parent, prefix='.transcript-', suffix='.tmp', delete=False) as f:
            tmp = Path(f.name); f.write(result); f.flush(); os.fsync(f.fileno())
        if force:
            os.replace(tmp, out); tmp = None
        else:
            # Hard-link creation is atomic and fails if another process created the target.
            os.link(tmp, out); tmp.unlink(); tmp = None
    finally:
        if tmp and tmp.exists(): tmp.unlink()
    return result


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('input', help='输入 .srt 或 .vtt')
    ap.add_argument('output', nargs='?', help='输出文件；默认 <输入名>_transcript.txt')
    ap.add_argument('--force', action='store_true', help='显式允许原子替换已有输出')
    a = ap.parse_args(argv)
    try:
        result = convert(a.input, a.output, a.force)
    except (OSError, UnicodeError, ValueError) as e:
        print(f'✗ {e}', file=sys.stderr); return 1
    out = Path(a.output) if a.output else Path(a.input).with_name(Path(a.input).stem + '_transcript.txt')
    print(f'✓ 转换完成: {out}\n  字符数: {len(result)}  段落数: {len([x for x in result.split(chr(10) + chr(10)) if x.strip()])}')
    return 0

if __name__ == '__main__': raise SystemExit(main())
