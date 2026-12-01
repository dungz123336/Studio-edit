#!/usr/bin/env python3
# © 2026 Studio dựng video. STUDIO-DUNG-VIDEO · BAN QUYEN.
# Phần mềm có bản quyền. CẤM sao chép, sửa đổi, dịch ngược, phân phối lại dưới mọi hình thức.
"""SỐ ĐO SỬ DỤNG (1.2.25) — Studio gửi SỐ (không nội dung) của từng lượt Claude về máy chủ để nhà sản xuất tìm chỗ tốn token / lỗi
mà không phải xin nhật ký phiên của khách (khách HC 21/11: phải gửi tay 556 MB nhật ký mới biết vì sao một yêu cầu tốn 4–10 triệu token).

    ghi(ban_ghi)         → thêm vào hàng chờ trên máy (không bao giờ ném lỗi, không chặn)
    gui()                → gửi một lô lên máy chủ (luồng nền của Studio gọi cùng báo lỗi; mất mạng thì giữ lại, lùi dần)
    trang_thai()         → {cho_phep, ly_do, cho_gui, da_gui, lan_cuoi, loi_cuoi}
    thong_ke(ngay=7)     → tổng token / lượt trên máy theo ngày (đọc tệp việc — hiện cho khách trong Hệ thống)

CHỈ gửi các trường SỐ / nhãn trong TRUONG (thời gian, token, ngữ cảnh, số lần gọi, mô hình, loại lượt, số lệnh theo nhóm, số lần máy
chặn…) + mã việc ngẫu nhiên. KHÔNG gửi lời người dùng, lời AI, tên tệp, đường dẫn, hình ảnh.
Chỉ gửi khi người dùng đã đồng ý điều khoản có mục số đo sử dụng (1.2 mục 5.5), hoặc tự bật trong cài đặt; tắt trong cài đặt là không gửi.

CLI:  python so_do.py trang-thai | gui | xem | thong-ke
"""
import json
import os
import platform
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bao_loi import _doc_json, _ghi_nguyen_tu, _cau_hinh   # noqa: E402  (cùng gói BAO-LOI: đọc/ghi nguyên tử, cấu hình máy)

DATA = os.environ.get("STUDIO_DATA") or os.path.join(os.path.expanduser("~"), ".studio-edit-video")
THU_MUC = os.path.join(DATA, "so-do")
HANG = os.path.join(THU_MUC, "hang-cho.jsonl")
SO = os.path.join(THU_MUC, "so.json")
KHOA = os.path.join(THU_MUC, ".khoa")
TOI_DA_HANG = 3 * 1024 * 1024
LO = 200
DAU_DIEU_KHOAN = "số đo sử dụng"            # câu có trong mục 5.5 điều khoản 1.2

# các trường được gửi — mọi trường khác bị bỏ trước khi vào hàng chờ
TRUONG_SO = ("giay", "so_buoc", "token", "doc_dem", "ghi_dem", "vao", "ra", "so_goi", "ngu_canh_max", "ngu_canh_cuoi", "ma",
             "ngu_canh", "so_tin", "so_luot_viec")
TRUONG_NHAN = ("su_kien", "loai", "model", "che_do", "ly_do", "loai_loi", "cc", "luong")
TRUONG_BOOL = ("loi", "phien_moi", "phien_rieng", "uoc_tinh")
TRUONG_DEM = ("cong_cu",)                     # {nhóm: số} — nhóm lệnh AI chạy (st, ffmpeg, py_rieng, khac, doc_anh, doc, ghi, ...)


