# -*- coding: utf-8 -*-
"""Âm: giọng = concat các đoạn cat (atrim/asetpts/concat) đưa về ĐÚNG mức giong_lufs (đo ebur128, cache) · nhạc: aloop, afade,
đặt THẤP HƠN GIỌNG `db` LU (đo LUFS tệp nhạc, cache theo tệp) rồi né giọng (sidechaincompress) · sfx: đo LUFS/đỉnh từng tệp,
đặt tương đối so với giọng · amix normalize=0 · alimiter TP −1.5 dB (KHÔNG loudnorm một lượt — loudnorm 1 lượt chạy kiểu
động, đẩy nhạc trồi lên trong khoảng nghỉ của lời).
bo_loc_am(ke_hoach, cat, nguon, kho, bat_dau_input=0, du_an=None, tong_dai=None) → (inputs, filter, map)
Mức nhạc theo nghĩa: `am.nhac.muc` nhe|vua|noi = tên mức, số LU của từng tên do KÊNH đặt; `db` (âm) = LU dưới giọng (ghi đè muc).
1.2.23 X-LOIDOC: `am.loi_doc` [{duong, tu, den, bat_dau, db, thay_giong_goc}] (cong_thuc._loi_doc_chuan đã giải) — mỗi đoạn đo LUFS phần dùng
rồi đặt về ĐÚNG mức giọng đích (giong_lufs + db), đặt ở [tu, den] thành phẩm; thay_giong_goc → tắt tiếng gốc trong khoảng đó (dốc MO_NOI như
mối cắt); nhạc né theo cả giọng gốc lẫn lời đọc; alimiter dinh_dbtp chặn đỉnh cả lời đọc (đỉnh vượt ghi _do + cảnh báo)."""
import os, re, json, subprocess, hashlib

try:
    import chung
except ImportError:
    import sys
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    import chung

PHIEN = 10                      # 1.2.23: làn lời đọc am.loi_doc (X-LOIDOC) · trộn duration=longest + apad (G-13), đo không cache lỗi (T3-11) · 1.2.23 (cũ, 9): trộn duration=longest + apad (G-13), đo không cache lỗi (T3-11) · 1.2.22: mờ 8 ms ở mối cắt giọng, nhạc nhiều đoạn, sfx cắt/mờ cuối/lọc · 1.2.21: mọi mặc định thẩm mỹ đọc từ quyet-dinh.json của kênh — đổi số này khi đổi cách trộn (cache am-tp theo đó)
# 1.2.21 (1c): KHÔNG còn số thẩm mỹ của máy. Mọi mức (nhạc dưới giọng, sfx, fade, LUFS, TP, sidechain) đọc từ
# ke_hoach["quyet_dinh"]["am"] (AI viết cho kênh); công thức (ke_hoach["am"]) ghi đè từng trường; thiếu cả hai → ThieuTruong trả AI.
# Giữ: phần ĐO (ebur128/astats) và CHẶN VẬT LÝ (tiếng không vượt giọng, kẹp biên số).
MUC_NHAC = ("nhe", "vua", "noi")   # 1.2.22: chỉ là TÊN mức — số LU của từng mức do kênh đặt (quyet_dinh.am.nhac.muc.<tên>), máy không có bảng số
_DO_CACHE = {}
TRUONG_AM = {   # đường trong quyet_dinh.am → gợi ý cho AI (hợp đồng hop_dong.py: {"duong","ma":"thieu_truong","goi_y"})
    "giong_lufs": "mức giọng đích LUFS tích phân (−30…−8)",
    "dinh_dbtp": "đỉnh thật tối đa dBTP (−6…−0.5)",
    "nhac.db": "nhạc thấp hơn giọng bao nhiêu LU (−40…−4)",
    "nhac.vao": "giây nhạc mờ vào (0 = không)",
    "nhac.ra": "giây nhạc mờ ra ở cuối (0 = không)",
    "nhac.ne_giong": "true/false — nhạc tự lùi khi có giọng (sidechain)",
    "sidechain": "{threshold 0..1, ratio 1..20, attack ms, release ms} của sidechaincompress — bắt buộc khi nhac.ne_giong = true",
    # 1.2.25: thêm CHỖ GHI — trong cong-thuc.json `am.nhac.muc` là TÊN mức ("nhe"), không chứa được bảng số → đường đúng là ghi thẳng
    # `am.nhac.db`. Lời báo cũ chỉ in đường quyet_dinh.* → lượt sửa (Sonnet) ghi "quyet_dinh" vào công thức / đổi muc qua lại 4 lần
    # không thoát (thử chat cũ 21/11), rơi về đường nhiều lượt 3,4 triệu token.
    "nhac.muc.nhe": "số LU dưới giọng kênh gọi là mức 'nhe' (−40…−4) — cách sửa: trong cong-thuc.json ghi số vào `am.nhac.db` "
                    "(có db thì máy bỏ qua `muc`), HOẶC thêm bảng `am.nhac.muc` {\"nhe\": số} vào quyet-dinh-kenh.json của kênh",
    "nhac.muc.vua": "số LU dưới giọng kênh gọi là mức 'vua' (−40…−4) — cách sửa: trong cong-thuc.json ghi số vào `am.nhac.db` "
                    "(có db thì máy bỏ qua `muc`), HOẶC thêm bảng `am.nhac.muc` {\"vua\": số} vào quyet-dinh-kenh.json của kênh",
    "nhac.muc.noi": "số LU dưới giọng kênh gọi là mức 'noi' (−40…−4) — cách sửa: trong cong-thuc.json ghi số vào `am.nhac.db` "
                    "(có db thì máy bỏ qua `muc`), HOẶC thêm bảng `am.nhac.muc` {\"noi\": số} vào quyet-dinh-kenh.json của kênh",
    "sfx.db": "tiếng động so với giọng (LU, −40…0)",
}


def loc_xu_ly_giong(xl):
    """1.3.0: am.giong_xu_ly {loc_on 0..1, cat_thap_hz, tram_db, cao_db, nen 0..1} → chuỗi filter ffmpeg (mỗi bộ lọc kết thúc bằng «,») | ""
    — dùng chung cho bản xuất và bản xem trước của trình chỉnh sửa (nghe được ngay khi chỉnh)."""
    xl = xl if isinstance(xl, dict) else {}
    ra = ""
    try:
        if float(xl.get("cat_thap_hz") or 0) > 0:
            ra += f"highpass=f={max(20.0, min(400.0, float(xl['cat_thap_hz']))):.0f},"
        if float(xl.get("loc_on") or 0) > 0:                       # 0..1 → giảm ồn nền 6..30 dB (FFT, không cắt giọng)
            ra += f"afftdn=nr={6 + 24 * max(0.0, min(1.0, float(xl['loc_on']))):.1f}:nf=-40:tn=1,"
        if float(xl.get("tram_db") or 0) != 0:
            ra += f"bass=g={max(-12.0, min(12.0, float(xl['tram_db']))):.1f}:f=120,"
        if float(xl.get("cao_db") or 0) != 0:
            ra += f"treble=g={max(-12.0, min(12.0, float(xl['cao_db']))):.1f}:f=5000,"
        if float(xl.get("nen") or 0) > 0:                          # 0..1 → nén động (giọng đều hơn)
            ra += f"acompressor=threshold=-22dB:ratio={1 + 5 * max(0.0, min(1.0, float(xl['nen']))):.2f}:attack=8:release=120:makeup=1,"
    except (TypeError, ValueError):
        return ""
    return ra


