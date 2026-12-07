"""排版选项数据模型。

所有可调参数集中在此，GUI、CLI、selftest 共用同一份定义，保证行为一致。
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import List, Dict, Any


# 画布预设尺寸（宽×高，单位 mm），供 GUI 下拉快速选择
CANVAS_PRESETS: List[Dict[str, str]] = [
    {"label": "50 × 30 mm", "w": 50.0, "h": 30.0},
    {"label": "60 × 40 mm", "w": 60.0, "h": 40.0},
    {"label": "A5 (148 × 210)", "w": 148.0, "h": 210.0},
    {"label": "A4 (210 × 297)", "w": 210.0, "h": 297.0},
    {"label": "名片 (90 × 54)", "w": 90.0, "h": 54.0},
    {"label": "标签 (40 × 30)", "w": 40.0, "h": 30.0},
]

# 水平对齐 / 垂直对齐 选项
H_ALIGN_OPTIONS = ["left", "center", "right"]
V_ALIGN_OPTIONS = ["top", "middle", "bottom"]

# 内置可用字体名（PyMuPDF 自带）。拉丁字体在前（比例宽度），中文用 china-s / china-ss
BUILTIN_FONTS = {
    "helv": "Helvetica (内置)",
    "tiro": "Times-Roman (内置)",
    "cour": "Courier (内置)",
    "china-s": "简体中文 (内置)",
    "china-ss": "简体中文 黑体 (内置)",
    "china-t": "繁体中文 (内置)",
    "japan": "日文 (内置)",
    "korea": "韩文 (内置)",
}

# 字号预设（pt），供 GUI 下拉选择；组合框可编辑，也支持手输任意值
FONT_SIZE_PRESETS: List[float] = [
    5, 6, 7, 8, 9, 10, 10.5, 11, 12, 14, 16, 18, 20, 22, 24,
    28, 32, 36, 42, 48, 56, 64, 72,
]


@dataclass
class TextItem:
    """单条叠加文字。"""
    text: str = "MADE IN CHINA"
    font_name: str = "helv"         # 内置字体名（默认 Helvetica），或为空时使用 font_file
    font_file: str = ""             # 自定义 TTF/OTF 路径，非空时优先
    fontsize: float = 8.0          # 字号（pt）
    color: str = "#000000"         # 颜色 #RRGGBB
    x_mm: float = 0.0              # 左上角横坐标（mm，相对画布）
    y_mm: float = 0.0              # 左上角纵坐标（mm，相对画布）
    char_spacing: float = 0.0      # 字间距（pt，正数更松、负数更紧）
    line_spacing: float = 1.2      # 行间距（相对字号倍数）

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class LayoutOptions:
    """整体排版选项。"""
    canvas_width_mm: float = 50.0
    canvas_height_mm: float = 30.0
    margin_mm: float = 0.0
    auto_crop: bool = True          # 自动裁掉页面空白，只保留内容再等比适配
    h_align: str = "center"         # left / center / right
    v_align: str = "middle"        # top / middle / bottom
    rotate: int = 0                 # 0 / 90 / 180 / 270（内容旋转）
    preview_dpi: int = 150
    texts: List[TextItem] = field(default_factory=list)

    def clone(self) -> "LayoutOptions":
        return LayoutOptions(
            canvas_width_mm=self.canvas_width_mm,
            canvas_height_mm=self.canvas_height_mm,
            margin_mm=self.margin_mm,
            auto_crop=self.auto_crop,
            h_align=self.h_align,
            v_align=self.v_align,
            rotate=self.rotate,
            preview_dpi=self.preview_dpi,
            texts=[TextItem(**t.to_dict()) for t in self.texts],
        )

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        return d
