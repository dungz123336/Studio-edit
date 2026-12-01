# -*- coding: utf-8 -*-
# © 2026 Studio dựng video. STUDIO-DUNG-VIDEO · BAN QUYEN.
"""CẦU NỐI Studio (giao diện, phiếu, trò chuyện Claude của 1.2.x) ↔ LÕI 1.3 (v3/).

v2/st.py chuyển các lệnh `nhanh …` sang đây (tiến trình riêng — v2 và v3 trùng tên mô-đun nên không import chung).
    python v3/cau_noi.py doc            đọc video (proxy 540p, lời, mặt, cắt lặng) → in BẢN TÓM TẮT + từ điển công cụ cho AI
    python v3/cau_noi.py tron           chuẩn hoá công thức + máy kiểm → dựng → 8 khung xem lại + 3 bìa → in đường ảnh cho AI nhìn
    python v3/cau_noi.py khung --tu A --den B [--fps N] [--o-lon]   AI nhìn kỹ một đoạn (giây gốc) → doc/soi-A-B.jpg
    python v3/cau_noi.py giao [--bia N] kiểm kỹ thuật → chép video + bìa ra thư mục giao → đóng phiếu → báo Studio
Lệnh dài chạy NỀN (sống qua giới hạn 10 phút của một lệnh Bash): quá ~9 phút thì in "VẪN ĐANG CHẠY" (mã 75) — chạy lại đúng lệnh để chờ tiếp.
Phiếu (phieu.json) ghi đúng định dạng cũ (mốc 0.1…7.3) để thanh tiến độ của Studio chạy như trước.
"""
import contextlib
import argparse, glob, json, os, re, shutil, subprocess, sys, time, traceback, unicodedata

V3 = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, V3)
import chung

SKILL = chung.SKILL
CHO_TOI_DA = float(os.environ.get("STUDIO_CHO_TOI_DA", "540"))
PHAN_DOC = ["0.1", "0.2", "1.1", "1.2", "1.3", "1.4", "2.1"]
PHAN_TU_DUY = ["2.2", "2.3", "3.1", "3.2", "3.3", "3.4", "3.5", "3.6"]
PHAN_DUNG_TRON = ["4.1", "4.2", "5.1", "5.2", "6.1", "6.2", "6.3", "6.4", "6.5", "6.6"]
PHAN_DUNG_GIAO = ["5.3", "6.7", "7.1", "7.2", "7.3"]


# ───────────────────────────────────────────── phiếu (định dạng 1.2.x)
def _con_tro():
    return os.environ.get("QUY_TRINH_PHIEU2", "").strip() or os.path.join(SKILL, ".phieu2-hien-tai")


def doc_phieu():
    try:
        d = open(_con_tro(), encoding="utf-8").read().strip()
    except OSError:
        d = ""
    ph = chung.doc_json(os.path.join(d, "phieu.json")) if d else None
    if not ph:
        print("CHẶN: chưa có phiếu. Chạy trước: python v2/st.py bat-dau <ten> --video <file> --ho-so <hồ sơ>")
        sys.exit(2)
    return ph


def _du_an_hien_tai():
    """thư mục dự án của phiếu đang mở | None — KHÔNG thoát khi chưa có phiếu (lệnh xem mẫu chạy được cả khi chưa mở việc)"""
    try:
        d = open(_con_tro(), encoding="utf-8").read().strip()
    except OSError:
        return None
    return d if d and os.path.isfile(os.path.join(d, "phieu.json")) else None


def luu_phieu(ph):
    chung.ghi_json(os.path.join(ph["du_an"], "phieu.json"), ph)


def danh_dau(ph, ds, cong_cu, ghi_chu=None):
    bay = time.strftime("%Y-%m-%d %H:%M:%S")
    for b in ds:
        ph.setdefault("buoc", {})[b] = {"luc": bay, "t": time.time(), "dau_ra": "", "sha": "", "cong_cu": cong_cu, "giay_chay": None,
                                       "ghi_chu": ghi_chu, "loi": "1.3"}
    luu_phieu(ph)


def ghi_cong(ph, so, dat, loi=None):
    ph.setdefault("cong", {})[str(so)] = {"luc": time.strftime("%Y-%m-%d %H:%M:%S"), "dat": bool(dat), "loi": loi or []}
    luu_phieu(ph)


def _log(du_an):
    return lambda d, m=None: chung.log(du_an if m is not None else du_an, m if m is not None else d)


# ───────────────────────────────────────────── hồ sơ 1.2.x → hồ sơ lõi 1.3
def chuan_bi_ho_so(ho_so):
    """đọc cau-hinh.json / phong-cach.md / gop-y / token.json của hồ sơ Studio → nao/ca-nhan/<hs>/ho-so.json (lõi đọc)"""
    tm = os.path.join(chung.duong("ho_so"), ho_so or "")
    if not ho_so or not os.path.isdir(tm):
        return None
    ch = chung.doc_json(os.path.join(tm, "cau-hinh.json"), {}) or {}
    khoa = ch.get("khoa") or []
    khoa = khoa if isinstance(khoa, list) else [k for k, v in (khoa.items() if isinstance(khoa, dict) else []) if v]
    mau, chu = ch.get("mau") or {}, ch.get("chu") or {}
    gu = ""
    try:
        gu = open(os.path.join(tm, "phong-cach.md"), encoding="utf-8").read().strip()[:1800]
    except OSError:
        pass
    tk = chung.doc_json(os.path.join(tm, "token.json"), {}) or {}
    gy = chung.doc_json(os.path.join(tm, "gop-y-v2.json"))
    gy = (gy if isinstance(gy, list) else (gy or {}).get("ds") or []) if gy else []
    hs = {"ten": (ch.get("kenh") or {}).get("ten") or ho_so,
          "mau": {"nhan": mau.get("nhan") or "", "nhan2": mau.get("nhan2") or "", "khoa": "mau_nhan" in khoa},
          "font": {"tieu_de": chu.get("title_to") or "", "phu_de": chu.get("phu_de") or "", "khoa": bool({"font_phu_de", "font_tieu_de"} & set(khoa))},
          "mau_khoa": mau.get("nhan") if "mau_nhan" in khoa else None,
          "font_khoa": {k: chu.get(v) for k, v in (("phu_de", "phu_de"), ("tieu_de", "title_to")) if f"font_{k}" in khoa and chu.get(v)} or None,
          "gu": gu, "ghi_chu": tk.get("luat_cung_ghi") or [], "cam": tk.get("cam") or [],
          "luat_gu": ch.get("luat_gu") or {}, "gop_y": [g if isinstance(g, str) else (g.get("noi_dung") or g.get("cau") or "") for g in gy][-5:],
          "ban_giao": ch.get("ban_giao") or {},
          "mau_kenh": ch.get("mau_kenh") if isinstance(ch.get("mau_kenh"), dict) else None}     # 1.2.24: LUT + chuẩn da cố định của kênh
    chung.ghi_json(os.path.join(tm, "ho-so.json"), hs)
    return hs


# ───────────────────────────────────────────── chạy nền (sống qua giới hạn 10 phút / lệnh)
def _chay_nen(ph, buoc, them=()):
    """chạy `cau_noi.py _lam <buoc>` tách rời; chờ tối đa CHO_TOI_DA giây. → mã (0 xong, 1 lỗi, 75 còn chạy)"""
    d = ph["du_an"]
    tt = os.path.join(d, f".v3-{buoc}.json")
    st = chung.doc_json(tt) or {}
    pid = st.get("pid")
    dang = st.get("trang_thai") == "chay" and pid and _con_song(pid, st.get("bat_dau"))
    if st.get("trang_thai") == "chay" and pid and not dang:
        # 1.2.23 (E-13): lần trước chết khi không ai chờ (AI nhận mã 75 rồi chạy lại) → báo lý do TRƯỚC khi chạy lại, không lặng lẽ làm lại
        cd = _chan_doan_chet(d, buoc, st)
        print(f"! {buoc}: lần chạy trước dừng giữa chừng — {cd['loi']}", flush=True)
        for x in cd.get("duoi_log") or []:
            print("    | " + x, flush=True)
        _bao_loi_buoc(d, buoc, f"lần chạy trước chết khi không ai chờ ({cd.get('phan_loai')}; RAM trống {cd.get('ram_trong_gb')}/"
                               f"{cd.get('ram_tong_gb')} GB)")                                                   # BAO-LOI
    if not dang:
        env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8", V3_DU_AN=d)
        log = open(os.path.join(d, f"v3-{buoc}.log"), "a", encoding="utf-8")
        log.write(f"\n=== {time.strftime('%Y-%m-%d %H:%M:%S')} bắt đầu {buoc} ===\n"); log.flush()
        flags = (0x00000008 | 0x00000200 | 0x08000000) if os.name == "nt" else 0          # DETACHED | NEW_GROUP | NO_WINDOW
        p = subprocess.Popen([chung.python_nen(), os.path.abspath(__file__), "_lam", buoc, *them], stdout=log, stderr=subprocess.STDOUT,
                             stdin=subprocess.DEVNULL, cwd=SKILL, env=env, creationflags=flags, start_new_session=(os.name != "nt"))
        log.close()
        chung.ghi_json(tt, {"trang_thai": "chay", "pid": p.pid, "bat_dau": time.time(), "tao": _tao_luc(p.pid)})
        print(f"▶ {buoc}: máy đang làm (theo dõi: {os.path.join(d, 'nhat-ky.txt')})", flush=True)
    t0 = time.time()
    nk = os.path.join(d, "nhat-ky.txt")
    try:                                              # chỉ in nhật ký MỚI của lần chạy này
        da_in = len(open(nk, encoding="utf-8", errors="replace").read().splitlines())
    except OSError:
        da_in = 0
    while time.time() - t0 < CHO_TOI_DA:
        st = chung.doc_json(tt) or {}
        if st.get("trang_thai") == "chay" and st.get("pid") and _con_song(st["pid"], st.get("bat_dau")) and _im_lang(d, tt, st) > TREO_GIAY:
            # 1.2.19 (B3): WATCHDOG — tiến trình còn sống nhưng không có tiến độ TREO_GIAY → giết, ghi lỗi để AI chạy lại (không chờ mồ côi)
            if not _la_cua_minh(st["pid"], st.get("bat_dau")):
                # 1.2.23 (T2-04): không XÁC MINH được là tiến trình của bước này → KHÔNG giết (trước: None vẫn taskkill /T)
                chung.ghi_json(tt, dict(st, trang_thai="loi", luc=time.time(),
                                        loi=f"{buoc}: không xác minh được tiến trình {st['pid']} là của bước này (PID có thể đã bị hệ cấp lại) — "
                                            "máy KHÔNG tắt nó; chạy lại lệnh này"))
                chung.log(d, f"⚠ {buoc}: im {TREO_GIAY // 60} phút, tiến trình {st['pid']} không xác minh được → không tắt, ghi lỗi để chạy lại")
                return 1
            _giet(st["pid"])
            chung.ghi_json(tt, dict(st, trang_thai="loi", loi=f"treo ở bước {buoc}: không có tiến độ {TREO_GIAY // 60} phút — đã tắt, chạy lại lệnh này", luc=time.time()))
            chung.log(d, f"⛔ {buoc}: treo (im {TREO_GIAY // 60} phút) → đã tắt tiến trình {st['pid']}")
            _bao_loi_buoc(d, buoc, f"treo: không có tiến độ {TREO_GIAY // 60} phút — máy đã tắt tiến trình")     # BAO-LOI
            return 1
        try:
            dong = open(nk, encoding="utf-8", errors="replace").read().splitlines()
            for x in dong[da_in:]:
                if x.strip() and not re.search(r"Task finished|Terminating", x):   # 1.2.21: KHÔNG lọc CUDA|hevc @ — AI phải thấy dấu hiệu card lỗi
                    print("  " + x, flush=True)
            da_in = len(dong)
        except OSError:
            pass
        if st.get("trang_thai") in ("xong", "loi"):
            return _ma_ket_thuc(buoc, st)
        if st.get("pid") and not _con_song(st["pid"], st.get("bat_dau")):
            time.sleep(1.0)
            st = chung.doc_json(tt) or {}
            if st.get("trang_thai") not in ("xong", "loi"):
                # 1.2.23 (E-13): chết không để lại trạng thái (hết RAM, thư viện C sập, bị hệ giết) → đuôi log + RAM + phân loại cho AI
                cd = _chan_doan_chet(d, buoc, st)
                chung.ghi_json(tt, dict(st, trang_thai="loi", luc=time.time(), **cd))
                chung.log(d, f"⛔ {buoc}: {cd['loi']}")
                _bao_loi_buoc(d, buoc, f"tiến trình chết không để lại kết quả ({cd.get('phan_loai')}; RAM trống {cd.get('ram_trong_gb')}/"
                                       f"{cd.get('ram_tong_gb')} GB, video {cd.get('video_gb')} GB)")          # BAO-LOI
                return 1
            return _ma_ket_thuc(buoc, st)
        time.sleep(2.0)
    print(f"VẪN ĐANG CHẠY ({buoc}) — chạy lại ĐÚNG lệnh vừa rồi để chờ tiếp (máy không làm lại từ đầu).")
    return 75


def _ma_ket_thuc(buoc, st):
    """trạng thái cuối của bước nền → mã lệnh: xong 0 · lỗi 1 · CHỜ LƯỢT MÁY NẶNG 75.
    1.2.23 (T2-05): bước dừng vì v2/may_nang.MayBan (loai "cho": hàng máy nặng không nhúc nhích quá hạn chờ) KHÔNG phải lỗi việc — in
    "CHỜ LƯỢT MÁY NẶNG" (studio/dong_co nhận chữ này + `.v3-<bước>.json` loai "cho": không đếm vào số lần tự làm tiếp) và trả 75 như
    "VẪN ĐANG CHẠY": chạy lại đúng lệnh là xếp hàng tiếp (vé xếp hàng của may_nang vẫn giữ)."""
    if st.get("trang_thai") == "xong":
        return 0
    if st.get("loai") == "cho":
        print(f"CHỜ LƯỢT MÁY NẶNG ({buoc}) — máy đang bận dựng video khác: {st.get('loi') or 'hàng máy nặng chưa tới lượt'}. "
              "Việc này KHÔNG hỏng, chỗ xếp hàng vẫn giữ — chạy lại ĐÚNG lệnh vừa rồi để chờ tiếp.", flush=True)
        return 75
    return 1


# ───────────────────────────────────────────── BAO-LOI (1.2.23): bước dừng vì lỗi kỹ thuật → hàng chờ báo lỗi (scripts/bao_loi.py)
BAO_LAP_DUNG = 3             # "TRỌN: DỪNG" cùng một lỗi lặp ngần này lần (AI sửa không được) → báo nhà sản xuất MỘT lần


def _duoi_log_buoc(d, buoc, n=30):
    """n dòng cuối của v3-<buoc>.log (chỉ phần của lần chạy cuối) — đi kèm báo lỗi (bao_loi tự làm sạch đường dẫn/khoá)"""
    try:
        with open(os.path.join(d, f"v3-{buoc}.log"), "rb") as f:
            f.seek(0, 2); k = f.tell(); f.seek(max(0, k - 65536))
            s = f.read().decode("utf-8", "replace")
    except (OSError, TypeError):
        return []
    if "\n=== " in s:
        s = s[s.rfind("\n=== ") + 1:]
    return [x.rstrip() for x in s.splitlines() if x.strip()][-n:]


def _bao_loi(loai, chu, buoc="", d=None):
    """ghi một báo lỗi vào hàng chờ (Studio gửi nền). Không bao giờ làm hỏng việc chính; không ghi được thì ghi một dòng nhật ký
    dự án (không nuốt im lặng). → True nếu đã ghi"""
    try:
        sp = os.path.join(SKILL, "scripts")
        if sp not in sys.path:
            sys.path.append(sp)
        import bao_loi
        return bool(bao_loi.ghi(loai, chu, buoc=buoc, viec=os.environ.get("STUDIO_VIEC", "")))
    except Exception as ex:
        try:
            chung.log(d, f"(không ghi được báo lỗi: {type(ex).__name__}: {str(ex)[:160]})")
        except Exception:
            pass
        return False


def _bao_loi_buoc(d, buoc, loi, vet=None):
    """bước doc/tron/giao/hoc kết thúc LỖI KỸ THUẬT (ngoại lệ, tiến trình chết, treo) → báo lỗi: lỗi + vết + 30 dòng log cuối.
    Lỗi AI tự sửa được (máy chặn luật chất lượng, thiếu trường) KHÔNG báo ở đây (xem _dem_dung_lap)."""
    phan = [f"bước {buoc} dừng vì lỗi: {loi}"]
    if vet:
        phan += ["--- vết ---", str(vet)[-3000:]]
    duoi = _duoi_log_buoc(d, buoc)
    if duoi:
        phan += ["--- 30 dòng log cuối ---"] + duoi
    return _bao_loi("buoc_dung", "\n".join(phan), buoc=buoc, d=d)


def _dem_dung_lap(d, buoc, ds_loi):
    """'<BƯỚC>: DỪNG' (máy chặn / thiếu trường / che mặt) — AI sửa rồi chạy lại là bình thường; CÙNG một lỗi lặp ≥ BAO_LAP_DUNG lần
    = AI không tự thoát được → báo MỘT lần cho lỗi đó (đếm trong <dự án>/.bao-loi-dung.json). → True nếu lần này đã ghi báo lỗi"""
    try:
        ky = json.dumps(sorted({f"{l.get('id') or l.get('ma') or '?'}|{l.get('duong') or l.get('lop') or ''}"
                                for l in ds_loi if isinstance(l, dict)}), ensure_ascii=False)
    except Exception:
        return False
    if ky == "[]":
        return False
    p = os.path.join(d, ".bao-loi-dung.json")
    dem = chung.doc_json(p, {}) or {}
    dem = dem if isinstance(dem, dict) else {}
    x = dem.get(ky) if isinstance(dem.get(ky), dict) else {"n": 0}
    x["n"] = int(x.get("n") or 0) + 1
    da_ghi = False
    if x["n"] >= BAO_LAP_DUNG and not x.get("da_bao"):
        mo = "; ".join(f"[{l.get('id') or l.get('ma')}] {l.get('lop') or l.get('duong') or ''}: {str(l.get('mo_ta') or l.get('goi_y') or '')[:200]}"
                       for l in ds_loi[:8] if isinstance(l, dict))
        da_ghi = _bao_loi("buoc_dung", f"{buoc.upper()}: DỪNG lặp lại {x['n']} lần cùng một lỗi (AI sửa không được): {mo}", buoc=buoc, d=d)
        x["da_bao"] = True
    dem[ky] = x
    try:
        chung.ghi_json(p, dem)
    except Exception as ex:
        chung.log(d, f"(không ghi được bộ đếm DỪNG: {ex})")
    return da_ghi


TREO_GIAY = 45 * 60          # 45 phút không có dòng nhật ký mới (một lệnh ffmpeg 4K trên máy yếu có thể im 20-30 phút)


def _im_lang(d, tt, st):
    """giây từ tiến độ mới nhất (nhật ký / tệp trạng thái / lúc bắt đầu)"""
    moc = float(st.get("bat_dau") or 0)
    for p in (os.path.join(d, "nhat-ky.txt"), tt):
        try:
            moc = max(moc, os.path.getmtime(p))
        except OSError:
            pass
    return time.time() - moc if moc else 0.0


_LOAI_CHET = (   # (loại, mẫu trong đuôi log, câu cho AI) — 1.2.23 (E-13): AI đổi cách làm theo loại, không chạy lại y nguyên
    ("het_ram", r"MemoryError|Unable to allocate|out of memory|bad_alloc|cannot allocate memory|Not enough memory|ENOMEM|"
                r"onnxruntime.*(?:allocate|Failed to allocate)|CUDA out of memory",
     "HẾT RAM — đóng bớt việc/ứng dụng khác đang chạy, hoặc chia video dài thành đoạn ngắn hơn rồi chạy lại"),
    ("het_o", r"No space left|Errno 28|ENOSPC|There is not enough space on the disk|WinError 112",
     "Ổ ĐẦY — dọn ổ chứa dự án rồi chạy lại"),
    ("thieu_thu_vien", r"DLL load failed|ImportError|ModuleNotFoundError|WinError 126|WinError 193|Library not loaded|image not found",
     "THIẾU/HỎNG THƯ VIỆN — báo người dùng mở Bác sĩ máy (Tự sửa) rồi chạy lại"),
    ("thu_vien_c_sap", r"access violation|Segmentation fault|Fatal Python error|0xC0000005|0xC0000409|SIGSEGV|SIGABRT|Abort trap|Illegal instruction",
     "THƯ VIỆN MÁY (C) SẬP — chạy lại một lần; lặp lại đúng chỗ đó thì báo người dùng kèm đuôi log"),
    ("bi_he_giet", r"\bKilled\b|SIGKILL|signal 9|Terminated",
     "HỆ ĐIỀU HÀNH TẮT TIẾN TRÌNH (thường vì thiếu RAM) — đóng bớt ứng dụng / chia video rồi chạy lại"),
)


def _chan_doan_chet(d, buoc, st):
    """1.2.23 (E-13): tiến trình nền chết KHÔNG ghi trạng thái → {loi, phan_loai, goi_y, duoi_log (30 dòng cuối v3-<buoc>.log), ram_trong_gb,
    ram_tong_gb, video_gb, log}. Trước: chỉ 'tiến trình dừng giữa chừng', AI chạy lại y hệt 8 lần."""
    p_log = os.path.join(d, f"v3-{buoc}.log")
    duoi = []
    try:
        with open(p_log, "rb") as f:
            f.seek(0, 2); n = f.tell(); f.seek(max(0, n - 65536))
            s = f.read().decode("utf-8", "replace")
        if "=== " in s:                                    # chỉ phần của LẦN CHẠY này (mỗi lần mở có dòng "=== … bắt đầu …")
            s = s[s.rfind("\n=== ") + 1:] if "\n=== " in s else s
        duoi = [x.rstrip() for x in s.splitlines() if x.strip()][-30:]
    except OSError:
        pass
    ram_trong = ram_tong = None
    try:
        ram_trong, ram_tong = round(chung.ram_trong_gb(), 1), round(chung.ram_tong_gb(), 1)
    except Exception:
        pass
    co = 0.0
    try:
        v = chung.doc_json(os.path.join(d, "viec.json"), {}) or {}
        for n_ in v.get("nguon_goc_chinh") or [x.get("duong") for x in v.get("nguon") or [] if isinstance(x, dict)]:
            try:
                co += os.path.getsize(n_) / 1e9
            except (OSError, TypeError):
                pass
    except Exception:
        pass
    van = "\n".join(duoi)
    loai, goi_y = "khong_ro", "không rõ nguyên nhân — đọc đuôi nhật ký dưới; chạy lại một lần, lặp lại thì báo người dùng kèm đuôi log"
    for l_, mau_, cau_ in _LOAI_CHET:
        if re.search(mau_, van, re.I):
            loai, goi_y = l_, cau_
            break
    if loai == "khong_ro" and ram_trong is not None and ram_trong < 1.0:
        loai, goi_y = "nghi_het_ram", f"máy chỉ còn {ram_trong} GB RAM trống — nhiều khả năng hết RAM: đóng bớt ứng dụng / chia video rồi chạy lại"
    loi = (f"tiến trình bước {buoc} dừng giữa chừng không để lại kết quả — {goi_y}"
           + (f" (RAM trống {ram_trong}/{ram_tong} GB" if ram_trong is not None else " (") + (f", video nguồn {co:.1f} GB)" if co else ")")
           + f"; nhật ký đầy đủ: {p_log}")
    return {"loi": loi, "phan_loai": loai, "goi_y": goi_y, "duoi_log": duoi, "ram_trong_gb": ram_trong, "ram_tong_gb": ram_tong,
            "video_gb": round(co, 2), "log": p_log}


def _giet(pid):
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(int(pid))], capture_output=True, creationflags=0x08000000)
        else:
            import signal
            try:
                os.killpg(int(pid), signal.SIGKILL)
            except Exception:
                os.kill(int(pid), signal.SIGKILL)
    except Exception:
        pass


