"""拣选状态机单元测试（design §2.1）。"""

from __future__ import annotations

from rdmpickture.models.pick import (
    PLACEMENT_LATER,
    PLACEMENT_KEEP,
    PLACEMENT_RECYCLE,
    CustomPickGroup,
    custom_placement,
)
from rdmpickture.services import pick_engine


def _task_extract(paths: list[str]) -> object:
    t = pick_engine.new_task_shell(
        task_id="t1",
        display_name="test",
        pool_root="/tmp/pool",
        include_subfolders=False,
        mode="extract",
        extract_order="name_asc",
        batch_size=2,
        custom_groups=[CustomPickGroup(id="g1", name="G", target_path="out")],
        default_group_id="g1",
    )
    pick_engine.init_photos_after_scan(t, paths)
    return t


def test_extract_sample_keeps_not_shown_until_classified() -> None:
    t = _task_extract(["/a/1.jpg", "/a/2.jpg", "/a/3.jpg"])
    assert pick_engine.pool_remaining_count(t) == 3
    assert len(t.workspace) == 2
    p0, p1 = t.workspace
    assert all(x.not_shown for x in t.photos)


def test_drag_clears_not_shown_and_removes_from_workspace() -> None:
    t = _task_extract(["/a/1.jpg", "/a/2.jpg"])
    p0 = t.workspace[0]
    assert pick_engine.assign_to_target(t, p0, PLACEMENT_KEEP)
    ph0 = next(x for x in t.photos if x.path == p0)
    assert ph0.not_shown is False
    assert ph0.placement == PLACEMENT_KEEP
    assert p0 not in t.workspace
    assert pick_engine.pool_remaining_count(t) == 1


def test_next_batch_moves_unassigned_to_later() -> None:
    t = _task_extract(["/a/1.jpg", "/a/2.jpg", "/a/3.jpg"])
    pick_engine.next_batch(t)
    for p in t.photos:
        if p.path in ("/a/1.jpg", "/a/2.jpg"):
            assert p.placement == PLACEMENT_LATER
            assert p.not_shown is False
    assert pick_engine.pool_remaining_count(t) == 1
    assert len(t.workspace) <= 2


def test_continue_unfinished_restores_later_to_pool_extract() -> None:
    t = _task_extract(["/a/1.jpg"])
    pick_engine.next_batch(t)
    assert t.photos[0].placement == PLACEMENT_LATER
    pick_engine.enter_review(t)
    pick_engine.continue_unfinished_classification(t)
    assert t.photos[0].placement is None
    assert t.photos[0].not_shown is True
    assert t.phase == "picking"


def test_paths_in_placement_follows_stack_order() -> None:
    t = _task_extract(["/a/1.jpg", "/a/2.jpg", "/a/3.jpg"])
    first, second = t.workspace[0], t.workspace[1]
    assert pick_engine.assign_to_target(t, first, PLACEMENT_KEEP)
    assert pick_engine.assign_to_target(t, second, PLACEMENT_KEEP)
    assert pick_engine.paths_in_placement(t, PLACEMENT_KEEP) == [first, second]


def test_return_to_workspace_extract() -> None:
    t = _task_extract(["/a/1.jpg", "/a/2.jpg"])
    p0 = t.workspace[0]
    assert pick_engine.assign_to_target(t, p0, PLACEMENT_KEEP)
    assert pick_engine.return_to_workspace(t, p0)
    assert p0 in t.workspace
    ph = next(x for x in t.photos if x.path == p0)
    assert ph.placement is None
    assert ph.not_shown is True


def test_move_classified_to_placement() -> None:
    t = _task_extract(["/a/1.jpg", "/a/2.jpg", "/a/3.jpg"])
    p = t.workspace[0]
    gid = t.custom_groups[0].id
    cp = custom_placement(gid)
    assert pick_engine.assign_to_target(t, p, cp)
    assert pick_engine.move_classified_to_placement(t, p, PLACEMENT_KEEP)
    ph = next(x for x in t.photos if x.path == p)
    assert ph.placement == PLACEMENT_KEEP


def test_bulk_all_in_workspace() -> None:
    t = pick_engine.new_task_shell(
        task_id="b1",
        display_name="b",
        pool_root="/tmp/pool",
        include_subfolders=False,
        mode="bulk",
        extract_order="random",
        batch_size=5,
        custom_groups=[],
        default_group_id=None,
    )
    pick_engine.init_photos_after_scan(t, ["/x/a.jpg", "/x/b.jpg"])
    assert len(t.workspace) == 2
    assert pick_engine.pool_remaining_count(t) == 2
    pick_engine.assign_to_target(t, "/x/a.jpg", PLACEMENT_RECYCLE)
    assert pick_engine.pool_remaining_count(t) == 1
    pick_engine.assign_to_target(t, "/x/b.jpg", PLACEMENT_KEEP)
    assert pick_engine.should_offer_review(t)
