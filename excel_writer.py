"""Write extracted GCN field values into a copy of the user's real Excel
template WITHOUT going through openpyxl.

The template is a real, actively used internal form containing embedded
images, legacy VML cell comments, and an external link - features openpyxl
has known fidelity gaps with. Instead, this module treats the .xlsx as a
zip of OOXML parts, and only ever rewrites two of them
(`xl/worksheets/sheetN.xml` and `xl/sharedStrings.xml`); every other part is
copied byte-for-byte from the template into the output file.

Row/cell XML is patched via targeted regex splicing rather than a full
xml.etree.ElementTree parse+reserialize of the sheet, to avoid ElementTree
subtly reordering attributes or changing tag formatting in the (untouched)
majority of the sheet, which could trigger Excel's "needs repair" prompt.
ElementTree IS used, safely, for read-only analysis (locating the target
sheet, reading shared strings) since nothing parsed that way is ever
serialized back out.
"""

import re
import zipfile
from xml.etree import ElementTree as ET

from schema import DATA_START_ROW, FIELDS, HEADER_ANCHOR_LABELS

_NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
_REL_NS = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"

_ROW_RE = re.compile(r"<row\b([^>]*?)(/>|>(.*?)</row>)", re.DOTALL)
_CELL_RE = re.compile(r"<c\b([^>]*?)(/>|>(.*?)</c>)", re.DOTALL)


class ExcelWriteError(Exception):
    pass


# --------------------------------------------------------------------------
# Read-only analysis (ElementTree - safe, never re-serialized)
# --------------------------------------------------------------------------

def _local(tag: str) -> str:
    return tag.split("}")[-1]


def _load_workbook_sheets(workbook_xml: bytes, rels_xml: bytes) -> list[tuple[str, str]]:
    wb_root = ET.fromstring(workbook_xml)
    rels_root = ET.fromstring(rels_xml)

    rel_map = {rel.get("Id"): rel.get("Target") for rel in rels_root}

    sheets_el = next((c for c in wb_root if _local(c.tag) == "sheets"), None)
    if sheets_el is None:
        raise ExcelWriteError("Khong tim thay danh sach sheet trong xl/workbook.xml.")

    sheets = []
    for sheet in sheets_el:
        name = sheet.get("name")
        rid = sheet.get(f"{_REL_NS}id")
        target = rel_map.get(rid)
        if target:
            target = target if target.startswith("xl/") else "xl/" + target.lstrip("/")
        sheets.append((name, target))
    return sheets


def _parse_shared_strings_list(sst_xml: bytes) -> list[str]:
    root = ET.fromstring(sst_xml)
    out = []
    for si in root.findall("m:si", _NS):
        out.append("".join(t.text or "" for t in si.findall(".//m:t", _NS)))
    return out


def _read_header_row_texts(sheet_xml: bytes, shared: list[str]) -> list[str]:
    root = ET.fromstring(sheet_xml)
    sheet_data = root.find("m:sheetData", _NS)
    if sheet_data is None:
        return []
    for row in sheet_data.findall("m:row", _NS):
        if row.get("r") != "1":
            continue
        texts = []
        for c in row.findall("m:c", _NS):
            t = c.get("t", "")
            v = c.find("m:v", _NS)
            is_ = c.find("m:is", _NS)
            if is_ is not None:
                texts.append("".join(x.text or "" for x in is_.findall(".//m:t", _NS)))
            elif v is not None:
                raw = v.text or ""
                if t == "s":
                    try:
                        texts.append(shared[int(raw)])
                    except (ValueError, IndexError):
                        texts.append(raw)
                else:
                    texts.append(raw)
        return texts
    return []


def find_target_sheet(raw_parts: dict[str, bytes]) -> tuple[str, str]:
    """Locate the worksheet whose header row (row 1) best matches the known
    GCN column labels. Never assumes a fixed sheet name/index."""
    sheets = _load_workbook_sheets(raw_parts["xl/workbook.xml"], raw_parts["xl/_rels/workbook.xml.rels"])
    shared = _parse_shared_strings_list(raw_parts["xl/sharedStrings.xml"])

    best, best_score = None, 0
    for name, target in sheets:
        if not target or target not in raw_parts:
            continue
        header_texts = _read_header_row_texts(raw_parts[target], shared)
        score = sum(1 for label in HEADER_ANCHOR_LABELS if label in header_texts)
        if score > best_score:
            best, best_score = (target, name), score

    if best is None or best_score < len(HEADER_ANCHOR_LABELS) // 2:
        raise ExcelWriteError(
            "Khong tim thay sheet nao trong file --template khop voi cac cot GCN du kien "
            f"(chi khop {best_score}/{len(HEADER_ANCHOR_LABELS)} nhan cot). "
            "Kiem tra lai dung file mau chua."
        )
    return best


