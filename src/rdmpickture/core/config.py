"""用户配置与应用路径（后续对接 QSettings / 配置文件）。"""

from __future__ import annotations

import sys
from pathlib import Path


def app_bundle_dir() -> Path:
    """可执行文件所在目录。

    - 打包（PyInstaller 等 ``frozen``）：与 ``.exe`` 同目录，便于整夹迁移。
    - 开发运行：使用项目根目录（``src`` 的上一级），数据落在仓库下，便于调试。
    """
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    # src/rdmpickture/core/config.py -> parents[3] == 项目根
    return Path(__file__).resolve().parents[3]


def user_data_dir() -> Path:
    """持久化数据根目录（SQLite、缓存、插件数据等），位于 *应用目录* 下 ``data/``。

    与可执行文件同目录层级，不写入系统用户目录（如 Windows AppData），便于拷贝整个程序文件夹迁移。
    """
    base = app_bundle_dir() / "data"
    base.mkdir(parents=True, exist_ok=True)
    return base
