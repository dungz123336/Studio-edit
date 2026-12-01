# -*- coding: utf-8 -*-
"""Nhận dạng lời bằng faster-whisper (model theo hạng máy; int8 CPU, hoặc CUDA khi đủ thư viện — 1.2.23 F-17) → doc/loi.json.
Lặng đo bằng năng lượng wav (RMS 20 ms), không tin Whisper. 1.2.23: model thiếu → tải có tiến độ / dùng model khác đã có (T3-03);
điểm dừng doc/loi.dang.jsonl để làm tiếp sau khi bị ngắt (T3-06); bỏ cả từ của câu ảo giác (F-16)."""
import os, sys, re, math, wave, time, itertools
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import chung

# từ đệm (so khớp sau khi bỏ dấu câu, thường hoá); cụm 2 từ xét trước
TU_DEM = {"ừm", "ừ", "ờ", "ờm", "à", "ậm", "ư", "ơ", "hmm", "um", "uh", "ừa", "ừ-hứ", "ờ-ờ",
          "ầm", "ảm", "ơm", "hừm", "ờờ", "ừừ", "ààà", "àà"}   # biến thể Whisper hay viết cho "ầm ừ"
CUM_DEM = [("kiểu", "như"), ("ờ", "thì"), ("à", "thì"), ("ừm", "thì")]
_MODEL = None
PHIEN = 3                       # đổi cách hậu xử lý mốc từ → loi.json cũ tính lại
TU_NGAN = {"la", "thi", "cai", "no", "ma", "kieu", "roi", "ay", "day", "nay", "nhe", "a", "o", "u", "um"}
# 1.2.23 (F-15): TU_DEM / CUM_DEM / TU_NGAN / lượt hai (prompt tiếng Việt) CHỈ áp khi lời là tiếng Việt (anh quyết: mặc định vi,
# ngôn ngữ khác khi người dùng yêu cầu — `bat-dau --ngon-ngu <mã>|auto`).
_MA_NN = re.compile(r"^[a-z]{2,3}$")


def chuan_ngon_ngu(nn):
    """1.2.23 (F-15): ngôn ngữ truyền vào nhan() → (mã yêu cầu ghi lại: "vi"|"en"|…|"auto", mã truyền Whisper: mã | None = tự nhận).
    None / "auto" → tự nhận (quy_trinh truyền None cho auto); "" → "vi" (mặc định anh quyết). Sai dạng → ValueError câu rõ (không đoán)."""
    if nn is None:
        return "auto", None
    s = chung.NFC(str(nn)).strip().lower()
    if not s:
        return "vi", "vi"
    if s == "auto":
        return "auto", None
    if not _MA_NN.match(s):
        raise ValueError(f"ngôn ngữ nhận lời `{nn}` không hợp lệ: mã 2–3 chữ cái (vi, en, ja, ko, zh, fr…) hoặc auto")
    try:                                                   # Whisper không có mã này → báo rõ trước khi nạp model (thay lỗi khó hiểu giữa chừng)
        from faster_whisper.tokenizer import _LANGUAGE_CODES as _MA
    except Exception:
        _MA = None
    if _MA and s not in _MA:
        raise ValueError(f"ngôn ngữ nhận lời `{s}` Whisper không hỗ trợ (dùng mã như vi, en, ja, ko, zh, fr… hoặc auto)")
    return s, s


def _la_viet(nn):
    """lời tiếng Việt? (ngôn ngữ đã nhận/yêu cầu) — chỉ khi đó mới áp từ đệm / lượt hai tiếng Việt"""
    return (nn or "") == "vi"


def _ma_nhan(info):
    """mã ngôn ngữ Whisper tự nhận (TranscriptionInfo.language) | None"""
    s = getattr(info, "language", None)
    s = str(s).strip().lower() if s else ""
    return s if _MA_NN.match(s) else None


def _nn_nhieu_nhat(doan):
    """auto: ngôn ngữ chiếm nhiều từ nhất trong các đoạn (mỗi đoạn ghi `nn` lúc nhận, kể cả đoạn đọc lại từ điểm dừng) | None"""
    dem = {}
    for d in doan:
        nn = d.get("nn")
        if nn:
            dem[nn] = dem.get(nn, 0) + max(1, len(d.get("ws") or []))
    return max(dem, key=dem.get) if dem else None


def _cat_duoi_theo_lang(tu, lang, pad=0.06, toi_thieu=0.08):
    """Whisper hay kéo mốc KẾT THÚC (và đôi khi BẮT ĐẦU) của từ phủ lên khoảng lặng năng lượng kề bên → kéo mốc về mép
    khoảng lặng (giữ ≥ toi_thieu s). Nhờ vậy khoảng lặng thật mới được cắt, phụ đề karaoke không sáng lâu quá."""
    if not lang or not tu:
        return tu
    ra = []
    for t in tu:
        a, b = float(t["a"]), float(t["b"])
        for la, lb in lang:
            if la >= b:
                break
            if lb <= a:
                continue
            if la > a + toi_thieu and (lb >= b - pad or (b - a > 0.5 and lb - la >= 0.25)):
                b = round(la + pad, 3)                           # lặng chiếm đuôi từ, hoặc lặng ≥0.3 s NẰM TRONG từ dài >0.9 s (Whisper gộp "từ + ờ…")
            elif la <= a + 0.02 and lb < b - toi_thieu:         # từ "bắt đầu" trong lặng → dời đầu
                a = round(lb - pad, 3)
        ra.append(dict(t, a=round(a, 3), b=round(max(b, a + 0.05), 3)))
    return ra


def _manh_khong_chu(tu, lang, dur, toi_thieu):
    """→ [[a,b]] mảnh có TIẾNG (ngoài khoảng lặng năng lượng) nhưng KHÔNG có chữ, dài ≥ toi_thieu s"""
    co, t = [], 0.0
    for la, lb in sorted(lang):
        if la > t:
            co.append([t, la])
        t = max(t, lb)
    if dur > t:
        co.append([t, dur])
    moc = sorted((float(x["a"]), float(x["b"])) for x in tu)
    ra = []
    for a, b in co:
        manh = [[a, b]]
        for ta, tb in moc:
            if tb <= a:
                continue
            if ta >= b:
                break
            moi = []
            for ma, mb in manh:
                if tb <= ma or ta >= mb:
                    moi.append([ma, mb]); continue
                if ta > ma:
                    moi.append([ma, ta])
                if tb < mb:
                    moi.append([tb, mb])
            manh = moi
        ra.extend([round(ma, 3), round(mb, 3)] for ma, mb in manh if mb - ma >= toi_thieu)
    return ra


def _mo_c_theo_dem(tu, dem, toi_thieu=0.08):
    """đoạn đệm (lượt hai) rơi VÀO TRONG mốc một từ (Whisper gộp "từ + ờm…") → kéo mốc kết thúc từ về đầu đoạn đệm"""
    if not dem:
        return tu
    ra = []
    for t in tu:
        a, b = float(t["a"]), float(t["b"])
        for d in dem:
            da, db = float(d[0]), float(d[1])
            if a + toi_thieu < da < b - 0.02 and db >= b - 0.1:
                b = round(da, 3)
        ra.append(dict(t, b=max(b, a + 0.05)))
    return ra


def _dem_khong_chu(tu, lang, dur, toi_thieu=0.5, pad=0.05):
    """có tiếng mà không chữ ≥ toi_thieu s → "ờ…/à…/hơi dài" Whisper bỏ qua → từ đệm (lượt hai xác nhận/bác lại)."""
    return [[round(a + pad, 3), round(b - pad, 3), "ờ (có tiếng, không chữ)"] for a, b in _manh_khong_chu(tu, lang, dur, toi_thieu)]


def _tru_vung(dem, bo, toi_thieu=0.08):
    """trừ các vùng `bo` [[a,b]] khỏi từ đệm (lượt hai bác phần đó) → mảnh còn lại ≥ toi_thieu s"""
    ra = []
    for a, b, nh in dem:
        manh = [[a, b]]
        for ba, bb in bo:
            moi = []
            for ma, mb in manh:
                if bb <= ma or ba >= mb:
                    moi.append([ma, mb]); continue
                if ba > ma:
                    moi.append([ma, ba])
                if bb < mb:
                    moi.append([bb, mb])
            manh = moi
        ra.extend([round(ma, 3), round(mb, 3), nh] for ma, mb in manh if mb - ma >= toi_thieu)
    return ra


def _gop_dem(dem):
    """gộp các từ đệm chồng nhau (lượt một + lượt hai) → [[a,b,nhãn]] (nhãn của mục đến trước theo thời gian)"""
    ra = []
    for d in sorted(dem, key=lambda d: (d[0], d[1])):
        if ra and d[0] <= ra[-1][1]:
            ra[-1][1] = max(ra[-1][1], d[1])
            if "lượt 2" in d[2] and "lượt 2" not in ra[-1][2]:
                ra[-1][2] = d[2]
        else:
            ra.append([d[0], d[1], d[2]])
    return ra


