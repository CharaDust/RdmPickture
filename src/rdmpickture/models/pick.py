"""拣选任务领域模型（design §2.1）。"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

PickMode = Literal["extract", "bulk"]
PickPhase = Literal["picking", "review", "completed"]
ExtractOrder = Literal["random", "name_asc", "name_desc", "size_asc", "size_desc"]

PLACEMENT_KEEP = "keep"
PLACEMENT_RECYCLE = "recycle"
PLACEMENT_LATER = "later"

_LEGACY_STRIP_H = 22
_LEGACY_MARGIN = 10
_LEGACY_REF_W = 800
_LEGACY_REF_H = 600


def custom_placement(group_id: str) -> str:
    return f"custom:{group_id}"


def parse_custom_placement(placement: str | None) -> str | None:
    if placement and placement.startswith("custom:"):
        return placement.split(":", 1)[1]
    return None


@dataclass
class CustomPickGroup:
    id: str
    name: str
    target_path: str

    def to_dict(self) -> dict[str, str]:
        return {"id": self.id, "name": self.name, "target_path": self.target_path}

    @staticmethod
    def from_dict(d: dict[str, Any]) -> CustomPickGroup:
        return CustomPickGroup(
            id=str(d["id"]),
            name=str(d["name"]),
            target_path=str(d["target_path"]),
        )


@dataclass
class PickPhoto:
    path: str
    not_shown: bool
    placement: str | None = None
    #: 归入某分类组时的入栈序号；越大表示越晚归入（上拉菜单中排在更靠下）。
    placement_seq: int | None = None

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {"path": self.path, "not_shown": self.not_shown, "placement": self.placement}
        if self.placement_seq is not None:
            out["placement_seq"] = int(self.placement_seq)
        return out

    @staticmethod
    def from_dict(d: dict[str, Any]) -> PickPhoto:
        raw_seq = d.get("placement_seq")
        return PickPhoto(
            path=str(d["path"]),
            not_shown=bool(d["not_shown"]),
            placement=d.get("placement"),
            placement_seq=int(raw_seq) if raw_seq is not None else None,
        )


def _clamp01(x: float) -> float:
    return max(0.0, min(1.0, float(x)))


@dataclass
class PickTask:
    id: str
    created_at: str
    updated_at: str
    display_name: str
    pool_root: str
    include_subfolders: bool
    mode: PickMode
    extract_order: ExtractOrder
    batch_size: int
    custom_groups: list[CustomPickGroup] = field(default_factory=list)
    default_group_id: str | None = None
    phase: PickPhase = "picking"
    photos: list[PickPhoto] = field(default_factory=list)
    workspace: list[str] = field(default_factory=list)
    workspace_thumb_px: int = 200
    workspace_rel_positions: dict[str, tuple[float, float]] = field(default_factory=dict)
    next_placement_seq: int = 0

    def to_dict(self) -> dict[str, Any]:
        rel: dict[str, list[float]] = {}
        for k, (cx, cy) in self.workspace_rel_positions.items():
            rel[k] = [float(cx), float(cy)]
        return {
            "id": self.id,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "display_name": self.display_name,
            "pool_root": self.pool_root,
            "include_subfolders": self.include_subfolders,
            "mode": self.mode,
            "extract_order": self.extract_order,
            "batch_size": self.batch_size,
            "custom_groups": [g.to_dict() for g in self.custom_groups],
            "default_group_id": self.default_group_id,
            "phase": self.phase,
            "photos": [p.to_dict() for p in self.photos],
            "workspace": list(self.workspace),
            "workspace_thumb_px": int(self.workspace_thumb_px),
            "workspace_rel_positions": rel,
            "next_placement_seq": int(self.next_placement_seq),
        }

    @staticmethod
    def from_dict(d: dict[str, Any]) -> PickTask:
        rel: dict[str, tuple[float, float]] = {}
        raw_rel = d.get("workspace_rel_positions")
        if isinstance(raw_rel, dict) and raw_rel:
            for k, v in raw_rel.items():
                if isinstance(v, (list, tuple)) and len(v) >= 2:
                    rel[str(k)] = (_clamp01(v[0]), _clamp01(v[1]))
        else:
            raw_old = d.get("workspace_free_positions") or {}
            px_m = int(d.get("workspace_thumb_px", 200))
            ow = px_m + _LEGACY_MARGIN
            oh = _LEGACY_STRIP_H + px_m + 4 + _LEGACY_MARGIN
            if isinstance(raw_old, dict):
                for k, v in raw_old.items():
                    if isinstance(v, (list, tuple)) and len(v) >= 2:
                        tx, ty = int(v[0]), int(v[1])
                        cx = (tx + ow / 2) / _LEGACY_REF_W
                        cy = (ty + oh / 2) / _LEGACY_REF_H
                        rel[str(k)] = (_clamp01(cx), _clamp01(cy))
        photos = [PickPhoto.from_dict(x) for x in d.get("photos", [])]
        next_seq = int(d.get("next_placement_seq", 0))
        max_seq = max((p.placement_seq for p in photos if p.placement_seq is not None), default=None)
        if max_seq is not None:
            next_seq = max(next_seq, max_seq + 1)
        return PickTask(
            id=str(d["id"]),
            created_at=str(d["created_at"]),
            updated_at=str(d["updated_at"]),
            display_name=str(d["display_name"]),
            pool_root=str(d["pool_root"]),
            include_subfolders=bool(d["include_subfolders"]),
            mode=d["mode"],  # type: ignore[arg-type]
            extract_order=d["extract_order"],  # type: ignore[arg-type]
            batch_size=int(d["batch_size"]),
            custom_groups=[CustomPickGroup.from_dict(x) for x in d.get("custom_groups", [])],
            default_group_id=d.get("default_group_id"),
            phase=d.get("phase", "picking"),  # type: ignore[arg-type]
            photos=photos,
            workspace=[str(x) for x in d.get("workspace", [])],
            workspace_thumb_px=int(d.get("workspace_thumb_px", 200)),
            workspace_rel_positions=rel,
            next_placement_seq=next_seq,
        )
