"""从本地路径收集图片池文件。"""

from __future__ import annotations

import os
from pathlib import Path

_IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".tif", ".tiff", ".heic", ".heif"}


def collect_image_paths(root: Path, *, include_subfolders: bool) -> list[str]:
    """返回规范化绝对路径字符串，按路径排序（稳定）。"""
    root = root.resolve()
    if not root.is_dir():
        return []

    paths: list[Path] = []
    if include_subfolders:
        for dirpath, _dirnames, filenames in os.walk(root):
            base = Path(dirpath)
            for name in filenames:
                p = base / name
                if p.suffix.lower() in _IMAGE_SUFFIXES and p.is_file():
                    paths.append(p)
    else:
        for p in root.iterdir():
            if p.is_file() and p.suffix.lower() in _IMAGE_SUFFIXES:
                paths.append(p)

    return sorted({str(x.resolve()) for x in paths})
