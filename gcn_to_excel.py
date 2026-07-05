#!/usr/bin/env python3
"""Trich xuat du lieu tu Giay chung nhan quyen su dung dat (GCN) dang PDF scan,
dien vao mot ban sao cua file Excel mau.

Vi du:
    python gcn_to_excel.py GCN.pdf --template mau_dinh_gia.xlsx
    python gcn_to_excel.py GCN.pdf --template mau_dinh_gia.xlsx --output ket_qua.xlsx
"""

import argparse
import os
import sys

from claude_extractor import extract_fields
from config import require_api_key
from excel_writer import ExcelWriteError, verify_output_integrity, write_extracted_row
from pdf_renderer import PdfRenderError, render_pdf_to_images, select_pages
from schema import FIELDS


def _default_output_path(input_pdf: str) -> str:
    stem = os.path.splitext(os.path.basename(input_pdf))[0]
    return os.path.join(os.path.dirname(os.path.abspath(input_pdf)), f"{stem}_extracted.xlsx")


def _print_summary(values: dict) -> bool:
    """Print every extracted field so the user can sanity-check before
    trusting the file. Returns True if any field is empty/uncertain."""
    uncertain = set(values.get("uncertain") or [])
    has_warning = False
    print("\n--- Ket qua trich xuat ---")
    for f in FIELDS:
        value = values.get(f.key)
        if value is None or str(value).strip() == "":
            marker = "<TRONG>"
            has_warning = True
        elif f.key in uncertain:
            marker = f"{value}   <-- KHONG CHAC CHAN, kiem tra lai"
            has_warning = True
        else:
            marker = value
        print(f"  {f.label:45s}: {marker}")
    print("---------------------------\n")
    return has_warning


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("input_pdf", help="File PDF scan cua Giay chung nhan")
    parser.add_argument("--template", required=True, help="File Excel mau (khong bi ghi de)")
    parser.add_argument("--output", help="Duong dan file Excel ket qua (mac dinh: <ten_file>_extracted.xlsx)")
    parser.add_argument("--overwrite", action="store_true", help="Cho phep ghi de neu file output da ton tai")
    parser.add_argument("--all-pages", action="store_true", help="Gui toan bo trang PDF thay vi chi dau/cuoi")
    args = parser.parse_args()

    require_api_key()

    if not os.path.isfile(args.input_pdf):
        print(f"Loi: khong tim thay file PDF '{args.input_pdf}'.", file=sys.stderr)
        sys.exit(1)
    if not os.path.isfile(args.template):
        print(f"Loi: khong tim thay file template '{args.template}'.", file=sys.stderr)
        sys.exit(1)

    output_path = args.output or _default_output_path(args.input_pdf)
    if os.path.exists(output_path) and not args.overwrite:
        print(
            f"Loi: file output '{output_path}' da ton tai. Dung --overwrite neu muon ghi de, "
            f"hoac chi dinh --output khac.",
            file=sys.stderr,
        )
        sys.exit(1)

    print(f"Dang doc file PDF '{args.input_pdf}'...")
    try:
        page_images = render_pdf_to_images(args.input_pdf)
    except PdfRenderError as exc:
        print(f"Loi: {exc}", file=sys.stderr)
        sys.exit(1)

    selected = select_pages(page_images, all_pages=args.all_pages)
    print(f"Tong so trang: {len(page_images)}. Gui {len(selected)} trang cho Claude API "
          f"({'toan bo' if args.all_pages or len(selected) == len(page_images) else 'dau + cuoi'})...")

    try:
        values = extract_fields(selected)
    except Exception as exc:
        print(f"Loi khi goi Claude API: {exc}", file=sys.stderr)
        sys.exit(1)

    has_warning = _print_summary(values)
    if has_warning:
        print("Luu y: co truong trong hoac khong chac chan o tren, hay doi chieu lai voi ban goc "
              "truoc khi dung file ket qua.\n")

    try:
        report = write_extracted_row(args.template, output_path, values)
    except ExcelWriteError as exc:
        print(f"Loi khi ghi Excel: {exc}", file=sys.stderr)
        sys.exit(1)

    ok = verify_output_integrity(args.template, output_path, report["changed_parts"])
    if not ok:
        print(
            f"CANH BAO: file '{output_path}' co the khong con nguyen ven so voi template. "
            f"Kiem tra lai truoc khi su dung.",
            file=sys.stderr,
        )

    print(f"\nDa ghi vao sheet '{report['sheet_name']}', dong {report['row']}.")
    print(f"File ket qua: {output_path}")


if __name__ == "__main__":
    main()
