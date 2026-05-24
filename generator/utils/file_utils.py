import os
import shutil
import zipfile
from pathlib import Path


def ensure_dir(path: str | Path) -> Path:
    """Ensure a directory exists and return the Path."""
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    return p


def write_file(path: str | Path, content: str) -> Path:
    """Write content to a file, ensuring parent directory exists."""
    path = Path(path)
    ensure_dir(path.parent)
    path.write_text(content, encoding="utf-8")
    return path


def copy_file(src: str | Path, dst: str | Path) -> Path:
    """Copy a file from source to destination."""
    src, dst = Path(src), Path(dst)
    ensure_dir(dst.parent)
    shutil.copy2(src, dst)
    return dst


def create_zip(source_dir: str | Path, output_path: str | Path) -> Path:
    """Create a ZIP archive of a directory."""
    source_dir = Path(source_dir)
    output_path = Path(output_path)
    ensure_dir(output_path.parent)

    with zipfile.ZipFile(output_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for file_path in source_dir.rglob("*"):
            if file_path.is_file():
                arcname = file_path.relative_to(source_dir)
                zf.write(file_path, arcname)

    return output_path


def remove_dir(path: str | Path):
    """Remove a directory and all its contents."""
    path = Path(path)
    if path.exists():
        shutil.rmtree(path)
