"""
Metro10 主题（面向 Windows/Metro 风格的无圆角控件）。

维护说明（给中文开发者）：
- 这是一个**纯 QSS** 主题：通过 `build_qss()` 返回整段样式表字符串。
- 本主题依赖 `ui/resources/theme/metro10/` 下的 SVG 资源（单选/复选框指示器、滑块手柄）。
- 侧栏 Win10 导航的 QSS 片段见 `ui/themes/sidebar_nav_win10.py`（与 Metro8 共用）。
- 这里的设计目标偏“像素级一致”：很多 Qt 原生子控件（indicator/handle）用 QSS 的 `border`
  很难做到“向内绘制”和 hover/checked 叠加态完全可控，因此改用 SVG 来保证视觉一致性。

常见坑点：
- **全局 font-size**：`QWidget { font-size: ... }` 会覆盖代码里 `setFont()` 的字号；若你希望某些
  QLabel 有更大字号，请在控件实例上单独 `setStyleSheet("font-size: ...")` 提升优先级。
- **状态选择器优先级**：`focus + hover` 同时出现时，Qt 可能先匹配 `:hover`；本主题用
  `QLineEdit:focus:hover` 显式保证聚焦色优先。
- **QSlider 轨道粗细**：`groove/sub-page/add-page` 虽设置 `height: 2px`，但在 Qt 里它们仍会
  在整个 slider 高度里布局，因此用 `margin: 11px 0` 把 2px 轨道居中“夹”出来。
"""

from __future__ import annotations

from rdmpickture.ui.themes.base import ThemeDef, qss_url, resource_dir
from rdmpickture.ui.themes.sidebar_nav_win10 import NAV_SIDEBAR_WIN10_QSS


