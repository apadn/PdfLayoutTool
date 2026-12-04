"""生成 PdfLayoutTool 应用图标（现代极简风，多尺寸 .ico）。

设计：苹果风圆角渐变底（蓝→靛），中央一张白色页面，页面内一个蓝色
"适配框"（圆角框 + 四角对位标记），象征"等比缩放、居中适配画布"。
采用 1024px 超采样再降采样，保证每个尺寸都锐利、抗锯齿。
"""
import os
from PIL import Image, ImageDraw

SIZES = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
MASTER = 1024

# 渐变端色（苹果蓝 → 靛蓝）
C_TOP = (10, 132, 255)
C_BOTTOM = (88, 86, 214)
ACCENT = (10, 132, 255)


def _lerp(c1, c2, t):
    return tuple(int(round(c1[i] + (c2[i] - c1[i]) * t)) for i in range(3))


def _draw_master() -> Image.Image:
    s = MASTER
    canvas = Image.new("RGBA", (s, s), (0, 0, 0, 0))

    # 1) 竖向渐变
    grad = Image.new("RGB", (s, s))
    gd = ImageDraw.Draw(grad)
    for y in range(s):
        gd.line([(0, y), (s, y)], fill=_lerp(C_TOP, C_BOTTOM, y / (s - 1)))

    # 2) 圆角遮罩（squircle 感）
    mask = Image.new("L", (s, s), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        [0, 0, s - 1, s - 1], radius=int(s * 0.235), fill=255)
    canvas.paste(grad, (0, 0), mask)

    d = ImageDraw.Draw(canvas)

    # 3) 白色页面（圆角，略偏上，留出呼吸感）
    page = [int(s * 0.255), int(s * 0.175), int(s * 0.745), int(s * 0.825)]
    d.rounded_rectangle(page, radius=int(s * 0.055), fill=(255, 255, 255, 255))

    # 4) 页面内的蓝色适配框（圆角描边）
    inset = int(s * 0.095)
    f = [page[0] + inset, page[1] + inset, page[2] - inset, page[3] - inset]
    d.rounded_rectangle(f, radius=int(s * 0.032), outline=ACCENT + (255,),
                        width=int(s * 0.017))

    # 5) 四角对位标记（精致 L 形，增强"适配/对位"语义）
    arm = int(s * 0.058)      # 臂长
    th = int(s * 0.03)        # 线粗
    x0, y0, x1, y1 = f
    for (cx, cy, dx, dy) in [
        (x0, y0, 1, 1), (x1, y0, -1, 1),
        (x0, y1, 1, -1), (x1, y1, -1, -1),
    ]:
        # 水平臂
        hx0, hx1 = sorted([cx, cx + dx * arm])
        hy0, hy1 = sorted([cy - th // 2, cy + th // 2])
        d.rectangle([hx0, hy0, hx1, hy1], fill=ACCENT + (255,))
        # 垂直臂
        vx0, vx1 = sorted([cx - th // 2, cx + th // 2])
        vy0, vy1 = sorted([cy, cy + dy * arm])
        d.rectangle([vx0, vy0, vx1, vy1], fill=ACCENT + (255,))

    return canvas


def make_icon(out_path: str, preview_png: str = None) -> None:
    master = _draw_master()
    imgs = [master.resize(sz, Image.LANCZOS) for sz in SIZES]
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    imgs[-1].save(out_path, format="ICO", sizes=SIZES)
    print(f"图标已生成: {out_path}")
    if preview_png:
        # 大图预览 + 多尺寸条（浅灰底，检查小尺寸辨识度）
        big = master.resize((256, 256), Image.LANCZOS)
        strip = Image.new("RGBA", (256 + 3 * 64 + 40, 256), (245, 245, 247, 255))
        strip.paste(big, (0, 0), big)
        x = 256 + 20
        for sz in (16, 32, 48):
            ic = master.resize((sz, sz), Image.LANCZOS)
            strip.paste(ic, (x, 20), ic)
            x += sz + 16
        strip.save(preview_png)
        print(f"预览图已生成: {preview_png}")


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    make_icon(os.path.join(here, "assets", "app.ico"),
              os.path.join(here, "_test", "icon_preview.png"))
