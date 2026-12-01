# -*- coding: utf-8 -*-
"""1.2.22 — MÉP CẮT theo tiếng thật (vật lý, không phải gu): mép nào còn tiếng nói (cụt chữ) thì dời về chỗ lặng gần nhất,
không lấn vào từ đang giữ. Đo bằng cùng thước với doc/loi.do_lang (RMS cửa sổ 20 ms, ngưỡng lặng = p10 + 10 dB, trần −32 dBFS).

    do = Do(am16)                      # đo một lần cho cả tệp
    giu2, doi = lam_min(giu, tu, do)   # giu: [{src,a,b}] (giây gốc) · tu: từ Whisper [{w,a,b}] · doi: [{mep,tu,den,muc_db}]
    soi = soi_mep(giu, do)             # mỗi mép: mức tiếng tại mép so với ngưỡng lặng (để báo AI / kiểm)
"""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

CUA_SO = 0.02          # RMS 20 ms (như do_lang)
BUOC = 0.005           # đo mỗi 5 ms → mép đặt chính xác tới 5 ms
TIM = 0.2              # tìm chỗ lặng trong ± 200 ms quanh mép (mốc Whisper lệch thường gặp 50–300 ms)
DEM_TU = 0.015         # không đặt mép trong từ đang giữ (đệm 15 ms)
QUANH = 0.01           # mức tại mép = trung bình ± 10 ms
GIAM_TOI_THIEU = 6.0   # không có chỗ lặng: chỉ dời khi điểm mới nhỏ hơn ít nhất 6 dB (nửa biên độ) — kẻo dời vô ích giữa lời liền
LECH_WHISPER = 0.06    # mốc đầu/cuối từ của Whisper lệch được tới chừng này → khe giữa hai từ nới thêm ngần ấy mỗi bên


