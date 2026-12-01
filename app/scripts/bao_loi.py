#!/usr/bin/env python3
# © 2026 Studio dựng video. STUDIO-DUNG-VIDEO · BAN QUYEN.
# Phần mềm có bản quyền. CẤM sao chép, sửa đổi, dịch ngược, phân phối lại dưới mọi hình thức.
"""BÁO LỖI TỰ ĐỘNG (1.2.23) — Studio tự gửi lỗi kỹ thuật về máy chủ để nhà sản xuất sửa.

    ghi(loai, chu, buoc="", viec="")   → thêm vào hàng chờ trên máy (không bao giờ ném lỗi, không chặn)
    gui()                              → gửi một lô lên máy chủ (luồng nền của Studio gọi; mất mạng thì giữ lại, lùi dần)
    trang_thai()                       → {cho_phep, ly_do, cho_gui, da_gui, lan_cuoi, loi_cuoi}

Chỉ dùng thư viện chuẩn: studio/, v3/, scripts/ đều gọi được. Trước khi ghi, nội dung được LÀM SẠCH:
đường dẫn / tên tệp của người dùng → <tệp>, khoá / mã bản quyền / email → <ẩn>; trong thư mục app chỉ giữ đường tương đối.
Chỉ gửi khi người dùng đã đồng ý điều khoản có mục báo lỗi kỹ thuật, hoặc đã tự bật trong cài đặt; tắt trong cài đặt là không gửi.

CLI:  python bao_loi.py trang-thai | gui | ghi <loai> <chu> | thu-lam-sach <chu>
"""
import hashlib
import json
import os
import platform
import re
import sys
import time

APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.environ.get("STUDIO_DATA") or os.path.join(os.path.expanduser("~"), ".studio-edit-video")
THU_MUC = os.path.join(DATA, "bao-loi")
HANG = os.path.join(THU_MUC, "hang-cho.jsonl")
SO = os.path.join(THU_MUC, "so.json")
KHOA = os.path.join(THU_MUC, ".khoa")

TOI_DA_NGAY = 200              # báo cáo mới / ngày / máy
TOI_DA_HANG = 2 * 1024 * 1024  # byte hàng chờ
GOP_GIAY = 6 * 3600            # trùng chữ ký trong 6 giờ → chỉ tăng so_lan
LO = 50                        # báo cáo mỗi lần gửi
DAU_DIEU_KHOAN = "báo cáo lỗi kỹ thuật"     # câu có trong mục 5.4 điều khoản 1.1

_DUOI_TEP = r"(?:mp4|mov|m4v|mkv|avi|webm|mts|mxf|mp3|wav|m4a|aac|flac|ogg|opus|jpg|jpeg|png|webp|heic|gif|tif|tiff|psd|txt|docx?|pdf|srt|ass|ttf|otf|cube|json|zip)"


# ---------------------------------------------------------------- làm sạch
def _thay_app(s):
    """đường dẫn trong thư mục app → tương đối (v3/dung/ghep.py), mọi kiểu gạch, không phân biệt hoa thường trên Windows"""
    for goc in {APP, APP.replace("\\", "/"), APP.replace("/", "\\")}:
        if not goc:
            continue
        s = re.sub(re.escape(goc) + r"[\\/]?", "", s, flags=re.I if os.name == "nt" else 0)
    return s


def lam_sach(chu):
    s = str(chu or "")
    s = _thay_app(s)
    s = re.sub(r"(?i)\bBearer\s+\S+", "Bearer <ẩn>", s)
    s = re.sub(r"\bsk-[A-Za-z0-9_\-]{8,}", "<ẩn>", s)
    s = re.sub(r"\b[A-Z]{2,5}\d{3,}(?:-[A-Z0-9]{3,}){2,}\b", "<mã bản quyền>", s)
    s = re.sub(r"[\w.+-]+@[\w-]+\.[\w.-]+", "<email>", s)
    dau = r"(?:[A-Za-z]:[\\/]|\\\\|/(?:Users|home|Volumes|private|tmp|var/folders|mnt|media|run/media)/|~[/\\])"   # nhóm (?:…): gói khách không chứa chuỗi đường dẫn trần
    s = re.sub(r"([\"'])" + dau + r"[^\"'\r\n]*\1", r"\1<tệp>\1", s)                    # đường trong ngoặc (có dấu cách)
    s = re.sub(r"(?<![\w.])" + dau + r"[^\s\"'<>|]*", "<tệp>", s)                        # đường trần
    s = re.sub(r"[^\s\"'<>|/\\]+\.(" + _DUOI_TEP + r")\b", lambda m: "<tệp>." + m.group(1).lower(), s, flags=re.I)
    for _ in range(4):                                                                   # mẩu tên thư mục có dấu cách còn sót: "<tệp> mục ABC\clip" → "<tệp>"
        s2 = re.sub(r"<tệp>[^\r\n\"'<>|:]{0,80}?[\\/][^\s\"'<>|]*", "<tệp>", s)
        if s2 == s:
            break
        s = s2
    s = s.strip()
    if len(s) > 4000:
        s = s[:1500] + "\n…\n" + s[-2400:]
    return s


