"""命令行入口与 --selftest 自检模式。

用法：
    pdflayout.exe --selftest                 # 运行自检
    pdflayout.exe --convert in.pdf out.pdf   # 单文件转换（使用默认选项）
    pdflayout.exe --gui                      # 启动图形界面（默认）
"""
from __future__ import annotations

import argparse
import os
import sys
import tempfile
import traceback

import pymupdf

from . import __version__
from .options import LayoutOptions, TextItem
from .convert import (
    process_pdf,
    process_batch,
    compute_content_rect,
    mm_to_pt,
    pt_to_mm,
    hex_to_rgb,
    render_page_preview,
)


# --------------------------------------------------------------------------- #
# 测试用 PDF 构造
# --------------------------------------------------------------------------- #
def _make_test_pdf(path: str, w_mm: float, h_mm: float) -> None:
    """生成带彩色矩形与文字的测试 PDF。"""
    doc = pymupdf.open()
    page = doc.new_page(width=mm_to_pt(w_mm), height=mm_to_pt(h_mm))
    # 彩色矩形（用于验证内容被缩放/嵌入）
    page.draw_rect(
        pymupdf.Rect(20, 20, mm_to_pt(w_mm) - 20, mm_to_pt(h_mm) - 20),
        color=(0.2, 0.4, 0.8),
        fill=(0.9, 0.9, 0.9),
        width=2,
    )
    page.insert_text((mm_to_pt(25), mm_to_pt(h_mm) - 25), "SOURCE-PAGE", fontsize=14, fontname="helv")
    doc.save(path, garbage=4, deflate=True)
    doc.close()


