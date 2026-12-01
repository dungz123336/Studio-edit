"""Studio 1.4.3 — hai việc cho Bàn dựng / Diễn hoạ 3D. Chỉ ĐỌC dự án; chỉ GHI tệp việc khi sửa đường dẫn video bị đổi chỗ.

1. tim_lai_video(vid, v): thẻ video trong chat trỏ tới tệp KHÔNG còn (người dùng đổi tên / dời thư mục giao, vd «lam-lai-0107» →
   «lam-lai-0107-») → tìm lại trong các thư mục giao (Downloads + ban_giao.thu_muc của từng hồ sơ) theo dấu `.du-an` (mỗi thư mục giao
   ghi đường dẫn dự án đã sinh ra nó) + đúng tên tệp; thấy thì sửa tep / bia / thu_muc (và tep_goc) trong tệp việc. Không thấy → để nguyên.
   Kết quả «không thấy» được nhớ 60 giây để lần hỏi việc tiếp theo (giao diện hỏi mỗi giây) không quét lại ổ đĩa.

2. kich_ban(vid): «kịch bản phát lại» quá trình dựng THẬT của một việc đã xong cho Diễn hoạ 3D — nguồn (tên tệp, độ dài, khổ, fps),
   các bước máy đã chạy kèm số giây thật (nhat-ky-thoi-gian.json), lời thoại thật theo cụm + đoạn đã cắt và lý do (doc/loi.json +
   doc/cat-de-xuat.json), các lần AI tự sửa dòng thời gian (tin «Sửa dòng thời gian: …» trong việc), nghe lại mối cắt, LUFS, số bìa,
   tổng thời gian máy, ảnh bảng khung AI đã xem.
"""
import json, os, threading, time

import du_lieu as D

_KHOA = threading.Lock()
_KHONG_THAY = {}            # đường dẫn → lúc quét không thấy
_BAN_DO = {"luc": 0.0, "ds": {}}    # đường dẫn dự án (chuẩn) → [thư mục giao]


def _chuan(p):
    return os.path.normcase(os.path.normpath(os.path.abspath(str(p or ""))))


def _doc(p):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _du_an_cua(vid):
    try:
        import dong_co
        return dong_co._du_an_cua(vid)
    except Exception:
        return []


SAU_TOI_DA = 3


def _ban_do_giao():
    """dự án → các thư mục giao có `.du-an` trỏ về nó (quét một tầng con của mỗi thư mục giao; nhớ 30 giây)"""
    if time.time() - _BAN_DO["luc"] < 30:
        return _BAN_DO["ds"]
    ds = {}
    try:
        import don_rac
        goc = don_rac.thu_muc_giao()
    except Exception:
        goc = [os.path.expanduser("~/Downloads")]
    # 1.4.2 (L09-3 — anh dời 19 video lô 25/11 vào F:\EditVideo\KQ\<mã>): quét tới SAU_TOI_DA tầng (trước 1 tầng), trần số thư mục
    dem = [0]

    def quet(g, sau):
        try:
            con = list(os.scandir(g))
        except OSError:
            return
        for e in con:
            if dem[0] > 20000:
                return
            try:
                if not e.is_dir() or e.name.startswith("."):
                    continue
            except OSError:
                continue
            dem[0] += 1
            try:
                with open(os.path.join(e.path, ".du-an"), encoding="utf-8") as f:
                    da = f.read().strip()
            except OSError:
                da = ""
            if da:
                ds.setdefault(_chuan(da), []).append(e.path)
            elif sau > 1 and e.name != "cac-ban":
                quet(e.path, sau - 1)
    for g in goc:
        quet(g, SAU_TOI_DA)
    _BAN_DO.update(luc=time.time(), ds=ds)
    return ds


def _giao_cua(p):
    """(thư mục giao, phần con) của một tệp video: tệp chính → (thư mục chứa, ""); bản đã giữ → (thư mục giao, "cac-ban")"""
    d = os.path.dirname(os.path.abspath(p))
    try:
        import cac_ban
        con = cac_ban.THU_MUC
    except Exception:
        con = "cac-ban"
    return (os.path.dirname(d), con) if os.path.basename(d) == con else (d, "")


