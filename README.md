# GCN to Excel

Cong cu doc du lieu tu Giay chung nhan quyen su dung dat (GCN) dang PDF scan
(dung Claude API de doc anh) va dien vao ban sao cua mot file Excel mau co
san. File mau goc khong bao gio bi ghi de - moi lan chay tao ra 1 file ket
qua moi.

## Cai dat

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Lay Anthropic API key

1. Vao https://console.anthropic.com/settings/keys, dang nhap/dang ky, tao key moi.
2. Copy file mau bien moi truong: `cp .env.example .env`
3. Mo file `.env`, dan API key vao sau dau `=`.

## Su dung

```bash
python gcn_to_excel.py <file_gcn.pdf> --template <file_mau.xlsx>
```

Tuy chon:
- `--output <duong_dan.xlsx>`: chi dinh ten/duong dan file ket qua (mac dinh:
  `<ten_file_pdf>_extracted.xlsx` cung thu muc voi file PDF dau vao).
- `--overwrite`: cho phep ghi de neu file output da ton tai.
- `--all-pages`: gui toan bo cac trang PDF cho Claude thay vi chi 6 trang dau
  + 6 trang cuoi (mac dinh chi ap dung cho tai lieu tren 14 trang).

Sau khi chay, cong cu in ra bang tom tat 16 truong da trich xuat duoc - luon
kiem tra cac dong danh dau `<TRONG>` hoac `KHONG CHAC CHAN` truoc khi tin
tuong file ket qua, doi chieu lai voi ban scan goc.

## Kiem tra do an toan cua file mau truoc khi dung that

File Excel mau thuong chua anh, comment, dinh dang phuc tap - cong cu nay
ghi du lieu bang cach chinh sua truc tiep XML ben trong file .xlsx (khong
dung `openpyxl`) de dam bao khong lam mat cac phan do. De tu kiem chung
truoc khi dung voi du lieu that:

```bash
python scripts/roundtrip_check.py --template <file_mau_that.xlsx> --out /tmp/check.xlsx
```

Mo file `/tmp/check.xlsx` bang Excel/LibreOffice, xac nhan: khong co canh
bao "sua loi file", anh/comment con nguyen, va co 1 dong moi voi noi dung
`[KIEM TRA ...]`.

## Pham vi du lieu tu dong dien

Chi 16 cot lien quan truc tiep den thong tin tren to GCN duoc tu dong dien
(xem `schema.py`). Cac cot khac trong file mau (thong tin khach vay, dinh
gia, can bo ky duyet...) nam ngoai pham vi va can nhap tay.

## Luu y bao mat

Cac file PDF/Excel that chua thong tin ca nhan cua khach hang. `.gitignore`
da chan viec commit `*.pdf`, `*.xlsx` (tru fixture gia lap trong
`tests/fixtures/`) va `.env` - khong bo qua quy tac nay.

## Chay test

```bash
pip install pytest
pytest tests/
```
