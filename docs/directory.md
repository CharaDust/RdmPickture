# RdmPickture 代码结构导航

本文档说明仓库目录与 `src/rdmpickture` 包内各模块的职责，便于对照 [`design.md`](design.md)（软件需求规格）与源码定位功能。版本与入口以 `pyproject.toml`、`src/rdmpickture/__init__.py` 为准。

---

## 1. 仓库根目录

| 路径 | 说明 |
|------|------|
| `pyproject.toml` | 包元数据、依赖（PySide6、Pillow）、控制台入口 `rdmpickture`、pytest 路径配置 |
| `README.md` | 环境、安装、启动、`data/` 存放规则 |
| `docs/design.md` | 功能与非功能需求（导航壳、主页磁贴、拣选流程、图库与标签等） |
| `docs/process.md` | 开发进程与实现进度备忘（与 `design.md` 互补，以代码为准核对） |
| `docs/directory.md` | 本文档：目录与模块导航 |
| `src/` | 可安装 Python 包源码根（`setuptools` `where = ["src"]`） |
| `tests/` | pytest 用例目录（`pythonpath` 含 `src`） |
| `bin/` | Windows 开发启动脚本、PyInstaller 打包脚本与打包状态 JSON |
| `data/` | **运行时生成**：持久化根目录（见 `core.config.user_data_dir`），含 `settings.json` 等；开发时位于项目根下，打包后与 exe 同目录 |
| `build/`、`dist/` | PyInstaller 构建产物（通常不纳入版本控制） |

---

## 2. 包布局总览：`src/rdmpickture/`

```
rdmpickture/
├── __init__.py          # 包版本 __version__
├── __main__.py          # python -m rdmpickture → app.run
├── app.py               # QApplication、主窗口、主题缓存入口
├── core/                # 路径、应用级配置与设置持久化
├── ui/                  # Qt 界面：主窗口、主题、页面、控件、资源
├── models/              # 领域实体 / DTO（与 design 数据模型对应，占位）
├── services/            # 用例层：扫描、拾取、分类等（占位）
├── storage/             # SQLite、迁移、Repository（占位）
├── metadata/            # 显式/隐式标签与元数据（占位，后续 ExifTool 等）
└── extensions/          # 插件基类与事件（占位）
```

**依赖关系（简要）**：`app` → `ui`；`ui` 依赖 `core`（设置、路径）；业务层（`services` / `storage` / `models`）尚未接入主界面。

---

## 3. 入口与生命周期

| 文件 | 职责 |
|------|------|
| `__main__.py` | 调用 `app.run()` |
| `app.py` | 创建 `QApplication`，`cache_default_style` 后构造 `MainWindow` 并进入事件循环 |

---

## 4. `core/` — 路径与设置

| 文件 | 职责 |
|------|------|
| `config.py` | `app_bundle_dir()`：可执行目录或开发时项目根；`user_data_dir()`：其下 `data/`，便于整夹迁移（对齐 design NFR 与 README） |
| `settings.py` | `AppSettings`（用户名、标语、主题 ID、UI 测试页入口开关、磁贴网格调试等）；`load_settings` / `save_settings` 读写 `data/settings.json` |

---

## 5. `ui/` — 界面层

### 5.1 主窗口与全局主题

| 文件 | 职责 |
|------|------|
| `main_window.py` | 左侧导航 + `QStackedWidget` 右侧页面（对齐 design §2.0）；页面顺序：Home、Gallery、Pick、UI、Options；侧栏展开/收起、与设置联动 |
| `theme.py` | 全局主题应用：`QTDefault` 与多套 QSS 主题；`apply_theme`、`theme_stylesheet`、`theme_supports_widget`；`THEMES` 注册表来自 `ui.themes` |

### 5.2 `ui/themes/` — 主题定义（QSS 构建）

