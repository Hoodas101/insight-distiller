"""测试公共引导：把 scripts/ 放进导入路径，并提供 CLI 调用与夹具路径。"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
FIXTURES = Path(__file__).resolve().parent / "fixtures"

if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))


def run_cli(script, *args):
    """在仓库根目录运行一个 CLI，返回 CompletedProcess（文本模式）。

    显式指定 UTF-8：Windows 的默认代码页解不了子进程输出的中文与 ✓/✗，
    会让契约测试在无关的地方失败。
    """
    return subprocess.run(
        [sys.executable, str(SCRIPTS / script), *map(str, args)],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        cwd=ROOT, check=False,
    )
