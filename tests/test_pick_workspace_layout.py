"""拣选工作区布局（中心点比例坐标）。"""

from __future__ import annotations

from rdmpickture.services import pick_engine
from rdmpickture.services.pick_workspace_layout import (
    ensure_positions_for_workspace,
    rel_center_to_top_left,
    thumb_piece_size,
    top_left_to_rel_center,
)


def test_ensure_assigns_relative_centers() -> None:
    t = pick_engine.new_task_shell(
        task_id="v1",
        display_name="v",
        pool_root="/tmp",
        include_subfolders=False,
        mode="extract",
        extract_order="random",
        batch_size=3,
        custom_groups=[],
        default_group_id=None,
    )
    t.workspace_thumb_px = 120
    t.workspace = ["/p/a.jpg", "/p/b.jpg"]
    ensure_positions_for_workspace(t)
    for path in t.workspace:
        cx, cy = t.workspace_rel_positions[path]
        assert 0.0 <= cx <= 1.0 and 0.0 <= cy <= 1.0


def test_rel_center_round_trip() -> None:
    vw, vh = 800, 600
    pw, ph = thumb_piece_size(200)
    cx, cy = 0.31, 0.67
    tx, ty = rel_center_to_top_left(cx, cy, vw, vh, pw, ph)
    cx2, cy2 = top_left_to_rel_center(tx, ty, vw, vh, pw, ph)
    assert abs(cx2 - cx) < 1e-9
    assert abs(cy2 - cy) < 1e-9


def test_legacy_pixel_json_migrates_to_rel() -> None:
    from rdmpickture.models.pick import PickTask

    raw = {
        "id": "m1",
        "created_at": "2020-01-01T00:00:00+00:00",
        "updated_at": "2020-01-01T00:00:00+00:00",
        "display_name": "x",
        "pool_root": "/tmp",
        "include_subfolders": False,
        "mode": "extract",
        "extract_order": "random",
        "batch_size": 5,
        "custom_groups": [],
        "default_group_id": None,
        "phase": "picking",
        "photos": [{"path": "/a.jpg", "not_shown": True, "placement": None}],
        "workspace": ["/a.jpg"],
        "workspace_thumb_px": 200,
        "workspace_free_positions": {"/a.jpg": [100, 50]},
    }
    t = PickTask.from_dict(raw)
    assert "/a.jpg" in t.workspace_rel_positions
    cx, cy = t.workspace_rel_positions["/a.jpg"]
    assert 0.0 <= cx <= 1.0 and 0.0 <= cy <= 1.0
