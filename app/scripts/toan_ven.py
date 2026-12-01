#!/usr/bin/env python3
# © 2026 GENoS Studio. STUDIO-DUNG-VIDEO · BAN QUYEN.
# Phần mềm có bản quyền. CẤM sao chép, sửa đổi, dịch ngược, phân phối lại dưới mọi hình thức.
# Mọi hành vi dùng/chia sẻ trái phép đều bị truy vết theo mã bản quyền gắn trong bản giao.
"""TOÀN VẸN — kiểm các file quan trọng của gói CÓ BỊ SỬA không.

TEP-GOI.json liệt kê mã băm sha256 từng file của gói, và mang CHỮ KÝ SỐ của người bán (ky_so.KHOA_CAP_NHAT)
trên phần {phien_ban, tep}. Kẻ muốn sửa một file (vd gỡ đoạn kiểm bản quyền) phải sửa luôn mã băm trong TEP-GOI.json,
mà sửa TEP-GOI.json thì chữ ký không còn khớp — ký lại cần khoá bí mật của người bán (không nằm trong máy khách).

Vì vậy: sửa bất kỳ file nào trong danh sách canh gác → kiểm này báo HỎNG. Chạy được khi và chỉ khi gói còn nguyên.

    python3 toan_ven.py            # in KẾT QUẢ: NGUYÊN VẸN / BỊ SỬA: <file>
    python3 toan_ven.py --json

Giới hạn: đây là kiểm phía máy khách, người rành code có thể vô hiệu hoá. Mục tiêu là làm KHÓ, không phải bất khả xâm phạm;
phần giá trị nhất được bảo vệ thêm bằng mã hoá mở khoá từ máy chủ (xem bo_nao_khoa.py).
"""
import hashlib, json, os, sys

DIR = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(DIR)
sys.path.insert(0, DIR)
import ky_so

TEP_GOI = os.path.join(SKILL, "TEP-GOI.json")


def _canh_gac(tep):
    """Những file BẮT BUỘC đúng mã băm (chỉ những file CÓ trong TEP-GOI.json đã ký):
    - scripts/*.py, studio/*.py — bộ cài, bản quyền, cập nhật, Studio;
    - 1.2.23 (C-22): v2/**/*.py (v2/quy_trinh2.py gọi cổng bản quyền mỗi phiếu), v3/**/*.py + v3/**/*.json (toàn bộ lõi dựng và luật
      của nó) — trước đây sửa một dòng ở v2/v3 là bỏ được cổng bản quyền mà vẫn "nguyên vẹn". Bỏ v3/kiem_thu/ (phép thử nội bộ,
      không chạy ở máy khách) và __pycache__.
    - Bỏ nhánh nao/goc/ và cong-thuc/ — hai thư mục không còn trong gói.
    - 1.4.2 (L08-8): DIEU-KHOAN.md (gốc gói) — khách «đồng ý» đúng chữ người bán ký; trước đây sửa điều khoản rồi bấm đồng ý vẫn
      "nguyên vẹn" và máy chủ ghi băm của bản đã sửa. Chỉ canh khi TEP-GOI.json có dòng của nó (dong_goi_phat_hanh.py băm mọi tệp của gói nên gói phát hành luôn có).
      Băm BYTE như mọi tệp khác: bộ đóng gói băm đúng byte giao, khách không đổi tệp này."""
    ra = set()
    for rel in tep:
        r = rel.replace("\\", "/")
        if "/__pycache__/" in r or r.startswith("v3/kiem_thu/"):
            continue
        if r == "DIEU-KHOAN.md":
            ra.add(rel)
            continue
        if (r.startswith("scripts/") or r.startswith("studio/")) and r.endswith(".py"):
            ra.add(rel)
        elif r.startswith("v2/") and r.endswith(".py"):
            ra.add(rel)
        elif r.startswith("v3/") and r.endswith((".py", ".json")):
            ra.add(rel)
    return ra


def _may_nguoi_ban():
    """B-20: hỏi ban_quyen (một nguồn duy nhất: thẻ người bán ký số). Không nạp được → KHÔNG phải máy người bán (an toàn: vẫn kiểm gói)."""
    try:
        import ban_quyen
        return bool(ban_quyen.nguoi_ban())
    except Exception:
        return False


def _bam(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def kiem_chi_tiet():
    """→ (ok, loai, thong_bao). loai: "ok" | "toan-ven" (gói thiếu/bị sửa) | "thieu-thu-vien" (1.2.23 C-21: .venv thiếu/hỏng thư viện
    cryptography nên KHÔNG kiểm được chữ ký — lỗi môi trường, sửa bằng "Tự sửa tất cả", không phải gói bị sửa).
    Máy người bán luôn ok — 1.2.23 (B-20): CHỈ khi có thẻ người bán ký số gắn mã máy (ban_quyen.nguoi_ban), không còn tin tệp NGUOI-BAN
    (tệp rỗng ai cũng tạo được → sửa mã không bị phát hiện)."""
    if _may_nguoi_ban():
        return True, "ok", "máy người bán"
    try:
        with open(TEP_GOI, encoding="utf-8") as f:
            g = json.load(f)
        if not isinstance(g, dict):
            raise ValueError("TEP-GOI.json không phải object")
    except Exception:
        return False, "toan-ven", "thiếu/hỏng TEP-GOI.json — cài lại từ link chính chủ"
    tep = g.get("tep", {})
    nd = {"phien_ban": g.get("phien_ban", ""), "tep": tep}
    try:
        dung = ky_so.kiem(ky_so.KHOA_CAP_NHAT, ky_so.chuan(nd), g.get("chu_ky", ""), bao_thieu=True)
    except ky_so.ThieuThuVien as e:
        return False, "thieu-thu-vien", str(e)
    if not dung or not isinstance(tep, dict):
        return False, "toan-ven", "TEP-GOI.json sai chữ ký (bị sửa?) — cài lại từ link chính chủ"
    for rel in sorted(_canh_gac(tep)):
        p = os.path.join(SKILL, rel)
        if not os.path.isfile(p):
            return False, "toan-ven", f"thiếu file {rel} — cài lại từ link chính chủ"
        try:
            bam = _bam(p)
        except OSError as e:                         # bị phần mềm diệt virus / tiến trình khác khoá — không buộc tội "bị sửa"
            return False, "toan-ven", f"không đọc được file {rel} ({type(e).__name__}) — đóng chương trình đang giữ tệp rồi thử lại"
        if bam != tep[rel]:
            return False, "toan-ven", f"file {rel} đã bị sửa — cài lại từ link chính chủ"
    return True, "ok", "nguyên vẹn"


def kiem():
    """→ (ok, thong_bao) — giữ dạng cũ cho ban_quyen._toan_ven / dong_goi_phat_hanh. Chi tiết loại lỗi: kiem_chi_tiet()."""
    ok, _loai, tb = kiem_chi_tiet()
    return ok, tb


if __name__ == "__main__":
    ok, loai, tb = kiem_chi_tiet()
    if "--json" in sys.argv:
        print(json.dumps({"ok": ok, "loai": loai, "tb": tb}, ensure_ascii=False))
    else:
        print(("NGUYÊN VẸN · " if ok else "THIẾU THƯ VIỆN · " if loai == "thieu-thu-vien" else "BỊ SỬA · ") + tb)
    sys.exit(0 if ok else 1)
