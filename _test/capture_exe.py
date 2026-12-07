"""截取打包后 exe 的完整窗口（含标题栏），用于验证角标图标。"""
import os
import sys
import time
import ctypes
import subprocess

# 声明 DPI 感知，避免高 DPI 下窗口坐标与像素不一致
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

import win32gui
import win32ui
import win32con
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from pdflayout import APP_TITLE, __version__

EXE = os.path.join(ROOT, "dist", "PdfLayoutTool.exe")
TITLE = f"{APP_TITLE} {__version__}"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "exe_window.png")


def main():
    proc = subprocess.Popen([EXE])
    time.sleep(6)

    hwnd = win32gui.FindWindow(None, TITLE)
    if not hwnd:
        print("未找到窗口句柄")
        proc.terminate()
        return

    l, t, r, b = win32gui.GetWindowRect(hwnd)
    w, h = r - l, b - t
    print(f"窗口区域: ({l},{t})-({r},{b})  尺寸 {w}x{h}")

    hwndDC = win32gui.GetWindowDC(hwnd)
    mfcDC = win32ui.CreateDCFromHandle(hwndDC)
    saveDC = mfcDC.CreateCompatibleDC()
    bmp = win32ui.CreateBitmap()
    bmp.CreateCompatibleBitmap(mfcDC, w, h)
    saveDC.SelectObject(bmp)
    saveDC.BitBlt((0, 0), (w, h), mfcDC, (0, 0), win32con.SRCCOPY)

    info = bmp.GetInfo()
    buf = bmp.GetBitmapBits(True)
    # 32 位位图：BGRA，每像素 4 字节
    img = Image.frombuffer("RGB", (info["bmWidth"], info["bmHeight"]), buf,
                           "raw", "BGRX", 0, 1)
    img.save(OUT)
    print(f"截图已保存: {OUT}  尺寸 {img.size}")

    win32gui.DeleteObject(bmp.GetHandle())
    saveDC.DeleteDC()
    mfcDC.DeleteDC()
    win32gui.ReleaseDC(hwnd, hwndDC)

    proc.terminate()
    proc.wait(timeout=5)
    print("--- 完成 ---")


if __name__ == "__main__":
    main()