class Do:
    def __init__(self, am16):
        from doc.loi import _wav
        x, sr = _wav(am16)
        n, h = max(1, int(sr * CUA_SO)), max(1, int(sr * BUOC))
        m = max(0, (len(x) - n) // h + 1)
        if m:                                     # 1.2.22: tổng cộng dồn (RAM ~ cỡ tệp) thay mảng cửa sổ chồng (60 phút âm = ~1,8 GB)
            cs = np.concatenate([[0.0], np.cumsum(x.astype(np.float64) ** 2)])
            dau = h * np.arange(m)
            rms = np.sqrt((cs[dau + n] - cs[dau]) / n + 1e-12)
        else:
            rms = np.zeros(1)
        self.db = 20 * np.log10(rms + 1e-9)
        self.dur = len(x) / float(sr) if sr else 0.0
        p10 = float(np.percentile(self.db, 10)) if len(self.db) else -90.0
        self.nen = p10
        self.nguong = min(-32.0, max(p10 + 10.0, -60.0))

    def _i(self, t):
        return int(round((t - CUA_SO / 2) / BUOC))

    def muc(self, t, r=QUANH):
        a, b = max(0, self._i(t - r)), min(len(self.db), self._i(t + r) + 1)
        return float(self.db[a:b].mean()) if b > a else float(self.nen)

    def t(self, i):
        return i * BUOC + CUA_SO / 2


def _trong_tu(t, khoa):
    return any(a - DEM_TU < t < b + DEM_TU for a, b in khoa)


def _khe(t, moi_tu, mep="a"):
    """vùng được đặt mép quanh t (theo mốc Whisper): t ở khe giữa hai từ → (cuối từ trước, đầu từ sau). t nằm giữa THÂN một từ →
    từ đó thuộc bên nào nhiều hơn thì về bên ấy: mép đầu đoạn giữ (a) mà phần lớn từ ở trước t (bên bỏ) → bỏ trọn từ, về cuối từ;
    ngược lại giữ trọn từ, về đầu từ (mép cuối b đối xứng)."""
    trong = [(a, b) for a, b in moi_tu if a + 0.02 < t < b - 0.02]
    if trong:
        a, b = trong[0]
        moc = b if (t - a) > (b - t) else a        # phần lớn từ nằm trước t → mép về cuối từ (a: bỏ trọn từ · b: giữ trọn từ)
        return moc, moc
    truoc = [b for a, b in moi_tu if b <= t + 0.02]
    sau = [a for a, b in moi_tu if a >= t - 0.02]
    return (max(truoc) if truoc else 0.0), (min(sau) if sau else 1e9)


def tim_lang(t, do, khoa, tim=TIM, gioi=(0.0, None), moi_tu=(), mep="a"):
    """chỗ đặt mép tốt nhất gần t, chỉ trong KHE giữa hai từ (± LECH_WHISPER cho mốc Whisper lệch) — không vượt qua cả một từ
    (kẻo giữ thêm âm tiết của câu bị bỏ). Ưu tiên điểm DƯỚI ngưỡng lặng gần t nhất; không có thì điểm năng lượng thấp nhất;
    không nằm trong từ đang giữ (khoa), không ra ngoài gioi. → giây | None"""
    k0, k1 = _khe(t, moi_tu, mep) if moi_tu else (t - tim, t + tim)
    lo = max(gioi[0], t - tim, k0 - LECH_WHISPER)
    hi = min(gioi[1] if gioi[1] is not None else do.dur, t + tim, k1 + LECH_WHISPER)
    i0, i1 = max(0, do._i(lo)), min(len(do.db) - 1, do._i(hi))
    if i1 <= i0:
        return None
    ung = [(i, float(do.db[i])) for i in range(i0, i1 + 1) if not _trong_tu(do.t(i), khoa)]
    if not ung:
        return None
    duoi = [(i, d) for i, d in ung if d < do.nguong]
    if duoi:
        return round(do.t(min(duoi, key=lambda x: abs(do.t(x[0]) - t))[0]), 3)
    i, d = min(ung, key=lambda x: (round(x[1], 1), abs(do.t(x[0]) - t)))
    return round(do.t(i), 3) if d <= do.muc(t) - GIAM_TOI_THIEU else None


def _tu_giu(giu, tu, src=0):
    """từ có giữa nằm trong đoạn giữ (src) → [(a,b)] — mép không được lấn vào"""
    ds = [(float(g["a"]), float(g["b"])) for g in giu if int(g.get("src", 0)) == src]
    ra = []
    for w in tu or []:
        m = (float(w["a"]) + float(w["b"])) / 2
        if any(a <= m <= b for a, b in ds):
            ra.append((float(w["a"]), float(w["b"])))
    return ra


def lam_min(giu, tu, do, src=0):
    """mép CỤT (mức tại mép ≥ ngưỡng lặng) của các đoạn giữ src → dời về chỗ lặng gần nhất. Mép đầu tệp/cuối tệp giữ nguyên.
    → (giu mới, [{doan, mep:'a'|'b', tu, den, muc_db, nguong_db}])"""
    khoa = _tu_giu(giu, tu, src)
    moi_tu = [(float(w["a"]), float(w["b"])) for w in tu or []]
    ra = [dict(g) for g in giu]
    doi = []
    for k, g in enumerate(ra):
        if int(g.get("src", 0)) != src:
            continue
        for mep in ("a", "b"):
            t = float(g[mep])
            if (mep == "a" and t <= 1e-3) or (mep == "b" and t >= do.dur - 1e-3):
                continue
            m = do.muc(t)
            if m < do.nguong:
                continue
            truoc = max([float(x["b"]) for x in ra[:k] if int(x.get("src", 0)) == src and float(x["b"]) <= float(g["a"])] or [0.0])
            sau = min([float(x["a"]) for x in ra[k + 1:] if int(x.get("src", 0)) == src and float(x["a"]) >= float(g["b"])] or [do.dur])
            gioi = (truoc + 0.005, float(g["b"]) - 0.1) if mep == "a" else (float(g["a"]) + 0.1, sau - 0.005)
            moi = tim_lang(t, do, khoa, gioi=gioi, moi_tu=moi_tu, mep=mep)
            if moi is None or abs(moi - t) < 0.004:
                continue
            g[mep] = moi
            doi.append({"doan": k, "mep": mep, "tu": round(t, 3), "den": moi, "muc_db": round(m, 1), "muc_moi_db": round(do.muc(moi), 1),
                        "nguong_db": round(do.nguong, 1)})
    doi += _cho_tat_han(ra, moi_tu, do, src)
    return ra, doi


TOI_DA_TAT = 0.15      # 1.2.24: luật "chờ tiếng tắt hẳn" chỉ dời mép ≤ 150 ms (giữ ý cắt: không cứu lại phần đã bỏ)
DUOI_NEN = 6.0         # tiếng còn > nền + 6 dB sau mép ra = đuôi âm cuối bị cụt


def _min_db(do, t0, t1):
    i0, i1 = max(0, do._i(t0)), min(len(do.db) - 1, do._i(t1))
    if i1 <= i0:
        return None
    return do.t(i0 + int(np.argmin(do.db[i0:i1 + 1])))


def _cho_tat_han(ra, moi_tu, do, src=0):
    """1.2.24: lượt hai cho MỖI mối cắt (cuối đoạn giữ → chỗ bỏ → đầu đoạn giữ kế), kể cả mép đã dưới ngưỡng lặng:
    - mép RA (b): đặt ở chỗ tiếng tắt THẤP NHẤT giữa cuối từ giữ cuối cùng và b + 150 ms (không chạm từ kế − 20 ms);
    - mép VÀO (a): chỗ thấp nhất giữa a − 150 ms (không lùi quá mép ra + 30 ms) và từ giữ đầu tiên − 20 ms.
    Chỉ dời khi chỗ mới nhỏ hơn chỗ cũ ≥ 1 dB. Đo 17/11 trên 61 mối cắt của 4 video: mối còn tiếng 32 → 19 (phần còn lại là
    lời nói liền không có chỗ lặng — cần quyết ở mức câu, máy báo qua soi_mep). → [{doan, mep, tu, den, muc_db, muc_moi_db, luat}]"""
    doi = []
    if not moi_tu or not len(do.db):
        return doi
    vt = [k for k, g in enumerate(ra) if int(g.get("src", 0)) == src]
    for i, k in enumerate(vt):
        g = ra[k]
        kk = vt[i + 1] if i + 1 < len(vt) else None
        b = float(g["b"])
        a_sau = float(ra[kk]["a"]) if kk is not None else None
        if a_sau is not None and 0 <= a_sau - b < 0.03:
            continue                                            # hai đoạn liền nhau: không phải mối cắt
        if b < do.dur - 1e-3:
            truoc = [y for x, y in moi_tu if y <= b + 0.02]
            t0 = max(b - TOI_DA_TAT, max(truoc) if truoc else b - TOI_DA_TAT, float(g["a"]) + 0.1)
            sau = [x for x, y in moi_tu if x >= b - 0.02]
            t1 = min(b + TOI_DA_TAT, (min(sau) - 0.02) if sau else b + TOI_DA_TAT, do.dur)
            if a_sau is not None and a_sau > b:
                t1 = min(t1, a_sau - 0.03)
            m = _min_db(do, t0, t1)
            if m is not None and abs(m - b) >= 0.004 and do.muc(m) <= do.muc(b) - 1.0:
                g["b"] = round(m, 3)
                doi.append({"doan": k, "mep": "b", "tu": round(b, 3), "den": g["b"], "muc_db": round(do.muc(b), 1),
                            "muc_moi_db": round(do.muc(m), 1), "nguong_db": round(do.nguong, 1), "luat": "cho_tat_han"})
        if kk is None:
            continue
        g2 = ra[kk]
        a = float(g2["a"])
        if a <= 1e-3:
            continue
        sau = [x for x, y in moi_tu if x >= a - 0.02]
        t1 = min(a + TOI_DA_TAT, (min(sau) - 0.02) if sau else a + TOI_DA_TAT, float(g2["b"]) - 0.1)
        t0 = a - TOI_DA_TAT
        if a > float(g["b"]):
            t0 = max(t0, float(g["b"]) + 0.03)
        truoc = [y for x, y in moi_tu if y <= a + 0.02]
        if truoc:
            t0 = max(t0, max(truoc) - LECH_WHISPER)                 # không lùi vào từ của phần bỏ
        m = _min_db(do, max(0.0, t0), t1)
        if m is not None and abs(m - a) >= 0.004 and do.muc(m) <= do.muc(a) - 1.0:
            g2["a"] = round(m, 3)
            doi.append({"doan": kk, "mep": "a", "tu": round(a, 3), "den": g2["a"], "muc_db": round(do.muc(a), 1),
                        "muc_moi_db": round(do.muc(m), 1), "nguong_db": round(do.nguong, 1), "luat": "cho_tat_han"})
    return doi


def lien_mach(giu, do, tu=(), src=0):
    """1.2.24: mối cắt nằm giữa lời nói LIỀN (không có chỗ nào trong ± 150 ms xuống dưới nền + 10 dB) — thường là nói lại ngay
    sau khi vấp. Dời mép không sạch được; cần quyết ở mức câu (bỏ trọn câu nói lại, hoặc che bằng cảnh chèn/zoom).
    → [{doan, mep, t, thap_nhat_db, nen_db}] (chỉ số đo, máy không tự chọn cách xử lý)"""
    ra = []
    for k, g in enumerate(giu):
        if int(g.get("src", 0)) != src:
            continue
        for mep in ("a", "b"):
            t = float(g[mep])
            if (mep == "a" and t <= 1e-3) or (mep == "b" and t >= do.dur - 1e-3):
                continue
            i0, i1 = max(0, do._i(t - TOI_DA_TAT)), min(len(do.db) - 1, do._i(t + TOI_DA_TAT))
            if i1 <= i0:
                continue
            thap = float(do.db[i0:i1 + 1].min())
            if thap > do.nen + 10.0:
                ra.append({"doan": k, "mep": mep, "t": round(t, 3), "thap_nhat_db": round(thap, 1), "nen_db": round(do.nen, 1)})
    return ra


LANG_TOI_THIEU = 0.05  # 1.2.24 (A2): chỗ lặng thật = mức RMS ≤ nền + 6 dB (và dưới ngưỡng lặng) liền ≥ 50 ms
DEM_LANG = 0.03        # phía ĐƯỢC PHÁT của mép phải lặng ≥ 30 ms: mép ra (b) → 30 ms trước b lặng (đuôi tiếng đã tắt hẳn);
                       # mép vào (a) → 30 ms sau a lặng (tiếng mới chưa bắt đầu)
TIM_XA = 3.0           # tìm chỗ lặng xa tới 3 s mỗi phía (hết câu / chỗ lấy hơi) trước khi tìm xa hơn


def _nguong_lang(do):
    return min(float(do.nguong), float(do.nen) + 6.0)


def _max_db(do, t0, t1):
    i0, i1 = max(0, do._i(t0)), min(len(do.db), do._i(t1) + 1)
    return float(do.db[i0:i1].max()) if i1 > i0 else float(do.nen)


def mep_sach(t, mep, do):
    """mép đặt ở chỗ lặng thật? mép ra: [t−30 ms, t] lặng · mép vào: [t, t+30 ms] lặng (ngưỡng = min(ngưỡng lặng, nền + 6 dB)).
    Mép đầu/cuối tệp luôn sạch."""
    if (mep == "a" and t <= 1e-3) or (mep == "b" and t >= do.dur - 1e-3):
        return True
    thr = _nguong_lang(do)
    return (_max_db(do, t - DEM_LANG, t) if mep == "b" else _max_db(do, t, t + DEM_LANG)) <= thr


def _cac_lang(do):
    """[(t0, t1)] các khoảng lặng thật liền ≥ LANG_TOI_THIEU"""
    q = np.asarray(do.db) <= _nguong_lang(do)
    ra, i, n = [], 0, len(q)
    can = max(1, int(round(LANG_TOI_THIEU / BUOC)))
    while i < n:
        if q[i]:
            j = i
            while j < n and q[j]:
                j += 1
            if j - i >= can:
                ra.append((do.t(i), do.t(j - 1)))
            i = j
        else:
            i += 1
    return ra


def _gan_lang(t, lang, huong, gioi, mep, xa=TIM_XA):
    """chỗ đặt mép sạch gần t nhất theo hướng (+1 sau / −1 trước), trong gioi=(lo, hi), cách t ≤ xa → giây | None.
    Mép ra đặt ≥ 30 ms sau đầu khoảng lặng; mép vào ≥ 30 ms trước cuối khoảng lặng."""
    lo, hi = gioi
    tot = None
    for a, b in lang:
        a2, b2 = (a + DEM_LANG, b) if mep == "b" else (a, b - DEM_LANG)
        if b2 < a2:
            continue
        if huong > 0:
            if b2 < t:
                continue
            q = max(a2, t)
        else:
            if a2 > t:
                continue
            q = min(b2, t)
        if not (lo <= q <= hi) or abs(q - t) > xa:
            continue
        if tot is None or abs(q - t) < abs(tot - t):
            tot = q
    return None if tot is None else round(tot, 3)


def _loi_trong(tu, a, b):
    return " ".join(str(w.get("w", "")).strip() for w in tu or [] if a - 1e-3 <= (float(w["a"]) + float(w["b"])) / 2 <= b + 1e-3).strip()


def _hai_cach(t, mep, g, lang, do):
    """mép chưa sạch → ((q_giu, huong_giu), (q_bo, huong_bo)) chỗ lặng gần nhất theo hai hướng (None nếu không có)"""
    if mep == "b":
        gioi_giu, gioi_bo, h_giu = (float(g["a"]) + 0.1, do.dur), (float(g["a"]) + 0.1, t), +1    # giữ thêm = dời về sau
    else:
        gioi_giu, gioi_bo, h_giu = (0.0, float(g["b"]) - 0.1), (t, float(g["b"]) - 0.1), -1
    for xa in (TIM_XA, 1e9):
        qg = _gan_lang(t, lang, h_giu, gioi_giu, mep, xa=xa)
        qb = _gan_lang(t, lang, -h_giu, gioi_bo, mep, xa=xa)
        if qg is not None or qb is not None:
            return (qg, h_giu), (qb, -h_giu)
    return (None, h_giu), (None, -h_giu)


def mep_ban(giu, do, tu=(), src=0):
    """1.2.24 (A2): các mép CHƯA sạch (rơi giữa lời đang nói) + hai cách sửa sạch cho AI chọn:
    → [{doan, mep, t, giu_them:{den, loi}|None, bo_bot:{den, loi}|None}] (giây gốc)"""
    if not len(do.db):
        return []
    lang = _cac_lang(do)
    ra = []
    for k, g in enumerate(giu):
        if int(g.get("src", 0)) != src:
            continue
        for mep in ("a", "b"):
            t = float(g[mep])
            if mep_sach(t, mep, do):
                continue
            (qg, _), (qb, _) = _hai_cach(t, mep, g, lang, do)
            x = {"doan": k, "mep": mep, "t": round(t, 3), "giu_them": None, "bo_bot": None}
            if qg is not None:
                x["giu_them"] = {"den": qg, "loi": _loi_trong(tu, *sorted((t, qg)))[:120]}
            if qb is not None:
                x["bo_bot"] = {"den": qb, "loi": _loi_trong(tu, *sorted((t, qb)))[:120]}
            ra.append(x)
    return ra


def sach_cat(giu, do, tu=(), src=0, uu_tien="giu"):
    """1.2.24 (A2) — BẢO ĐẢM không cắt vào đoạn đang nói: sau lam_min, mép nào của nguồn src chưa sạch (mep_sach: phía được phát
    30 ms sát mép chưa lặng hẳn) thì dời tới CHỖ LẶNG THẬT gần nhất (≤ nền + 6 dB liền ≥ 50 ms). Ưu tiên hướng GIỮ lời (mép ra dời về sau, mép vào dời về trước — không bỏ
    chữ AI đã chọn giữ; uu_tien="gan" → bên gần hơn); hướng đó không có chỗ lặng thì mới dời hướng kia. Mép dời chạm đoạn kề của cùng nguồn → nối liền hai đoạn
    (mối cắt biến mất, không bao giờ cắt giữa lời). Vật lý, không phải gu: AI thấy lời được giữ thêm / bỏ bớt trong may_sua để tự quyết lại.
    → (giu mới, [{doan, mep, tu, den, huong, them_loi|bo_loi, noi}])"""
    ra = [dict(g) for g in giu]
    doi = []
    if not len(do.db):
        return ra, doi
    lang = _cac_lang(do)
    for _ in range(4 * len(ra) + 10):                    # mỗi vòng sửa MỘT mép (nối đoạn làm đổi chỉ số) → quét lại tới khi sạch
        sua = False
        for k, g in enumerate(ra):
            if int(g.get("src", 0)) != src:
                continue
            for mep in ("a", "b"):
                t = float(g[mep])
                if (mep == "a" and t <= 1e-3) or (mep == "b" and t >= do.dur - 1e-3):
                    continue
                if mep_sach(t, mep, do):
                    continue
                (qg, hg), (qb, hb) = _hai_cach(t, mep, g, lang, do)
                if uu_tien == "giu":                         # mặc định: KHÔNG bỏ chữ AI đã chọn giữ — giữ thêm trước, không có mới bỏ bớt
                    q, huong = (qg, hg) if qg is not None else (qb, hb)
                elif uu_tien == "bo":                        # 1.3.0: NGƯỜI DÙNG vừa cắt chữ trong trình chỉnh sửa → bỏ trọn chữ họ chọn bỏ trước
                    q, huong = (qb, hb) if qb is not None else (qg, hg)
                else:                                        # "gan": bên nào ít đổi hơn (bằng nhau thì giữ)
                    ung = [(abs(x - t), 0 if hh == hg else 1, x, hh) for x, hh in ((qg, hg), (qb, hb)) if x is not None]
                    q, huong = (min(ung)[2], min(ung)[3]) if ung else (None, hg)
                if q is None:
                    continue
                x = {"doan": k, "mep": mep, "tu": round(t, 3), "den": q, "huong": "giu_them" if (huong > 0) == (mep == "b") else "bo_bot"}
                lo_, hi_ = sorted((t, q))
                x["them_loi" if x["huong"] == "giu_them" else "bo_loi"] = _loi_trong(tu, lo_, hi_)[:160]
                g[mep] = q
                # chạm / chồng đoạn kề cùng nguồn (liền trong dòng thời gian) → nối thành một đoạn
                kk = k + 1 if mep == "b" else k - 1
                if 0 <= kk < len(ra) and int(ra[kk].get("src", 0)) == src:
                    g2 = ra[kk]
                    if mep == "b" and float(g2["a"]) >= float(g["a"]) and q >= float(g2["a"]) - 0.03:
                        g["b"] = max(float(g["b"]), float(g2["b"])); ra.pop(kk); x["noi"] = True
                    elif mep == "a" and float(g2["b"]) <= float(g["b"]) and q <= float(g2["b"]) + 0.03:
                        g["a"] = min(float(g["a"]), float(g2["a"])); ra.pop(kk); x["noi"] = True
                doi.append(x)
                sua = True
                break
            if sua:
                break
        if not sua:
            break
    return ra, doi


def mep_trong_tu(t, tu):
    """từ chứa mốc t (giữa từ, cách hai đầu > 30 ms) → (a, b, w) | None"""
    for w in tu or []:
        a, b = float(w["a"]), float(w["b"])
        if a + 0.03 < t < b - 0.03:
            return a, b, w.get("w", "")
    return None


def soi_mep(giu, do, src=0):
    """mọi mép giữa bài (bỏ đầu tệp/cuối tệp) → [{doan, mep, t, muc_db, cut}] — cut = mép còn tiếng nói (mức ≥ ngưỡng lặng)"""
    ra = []
    for k, g in enumerate(giu):
        if int(g.get("src", 0)) != src:
            continue
        for mep in ("a", "b"):
            t = float(g[mep])
            if (mep == "a" and t <= 1e-3) or (mep == "b" and t >= do.dur - 1e-3):
                continue
            m = do.muc(t)
            ra.append({"doan": k, "mep": mep, "t": round(t, 3), "muc_db": round(m, 1), "cut": m >= do.nguong})
    return ra
