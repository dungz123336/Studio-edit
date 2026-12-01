# © 2026 Studio dựng video. STUDIO-DUNG-VIDEO · BAN QUYEN.
# Phần mềm có bản quyền. CẤM sao chép, sửa đổi, dịch ngược, phân phối lại dưới mọi hình thức.
"""1.3.0 (kế hoạch B1–B2, B5) — ĐO ÂM HỌC tiếng nói: tần số + cao độ, không chỉ độ to.

Mỗi 10 ms: mức năng lượng dải tiếng nói (300–3400 Hz), dải cao (4–8 kHz, phụ âm xát), có giọng hay không + cao độ F0 (tự tương quan),
độ phẳng phổ, độ đổi phổ. MỌI ngưỡng tính TƯƠNG ĐỐI theo chính bản ghi (sàn ồn, mức giọng, độ dài âm tiết, cao độ của người nói) —
không có con số tuyệt đối nào về gu. Hằng số trong tệp này chỉ là hằng số VẬT LÝ (dải tần tiếng nói, dải cao độ người) hoặc hằng số
DÒ (tỉ lệ so với thống kê của chính bản ghi) — xem bảng ở KIEN-TRUC.md.

Bộ dò chỉ đưa ỨNG VIÊN + BẰNG CHỨNG, không tự cắt: lặng thật, âm kéo dài đứng yên («ừmmm», «ờờờ», «thìiii»), hơi thở, cụm lặp lại
(so dấu phổ hai cụm liền nhau — bắt được cả khi máy nghe chữ chỉ viết một lần). Biên kịch AI quyết bỏ gì; máy đặt mép bằng `diem_cat`.
Chỉ dùng numpy + thư viện chuẩn — chạy được trên máy không card.
"""
import json, math, os, wave

import numpy as np

SR = 16000
HOP = 160                     # 10 ms
WIN = 640                     # 40 ms — đủ hai chu kỳ của giọng trầm nhất (~60 Hz)
F0_MIN, F0_MAX = 60.0, 420.0  # vật lý: dải cao độ giọng người nói
DAI_NOI = (300.0, 3400.0)     # vật lý: dải tiếng nói
DAI_CAO = (4000.0, 7900.0)    # vật lý: năng lượng phụ âm xát (s, x, ph, th)
LANG_TOI_THIEU = 0.05         # vật lý: ngắn hơn 50 ms là khe giữa âm tiết, không phải chỗ lặng đặt mép được


def doc_wav(p):
    with wave.open(p, "rb") as f:
        sr, n, k, w = f.getframerate(), f.getnframes(), f.getnchannels(), f.getsampwidth()
        b = f.readframes(n)
    x = np.frombuffer(b, np.int16 if w == 2 else np.int32).astype(np.float32)
    x /= 32768.0 if w == 2 else 2147483648.0
    if k > 1:
        x = x.reshape(-1, k).mean(1)
    if sr != SR:
        raise ValueError(f"am_hoc cần 16 kHz, tệp {sr} Hz")
    return x


def _mel(n_fft, so=20):
    f = np.fft.rfftfreq(n_fft, 1 / SR)
    m = lambda hz: 2595 * np.log10(1 + hz / 700)                                     # noqa: E731
    im = lambda me: 700 * (10 ** (me / 2595) - 1)                                    # noqa: E731
    bien = im(np.linspace(m(100), m(7000), so + 2))
    B = np.zeros((so, len(f)), np.float32)
    for i in range(so):
        a, c, b = bien[i], bien[i + 1], bien[i + 2]
        B[i] = np.clip(np.minimum((f - a) / (c - a + 1e-9), (b - f) / (b - c + 1e-9)), 0, None)
    return B


