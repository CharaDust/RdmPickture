"""拣选状态转移（逻辑层，与磁盘物理操作分离）。"""

from __future__ import annotations

import random
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

from rdmpickture.models.pick import (
    PLACEMENT_LATER,
    PLACEMENT_RECYCLE,
    PLACEMENT_KEEP,
    CustomPickGroup,
    ExtractOrder,
    PickMode,
    PickPhoto,
    PickTask,
    custom_placement,
)
from rdmpickture.services.pick_workspace_layout import ensure_positions_for_workspace, prune_workspace_layout


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _photo_index(task: PickTask) -> dict[str, PickPhoto]:
    return {p.path: p for p in task.photos}


def pool_remaining_count(task: PickTask) -> int:
    """抽取模式：仍带「未展示」的数量；大分类模式：尚未归类（placement 为空）的数量。"""
    if task.mode == "extract":
        return sum(1 for p in task.photos if p.not_shown)
    return sum(1 for p in task.photos if p.placement is None)


def candidates_for_sample(task: PickTask) -> list[str]:
    """可进入下一批抽取的路径（未展示且不在当前工作区）。"""
    if task.mode != "extract":
        return []
    ws = set(task.workspace)
    return [p.path for p in task.photos if p.not_shown and p.path not in ws]


def _sort_candidates(paths: list[str], order: ExtractOrder) -> list[str]:
    if order == "random":
        shuffled = list(paths)
        random.shuffle(shuffled)
        return shuffled
    if order in ("name_asc", "name_desc"):
        sorted_p = sorted(paths, key=lambda x: x.lower())
        return sorted_p if order == "name_asc" else list(reversed(sorted_p))
    if order in ("size_asc", "size_desc"):
        def key(p: str) -> tuple[int, str]:
            try:
                return (Path(p).stat().st_size, p.lower())
            except OSError:
                return (0, p.lower())

        sorted_p = sorted(paths, key=key)
        return sorted_p if order == "size_asc" else list(reversed(sorted_p))
    return paths


def sample_into_workspace(task: PickTask) -> None:
    """从池中抽取最多 batch_size 张进入工作区（抽取模式）。"""
    if task.mode != "extract":
        return
    cand = candidates_for_sample(task)
    if not cand:
        return
    ordered = _sort_candidates(cand, task.extract_order)
    take = ordered[: max(0, task.batch_size)]
    for p in take:
        if p not in task.workspace:
            task.workspace.append(p)
    prune_workspace_layout(task)
    task.updated_at = _utc_now_iso()


def init_photos_after_scan(
    task: PickTask,
    paths: Iterable[str],
) -> None:
    paths_list = sorted(set(paths))
    task.photos = []
    task.workspace = []
    if task.mode == "extract":
        for path in paths_list:
            task.photos.append(PickPhoto(path=path, not_shown=True, placement=None))
        sample_into_workspace(task)
    else:
        for path in paths_list:
            task.photos.append(PickPhoto(path=path, not_shown=False, placement=None))
        task.workspace = list(paths_list)
    prune_workspace_layout(task)
    task.updated_at = _utc_now_iso()


def assign_to_target(task: PickTask, path: str, placement: str) -> bool:
    """拖入底栏可见目标：记录归类意图并清除「未展示」。"""
    idx = _photo_index(task)
    ph = idx.get(path)
    if ph is None or ph.placement is not None:
        return False
    if path not in task.workspace:
        return False
    ph.placement = placement
    ph.placement_seq = task.next_placement_seq
    task.next_placement_seq += 1
    ph.not_shown = False
    task.workspace = [x for x in task.workspace if x != path]
    task.workspace_rel_positions.pop(path, None)
    task.updated_at = _utc_now_iso()
    if task.mode == "extract" and not task.workspace and candidates_for_sample(task):
        sample_into_workspace(task)
    return True


def next_batch(task: PickTask) -> None:
    """本批未拖入任何组的照片归入「稍后分类」并再抽取。"""
    if task.mode != "extract":
        return
    idx = _photo_index(task)
    for path in list(task.workspace):
        ph = idx.get(path)
        if ph is None or ph.placement is not None:
            continue
        ph.placement = PLACEMENT_LATER
        ph.placement_seq = task.next_placement_seq
        task.next_placement_seq += 1
        ph.not_shown = False
    task.workspace = []
    task.workspace_rel_positions.clear()
    task.updated_at = _utc_now_iso()
    sample_into_workspace(task)


def can_use_next_batch(task: PickTask) -> bool:
    if task.mode != "extract":
        return False
    idx = _photo_index(task)
    return any((p in idx and idx[p].placement is None) for p in task.workspace)