def _lay(am, qd, duong):
    """giá trị theo thứ tự: công thức (ke_hoach.am) → quyet_dinh.am; không có → None. duong dạng "nhac.db" / "giong_lufs"."""
    for goc in (am, qd):
        d = goc
        for k in duong.split("."):
            d = d.get(k) if isinstance(d, dict) else None
            if d is None:
                break
        if d is not None:
            return d
    return None


def _can(am, qd, duong, thieu, kieu=float):
    v = _lay(am, qd, duong)
    if v is None:
        thieu.append({"duong": "quyet_dinh.am." + duong, "ma": "thieu_truong", "goi_y": TRUONG_AM.get(duong, "")})
        return None
    try:
        return kieu(v) if kieu is not None else v
    except (TypeError, ValueError):
        thieu.append({"duong": "quyet_dinh.am." + duong, "ma": "sai_kieu", "goi_y": TRUONG_AM.get(duong, "")})
        return None


def _chay_do(args_input, filter_, do, dur=None, du_an=None, buoc="đo âm"):
    """G-14 (1.2.23): chạy ffmpeg đo (ebur128/astats) → (stderr, lỗi | None). KHÔNG còn trần 120 s cứng nuốt TimeoutExpired: dùng
    chung.chay_ffmpeg — canh "không tiến" (ffmpeg_im_toi_da_giay, mặc định 300 s không nhích) nên video 60 phút trên máy yếu đo xong
    được, còn ffmpeg treo thật thì bị tắt và trả lỗi rõ (không trả None im lặng)."""
    cmd = [chung.duong("ffmpeg"), "-v", "info", "-nostats", "-nostdin", *args_input,
           "-filter_complex", filter_ + do + "[o]", "-map", "[o]", "-f", "null", os.devnull]   # ra os.devnull (không "-") → có -progress canh treo
    try:
        ma, err = chung.chay_ffmpeg(cmd, du_an, buoc, dur=dur)
    except Exception as ex:                                  # không chạy được ffmpeg (thiếu tệp, hết bộ nhớ…) → lỗi rõ cho người gọi
        return "", f"{buoc}: không chạy được ffmpeg ({type(ex).__name__}: {ex})"
    err = err or ""
    if ma == 124:
        return err, f"{buoc}: ffmpeg không tiến trong ffmpeg_im_toi_da_giay → đã tắt"
    if ma != 0:
        dong = [d for d in err.strip().splitlines() if d.strip() and "Summary" not in d][-1:] or [""]
        return err, f"{buoc}: ffmpeg lỗi (mã {ma}) {dong[0][-200:]}".strip()
    return err, None


def _do_muc(args_input, filter_, ngan_han=False, dur=None, du_an=None, buoc="đo âm"):
    """đo một nguồn âm → {"lufs": LUFS tích phân | None, "peak": đỉnh thật dBTP | None, "s_max": RMS đỉnh 50 ms | None (ngan_han),
    "im_lang": True khi đo được mà tiếng câm (-inf), "loi": câu lỗi | None}.
    ngan_han=True đo thêm mức NGẮN HẠN lớn nhất: tiếng động ngắn có đỉnh cao mà LUFS tích phân thấp (đuôi lặng) → đặt theo tích phân
    sẽ to hơn giọng đúng lúc nổ — chính là tiếng "giật mình"."""
    kq = {"lufs": None, "peak": None, "s_max": None, "im_lang": False, "loi": None}
    txt, loi = _chay_do(args_input, filter_, "ebur128=peak=true", dur=dur, du_an=du_an, buoc=buoc)
    if loi:
        kq["loi"] = loi
        return kq
    if "Summary:" not in txt:
        kq["loi"] = f"{buoc}: ffmpeg chạy xong nhưng không có bảng ebur128 (tệp không có rãnh tiếng?)"
        return kq
    tom = txt[txt.rfind("Summary:"):]
    m = re.search(r"I:\s*(-?[\d.]+|-inf)\s*LUFS", tom)
    pk = re.search(r"Peak:\s*(-?[\d.]+|-inf)\s*dBFS", tom)
    if not m:
        kq["loi"] = f"{buoc}: không đọc được LUFS trong bảng ebur128"
        return kq
    kq["lufs"] = float(m.group(1)) if m.group(1) != "-inf" else None
    kq["peak"] = float(pk.group(1)) if pk and pk.group(1) != "-inf" else None
    kq["im_lang"] = kq["lufs"] is None
    if ngan_han and not kq["im_lang"]:
        kq["s_max"], loi2 = _rms_dinh(args_input, filter_, dur=dur, du_an=du_an, buoc=buoc)
        if loi2:
            kq["loi_s_max"] = loi2                           # thiếu mức ngắn hạn: người gọi lùi về LUFS (ghi rõ trong _do)
    return kq


def _rms_dinh(args_input, filter_, dur=None, du_an=None, buoc="đo âm"):
    """RMS ĐỈNH cửa sổ 50 ms (dBFS, astats) — mức "nổ" thật của tiếng ngắn (ebur128 M/S cần ≥ 0,4–3 s nên không đo được tiếng < 0,4 s)
    → (giá trị | None, lỗi | None)"""
    txt, loi = _chay_do(args_input, filter_, "astats=metadata=0:measure_perchannel=none:measure_overall=RMS_peak", dur=dur, du_an=du_an,
                        buoc=buoc + " (RMS đỉnh)")
    if loi:
        return None, loi
    m = re.findall(r"RMS peak dB:\s*(-?[\d.]+|-inf)", txt)
    vals = [float(x) for x in m if x != "-inf"]
    return (max(vals) if vals else None), None