def _sach(w):
    return re.sub(r"^[\W_]+|[\W_]+$", "", chung.NFC(w or "").strip().lower())


def _wav(am16):
    with wave.open(am16, "rb") as f:
        n, sr, ch, sw = f.getnframes(), f.getframerate(), f.getnchannels(), f.getsampwidth()
        raw = f.readframes(n)
    if sw != 2:
        raise RuntimeError("wav không phải 16-bit")
    x = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if ch > 1:
        x = x.reshape(-1, ch).mean(axis=1)
    return x, sr


def san_tin_hieu(db, q=10.0):
    """1.4.2 (L02-2, sửa lại 30/11): phân vị q của mức (dB) dùng làm sàn ồn. Khung IM LẶNG SỐ (≤ −90 dB: clip nối anullsrc, tắt mic)
    không phải tiếng phòng → bỏ ra, NHƯNG chỉ khi phần còn lại có vùng ồn nền thật (p90 − p10 > 12 dB). Âm sạch (giọng AI, mic có cổng
    ồn) thì phần còn lại toàn là giọng → giữ cách cũ (tính cả im lặng số), không lấy mức giọng làm sàn."""
    import numpy as _np
    db = _np.asarray(db, dtype=float)
    tt = db[db > -90.0]
    if len(tt) >= max(10, len(db) // 10) and float(_np.percentile(tt, 90)) - float(_np.percentile(tt, 10)) > 12.0:
        return float(_np.percentile(tt, q))
    return float(_np.percentile(db, q))


def do_lang(am16, cua_so=0.02, toi_thieu=0.25):
    """→ (lang:[[a,b]], dur, co_tieng) — RMS 20 ms, ngưỡng thích nghi theo sàn ồn (p10 + 10 dB, trần −32 dBFS)."""
    x, sr = _wav(am16)
    dur = len(x) / sr
    if len(x) == 0:
        return [], 0.0, False
    n = int(sr * cua_so)
    m = len(x) // n
    if m == 0:
        return [[0.0, dur]], dur, False
    rms = np.sqrt((x[: m * n].reshape(m, n) ** 2).mean(axis=1) + 1e-12)
    db = 20 * np.log10(rms + 1e-9)
    # 1.4.2 (L02-2): khung IM LẶNG SỐ (clip không tiếng nối bằng anullsrc, tắt mic: ≤ −90 dB) không phải sàn ồn của phòng —
    # tính phân vị trên phần có tín hiệu, nếu không ngưỡng tụt về −60 dB và mọi chỗ ngắt tự nhiên giữa câu biến mất
    p10, p95 = np.percentile(db, 10), np.percentile(db, 95)
    co_tieng = (p95 - p10) > 12 and p95 > -45                          # có tiếng nói: trên MỌI khung (im lặng số vẫn là lặng)
    p10 = san_tin_hieu(db, 10)
    nguong = min(-32.0, max(p10 + 10.0, -60.0))
    lang_mask = db < nguong
    # làm mịn: lấp lỗ < 60 ms trong vùng có tiếng
    lang = []
    i = 0
    while i < m:
        if lang_mask[i]:
            j = i
            while j < m and lang_mask[j]:
                j += 1
            a, b = i * cua_so, j * cua_so
            if b - a >= toi_thieu:
                lang.append([round(a, 3), round(min(b, dur), 3)])
            i = j
        else:
            i += 1
    return lang, dur, co_tieng


_KHOA_NAP = __import__("threading").Lock()
_MODEL_INFO = {}             # model đang nạp: {"yeu_cau", "ten" (model thật), "thiet_bi" "cpu"|"cuda", "ly_do"}
TRANG_NAP = {"giai_doan": "", "mb": 0.0, "tong_mb": 0.0}      # tiến độ tải model (daemon đọc để gửi nhịp cho việc đang chờ)

# 1.2.23 (T3-03): model Whisper biết tên → (repo HuggingFace, MB tải ước, bậc chất lượng) — KỸ THUẬT, không phải gu
MODEL_BIET = {
    "tiny": ("Systran/faster-whisper-tiny", 75, 0), "base": ("Systran/faster-whisper-base", 145, 1),
    "small": ("Systran/faster-whisper-small", 484, 2), "medium": ("Systran/faster-whisper-medium", 1530, 3),
    "large-v3-turbo": ("mobiuslabsgmbh/faster-whisper-large-v3-turbo", 1620, 4), "large-v3": ("Systran/faster-whisper-large-v3", 3090, 5),
}
_BI_DANH = {"turbo": "large-v3-turbo", "mobiuslabsgmbh/faster-whisper-large-v3-turbo": "large-v3-turbo", "systran/faster-whisper-small": "small"}
DU_PHONG = ("large-v3-turbo", "small", "medium", "large-v3", "base", "tiny")   # model CÓ SẴN trên máy thử theo thứ tự khi model yêu cầu thiếu
TAI_IM_TOI_DA = 120.0        # tải model không thêm byte nào ngần này (s) → bỏ tải (mạng đứt) — phần đã tải giữ trong cache HF, lần sau tải tiếp
TAI_CON_TOI_DA = 600.0       # có model dự phòng sẵn mà ước thời gian tải còn lại > ngần này (s) → dùng dự phòng ngay, tải tiếp nền cho lần sau
TAI_TOI_DA = 3 * 3600.0      # trần tuyệt đối một lần tải (không có dự phòng nào) — không chờ vô hạn


class LoiHuy(RuntimeError):
    """nhận dạng bị huỷ giữa chừng (việc gọi đã chết / khách ngắt) — điểm dừng doc/loi.dang.jsonl được giữ để lần sau làm tiếp"""


def _chuan_ten(ten):
    t = str(ten or "").strip()
    return _BI_DANH.get(t.lower(), t)


def _bac(ten):
    """bậc chất lượng model (tên lạ / đường dẫn riêng → -1: chỉ dùng cache khi trùng tên)"""
    return MODEL_BIET.get(_chuan_ten(ten), (None, 0, -1))[2]


def _du_tep(p, can_tokenizer=True):
    """thư mục model faster-whisper có ĐỦ tệp để nạp không cần mạng: model.bin (> 0 byte) + config.json + vocabulary.* (+ tokenizer.json
    với model từ HuggingFace — thiếu thì faster-whisper tự đi tải tokenizer). Tải dở (ngắt mạng/tắt máy giữa chừng) để lại snapshot có
    config.json nhưng model.bin còn .incomplete → KHÔNG tính là có (vòng 1: coi là có → không tải tiếp, không dùng dự phòng)."""
    try:
        if not p or not os.path.isdir(p):
            return False
        mb = os.path.join(p, "model.bin")
        if not (os.path.isfile(mb) and os.path.getsize(mb) > 0 and os.path.isfile(os.path.join(p, "config.json"))):
            return False
        if not any(f.startswith("vocabulary.") for f in os.listdir(p)):
            return False
        return (not can_tokenizer) or os.path.isfile(os.path.join(p, "tokenizer.json"))
    except OSError:
        return False


def _co_san(ten):
    """đường model đã có ĐỦ tệp trên máy (cache HuggingFace hoặc thư mục người dùng chỉ) | None — không gọi mạng.
    1.2.23 (T3-03 vòng 2): kiểm đủ model.bin/config.json/vocabulary/tokenizer — snapshot tải dở → None (để tải tiếp hoặc dùng dự phòng)."""
    t = _chuan_ten(ten)
    if t and os.path.isdir(t):
        return t if _du_tep(t, can_tokenizer=False) else None
    try:
        from faster_whisper.utils import download_model
        p = download_model(MODEL_BIET.get(t, (t,))[0], local_files_only=True)
    except Exception:
        return None
    return p if _du_tep(p) else None


def _co_thu_muc(p):
    tong = 0
    for goc, _, tep in os.walk(p):
        for f in tep:
            try:
                tong += os.path.getsize(os.path.join(goc, f))
            except OSError:
                pass
    return tong


def _thu_muc_tai(repo):
    """thư mục HuggingFace nơi byte tải về rơi vào (cache repo + bộ đệm xet) — đo tiến độ tải bằng dung lượng"""
    try:
        from huggingface_hub import constants as C
        ds = [os.path.join(C.HF_HUB_CACHE, "models--" + repo.replace("/", "--"))]
        if getattr(C, "HF_XET_CACHE", None):
            ds.append(C.HF_XET_CACHE)
        return ds
    except Exception:
        return []


def _tai_model(ten, du_an, co_du_phong, tien_do=None):
    """tải model (thread riêng) + TIẾN ĐỘ trong nhật ký mỗi 10 s (MB, MB/s, còn ~phút). → (đường | None, lý do).
    Đứng im TAI_IM_TOI_DA s → bỏ; có dự phòng sẵn mà ước còn > TAI_CON_TOI_DA s → bỏ (tải tiếp nền); trần TAI_TOI_DA. Đứt mạng giữa chừng:
    phần đã tải nằm trong cache HuggingFace, lần sau tải tiếp (không lại từ 0)."""
    import threading
    t_ = _chuan_ten(ten)
    repo, mb, _ = MODEL_BIET.get(t_, (t_, 0, 0))
    kq = {}

    def _w():
        try:
            from faster_whisper.utils import download_model
            kq["p"] = download_model(repo)
        except Exception as ex:
            kq["e"] = ex
    th = threading.Thread(target=_w, daemon=True, name=f"tải {t_}")
    th.start()
    ds = _thu_muc_tai(repo)
    dau = sum(_co_thu_muc(x) for x in ds)
    co_cu, t0, cuoi_tang, t_bao, t_do = dau, time.time(), time.time(), 0.0, 0.0
    chung.log(du_an, f"lời: chưa có model nhận dạng {t_} trên máy → đang tải" + (f" (~{mb} MB)" if mb else "") + " từ HuggingFace…")
    while th.is_alive():
        th.join(2.0)
        if not th.is_alive():
            break
        if time.time() - t_do >= 5:
            t_do = time.time()
            co = sum(_co_thu_muc(x) for x in ds)
            if co > co_cu:
                co_cu, cuoi_tang = co, time.time()
        da = max(0.0, (co_cu - dau) / 1e6)
        toc = da / max(1.0, time.time() - t0)
        con_s = (mb - min(mb, da)) / toc if (mb and toc > 0.01) else None
        TRANG_NAP.update(giai_doan="tai", mb=round(da, 1), tong_mb=mb)
        if tien_do:
            try:
                tien_do("tai", da, mb)
            except Exception:
                pass
        if time.time() - t_bao >= 10:
            t_bao = time.time()
            chung.log(du_an, f"lời: tải model {t_}: {da:.0f}" + (f"/{mb}" if mb else "") + f" MB · {toc:.1f} MB/s"
                      + (f" · còn ~{con_s / 60:.0f} phút" if con_s is not None else ""))
        if time.time() - cuoi_tang > TAI_IM_TOI_DA:
            return None, f"tải model {t_} đứng im {TAI_IM_TOI_DA:.0f} s (mạng chập chờn/proxy chặn) — phần đã tải được giữ, lần sau tải tiếp"
        if co_du_phong and time.time() - t0 >= 30 and con_s is not None and con_s > TAI_CON_TOI_DA:
            return None, f"mạng chậm ({toc:.1f} MB/s, còn ~{con_s / 60:.0f} phút) — dùng model có sẵn, tải {t_} tiếp nền cho lần sau"
        if time.time() - t0 > TAI_TOI_DA:
            return None, f"tải model {t_} quá {TAI_TOI_DA / 3600:.0f} giờ"
    TRANG_NAP.update(giai_doan="", mb=0.0, tong_mb=0.0)
    if "e" in kq:
        return None, f"tải model {t_} lỗi: {type(kq['e']).__name__}: {str(kq['e'])[:200]}"
    chung.log(du_an, f"lời: đã tải xong model {t_} ({(co_cu - dau) / 1e6:.0f} MB, {time.time() - t0:.0f} s)")
    return kq.get("p"), None


def _thu_vien_cuda():
    """cuBLAS 12 có nạp được không (ctranslate2 4.x cần; cuDNN 9 đi kèm gói ctranslate2) — chỉ nạp DLL, không chạm card"""
    import ctypes
    try:
        import ctranslate2
        thu_muc = [os.path.dirname(ctranslate2.__file__)]
    except Exception:
        return False
    try:
        import nvidia                                                    # gói pip nvidia-cublas-cu12 (nếu có)
        for p in list(getattr(nvidia, "__path__", [])):
            thu_muc += [os.path.join(p, "cublas", "bin"), os.path.join(p, "cudnn", "bin")]
    except Exception:
        pass
    for ten in ("cublas64_12.dll", "cublasLt64_12.dll"):
        ok = False
        for d in [None] + thu_muc:
            try:
                ctypes.WinDLL(os.path.join(d, ten) if d else ten)
                ok = True
                break
            except OSError:
                continue
        if not ok:
            return False
    return True


def _thiet_bi(cfg, du_an=None):
    """1.2.23 (F-17): "cuda" khi Windows + card NVIDIA (phan_cung gpu từ nvidia-smi) + cuBLAS nạp được + ctranslate2 thấy CUDA + chưa có
    lỗi whisper_cuda_loi còn hạn + khách KHÔNG chọn "chỉ CPU"; còn lại "cpu". cau-hinh whisper.thiet_bi = "cpu" | "cuda" | "auto" (mặc định).
    macOS không có CUDA (CPU); Linux chưa hỗ trợ (14/11) → CPU.
    D-08 đợt 2: đây là NGUỒN DUY NHẤT về thiết bị nhận giọng — Bác sĩ (studio/bac_si._DOC_HANG) và scripts/nen_tang.whisper_thiet_bi gọi
    đúng hàm này trong tiến trình con có hạn. Vì vậy: không nạp mô hình, không ghi gì, KHÔNG ném (cfg hỏng / phan-cung lỗi → "cpu" + lý do),
    lý do ≤ 140 ký tự (bác sĩ cắt ở 140)."""
    cfg = cfg if isinstance(cfg, dict) else {}
    ep = str(cfg.get("thiet_bi") or "auto").lower()
    if ep == "cpu" or chung.chi_cpu() or os.name != "nt":
        return "cpu", ""
    try:
        pc = chung.phan_cung()
        pc = pc if isinstance(pc, dict) else {}
    except Exception as ex:
        return "cpu", f"không đọc được thông tin phần cứng ({type(ex).__name__}) → nhận dạng trên CPU"
    if not pc.get("gpu") and ep != "cuda":
        return "cpu", ""
    if chung.loi_con_hieu_luc(pc, "whisper_cuda_loi", "cuda"):
        return "cpu", "Whisper trên card NVIDIA vừa lỗi (nhớ có thời hạn) → CPU"
    if not _thu_vien_cuda():
        # Studio không có đường cài thư viện CUDA (D-08 gỡ s_gpu) → nói rõ là CPU chạy đủ, không phải lỗi cần sửa
        return "cpu", "card NVIDIA có, nhưng máy chưa có thư viện cuBLAS 12 → nhận dạng trên CPU (Studio không tự cài thư viện CUDA)"
    try:
        import ctranslate2
        if ctranslate2.get_cuda_device_count() < 1:
            return "cpu", "ctranslate2 không thấy card CUDA → CPU"
    except Exception as ex:
        return "cpu", f"ctranslate2 không dùng được CUDA ({str(ex)[:80]}) → CPU"
    return "cuda", "nhận dạng trên card NVIDIA (CUDA)"


def _nap_model(cfg, du_an=None, tien_do=None, ep_cpu=False):
    global _MODEL
    if _MODEL is not None and not (ep_cpu and _MODEL_INFO.get("thiet_bi") != "cpu"):
        return _MODEL
    with _KHOA_NAP:                                  # 1.2.19 (E6): hai luồng cùng nạp → nạp một lần (trước: 2 Whisper song song trên máy yếu)
        if _MODEL is not None and not (ep_cpu and _MODEL_INFO.get("thiet_bi") != "cpu"):
            return _MODEL
        _MODEL = None
        return _nap_model_that(cfg, du_an, tien_do, ep_cpu)


def _nap_model_that(cfg, du_an=None, tien_do=None, ep_cpu=False):
    """1.2.23 (T3-03): model yêu cầu có sẵn → nạp; thiếu → tải (có tiến độ, có hạn) — tải không được / quá chậm → model KHÁC đã có trên máy
    (ghi "Máy: dùng X vì chưa có Y"); không có gì + không mạng → lỗi nói rõ cần tải gì bao nhiêu MB. (F-17) CUDA khi đủ điều kiện, lỗi → CPU.
    Vòng 2: nạp lỗi trên CPU (tệp hỏng/tải dở) → thử tiếp model khác có sẵn theo DU_PHONG; hết ứng viên mới ném, câu nói rõ cách sửa."""
    global _MODEL
    from faster_whisper import WhisperModel
    hm = chung.hang_may(ha_luong=False)
    ten = _chuan_ten(cfg.get("model") or hm["whisper"])
    # V3_WHISPER_LUONG (môi trường) / whisper.luong (cấu hình) ép số luồng — máy đang bận việc khác
    luong = int(os.environ.get("V3_WHISPER_LUONG") or cfg.get("luong") or hm["whisper_luong"])
    tb, ly_do_tb = ("cpu", "") if ep_cpu else _thiet_bi(cfg, du_an)
    if ly_do_tb:
        chung.log(du_an, f"Máy: {ly_do_tb}")
    du_phong = [m for m in DU_PHONG if m != ten]
    duong, that, ly_do = _co_san(ten), ten, ""
    if duong is None:
        co_dp = next(((m, p) for m in du_phong for p in [_co_san(m)] if p), None)
        mang = _co_mang_hf()
        loi_tai = "không có mạng tới huggingface.co"
        if mang:
            duong, loi_tai = _tai_model(ten, du_an, bool(co_dp), tien_do)
        if duong is None and co_dp:
            that, duong = co_dp
            ly_do = f"dùng {that} vì chưa có {ten} ({loi_tai})"
            chung.log(du_an, f"Máy: {ly_do}")
        elif duong is None:
            mb = MODEL_BIET.get(ten, (None, 0))[1]
            raise RuntimeError(f"không nạp được Whisper: chưa có model nhận dạng giọng nói {ten}" + (f" (~{mb} MB)" if mb else "")
                               + f" trên máy và {loi_tai}. Kết nối mạng rồi chạy lại (máy tự tải, có tiến độ trong nhật ký), "
                               "hoặc chạy lại bộ cài để tải sẵn model.")

    def _tao(p, tb_):
        ct_ = cfg.get("compute_cuda", "int8_float16") if tb_ == "cuda" else cfg.get("compute", "int8")
        return WhisperModel(p, device=tb_, compute_type=ct_, cpu_threads=luong, local_files_only=True)
    dau_ten, dau_duong = that, duong

    def _ung_vien():
        """model định nạp trước, rồi (T3-03 vòng 2) các model KHÁC đã có đủ tệp trên máy theo DU_PHONG — tệp model hỏng/tải dở
        không làm hỏng hẳn bước đọc khi máy còn model khác"""
        yield dau_ten, dau_duong
        for m in DU_PHONG:
            if m not in (ten, dau_ten):
                p = _co_san(m)
                if p:
                    yield m, p
    _MODEL, loi_nap = None, []
    for m_ten, m_duong in _ung_vien():
        loi = None
        try:
            _MODEL = _tao(m_duong, tb)
        except Exception as ex:
            loi = ex
        if loi is not None and tb == "cuda":
            _nho_loi_cuda(du_an, loi)                          # F-17: CUDA lỗi → CPU (cả các ứng viên sau)
            tb, loi = "cpu", None
            try:
                _MODEL = _tao(m_duong, "cpu")
            except Exception as ex:
                loi = ex
        if loi is not None:
            loi_nap.append(f"{m_ten}: {type(loi).__name__}: {str(loi)[:200]}")
            chung.log(du_an, f"Máy: không nạp được Whisper {m_ten} ({type(loi).__name__}: {str(loi)[:200]}) — tệp model có thể hỏng "
                             f"hoặc tải dở ({m_duong}) → thử model khác có sẵn trên máy")
            continue
        if m_ten != dau_ten:
            ly_do = (f"dùng {m_ten} vì chưa có {ten} và {dau_ten} trên máy không nạp được" if dau_ten != ten
                     else f"dùng {m_ten} vì {ten} trên máy không nạp được (tệp hỏng/tải dở)")
            chung.log(du_an, f"Máy: {ly_do}")
        that = m_ten
        break
    if _MODEL is None:
        raise RuntimeError(f"không nạp được Whisper ({'; '.join(loi_nap)}). Tệp model trên máy có thể hỏng hoặc tải dở — xoá thư mục "
                           f"{dau_duong} rồi chạy lại (máy tự tải lại khi có mạng, có tiến độ trong nhật ký), hoặc chạy lại bộ cài.")
    _MODEL_INFO.clear()
    _MODEL_INFO.update(yeu_cau=ten, ten=that, thiet_bi=tb, ly_do=ly_do)
    TRANG_NAP.update(giai_doan="", mb=0.0, tong_mb=0.0)
    return _MODEL


def _nho_loi_cuda(du_an, ex):
    """Whisper trên CUDA lỗi (nạp hoặc giữa chừng: thiếu DLL, hết VRAM, driver) → nhớ whisper_cuda_loi có thời hạn (1–24 h, như ort_loi), báo nhật ký"""
    chung.log(du_an, f"Máy: Whisper trên card NVIDIA lỗi ({type(ex).__name__}: {str(ex)[:200]}) → chuyển CPU (nhớ có thời hạn, tự thử lại sau)")
    try:
        chung.nho_loi_phan_cung("whisper_cuda_loi", "cuda", f"{type(ex).__name__}: {ex}")
    except Exception as ex2:
        chung.log(du_an, f"lời: không ghi được whisper_cuda_loi vào phan-cung.json ({ex2})")


def _co_mang_hf():
    """có phân giải được huggingface.co trong 4 s không (getaddrinfo không nghe setdefaulttimeout → chạy trong luồng riêng)"""
    import socket, threading
    kq = []

    def _thu():
        try:
            socket.getaddrinfo("huggingface.co", 443)
            kq.append(True)
        except OSError:
            kq.append(False)
    t = threading.Thread(target=_thu, daemon=True)
    t.start()
    t.join(4.0)
    return bool(kq and kq[0])


def _tim_dem(tu):
    """→ [[a,b,"ừm"]] từ danh sách từ (đã có w,a,b)"""
    dem, bo = [], set()
    s = [_sach(t["w"]) for t in tu]
    for i in range(len(tu) - 1):
        if (s[i], s[i + 1]) in CUM_DEM and i not in bo and (i + 1) not in bo:
            dem.append([tu[i]["a"], tu[i + 1]["b"], s[i] + " " + s[i + 1]])
            bo.update((i, i + 1))
    for i, t in enumerate(tu):
        if i in bo:
            continue
        if s[i] in TU_DEM:
            dem.append([t["a"], t["b"], s[i]])
    dem.sort()
    return dem


# ── LƯỢT HAI: nghe lại CHỈ các đoạn nghi ngờ (Whisper hay bỏ/gộp "ờ…, à…, ừm") ────────────────────────────────────
# Tham số DÒ (không phải gu) — cắt hay không do cat.NHIP quyết.
LUOT2_PROMPT = "Ờ… thì là, ừm, kiểu như là… à, mình nói ờ, ừ, ờm vậy đó."   # câu tự nhiên (danh sách "ờ, ờ" dễ gây lặp)
LUOT2_KHONG_CHU = 0.25   # có tiếng mà không chữ từ ngần này (s) → nghi
LUOT2_DAI = 2.5          # từ dài hơn n × trung vị độ dài từ → nghi
LUOT2_MEP = 0.15         # mép đầu/cuối của từ dính khoảng lặng (s) → nghi
LUOT2_DEM = 0.1          # đệm hai bên mỗi đoạn cắt tiếng (s)
LUOT2_DEM_NGAN = 0.15    # "ờ" lượt hai ngắn hơn ngần này (s) không tin (thường là âm cuối "m/n" của từ trước nghe thành "ờm")
LUOT2_KE = 0.15          # từ sát vùng "không chữ" trong ngần này (s) = từ bên cạnh (lượt hai nghe lọt mép nó → không tính chữ thật)
LUOT2_CACH = 0.3         # lặng chèn giữa các đoạn khi ghép thành khối (s)
LUOT2_KHOI = 15.0        # khối ghép ≤ ngần này (s) → 1 lần transcribe; hết ngân sách → khối sau (ưu tiên thấp) bỏ qua
LUOT2_NGAN_SACH = 0.15   # lượt hai ≤ 15 % thời gian lượt một (hết ngân sách → khối ưu tiên thấp bỏ qua)
LUOT2_DB_THAP = 10.0     # đuôi từ "thấp năng lượng" khi trung bình dB kém đầu từ ≥ ngần này
TU_KEO = TU_NGAN | {"nhu"}   # từ đệm "có chữ" hay bị kéo dài (khong_dau): thì/là/cái/kiểu (như)/nó/mà/rồi…


def _khong_dau_sach(w):
    return chung.khong_dau(_sach(w))


def _nang_luong(x, sr, cua_so=0.02):
    """→ (dB theo khung 20 ms, cua_so)"""
    n = int(sr * cua_so)
    m = len(x) // n
    if m == 0:
        return np.zeros(0, np.float32), cua_so
    rms = np.sqrt((x[: m * n].reshape(m, n) ** 2).mean(axis=1) + 1e-12)
    return 20 * np.log10(rms + 1e-9), cua_so


def _db_tb(db, cs, a, b):
    i, j = int(a / cs), int(np.ceil(b / cs))
    if j <= i or i >= len(db):
        return -120.0
    return float(np.mean(db[i:min(j, len(db))]))


def _trung_vi(tu):
    d = sorted(float(t["b"]) - float(t["a"]) for t in tu)
    return d[len(d) // 2] if d else 0.2


def _doan_nghi(tu, lang, dur):
    """→ [{a,b (vùng nghi), sa,sb (đoạn cắt tiếng), ly_do, i (chỉ số từ | None), ke (chữ từ bên cạnh), uu}]"""
    tv = _trung_vi(tu)
    ra = []
    for a, b in _manh_khong_chu(tu, lang, dur, LUOT2_KHONG_CHU):
        # chữ của từ sát hai bên: lượt hai hay nghe lọt mép từ bên cạnh (hoặc kéo dài nó) vào vùng → không tính là "chữ thật".
        # KHÔNG ghép cả từ bên cạnh vào đoạn nghe: có ngữ cảnh, Whisper lại "chuẩn hoá" bỏ ờ/à (đã thử: "cái… ờm" → "cái… mình").
        ke = {_sach(t["w"]) for t in tu if a - LUOT2_KE <= float(t["b"]) <= a + 0.02 or b - 0.02 <= float(t["a"]) <= b + LUOT2_KE}
        ra.append({"a": a, "b": b, "sa": a, "sb": b, "ly_do": "khong_chu", "i": None, "ke": ke, "uu": 0})
    dau_lang = [la for la, lb in lang]
    cuoi_lang = [lb for la, lb in lang]
    for i, t in enumerate(tu):
        a, b = float(t["a"]), float(t["b"])
        if _sach(t["w"]) in TU_DEM:
            continue                                          # đã là từ đệm
        g = {"i": i, "sa": a, "sb": b}                        # nghe CẢ từ để Whisper nhận ra chính nó + phần "ờ" dính
        if b - a > LUOT2_DAI * tv:
            ra.append(dict(g, a=a, b=b, ly_do="dai", uu=1))
            continue
        if b - a < 2 * LUOT2_MEP:
            continue                                          # từ ngắn: mép ≈ cả từ, nghe lại chỉ ra chính nó
        if any(abs(la - b) <= 0.08 for la in dau_lang):      # dính lặng phía sau ("là-ờờ…" rồi ngừng)
            ra.append(dict(g, a=b - LUOT2_MEP, b=b, ly_do="mep_cuoi", uu=2))
        if any(abs(lb - a) <= 0.08 for lb in cuoi_lang):     # dính lặng phía trước ("ờờ-thì…" sau khi ngừng)
            ra.append(dict(g, a=a, b=a + LUOT2_MEP, ly_do="mep_dau", uu=3))
    for d in ra:
        d["sa"], d["sb"] = round(max(0.0, d["sa"] - LUOT2_DEM), 3), round(min(dur, d["sb"] + LUOT2_DEM), 3)
    return ra


def _khoi_ghep(doan, toi_da=None):
    """gộp đoạn cắt tiếng chồng nhau → nhóm; xếp nhóm theo ưu tiên vào khối ≤ LUOT2_KHOI s (khối đầu = quan trọng nhất)"""
    nhom = []
    for d in sorted(doan, key=lambda d: d["sa"]):
        if nhom and d["sa"] <= nhom[-1]["sb"]:
            g = nhom[-1]
            g["sb"] = max(g["sb"], d["sb"]); g["ds"].append(d); g["uu"] = min(g["uu"], d["uu"])
        else:
            nhom.append({"sa": d["sa"], "sb": d["sb"], "ds": [d], "uu": d["uu"]})
    toi_da = toi_da or LUOT2_KHOI
    khoi, cur, dai = [], [], LUOT2_CACH
    for g in sorted(nhom, key=lambda g: (g["uu"], g["sa"])):
        l = g["sb"] - g["sa"] + LUOT2_CACH
        if cur and dai + l > toi_da:
            khoi.append(sorted(cur, key=lambda g: g["sa"])); cur, dai = [], LUOT2_CACH
        cur.append(g); dai += l
    if cur:
        khoi.append(sorted(cur, key=lambda g: g["sa"]))
    return khoi


def _transcribe_ngan(model, am, ngon_ngu):
    """transcribe một khối ≤ 30 s; encoder chạy đúng độ dài khối thay vì đệm 3000 khung (khối ~15 s nhanh ≈ 2×).
    Đã thử mỗi đoạn một mẫu batch (encoder 1–2 s): ra rác ("Kat", "Mr", "A..!!!") → cần khối đủ dài."""
    import faster_whisper.transcribe as fwt
    goc = fwt.pad_or_trim
    khung = int(np.ceil(len(am) / 16000 * 100)) + 4
    khung += khung % 2
    if khung < 3000:
        fwt.pad_or_trim = lambda arr, length=3000, **k: goc(arr, min(length, khung), **k)
    try:
        seg_iter, _ = model.transcribe(
            am, language=ngon_ngu, beam_size=1, vad_filter=False, initial_prompt=LUOT2_PROMPT, word_timestamps=True,
            condition_on_previous_text=False, temperature=0.0, no_speech_threshold=None, log_prob_threshold=None,
            compression_ratio_threshold=None, no_repeat_ngram_size=3,
            max_new_tokens=int(len(am) / 16000 * 12) + 8)        # chặn vòng lặp ảo giác tốn thời gian giải mã
        return list(seg_iter)
    finally:
        fwt.pad_or_trim = goc


def _nghe_khoi(model, x, sr, khoi, ngon_ngu):
    """ghép các nhóm của khối (chèn lặng) → 1 lần transcribe → [(nhom, [(w, a_goc, b_goc, p)] | None nếu ảo giác lặp)]"""
    cach = np.zeros(int(sr * LUOT2_CACH), np.float32)
    phan, bang, t = [cach], [], LUOT2_CACH
    for g in khoi:
        s = x[int(g["sa"] * sr):int(g["sb"] * sr)]
        bang.append((t, t + len(s) / sr, g))
        phan += [s, cach]
        t += len(s) / sr + LUOT2_CACH
    segs = _transcribe_ngan(model, np.concatenate(phan).astype(np.float32), ngon_ngu)
    tat_ca = [_sach(w.word) for sg in segs for w in (sg.words or [])]
    lap = max((sum(1 for _ in k) for _, k in itertools.groupby(w for w in tat_ca if w)), default=0)
    if lap >= 4 or len(tat_ca) > t / 0.1:                    # "ờ, ờ, ờ…" — prompt gây vòng lặp → bỏ cả khối
        return [(g, None) for _, _, g in bang]
    ra = {id(g): [] for _, _, g in bang}
    for sg in segs:
        for w in (sg.words or []):
            s = chung.NFC((w.word or "").strip())
            if not s:
                continue
            wa, wb = float(w.start), float(w.end)
            giua = (wa + wb) / 2
            for t0, t1, g in bang:
                if t0 - LUOT2_CACH / 2 <= giua < t1 + LUOT2_CACH / 2:
                    a = g["sa"] + max(0.0, wa - t0)
                    b = g["sa"] + min(t1 - t0, wb - t0)
                    if b > a:
                        ra[id(g)].append((s, round(a, 3), round(b, 3), round(float(w.probability or 0), 3)))
                    break
    return [(g, ra[id(g)]) for _, _, g in bang]


def _tru_chu(lo, hi, chu, le=0.02):
    """thu hẹp [lo,hi] để không đè lên chữ thật lượt hai (chữ nằm bên trái → đẩy lo, bên phải → kéo hi)"""
    giua = (lo + hi) / 2
    for c in chu:
        if c[2] <= lo or c[1] >= hi:
            continue
        if (c[1] + c[2]) / 2 <= giua:
            lo = max(lo, c[2] + le)
        else:
            hi = min(hi, c[1] - le)
    return lo, hi


def _la_dem(chu):
    """[(w,a,b,p)] → [(a,b,nhãn)] các từ/cụm đệm"""
    s = [_sach(c[0]) for c in chu]
    ra, bo = [], set()
    for i in range(len(chu) - 1):
        if (s[i], s[i + 1]) in CUM_DEM:
            ra.append((chu[i][1], chu[i + 1][2], s[i] + " " + s[i + 1])); bo.update((i, i + 1))
    for i, c in enumerate(chu):
        if i not in bo and s[i] in TU_DEM:
            ra.append((c[1], c[2], s[i]))
    return ra


def _keo_dai(t, chu, db, cs, tv):
    """đuôi từ đệm "có chữ" kéo dài → [a,b,"keo_dai <từ>"] | None. Giữ đầu từ 1.5 × trung vị (hoặc tới mốc kết thúc
    lượt hai nếu sớm hơn). Cắt khi đuôi thấp năng lượng, hoặc lượt hai nghe lại mà không ra chữ khác trong đuôi."""
    a, b = float(t["a"]), float(t["b"])
    goc = _sach(t["w"])
    giu = a + 1.5 * tv
    khac = False
    if chu is not None:
        cung = [c for c in chu if _sach(c[0]) == goc and a - 0.1 <= c[1] < b]
        if cung and cung[0][1] > a + tv:
            return None                                       # lượt hai: từ thật bắt đầu muộn (mốc lượt một sớm) → không cắt
        khac = any(_sach(c[0]) not in TU_DEM and _sach(c[0]) != goc and giu < (c[1] + c[2]) / 2 <= b + 0.05 for c in chu)
        if cung and not khac:
            giu = max(a + tv, min(giu, cung[0][2]))
    if b - giu < 0.15:
        return None
    thap = _db_tb(db, cs, giu, b) <= _db_tb(db, cs, a, giu) - LUOT2_DB_THAP
    if thap or (chu is not None and not khac):
        return [round(giu, 3), round(b, 3), "keo_dai " + goc]
    return None


def luot_hai(model, x, sr, tu, lang, dur, ngon_ngu="vi", ngan_sach=None, toc_do=None):
    """nghe lại các đoạn nghi ngờ (ghép thành ít khối có chèn lặng, mỗi khối 1 lần transcribe, encoder ngắn) →
    (dem [[a,b,nhãn]], bo_dem [[a,b]] (vùng "không chữ" mà lượt hai nghe ra chữ thật → KHÔNG phải đệm),
    chi_tiet {"doan": [[a,b,ly_do,"chữ@a-b …",ket_luan]], "giay", "khoi", "da_nghe", "bo_qua"}). Không đổi `tu`.
    ngan_sach: giây tối đa; toc_do: giây máy / giây tiếng của lượt một → cỡ khối vừa ngân sách, khối sau ước vượt thì bỏ."""
    t0 = time.time()
    doan = _doan_nghi(tu, lang, dur)
    toi_da = max(3.0, min(LUOT2_KHOI, ngan_sach / (1.2 * toc_do))) if ngan_sach and toc_do else None
    khoi = _khoi_ghep(doan, toi_da) if doan else []
    db, cs = _nang_luong(x, sr)
    tv = _trung_vi(tu)
    dem, bo_dem, ct, nghe, da_nghe, ao_giac = [], [], [], {}, 0, 0
    da_tieng = 0.0
    for k in khoi:
        tieng = sum(g["sb"] - g["sa"] + LUOT2_CACH for g in k)
        if da_nghe and ngan_sach is not None and time.time() - t0 + (time.time() - t0) / da_tieng * tieng > ngan_sach:
            break                                             # ước khối này làm vượt ngân sách → bỏ (cả các khối ưu tiên thấp hơn)
        da_tieng += tieng
        for g, chu in _nghe_khoi(model, x, sr, k, ngon_ngu):
            if chu is None:
                ao_giac += 1
                continue
            for d in g["ds"]:
                nghe[id(d)] = [c for c in chu if d["sa"] <= (c[1] + c[2]) / 2 <= d["sb"]]
        da_nghe += 1
    for d in doan:
        a, b = d["a"], d["b"]
        chu = nghe.get(id(d))
        ket, that = None, []
        if chu is None:                                       # chưa nghe lại (hết ngân sách/ảo giác): chỉ xét từ kéo dài theo năng lượng
            if d["ly_do"] == "dai" and _khong_dau_sach(tu[d["i"]]["w"]) in TU_KEO:
                ket = _keo_dai(tu[d["i"]], None, db, cs, tv)
        elif d["ly_do"] == "khong_chu":
            trong = [c for c in chu if a + 0.03 <= (c[1] + c[2]) / 2 <= b - 0.03]
            that = [c for c in trong if _sach(c[0]) and _sach(c[0]) not in TU_DEM and _sach(c[0]) not in d["ke"]]
            if that:
                bo_dem.append([a, b])                          # nghe ra chữ thật (lượt một bỏ sót) → không phải đệm
            else:
                lo, hi = _tru_chu(a, b, [c for c in chu if _sach(c[0]) in d["ke"]])   # phần từ bên cạnh "kéo" sang
                if lo > a + 0.02:
                    bo_dem.append([a, lo])
                if hi < b - 0.02:
                    bo_dem.append([hi, b])
                dm = _la_dem(trong)
                rong_ = not any(_sach(c[0]) for c in chu)      # "rỗng" chỉ khi cả đoạn không ra chữ nào (lọt mép từ bên cạnh → mơ hồ, không cắt)
                if hi - lo >= LUOT2_DEM_NGAN and (dm or rong_):
                    ket = [lo, hi, (dm[0][2] + " (lượt 2)") if dm else "ờ (có tiếng, lượt 2 rỗng)"]
        else:
            t = tu[d["i"]]
            ta, tb = float(t["a"]), float(t["b"])
            goc = _sach(t["w"])
            nghe_dung = bool(goc) and any(_sach(c[0]) == goc for c in chu)   # lượt hai nghe lại đúng từ gốc → mốc đáng tin
            that = [c for c in chu if _sach(c[0]) and _sach(c[0]) not in TU_DEM]
            kets = []
            for m in _la_dem(chu):
                if not (a - 0.05 <= (m[0] + m[1]) / 2 <= b + 0.05):
                    continue
                if not nghe_dung and m[1] - m[0] < 0.2:       # không khớp từ gốc → chỉ tin "ờ" đủ dài
                    continue
                lo, hi = _tru_chu(max(m[0], ta), min(m[1], tb), that)
                if hi - lo >= LUOT2_DEM_NGAN:
                    kets.append([lo, hi, m[2] + " (dính, lượt 2)"])
            ket = kets or None
            if ket is None and d["ly_do"] == "dai" and _khong_dau_sach(t["w"]) in TU_KEO:
                ket = _keo_dai(t, chu, db, cs, tv)
        kets = [k for k in ((ket if isinstance(ket[0], list) else [ket]) if ket else []) if k[1] - k[0] >= 0.08]
        dem += [[round(k[0], 3), round(k[1], 3), k[2]] for k in kets]
        ct.append([round(a, 3), round(b, 3), d["ly_do"],
                   " ".join(f"{c[0]}@{c[1]:.2f}-{c[2]:.2f}" for c in chu) if chu is not None else None,
                   "; ".join(f"{k[2]} {k[0]:.2f}-{k[1]:.2f}" for k in kets) if kets
                   else ("chữ thật" if that and d["ly_do"] == "khong_chu" else "-")])
    return dem, bo_dem, {"doan": ct, "giay": round(time.time() - t0, 2), "khoi": len(khoi), "da_nghe": da_nghe,
                         "ao_giac": ao_giac, "bo_qua": sum(1 for d in doan if id(d) not in nghe)}


def _cache_dung(cu, h, ten_model, cfg, yeu_cau="vi"):
    """loi.json cũ dùng lại được: cùng băm âm + PHIEN + ngôn ngữ yêu cầu (1.2.23 F-15: `ngon_ngu_yeu_cau`; tệp ≤ 1.2.22 không có = đã ép
    "vi"), và (cùng model yêu cầu — hoặc 1.2.23 T3-03: khách không ghim model và model đã dùng tốt ngang/hơn model yêu cầu → hạng máy
    đổi C↔D sau khi đo lại không bắt nhận dạng lại)"""
    if not isinstance(cu, dict) or not cu or cu.get("bam") != h or cu.get("phien") != PHIEN:
        return False
    if (cu.get("ngon_ngu_yeu_cau") or "vi") != yeu_cau:
        return False
    if cu.get("model") == ten_model:
        return True
    if cfg.get("model"):
        return False
    b_cu = _bac(cu.get("model_that") or cu.get("model"))
    return b_cu >= 0 and b_cu >= _bac(ten_model)


def nhan(du_an, am16, ngon_ngu="vi"):
    """→ đường doc/loi.json. Ưu tiên daemon giữ model trong RAM (doc/loi_daemon.py — bỏ ~45 s nạp model mỗi việc);
    daemon bận / không có / tắt (V3_LOI_TAI_CHO=1) → nhận dạng tại chỗ.
    1.2.23 (F-15): ngon_ngu = mã Whisper ("vi" mặc định, "en", "ja"…) | None/"auto" = Whisper tự nhận. loi.json ghi `ngon_ngu_yeu_cau`
    (mã yêu cầu | "auto") và `ngon_ngu` (ngôn ngữ đã nhận: mã yêu cầu, hoặc Whisper nhận ra khi auto). Bộ nhớ đệm khoá theo cả ngôn ngữ."""
    yc, _ = chuan_ngon_ngu(ngon_ngu)
    cfg = chung.cau_hinh().get("whisper", {})
    ra_p = os.path.join(du_an, "doc", "loi.json")
    ten_model = _chuan_ten(cfg.get("model") or chung.hang_may(ha_luong=False)["whisper"])
    if am16 and os.path.isfile(am16):
        h = chung.bam(am16)
        if _cache_dung(chung.doc_json(ra_p), h, ten_model, cfg, yc):
            chung.log(du_an, "lời: dùng cache loi.json")
            return ra_p
        r = None
        try:
            from doc import loi_daemon as _LD
            r = _LD.goi(du_an, am16, ngon_ngu)
        except Exception as ex:
            chung.log(du_an, f"lời: daemon không dùng được ({type(ex).__name__}: {ex}) → tại chỗ")
        if r == "ok" and os.path.isfile(ra_p):
            return ra_p
        if r == "ban":
            chung.log(du_an, "lời: daemon đang bận việc khác (RAM đủ cho thêm một model) → nhận dạng tại chỗ")
    return _nhan_tai_cho(du_an, am16, ngon_ngu)


DANG_DO_GHI = 30.0       # T3-06: fsync điểm dừng ít nhất mỗi ngần này giây (mỗi đoạn vẫn ghi + flush ngay)


def _p_dang(du_an):
    return os.path.join(du_an, "doc", "loi.dang.jsonl")


def _la_so(v):
    """số thật hữu hạn (không phải bool / NaN / vô cực)"""
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _doan_hop_le(x, het_truoc):
    """T3-06 vòng 3: một dòng đoạn của điểm dừng đúng dạng {"txt": str, "ws": [{"w": str, "a": số, "b": số, …}], "het": số ≥ het trước}"""
    if not isinstance(x, dict) or not isinstance(x.get("txt"), str) or not _la_so(x.get("het")):
        return False
    if x["het"] < 0 or x["het"] + 1e-6 < het_truoc:
        return False
    ws = x.get("ws")
    if not isinstance(ws, list):
        return False
    for w in ws:
        if not (isinstance(w, dict) and isinstance(w.get("w"), str) and _la_so(w.get("a")) and _la_so(w.get("b"))):
            return False
    nn = x.get("nn")
    return nn is None or isinstance(nn, str)


def _doc_dang(p, dau, bao=None):
    """T3-06: đoạn đã nhận dạng của lần trước (cùng băm âm/model/phiên/ngôn ngữ/tham số) → [{"txt","ws","het"}]; khác/hỏng → [].
    Vòng 3 (kiểm đối nghịch vòng 2): KHÔNG BAO GIỜ ném lỗi — đọc BYTES rồi giải mã TỪNG dòng (dòng cuối cắt giữa một chữ tiếng Việt
    nhiều byte lúc mất điện trước đây làm f.read() ném UnicodeDecodeError → bước đọc hỏng vĩnh viễn); dòng đầu phải là object;
    mỗi đoạn kiểm kiểu (txt/ws/het, mốc không lùi). Dòng hỏng đầu tiên → dừng ở đó (như nửa dòng). `bao(câu)` (tuỳ) nhận lý do
    khi điểm dừng có mà không dùng được → nơi gọi ghi nhật ký «điểm dừng hỏng → nhận dạng lại từ 0»."""
    import json as _j

    def _b(cau):
        if bao:
            try:
                bao(cau)
            except Exception:
                pass
    try:
        with open(p, "rb") as f:
            tho = f.read()
    except FileNotFoundError:
        return []
    except OSError as ex:
        _b(f"không đọc được điểm dừng ({ex})")
        return []
    if not tho:
        return []
    dong = tho.split(b"\n")
    try:
        h = _j.loads(dong[0].decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as ex:
        _b(f"dòng đầu điểm dừng hỏng ({type(ex).__name__})")
        return []
    if not isinstance(h, dict):
        _b(f"dòng đầu điểm dừng không phải object ({type(h).__name__})")
        return []
    if any(h.get(k) != v for k, v in dau.items()):
        return []                                              # điểm dừng của âm/model/tham số khác — bình thường, không phải hỏng
    ra, het_truoc = [], 0.0
    for i, d in enumerate(dong[1:], 1):
        if not d.strip():
            continue
        try:
            x = _j.loads(d.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            if any(z.strip() for z in dong[i + 1:]):
                _b(f"dòng {i + 1} của điểm dừng hỏng — dùng {len(ra)} đoạn trước nó")
            break                                              # dòng cuối ghi dở lúc mất điện (kể cả cắt giữa ký tự nhiều byte) → bỏ từ đó
        if not _doan_hop_le(x, het_truoc):
            _b(f"dòng {i + 1} của điểm dừng sai dạng — dùng {len(ra)} đoạn trước nó")
            break
        het_truoc = float(x["het"])
        ra.append(x)
    return ra


def _ghi_lai_dang(p, dau, doan):
    """T3-06 vòng 2: ghi LẠI điểm dừng = dòng đầu + các đoạn hợp lệ (qua .tmp + fsync + os.replace) trước khi mở chế độ nối.
    Lần trước mất điện để lại nửa dòng cuối → nếu cứ nối sau nó, nửa dòng nằm lại GIỮA tệp, lần đọc sau dừng ở đó và mất mọi đoạn
    ghi sau → mỗi lần gián đoạn lại làm từ mốc cũ (vòng lặp không bao giờ xong)."""
    import json as _j
    tam = p + ".tmp"
    with open(tam, "w", encoding="utf-8", newline="\n") as f:
        f.write(_j.dumps(dau, ensure_ascii=False) + "\n")
        for d in doan:
            f.write(_j.dumps(d, ensure_ascii=False) + "\n")
        f.flush()
        os.fsync(f.fileno())
    os.replace(tam, p)


def _nhan_tai_cho(du_an, am16, ngon_ngu="vi", tien_do=None, huy=None):
    """→ đường doc/loi.json {"tu","cau","lang","dem","model","model_that","thiet_bi","dur"}; cache theo băm am16.
    1.2.23: tien_do(giai_doan, da, tong) (tuỳ — daemon gửi nhịp); huy() đúng → dừng giữa hai đoạn, ném LoiHuy (T3-05).
    T3-06: mỗi đoạn Whisper ghi nối vào doc/loi.dang.jsonl; chạy lại cùng âm/model → đọc lại, nhận dạng TIẾP từ mốc cuối (không từ 0).
    F-16: câu ảo giác lặp ≥ 3 lần bị bỏ khỏi CẢ `cau` lẫn `tu` (trước: chỉ `cau`, phụ đề vẫn hiện). F-17: CUDA lỗi giữa chừng → CPU, làm tiếp.
    F-15: ngon_ngu (mã | None/"auto" = tự nhận) → Whisper; từ đệm + lượt hai tiếng Việt chỉ khi lời là "vi"."""
    import json as _j
    yc, nn_whisper = chuan_ngon_ngu(ngon_ngu)
    cfg = chung.cau_hinh().get("whisper", {})
    ra_p = os.path.join(du_an, "doc", "loi.json")
    ten_model = _chuan_ten(cfg.get("model") or chung.hang_may(ha_luong=False)["whisper"])
    rong = {"tu": [], "cau": [], "lang": [], "dem": [], "model": ten_model, "dur": 0.0, "bam": None,
            "ngon_ngu_yeu_cau": yc, "ngon_ngu": nn_whisper}
    if not am16 or not os.path.isfile(am16):
        chung.log(du_an, "lời: nguồn không có tiếng → loi.json rỗng")
        chung.ghi_json(ra_p, rong)
        return ra_p
    h = chung.bam(am16)
    if _cache_dung(chung.doc_json(ra_p), h, ten_model, cfg, yc):
        chung.log(du_an, "lời: dùng cache loi.json")
        return ra_p
    lang, dur, co_tieng = do_lang(am16)
    rong.update(lang=lang, dur=round(dur, 3), bam=h)
    if not co_tieng:
        chung.log(du_an, "lời: âm quá yếu/không có tiếng nói → loi.json rỗng")
        chung.ghi_json(ra_p, rong)
        return ra_p

    def _bao(gd, da, tong):
        if tien_do:
            try:
                tien_do(gd, da, tong)
            except Exception:
                pass
    t0 = time.time()
    _bao("nap", 0.0, 0.0)
    model = _nap_model(cfg, du_an, tien_do)
    t_nap = time.time() - t0
    that = _MODEL_INFO.get("ten") or ten_model
    chung.log(du_an, f"lời: nạp Whisper {that} [{_MODEL_INFO.get('thiet_bi', 'cpu')}] {t_nap:.1f}s, đang nhận dạng {dur:.0f}s…")
    x, sr = _wav(am16)          # đưa mảng float32 16k thẳng vào (tránh PyAV; av 19 không hợp faster-whisper 1.2)
    if sr != 16000:
        raise RuntimeError(f"am16 phải 16 kHz, đang {sr}")
    beam, vad = int(cfg.get("beam", 1)), bool(cfg.get("vad", True))
    p_dang = _p_dang(du_an)
    dau = {"loai": "dau", "bam": h, "model": that, "phien": PHIEN, "ngon_ngu": nn_whisper, "beam": beam, "vad": vad}
    doan = _doc_dang(p_dang, dau, bao=lambda c: chung.log(
        du_an, f"lời: điểm dừng {os.path.basename(p_dang)} hỏng: {c} → ghi lại sạch, nhận dạng tiếp từ phần dùng được (không có thì từ 0)"))
    # [{"txt","ws","het"}] — giây tuyệt đối; T3-06 vòng 3: tệp hỏng không còn làm bước đọc hỏng vĩnh viễn
    if doan:
        chung.log(du_an, f"lời: tiếp tục nhận dạng từ {doan[-1]['het']:.0f}/{dur:.0f} s (điểm dừng lần trước, {len(doan)} đoạn đã có)")
    f_dang = None

    def _mo_dang():
        """(mở lại) điểm dừng: ghi lại sạch dòng đầu + đoạn đã có (bỏ nửa dòng hỏng của lần mất điện trước), rồi mở chế độ nối"""
        nonlocal f_dang
        if f_dang is not None:
            try:
                f_dang.close()
            except OSError:
                pass
            f_dang = None
        try:
            _ghi_lai_dang(p_dang, dau, doan)
            f_dang = open(p_dang, "a", encoding="utf-8", newline="\n")
        except OSError as ex:
            chung.log(du_an, f"lời: không ghi được điểm dừng {os.path.basename(p_dang)} ({ex}) — vẫn nhận dạng, chỉ là không làm tiếp được nếu bị ngắt")
            f_dang = None
    _mo_dang()
    t_fsync = time.time()

    def _chay_tu(model, moc):
        """nhận dạng x từ giây `moc` tới hết → ghi từng đoạn vào doan + loi.dang.jsonl"""
        nonlocal t_fsync, f_dang
        x_ = x[int(moc * sr):] if moc > 0 else x
        if len(x_) < int(0.3 * sr):
            return
        seg_iter, info = model.transcribe(
            x_, language=nn_whisper, beam_size=beam, vad_filter=vad,
            vad_parameters={"min_silence_duration_ms": 400, "speech_pad_ms": 200},
            word_timestamps=True, condition_on_previous_text=False, temperature=0.0,
            no_speech_threshold=0.6, log_prob_threshold=-1.0, compression_ratio_threshold=2.4)
        nn_lan = nn_whisper or _ma_nhan(info)                # F-15: auto → ngôn ngữ Whisper nhận ra (ghi theo từng đoạn để làm tiếp vẫn biết)
        cuoi = next((d["ws"][-1]["b"] for d in reversed(doan) if d["ws"]), -1.0)
        t_bao = time.time()
        for sg in seg_iter:
            if huy and huy():
                raise LoiHuy(f"nhận dạng lời bị huỷ ở {moc + float(getattr(sg, 'start', 0) or 0):.0f}/{dur:.0f} s (điểm dừng đã lưu)")
            het = round(moc + float(getattr(sg, "end", 0) or 0), 3)
            _bao("nhan", het, dur)
            if time.time() - t_bao > 60:            # 1.2.19: tiến độ mỗi phút (video dài trên CPU yếu nhận dạng > 45 phút) → watchdog không coi là treo
                chung.log(du_an, f"lời: đã nhận {het:.0f}/{dur:.0f} s…")
                t_bao = time.time()
            txt = chung.NFC((sg.text or "").strip())
            ws = []
            for w in (sg.words or []):
                s = chung.NFC((w.word or "").strip())
                if not s:
                    continue
                a, b = moc + float(w.start), moc + float(w.end)
                if a < cuoi:          # chống trùng thời gian giữa các đoạn
                    a = cuoi
                if b <= a:
                    b = a + 0.05
                cuoi = b
                ws.append({"w": s, "a": round(a, 3), "b": round(b, 3), "p": round(float(w.probability or 0), 3)})
            mot = {"txt": txt, "ws": ws if txt else [], "het": het}
            if nn_whisper is None and nn_lan:
                mot["nn"] = nn_lan
            doan.append(mot)
            if f_dang is not None:
                try:
                    f_dang.write(_j.dumps(mot, ensure_ascii=False) + "\n"); f_dang.flush()
                    if time.time() - t_fsync >= DANG_DO_GHI:
                        os.fsync(f_dang.fileno()); t_fsync = time.time()
                except OSError as ex:
                    chung.log(du_an, f"lời: ghi điểm dừng lỗi ({ex}) — tắt điểm dừng cho lần này")
                    try:
                        f_dang.close()
                    except OSError:
                        pass
                    f_dang = None

    try:
        moc = doan[-1]["het"] if doan else 0.0
        try:
            _chay_tu(model, moc)
        except LoiHuy:
            raise
        except Exception as ex:
            if _MODEL_INFO.get("thiet_bi") != "cuda":
                raise
            _nho_loi_cuda(du_an, ex)                           # F-17: CUDA hỏng giữa chừng → nạp CPU, làm TIẾP từ đoạn cuối đã có
            model = _nap_model(cfg, du_an, tien_do, ep_cpu=True)
            if (_MODEL_INFO.get("ten") or that) != that:
                # model CPU khác model CUDA → làm lại từ 0 bằng model mới; điểm dừng ghi lại với dòng đầu mới (trước: đoạn của model
                # mới nối dưới dòng đầu model cũ, mốc lùi về 0 → lần làm tiếp sau đọc lẫn hai model)
                that = _MODEL_INFO.get("ten")
                dau["model"] = that
                doan.clear()
                _mo_dang()
            _chay_tu(model, doan[-1]["het"] if doan else 0.0)
    finally:
        if f_dang is not None:
            try:
                f_dang.close()
            except OSError:
                pass
    # lọc ảo giác: câu y hệt lặp liên tiếp — từ lần thứ 3 trở đi bị bỏ (giữ 2 lần đầu như 1.2.22); F-16: bỏ CẢ từ của câu bị bỏ (phụ đề dùng `tu`)
    tu, loc, lap, truoc, bo_tu = [], [], 0, None, 0
    bo_vl = 0
    for dn in doan:
        txt, ws = dn["txt"], dn["ws"]
        if not txt or not ws:
            continue
        # 1.4.2 (L02-3): chặn VẬT LÝ (không phải gu): từ có mốc nằm ngoài thời lượng tệp thì không thể có thật → bỏ; mốc vượt đuôi → kẹp.
        # Câu ≥ 6 từ mà tốc độ nói > 9 từ/giây trên đúng khoảng của nó là không thể nói được (clip 0,6 s → câu 15 từ «đừng quên like,
        # share…» kinh điển của Whisper) → bỏ cả câu.
        if dur:
            ws = [dict(w, b=min(w["b"], dur)) for w in ws if w.get("a", 0) < dur - 0.02]
            if not ws:
                bo_vl += len(dn["ws"])
                continue
        if len(ws) >= 6 and len(ws) / max(ws[-1]["b"] - ws[0]["a"], 0.05) > 9:
            bo_vl += len(ws)
            continue
        if truoc is not None and truoc == txt.lower():
            lap += 1
            if lap >= 2:
                bo_tu += len(ws)
                continue
        else:
            lap = 0
        truoc = txt.lower()
        tu.extend(ws)
        loc.append({"a": ws[0]["a"], "b": ws[-1]["b"], "txt": txt})
    if bo_tu:
        chung.log(du_an, f"lời: bỏ {bo_tu} từ của câu ảo giác lặp (≥ 3 lần liên tiếp)")
    if bo_vl:
        chung.log(du_an, f"lời: bỏ {bo_vl} từ không thể có thật (mốc ngoài thời lượng tệp / nói > 9 từ mỗi giây) — ảo giác của bộ nghe")
    _bao("luot2", dur, dur)
    nn_that = nn_whisper or _nn_nhieu_nhat(doan)           # F-15: auto → ngôn ngữ Whisper nhận nhiều nhất (theo số từ)
    viet = _la_viet(nn_that)
    tu = _cat_duoi_theo_lang(tu, lang)
    if viet:
        dem = _tim_dem(tu) + _dem_khong_chu(tu, lang, dur)
    else:
        dem = []
        chung.log(du_an, f"lời: ngôn ngữ `{nn_that or 'chưa rõ'}` (không phải tiếng Việt) → không đánh dấu từ đệm, không lượt hai "
                         "(bộ từ đệm/lượt hai chỉ có cho tiếng Việt)")
    t1 = time.time() - t0
    so_dem1 = len(dem)
    if tu and viet and cfg.get("luot_hai", True):
        try:
            d2, bo2, ct = luot_hai(model, x, sr, tu, lang, dur, "vi", ngan_sach=LUOT2_NGAN_SACH * t1,
                                  toc_do=max(0.05, (t1 - t_nap) / max(dur, 1.0)))
            dem = _tru_vung(dem, bo2) + d2
            rong["luot_hai"] = ct
            chung.log(du_an, f"lời lượt 2: {len(ct['doan'])} đoạn nghi, {ct['da_nghe']}/{ct['khoi']} khối, +{len(d2)} đệm, "
                             f"bác {len(bo2)} — {ct['giay']:.1f}s")
        except Exception as ex:
            chung.log(du_an, f"lời lượt 2 lỗi (bỏ qua lượt hai, lời lượt một vẫn dùng được): {type(ex).__name__}: {ex}")
    dem = _gop_dem(dem)
    tu = _mo_c_theo_dem(tu, dem)
    rong.update(tu=tu, cau=loc, dem=dem, phien=PHIEN, model_that=that, thiet_bi=_MODEL_INFO.get("thiet_bi", "cpu"), ngon_ngu=nn_that)
    if nn_whisper is None:
        chung.log(du_an, f"lời: tự nhận ngôn ngữ → `{nn_that or 'chưa rõ'}`")
    if _MODEL_INFO.get("ly_do"):
        rong["model_ly_do"] = _MODEL_INFO["ly_do"]
    chung.log(du_an, f"lời: {len(tu)} từ, {len(loc)} câu, {len(rong['dem'])} từ đệm (lượt một {so_dem1}), {len(lang)} khoảng lặng — {time.time() - t0:.1f}s")
    chung.ghi_json(ra_p, rong)
    for p_bo in (p_dang, p_dang + ".tmp"):                    # T3-06: xong → bỏ điểm dừng (+ tệp tạm nếu lần ghi lại trước bị ngắt)
        try:
            os.remove(p_bo)
        except FileNotFoundError:
            pass
        except OSError as ex:
            chung.log(du_an, f"lời: không xoá được điểm dừng {os.path.basename(p_bo)} ({ex}) — vô hại, lần sau bỏ qua vì loi.json đã có")
    return ra_p


if __name__ == "__main__":
    print(nhan(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "vi"))
