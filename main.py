"""PyInstaller 入口：双击/打包后运行的入口点。"""
import sys

from pdflayout.cli import main

if __name__ == "__main__":
    sys.exit(main())