def _tim(p, du_an):
    """thư mục giao MỚI cho tệp `p` đã mất (cùng tên tệp — kể cả bản giữ trong cac-ban/ — trong thư mục giao có dấu .du-an của
    một dự án của việc). Không thấy → None. Ổ / thư mục gốc chứa thư mục giao cũ không còn (rút ổ ngoài, ổ mạng tạm mất) → KHÔNG
    tìm: thư mục chỉ đang vắng, không phải bị đổi tên — tránh trỏ nhầm sang bản cũ ở thư mục giao khác."""
    giao, con = _giao_cua(p)
    o_ = os.path.splitdrive(os.path.abspath(giao))[0]
    if o_ and not os.path.exists(o_ + os.sep):
        return None                              # 1.4.2: chỉ khi CẢ Ổ vắng (rút ổ ngoài / ổ mạng tạm mất) mới không tìm — thư mục cha bị
                                                 # dời/đổi tên (F:\EditVideo\0106 → F:\EditVideo\KQ\0106) vẫn tìm theo dấu .du-an
    ten = os.path.basename(p)
    bd = _ban_do_giao()
    ung = []
    for d in du_an:
        ung += bd.get(_chuan(d), [])
    cu = os.path.basename(giao)
    ung.sort(key=lambda x: (not os.path.basename(x).startswith(cu), x))      # ưu tiên thư mục tên gần tên cũ («lam-lai-0107-»)
    for t in ung:
        if _chuan(t) == _chuan(giao):
            continue
        if os.path.isfile(os.path.join(t, con, ten) if con else os.path.join(t, ten)):
            return t
    return None


def chi_cho_moi(vid, thu_muc):
    """1.4.2 (5.3 / L09-4): khách bấm «Chỉ chỗ mới» và chọn thư mục → tìm trong đó (≤ 3 tầng) các tệp CÙNG TÊN với thẻ video / bìa đang
    mất của việc, sửa đường dẫn thẻ. → số thẻ đã nối lại"""
    if not thu_muc or not os.path.isdir(thu_muc):
        raise ValueError("thư mục không có")
    v = D.doc_viec(vid)
    mat = {os.path.basename(t[k]).lower() for t in v.get("tin") or [] if t.get("vai") == "video"
           for k in ("tep", "tep_goc", "bia") if t.get(k) and not os.path.exists(t[k])}
    if not mat:
        return 0
    thay = {}
    for goc, dirs, files in os.walk(thu_muc):
        if goc[len(thu_muc):].count(os.sep) >= 3:
            dirs[:] = []
        dirs[:] = [x for x in dirs if not x.startswith(".")]
        for f in files:
            if f.lower() in mat and f.lower() not in thay:
                thay[f.lower()] = os.path.join(goc, f)
    if not thay:
        return 0
    n = [0]

    def sua(x):
        for t in x.get("tin") or []:
            if t.get("vai") != "video":
                continue
            for k in ("tep", "tep_goc", "bia"):
                if t.get(k) and not os.path.exists(t[k]) and os.path.basename(t[k]).lower() in thay:
                    t[k] = thay[os.path.basename(t[k]).lower()]
                    n[0] += 1
            if t.get("tep") and os.path.exists(t["tep"]):
                t["thu_muc"] = os.path.dirname(t["tep"])
    D.sua_viec(vid, sua)
    return n[0]


