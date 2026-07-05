"""Safety check to run once against your REAL template before trusting the
tool: writes one dummy row into a scratch copy of the template and reports
exactly which parts of the .xlsx changed.

This does NOT modify your template - it only ever writes to --out.

Usage:
    python scripts/roundtrip_check.py --template path/to/mau.xlsx --out /tmp/check.xlsx

After running, open the file at --out in Excel or LibreOffice and confirm:
  - No "file needs repair" prompt.
  - Both embedded images are still visible.
  - Any cell comments are still present.
  - A new row with placeholder text like "[KIEM TRA]" appears in the sheet.

If anything looks wrong, do not proceed to real extraction runs - report the
finding instead of trusting excel_writer.py's output.
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from excel_writer import ExcelWriteError, verify_output_integrity, write_extracted_row
from schema import FIELDS


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--template", required=True, help="Duong dan file Excel mau that")
    parser.add_argument("--out", required=True, help="Duong dan file scratch se ghi ra (khong phai file mau)")
    args = parser.parse_args()

    dummy_values = {f.key: f"[KIEM TRA {f.key}]" for f in FIELDS}

    try:
        report = write_extracted_row(args.template, args.out, dummy_values)
    except ExcelWriteError as exc:
        print(f"That bai: {exc}", file=sys.stderr)
        sys.exit(1)

    print(f"Da ghi hang kiem tra vao sheet '{report['sheet_name']}', dong {report['row']}.")
    print(f"Cac phan da thay doi: {report['changed_parts']}")
    ok = verify_output_integrity(args.template, args.out, report["changed_parts"])
    if not ok:
        print("=> CO VAN DE. Kiem tra lai excel_writer.py truoc khi dung that.", file=sys.stderr)
        sys.exit(1)

    print(f"\nMo file '{args.out}' bang Excel/LibreOffice va kiem tra bang mat: "
          f"anh, comment, dinh dang deu con nguyen, va khong co canh bao sua loi.")


if __name__ == "__main__":
    main()