def chu_ky(loai, chu):
    """cùng một lỗi trên nhiều lần / nhiều máy → cùng chữ ký (bỏ số, giờ, mã việc, hex)"""
    s = re.sub(r"\b[0-9a-f]{6,}\b", "#", chu.lower())
    s = re.sub(r"\d+", "#", s)
    s = re.sub(r"\s+", " ", s)[:600]
    return hashlib.sha1((loai + "|" + s).encode("utf-8")).hexdigest()[:20]


# ---------------------------------------------------------------- tệp
def _doc_json(p, mac=None):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return mac


def _ghi_nguyen_tu(p, noi_dung):
    tam = f"{p}.{os.getpid()}.tmp"
    with open(tam, "w", encoding="utf-8") as f:
        f.write(noi_dung)
        f.flush()
        try:
            os.fsync(f.fileno())
        except OSError:
            pass
    os.replace(tam, p)


class _Khoa:
    """khoá liên tiến trình bằng tệp O_EXCL; khoá cũ > 30 s (tiến trình chết) thì gỡ"""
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
                    raise TimeoutError("khoá báo lỗi bận")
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
                    pass                                  # dòng ghi dở (mất điện) → bỏ
    except OSError:
        pass
    return ds


def _ghi_hang(ds):
    s = "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in ds)
    while len(s.encode("utf-8")) > TOI_DA_HANG and ds:
        ds = ds[1:]
        s = "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in ds)
    _ghi_nguyen_tu(HANG, s)


# ---------------------------------------------------------------- ghi
def ghi(loai, chu, buoc="", viec="", them=None):
    """thêm một báo lỗi vào hàng chờ. KHÔNG BAO GIỜ ném lỗi ra ngoài (báo lỗi không được làm hỏng việc chính). → True nếu đã ghi"""
    try:
        if os.environ.get("STUDIO_BAO_LOI") == "0":
            return False
        sach = lam_sach(chu)
        if not sach:
            return False
        if them:
            sach = (sach + "\n" + lam_sach(json.dumps(them, ensure_ascii=False)))[:4000]
        ky = chu_ky(str(loai), sach)
        bay_gio = time.time()
        with _Khoa():
            ds = _doc_hang()
            for x in reversed(ds):
                if x.get("chu_ky") == ky and bay_gio - x.get("dau", 0) < GOP_GIAY:
                    x["so_lan"] = int(x.get("so_lan", 1)) + 1
                    x["luc"] = time.strftime("%Y-%m-%d %H:%M:%S")
                    _ghi_hang(ds)
                    return True
            so = _doc_json(SO, {}) or {}
            ngay = time.strftime("%Y-%m-%d")
            if so.get("ngay") != ngay:
                so.update(ngay=ngay, moi_trong_ngay=0)
            if so.get("moi_trong_ngay", 0) >= TOI_DA_NGAY:
                return False
            so["moi_trong_ngay"] = so.get("moi_trong_ngay", 0) + 1
            ds.append({"loai": str(loai)[:40], "chu_ky": ky, "chu": sach, "buoc": lam_sach(buoc)[:60],
                       "viec": re.sub(r"[^\w-]", "", str(viec or ""))[:40], "so_lan": 1, "dau": bay_gio,
                       "luc": time.strftime("%Y-%m-%d %H:%M:%S")})
            _ghi_hang(ds)
            _ghi_nguyen_tu(SO, json.dumps(so, ensure_ascii=False))
        return True
    except Exception:
        return False


def ghi_ngoai_le(loai, e=None, buoc="", viec=""):
    """ngoại lệ đang xử lý → báo lỗi kèm 40 dòng traceback cuối (đã làm sạch)"""
    import traceback
    tb = traceback.format_exc() if e is None else "".join(traceback.format_exception(type(e), e, e.__traceback__))
    dong = tb.strip().splitlines()[-40:]
    return ghi(loai, "\n".join(dong), buoc, viec)


# ---------------------------------------------------------------- quyền gửi
def _cai_dat():
    return _doc_json(os.path.join(DATA, "cai-dat.json"), {}) or {}