# --------------------------------------------------------------------------
# Raw-text row/cell parsing (for splicing, not for full reserialization)
# --------------------------------------------------------------------------

def _row_number(attrs: str) -> int | None:
    m = re.search(r'\br="(\d+)"', attrs)
    return int(m.group(1)) if m else None


def _extract_sheetdata_span(text: str) -> tuple[int, int]:
    m = re.search(r"<sheetData\b[^>]*>", text)
    if not m:
        raise ExcelWriteError("Khong tim thay <sheetData> trong sheet.")
    start = m.end()
    end = text.index("</sheetData>", start)
    return start, end


def _parse_rows(sheetdata_text: str) -> list[dict]:
    rows = []
    for m in _ROW_RE.finditer(sheetdata_text):
        rows.append({
            "num": _row_number(m.group(1)),
            "start": m.start(),
            "end": m.end(),
            "attrs": m.group(1),
            "inner": m.group(3) or "",
        })
    return rows


def _parse_cells(inner: str) -> list[dict]:
    cells = []
    for m in _CELL_RE.finditer(inner):
        rmatch = re.search(r'r="([A-Z]+)(\d+)"', m.group(1))
        cells.append({
            "col": rmatch.group(1) if rmatch else None,
            "attrs": m.group(1),
            "body": m.group(3) or "",
            "self_closing": m.group(2).startswith("/>"),
            "raw": m.group(0),
        })
    return cells


def _cell_has_value(cell: dict) -> bool:
    if cell["self_closing"]:
        return False
    body = cell["body"]
    vmatch = re.search(r"<v>(.*?)</v>", body, re.DOTALL)
    if vmatch and vmatch.group(1).strip() != "":
        return True
    ismatch = re.search(r"<is>(.*?)</is>", body, re.DOTALL)
    if ismatch and re.search(r"<t[^>]*>(.*?)</t>", ismatch.group(1), re.DOTALL):
        return True
    return False


def _col_index(col: str) -> int:
    idx = 0
    for ch in col:
        idx = idx * 26 + (ord(ch) - ord("A") + 1)
    return idx


def find_next_empty_row(sheet_xml_text: str, key_col: str, start_row: int = DATA_START_ROW) -> int:
    sd_start, sd_end = _extract_sheetdata_span(sheet_xml_text)
    rows = _parse_rows(sheet_xml_text[sd_start:sd_end])
    rows_by_num = {r["num"]: r for r in rows if r["num"] is not None}
    max_row = max(rows_by_num.keys(), default=0)

    row_num = start_row
    while row_num <= max_row:
        row = rows_by_num.get(row_num)
        if row is None:
            return row_num
        cells = _parse_cells(row["inner"])
        target_cell = next((c for c in cells if c["col"] == key_col), None)
        if target_cell is None or not _cell_has_value(target_cell):
            return row_num
        row_num += 1
    return row_num


# --------------------------------------------------------------------------
# Shared strings mutation
# --------------------------------------------------------------------------

def _escape_xml_text(value: str) -> str:
    return value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def append_shared_strings(sst_xml: bytes, values: list[str]) -> tuple[bytes, dict[str, int]]:
    """Append new <si> entries for each unique value (no attempt to dedupe
    against pre-existing entries - duplicate shared strings are valid OOXML
    and not worth the extra parsing complexity for this tool's scope)."""
    text = sst_xml.decode("utf-8")
    current_unique = len(re.findall(r"<si>.*?</si>", text, re.DOTALL))

    count_m = re.search(r'<sst\b[^>]*?\bcount="(\d+)"', text)
    current_count = int(count_m.group(1)) if count_m else current_unique

    unique_values = list(dict.fromkeys(values))
    index_map = {}
    new_blocks = []
    for i, v in enumerate(unique_values):
        index_map[v] = current_unique + i
        new_blocks.append(f'<si><t xml:space="preserve">{_escape_xml_text(v)}</t></si>')

    if not new_blocks:
        return sst_xml, index_map

    new_text = text.replace("</sst>", "".join(new_blocks) + "</sst>", 1)
    new_unique_total = current_unique + len(new_blocks)
    new_count_total = current_count + len(values)

    new_text = re.sub(
        r'(<sst\b[^>]*?\bcount=")\d+(")', rf"\g<1>{new_count_total}\g<2>", new_text, count=1
    )
    new_text = re.sub(
        r'(<sst\b[^>]*?\buniqueCount=")\d+(")', rf"\g<1>{new_unique_total}\g<2>", new_text, count=1
    )
    return new_text.encode("utf-8"), index_map


