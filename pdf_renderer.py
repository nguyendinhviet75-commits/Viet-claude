"""Render PDF pages to PNG images using PyMuPDF (pip-only, no poppler/system
dependency needed), and pick which pages to send to the extraction API.
"""

import fitz  # PyMuPDF

from config import FIRST_N_PAGES, LAST_N_PAGES, MAX_IMAGE_DIMENSION, SMALL_DOC_THRESHOLD


class PdfRenderError(Exception):
    pass


def render_pdf_to_images(pdf_path: str, max_dim: int = MAX_IMAGE_DIMENSION) -> list[bytes]:
    """Return a list of PNG-encoded page images, one per page, in page order."""
    try:
        doc = fitz.open(pdf_path)
    except Exception as exc:
        raise PdfRenderError(f"Khong the mo file PDF '{pdf_path}': {exc}") from exc

    if doc.is_encrypted:
        doc.close()
        raise PdfRenderError(
            f"File PDF '{pdf_path}' co mat khau bao ve. Vui long go mat khau roi thu lai."
        )

    if doc.page_count == 0:
        doc.close()
        raise PdfRenderError(f"File PDF '{pdf_path}' khong co trang nao.")

    images: list[bytes] = []
    try:
        for page in doc:
            rect = page.rect
            longest_edge = max(rect.width, rect.height)
            zoom = max_dim / longest_edge if longest_edge > 0 else 1.0
            matrix = fitz.Matrix(zoom, zoom)
            pix = page.get_pixmap(matrix=matrix)
            images.append(pix.tobytes("png"))
    finally:
        doc.close()

    return images


def select_pages(
    images: list[bytes],
    all_pages: bool = False,
    first_n: int = FIRST_N_PAGES,
    last_n: int = LAST_N_PAGES,
    small_doc_threshold: int = SMALL_DOC_THRESHOLD,
) -> list[tuple[int, bytes]]:
    """Return a list of (1-based page number, image bytes) to send to the API.

    For short documents (<= small_doc_threshold pages) or when all_pages is
    requested, every page is returned. Otherwise only the first_n and last_n
    pages are kept, since the static GCN fields live near the start and
    amendment dates live in a running table near the end - middle pages are
    typically maps/technical drawings carrying none of the target fields.
    """
    total = len(images)
    indices: list[int]
    if all_pages or total <= small_doc_threshold:
        indices = list(range(total))
    else:
        head = list(range(min(first_n, total)))
        tail = list(range(max(total - last_n, 0), total))
        indices = sorted(set(head) | set(tail))

    return [(i + 1, images[i]) for i in indices]
