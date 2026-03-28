"""
侧栏导航（Win10 风格）的 QSS 片段。

仅由 **Metro10**、**Metro8** 主题的 ``build_qss()`` 拼接进完整样式表；
其它主题不包含此片段，侧栏使用各主题自身的 ``QPushButton`` 规则。

对应控件：``#navSidebar``、``NavExpandButton``（``#navExpand``）、``NavItemButton``（``#navItem``），
见 ``ui/widgets/nav_expand.py`` 与 ``ui/widgets/nav_item.py``。
"""

# 与 NavItemButton 自绘色值一致；#navItem 仅作尺寸与透明底，避免被全局 QPushButton 覆盖
NAV_SIDEBAR_WIN10_QSS = """
    #navSidebar { background-color: #f7f7f7; }
    #navSidebar QPushButton#navExpand {
        background-color: #f7f7f7;
        border: none;
        min-height: 48px;
        max-height: 48px;
        padding: 0px;
        color: #1a1a1a;
    }
    #navSidebar QPushButton#navExpand:hover:enabled {
        background-color: #e2e2e2;
        border: 1px solid #999999;
    }
    #navSidebar QPushButton#navItem {
        background: transparent;
        border: none;
        min-height: 48px;
        max-height: 48px;
        padding: 0px;
        color: #1a1a1a;
    }
"""