def tim_lai_video(vid, v):
    """v = việc vừa đọc (dict). Có thẻ video trỏ tệp mất mà tìm lại được → sửa tệp việc, trả việc mới; còn lại trả nguyên v."""
    if not isinstance(v, dict):
        return v
    mat = [t for t in (v.get("tin") or []) if t.get("vai") == "video" and t.get("tep") and not os.path.exists(t["tep"])]
    if not mat:
        return v
    now = time.time()
    with _KHOA:
        can = [t for t in mat if now - _KHONG_THAY.get(t["tep"], 0) > 60]
        if not can:
            return v
        du_an = _du_an_cua(vid)
        doi = {}                                  # thư mục giao cũ (chuẩn hoá) → thư mục giao mới
        for t in can:
            giao = _chuan(_giao_cua(t["tep"])[0])
            if giao in doi:
                continue
            moi = _tim(t["tep"], du_an) if du_an else None
            if moi:
                doi[giao] = moi
            else:
                _KHONG_THAY[t["tep"]] = now
        if not doi:
            return v

    def doi_duong(p, phai_co=True):
        """đường trong thư mục giao cũ (tệp chính hoặc cac-ban/) → đường tương ứng trong thư mục giao mới; không đổi → None"""
        if not p:
            return None
        giao, con = _giao_cua(p)
        moi = doi.get(_chuan(giao))
        if not moi:
            return None
        q = os.path.join(moi, con, os.path.basename(p)) if con else os.path.join(moi, os.path.basename(p))
        return q if (not phai_co or os.path.exists(q)) else None

    def sua(x):                                   # đổi MỌI thẻ video nằm trong thư mục giao cũ (thẻ chính, bản giữ, tep_goc, bìa)
        for t in x.get("tin") or []:
            if t.get("vai") != "video":
                continue
            for k in ("tep", "tep_goc", "bia"):
                q = doi_duong(t.get(k)) if t.get(k) and not os.path.exists(t[k]) else None
                if q:
                    t[k] = q
            if t.get("thu_muc") and not os.path.isdir(t["thu_muc"]):
                q = doi_duong(os.path.join(t["thu_muc"], "_"), phai_co=False)
                if q:
                    t["thu_muc"] = os.path.dirname(q)
    try:
        D.sua_viec(vid, sua)
        print(f"tìm lại video đã dời chỗ ({vid}): " + "; ".join(f"{a} → {b}" for a, b in doi.items()), flush=True)
        return D.doc_viec(vid)
    except Exception as e:                       # không ghi được (tệp việc bị khoá) → vẫn trả bản đã sửa cho lần xem này
        print(f"tìm lại video: không ghi được việc {vid}: {type(e).__name__}: {e}", flush=True)
        sua(v)
        return v


# ---------------------------------------------------------------- kịch bản phát lại
TEN_BUOC = {"proxy": "Tạo bản xem nhẹ", "mat": "Tìm mặt người", "khung (tầng 1)": "Xem từng cảnh", "khung (tầng 2)": "Xem kỹ cảnh khó",
            "loi": "Nghe chữ (whisper)", "bia-ung-vien": "Chọn khung làm bìa", "cat": "Tìm chỗ thừa", "tom_tat": "Tóm tắt video",
            "chuan_hoa": "Kiểm khuôn công thức", "alpha_mau": "Tách nền / chỉnh màu", "dung": "Dựng bản xem", "xem_lai": "Soi lại khung",
            "bia": "Làm bìa", "nghe": "Nghe lại mối cắt", "kiem_ky_thuat": "Kiểm kỹ thuật",
            # 1.4.2 (L09-12): các bước còn thiếu tên → trước lộ chữ kỹ thuật «alpha ×15», «b-roll»
            "alpha": "Tách người khỏi nền", "alpha (sớm, cả video)": "Tách người khỏi nền (cả video)", "b-roll": "Đọc tư liệu chèn",
            "mau": "Học video mẫu", "mau_tang2": "Học kỹ video mẫu"}
PHA_DOC = {"proxy", "mat", "khung (tầng 1)", "khung (tầng 2)", "loi", "bia-ung-vien", "b-roll", "mau", "mau_tang2"}
PHA_NGHI = {"cat", "tom_tat"}
LY_DO_CAT = ("dem", "lang", "lap", "ngan")       # loại chỗ thừa máy bỏ (v3/doc/cat.py)


def _ten_buoc(k):
    """tên tiếng Việt của bước máy; bước chưa có tên → «Bước máy khác» (không lộ mã kỹ thuật)"""
    return TEN_BUOC.get(k) or "Bước máy khác"


_TP = {}                                         # (đường, cỡ, mtime) → số đo thành phẩm