def _ghi_do_cache(pc, khoa, v):
    """T3-11 (1.2.23): ghi MỘT khoá vào kho_chi_muc/do-am.json theo kiểu đọc-gộp-ghi dưới khoá tệp (do-am.json.lock) — hai tiến trình
    dựng cùng lúc không còn ghi đè cả dict của nhau (trước: mỗi bên ghi _DO_CACHE của mình → mất số đo của bên kia)."""
    _DO_CACHE[khoa] = v
    try:
        os.makedirs(os.path.dirname(pc), exist_ok=True)
        with open(pc + ".lock", "a+") as lk:
            co_khoa = chung._khoa_tep(lk, True, cho_toi_da=15.0)
            if not co_khoa:
                chung.log(None, "âm: không khoá được do-am.json sau 15 s → vẫn ghi (có thể mất một số đo của tiến trình khác, lần sau đo lại)")
            try:
                d = chung.doc_json(pc, {})
                d = d if isinstance(d, dict) else {}
                d[khoa] = v
                chung.ghi_json(pc, d)
                _DO_CACHE.update(d)
            finally:
                if co_khoa:
                    chung._khoa_tep(lk, False)
    except Exception as ex:                                  # ổ đầy / không quyền ghi: số đo vẫn dùng trong lần này, lần sau đo lại
        chung.log(None, f"âm: không ghi được bộ nhớ đệm đo mức {pc} ({type(ex).__name__}: {ex}) — lần sau đo lại")


def _do_tep(p, giay=40.0, loi_ra=None, tu=0.0, rieng=False):
    """LUFS + đỉnh của một tệp âm (nhạc: 40 s đầu; sfx: cả tệp) → (lufs, peak, s_max) — cache kho_chi_muc/do-am.json theo đường dẫn + cỡ
    + mtime. T3-11 (1.2.23): đo HỎNG (ffmpeg lỗi / treo / không đọc được tệp) thì KHÔNG ghi cache (trước ghi {lufs: None} vĩnh viễn →
    mọi video sau dùng mức ước, không đo lại) và đưa câu lỗi vào loi_ra (list) để người gọi báo AI. Tệp câm thật (-inf) cache kèm im_lang."""
    ten = os.path.basename(p or "")
    try:
        st = os.stat(p); khoa = f"{os.path.abspath(p)}|{st.st_size}|{int(st.st_mtime)}"
    except OSError as ex:
        if loi_ra is not None:
            loi_ra.append(f"không đọc được tệp âm {ten} ({type(ex).__name__})")
        return None, None, None
    pc = os.path.join(chung.duong("kho_chi_muc"), "do-am.json")
    khoa += "|v4"                                          # 1.2.20: thêm mức ngắn hạn → đo lại
    tu = max(0.0, float(tu or 0.0))
    if rieng:                                              # X-LOIDOC: đo ĐÚNG phần dùng của tệp lời đọc [tu, tu+giay] → khoá riêng
        khoa += f"|ld|{tu:.3f}|{giay:.3f}"
    if khoa not in _DO_CACHE:                              # tiến trình khác có thể vừa đo → đọc lại tệp (rẻ) trước khi đo
        d = chung.doc_json(pc, {})
        if isinstance(d, dict):
            _DO_CACHE.update(d)
    v = _DO_CACHE.get(khoa)
    if isinstance(v, dict) and (v.get("lufs") is not None or v.get("im_lang")):   # mục {lufs: None} của 1.2.22 (đo hỏng) → đo lại
        return v.get("lufs"), v.get("peak"), v.get("s_max")
    kq = _do_muc(([ "-ss", f"{tu:.3f}"] if tu > 0 else []) + ["-t", f"{giay:.3f}", "-i", p], "[0:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,",
                 ngan_han=True, dur=giay, buoc=f"đo mức {ten}")
    if kq["loi"]:
        chung.log(None, f"âm: {kq['loi']}")
        if loi_ra is not None:
            loi_ra.append(kq["loi"])
        return None, None, None
    if kq.get("loi_s_max"):                                  # LUFS có, mức ngắn hạn hỏng → dùng lần này, không cache (lần sau đo đủ)
        if loi_ra is not None:
            loi_ra.append(kq["loi_s_max"] + " → đặt theo LUFS tích phân")
    else:
        _ghi_do_cache(pc, khoa, {"lufs": kq["lufs"], "peak": kq["peak"], "s_max": kq["s_max"], "im_lang": bool(kq["im_lang"])})
    return kq["lufs"], kq["peak"], kq["s_max"]


def _do_giong(du_an, inputs, fl_giong):
    """LUFS giọng sau cat (đo một lần, cache du_an/cache/am-do.json theo băm cat+nguồn)"""
    return _do_giong_du(du_an, inputs, fl_giong)[0]


def _do_giong_du(du_an, inputs, fl_giong, dur=None):
    """→ (LUFS tích phân, đỉnh thật dBTP, S_max, lỗi | None) của giọng sau cat — cache theo băm cat+nguồn (chỉ khi đo được).
    G-14 (1.2.23): không còn trần 120 s (video 60 phút trên máy yếu trước bị TimeoutExpired nuốt → gain giọng 0 dB im lặng); lỗi đo trả
    câu lỗi để bo_loc_am ghi _do.giong_do_loi + cảnh báo cho AI."""
    pc = os.path.join(du_an, "cache", "am-do.json") if du_an else None
    d = (chung.doc_json(pc, {}) or {}) if pc else {}
    d = d if isinstance(d, dict) else {}
    khoa = hashlib.md5(("|".join(inputs) + "||" + fl_giong + "|v4").encode("utf-8")).hexdigest()
    if d.get("khoa") == khoa and d.get("lufs") is not None:
        return d["lufs"], d.get("peak"), d.get("s_max"), None
    kq = _do_muc(inputs, fl_giong, ngan_han=True, dur=dur, du_an=du_an, buoc="đo mức giọng")
    if pc and kq["lufs"] is not None and not kq.get("loi_s_max"):
        try:
            os.makedirs(os.path.dirname(pc), exist_ok=True)
            chung.ghi_json(pc, {"khoa": khoa, "lufs": kq["lufs"], "peak": kq["peak"], "s_max": kq["s_max"]})
        except OSError as ex:
            chung.log(du_an, f"âm: không ghi được cache/am-do.json ({ex}) — lần sau đo lại")
    loi = kq["loi"] or (("giọng câm (không có tiếng trong các đoạn cắt)") if kq["im_lang"] else None)
    return kq["lufs"], kq["peak"], kq["s_max"], loi


MO_NOI = 0.008                  # 1.2.22: mờ mỗi mép tại MỐI CẮT giọng (vật lý: sóng nhảy bậc ở mép cắt = tiếng "bụp"; 8 ms tai không nghe ra là mờ)


def _mo_noi(cat, k):
    """(mờ đầu, mờ cuối) giây của đoạn cat[k]: chỉ ở mép là MỐI CẮT thật (đoạn kề không liền nguồn/giờ); mép đầu tệp/cuối bài = 0"""
    s = cat[k]; a, b = float(s["a"]), float(s["b"])
    lien = lambda x, y: int(x.get("src", 0)) == int(y.get("src", 0)) and abs(float(x["b"]) - float(y["a"])) < 1e-3
    d = min(MO_NOI, (b - a) / 4)
    dau = d if (k > 0 and not lien(cat[k - 1], s)) or (k == 0 and a > 1e-3) else 0.0
    cuoi = d if k < len(cat) - 1 and not lien(s, cat[k + 1]) else 0.0
    return dau, cuoi


