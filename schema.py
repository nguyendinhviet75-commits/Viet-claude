"""Definition of the ~16 GCN (land-use-right certificate) fields this tool
extracts, and where they land in the bank's Excel template.

The column letters and header labels below were confirmed against a real
sample template supplied by the user (sheet with columns AY..BP). They are
specific to that one recurring template, not a generic mapping - this tool
is built for one person's repeated use, not arbitrary spreadsheets.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Field:
    key: str          # key used in the Claude tool-use JSON output
    label: str        # Vietnamese header label, used to locate the column in the template
    column: str       # target column letter in the worksheet
    hint: str         # short instruction embedded in the extraction prompt
    numeric: bool = False


FIELDS: list[Field] = [
    Field(
        key="ten_gcn",
        label="Tên GCN",
        column="AY",
        hint='Tieu de day du cua giay chung nhan, vi du: '
             '"Giay chung nhan quyen su dung dat quyen so huu nha o va tai san khac gan lien voi dat". '
             'Lay nguyen van tu trang bia.',
    ),
    Field(
        key="dia_chi_dat",
        label="Địa chỉ đất ở",
        column="AZ",
        hint='Dia chi cua thua dat, muc "b) Dia chi" trong phan "II. Thua dat...".',
    ),
    Field(
        key="so_phat_hanh",
        label="Số phát hành",
        column="BA",
        hint='So seri IN SAN tren phoi giay chung nhan (dang chu cai + so, vi du "CS 025993" hoac '
             '"CV 025993"), thuong nam o goc duoi trang co noi dung phap ly. KHONG nham voi "so vao so cap GCN".',
    ),
    Field(
        key="so_vao_so",
        label="Số vào sổ cấp GCN",
        column="BB",
        hint='So vao so cap GCN, thuong VIET TAY hoac dong dau o trang co chu ky cua co quan cap '
             '(vi du "CH 14350" hoac "CS02954"). Co nhan "So vao so cap GCN:" di kem.',
    ),
    Field(
        key="ngay_cap",
        label="Ngày cấp GCN",
        column="BD",
        hint='Ngay ky cap giay chung nhan, o trang co chu ky/con dau cua co quan cap '
             '(vi du "Tay Ninh, ngay 15 thang 05 nam 2020"). Co the mot phan viet tay.',
    ),
    Field(
        key="cap_nhat_den_ngay",
        label="Cập nhật đến ngày",
        column="BF",
        hint='Ngay CAP NHAT GAN NHAT trong bang "Nhung thay doi sau khi cap Giay chung nhan" '
             '(neu co nhieu dong, lay dong co ngay xac nhan moi nhat, khong phai dong cuoi cung theo vi tri).',
    ),
    Field(
        key="noi_cap",
        label="Nơi cấp GCN",
        column="BG",
        hint='Co quan da ky cap giay chung nhan, vi du "UBND Huyen Cu Chi, HCM" hoac '
             '"So Tai nguyen va Moi truong tinh Tay Ninh".',
    ),
    Field(
        key="thua_dat_so",
        label="Thửa đất số",
        column="BH",
        hint='Muc "a) Thua dat so" trong phan "II. Thua dat...".',
    ),
    Field(
        key="to_ban_do_so",
        label="Tờ bản đồ số",
        column="BI",
        hint='Muc "to ban do so", cung dong voi thua dat so.',
    ),
    Field(
        key="dien_tich",
        label="Diện tích đất",
        column="BJ",
        hint='Muc "c) Dien tich", chi lay phan so, vi du "81" hoac "792,3" (giu dau phay neu co).',
        numeric=True,
    ),
    Field(
        key="dien_tich_bang_chu",
        label="Bằng chữ",
        column="BK",
        hint='Phan dien tich viet bang chu trong ngoac o muc "c) Dien tich".',
    ),
    Field(
        key="hinh_thuc_su_dung",
        label="Hình thức sử dụng",
        column="BL",
        hint='Muc "d) Hinh thuc su dung", vi du "Su dung rieng" hoac "Su dung chung".',
    ),
    Field(
        key="muc_dich_su_dung",
        label="Mục đích sử dụng/Loại đất",
        column="BM",
        hint='Muc "d) Muc dich su dung", vi du "Dat o tai do thi - ODT".',
    ),
    Field(
        key="thoi_han_su_dung",
        label="Thời hạn sử dụng",
        column="BN",
        hint='Muc "e) Thoi han su dung", vi du "Lau dai".',
    ),
    Field(
        key="nguon_goc_su_dung",
        label="Nguồn gốc sử dụng",
        column="BO",
        hint='Muc "g) Nguon goc su dung".',
    ),
    Field(
        key="dia_chi_nha_dat",
        label="Địa chỉ nhà ở (căn hộ) hoặc địa chỉ thửa đất",
        column="BP",
        hint='Dia chi nha o/can ho neu co cong trinh xay dung tren dat; neu khong co cong trinh '
             'thi lay lai dia chi thua dat.',
    ),
]

FIELD_BY_KEY = {f.key: f for f in FIELDS}
COLUMN_BY_KEY = {f.key: f.column for f in FIELDS}

# Header labels used to auto-detect which worksheet in the template holds
# this table (do not assume a fixed sheet name/index).
HEADER_ANCHOR_LABELS = [f.label for f in FIELDS]

# First row that may contain data (row 1 is always the header row in the
# confirmed template). Used as a floor when scanning for the next empty row -
# some copies of the template already contain a filled example/demo row here.
DATA_START_ROW = 2
