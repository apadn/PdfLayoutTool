"""PySide6 图形界面（极简苹果风 UI）。

左侧：高清实时预览（缩放/翻页/适配）；右侧：画布、边距、对齐、旋转、
文字叠加、预览 DPI、撤销重做、导出与批量处理。
视觉：毛玻璃卡片分组、柔和留白、圆角、苹果蓝强调色、细分割线。
"""
from __future__ import annotations

import os
import sys
import json
import traceback
from typing import List, Optional

import pymupdf
from PySide6.QtCore import Qt, QTimer, QThread, Signal, QSize
from PySide6.QtGui import QImage, QPixmap, QFont, QPainter, QColor, QPainterPath, QIcon, QDoubleValidator
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QSplitter, QLabel,
    QLineEdit, QPushButton, QComboBox, QSpinBox, QDoubleSpinBox, QScrollArea,
    QListWidget, QListWidgetItem, QFileDialog, QColorDialog, QMessageBox,
    QProgressDialog, QGroupBox, QFormLayout, QFrame, QApplication, QCheckBox,
)

from . import APP_TITLE, __version__
from .options import (
    LayoutOptions, TextItem, CANVAS_PRESETS, H_ALIGN_OPTIONS,
    V_ALIGN_OPTIONS, BUILTIN_FONTS, FONT_SIZE_PRESETS,
)
from .convert import (
    process_pdf, process_batch, render_page_preview, pt_to_mm, mm_to_pt,
)


# --------------------------------------------------------------------------- #
# 极简苹果风全局样式表
# --------------------------------------------------------------------------- #
APPLE_QSS = """
* { font-family: "Segoe UI", "Microsoft YaHei UI", "PingFang SC", sans-serif; font-size: 13px; }
QMainWindow, QWidget { background: #f5f5f7; color: #1d1d1f; }

/* ---- 分组卡片（毛玻璃感） ---- */
QGroupBox {
    background: rgba(255, 255, 255, 0.72);
    border: 1px solid rgba(0, 0, 0, 0.06);
    border-radius: 12px;
    margin-top: 16px;
    padding: 14px 14px 12px 14px;
}
QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 14px;
    padding: 0 6px;
    color: #86868b;
    font-size: 12px;
    font-weight: 600;
    letter-spacing: 0.3px;
}

/* ---- 按钮 ---- */
QPushButton {
    background: #ffffff;
    border: 1px solid rgba(0, 0, 0, 0.08);
    border-radius: 8px;
    padding: 7px 14px;
    color: #1d1d1f;
}
QPushButton:hover { background: #f0f0f3; border-color: rgba(0,0,0,0.14); }
QPushButton:pressed { background: #e8e8ec; }
QPushButton:disabled { color: #c7c7cc; background: #fafafa; border-color: rgba(0,0,0,0.04); }
QPushButton#primary {
    background: #0071e3; border: none; color: #ffffff; font-weight: 600;
}
QPushButton#primary:hover { background: #0077ed; }
QPushButton#primary:pressed { background: #006edb; }

/* ---- 输入控件 ---- */
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox {
    background: #ffffff;
    border: 1px solid rgba(0, 0, 0, 0.10);
    border-radius: 7px;
    padding: 6px 8px;
    selection-background-color: #0071e3;
    min-height: 20px;
}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {
    border: 1px solid #0071e3;
}
QComboBox::drop-down { border: none; width: 18px; }
QComboBox::down-arrow {
    image: none;
    border-left: 4px solid transparent;
    border-right: 4px solid transparent;
    border-top: 5px solid #86868b;
    width: 0; height: 0;
    margin-right: 8px;
}
QComboBox QAbstractItemView {
    background: #ffffff; border: 1px solid rgba(0,0,0,0.10);
    border-radius: 7px; selection-background-color: #0071e3; outline: none;
}
QSpinBox::up-button, QDoubleSpinBox::up-button {
    image: none; width: 16px; border-left: 1px solid rgba(0,0,0,0.08); border-radius: 4px 0 0 0;
}
QSpinBox::down-button, QDoubleSpinBox::down-button {
    image: none; width: 16px; border-left: 1px solid rgba(0,0,0,0.08); border-radius: 0 0 0 4px;
}
QSpinBox QLineEdit, QDoubleSpinBox QLineEdit { border: none; }

/* ---- 列表 ---- */
QListWidget {
    background: #ffffff; border: 1px solid rgba(0,0,0,0.08);
    border-radius: 8px; outline: none;
}
QListWidget::item { padding: 6px 8px; border-radius: 6px; border: none; }
QListWidget::item:selected { background: #e8f1fe; color: #0071e3; }
QListWidget::item:hover { background: #f5f5f7; }

/* ---- 标签 ---- */
QLabel { color: #1d1d1f; background: transparent; }

/* ---- 滚动条 ---- */
QScrollArea { background: transparent; border: none; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
QScrollBar::handle:vertical { background: rgba(0,0,0,0.18); border-radius: 5px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: rgba(0,0,0,0.30); }
QScrollBar::add-line, QScrollBar::sub-line { height: 0; }
QScrollBar:horizontal { background: transparent; height: 10px; margin: 2px; }
QScrollBar::handle:horizontal { background: rgba(0,0,0,0.18); border-radius: 5px; min-width: 30px; }
QScrollBar::handle:horizontal:hover { background: rgba(0,0,0,0.30); }
"""


# --------------------------------------------------------------------------- #
# 资源路径（兼容源码运行与 PyInstaller 打包）
# --------------------------------------------------------------------------- #
def _resource_path(rel: str) -> str:
    """返回资源文件绝对路径，兼容源码运行与打包后的 exe。"""
    base = getattr(sys, "_MEIPASS", None)
    if base:
        return os.path.join(base, rel)
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(root, rel)