def build_qss() -> str:
    """
    构建 Metro10 的 QSS。

    资源通过 `qss_url()` 转成 QSS 可用的 `url("...")` 形式。
    注意：这里使用 `%` 格式化把资源路径插入到 QSS 字符串中。
    """
    d = resource_dir("metro10")
    # 单选框/复选框：使用 SVG 来实现向内描边 + hover/checked 叠加态
    radio10_default = qss_url(d / "radio_default.svg")
    radio10_hover = qss_url(d / "radio_hover.svg")
    radio10_checked = qss_url(d / "radio_checked.svg")
    radio10_checked_hover = qss_url(d / "radio_checked_hover.svg")
    checkbox10_default = qss_url(d / "checkbox_default.svg")
    checkbox10_hover = qss_url(d / "checkbox_hover.svg")
    checkbox10_checked = qss_url(d / "checkbox_checked.svg")
    checkbox10_checked_hover = qss_url(d / "checkbox_checked_hover.svg")
    # 滑块手柄：SVG（8x24），上/下为半圆，中间为 8x16 矩形
    slider10_handle = qss_url(d / "slider_handle.svg")
    arrow10_up = qss_url(d / "arrow_up.svg")
    arrow10_down = qss_url(d / "arrow_down.svg")
    arrow10_left = qss_url(d / "arrow_left.svg")
    arrow10_right = qss_url(d / "arrow_right.svg")
    spin10_plus = qss_url(d / "spin_plus.svg")
    spin10_minus = qss_url(d / "spin_minus.svg")

    return (
        NAV_SIDEBAR_WIN10_QSS
        + """
    /* 应用与主区域背景 */
    QWidget { background-color: #ffffff; color: #1a1a1a; font-size: 10pt; }
    QMainWindow > QWidget { background-color: #ffffff; }
    QLabel { background: transparent; }
    QScrollArea { border: none; background-color: transparent; }
    QScrollArea > QWidget > QWidget { background-color: transparent; }

    /* 分组框 */
    QGroupBox {
        font-weight: bold;
        border: 1px solid #c8c8c8;
        border-radius: 2px;
        margin-top: 10px;
        padding-top: 8px;
        background-color: #fafafa;
    }
    QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; }

    /* 按钮：正方形（无圆角），hover 时向内 2px 边框，按下/选中时填充变深 */
    QPushButton, QToolButton {
        background-color: #cccccc;
        border: 2px solid transparent;
        border-radius: 0px;
        padding: 0px 12px;
        min-height: 27px;
        max-height: 27px;
    }
    QPushButton:hover:enabled, QToolButton:hover:enabled { border-color: #7a7a7a; }
    QPushButton:pressed, QToolButton:pressed { background-color: #999999; }
    QPushButton:checked, QToolButton:checked { background-color: #999999; }
    QPushButton:disabled, QToolButton:disabled { color: #7a7a7a; }

    /* 输入框/下拉框：无圆角，2px 边框；focus 为蓝色；focus+hover 也保持蓝色 */
    QLineEdit, QComboBox {
        border: 2px solid #999999;
        border-radius: 0px;
        padding: 3px 8px;
        background-color: #ffffff;
        min-height: 22px;
    }
    QLineEdit:hover:enabled, QComboBox:hover:enabled { border-color: #666666; }
    QLineEdit:focus { border-color: #0078d7; }
    QLineEdit:focus:hover { border-color: #0078d7; }
    QComboBox::drop-down { border: none; width: 24px; }

    /* 数字调节框（QAbstractSpinBox/QSpinBox/QDoubleSpinBox）：外观对齐文本框，并把右侧上下箭头改为左右并排
       - 总高度 32px
       - 右侧按钮区域宽 64px（32 + 32）
       - 左按钮为“减”（向下调节），右按钮为“加”（向上调节）
       - 注意：为避免不同平台 style 回退成“圆圈箭头”，这里禁用 up/down-arrow，改为在 button 上直接绘制图标 */
    QAbstractSpinBox {
        border: 2px solid #999999;
        border-radius: 0px;
        padding: 0px 60px 0px 8px; /* 右侧预留 2 个 28px 按钮 + 右侧 2px 偏移 */
        background-color: #ffffff;
        /* Qt 会把边框计入最终控件高度：2px(上)+2px(下)=4px，因此这里用 28px 来得到总高 32px */
        min-height: 28px;
        max-height: 28px;
    }
    QAbstractSpinBox:hover:enabled { border-color: #666666; }
    QAbstractSpinBox:focus { border-color: #0078d7; }
    QAbstractSpinBox:focus:hover { border-color: #0078d7; }
    QAbstractSpinBox::up-button, QAbstractSpinBox::down-button {
        subcontrol-origin: border;
        background: transparent;
        border: none;
        width: 28px;
        height: 28px;
    }
    QAbstractSpinBox::up-button:hover:enabled, QAbstractSpinBox::down-button:hover:enabled { background: #e9e9e9; }
    QAbstractSpinBox::up-button:pressed, QAbstractSpinBox::down-button:pressed { background: #d9d9d9; }
    /* 右侧：加（向上调节） */
    QAbstractSpinBox::up-button { subcontrol-position: right; right: 2px; }
    /* 右侧偏左一格：减（向下调节） */
    QAbstractSpinBox::down-button { subcontrol-position: right; left: -28px; right: 2px; }

    /* 图标放在 arrow 上（Qt 对 arrow 的 image 支持最稳定），避免按钮被平台样式替换成“圆圈” */
    QAbstractSpinBox::up-arrow, QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {
        image: url("%s");
        width: 16px;
        height: 16px;
    }
    QAbstractSpinBox::down-arrow, QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {
        image: url("%s");
        width: 16px;
        height: 16px;
    }

    /* 单选框：indicator 用 SVG，避免 QSS border 的外扩/锯齿问题 */
    QRadioButton::indicator {
        width: 20px; height: 20px;
        border: none;
        background: transparent;
        image: url("%s");
    }
    QRadioButton::indicator:hover:enabled { image: url("%s"); }
    QRadioButton::indicator:checked { image: url("%s"); }
    QRadioButton::indicator:checked:hover:enabled { image: url("%s"); }

    /* 复选框：indicator 用 SVG；checked 态会变为蓝底 + 白勾；checked+hover 需要单独选择器兜住 */
    QCheckBox::indicator {
        width: 20px; height: 20px;
        border: none;
        background-color: transparent;
        image: url("%s");
    }
    QCheckBox::indicator:hover:enabled { image: url("%s"); }
    QCheckBox::indicator:checked { image: url("%s"); }
    QCheckBox::indicator:checked:hover:enabled { image: url("%s"); }

    /* 滑动条：轨道 2px；左侧(sub-page)蓝色，右侧(add-page)灰色；手柄用 SVG */
    QSlider:horizontal { min-height: 24px; }
    QSlider::groove:horizontal { height: 2px; margin: 11px 0; background: transparent; border-radius: 1px; }
    QSlider::sub-page:horizontal { height: 2px; margin: 11px 0; background: #0078d7; border-radius: 1px; }
    QSlider::add-page:horizontal { height: 2px; margin: 11px 0; background: #999999; border-radius: 1px; }
    QSlider::handle:horizontal {
        width: 8px; height: 24px; margin: -10px 0;
        background: transparent;
        border: none;
        image: url("%s");
    }

    /* 滚动条：槽 16px（#e9e9e9），滑块三态（default/hover/pressed） */
    QScrollBar:vertical {
        background: #e9e9e9;
        width: 16px;
        margin: 16px 0 16px 0; /* 槽内上下各预留 16x16 的箭头区域 */
        border: none;
    }
    QScrollBar::handle:vertical {
        background: #bababa;
        min-height: 20px;
        border: none;
    }
    QScrollBar::handle:vertical:hover { background: #8c8c8c; }
    QScrollBar::handle:vertical:pressed { background: #5d5d5d; }
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
    QScrollBar::sub-line:vertical {
        background: #e9e9e9;
        height: 16px;
        subcontrol-position: top;
        subcontrol-origin: margin;
        border: none;
    }
    QScrollBar::add-line:vertical {
        background: #e9e9e9;
        height: 16px;
        subcontrol-position: bottom;
        subcontrol-origin: margin;
        border: none;
    }
    QScrollBar::up-arrow:vertical { image: url("%s"); width: 16px; height: 16px; }
    QScrollBar::down-arrow:vertical { image: url("%s"); width: 16px; height: 16px; }

    QScrollBar:horizontal {
        background: #e9e9e9;
        height: 16px;
        margin: 0 16px 0 16px; /* 槽内左右各预留 16x16 的箭头区域 */
        border: none;
    }
    QScrollBar::handle:horizontal {
        background: #bababa;
        min-width: 20px;
        border: none;
    }
    QScrollBar::handle:horizontal:hover { background: #8c8c8c; }
    QScrollBar::handle:horizontal:pressed { background: #5d5d5d; }
    QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal { background: transparent; }
    QScrollBar::sub-line:horizontal {
        background: #e9e9e9;
        width: 16px;
        subcontrol-position: left;
        subcontrol-origin: margin;
        border: none;
    }
    QScrollBar::add-line:horizontal {
        background: #e9e9e9;
        width: 16px;
        subcontrol-position: right;
        subcontrol-origin: margin;
        border: none;
    }
    QScrollBar::left-arrow:horizontal { image: url("%s"); width: 16px; height: 16px; }
    QScrollBar::right-arrow:horizontal { image: url("%s"); width: 16px; height: 16px; }

    /* 分割线（QFrame::HLine 常见 frameShape="4"） */
    QFrame[frameShape="4"] { color: #c8c8c8; max-height: 1px; }
    """
        % (
            spin10_plus,
            spin10_minus,
            radio10_default,
            radio10_hover,
            radio10_checked,
            radio10_checked_hover,
            checkbox10_default,
            checkbox10_hover,
            checkbox10_checked,
            checkbox10_checked_hover,
            slider10_handle,
            arrow10_up,
            arrow10_down,
            arrow10_left,
            arrow10_right,
        )
    )


THEME_METRO10 = ThemeDef(theme_id="Metro10", build_qss=build_qss, widget_support={"tile"})

