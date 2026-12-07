"""核心转换层：等比缩放居中适配、文字叠加、多页/批量处理。

纯函数实现，与 UI 完全解耦，可被 CLI、selftest、GUI 共同调用。
所有尺寸内部以 PDF 点（pt）计算：1 mm = 72/25.4 pt。
"""
from __future__ import annotations

import os
import math
from dataclasses import dataclass
from typing import List, Optional, Dict, Any, Tuple

import numpy as np
import pymupdf

from .options import LayoutOptions, TextItem

MM_PER_INCH = 25.4
PT_PER_MM = 72.0 / MM_PER_INCH  # 1 mm -> pt


# --------------------------------------------------------------------------- #
# 基础工具
# --------------------------------------------------------------------------- #
def mm_to_pt(mm: float) -> float:
    """毫米转 PDF 点。"""
    return mm * PT_PER_MM


def pt_to_mm(pt: float) -> float:
    """PDF 点转毫米。"""
    return pt / PT_PER_MM


def hex_to_rgb(hex_str: str) -> Tuple[float, float, float]:
    """'#RRGGBB' 或 'RRGGBB' -> (r,g,b) 浮点 0..1。"""
    s = hex_str.strip().lstrip("#")
    if len(s) == 3:
        s = "".join(c * 2 for c in s)
    if len(s) != 6:
        raise ValueError(f"无效颜色: {hex_str!r}，需为 #RRGGBB")
    r = int(s[0:2], 16) / 255.0
    g = int(s[2:4], 16) / 255.0
    b = int(s[4:6], 16) / 255.0
    return (r, g, b)


def compute_content_rect(
    src_w: float,
    src_h: float,
    canvas_w: float,
    canvas_h: float,
    margin: float,
    h_align: str,
    v_align: str,
) -> pymupdf.Rect:
    """计算等比缩放并按对齐方式放置后的内容矩形（单位 pt）。

    保持原始宽高比，取宽高缩放比的较小值，确保内容完整不变形。
    """
    margin = max(margin, 0.0)
    aw = max(canvas_w - 2 * margin, 0.0)
    ah = max(canvas_h - 2 * margin, 0.0)

    if src_w <= 0 or src_h <= 0 or aw <= 0 or ah <= 0:
        # 退化情况：内容矩形置为边距内全画布
        return pymupdf.Rect(margin, margin, canvas_w - margin, canvas_h - margin)

    scale = min(aw / src_w, ah / src_h)
    cw = src_w * scale
    ch = src_h * scale

    # 水平对齐
    if h_align == "left":
        cx = margin
    elif h_align == "right":
        cx = canvas_w - margin - cw
    else:  # center
        cx = margin + (aw - cw) / 2.0

    # 垂直对齐
    if v_align == "top":
        cy = margin
    elif v_align == "bottom":
        cy = canvas_h - margin - ch
    else:  # middle
        cy = margin + (ah - ch) / 2.0

    return pymupdf.Rect(cx, cy, cx + cw, cy + ch)


def content_rect(page: "pymupdf.Page", dpi: int = 200, thresh: int = 240) -> pymupdf.Rect:
    """扫描页面非白像素，返回内容真实包围盒（源页坐标系，pt）。

    用于「自动裁掉空白」：把大页面角落里的内容裁出来，再等比适配画布。
    找不到内容时回退为整页 Rect。
    """
    try:
        rect = page.rect
        pix = page.get_pixmap(dpi=dpi, alpha=False)
        arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, 3)
        mask = (arr < thresh).any(axis=2)
        ys, xs = np.where(mask)
        if len(xs) == 0:
            return rect
        s = 72.0 / dpi
        x0, x1 = float(xs.min()), float(xs.max())
        y0, y1 = float(ys.min()), float(ys.max())
        # 映射到页面坐标（考虑页面可能带偏移，用 rect 左上角为基准）
        bbox = pymupdf.Rect(
            rect.x0 + x0 * s, rect.y0 + y0 * s,
            rect.x0 + (x1 + 1) * s, rect.y0 + (y1 + 1) * s,
        )
        # 限制在页面范围内
        bbox = bbox & rect
        if bbox.is_empty or bbox.width <= 0 or bbox.height <= 0:
            return rect
        return bbox
    except Exception:
        return page.rect


def _resolve_font(item: TextItem):
    """根据文字项解析 pymupdf.Font 对象。"""
    if item.font_file and os.path.isfile(item.font_file):
        return pymupdf.Font(fontfile=item.font_file)
    # 内置字体名
    return pymupdf.Font(fontname=item.font_name or "china-s")


# 原生推进宽度缓存（键为 文本/字体/字号），避免预览重复测量
_ADV_CACHE: Dict[Tuple[str, str, str, float], List[float]] = {}