def _app_icon() -> QIcon:
    p = _resource_path(os.path.join("assets", "app.ico"))
    return QIcon(p) if os.path.isfile(p) else QIcon()


# --------------------------------------------------------------------------- #
# 后台导出线程
# --------------------------------------------------------------------------- #
class _ExportWorker(QThread):
    progress = Signal(int, int, str)
    done = Signal(object)
    failed = Signal(str)

    def __init__(self, items: List[tuple], options: LayoutOptions):
        super().__init__()
        self._items = items
        self._options = options

    def run(self):  # noqa: D401
        try:
            def _cb(idx, total, name):
                self.progress.emit(idx, total, name)

            res = process_batch(self._items, self._options, progress_cb=_cb)
            self.done.emit(res)
        except Exception as e:  # noqa: BLE001
            self.failed.emit(f"{type(e).__name__}: {e}\n{traceback.format_exc()}")


# --------------------------------------------------------------------------- #
# 预览画布
# --------------------------------------------------------------------------- #
class PreviewCanvas(QWidget):
    """显示排版结果的画布，支持缩放与自适应。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(320, 240)
        self._pixmap: Optional[QPixmap] = None
        self._zoom = 1.0
        self._label = QLabel(self)
        self._label.setAlignment(Qt.AlignCenter)
        self._label.setStyleSheet("background: transparent; color:#86868b;")
        self._label.setText("请打开 PDF 文件")
        self._label.setMinimumSize(200, 150)
        self.setObjectName("previewCanvas")
        self.setStyleSheet(
            "#previewCanvas { background:#e9e9ec; border:1px solid rgba(0,0,0,0.06); border-radius: 14px; }")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.addWidget(self._label)

    def set_pixmap(self, pixmap: QPixmap) -> None:
        self._pixmap = self._round_corners(pixmap, 14)
        self._apply_zoom()

    def _round_corners(self, pixmap: QPixmap, radius: float) -> QPixmap:
        """把 pixmap 四角裁成圆角，呈现苹果风卡片质感。"""
        if pixmap.isNull():
            return pixmap
        size = pixmap.size()
        result = QPixmap(size)
        result.fill(QColor(0, 0, 0, 0))
        path = QPainterPath()
        path.addRoundedRect(0, 0, size.width(), size.height(), radius, radius)
        painter = QPainter(result)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setClipPath(path)
        painter.drawPixmap(0, 0, pixmap)
        painter.end()
        return result

    def clear(self) -> None:
        self._pixmap = None
        self._label.setText("请打开 PDF 文件")

    def set_error(self, text: str) -> None:
        self._pixmap = None
        self._label.setText(text)

    def set_zoom(self, zoom: float) -> None:
        self._zoom = max(0.1, min(zoom, 8.0))
        self._apply_zoom()

    def zoom_in(self) -> None:
        self.set_zoom(self._zoom * 1.25)

    def zoom_out(self) -> None:
        self.set_zoom(self._zoom / 1.25)

    def fit(self) -> None:
        if not self._pixmap or self._pixmap.isNull():
            return
        avail_w = max(self.width() - 12, 1)
        avail_h = max(self.height() - 12, 1)
        zx = avail_w / self._pixmap.width()
        zy = avail_h / self._pixmap.height()
        self._zoom = max(0.1, min(zx, zy, 8.0))
        self._apply_zoom()

    def _apply_zoom(self) -> None:
        if not self._pixmap or self._pixmap.isNull():
            return
        scaled = self._pixmap.scaled(
            QSize(int(self._pixmap.width() * self._zoom),
                  int(self._pixmap.height() * self._zoom)),
            Qt.KeepAspectRatio, Qt.SmoothTransformation,
        )
        self._label.setPixmap(scaled)


# --------------------------------------------------------------------------- #
# 可拖动标签（按住左右/上下拖动实时调整坐标）
# --------------------------------------------------------------------------- #
class DragLabel(QLabel):
    """按住拖动即可实时微调数值的标签。

    axis='x'：按住左右拖动；axis='y'：按住上下拖动。
    """

    dragStarted = Signal()
    dragged = Signal(float, float)   # 本次移动的像素增量 (dx, dy)
    dragFinished = Signal()

    def __init__(self, text: str, axis: str = "x", parent=None):
        super().__init__(text, parent)
        self.axis = axis
        self._active = False
        self._last = None
        self.setCursor(Qt.SizeHorCursor if axis == "x" else Qt.SizeVerCursor)
        if axis == "x":
            self.setToolTip("按住左键左右拖动，实时移动文字 X 坐标")
        else:
            self.setToolTip("按住左键上下拖动，实时移动文字 Y 坐标")
        self.setStyleSheet(
            "QLabel { padding: 3px 8px; border-radius: 6px; }"
            "QLabel:hover { background: #e8f1fe; color: #0071e3; }"
        )

    def mousePressEvent(self, event):  # noqa: N802
        if event.button() == Qt.LeftButton:
            self._active = True
            self._last = event.position()
            self.dragStarted.emit()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):  # noqa: N802
        if self._active and self._last is not None:
            p = event.position()
            dx = p.x() - self._last.x()
            dy = p.y() - self._last.y()
            self._last = p
            self.dragged.emit(dx, dy)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):  # noqa: N802
        if self._active:
            self._active = False
            self._last = None
            self.dragFinished.emit()
        super().mouseReleaseEvent(event)


# --------------------------------------------------------------------------- #
# 主窗口
# --------------------------------------------------------------------------- #
class MainWindow(QMainWindow):
    MAX_UNDO = 100

    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{APP_TITLE} {__version__}")
        self.resize(1320, 900)
        ico = _app_icon()
        if not ico.isNull():
            self.setWindowIcon(ico)

        self.options = LayoutOptions()
        self.texts: List[TextItem] = list(self.options.texts)
        self.src_path: Optional[str] = None
        self.src_page_count = 0
        self.current_page = 0
        self.batch_files: List[str] = []

        self.undo_stack: List[LayoutOptions] = []
        self.redo_stack: List[LayoutOptions] = []
        self._updating = False
        self._suppress_commit = False      # 拖动/批量更新时合并撤销记录
        self.MM_PER_PX = 0.5               # 拖动灵敏度：1 像素 = 0.5 mm
        self.saved_positions: List[tuple] = []
        self._preview_timer = QTimer(self)
        self._preview_timer.setSingleShot(True)
        self._preview_timer.setInterval(180)
        self._preview_timer.timeout.connect(self._refresh_preview)

        self._build_ui()
        self._positions_path = self._config_path()
        self._load_positions()
        self._sync_texts_to_options()
        self._sync_ui_from_options()
        self._refresh_preview()

    # ------------------------------------------------------------------ UI #
    def _build_ui(self):
        splitter = QSplitter(Qt.Horizontal, self)

        # 左侧预览
        self.preview = PreviewCanvas()
        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(8, 8, 8, 8)
        left_layout.setSpacing(8)
        left_layout.addWidget(self.preview, 1)
        nav = QHBoxLayout()
        nav.setContentsMargins(0, 0, 0, 0)
        self.btn_prev = QPushButton("◀ 上一页")
        self.btn_next = QPushButton("下一页 ▶")
        self.page_spin = QSpinBox()
        self.page_spin.setRange(1, 1)
        self.page_spin.setFixedWidth(70)
        self.page_label = QLabel(" / 1 页")
        self.btn_zoom_out = QPushButton("－")
        self.btn_zoom_out.setFixedWidth(34)
        self.btn_zoom_in = QPushButton("＋")
        self.btn_zoom_in.setFixedWidth(34)
        self.btn_fit = QPushButton("适应窗口")
        nav.addWidget(self.btn_prev)
        nav.addWidget(self.btn_next)
        nav.addWidget(QLabel("页"))
        nav.addWidget(self.page_spin)
        nav.addWidget(self.page_label)
        nav.addStretch(1)
        nav.addWidget(self.btn_zoom_out)
        nav.addWidget(self.btn_zoom_in)
        nav.addWidget(self.btn_fit)
        left_layout.addLayout(nav)

        # 右侧控制面板
        right = QScrollArea()
        right.setWidgetResizable(True)
        right.setMinimumWidth(380)
        right.setMaximumWidth(440)
        right.setFrameShape(QFrame.NoFrame)
        panel = QWidget()
        panel_layout = QVBoxLayout(panel)
        panel_layout.setContentsMargins(10, 12, 10, 12)
        panel_layout.setSpacing(0)

        panel_layout.addWidget(self._build_source_group())
        panel_layout.addWidget(self._build_canvas_group())
        panel_layout.addWidget(self._build_layout_group())
        panel_layout.addWidget(self._build_text_group())
        panel_layout.addWidget(self._build_preview_group())
        panel_layout.addWidget(self._build_history_group())
        panel_layout.addWidget(self._build_export_group())
        panel_layout.addStretch(1)
        right.setWidget(panel)
        self.right_scroll = right

        splitter.addWidget(left)
        splitter.addWidget(right)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([880, 440])
        self.setCentralWidget(splitter)

        self._bind_nav()

    def _card(self, title: str) -> QGroupBox:
        g = QGroupBox(title)
        return g

    def _section_hint(self, text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setStyleSheet("color:#86868b; font-size:12px; margin-top:4px;")
        return lbl

    def _build_source_group(self) -> QGroupBox:
        g = self._card("源文件")
        form = QFormLayout(g)
        form.setContentsMargins(2, 4, 2, 2)
        form.setLabelAlignment(Qt.AlignLeft)
        self.btn_open = QPushButton("打开 PDF…")
        self.btn_open.setObjectName("primary")
        self.btn_open.setCursor(Qt.PointingHandCursor)
        self.lbl_source = QLabel("未加载")
        self.lbl_source.setWordWrap(True)
        self.lbl_source.setStyleSheet("color:#86868b;")
        form.addRow(self.btn_open)
        form.addRow(self.lbl_source)

        form.addRow(QLabel("批量文件列表"))
        self.batch_list = QListWidget()
        self.batch_list.setMinimumHeight(64)
        form.addRow(self.batch_list)
        bb = QHBoxLayout()
        bb.setContentsMargins(0, 0, 0, 0)
        self.btn_batch_add = QPushButton("添加")
        self.btn_batch_remove = QPushButton("移除")
        self.btn_batch_clear = QPushButton("清空")
        bb.addWidget(self.btn_batch_add)
        bb.addWidget(self.btn_batch_remove)
        bb.addWidget(self.btn_batch_clear)
        form.addRow(bb)

        self.btn_open.clicked.connect(self._open_pdf)
        self.btn_batch_add.clicked.connect(self._batch_add)
        self.btn_batch_remove.clicked.connect(self._batch_remove)
        self.btn_batch_clear.clicked.connect(self._batch_clear)
        return g

    def _build_canvas_group(self) -> QGroupBox:
        g = self._card("画布尺寸")
        form = QFormLayout(g)
        form.setContentsMargins(2, 4, 2, 2)
        self.cmb_preset = QComboBox()
        for p in CANVAS_PRESETS:
            self.cmb_preset.addItem(p["label"], (p["w"], p["h"]))
        self.cmb_preset.addItem("自定义", None)
        form.addRow("预设", self.cmb_preset)

        self.ed_w = QDoubleSpinBox()
        self.ed_w.setRange(1.0, 5000.0)
        self.ed_w.setDecimals(2)
        self.ed_w.setSuffix(" mm")
        self.ed_h = QDoubleSpinBox()
        self.ed_h.setRange(1.0, 5000.0)
        self.ed_h.setDecimals(2)
        self.ed_h.setSuffix(" mm")
        form.addRow("宽度", self.ed_w)
        form.addRow("高度", self.ed_h)

        self.chk_crop = QCheckBox("自动裁掉空白（内容自适应）")
        self.chk_crop.setChecked(True)
        self.chk_crop.setToolTip(
            "只保留页面中的实际内容再等比适配画布。适合内容位于大页面一角的标签类文件；\n"
            "关闭则按整页等比缩放。")
        form.addRow(self.chk_crop)

        self.cmb_preset.currentIndexChanged.connect(self._on_preset)
        self.ed_w.valueChanged.connect(lambda v: self._on_canvas_edited())
        self.ed_h.valueChanged.connect(lambda v: self._on_canvas_edited())
        self.chk_crop.toggled.connect(self._on_crop_toggled)
        return g

    def _on_crop_toggled(self, checked: bool):
        if self._updating:
            return
        self._begin_change()
        self.options.auto_crop = bool(checked)
        self._schedule_preview()

    def _build_layout_group(self) -> QGroupBox:
        g = self._card("边距 · 对齐 · 旋转")
        form = QFormLayout(g)
        form.setContentsMargins(2, 4, 2, 2)
        self.ed_margin = QDoubleSpinBox()
        self.ed_margin.setRange(0.0, 2000.0)
        self.ed_margin.setDecimals(2)
        self.ed_margin.setSuffix(" mm")
        form.addRow("边距", self.ed_margin)

        self.cmb_h = QComboBox()
        self.cmb_h.addItems(H_ALIGN_OPTIONS)
        self.cmb_v = QComboBox()
        self.cmb_v.addItems(V_ALIGN_OPTIONS)
        form.addRow("水平对齐", self.cmb_h)
        form.addRow("垂直对齐", self.cmb_v)

        self.cmb_rotate = QComboBox()
        self.cmb_rotate.addItems(["0°", "90°", "180°", "270°"])
        form.addRow("旋转方向", self.cmb_rotate)

        self.ed_margin.valueChanged.connect(lambda v: self._commit_and_preview())
        self.cmb_h.currentIndexChanged.connect(lambda i: self._commit_and_preview())
        self.cmb_v.currentIndexChanged.connect(lambda i: self._commit_and_preview())
        self.cmb_rotate.currentIndexChanged.connect(lambda i: self._commit_and_preview())
        return g

    def _build_text_group(self) -> QGroupBox:
        g = self._card("文字叠加")
        v = QVBoxLayout(g)
        v.setContentsMargins(2, 4, 2, 2)
        v.setSpacing(6)

        self.text_list = QListWidget()
        self.text_list.setMinimumHeight(58)
        v.addWidget(self.text_list)

        bb = QHBoxLayout()
        bb.setContentsMargins(0, 0, 0, 0)
        self.btn_text_add = QPushButton("添加文字")
        self.btn_text_del = QPushButton("删除选中")
        bb.addWidget(self.btn_text_add)
        bb.addWidget(self.btn_text_del)
        v.addLayout(bb)

        form = QFormLayout()
        form.setContentsMargins(0, 0, 0, 0)
        self.ed_text = QLineEdit("MADE IN CHINA")
        form.addRow("内容", self.ed_text)

        self.cmb_font = QComboBox()
        for name, desc in BUILTIN_FONTS.items():
            self.cmb_font.addItem(f"{desc}", name)
        self.cmb_font.setCurrentIndex(max(0, self.cmb_font.findData("helv")))
        form.addRow("字体", self.cmb_font)

        self.btn_font_file = QPushButton("自定义字体文件…")
        self.lbl_font_file = QLabel("未选择")
        self.lbl_font_file.setStyleSheet("color:#86868b;")
        self.lbl_font_file.setWordWrap(True)
        form.addRow("", self.btn_font_file)
        form.addRow("", self.lbl_font_file)

        # 字号：可下拉选择、也可手输
        self.cmb_fontsize = QComboBox()
        self.cmb_fontsize.setEditable(True)
        self.cmb_fontsize.setInsertPolicy(QComboBox.NoInsert)
        for s in FONT_SIZE_PRESETS:
            self.cmb_fontsize.addItem(f"{s:g} pt")
        dv = QDoubleValidator(1.0, 500.0, 2, self.cmb_fontsize)
        dv.setNotation(QDoubleValidator.StandardNotation)
        self.cmb_fontsize.setValidator(dv)
        self.cmb_fontsize.setCurrentText("8 pt")
        self.cmb_fontsize.setToolTip("可从下拉列表选择常用字号，也可直接输入")
        form.addRow("字号", self.cmb_fontsize)

        # 字间距 / 行间距
        self.ed_charspacing = QDoubleSpinBox()
        self.ed_charspacing.setRange(-20.0, 200.0)
        self.ed_charspacing.setDecimals(2)
        self.ed_charspacing.setSuffix(" pt")
        self.ed_charspacing.setToolTip("字间距：正数更松、负数更紧")
        self.ed_linespacing = QDoubleSpinBox()
        self.ed_linespacing.setRange(0.5, 5.0)
        self.ed_linespacing.setDecimals(2)
        self.ed_linespacing.setSingleStep(0.1)
        self.ed_linespacing.setSuffix(" 倍")
        self.ed_linespacing.setToolTip("行间距：相对字号的倍数")
        form.addRow("字间距", self.ed_charspacing)
        form.addRow("行间距", self.ed_linespacing)

        self.btn_color = QPushButton("选择颜色…")
        self.lbl_color = QLabel("#000000")
        self.lbl_color.setMinimumWidth(80)
        form.addRow("颜色", self._color_row())

        self.ed_tx = QDoubleSpinBox()
        self.ed_tx.setRange(-5000.0, 5000.0)
        self.ed_tx.setDecimals(2)
        self.ed_tx.setSuffix(" mm")
        self.ed_ty = QDoubleSpinBox()
        self.ed_ty.setRange(-5000.0, 5000.0)
        self.ed_ty.setDecimals(2)
        self.ed_ty.setSuffix(" mm")
        # 位置 X / Y 标签可拖动：左右拖调 X，上下拖调 Y
        self.lbl_drag_x = DragLabel("位置 X", "x")
        self.lbl_drag_y = DragLabel("位置 Y", "y")
        form.addRow(self.lbl_drag_x, self.ed_tx)
        form.addRow(self.lbl_drag_y, self.ed_ty)
        v.addLayout(form)

        # 收藏位置
        v.addWidget(self._section_hint("收藏位置"))
        fav_btns = QHBoxLayout()
        fav_btns.setContentsMargins(0, 0, 0, 0)
        self.btn_fav_add = QPushButton("★ 收藏当前位置")
        self.btn_fav_del = QPushButton("删除")
        fav_btns.addWidget(self.btn_fav_add)
        fav_btns.addWidget(self.btn_fav_del)
        v.addLayout(fav_btns)
        self.fav_list = QListWidget()
        self.fav_list.setMinimumHeight(52)
        self.fav_list.setToolTip("点击即可把文字的位置套用到已收藏的坐标")
        v.addWidget(self.fav_list)

        self.text_list.currentRowChanged.connect(self._on_text_selected)
        self.btn_text_add.clicked.connect(self._text_add)
        self.btn_text_del.clicked.connect(self._text_del)
        self.ed_text.editingFinished.connect(lambda: self._text_field_changed("text", self.ed_text.text()))
        self.cmb_font.currentIndexChanged.connect(lambda i: self._text_field_changed("font_name", self.cmb_font.currentData()))
        self.btn_font_file.clicked.connect(self._pick_font_file)
        self.cmb_fontsize.activated.connect(self._on_fontsize_commit)
        self.cmb_fontsize.lineEdit().editingFinished.connect(self._on_fontsize_commit)
        self.ed_charspacing.valueChanged.connect(lambda v: self._text_field_changed("char_spacing", v))
        self.ed_linespacing.valueChanged.connect(lambda v: self._text_field_changed("line_spacing", v))
        self.btn_color.clicked.connect(self._pick_color)
        self.ed_tx.valueChanged.connect(lambda v: self._text_field_changed("x_mm", v))
        self.ed_ty.valueChanged.connect(lambda v: self._text_field_changed("y_mm", v))

        # 拖动调整坐标
        for lbl, axis in ((self.lbl_drag_x, "x"), (self.lbl_drag_y, "y")):
            lbl.dragStarted.connect(self._drag_begin)
            lbl.dragged.connect(lambda dx, dy, a=axis: self._drag_move(a, dx, dy))
            lbl.dragFinished.connect(self._drag_end)
        # 收藏位置
        self.btn_fav_add.clicked.connect(self._favorite_position)
        self.btn_fav_del.clicked.connect(self._delete_favorite)
        self.fav_list.itemClicked.connect(self._apply_favorite)
        return g

    def _color_row(self) -> QWidget:
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 0, 0, 0)
        h.addWidget(self.btn_color)
        h.addWidget(self.lbl_color)
        return w

    def _build_preview_group(self) -> QGroupBox:
        g = self._card("预览")
        form = QFormLayout(g)
        form.setContentsMargins(2, 4, 2, 2)
        self.ed_dpi = QSpinBox()
        self.ed_dpi.setRange(50, 600)
        self.ed_dpi.setSuffix(" dpi")
        form.addRow("预览清晰度", self.ed_dpi)
        self.ed_dpi.valueChanged.connect(lambda v: self._commit_and_preview())
        return g

    def _build_history_group(self) -> QGroupBox:
        g = self._card("操作")
        h = QHBoxLayout(g)
        h.setContentsMargins(2, 4, 2, 2)
        self.btn_undo = QPushButton("↶ 撤销")
        self.btn_redo = QPushButton("重做 ↷")
        self.btn_undo.setEnabled(False)
        self.btn_redo.setEnabled(False)
        h.addWidget(self.btn_undo)
        h.addWidget(self.btn_redo)
        self.btn_undo.clicked.connect(self.undo)
        self.btn_redo.clicked.connect(self.redo)
        return g

    def _build_export_group(self) -> QGroupBox:
        g = self._card("导出")
        v = QVBoxLayout(g)
        v.setContentsMargins(2, 4, 2, 2)
        v.setSpacing(8)
        form = QFormLayout()
        form.setContentsMargins(0, 0, 0, 0)
        self.ed_outdir = QLineEdit()
        self.ed_outdir.setPlaceholderText("选择输出目录…")
        self.btn_outdir = QPushButton("浏览")
        form.addRow("输出目录", self._outdir_row())
        v.addLayout(form)
        self.btn_export_current = QPushButton("导出当前文件（全部页）")
        self.btn_export_current.setObjectName("primary")
        self.btn_export_current.setCursor(Qt.PointingHandCursor)
        self.btn_export_batch = QPushButton("批量导出列表（全部文件）")
        self.btn_export_batch.setCursor(Qt.PointingHandCursor)
        v.addWidget(self.btn_export_current)
        v.addWidget(self.btn_export_batch)
        self.btn_outdir.clicked.connect(self._pick_outdir)
        self.btn_export_current.clicked.connect(self._export_current)
        self.btn_export_batch.clicked.connect(self._export_batch)
        return g

    def _outdir_row(self) -> QWidget:
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 0, 0, 0)
        h.addWidget(self.ed_outdir)
        h.addWidget(self.btn_outdir)
        return w

    def _bind_nav(self):
        self.btn_prev.clicked.connect(lambda: self._goto_page(self.current_page - 1))
        self.btn_next.clicked.connect(lambda: self._goto_page(self.current_page + 1))
        self.page_spin.valueChanged.connect(lambda v: self._goto_page(v - 1))
        self.btn_zoom_in.clicked.connect(self.preview.zoom_in)
        self.btn_zoom_out.clicked.connect(self.preview.zoom_out)
        self.btn_fit.clicked.connect(self.preview.fit)

    # ------------------------------------------------------------- 选项同步 #
    def _snapshot(self) -> LayoutOptions:
        return self.options.clone()

    def _begin_change(self):
        if self._updating:
            return
        self.undo_stack.append(self._snapshot())
        if len(self.undo_stack) > self.MAX_UNDO:
            self.undo_stack.pop(0)
        self.redo_stack.clear()
        self._update_history_buttons()

    def _commit_and_preview(self):
        self._begin_change()
        self._schedule_preview()

    def _schedule_preview(self):
        self._preview_timer.start()

    def _set_options(self, opts: LayoutOptions):
        self._updating = True
        self.options = opts
        self.texts = list(opts.texts)
        self._sync_ui_from_options()
        self._updating = False
        self._refresh_preview()

    def _sync_ui_from_options(self):
        o = self.options
        self._updating = True
        self.ed_w.setValue(o.canvas_width_mm)
        self.ed_h.setValue(o.canvas_height_mm)
        idx = self._find_preset_index(o.canvas_width_mm, o.canvas_height_mm)
        self.cmb_preset.setCurrentIndex(idx if idx >= 0 else self.cmb_preset.count() - 1)
        self.chk_crop.setChecked(o.auto_crop)
        self.ed_margin.setValue(o.margin_mm)
        self.cmb_h.setCurrentIndex(H_ALIGN_OPTIONS.index(o.h_align))
        self.cmb_v.setCurrentIndex(V_ALIGN_OPTIONS.index(o.v_align))
        self.cmb_rotate.setCurrentIndex([0, 90, 180, 270].index(o.rotate))
        self.ed_dpi.setValue(o.preview_dpi)
        self._sync_texts_list()
        self._updating = False

    def _sync_texts_to_options(self):
        self.options.texts = list(self.texts)

    def _sync_texts_list(self):
        self.text_list.blockSignals(True)
        self.text_list.clear()
        for t in self.texts:
            label = f"{t.text[:12]}{'…' if len(t.text) > 12 else ''}  ({t.fontsize:g}pt)"
            self.text_list.addItem(QListWidgetItem(label))
        self.text_list.blockSignals(False)
        if self.texts:
            self.text_list.setCurrentRow(0)

    # --------------------------------------------------------------- 画布/预设 #
    def _find_preset_index(self, w: float, h: float) -> int:
        """按宽高匹配预设项索引（手动比较，避免元组 findData 不可靠）。"""
        for i in range(self.cmb_preset.count()):
            d = self.cmb_preset.itemData(i)
            if isinstance(d, (list, tuple)) and len(d) == 2 \
                    and abs(float(d[0]) - w) < 1e-6 and abs(float(d[1]) - h) < 1e-6:
                return i
        return -1

    def _on_preset(self):
        if self._updating:
            return
        data = self.cmb_preset.currentData()
        if data:
            self._begin_change()
            self.options.canvas_width_mm = data[0]
            self.options.canvas_height_mm = data[1]
            self.ed_w.setValue(data[0])
            self.ed_h.setValue(data[1])
            self._schedule_preview()

    def _on_canvas_edited(self):
        if self._updating:
            return
        self._begin_change()
        self.options.canvas_width_mm = self.ed_w.value()
        self.options.canvas_height_mm = self.ed_h.value()
        idx = self._find_preset_index(self.ed_w.value(), self.ed_h.value())
        if idx >= 0:
            self.cmb_preset.setCurrentIndex(idx)
        else:
            self.cmb_preset.setCurrentIndex(self.cmb_preset.count() - 1)
        self._schedule_preview()

    # --------------------------------------------------------------- 文字编辑 #
    def _on_text_selected(self, row: int):
        if self._updating:
            return
        if row < 0 or row >= len(self.texts):
            return
        t = self.texts[row]
        self._updating = True
        self.ed_text.setText(t.text)
        idx = self.cmb_font.findData(t.font_name)
        self.cmb_font.setCurrentIndex(idx if idx >= 0 else 0)
        self.lbl_font_file.setText(t.font_file if t.font_file else "未选择")
        self.cmb_fontsize.setCurrentText(f"{t.fontsize:g} pt")
        self.ed_charspacing.setValue(t.char_spacing)
        self.ed_linespacing.setValue(t.line_spacing)
        self.lbl_color.setText(t.color)
        self.ed_tx.setValue(t.x_mm)
        self.ed_ty.setValue(t.y_mm)
        self._updating = False

    def _text_add(self):
        self._begin_change()
        self.texts.append(TextItem())
        self._sync_texts_to_options()
        self._sync_texts_list()
        self.text_list.setCurrentRow(len(self.texts) - 1)
        self._schedule_preview()

    def _text_del(self):
        row = self.text_list.currentRow()
        if row < 0 or row >= len(self.texts):
            return
        self._begin_change()
        del self.texts[row]
        self._sync_texts_to_options()
        self._sync_texts_list()
        self._schedule_preview()

    def _text_field_changed(self, field, value):
        if self._updating:
            return
        row = self.text_list.currentRow()
        if row < 0 or row >= len(self.texts):
            return
        if not self._suppress_commit:
            self._begin_change()
        setattr(self.texts[row], field, value)
        self._sync_texts_to_options()
        if not self._suppress_commit:
            self._sync_texts_list()
            self.text_list.setCurrentRow(row)
        self._schedule_preview()

    def _fontsize_from_widget(self):
        txt = self.cmb_fontsize.currentText().lower().replace("pt", "").strip()
        try:
            return max(1.0, min(500.0, float(txt)))
        except ValueError:
            return None

    def _on_fontsize_commit(self):
        if self._updating:
            return
        v = self._fontsize_from_widget()
        if v is None:
            return
        row = self.text_list.currentRow()
        if 0 <= row < len(self.texts) and abs(self.texts[row].fontsize - v) > 1e-9:
            self._text_field_changed("fontsize", v)

    # ----------------------------------------------------------- 拖动调整坐标 #
    def _drag_begin(self):
        row = self.text_list.currentRow()
        if row < 0 or row >= len(self.texts):
            self._suppress_commit = False
            return
        self._begin_change()          # 整个拖动过程只记一次撤销
        self._suppress_commit = True

    def _drag_move(self, axis: str, dx: float, dy: float):
        if not self._suppress_commit:
            return
        delta = dx if axis == "x" else dy
        delta_mm = delta * self.MM_PER_PX
        if axis == "x":
            self.ed_tx.setValue(self.ed_tx.value() + delta_mm)
        else:
            self.ed_ty.setValue(self.ed_ty.value() + delta_mm)

    def _drag_end(self):
        self._suppress_commit = False

    # --------------------------------------------------------------- 收藏位置 #
    def _config_path(self) -> str:
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
        d = os.path.join(base, "PdfLayoutTool")
        try:
            os.makedirs(d, exist_ok=True)
        except Exception:
            d = os.path.expanduser("~")
        return os.path.join(d, "positions.json")

    def _load_positions(self):
        try:
            with open(self._positions_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.saved_positions = [
                (float(p[0]), float(p[1]))
                for p in data
                if isinstance(p, (list, tuple)) and len(p) == 2
            ]
        except Exception:
            self.saved_positions = []
        self._refresh_fav_list()

    def _save_positions(self):
        try:
            with open(self._positions_path, "w", encoding="utf-8") as f:
                json.dump([list(p) for p in self.saved_positions], f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def _refresh_fav_list(self):
        self.fav_list.clear()
        for (x, y) in self.saved_positions:
            self.fav_list.addItem(QListWidgetItem(f"X {x:.1f}   Y {y:.1f}  mm"))

    def _favorite_position(self):
        x = round(self.ed_tx.value(), 2)
        y = round(self.ed_ty.value(), 2)
        if (x, y) in self.saved_positions:
            QMessageBox.information(self, "提示", f"该位置已在收藏中：(X {x:g}, Y {y:g})")
            return
        self.saved_positions.append((x, y))
        self._save_positions()
        self._refresh_fav_list()
        self.fav_list.setCurrentRow(len(self.saved_positions) - 1)

    def _apply_favorite(self, item):
        row = self.fav_list.row(item)
        if not (0 <= row < len(self.saved_positions)):
            return
        if self.text_list.currentRow() < 0:
            QMessageBox.information(self, "提示", "请先选择或添加一条文字。")
            return
        x, y = self.saved_positions[row]
        self._begin_change()          # 一次撤销
        self._suppress_commit = True
        self.ed_tx.setValue(x)
        self.ed_ty.setValue(y)
        self._suppress_commit = False
        self._schedule_preview()

    def _delete_favorite(self):
        row = self.fav_list.currentRow()
        if 0 <= row < len(self.saved_positions):
            self.saved_positions.pop(row)
            self._save_positions()
            self._refresh_fav_list()

    def _pick_font_file(self):
        row = self.text_list.currentRow()
        if row < 0 or row >= len(self.texts):
            QMessageBox.information(self, "提示", "请先选择或添加一条文字。")
            return
        path, _ = QFileDialog.getOpenFileName(
            self, "选择字体文件", "", "字体文件 (*.ttf *.otf *.ttc);;所有文件 (*)")
        if path:
            self._begin_change()
            self.texts[row].font_file = path
            self.texts[row].font_name = ""
            self._sync_texts_to_options()
            self.lbl_font_file.setText(path)
            self._schedule_preview()

    def _pick_color(self):
        row = self.text_list.currentRow()
        if row < 0 or row >= len(self.texts):
            QMessageBox.information(self, "提示", "请先选择或添加一条文字。")
            return
        c = QColorDialog.getColor()
        if c.isValid():
            self._begin_change()
            self.texts[row].color = f"#{c.red():02X}{c.green():02X}{c.blue():02X}"
            self._sync_texts_to_options()
            self.lbl_color.setText(self.texts[row].color)
            self._schedule_preview()

    # --------------------------------------------------------------- 撤销重做 #
    def undo(self):
        if not self.undo_stack:
            return
        self.redo_stack.append(self._snapshot())
        self._set_options(self.undo_stack.pop())
        self._update_history_buttons()

    def redo(self):
        if not self.redo_stack:
            return
        self.undo_stack.append(self._snapshot())
        self._set_options(self.redo_stack.pop())
        self._update_history_buttons()

    def _update_history_buttons(self):
        self.btn_undo.setEnabled(len(self.undo_stack) > 0)
        self.btn_redo.setEnabled(len(self.redo_stack) > 0)

    # --------------------------------------------------------------- 源文件 #
    def _open_pdf(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "打开 PDF 文件", "", "PDF 文件 (*.pdf);;所有文件 (*)")
        if not path:
            return
        self.src_path = path
        try:
            doc = pymupdf.open(path)
            self.src_page_count = doc.page_count
            doc.close()
        except Exception as e:  # noqa: BLE001
            QMessageBox.warning(self, "打开失败", f"无法读取该 PDF：\n{e}")
            self.src_path = None
            self.src_page_count = 0
            return
        self.current_page = 0
        self.page_spin.setRange(1, max(self.src_page_count, 1))
        self.page_spin.setValue(1)
        self.page_label.setText(f" / {self.src_page_count} 页")
        name = os.path.basename(path)
        self.lbl_source.setText(f"{name}\n共 {self.src_page_count} 页，尺寸 {self._page_size_hint()}")
        self._refresh_preview()

    def _page_size_hint(self) -> str:
        if not self.src_path:
            return ""
        try:
            doc = pymupdf.open(self.src_path)
            r = doc[0].rect
            doc.close()
            return f"{pt_to_mm(r.width):.1f} × {pt_to_mm(r.height):.1f} mm"
        except Exception:
            return ""

    def _goto_page(self, idx: int):
        if not self.src_path or self.src_page_count == 0:
            return
        idx = max(0, min(idx, self.src_page_count - 1))
        if idx == self.current_page:
            return
        self.current_page = idx
        self.page_spin.setValue(idx + 1)
        self._refresh_preview()

    # --------------------------------------------------------------- 批量列表 #
    def _batch_add(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self, "选择多个 PDF", "", "PDF 文件 (*.pdf);;所有文件 (*)")
        for p in paths:
            if p not in self.batch_files:
                self.batch_files.append(p)
        self._refresh_batch_list()

    def _batch_remove(self):
        row = self.batch_list.currentRow()
        if 0 <= row < len(self.batch_files):
            self.batch_files.pop(row)
            self._refresh_batch_list()

    def _batch_clear(self):
        self.batch_files.clear()
        self._refresh_batch_list()

    def _refresh_batch_list(self):
        self.batch_list.blockSignals(True)
        self.batch_list.clear()
        for p in self.batch_files:
            self.batch_list.addItem(os.path.basename(p))
        self.batch_list.blockSignals(False)

    # --------------------------------------------------------------- 预览渲染 #
    def _refresh_preview(self):
        if not self.src_path:
            self.preview.clear()
            return
        self._sync_texts_to_options()
        try:
            prev = render_page_preview(
                self.src_path, self.options,
                page_index=self.current_page,
                dpi=self.options.preview_dpi,
            )
            img = QImage(prev.samples, prev.width, prev.height, prev.stride, QImage.Format_RGB888)
            pix = QPixmap.fromImage(img.copy())
            self.preview.set_pixmap(pix)
            self.preview.fit()
        except Exception as e:  # noqa: BLE001
            self.preview.set_error(f"预览失败：{e}")

    # --------------------------------------------------------------- 导出 #
    def _pick_outdir(self):
        d = QFileDialog.getExistingDirectory(self, "选择输出目录")
        if d:
            self.ed_outdir.setText(d)

    def _outdir(self) -> str:
        d = self.ed_outdir.text().strip()
        if not d:
            d = os.path.dirname(self.src_path) if self.src_path else os.getcwd()
        os.makedirs(d, exist_ok=True)
        return d

    def _export_current(self):
        if not self.src_path:
            QMessageBox.information(self, "提示", "请先打开一个 PDF 文件。")
            return
        self._sync_texts_to_options()
        out_dir = self._outdir()
        base = os.path.splitext(os.path.basename(self.src_path))[0]
        dst = os.path.join(out_dir, f"{base}_layout.pdf")
        st = process_pdf(self.src_path, dst, self.options)
        if st.ok:
            QMessageBox.information(self, "导出成功", f"已导出 {st.pages_out} 页：\n{dst}")
        else:
            QMessageBox.warning(self, "导出失败", st.error)

    def _export_batch(self):
        if not self.batch_files:
            QMessageBox.information(self, "提示", "批量列表为空，请先添加文件。")
            return
        self._sync_texts_to_options()
        out_dir = self._outdir()
        items = []
        for p in self.batch_files:
            base = os.path.splitext(os.path.basename(p))[0]
            items.append((p, os.path.join(out_dir, f"{base}_layout.pdf")))

        prog = QProgressDialog("正在批量处理…", "取消", 0, len(items), self)
        prog.setWindowModality(Qt.WindowModal)
        prog.setMinimumDuration(0)
        prog.setValue(0)

        self._export_worker = _ExportWorker(items, self.options)
        self._export_worker.progress.connect(
            lambda i, total, name: prog.setLabelText(f"正在处理 ({i + 1}/{total})：{os.path.basename(name)}"))
        self._export_worker.done.connect(lambda res: self._on_batch_done(res, prog))
        self._export_worker.failed.connect(lambda err: self._on_batch_failed(err, prog))
        self._export_worker.start()

    def _on_batch_done(self, res, prog):
        prog.close()
        if res.failed == 0:
            QMessageBox.information(self, "批量导出完成",
                                    f"全部成功：{res.success} 个文件\n输出目录：{self._outdir()}")
        else:
            QMessageBox.warning(self, "批量导出完成（部分失败）",
                                f"成功 {res.success}，失败 {res.failed}\n输出目录：{self._outdir()}")

    def _on_batch_failed(self, err, prog):
        prog.close()
        QMessageBox.warning(self, "批量导出失败", err)


# --------------------------------------------------------------------------- #
# 入口
# --------------------------------------------------------------------------- #
def run_gui(screenshot_path: Optional[str] = None):
    app = QApplication(sys.argv)
    app.setApplicationName("PdfLayoutTool")
    app.setStyleSheet(APPLE_QSS)
    icon = _app_icon()
    app.setWindowIcon(icon)
    font = QFont("Segoe UI", 10)
    app.setFont(font)
    win = MainWindow()
    if not icon.isNull():
        win.setWindowIcon(icon)
    win.show()

    if screenshot_path:
        def _capture():
            pix = win.grab()
            pix.save(screenshot_path)
            print(f"截图已保存: {screenshot_path}")
            app.quit()
        QTimer.singleShot(1500, _capture)

    app.exec()