def _job_win(p):
    """Windows: gắn tiến trình p vào một Job Object có KILL_ON_JOB_CLOSE → mọi tiến trình con/cháu nó sinh ra thuộc job; đóng job = giết
    CẢ CÂY (kể cả cháu đã mất cha như yt-dlp, ffmpeg ghép), và tiến trình gọi chết thì cây chết theo. → handle job | None"""
    import ctypes
    from ctypes import wintypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)

    class _CoBan(ctypes.Structure):
        _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64), ("LimitFlags", wintypes.DWORD),
                    ("MinimumWorkingSetSize", ctypes.c_size_t), ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                    ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD), ("SchedulingClass", wintypes.DWORD)]

    class _IO(ctypes.Structure):
        _fields_ = [(t, ctypes.c_uint64) for t in ("r", "w", "o", "rb", "wb", "ob")]

    class _MoRong(ctypes.Structure):
        _fields_ = [("BasicLimitInformation", _CoBan), ("IoInfo", _IO), ("ProcessMemoryLimit", ctypes.c_size_t),
                    ("JobMemoryLimit", ctypes.c_size_t), ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]
    k32.CreateJobObjectW.restype = wintypes.HANDLE
    k32.CreateJobObjectW.argtypes = (ctypes.c_void_p, wintypes.LPCWSTR)
    k32.SetInformationJobObject.argtypes = (wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD)
    k32.AssignProcessToJobObject.argtypes = (wintypes.HANDLE, wintypes.HANDLE)
    k32.CloseHandle.argtypes = (wintypes.HANDLE,)
    job = k32.CreateJobObjectW(None, None)
    if not job:
        return None
    tt = _MoRong()
    tt.BasicLimitInformation.LimitFlags = 0x2000                                  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    if not k32.SetInformationJobObject(job, 9, ctypes.byref(tt), ctypes.sizeof(tt)) or \
            not k32.AssignProcessToJobObject(job, wintypes.HANDLE(int(p._handle))):
        k32.CloseHandle(job)
        return None
    return job


def _dong_job(job, giet=False):
    import ctypes
    from ctypes import wintypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    if giet:
        k32.TerminateJobObject.argtypes = (wintypes.HANDLE, wintypes.UINT)
        k32.TerminateJobObject(wintypes.HANDLE(job), 1)
    k32.CloseHandle.argtypes = (wintypes.HANDLE,)
    k32.CloseHandle(wintypes.HANDLE(job))


# ───────────────────────────────────────────── 1.2.23 (E-06 vòng 2): việc nền GẮN với AI điều khiển nó
# Học (`_lam hoc`) chạy trong thư mục học, không có phiếu → Dừng / tắt Studio (studio/dong_co._giet_nang chỉ quét thư mục dự án theo phiếu) không
# thấy nó. Khi lệnh còn chạy tiền cảnh thì nó chết theo cây claude; GIỮA hai lần chạy lại (sau mã 75) thì không. Cách giữ: tiền cảnh tìm tiến trình
# AI (Claude Code: claude / node / bun) phía trên mình, truyền PID + lúc tạo cho tiến trình nền; tiến trình nền canh nó — AI mất (bấm Dừng,
# tắt Studio, Claude hết lượt) → ghi lỗi rõ, huỷ lệnh con đang chạy (tải link), tự tắt cả cây. Chạy lại sau đó: link đã tải + số đo giữ nguyên.
_HUY_LENH = __import__("threading").Event()       # đặt → chay_co_han tắt cả cây lệnh đang chạy (Mac: lệnh con ở phiên riêng, killpg nhóm mình không tới)
TEN_AI = re.compile(r"^(?:claude|node|bun)(?:\.exe)?$", re.I)
CANH_CHU_GIAY = 5.0


def _bang_tien_trinh():
    """{pid: (pid cha, tên tệp chạy)} của mọi tiến trình — Windows Toolhelp32 (hỏi thẳng nhân, không WMI), Mac `ps -A`. Lỗi → {}"""
    bang = {}
    try:
        if os.name == "nt":
            import ctypes
            from ctypes import wintypes

            class _PE(ctypes.Structure):
                _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD),
                            ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
                            ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", ctypes.c_long), ("dwFlags", wintypes.DWORD),
                            ("szExeFile", ctypes.c_wchar * 260)]
            k32 = ctypes.WinDLL("kernel32", use_last_error=True)
            k32.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
            k32.CreateToolhelp32Snapshot.argtypes = (wintypes.DWORD, wintypes.DWORD)
            k32.Process32FirstW.argtypes = k32.Process32NextW.argtypes = (ctypes.c_void_p, ctypes.POINTER(_PE))
            k32.CloseHandle.argtypes = (ctypes.c_void_p,)
            h = k32.CreateToolhelp32Snapshot(0x2, 0)                 # TH32CS_SNAPPROCESS
            if not h or h == ctypes.c_void_p(-1).value:
                return {}
            try:
                pe = _PE(); pe.dwSize = ctypes.sizeof(_PE)
                ok = k32.Process32FirstW(h, ctypes.byref(pe))
                while ok:
                    bang[int(pe.th32ProcessID)] = (int(pe.th32ParentProcessID), pe.szExeFile)
                    ok = k32.Process32NextW(h, ctypes.byref(pe))
            finally:
                k32.CloseHandle(h)
        else:
            r = subprocess.run(["ps", "-A", "-o", "pid=,ppid=,comm="], capture_output=True, text=True, timeout=20)
            for dong in (r.stdout or "").splitlines():
                p = dong.split(None, 2)
                if len(p) == 3 and p[0].isdigit() and p[1].isdigit():
                    bang[int(p[0])] = (int(p[1]), os.path.basename(p[2].strip()))
    except Exception:
        return {}
    return bang


def _tim_chu_ai(pid=None):
    """tiến trình AI (Claude Code) gần nhất phía trên pid (mặc định: tiến trình này) → (pid, lúc tạo) | None (chạy tay ngoài AI, hệ không cho
    hỏi). Cha mang PID đã bị hệ cấp lại (tạo SAU con) → dừng dò (không nhận nhầm)."""
    bang = _bang_tien_trinh()
    cur = int(pid or os.getpid())
    tao_cur = _tao_luc(cur)
    for _ in range(24):
        if cur not in bang:
            return None
        cha = bang[cur][0]
        if not cha or cha == cur or cha not in bang:
            return None
        tao_cha = _tao_luc(cha)
        if tao_cha and tao_cur and tao_cha > tao_cur + 1.0:
            return None
        if TEN_AI.match(bang[cha][1] or ""):
            return cha, (tao_cha or time.time())
        cur, tao_cur = cha, tao_cha
    return None


def _canh_chu(chu_pid, chu_tao, d, tt, xong, khi_mat=None, nhip=None):
    """luồng canh: AI điều khiển (chu_pid, tạo lúc chu_tao) còn sống? Mất → ghi tt 'loi' (lý do rõ cho lần chạy lại), log, đặt _HUY_LENH, rồi
    khi_mat() — mặc định tắt cả cây của tiến trình này. xong: threading.Event đặt khi việc đã xong (không ghi đè kết quả)."""
    import threading
    nhip = CANH_CHU_GIAY if nhip is None else nhip

    def _tat_ca_cay():
        time.sleep(3.0)                                   # chay_co_han thấy _HUY_LENH → tắt cây lệnh con (tải link) trước
        _giet(os.getpid())                                # Windows taskkill /T; Mac killpg nhóm của mình (nền chạy start_new_session)
        os._exit(3)

    def _vong():
        while not xong.is_set():
            if not _con_song(chu_pid, chu_tao):
                if xong.is_set():
                    return
                ly_do = (f"AI điều khiển (tiến trình {chu_pid}) đã dừng — người dùng bấm Dừng, tắt Studio, hoặc Claude hết lượt — nên máy "
                         "tắt việc học nền (không chạy mồ côi). Chạy lại đúng lệnh để học tiếp: link đã tải và số đo đã xong được giữ")
                try:
                    chung.ghi_json(tt, {"trang_thai": "loi", "loi": ly_do, "luc": time.time()})
                except Exception as ex:
                    print(f"(không ghi được trạng thái: {ex})", flush=True)
                chung.log(d, "⛔ " + ly_do)
                _HUY_LENH.set()
                (khi_mat or _tat_ca_cay)()
                return
            xong.wait(nhip)

    t = threading.Thread(target=_vong, daemon=True, name="canh_chu_ai")
    t.start()
    return t


def chay_co_han(cmd, han=None, im_toi_da=None, cwd=None, env=None, nhap=None, theo_doi=None, du_an=None, buoc=""):
    """1.2.23 (T2-11): chạy lệnh có thể sinh tiến trình CHÁU (taivideo → yt-dlp → ffmpeg, claude → bash, bao.py) với HẠN THẬT.
    subprocess.run(timeout) trên Windows chỉ giết con trực tiếp rồi communicate() chờ ống KHÔNG hạn (cháu kế thừa ống) → treo vô hạn,
    cháu thành mồ côi. Ở đây: stdout/stderr ghi ra TỆP tạm (cháu giữ handle cũng không chặn ai), Windows gắn Job Object (giết cả cây),
    Mac phiên/nhóm tiến trình riêng (killpg). Hết `han` giây tổng, hoặc `im_toi_da` giây không tiến (cỡ stdout/stderr + theo_doi() không đổi)
    → giết CẢ CÂY, trả 124. Xong bình thường cũng dọn cháu còn sót. nhap: bytes đưa vào stdin. → (mã, stdout, stderr) như chung.sh."""
    import tempfile
    e = dict(os.environ)
    e.setdefault("PYTHONUTF8", "1"); e.setdefault("PYTHONIOENCODING", "utf-8")
    if env:
        e.update(env)
    tm = tempfile.mkdtemp(prefix="studio-lenh-")
    p_out, p_err, p_in = (os.path.join(tm, x) for x in ("out", "err", "in"))
    f_in = None
    try:
        if nhap is not None:
            with open(p_in, "wb") as f:
                f.write(nhap if isinstance(nhap, bytes) else str(nhap).encode("utf-8"))
            f_in = open(p_in, "rb")
        with open(p_out, "wb") as f_out, open(p_err, "wb") as f_err:
            try:
                p = subprocess.Popen([str(c) for c in cmd], stdout=f_out, stderr=f_err, stdin=f_in or subprocess.DEVNULL, cwd=cwd, env=e,
                                     creationflags=(0x08000000 | 0x00000200) if os.name == "nt" else 0,   # NO_WINDOW | NEW_PROCESS_GROUP
                                     start_new_session=(os.name != "nt"))
            except OSError as ex:
                return 127, "", f"{type(ex).__name__}: {ex}"
            job = None
            if os.name == "nt":
                try:
                    job = _job_win(p)
                except Exception as ex:
                    job = None
                    if du_an:
                        chung.log(du_an, f"(không gắn được Job Object cho {buoc or 'lệnh'}: {type(ex).__name__} — hết hạn sẽ tắt bằng taskkill /T)")
            t0 = luc_tien = time.time()
            dau = None
            ly_do = None
            while True:
                try:
                    p.wait(timeout=1.0)
                    break
                except subprocess.TimeoutExpired:
                    pass
                if _HUY_LENH.is_set():                      # 1.2.23 (E-06 vòng 2): AI điều khiển đã dừng → tắt cả cây lệnh đang chạy
                    ly_do = "ĐÃ HUỶ (AI điều khiển đã dừng)"
                    break
                if han and time.time() - t0 > han:
                    ly_do = f"QUÁ HẠN {int(han)} s"
                    break
                if im_toi_da:
                    try:
                        moi = (os.path.getsize(p_out), os.path.getsize(p_err), theo_doi() if theo_doi else None)
                    except Exception:
                        moi = dau
                    if moi != dau:
                        dau, luc_tien = moi, time.time()
                    elif time.time() - luc_tien > im_toi_da:
                        ly_do = f"ĐỨNG IM {int(im_toi_da)} s không tiến"
                        break
            if ly_do:                                       # giết CẢ CÂY rồi mới đọc (đọc tệp — không chờ ống)
                if job:
                    _dong_job(job, giet=True); job = None
                _giet(p.pid)
                try:
                    p.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    pass
                if du_an:
                    chung.log(du_an, f"⛔ {buoc or 'lệnh'}: {ly_do} → đã tắt cả cây tiến trình")
            elif os.name != "nt":
                try:                                        # dọn cháu còn sót trong nhóm (xong bình thường)
                    import signal
                    os.killpg(p.pid, signal.SIGKILL)
                except Exception:
                    pass
            if job:
                _dong_job(job)                              # KILL_ON_JOB_CLOSE: cháu còn sót chết theo
        out = open(p_out, "rb").read().decode("utf-8", "replace")
        err = open(p_err, "rb").read().decode("utf-8", "replace")
        if ly_do:
            return 124, out, f"{ly_do}\n{err}"
        return p.returncode, out, err
    finally:
        if f_in:
            f_in.close()
        shutil.rmtree(tm, ignore_errors=True)


@contextlib.contextmanager
def _giu_may(viec, d):
    """1.2.19 (B3): CHỖ NẶNG của máy (v2/may_nang, có từ 1.2.12 nhưng lõi 1.3 chưa gọi) — phần máy nặng của các video chạy TUẦN TỰ
    theo sức máy (1 chỗ với ≤8 luồng/<16 GB), hết giẫm nhau gây CUDA kẹt. Chờ chừng nào hàng còn nhúc nhích; `cho_toi_da=7200` = 2 giờ HÀNG
    KHÔNG NHÚC NHÍCH (1.2.23 T2-05, may_nang) → MayBan loai "cho" → lam() ghi `.v3-<bước>.json` loai "cho", lệnh in "CHỜ LƯỢT MÁY NẶNG" (mã 75).
    Không nạp được may_nang → chạy không xếp hàng nhưng GHI NHẬT KÝ (không im lặng)."""
    try:
        v2, them = os.path.join(SKILL, "v2"), False
        if v2 not in sys.path:
            sys.path.append(v2); them = True    # APPEND, không chèn đầu: v2 cũng có gói `doc` → chèn đầu làm import doc.proxy lệch sang v2
        try:
            import may_nang as MN
        finally:
            if them:                            # gỡ ngay sau import: import sau này thiếu trong v3 phải báo lỗi, không lặng lẽ lấy từ v2
                try:
                    sys.path.remove(v2)
                except ValueError:
                    pass
    except Exception as ex:
        chung.log(d, f"⚠ không nạp được hàng máy nặng (v2/may_nang: {type(ex).__name__}: {str(ex)[:160]}) — bước {viec} chạy không xếp hàng")
        yield None
        return
    with MN.giu(viec, d, cho_toi_da=7200, log=lambda s, **k: chung.log(d, s)) as so:
        yield so


LECH_TAO_GIAY = 30.0          # tiến trình của bước được tạo TRƯỚC lúc ghi bat_dau; tạo muộn hơn quá ngưỡng này = PID đã bị hệ cấp lại


def _win_k32():
    import ctypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.OpenProcess.restype = ctypes.c_void_p
    k32.OpenProcess.argtypes = (ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong)
    k32.CloseHandle.argtypes = (ctypes.c_void_p,)
    k32.GetExitCodeProcess.argtypes = (ctypes.c_void_p, ctypes.POINTER(ctypes.c_ulong))
    k32.GetProcessTimes.argtypes = (ctypes.c_void_p,) + (ctypes.POINTER(ctypes.c_ulonglong),) * 4
    k32.GetTickCount64.restype = ctypes.c_ulonglong
    return ctypes, k32


def _tao_luc(pid):
    """1.2.23 (T2-04): thời điểm (epoch) hệ TẠO tiến trình pid — Windows GetProcessTimes (hỏi thẳng nhân, tức thì), Mac `ps -o etime=`.
    Không hỏi được → None."""
    try:
        pid = int(pid)
        if os.name == "nt":
            ctypes, k32 = _win_k32()
            h = k32.OpenProcess(0x1000, False, pid)            # PROCESS_QUERY_LIMITED_INFORMATION
            if not h:
                return None
            try:
                tao, het, nhan, nguoi = (ctypes.c_ulonglong() for _ in range(4))
                if not k32.GetProcessTimes(h, ctypes.byref(tao), ctypes.byref(het), ctypes.byref(nhan), ctypes.byref(nguoi)):
                    return None
                return tao.value / 1e7 - 11644473600.0            # FILETIME (100 ns từ 1601) → epoch
            finally:
                k32.CloseHandle(h)
        r = subprocess.run(["ps", "-o", "etime=", "-p", str(pid)], capture_output=True, text=True, timeout=10)
        s = (r.stdout or "").strip()
        m = re.match(r"^(?:(\d+)-)?(?:(\d+):)?(\d+):(\d+)$", s)
        if not m:
            return None
        ngay, gio, phut, giay = (int(x or 0) for x in m.groups())
        return time.time() - (((ngay * 24 + gio) * 60 + phut) * 60 + giay)
    except Exception:
        return None


def _boot_luc():
    """epoch lúc máy khởi động gần nhất — Windows GetTickCount64, Mac `sysctl -n kern.boottime`. Không đọc được → None."""
    try:
        if os.name == "nt":
            _, k32 = _win_k32()
            return time.time() - k32.GetTickCount64() / 1000.0
        r = subprocess.run(["sysctl", "-n", "kern.boottime"], capture_output=True, text=True, timeout=10)
        m = re.search(r"sec\s*=\s*(\d+)", r.stdout or "")
        return float(m.group(1)) if m else None
    except Exception:
        return None


def _con_song(pid, bat_dau=None):
    """tiến trình pid còn sống? Có bat_dau (lúc bước ghi trạng thái 'chay') → 1.2.23 (T2-04) xác minh ĐÚNG tiến trình của bước:
    bước bắt đầu trước lần khởi động máy gần nhất = đã chết; tiến trình mang pid được tạo SAU bat_dau = PID đã bị hệ cấp lại → coi là chết
    (trước: chỉ xem PID có tồn tại → sau khởi động lại, Chrome mang PID cũ làm AI chờ tới 45 phút)."""
    try:
        pid = int(pid)
        if pid <= 0:
            return False
        if os.name == "nt":
            song = None
            try:
                ctypes, k32 = _win_k32()
                h = k32.OpenProcess(0x1000, False, pid)
                if not h:
                    song = (ctypes.get_last_error() == 5) and bat_dau is None   # ACCESS_DENIED: có nhưng của tài khoản khác → không phải bước của mình
                else:
                    try:
                        ma = ctypes.c_ulong()
                        song = (not k32.GetExitCodeProcess(h, ctypes.byref(ma))) or ma.value == 259   # STILL_ACTIVE
                    finally:
                        k32.CloseHandle(h)
            except (OSError, AttributeError, ValueError):
                r = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True, timeout=20, creationflags=0x08000000)
                song = re.search(rf"^\S+(\.exe)?\s+{pid}\s", r.stdout or "", re.M) is not None
            if not song:
                return False
        else:
            try:
                os.kill(pid, 0)
            except PermissionError:
                if bat_dau is not None:
                    return False
        if bat_dau:
            bd = float(bat_dau)
            boot = _boot_luc()
            if boot and bd < boot - 5:
                return False
            tao = _tao_luc(pid)
            if tao and tao > bd + LECH_TAO_GIAY:
                return False
        return True
    except Exception:
        return False


def _la_cua_minh(pid, bat_dau=None):
    """1.2.23 (T2-04): được phép GIẾT pid không? True chỉ khi XÁC MINH được là tiến trình của bước này (thời điểm tạo khớp bat_dau,
    hoặc dòng lệnh là cau_noi). Không xác minh được (PowerShell bị chặn / WMI hỏng) → False: KHÔNG bao giờ giết mù (trước: None = giết →
    taskkill /T có thể tắt trình duyệt / explorer của khách)."""
    if bat_dau:
        tao = _tao_luc(pid)
        if tao is not None:
            boot = _boot_luc()
            return tao <= float(bat_dau) + LECH_TAO_GIAY and not (boot and float(bat_dau) < boot - 5)
    return _la_con_cau_noi(pid) is True


def _la_con_cau_noi(pid):
    """1.2.19: PID có thể bị hệ tái dùng cho tiến trình khác → trước khi giết, xem dòng lệnh có phải cau_noi.py _lam không.
    Không hỏi được (hệ thiếu công cụ) → None. 1.2.23 (T2-04): nơi quyết GIẾT dùng _la_cua_minh (None = không giết)."""
    try:
        if os.name == "nt":
            r = subprocess.run(["powershell", "-NoProfile", "-Command",
                                f"(Get-CimInstance Win32_Process -Filter 'ProcessId={int(pid)}').CommandLine"],
                               capture_output=True, text=True, timeout=20, creationflags=0x08000000)
        else:
            r = subprocess.run(["ps", "-o", "args=", "-p", str(int(pid))], capture_output=True, text=True, timeout=20)
        s = (r.stdout or "").strip()
        if not s:
            return None
        return "cau_noi" in s
    except Exception:
        return None


# ───────────────────────────────────────────── viec.json của lõi (từ phiếu)
def _ghep_nguon_chinh(du_an, ds, xuat_4k=False, giu_fps=False):
    """nhiều clip người nói = một video: nối thành một file (cache theo băm danh sách + cờ).
    Mặc định 1080 cạnh ngắn, 30 fps; 1.2.21: xuat_4k → theo cỡ clip đầu (không thu), giu_fps → theo fps clip đầu (khách yêu cầu 4K/60 fps
    không còn bị ép 1080/30 ngay từ bước nối). Lọc màu vào từng clip (HDR→SDR, 10-bit→8-bit) — chung.loc_mau_vao."""
    cache = os.path.join(du_an, "cache"); os.makedirs(cache, exist_ok=True)
    chung.don_tep_tam(cache)
    ra = os.path.join(cache, f"nguon-ghep-{chung.bam([chung.bam(p) for p in ds] + [bool(xuat_4k), bool(giu_fps), 'v2'])}.mp4")
    if os.path.isfile(ra) and os.path.getsize(ra) > 10000:
        return ra
    tt = {p: _doc_nguon(p) for p in ds}                     # 1.2.23 (T2-13): mọi clip đọc được TRƯỚC khi nối (không khung giả 1080×1920)
    i0 = tt[ds[0]]
    doc_ = i0["h"] >= i0["w"]
    W, H = (1080, 1920) if doc_ else (1920, 1080)
    if xuat_4k and i0.get("w") and i0.get("h"):
        W, H = int(i0["w"]) // 2 * 2, int(i0["h"]) // 2 * 2
    fps = 30
    if giu_fps and i0.get("fps"):
        fps = round(float(i0["fps"]), 3)
        fps = int(fps) if abs(fps - round(fps)) < 0.01 else fps
    args, fl, tong = [], [], 0.0
    for k, p in enumerate(ds):
        args += ["-i", p]
        inf = tt[p]
        tong += float(inf.get("dur") or 0)
        lm = chung.loc_mau_vao(inf)
        fl.append(f"[{k}:v]" + (lm + "," if lm else "") + f"scale={W}:{H}:force_original_aspect_ratio=increase:out_color_matrix=bt709,crop={W}:{H},fps={fps},setsar=1,format=yuv420p[v{k}]")
        fl.append(f"[{k}:a]aformat=sample_rates=48000:channel_layouts=stereo[a{k}]" if inf.get("co_am")
                  else f"anullsrc=r=48000:cl=stereo,atrim=0:{inf.get('dur') or 1:.3f}[a{k}]")
    # 1.2.20: tiếng mỗi clip (AAC điện thoại) ngắn hơn hình vài chục ms → concat để HỞ mốc thời gian ở mỗi mối nối; tách WAV tuần tự
    # thì khoảng hở biến mất → tiếng chạy sớm dần (đo 02/11: +21/+61/+76 ms sau clip 2/3/4, khẩu hình lệch). Chèn im lặng đúng mốc.
    fl.append("".join(f"[v{k}][a{k}]" for k in range(len(ds))) + f"concat=n={len(ds)}:v=1:a=1[v][a0]")
    fl.append("[a0]aresample=async=1000:first_pts=0[a]")
    tam = ra + ".tmp.mp4"
    ma, err = chung.chay_ffmpeg([chung.duong("ffmpeg"), "-v", "error", "-y", "-nostdin", *args, "-filter_complex", ";".join(fl), "-map", "[v]", "-map", "[a]",
                                 "-c:v", "libx264", "-preset", "veryfast", "-crf", "16"] + chung.MAU_RA_BT709 + ["-c:a", "aac", "-b:a", "192k", tam],
                                du_an, f"nối {len(ds)} clip người nói ({W}x{H} @{fps})", dur=tong or None)
    if ma != 0 or not os.path.isfile(tam):
        raise RuntimeError("không nối được các clip người nói: " + err[-400:])
    os.replace(tam, ra)
    return ra


# 1.2.23 (E-03): hướng khung chỉ đổi khác nguồn khi yêu cầu NÓI RÕ tỉ lệ / hướng XUẤT. Tên nền tảng (YouTube, Shorts, TikTok…)
# hay chữ "ngang"/"dọc" trong câu khác ("chữ chạy ngang màn hình", "ngang hàng với mặt") KHÔNG đổi khung — AI đổi qua `khung` trong công thức.
# 1.2.23 (E-03 vòng 2): "ngang/dọc" + từ chỉ vị trí / so sánh / bộ phận ("video ngang hàng với mặt", "clip ngang tầm mắt", "bản ngang bằng mặt",
# "video dọc theo bờ biển") là câu TẢ NỘI DUNG, không phải hướng xuất → không đổi khung. Bản không dấu chỉ giữ từ không nhầm với từ thường
# (hang/tam/bang/nhau/voi/mat/theo…); câu mơ hồ → giữ nguồn (an toàn: không cắt hình), AI đổi bằng `khung` trong công thức.
_KHONG_PHAI_HUONG = (r"(?!\s+(?:hàng|tầm|bằng|nhau|ngửa|nhiên|ngược|qua|với|so|mặt|mắt|tai|vai|ngực|đầu|cằm|cổ|eo|hông|lưng|bụng|tay|chân|"
                     r"gối|theo|màn|người|chữ|dòng|sang|trên|dưới|giữa|cạnh|tới|đến|đường|bờ|sông|phố|"
                     r"hang|tam|bang|nhau|ngua|nhien|nguoc|voi|mat|theo)\b)")
