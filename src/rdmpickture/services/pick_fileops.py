"""完成分类时的物理文件操作。"""

from __future__ import annotations

import shutil
from pathlib import Path

from rdmpickture.models.pick import (
    PLACEMENT_LATER,
    PLACEMENT_RECYCLE,
    PLACEMENT_KEEP,
    CustomPickGroup,
    PickPhoto,
    PickTask,
    parse_custom_placement,
)


def _resolve_target_path(pool_root: Path, target: str) -> Path:
    p = Path(target)
    if p.is_absolute():
        return p
    return (pool_root / p).resolve()


def _ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def apply_completed_task(task: PickTask) -> list[str]:
    """按归类意图执行移动/回收站。返回错误信息列表（空表示全部成功）。"""
    errors: list[str] = []
    pool_root = Path(task.pool_root).resolve()
    groups_by_id: dict[str, CustomPickGroup] = {g.id: g for g in task.custom_groups}
    default_g = groups_by_id.get(task.default_group_id) if task.default_group_id else None

    def move_to_dir(src: Path, dest_dir: Path) -> None:
        _ensure_dir(dest_dir)
        dest_file = dest_dir / src.name
        if dest_file.resolve() == src.resolve():
            return
        if dest_file.exists():
            stem, suf = dest_file.stem, dest_file.suffix
            n = 1
            while dest_file.exists():
                dest_file = dest_dir / f"{stem}_{n}{suf}"
                n += 1
        shutil.move(str(src), str(dest_file))

    photos: list[PickPhoto] = list(task.photos)

    for ph in photos:
        pl = ph.placement
        if pl is None:
            continue
        src = Path(ph.path)
        try:
            if not src.is_file():
                errors.append(f"跳过（文件不存在）: {ph.path}")
                continue
        except OSError as e:
            errors.append(f"{ph.path}: {e}")
            continue

        try:
            if pl == PLACEMENT_KEEP:
                continue
            if pl == PLACEMENT_RECYCLE:
                try:
                    import send2trash  # type: ignore[import-untyped]

                    send2trash.send2trash(str(src))
                except Exception as e:  # noqa: BLE001 — 聚合为可展示错误
                    errors.append(f"移入回收站失败 {src.name}: {e}")
                continue
            if pl == PLACEMENT_LATER:
                if default_g is None:
                    continue
                dest_dir = _resolve_target_path(pool_root, default_g.target_path)
                move_to_dir(src, dest_dir)
                continue
            cid = parse_custom_placement(pl)
            if cid:
                g = groups_by_id.get(cid)
                if g is None:
                    errors.append(f"未知分类组，跳过: {src.name}")
                    continue
                dest_dir = _resolve_target_path(pool_root, g.target_path)
                move_to_dir(src, dest_dir)
                continue
            errors.append(f"未知归类类型，跳过: {src.name} ({pl})")
        except OSError as e:
            errors.append(f"{src.name}: {e}")

    return errors