class _Khoa:
    def __enter__(self):
        os.makedirs(THU_MUC, exist_ok=True)
        t0 = time.time()
        while True:
            try:
                self.fd = os.open(KHOA, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                return self
            except FileExistsError:
                try:
                    if time.time() - os.path.getmtime(KHOA) > 30:
                        os.remove(KHOA)
                        continue
                except OSError:
                    pass
                if time.time() - t0 > 5:
                    raise TimeoutError("khoá số đo bận")
                time.sleep(0.05)

    def __exit__(self, *a):
        try:
            os.close(self.fd)
            os.remove(KHOA)
        except OSError:
            pass


def _doc_hang():
    ds = []
    try:
        with open(HANG, encoding="utf-8") as f:
            for dong in f:
                try:
                    ds.append(json.loads(dong))
                except ValueError:
                    pass
    except OSError:
        pass
    return ds


def _ghi_hang(ds):
    s = "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in ds)
    while len(s.encode("utf-8")) > TOI_DA_HANG and ds:
        ds = ds[len(ds) // 10 + 1:]
        s = "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in ds)
    _ghi_nguyen_tu(HANG, s)


def loc(b):
    """chỉ giữ trường số / nhãn ngắn được phép (không nội dung, không đường dẫn)"""
    r = {"luc": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(float(b.get("luc") or time.time())))}
    for k in TRUONG_SO:
        if isinstance(b.get(k), (int, float)) and not isinstance(b.get(k), bool):
            r[k] = round(float(b[k]), 1) if isinstance(b[k], float) else int(b[k])
    for k in TRUONG_NHAN:
        if b.get(k) not in (None, ""):
            r[k] = re.sub(r"[^\w.\-\[\] ]", "", str(b[k]))[:40]
    for k in TRUONG_BOOL:
        if k in b:
            r[k] = bool(b[k])
    for k in TRUONG_DEM:
        if isinstance(b.get(k), dict):
            r[k] = {re.sub(r"[^\w]", "", str(a))[:20]: int(n) for a, n in list(b[k].items())[:20] if isinstance(n, (int, float))}
    if b.get("viec"):
        r["viec"] = re.sub(r"[^\w-]", "", str(b["viec"]))[:40]
    return r


def ghi(b):
    """thêm một bản ghi số đo vào hàng chờ. KHÔNG BAO GIỜ ném lỗi. → True nếu đã ghi"""
    try:
        if os.environ.get("STUDIO_SO_DO") == "0" or _cai_dat().get("so_do") == "tat":
            return False
        x = loc(b)
        with _Khoa():
            ds = _doc_hang()
            ds.append(x)
            _ghi_hang(ds)
        return True
    except Exception:
        return False


def _cai_dat():
    return _doc_json(os.path.join(DATA, "cai-dat.json"), {}) or {}


def cho_phep():
    """→ (được gửi?, lý do). Tắt trong cài đặt thắng tất cả; bật khi tự bật hoặc đã đồng ý điều khoản có mục số đo sử dụng."""
    c = _cai_dat().get("so_do")
    if c == "tat":
        return False, "người dùng đã tắt gửi số đo"
    if c == "bat":
        return True, "người dùng đã bật gửi số đo"
    try:
        import ban_quyen
        dk = ban_quyen.dieu_khoan()
        if dk.get("da_dong_y") and DAU_DIEU_KHOAN in (dk.get("noi_dung") or ""):
            return True, f"đã đồng ý điều khoản {dk.get('phien_ban')} (mục số đo sử dụng)"
        return False, "chưa đồng ý điều khoản có mục số đo sử dụng"
    except Exception as e:
        return False, f"chưa đọc được điều khoản ({type(e).__name__})"


def gui(ep=False):
    """gửi một lô ≤ LO bản ghi. Không được phép → giữ trên máy (vẫn hiện trong Hệ thống). Mất mạng → lùi 1→2→…→60 phút."""
    ok_, ly_do = cho_phep()
    if not ok_:
        return {"gui": 0, "bo_qua": ly_do}
    so = _doc_json(SO, {}) or {}
    if not ep and time.time() < so.get("lan_sau", 0):
        return {"gui": 0, "bo_qua": "đang lùi chờ sau lỗi gửi trước"}
    try:
        with _Khoa():
            ds = _doc_hang()
    except Exception as e:
        return {"gui": 0, "loi": f"khoá bận ({type(e).__name__})"}
    if not ds:
        return {"gui": 0}
    lo = ds[:LO]
    try:
        import ban_quyen
        import urllib.error
        import urllib.request
        url = ban_quyen.goc().rstrip("/") + "/so-do.php"
        if not (url.startswith("https://") or url.startswith("http://127.0.0.1") or url.startswith("http://localhost")):
            return {"gui": 0, "loi": "chỉ gửi qua https"}
        than = {"ma": (ban_quyen._doc().get("ma") or "").strip(), "may": ban_quyen.ma_may(), "app": ban_quyen._phien_ban(),
                "he": platform.system(), "cau_hinh": _cau_hinh(), "ds": lo}
        rq = urllib.request.Request(url, data=json.dumps(than, ensure_ascii=False).encode("utf-8"), method="POST",
                                    headers={"Content-Type": "application/json", "User-Agent": "tro-ly-edit-video"})
        try:
            r = json.loads(urllib.request.urlopen(rq, timeout=20).read().decode("utf-8", "replace") or "{}")
            ma = 200
        except urllib.error.HTTPError as e:
            ma = e.code
            try:
                r = json.loads(e.read().decode("utf-8", "replace"))
            except Exception:
                r = {"loi": f"máy chủ trả {e.code}"}
    except Exception as e:
        ma, r = 0, {"loi": f"không gửi được ({type(e).__name__})"}
    if ma == 200 and r.get("ok"):
        try:
            with _Khoa():
                con = _doc_hang()[len(lo):]            # chỉ thêm vào CUỐI hàng → lô đã gửi luôn là phần đầu
                _ghi_hang(con)
        except Exception:
            pass
        so.update(da_gui=so.get("da_gui", 0) + len(lo), lan_cuoi=time.strftime("%Y-%m-%d %H:%M:%S"), loi_cuoi="", lui=0, lan_sau=0)
        _luu_so(so)
        return {"gui": len(lo), "con": max(0, len(ds) - len(lo))}
    lui = min(60, max(1, so.get("lui", 0) * 2 or 1))
    if ma in (400, 404):                # máy người bán / chưa kích hoạt / máy chủ chưa có so-do.php → thử lại sau 1 ngày
        lui = 24 * 60
    so.update(lui=lui, lan_sau=time.time() + lui * 60, loi_cuoi=str(r.get("loi") or f"mã {ma}")[:200])
    _luu_so(so)
    return {"gui": 0, "loi": so["loi_cuoi"], "thu_lai_sau_phut": lui}


def _luu_so(so):
    try:
        with _Khoa():
            moi = _doc_json(SO, {}) or {}
            moi.update(so)
            _ghi_nguyen_tu(SO, json.dumps(moi, ensure_ascii=False))
    except Exception:
        pass


def trang_thai():
    ok_, ly_do = cho_phep()
    so = _doc_json(SO, {}) or {}
    return {"cho_phep": ok_, "ly_do": ly_do, "cho_gui": len(_doc_hang()), "da_gui": so.get("da_gui", 0),
            "lan_cuoi": so.get("lan_cuoi"), "loi_cuoi": so.get("loi_cuoi") or "", "cai_dat": _cai_dat().get("so_do") or "theo điều khoản"}


def xem_hang(n=10):
    return _doc_hang()[-n:]


def thong_ke(ngay=7):
    """tổng trên máy từ tệp việc (không cần mạng): theo ngày — số lượt, token, giây Claude; và 8 việc tốn nhất trong kỳ"""
    thu = os.path.join(DATA, "viec")
    tu = time.time() - ngay * 86400
    theo_ngay, viec = {}, []
    try:
        ten = [t for t in os.listdir(thu) if t.endswith(".json")]
    except OSError:
        ten = []
    for t in ten:
        v = _doc_json(os.path.join(thu, t), None)
        if not isinstance(v, dict):
            continue
        cong = {"token": 0, "so_luot": 0, "giay": 0.0, "quy_doi": 0}
        for l in v.get("luot") or []:
            if not isinstance(l, dict) or float(l.get("luc") or 0) < tu:
                continue
            d = time.strftime("%Y-%m-%d", time.localtime(float(l["luc"])))
            n = theo_ngay.setdefault(d, {"ngay": d, "so_luot": 0, "token": 0, "giay": 0.0, "co_do": 0, "quy_doi": 0})
            qd = quy_doi(l)                     # 1.4.2 (L07-14)
            n["quy_doi"] += qd
            cong["quy_doi"] += qd
            n["so_luot"] += 1
            n["giay"] = round(n["giay"] + float(l.get("giay") or 0), 1)
            if isinstance(l.get("token"), (int, float)):
                n["token"] += int(l["token"])
                n["co_do"] += 1
                cong["token"] += int(l["token"])
            cong["so_luot"] += 1
            cong["giay"] += float(l.get("giay") or 0)
        if cong["so_luot"]:
            viec.append({"id": v.get("id") or t[:-5], "ten": str(v.get("ten") or "")[:80], "token": cong["token"], "quy_doi": cong["quy_doi"], "so_luot": cong["so_luot"],
                         "giay": round(cong["giay"]), "ngu_canh": int(v.get("ngu_canh") or 0) if v.get("phien") else 0})
    viec.sort(key=lambda x: -x["token"])
    nen = {"token": 0, "quy_doi": 0, "so_luot": 0}             # 1.4.2 (L07-13): lượt nền không gắn việc
    try:
        with open(os.path.join(os.path.dirname(thu), "token-nen.jsonl"), encoding="utf-8") as f_:
            for dong in f_:
                try:
                    x = json.loads(dong)
                except ValueError:
                    continue
                if float(x.get("luc") or 0) >= tu:
                    nen["token"] += int(x.get("token") or 0); nen["quy_doi"] += quy_doi(x); nen["so_luot"] += 1
    except OSError:
        pass
    return {"ngay": sorted(theo_ngay.values(), key=lambda x: x["ngay"]), "viec": viec[:8], "so_ngay": ngay, "nen": nen}


def quy_doi(l):
    """1.4.2 (L07-14): token QUY ĐỔI THEO GIÁ (đơn vị = 1 token vào). Bảng giá Claude: đọc đệm = 0,05 × giá vào, ghi đệm = 1,25 ×, ra = 5 ×.
    Token hiển thị cũ cộng đọc đệm 1:1 nên phóng ~3,5–4,6 lần so với chi phí thật."""
    try:
        return int(int(l.get("vao") or 0) + 0.05 * int(l.get("doc_dem") or 0) + 1.25 * int(l.get("ghi_dem") or 0) + 5 * int(l.get("ra") or 0))
    except (TypeError, ValueError):
        return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    a = sys.argv[1:]
    if not a or a[0] == "trang-thai":
        print(json.dumps(trang_thai(), ensure_ascii=False))
    elif a[0] == "gui":
        print(json.dumps(gui(ep="--ep" in a), ensure_ascii=False))
    elif a[0] == "xem":
        print(json.dumps(xem_hang(), ensure_ascii=False, indent=1))
    elif a[0] == "thong-ke":
        print(json.dumps(thong_ke(), ensure_ascii=False, indent=1))
    else:
        sys.exit(__doc__)
