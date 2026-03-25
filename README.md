# RdmPickture

用于图片拾取分类与标签管理的本地小工具。详细需求见 `docs/design.md`。

## 数据存放位置（迁移与清理）

应用**不会**把持久化数据写到系统用户目录（如 Windows `%AppData%`），默认在**应用所在目录**下创建 **`data`** 文件夹，便于整夹备份或迁移。

| 运行方式 | `data` 出现的位置 |
|----------|-------------------|
| **从源码 / 虚拟环境运行**（如 `python -m rdmpickture`） | 项目根目录下的 `data\`（与 `src\`、`pyproject.toml` 同级） |
| **打包后的 exe** | 与 `.exe` **同一文件夹**下的 `data\`（将 exe 与 `data` 一起拷贝即可迁移库与缓存） |

该目录用于 SQLite 数据库、缓存、插件相关数据等（随功能实现逐步写入）。**清理数据**：退出程序后删除对应 `data` 文件夹即可（会丢失索引与设置类持久化内容，请谨慎操作）。**迁移**：复制整个程序目录（含 `data`）到新位置即可。

## 环境要求

- Python **3.10 及以上**（开发机当前为 3.14，满足要求）
- 依赖见 `pyproject.toml`（主要：PySide6、Pillow）

## 在隔离环境中开发（推荐）

可使用标准库 **`venv`** 创建独立环境，与系统/其他项目隔离。

在项目根目录执行：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -U pip
pip install -e ".[dev]"
```

激活后，提示符前会出现 `(.venv)`，此时 `python`、`pip` 均指向该环境。

退出虚拟环境：

```powershell
deactivate
```

**说明：** 若未安装其他工具链，仅用上述方式即可；`uv` / `poetry` 等并非必需。

## 启动应用

**Windows 快捷脚本：** 双击或运行 `bin\dev-win.bat`。若尚无 `.venv`，脚本会**自动**创建虚拟环境并执行 `pip install -e ".[dev]"`（需联网，首次可能较慢）；之后每次直接启动应用。出错时窗口会暂停，便于查看信息。

在已激活虚拟环境且已完成 `pip install -e ".[dev]"` 的前提下：

```powershell
python -m rdmpickture
```

或（安装后生成的控制台脚本）：

```powershell
rdmpickture
```

未做可编辑安装时，可临时指定源码路径：

```powershell
$env:PYTHONPATH = ".\src"
python -m rdmpickture
```

## 运行测试

```powershell
pytest
```

## Windows 打包为单个 exe

需已有 `.venv`（可先运行 `bin\dev-win.bat`）。在项目根目录执行：

```powershell
bin\pac-win.bat
```

- **版本号**：来自 `src/rdmpickture/__init__.py` 中的 `__version__`（未匹配到则按 `0.1.0` 处理）。
- **输出文件名**：`dist\RdmPickture-v.{版本}-windows-pck.{计数}.exe`，计数为两位（`01`、`02`…）。与**上一次成功打包**的版本相同时计数加一；版本变更则计数从 `01` 重新计。计数由 `bin/pack_resolve.py` 写入 `bin/pack_state.json`（已加入 `.gitignore`，仅影响文件名）。
- 脚本会安装 PyInstaller（若尚未安装）、执行 `pip install -e ".[dev]"`，并用 `--onefile`（单文件）、`--windowed`（无控制台）打包。`build\` 与 `dist\` 已加入 `.gitignore`。

## 项目布局概要

- `src/rdmpickture/`：应用代码（UI、业务、存储、元数据、扩展等）
- `docs/`：设计与需求文档
- `tests/`：测试
