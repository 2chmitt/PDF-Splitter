from __future__ import annotations

from dataclasses import dataclass

import fitz

from .models import CompressionMode


@dataclass(frozen=True)
class RasterProfile:
    dpis: tuple[int, ...]
    qualities: tuple[int, ...]


PROFILES = {
    CompressionMode.BALANCED: RasterProfile((180, 165, 150), (82, 78, 75)),
    CompressionMode.STRONG: RasterProfile((130, 115, 100), (68, 62, 55)),
}


def save_lossless(document: fitz.Document, destination: str, remove_metadata: bool) -> None:
    if remove_metadata:
        document.set_metadata({})
    kwargs = dict(garbage=4, deflate=True, clean=True)
    # use_objstms existe nas versões atuais; fallback mantém compatibilidade estável.
    try:
        document.save(destination, use_objstms=1, **kwargs)
    except TypeError:
        document.save(destination, **kwargs)


def rasterize_page(source: fitz.Document, page_number: int, dpi: int, quality: int) -> fitz.Document:
    page = source.load_page(page_number)
    pixmap = page.get_pixmap(dpi=dpi, alpha=False, colorspace=fitz.csRGB)
    image = pixmap.tobytes("jpeg", jpg_quality=quality)
    result = fitz.open()
    output_page = result.new_page(width=page.rect.width, height=page.rect.height)
    output_page.insert_image(output_page.rect, stream=image)
    return result