# --------------------------------------------------------------------------- #
# 自检
# --------------------------------------------------------------------------- #
def run_selftest() -> int:
    results = []  # (name, ok, detail)

    def check(name: str, cond: bool, detail: str = "") -> None:
        results.append((name, bool(cond), detail))

    tmpdir = tempfile.mkdtemp(prefix="pdflayout_selftest_")
    try:
        # 1) 尺寸换算
        check("mm_to_pt", abs(mm_to_pt(25.4) - 72.0) < 1e-6, f"{mm_to_pt(25.4)}")
        check("pt_to_mm", abs(pt_to_mm(72.0) - 25.4) < 1e-6, f"{pt_to_mm(72.0)}")
        check("hex_to_rgb", hex_to_rgb("#FF0000") == (1.0, 0.0, 0.0), str(hex_to_rgb("#FF0000")))

        # 2) 等比缩放不变形：内容矩形宽高比 == 源页宽高比
        src_w, src_h = 100.0, 140.0
        canvas_w, canvas_h = 60.0, 40.0
        rect = compute_content_rect(
            src_w, src_h, mm_to_pt(canvas_w), mm_to_pt(canvas_h),
            mm_to_pt(0), "center", "middle",
        )
        ratio_src = src_w / src_h
        ratio_rect = rect.width / rect.height
        check(
            "等比缩放不变形",
            abs(ratio_rect - ratio_src) < 1e-6,
            f"src={ratio_src:.4f} rect={ratio_rect:.4f}",
        )

        # 3) 边距生效：内容矩形被边距约束
        rect_m = compute_content_rect(
            src_w, src_h, mm_to_pt(60), mm_to_pt(40),
            mm_to_pt(5), "left", "top",
        )
        check("边距左上对齐", rect_m.x0 == mm_to_pt(5) and rect_m.y0 == mm_to_pt(5), f"{rect_m}")

        # 4) 构造测试 PDF 并处理
        src_pdf = os.path.join(tmpdir, "src.pdf")
        _make_test_pdf(src_pdf, 100, 140)

        out_pdf = os.path.join(tmpdir, "out.pdf")
        opts = LayoutOptions(
            canvas_width_mm=60.0,
            canvas_height_mm=40.0,
            margin_mm=0.0,
            auto_crop=False,
            texts=[TextItem(text="中国制造", font_name="china-s", fontsize=10, x_mm=5, y_mm=5)],
        )
        st = process_pdf(src_pdf, out_pdf, opts)
        check("单文件处理成功", st.ok, st.error)
        check("输出页数正确", st.pages_out == 1, f"pages_out={st.pages_out}")

        if st.ok:
            doc = pymupdf.open(out_pdf)
            page = doc[0]
            pw = pt_to_mm(page.rect.width)
            ph = pt_to_mm(page.rect.height)
            check("画布尺寸正确", abs(pw - 60.0) < 0.1 and abs(ph - 40.0) < 0.1, f"{pw}×{ph}")
            txt = page.get_text()
            check("文字叠加成功", "中国制造" in txt, f"text={txt[:40]!r}")
            check("内容已嵌入", len(page.get_drawings()) > 0, f"drawings={len(page.get_drawings())}")
            doc.close()

        # 5) 多页处理
        multi_src = os.path.join(tmpdir, "multi.pdf")
        _make_test_pdf(multi_src, 80, 100)
        doc = pymupdf.open()
        for _ in range(3):
            p = doc.new_page(width=mm_to_pt(80), height=mm_to_pt(100))
            p.draw_rect(pymupdf.Rect(10, 10, mm_to_pt(80) - 10, mm_to_pt(100) - 10), fill=(0.8, 0.8, 0.8))
        doc.save(multi_src, garbage=4, deflate=True)
        doc.close()
        multi_out = os.path.join(tmpdir, "multi_out.pdf")
        st2 = process_pdf(multi_src, multi_out, opts)
        check("多页处理页数一致", st2.ok and st2.pages_out == 3, f"pages_out={st2.pages_out} {st2.error}")

        # 6) 指定页处理
        subset_out = os.path.join(tmpdir, "subset_out.pdf")
        st3 = process_pdf(multi_src, subset_out, opts, pages=[0, 2])
        check("指定页处理", st3.ok and st3.pages_out == 2, f"pages_out={st3.pages_out} {st3.error}")

        # 7) 旋转
        rot_out = os.path.join(tmpdir, "rot_out.pdf")
        rot_opts = LayoutOptions(canvas_width_mm=60, canvas_height_mm=40, rotate=90)
        st4 = process_pdf(src_pdf, rot_out, rot_opts)
        check("旋转处理成功", st4.ok, st4.error)

        # 7.5) 字间距 / 行间距
        sp_out = os.path.join(tmpdir, "sp_out.pdf")
        sp_opts = LayoutOptions(
            canvas_width_mm=60, canvas_height_mm=40,
            texts=[TextItem(text="AB\nCD", font_name="china-s", fontsize=12,
                            char_spacing=6.0, line_spacing=2.0, x_mm=5, y_mm=5)],
        )
        st_sp = process_pdf(src_pdf, sp_out, sp_opts)
        check("字间距/行间距处理成功", st_sp.ok, st_sp.error)
        if st_sp.ok:
            doc = pymupdf.open(sp_out)
            txt = doc[0].get_text()
            doc.close()
            check("字间距文字可提取", all(c in txt for c in "ABCD"), f"text={txt[:60]!r}")

        # 字间距增大应使文字总宽单调变宽（防止出现反向/无效的回归）
        blank_src = os.path.join(tmpdir, "blank.pdf")
        _bd = pymupdf.open()
        _bd.new_page(width=mm_to_pt(60), height=mm_to_pt(40))
        _bd.save(blank_src, garbage=4, deflate=True)
        _bd.close()

        def _width_at(cs: float) -> float:
            out = os.path.join(tmpdir, f"w_{cs}.pdf")
            o = LayoutOptions(
                canvas_width_mm=200, canvas_height_mm=30,
                texts=[TextItem(text="ACEG", font_name="china-s", fontsize=12,
                                x_mm=5, y_mm=5, char_spacing=cs)],
            )
            process_pdf(blank_src, out, o)
            d = pymupdf.open(out)
            xs = [float(c["bbox"][0])
                  for b in d[0].get_text("rawdict")["blocks"]
                  for l in b.get("lines", []) for s in l["spans"] for c in s["chars"]]
            d.close()
            return (xs[-1] - xs[0]) if len(xs) >= 2 else 0.0

        w0, w10 = _width_at(0.0), _width_at(10.0)
        check("字间距单调变宽", w10 > w0 + 20, f"w(0)={w0:.1f} w(10)={w10:.1f}")

        # 8) 批量处理
        b1 = os.path.join(tmpdir, "b1.pdf")
        b2 = os.path.join(tmpdir, "b2.pdf")
        _make_test_pdf(b1, 90, 120)
        _make_test_pdf(b2, 70, 90)
        br = process_batch(
            [(b1, os.path.join(tmpdir, "b1_out.pdf")),
             (b2, os.path.join(tmpdir, "b2_out.pdf"))],
            opts,
        )
        check("批量处理全部成功", br.success == 2 and br.failed == 0, f"ok={br.success} fail={br.failed}")

        # 8.5) 自动裁掉空白：内容在大页面一角，应被裁出并等比居中到画布
        corner_src = os.path.join(tmpdir, "corner.pdf")
        _cd = pymupdf.open()
        _cp = _cd.new_page(width=mm_to_pt(200), height=mm_to_pt(280))
        _cp.draw_rect(pymupdf.Rect(20, 20, 160, 70), fill=(0.2, 0.2, 0.2))
        _cp.insert_text((30, 60), "BARCODE", fontsize=16, fontname="helv")
        _cd.save(corner_src, garbage=4, deflate=True)
        _cd.close()
        crop_out = os.path.join(tmpdir, "crop_out.pdf")
        crop_opts = LayoutOptions(canvas_width_mm=50, canvas_height_mm=30, auto_crop=True)
        st_crop = process_pdf(corner_src, crop_out, crop_opts)
        ok_crop = False
        if st_crop.ok:
            _cd2 = pymupdf.open(crop_out)
            _pg = _cd2[0]
            ok_crop = (abs(pt_to_mm(_pg.rect.width) - 50) < 0.2
                       and abs(pt_to_mm(_pg.rect.height) - 30) < 0.2
                       and len(_pg.get_drawings()) > 0
                       and "BARCODE" in _pg.get_text())
            _cd2.close()
        check("自动裁掉空白并居中适配", ok_crop, st_crop.error)

        # 9) 预览渲染
        prev = render_page_preview(src_pdf, opts, page_index=0, dpi=100)
        check("预览渲染非空", prev.width > 0 and prev.height > 0 and len(prev.samples) > 0,
              f"{prev.width}×{prev.height}")

        # 10) 对齐方式：右下
        rect_rb = compute_content_rect(
            src_w, src_h, mm_to_pt(60), mm_to_pt(40),
            mm_to_pt(0), "right", "bottom",
        )
        check("右下对齐", abs(rect_rb.x1 - mm_to_pt(60)) < 1e-6 and abs(rect_rb.y1 - mm_to_pt(40)) < 1e-6,
              f"{rect_rb}")

    except Exception:
        check("自检未抛异常", False, traceback.format_exc())
    finally:
        # 清理临时目录
        try:
            import shutil
            shutil.rmtree(tmpdir, ignore_errors=True)
        except Exception:
            pass

    # 输出
    lines = []
    lines.append("=" * 60)
    lines.append("PdfLayoutTool 自检报告")
    lines.append("=" * 60)
    passed = 0
    for name, ok, detail in results:
        status = "PASS" if ok else "FAIL"
        if ok:
            passed += 1
        line = f"[{status}] {name}"
        if detail:
            line += f" :: {detail}"
        lines.append(line)
    lines.append("-" * 60)
    lines.append(f"合计 {len(results)} 项，通过 {passed} 项，失败 {len(results) - passed} 项")
    report = "\n".join(lines)
    print(report)

    # 落盘报告，便于打包成无控制台 exe 后验证
    try:
        if getattr(sys, "frozen", False):
            base = os.path.dirname(os.path.abspath(sys.executable))
        else:
            base = os.getcwd()
        report_path = os.path.join(base, "selftest_report.txt")
        with open(report_path, "w", encoding="utf-8") as f:
            f.write(report)
        print(f"报告已写入: {report_path}")
    except Exception:
        pass

    # 打包态（无控制台）下弹窗展示结果，方便用户查看
    if getattr(sys, "frozen", False):
        try:
            from PySide6.QtWidgets import QApplication, QMessageBox
            app = QApplication.instance() or QApplication(sys.argv)
            QMessageBox.information(
                None, "PdfLayoutTool 自检",
                f"通过 {passed} 项，失败 {len(results) - passed} 项。\n\n详情见 selftest_report.txt",
            )
        except Exception:
            pass

    return 0 if passed == len(results) else 1


