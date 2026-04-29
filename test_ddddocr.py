"""ddddocr验证码识别测试 - 优化版"""
import ddddocr
import re
import os
import time
from pathlib import Path
from collections import Counter

import cv2
import numpy as np


def cv_preprocess(img_bytes: bytes, mode: str = "default") -> bytes:
    """OpenCV预处理"""
    nparr = np.frombuffer(img_bytes, np.uint8)
    img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

    if mode == "erode":
        h, w = img.shape[:2]
        img = cv2.resize(img, (w * 2, h * 2), interpolation=cv2.INTER_CUBIC)
        kernel = np.ones((2, 2), np.uint8)
        img = cv2.erode(img, kernel, iterations=1)
    elif mode == "denoise":
        img = cv2.fastNlMeansDenoisingColored(img, None, 10, 10, 7, 21)
    elif mode == "thresh":
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        img = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                     cv2.THRESH_BINARY_INV, 11, 2)
        img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    elif mode == "channel_otsu":
        img = channel_processing(img)
    elif mode == "crop":
        img = crop_captcha(img)
    elif mode == "transparent":
        img = make_transparent(img)
    elif mode == "crop_channel":
        img = crop_captcha(img)
        img = channel_processing(img)
    elif mode == "crop_transparent":
        img = crop_captcha(img)
        img = make_transparent(img)
    elif mode == "crop_channel_trans":
        img = crop_captcha(img)
        img = channel_processing(img)
        img = make_transparent(img)
    elif mode == "channel_all":
        img = channel_all(img)
    elif mode == "scale":
        img = scale_preprocess(img)
    elif mode == "crop_scale":
        img = crop_captcha(img)
        img = scale_preprocess(img)
    elif mode == "channel_all_scale":
        img = channel_all(img)
        h, w = img.shape[:2]
        img = cv2.resize(img, (w * 3, h * 3), interpolation=cv2.INTER_CUBIC)

    _, buf = cv2.imencode(".png", img)
    return buf.tobytes()


def channel_processing(img):
    """多通道分离 + Otsu阈值：选对比度最高的通道做直方图均衡化+二值化"""
    channels = cv2.split(img)
    best_score = -1
    best_ch = channels[0]

    for ch in channels:
        score = cv2.Laplacian(ch, cv2.CV_64F).var()
        if score > best_score:
            best_score = score
            best_ch = ch

    eq = cv2.equalizeHist(best_ch)
    _, binary = cv2.threshold(eq, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    return cv2.cvtColor(binary, cv2.COLOR_GRAY2BGR)


def channel_all(img):
    """所有通道都做Otsu二值化，返回三通道中效果最好的"""
    channels = cv2.split(img)
    best_result = None
    best_score = -1

    for ch in channels:
        eq = cv2.equalizeHist(ch)
        _, binary = cv2.threshold(eq, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        score = cv2.Laplacian(binary, cv2.CV_64F).var()
        if score > best_score:
            best_score = score
            best_result = binary

    return cv2.cvtColor(best_result, cv2.COLOR_GRAY2BGR)


def scale_preprocess(img, scale=3):
    """放大 + 形态学操作去干扰线"""
    h, w = img.shape[:2]
    img = cv2.resize(img, (w * scale, h * scale), interpolation=cv2.INTER_CUBIC)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

    # 水平膨胀连接断裂字符
    kernel_h = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 1))
    binary = cv2.dilate(binary, kernel_h, iterations=1)
    # 去孤立噪点
    kernel_clean = np.ones((2, 2), np.uint8)
    binary = cv2.morphologyEx(binary, cv2.MORPH_OPEN, kernel_clean)

    return cv2.cvtColor(binary, cv2.COLOR_GRAY2BGR)


def crop_captcha(img):
    """裁剪到关键区域：去除边缘干扰"""
    h, w = img.shape[:2]
    top = int(h * 0.1)
    bottom = int(h * 0.85)
    left = int(w * 0.05)
    right = int(w * 0.95)
    return img[top:bottom, left:right]


def make_transparent(img, threshold: int = 30):
    """像素透明化：采样四角作为背景色，相近像素变透明"""
    if img.shape[2] == 3:
        img = cv2.cvtColor(img, cv2.COLOR_BGR2BGRA)

    h, w = img.shape[:2]
    corners = [
        img[2, 2, :3], img[2, w - 3, :3],
        img[h - 3, 2, :3], img[h - 3, w - 3, :3],
    ]
    bg_color = np.mean(corners, axis=0)

    diff = np.abs(img[:, :, :3].astype(np.float32) - bg_color.astype(np.float32))
    mask = np.sum(diff, axis=2) < threshold

    result = img.copy()
    result[mask, 3] = 0
    return result