def _thanh_pham(p):
    """1.4.2 (L01-6b / L09-11): số đo THẬT của video đã giao (ffprobe): khổ, fps, thời lượng, mã hoá, Mb/s trung bình, tổng khung.
    Không đọc được → None (giao diện hiện «—»)."""
    try:
        st = os.stat(p)
    except OSError:
        return None
    khoa = (p, st.st_size, int(st.st_mtime))
    if khoa in _TP:
        return _TP[khoa]
    kq = None
    try:
        import subprocess, sys
        try:
            sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "v3"))
            import chung
            fp = chung.duong("ffprobe")
        except Exception:
            fp = "ffprobe"
        r = subprocess.run([fp, "-v", "error", "-print_format", "json", "-show_streams", "-show_format", p], capture_output=True,
                           text=True, encoding="utf-8", errors="replace", timeout=30, stdin=subprocess.DEVNULL,
                           creationflags=0x08000000 if os.name == "nt" else 0)
        o = json.loads(r.stdout or "{}")
        v = next((s for s in o.get("streams") or [] if s.get("codec_type") == "video"), None)
        dai = float((o.get("format") or {}).get("duration") or 0)
        if v and dai > 0:
            def _fps(x):
                try:
                    a, b = str(x or "0/1").split("/")
                    return float(a) / float(b) if float(b) else 0.0
                except (ValueError, ZeroDivisionError):
                    return 0.0
            fps = _fps(v.get("avg_frame_rate")) or _fps(v.get("r_frame_rate"))
            nb = int(v.get("nb_frames") or 0) or (round(dai * fps) if fps else 0)
            kq = {"w": int(v.get("width") or 0), "h": int(v.get("height") or 0), "fps": round(fps, 3) if fps else None,
                  "dai": round(dai, 2), "codec": str(v.get("codec_name") or ""), "khung": nb or None,
                  "mbps": round(st.st_size * 8 / dai / 1e6, 1)}
    except Exception:
        kq = None
    _TP[khoa] = kq
    return kq


def _may():
    """máy này mã hoá bằng card (nvenc/qsv/amf…) hay CPU — đọc phan-cung.json + cài đặt «tăng tốc» (chỉ đọc)"""
    enc = ""
    try:
        enc = str(((_doc(os.path.join(D.DATA, "phan-cung.json")) or {}).get("ma_hoa") or {}).get("enc") or "")
    except Exception:
        pass
    cpu = False
    try:
        cpu = (_doc(os.path.join(D.DATA, "cai-dat.json")) or {}).get("tang_toc") == "cpu"
    except Exception:
        pass
    gpu = bool(enc) and not cpu and any(k in enc for k in ("nvenc", "qsv", "amf", "vaapi", "videotoolbox"))
    return {"ma_hoa": enc or None, "gpu": gpu}


def _du_an_the(the, ds):
    """dự án đã sinh ra MỘT thẻ video: dấu `.du-an` trong thư mục giao → tên thư mục dự án chứa tên tệp → việc chỉ có 1 dự án.
    Không xác định được → "" (không đoán bừa sang dự án khác của lô)."""
    for g in (the.get("thu_muc"), os.path.dirname(str(the.get("tep") or ""))):
        if not g:
            continue
        for q in (g, os.path.dirname(g)):                     # bản giữ nằm trong cac-ban/ → dấu ở thư mục cha
            try:
                with open(os.path.join(q, ".du-an"), encoding="utf-8") as f:
                    da = f.read().strip()
            except OSError:
                continue
            if da:
                return da
    ten = os.path.splitext(os.path.basename(str(the.get("tep") or "")))[0].lower()
    if ten:
        hop = [d for d in ds if os.path.basename(d.rstrip("\\/")).lower().endswith(ten)]
        if hop:
            return hop[-1]
    return ds[0] if len(ds) == 1 else ""


