#!/usr/bin/env python3
# © 2026 Studio dựng video. STUDIO-DUNG-VIDEO · BAN QUYEN.
# Phần mềm có bản quyền. CẤM sao chép, sửa đổi, dịch ngược, phân phối lại dưới mọi hình thức.
# Mọi hành vi dùng/chia sẻ trái phép đều bị truy vết theo mã bản quyền gắn trong bản giao.
"""Đọc cau-hinh.json. Thiếu khoá nào thì lấy mặc định, không nổ."""
import json, os, functools, sys
import nen_tang as NT

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)


def ho_so_hien_tai():
    """tên hồ sơ cá nhân đang dùng — biến HO_SO (Studio ghim theo việc) → nao/ca-nhan/HIEN-TAI (tầng 3 của bộ não)"""
    if os.environ.get("HO_SO", "").strip():
        return os.environ["HO_SO"].strip()
    try:
        return open(os.path.join(SKILL, "nao", "ca-nhan", "HIEN-TAI"), encoding="utf-8").read().strip() or None
    except OSError:
        return None


_hs = ho_so_hien_tai()
_file_hs = os.path.join(SKILL, "nao", "ca-nhan", _hs, "cau-hinh.json") if _hs else ""
FILE = os.environ.get("CAU_HINH") or (_file_hs if _file_hs and os.path.exists(_file_hs)
                                      else os.path.join(SKILL, "cau-hinh.json"))
FILE = os.path.expanduser(FILE)   # biến môi trường CAU_HINH cho phép mỗi kênh một hồ sơ riêng

# 1.2.23 (C-25, quyết định của anh 14/11 — Studio trắng): MAC_DINH chỉ còn phần KHÔNG thẩm mỹ (ngôn ngữ mặc định, chỗ kho, logo
# trống, máy quay/không LUT = giữ màu gốc, nơi giao). Đã gỡ gu của người bán: font (BeVietnamPro/Anton/BarlowCondensed), màu
# (#FFD200…), nhịp cắt/tốc độ 1,1×, mức âm (nhạc −34…), kiểu bìa "hai-dong". Font/màu/nhịp/mức âm/bìa đến từ quyết định kênh
# (cau-hinh.json của hồ sơ) hoặc do AI chọn theo video; thiếu thì lay(...) trả None / mac_dinh của nơi gọi — KHÔNG thêm mặc định mới.
MAC_DINH = {
    "kenh": {"ten": "", "seri": "", "ngon_ngu": "vi"},           # mặc định tiếng Việt; ngôn ngữ khác khi người dùng yêu cầu
    "kho": {"duong_dan": NT.kho_mac_dinh()},
    "logo": {"duong_dan": ""},
    "quay": {"may": "", "profile_mau": "thuong"},                # "thuong" = không áp LUT (giữ màu gốc video)
    "ban_giao": {"thu_muc": "~/Downloads", "moi_video_mot_thu_muc": True},
}


MAY = os.path.join(SKILL, "cau-hinh.json")   # lớp MÁY: kho ở đâu, sức máy — chung mọi hồ sơ trên máy này


LOI_DOC = []   # 1.2.23 (C-23): [(tệp, lý do)] các lớp cấu hình hỏng đã BỎ QUA trong lần tai() này — nơi gọi / bác sĩ đọc để báo


def _bo_lop(file, ly_do):
    """lớp cấu hình hỏng: ghi nhận + báo ra stderr (một dòng tiếng Việt), rồi dùng các lớp còn lại"""
    LOI_DOC.append((file, ly_do))
    try:
        print(f"[cấu hình] BỎ QUA {file}: {ly_do} — đang dùng các lớp cấu hình còn lại; sửa lại JSON hoặc xoá tệp này "
              "(bác sĩ máy / bộ cài tạo lại phần của máy)", file=sys.stderr, flush=True)
    except Exception:
        pass


def _tron(cfg, file):
    """trộn một lớp cau-hinh.json vào cfg. 1.2.23 (C-23): tệp hỏng (ghi dở, AI/người sửa sai JSON, sai mã hoá, không phải đối
    tượng) KHÔNG còn ném SystemExit — trước đây SystemExit lọt qua mọi `except Exception` của nơi gọi (xuất CapCut, gia hạn bản
    quyền) và thoát cả tiến trình. Nay bỏ qua lớp đó, báo rõ, nơi gọi nhận mặc định của các lớp còn lại."""
    if not os.path.exists(file):
        return
    try:
        with open(file, encoding="utf-8-sig") as f:      # utf-8-sig: tệp do PowerShell/Notepad ghi kèm BOM vẫn đọc được
            nguoi_dung = json.load(f)
    except ValueError as e:                              # JSONDecodeError, UnicodeDecodeError
        _bo_lop(file, f"hỏng ở dòng {e.lineno}: {e.msg}" if isinstance(e, json.JSONDecodeError) else f"không đọc được ({e})")
        return
    except OSError as e:
        _bo_lop(file, f"không mở được ({type(e).__name__}: {e})")
        return
    if not isinstance(nguoi_dung, dict):
        _bo_lop(file, f"nội dung phải là một đối tượng JSON {{…}}, đang là {type(nguoi_dung).__name__}")
        return
    for k, v in nguoi_dung.items():
        if k.startswith("_"):
            continue
        if isinstance(v, dict) and isinstance(cfg.get(k), dict):
            cfg[k].update({a: b for a, b in v.items() if not a.startswith("_")})
        else:
            cfg[k] = v


@functools.lru_cache(maxsize=1)
def tai():
    """3 lớp, lớp sau đè lớp trước: mặc định → cau-hinh.json của máy → cau-hinh.json của hồ sơ đang dùng"""
    cfg = {k: dict(v) if isinstance(v, dict) else v for k, v in MAC_DINH.items()}
    del LOI_DOC[:]
    _tron(cfg, MAY)
    if os.path.abspath(FILE) != os.path.abspath(MAY):
        _tron(cfg, FILE)
    return cfg


def lay(*duong, mac_dinh=None):
    """lay('kho','duong_dan') -> đường kho; khoá không có ở lớp nào → mac_dinh (mặc định None)"""
    o = tai()
    for d in duong:
        if not isinstance(o, dict) or d not in o:
            return mac_dinh
        o = o[d]
    return o


def dung_lut():
    return lay("quay", "profile_mau") == "dlog"


if __name__ == "__main__":
    c = tai()
    print(f"Hồ sơ  : {ho_so_hien_tai() or '(không)'}  ->  {FILE}")
    print(f"Kênh   : {lay('kenh', 'ten') or '(chưa đặt)'}")
    print(f"Kho    : {lay('kho', 'duong_dan')}")
    print(f"Phụ đề : {lay('chu', 'phu_de') or '(kênh / AI chọn theo video)'}")
    print(f"Màu    : {lay('mau', 'nhan') or '(kênh / AI chọn theo video)'}")
    for f, ly_do in LOI_DOC:
        print(f"HỎNG   : {f} — {ly_do} (đã bỏ qua lớp này)")
    print(f"LUT    : {'có' if dung_lut() else 'không (quay profile thường)'}")