def do(x):
    """→ dict các mảng theo khung 10 ms (float32). Xử lý theo khối để video dài không ngốn RAM."""
    n = max(0, (len(x) - WIN) // HOP + 1)
    n_fft = 1024
    f = np.fft.rfftfreq(n_fft, 1 / SR)
    noi = (f >= DAI_NOI[0]) & (f <= DAI_NOI[1])
    cao = (f >= DAI_CAO[0]) & (f <= DAI_CAO[1])
    toan = (f >= 100) & (f <= 7900)
    lag0, lag1 = int(SR / F0_MAX), int(SR / F0_MIN)
    win = np.hanning(WIN).astype(np.float32)
    B = _mel(n_fft)
    ra = {k: np.zeros(n, np.float32) for k in ("db", "db_noi", "db_cao", "f0", "ro", "phang", "doi")}
    ra["mel"] = np.zeros((n, B.shape[0]), np.float32)
    truoc = None
    for s in range(0, n, 4000):
        e = min(n, s + 4000)
        idx = (np.arange(s, e)[:, None] * HOP + np.arange(WIN)[None, :])
        fr = x[idx] * win
        X = np.fft.rfft(fr, n_fft)
        P = (X.real ** 2 + X.imag ** 2).astype(np.float32) + 1e-12
        ra["db"][s:e] = 10 * np.log10(P[:, toan].mean(1))
        ra["db_noi"][s:e] = 10 * np.log10(P[:, noi].mean(1))
        ra["db_cao"][s:e] = 10 * np.log10(P[:, cao].mean(1))
        lp = np.log(P[:, toan])
        ra["phang"][s:e] = np.exp(lp.mean(1)) / P[:, toan].mean(1)
        mel = np.log(P @ B.T + 1e-10)
        ra["mel"][s:e] = mel
        ln = lp - lp.mean(1, keepdims=True)
        d = np.diff(np.vstack([truoc[None, :] if truoc is not None else ln[:1], ln]), axis=0)
        ra["doi"][s:e] = np.sqrt((np.clip(d, 0, None) ** 2).mean(1))
        truoc = ln[-1]
        ac = np.fft.irfft(P, n_fft)[:, :lag1 + 2]
        r = ac[:, lag0:lag1 + 1] / (ac[:, :1] + 1e-12)
        k = r.argmax(1)
        ra["ro"][s:e] = r[np.arange(len(k)), k]
        ra["f0"][s:e] = SR / (k + lag0)
    return ra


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


def thong_ke(m, tu=None):
    """số đo của CHÍNH bản ghi: sàn ồn, mức giọng, ngưỡng lặng tương đối, độ dài âm tiết trung vị, cao độ trung vị"""
    db = m["db_noi"]
    if not len(db):
        return {"san": -90.0, "giong": -20.0, "nguong": -60.0, "am_tiet": 0.2, "f0": 150.0}
    san, giong = san_tin_hieu(db, 10), float(np.percentile(db[db > -90.0] if (db > -90.0).any() else db, 90))
    nguong = san + 0.25 * (giong - san)
    co_giong = (m["ro"] > 0.5) & (db > nguong)
    f0 = float(np.median(m["f0"][co_giong])) if co_giong.any() else 150.0
    dt = [float(w["b"]) - float(w["a"]) for w in (tu or []) if 0.03 < float(w["b"]) - float(w["a"]) < 1.5]
    return {"san": round(san, 1), "giong": round(giong, 1), "nguong": round(nguong, 1),
            "am_tiet": round(float(np.median(dt)), 3) if dt else 0.2, "f0": round(f0, 1)}


def _doan(mask, toi_thieu):
    """các đoạn liên tục True → [(a giây, b giây)]"""
    ra, i, n = [], 0, len(mask)
    while i < n:
        if mask[i]:
            j = i
            while j < n and mask[j]:
                j += 1
            if (j - i) * HOP / SR >= toi_thieu:
                ra.append((i * HOP / SR, j * HOP / SR))
            i = j
        else:
            i += 1
    return ra


def _san_cao(m):
    dc = m["db_cao"]
    if not len(dc):
        return -90.0
    return san_tin_hieu(dc, 10)                                        # 1.4.2 (L02-2)


def co_giong(m, tk):
    """1.4.2 (L03-6): khung CÓ GIỌNG (dây thanh rung) — kể cả «ờ/à/ừm» nhỏ ngoài trời. Đo 29/11: «ờ» ngoài trời có độ tuần hoàn 0,27–0,47
    và mức −8 … −13 dB trên sàn −15 → bản cũ (ro > 0,5 và > sàn + 6 dB) tính 30/46 tiếng đệm là LẶNG, mép cắt rơi vào giữa «ờ».
    Định nghĩa chung cho am_hoc.lang và bien_kich._co_tieng."""
    return (m["ro"] > 0.3) & (m["db_noi"] > tk["san"] + 4)


def lang(m, tk):
    """chỗ lặng thật: dải tiếng nói dưới ngưỡng tương đối, không có giọng, không có phụ âm xát nổi trên sàn"""
    san_cao = _san_cao(m)
    mask = (m["db_noi"] < tk["nguong"]) & ~co_giong(m, tk) & (m["db_cao"] < san_cao + 0.5 * (tk["giong"] - tk["san"]))
    return [(round(a, 3), round(b, 3)) for a, b in _doan(mask, LANG_TOI_THIEU)]


def keo_dai(m, tk):
    """âm ĐỨNG YÊN kéo dài («ừmmm», «ờờờ», «thìiii»): có giọng liên tục, cao độ gần như không đổi, phổ gần như không đổi,
    dài bất thường so với âm tiết của chính người nói (≥ 2,2 lần âm tiết trung vị). → [{a, b, dai, do_lech_cao_do, do_doi_pho}]"""
    # đo 26/11 trên footage ngoài trời: «ờ / à / thìiii» có độ tự tương quan chỉ 0,35–0,5 và mức chỉ nhỉnh hơn sàn → ngưỡng có giọng nới,
    # ngưỡng mức theo khoảng sàn–giọng của chính bản ghi
    co = (m["ro"] > 0.42) & (m["db_noi"] > tk["san"] + 0.15 * (tk["giong"] - tk["san"]))
    ra = []
    nguong_doi = float(np.percentile(m["doi"][co], 50)) if co.any() else 0
    for a, b in _doan(co, max(0.25, 1.6 * tk["am_tiet"])):
        i, j = int(a * SR / HOP), int(b * SR / HOP)
        f0 = m["f0"][i:j]
        bt = 12 * np.log2(np.clip(f0, 40, 600) / max(tk["f0"], 40))
        # phần ĐỨNG YÊN dài nhất trong đoạn có giọng: cửa sổ trượt 150 ms, lệch cao độ < 1 bán cung và phổ ít đổi
        on = (np.abs(bt - np.median(bt)) < 1.2) & (m["doi"][i:j] <= nguong_doi)
        for c, d in _doan(on, max(0.25, 1.6 * tk["am_tiet"])):
            ra.append({"a": round(a + c, 3), "b": round(a + d, 3), "dai": round(d - c, 3),
                       "do_lech_cao_do": round(float(np.std(bt[int(c * 100):int(d * 100)])), 2),
                       "do_doi_pho": round(float(np.mean(m["doi"][i + int(c * 100):i + int(d * 100)])), 3)})
    return ra


def tho(m, tk, ds_lang):
    """hơi thở / chép miệng: không có giọng, phổ phẳng (tiếng xì), nổi trên sàn nhưng dưới mức giọng, nằm giữa hai chỗ lặng"""
    mask = (m["ro"] < 0.4) & (m["phang"] > float(np.percentile(m["phang"], 60))) & (m["db_noi"] > tk["nguong"] - 3) & \
           (m["db_noi"] < tk["san"] + 0.7 * (tk["giong"] - tk["san"]))
    ra = []
    for a, b in _doan(mask, 0.12):
        if b - a > 0.9:
            continue
        sat = sum(1 for la, lb in ds_lang if abs(la - b) < 0.08 or abs(lb - a) < 0.08)
        if sat:
            ra.append({"a": round(a, 3), "b": round(b, 3)})
    return ra


def cum_noi(ds_lang, dur, nghi=0.12):
    """các cụm nói giữa những chỗ lặng ≥ `nghi` giây"""
    ra, t = [], 0.0
    for a, b in ds_lang:
        if b - a >= nghi:
            if a - t > 0.08:
                ra.append((round(t, 3), round(a, 3)))
            t = b
    if dur - t > 0.08:
        ra.append((round(t, 3), round(dur, 3)))
    return ra


def _dtw_con(Q, R):
    """DTW TRÌNH TỰ CON: Q (đầu cụm sau) khớp với ĐOẠN BẤT KỲ trong R (đuôi cụm trước) — bắt đầu / kết thúc tự do trong R.
    → chi phí trung bình mỗi bước (thấp = giống)"""
    n, k = len(Q), len(R)
    C = np.sqrt(((Q[:, None, :] - R[None, :, :]) ** 2).mean(2))
    D = np.full((n + 1, k + 1), np.inf, np.float32)
    D[0, :] = 0
    for i in range(1, n + 1):
        Di, Dp, Ci = D[i], D[i - 1], C[i - 1]
        for j in range(1, k + 1):
            Di[j] = Ci[j - 1] + min(Dp[j], Di[j - 1], Dp[j - 1])
    return float(D[n, 1:].min()) / n


def _chuan(z):
    return z - z.mean(0) if len(z) else z


def lap_am(m, cum, toi_da_cach=8.0, dai_dau=0.8, dai_duoi=2.5):
    """cụm LẶP / NÓI LẠI: đầu cụm j (≤ 0,8 s) so với mọi vị trí trong đuôi cụm i (≤ 2,5 s cuối), i trước j, cách ≤ 8 s, bằng DTW trình tự con
    trên log-mel bỏ trung bình. Điểm = chi phí / trung vị chi phí cùng phép so giữa các cặp cụm XA NHAU của chính bản ghi (thấp = giống).
    → [{i, j, a_i, b_i, a_j, b_j, diem, khop_a, khop_b}] (khop = vùng trong cụm i giống đầu cụm j, giây)"""
    mel = m["mel"]
    if len(cum) < 4:
        return []

    def dau(c):
        z = mel[int(c[0] * 100):int(min(c[1], c[0] + dai_dau) * 100):2]
        return _chuan(z) if len(z) >= 6 else None

    def duoi(c):
        a = max(c[0], c[1] - dai_duoi)
        z = mel[int(a * 100):int(c[1] * 100):2]
        return (_chuan(z), a) if len(z) >= 6 else (None, a)
    DAU = [dau(c) for c in cum]
    DUOI = [duoi(c) for c in cum]
    nen = []
    for i in range(len(cum)):
        for j in range(i + 4, min(len(cum), i + 10), 2):
            if DAU[j] is not None and DUOI[i][0] is not None:
                nen.append(_dtw_con(DAU[j], DUOI[i][0]))
    if len(nen) < 3:
        return []
    goc = float(np.median(nen))
    ra = []
    for i in range(len(cum)):
        for j in range(i + 1, min(len(cum), i + 3)):
            if cum[j][0] - cum[i][1] > toi_da_cach or DAU[j] is None or DUOI[i][0] is None:
                continue
            diem = _dtw_con(DAU[j], DUOI[i][0]) / goc
            if diem < 0.6:                       # chỉ là NGHI — biên kịch đối chiếu lời rồi mới quyết
                ra.append({"i": i, "j": j, "a_i": cum[i][0], "b_i": cum[i][1], "a_j": cum[j][0], "b_j": cum[j][1], "diem": round(diem, 2)})
    return ra


def phan_tich(am16, tu=None, luu=None):
    """đo + dò toàn bộ. luu = đường JSON để lưu kết quả (không lưu mảng khung). → dict"""
    x = doc_wav(am16)
    m = do(x)
    tk = thong_ke(m, tu)
    ds_lang = lang(m, tk)
    dur = len(x) / SR
    cum = cum_noi(ds_lang, dur)
    ra = {"thong_ke": tk, "dur": round(dur, 3), "lang": ds_lang, "keo_dai": keo_dai(m, tk), "tho": tho(m, tk, ds_lang),
          "cum": cum, "lap": lap_am(m, cum)}
    if luu:
        os.makedirs(os.path.dirname(luu), exist_ok=True)
        with open(luu, "w", encoding="utf-8") as f:
            json.dump(ra, f, ensure_ascii=False)
    ra["_m"] = m
    return ra


def diem_cat(m, tk, t, mep, tu, xa=0.4):
    """vị trí ĐẶT MÉP vật lý gần t: mép 'b' (ra) — sau khi âm cuối tắt hẳn; mép 'a' (vào) — trước điểm bật của âm đầu (phụ âm xát / bật).
    Không bao giờ vượt qua giữa một từ đang giữ. Có chỗ lặng → giữa lặng gần t nhất phía an toàn; không có (nói liền) → khung có năng lượng
    THẤP NHẤT trong khe giữa hai từ. → (giây, kiểu 'lang' | 'thung' | 'giu_nguyen')"""
    db = m["db_noi"]
    n = len(db)
    i = int(round(t * 100))
    # khe giữa hai từ chứa t (theo mốc từ) → không đi ra ngoài khe đó
    trai, phai = max(0.0, t - xa), t + xa
    for w in tu or []:
        a, b = float(w["a"]), float(w["b"])
        if b <= t + 0.03 and b > trai and mep == "b":
            pass
        if a < t - 0.03 < b or a < t + 0.03 < b:
            continue
        if b <= t and b > trai:
            trai = b - 0.03 if mep == "a" else max(trai, b - 0.06)
        if a >= t and a < phai:
            phai = a + 0.03 if mep == "b" else min(phai, a + 0.06)
    i0, i1 = max(0, int(trai * 100)), min(n - 1, int(phai * 100))
    if i1 <= i0:
        return t, "giu_nguyen"
    seg = db[i0:i1 + 1]
    lang_mask = seg < tk["nguong"]
    if lang_mask.any():
        # đoạn lặng liền dài nhất gần t → mép ra: 30 ms sau khi tắt; mép vào: 30 ms trước khi bật (không nuốt hơi đầu)
        ds = _doan(lang_mask, 0.0)
        ds = sorted(ds, key=lambda ab: (-(ab[1] - ab[0]) * (1 if ab[1] - ab[0] >= LANG_TOI_THIEU else 0), abs(i0 / 100 + (ab[0] + ab[1]) / 2 - t)))
        a, b = i0 / 100 + ds[0][0], i0 / 100 + ds[0][1]
        if b - a >= LANG_TOI_THIEU:
            return round(min(b, a + 0.03) if mep == "b" else max(a, b - 0.03), 3), "lang"
    k = int(np.argmin(seg))
    return round((i0 + k) / 100, 3), "thung"