# --------------------------------------------------------------------------- #
# CLI 单文件转换
# --------------------------------------------------------------------------- #
def run_convert(args) -> int:
    opts = LayoutOptions(
        canvas_width_mm=args.canvas_w,
        canvas_height_mm=args.canvas_h,
        margin_mm=args.margin,
        auto_crop=args.auto_crop,
        h_align=args.h_align,
        v_align=args.v_align,
        rotate=args.rotate,
    )
    if args.text:
        opts.texts.append(TextItem(text=args.text, fontsize=args.fontsize,
                                   x_mm=args.text_x, y_mm=args.text_y,
                                   char_spacing=args.char_spacing,
                                   line_spacing=args.line_spacing))
    st = process_pdf(args.input, args.output, opts)
    if st.ok:
        print(f"[OK] {args.input} -> {args.output}  ({st.pages_out} 页)")
        return 0
    print(f"[FAIL] {st.error}")
    return 1


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="pdflayout", description="PDF 页面尺寸智能调整与排版工具")
    parser.add_argument("--version", action="store_true", help="显示版本号")
    parser.add_argument("--selftest", action="store_true", help="运行自检")
    parser.add_argument("--convert", action="store_true", help="命令行单文件转换")
    parser.add_argument("--input", help="输入 PDF（--convert 用）")
    parser.add_argument("--output", help="输出 PDF（--convert 用）")
    parser.add_argument("--canvas-w", type=float, default=60.0, help="画布宽 mm")
    parser.add_argument("--canvas-h", type=float, default=40.0, help="画布高 mm")
    parser.add_argument("--margin", type=float, default=0.0, help="边距 mm")
    parser.add_argument("--no-auto-crop", dest="auto_crop", action="store_false",
                        default=True, help="关闭自动裁掉空白（默认开启）")
    parser.add_argument("--h-align", default="center", choices=["left", "center", "right"])
    parser.add_argument("--v-align", default="middle", choices=["top", "middle", "bottom"])
    parser.add_argument("--rotate", type=int, default=0, choices=[0, 90, 180, 270])
    parser.add_argument("--text", default="", help="叠加文字")
    parser.add_argument("--fontsize", type=float, default=8.0, help="文字字号 pt")
    parser.add_argument("--text-x", type=float, default=0.0, help="文字 X mm")
    parser.add_argument("--text-y", type=float, default=0.0, help="文字 Y mm")
    parser.add_argument("--char-spacing", type=float, default=0.0, help="字间距 pt")
    parser.add_argument("--line-spacing", type=float, default=1.2, help="行间距倍数")
    parser.add_argument("--gui", action="store_true", help="启动图形界面（默认）")
    parser.add_argument("--screenshot", default=None, help="启动 GUI 后截图保存到指定路径并退出")

    args = parser.parse_args(argv)

    if args.version:
        print(f"pdflayout {__version__}")
        if getattr(sys, "frozen", False):
            try:
                from PySide6.QtWidgets import QApplication, QMessageBox
                app = QApplication.instance() or QApplication(sys.argv)
                QMessageBox.information(None, "PdfLayoutTool", f"版本 {__version__}")
            except Exception:
                pass
        return 0
    if args.selftest:
        return run_selftest()
    if args.convert:
        if not args.input or not args.output:
            print("--convert 需要 --input 与 --output")
            return 2
        return run_convert(args)
    # 默认启动 GUI
    try:
        from .window import run_gui
        run_gui(screenshot_path=args.screenshot)
        return 0
    except Exception:
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