# --------------------------------------------------------------------------
# Sheet row mutation
# --------------------------------------------------------------------------

def apply_row_values(sheet_xml_text: str, target_row: int, cell_specs: list[dict]) -> str:
    """cell_specs: list of {'col': 'AY', 'type': 's'|'n', 'value': index_or_number_str}"""
    sd_start, sd_end = _extract_sheetdata_span(sheet_xml_text)
    sheetdata_text = sheet_xml_text[sd_start:sd_end]
    rows = _parse_rows(sheetdata_text)
    existing_row = next((r for r in rows if r["num"] == target_row), None)

    existing_by_col = {}
    if existing_row is not None:
        existing_by_col = {c["col"]: c for c in _parse_cells(existing_row["inner"]) if c["col"]}

    col_to_xml = {col: cell["raw"] for col, cell in existing_by_col.items()}

    for spec in cell_specs:
        col = spec["col"]
        style_attr = ""
        existing_cell = existing_by_col.get(col)
        if existing_cell:
            smatch = re.search(r'\bs="(\d+)"', existing_cell["attrs"])
            if smatch:
                style_attr = f' s="{smatch.group(1)}"'
        cell_ref = f"{col}{target_row}"
        if spec["type"] == "s":
            col_to_xml[col] = f'<c r="{cell_ref}"{style_attr} t="s"><v>{spec["value"]}</v></c>'
        else:
            col_to_xml[col] = f'<c r="{cell_ref}"{style_attr}><v>{spec["value"]}</v></c>'

    sorted_cols = sorted(col_to_xml.keys(), key=_col_index)
    new_inner = "".join(col_to_xml[c] for c in sorted_cols)
    max_col_idx = _col_index(sorted_cols[-1]) if sorted_cols else 1

    if existing_row is not None:
        new_row_xml = f'<row{existing_row["attrs"]}>{new_inner}</row>'
        new_sheetdata_text = (
            sheetdata_text[: existing_row["start"]] + new_row_xml + sheetdata_text[existing_row["end"]:]
        )
    else:
        new_row_xml = f'<row r="{target_row}" spans="1:{max_col_idx}">{new_inner}</row>'
        insertion_point = len(sheetdata_text)
        for r in rows:
            if r["num"] is not None and r["num"] > target_row:
                insertion_point = r["start"]
                break
        new_sheetdata_text = (
            sheetdata_text[:insertion_point] + new_row_xml + sheetdata_text[insertion_point:]
        )

    return sheet_xml_text[:sd_start] + new_sheetdata_text + sheet_xml_text[sd_end:]


def bump_dimension(sheet_xml_text: str, new_row: int) -> str:
    m = re.search(r'<dimension ref="([A-Z]+)(\d+):([A-Z]+)(\d+)"\s*/>', sheet_xml_text)
    if not m:
        return sheet_xml_text
    c1, r1, c2, r2 = m.group(1), int(m.group(2)), m.group(3), int(m.group(4))
    if new_row <= r2:
        return sheet_xml_text
    new_ref = f"{c1}{r1}:{c2}{new_row}"
    return sheet_xml_text[: m.start()] + f'<dimension ref="{new_ref}"/>' + sheet_xml_text[m.end():]


# --------------------------------------------------------------------------
# Value normalization + top-level orchestration
# --------------------------------------------------------------------------

def normalize_numeric(value: str) -> str | None:
    """Vietnamese decimal comma -> plain numeric literal, or None if not
    cleanly parseable (caller should then fall back to writing as text)."""
    s = value.strip()
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".")
    else:
        s = s.replace(",", ".")
    try:
        f = float(s)
    except ValueError:
        return None
    return str(int(f)) if f == int(f) else repr(f)


