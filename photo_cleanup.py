# -*- coding: utf-8 -*-
"""照片一键修图（通用规则脚本，规则与个人参数分离）：
旋转 → 纸张四角拉正 → 裁净布纹 → 光线均衡 → 白平衡 → 字迹增强 → 可选打卡角标。
所有个人参数（旋转角、日期、角标风格、输出路径）由命令行传入，不写死在代码里。
默认角标为 blue_sticker（示例默认预设），使用者可通过 --badge-style 改成自己的。
"""
import argparse
import datetime
import os
import sys
import cv2
import numpy as np
from PIL import Image, ImageEnhance, ImageFilter, ImageDraw, ImageFont


def order_points(pts):
    """按 左上、右上、右下、左下 排序四点"""
    rect = np.zeros((4, 2), dtype=np.float32)
    s = pts.sum(axis=1)
    rect[0] = pts[np.argmin(s)]
    rect[2] = pts[np.argmax(s)]
    diff = np.diff(pts, axis=1)
    rect[1] = pts[np.argmin(diff)]
    rect[3] = pts[np.argmax(diff)]
    return rect


def find_paper_corners(img):
    """优先用亮度分割找白纸四边形（纸亮背景暗时最稳），失败退回边缘检测"""
    h, w = img.shape[:2]
    scale = 1000.0 / max(h, w)
    small = cv2.resize(img, (int(w * scale), int(h * scale)))
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)

    def check_quad(approx, area):
        if len(approx) != 4:
            return None
        if area < 0.25 * small.shape[0] * small.shape[1]:
            return None
        quad = approx.reshape(4, 2).astype(np.float32)
        rect = order_points(quad)
        e1 = np.linalg.norm(rect[1] - rect[0])
        e2 = np.linalg.norm(rect[2] - rect[1])
        ratio = max(e1, e2) / max(min(e1, e2), 1)
        if ratio > 2.2:
            return None
        return rect / scale

    # 方法1：Otsu 亮度分割 + 闭运算补字迹空洞
    _, th = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    th = cv2.morphologyEx(th, cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))
    cs, _ = cv2.findContours(th, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cs = sorted(cs, key=cv2.contourArea, reverse=True)
    for c in cs[:5]:
        area = cv2.contourArea(c)
        peri = cv2.arcLength(c, True)
        approx = cv2.approxPolyDP(c, 0.015 * peri, True)
        res = check_quad(approx, area)
        if res is not None:
            return res

    # 方法2：Canny 边缘检测
    blur = cv2.GaussianBlur(gray, (5, 5), 0)
    edges = cv2.Canny(blur, 25, 80)
    contours, _ = cv2.findContours(edges, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    best, best_area = None, 0
    for c in contours:
        area = cv2.contourArea(c)
        if area < 0.25 * small.shape[0] * small.shape[1]:
            continue
        peri = cv2.arcLength(c, True)
        approx = cv2.approxPolyDP(c, 0.02 * peri, True)
        res = check_quad(approx, area)
        if res is not None and area > best_area:
            best_area, best = area, res
    return best


def perspective_crop(img, corners, margin=6):
    """按四角透视拉正并裁净；margin 为向内收的像素，避免带入边缘布纹"""
    tl, tr, br, bl = corners
    # 向内收一点点，去掉纸张毛边
    center = corners.mean(axis=0)
    corners_in = center + (corners - center) * (1 - margin / max(
        np.linalg.norm(tr - tl), np.linalg.norm(bl - tl), 1))
    tl, tr, br, bl = corners_in
    width_a = np.linalg.norm(br - bl)
    width_b = np.linalg.norm(tr - tl)
    max_w = int(max(width_a, width_b))
    height_a = np.linalg.norm(tr - br)
    height_b = np.linalg.norm(tl - bl)
    max_h = int(max(height_a, height_b))
    dst = np.array([[0, 0], [max_w - 1, 0], [max_w - 1, max_h - 1], [0, max_h - 1]],
                   dtype=np.float32)
    M = cv2.getPerspectiveTransform(corners_in.astype(np.float32), dst)
    return cv2.warpPerspective(img, M, (max_w, max_h), flags=cv2.INTER_CUBIC)


def imread_u8(path):
    """兼容中文路径读取"""
    data = np.fromfile(path, dtype=np.uint8)
    return cv2.imdecode(data, cv2.IMREAD_COLOR)


def imwrite_u8(path, bgr, quality=95):
    """兼容中文路径写出"""
    ok, buf = cv2.imencode(".jpg", bgr, [int(cv2.IMWRITE_JPEG_QUALITY), quality])
    if ok:
        buf.tofile(path)
    return ok


def even_illumination(bgr, strength=0.9, wb=True):
    """修正拍照光线不均：大尺度照度场归一化 + 轻度CLAHE + 纸面白平衡
    保留笔迹与纸张纹理，把暗角/暗区提亮、亮区压匀，不靠全局提亮硬拉。
    """
    h, w = bgr.shape[:2]
    lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
    L, A, B = cv2.split(lab)

    # 1) 估计缓慢变化的照度场（sigma 取短边约 5%，覆盖光斑尺度）
    sigma = max(30.0, min(h, w) * 0.055)
    illum = cv2.GaussianBlur(L, (0, 0), sigma)
    ref = float(np.percentile(illum, 82))  # 以较亮区域为基准，暗区自然补光
    gain = np.clip(ref / np.maximum(illum, 30.0), 0.78, 1.60)
    gain = 1.0 + (gain - 1.0) * strength
    gain = cv2.GaussianBlur(gain, (0, 0), 12)  # 增益平滑，避免局部光斑边界
    L2 = np.clip(L * gain, 0, 255).astype(np.uint8)

    # 2) 轻度局部对比增强，找回暗区笔迹
    L2 = cv2.createCLAHE(clipLimit=1.15, tileGridSize=(8, 8)).apply(L2)

    out = cv2.cvtColor(cv2.merge([L2, A.astype(np.uint8), B.astype(np.uint8)]), cv2.COLOR_LAB2BGR)

    # 3) 白平衡：以纸面高亮低饱和像素为白参考，去掉暖黄/偏色
    if wb:
        gray = cv2.cvtColor(out, cv2.COLOR_BGR2GRAY)
        mx = out.max(axis=2).astype(np.float32)
        mn = out.min(axis=2).astype(np.float32)
        mask = (gray > 165) & ((mx - mn) < 38)
        if mask.sum() > 1000:
            means = out[mask].astype(np.float32).mean(axis=0)  # B G R
            target = float(means.mean())
            # 保留一丝自然纸感暖调，不做到纯冷白
            goals = np.array([target - 3.0, target, target + 3.0], dtype=np.float32)
            k = np.clip(goals / np.maximum(means, 1.0), 0.88, 1.16)
            out = np.clip(out.astype(np.float32) * k, 0, 255).astype(np.uint8)
    return out


def enhance_handwriting(pil_img, brightness=1.06, contrast=1.12, sharpness=1.22, saturation=0.94):
    """提亮+增对比+轻锐化，让手写墨迹更清楚，纸色更干净"""
    im = ImageEnhance.Brightness(pil_img).enhance(brightness)
    im = ImageEnhance.Contrast(im).enhance(contrast)
    im = ImageEnhance.Sharpness(im).enhance(sharpness)
    im = ImageEnhance.Color(im).enhance(saturation)
    return im


BADGE_STYLES = {
    # 配色类（渐变胶囊）：(起始色RGBA, 结束色RGBA, 文字色RGBA, 描边色RGBA)
    "orange": ((255, 138, 28, 238), (232, 74, 47, 238), (255, 255, 255, 255), (255, 255, 255, 110)),
    "blue":   ((30, 136, 240, 242), (18, 76, 196, 242), (255, 255, 255, 255), (255, 255, 255, 130)),
    "green":  ((16, 150, 110, 235), (13, 110, 92, 235), (255, 255, 255, 255), (255, 255, 255, 110)),
    "slate":  ((20, 24, 38, 165), (20, 24, 38, 165), (255, 255, 255, 235), (255, 255, 255, 90)),
}

# 风格类（形态/质感不同，可复用）
BADGE_VARIANTS = ["blue", "blue_sticker", "orange", "outline", "sticker", "duo", "green", "slate"]
BADGE_DESC = {
    "blue":         "希望蓝渐变胶囊 · 宝蓝转深蓝，沉稳醒目",
    "blue_sticker": "希望蓝贴纸对勾款 · 蓝色+白色✓圆标+投影",
    "orange":  "橙红渐变胶囊 · 主推基准",
    "outline": "轻透描边款 · 白底橙框橙字，不遮纸面",
    "sticker": "贴纸徽章款 · 渐变+白色对勾圆标+投影",
    "duo":     "撞色标签款 · 玫红转暖橙+EN方块",
    "green":   "墨绿渐变胶囊",
    "slate":   "原深灰胶囊",
}


def _horizontal_gradient(w, h, c1, c2):
    g = Image.new("RGBA", (w, h))
    gd = ImageDraw.Draw(g)
    for x in range(w):
        t = x / max(w - 1, 1)
        gd.line([(x, 0), (x, h)], fill=tuple(int(c1[i] * (1 - t) + c2[i] * t) for i in range(4)))
    return g


def _rounded_mask(w, h, radius):
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=255)
    return m


def add_badge(pil_img, label="ENGLISH PRACTICE", date_str="", style="blue_sticker"):
    """右下角打卡角标；style 可选配色类或风格类（outline/sticker/duo）"""
    im = pil_img.convert("RGBA")
    w, h = im.size
    fs = max(18, int(w * 0.022))
    try:
        font = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", fs)
        small_font = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", int(fs * 0.62))
    except Exception:
        font = small_font = ImageFont.load_default()

    text = label + ("  ·  " + date_str if date_str else "")
    box = ImageDraw.Draw(Image.new("RGBA", (1, 1))).textbbox((0, 0), text, font=font)
    tw, th = box[2] - box[0], box[3] - box[1]
    pad_x, pad_y = int(fs * 0.85), int(fs * 0.5)
    radius = int(fs * 0.55)
    left_extra = {"outline": int(fs * 1.5), "sticker": int(fs * 1.6),
                  "blue_sticker": int(fs * 1.6), "duo": int(fs * 1.9)}.get(style, 0)
    gap = int(fs * 0.2) if left_extra else 0
    margin = int(w * (0.018 if style in ("sticker", "blue_sticker") else 0.025))
    bw = left_extra + gap + tw + pad_x * 2
    bh = th + pad_y * 2
    x1, y1 = w - bw - margin, h - bh - margin
    x2, y2 = x1 + bw, y1 + bh
    tx = x1 + left_extra + gap + pad_x
    ty = y1 + pad_y - box[1]

    overlay = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)

    if style == "outline":
        # 轻透描边：白底 + 橙红粗边 + 橙红圆点 + 橙红字
        d.rounded_rectangle([x1, y1, x2, y2], radius=radius,
                            fill=(255, 255, 255, 228), outline=(238, 92, 38, 245),
                            width=max(3, int(fs * 0.14)))
        cx, cy, r = x1 + left_extra // 2, (y1 + y2) // 2, int(fs * 0.28)
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(238, 92, 38, 245))
        d.text((tx, ty), text, font=font, fill=(192, 56, 20, 255))

    elif style in ("sticker", "blue_sticker"):
        # 贴纸徽章：柔和投影 + 渐变 + 白色对勾圆标（橙红 / 希望蓝两色系）
        is_blue = style == "blue_sticker"
        c1, c2 = ((38, 142, 240, 246), (20, 78, 196, 246)) if is_blue else \
                 ((255, 132, 32, 246), (230, 62, 48, 246))
        shadow = (12, 28, 68, 60) if is_blue else (15, 20, 30, 65)
        check_col = (18, 88, 210, 255) if is_blue else (232, 78, 42, 255)
        sh = int(fs * 0.22)
        d.rounded_rectangle([x1, y1 + sh, x2, y2 + sh], radius=radius, fill=shadow)
        overlay.paste(_horizontal_gradient(bw, bh, c1, c2),
                      (x1, y1), _rounded_mask(bw, bh, radius))
        d = ImageDraw.Draw(overlay)
        d.rounded_rectangle([x1, y1, x2, y2], radius=radius, outline=(255, 255, 255, 145), width=2)
        cx, cy, r = x1 + left_extra // 2, (y1 + y2) // 2, int(fs * 0.50)
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(255, 255, 255, 248))
        d.line([(cx - r * 0.40, cy + r * 0.02), (cx - r * 0.08, cy + r * 0.34),
                (cx + r * 0.44, cy - r * 0.32)],
               fill=check_col, width=max(3, int(fs * 0.13)), joint="curve")
        d.text((tx, ty), text, font=font, fill=(255, 255, 255, 255))

    elif style == "duo":
        # 撞色标签：玫红→暖橙 + 白色 EN 小方块 + 白字
        overlay.paste(_horizontal_gradient(bw, bh, (226, 52, 112, 242), (255, 148, 28, 242)),
                      (x1, y1), _rounded_mask(bw, bh, radius))
        d = ImageDraw.Draw(overlay)
        d.rounded_rectangle([x1, y1, x2, y2], radius=radius, outline=(255, 255, 255, 135), width=2)
        sq = int(fs * 1.18)
        sx1, sy1 = x1 + int(fs * 0.42), (y1 + y2 - sq) // 2
        d.rounded_rectangle([sx1, sy1, sx1 + sq, sy1 + sq],
                            radius=int(sq * 0.24), fill=(255, 255, 255, 238))
        eb = d.textbbox((0, 0), "EN", font=small_font)
        d.text((sx1 + (sq - (eb[2] - eb[0])) / 2, sy1 + (sq - (eb[3] - eb[1])) / 2 - eb[1]),
               "EN", font=small_font, fill=(214, 54, 104, 255))
        d.text((tx, ty), text, font=font, fill=(255, 255, 255, 255))

    else:
        # 渐变胶囊（配色类）
        c1, c2, fg, edge = BADGE_STYLES.get(style, BADGE_STYLES["orange"])
        overlay.paste(_horizontal_gradient(bw, bh, c1, c2),
                      (x1, y1), _rounded_mask(bw, bh, radius))
        d = ImageDraw.Draw(overlay)
        d.rounded_rectangle([x1, y1, x2, y2], radius=radius, outline=edge, width=2)
        d.text((x1 + pad_x, ty), text, font=font, fill=fg)

    return Image.alpha_composite(im, overlay).convert("RGB")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input", help="原图路径")
    ap.add_argument("output", help="成品路径")
    ap.add_argument("--rotate", type=int, default=90, help="逆时针旋转角度(90/180/270)，0则不转")
    ap.add_argument("--badge", action="store_true", help="是否加打卡角标")
    ap.add_argument("--date", default="TODAY", help="角标日期，默认当天 YYYY-MM-DD；传空字符串则不加日期")
    ap.add_argument("--badge-style", default="blue_sticker", choices=BADGE_VARIANTS,
                    help="角标风格/配色（默认希望蓝贴纸对勾款：宝蓝→深蓝渐变+白色对勾，寓意希望与完成）")
    ap.add_argument("--even-light", action="store_true", help="修正拍照光线不均（照度场归一化）")
    ap.add_argument("--raw", action="store_true", help="另存拉正未增强版用于对比")
    ap.add_argument("--no-crop", action="store_true", help="跳过旋转/纸张校正，直接处理输入图")
    a = ap.parse_args()

    bgr = imread_u8(a.input)
    if bgr is None:
        raise SystemExit("读不了图片: " + a.input)
    if a.rotate and not a.no_crop:
        k = (a.rotate // 90) % 4
        if k:
            bgr = np.rot90(bgr, k).copy()

    if a.no_crop:
        straight = bgr
    else:
        corners = find_paper_corners(bgr)
        if corners is not None:
            print("检测到纸张四角:", np.round(corners).astype(int).tolist())
            straight = perspective_crop(bgr, corners, margin=32)
        else:
            print("未检出纸张四边形，改用直裁")
            straight = bgr

    pil = Image.fromarray(cv2.cvtColor(straight, cv2.COLOR_BGR2RGB))
    if a.raw:
        raw_path = os.path.splitext(a.output)[0] + "_拉正原色.jpg"
        pil.save(raw_path, quality=95)
        print("拉正原色版:", raw_path)
    if a.even_light:
        straight = even_illumination(straight)
        pil = Image.fromarray(cv2.cvtColor(straight, cv2.COLOR_BGR2RGB))
    out = enhance_handwriting(pil)
    if a.badge:
        date_str = datetime.date.today().isoformat() if a.date == "TODAY" else a.date
        out = add_badge(out, date_str=date_str, style=a.badge_style)
    out.save(a.output, quality=95)
    print("成品:", a.output, "| 尺寸:", out.size)
    # 缩略预览
    t = out.copy()
    t.thumbnail((700, 1000))
    t.save(os.path.splitext(a.output)[0] + "_预览.jpg", quality=85)


if __name__ == "__main__":
    main()
