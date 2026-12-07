"""把 exe 窗口置顶后截图标题栏区域，验证左上角图标。"""
import os
import sys
import time
import ctypes
import subprocess

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

import win32gui
import win32con
from PIL import ImageGrab

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from pdflayout import APP_TITLE, __version__

EXE = os.path.join(ROOT, "dist", "PdfLayoutTool.exe")
TITLE = f"{APP_TITLE} {__version__}"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "titlebar.png")


def main():
    proc = subprocess.Popen([EXE])
    time.sleep(5)
    hwnd = win32gui.FindWindow(None, TITLE)
    if not hwnd:
        print("未找到窗口")
        proc.terminate()
        return

    # 置顶并激活
    try:
        win32gui.SetWindowPos(hwnd, win32con.HWND_TOPMOST, 0, 0, 0, 0,
                              win32con.SWP_NOMOVE | win32con.SWP_NOSIZE | win32con.SWP_SHOWWINDOW)
        win32gui.SetWindowPos(hwnd, win32con.HWND_NOTOPMOST, 0, 0, 0, 0,
                              win32con.SWP_NOMOVE | win32con.SWP_NOSIZE | win32con.SWP_SHOWWINDOW)
        win32gui.BringWindowToTop(hwnd)
        win32gui.SetForegroundWindow(hwnd)
    except Exception as e:
        print(f"置顶: {e}")
    time.sleep(1.5)

    l, t, r, b = win32gui.GetWindowRect(hwnd)
    # 截取标题栏整条（含左上角图标与右上角按钮）
    box = (l, t, l + 420, t + 40)
    img = ImageGrab.grab(bbox=box, all_screens=True)
    img = img.resize((img.width * 2, img.height * 2))  # 放大便于查看
    img.save(OUT)
    print(f"标题栏截图已保存: {OUT}  尺寸 {img.size}")

    proc.terminate()
    proc.wait(timeout=5)
    print("--- 完成 ---")


if __name__ == "__main__":
    main()
