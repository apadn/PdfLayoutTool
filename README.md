# PdfLayoutTool · PDF 页面尺寸智能调整与排版工具

当前版本：1.0.1

一款适用于 Windows 10/11 的 PDF 页面尺寸智能调整与排版工具。在**保持原始内容比例、不拉伸、不变形**的前提下，将 PDF 页面等比例缩放并居中适配到自定义画布，支持自定义文字叠加、批量/多页处理、实时预览、高清无损导出，并可打包为无需安装开发环境即可直接运行的独立 `.exe`。

界面采用极简苹果风设计：毛玻璃卡片分组、柔和留白、圆角、苹果蓝强调色。

## 功能特性

- **自定义画布尺寸**：支持任意宽×高（如 60×40mm、50×30mm），内置 A4/A5/名片/标签等预设，也可自定义。
- **等比缩放、不变形**：自动取宽高缩放比的较小值，内容完整等比缩放并居中，绝不拉伸变形。
- **自动裁掉空白（内容自适应）**：先把页面中的实际内容裁出来，再等比适配画布并居中。适合内容位于大页面一角的标签类文件（默认开启，可关闭）。
- **文字叠加**：在指定位置添加自定义文字（默认"MADE IN CHINA"，Helvetica 9pt，也支持中文如"中国制造"），可调整字体（内置中英文字体或自定义 TTF/OTF）、字号、字间距、行间距、颜色、位置。
- **自定义边距 / 对齐 / 旋转**：边距控制留白，水平/垂直对齐（左中右 / 上中下），内容可 0/90/180/270° 旋转。
- **批量处理 / 多页处理**：单个文件处理全部页，或批量添加多个 PDF 统一处理，支持指定页范围。
- **实时预览**：高清渲染预览，支持缩放、翻页、适应窗口，预览清晰度可调（50–600 dpi）。
- **高清无损导出**：基于矢量嵌入（PyMuPDF `show_pdf_page`），保留原始矢量与图像质量，无损压缩。
- **撤销 / 重做**：所有参数改动均可撤销、重做。
- **独立 exe**：单文件打包，无需安装 Python 或任何开发环境，双击即用。

## 使用方法

### 图形界面（推荐）

1. 双击 `PdfLayoutTool.exe` 启动。
2. 点击 **打开 PDF** 选择源文件，左侧预览区即时显示排版效果。
3. 在右侧调整 **画布尺寸、边距、对齐、旋转、文字叠加** 等参数，预览实时更新。
4. 设置 **输出目录**，点击 **导出当前文件** 或 **批量导出列表** 完成导出。

### 命令行

```bash
# 单文件转换（默认自动裁掉空白；加 --no-auto-crop 则按整页缩放）
PdfLayoutTool.exe --convert --input in.pdf --output out.pdf --canvas-w 50 --canvas-h 30 --margin 1

# 查看版本
PdfLayoutTool.exe --version

# 运行自检（验证核心逻辑）
PdfLayoutTool.exe --selftest

# 截图当前界面（用于验证）
PdfLayoutTool.exe --screenshot out.png
```

## 项目结构

```
PdfLayoutTool/
├── pdflayout/              # 核心包
│   ├── options.py          # 排版选项数据模型
│   ├── convert.py          # 核心转换层（等比缩放/文字叠加/批处理，纯函数）
│   ├── window.py           # PySide6 图形界面（极简苹果风）
│   └── cli.py              # 命令行入口与 --selftest 自检
├── main.py                 # PyInstaller 打包入口
├── PdfLayoutTool.spec      # PyInstaller 单文件打包配置
├── build.ps1               # 一键构建脚本
├── make_icon.py            # 应用图标生成
├── make_version_info.py    # 版本信息生成
├── version_info.txt        # 版本信息
├── requirements.txt        # 依赖
├── assets/app.ico          # 应用图标
├── _test/                  # 测试与截图脚本
└── dist/PdfLayoutTool.exe  # 最终产物
```

## 构建

如需重新打包（需本机已安装 Python 及依赖）：

```powershell
pip install -r requirements.txt
powershell -ExecutionPolicy Bypass -File build.ps1
```

产物位于 `dist/PdfLayoutTool.exe`。

## 技术栈

- **PySide6**：图形界面
- **PyMuPDF (fitz)**：PDF 核心处理（等比缩放、矢量嵌入、文字叠加、预览渲染）
- **PyInstaller**：单文件 exe 打包

## 说明

- 单文件 exe 未做代码签名，首次运行时 Windows SmartScreen 可能提示"已保护你的电脑"，点击 **更多信息 → 仍要运行** 即可。
- 首次启动需解压临时文件，约需数秒，属正常现象。

## 许可证

MIT
