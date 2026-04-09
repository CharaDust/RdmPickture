"""拣选工作区布局：以视口为参照的中心点比例坐标（0～1）。"""

from __future__ import annotations

import random
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from rdmpickture.models.pick import PickTask

# 已移除“顶部拖拽条”，保留常量仅为兼容旧引用。
CLASSIFY_STRIP_H = 22

DEFAULT_THUMB_PX = 200
MIN_THUMB_PX = 120
MAX_THUMB_PX = 400

# 新图随机落点范围（相对视口比例），避免贴边被裁切
_REL_RANDOM_LO = 0.12
_REL_RANDOM_HI = 0.88

def thumb_outer_height(thumb_px: int) -> int:
    px = max(MIN_THUMB_PX, min(MAX_THUMB_PX, int(thumb_px)))
    return px


def thumb_piece_size(thumb_px: int) -> tuple[int, int]:
    """缩略图控件外接宽高（与 UI 一致）。"""
    px = max(MIN_THUMB_PX, min(MAX_THUMB_PX, int(thumb_px)))
    return px, px


def clamp_rel(v: float) -> float:
    return max(0.0, min(1.0, float(v)))


def rel_center_to_top_left(
    cx: float,
    cy: float,
    viewport_w: int,
    viewport_h: int,
    piece_w: int,
    piece_h: int,
) -> tuple[int, int]:
    """中心比例 → 画布左上角像素（相对当前视口尺寸）。"""
    vw = max(1, int(viewport_w))
    vh = max(1, int(viewport_h))
    cpx = clamp_rel(cx) * vw
    cpy = clamp_rel(cy) * vh
    return int(cpx - piece_w / 2), int(cpy - piece_h / 2)


def top_left_to_rel_center(
    top_x: int,
    top_y: int,
    viewport_w: int,
    viewport_h: int,
    piece_w: int,
    piece_h: int,
) -> tuple[float, float]:
    """画布左上角像素 → 中心比例（相对当前视口）。"""
    vw = max(1, int(viewport_w))
    vh = max(1, int(viewport_h))
    cx = (top_x + piece_w / 2) / vw
    cy = (top_y + piece_h / 2) / vh
    return clamp_rel(cx), clamp_rel(cy)


def prune_workspace_layout(task: PickTask) -> None:
    ws = set(task.workspace)
    for k in list(task.workspace_rel_positions.keys()):
        if k not in ws:
            del task.workspace_rel_positions[k]


def ensure_positions_for_workspace(
    task: PickTask,
    *,
    viewport_w: int | None = None,
    viewport_h: int | None = None,
) -> None:
    """为尚无比例坐标的图片分配随机中心（相对视口，允许重叠）。

    ``viewport_w/h`` 保留以兼容旧调用，当前实现不依赖其数值。
    """
    _ = viewport_w, viewport_h
    prune_workspace_layout(task)
    px = max(MIN_THUMB_PX, min(MAX_THUMB_PX, int(task.workspace_thumb_px)))
    task.workspace_thumb_px = px
    for p in task.workspace:
        if p in task.workspace_rel_positions:
            continue
        task.workspace_rel_positions[p] = (
            random.uniform(_REL_RANDOM_LO, _REL_RANDOM_HI),
            random.uniform(_REL_RANDOM_LO, _REL_RANDOM_HI),
        )