def decode_rgba(img_bytes: bytes):
    """解码为RGBA，优先保留透明通道"""
    nparr = np.frombuffer(img_bytes, np.uint8)
    img = cv2.imdecode(nparr, cv2.IMREAD_UNCHANGED)

    if img is None:
        raise ValueError("图片解码失败")

    if img.ndim == 2:
        return cv2.cvtColor(img, cv2.COLOR_GRAY2RGBA)
    if img.shape[2] == 4:
        return cv2.cvtColor(img, cv2.COLOR_BGRA2RGBA)
    return cv2.cvtColor(img, cv2.COLOR_BGR2RGBA)


class CaptchaSolver:
    def __init__(self):
        self.ocr = ddddocr.DdddOcr(show_ad=False, beta=True)
        self.ocr_default = ddddocr.DdddOcr(show_ad=False)

    def solve(self, image_path: str, preprocess: str = None) -> tuple:
        t0 = time.time()
        with open(image_path, "rb") as f:
            img_bytes = f.read()

        if preprocess:
            img_bytes = cv_preprocess(img_bytes, preprocess)

        math_result = None
        if preprocess is None:
            math_result = self._solve_math_captcha(img_bytes)

        # beta模型
        raw_beta = self.ocr.classification(img_bytes)
        # 默认模型
        raw_default = self.ocr_default.classification(img_bytes)

        elapsed = time.time() - t0

        # 对两个模型的结果做后处理
        result_beta = self._postprocess(raw_beta)
        result_default = self._postprocess(raw_default)

        if math_result is not None:
            result = math_result
        elif result_beta.lower() == result_default.lower():
            # 如果两个模型一致，优先使用
            result = result_beta
        else:
            # 不一致时都返回，让调用方决定
            result = result_beta
            # 但记录两个结果供分析

        return result, raw_beta, raw_default, elapsed

    def _postprocess(self, raw: str) -> str:
        stripped = re.sub(r'[+\-xX*=?]', '', raw)
        if stripped.isdigit() and any(op in raw for op in ["+", "-", "x", "*", "X"]):
            return self._calculate(raw)
        return raw

    def _calculate(self, formula: str) -> str:
        try:
            f = formula.replace("x", "*").replace("X", "*").replace("=", "").replace("?", "")
            f = f.replace("I", "1").replace("l", "1").replace("O", "0")
            f = "".join(re.findall(r"[\d+\-*/]", f))
            if not f:
                return formula
            return str(int(eval(f)))
        except Exception:
            return formula

    def _solve_math_captcha(self, img_bytes: bytes):
        """算式验证码专用链路：按颜色分层后做连通域分割"""
        try:
            components = self._extract_color_components(img_bytes)
            equal_x = self._detect_equal_x(components)
            if equal_x is None:
                return None

            components = [item for item in components if item["x"] < equal_x - 2]
            if not components:
                return None

            groups = self._group_components(components)
            tokens = []
            for group in groups:
                main = max(group, key=lambda item: (item["area"], item["h"]))
                digit = self._classify_math_digit(main)
                if digit is not None:
                    tokens.append(digit)
                    continue

                operator = self._classify_math_operator(main)
                if operator is not None:
                    tokens.append(operator)

            formula = "".join(tokens)
            if not re.fullmatch(r"\d+[+\-x]\d+", formula):
                return None

            return self._calculate(formula)
        except Exception:
            return None

    def _extract_color_components(self, img_bytes: bytes):
        img = decode_rgba(img_bytes)
        alpha = img[:, :, 3]
        if not np.any(alpha > 0):
            return []

        rgb = img[:, :, :3]
        pixels = rgb[alpha > 0].reshape(-1, 3).astype(np.float32)
        unique_colors = len(np.unique(pixels, axis=0))
        cluster_count = max(2, min(6, unique_colors))
        criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.2)
        _, labels, _ = cv2.kmeans(
            pixels,
            cluster_count,
            None,
            criteria,
            10,
            cv2.KMEANS_PP_CENTERS,
        )

        cluster_map = np.full(alpha.shape, -1, dtype=np.int32)
        cluster_map[alpha > 0] = labels.flatten()

        components = []
        for cluster_id in range(cluster_count):
            mask = (cluster_map == cluster_id).astype(np.uint8) * 255
            count, component_map, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
            for index in range(1, count):
                x, y, w, h, area = stats[index]
                if area < 12:
                    continue
                sub_mask = (component_map[y:y + h, x:x + w] == index).astype(np.uint8) * 255
                components.append({
                    "x": int(x),
                    "y": int(y),
                    "w": int(w),
                    "h": int(h),
                    "area": int(area),
                    "mask": sub_mask,
                })

        return sorted(components, key=lambda item: item["x"])

    def _detect_equal_x(self, components):
        bars = [item for item in components if item["h"] <= 6 and item["w"] >= 12]
        for index, first in enumerate(bars):
            for second in bars[index + 1:]:
                if abs(first["x"] - second["x"]) > 3:
                    continue
                if abs(first["w"] - second["w"]) > 6:
                    continue
                if 2 <= abs(first["y"] - second["y"]) <= 10:
                    return min(first["x"], second["x"])
        return None

    def _group_components(self, components):
        groups = []
        for item in components:
            if not groups:
                groups.append([item])
                continue

            right_edge = max(part["x"] + part["w"] for part in groups[-1])
            if item["x"] < right_edge - 2:
                groups[-1].append(item)
            else:
                groups.append([item])
        return groups

    def _mask_to_bytes(self, mask):
        h, w = mask.shape[:2]
        scale = max(1, 60 // max(h, w))
        scaled = cv2.resize(mask, (w * scale, h * scale), interpolation=cv2.INTER_NEAREST)
        canvas = np.ones((64, 64), dtype=np.uint8) * 255
        top = (64 - scaled.shape[0]) // 2
        left = (64 - scaled.shape[1]) // 2
        canvas[top:top + scaled.shape[0], left:left + scaled.shape[1]] = 255 - scaled
        image = cv2.cvtColor(canvas, cv2.COLOR_GRAY2BGR)
        _, buf = cv2.imencode(".png", image)
        return buf.tobytes()

    def _classify_math_digit(self, component):
        img_bytes = self._mask_to_bytes(component["mask"])
        for raw in (self.ocr.classification(img_bytes), self.ocr_default.classification(img_bytes)):
            digits = "".join(ch for ch in raw if ch.isdigit())
            if len(digits) == 1:
                return digits
            if len(digits) > 1:
                return digits[0]
        return None

    def _classify_math_operator(self, component):
        img_bytes = self._mask_to_bytes(component["mask"])
        raw = f"{self.ocr.classification(img_bytes)}{self.ocr_default.classification(img_bytes)}".lower()
        if "x" in raw or "*" in raw:
            return "x"
        if component["h"] <= 6 and component["w"] >= 12:
            return "-"

        ratio = component["w"] / max(component["h"], 1)
        fill = component["area"] / max(component["w"] * component["h"], 1)
        if 0.6 <= ratio <= 1.6 and fill >= 0.35:
            return "+"
        return None


def test_all_strategies(solver: CaptchaSolver, dir_path: str, label: str):
    """测试多种预处理策略 + 投票"""
    print(f"\n{'='*70}")
    print(f"测试目录: {label} ({dir_path})")
    print(f"{'='*70}")

    files = sorted(Path(dir_path).iterdir())
    total = 0
    correct = 0
    final_correct = 0

    for f in files:
        if not f.is_file() or f.suffix.lower() not in (".png", ".jpg", ".jpeg"):
            continue

        expected = f.stem
        final_result, _, _, _ = solver.solve(str(f))

        # 多策略识别
        strategies = [
            ("原图+beta", None),
            ("crop+beta", "crop"),
            ("channel_otsu+beta", "channel_otsu"),
            ("channel_all+beta", "channel_all"),
            ("scale+beta", "scale"),
            ("原图+default", None),
        ]

        all_results = []
        detail_lines = []

        with open(f, "rb") as fh:
            img_bytes = fh.read()

        for name, preprocess in strategies:
            if "default" in name:
                # 用默认模型
                if preprocess:
                    processed = cv_preprocess(img_bytes, preprocess)
                else:
                    processed = img_bytes
                raw = solver.ocr_default.classification(processed)
                result = solver._postprocess(raw)
            else:
                if preprocess:
                    processed = cv_preprocess(img_bytes, preprocess)
                else:
                    processed = img_bytes
                raw = solver.ocr.classification(processed)
                result = solver._postprocess(raw)

            all_results.append(result.lower())
            ok = "OK" if result.lower() == expected.lower() else "  "
            calc = f" (raw:{raw})" if result != raw else ""
            detail_lines.append(f"    {ok} {name:20s} → {result}{calc}")

        # 投票
        counter = Counter(all_results)
        voted = counter.most_common(1)[0][0]
        voted_ok = "OK" if voted == expected.lower() else "FAIL"

        total += 1
        if final_result.lower() == expected.lower():
            final_correct += 1
        if any(r == expected.lower() for r in all_results):
            correct += 1

        print(f"\n  [{expected}] (文件: {f.name})")
        final_ok = "OK" if final_result.lower() == expected.lower() else "FAIL"
        print(f"    最终识别: {final_result} [{final_ok}]")
        for line in detail_lines:
            print(line)
        print(f"    投票结果: {voted} [{voted_ok}]  (各策略结果: {dict(counter)})")

    print(f"\n--- {label} 汇总: 最终识别正确 {final_correct}/{total}，至少1次正确 {correct}/{total} ---")


def main():
    solver = CaptchaSolver()
    base_dir = os.path.dirname(os.path.abspath(__file__))

    test_cap = os.path.join(base_dir, "test_cap")
    test_login = os.path.join(base_dir, "test_login")

    if os.path.isdir(test_cap):
        test_all_strategies(solver, test_cap, "保护验证码")
    if os.path.isdir(test_login):
        test_all_strategies(solver, test_login, "登录验证码")


if __name__ == "__main__":
    main()
