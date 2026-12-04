"""生成 PyInstaller 可解析的 version_info.txt（Python 字面量格式）。"""
import os
from PyInstaller.utils.win32.versioninfo import (
    VSVersionInfo, FixedFileInfo, StringFileInfo, StringTable,
    StringStruct, VarFileInfo, VarStruct,
)

here = os.path.dirname(os.path.abspath(__file__))

info = VSVersionInfo(
    ffi=FixedFileInfo(filevers=(1, 0, 0, 0), prodvers=(1, 0, 0, 0)),
    kids=[
        StringFileInfo(
            kids=[
                StringTable(
                    name="00000000_00000000_00000000_00000000",
                    kids=[
                        StringStruct("CompanyName", ""),
                        StringStruct("FileDescription", "PDF 页面尺寸智能调整与排版工具"),
                        StringStruct("FileVersion", "1.0.0.0"),
                        StringStruct("InternalName", "PdfLayoutTool"),
                        StringStruct("LegalCopyright", ""),
                        StringStruct("OriginalFilename", "PdfLayoutTool.exe"),
                        StringStruct("ProductName", "PdfLayoutTool"),
                        StringStruct("ProductVersion", "1.0.0.0"),
                    ],
                )
            ]
        ),
        VarFileInfo(
            kids=[
                VarStruct("Translation", [2052, 1200]),
            ]
        ),
    ],
)

out = os.path.join(here, "version_info.txt")
with open(out, "w", encoding="utf-8") as f:
    f.write(str(info))
print(f"版本信息已生成: {out}")
