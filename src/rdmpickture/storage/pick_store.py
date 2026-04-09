"""拣选任务 JSON 持久化。"""

from __future__ import annotations

import json
import uuid
from pathlib import Path

from rdmpickture.core.config import user_data_dir
from rdmpickture.models.pick import PickTask


def pick_tasks_dir() -> Path:
    d = user_data_dir() / "pick_tasks"
    d.mkdir(parents=True, exist_ok=True)
    return d


def task_path(task_id: str) -> Path:
    return pick_tasks_dir() / f"{task_id}.json"


def new_task_id() -> str:
    return uuid.uuid4().hex


def save_task(task: PickTask) -> None:
    path = task_path(task.id)
    path.write_text(json.dumps(task.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")


def load_task(task_id: str) -> PickTask | None:
    path = task_path(task_id)
    if not path.is_file():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    return PickTask.from_dict(data)


def delete_task_file(task_id: str) -> None:
    path = task_path(task_id)
    if path.is_file():
        path.unlink()


def list_incomplete_tasks() -> list[PickTask]:
    out: list[PickTask] = []
    for path in sorted(pick_tasks_dir().glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            t = PickTask.from_dict(json.loads(path.read_text(encoding="utf-8")))
        except (json.JSONDecodeError, KeyError, TypeError, ValueError):
            continue
        if t.phase != "completed":
            out.append(t)
    return out