def _line_advances(line: str, font_name: str, fontfile: str, fontsize: float) -> List[float]:
    """实测一行中每个字符的原生推进宽度（pt）。

    原因：内置 CJK 字体（china-s 等）把字符按全角渲染（推进=字号），
    而 `Font.text_length` 返回的是比例宽度，两者不一致；对普通字体二者一致。
    因此这里用「在实际插入一次后读取各字符笔位差」的方式测得真实推进，
    对任意字体都准确。末字符的推进不影响后续定位，用相邻值占位。
    """
    key = (line, font_name or "", fontfile or "", round(fontsize, 3))
    cached = _ADV_CACHE.get(key)
    if cached is not None:
        return cached

    advs = None
    try:
        doc = pymupdf.open()
        width = max(600, int(fontsize * (len(line) + 3) * 2))
        page = doc.new_page(width=width, height=120)
        kwargs: Dict[str, Any] = dict(fontsize=fontsize)
        if fontfile:
            kwargs.update(fontfile=fontfile, fontname="custom")
        else:
            kwargs["fontname"] = font_name or "china-s"
        page.insert_text((5, 60), line, **kwargs)
        xs: List[float] = []
        for b in page.get_text("rawdict")["blocks"]:
            for l in b.get("lines", []):
                for s in l["spans"]:
                    for c in s["chars"]:
                        xs.append(float(c["bbox"][0]))
        doc.close()
        if len(xs) == len(line) and len(xs) >= 2:
            advs = [xs[i + 1] - xs[i] for i in range(len(xs) - 1)]
            advs.append(advs[-1])  # 末字符占位，不参与定位
    except Exception:
        advs = None

    if not advs:
        # 回退：用 text_length（普通字体准确）
        try:
            f = pymupdf.Font(fontfile=fontfile) if fontfile else pymupdf.Font(fontname=font_name or "china-s")
            advs = [f.text_length(c, fontsize=fontsize) for c in line] or [fontsize]
        except Exception:
            advs = [fontsize] * max(len(line), 1)

    if len(_ADV_CACHE) > 512:
        _ADV_CACHE.clear()
    _ADV_CACHE[key] = advs
    return advs


def _insert_text(page: pymupdf.Page, item: TextItem, canvas_w_pt: float, canvas_h_pt: float) -> None:
    """在指定画布坐标处插入单条文字，支持字间距与行间距。

    - insert_text 的 point 是基线起点；为把文字顶部放在 (x_mm, y_mm)，
      基线 = 顶部 + 字号 × 字体上升量。
    - 行间距：逐行按「字号 × 行间距倍数」下移基线。
    - 字间距：逐字符按「真实推进宽度 + 字间距」累加横坐标（字间距为 0 时整行一次插入）。
    """
    if not item.text:
        return
    try:
        font = _resolve_font(item)
    except Exception:
        font = pymupdf.Font(fontname="china-s")

    color = hex_to_rgb(item.color)
    left_pt = mm_to_pt(item.x_mm)
    top_pt = mm_to_pt(item.y_mm)
    ascent_pt = item.fontsize * max(font.ascender, 0.0)

    line_spacing = item.line_spacing if item.line_spacing and item.line_spacing > 0 else 1.2
    line_step = item.fontsize * line_spacing
    char_spacing = item.char_spacing or 0.0

    fontfile = item.font_file if item.font_file and os.path.isfile(item.font_file) else None

    def _draw_run(x: float, y: float, snippet: str) -> None:
        kwargs: Dict[str, Any] = dict(
            fontsize=item.fontsize, color=color, rotate=0, overlay=True,
        )
        if fontfile:
            kwargs["fontfile"] = fontfile
            kwargs["fontname"] = "custom"
        else:
            kwargs["fontname"] = item.font_name or "china-s"
        page.insert_text((x, y), snippet, **kwargs)

    for i, line in enumerate(item.text.split("\n")):
        baseline_y = top_pt + ascent_pt + i * line_step
        if char_spacing:
            advs = _line_advances(line, item.font_name, fontfile or "", item.fontsize)
            cx = left_pt
            for j, ch in enumerate(line):
                _draw_run(cx, baseline_y, ch)
                cx += (advs[j] if j < len(advs) else item.fontsize) + char_spacing
        else:
            _draw_run(left_pt, baseline_y, line)


# --------------------------------------------------------------------------- #
# 单文件处理
# --------------------------------------------------------------------------- #
@dataclass
class ProcessStats:
    src_path: str
    dst_path: str
    pages_in: int
    pages_out: int
    canvas_w_mm: float
    canvas_h_mm: float
    ok: bool
    error: str = ""


