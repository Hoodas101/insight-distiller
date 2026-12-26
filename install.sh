#!/usr/bin/env bash
# 知微 Insight Distiller 多宿主一键安装与漂移检测脚本
# 排除列表单一权威来源：scripts/check_install_drift.py --print-excludes
# 优先使用 rsync；若环境未安装 rsync，自动回退到纯 Python 标准库镜像同步。
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PY="${PY:-python3}"
TARGET="cc-switch"
DRY_RUN=0
DRIFT_ONLY=0

usage() {
  cat <<'EOF'
用法: bash install.sh [选项]

选项:
  --target <name>   安装目标: cc-switch (默认) | claude | workbuddy | gemini | codex | all
  --dry-run         仅预览将同步的文件，不写入磁盘
  --drift           仅运行安装漂移检测，不执行安装
  -h, --help        显示帮助
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --target) TARGET="${2:-}"; shift 2 ;;
    --dry-run) DRY_RUN=1; shift ;;
    --drift) DRIFT_ONLY=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "✗ 未知参数: $1" >&2; usage >&2; exit 2 ;;
  esac
done

resolve_dirs() {
  case "$1" in
    cc-switch) echo "$HOME/.cc-switch/skills/insight-distiller" ;;
    claude)    echo "$HOME/.claude/skills/insight-distiller" ;;
    workbuddy) echo "$HOME/.workbuddy/skills/insight-distiller" ;;
    gemini)    echo "$HOME/.gemini/skills/insight-distiller" ;;
    codex)     echo "$HOME/.codex/skills/insight-distiller" ;;
    all)
      echo "$HOME/.cc-switch/skills/insight-distiller"
      echo "$HOME/.claude/skills/insight-distiller"
      echo "$HOME/.workbuddy/skills/insight-distiller"
      echo "$HOME/.gemini/skills/insight-distiller"
      echo "$HOME/.codex/skills/insight-distiller"
      ;;
    *) echo "✗ 不支持的目标: $1" >&2; exit 2 ;;
  esac
}

sync_with_python() {
  local src="$1" dst="$2" excl="$3" dry="$4"
  "$PY" - "$src" "$dst" "$excl" "$dry" <<'PYEOF'
import fnmatch, os, shutil, sys
from pathlib import Path

src, dst, excl_path, dry = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4] == "1"
patterns = [l.strip() for l in excl_path.read_text(encoding="utf-8").splitlines() if l.strip()]

def excluded(rel_posix: str, name: str, is_dir: bool) -> bool:
    for p in patterns:
        p_clean = p.rstrip("/")
        if p.endswith("/") and not is_dir:
            if any(part == p_clean or fnmatch.fnmatch(part, p_clean) for part in rel_posix.split("/")[:-1]):
                return True
            continue
        if fnmatch.fnmatch(name, p_clean) or fnmatch.fnmatch(rel_posix, p_clean):
            return True
        if any(fnmatch.fnmatch(part, p_clean) for part in rel_posix.split("/")):
            return True
    return False

wanted = {}
for root, dirs, files in os.walk(src):
    root_p = Path(root)
    rel_root = root_p.relative_to(src)
    dirs[:] = [d for d in dirs if not excluded((rel_root / d).as_posix(), d, True)]
    for f in files:
        rel = (rel_root / f).as_posix()
        if not excluded(rel, f, False):
            wanted[rel] = root_p / f

if dry:
    print(f"  将同步 {len(wanted)} 个文件到 {dst}")
    sys.exit(0)

dst.mkdir(parents=True, exist_ok=True)
for rel, sp in wanted.items():
    dp = dst / rel
    dp.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(sp, dp)

# 清理目标目录中多余的旧文件
for root, dirs, files in os.walk(dst, topdown=False):
    root_p = Path(root)
    for f in files:
        rel = (root_p / f).relative_to(dst).as_posix()
        if rel not in wanted and not excluded(rel, f, False):
            (root_p / f).unlink()
    for d in dirs:
        dp = root_p / d
        if not any(dp.iterdir()):
            dp.rmdir()
PYEOF
}

EXCLUDES_FILE="$(mktemp)"
trap 'rm -f "$EXCLUDES_FILE"' EXIT
"$PY" "$ROOT/scripts/check_install_drift.py" --print-excludes > "$EXCLUDES_FILE"

rc=0
while IFS= read -r dir; do
  [[ -z "$dir" ]] && continue
  if [[ "$DRIFT_ONLY" -eq 1 ]]; then
    echo ">>> 检查漂移: $dir"
    if ! "$PY" "$ROOT/scripts/check_install_drift.py" --target "$dir"; then
      rc=1
    fi
    continue
  fi
  if command -v rsync >/dev/null 2>&1; then
    if [[ "$DRY_RUN" -eq 1 ]]; then
      echo ">>> [dry-run] 同步到: $dir"
      rsync -ain --delete --exclude-from="$EXCLUDES_FILE" "$ROOT/" "$dir/"
    else
      mkdir -p "$dir"
      rsync -a --delete --exclude-from="$EXCLUDES_FILE" "$ROOT/" "$dir/"
      echo "✓ 已安装到 $dir"
    fi
  else
    if [[ "$DRY_RUN" -eq 1 ]]; then
      echo ">>> [dry-run/python] 同步到: $dir"
      sync_with_python "$ROOT" "$dir" "$EXCLUDES_FILE" 1
    else
      sync_with_python "$ROOT" "$dir" "$EXCLUDES_FILE" 0
      echo "✓ 已安装到 $dir"
    fi
  fi
done < <(resolve_dirs "$TARGET")

exit "$rc"
