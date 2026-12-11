import sys

import cv2
import numpy as np
import pymupdf
from huggingface_hub import snapshot_download

MODEL_REPO = "iapp/OpenThai2.2-OCR-Text-20261127"
MODEL_DIR = "OpenThai2.2-OCR-Text"

_ocr_engine = None


def get_ocr_engine(threads: int = 1):
    """Download and initialize the OCR model once, then reuse it."""
    global _ocr_engine
    if _ocr_engine is None:
        snapshot_download(MODEL_REPO, local_dir=MODEL_DIR)
        if MODEL_DIR not in sys.path:
            sys.path.insert(0, MODEL_DIR)

        from runtime.line_engine import LineOCR
        _ocr_engine = LineOCR(MODEL_DIR, threads=threads)

    return _ocr_engine


def read_pdf(pdf_path: str, dpi: int = 300, threads: int = 1) -> str:
    ocr = get_ocr_engine(threads=threads)
    all_pages_text = []

    with pymupdf.open(pdf_path) as doc:
        for page_num, page in enumerate(doc, start=1):
            pix = page.get_pixmap(dpi=dpi, colorspace=pymupdf.csRGB, alpha=False)
            img_rgb = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, 3)
            img_bgr = cv2.cvtColor(img_rgb, cv2.COLOR_RGB2BGR)

            result = ocr.read(img_bgr)
            page_text = result.get("text", "")
            all_pages_text.append(page_text)

            print(f"[{pdf_path}] Page {page_num}/{len(doc)} done")

    return "\n\n".join(all_pages_text)