# 1.2.23 (E-03 vòng 3): "video/clip/bản + ngang|dọc" ĐỨNG TRẦN không còn tính là hướng xuất — câu tả VIDEO PHỤ / chỗ đặt ("chèn đoạn clip
# ngang vào giữa video", "thêm b-roll là clip ngang", "đoạn phụ là video ngang quay cảnh biển", "chữ trong video ngang ở giữa") từng ép khung
# ngang, cắt 68 % video chính dọc. Nay hướng chỉ tính khi:
#   (a) "khung / tỉ lệ / khổ / định dạng + ngang|dọc";
#   (b) ĐỘNG TỪ xuất/làm/dựng/render/chuyển thành/đổi sang (+ video|clip|bản|dạng) + ngang|dọc; thành/muốn/cần chỉ khi có video|clip|bản|dạng
#       (xem E-03 đợt 2 ngay dưới);
#   (c) "video/clip/bản + ngang|dọc" ở ĐẦU vế câu (lời tả thành phẩm: "video ngang cho youtube", "Bản dọc nhé");
#   (d) 16:9 / 9:16 / landscape / portrait — trừ khi cùng vế có lời chèn/lồng/thêm/b-roll/phụ (tả video phụ).
# Câu mơ hồ → giữ hướng nguồn (không cắt hình); AI đổi bằng `khung` trong công thức (dòng KHUNG in sẵn).
_HUONG_KHUNG = r"(?:khung(?:\s+hình)?|tỉ\s+lệ(?:\s+khung)?|tỷ\s+lệ(?:\s+khung)?|ti\s+le|khổ(?:\s+hình)?|định\s+dạng|dinh\s+dang)\s+"
# 1.2.23 (E-03 đợt 2): "thành/thanh/muốn/cần" ĐỨNG TRẦN từng là động từ xuất → "thanh" (thanh đồ hoạ) khớp như "thành": "dựng video có
# thanh ngang ở dưới", "cần thanh ngang" ép khung ngang (cắt 68 % video dọc), "làm thanh dọc bên phải" ép dọc. Nay chia hai nhóm:
#   (b1) động từ xuất/làm/dựng/render/chuyển thành|sang/đổi thành|sang (+ ra/thành/một/cái/lại) (+ video|clip|bản|dạng) + hướng;
#   (b2) thành/thanh/muốn/cần (+ ra/một/cái/lại) + BẮT BUỘC video|clip|bản|dạng + hướng ("thành video dọc", "cần bản ngang").
# Thêm chốt: từ đồ hoạ (thanh, vạch, sọc, kẻ, viền) đứng NGAY TRƯỚC hướng → không tính (trừ "chuyen/doi thanh" không dấu = chuyển/đổi thành).
_DONG_TU_XUAT = (r"(?<!\w)(?:(?:xuất|xuat|làm|lam|dựng|dung|render|chuyển\s+(?:thành|sang)|chuyen\s+(?:thanh|sang)|đổi\s+(?:thành|sang)|"
                 r"doi\s+(?:thanh|sang))\s+(?:(?:ra|thành|một|1|cái|lại)\s+)?(?:(?:video|clip|bản|ban|dạng|dang)\s+)?"
                 r"|(?:thành|thanh|muốn|muon|cần|can)\s+(?:(?:ra|một|1|cái|lại)\s+)?(?:video|clip|bản|ban|dạng|dang)\s+)")
_DO_HOA_TRUOC = {"thanh", "vạch", "vach", "sọc", "soc", "kẻ", "ke", "viền", "vien"}
_DAU_VE = r"(?:^(?:video|clip|bản|ban)\s+)"
_CHEN_PHU = re.compile(r"(?<!\w)(?:chèn|chen|lồng|long|(?:thêm|them)(?!\s+(?:một\s+|1\s+)?(?:bản|ban)(?!\w))|b-?roll|phụ|phu|ghép|ghep|kèm|kem|đặt|dat|dùng|dung|lấy|lay)(?!\w)", re.I)
_KHONG_PHAI_HUONG3 = _KHONG_PHAI_HUONG[:-len(r")\b)")] + r"|man|hinh)\b)"


def _mau_huong(h):
    return re.compile(r"(?:" + _HUONG_KHUNG + "|" + _DONG_TU_XUAT + "|" + _DAU_VE + r")(?P<h>" + h + r")(?!\w)" + _KHONG_PHAI_HUONG3, re.I)


def _khop_huong(mau, ve):
    """mẫu hướng khớp trong vế, bỏ lần khớp mà từ ngay trước hướng là từ đồ hoạ (thanh/vạch/sọc/kẻ/viền) — trừ "chuyen|doi thanh" """
    for m in mau.finditer(ve):
        w = ve[:m.start("h")].split()[-2:]
        if w and w[-1] in _DO_HOA_TRUOC and not (w[-1] == "thanh" and len(w) > 1 and w[-2] in ("chuyen", "doi")):
            continue
        return True
    return False


KHUNG_DOC_RO = _mau_huong(r"(?:dọc|doc)")
KHUNG_NGANG_RO = _mau_huong(r"ngang")
_TI_LE_DOC = re.compile(r"\b9\s*[:/x×]\s*16\b|\bportrait\b|\bvertical\b", re.I)
_TI_LE_NGANG = re.compile(r"\b16\s*[:/x×]\s*9\b|\blandscape\b|\bhorizontal\b", re.I)
NEN_TANG_DOC = re.compile(r"\b(tiktok|reels?|shorts?)\b", re.I)
NEN_TANG_NGANG = re.compile(r"\byoutube\b(?!\s*shorts?)", re.I)
_VE_KHUNG = re.compile(r"[.;!?\n,]+|:\s|\s(?:nhưng|nhung|rồi|roi|và|va)\s")   # ":" chỉ tách khi có dấu cách sau (giữ "16:9")


def _noi_ro_huong(yc, mau, ti_le):
    """yêu cầu nói rõ hướng xuất này không: mẫu (a)(b)(c) hoặc tỉ lệ (d), ở một vế KHÔNG tả video phụ / chỗ đặt
    (vế có chèn/lồng/thêm/b-roll/phụ/ghép/đặt/dùng… → mơ hồ, bỏ qua — giữ nguồn)"""
    for ve in _VE_KHUNG.split(yc):
        ve = " ".join(ve.split())
        if not ve or _CHEN_PHU.search(ve):
            continue
        if _khop_huong(mau, ve) or ti_le.search(ve):
            return True
    return False


def _huong_khung(info, yc):
    """→ True nếu khung dọc. Nguồn quyết định; yêu cầu chỉ đổi khi nói rõ hướng XUẤT (xem chú thích E-03 vòng 3 ở trên).
    Nói rõ cả hai hướng: nếu một hướng là của NGUỒN ("chuyển video ngang thành video dọc") thì theo hướng kia; còn lại giữ nguồn."""
    nguon_doc = int(info.get("h") or 0) >= int(info.get("w") or 0)
    yc = chung.NFC(yc or "").lower()
    doc_ro = _noi_ro_huong(yc, KHUNG_DOC_RO, _TI_LE_DOC)
    ngang_ro = _noi_ro_huong(yc, KHUNG_NGANG_RO, _TI_LE_NGANG)
    if doc_ro != ngang_ro:
        return doc_ro
    if doc_ro and ngang_ro and re.search(r"(?<!\w)(?:chuyển|chuyen|đổi|doi|từ|tu)\s+(?:(?:video|clip|bản|ban)\s+)?"
                                         + (r"(?:dọc|doc)" if nguon_doc else r"ngang") + r"(?!\w)", yc):
        return not nguon_doc                              # "chuyển (video) <hướng nguồn> thành … <hướng kia>" → hướng kia
    return nguon_doc


def _phan_cat_khung(nguon_wh, khung_wh):
    """phần ảnh nguồn bị cắt khi phủ kín khung (scale cover + crop) → (chiều bị cắt 'ngang'|'doc'|None, tỉ lệ 0..1)"""
    try:
        sw, sh = float(nguon_wh[0]), float(nguon_wh[1]); kw, kh = float(khung_wh[0]), float(khung_wh[1])
        if min(sw, sh, kw, kh) <= 0:
            return None, 0.0
    except (TypeError, ValueError, IndexError):
        return None, 0.0
    a_n, a_k = sw / sh, kw / kh
    if abs(a_n - a_k) < 1e-3:
        return None, 0.0
    if a_n > a_k:                                         # nguồn "bè" hơn khung → mất hai bên
        return "ngang", 1.0 - a_k / a_n
    return "doc", 1.0 - a_n / a_k                         # nguồn "cao" hơn khung → mất trên/dưới


def _dong_khung(v):
    """dòng dữ liệu về khung cho AI: nguồn, khung việc, phần nguồn bị cắt, cách đổi (công thức `khung`)"""
    try:
        n0 = (v.get("nguon") or [{}])[0].get("duong")
        inf = chung.ffprobe(n0) or {}
    except Exception:
        inf = {}
    k = v.get("khung") or []
    if not (inf.get("w") and inf.get("h") and len(k) == 2):
        return []
    chieu, ti = _phan_cat_khung((inf["w"], inf["h"]), k)
    ra = [f"KHUNG: nguồn {inf['w']}×{inf['h']} → khung việc {k[0]}×{k[1]}"
          + (f" — khung khác hướng/tỉ lệ nguồn: máy CẮT {ti * 100:.0f}% {'hai bên' if chieu == 'ngang' else 'trên + dưới'} của hình gốc" if chieu else "")]
    yc = chung.NFC(v.get("yeu_cau") or "")
    nt = (NEN_TANG_DOC.findall(yc) or []) + (NEN_TANG_NGANG.findall(yc) or [])
    if nt:
        ra.append(f"  yêu cầu nhắc {', '.join(dict.fromkeys(x.lower() for x in nt))} — máy KHÔNG tự đổi khung theo tên nền tảng.")
    ra.append("  Muốn khung khác: ghi `\"khung\": [W, H]` (số chẵn) trong cong-thuc.json — máy dùng khung đó khi dựng và in phần hình gốc bị cắt.")
    return ra


def _ap_khung_cong_thuc(d, v):
    """1.2.23 (E-03): AI ghi `khung` [W, H] trong công thức → khung của việc theo AI (trước: khung việc luôn thắng, AI không sửa được
    khi máy đoán sai hướng). Ghi lại viec.json để chuẩn hoá/dựng dùng cùng một khung. → (v, dòng báo | None)"""
    ct = chung.doc_json(os.path.join(d, "cong-thuc.json"))
    k = ct.get("khung") if isinstance(ct, dict) else None
    if not (isinstance(k, (list, tuple)) and len(k) == 2):
        return v, None
    try:
        W, H = int(k[0]), int(k[1])
    except (TypeError, ValueError):
        return v, None
    if not (16 <= W <= 8192 and 16 <= H <= 8192):
        return v, None                                    # ngoài miền → hợp đồng (hop_dong) báo AI, máy giữ khung việc
    W2, H2 = W // 2 * 2, H // 2 * 2                       # yuv420p cần cạnh chẵn (giới hạn vật lý của bộ mã hoá)
    cu = list(v.get("khung") or [])
    if cu == [W2, H2]:
        return v, None
    v = dict(v, khung=[W2, H2])
    chung.ghi_json(os.path.join(d, "viec.json"), v)
    dong = f"khung theo công thức: {cu[0] if cu else '?'}×{cu[1] if cu else '?'} → {W2}×{H2}" + (" (làm chẵn cạnh)" if (W2, H2) != (W, H) else "")
    try:
        inf = chung.ffprobe((v.get("nguon") or [{}])[0].get("duong")) or {}
        chieu, ti = _phan_cat_khung((inf.get("w"), inf.get("h")), (W2, H2))
        if chieu:
            dong += f" — máy cắt {ti * 100:.0f}% {'hai bên' if chieu == 'ngang' else 'trên + dưới'} của hình gốc {inf.get('w')}×{inf.get('h')}"
    except Exception as ex:
        dong += f" (không đo được phần bị cắt: {type(ex).__name__})"
    chung.log(d, dong)
    return v, dong


def _doc_nguon(p, vai="chính"):
    """1.2.23 (T2-13): tệp nguồn phải ĐỌC ĐƯỢC trước khi làm gì tiếp → info ffprobe (có w, h > 0). Không thì LoiNguoiDung("nguon", lý do
    tiếng Việt): không có tệp / chỉ trên mây (OneDrive, iCloud — báo sớm, không để ffprobe/ffmpeg chờ tải) / ffprobe hết giờ / hỏng / không có
    luồng hình. Trước: `ffprobe(...) or {"w": 1080, "h": 1920}` → chạy tiếp với khung giả, hỏng khó hiểu ở bước sau."""
    ten = os.path.basename(str(p or "")) or str(p)
    if not p or not os.path.isfile(p):
        raise LoiNguoiDung("nguon", f"không thấy video {vai} {ten} (đã xoá / đổi tên / ổ ngoài bị rút?) — gửi lại tệp rồi chạy lại")
    ok, ly = chung.tep_tren_may(p)
    if not ok:
        raise LoiNguoiDung("nguon", f"video {vai} {ten}: {ly}")
    inf = chung.ffprobe(p)
    if not inf:
        raise LoiNguoiDung("nguon", f"không đọc được video {vai} {ten}: {chung.ly_do_ffprobe(p) or 'ffprobe không đọc được'}")
    if not (inf.get("w") and inf.get("h")):
        raise LoiNguoiDung("nguon", f"video {vai} {ten} không có luồng hình (chỉ có tiếng / tệp hỏng) — gửi tệp video khác")
    return inf


def chuan_bi_viec(ph):
    d = ph["du_an"]; tt = ph.get("thong_tin") or {}
    chinh = [chung.NFC(v) for v in tt.get("video") or []]
    phu = [chung.NFC(v) for v in tt.get("phu") or []]
    if not chinh:
        raise RuntimeError("phiếu không có video")
    for p in phu:                                         # 1.2.23 (T2-13): video phụ chỉ trên mây / mất → báo sớm (không chờ ffmpeg treo)
        if not os.path.isfile(p):
            raise LoiNguoiDung("nguon", f"không thấy video phụ {os.path.basename(p)} (đã xoá / đổi tên / ổ ngoài bị rút?) — gửi lại tệp")
        ok, ly = chung.tep_tren_may(p)
        if not ok:
            raise LoiNguoiDung("nguon", f"video phụ {os.path.basename(p)}: {ly}")
    xuat_4k, giu_fps = bool(tt.get("xuat_4k")), bool(tt.get("giu_fps"))          # 1.2.21: st.py đã tính từ lời khách / --4k → chép sang viec.json
    nguon_chinh = chinh[0] if len(chinh) == 1 else _ghep_nguon_chinh(d, chinh, xuat_4k, giu_fps)
    i0 = _doc_nguon(nguon_chinh)
    yc = tt.get("yeu_cau") or ""
    doc_ = _huong_khung(i0, yc)                           # 1.2.23 (E-03): theo NGUỒN; chỉ đổi khi yêu cầu nói rõ tỉ lệ / hướng xuất
    v = chung.doc_json(os.path.join(d, "viec.json")) or {}
    v.update({"ten": ph.get("ten"), "ho_so": ph.get("ho_so"), "yeu_cau": yc, "che_do": "ky",
              "nguon": [{"duong": nguon_chinh, "vai": "chinh"}] + [{"duong": p, "vai": "phu"} for p in phu],
              "nguon_goc_chinh": chinh, "khung": [1080, 1920] if doc_ else [1920, 1080], "fps": 30,
              "mau_video": tt.get("mau_video"), "mau_muc": tt.get("mau_muc"), "cho_chinh_mau": bool(tt.get("cho_chinh_mau")), "goi": tt.get("goi"),
              "xuat_4k": xuat_4k, "giu_fps": giu_fps})
    v.setdefault("buoc_xong", [])
    if tt.get("nhin"):                                    # mức nhìn khung (bat-dau --nhin thua|vua|day) → doc/khung.py
        v["nhin"] = tt["nhin"]
    v["ngon_ngu"] = _ngon_ngu_phieu(tt)                   # 1.2.23 (F-15): phiếu thiếu (bản cũ) = vi; "auto" = Whisper tự nhận
    chung.ghi_json(os.path.join(d, "viec.json"), v)
    return v


_MA_NGON_NGU = re.compile(r"^[a-z]{2,3}$")


def _ngon_ngu_phieu(tt):
    """1.2.23 (F-15): ngôn ngữ nhận lời của việc — phiếu `thong_tin.ngon_ngu` (st.py bat-dau --ngon-ngu). Thiếu / rỗng → "vi"
    (anh quyết: mặc định tiếng Việt). Sai dạng (phiếu sửa tay) → "vi" + ghi rõ lý do ra màn hình (không nuốt im lặng)."""
    x = (tt or {}).get("ngon_ngu")
    s = chung.NFC(str(x or "")).strip().lower()
    if not s:
        return "vi"
    if s == "auto" or _MA_NGON_NGU.match(s):
        return s
    print(f"! phiếu ghi ngôn ngữ `{x}` không hợp lệ (mã 2–3 chữ cái hoặc auto) → nhận lời tiếng Việt", flush=True)
    return "vi"


# ───────────────────────────────────────────── các bước thật (chạy trong tiến trình nền `_lam`)
def tu_dien(khung=None):
    """từ điển công cụ cho AI: ai/tu_dien.py (động: phần cố định + danh mục mẫu + lớp web) — chưa có thì cheat_sheet.md.
    1.2.23 (E-10): KHÔNG xoá V3_MAU_RIENG ở đây nữa — nơi gọi đặt theo phiếu (_dat_mau_rieng(ph)) để mẫu riêng hiện cho AI."""
    try:
        from ai import tu_dien as TD
        return TD.tu_dien(tuple(khung) if khung else (1080, 1920))
    except Exception:
        return open(os.path.join(V3, "ai", "cheat_sheet.md"), encoding="utf-8").read()


def _dat_mau_rieng(ph):
    """thư mục mẫu riêng của hồ sơ + dự án → V3_MAU_RIENG (registry dung/mau nạp thêm)"""
    ds = []
    if ph:
        hs = os.path.join(chung.duong("ho_so"), ph.get("ho_so") or "", "mau-rieng")
        ds += [hs, os.path.join(ph["du_an"], "mau-rieng")]
    os.environ["V3_MAU_RIENG"] = os.pathsep.join(x for x in ds if os.path.isdir(x))


TACH_NEN_TU = re.compile(r"t[aá]ch\s*n[eề]n|x[oó]a\s*n[eề]n|xo[aá]\s*ph[oô]ng|đ[oổ]i\s*n[eề]n|n[eề]n\s*m[oớ]i|green\s*screen|ph[oô]ng\s*xanh", re.I)


def _tach_nguoi_som(d, v):
    """yêu cầu có nhắc tách/xoá/đổi nền → tách người CẢ VIDEO ngay sau khi đọc, chạy nền ưu tiên thấp trong lúc AI nghĩ"""
    if not TACH_NEN_TU.search(v.get("yeu_cau") or ""):
        return
    px = _nguon_proxy(d)
    if not px or not os.path.isfile(px):
        return
    flags = (0x00000008 | 0x00000200 | 0x08000000 | 0x00004000) if os.name == "nt" else 0
    log = open(os.path.join(d, "v3-alpha-som.log"), "a", encoding="utf-8")
    p_som = subprocess.Popen([chung.python_nen(), os.path.abspath(__file__), "_alpha_som", d, px], stdout=log, stderr=subprocess.STDOUT,
                             stdin=subprocess.DEVNULL, cwd=SKILL, env=dict(os.environ, PYTHONUTF8="1"), creationflags=flags,
                             start_new_session=(os.name != "nt"))
    chung.ghi_json(os.path.join(d, ".v3-alpha-som.json"), {"trang_thai": "chay", "luc": time.time(), "proxy": px, "pid": p_som.pid})   # pid: Dừng giết được
    chung.log(d, "tách người cả video: chạy nền trong lúc AI nghĩ (yêu cầu có nhắc tách nền)")


def _alpha_som_lam(d, px):
    from doc import alpha as A
    tt = os.path.join(d, ".v3-alpha-som.json")
    try:
        with chung.DoThoiGian(d, "alpha (sớm, cả video)"):
            p = A.tao_ranh(d, px, None, None, uu_tien_thap=True)
        chung.ghi_json(tt, {"trang_thai": "xong", "duong": p, "luc": time.time()})
    except Exception as ex:
        chung.ghi_json(tt, {"trang_thai": "loi", "loi": str(ex)})


def _kiem_o_dia(ph, buoc):
    """1.2.19 (E3): ổ chứa dự án phải còn ≥ max(2 GB, 3 × cỡ video nguồn) trước khi đọc/dựng — hết ổ giữa chừng là lỗi khó hiểu nhất"""
    d = ph["du_an"]
    trong = chung.o_dia_trong_gb(d)
    if trong is None:
        return
    co = 0.0
    ti = ph.get("thong_tin") or {}
    ds = list(ph.get("nguon") or []) + list(ti.get("video") or []) + list(ti.get("phu") or [])
    if not ds:
        ds = list((chung.doc_json(os.path.join(d, "viec.json"), {}) or {}).get("nguon") or [])
    da = set()
    for n in ds:
        p = n.get("duong") if isinstance(n, dict) else n
        if not isinstance(p, str) or p in da:
            continue
        da.add(p)
        try:
            co += os.path.getsize(p) / 1e9
        except (OSError, TypeError):
            pass
    can = max(2.0, 3.0 * co)
    if trong < can:
        raise RuntimeError(f"Ổ chứa dự án ({os.path.splitdrive(d)[0] or d[:2]}) chỉ còn {trong:.1f} GB, bước {buoc} cần khoảng {can:.1f} GB "
                           f"(3 × video nguồn {co:.1f} GB). Dọn ổ hoặc đổi thư mục dự án trong cau-hinh.json (du_an) rồi chạy lại.")


def _ghi_buoc_xong(d, buoc):
    """1j: viec.json["buoc_xong"] — bước đã xong (doc/tron/giao/hoc); chạy lại sau khi bị giết biết nối từ đâu (st.py tiep)"""
    v = chung.doc_json(os.path.join(d, "viec.json")) or {}
    bx = [b for b in (v.get("buoc_xong") or []) if b != buoc] + [buoc]
    v["buoc_xong"] = bx
    v["buoc_xong_luc"] = dict(v.get("buoc_xong_luc") or {}, **{buoc: time.strftime("%Y-%m-%d %H:%M:%S")})
    if buoc == "doc":                                        # tron/giao làm lại thì vẫn tính; doc làm lại → bỏ dấu tron/giao cũ
        v["buoc_xong"] = ["doc"]
    chung.ghi_json(os.path.join(d, "viec.json"), v)


def _don_tep_do(d):
    """1j: mở lại việc — bỏ mọi tệp .tmp ghi dở (bị giết giữa chừng) trong cache/, cache/khuc, dung/, doc/"""
    n = 0
    som = chung.doc_json(os.path.join(d, ".v3-alpha-som.json")) or {}
    giu_alpha = som.get("trang_thai") == "chay" and bool(som.get("pid")) and _con_song(som["pid"], som.get("luc"))   # R4a: tách người sớm còn chạy → không đụng alpha-*.tmp.mp4 của nó
    bo_qua = (lambda ten: ten.startswith("alpha-") and ten.endswith(".tmp.mp4")) if giu_alpha else None
    for tm in ("cache", os.path.join("cache", "khuc"), "dung", "doc", ""):
        n += chung.don_tep_tam(os.path.join(d, tm), bo_qua=bo_qua if tm == "cache" else None)
    if n:
        chung.log(d, f"dọn {n} tệp tạm dở của lần chạy trước")


def lam_doc(ph):
    import quy_trinh as Q
    d = ph["du_an"]; lg = _log(d)
    _kiem_o_dia(ph, "đọc")
    _don_tep_do(d)
    v = chuan_bi_viec(ph)
    chuan_bi_ho_so(ph.get("ho_so"))
    bg = {}
    with _giu_may("doc", d):
        Q.b_doc(d, v, lg, bg)
    Q.b_cat(d, v, lg)
    Q.b_tom_tat(d, v, lg)
    _tach_nguoi_som(d, v)
    if v.get("mau_video"):
        _hoc_mau_doc(d, v)


def _tep_co_that(p):
    """đường tệp người dùng đưa → đường có thật (thử nguyên dạng, NFC, NFD — tên có dấu chép từ macOS / Windows) | None"""
    for x in dict.fromkeys((p, chung.NFC(p), unicodedata.normalize("NFD", p))):
        if x and os.path.isfile(x):
            return x
    t = chung.duong_co_that(p)                               # 1.4.0: đường trộn NFC / NFD — dò từng thư mục
    return t if t and os.path.isfile(t) else None


