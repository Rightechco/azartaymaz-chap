from __future__ import annotations

import io
from typing import Any

import pymupdf
from PIL import Image


def analyze_artwork_bytes(filename: str, data: bytes) -> dict[str, Any]:
    """Inspect uploaded PDF or raster artwork for print pre-flight metrics."""
    lower = filename.lower()
    warnings: list[str] = []

    if lower.endswith(".pdf") or data.startswith(b"%PDF"):
        try:
            doc = pymupdf.open(stream=data, filetype="pdf")
            page_count = doc.page_count
            if page_count == 0:
                return {
                    "file_type": "PDF",
                    "page_count": 0,
                    "auto_passed": False,
                    "warnings": ["فایل PDF فاقد صفحه است."],
                }
            page = doc.load_page(0)
            rect = page.rect
            width_mm = round(rect.width * 25.4 / 72.0, 2)
            height_mm = round(rect.height * 25.4 / 72.0, 2)

            images = page.get_images(full=True)
            color_spaces: set[str] = set()
            min_dpi: float | None = None
            for img in images:
                xref = img[0]
                img_info = doc.extract_image(xref)
                cs = str(img_info.get("cs-name") or img_info.get("colorspace") or "")
                if cs:
                    color_spaces.add(cs)
                xres = img_info.get("xres") or 0
                yres = img_info.get("yres") or 0
                if xres and yres:
                    dpi_val = float(min(xres, yres))
                    min_dpi = dpi_val if min_dpi is None else min(min_dpi, dpi_val)

            if any("RGB" in cs.upper() for cs in color_spaces):
                warnings.append("تصویر با فضای رنگی RGB در فایل یافت شد؛ تبدیل به CMYK/Pantone الزامی است.")
            if min_dpi is not None and min_dpi < 300:
                warnings.append(f"رزولوشن تصویر ({min_dpi:.0f} DPI) کمتر از استاندارد چاپ ۳۰۰ DPI است.")

            doc.close()
            return {
                "file_type": "PDF",
                "page_count": page_count,
                "width_mm": width_mm,
                "height_mm": height_mm,
                "embedded_images_count": len(images),
                "min_dpi": min_dpi,
                "color_spaces": sorted(color_spaces),
                "auto_passed": len(warnings) == 0,
                "warnings": warnings,
            }
        except Exception as exc:
            return {
                "file_type": "PDF",
                "auto_passed": False,
                "warnings": [f"خطا در خواندن فایل PDF: {exc}"],
            }

    # Try raster image inspection (PNG, JPG, TIFF)
    try:
        with Image.open(io.BytesIO(data)) as img:
            dpi = img.info.get("dpi")
            min_dpi_val = float(min(dpi)) if isinstance(dpi, tuple) and len(dpi) >= 2 else None
            mode = img.mode
            if mode != "CMYK":
                warnings.append(f"مد رنگی فایل {mode} است؛ برای چاپ رول استاندارد CMYK توصیه می‌شود.")
            if min_dpi_val is not None and min_dpi_val < 300:
                warnings.append(f"رزولوشن فایل ({min_dpi_val:.0f} DPI) کمتر از ۳۰۰ DPI است.")
            return {
                "file_type": img.format or "IMAGE",
                "pixel_width": img.width,
                "pixel_height": img.height,
                "color_mode": mode,
                "min_dpi": min_dpi_val,
                "auto_passed": len(warnings) == 0,
                "warnings": warnings,
            }
    except Exception:
        return {
            "file_type": "UNKNOWN",
            "auto_passed": False,
            "warnings": ["فرمت فایل برای بررسی خودکار پشتیبانی نشد؛ نیاز به بازبینی دستی لیتوگرافی."],
        }
