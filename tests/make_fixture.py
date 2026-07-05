"""One-off generator for tests/fixtures/synthetic_template.xlsx - a minimal,
fully-synthetic (no real data) 2-sheet workbook used only to smoke-test
excel_writer.py against something structurally similar to the real template
(header row with the known GCN labels at the known columns, on a sheet that
is NOT the first sheet, to verify sheet auto-detection works by content and
not by position).

Run manually if the fixture ever needs regenerating:
    python tests/make_fixture.py
"""

import os
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from schema import HEADER_ANCHOR_LABELS  # noqa: E402

OUT_PATH = os.path.join(os.path.dirname(__file__), "fixtures", "synthetic_template.xlsx")

# HEADER_ANCHOR_LABELS is in the same order as schema.FIELDS, whose columns
# run AY, AZ, BA, BB, BD, BF, BG, BH, BI, BJ, BK, BL, BM, BN, BO, BP.
from schema import FIELDS  # noqa: E402

CONTENT_TYPES = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>
<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
<Override PartName="/xl/worksheets/sheet2.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
<Override PartName="/xl/sharedStrings.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml"/>
</Types>"""

RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>
</Relationships>"""

WORKBOOK = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
<sheets>
<sheet name="KhongLienQuan" sheetId="1" r:id="rId1"/>
<sheet name="DuLieuChinh" sheetId="2" r:id="rId2"/>
</sheets>
</workbook>"""

WORKBOOK_RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>
<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet2.xml"/>
<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/sharedStrings" Target="sharedStrings.xml"/>
</Relationships>"""

SHEET1_UNRELATED = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
<dimension ref="A1:B1"/>
<sheetData>
<row r="1"><c r="A1" t="s"><v>0</v></c><c r="B1" t="s"><v>1</v></c></row>
</sheetData>
</worksheet>"""


def build_sheet2_xml(shared_index_of):
    header_cells = []
    for f in FIELDS:
        idx = shared_index_of[f.label]
        header_cells.append(f'<c r="{f.column}1" t="s"><v>{idx}</v></c>')
    header_row = f'<row r="1">{"".join(header_cells)}</row>'
    max_col = FIELDS[-1].column
    return f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
<dimension ref="A1:{max_col}2"/>
<sheetData>
{header_row}
</sheetData>
</worksheet>"""


def main():
    unrelated_strings = ["Foo", "Bar"]
    header_strings = [f.label for f in FIELDS]
    all_strings = unrelated_strings + header_strings
    shared_index_of = {s: i for i, s in enumerate(all_strings)}

    si_blocks = "".join(f'<si><t xml:space="preserve">{s}</t></si>' for s in all_strings)
    shared_strings_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        f'<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        f'count="{len(all_strings)}" uniqueCount="{len(all_strings)}">{si_blocks}</sst>'
    )

    sheet2_xml = build_sheet2_xml(shared_index_of)

    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with zipfile.ZipFile(OUT_PATH, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", CONTENT_TYPES)
        zf.writestr("_rels/.rels", RELS)
        zf.writestr("xl/workbook.xml", WORKBOOK)
        zf.writestr("xl/_rels/workbook.xml.rels", WORKBOOK_RELS)
        zf.writestr("xl/worksheets/sheet1.xml", SHEET1_UNRELATED)
        zf.writestr("xl/worksheets/sheet2.xml", sheet2_xml)
        zf.writestr("xl/sharedStrings.xml", shared_strings_xml)

    print(f"Wrote {OUT_PATH}")


if __name__ == "__main__":
    main()