def _duong(kho, id_or_path, du_an=None):
    if not id_or_path:
        return None
    if isinstance(id_or_path, str) and os.path.isfile(id_or_path):
        return id_or_path
    if du_an and isinstance(id_or_path, str) and os.path.isfile(os.path.join(du_an, id_or_path)):
        return os.path.join(du_an, id_or_path)
    if kho is not None:
        try:
            m = kho.lay(id_or_path) if hasattr(kho, "lay") else kho(id_or_path)
            if m and m.get("duong") and os.path.isfile(m["duong"]):
                return m["duong"]
        except Exception:
            pass
    return None


def bo_loc_am(ke_hoach, cat, nguon, kho=None, bat_dau_input=0, du_an=None, tong_dai=None):
    """nguon: [đường dẫn âm (am48 wav) theo src]. bat_dau_input: chỉ số input ffmpeg đầu tiên dành cho âm.
    Trả (inputs, filter_complex, map) — inputs là danh sách tham số như ["-i", a, "-i", b, ...]; map = "[aout]".
    Không có giọng lẫn nhạc → ("", "", None)."""
    am = (ke_hoach or {}).get("am") or {}
    qd = ((ke_hoach or {}).get("quyet_dinh") or {}).get("am") or {}
    thieu = []
    nguon = [n for n in (nguon or []) if n]
    cat = cat or ([{"src": 0, "a": 0, "b": tong_dai}] if nguon and tong_dai else [])
    nh = am.get("nhac") or {}
    p_nhac = (_duong(kho, nh.get("duong"), du_an) or _duong(kho, nh.get("id"), du_an)) if nh else None
    co_nhac = bool(p_nhac) and str(nh.get("muc") or "").lower() != "khong"
    co_sfx = bool(am.get("sfx"))
    ld_ai = am.get("loi_doc") if isinstance(am.get("loi_doc"), list) else []
    co_ld = any(isinstance(x, dict) for x in ld_ai)
    if not (nguon and cat) and not co_nhac and not co_sfx and not co_ld:
        return [], "", None
    # --- mọi mức từ quyết định kênh (công thức đè từng trường); thiếu → trả AI, không tự điền ---
    lufs = _can(am, qd, "giong_lufs", thieu)
    tp = _can(am, qd, "dinh_dbtp", thieu)
    if co_nhac:
        muc0 = str(nh.get("muc") or "").lower()
        if nh.get("db") is not None:
            lu_qd = None
        elif muc0 in MUC_NHAC:                      # 1.2.22: tên mức → số của KÊNH (quyet_dinh.am.nhac.muc.<tên>); thiếu → AI ghi db hoặc đặt bảng
            # 1.3.0 (N3): kênh chưa có bảng mức theo tên nhưng ĐÃ có mức nhạc chung (nhac.db) → dùng số của kênh, không dừng dựng
            # (trước: dừng 3 lần, AI phải tự ghi số vào hồ sơ kênh — trái nguyên tắc «số do kênh/người quyết»)
            lu_qd = _lay(am, qd, f"nhac.muc.{muc0}")
            if lu_qd is None:
                lu_qd = _lay(am, qd, "nhac.db")
            if lu_qd is None:
                lu_qd = _can(am, qd, f"nhac.muc.{muc0}", thieu)
        else:
            lu_qd = _can(am, qd, "nhac.db", thieu)
        vao = _can(am, qd, "nhac.vao", thieu); ra = _can(am, qd, "nhac.ra", thieu)
        ne = _can(am, qd, "nhac.ne_giong", thieu, kieu=bool)
        # sidechain (threshold/ratio/attack/release): TUỲ CHỌN trong hợp đồng 1c/hop_dong.py (chưa có trường) → thiếu thì dùng bộ số
        # kỹ thuật của bộ nén và ghi _do.sidechain_nguon="may_mac_dinh" để AI thấy; AI/kênh ghi am.sidechain thì dùng của AI
        sc = _lay(am, qd, "sidechain") if ne else None
        sc_nguon = "ai"
        if ne and not (isinstance(sc, dict) and all(k in sc for k in ("threshold", "ratio", "attack", "release"))):
            thieu.append({"duong": "quyet_dinh.am.sidechain", "ma": "thieu_truong", "goi_y": TRUONG_AM["sidechain"]})   # 1.2.22: không còn bộ số của máy
    if co_sfx and any(s.get("db") is None for s in am.get("sfx") or []):
        sfx_db_qd = _can(am, qd, "sfx.db", thieu)
    else:
        sfx_db_qd = None
    ld_ds = []                                             # X-LOIDOC: đoạn lời đọc (cong_thuc._loi_doc_chuan đã giải) — kiểm lại lúc trộn
    for i_ld, x in enumerate(ld_ai):
        D_ = f"am.loi_doc[{i_ld}]"
        if not isinstance(x, dict):
            thieu.append({"duong": D_, "ma": "sai_kieu", "lop": "am.loi_doc", "goi_y": "mỗi đoạn lời đọc là object {duong, tu, den?, bat_dau?, db?, thay_giong_goc?}"})
            continue
        p_ld = _duong(None, x.get("duong"), du_an)
        if not p_ld:                                        # tệp bị xoá/đổi tên giữa lúc kiểm công thức và lúc trộn → báo rõ, không bỏ im lặng
            thieu.append({"duong": D_ + ".duong", "ma": "tai_nguyen_khong_co", "lop": "am.loi_doc",
                          "goi_y": f"tệp lời đọc `{str(x.get('duong'))[:200]}` không còn trên máy — tạo lại giọng hoặc ghi đường dẫn tuyệt đối đúng"})
            continue
        try:
            tu_l = float(x["tu"])
            den_l = float(x["den"]) if x.get("den") is not None else None
            bd_l = float(x.get("bat_dau") or 0.0)
            db_l = float(x.get("db") or 0.0)
            dt_l = float(x["dur_tep"]) if x.get("dur_tep") else None
        except (KeyError, TypeError, ValueError):
            thieu.append({"duong": D_, "ma": "sai_kieu", "lop": "am.loi_doc", "goi_y": "tu (bắt buộc), den, bat_dau, db phải là số giây / dB"})
            continue
        ld_ds.append({"i": i_ld, "duong": p_ld, "tu": max(0.0, tu_l), "den": den_l, "bat_dau": max(0.0, bd_l),
                      "db": max(-12.0, min(6.0, db_l)), "thay": x.get("thay_giong_goc") is True, "dur_tep": dt_l})
    if thieu:
        raise chung.ThieuTruong(thieu)
    lufs = max(-30.0, min(-8.0, float(lufs)))              # kẹp biên vật lý (ngoài dải này nền tảng tự nén/bóp)
    tp = max(-6.0, min(-0.5, float(tp)))
    inputs = []; fl = []; idx = bat_dau_input
    do_am, canh_bao = {}, []                               # G-14/T3-11: số đo hỏng → _do.canh_bao (dung.py đưa vào kiem.json cho AI)
    tong = tong_dai or sum(float(s["b"]) - float(s["a"]) for s in cat)
    if not tong and ld_ds:                                 # chỉ có lời đọc, không biết độ dài thành phẩm → tới hết đoạn lời đọc dài nhất
        tong = max((d["den"] if d["den"] is not None else d["tu"] + max(0.0, (d["dur_tep"] or float((chung.ffprobe(d["duong"]) or {}).get("dur") or 0))
                                                                         - d["bat_dau"])) for d in ld_ds)
    # --- giọng ---
    giong = None
    if nguon and cat:
        src_idx = {}
        for s in cat:
            si = int(s.get("src", 0))
            if si not in src_idx and si < len(nguon):
                src_idx[si] = idx; inputs += ["-i", nguon[si]]; idx += 1
        doan = []
        for k, s in enumerate(cat):
            si = int(s.get("src", 0))
            if si not in src_idx:
                continue
            a_, b_ = float(s["a"]), float(s["b"])
            mo = _mo_noi(cat, k)
            fade = ""
            if mo[0] > 0:
                fade += f",afade=t=in:st=0:d={mo[0]:.4f}:curve=qsin"
            if mo[1] > 0:
                fade += f",afade=t=out:st={max(0.0, b_ - a_ - mo[1]):.4f}:d={mo[1]:.4f}:curve=qsin"
            fl.append(f"[{src_idx[si]}:a]atrim={a_:.4f}:{b_:.4f},asetpts=PTS-STARTPTS,aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo{fade}[g{k}]")
            doan.append(f"[g{k}]")
        if doan:
            gdb = float(am.get("giong_db") or 0.0)       # độ lệch thêm so với mức đích (AI ghi; 0 = đúng giong_lufs)
            if not (-6 <= gdb <= 6):                      # kế hoạch cũ ghi giong_db = mức LUFS đích → không phải độ lệch
                gdb = 0.0
            if len(doan) == 1:
                chuoi = doan[0] + "anull,"
            else:
                chuoi = "".join(doan) + "concat=n=%d:v=0:a=1," % len(doan)
            # 1.3.0: XỬ LÝ GIỌNG người dùng chọn trong trình chỉnh sửa (am.giong_xu_ly) — đo mức SAU khi xử lý
            chuoi += loc_xu_ly_giong(am.get("giong_xu_ly"))
            # đo LUFS giọng thật → đưa về giong_lufs bằng gain tĩnh (không bơm theo khoảng nghỉ)
            lufs_giong, peak_giong, s_giong, loi_giong = _do_giong_du(du_an, inputs, ";".join(fl + [chuoi]), dur=tong)
            if lufs_giong is None:                       # G-14: không đo được → giữ mức gốc (0 dB) nhưng BÁO, không giả định đúng mức im lặng
                lufs_giong = lufs
                ly_do = loi_giong or "không đo được mức giọng"
                do_am["giong_do_loi"] = ly_do
                canh_bao.append({"id": "am_khong_do_duoc", "lop": "am", "mo_ta": f"mức giọng: {ly_do} → giọng giữ mức gốc (không chuẩn về "
                                 f"giong_lufs {lufs:g}), nhạc/SFX đặt theo mức đích của kênh — kiểm tai trước khi giao, dựng lại khi máy rảnh"})
            g_v = max(-20.0, min(30.0, lufs - lufs_giong)) + gdb
            dinh_giong = (peak_giong + g_v) if peak_giong is not None else None        # đỉnh thật của giọng SAU chuẩn mức
            s_giong_sau = (s_giong + g_v) if s_giong is not None else None
            fl.append(f"{chuoi}volume={g_v:.2f}dB[giong]")
            giong = "[giong]"
    muc_giong = lufs                                   # mức giọng sau chuẩn (video không lời: mức đích)
    if not giong:
        dinh_giong, s_giong_sau = None, None
    # --- lời đọc (X-LOIDOC): đo LUFS phần dùng → về đúng mức giọng đích (giong_lufs + db), đặt ở [tu, den] thành phẩm ---
    ld_nhan, ld_do, tat_goc = [], [], []
    for j_l, d in enumerate(ld_ds):
        p_ld, tu_l, bd_l = d["duong"], d["tu"], d["bat_dau"]
        D_ = f"am.loi_doc[{d['i']}]"
        dt_l = d["dur_tep"] or float((chung.ffprobe(p_ld) or {}).get("dur") or 0) or None
        con = max(0.0, dt_l - bd_l) if dt_l else None
        den_l = d["den"] if d["den"] is not None else (tu_l + con if con is not None else tong)
        den_l = min(den_l, tong)
        L = den_l - tu_l
        if L <= 0.02 or (con is not None and con <= 0.02):
            canh_bao.append({"id": "loi_doc_bo", "lop": "am.loi_doc", "t": round(tu_l, 2), "mo_ta": f"{D_}: đoạn [{tu_l:.2f}–{den_l:.2f}]s "
                             f"(tệp {os.path.basename(p_ld)}) không còn phần nào nằm trong video {tong:.2f}s hoặc sau bat_dau → không chèn"})
            continue
        L_am = min(L, con) if con is not None else L          # phần có tiếng thật; [tu+L_am, den] (thay_giong_goc) là khoảng lặng
        loi_l = []
        l_l, pk_l, s_l = _do_tep(p_ld, giay=L_am, loi_ra=loi_l, tu=bd_l, rieng=True)
        if l_l is not None:
            g_l = (lufs + d["db"]) - l_l
        else:
            g_l = d["db"]
            ly_ = loi_l[0] if loi_l else "tệp lời đọc câm (không có tiếng trong phần dùng)"
            canh_bao.append({"id": "am_khong_do_duoc", "lop": "am.loi_doc", "t": round(tu_l, 2), "mo_ta": f"{D_} ({os.path.basename(p_ld)}): {ly_} → "
                             f"giữ mức gốc của tệp + db {d['db']:g} (không chuẩn về giong_lufs {lufs:g}) — kiểm tai trước khi giao"})
        g_kep = max(-20.0, min(30.0, g_l))                     # kẹp vật lý như giọng gốc (tệp gần câm đẩy +60 dB = khuếch đại tiếng ồn)
        if l_l is not None and abs(g_kep - g_l) > 1.0:
            canh_bao.append({"id": "loi_doc_lech_muc", "lop": "am.loi_doc", "t": round(tu_l, 2), "mo_ta": f"{D_} ({os.path.basename(p_ld)}): tệp "
                             f"{'quá nhỏ' if g_l > g_kep else 'quá to'} ({l_l:.1f} LUFS) — cần {g_l:+.1f} dB, máy chỉ chỉnh {g_kep:+.1f} dB → lời đọc "
                             f"lệch mức đích {g_kep - g_l:+.1f} LU; tạo lại tệp giọng hoặc kiểm tai"})
        g_l = g_kep
        dinh_sau = (pk_l + g_l) if pk_l is not None else None
        if dinh_sau is not None and dinh_sau - tp > 3.0:     # alimiter dinh_dbtp sẽ bóp mạnh → báo (tệp có đỉnh quá nhọn so với độ to)
            canh_bao.append({"id": "loi_doc_vuot_dinh", "lop": "am.loi_doc", "t": round(tu_l, 2), "mo_ta": f"{D_}: đỉnh lời đọc sau chuẩn mức "
                             f"{dinh_sau:.1f} dBTP vượt trần dinh_dbtp {tp:g} {dinh_sau - tp:.1f} dB → bộ chặn đỉnh bóp; giảm db của đoạn nếu nghe bị nén"})
        mo = min(MO_NOI, L_am / 4)                            # mép đoạn = mối cắt (sóng nhảy bậc → "bụp") — cùng thước MO_NOI
        inputs += (["-ss", f"{bd_l:.3f}"] if bd_l > 0 else []) + ["-i", p_ld]
        i_l = idx; idx += 1
        ch = (f"[{i_l}:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,atrim=0:{L_am:.4f},asetpts=PTS-STARTPTS,"
              f"afade=t=in:st=0:d={mo:.4f}:curve=qsin,afade=t=out:st={max(0.0, L_am - mo):.4f}:d={mo:.4f}:curve=qsin,volume={g_l:.2f}dB")
        ms_l = int(round(tu_l * 1000))
        if ms_l > 0:
            ch += f",adelay={ms_l}|{ms_l}"
        fl.append(ch + f"[ld{j_l}]")
        ld_nhan.append(f"[ld{j_l}]")
        if d["thay"]:
            tat_goc.append((tu_l, den_l))
        ld_do.append({"tu": round(tu_l, 3), "den": round(den_l, 3), "tep": os.path.basename(p_ld), "bat_dau": round(bd_l, 3), "lufs_tep": l_l,
                      "dinh_tep": pk_l, "gain_db": round(g_l, 1), "db_yeu_cau": d["db"], "muc_sau": (round(l_l + g_l, 1) if l_l is not None else None),
                      "dinh_sau": (round(dinh_sau, 1) if dinh_sau is not None else None), "thay_giong_goc": d["thay"]})
        if not giong:                                         # video không giọng gốc: lời đọc là mốc "không vượt giọng" của SFX
            if dinh_sau is not None:
                dinh_giong = dinh_sau if dinh_giong is None else max(dinh_giong, dinh_sau)
            if s_l is not None:
                s_giong_sau = (s_l + g_l) if s_giong_sau is None else max(s_giong_sau, s_l + g_l)
    if tat_goc and giong:                                     # thay_giong_goc: tắt tiếng gốc trong [tu, den], dốc MO_NOI hai đầu (như mối cắt)
        he_so = "*".join(f"clip(max({a:.4f}-t,t-{b:.4f})/{MO_NOI},0,1)" for a, b in tat_goc)
        fl.append(f"{giong}volume='{he_so}':eval=frame[giong_t]")
        giong = "[giong_t]"
    if ld_ai:
        do_am["loi_doc"] = ld_do
        do_am["loi_doc_tat_goc"] = [[round(a, 3), round(b, 3)] for a, b in tat_goc]
    # --- nhạc: mức = LU DƯỚI GIỌNG (đo LUFS tệp nhạc để đặt đúng, tệp nào cũng ra cùng cảm giác) ---
    nhac = None
    muc = str(nh.get("muc") or "").lower()
    if co_nhac:
        vao = max(0.0, float(vao)); ra = max(0.0, float(ra))
        doan_nhac = [dict(nh, duong=p_nhac, vao=vao, ra=ra)]
        for nt in am.get("nhac_them") or []:                  # 1.2.22: đổi bài giữa video — mỗi đoạn một tệp, đặt đúng [tu, den] thành phẩm
            p_t = _duong(kho, nt.get("duong"), du_an) or _duong(kho, nt.get("id"), du_an)
            if p_t:
                doan_nhac.append(dict(nt, duong=p_t, db=nt.get("db") if nt.get("db") is not None else nh.get("db"),
                                      muc=nt.get("muc") or (None if nt.get("db") is not None else nh.get("muc"))))
        nhan_nhac, g_n, lu, lufs_nhac = [], None, None, None
        for j_n, dn in enumerate(doan_nhac):
            inputs += ["-stream_loop", "-1", "-i", dn["duong"]]; i_n = idx; idx += 1
            lu = dn.get("db")
            muc_ = str(dn.get("muc") or "").lower()
            if lu is None:
                lu = _lay(am, qd, f"nhac.muc.{muc_}") if muc_ in MUC_NHAC else None
                lu = lu if lu is not None else lu_qd
            lu = max(-40.0, min(-4.0, float(lu)))
            loi_n = []
            lufs_nhac, _, _ = _do_tep(dn["duong"], loi_ra=loi_n)
            if lufs_nhac is None and loi_n:                     # T3-11: không đo được → mức ước (gain = lu) nhưng BÁO, không im lặng
                canh_bao.append({"id": "am_khong_do_duoc", "lop": "am", "mo_ta": f"nhạc: {loi_n[0]} → "
                                 f"dùng mức ước (gain {lu:g} dB, không theo LUFS thật) — nhạc có thể to/nhỏ sai so với giọng"})
            dich = (muc_giong if giong else lufs) + lu           # 1.2.22: video không giọng → mốc là mức giọng đích của kênh (bỏ −4 của máy)
            g_n = (dich - lufs_nhac) if lufs_nhac is not None else lu
            g_n = max(-60.0, min(20.0, g_n))
            tu_ = max(0.0, min(tong, float(dn.get("tu") or 0)))
            den_ = max(tu_, min(tong, float(dn["den"]))) if dn.get("den") is not None else tong
            L = den_ - tu_
            if L <= 0.05:
                continue
            bd = float(dn.get("bat_dau", 0))
            v_, r_ = float(dn.get("vao") or 0), float(dn.get("ra") or 0)
            ch = f"[{i_n}:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,atrim=start={bd:.3f},asetpts=PTS-STARTPTS,atrim=0:{L:.4f}"
            if v_ > 0:
                ch += f",afade=t=in:st=0:d={min(v_, L / 2):.3f}"
            if r_ > 0 and L > r_:
                ch += f",afade=t=out:st={L - r_:.3f}:d={r_:.3f}"
            lang = [(max(0.0, a - tu_), b - tu_) for a, b in (dn.get("lang") or []) if b > tu_ and a < den_]
            if lang:                                            # tắt nhạc ở chỗ nhấn, dốc 80 ms hai đầu (không "cụp" tiếng)
                he_so = "*".join(f"clip(max({a:.3f}-t,t-{b:.3f})/0.08,0,1)" for a, b in lang)
                ch += f",volume='{he_so}':eval=frame"
            ch += f",volume={g_n:.2f}dB"
            if tu_ > 0:
                ms_ = int(round(tu_ * 1000)); ch += f",adelay={ms_}|{ms_}"
            fl.append(ch + f"[nh{j_n}]")
            nhan_nhac.append(f"[nh{j_n}]")
        if nhan_nhac:
            fl.append("".join(nhan_nhac) + (f"amix=inputs={len(nhan_nhac)}:normalize=0:duration=longest," if len(nhan_nhac) > 1 else "")
                      + f"atrim=0:{tong:.4f}[nhac_g]")
            khoa_sc = ([giong] if giong else []) + ld_nhan    # X-LOIDOC: nhạc né theo giọng gốc (sau khi tắt khoảng thay) + mọi lời đọc
            if ne and khoa_sc:
                n = sc
                fl.append("[nhac_g]anull[nhac0]")
                sc_vao, moi = [], []
                for j_k, k_ in enumerate(khoa_sc):
                    # 1.2.23: nhánh đi tiếp GIỮ tiền tố tên gốc ([giong_a], [ld0_a]) — bản đồ nghe (nao/nghe._ten_nhanh) nhận làn theo tiền tố;
                    # tên [kh_a0] làm làn giọng biến mất khỏi bản đồ nghe → máy báo nhầm "tiếng động to hơn giọng 43–65 dB"
                    goc_ = k_.strip("[]")
                    fl.append(f"{k_}asplit=2[{goc_}_a][{goc_}_sc]")
                    sc_vao.append(f"[{goc_}_sc]"); moi.append(f"[{goc_}_a]")
                # khoá né dài ĐÚNG tong (apad): video chỉ có lời đọc ngắn hơn video không làm nhạc dừng khi khoá hết
                fl.append("".join(sc_vao) + (f"amix=inputs={len(sc_vao)}:normalize=0:duration=longest," if len(sc_vao) > 1 else "")
                          + f"apad,atrim=0:{tong:.4f}[khoa_sc]")
                fl.append(f"[nhac0][khoa_sc]sidechaincompress=threshold={n['threshold']}:ratio={n['ratio']}:attack={n['attack']}:release={n['release']}:makeup=1[nhac]")
                if giong:
                    giong = moi.pop(0)
                ld_nhan = moi
            else:
                fl.append("[nhac_g]anull[nhac]")
            nhac = "[nhac]"
        am.setdefault("_do", {}).update({"giong_lufs": round(muc_giong, 1), "nhac_lufs_tep": lufs_nhac, "nhac_duoi_giong_lu": lu, "nhac_gain_db": round(g_n, 1),
                                         "ne_giong": bool(ne and (giong or ld_nhan)), "sidechain": (sc if (ne and (giong or ld_nhan)) else None),
                                         "sidechain_nguon": (sc_nguon if (ne and (giong or ld_nhan)) else None)})
    # --- sfx: mức = dB so với giọng theo LUFS tệp (tệp quá ngắn → theo đỉnh) ---
    am.setdefault("_do", {}).update({"giong_lufs": round(muc_giong, 1), "giong_dinh_dbtp": (round(dinh_giong, 1) if dinh_giong is not None else None),
                                     "giong_s_max": (round(s_giong_sau, 1) if s_giong_sau is not None else None)})
    # 1.2.22: trần tiếng động là lựa chọn của KÊNH (quyet_dinh.am.sfx.tran_db / duoi_dinh_giong_db = null để bỏ chặn đỉnh) — kênh chưa đặt
    # thì giữ mức an toàn của 1.2.20 (−3 dB dưới giọng, đỉnh ≤ đỉnh giọng − 1 dB) vì khách từng phản ánh tiếng động to vượt giọng
    q_sfx = qd.get("sfx") if isinstance(qd.get("sfx"), dict) else {}
    a_sfx = am.get("sfx_kenh") if isinstance(am.get("sfx_kenh"), dict) else {}
    tran_sfx = float(a_sfx.get("tran_db", q_sfx.get("tran_db", 0.0)) if a_sfx.get("tran_db", q_sfx.get("tran_db")) is not None else 0.0)   # 1.2.22: chặn VẬT LÝ = không to hơn giọng
    tran_sfx = max(-40.0, min(6.0, tran_sfx))
    duoi_dinh = a_sfx["duoi_dinh_giong_db"] if "duoi_dinh_giong_db" in a_sfx else q_sfx.get("duoi_dinh_giong_db", 0.0) if "duoi_dinh_giong_db" in q_sfx else 0.0
    duoi_dinh = float(duoi_dinh) if duoi_dinh is not None else None
    am.setdefault("_do", {}).update({"sfx_tran_db": tran_sfx, "sfx_duoi_dinh_giong_db": duoi_dinh})
    sfxs = []
    for j, s in enumerate(am.get("sfx") or []):
        # kế hoạch đã giải: ưu tiên ĐƯỜNG DẪN, rồi id kho; "id" của sfx là nhãn nghĩa AI đặt (hook, the_bat…) — không tra được
        p = _duong(kho, s.get("duong"), du_an) or _duong(kho, s.get("id_kho"), du_an) or _duong(kho, s.get("id"), du_an)
        if not p:
            continue
        inputs += ["-i", p]; i_s = idx; idx += 1
        # 1.2.20 — tiếng động KHÔNG được to hơn giọng ở bất kỳ khoảnh khắc nào (vật lý, không phải gu):
        #  · mức đặt theo LUFS-S lớn nhất của tệp (không theo tích phân: tệp ngắn có đuôi lặng bị đặt quá to)
        #  · db tối đa −3 LU dưới giọng; đỉnh thật sau gain ≤ đỉnh giọng − 1 dB (hết "nổ" vượt giọng rồi limiter bóp)
        #  · mờ đầu 8 ms / cuối 40 ms (hết "tách" số)
        t = max(0.0, float(s.get("t", 0))); db = max(-40.0, min(tran_sfx, float(s.get("db") if s.get("db") is not None else sfx_db_qd)))
        loi_s = []
        l_s, pk_s, s_s = _do_tep(p, giay=20.0, loi_ra=loi_s)
        if l_s is not None and l_s <= -69.0:        # 1.4.2 (L05-6): tệp < 0,4 s → ebur128 trả −70 (không đo được), KHÔNG phải tệp câm
            l_s = None
        if loi_s:                                           # T3-11: đo tiếng động hỏng → báo (mức đặt theo phần đo được / db yêu cầu)
            canh_bao.append({"id": "am_khong_do_duoc", "lop": "am", "t": round(t, 2), "mo_ta": f"tiếng động {os.path.basename(p)} lúc "
                             f"{t:.1f}s: {loi_s[0]}" + ("" if l_s is not None or pk_s is not None else " → đặt theo db yêu cầu, chưa chặn được vượt giọng")})
        # mức so sánh: RMS đỉnh 50 ms của tệp so với RMS đỉnh 50 ms của GIỌNG (cùng thước) — tiếng không được "nổ" to hơn giọng + db
        muc_tep = s_s if (s_s is not None and s_giong_sau is not None) else l_s
        if s_s is not None and s_giong_sau is not None:
            g_s = (s_giong_sau + db) - s_s
        elif l_s is not None:
            g_s = (muc_giong + db) - l_s
        elif pk_s is not None:
            g_s = (-3.0 + db) - pk_s
        else:
            g_s = db
        if pk_s is not None and dinh_giong is not None and duoi_dinh is not None:
            g_s = min(g_s, (dinh_giong - duoi_dinh) - pk_s)
        g_s = max(-60.0, min(30.0, g_s))
        am.setdefault("_do", {}).setdefault("sfx", []).append({"t": round(t, 2), "tep": os.path.basename(p), "s_max_tep": s_s, "lufs_tep": l_s, "dinh_tep": pk_s,
                                                              "gain_db": round(g_s, 1), "muc_sau": round((muc_tep or 0) + g_s, 1) if muc_tep is not None else None,
                                                              "dinh_sau": round(pk_s + g_s, 1) if pk_s is not None else None, "db_yeu_cau": db})
        ms = int(round(t * 1000))
        # 1.2.22: cắt [tu, tu+dai] (tiếng B-roll và mọi SFX AI ghi dai/tu) · mờ đầu (mo | 8 ms) · mờ CUỐI luôn có (mo_ra | mo | 40 ms — hết
        # "tách" khi tệp/đoạn dừng giữa sóng; trước đây chú thích ghi 40 ms mà mã không làm) · lọc thấp/cao · cao độ (đổi tốc độ theo)
        tu_ = max(0.0, float(s.get("tu") or 0))
        dai_ = max(0.02, float(s["dai"])) if s.get("dai") else None
        cat_ = (f"atrim=start={tu_:.3f}" + (f":duration={dai_:.3f}" if dai_ else "") + ",asetpts=PTS-STARTPTS,") if (dai_ or tu_ > 0) else ""
        dai_that = dai_ or max(0.0, float((chung.ffprobe(p) or {}).get("dur") or 0) - tu_)
        mo_vao = min(float(s["mo"]), dai_that / 2) if s.get("mo") is not None and dai_that else 0.008
        mo_ra = float(s.get("mo_ra") if s.get("mo_ra") is not None else (s.get("mo") if s.get("mo") is not None else 0.04))
        mo_ra = min(mo_ra, dai_that / 2) if dai_that else 0.0
        mo_ = f"afade=t=in:st=0:d={max(0.001, mo_vao):.3f},"
        if mo_ra > 0 and dai_that:
            mo_ += f"afade=t=out:st={max(0.0, dai_that - mo_ra):.3f}:d={mo_ra:.3f},"
        loc = s.get("loc") if isinstance(s.get("loc"), dict) else {}
        loc_ = (f"highpass=f={float(loc['thap_hz']):.0f}," if loc.get("thap_hz") else "") + (f"lowpass=f={float(loc['cao_hz']):.0f}," if loc.get("cao_hz") else "")
        cd = float(s.get("cao_do") or 0)
        cao_ = f"asetrate={48000 * 2 ** (cd / 12):.0f},aresample=48000," if abs(cd) > 0.01 else ""
        fl.append(f"[{i_s}:a]{cat_}aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,{mo_}{cao_}{loc_}volume={g_s:.2f}dB,adelay={ms}|{ms}[sfx{j}]")
        sfxs.append(f"[sfx{j}]")
    am.setdefault("_do", {}).update(do_am)
    am["_do"]["canh_bao"] = canh_bao                         # [] khi mọi số đo đều có — dung.py đọc lại (đúng lần trộn này) cho kiem.json
    for c_ in canh_bao:
        chung.log(du_an, "âm: " + c_["mo_ta"])
    if du_an and am.get("_do"):                              # số đo mức từng mốc tiếng → cache/am-do-sfx.json (kiểm lại được)
        try:
            os.makedirs(os.path.join(du_an, "cache"), exist_ok=True)
            chung.ghi_json(os.path.join(du_an, "cache", "am-do-sfx.json"), am["_do"])
        except Exception as ex:
            chung.log(du_an, f"âm: không ghi được cache/am-do-sfx.json ({type(ex).__name__}: {ex}) — cảnh báo đo mức chỉ có trong nhật ký")
    # --- trộn: gain tĩnh đã đúng mức → chỉ chặn đỉnh ---
    kenh = [k for k in [giong, nhac] if k] + ld_nhan + sfxs
    if not kenh:
        return [], "", None
    lim = 10 ** (tp / 20.0)
    # G-13 (1.2.23): âm thành phẩm luôn dài ĐÚNG `tong` — apad (im lặng) rồi atrim. Trước: amix duration=first → video không giọng/nhạc
    # chỉ có SFX thì cả âm dừng khi SFX ĐẦU hết (SFX ở giây 10, 25 mất hẳn); một kênh SFX lẻ cũng ngắn hơn video.
    # 1.4.2 (L05-5): alimiter chặn theo ĐỈNH MẪU → đỉnh THẬT (giữa hai mẫu) vượt trần +0,2…+1 dB. Chặn ở 192 kHz (×4) để đỉnh
    # giữa mẫu nằm trong lưới → đỉnh thật sau hạ mẫu đúng trần kênh chọn
    duoi = f"apad,atrim=0:{tong:.4f},aresample=192000,alimiter=limit={lim:.4f}:attack=5:release=60:level=false,aresample=48000[aout]"
    if len(kenh) == 1:
        fl.append(f"{kenh[0]}{duoi}")
    else:
        fl.append(f"{''.join(kenh)}amix=inputs={len(kenh)}:duration=longest:normalize=0:dropout_transition=0,{duoi}")
    return inputs, ";".join(fl), "[aout]"
