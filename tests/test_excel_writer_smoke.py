import os
import sys
import zipfile
from xml.etree import ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from excel_writer import write_extracted_row, verify_output_integrity  # noqa: E402
from schema import FIELDS  # noqa: E402

FIXTURE = os.path.join(os.path.dirname(__file__), "fixtures", "synthetic_template.xlsx")
NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}


def _read_cell_texts(xlsx_path, sheet_path, row_num):
    with zipfile.ZipFile(xlsx_path) as zf:
        shared = []
        sst_root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
        for si in sst_root.findall("m:si", NS):
            shared.append("".join(t.text or "" for t in si.findall(".//m:t", NS)))

        sheet_root = ET.fromstring(zf.read(sheet_path))
        sheet_data = sheet_root.find("m:sheetData", NS)
        out = {}
        for row in sheet_data.findall("m:row", NS):
            if row.get("r") != str(row_num):
                continue
            for c in row.findall("m:c", NS):
                col = "".join(ch for ch in c.get("r") if ch.isalpha())
                t = c.get("t", "")
                v = c.find("m:v", NS)
                if v is None:
                    continue
                out[col] = shared[int(v.text)] if t == "s" else v.text
        return out


def test_write_extracted_row_fills_expected_columns(tmp_path):
    output_path = str(tmp_path / "output.xlsx")
    values = {f.key: f"gia-tri-{f.key}" for f in FIELDS}

    report = write_extracted_row(FIXTURE, output_path, values)

    assert report["sheet_name"] == "DuLieuChinh"
    assert report["row"] == 2  # header is row 1, fixture has no pre-filled data row

    cells = _read_cell_texts(output_path, report["sheet_path"], report["row"])
    for f in FIELDS:
        assert cells[f.column] == f"gia-tri-{f.key}"

    assert verify_output_integrity(FIXTURE, output_path, report["changed_parts"])


def test_write_extracted_row_skips_empty_fields(tmp_path):
    output_path = str(tmp_path / "output2.xlsx")
    values = {f.key: None for f in FIELDS}
    values[FIELDS[0].key] = "chi-dien-mot-truong"

    report = write_extracted_row(FIXTURE, output_path, values)
    cells = _read_cell_texts(output_path, report["sheet_path"], report["row"])

    assert cells[FIELDS[0].column] == "chi-dien-mot-truong"
    assert FIELDS[1].column not in cells


def test_second_run_appends_to_next_row(tmp_path):
    first_output = str(tmp_path / "first.xlsx")
    values = {f.key: "x" for f in FIELDS}
    report1 = write_extracted_row(FIXTURE, first_output, values)
    assert report1["row"] == 2

    second_output = str(tmp_path / "second.xlsx")
    report2 = write_extracted_row(first_output, second_output, values)
    assert report2["row"] == 3


def test_numeric_field_written_without_shared_string(tmp_path):
    output_path = str(tmp_path / "output3.xlsx")
    numeric_field = next(f for f in FIELDS if f.numeric)
    values = {f.key: None for f in FIELDS}
    values[numeric_field.key] = "792,3"

    report = write_extracted_row(FIXTURE, output_path, values)

    with zipfile.ZipFile(output_path) as zf:
        sheet_xml = zf.read(report["sheet_path"]).decode("utf-8")
    assert f'<c r="{numeric_field.column}{report["row"]}"><v>792.3</v></c>' in sheet_xml