def should_offer_review(task: PickTask) -> bool:
    """抽取：无「未展示」；大分类：全部已有归类意图。"""
    if task.mode == "extract":
        return sum(1 for p in task.photos if p.not_shown) == 0
    return all(p.placement is not None for p in task.photos)


def enter_review(task: PickTask) -> None:
    task.phase = "review"
    task.workspace = []
    task.workspace_rel_positions.clear()
    task.updated_at = _utc_now_iso()


def continue_unfinished_classification(task: PickTask) -> None:
    """稍后分类重新入池并恢复未展示（抽取）或回到工作区（大分类）。"""
    for p in task.photos:
        if p.placement == PLACEMENT_LATER:
            p.placement = None
            p.placement_seq = None
            if task.mode == "extract":
                p.not_shown = True
    task.phase = "picking"
    task.workspace = []
    task.updated_at = _utc_now_iso()
    if task.mode == "extract":
        sample_into_workspace(task)
    else:
        task.workspace = [p.path for p in task.photos if p.placement is None]
        prune_workspace_layout(task)


def delete_custom_group(task: PickTask, group_id: str) -> None:
    task.custom_groups = [g for g in task.custom_groups if g.id != group_id]
    gid = custom_placement(group_id)
    for p in task.photos:
        if p.placement == gid:
            p.placement = PLACEMENT_LATER
            p.placement_seq = task.next_placement_seq
            task.next_placement_seq += 1
            p.not_shown = False
    if task.default_group_id == group_id:
        task.default_group_id = None
    task.updated_at = _utc_now_iso()


def paths_in_placement(task: PickTask, placement: str) -> list[str]:
    """某分类组内路径；按入栈序号升序（无序号时按路径名稳定排序）。"""
    rows = [(p.path, p.placement_seq) for p in task.photos if p.placement == placement]

    def sort_key(row: tuple[str, int | None]) -> tuple[int, str]:
        path, seq = row
        if seq is None:
            return (10**12, path)
        return (seq, path)

    rows.sort(key=sort_key)
    return [path for path, _ in rows]


def move_classified_to_placement(task: PickTask, path: str, new_placement: str) -> bool:
    """已归类照片改入另一底栏分类组（或同组则不变）。"""
    idx = _photo_index(task)
    ph = idx.get(path)
    if ph is None or ph.placement is None:
        return False
    if ph.placement == new_placement:
        return True
    ph.placement = new_placement
    ph.placement_seq = task.next_placement_seq
    task.next_placement_seq += 1
    ph.not_shown = False
    task.updated_at = _utc_now_iso()
    return True


def return_to_workspace(task: PickTask, path: str) -> bool:
    """从分类组移回工作区：恢复未归类；抽取模式下重新带「未展示」。"""
    idx = _photo_index(task)
    ph = idx.get(path)
    if ph is None or ph.placement is None:
        return False
    if path in task.workspace:
        return False
    ph.placement = None
    ph.placement_seq = None
    if task.mode == "extract":
        ph.not_shown = True
    else:
        ph.not_shown = False
    task.workspace.append(path)
    prune_workspace_layout(task)
    ensure_positions_for_workspace(task)
    task.updated_at = _utc_now_iso()
    return True


def touch_updated(task: PickTask) -> None:
    task.updated_at = _utc_now_iso()


def set_workspace_item_from_pixels(
    task: PickTask,
    path: str,
    top_x: int,
    top_y: int,
    viewport_w: int,
    viewport_h: int,
    piece_w: int,
    piece_h: int,
) -> None:
    """根据当前视口与控件尺寸，将左上角像素转为「中心点比例」并保存。"""
    if path not in task.workspace:
        return
    from rdmpickture.services.pick_workspace_layout import top_left_to_rel_center

    cx, cy = top_left_to_rel_center(top_x, top_y, viewport_w, viewport_h, piece_w, piece_h)
    task.workspace_rel_positions[path] = (cx, cy)
    touch_updated(task)


def new_task_shell(
    *,
    task_id: str,
    display_name: str,
    pool_root: str,
    include_subfolders: bool,
    mode: PickMode,
    extract_order: ExtractOrder,
    batch_size: int,
    custom_groups: list[CustomPickGroup],
    default_group_id: str | None,
) -> PickTask:
    now = _utc_now_iso()
    return PickTask(
        id=task_id,
        created_at=now,
        updated_at=now,
        display_name=display_name,
        pool_root=pool_root,
        include_subfolders=include_subfolders,
        mode=mode,
        extract_order=extract_order,
        batch_size=max(1, batch_size),
        custom_groups=list(custom_groups),
        default_group_id=default_group_id,
        phase="picking",
        photos=[],
        workspace=[],
        workspace_thumb_px=200,
        workspace_rel_positions={},
    )