def _cum_loi(loi, bo, toi_da=36):
    """chữ (w,a,b) → cụm câu theo khoảng nghỉ ≥ 0,45 s hoặc 9 chữ; cụm nằm trong đoạn bị cắt → gắn lý do"""
    tu = [x for x in (loi or {}).get("tu") or [] if isinstance(x, dict) and x.get("w")]
    cum, cur = [], []
    for i, x in enumerate(tu):
        if cur and (float(x.get("a", 0)) - float(cur[-1].get("b", 0)) >= .45 or len(cur) >= 9):
            cum.append(cur)
            cur = []
        cur.append(x)
    if cur:
        cum.append(cur)
    ra = []
    for c in cum[:toi_da]:
        a, b = float(c[0].get("a", 0)), float(c[-1].get("b", 0))
        ly = None
        for d in bo or []:
            da, db = float(d.get("a", 0)), float(d.get("b", 0))
            if min(b, db) - max(a, da) >= .6 * max(.05, b - a):
                ly = d.get("ly_do") or "bo"
                break
        ra.append({"t": " ".join(str(x["w"]) for x in c), "a": round(a, 2), "b": round(b, 2), "bo": ly})
    for d in bo or []:                          # khoảng lặng / tiếng đệm không có chữ → vẫn hiện thành một dòng bị cắt
        if d.get("ly_do") in ("lang", "dem") and not any(r["bo"] and r["a"] <= float(d.get("b", 0)) and r["b"] >= float(d.get("a", 0)) for r in ra):
            ra.append({"t": "(khoảng lặng)" if d.get("ly_do") == "lang" else "(ừm… à…)", "a": round(float(d.get("a", 0)), 2),
                       "b": round(float(d.get("b", 0)), 2), "bo": d.get("ly_do")})
    ra.sort(key=lambda r: r["a"])
    return ra[:toi_da]