# lỗi học video mẫu do CHÍNH TỆP mẫu (hỏng, tải dở, không có hình, không ghi thời lượng) — người dùng gửi lại tệp khác; không báo nhà sản xuất
_MAU_HONG = re.compile(r"không đọc được (?:video mẫu|thời lượng video mẫu)|không có luồng hình|gửi lại tệp mẫu|không thấy tệp video mẫu")


def _hoc_mau_doc(d, v):
    """1.2.23 (J-07, T4-03): học video mẫu gắn trong tin nhắn (sau khi đọc video chính). Lỗi KHÔNG làm hỏng bước đọc nhưng cũng KHÔNG chỉ
    nằm trong nhật ký: mau/anh.json = {"loi": …} (tệp mẫu hỏng / tải dở / máy đo lỗi) hoặc phần đã đo + {"thieu", "loi"} (hoc.HocThieu: thiếu
    pha cốt lõi) → lenh_doc in "⚠ VIDEO MẪU …" để AI nói thẳng với người dùng, KHÔNG viết Style Spec mẫu từ dữ liệu thiếu.
    Báo nhà sản xuất (BAO-LOI) chỉ khi là lỗi máy: không báo tệp mẫu hỏng (người dùng gửi lại) và lần thiếu đầu (lần sau tự đo lại)."""
    p_anh = os.path.join(d, "mau", "anh.json")
    os.makedirs(os.path.dirname(p_anh), exist_ok=True)
    mau = _tep_co_that(str(v["mau_video"]))
    try:
        if not mau:
            cu = chung.doc_json(p_anh)
            if isinstance(cu, dict) and cu and not cu.get("loi"):   # đọc lại việc cũ: tệp mẫu đã dọn nhưng lần trước đã học xong → giữ
                chung.log(d, f"(không thấy tệp video mẫu {os.path.basename(str(v['mau_video']))} — giữ kết quả học mẫu của lần đọc trước)")
                return
            raise RuntimeError(f"không thấy tệp video mẫu {os.path.basename(str(v['mau_video']))} (đã xoá / đổi tên / ổ rút ra?) — "
                               "gửi lại tệp mẫu khác")
        ok, ly = chung.tep_tren_may(mau)
        if not ok:                                           # T2-13: tệp mẫu chỉ trên mây → báo sớm, không để ffprobe/ffmpeg chặn chờ tải
            raise RuntimeError(f"không đọc được video mẫu {os.path.basename(mau)}: {ly} — gửi lại tệp mẫu khác hoặc tải về máy trước")
        from hoc import hoc as H
        with chung.DoThoiGian(d, "mau"):
            nl = H.chuan_bi(mau, os.path.join(d, "mau"), log=lambda m: chung.log(d, m))
        chung.ghi_json(p_anh, nl)
        if (v.get("mau_muc") or "lay_y") != "tham_khao":     # 1.2.22: mẫu trong tin nhắn học ĐỦ hai tầng như tab Học (bản ghi + ngữ pháp)
            with chung.DoThoiGian(d, "mau_tang2"):
                l2 = _hoc_tang2(mau, os.path.join(d, "mau"), log=lambda m: chung.log(d, m), du_an=d, ngon_ngu=v.get("ngon_ngu"))
            if l2:                                           # 1.2.23 (T2-14): lỗi tầng 2 vào anh.json → lenh_doc in cho AI
                chung.ghi_json(p_anh, dict(nl, tang2_loi=l2))
    except Exception as ex:
        loi = str(ex).strip() or type(ex).__name__
        thieu = getattr(ex, "thieu", None) if type(ex).__name__ == "HocThieu" else None
        if thieu is not None:                                # đo THIẾU pha cốt lõi: giữ phần đã đo (ảnh, số) cho AI xem, đánh dấu thiếu
            kq = getattr(ex, "kq", None)
            anh = dict(kq if isinstance(kq, dict) else {}, thieu=thieu, loi=loi)
        else:
            anh = {"loi": loi}
        try:
            chung.ghi_json(p_anh, anh)
        except Exception as ex2:
            chung.log(d, f"(không ghi được mau/anh.json: {ex2})")
        chung.log(d, f"⚠ video mẫu: {loi}")
        hong_tep = thieu is None and bool(_MAU_HONG.search(loi))
        if not hong_tep and not (thieu is not None and int(getattr(ex, "lan", 1) or 1) < 2):
            _bao_loi("buoc_dung", f"học video mẫu (trong bước đọc) lỗi: {type(ex).__name__}: {loi}\n{traceback.format_exc()[-2500:]}",
                     buoc="hoc_mau", d=d)                                                         # BAO-LOI


def _nguon_proxy(d):
    n = chung.doc_json(os.path.join(d, "doc", "nguon.json")) or {}
    if isinstance(n.get("chinh"), dict):
        return n["chinh"].get("proxy")
    for x in n.get("danh_sach") or []:
        if x.get("vai") == "chinh":
            return x.get("proxy")
    return n.get("proxy")


ALPHA_IM_TOI_DA = 15 * 60    # giây tách người sớm không có tiến độ (tệp tạm, nhật ký riêng, tệp trạng thái) = đứng im → tắt, máy tự tách
ALPHA_CHO_KHONG_UOC = 15 * 60   # chưa ước được thời gian còn lại (chưa có dòng "alpha: n/N khung") sau ngần này giây → thôi chờ (= trần cũ 900 s)
ALPHA_KHOI_DONG_GIAY = 60.0  # phần cố định khi máy tự tách một đoạn (mở phiên MODNet, tua tới đoạn, ghi tệp) — cộng vào ước lượng tự tách
_TIEN_ALPHA = re.compile(r"alpha: (\d+)/(\d+) khung, (\d+) ms/khung")


def _moc_tien_alpha(d, som, st):
    """mốc tiến độ mới nhất của tiến trình tách người sớm: tệp trạng thái, v3-alpha-som.log (nó in mọi dòng nhật ký), cache/alpha-*.tmp.mp4"""
    moc = float(st.get("luc") or 0)
    ds = [som, os.path.join(d, "v3-alpha-som.log")] + glob.glob(os.path.join(glob.escape(os.path.join(d, "cache")), "alpha-*.tmp.mp4"))
    for p in ds:
        try:
            moc = max(moc, os.path.getmtime(p))
        except OSError:
            pass
    return moc


