#!/usr/bin/env python3
"""1.4.0 — kiểm đường dẫn có dấu tổ hợp (NFD): thư mục «MÁY TÍNH 2», tệp «Rèm.mp4» lưu bằng NFD thật trên đĩa, chuỗi nhận vào là NFC
(AI / giao diện đã đổi sang dấu liền) → v2/v3 chung.duong_co_that() và v3 chung.NFC() phải trả đường CÓ THẬT, bước bat-dau không báo
«không thấy tệp». Chạy: python v4/kiem_thu/thu_duong_nfd.py"""
import sys as _sys_u8  # 1.4.2 (L07-17): console cp1252 → in tiếng Việt / ✓ không nổ UnicodeEncodeError
for _l in (_sys_u8.stdout, _sys_u8.stderr):
    try:
        _l.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
import importlib.util, os, shutil, sys, tempfile, unicodedata

APP = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))


def nap(ten, p):
    sp = importlib.util.spec_from_file_location(ten, p)
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


c2 = nap("chung_v2_thu", os.path.join(APP, "v2", "chung.py"))
c3 = nap("chung_v3_thu", os.path.join(APP, "v3", "chung.py"))
NFC = lambda s: unicodedata.normalize("NFC", s)          # noqa: E731
NFD = lambda s: unicodedata.normalize("NFD", s)          # noqa: E731

loi = []


def kiem(ten, dk, them=""):
    print(("  ✓ " if dk else "  ✗ ") + ten + (f" — {them}" if them and not dk else ""))
    if not dk:
        loi.append(ten)


d = tempfile.mkdtemp()
try:
    # «Video thô» lưu dạng NFC, «MÁY TÍNH 2» và «Rèm.mp4» lưu dạng NFD — đường trộn hai dạng như máy khách
    thu_that = os.path.join(d, NFC("Video thô"), NFD("MÁY TÍNH 2"))
    os.makedirs(thu_that)
    tep_that = os.path.join(thu_that, NFD("Rèm.mp4"))
    open(tep_that, "wb").write(b"video")
    ten_tren_dia = os.listdir(os.path.join(d, NFC("Video thô")))
    kiem("đĩa giữ tên thư mục ở dạng NFD", ten_tren_dia == [NFD("MÁY TÍNH 2")], repr(ten_tren_dia))
    nhan = NFC(tep_that)                                  # chuỗi đã bị đổi sang dấu liền trước khi tới bước mở dự án
    phan_biet = not os.path.exists(nhan)
    print(f"  · hệ tệp {'PHÂN BIỆT' if phan_biet else 'KHÔNG phân biệt'} NFC/NFD (NTFS phân biệt; APFS không)")
    for ten, c in (("v2", c2), ("v3", c3)):
        t = c.duong_co_that(nhan)
        kiem(f"{ten}.duong_co_that(đường NFC) → tệp có thật", bool(t) and os.path.isfile(t), repr(t))
        kiem(f"{ten}.duong_co_that(đường NFD gốc) → giữ nguyên", c.duong_co_that(tep_that) == tep_that)
        kiem(f"{ten}.duong_co_that(đường NFD toàn bộ) → tệp có thật", bool(c.duong_co_that(NFD(tep_that))) and os.path.isfile(c.duong_co_that(NFD(tep_that))))
        kiem(f"{ten}.duong_co_that(thư mục NFC) → thư mục có thật", os.path.isdir(c.duong_co_that(NFC(thu_that)) or ""))
        kiem(f"{ten}.duong_co_that(tệp không có) → None", c.duong_co_that(os.path.join(thu_that, "khong-co.mp4")) is None)
        kiem(f"{ten}.duong_co_that(chuỗi rỗng / None) → None", c.duong_co_that("") is None and c.duong_co_that(None) is None)
    t = c3.NFC(nhan)
    kiem("v3 chung.NFC(đường NFC không có trên đĩa) → đường có thật", os.path.isfile(t), repr(t))
    kiem("v3 chung.NFC(đường NFD gốc) → giữ nguyên gốc", c3.NFC(tep_that) == tep_that or not phan_biet)
    kiem("v3 chung.NFC(chữ thường) không đổi nghĩa", c3.NFC(NFD("Cắt rèm cho đẹp")) == NFC("Cắt rèm cho đẹp"))
    kiem("v3 chung.NFC(đường không có) → NFC như cũ", c3.NFC(NFD(os.path.join(d, "Không có.mp4"))) == NFC(os.path.join(d, "Không có.mp4")))
    # bước bat-dau (v2/st.py) dùng đúng hàm này: mọi đường nhận vào phải đổi được sang đường có thật
    vids = [nhan, NFD(nhan), tep_that]
    kiem("bat-dau: cả ba dạng chuỗi đều ra tệp có thật", all(c2.duong_co_that(v) and os.path.isfile(c2.duong_co_that(v)) for v in vids))
finally:
    shutil.rmtree(d, ignore_errors=True)

print("ĐẠT" if not loi else f"CHƯA ĐẠT: {len(loi)} mục — " + "; ".join(loi))
sys.exit(1 if loi else 0)
