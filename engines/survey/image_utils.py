"""
图片处理工具：图片压缩、里程数值提取与照片路径解析
"""
import io
import os
from PIL import Image
import json, re


def extract_km_numeric(km_value) -> float:
    """从K值字符串中提取数值：'K10.5'/'31'/'K31' -> 数值部分"""
    if km_value is None:
        return 0.0
    try:
        match = re.search(r'[\d.]+', str(km_value))
        if match:
            return float(match.group())
    except Exception:
        pass
    return 0.0


def load_photo_paths(photo_paths_json) -> list:
    """加载照片路径列表（JSON数组或单路径字符串）"""
    if not photo_paths_json:
        return []
    s = str(photo_paths_json).strip()
    if not s:
        return []
    try:
        if s.startswith("["):
            v = json.loads(s)
            return [x for x in v if x] if isinstance(v, list) else []
        return [s]
    except Exception:
        try:
            import ast
            v = ast.literal_eval(s)
            return [x for x in v if x] if isinstance(v, list) else []
        except Exception:
            return []


def save_photo_paths(photo_paths: list) -> str:
    return json.dumps(photo_paths, ensure_ascii=False)


class ImageCompressor:
    """图片压缩器：≥500KB 时压缩到 500KB 以下"""
    MAX_SIZE = 500 * 1024

    @staticmethod
    def compress_image_if_needed(image_path: str) -> str:
        if not os.path.isfile(image_path):
            return image_path
        if os.path.getsize(image_path) < ImageCompressor.MAX_SIZE:
            return image_path
        try:
            img = Image.open(image_path)
            ext = os.path.splitext(image_path)[1]
            if ext.lower() in ('.jpg', '.jpeg'):
                quality = 85
                while quality > 10:
                    temp = image_path.replace(ext, f'_temp{ext}')
                    img.save(temp, quality=quality, optimize=True)
                    if os.path.getsize(temp) < ImageCompressor.MAX_SIZE:
                        os.replace(temp, image_path)
                        return image_path
                    quality -= 5
                    if os.path.exists(temp):
                        os.remove(temp)
            else:
                scale = 0.9
                while scale > 0.1:
                    temp_img = img.copy()
                    new_size = (int(temp_img.width * scale), int(temp_img.height * scale))
                    temp_img = temp_img.resize(new_size, Image.Resampling.LANCZOS)
                    temp = image_path.replace(ext, f'_temp{ext}')
                    temp_img.save(temp, optimize=True)
                    if os.path.getsize(temp) < ImageCompressor.MAX_SIZE:
                        os.replace(temp, image_path)
                        return image_path
                    scale -= 0.1
                    if os.path.exists(temp):
                        os.remove(temp)
            return image_path
        except Exception as e:
            print("图片压缩出错:", e)
            return image_path


# 报告水印图，预览/PDF/Word 共用

_WATERMARK_ALPHA = 26            # 文字 alpha（26/255≈10%，半透明淡蓝）
_WATERMARK_COLOR = (0, 90, 200)  # 淡蓝 rgba(b,c) 中的 RGB（与预览 rgba(0,90,200,.06) 同色系）
_FONT_CANDIDATES = [
    r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\msyhbd.ttc",
    r"C:\Windows\Fonts\simhei.ttf", r"C:\Windows\Fonts\simsun.ttc",
    r"C:\Windows\Fonts\arial.ttf",
]


def _pick_font(size):
    from PIL import ImageFont
    for fp in _FONT_CANDIDATES:
        try:
            return ImageFont.truetype(fp, size)
        except Exception:
            continue
    return ImageFont.load_default()


def build_watermark_png(text="", size=(794, 1123)):
    """生成一张整页大小的斜向淡蓝色水印 PNG（透明底），供预览/PDF/Word 复用"""
    from PIL import Image, ImageDraw
    W, H = size
    page = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if not text:
        return page.tobytes()
    font = _pick_font(72)
    bbox = font.getbbox(text)
    tw = (bbox[2] - bbox[0]) + 40
    th = (bbox[3] - bbox[1]) + 40
    txt = Image.new("RGBA", (max(tw, 10), max(th, 10)), (0, 0, 0, 0))
    d = ImageDraw.Draw(txt)
    d.text((20 - bbox[0], 20 - bbox[1]), text, font=font,
           fill=_WATERMARK_COLOR + (_WATERMARK_ALPHA,))
    rot = txt.rotate(32, expand=True, resample=Image.BICUBIC)
    rw, rh = rot.size
    y = -rh
    row = 0
    step_x = rw + 180
    step_y = rh + 220
    while y < H:
        x = -rw + (row * 240) % (rw + 260)
        xx = x
        while xx < W:
            page.alpha_composite(rot, (int(xx), int(y)))
            xx += step_x
        y += step_y
        row += 1
    buf = io.BytesIO()
    page.save(buf, format="PNG")
    return buf.getvalue()


def ensure_watermark_file(path, text=""):
    """确保水印图已生成并缓存在 path；返回 path 或 None"""
    if os.path.isfile(path):
        return path
    try:
        data = build_watermark_png(text)
        with open(path, "wb") as f:
            f.write(data)
        return path if os.path.isfile(path) else None
    except Exception as e:
        print("水印图生成失败:", e)
        return None