def kich_ban(vid):
    """1.4.2: kịch bản phát lại của video GIAO SAU CÙNG trong việc. trang_thai:
    da_giao (có video + dự án) · du_an_da_don (có video, dự án đã dọn) · chua_giao (chưa giao video nào) · loi (việc báo lỗi, chưa giao).
    Mọi con số tính theo ĐÚNG dự án của video đó (L09-5); số đếm là tổng thật, danh sách hiển thị mới rút gọn (L09-6)."""
    v = D.doc_viec(vid)
    if not isinstance(v, dict):
        return {"co": False, "trang_thai": "khong_co_viec"}
    ds = _du_an_cua(vid)
    tin = v.get("tin") or []
    i_vid = [i for i, t in enumerate(tin) if t.get("vai") == "video" and t.get("tep")]
    the = tin[i_vid[-1]] if i_vid else {}
    du_an_cua = {i: _du_an_the(tin[i], ds) for i in i_vid}
    d = du_an_cua[i_vid[-1]] if i_vid else ""
    co_du_an = bool(d) and os.path.isdir(d)
    if not i_vid:
        loi = [t for t in tin if t.get("vai") == "loi"]
        tt = "loi" if loi else "chua_giao"
    else:
        tt = "da_giao" if co_du_an else "du_an_da_don"
    kb = {"co": tt == "da_giao", "trang_thai": tt, "ten": v.get("ten") or "", "video": the.get("tep") or "", "bia": the.get("bia") or "",
          "video_con": bool(the.get("tep")) and os.path.isfile(the["tep"]), "du_an": d if co_du_an else "",
          "so_video_giao": len(i_vid), "may": _may(),
          # tổng lượt AI của CẢ việc (lô = nhiều video) — chỉ để tham khảo, KHÔNG phải thời gian máy của video này (L09-8)
          "tong_viec": {k: (v.get("tong") or {}).get(k) for k in ("so_luot", "giay", "so_goi")}}
    if tt == "loi":
        kb["loi_viec"] = str(loi[-1].get("noi_dung") or "").split("\n")[0].strip()[:200]
    if kb["video_con"]:
        kb["thanh_pham"] = _thanh_pham(the["tep"])
    # các lần AI tự sửa / máy dựng — CHỈ các tin thuộc video này: đoạn tin từ sau thẻ video trước tới thẻ video của dự án này
    # (việc lô: mỗi video một đoạn; làm lại cùng dự án: cộng mọi đoạn cùng dự án)
    pham_vi, dau = [], 0
    for i in i_vid:
        if (d and _chuan(du_an_cua[i]) == _chuan(d)) or (not d and i == i_vid[-1]):
            pham_vi.append((dau, i))
        dau = i + 1
    sua, so_dung, so_soi = [], 0, 0
    for a, b in pham_vi:
        for t in tin[a:b]:
            if t.get("vai") != "cong_cu":
                continue
            dong = str(t.get("noi_dung") or "").split("\n")[0].strip()
            if dong.startswith("Sửa dòng thời gian"):
                sua.append(dong.split(":", 1)[1].strip()[:140] if ":" in dong else "")
            elif dong.startswith("Máy dựng"):
                so_dung += 1
            elif dong.startswith("Soi"):
                so_soi += 1
    # số lần là TỔNG thật; danh sách gửi giao diện chỉ các lần có mô tả, tối đa 14 lần gần nhất
    kb["so_sua"] = len(sua)
    kb["sua"], kb["so_dung_xem"], kb["so_soi"] = [s for s in sua if s][-14:], so_dung, so_soi
    if not co_du_an:
        return kb
    nguon = (_doc(os.path.join(d, "doc", "nguon.json")) or {}).get("nguon") or []
    kb["nguon"] = [{"ten": os.path.basename(str(n.get("duong", ""))), "vai": n.get("vai"), "dai": round(float((n.get("ffprobe") or {}).get("dur") or 0), 1),
                    "w": (n.get("ffprobe") or {}).get("w"), "h": (n.get("ffprobe") or {}).get("h"),
                    "fps": round(float((n.get("ffprobe") or {}).get("fps") or 0), 2), "codec": (n.get("ffprobe") or {}).get("codec"),
                    "hdr": bool((n.get("ffprobe") or {}).get("hdr"))} for n in nguon[:6]]
    kb["so_nguon"] = len(nguon)
    nk = _doc(os.path.join(d, "nhat-ky-thoi-gian.json")) or []
    buoc, gop = [], {}
    for b in nk if isinstance(nk, list) else []:
        k, g = str(b.get("buoc") or ""), float(b.get("giay") or 0)
        pha = 1 if k in PHA_DOC else 2 if k in PHA_NGHI else 3
        if pha < 3:
            buoc.append({"ten": _ten_buoc(k), "giay": round(g, 1), "pha": pha})
        else:
            x = gop.setdefault(_ten_buoc(k), {"ten": _ten_buoc(k), "giay": 0.0, "lan": 0, "pha": 3})
            x["giay"] += g
            x["lan"] += 1
    for x in gop.values():
        x["giay"] = round(x["giay"], 1)
    kb["buoc"] = buoc + sorted(gop.values(), key=lambda x: -x["giay"])
    cat = _doc(os.path.join(d, "doc", "cat-de-xuat.json")) or {}
    bo = cat.get("bo") or []
    kb["cat"] = {k: sum(1 for x in bo if x.get("ly_do") == k) for k in LY_DO_CAT}
    kb["cat"]["khac"] = sum(1 for x in bo if x.get("ly_do") not in LY_DO_CAT)
    kb["cat"]["tong"] = len(bo)
    kb["cat"]["giay"] = round(sum(max(0.0, float(x.get("b", 0)) - float(x.get("a", 0))) for x in bo), 1)
    kb["loi"] = _cum_loi(_doc(os.path.join(d, "doc", "loi.json")), bo)
    nl = _doc(os.path.join(d, "dung", "nghe-lai.json")) or {}
    kb["nghe"] = {"moi_cat": len(nl.get("moi_cat") or []), "loi": len(nl.get("loi_vat_ly") or [])}
    gk = _doc(os.path.join(d, "giao", "ket-qua.json")) or {}
    kb["giao"] = {"lufs": gk.get("lufs"), "so_bia": gk.get("so_bia"), "may_giay": gk.get("may_giay")}
    for k, f in (("bang_khung", os.path.join(d, "doc", "bang-khung.jpg")), ("kho_video", os.path.join(d, "doc", "kho-video.jpg"))):
        if os.path.isfile(f):
            kb[k] = f
    return kb