def cho_phep():
    """→ (được gửi?, lý do). Tắt trong cài đặt thắng tất cả. Bật khi: tự bật trong cài đặt, hoặc đã đồng ý điều khoản có mục báo lỗi."""
    bl = _cai_dat().get("bao_loi")
    if bl == "tat":
        return False, "người dùng đã tắt báo lỗi tự động"
    if bl == "bat":
        return True, "người dùng đã bật báo lỗi tự động"
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import ban_quyen
        dk = ban_quyen.dieu_khoan()
        if dk.get("da_dong_y") and DAU_DIEU_KHOAN in (dk.get("noi_dung") or ""):
            return True, f"đã đồng ý điều khoản {dk.get('phien_ban')} (mục báo lỗi kỹ thuật)"
        return False, "chưa đồng ý điều khoản có mục báo lỗi kỹ thuật"
    except Exception as e:
        return False, f"chưa đọc được điều khoản ({type(e).__name__})"


def _cau_hinh():
    ch = {"he": f"{platform.system()} {platform.release()}", "may": platform.machine(), "py": platform.python_version(),
          "cpu": os.cpu_count()}
    try:
        if sys.platform == "win32":
            import ctypes

            class M(ctypes.Structure):
                _fields_ = [("l", ctypes.c_ulong), ("t", ctypes.c_ulong), ("tong", ctypes.c_ulonglong), ("con", ctypes.c_ulonglong),
                            ("a", ctypes.c_ulonglong), ("b", ctypes.c_ulonglong), ("c", ctypes.c_ulonglong), ("d", ctypes.c_ulonglong),
                            ("e", ctypes.c_ulonglong)]
            m = M(); m.l = ctypes.sizeof(M)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
            ch["ram_gb"] = round(m.tong / 2 ** 30, 1)
        elif sys.platform == "darwin":
            import subprocess
            r = subprocess.run(["sysctl", "-n", "hw.memsize"], capture_output=True, text=True, timeout=5)
            ch["ram_gb"] = round(int(r.stdout.strip()) / 2 ** 30, 1)
    except Exception:
        pass
    pc = _doc_json(os.path.join(DATA, "phan-cung.json"), {}) or {}
    enc = (pc.get("ma_hoa") or {}).get("enc")
    if enc:
        ch["ma_hoa"] = str(enc)[:30]
    return ch


# ---------------------------------------------------------------- gửi
def gui(ep=False):
    """gửi một lô ≤ LO báo cáo. Mất mạng / máy chủ bận → giữ hàng chờ, lùi dần 1→2→4…→60 phút. → dict kết quả"""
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
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import ban_quyen
        import urllib.error
        import urllib.request
        url = ban_quyen.goc().rstrip("/") + "/bao-loi.php"
        if not (url.startswith("https://") or url.startswith("http://127.0.0.1") or url.startswith("http://localhost")):
            return {"gui": 0, "loi": "chỉ gửi qua https"}
        than = {"ma": (ban_quyen._doc().get("ma") or "").strip(), "may": ban_quyen.ma_may(), "app": ban_quyen._phien_ban(),
                "he": platform.system(), "cau_hinh": _cau_hinh(),
                "ds": [{k: x.get(k) for k in ("loai", "chu_ky", "chu", "buoc", "viec", "so_lan", "luc")} for x in lo]}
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
        da = {(x.get("chu_ky"), x.get("dau")) for x in lo}
        try:
            with _Khoa():
                con = [x for x in _doc_hang() if (x.get("chu_ky"), x.get("dau")) not in da]
                _ghi_hang(con)
        except Exception:
            pass
        so.update(da_gui=so.get("da_gui", 0) + len(lo), lan_cuoi=time.strftime("%Y-%m-%d %H:%M:%S"), loi_cuoi="", lui=0, lan_sau=0)
        _luu_so(so)
        return {"gui": len(lo), "con": max(0, len(ds) - len(lo))}
    lui = min(60, max(1, so.get("lui", 0) * 2 or 1))
    if ma == 400:                       # mã bản quyền / dấu máy không hợp lệ (máy người bán, chưa kích hoạt) → thử lại sau 1 ngày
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
            "lan_cuoi": so.get("lan_cuoi"), "loi_cuoi": so.get("loi_cuoi") or "", "cai_dat": _cai_dat().get("bao_loi") or "theo điều khoản"}


def xem_hang(n=20):
    """các báo cáo đang chờ gửi (đã làm sạch) — để người dùng xem đúng thứ sẽ gửi"""
    return [{k: x.get(k) for k in ("loai", "buoc", "so_lan", "luc", "chu")} for x in _doc_hang()[-n:]]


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
    elif a[0] == "ghi" and len(a) >= 3:
        print(json.dumps({"ok": ghi(a[1], a[2], *(a[3:5]))}, ensure_ascii=False))
    elif a[0] == "xem":
        print(json.dumps(xem_hang(), ensure_ascii=False, indent=1))
    elif a[0] == "thu-lam-sach" and len(a) >= 2:
        print(lam_sach(a[1]))
    else:
        sys.exit(__doc__)
