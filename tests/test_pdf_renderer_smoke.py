import os
import sys

import fitz
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pdf_renderer import PdfRenderError, render_pdf_to_images, select_pages  # noqa: E402


def _make_pdf(path, n_pages):
    doc = fitz.open()
    for i in range(n_pages):
        page = doc.new_page()
        page.insert_text((50, 50), f"Page {i + 1}")
    doc.save(path)
    doc.close()


def test_render_pdf_to_images_returns_one_image_per_page(tmp_path):
    pdf_path = str(tmp_path / "sample.pdf")
    _make_pdf(pdf_path, 3)

    images = render_pdf_to_images(pdf_path)

    assert len(images) == 3
    for img in images:
        assert img[:8] == b"\x89PNG\r\n\x1a\n"  # PNG magic bytes


def test_select_pages_sends_all_for_short_document(tmp_path):
    pdf_path = str(tmp_path / "short.pdf")
    _make_pdf(pdf_path, 10)
    images = render_pdf_to_images(pdf_path)

    selected = select_pages(images)

    assert [num for num, _ in selected] == list(range(1, 11))


def test_select_pages_trims_middle_of_long_document(tmp_path):
    pdf_path = str(tmp_path / "long.pdf")
    _make_pdf(pdf_path, 40)
    images = render_pdf_to_images(pdf_path)

    selected = select_pages(images, first_n=6, last_n=6, small_doc_threshold=14)
    page_numbers = [num for num, _ in selected]

    assert page_numbers == [1, 2, 3, 4, 5, 6, 35, 36, 37, 38, 39, 40]


def test_select_pages_all_pages_flag_forces_everything(tmp_path):
    pdf_path = str(tmp_path / "long2.pdf")
    _make_pdf(pdf_path, 40)
    images = render_pdf_to_images(pdf_path)

    selected = select_pages(images, all_pages=True, first_n=6, last_n=6, small_doc_threshold=14)

    assert len(selected) == 40


def test_render_raises_on_missing_file(tmp_path):
    with pytest.raises(PdfRenderError):
        render_pdf_to_images(str(tmp_path / "does_not_exist.pdf"))


def test_render_raises_on_corrupt_pdf(tmp_path):
    pdf_path = str(tmp_path / "corrupt.pdf")
    with open(pdf_path, "wb") as f:
        f.write(b"not a real pdf")

    with pytest.raises(PdfRenderError):
        render_pdf_to_images(pdf_path)