def _tien_do_alpha_som(d):
    """dòng tiến độ cuối của tách người sớm (doc/alpha.py in "alpha: n/N khung, X ms/khung" mỗi ~2 s vào v3-alpha-som.log) → (n, N, ms) | None"""
    try:
        with open(os.path.join(d, "v3-alpha-som.log"), "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 16384))
            duoi = f.read().decode("utf-8", "replace")
    except OSError:
        return None
    m = None
    for m in _TIEN_ALPHA.finditer(duoi):
        pass
    if not m:
        return None
    n, N, ms = (int(x) for x in m.groups())
    return (n, N, ms) if N > 0 else None


def _uoc_alpha(d, st, can_giay, quan_sat, nho):
    """1.2.23 (T2-03 vòng 2): ước (giây còn lại của tách cả video, giây máy tự tách đoạn cần) từ TIẾN ĐỘ THẬT | None khi chưa ước được.
    Tốc độ: khung/giây quan sát giữa các lần đọc (≥ 20 s) — chưa đủ thì 1000 / ms suy luận trong dòng tiến độ. quan_sat [(t, n)] và nho {}
    do vòng chờ giữ (hàm nối thêm / ghi thời lượng proxy một lần)."""
    td = _tien_do_alpha_som(d)
    if not td or not can_giay or can_giay <= 0:
        return None
    n, N, ms = td
    if not quan_sat or quan_sat[-1][1] != n:
        quan_sat.append((time.time(), n))
    toc = None
    if len(quan_sat) >= 2 and quan_sat[-1][0] - quan_sat[0][0] >= 20 and quan_sat[-1][1] > quan_sat[0][1]:
        toc = (quan_sat[-1][1] - quan_sat[0][1]) / (quan_sat[-1][0] - quan_sat[0][0])
    if not toc and ms > 0:
        toc = 1000.0 / ms
    if not toc:
        return None
    if "dur_px" not in nho:
        nho["dur_px"] = float((chung.ffprobe(st.get("proxy") or _nguon_proxy(d) or "") or {}).get("dur") or 0)
    if nho["dur_px"] <= 0:
        return None
    can_khung = min(float(N), N * float(can_giay) / nho["dur_px"])
    return max(0.0, (N - n) / toc), can_khung / toc + ALPHA_KHOI_DONG_GIAY


def _bo_cho_alpha(d, som, st, pid, bd, ly_do):
    """thôi chờ tách sớm: tắt nó (chỉ khi XÁC MINH được là của mình — không để hai lượt tách người chạy song song trên máy 8 GB), ghi 'loi'"""
    if _la_cua_minh(pid, bd):
        _giet(pid)
        ly_do += " — đã tắt tách cả video"
    else:
        ly_do += f" — tiến trình {pid} không xác minh được là của việc này, máy KHÔNG tắt nó"
    st = dict(st, trang_thai="loi", loi=f"tách người sớm: {ly_do}", luc_loi=time.time())
    chung.ghi_json(som, st)
    chung.log(d, f"tách người sớm: {ly_do} → máy tự tách đoạn cần dùng")
    return st


def _cho_alpha_som(d, ngu=None, can_giay=None):
    """1.2.23 (T2-03): chờ tách người sớm (chạy nền từ lúc đọc) — theo TIẾN ĐỘ và kiểm PID mỗi vòng: tiến trình mất (bị giết / sập / mất
    điện) → ghi 'loi' rồi trả ngay (máy tự tách phần cần); đứng im quá ALPHA_IM_TOI_DA → tắt (khi xác minh được là của mình) rồi tự tách.
    Vòng 2 — TRẦN THEO VIỆC CẦN LÀM: can_giay (giây nguồn của đoạn có nền mới) → ước thời gian còn lại của tách cả video so với thời gian
    máy tự tách đoạn cần; còn lại lâu hơn → thôi chờ, tắt tách cả video, máy tự tách đoạn (video 60 phút trên CPU không bắt AI chờ hàng giờ,
    nhận mã 75 hàng chục lần). Chưa ước được quá ALPHA_CHO_KHONG_UOC → thôi chờ như trên. Ghi nhật ký mỗi phút lý do đang chờ. Gọi NGOÀI
    _giu_may để video khác không phải xếp hàng sau lượt chờ này. → trạng thái cuối của .v3-alpha-som.json ({} nếu không có tách sớm)."""
    ngu = ngu or time.sleep
    som = os.path.join(d, ".v3-alpha-som.json")
    t0 = luc_log = time.time()
    try:
        im_toi_da = float(os.environ.get("STUDIO_ALPHA_IM_TOI_DA") or ALPHA_IM_TOI_DA)
    except ValueError:
        im_toi_da = ALPHA_IM_TOI_DA
    quan_sat, nho, uoc = [], {}, None
    while True:
        st = chung.doc_json(som) or {}
        if st.get("trang_thai") != "chay":
            return st
        pid, bd = st.get("pid"), st.get("luc")
        if not pid or not _con_song(pid, bd):
            ngu(1.0)                                        # có thể vừa ghi 'xong' rồi thoát → đọc lại một lần
            st = chung.doc_json(som) or {}
            if st.get("trang_thai") != "chay":
                return st
            st = dict(st, trang_thai="loi", loi="tiến trình tách người sớm đã mất (không ghi kết quả)", luc_loi=time.time())
            chung.ghi_json(som, st)
            chung.log(d, "tách người sớm: tiến trình đã mất (không ghi kết quả) → máy tự tách đoạn cần dùng")
            return st
        im = time.time() - _moc_tien_alpha(d, som, st)
        if im > im_toi_da:
            return _bo_cho_alpha(d, som, st, pid, bd, f"đứng im {im:.0f} s (hạn {im_toi_da:.0f} s)")
        if can_giay:
            uoc = _uoc_alpha(d, st, can_giay, quan_sat, nho)
            if uoc and uoc[0] > uoc[1]:
                return _bo_cho_alpha(d, som, st, pid, bd, f"tách cả video còn ≈{uoc[0] / 60:.0f} phút, máy tự tách đoạn cần "
                                                          f"({can_giay:.0f} s nguồn) ≈{uoc[1] / 60:.1f} phút — thôi chờ")
            if not uoc and time.time() - t0 > ALPHA_CHO_KHONG_UOC:
                return _bo_cho_alpha(d, som, st, pid, bd, f"chờ {(time.time() - t0) / 60:.0f} phút chưa ước được thời gian còn lại — thôi chờ")
        if time.time() - luc_log >= 60:
            chung.log(d, f"đang chờ tách người sớm (cả video) xong: {(time.time() - t0) / 60:.0f} phút, tiến độ cuối {im:.0f} s trước"
                         + (f", còn ≈{uoc[0] / 60:.1f} phút (máy tự tách đoạn cần ≈{uoc[1] / 60:.1f} phút)" if uoc else ""))
            luc_log = time.time()
        ngu(2.0)


def _doan_alpha_can(kh):
    """đoạn giây gốc (nguồn chính) phủ mọi khúc có nền mới, nới 0,2 s mỗi đầu → (a, b) | None"""
    nm = kh.get("nen_moi") or []
    if not nm:
        return None
    a_min, b_max, t = None, None, 0.0
    for s in kh.get("cat") or []:
        dai = s["b"] - s["a"]
        for x in nm:
            x0, x1 = float(x.get("t0", 0)), float(x.get("t1", 1e9))
            o0, o1 = max(t, x0), min(t + dai, x1)
            if o1 > o0 and int(s.get("src", 0)) == 0:
                a = s["a"] + (o0 - t); b = s["a"] + (o1 - t)
                a_min = a if a_min is None else min(a_min, a); b_max = b if b_max is None else max(b_max, b)
        t += dai
    if a_min is None:
        return None
    return max(0.0, a_min - 0.2), b_max + 0.2


def _ranh_alpha(d, kh):
    """nền mới → tách người CHỈ đoạn giây gốc cần dùng (rãnh xám, cache) → kh["alpha"]"""
    doan = _doan_alpha_can(kh)
    if not doan:
        return None
    from doc import alpha as A
    a_min, b_max = doan
    st = _cho_alpha_som(d, can_giay=b_max - a_min)        # 1.2.23 (T2-03): lam_tron đã chờ NGOÀI chỗ máy nặng — ở đây chỉ đọc kết quả
    if st.get("trang_thai") == "xong" and st.get("duong") and os.path.isfile(st["duong"]):
        inf = chung.ffprobe(st.get("duong")) or {}
        return {"duong": st["duong"], "a": 0.0, "dur_nguon": (chung.ffprobe(_nguon_proxy(d)) or {}).get("dur") or inf.get("dur")}
    px = _nguon_proxy(d)
    if not px or not os.path.isfile(px):
        raise RuntimeError("không thấy proxy để tách người")
    with chung.DoThoiGian(d, "alpha"):
        p = A.tao_ranh_tai_su_dung(d, px, a_min, b_max, uu_tien_thap=False)     # 1.2.19: dùng lại rãnh đã có
    if not p:
        return None
    inf = chung.ffprobe(px) or {}
    return {"duong": p, "a": round(a_min, 3), "dur_nguon": inf.get("dur")}


def _chong_that(d, kh):
    """hộp THẬT (engine đo chữ, dời mặt, vùng an toàn) của các lớp chữ/thẻ/hình → cặp chồng nhau > 30% trong > 0.15 s"""
    import copy
    from dung import dung as DG, lop as LP
    ctx = DG.tao_ctx(d, copy.deepcopy(kh))
    hop = []

    def _bo_qua(sp):                                       # lớp phủ / toàn khung / cố ý đè → không xét chồng
        kd = sp.get("kieu_dang") or {}; vt = sp.get("vi_tri") or {}
        if sp.get("ne_mat") is False or (kd.get("hoa_tron") or "normal") != "normal":
            return True
        if float(vt.get("w") or 0) >= 0.95 and float(vt.get("h") or 0) >= 0.95:
            return True
        if sp.get("kieu") == "mau":
            try:
                from dung import mau as M
                r = M.lay(((sp.get("noi_dung") or {}).get("mau")) or "")
                return bool(r and (r["the"].get("toan_khung") or r["the"].get("lam_nen") is True))
            except Exception:
                return False
        return False

    for sp in kh.get("lop") or []:
        if sp.get("kieu") not in ("chu", "khoi", "the", "hinh", "mau", "web") or _bo_qua(sp):
            continue
        try:
            x, y, w, h = LP.tao_lop(sp, ctx).khoi()
            hop.append((sp, (x, y, x + w, y + h)))
        except Exception as ex:
            if type(ex).__name__ == "ThieuTruong":          # 1.2.21: thiếu trường quyết định → trả AI (lam() in danh sách), không nuốt
                raise
            pass
    loi = []
    for i in range(len(hop)):
        for j in range(i + 1, len(hop)):
            (a, ha), (b, hb) = hop[i], hop[j]
            na, nb = (a.get("vi_tri") or {}).get("nhom"), (b.get("vi_tri") or {}).get("nhom")
            if na and na == nb:                            # cùng nhóm xếp chồng → engine đã xếp, không chồng thật
                continue
            t = min(float(a["t1"]), float(b["t1"])) - max(float(a["t0"]), float(b["t0"]))
            if t <= 0.15:
                continue
            gx = max(0.0, min(ha[2], hb[2]) - max(ha[0], hb[0])); gy = max(0.0, min(ha[3], hb[3]) - max(ha[1], hb[1]))
            nho = min((ha[2] - ha[0]) * (ha[3] - ha[1]), (hb[2] - hb[0]) * (hb[3] - hb[1])) or 1
            if gx * gy / nho > 0.3:
                loi.append({"id": "chong_lop", "lop": f"{a.get('id')}+{b.get('id')}", "t": round(max(float(a["t0"]), float(b["t0"])), 2),
                            "mo_ta": f"hai lớp chồng {gx * gy / nho * 100:.0f}% trong {t:.1f}s (hộp thật sau khi đo chữ) — lệch giờ (t1 lớp trước ≤ t0 lớp sau) hoặc đổi vi_tri/anchor"})
    return loi


# 1.2.23 (H-01, H-01b — sua3-1): engine nay cấp cho mẫu `che_lop_duoi` (chuyển cảnh biến dạng, man-hinh-long…) khung ĐÃ GHÉP mọi lớp z thấp
# hơn (dung.khung_ghep_duoi → lop.nen_ghep): b-roll / chữ / thẻ dưới mẫu biến dạng CÙNG, không còn bị che. Cảnh báo "che_lop_duoi" (lô sua2-1)
# tả hành vi CŨ và nay sai — đã gỡ (AI bị đẩy dời mẫu / đổi z vô ích). Lỗi ghép thật đã có `che_lop_duoi_khong_ghep` từ dung.py (loi_dung).
# Dự án dở có thể còn cảnh báo cũ trong kiem.json → _bo_canh_bao_che_cu gỡ khi đọc / sau mỗi lần trộn.
_CANH_BAO_CHE_CU = "che_lop_duoi"


def _bo_canh_bao_che_cu(kq):
    """kiem.json (dict) → bỏ cảnh báo `che_lop_duoi` cũ (id đúng bằng chuỗi này; `che_lop_duoi_khong_ghep` của engine giữ nguyên)"""
    if isinstance(kq, dict):
        for k in ("canh_bao", "loi_dung"):
            ds = kq.get(k)
            if isinstance(ds, list):
                kq[k] = [x for x in ds if not (isinstance(x, dict) and x.get("id") == _CANH_BAO_CHE_CU)]
    return kq


def _don_canh_bao_che_cu(d):
    """gỡ cảnh báo che_lop_duoi cũ khỏi kiem.json của dự án (không có thì không ghi lại tệp); lỗi đọc/ghi → nhật ký, không chặn bước"""
    p = os.path.join(d, "kiem.json")
    try:
        kj = chung.doc_json(p)
        if not isinstance(kj, dict):
            return False
        truoc = sum(len(kj.get(k) or []) for k in ("canh_bao", "loi_dung") if isinstance(kj.get(k), list))
        _bo_canh_bao_che_cu(kj)
        if sum(len(kj.get(k) or []) for k in ("canh_bao", "loi_dung") if isinstance(kj.get(k), list)) == truoc:
            return False
        chung.ghi_json(p, kj)
        return True
    except Exception as ex:
        chung.log(d, f"(chưa gỡ được cảnh báo che_lop_duoi cũ trong kiem.json: {type(ex).__name__}: {ex})")
        return False


def lam_tron(ph):
    import quy_trinh as Q
    d = ph["du_an"]; lg = _log(d)
    v = chung.doc_json(os.path.join(d, "viec.json")) or chuan_bi_viec(ph)
    ct = os.path.join(d, "cong-thuc.json")
    if not os.path.isfile(ct):
        raise RuntimeError("chưa có cong-thuc.json")
    _kiem_o_dia(ph, "dựng")
    _don_tep_do(d)
    v, _ = _ap_khung_cong_thuc(d, v)                 # 1.2.23 (E-03): AI đổi khung qua công thức (máy ghi phần hình gốc bị cắt vào nhật ký)
    with chung.DoThoiGian(d, "chuan_hoa"):
        kh, kq, chan = Q._chuan_hoa_kiem(d, ct, lg)
    if not chan:
        chan = _chong_that(d, kh)                # chữ/thẻ chồng nhau theo hộp THẬT → chặn trước khi dựng (AI lệch giờ / đổi chỗ)
    if V4:                                       # 1.3.0: xoá số đo cũ của lần trọn trước rồi tách luật thẩm mỹ thành số đo
        k_ = chung.doc_json(os.path.join(d, "kiem.json"), {}) or {}
        if k_.get("do_luong"):
            k_["do_luong"] = []; chung.ghi_json(os.path.join(d, "kiem.json"), k_)
        chan, _ = _v4_tach(chan, d)
    if chan:
        chung.ghi_json(os.path.join(d, ".v3-chan.json"), chan)
        raise _Chan(chan)
    doan_alpha = _doan_alpha_can(kh)
    if doan_alpha:                                # 1.2.23 (T2-03): chờ tách sớm TRƯỚC khi xin chỗ máy nặng (không chặn video khác),
        _cho_alpha_som(d, can_giay=doan_alpha[1] - doan_alpha[0])   # có trần theo đoạn cần tách (vòng 2)
    with _giu_may("dung", d):
        if kh.get("nen_moi"):
            al = _ranh_alpha(d, kh)
            if al:
                kh["alpha"] = al
                chung.ghi_json(os.path.join(d, "ke-hoach.json"), kh)
        Q.b_dung(d, v, lg)
    _don_ban_du_phong(d)                          # 1.2.23 (T3-10): thành phẩm đã thay được → bỏ các bản dự phòng "đang được mở" cũ
    Q.b_xem_lai(d, v, lg)                         # (gồm cả vẽ 3 bìa)
    _don_canh_bao_che_cu(d)                       # 1.2.23 (H-01 sua3-1): gỡ cảnh báo che_lop_duoi cũ (engine đã ghép lớp dưới cho mẫu che)


_BAN_DU_PHONG = re.compile(r"^thanh-pham-\d{8}-\d{6}\.mp4$")


def _don_ban_du_phong(d):
    """1.2.23 (T3-10): dung/ghep._thay_thanh_pham lưu bản mới thành dung/thanh-pham-<YYYYmmdd-HHMMSS>.mp4 khi thành phẩm cũ đang được mở
    (Windows). Lần dựng sau thay được thành phẩm → các bản dự phòng CŨ HƠN thành phẩm hiện tại là thừa (mỗi bản bằng cỡ một video) → xoá,
    ghi nhật ký; xoá không được (đang mở) thì ghi rõ, để lần sau. → số tệp đã xoá"""
    dung = os.path.join(d, "dung")
    tp = os.path.join(dung, "thanh-pham.mp4")
    try:
        moc = os.path.getmtime(tp)
        ten = os.listdir(dung)
    except OSError:
        return 0
    n = 0
    for t in ten:
        if not _BAN_DU_PHONG.match(t):
            continue
        p = os.path.join(dung, t)
        try:
            if os.path.getmtime(p) > moc:                  # mới hơn thành phẩm (không xảy ra khi vừa thay xong) → giữ
                continue
            os.remove(p)
            n += 1
        except OSError as ex:
            chung.log(d, f"(chưa xoá được bản dự phòng {t}: {type(ex).__name__} — để lần sau)")
    if n:
        chung.log(d, f"dọn {n} bản thành phẩm dự phòng cũ (lần trước video đang được mở nên chưa thay được)")
    return n


# 1.3.0 (anh chốt 23/11 — máy đo, không chặn thẩm mỹ): STUDIO_V4=1 → luật THẨM MỸ (che mặt, chồng chữ, đọc kịp, vùng an toàn, tràn khung,
# cắt giữa lời) thành CẢNH BÁO CÓ SỐ trong kiem.json["do_luong"] cho AI / trình chỉnh sửa; chỉ lỗi VẬT LÝ / SAI KHUÔN còn chặn
# (thời gian ngoài nguồn, tài nguyên không có, font không giải được, sai khuôn, thiếu trường, màu không được phép).
V4 = os.environ.get("STUDIO_V4") == "1"
DO_LUONG_V4 = {"de_mat", "chong_lop", "doc_khong_kip", "ngoai_vung_an_toan", "chu_tran_khung", "cat_giua_loi"}


def _v4_tach(chan, d=None):
    """→ (còn chặn, chuyển thành số đo). Ngoài chế độ v4: giữ nguyên. Số đo ghi thêm vào kiem.json["do_luong"]."""
    if not V4 or not chan:
        return chan, []
    giu = [c for c in chan if not (isinstance(c, dict) and c.get("id") in DO_LUONG_V4)]
    do = [c for c in chan if isinstance(c, dict) and c.get("id") in DO_LUONG_V4]
    if do and d:
        p = os.path.join(d, "kiem.json")
        k = chung.doc_json(p, {}) or {}
        cu = [x for x in (k.get("do_luong") or []) if x not in do]
        k["do_luong"] = cu + do
        chung.ghi_json(p, k)
    return giu, do


class _Chan(Exception):
    def __init__(self, ds):
        super().__init__("máy chặn")
        self.ds = ds


class LoiNguoiDung(RuntimeError):
    """1.2.23 (T2-13, T3-07): lỗi KHÔNG phải của phần mềm — tệp nguồn chỉ trên mây / hỏng / không có hình, kiểm kỹ thuật chưa xong lần đầu…
    lam() ghi `.v3-<bước>.json` {trang_thai: loi, loai, loi} — không vết Python, không báo nhà sản xuất; _in_loi in câu cho người dùng."""

    def __init__(self, loai, thong_bao):
        super().__init__(thong_bao)
        self.loai = loai


_DANG_MO = "THÀNH PHẨM CŨ ĐANG ĐƯỢC MỞ"                      # dung/ghep._thay_thanh_pham (T3-10)
_NHAN_LOAI = {"nguon": "TỆP NGUỒN KHÔNG ĐỌC ĐƯỢC", "dang_mo": "VIDEO ĐANG ĐƯỢC MỞ", "kiem_chua_xong": "KIỂM KỸ THUẬT CHƯA XONG"}


def _loi_nguoi_dung(ex):
    """ngoại lệ → (loai, lời) khi người dùng / máy tự xử được (không phải lỗi phần mềm) | None"""
    if isinstance(ex, LoiNguoiDung):
        return ex.loai, str(ex)
    if _DANG_MO in str(ex):                                  # T3-10: Windows giữ thành phẩm đang phát → không thay được (bản mới đã lưu)
        return "dang_mo", str(ex)
    return None


def _thieu_truong_cua(ex):
    """lỗi thiếu trường của mọi mô-đun → [{"duong","ma","goi_y","lop"}]: chung.ThieuTruong (.loi là list) hoặc dung.chu.ThieuTruong (.loi() là dict)"""
    if type(ex).__name__ != "ThieuTruong":
        return None
    l = getattr(ex, "loi", None)
    try:
        l = l() if callable(l) else l
    except Exception:
        l = None
    if isinstance(l, dict):
        l = [l]
    if not isinstance(l, list):
        l = [{"duong": getattr(ex, "duong", str(ex)), "ma": "thieu_truong", "goi_y": getattr(ex, "goi_y", "")}]
    return [x for x in l if isinstance(x, dict)]


def lam(buoc, them):
    try:                                                     # 1.2.23 (E-13): thư viện C sập → vết C/Python vào v3-<buoc>.log (stderr) cho _chan_doan_chet
        import faulthandler
        faulthandler.enable()
    except Exception:
        pass
    if buoc == "_alpha_som":
        return _alpha_som_lam(them[0], them[1])
    d = os.environ.get("V3_DU_AN")
    tt = os.path.join(d, f".v3-{buoc}.json")
    if buoc == "hoc":                                        # 1.2.23 (E-06): tab Học chạy nền — thư mục học, không có phiếu
        import threading
        xong = threading.Event()
        if len(them) >= 2:                                   # vòng 2: canh AI điều khiển — AI mất (Dừng / tắt Studio) thì không chạy mồ côi
            try:
                _canh_chu(int(them[0]), float(them[1]), d, tt, xong)
                chung.log(d, f"(việc học gắn với AI điều khiển, tiến trình {them[0]}: AI dừng thì máy tắt việc học nền)")
            except (TypeError, ValueError) as ex:
                chung.log(d, f"(không canh được AI điều khiển: {ex} — việc học chạy tới khi xong)")
        try:
            lam_hoc(d)
            xong.set()
            if _HUY_LENH.is_set():                           # AI đã mất giữa chừng: luồng canh đã ghi 'loi' (lệnh con bị huỷ) — không ghi đè 'xong'
                return
            chung.ghi_json(tt, {"trang_thai": "xong", "luc": time.time()})
        except Exception as ex:
            xong.set()
            chung.log(d, "LỖI: " + "".join(traceback.format_exception_only(type(ex), ex)).strip())
            vet = traceback.format_exc()[-3000:]
            chung.ghi_json(tt, {"trang_thai": "loi", "loi": str(ex), "vet": vet, "luc": time.time()})
            if not _HUY_LENH.is_set():                        # AI dừng / tắt Studio (người dùng huỷ) không phải lỗi kỹ thuật
                _bao_loi_buoc(d, "hoc", f"{type(ex).__name__}: {ex}", vet)                          # BAO-LOI
        return
    ph = chung.doc_json(os.path.join(d, "phieu.json"))
    _dat_mau_rieng(ph)
    try:
        if buoc == "doc":
            lam_doc(ph)
        elif buoc == "tron":
            lam_tron(ph)
        elif buoc == "giao":                                 # 1.2.23 (T2-02): phần nặng của giao chạy nền (kiểm kỹ thuật, chép)
            lam_giao(ph, them[0] if them else "1")
        elif buoc == "broll":                                # 1.2.23 (F-09): quét B-roll AI đưa chạy NỀN (không chết theo hạn Bash)
            lam_broll(ph, list(them))
        if buoc in ("doc", "tron"):                          # giao: tiền cảnh ghi buoc_xong SAU khi đóng phiếu; broll không phải bước
            _ghi_buoc_xong(d, buoc)
        chung.ghi_json(tt, {"trang_thai": "xong", "luc": time.time()})
    except _Chan as ex:
        chung.ghi_json(tt, {"trang_thai": "loi", "chan": ex.ds, "luc": time.time()})
    except Exception as ex:
        if type(ex).__name__ == "MayBan" and getattr(ex, "loai", "") == "cho":
            # 1.2.23 (T2-05): hàng máy nặng không nhúc nhích quá hạn → CHỜ, không phải lỗi việc: không vết, không báo nhà sản xuất
            chung.log(d, f"⏳ {buoc}: {ex}")
            chung.ghi_json(tt, {"trang_thai": "loi", "loai": "cho", "loi": str(ex), "luc": time.time()})
            return
        lnd = _loi_nguoi_dung(ex)
        if lnd:                                              # 1.2.23 (T2-13, T3-07, T3-10): người dùng / máy tự xử được → không vết, không báo
            chung.log(d, f"⚠ {buoc}: {lnd[1]}")
            chung.ghi_json(tt, {"trang_thai": "loi", "loai": lnd[0], "loi": lnd[1], "luc": time.time()})
            return
        ds_tt = _thieu_truong_cua(ex)
        if ds_tt:                                            # 1.2.21: máy không tự điền (chung.ThieuTruong của am/bìa, dung.chu.ThieuTruong của lớp) → trả AI danh sách trường
            chung.log(d, "THIẾU TRƯỜNG: " + ", ".join(l.get("duong", "?") for l in ds_tt))
            chung.ghi_json(tt, {"trang_thai": "loi", "thieu_truong": ds_tt, "loi": str(ex), "luc": time.time()})
            return
        chung.log(d, "LỖI: " + "".join(traceback.format_exception_only(type(ex), ex)).strip())
        vet = traceback.format_exc()[-3000:]
        chung.ghi_json(tt, {"trang_thai": "loi", "loi": str(ex), "vet": vet, "luc": time.time()})
        _bao_loi_buoc(d, buoc, f"{type(ex).__name__}: {ex}", vet)                                 # BAO-LOI


# ───────────────────────────────────────────── lệnh người dùng (Claude) gọi
def _in_loi(ph, buoc):
    st = chung.doc_json(os.path.join(ph["du_an"], f".v3-{buoc}.json")) or {}
    if st.get("chan") or st.get("thieu_truong"):           # BAO-LOI: cùng một DỪNG lặp ≥ 3 lần → báo một lần
        _dem_dung_lap(ph["du_an"], buoc, st.get("chan") or st.get("thieu_truong") or [])
    if st.get("chan"):
        print("TRỌN: DỪNG — máy chặn (luật chất lượng). Sửa cong-thuc.json đúng các lỗi dưới rồi chạy lại `nhanh tron`:")
        for l in st["chan"]:
            print(f"  ⛔ [{l.get('id')}] {l.get('lop', '')}{' @' + str(l.get('t')) + 's' if l.get('t') is not None else ''}: {l.get('mo_ta', '')}")
    elif st.get("thieu_truong"):
        print(f"{buoc.upper()}: DỪNG — THIẾU TRƯỜNG (máy không tự điền số thẩm mỹ). Ghi các trường dưới vào cong-thuc.json "
              "(hoặc quyet-dinh-kenh.json của kênh) rồi chạy lại:")
        for l in st["thieu_truong"]:
            dg = str(l.get("duong") or "")
            # 1.2.25: đường quyet_dinh.am.X → trong cong-thuc.json là am.X (máy đọc công thức trước, rồi mới tới kênh). Lượt sửa từng
            # ghi nguyên khoá "quyet_dinh" vào cong-thuc.json (máy không đọc ở đó) → chặn lặp tới hết lượt sửa (thử chat cũ 21/11)
            cho = (f" (trong cong-thuc.json: `{dg[len('quyet_dinh.'):]}` — KHÔNG thêm khoá `quyet_dinh` vào cong-thuc.json)"
                   if dg.startswith("quyet_dinh.am.") and ".nhac.muc." not in dg else
                   " (KHÔNG thêm khoá `quyet_dinh` vào cong-thuc.json)" if dg.startswith("quyet_dinh.am.") else "")
            print(f"  ⛔ {dg} [{l.get('ma', 'thieu_truong')}]{cho}" + (f": {l['goi_y']}" if l.get("goi_y") else ""))
    elif st.get("loai") == "cho":                          # T2-05 (dự phòng — _chay_nen đã trả 75)
        _ma_ket_thuc(buoc, st)
    elif st.get("loai") in _NHAN_LOAI:                     # T2-13 / T3-07 / T3-10: việc người dùng làm được — không in vết
        print(f"{buoc.upper()}: DỪNG — {_NHAN_LOAI[st['loai']]}: {st.get('loi', '?')}")
        if st["loai"] == "dang_mo":
            # 1.2.23 (T3-10 sua3-1): KHÔNG chạy lại ngay — video còn mở thì hỏng tiếp (chờ 30 s + thêm một bản dự phòng cỡ cả video).
            # Khớp studio/dong_co (đọc `.v3-<bước>.json` loai dang_mo → chờ người dùng, không tự làm tiếp, không đếm 8 lần, không nhãn NSX).
            print("  → KHÔNG chạy lại ngay, KHÔNG gắn nhãn lỗi. Nói người dùng ĐÓNG video đang xem (trình phát video / khung xem trong Studio) "
                  "rồi gửi «tiếp tục», và KẾT THÚC lượt. Khi họ báo đã đóng → chạy lại `nhanh tron` (các đoạn đã dựng có sẵn, chỉ nối lại "
                  "vài giây). Đây KHÔNG phải lỗi phần mềm.")
        elif st["loai"] == "nguon":
            print("  → Nói người dùng đúng lý do trên (tệp nằm trên mây / hỏng / tải dở) để họ tải về máy hoặc gửi tệp khác, rồi chạy lại. "
                  "Đây KHÔNG phải lỗi phần mềm.")
    else:
        print(f"LỖI ({buoc}): {st.get('loi', '?')}")
        if st.get("vet"):
            print(st["vet"][-1200:])
        elif st.get("duoi_log"):                             # 1.2.23 (E-13): chết không có vết Python → đuôi nhật ký tiến trình
            print(f"  ĐUÔI NHẬT KÝ ({st.get('phan_loai', '?')}):")
            for x in st["duoi_log"][-30:]:
                print("    | " + x)
        elif os.path.isfile(os.path.join(ph["du_an"], f"v3-{buoc}.log")):
            print(f"  (nhật ký tiến trình: {os.path.join(ph['du_an'], f'v3-{buoc}.log')})")


def _in_mau_loi(d, mau):
    """mau/anh.json có `loi` (J-07: tệp mẫu không đọc được / máy đo lỗi; T4-03: đo THIẾU pha cốt lõi) → dòng ⚠ cho AI: nói thẳng với người
    dùng, KHÔNG viết Style Spec mẫu (style-spec.json / y_do.hoc_mau) từ dữ liệu thiếu; phần đã đo (nếu có) chỉ để xem tham khảo."""
    thieu = mau.get("thieu")
    if thieu is not None:
        ten_pha = ", ".join(str((x or {}).get("pha") if isinstance(x, dict) else x) for x in (thieu or [])) or "?"
        print(f"\n## VIDEO MẪU — ⚠ máy đo THIẾU ({ten_pha})")
    else:
        print("\n## VIDEO MẪU — ⚠ không đọc được")
    print(f"- ⚠ VIDEO MẪU không đọc được: {mau['loi']}" if thieu is None else f"- ⚠ VIDEO MẪU đo thiếu: {mau['loi']}")
    co_anh = [p for p in [mau.get("bang_deu")] + list(mau.get("bang_su_kien") or []) if p and os.path.isfile(str(p))]
    for p in co_anh:
        print(f"- (chỉ xem tham khảo) mở: {p}")
    print("→ Nói thẳng với người dùng một câu: video mẫu chưa học được (lý do trên) — gửi lại tệp mẫu khác (mp4 quay/tải đủ) hoặc chạy lại "
          "`nhanh doc` để máy đo lại phần thiếu. KHÔNG viết mau/style-spec.json và KHÔNG ghi y_do.hoc_mau từ dữ liệu thiếu; video này dựng "
          "theo yêu cầu + kênh.")


def lenh_doc(a):
    ph = doc_phieu()
    ma = _chay_nen(ph, "doc")
    if ma == 75:
        sys.exit(75)
    ph = doc_phieu()
    if ma != 0:
        _in_loi(ph, "doc"); sys.exit(1)
    danh_dau(ph, PHAN_DOC, "v3 doc")
    d = ph["du_an"]
    print("\n" + "═" * 70)
    print(open(os.path.join(d, "doc", "tom-tat.md"), encoding="utf-8").read())
    mau = chung.doc_json(os.path.join(d, "mau", "anh.json"))
    mau = mau if isinstance(mau, dict) else None
    if mau and mau.get("loi"):                             # 1.2.23 (J-07, T4-03): mẫu không đọc được / đo thiếu → AI biết, nói với người dùng
        _in_mau_loi(d, mau)
    elif mau:
        print("\n## VIDEO MẪU khách đưa — học CÁCH LÀM (bố cục, chữ hiện ra, đồ hoạ, nhịp theo lời), không chép chữ/logo/mặt")
        for p in [mau.get("bang_deu")] + list(mau.get("bang_su_kien") or []):
            if p:
                print(f"- mở: {p}")
        sm = os.path.join(d, "mau", "spec-may.json")
        if os.path.isfile(sm):
            print(f"- số đo máy (Style Spec đo sẵn: kiểu chữ vào/ra, thời lượng, màu, neo so với mặt): {sm}")
        for ten_, mt_ in (("ban-ghi.md", "BẢN GHI THI CÔNG của mẫu — mọi cụm chữ: cỡ/màu/xoay/trễ, vào-ra, sau người, bám lời"),
                          ("ngu-phap.md", "NGỮ PHÁP của mẫu — công thức cụm có tham số + luật đặt/nhịp/màu (đọc HẾT tệp)")):
            if os.path.isfile(os.path.join(d, "mau", ten_)):
                print(f"- đọc: {os.path.join(d, 'mau', ten_)}  ({mt_})")
        for l_ in mau.get("tang2_loi") or []:                # 1.2.23 (T2-14): bản ghi không bám lời / tầng 2 lỗi → AI biết, không học sai nhịp
            print(f"- ⚠ {l_}")
        muc = (chung.doc_json(os.path.join(d, "viec.json")) or {}).get("mau_muc") or "lay_y"
        print(f"MỨC GIỐNG người dùng chọn: {MUC_MAU.get(muc, muc)}. Mẫu này CHỈ áp cho video này (không lưu vào hồ sơ kênh).")
        if muc != "tham_khao":
            print(f"→ Write `{os.path.join(d, 'mau', 'style-spec.json')}` (Style Spec của mẫu cho RIÊNG video này, đúng khuôn nao/style_spec.schema.json; "
                  f"mỗi số lấy từ số đo máy ở trên, khác số đo thì ghi lý do) — máy áp nó TRƯỚC bản sắc kênh cho video này.")
            print("→ Trong công thức ghi `y_do.hoc_mau`: [{\"quy_tac\": <luật của mẫu>, \"ap_vao\": <chỗ nào trong video này>, \"khac_mau\": <chỗ bạn làm khác và vì sao>}] "
                  "— sau khi dựng máy đo % giống mẫu từng mặt.")
    print("\n" + "═" * 70)
    _dat_mau_rieng(ph)                                     # 1.2.23 (E-10): mẫu riêng của hồ sơ + dự án vào danh mục / bảng mẫu AI thấy
    v = chung.doc_json(os.path.join(d, "viec.json"), {}) or {}
    print(tu_dien(v.get("khung") or None))
    print("═" * 70)
    print(f"DỰ ÁN: {d}")
    nn_ = v.get("ngon_ngu") or "vi"
    if nn_ != "vi":                                        # 1.2.23 (F-15): lời nhận theo ngôn ngữ người dùng yêu cầu (mặc định vi)
        da_nhan = (chung.doc_json(os.path.join(d, "doc", "loi.json"), {}) or {}).get("ngon_ngu")
        print(f"NGÔN NGỮ LỜI: việc yêu cầu `{nn_}`" + (f", máy nhận ra `{da_nhan}`" if da_nhan and da_nhan != nn_ else "")
              + " (bat-dau --ngon-ngu).")
    for dong_ in _dong_khung(v):                            # 1.2.23 (E-03): khung theo nguồn + phần bị cắt nếu khác hướng
        print(dong_)
    if ph.get("ho_so") and not os.path.isfile(os.path.join(chung.duong("ho_so"), ph["ho_so"], "style-spec.json")) and not             (v.get("mau_video") and (v.get("mau_muc") or "lay_y") != "tham_khao"):
        # 1.2.23 (E-09): kênh chưa có bản sắc → lúc giao máy rút bản sắc NHÁP từ video này; video kiểu riêng một lần thì AI tắt được
        print("BẢN SẮC KÊNH: chưa có — lúc giao máy rút bản sắc NHÁP từ công thức video này cho các video sau. Video này là kiểu riêng "
              "một lần (dịp lễ, chủ đề riêng, người dùng dặn chỉ video này) thì ghi `\"y_do\": {\"ban_sac_kenh\": false, …}` trong cong-thuc.json.")
    _in_bang_khung(d)
    print(f"VIẾT: {os.path.join(d, 'cong-thuc.json')}  →  rồi chạy `nhanh tron`")


def _in_bang_khung(d):
    """in danh sách bảng khung tầng 2 (doc/khung.py); bảng vẽ trước khi có cat-de-xuat → vẽ lại để ô có giây thành phẩm"""
    bk = chung.doc_json(os.path.join(d, "doc", "bang-khung.json")) or {}
    if bk.get("anh") and not bk.get("co_cat") and os.path.isfile(os.path.join(d, "doc", "cat-de-xuat.json")):
        try:
            from doc import khung as K
            bk = K.bang(d, bk.get("muc"))
        except Exception as ex:
            chung.log(d, f"vẽ lại bảng khung lỗi (giữ bảng cũ): {ex}")
    anh = [p for p in (bk.get("anh") or []) if os.path.isfile(p)]
    if not anh:
        print(f"BẢNG KHUNG: {os.path.join(d, 'doc', 'bang-khung.jpg')}")
        _in_bang_mau(d)
        return
    print(f"BẢNG KHUNG — MỞ HẾT {len(anh)} ảnh (mức nhìn {bk.get('muc')}: {bk.get('so_khung')} khung, lấy dày ở chỗ video đổi nhiều; "
          f"ô ghi giây gốc{' + dòng 2 «tp» = giây thành phẩm theo cắt đề xuất («tp: bỏ» = đoạn đề xuất bỏ)' if bk.get('co_cat') else ''}; viền vàng = ngay sau cắt cảnh):")
    for k, b in enumerate(bk.get("bang") or [{"anh": p} for p in anh]):
        if os.path.isfile(b.get("anh") or ""):
            kh = f"   ({b['tu']}–{b['den']}s gốc, {b['so']} khung)" if b.get("so") else ""
            print(f"  {k + 1}) {b['anh']}{kh}")
    print("Muốn nhìn kỹ đoạn nào: `v2/st.py nhanh khung --tu <giây gốc> --den <giây gốc> [--fps N] [--o-lon]` rồi MỞ ảnh nó in.")
    _in_bang_mau(d)


def _in_bang_mau(d):
    """BẢNG MẪU ĐỒ HOẠ: AI thấy mọi công cụ trông thế nào (dữ liệu, không gợi ý). 1.2.23 (H-16): tách khỏi _in_bang_khung — trước, dự án
    không có bảng khung thì hàm return sớm và bảng mẫu không bao giờ được in."""
    try:
        from dung.mau import bang as _bang
        # 1.2.23 (H-16): vẽ trên khung THẬT của video này (proxy dự án) — trước luôn nền xám phẳng trên máy khách
        bm = _bang.dam_bao(nguon=_nguon_proxy(d), log=lambda s: chung.log(d, s))
        if bm.get("nen") == "xam":
            print("(bảng mẫu đang vẽ trên nền xám: chưa lấy được khung thật — xem nhat-ky.txt)")
        print(f"BẢNG MẪU ĐỒ HOẠ — MỞ HẾT {len(bm['anh'])} ảnh ({bm['so_mau']} mẫu, màu trung tính; mẫu nào cũng đổi màu/font/tham số theo video):")
        for p_ in bm["anh"]:
            print(f"- mở: {p_}")
        print("Xem kỹ chuyển động một mẫu: `v2/st.py nhanh mau --id mau.<id>` → ảnh dải 6 thời điểm. Bộ công cụ ngoài mẫu: lớp chu/the/hinh/video/web/py, nen_moi, camera, chuyen_canh, lớp phủ hoà trộn, mau_video (khi được phép) — xem từ điển.")
    except Exception as ex:
        print(f"(bảng mẫu đồ hoạ chưa sẵn: {ex})")


def lenh_broll(a):
    """MẮT B-ROLL: quét video phụ / thư mục tư liệu → doc/b-roll.json + bảng khung từng tệp; in cho AI mở ảnh và dùng lớp `video`"""
    from doc import broll as BR
    ph = doc_phieu(); d = ph["du_an"]
    ds = list(a.duong or [])
    if not ds:                                              # không đưa gì → video phụ của việc
        ds = [n.get("duong") for n in (ph.get("nguon") or chung.doc_json(os.path.join(d, "viec.json"), {}).get("nguon") or [])
              if isinstance(n, dict) and n.get("vai") == "phu"]
    if not ds:
        print("Cần đường dẫn tệp video hoặc thư mục: `nhanh broll <đường 1> [<đường 2>…]`"); sys.exit(2)
    # 1.2.23 (F-09): quét NỀN như doc/tron (trước: đồng bộ trong lệnh của AI — thư mục lớn vượt hạn Bash, bị ngắt, quét lại từ đầu mãi).
    # Lệnh chờ tối đa CHO_TOI_DA giây; chưa xong → "VẪN ĐANG CHẠY" (mã 75), chạy lại đúng lệnh để chờ tiếp (b-roll.json ghi sau mỗi tệp).
    ma = _chay_nen(ph, "broll", them=tuple(os.path.abspath(str(x)) for x in ds))
    if ma == 75:
        sys.exit(75)
    if ma != 0:
        _in_loi(ph, "broll"); sys.exit(1)
    print("\n".join(BR.dong_tom_tat(d)))
    try:
        from doc import tom_tat as TT
        TT.viet(d)                                          # cập nhật bản tóm tắt để lượt sau vẫn thấy
    except Exception as ex:
        print(f"(chưa cập nhật được bản tóm tắt: {type(ex).__name__}: {str(ex)[:160]} — b-roll.json đã ghi)")


def lam_broll(ph, ds):
    """1.2.23 (F-09): phần NỀN của `nhanh broll` — broll.quet ghi b-roll.json sau mỗi tệp (bị ngắt thì lần sau quét tiếp phần còn lại);
    chờ chỗ máy nặng như các bước khác (nhiều việc cùng lúc không giải mã chồng nhau)."""
    from doc import broll as BR
    d = ph["du_an"]
    with _giu_may("broll", d):
        BR.quet(d, ds, log=lambda m: chung.log(d, m))


def lenh_khung(a):
    """MẮT tầng 3: AI xin nhìn kỹ một đoạn → doc/soi-<tu>-<den>.jpg (+ -2 …), in đường ảnh; --nguon <n|đường> = nhìn một B-roll"""
    from doc import khung as K
    ph = doc_phieu(); d = ph["du_an"]
    if a.tu is None or a.den is None:
        print("Cần --tu <giây gốc> --den <giây gốc> (tuỳ chọn --fps N tới 30, --o-lon, --nguon <n|đường B-roll>)"); sys.exit(2)
    if getattr(a, "nguon", None):
        from doc import broll as BR
        try:
            kq = BR.soi(d, a.nguon, a.tu, a.den, a.fps)
        except Exception as ex:
            print(f"LỖI (b-roll): {ex}"); sys.exit(1)
        print(f"SOI B-ROLL {os.path.basename(kq['duong'])} {a.tu}–{a.den}s: {kq['so_khung']} khung ({kq['fps']:.1f} khung/giây) — MỞ:")
        print(f"  {kq['anh']}")
        return
    try:
        kq = K.soi(d, a.tu, a.den, a.fps, a.o_lon)
    except Exception as ex:
        print(f"LỖI (khung): {ex}"); sys.exit(1)
    print(f"SOI {a.tu}–{a.den}s gốc: {kq['so_khung']} khung ({kq['fps']} khung/giây) — MỞ HẾT:")
    for p in kq["anh"]:
        print(f"  {p}")
    for g in kq.get("ghi_chu") or []:
        print(f"  ({g})")


def lenh_tron(a):
    ph = doc_phieu()
    ma = _chay_nen(ph, "tron")
    if ma == 75:
        sys.exit(75)
    ph = doc_phieu()
    if ma != 0:
        _in_loi(ph, "tron"); sys.exit(1)
    d = ph["du_an"]
    danh_dau(ph, PHAN_TU_DUY, "v3 tron"); ghi_cong(ph, 1, True); ghi_cong(ph, 2, True)
    danh_dau(ph, PHAN_DUNG_TRON, "v3 tron")
    kq = _bo_canh_bao_che_cu(chung.doc_json(os.path.join(d, "kiem.json"), {}) or {})   # H-01: bỏ cảnh báo che cũ
    tg = chung.doc_json(os.path.join(d, "nhat-ky-thoi-gian.json"), []) or []
    che = [x for x in (kq.get("loi_dung") or []) if isinstance(x, dict) and x.get("id") == "de_mat"]
    if che and V4:                                         # 1.3.0: còn che mặt sau dựng = SỐ ĐO cho AI / người dùng quyết, không chặn giao
        _v4_tach(che, d)
        che = []
    if che:                                                # đã dựng nhưng còn lớp che mặt → AI phải sửa, không được giao
        _dem_dung_lap(d, "tron", che)                      # BAO-LOI: cùng lỗi che mặt lặp ≥ 3 lần → báo một lần
        print("TRỌN: DỪNG — đã dựng nhưng còn lớp CHE MẶT (máy không dời được). Sửa cong-thuc.json rồi `nhanh tron` lại:")
        for x in che:
            print(f"  - lớp {x.get('lop')} lúc {x.get('t')}s: đổi vi_tri (neo phía trên/dưới mặt, thu w/h) hoặc `ne_mat:false` nếu CỐ Ý đè (vd chữ sau người)")
        print(f"  (ảnh xem lại: {os.path.join(d, 'dung', 'xem-lai.jpg')})")
        sys.exit(1)
    print("TRỌN: XEM — video đã dựng. MỞ (Read) các ảnh dưới rồi quyết:")
    print(f"  1) {os.path.join(d, 'dung', 'xem-lai.jpg')}   (8 khung thành phẩm)")
    bias = sorted(glob.glob(os.path.join(glob.escape(os.path.join(d, "dung")), "bia-*.png")))   # 1.2.23 (E-19): tên việc có [ ]
    if bias:
        print(f"  2) {' · '.join(_bia_xem(b) for b in bias)}   ({len(bias)} bìa — bản xem 540 px; bản gốc PNG đủ khổ dùng khi giao)")
    elif _bia_bo(d):                                       # 1.2.23 (F-06)
        print("  2) không có bìa — công thức ghi `bia: {\"bo\": true}` (khách không cần bìa); giao video không kèm bìa")
    nghe_dong = []
    try:                                                   # 1.2.22: "tai" — tiếng thành ảnh + số (AI không nhận tệp âm)
        sys.path.insert(0, V3)
        from nao import nghe as _nghe
        with chung.DoThoiGian(d, "nghe"):
            p_bd, nghe_dong = _nghe.ban_do(d)
            p_uv, n_uv = _nghe.ung_vien(d)
        if p_bd:
            print(f"  3) {p_bd}   (BẢN ĐỒ NGHE: mức giọng · nhạc · SFX theo thời gian, vạch đỏ = mối cắt, vạch trắng = mốc SFX)")
        if p_uv:
            print(f"  4) {p_uv}   ({n_uv} câu tra tiếng × 5 ứng viên: sóng + phổ (dưới trầm, trên bổng; sáng = to) — viền vàng = đang dùng; "
                  f"muốn đổi thì ghi id ứng viên vào công thức)")
    except Exception as ex:
        print(f"  (không vẽ được bản đồ nghe: {type(ex).__name__})")
    for dong in nghe_dong:
        print("  " + dong)
    try:                                                   # 1.2.22: giống mẫu bao nhiêu % (mẫu gắn trong tin nhắn → bài học kênh đang bật)
        from hoc import so_mau as _sm
        km = _sm.so(d)
        if km:
            chung.ghi_json(os.path.join(d, "dung", "so-mau.json"), km)
            for dong in _sm.dong_tom_tat(km):
                print("  " + dong)
    except Exception as ex:
        print(f"  (không đo được độ giống mẫu: {type(ex).__name__})")
    if kq.get("may_sua"):
        print(f"  máy đã tự sửa {len(kq['may_sua'])} chỗ số học: " + "; ".join(str(x.get('mo_ta') or x.get('sua')) for x in kq["may_sua"][:6]))
    if kq.get("loi_dung"):
        print("  LỖI LÚC DỰNG (lớp bị bỏ/khác ý): " + "; ".join(str(x.get("mo_ta") if isinstance(x, dict) else x) for x in kq["loi_dung"][:6]))
    if kq.get("canh_bao"):
        print("  cảnh báo: " + "; ".join(x.get("mo_ta", "") for x in kq["canh_bao"][:6]))
    for dong in _tu_soi(d):
        print("  " + dong)
    print(f"  Đạt → `nhanh giao --bia <1..{max(1, len(bias))}>`. Chưa đạt → sửa cong-thuc.json rồi `nhanh tron` lại (chỉ dựng lại phần đổi).")
    print(f"  (máy: {sum(x.get('giay', 0) for x in tg):.0f}s tổng các bước tới giờ)")


def _bia_bo(d):
    """1.2.23 (F-06): kế hoạch đã chuẩn hoá ghi bỏ bước bìa (`bia: null` / `bia: {"bo": true}` trong công thức → ke-hoach.bia.bo)"""
    kh = chung.doc_json(os.path.join(d, "ke-hoach.json"), {}) or {}
    b = kh.get("bia") if isinstance(kh, dict) else None
    return isinstance(b, dict) and b.get("bo") is True


def _bia_xem(p):
    """1.2.19 (F2): bìa gửi AI xem = JPEG 540 px (≈ 1/12 token ảnh so với PNG 1080×1920); lỗi thì trả bản gốc"""
    try:
        from PIL import Image
        q = p[:-4] + "-xem.jpg"
        if not os.path.isfile(q) or os.path.getmtime(q) < os.path.getmtime(p):
            im = Image.open(p).convert("RGB"); im.thumbnail((540, 960)); im.save(q, quality=82)
        return q
    except Exception:
        return p


def _tu_soi(d):
    """PHIẾU TỰ SOI — chỉ SỐ ĐO khách quan của bản dựng (máy không phán nhiều/ít; AI đối chiếu với y_do và bản sắc kênh)"""
    kh = chung.doc_json(os.path.join(d, "ke-hoach.json"), {}) or {}
    lop = [l for l in kh.get("lop") or [] if isinstance(l, dict)]
    dh = [l for l in lop if l.get("kieu") in ("chu", "khoi", "the", "hinh", "mau", "web", "video", "duong", "py") and not str(l.get("id", "")).startswith("pd")]
    dur = float(kh.get("dur") or 0) or max([float(l.get("t1", 0)) for l in lop] + [1.0])
    ra = []
    if dh:
        t0s = sorted(float(l["t0"]) for l in dh)
        dinh = max(sum(1 for b in t0s[i:] if b < a + 10) for i, a in enumerate(t0s))
        ds = sorted((float(l["t0"]), float(l["t1"])) for l in dh)
        phu, cuoi = 0.0, 0.0
        for a_, b_ in ds:
            if b_ > cuoi:
                phu += b_ - max(a_, cuoi); cuoi = b_
        kieu = {((l.get("noi_dung") or {}).get("mau") if l.get("kieu") == "mau" else l.get("kieu")) for l in dh}
        td = [l for l in dh if l.get("kieu") == "mau" and any(k in str((l.get("noi_dung") or {}).get("mau", "")).lower() for k in ("glitch", "leak", "vet-sang", "chop", "3d", "phat-sang"))]
        ra.append(f"PHIẾU TỰ SOI · đồ hoạ {len(dh)} lớp ({len(dh) / max(0.5, dur / 60):.1f}/phút) · đông nhất {dinh} lớp mới/10 s · "
                  f"không đồ hoạ {100 * (1 - phu / dur):.0f}% thời lượng · {len(kieu)} kiểu · trình diễn {len(td)}")
    else:
        ra.append("PHIẾU TỰ SOI · không có lớp đồ hoạ")
    am = kh.get("am") or {}
    nh = am.get("nhac") or {}
    if nh:
        lu = (chung.doc_json(os.path.join(d, "cache", "am-do-sfx.json"), {}) or {}).get("nhac_duoi_giong_lu")   # 1.2.22: số THẬT đã trộn (trước in bảng −24/−18/−12)
        lu = lu if lu is not None else nh.get("db")
        ra.append(f"  nhạc `{nh.get('id') or nh.get('nghia')}` {lu if lu is not None else '?'} LU dưới giọng ({nh.get('muc') or 'db'}) · sfx {len(am.get('sfx') or [])}")
    else:
        ra.append("  không nhạc nền")
    cx = chung.doc_json(os.path.join(d, "doc", "cat-de-xuat.json"), {}) or {}
    tk = cx.get("thong_ke") or {}
    nguon_cat = kh.get("nguon_cat")
    ra.append(f"  cắt: {cx.get('dur_goc', '?')}s → {kh.get('dur', '?')}s (nhịp {_ten_nhip(cx.get('nhip'))}, bỏ {tk.get('lang', 0)} lặng + {tk.get('dem', 0)} ờ/đệm + {tk.get('lap', 0)} lặp"
              + (", AI tự cắt" if nguon_cat == "ai" else "") + ")")
    return ra


def _ten_nhip(n):
    """1.2.23 (F-13): nhịp đã dùng — tên AI/kênh chọn | số (lặng tối đa/giữ) | 'chưa chọn' (máy không cắt; trước in 'vua' dù không ai chọn)"""
    if not n:
        return "chưa chọn — không cắt lặng"
    if isinstance(n, dict):
        ten = n.get("nhip")
        so = ", ".join(f"{k} {n[k]}" for k in ("lang_toi_da", "lang_giu", "cat_dem", "bo_lap", "doan_toi_thieu") if n.get(k) is not None)
        return (f"{ten}; " if ten else "") + so if (ten or so) else "chưa chọn — không cắt lặng"
    return str(n)


def lenh_huy_buoc(a):
    """1.2.22: AI tự tắt bước máy (đọc/dựng) của CHÍNH việc này khi nghi treo — rồi chạy lại đúng lệnh đó. Không đụng việc khác."""
    ph = doc_phieu(); d = ph["du_an"]
    n = 0
    for tt in glob.glob(os.path.join(glob.escape(d), ".v3-*.json")):         # 1.2.23 (E-19): tên việc có [ ] vẫn thấy bước
        st = chung.doc_json(tt) or {}
        if st.get("trang_thai") == "chay" and st.get("pid"):
            bd = st.get("bat_dau") or st.get("luc")
            if _con_song(st["pid"], bd):
                if _la_cua_minh(st["pid"], bd):                  # 1.2.23 (T2-04): chỉ giết khi XÁC MINH được (không giết mù)
                    _giet(st["pid"]); n += 1
                else:
                    chung.log(d, f"huỷ bước: tiến trình {st['pid']} không xác minh được là của việc này → không tắt")
            chung.ghi_json(tt, dict(st, trang_thai="loi", loi="AI huỷ bước này để chạy lại", luc=time.time()))
    chung.log(d, f"huỷ bước máy của việc này: {n} tiến trình")
    print(f"ĐÃ HUỶ {n} bước máy đang chạy của việc này — chạy lại lệnh vừa treo (phần đã xong vẫn giữ trong cache)." if n
          else "Không có bước máy nào đang chạy của việc này.")


FOLDERID_DOWNLOADS = "{374DE290-123F-4565-9164-39C4925E467B}"


def _thu_muc_tai_ve():
    """1.2.23 (E-15): thư mục Tải về THẬT của người dùng — Windows hỏi SHGetKnownFolderPath(FOLDERID_Downloads) (Downloads đã chuyển sang
    ổ khác / OneDrive vẫn đúng), Mac ~/Downloads. Không hỏi được → ~/Downloads (ghi nhật ký lý do). Linux chưa hỗ trợ (14/11): ~/Downloads."""
    mac_dinh = os.path.expanduser("~/Downloads")
    if os.name != "nt":
        return mac_dinh
    try:
        import ctypes, uuid
        from ctypes import wintypes

        class _GUID(ctypes.Structure):
            _fields_ = [("Data1", wintypes.DWORD), ("Data2", wintypes.WORD), ("Data3", wintypes.WORD), ("Data4", ctypes.c_ubyte * 8)]
        u = uuid.UUID(FOLDERID_DOWNLOADS)
        g = _GUID(u.time_low, u.time_mid, u.time_hi_version, (ctypes.c_ubyte * 8).from_buffer_copy(u.bytes[8:]))
        sh32, ole = ctypes.WinDLL("shell32"), ctypes.WinDLL("ole32")
        sh32.SHGetKnownFolderPath.argtypes = (ctypes.POINTER(_GUID), wintypes.DWORD, wintypes.HANDLE, ctypes.POINTER(ctypes.c_void_p))
        ole.CoTaskMemFree.argtypes = (ctypes.c_void_p,)
        p = ctypes.c_void_p()
        hr = sh32.SHGetKnownFolderPath(ctypes.byref(g), 0, None, ctypes.byref(p))
        try:
            kq = ctypes.wstring_at(p.value) if hr == 0 and p.value else ""
        finally:
            if p.value:
                ole.CoTaskMemFree(p)
        if kq and os.path.isdir(kq):
            return kq
        chung.log(None, f"(thư mục Tải về hệ báo không dùng được: mã {hr & 0xFFFFFFFF:#x} «{kq}» → dùng {mac_dinh})")
    except Exception as ex:
        chung.log(None, f"(không hỏi được thư mục Tải về của Windows: {type(ex).__name__}: {ex} → dùng {mac_dinh})")
    return mac_dinh


def _ghi_font_da_giao(d, ho_so):
    """1.4.2 (L04-4): ghi font thật (tệp engine vẽ) của video vừa giao theo vai vào <hồ sơ>/font-da-giao.json (giữ 30 mục mới nhất)"""
    try:
        if not ho_so:
            return
        kh = chung.doc_json(os.path.join(d, "ke-hoach.json"), {}) or {}
        f = {}
        pd = (kh.get("phu_de") or {}).get("kieu_dang") or {}
        if pd.get("font_duong"):
            f["phu_de"] = pd["font_duong"]
        for l in kh.get("lop") or []:
            kd = l.get("kieu_dang") or {}
            fd = kd.get("font_duong") or (kd.get("chu") or {}).get("font_duong")
            if fd:
                vai = "tieu_de" if l.get("kieu") in ("chu", "khoi") else "nhan"
                f.setdefault(vai, fd)
        if not f:
            return
        p = os.path.join(chung.duong("ho_so"), ho_so, "font-da-giao.json")
        ls = chung.doc_json(p, []) or []
        ls = (ls if isinstance(ls, list) else []) + [dict(f, du_an=os.path.basename(d), luc=int(time.time()))]
        chung.ghi_json(p, ls[-30:])
    except Exception as ex:
        chung.log(d, f"(không ghi được font-da-giao: {type(ex).__name__}: {ex})")


def _cac_ban():
    """studio/cac_ban.py nạp theo đường dẫn (v3 không có studio/ trên sys.path)"""
    import importlib.util
    sp = importlib.util.spec_from_file_location("studio_cac_ban", os.path.join(os.path.dirname(V3), "studio", "cac_ban.py"))
    m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
    return m


def _giu_ban_cu(src, dst, d=None):
    """GenOS 1.3.x: sắp thay tệp giao bằng bản mới → giữ bản đang nằm đó vào <thư mục giao>/cac-ban/ (studio/cac_ban.py, nạp theo đường
    dẫn vì v3 không có studio/ trên sys.path). Mọi lỗi chỉ ghi nhật ký — không bao giờ chặn việc giao."""
    try:
        p = _cac_ban().giu(dst, src)
        if p:
            chung.log(d, f"giao: giữ bản đã giao trước → {p}")
        return p
    except Exception as ex:
        chung.log(d, f"(không giữ được bản đã giao trước: {type(ex).__name__}: {ex})")
        return None


def _chep_nguyen_tu(src, dst):
    """1.2.23 (T2-02): chép ra TÊN TẠM cạnh đích rồi os.replace — bị giết / mất điện giữa chừng không để lại <tên>.mp4 cụt mang tên thành phẩm.
    Đích đã có đúng cỡ và không cũ hơn nguồn (lần chạy trước đã chép xong) → bỏ qua. → True nếu đã chép mới."""
    try:
        s_src, s_dst = os.stat(src), os.stat(dst)
        if s_dst.st_size == s_src.st_size and s_dst.st_mtime >= s_src.st_mtime - 1:
            return False
    except OSError:
        pass
    tam = chung.ten_tam(dst)
    try:
        # 1.2.24: video cùng ổ → LIÊN KẾT CỨNG (0 byte thêm; dựng lại thay thanh-pham bằng os.replace nên bản giao cũ không bị đè).
        # 1.4.2 (L06-2): ẢNH (bìa) LUÔN CHÉP — trình vẽ bìa ghi đè NGAY TRÊN dung/bia-N.png (không os.replace), liên kết cứng làm bìa
        # khách đã nhận đổi theo khi AI vẽ lại.
        la_anh = src.lower().endswith((".png", ".jpg", ".jpeg", ".webp"))
        try:
            if la_anh:
                raise OSError("ảnh: chép, không liên kết cứng")
            os.link(src, tam)
        except OSError:
            shutil.copyfile(src, tam)           # khác ổ / ổ không hỗ trợ (FAT, ổ mạng) / ảnh → chép
        os.replace(tam, dst)
    except OSError as ex:
        raise RuntimeError(f"không chép được {os.path.basename(src)} ra {os.path.dirname(dst)}: {ex} "
                           f"(ổ còn {chung.o_dia_trong_gb(os.path.dirname(dst)) or '?'} GB)") from ex
    finally:
        if os.path.exists(tam):
            try:
                os.remove(tam)
            except OSError:
                pass
    return True


def _kiem_ky_thuat_co_dem(d, vid):
    """1.2.23 (T2-02): kiểm kỹ thuật thành phẩm — kết quả cũ đúng tệp (cỡ + giờ sửa khớp) thì dùng lại, không giải mã lại cả video mỗi lần
    chạy lại `giao`. Hạn theo thời lượng (≥ 600 s, 3 × thời lượng) thay trần cứng 600 s; nhịp tim vào nhật ký mỗi 5 phút để canh treo
    45 phút của bước nền không giết nhầm lúc đang đo video dài. Quá hạn → kt['chua_du'] (không lưu đệm, lần sau đo lại).
    1.2.23 (T3-07): "chưa xong" = `kt["xong"] is False` (nao/kiem: mã ≠ 0 bất kỳ — hết hạn, treo, tệp hỏng, ffmpeg lỗi — hoặc thiếu tổng kết
    âm lượng), không chỉ mã 124 → không dùng lại làm đệm; giữ `chua_du` của nao/kiem (chỉ đặt câu riêng khi nó chưa có); `lan_chua_xong` đếm
    số lần liên tiếp chưa xong trên CÙNG thành phẩm (lam_giao quyết dừng / giao kèm cảnh báo)."""
    import threading
    from nao import kiem as K
    p_kt = os.path.join(d, "kiem-ky-thuat.json")
    st_ = os.stat(vid)
    dau = {"co": st_.st_size, "mtime": round(st_.st_mtime, 3)}
    cu = chung.doc_json(p_kt) or {}
    cu = cu if isinstance(cu, dict) else {}
    if cu.get("_tep") == dau and cu.get("ma") != 124 and cu.get("xong") is not False:
        chung.log(d, "kiểm kỹ thuật: dùng kết quả đã đo cho đúng thành phẩm này")
        return cu
    dur = float((chung.ffprobe(vid) or {}).get("dur") or 0)
    han = max(600.0, 3.0 * dur)
    xong = threading.Event()

    def _nhip():
        t0 = time.time()
        while not xong.wait(300):
            chung.log(d, f"kiểm kỹ thuật: đang giải mã thành phẩm ({(time.time() - t0) / 60:.0f} phút, hạn {han / 60:.0f} phút)")
    th = threading.Thread(target=_nhip, daemon=True); th.start()
    try:
        with chung.DoThoiGian(d, "kiem_ky_thuat"):
            kt = K.kiem_ky_thuat(vid, timeout=han, du_an=d)
    finally:
        xong.set()
    kt = dict(kt, _tep=dau)
    if kt.get("ma") not in (0, None) and kt.get("xong") is None:
        kt["xong"] = False                                 # nao/kiem bản cũ (không có khoá xong): mã ≠ 0 = chưa xong
    if kt.get("xong") is False:
        if not kt.get("chua_du"):
            kt["chua_du"] = (f"kiểm kỹ thuật quá {han:.0f} s chưa giải mã hết thành phẩm" if kt.get("ma") == 124 else
                             f"kiểm kỹ thuật dừng giữa chừng (mã {kt.get('ma')})") + " — LUFS/đỉnh/khung đen có thể thiếu"
            chung.log(d, "⚠ " + kt["chua_du"])
        kt["lan_chua_xong"] = (int(cu.get("lan_chua_xong") or 1) + 1) if (cu.get("_tep") == dau and cu.get("xong") is False) else 1
    chung.ghi_json(p_kt, kt)
    return kt


def _thanh_pham_doc_duoc(vid):
    """thành phẩm mở được như video (ffprobe có hình + thời lượng)? → (True, "") | (False, lý do)"""
    inf = chung.ffprobe(vid)
    if not inf:
        return False, chung.ly_do_ffprobe(vid) or "ffprobe không đọc được"
    if not (inf.get("w") and inf.get("h")) or float(inf.get("dur") or 0) <= 0:
        return False, f"không có luồng hình / thời lượng ({inf.get('w')}×{inf.get('h')}, {inf.get('dur')} s)"
    return True, ""


def _xet_kiem_ky_thuat(d, vid, kt):
    """1.2.23 (T3-07): AI chỉ được GIAO khi kiểm kỹ thuật thật sự xong. Chưa xong (`kt["xong"] is False`):
    - thành phẩm không mở được như video → RuntimeError "THÀNH PHẨM HỎNG" (lỗi máy dựng: báo nhà sản xuất; chạy lại `nhanh tron`);
    - lần đầu trên thành phẩm này → LoiNguoiDung("kiem_chua_xong"): KHÔNG chép/giao, chạy lại `nhanh giao` (máy đo lại, không đệm);
    - lần thứ 2 liên tiếp trên CÙNG thành phẩm (máy chậm / video rất dài, đo mãi không kịp) → giao KÈM cảnh báo `chua_du` (không kẹt người
      dùng vô hạn); mã ≠ 124 (ffmpeg lỗi trên tệp mở được) thì báo nhà sản xuất một lần. → kt (có thể thêm chua_du)."""
    if kt.get("xong") is not False:
        return kt
    ok, ly = _thanh_pham_doc_duoc(vid)
    if not ok:
        raise RuntimeError(f"THÀNH PHẨM HỎNG — dung/thanh-pham.mp4 không mở được như video ({ly}); KHÔNG giao. Chạy lại `nhanh tron` để dựng lại "
                           "(các khúc đã có sẵn), rồi `nhanh giao`.")
    lan = int(kt.get("lan_chua_xong") or 1)
    if lan < 2:
        raise LoiNguoiDung("kiem_chua_xong", f"{kt.get('chua_du') or 'kiểm kỹ thuật chưa xong'} — video CHƯA được giao. Chạy lại `nhanh giao` "
                                             "(máy đo lại từ đầu; lần đo thứ hai vẫn chưa xong thì giao kèm cảnh báo).")
    kt = dict(kt, chua_du=f"{kt.get('chua_du') or 'kiểm kỹ thuật chưa xong'} — đã đo {lan} lần trên cùng thành phẩm mà chưa xong: GIAO KÈM "
                          "CẢNH BÁO — nói người dùng xem/nghe lại video (khung đen, đứng hình, âm lượng chưa được máy kiểm hết)")
    chung.log(d, "⚠ " + kt["chua_du"])
    if kt.get("ma") != 124 and lan == 2:                  # báo MỘT lần (lần thứ 2), không lặp mỗi lần giao lại
        _bao_loi_buoc(d, "giao", f"kiểm kỹ thuật lỗi {lan} lần trên thành phẩm mở được (mã {kt.get('ma')}): "
                                 + "; ".join(str(x.get("mo_ta")) for x in (kt.get("loi") or []) if isinstance(x, dict))[:600])  # BAO-LOI
    return kt


def lam_giao(ph, bia="1"):
    """1.2.23 (T2-02): phần NẶNG của giao chạy NỀN (`_lam giao`): kiểm kỹ thuật (có đệm), chép video + bìa ra thư mục giao (tên tạm → đổi
    tên), báo cáo. Kết quả → <dự án>/giao/ket-qua.json cho tiền cảnh (đóng phiếu, báo Studio, in)."""
    d = ph["du_an"]
    v = chung.doc_json(os.path.join(d, "viec.json")) or {}
    vid = os.path.join(d, "dung", "thanh-pham.mp4")
    if not os.path.isfile(vid):
        raise RuntimeError("chưa có dung/thanh-pham.mp4 — chạy `nhanh tron` trước")
    kt = _xet_kiem_ky_thuat(d, vid, _kiem_ky_thuat_co_dem(d, vid))   # 1.2.23 (T3-07): chưa xong → không giao (lần 2: kèm cảnh báo)
    bias = sorted(glob.glob(os.path.join(glob.escape(os.path.join(d, "dung")), "bia-*.png")))   # 1.2.23 (E-19): tên việc có [ ]
    try:
        so = max(1, min(len(bias), int(bia or 1))) if bias else 0
    except (TypeError, ValueError):
        so = 1 if bias else 0
    hs = chuan_bi_ho_so(ph.get("ho_so")) or {}
    bg = hs.get("ban_giao") or {}
    goc = os.path.expanduser(chung.NFC(bg["thu_muc"])) if bg.get("thu_muc") else _thu_muc_tai_ve()     # 1.2.23 (E-15)
    ra = os.path.join(goc, ph["ten"])
    for k in range(2, 100):
        dau = os.path.join(ra, ".du-an")
        try:
            cua_minh = os.path.exists(dau) and open(dau, encoding="utf-8").read().strip() == os.path.abspath(d)
        except OSError:
            cua_minh = False
        if not os.path.exists(ra) or cua_minh:
            break
        ra = os.path.join(goc, f"{ph['ten']}-{k}")
    os.makedirs(ra, exist_ok=True)
    with open(os.path.join(ra, ".du-an"), "w", encoding="utf-8") as f:
        f.write(os.path.abspath(d))
    chung.don_tep_tam(ra)                                  # tệp tạm của lần chép bị ngắt trước
    dst_v = os.path.join(ra, f"{ph['ten']}.mp4")
    _giu_ban_cu(vid, dst_v, d)                              # GenOS: giao lại không còn làm mất bản trước
    chung.log(d, f"giao: chép video → {dst_v}" if _chep_nguyen_tu(vid, dst_v) else f"giao: video đã có ở {dst_v}")
    bia_chinh = None
    da_ghi = set()
    if bias:
        thu_tu = [bias[so - 1]] + [b for i, b in enumerate(bias) if i != so - 1]
        for i, b in enumerate(thu_tu):
            dst = os.path.join(ra, f"bia-{ph['ten']}.png" if i == 0 else f"bia-{ph['ten']}-{i + 1}.png")
            _giu_ban_cu(b, dst, d)                          # 1.4.2 (L06-4): «các bản» giữ cả BÌA, không chỉ video
            _chep_nguyen_tu(b, dst)
            da_ghi.add(os.path.normcase(os.path.abspath(dst)))
            bia_chinh = bia_chinh or dst
    # 1.4.2 (L06-3): lần giao này ít bìa hơn (hoặc AI bỏ bìa) → bìa thừa của lần trước không được nằm lẫn (đã giữ vào cac-ban/ trước)
    for cu in glob.glob(os.path.join(glob.escape(ra), f"bia-{glob.escape(ph['ten'])}*.png")):
        ten_cu = os.path.basename(cu)
        if os.path.normcase(os.path.abspath(cu)) in da_ghi:
            continue
        if not re.fullmatch(re.escape(f"bia-{ph['ten']}") + r"(-\d+)?\.png", ten_cu):
            continue
        try:
            _cac_ban().giu(cu)
            os.remove(cu)
            chung.log(d, f"giao: bỏ bìa thừa của lần trước {ten_cu} (đã giữ trong cac-ban/)")
        except OSError as ex:
            chung.log(d, f"(không bỏ được bìa thừa {ten_cu}: {ex})")
    _ghi_font_da_giao(d, ph.get("ho_so"))                 # 1.4.2 (L04-4): font THẬT đã giao → hồ sơ (một nguồn máy đọc được)
    # báo cáo
    gd = os.path.join(d, "giao"); os.makedirs(gd, exist_ok=True)
    kq = _bo_canh_bao_che_cu(chung.doc_json(os.path.join(d, "kiem.json"), {}) or {})   # H-01: bỏ cảnh báo che cũ
    tg = chung.doc_json(os.path.join(d, "nhat-ky-thoi-gian.json"), []) or []
    ct = chung.doc_json(os.path.join(d, "cong-thuc.json"), {}) or {}
    dong = [f"# Báo cáo giao — {ph['ten']}", "", f"Hồ sơ **{ph.get('ho_so')}** · lõi 1.3 · {v.get('khung')}", "",
            f"Ý đồ của AI: {ct.get('ghi_chu', '')}", "", "## Thời gian máy", "", "| bước | giây |", "|---|---:|"]
    gop = {}
    for x in tg:
        gop[x["buoc"]] = gop.get(x["buoc"], 0) + x.get("giay", 0)
    dong += [f"| {k} | {g:.1f} |" for k, g in gop.items()] + [f"| **tổng** | **{sum(gop.values()):.0f}** |", "",
             "## Kiểm", f"- Kỹ thuật: LUFS {kt.get('lufs')} · đỉnh {kt.get('peak')} dBTP · đen {len(kt.get('khung_den') or [])} · đứng {len(kt.get('dong_bang') or [])}"]
    if kt.get("chua_du"):
        dong.append(f"- ⚠ {kt['chua_du']}")
    for x in kq.get("may_sua") or []:
        dong.append(f"- máy sửa: {x.get('lop')}: {x.get('mo_ta') or x.get('sua')}")
    for x in kq.get("canh_bao") or []:
        dong.append(f"- cảnh báo: {x.get('mo_ta')}")
    with open(os.path.join(gd, "bao-cao.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(dong) + "\n")
    # 1.2.21 (1h): KHÔNG chép thêm bản giao/<tên>.mp4 (thành phẩm đã có ở dung/thanh-pham.mp4 + Downloads) — giao/ chỉ giữ bao-cao.md + .du-an
    with open(os.path.join(gd, ".du-an"), "w", encoding="utf-8") as f:
        f.write(os.path.abspath(ra))
    chung.ghi_json(os.path.join(gd, "ket-qua.json"), {"ra": ra, "video": dst_v, "bia_chinh": bia_chinh, "so_bia": len(bias),
                                                      "lufs": kt.get("lufs"), "chua_du": kt.get("chua_du"), "may_giay": round(sum(gop.values()), 1),
                                                      "luc": time.time()})


def _rut_ban_sac_nhap(ph, d, v):
    """kênh CHƯA có bản sắc → rút bản sắc NHÁP từ chính video này (giữ nhất quán về sau). 1.2.23 (E-09): KHÔNG rút khi video làm theo
    VIDEO MẪU (mức sát / lấy ý) — mẫu chỉ áp cho video này, gu của mẫu không được thành bản sắc kênh. → (tóm tắt | "", lý do bỏ | "")"""
    muc = v.get("mau_muc") or ("lay_y" if v.get("mau_video") else None)
    if v.get("mau_video") and muc != "tham_khao":
        return "", f"không rút bản sắc kênh từ video này — làm theo video mẫu ({MUC_MAU.get(muc, muc).split(' — ')[0]}), mẫu chỉ áp cho riêng video này"
    p_ss = os.path.join(chung.duong("ho_so"), ph["ho_so"], "style-spec.json")
    if os.path.isfile(p_ss):
        return "", ""
    yd = (chung.doc_json(os.path.join(d, "cong-thuc.json"), {}) or {}).get("y_do")
    if isinstance(yd, dict) and yd.get("ban_sac_kenh") is False:      # AI đánh dấu video riêng một lần (dịp lễ, chủ đề riêng…)
        return "", "không rút bản sắc kênh từ video này — công thức ghi y_do.ban_sac_kenh=false (kiểu riêng một lần)"
    from hoc import spec_tu_cong_thuc as STC
    kh_ = chung.doc_json(os.path.join(d, "ke-hoach.json"), {}) or {}
    sp_ = STC.tao(kh_, tho=chung.doc_json(os.path.join(d, "cong-thuc.json")))   # 1.2.19 (D3): chỉ rút trường AI đã ghi
    chung.ghi_json(p_ss, sp_)
    return STC.tom_tat(sp_), ""


def lenh_giao(a):
    ph = doc_phieu(); d = ph["du_an"]
    v = chung.doc_json(os.path.join(d, "viec.json")) or {}
    vid = os.path.join(d, "dung", "thanh-pham.mp4")
    if not os.path.isfile(vid):
        print("CHẶN: chưa có video dựng — chạy `nhanh tron` trước"); sys.exit(2)
    # 1.2.23 (T2-02): kiểm kỹ thuật + chép chạy NỀN (trước: tiền cảnh, video dài trên máy yếu vượt trần 10 phút của lệnh Bash → bị giết,
    # chạy lại đo lại từ đầu → vòng lặp không bao giờ giao được)
    ma = _chay_nen(ph, "giao", them=(str(a.bia or 1),))
    if ma == 75:
        sys.exit(75)
    if ma != 0:
        _in_loi(ph, "giao"); sys.exit(1)
    kq = chung.doc_json(os.path.join(d, "giao", "ket-qua.json"), {}) or {}
    ra, dst_v, bia_chinh = kq.get("ra"), kq.get("video"), kq.get("bia_chinh")
    try:                                                   # 1.3.0 (N5): nhớ bìa chính đã chọn → giao lại từ trình chỉnh sửa giữ đúng bìa đó
        chung.ghi_json(os.path.join(d, "giao", "bia-chon.json"), {"bia": int(a.bia or 1)})
    except (OSError, ValueError, TypeError):
        pass
    if not (ra and dst_v and os.path.isfile(dst_v)):
        print(f"LỖI (giao): máy báo xong nhưng không thấy video đã giao ({dst_v}) — chạy lại `nhanh giao`"); sys.exit(1)
    ph = doc_phieu()
    bia_bo = _bia_bo(d)                                    # 1.2.23 (F-06): AI ghi bỏ bìa (khách không cần) → cổng bìa đạt, không bìa
    ghi_cong(ph, 3, True); ghi_cong(ph, 4, bool(kq.get("so_bia")) or bia_bo); ghi_cong(ph, 5, True); ghi_cong(ph, 6, True)
    danh_dau(ph, PHAN_DUNG_GIAO, "v3 giao")
    ph = doc_phieu(); ph["dong"] = time.strftime("%Y-%m-%d %H:%M:%S"); luu_phieu(ph)
    _ghi_buoc_xong(d, "giao")
    try:                                                   # lịch sử dùng kho → video sau của hồ sơ tránh lặp tài nguyên
        from kho import lich_su as KLS
        KLS.ghi_tu_du_an(d)
    except Exception as ex:
        chung.log(d, f"(chưa ghi được lịch sử dùng kho: {ex})")
    ban_sac, bo_ban_sac = "", ""
    try:
        ban_sac, bo_ban_sac = _rut_ban_sac_nhap(ph, d, v)
    except Exception as ex:
        chung.log(d, f"(chưa ghi được bản sắc nháp: {ex})")
    bao_loi = ""
    if os.environ.get("STUDIO_VIEC"):
        args = [sys.executable, os.path.join(SKILL, "studio", "bao.py"), "video", dst_v]
        if bia_chinh:
            args += ["--bia", bia_chinh]
        m_, o_, e_ = chay_co_han(args, han=120, du_an=d, buoc="báo Studio")      # 1.2.23 (T2-02): có hạn (trước: không timeout)
        if m_ != 0:
            bao_loi = ((e_ or o_ or "").strip().splitlines() or [f"mã {m_}"])[-1][:200]
            chung.log(d, f"⚠ chưa báo được video lên Studio (mã {m_}): {bao_loi}")
    print(f"GIAO XONG → {ra}\n  video {os.path.basename(dst_v)} · {kq.get('so_bia', 0)} bìa · máy {kq.get('may_giay', 0):.0f}s · LUFS {kq.get('lufs')}")
    if kq.get("chua_du"):
        print(f"  ⚠ {kq['chua_du']}")
    if bao_loi:
        print(f"  ⚠ CHƯA BÁO ĐƯỢC video lên Studio ({bao_loi}) — nói người dùng mở thư mục trên để lấy video.")
    if ban_sac:
        print(f"  BẢN SẮC KÊNH (nháp, từ video đầu tiên): {ban_sac} — nói cho người dùng một dòng; các video sau giữ nhất quán, đổi bằng gop-y.")
    elif bo_ban_sac:
        print(f"  ({bo_ban_sac})")


# ───────────────────────────────────────────── HỌC (tab Học của hồ sơ): học NGÔN NGỮ THỊ GIÁC → Style Spec
def _tim_tai_video():
    """1.2.20: công cụ tải video đi kèm gói (…/taivideo.py cạnh app, hoặc tai-video-kenh/scripts) rồi mới tới skill cá nhân"""
    goc = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    for p in (os.path.join(goc, "taivideo.py"), os.path.join(goc, "tai-video-kenh", "scripts", "taivideo.py"),
              os.path.join(goc, "tai-video-kenh", "taivideo.py"), os.path.expanduser("~/.claude/skills/tai-video-kenh/scripts/taivideo.py")):
        if os.path.isfile(p):
            return p
    return ""


TAI_VIDEO = _tim_tai_video()
DUOI_VIDEO = (".mp4", ".mov", ".m4v", ".mkv", ".webm", ".avi")


MUC_MAU = {"sat": "SÁT MẪU — theo nhịp cắt, mật độ chữ, thứ tự lớp, vị trí, cách chữ hiện, nháy sáng, tiếng động của mẫu (đặt theo lời video này); "
                  "mẫu THẮNG gu thưa/ít của kênh, chỉ MÀU + FONT giữ của kênh trừ khi câu lệnh cho lấy",
           "lay_y": "LẤY Ý — giữ ngữ pháp của mẫu (kiểu cụm, cách hiện, cỡ theo vai), bạn đổi chi tiết theo nội dung; màu + font của kênh trừ khi câu lệnh cho lấy",
           "tham_khao": "CHỈ THAM KHẢO — xem cách làm của mẫu, bản sắc kênh vẫn là chính"}


LECH_AM_GIAY = 0.5           # am16.wav dài lệch thời lượng tiếng của mẫu quá ngưỡng này = tệp cụt (bị giết / mất điện giữa chừng)


def _dur_luong_tieng(v):
    """thời lượng LUỒNG TIẾNG đầu tiên của video (stream duration, hoặc thẻ DURATION của mkv/webm) — KHÔNG phải độ dài container
    (tiếng hay kết thúc trước hình). Không đọc được → None."""
    ma, out, _ = chung.sh([chung.duong("ffprobe"), "-v", "error", "-select_streams", "a:0", "-print_format", "json",
                           "-show_entries", "stream=duration:stream_tags=DURATION", v], timeout=120)
    if ma != 0:
        return None
    try:
        s = (json.loads(out).get("streams") or [{}])[0]
    except (ValueError, AttributeError, IndexError):
        return None
    try:
        d_ = float(s.get("duration") or 0)
        if d_ > 0:
            return d_
    except (TypeError, ValueError):
        pass
    m = re.match(r"^(\d+):(\d+):(\d+(?:\.\d+)?)$", str((s.get("tags") or {}).get("DURATION") or "").strip())
    if m:
        return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    return None


def _dau_mau(v):
    """dấu nhận diện tệp mẫu (cỡ + thời điểm sửa) — am16.wav chỉ dùng lại khi đúng của tệp mẫu này"""
    try:
        s = os.stat(v)
        return [int(s.st_size), int(s.st_mtime)]
    except OSError:
        return None


def _am16_mau(v, d_loi, du_an=None):
    """1.2.23 (T2-14): tiếng 16 kHz của video mẫu cho Whisper — tách vào tệp TẠM (canh đứng im qua chung.chay_ffmpeg), chỉ đổi tên sang
    am16.wav khi ffmpeg xong mã 0 (và, khi đọc được, khớp thời lượng LUỒNG TIẾNG ±LECH_AM_GIAY); rồi ghi am16.json (dấu tệp mẫu + cỡ wav).
    am16.wav chỉ dùng lại khi am16.json khớp — tệp cụt của lần bị giết / mất điện (bản cũ ghi thẳng tên đích, không có am16.json) → tách lại.
    Vòng 2: so với thời lượng LUỒNG TIẾNG, không phải độ dài container (mẫu có tiếng ngắn hơn hình trước đây bị coi là cụt MÃI).
    → (đường am16 | None, lỗi | None). Mẫu không có tiếng → (None, None)."""
    inf = chung.ffprobe(v) or {}
    if inf and not inf.get("co_am", True):
        return None, None
    dur_am = _dur_luong_tieng(v)
    am16, p_dau = os.path.join(d_loi, "am16.wav"), os.path.join(d_loi, "am16.json")
    dau = _dau_mau(v)

    def _bo(p):
        try:
            os.remove(p)
        except FileNotFoundError:
            pass

    if os.path.isfile(am16):
        ghi = chung.doc_json(p_dau, {}) or {}
        try:
            co = os.path.getsize(am16)
        except OSError:
            co = -1
        if dau and isinstance(ghi, dict) and ghi.get("mau") == dau and ghi.get("co") == co and co > 44:
            return am16, None
        chung.log(du_an, "lời mẫu: am16.wav cũ không có dấu hoàn tất (tệp cụt của lần bị ngắt, hoặc của mẫu khác) → tách lại")
        try:
            _bo(p_dau); _bo(am16)
        except OSError as ex:
            return None, f"không xoá được am16.wav cũ: {ex}"
    tam = os.path.join(d_loi, f"am16.{os.getpid()}.tmp.wav")
    ma, err = chung.chay_ffmpeg([chung.duong("ffmpeg"), "-v", "error", "-y", "-nostdin", "-i", v, "-vn", "-ac", "1", "-ar", "16000", tam],
                                du_an, "tách tiếng video mẫu 16 kHz", dur=dur_am or inf.get("dur") or None)
    if ma != 0 or not os.path.isfile(tam):
        try:
            _bo(tam)
        except OSError:
            pass
        return None, f"tách tiếng mẫu lỗi (mã {ma}): {(err or '').strip()[-200:]}"
    d_ = float((chung.ffprobe(tam) or {}).get("dur") or 0)
    if d_ <= 0 or (dur_am and abs(d_ - dur_am) > LECH_AM_GIAY):
        try:
            _bo(tam)
        except OSError:
            pass
        return None, (f"tiếng tách ra dài {d_:.1f}s ≠ luồng tiếng của mẫu {dur_am:.1f}s — không dùng" if dur_am
                      else "tiếng tách ra rỗng — không dùng")
    os.replace(tam, am16)
    chung.ghi_json(p_dau, {"mau": dau, "co": os.path.getsize(am16), "dur": round(d_, 3)})
    return am16, None


def _so_lieu_du(tm):
    """1.2.23 (T4-03): so-lieu.json của thư mục học là dấu 'máy đo XONG' → (True, "") | (False, lý do thiếu | "" khi chưa có tệp).
    hoc.chuan_bi 1.2.23 chỉ ghi tệp này khi đủ pha cốt lõi; thư mục cũ (≤ 1.2.22) ghi cả khi động học / bằng chứng lỗi
    ({"dong_hoc": {"loi": …}}) hoặc pha ghi "lỗi: …" → coi là CHƯA xong để đo lại (trước: bỏ qua mãi, AI viết spec thiếu động học)."""
    sl = chung.doc_json(os.path.join(tm, "so-lieu.json"))
    if not isinstance(sl, dict) or not sl:
        return False, ("so-lieu.json hỏng" if os.path.isfile(os.path.join(tm, "so-lieu.json")) else "")
    thieu = [k for k in ("dong_hoc", "bang_chung") if isinstance(sl.get(k), dict) and sl[k].get("loi")]
    pha = sl.get("pha") if isinstance(sl.get("pha"), dict) else {}
    thieu += [k for k, x in pha.items() if isinstance(x, str) and x.startswith("lỗi") and k not in thieu
              and k in ("dong_hoc", "bang_chung", "bang_khung", "bang_deu")]
    return (False, ", ".join(thieu)) if thieu else (True, "")


def _hoc_tang2(v, tm, log=print, du_an=None, ngon_ngu=None, ep=False):
    """TẦNG 2 của bộ học (1.2.20): bản ghi thi công + ngữ pháp — dùng chung cho tab Học và video mẫu gắn trong tin nhắn (1.2.22).
    1.2.23 (T2-14): lỗi đọc lời mẫu / tầng 2 ghi vào <tm>/tang2-loi.json (máy in cho AI: 'bản ghi không bám lời'), không chỉ một dòng nhật ký;
    lần trước có lỗi lời thì lần sau làm lại (không coi ngu-phap.json cũ là xong). → danh sách lỗi (rỗng = đủ).
    1.2.23 (F-15): ngon_ngu = ngôn ngữ nhận lời mẫu (việc truyền ngôn ngữ của việc; tab Học không có → "vi", mặc định anh quyết).
    1.2.23 (T4-03): ngu-phap.json chỉ được coi là xong khi <tm>/tang2.json ghi đúng khoá video này (C.bam: đường + cỡ + giờ sửa) — đổi video
    mẫu trong cùng dự án / thư mục cũ chưa có khoá / ngu-phap sinh từ số đo thiếu (ep=True: máy vừa đo lại) → làm lại tầng 2."""
    p_loi = os.path.join(tm, "tang2-loi.json")
    p_khoa = os.path.join(tm, "tang2.json")
    if os.environ.get("V3_HOC_TANG2", "1") == "0":
        return []
    khoa = chung.bam(v)
    cu = chung.doc_json(p_khoa)
    if not ep and os.path.isfile(os.path.join(tm, "ngu-phap.json")) and not os.path.isfile(p_loi)             and isinstance(cu, dict) and cu.get("khoa_video") == khoa:
        return []
    loi = []
    try:
        from hoc import ban_ghi as BG, ngu_phap as NP
        loi_mau = None
        try:                                       # mốc từng từ của lời mẫu (Whisper, cache theo băm) → cụm bám từ nào
            from doc import loi as LOI
            d_loi = os.path.join(tm, "_loi"); os.makedirs(os.path.join(d_loi, "doc"), exist_ok=True)
            am16, l_am = _am16_mau(v, d_loi, du_an)
            if l_am:
                loi.append(f"lời mẫu không đọc được — {l_am}; bản ghi KHÔNG bám lời")
            elif am16:
                import quy_trinh as _QT
                lj = chung.doc_json(_QT.nhan_loi(LOI, d_loi, am16, ngon_ngu))
                loi_mau = lj.get("tu") if isinstance(lj, dict) else None
                if not loi_mau:
                    loi.append("lời mẫu: nhận giọng không ra chữ — bản ghi KHÔNG bám lời")
        except Exception as ex:
            loi.append(f"lời mẫu không đọc được ({type(ex).__name__}: {str(ex)[:160]}) — bản ghi KHÔNG bám lời")
            loi_mau = None
        for x in loi:
            log("(" + x + ")")
        BG.tao(v, tm, loi=loi_mau, log=log)
        NP.tu_thu_muc(tm, log=log)
    except Exception:
        loi.append(f"tầng 2 bản ghi/ngữ pháp chưa chạy được: {traceback.format_exc(limit=2)[-300:]}")
        log("(" + loi[-1] + ")")
    if loi:
        chung.ghi_json(p_loi, {"luc": time.strftime("%Y-%m-%d %H:%M:%S"), "loi": loi})
    else:
        try:
            os.remove(p_loi)
        except OSError:
            pass
        if os.path.isfile(os.path.join(tm, "ngu-phap.json")):
            chung.ghi_json(p_khoa, {"khoa_video": khoa, "luc": time.strftime("%Y-%m-%d %H:%M:%S")})
    return loi


TAI_HAN_GIAY = 2400          # một link: tikwm/fdown + yt-dlp -J (300 s) + tải (1800 s) của taivideo — trần CẢ CÂY (yt-dlp, ffmpeg ghép)
TAI_IM_GIAY = 600            # một link không có byte mới (thư mục học, đầu ra của taivideo) trong ngần này giây = đứng im → tắt cả cây


def _co_thu_muc(thu):
    """tổng cỡ tệp (không đệ quy) — tiến độ tải (.part của yt-dlp lớn dần)"""
    n = 0
    try:
        for x in os.scandir(thu):
            try:
                if x.is_file():
                    n += x.stat().st_size
            except OSError:
                pass
    except OSError:
        pass
    return n


def _tep_da_tai_csv(thu, url):
    """danh_sach.csv của taivideo (nó bỏ qua link đã tải) → tên tệp của url | None"""
    import csv
    try:
        with open(os.path.join(thu, "danh_sach.csv"), encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                if r.get("url") == url and r.get("status") == "ok" and r.get("file") and os.path.isfile(os.path.join(thu, r["file"])):
                    return r["file"]
    except (OSError, ValueError):
        pass
    return None


def _tai_link(thu, links):
    """1.2.23 (E-06, T2-11): tải TỪNG link qua chay_co_han (hạn thật, giết cả cây khi quá hạn / đứng im); link đã tải (thu/_da-tai.json,
    hoặc danh_sach.csv của taivideo) bỏ qua — chạy lại không tải lại. → danh sách lỗi"""
    p_dt = os.path.join(thu, "_da-tai.json")
    da = chung.doc_json(p_dt, {}) or {}
    loi = []
    for i, url in enumerate(links, 1):
        tep = [t for t in (da.get(url) or []) if os.path.isfile(os.path.join(thu, t))]
        if tep:
            chung.log(thu, f"[{i}/{len(links)}] đã tải trước: {url} → {', '.join(tep)}")
            continue
        truoc = {x for x in os.listdir(thu) if x.lower().endswith(DUOI_VIDEO)}
        p_l = os.path.join(thu, "_link-dang-tai.txt")
        with open(p_l, "w", encoding="utf-8") as f:
            f.write(url + "\n")
        chung.log(thu, f"[{i}/{len(links)}] tải {url}")
        ma, out, err = chay_co_han([sys.executable, TAI_VIDEO, "--file", p_l, "--out", thu], han=TAI_HAN_GIAY, im_toi_da=TAI_IM_GIAY,
                                   theo_doi=lambda: _co_thu_muc(thu), du_an=thu, buoc=f"tải link {i}")
        moi = sorted(x for x in os.listdir(thu) if x.lower().endswith(DUOI_VIDEO) and x not in truoc)
        if not moi:
            cu = _tep_da_tai_csv(thu, url)
            moi = [cu] if cu else []
        if moi:
            da[url] = moi
            chung.ghi_json(p_dt, da)
            chung.log(thu, f"[{i}/{len(links)}] xong: {', '.join(moi)}")
        else:
            ly_do = ((err or "").strip().splitlines() or (out or "").strip().splitlines() or [f"mã {ma}"])[-1][:300]
            loi.append(f"{url}: {ly_do}")
            chung.log(thu, f"[{i}/{len(links)}] LỖI tải {url} (mã {ma}): {ly_do}")
    return loi


def lam_hoc(thu):
    """1.2.23 (E-06): phần NẶNG của hoc-chuan-bi chạy NỀN (tiến trình `_lam hoc`, sống qua trần 10 phút của một lệnh Bash): tải link →
    gắn video trên máy → mỗi video: máy đo (bỏ qua nếu đã có so-lieu.json) + tầng 2. Kết quả → thu/.v3-hoc-kq.json cho tiền cảnh in."""
    p_ng = os.path.join(thu, "nguon.txt")
    dong = [x.strip() for x in open(p_ng, encoding="utf-8").read().splitlines() if x.strip() and not x.startswith("#")] if os.path.isfile(p_ng) else []
    links = list(dict.fromkeys(x for x in dong if re.match(r"https?://", x)))
    kq = {"loi_tai": [], "video": [], "loi_video": {}, "tang2_loi": {}}
    if links:
        if os.path.isfile(TAI_VIDEO):
            chung.log(thu, f"▶ tải {len(links)} link…")
            kq["loi_tai"] = _tai_link(thu, links)
        else:
            kq["loi_tai"] = ["chưa có công cụ tải video (skill tai-video-kenh) — chỉ học video trên máy"]
            chung.log(thu, "! " + kq["loi_tai"][0])
    for x in dong:
        x = chung.NFC(x)
        if re.match(r"https?://", x) or not os.path.isfile(x):
            continue
        dich = os.path.join(thu, os.path.basename(x))
        if not os.path.exists(dich):
            try:
                os.link(x, dich)
            except OSError:
                tam = chung.ten_tam(dich)                        # chép dở (bị giết) không để lại tệp cụt mang tên thật
                try:
                    shutil.copyfile(x, tam)
                    os.replace(tam, dich)
                finally:
                    if os.path.exists(tam):
                        os.remove(tam)
    vs = sorted(p for p in glob.glob(os.path.join(glob.escape(thu), "*")) if p.lower().endswith(DUOI_VIDEO))
    kq["video"] = vs
    if not vs:
        chung.ghi_json(os.path.join(thu, ".v3-hoc-kq.json"), kq)
        return
    from hoc import hoc as H
    for k, v in enumerate(vs, 1):
        ma = chung.slug(os.path.splitext(os.path.basename(v))[0], 40)
        tm = os.path.join(thu, ma)
        chung.log(thu, f"── video {k}/{len(vs)}: {os.path.basename(v)}")
        du, ly_do_thieu = _so_lieu_du(tm)
        if not du:
            if ly_do_thieu:                                  # 1.2.23 (T4-03): thư mục học cũ (≤ 1.2.22) đóng dấu "xong" dù pha lỗi → đo lại
                chung.log(thu, f"  so-lieu.json cũ thiếu {ly_do_thieu} → đo lại phần thiếu")
            try:
                H.chuan_bi(v, tm, log=lambda m: chung.log(thu, "  " + str(m)))
            except (Exception, SystemExit) as ex:            # một video hỏng không bỏ cả buổi học (HocThieu / RuntimeError tệp hỏng)
                kq["loi_video"][v] = f"{type(ex).__name__}: {str(ex)[:300]}"
                chung.log(thu, f"  ! máy đo video này lỗi: {kq['loi_video'][v]}")
                continue
        # 1.2.20 — TẦNG 2: bản ghi thi công (mọi vệt chữ, cụm, đường cong chuyển động, sau người) + ngữ pháp (công thức có tham số)
        l2 = _hoc_tang2(v, tm, log=lambda m: chung.log(thu, "  " + str(m)), du_an=thu, ep=bool(ly_do_thieu))
        if l2:
            kq["tang2_loi"][v] = l2
    chung.ghi_json(os.path.join(thu, ".v3-hoc-kq.json"), kq)


def lenh_hoc_chuan_bi(a):
    """thu/nguon.txt (link hoặc đường dẫn video) → tải/gắn video → mỗi video: bảng khung đều + dải khung quanh sự kiện → in ảnh cho AI.
    1.2.23 (E-06): phần nặng chạy NỀN như doc/tron — quá ~9 phút in "VẪN ĐANG CHẠY" (mã 75), chạy lại đúng lệnh để chờ tiếp."""
    thu = os.path.abspath(chung.NFC(a.thu))
    if not os.path.isdir(thu):
        print(f"CHẶN: không có thư mục học {thu}"); sys.exit(2)
    ph_hoc = {"du_an": thu}
    chu = _tim_chu_ai()                                    # vòng 2: việc nền gắn với AI đang chạy lệnh này (AI dừng → nền tự tắt, không mồ côi)
    if not chu:
        print("(không thấy tiến trình AI phía trên lệnh này — việc học nền không gắn với AI nào, chạy tới khi xong / hết hạn của từng bước)")
    ma_ = _chay_nen(ph_hoc, "hoc", them=(str(chu[0]), f"{chu[1]:.3f}") if chu else ())
    if ma_ == 75:
        sys.exit(75)
    if ma_ != 0:
        _in_loi(ph_hoc, "hoc"); sys.exit(1)
    kq = chung.doc_json(os.path.join(thu, ".v3-hoc-kq.json"), {}) or {}
    for l_ in kq.get("loi_tai") or []:
        print(f"! tải link lỗi: {l_}")
    vs = [p for p in kq.get("video") or [] if os.path.isfile(p)]
    if not vs:
        print("CHẶN: không có video nào để học"); sys.exit(2)
    print(f"ĐỌC TRƯỚC: {os.path.join(V3, 'hoc', 'HUONG-DAN-AI.md')} (cách viết spec từ số đo máy; máy đo đồ hoạ còn yếu — tin MẮT hơn số với đồ hoạ)")
    print(f"HỌC {len(vs)} video — học CÁCH LÀM (bố cục so với mặt, chữ hiện ra thế nào, đồ hoạ, nhịp theo lời), KHÔNG chép chữ/logo/mặt/giọng.")
    for v in vs:
        ma = chung.slug(os.path.splitext(os.path.basename(v))[0], 40)
        tm = os.path.join(thu, ma)
        if (kq.get("loi_video") or {}).get(v):
            print(f"\n## {ma}  ({os.path.basename(v)}) — ⚠ MÁY ĐO LỖI, bỏ video này: {kq['loi_video'][v]}")
            continue
        sl = chung.doc_json(os.path.join(tm, "so-lieu.json"), {}) or {}
        print(f"\n## {ma}  ({os.path.basename(v)} · {sl.get('dur', 0):.0f}s · {sl.get('so_cat')} cắt · cảnh TB {sl.get('canh_tb_s')}s · mặt TB {sl.get('mat_tb')})")
        def _thu_tu(p):                                    # 1.2.20: đúng thứ tự xem (khung → động học → soi/cận chữ), số 2 trước 10
            b = os.path.basename(p)
            nhom = 0 if "khung" in b else 1 if "dong-hoc" in b else 2 if "soi" in b else 3 if "chi-tiet" in b else 4
            so = re.findall(r"(\d+)", b)
            return (nhom, b.split("-")[-2] if nhom in (2, 3) else "", int(so[-1]) if so else 0, b)
        for p in [os.path.join(tm, "bang-deu.jpg")] + sorted(glob.glob(os.path.join(glob.escape(tm), "bang-su-kien-*.jpg")), key=_thu_tu):
            if os.path.isfile(p):
                print(f"- mở: {p}")
        for ten_, mt_ in (("ban-ghi.md", "BẢN GHI THI CÔNG — mọi cụm chữ của mẫu, từng dòng: cỡ/màu/xoay/trễ, vào-ra ở mức đường cong, sau người, bám lời"),
                          ("ngu-phap.md", "NGỮ PHÁP — công thức cụm có tham số + luật đặt/nhịp/màu (máy gom từ bản ghi; đây là thứ AI dùng lại khi dựng)"),
                          ("ban-ghi-lop.json", "bản lớp engine của bản ghi (px theo khung bản ghi; trường máy không đo được ghi ở ai_quyet)")):
            if os.path.isfile(os.path.join(tm, ten_)):
                print(f"- đọc: {os.path.join(tm, ten_)}  ({mt_})")
        for ten_, mt_ in (("dong_hoc.json", "số đo chuyển động chữ/phụ đề"), ("spec-may.json", "Style Spec máy đo sẵn — sửa/bổ sung")):
            if os.path.isfile(os.path.join(tm, ten_)):
                print(f"- số đo: {os.path.join(tm, ten_)}  ({mt_})")
        for l_ in (kq.get("tang2_loi") or {}).get(v) or []:    # 1.2.23 (T2-14): bản ghi không bám lời → AI biết, không học sai nhịp
            print(f"- ⚠ {l_}")
        print(f"- viết: {os.path.join(tm, 'style-spec.json')}  (theo khuôn {os.path.join(V3, 'nao', 'style_spec.schema.json')})")
        print(f"- viết: {os.path.join(tm, 'bai-hoc.json')}  {{\"ten\": \"tên ngắn cách làm\", \"da_hoc\": [\"≥3 chi tiết kỹ thuật cụ thể\"], \"hop_noi_dung\": [\"…\"], \"cau_truc\": [\"…\"]}}")
    print(f"\nXONG thì: \"{sys.executable}\" v3/cau_noi.py hoc-luu --thu \"{thu}\" --ho-so <hồ sơ>")


def lenh_hoc_luu(a):
    """mỗi video đã có style-spec.json (+ bai-hoc.json) → nao/ca-nhan/<hs>/hoc/<ma>.json (+ ảnh) — hiện trong tab Học, bật/tắt được"""
    thu = os.path.abspath(a.thu)
    hs = a.ho_so
    d = os.path.join(chung.duong("ho_so"), hs, "hoc")
    os.makedirs(d, exist_ok=True)
    so = 0
    spec_cuoi, ma_cuoi = None, None
    da_dung = set()
    for tm in sorted(glob.glob(os.path.join(glob.escape(thu), "*", ""))):
        spec = chung.doc_json(os.path.join(tm, "style-spec.json"))
        if not spec:
            continue
        try:                                               # 1.2.20: spec AI viết phải đúng schema — sai thì không lưu (trước: lưu bừa, lúc dựng bỏ cả bản sắc)
            from hoc import kiem_spec as _KS
            loi_ss = _KS.kiem(spec)
        except Exception:
            loi_ss = []
        if loi_ss:
            print(f"✗ {os.path.basename(tm.rstrip('/\\'))}: style-spec.json sai schema, KHÔNG lưu — " + "; ".join(str(x) for x in loi_ss[:4]))
            continue
        bh = chung.doc_json(os.path.join(tm, "bai-hoc.json"), {}) or {}
        ma = "ss-" + chung.slug(bh.get("ten") or os.path.basename(tm.rstrip("/\\")), 40)
        if ma in da_dung or os.path.isfile(os.path.join(d, ma + ".json")):     # 1.2.20: không ghi đè bài trùng tên
            k = 2
            while ma + f"-{k}" in da_dung or os.path.isfile(os.path.join(d, ma + f"-{k}.json")):
                k += 1
            ma = ma + f"-{k}"
        da_dung.add(ma)
        spec_cuoi, ma_cuoi = spec, ma
        sl = chung.doc_json(os.path.join(tm, "so-lieu.json"), {}) or {}
        bai = {"ten": bh.get("ten") or ma, "nguon": os.path.basename(tm.rstrip("/\\")), "luc": time.strftime("%Y-%m-%d %H:%M"), "loai": "style_spec",
               "da_hoc": bh.get("da_hoc") or [], "hop_noi_dung": bh.get("hop_noi_dung") or [], "cau_truc": bh.get("cau_truc") or [],
               "hanh_dong_tom_tat": [f"{k}: {json.dumps(spec.get(k), ensure_ascii=False)[:160]}" for k in ("layout", "motion_vocab", "type_scale") if spec.get(k)],
               "style_spec": spec, "dai_mau": sl.get("dur"), "bat": True, "anh": True}
        try:                                               # dòng thời gian mẫu (máy sinh từ số đo) — AI lúc dựng thấy nhịp & thứ tự thật
            from hoc import dong_thoi_gian as _DTG
            bai["dong_thoi_gian"] = _DTG.tu_thu_muc(tm)
        except Exception:
            bai["dong_thoi_gian"] = []
        # 1.2.20: NGỮ PHÁP (công thức có tham số) → AI lúc dựng dùng ngữ pháp, không dùng chữ mẫu.
        # 1.2.23 (J-11): bỏ đọc tệp + ảnh đối chiếu — chỉ hoc/dung_lai.py (đã gỡ, không ai gọi) sinh ra chúng; ảnh bài = bảng đều.
        np_ = chung.doc_json(os.path.join(tm, "ngu-phap.json"))
        if np_:
            try:
                from hoc import ngu_phap as _NP
                bai["ngu_phap"] = np_; bai["ngu_phap_doc"] = _NP.doc_duoc(np_); bai["loai"] = "ngu_phap"
            except Exception as ex:                          # không nuốt im: bài vẫn lưu (style_spec), ghi rõ vì sao thiếu ngữ pháp
                print(f"  ! {bai['nguon']}: ngữ pháp không nạp được ({type(ex).__name__}: {str(ex)[:120]}) — bài lưu không kèm ngữ pháp")
        chung.ghi_json(os.path.join(d, ma + ".json"), bai)
        anh = os.path.join(tm, "bang-deu.jpg")
        if os.path.isfile(anh):
            shutil.copyfile(anh, os.path.join(d, ma + ".jpg"))
        so += 1
        print(f"✓ lưu bài {ma}: {bai['ten']} ({len(bai['da_hoc'])} ý đã học)")
    if not so:
        print("CHẶN: chưa có style-spec.json nào trong các thư mục video"); sys.exit(2)
    try:                                                   # spec HỌC được thay bản nháp (rút từ video đầu) làm bản sắc kênh
        p_ss = os.path.join(chung.duong("ho_so"), hs, "style-spec.json")
        cu = chung.doc_json(p_ss) or {}
        if spec_cuoi and (not cu or (cu.get("_nguon") or {}).get("loai") == "video_dau_tien"):
            moi = dict(spec_cuoi); ma = ma_cuoi; moi["_nguon"] = {"loai": "hoc_video_mau", "bai": ma, "luc": time.strftime("%Y-%m-%d %H:%M")}
            chung.ghi_json(p_ss, moi)
            print(f"  bản sắc kênh = spec học từ video mẫu ({ma}); máy áp vào mọi trường AI bỏ trống khi dựng.")
    except Exception as ex:
        print(f"  (chưa ghi được bản sắc từ bài học: {ex})")
    print(f"XONG: {so} bài vào thư viện học của hồ sơ {hs} — AI thấy khi dựng mọi video của hồ sơ (tắt trong tab Học nếu không muốn).")


def lenh_mau_xem(a):
    """`mau --id mau.<id>`: ảnh dải 6 thời điểm của một mẫu + tham số (xem kỹ trước khi dùng)"""
    from dung.mau import bang as _bang, lay as _lay
    mid = (a.id or "").strip()
    if not mid.startswith("mau."):
        mid = "mau." + mid
    r = _lay(mid)
    if not r:
        print(f"Không có mẫu `{mid}` — xem danh mục trong từ điển."); sys.exit(2)
    d = _du_an_hien_tai()                                  # 1.2.23 (H-16): vẽ dải trên khung THẬT của dự án đang mở (không có → khung đã lưu / xám)
    p = _bang.dai(mid, nguon=_nguon_proxy(d) if d else None, log=(lambda s: chung.log(d, s)) if d else print)
    the = r["the"]
    print(f"MẪU {mid} — {the.get('ten')}: {the.get('mo_ta')}")
    print(f"- tham số: {json.dumps(the.get('tham_so') or {}, ensure_ascii=False)[:600]}")
    print(f"- mặc định: {json.dumps(the.get('mac_dinh') or {}, ensure_ascii=False)[:300]} · hộp: {the.get('hop')} · toàn khung: {the.get('toan_khung')} · cần nền: {the.get('lam_nen')}")
    print(f"- MỞ: {p}")


def lenh_mat_na(a):
    """XEM TRƯỚC MẶT NẠ tách người: 6 khung đều thân video (hoặc --luc "3,7.5"), mỗi khung = gốc | người trên nền
    caro hồng | viền mặt nạ đỏ → <dự án>/doc/mat-na.jpg. AI nhìn trước khi dùng nen_moi: mất tay/tóc/áo thì tránh đoạn đó."""
    import cv2, numpy as np
    from doc import alpha as A
    ph = doc_phieu(); d = ph["du_an"]
    px = _nguon_proxy(d)
    if not px or not os.path.isfile(px):
        print("Chưa có proxy — chạy `nhanh doc` trước."); sys.exit(2)
    dur = (chung.ffprobe(px) or {}).get("dur") or 0
    luc = [float(x) for x in (a.luc or "").split(",") if x.strip()] or [round(dur * (i + 0.5) / 6, 2) for i in range(6)]
    st = chung.doc_json(os.path.join(d, ".v3-alpha-som.json")) or {}
    ranh_som = st.get("duong") if st.get("trang_thai") == "xong" and os.path.isfile(st.get("duong") or "") else None

    def khung(video, t, xam=False):
        r = subprocess.run([chung.duong("ffmpeg"), "-v", "error", "-ss", f"{t:.3f}", "-i", video, "-frames:v", "1",
                            "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True, creationflags=(0x08000000 if os.name == "nt" else 0))
        im = cv2.imdecode(np.frombuffer(r.stdout, np.uint8), cv2.IMREAD_GRAYSCALE if xam else cv2.IMREAD_COLOR)
        return im

    o = []
    for t in luc:
        g = khung(px, t)
        if g is None:
            continue
        if ranh_som:
            m = khung(ranh_som, t, True)
        else:                                              # chưa có rãnh: tách ngay ảnh này trong tiến trình (cùng mạng 512 như video)
            m = (A.tach_anh(cv2.cvtColor(g, cv2.COLOR_BGR2RGB), muc="thuong") * 255).clip(0, 255).astype(np.uint8)
        if m is None:
            continue
        h = 480; w = int(g.shape[1] * h / g.shape[0])
        g = cv2.resize(g, (w, h)); m = cv2.resize(m, (w, h)).astype(np.float32) / 255.0
        yy, xx = np.mgrid[0:h, 0:w]
        caro = np.where(((yy // 16 + xx // 16) % 2)[..., None] == 0, (180, 105, 255), (120, 40, 200)).astype(np.float32)
        nguoi = (g.astype(np.float32) * m[..., None] + caro * (1 - m[..., None])).astype(np.uint8)
        vien = g.copy()
        cnt, _ = cv2.findContours((m > 0.5).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        cv2.drawContours(vien, cnt, -1, (0, 0, 255), 2)
        o_ = np.hstack([vien, nguoi])
        cv2.putText(o_, f"{t:.1f}s", (8, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
        o.append(o_)
    if not o:
        print("Không lấy được khung nào để xem mặt nạ."); sys.exit(1)
    rong = max(x.shape[1] for x in o)
    o = [cv2.copyMakeBorder(x, 0, 0, 0, rong - x.shape[1], cv2.BORDER_CONSTANT) for x in o]
    hang = [np.hstack(o[i:i + 2]) if i + 1 < len(o) else np.hstack([o[i], np.zeros_like(o[i])]) for i in range(0, len(o), 2)]
    ra = os.path.join(d, "doc", "mat-na.jpg"); os.makedirs(os.path.dirname(ra), exist_ok=True)
    cv2.imencode(".jpg", np.vstack(hang), [cv2.IMWRITE_JPEG_QUALITY, 85])[1].tofile(ra)
    print(f"MẶT NẠ: {ra}  (mỗi ô: viền mặt nạ đỏ trên gốc | người trên caro hồng; hồng lọt vào người = mất người)")


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "_lam":
        return lam(sys.argv[2], sys.argv[3:])
    if len(sys.argv) > 1 and sys.argv[1] == "_alpha_som":
        return lam("_alpha_som", sys.argv[2:])
    ap = argparse.ArgumentParser()
    ap.add_argument("lenh", choices=["doc", "tron", "giao", "ho-so", "hoc-chuan-bi", "hoc-luu", "mat-na", "mau", "khung", "broll", "huy-buoc"])
    ap.add_argument("duong", nargs="*", help="broll: tệp video / thư mục")
    ap.add_argument("--nguon", help="khung: chỉ số hoặc đường dẫn B-roll")
    ap.add_argument("--bia", default="1")
    ap.add_argument("--ho-so")
    ap.add_argument("--thu")
    ap.add_argument("--luc", help="mat-na: các giây cần xem, cách nhau dấu phẩy")
    ap.add_argument("--id", help="mau: id mẫu cần xem kỹ")
    ap.add_argument("--tu", type=float, help="khung: từ giây gốc")
    ap.add_argument("--den", type=float, help="khung: đến giây gốc")
    ap.add_argument("--fps", type=float, help="khung: số khung mỗi giây (tới 30); bỏ = vừa một bảng")
    ap.add_argument("--o-lon", action="store_true", help="khung: ô lớn hơn")
    a = ap.parse_args()
    if a.lenh == "ho-so":
        print(json.dumps(chuan_bi_ho_so(a.ho_so), ensure_ascii=False, indent=1)); return
    {"doc": lenh_doc, "tron": lenh_tron, "giao": lenh_giao, "hoc-chuan-bi": lenh_hoc_chuan_bi, "hoc-luu": lenh_hoc_luu, "mat-na": lenh_mat_na, "mau": lenh_mau_xem,
     "khung": lenh_khung, "broll": lenh_broll, "huy-buoc": lenh_huy_buoc}[a.lenh](a)


if __name__ == "__main__":
    main()