def process_pdf(
    src_path: str,
    dst_path: str,
    options: LayoutOptions,
    pages: Optional[List[int]] = None,
) -> ProcessStats:
    """处理单个 PDF：等比缩放居中 + 文字叠加，高清无损导出。

    Args:
        src_path: 源 PDF 路径。
        dst_path: 输出 PDF 路径。
        options: 排版选项。
        pages: 指定处理的页码（0 基，None 表示全部页）。
    """
    stats = ProcessStats(
        src_path=src_path,
        dst_path=dst_path,
        pages_in=0,
        pages_out=0,
        canvas_w_mm=options.canvas_width_mm,
        canvas_h_mm=options.canvas_height_mm,
        ok=False,
    )
    try:
        src_doc = pymupdf.open(src_path)
        stats.pages_in = src_doc.page_count
        if src_doc.page_count == 0:
            stats.error = "源 PDF 无页面"
            return stats

        canvas_w = mm_to_pt(options.canvas_width_mm)
        canvas_h = mm_to_pt(options.canvas_height_mm)
        margin = mm_to_pt(options.margin_mm)

        out_doc = pymupdf.open()
        target_indices = pages if pages else list(range(src_doc.page_count))

        for idx in target_indices:
            if idx < 0 or idx >= src_doc.page_count:
                continue
            src_page = src_doc[idx]
            clip = None
            if options.auto_crop:
                clip = content_rect(src_page)
                sw, sh = clip.width, clip.height
            else:
                sw, sh = src_page.rect.width, src_page.rect.height
            rect = compute_content_rect(
                sw, sh, canvas_w, canvas_h, margin,
                options.h_align, options.v_align,
            )
            new_page = out_doc.new_page(width=canvas_w, height=canvas_h)
            # keep_proportion=True：保持内容比例，矢量无损嵌入；clip 仅裁出内容范围
            new_page.show_pdf_page(
                rect, src_doc, idx,
                keep_proportion=True, overlay=True, rotate=options.rotate, clip=clip,
            )
            # 文字叠加（绝对画布坐标）
            for item in options.texts:
                _insert_text(new_page, item, canvas_w, canvas_h)

        if out_doc.page_count == 0:
            stats.error = "没有可处理的页面"
            out_doc.close()
            return stats

        os.makedirs(os.path.dirname(os.path.abspath(dst_path)), exist_ok=True)
        # garbage=4 清理冗余对象，deflate 无损压缩流，保留矢量与原始图像质量
        out_doc.save(
            dst_path,
            garbage=4,
            deflate=True,
            deflate_images=False,
            deflate_fonts=False,
        )
        stats.pages_out = out_doc.page_count
        stats.ok = True
        out_doc.close()
    except Exception as e:  # noqa: BLE001
        stats.error = f"{type(e).__name__}: {e}"
    finally:
        try:
            if "src_doc" in locals() and src_doc.is_open:
                src_doc.close()
        except Exception:
            pass
    return stats


# --------------------------------------------------------------------------- #
# 批量处理
# --------------------------------------------------------------------------- #
@dataclass
class BatchItem:
    src_path: str
    dst_path: str


@dataclass
class BatchResult:
    items: List[ProcessStats]
    total: int
    success: int
    failed: int


def process_batch(
    items: List[Tuple[str, str]],
    options: LayoutOptions,
    progress_cb=None,
) -> BatchResult:
    """批量处理多个 PDF，每个文件应用相同排版选项。

    Args:
        items: [(src_path, dst_path), ...]
        options: 排版选项。
        progress_cb: 可选回调 fn(index, total, src_path)，用于上报进度。
    """
    results: List[ProcessStats] = []
    success = 0
    total = len(items)
    for i, (src, dst) in enumerate(items):
        if progress_cb:
            try:
                progress_cb(i, total, src)
            except Exception:
                pass
        st = process_pdf(src, dst, options)
        results.append(st)
        if st.ok:
            success += 1
    return BatchResult(
        items=results,
        total=len(results),
        success=success,
        failed=len(results) - success,
    )


# --------------------------------------------------------------------------- #
# 预览渲染（供 GUI 使用；不依赖 Qt，返回原始像素数据）
# --------------------------------------------------------------------------- #
@dataclass
class PreviewImage:
    width: int
    height: int
    stride: int
    samples: bytes  # RGB888 字节


def render_page_preview(
    src_path: str,
    options: LayoutOptions,
    page_index: int = 0,
    dpi: int = 150,
) -> PreviewImage:
    """渲染指定页的排版结果为 RGB 像素，供 GUI 转 QImage。

    为保证预览与导出一致，这里同样执行等比缩放+文字叠加，再栅格化。
    """
    tmp_path = os.path.join(os.environ.get("TEMP", "."), f"_pl_preview_{os.getpid()}_{page_index}.pdf")
    try:
        st = process_pdf(src_path, tmp_path, options, pages=[page_index])
        if not st.ok:
            raise RuntimeError(st.error or "预览生成失败")
        doc = pymupdf.open(tmp_path)
        page = doc[0]
        pix = page.get_pixmap(dpi=dpi, alpha=False)
        img = PreviewImage(
            width=pix.width,
            height=pix.height,
            stride=pix.stride,
            samples=pix.samples,
        )
        doc.close()
        return img
    finally:
        try:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
        except Exception:
            pass
