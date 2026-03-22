"""设计文档 §2.4.3 插件接口占位。"""

from __future__ import annotations

from typing import TYPE_CHECKING, List

if TYPE_CHECKING:
    pass


class Plugin:
    name: str = ""
    version: str = ""
    description: str = ""

    def on_load(self, app: object) -> None:
        """插件加载时调用。"""
        pass

    def on_unload(self) -> None:
        """插件卸载时调用。"""
        pass

    def get_actions(self) -> List[object]:
        """返回插件提供的操作。"""
        return []

    def on_file_selected(self, file_path: str) -> None:
        """文件选中时触发。"""
        pass

    def on_batch_complete(self, batch: object) -> None:
        """批次处理完成时触发。"""
        pass
