# © 2026 Studio dựng video. STUDIO-DUNG-VIDEO · BAN QUYEN.
# Phần mềm có bản quyền. CẤM sao chép, sửa đổi, dịch ngược, phân phối lại dưới mọi hình thức.
"""1.3.0 (kế hoạch B4–B5, B7) — BIÊN KỊCH CẮT THÔ mặc định, chạy NGAY khi mở dự án.

1. Máy: lời theo từng từ (có số thứ tự) + dấu âm học (lặng, âm kéo dài đứng yên, hơi thở, nghi lặp, từ đệm máy nghe được) + nhịp nghỉ
   tự nhiên ĐO TỪ CHÍNH NGƯỜI NÓI.
2. Biên kịch AI (lượt ngữ cảnh sạch, chỉ lời + yêu cầu khách + điều kênh dặn về cắt/nhịp): đọc như biên tập viên, quyết bỏ những từ nào
   (nói hỏng rồi nói lại → giữ lần sau cùng; lặp thừa; câu bỏ dở; từ đệm; phần thừa đầu/cuối) và quãng nghỉ giữ lại giữa câu / giữa ý.
3. Máy đặt mép VẬT LÝ: mép ra sau khi âm cuối tắt hẳn, mép vào trước điểm bật của âm đầu, ở chỗ lặng thật; nói liền thì ở khung năng
   lượng thấp nhất giữa hai từ. Lặng dài, «ờ/à» giữa hai từ giữ, hơi thở to được thu về đúng quãng nghỉ biên kịch chọn. Không cắt vụn:
   phần bỏ ngắn hơn một âm tiết của chính người nói mà không phải lỗi nói thì không cắt.
Mặc định (anh chốt 25/11): CẮT HẾT lỗi nói; độ dài quãng nghỉ do biên kịch quyết theo video — mã không đặt con số gu.
"""
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(os.path.dirname(HERE))
for _p in (os.path.join(APP, "v3"), os.path.join(APP, "v3", "doc"), os.path.join(APP, "studio")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import am_hoc as AH  # noqa: E402

LOAI = ("noi_lai", "lap", "bo_do", "dem", "thua")

LOI = """Bạn là BIÊN KỊCH CẮT THÔ cho một video nói chuyện trước máy quay. Bạn chỉ quyết LỜI nào bỏ đi; máy sẽ tự đặt mép cắt ở chỗ lặng thật.

Đọc toàn bộ lời dưới đây như một biên tập viên. Mỗi từ có số thứ tự (n). Dấu ⟨…⟩ là bằng chứng âm học máy đo được.
BỎ:
- «noi_lai»: người nói nói hỏng / nói dở rồi nói lại → bỏ lần hỏng, GIỮ lần nói sau cùng (lần nói lại thường đúng hơn).
- «lap»: cùng một ý / cụm từ nói lặp liền nhau không có chủ ý → giữ một lần (lần trọn vẹn nhất).
- «bo_do»: câu bỏ dở không thành ý, không được nói lại.
- «dem»: từ đệm vô nghĩa (ờ, à, ừm, ừ, thì… khi chỉ để ngập ngừng), «kiểu là», «đấy» thừa khi chỉ là ngập ngừng.
- «thua»: phần thừa trước câu mở đầu thật / sau câu chốt (đếm, nói với người quay, «được chưa»…).
KHÔNG bỏ: nội dung có ý; lặp tu từ có chủ ý để nhấn («rất rất», «từng bước từng bước»); từ đệm cuối câu mang sắc thái lịch sự
(«ạ», «nhé») trừ khi lặp thừa. Lời còn lại phải đọc lên thành câu trọn nghĩa, không cụt, đúng thứ tự.
Chỉ bỏ khi bỏ đi làm video tốt hơn rõ rệt — không cắt vụn.

QUÃNG NGHỈ: máy đo nhịp nghỉ tự nhiên của chính người nói: giữa các cụm nói trung vị {nghi_tv} s (25 % ngắn nhất {nghi_p25} s, 75 % {nghi_p75} s).
Chọn quãng nghỉ giữ lại giữa hai câu (`nghi_cau`) và giữa hai ý lớn (`nghi_y`) cho video NÀY, theo lời khách và điều kênh dặn dưới đây
(không có thì theo nhịp tự nhiên của người nói, đủ để không nghe dồn). Máy thu mọi khoảng lặng dài hơn về đúng mức này.

YÊU CẦU CỦA KHÁCH CHO VIDEO NÀY:
{yeu_cau}

ĐIỀU KÊNH ĐÃ DẶN VỀ CẮT / NHỊP (bắt buộc theo):
{bo_nao}

LỜI (cụm nói, giây gốc):
{loi}

CHỈ trả JSON:
{{"bo": [{{"tu": <n đầu>, "den": <n cuối>, "loai": "noi_lai|lap|bo_do|dem|thua", "ly_do": "một câu, nói rõ giữ lần nào"}}],
 "nghi_cau": <giây>, "nghi_y": <giây>, "y_lon": [<n của từ MỞ ĐẦU mỗi ý lớn mới>], "ghi_chu": "một câu về nhịp đã chọn"}}
"""


def _p(d, *x):
    return os.path.join(d, *x)


def _doc(p, m=None):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return m


def _am16(d):
    ng = _doc(_p(d, "doc", "nguon.json"), {}) or {}
    return (ng.get("chinh") or {}).get("am16") or ng.get("am16")


def lap_theo_chu(tu, toi_da_n=5, cach_toi_da=1):
    """1.4.2 (L03-5 — trên 19 video lô 25/11 bộ dò âm học bắt 0/30 chỗ nói lặp thật): dò lặp TRÊN CHỮ của chính bản ghi.
    Cụm n từ (1..toi_da_n) xuất hiện lại ngay sau (cách ≤ cach_toi_da từ, trong 3 s) → (i0 = lần đầu, n, i1 = lần lặp).
    Chỉ là ỨNG VIÊN đưa biên kịch; lặp có chủ ý («rất rất») AI tự giữ. Ưu tiên cụm dài nhất, không chồng nhau."""
    import unicodedata as _ud
    w = [_ud.normalize("NFC", re.sub(r"[^\w]", "", str(x.get("w") or "")).lower()) for x in tu]
    ra, da = [], set()
    for n_ in range(toi_da_n, 0, -1):
        for i0 in range(0, len(w) - n_):
            if any(k in da for k in range(i0, i0 + n_)) or not all(w[i0:i0 + n_]):
                continue
            for gap in range(0, (cach_toi_da if n_ >= 2 else 0) + 1):     # một từ: chỉ lặp LIỀN («là là»); cụm ≥ 2 từ: cách ≤ cach_toi_da
                i1 = i0 + n_ + gap
                if i1 + n_ > len(w) or any(k in da for k in range(i1, i1 + n_)):
                    continue
                if w[i0:i0 + n_] == w[i1:i1 + n_] and float(tu[i1]["a"]) - float(tu[i0]["b"]) <= 3.0:
                    if n_ == 1 and len(w[i0]) <= 1:
                        continue
                    ra.append((i0, n_, i1))
                    da.update(range(i0, i0 + n_)); da.update(range(i1, i1 + n_))
                    break
    return sorted(ra, key=lambda x: x[2])


def _ban_loi(tu, ah, dem_may):
    """lời theo cụm nói, mỗi từ kèm (n), dấu âm học chèn đúng chỗ"""
    dau = []
    for k in ah["keo_dai"]:
        dau.append((k["a"], f"⟨âm kéo dài đứng yên {k['dai']:.2f}s⟩"))
    for k in ah["tho"]:
        dau.append((k["a"], "⟨hơi thở⟩"))
    for d in dem_may:
        dau.append((float(d[0]), f"⟨máy nghe như từ đệm: {d[2] if len(d) > 2 else ''}⟩"))
    lap = {}
    for x in ah["lap"]:
        lap.setdefault(x["j"], []).append(f"⟨âm thanh đầu cụm này GIỐNG đuôi cụm c{x['i']} (điểm {x['diem']}, càng thấp càng giống) — nghi nói lại⟩")
    for i0, n_, i1 in lap_theo_chu(tu):              # 1.4.2 (L03-5): lặp THEO CHỮ — máy chỉ đánh dấu ứng viên, AI quyết bỏ hay giữ
        dau.append((float(tu[i1]["a"]) - 0.001, f"⟨LẶP CHỮ: ({i1})…({i1 + n_ - 1}) lặp lại ({i0})…({i0 + n_ - 1}) «{' '.join(str(tu[k]['w']) for k in range(i0, i0 + n_))}» — nghi nói lại⟩"))
    dong = []
    for ci, (a, b) in enumerate(ah["cum"]):
        ws = [(i, w) for i, w in enumerate(tu) if float(w["a"]) < b and float(w["b"]) > a and (float(w["a"]) + float(w["b"])) / 2 >= a - 0.05]
        if not ws and not any(a <= t < b for t, _ in dau):
            continue
        phan = [f"c{ci} [{a:.2f}–{b:.2f}]"] + lap.get(ci, [])
        dd = sorted([(t, s) for t, s in dau if a <= t < b])
        for i, w in ws:
            while dd and dd[0][0] <= float(w["a"]):
                phan.append(dd.pop(0)[1])
            phan.append(f"({i}){w['w']}")
        phan += [s for _, s in dd]
        dong.append(" ".join(phan))
        if ci + 1 < len(ah["cum"]):
            dong.append(f"   ⟨lặng {ah['cum'][ci + 1][0] - b:.2f}s⟩")
    # từ không rơi vào cụm nào (máy nghe chữ ở chỗ đo là lặng) — vẫn in để không mất lời
    da = {int(m.group(1)) for s in dong for m in re.finditer(r"\((\d+)\)", s)}
    sot = [f"({i}){w['w']}@{float(w['a']):.2f}" for i, w in enumerate(tu) if i not in da]
    if sot:
        dong.append("Từ máy nghe được ở chỗ đo là lặng (có thể máy nghe nhầm): " + " ".join(sot))
    return "\n".join(dong)


def _kiem(n):
    def k(o):
        if not isinstance(o, dict) or not isinstance(o.get("bo"), list):
            return "cần object có `bo` (danh sách, có thể rỗng)"
        for x in o["bo"]:
            if not isinstance(x, dict) or not isinstance(x.get("tu"), int) or not isinstance(x.get("den"), int):
                return f"mục bỏ sai khuôn: {x} — `tu`, `den` là số thứ tự từ"
            if not (0 <= x["tu"] <= x["den"] < n):
                return f"mục bỏ {x['tu']}–{x['den']} ngoài phạm vi 0–{n - 1}"
            if x.get("loai") not in LOAI:
                return f"`loai` phải là một trong {LOAI}"
        for k_ in ("nghi_cau", "nghi_y"):
            try:
                v = float(o.get(k_))
            except (TypeError, ValueError):
                return f"thiếu `{k_}` (giây)"
            if not 0 <= v <= 3:
                return f"`{k_}` = {v} giây — ngoài dải vật lý 0–3 s"
        return None
    return k


def _co_tieng(m, tk):
    """khung có tiếng (bù của lặng thật — cùng định nghĩa với am_hoc.lang)"""
    import numpy as np
    san_cao = AH._san_cao(m)                                     # 1.4.2: cùng định nghĩa với am_hoc.lang (L02-2, L03-6)
    lang = (m["db_noi"] < tk["nguong"]) & ~AH.co_giong(m, tk) & \
           (m["db_cao"] < san_cao + 0.5 * (tk["giong"] - tk["san"]))
    return ~lang


def _het_tieng(ct, t, toi_da=0.35):
    """từ t đi tới: đầu của CHỖ LẶNG LIỀN ≥ 50 ms đầu tiên (âm cuối đã tắt hẳn — khe 10–40 ms giữa hai âm tiết không tính).
    Không thấy trong toi_da → None"""
    i, n = int(t * 100), len(ct)
    can = max(1, int(round(AH.LANG_TOI_THIEU * 100)))
    k = i
    while k < min(n, i + int(toi_da * 100)):
        if not ct[k]:
            j = k
            while j < n and not ct[j]:
                j += 1
            if j - k >= can:
                return k / 100
            k = j
        else:
            k += 1
    return None


def _bat_tieng(ct, t, toi_da=0.35):
    """từ t đi lùi: cuối của CHỖ LẶNG LIỀN ≥ 50 ms gần nhất trước điểm bật của âm đầu → giây ngay sau chỗ lặng đó. Không thấy → None"""
    i = min(int(t * 100), len(ct) - 1)
    can = max(1, int(round(AH.LANG_TOI_THIEU * 100)))
    k = i
    while k > max(-1, i - int(toi_da * 100)):
        if k >= 0 and not ct[k]:
            j = k
            while j >= 0 and not ct[j]:
                j -= 1
            if k - j >= can:
                return (k + 1) / 100
            k = j
        else:
            k -= 1
    return None


def _lang_dai(ct, a, b):
    """số giây lặng liền (khung không tiếng) bắt đầu từ a, không quá b"""
    i, j = int(a * 100), int(b * 100)
    k = i
    while k < min(j, len(ct)) and not ct[k]:
        k += 1
    return (k - i) / 100


def _chay_lang(ct, lo, hi):
    """các chỗ lặng liền ≥ 50 ms CẮT QUA khoảng [lo, hi] → [(đầu, cuối)] (giây; đầu/cuối có thể nằm ngoài khoảng)"""
    n = len(ct)
    i0, i1 = max(0, int(lo * 100)), min(n, int(hi * 100) + 1)
    can = max(1, int(round(AH.LANG_TOI_THIEU * 100)))
    ra, k = [], i0
    while k < i1:
        if not ct[k]:
            a = k
            while a > 0 and not ct[a - 1]:
                a -= 1
            j = k
            while j < n and not ct[j]:
                j += 1
            if j - a >= can:
                ra.append((a / 100, j / 100))
            k = j
        else:
            k += 1
    return ra


def _thung(m, lo, hi, tam=None):
    """khung năng lượng dải tiếng nói thấp nhất (làm mượt 30 ms) trong [lo, hi], ưu tiên gần `tam` (ranh hai từ theo máy nghe chữ)"""
    import numpy as np
    db = m["db_noi"]
    if tam is not None:
        lo, hi = max(lo, tam - 0.08), min(hi, tam + 0.08)
    i0, i1 = max(0, int(lo * 100)), min(len(db) - 1, int(hi * 100))
    if i1 <= i0:
        return round(lo, 3)
    z = np.convolve(db[max(0, i0 - 1):i1 + 2], np.ones(3) / 3, mode="valid")[:i1 - i0 + 1]
    return round((i0 + int(z.argmin())) / 100, 3)


def muc(m, t):
    """mức dải tiếng nói tại giây t (trung bình 30 ms)"""
    i = int(t * 100)
    z = m["db_noi"][max(0, i - 1):i + 2]
    return float(z.mean()) if len(z) else -99.0


def mep_ra(ct, m, lo, hi, nghi, tam=None):
    """mép RA sau một từ giữ: chỗ lặng ĐẦU TIÊN trong [lo, hi]; mép đặt sau khi tiếng tắt, giữ tối đa nghi/2 lặng. → (giây, kiểu)"""
    ds = _chay_lang(ct, lo, hi)
    if ds:
        a, b = ds[0]
        a = max(a, lo)
        return round(min(b - 0.01, a + max(0.02, nghi / 2)), 3), "lang"
    return _thung(m, lo, hi, tam), "thung"


def mep_vao(ct, m, lo, hi, nghi, tam=None):
    """mép VÀO trước một từ giữ: chỗ lặng CUỐI trong [lo, hi]; mép đặt trước điểm bật tiếng, chừa tối đa nghi/2 lặng. → (giây, kiểu)"""
    ds = _chay_lang(ct, lo, hi)
    if ds:
        a, b = ds[-1]
        b = min(b, hi)
        return round(max(a + 0.01, b - max(0.02, nghi / 2)), 3), "lang"
    return _thung(m, lo, hi, tam), "thung"


def dat_mep(tu, giu_tu, m, tk, nghi_cau, nghi_y, y_lon=(), dur=None, loai_bo=None, khong_cat=None):
    """từ được giữ (chỉ số) → đoạn giữ [{a, b}] với mép đặt VẬT LÝ, không bao giờ vượt qua một từ đang giữ:
    - giữa từ giữ p và từ giữ kế q có từ bị bỏ → mép ra tìm trong [cuối p, đầu từ bỏ đầu tiên], mép vào trong [cuối từ bỏ cuối, đầu q];
    - không bỏ từ nào nhưng lặng thật dài hơn quãng nghỉ chọn + một âm tiết → thu lặng về đúng quãng nghỉ;
    - còn lại (nói liền, nghỉ tự nhiên) → không cắt. Mốc từ của máy nghe chữ lệch được tới ~0,1 s nên mỗi khoảng tìm nới 0,06 s."""
    ct = _co_tieng(m, tk)
    giu = sorted(giu_tu)
    if not giu:
        return []
    am_tiet = tk.get("am_tiet") or 0.18
    W = lambda i: (float(tu[i]["a"]), float(tu[i]["b"]))                                  # noqa: E731
    sach = tk["nguong"] + 0.35 * (tk["giong"] - tk["nguong"])      # mép «nói liền» chấp nhận được: thung sâu dưới mức này
    loai_bo = loai_bo or {}
    a0 = W(giu[0])[0]
    v0, _ = mep_vao(ct, m, max(0.0, a0 - 0.6), a0 + 0.04, nghi_cau)
    doan, cur_a = [], v0
    for p, q in zip(giu, giu[1:]):
        (ap, bp), (aq, bq) = W(p), W(q)
        nghi = nghi_y if q in y_lon else nghi_cau
        if q > p + 1:
            dau_bo, cuoi_bo = W(p + 1)[0], W(q - 1)[1]
            t1, k1 = mep_ra(ct, m, bp - 0.06, max(bp, dau_bo) + 0.06, nghi, tam=(bp + dau_bo) / 2)
            t2, k2 = mep_vao(ct, m, min(aq, cuoi_bo) - 0.06, aq + 0.06, nghi, tam=(cuoi_bo + aq) / 2)
            # 1.4.2 (L03-2 — «Khi», «vấn», «phí» bị cụt đầu ở 0122): không có lặng sạch sát chữ giữ → tìm lặng LÙI VÀO PHẦN BỎ
            # (cắt bớt chữ bị bỏ thay vì cắt vào chữ đang giữ); mép không được lấn quá 0,02 s vào chữ giữ (trước ±0,06 s)
            if k1 == "thung" and cuoi_bo > dau_bo:
                t1b, k1b = mep_ra(ct, m, bp - 0.02, min(cuoi_bo, max(bp, dau_bo) + 0.45), nghi)
                if k1b == "lang":
                    t1, k1 = t1b, k1b
            if k2 == "thung" and cuoi_bo > dau_bo:
                t2b, k2b = mep_vao(ct, m, max(dau_bo, min(aq, cuoi_bo) - 0.45), aq + 0.02, nghi)
                if k2b == "lang":
                    t2, k2 = t2b, k2b
            t1 = max(t1, bp - 0.02)
            t2 = min(t2, aq + 0.02)
            ban = (k1 == "thung" and muc(m, t1) > sach) or (k2 == "thung" and muc(m, t2) > sach)
            ngan = (q - p - 1) <= 2 and all(loai_bo.get(i) in ("dem", "bo_do", "lap") for i in range(p + 1, q))
            if ban and ngan:
                # VẬT LÝ: nói liền, không có điểm cắt sạch → cắt sẽ ăn vào chữ đang giữ. Từ đệm / cụm ngắn được GIỮ và báo lại.
                if khong_cat is not None:
                    khong_cat.append(" ".join(str(tu[i]["w"]) for i in range(p + 1, q)))
                continue
            if t2 <= t1 + 0.02:
                continue
        else:
            ds = _chay_lang(ct, bp - 0.06, aq + 0.06)
            ds = [(max(x, bp - 0.06), min(y, aq + 0.06)) for x, y in ds]
            if not ds:
                continue
            x, y = max(ds, key=lambda d: d[1] - d[0])
            if (y - x) <= nghi + am_tiet:
                continue                                  # quãng nghỉ tự nhiên đã vừa → không cắt (không cắt vụn)
            t1, t2 = x + nghi / 2, y - nghi / 2
        doan.append({"a": round(cur_a, 3), "b": round(t1, 3)})
        cur_a = t2
    bz = W(giu[-1])[1]
    cuoi, _ = mep_ra(ct, m, bz - 0.06, bz + 0.6, nghi_cau)
    if dur:
        cuoi = min(cuoi, dur)
    doan.append({"a": round(cur_a, 3), "b": round(cuoi, 3)})
    return [x for x in doan if x["b"] - x["a"] > 0.05]


def _bao_moi_ngan(giu):
    """1.4.2 (L03-3 — «cắt vụn 0,1–0,35 s» anh chê 25/11): máy ĐO và đưa số, không tự gộp (gộp hay giữ là quyết định của AI).
    Mối cắt cùng nguồn chỉ bỏ ít hơn 0,35 s = một cú nhảy hình để bớt rất ít thời gian → liệt kê cho AI."""
    ngan = []
    for x, y in zip(giu, giu[1:]):
        bo = float(y["a"]) - float(x["b"])
        if x.get("src", 0) == y.get("src", 0) and 0 < bo < 0.35:
            ngan.append(f"{x['b']:.2f}→{y['a']:.2f} (bỏ {bo:.2f}s)")
    if not ngan:
        return ""
    return (f"\nSỐ ĐO MỐI CẮT NGẮN: {len(ngan)}/{max(1, len(giu) - 1)} mối chỉ bỏ < 0,35 s — mỗi mối là một cú nhảy hình: " + "; ".join(ngan[:12])
            + ". Giữ hay gộp (nối liền hai đoạn) là quyết định của bạn.")


def chay(d, yeu_cau="", bo_nao="", vid=None, hs=None, o=None):
    """→ {"ok", "giu": [{src,a,b}], "bo": [...], "nghi_cau", "nghi_y", "dur_goc", "dur_sau", "bao": câu cho phiên dựng} hoặc {"ok": False, "ly_do"}"""
    am16 = _am16(d)
    L = _doc(_p(d, "doc", "loi.json"), {}) or {}
    tu = L.get("tu") or []
    if not (am16 and os.path.isfile(am16) and len(tu) >= 3):
        return {"ok": False, "ly_do": "không có lời / tiếng để biên kịch"}
    ah = AH.phan_tich(am16, tu, luu=_p(d, "doc", "am-hoc.json"))
    m, tk = ah.pop("_m"), ah["thong_ke"]
    import numpy as np
    nghi_ds = [b2 - a1 for (_, a1), (b2, _) in zip(ah["cum"], ah["cum"][1:])] if len(ah["cum"]) > 1 else []
    nghi_ds = [x for x in ([ah["cum"][i + 1][0] - ah["cum"][i][1] for i in range(len(ah["cum"]) - 1)]) if x > 0]
    q = (lambda p: round(float(np.percentile(nghi_ds, p)), 2)) if nghi_ds else (lambda p: 0.3)
    loi = LOI.format(nghi_tv=q(50), nghi_p25=q(25), nghi_p75=q(75), yeu_cau=(yeu_cau or "(khách không ghi)").strip()[:6000],
                     bo_nao=(bo_nao or "(kênh chưa dặn gì về cắt / nhịp)").strip()[:8000], loi=_ban_loi(tu, ah, L.get("dem") or []))
    import luot_phu
    if o is None:
        o, r = luot_phu.goi_json(loi, kiem=_kiem(len(tu)), vid=vid, nhan="bien_kich", ho_so=hs)
    if o is None:
        return {"ok": False, "ly_do": f"biên kịch không chạy được: {r.get('loai_loi') or r.get('loi')}"}
    bo = set()
    for x in o["bo"]:
        bo.update(range(x["tu"], x["den"] + 1))
    giu_tu = [i for i in range(len(tu)) if i not in bo and not re.fullmatch(r"\W*", str(tu[i].get("w") or ""))]
    nghi_cau, nghi_y = float(o["nghi_cau"]), float(o.get("nghi_y") or o["nghi_cau"])
    y_lon = {int(i) for i in (o.get("y_lon") or []) if isinstance(i, int)}
    loai_bo = {i: x["loai"] for x in o["bo"] for i in range(x["tu"], x["den"] + 1)}
    khong_cat = []
    doan = dat_mep(tu, giu_tu, m, tk, nghi_cau, nghi_y, y_lon, dur=ah["dur"], loai_bo=loai_bo, khong_cat=khong_cat)
    giu = [{"src": 0, "a": x["a"], "b": x["b"]} for x in doan]
    dur_sau = sum(x["b"] - x["a"] for x in giu)
    kb = {"bo": o["bo"], "nghi_cau": nghi_cau, "nghi_y": nghi_y, "y_lon": sorted(y_lon), "ghi_chu": o.get("ghi_chu"), "giu": giu,
          "dur_goc": ah["dur"], "dur_sau": round(dur_sau, 3), "thong_ke_am": tk, "khong_cat": khong_cat, "so_lap_nghi": len(ah["lap"]), "so_keo_dai": len(ah["keo_dai"])}
    with open(_p(d, "doc", "kich-ban-cat.json"), "w", encoding="utf-8") as f:
        json.dump(kb, f, ensure_ascii=False, indent=1)
    dong = [f"- bỏ ({x['loai']}) «{' '.join(str(tu[i]['w']) for i in range(x['tu'], x['den'] + 1))}» — {x.get('ly_do') or ''}" for x in o["bo"]]
    giu_chu = []
    for x in giu:
        giu_chu.append(" ".join(str(w["w"]) for w in tu if x["a"] - 0.02 <= float(w["a"]) and float(w["b"]) <= x["b"] + 0.02))
    bao = (f"KỊCH BẢN CẮT THÔ (biên kịch AI ngữ cảnh sạch + mép đặt theo âm học): {ah['dur']:.1f}s → {dur_sau:.1f}s, {len(giu)} đoạn giữ, "
           f"nghỉ giữa câu {nghi_cau}s, giữa ý {nghi_y}s. {o.get('ghi_chu') or ''}\n" + ("\n".join(dong) if dong else "- không bỏ lời nào (chỉ thu lặng)")
           + ("\nGIỮ LẠI vì nói liền, không có điểm cắt sạch (cắt sẽ ăn vào chữ): " + "; ".join(f"«{x}»" for x in khong_cat) if khong_cat else "")
           + _bao_moi_ngan(giu)
           + "\nLời còn lại (‖ = mối cắt): " + " ‖ ".join(giu_chu)
           + "\nRãnh video chính đã đặt theo kịch bản này. Thấy biên kịch bỏ nhầm / sót thì sửa bằng thao tác; mép mới vẫn được máy đặt theo âm học.")
    return {"ok": True, "giu": giu, "bo": o["bo"], "nghi_cau": nghi_cau, "nghi_y": nghi_y, "dur_goc": ah["dur"], "dur_sau": round(dur_sau, 3), "bao": bao}


def ap_vao_du_an(d, giu):
    """thay rãnh video chính của dự án VỪA MỞ bằng đoạn giữ của kịch bản. Chỉ làm khi rãnh video chỉ có nguồn 0 (một video chính).
    → True nếu đã thay"""
    sys.path.insert(0, os.path.join(APP, "v4", "du_an"))
    import du_an as DA
    da = DA.doc(d)
    rv = next((r for r in da.get("ranh") or [] if r.get("loai") == "video"), None)
    if not rv or any(int(x.get("nguon", 0)) != 0 for x in rv.get("doan") or []) or not giu:
        return False
    t, ds = 0.0, []
    for k, g in enumerate(giu):
        dai = round(g["b"] - g["a"], 3)
        ds.append({"id": f"v{k + 1}", "nguon": 0, "vao": round(g["a"], 3), "dai": dai, "t": round(t, 3)})
        t += dai
    rv["doan"] = ds
    DA.ghi(d, da)
    try:                                                  # cắt đề xuất đồng bộ với kịch bản (bảng khung / ánh xạ giây đọc tệp này)
        import cat as CAT
        cx = _doc(_p(d, "doc", "cat-de-xuat.json"), {}) or {}
        _, bang = CAT.tao_anh_xa(giu)
        cx.update(giu=giu, nhip_nguon="bien_kich", dur_sau=round(t, 3), anh_xa=[[round(a, 3), round(b, 3), round(c, 3)] for a, b, c in bang])
        with open(_p(d, "doc", "cat-de-xuat.json"), "w", encoding="utf-8") as f:
            json.dump(cx, f, ensure_ascii=False, indent=1)
    except Exception:
        pass
    return True
