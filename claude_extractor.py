"""Send rendered GCN page images to the Claude API and get back a structured
extraction using forced tool-use (function calling), so the result is read
straight from a validated JSON object instead of parsed out of free text.
"""

import base64

import anthropic

from config import MODEL_NAME, require_api_key
from schema import FIELDS

TOOL_NAME = "extract_gcn_fields"

_PROPERTIES = {f.key: {"type": ["string", "null"], "description": f.hint} for f in FIELDS}
_PROPERTIES["uncertain"] = {
    "type": "array",
    "items": {"type": "string", "enum": [f.key for f in FIELDS]},
    "description": "Danh sach cac key ma ban khong chac chan ve gia tri da doc (vi du bi con dau "
                   "che, chu viet tay kho doc, hoac anh mo). Nhung truong nay van nen dien gia tri "
                   "doan tot nhat neu co, nhung se duoc con nguoi kiem tra lai.",
}

EXTRACTION_TOOL = {
    "name": TOOL_NAME,
    "description": (
        "Ghi lai cac thong tin trich xuat duoc tu Giay chung nhan quyen su dung dat (GCN) cua Viet Nam."
    ),
    "input_schema": {
        "type": "object",
        "properties": _PROPERTIES,
        "required": [f.key for f in FIELDS],
    },
}

SYSTEM_PROMPT = (
    "Ban dang xem cac trang scan/photocopy cua mot Giay chung nhan quyen su dung dat "
    "(GCN) cua Viet Nam. Day la ban scan CHAT LUONG KHONG DONG DEU: co con dau muc do "
    "dong len chu in, chu ky va ngay thang VIET TAY de len nhan in san, giay co the mo "
    "hoac nghieng. Hay doc ca chu in NEN va chu viet tay/dau moc DE LEN TREN de tim dung "
    "gia tri.\n\n"
    "Quy tac quan trong:\n"
    "- Neu mot truong khong the doc duoc ro rang (bi che khuat, mo, khong xuat hien trong "
    "cac trang duoc cung cap), hay tra ve null cho truong do THAY VI doan dai. Uu tien do "
    "chinh xac hon la day du.\n"
    "- 'So phat hanh' (in san tren phoi giay, dang chu+so nhu 'CS 025993') va 'So vao so cap "
    "GCN' (thuong viet tay/dong dau o trang co chu ky co quan cap, vi du 'CH 14350') la HAI "
    "TRUONG KHAC NHAU, de bi nham - hay doc ky nhan di kem truoc khi dien.\n"
    "- 'Cap nhat den ngay' la ngay CUA LAN CAP NHAT GAN NHAT trong bang bien dong o cuoi ho so "
    "(neu ho so co bang 'Nhung thay doi sau khi cap Giay chung nhan' voi nhieu dong ngay thang), "
    "khong phai ngay cap GCN ban dau.\n"
    "- Neu mot truong khong ap dung hoac tai lieu ghi '-/-' hay 'Khong', tra ve null.\n"
    "- Danh sach cac truong nghi ngo (doc duoc nhung khong chac chan) can duoc liet ke trong "
    "'uncertain'."
)


def _image_block(png_bytes: bytes) -> dict:
    return {
        "type": "image",
        "source": {
            "type": "base64",
            "media_type": "image/png",
            "data": base64.standard_b64encode(png_bytes).decode("ascii"),
        },
    }


def extract_fields(pages: list[tuple[int, bytes]]) -> dict:
    """pages: list of (page_number, png_bytes) as produced by pdf_renderer.select_pages.

    Returns a dict with every field key from schema.FIELDS (value or None),
    plus an 'uncertain' list of field keys Claude flagged as low-confidence.
    """
    client = anthropic.Anthropic(api_key=require_api_key())

    content = []
    for page_num, png_bytes in pages:
        content.append({"type": "text", "text": f"Trang {page_num}:"})
        content.append(_image_block(png_bytes))
    content.append({
        "type": "text",
        "text": "Hay trich xuat cac truong theo dung cong cu extract_gcn_fields duoc cung cap.",
    })

    response = client.messages.create(
        model=MODEL_NAME,
        max_tokens=1536,
        system=SYSTEM_PROMPT,
        tools=[EXTRACTION_TOOL],
        tool_choice={"type": "tool", "name": TOOL_NAME},
        messages=[{"role": "user", "content": content}],
    )

    for block in response.content:
        if block.type == "tool_use" and block.name == TOOL_NAME:
            result = dict(block.input)
            result.setdefault("uncertain", [])
            for f in FIELDS:
                result.setdefault(f.key, None)
            return result

    raise RuntimeError(
        f"Claude API khong tra ve ket qua tool_use nhu mong doi. Phan hoi tho:\n{response}"
    )