def _extract_string_values_needing_sst(values: dict) -> list[str]:
    out = []
    for f in FIELDS:
        raw = values.get(f.key)
        if raw is None or str(raw).strip() == "":
            continue
        text = str(raw).strip()
        if f.numeric and normalize_numeric(text) is not None:
            continue
        out.append(text)
    return out


def _build_cell_specs(values: dict, index_map: dict[str, int]) -> list[dict]:
    specs = []
    for f in FIELDS:
        raw = values.get(f.key)
        if raw is None or str(raw).strip() == "":
            continue
        text = str(raw).strip()
        if f.numeric:
            normalized = normalize_numeric(text)
            if normalized is not None:
                specs.append({"col": f.column, "type": "n", "value": normalized})
                continue
        specs.append({"col": f.column, "type": "s", "value": index_map[text]})
    return specs


def write_extracted_row(template_path: str, output_path: str, values: dict) -> dict:
    with zipfile.ZipFile(template_path, "r") as zin:
        infos = zin.infolist()
        raw_parts = {info.filename: zin.read(info.filename) for info in infos}

    for required in ("xl/workbook.xml", "xl/_rels/workbook.xml.rels", "xl/sharedStrings.xml"):
        if required not in raw_parts:
            raise ExcelWriteError(f"File --template thieu phan bat buoc: {required}")

    sheet_path, sheet_name = find_target_sheet(raw_parts)
    sheet_xml_text = raw_parts[sheet_path].decode("utf-8")

    key_col = FIELDS[0].column
    target_row = find_next_empty_row(sheet_xml_text, key_col=key_col, start_row=DATA_START_ROW)

    sst_values = _extract_string_values_needing_sst(values)
    new_sst_bytes, index_map = append_shared_strings(raw_parts["xl/sharedStrings.xml"], sst_values)

    cell_specs = _build_cell_specs(values, index_map)
    if not cell_specs:
        raise ExcelWriteError("Khong co truong nao trich xuat duoc de ghi vao Excel.")

    new_sheet_text = apply_row_values(sheet_xml_text, target_row, cell_specs)
    new_sheet_text = bump_dimension(new_sheet_text, target_row)

    raw_parts[sheet_path] = new_sheet_text.encode("utf-8")
    raw_parts["xl/sharedStrings.xml"] = new_sst_bytes
    changed_parts = sorted({sheet_path, "xl/sharedStrings.xml"})

    with zipfile.ZipFile(output_path, "w") as zout:
        for info in infos:
            zi = zipfile.ZipInfo(info.filename, date_time=info.date_time)
            zi.compress_type = info.compress_type
            zi.external_attr = info.external_attr
            zout.writestr(zi, raw_parts[info.filename])

    return {
        "sheet_name": sheet_name,
        "sheet_path": sheet_path,
        "row": target_row,
        "changed_parts": changed_parts,
    }


def verify_output_integrity(template_path: str, output_path: str, changed_parts: list[str]) -> bool:
    """Confirm every part other than the ones we intentionally changed is
    byte-identical (via CRC32 + size) between template and output."""
    with zipfile.ZipFile(template_path) as zt, zipfile.ZipFile(output_path) as zo:
        t_names, o_names = set(zt.namelist()), set(zo.namelist())
        if t_names != o_names:
            print(
                f"CANH BAO: danh sach thanh phan trong file khac nhau. "
                f"Chi o template: {t_names - o_names}; chi o output: {o_names - t_names}"
            )
            return False

        mismatched, unchanged_ok = [], 0
        for name in sorted(t_names):
            if name in changed_parts:
                continue
            t_info, o_info = zt.getinfo(name), zo.getinfo(name)
            if t_info.CRC != o_info.CRC or t_info.file_size != o_info.file_size:
                mismatched.append(name)
            else:
                unchanged_ok += 1

        if mismatched:
            print(f"CANH BAO: {len(mismatched)} phan bi thay doi ngoai du kien: {mismatched}")
            return False

        print(
            f"Kiem tra toan ven: {unchanged_ok}/{len(t_names) - len(changed_parts)} phan giu nguyen, "
            f"{len(changed_parts)} phan da chinh sua theo du kien ({', '.join(changed_parts)})."
        )
        return True