| 文件 | 职责 |
|------|------|
| `__init__.py` | 聚合 `THEMES` 列表供 `theme.py` 使用 |
| `base.py` | `ThemeDef`；`resource_dir(theme_id)` → `ui/resources/theme/<theme_id>/`；`icon_dir()` → `ui/resources/icon/` |
| `sidebar_nav_win10.py` | 侧栏导航 QSS 片段，供 Metro8 / Metro10 等复用 |
| `glass7.py`、`metro8.py`、`metro10.py`、`fluent11.py`、`light_mac.py`、`bootstrap5.py`、`minecraft.py` | 各主题 ID 与 `build_qss`、控件覆盖范围（`widget_support`） |

主题 ID 与 `AppSettings.VALID_THEMES` / design §2.0.5 中的命名一致。

### 5.3 `ui/pages/` — 右侧主内容区页面

| 文件 | 职责 |
|------|------|
| `placeholders.py` | `HomePage`、`GalleryPage`、`PickPage`：当前为占位说明，后续替换为磁贴主页、图库、拣选流程 |
| `options_page.py` | 选项页：加载/保存设置、主题切换等 |
| `ui_test_page.py` | UI 测试页（design §2.0.11）：主题控件样本与磁贴网格等调试项 |

### 5.4 `ui/widgets/` — 可复用控件

| 文件 | 职责 |
|------|------|
| `nav_expand.py` | 侧栏展开/收起按钮 |
| `nav_item.py` | 导航项按钮（与侧栏 QSS 色值配合） |
| `tile.py` | 磁贴控件 |
| `inventory_grid.py` | 磁贴网格（如背包式拖拽相关场景） |

### 5.5 `ui/resources/` — 静态资源

| 路径 | 职责 |
|------|------|
| `icon/*.svg` | 侧栏等通用图标（`NavItemButton` 的 `icon_stem` 对应文件名） |
| `theme/<主题名>/*.svg` | 该主题 QSS 引用的控件装饰图（checkbox、radio、arrow 等） |

说明：`resources/` 下可能保留历史或重复的 `metro8/`、`metro10/` 顶层目录；主题解析以 `base.resource_dir()` 与 `theme/<theme_id>/` 为准。

---

## 6. 业务与数据层（占位，待接入）

| 目录 / 文件 | 职责（设计文档对应） |
|-------------|----------------------|
| `models/` | 实体与 DTO（design 数据模型章节） |
| `services/` | 扫描、随机拾取、分类、标签、来源、批次等用例 |
| `storage/` | SQLite、迁移、数据访问 |
| `metadata/` | 文件名标签与 EXIF 等元数据读写 |
| `extensions/plugin_base.py` | 插件基类（design §2.4.3） |
| `extensions/events.py` | 业务事件订阅与触发（占位） |

---

## 7. `tests/`

pytest 测试根目录；`conftest.py` 可作共享 fixture。业务逻辑测试待随功能补充。

---

## 8. `bin/`（Windows 工具脚本）

| 文件 | 说明 |
|------|------|
| `dev-win.bat` | 创建/激活 venv 并安装可编辑包后启动应用 |
| `pac-win.bat`、`pack_resolve.py` | 打包流程与版本解析 |
| `pack_state.json` | 打包序号等本地状态 |

---

## 9. 与 design.md 的对应关系（快速索引）

| design 章节 | 代码主要位置 |
|-------------|----------------|
| §2.0 全局导航与主页 | `ui/main_window.py`、`ui/pages/placeholders.py`（后续扩展主页磁贴）、`ui/widgets/tile.py` 等 |
| §2.0.5 / §2.0.11 主题与 UI 测试 | `ui/theme.py`、`ui/themes/*`、`ui/pages/ui_test_page.py` |
| §2.0.10 选项 | `ui/pages/options_page.py`、`core/settings.py` |
| 拣选 / 图库 / 标签 / 插件 | `ui/pages/placeholders.py`（占位）；`services/`、`storage/`、`models/`、`metadata/`、`extensions/` |

若本文与代码不一致，以**当前仓库源码**为准，并建议同步更新本导航。
