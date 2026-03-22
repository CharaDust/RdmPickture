"""用户配置与应用路径（后续对接 QSettings / 配置文件）。"""

from pathlib import Path


def user_data_dir() -> Path:
    """应用数据根目录（数据库、缓存、插件等）。"""
    base = Path.home() / ".rdmpickture"
    base.mkdir(parents=True, exist_ok=True)
    return base
