"""Path checks shared by local-output utilities; paths are not resolved through links."""
import os
import sys
import tempfile
from pathlib import Path


def symlink_component(path):
    """Return the first symlink/junction in a lexical path, if any."""
    candidate = Path(path).expanduser().absolute()
    current = Path(candidate.anchor)
    for part in candidate.parts[1:]:
        current = current / part
        # macOS exposes system temp/var paths through these conventional aliases.
        if sys.platform == "darwin" and str(current) in {"/tmp", "/var"}:
            continue
        is_junction = getattr(current, "is_junction", lambda: False)()
        if current.is_symlink() or is_junction:
            return current
    return None


def write_text_new(path, text):
    """Atomically create a UTF-8 text file without following links or overwriting."""
    target = Path(path).expanduser().absolute()
    linked = symlink_component(target)
    if linked:
        raise ValueError(f"output path contains a symlink component: {linked}")
    target.parent.mkdir(parents=True, exist_ok=True)
    linked = symlink_component(target)
    if linked:
        raise ValueError(f"output path contains a symlink component: {linked}")

    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", newline="\n", dir=target.parent,
            prefix=".report-", suffix=".tmp", delete=False
        ) as stream:
            temp_path = Path(stream.name)
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
        linked = symlink_component(target)
        if linked:
            raise ValueError(f"output path contains a symlink component: {linked}")
        # Atomic hard-link creation fails if another file already occupies target.
        os.link(temp_path, target)
        temp_path.unlink()
        temp_path = None
    finally:
        if temp_path and temp_path.exists():
            temp_path.unlink()
    return target
