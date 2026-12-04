"""GUI 冒烟测试：构建主窗口、加载测试 PDF、渲染预览、截图。

运行：python _test/gui_smoke.py
"""
import os
import sys
import tempfile

# 确保走真实窗口，不走 offscreen
os.environ.pop("QT_QPA_PLATFORM", None)

# 让项目根在 sys.path 中
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import pymupdf
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QPixmap

from pdflayout.options import LayoutOptions, TextItem
from pdflayout.convert import mm_to_pt
from pdflayout.window import MainWindow, APPLE_QSS


def make_test_pdf(path, w_mm=100, h_mm=140):
    doc = pymupdf.open()
    page = doc.new_page(width=mm_to_pt(w_mm), height=mm_to_pt(h_mm))
    page.draw_rect(pymupdf.Rect(15, 15, mm_to_pt(w_mm) - 15, mm_to_pt(h_mm) - 15),
                   color=(0.2, 0.4, 0.8), fill=(0.92, 0.94, 0.97), width=2)
    page.insert_text((mm_to_pt(20), mm_to_pt(h_mm) - 20), "SAMPLE PAGE", fontsize=16, fontname="helv")
    doc.save(path, garbage=4, deflate=True)
    doc.close()


def main():
    app = QApplication(sys.argv)
    app.setStyleSheet(APPLE_QSS)
    win = MainWindow()
    win.show()

    # 确认默认文字内容
    from pdflayout.options import TextItem as _TI
    print(f"默认文字（TextItem / 输入框）: {_TI().text!r} / {win.ed_text.text()!r}")
    print(f"启动默认: 预设={win.cmb_preset.currentText()} 宽={win.ed_w.value()} 高={win.ed_h.value()} "
          f"字号={win.cmb_fontsize.currentText()} 字体={win.cmb_font.currentText()}")

    tmpdir = tempfile.mkdtemp(prefix="pdflayout_smoke_")
    src = os.path.join(tmpdir, "sample.pdf")
    make_test_pdf(src)

    # 模拟用户打开 PDF（走内部逻辑）
    win.src_path = src
    import pymupdf as _f
    d = _f.open(src)
    win.src_page_count = d.page_count
    d.close()
    win.current_page = 0
    win.page_spin.setRange(1, win.src_page_count)
    win.page_spin.setValue(1)
    win.page_label.setText(f" / {win.src_page_count} 页")
    win.lbl_source.setText(f"sample.pdf\n共 {win.src_page_count} 页")

    # 走 GUI 正规路径设置画布与文字（self.texts 是 GUI 工作列表）
    win.options.canvas_width_mm = 60.0
    win.options.canvas_height_mm = 40.0
    win.ed_w.setValue(60.0)
    win.ed_h.setValue(40.0)
    win._text_add()                      # 添加一条文字
    win.texts[-1].text = "MADE IN CHINA"
    win.texts[-1].font_name = "china-s"
    win.texts[-1].fontsize = 12
    win.texts[-1].x_mm = 5
    win.texts[-1].y_mm = 5
    win._sync_texts_to_options()
    win._sync_texts_list()
    win._refresh_preview()

    # --- 验证拖动调坐标 ---
    x0 = win.ed_tx.value()
    win._drag_begin()
    win._drag_move("x", 40.0, 0.0)   # 向右拖 40px
    win._drag_end()
    x1 = win.ed_tx.value()
    print(f"X 拖动: {x0} -> {x1} (应增大) passed={x1 > x0}")

    win._drag_begin()
    win._drag_move("y", 0.0, -40.0)  # 向上拖 40px -> Y 减小
    win._drag_end()
    y1 = win.ed_ty.value()
    print(f"Y 拖动: 5 -> {y1} (应减小) passed={y1 < 5}")

    # --- 验证收藏位置 ---
    win._positions_path = os.path.join(tmpdir, "positions_test.json")
    win.saved_positions = []
    win._refresh_fav_list()
    win.ed_tx.setValue(5.0)
    win.ed_ty.setValue(5.0)
    win._favorite_position()
    win.ed_tx.setValue(20.0)
    win.ed_ty.setValue(12.0)
    win._favorite_position()
    print(f"收藏数量: {len(win.saved_positions)} (应为 2)")
    # 应用第一个收藏
    item = win.fav_list.item(0)
    win._apply_favorite(item)
    print(f"应用收藏后 X/Y: {win.ed_tx.value()}/{win.ed_ty.value()} (应为 5.0/5.0)")

    # 撤销测试：拖动应只记一次撤销
    n_undo = len(win.undo_stack)
    win._drag_begin()
    for _ in range(5):
        win._drag_move("x", 10.0, 0.0)
    win._drag_end()
    print(f"连续拖动 5 次后撤销栈增量: {len(win.undo_stack) - n_undo} (应为 1)")
    win.undo()
    print(f"撤销后 X: {win.ed_tx.value()}")

    # 延时截图，确保渲染完成
    def grab():
        # 滚到文字叠加/收藏位置区域，便于查看新 UI
        sb = win.right_scroll.verticalScrollBar()
        sb.setValue(int(sb.maximum() * 0.55))
        app.processEvents()
        pix = win.grab()
        out = os.path.join(ROOT, "_test", "gui_smoke.png")
        pix.save(out)
        print(f"截图已保存: {out}")
        # 校验预览非空
        if win.preview._pixmap and not win.preview._pixmap.isNull():
            print(f"预览尺寸: {win.preview._pixmap.width()}x{win.preview._pixmap.height()}")
        else:
            print("警告：预览为空")
        app.quit()

    QTimer.singleShot(1200, grab)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
