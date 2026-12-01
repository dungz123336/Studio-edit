# -*- coding: utf-8 -*-
"""Đề xuất cắt theo NHỊP AI/kênh chọn: lặng dài, từ đệm, cụm lặp liền kề → doc/cat-de-xuat.json + ánh xạ giây gốc → thành phẩm.
1.2.23 (F-13): chưa có nhịp (nhip=None) → máy KHÔNG cắt sẵn theo nhịp nào — giữ nguyên cả nguồn và chỉ ghi SỐ ĐO (`do`: lặng, đệm, câu lặp)
để AI/kênh chọn; nhịp cắt (tên trong NHIP hoặc số) là lựa chọn của AI/kênh."""
import os, sys, re, wave, difflib
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import chung

DOAN_TOI_THIEU = 0.6   # đoạn giữ ngắn hơn → bỏ (khi nhịp AI chọn không ghi doan_toi_thieu — như 1.2.22)
GOP_DUOI = 0.15        # 2 đoạn giữ cách nhau ít hơn → gộp (bỏ vết cắt)
LAP_CUA_SO = 6.0       # cụm lặp trong 6 s
LAP_GIONG = 0.95       # 1.2.23 (F-12): chỉ câu GẦN TRÙNG (nói lại) — 0,8 cũ bắt nhầm câu song song tu từ "muốn giàu không / muốn khoẻ không"
# BỘ NHỊP CÓ TÊN để AI/kênh CHỌN (không còn là mặc định: chưa chọn thì không cắt); AI/kênh cũng ghi thẳng số:
# cat_tu_dong {lang_toi_da, lang_giu, cat_dem, bo_lap, doan_toi_thieu} hoặc {nhip: <tên>, <trường đè>}
NHIP = {"nhanh": {"lang_toi_da": 0.3, "lang_giu": 0.18, "cat_dem": True},
        "vua": {"lang_toi_da": 0.4, "lang_giu": 0.25, "cat_dem": True},
        "cham": {"lang_toi_da": 0.7, "lang_giu": 0.4, "cat_dem": False}}

_ANH_XA = []           # [(a_goc, b_goc, tp_bat_dau)] của lần de_xuat gần nhất


def _so_theo_nguoi_noi(nhip, ts, loi):
    """1.4.2 (L03-9 — bảng NHIP có số gu 0,4/0,25 của máy, ra mối cắt bỏ 0,03–0,06 s): AI chọn nhịp bằng TÊN (không ghi số) → quãng nghỉ
    giữ = phân vị quãng nghỉ tự nhiên của CHÍNH người nói trong video này (nhanh = 25 %, vừa = 50 %, chậm = 75 %), ngưỡng thu lặng =
    nghỉ giữ + một âm tiết của người đó. AI ghi số thì giữ nguyên số của AI. Thiếu số đo (< 5 quãng nghỉ) → bảng NHIP như cũ."""
    import statistics
    ten = nhip if isinstance(nhip, str) else (nhip.get("nhip") if isinstance(nhip, dict) else None)
    if not ten or ten not in NHIP or (isinstance(nhip, dict) and any(k in nhip for k in ("lang_toi_da", "lang_giu"))):
        return ts
    nghi = sorted(float(b) - float(a) for a, b in (loi.get("lang") or []) if 0.05 < float(b) - float(a) < 2.5)
    if len(nghi) < 5:
        return ts
    pv = {"nhanh": 0.25, "vua": 0.5, "cham": 0.75}[ten]
    lang_giu = round(min(0.9, max(0.08, nghi[min(len(nghi) - 1, int(pv * len(nghi)))])), 3)
    am = [float(t["b"]) - float(t["a"]) for t in (loi.get("tu") or []) if 0.03 < float(t["b"]) - float(t["a"]) < 1.2]
    am_tiet = statistics.median(am) if am else 0.18
    return dict(ts, lang_giu=lang_giu, lang_toi_da=round(lang_giu + am_tiet, 3), nguon_so=f"đo người nói (phân vị {int(pv * 100)} quãng nghỉ)")


KHOA_NHIP = ("lang_toi_da", "lang_giu", "cat_dem", "bo_lap", "doan_toi_thieu")


def _tham_so(nhip, lap_mac_dinh=True):
    """1.2.23: nhịp → {lang_toi_da, lang_giu, cat_dem, bo_lap, doan_toi_thieu}.
    nhip: tên trong NHIP | dict số {lang_toi_da, lang_giu[, cat_dem, bo_lap, doan_toi_thieu]} | dict {nhip: tên, <trường đè>}.
    Trường không ghi: cat_dem/bo_lap = True, doan_toi_thieu = DOAN_TOI_THIEU (như 1.2.22). Sai dạng → ValueError (câu rõ, không đoán).
    lap_mac_dinh (1.2.23 F-15): bo_lap khi AI/kênh KHÔNG ghi — False cho lời không phải tiếng Việt (luật câu lặp chỉ áp cho "vi")."""
    if isinstance(nhip, str):
        if nhip not in NHIP:
            raise ValueError(f"nhịp cắt `{nhip}` không có (chọn {'|'.join(NHIP)} hoặc ghi số lang_toi_da/lang_giu)")
        d = dict(NHIP[nhip])
    elif isinstance(nhip, dict):
        ten = nhip.get("nhip")
        if ten is not None and ten not in NHIP:
            raise ValueError(f"nhịp cắt `{ten}` không có (chọn {'|'.join(NHIP)})")
        d = dict(NHIP[ten]) if ten else {}
        d.update({k: nhip[k] for k in KHOA_NHIP if nhip.get(k) is not None})
        if d.get("lang_toi_da") is None or d.get("lang_giu") is None:
            raise ValueError("nhịp cắt dạng số cần cả lang_toi_da và lang_giu (giây)")
    else:
        raise ValueError(f"nhịp cắt sai dạng: {type(nhip).__name__}")
    return {"lang_toi_da": max(0.0, float(d["lang_toi_da"])), "lang_giu": max(0.0, float(d["lang_giu"])),
            "cat_dem": bool(d.get("cat_dem", True)), "bo_lap": bool(d.get("bo_lap", lap_mac_dinh)),
            "doan_toi_thieu": max(0.0, float(d["doan_toi_thieu"])) if d.get("doan_toi_thieu") is not None else DOAN_TOI_THIEU}


def _sach(w):
    return chung.khong_dau(re.sub(r"[\W_]+", " ", w or "")).strip()


def _dur_wav(am16):
    try:
        with wave.open(am16, "rb") as f:
            return f.getnframes() / float(f.getframerate())
    except Exception:
        return 0.0


def _gop(ds):
    """gộp các khoảng [a,b,ly_do] chồng/chạm nhau"""
    ds = sorted([d for d in ds if d[1] > d[0]], key=lambda d: d[0])
    ra = []
    for d in ds:
        if ra and d[0] <= ra[-1][1] + 1e-6:
            if d[1] > ra[-1][1]:
                ra[-1][1] = d[1]
            if ra[-1][2] != d[2]:   # ưu tiên lý do: lap > dem > lang > ngan
                uu = {"lap": 3, "dem": 2, "lang": 1, "ngan": 0}
                ra[-1][2] = max(ra[-1][2], d[2], key=lambda k: uu.get(k, 0))
        else:
            ra.append(list(d))
    return ra


def _lang_an_toan(lang, tu, dur, dem=0.03):
    """khoảng lặng (năng lượng) trừ đi mọi từ (đệm 30 ms) → chỉ còn phần không dính lời; → [[a,b]]"""
    if not tu:
        return [[a, b] for a, b in lang]
    moc = sorted([(t["a"] - dem, t["b"] + dem) for t in tu])
    ra = []
    for a, b in lang:
        manh = [[a, b]]
        for ta, tb in moc:
            if tb <= a or ta >= b:
                continue
            moi = []
            for ma_, mb in manh:
                if tb <= ma_ or ta >= mb:
                    moi.append([ma_, mb])
                else:
                    if ta > ma_:
                        moi.append([ma_, ta])
                    if tb < mb:
                        moi.append([tb, mb])
            manh = moi
        ra.extend([m for m in manh if m[1] - m[0] > 0])
    return ra


def _chua_lien(nho, lon):
    """danh sách từ `nho` nằm LIỀN trong `lon`?"""
    n = len(nho)
    return n > 0 and any(lon[k:k + n] == nho for k in range(0, len(lon) - n + 1))


def _la_noi_lai(wi, wj):
    """1.2.23 (F-12): câu trước là NÓI LẠI (vấp/quay lại) của câu sau — KHÔNG phải câu song song tu từ.
    Đúng khi: câu trước là phần đầu bị bỏ dở của câu sau (≥ 2 từ) · câu trước nằm liền trong câu sau (≥ 3 từ) · hai câu gần trùng (≥ LAP_GIONG).
    'bạn có muốn giàu không' / 'bạn có muốn khoẻ không' (giống 0,8, khác ý) → KHÔNG lặp."""
    if len(wi) < 2 or not wj:
        return False
    if wj[:len(wi)] == wi:
        return True
    if len(wi) >= 3 and _chua_lien(wi, wj):
        return True
    return difflib.SequenceMatcher(None, wi, wj).ratio() >= LAP_GIONG


def _tim_lap(tu, cau, chi_tiet=None):
    """cụm lặp liền kề: câu trước là nói lại của câu sau trong 6 s (giữ lần sau, xem _la_noi_lai) + n-gram từ 3..8 lặp y hệt → [[a,b,"lap"]].
    chi_tiet (list) → nối {a, b, txt, loai: cau|cum} để báo AI câu nào bị bỏ vì lặp."""
    bo = []
    s_cau = [_sach(c["txt"]).split() for c in cau]
    for i in range(len(cau)):
        for j in range(i + 1, len(cau)):
            if cau[j]["a"] - cau[i]["a"] > LAP_CUA_SO:
                break
            if _la_noi_lai(s_cau[i], s_cau[j]):
                bo.append([cau[i]["a"], cau[i]["b"], "lap"])
                if chi_tiet is not None:
                    chi_tiet.append({"a": round(float(cau[i]["a"]), 3), "b": round(float(cau[i]["b"]), 3), "txt": str(cau[i].get("txt") or "")[:160],
                                     "loai": "cau", "giu_cau_sau": str(cau[j].get("txt") or "")[:160]})
                break
    s_tu = [_sach(t["w"]) for t in tu]
    n = len(tu)
    i = 0
    while i < n:
        tim = False
        for k in range(8, 2, -1):
            if i + 2 * k <= n and s_tu[i:i + k] == s_tu[i + k:i + 2 * k] and all(s_tu[i:i + k]) \
                    and tu[i + k]["a"] - tu[i]["a"] <= LAP_CUA_SO:
                bo.append([tu[i]["a"], tu[i + k]["a"], "lap"])
                if chi_tiet is not None:
                    chi_tiet.append({"a": round(float(tu[i]["a"]), 3), "b": round(float(tu[i + k]["a"]), 3),
                                     "txt": " ".join(str(t.get("w") or "") for t in tu[i:i + k])[:160], "loai": "cum"})
                i += k
                tim = True
                break
        if not tim:
            i += 1
    return bo


def tao_anh_xa(giu):
    """→ hàm giay_tp(a_goc) theo danh sách giữ [{a,b}]"""
    bang, c = [], 0.0
    for g in giu:
        bang.append((g["a"], g["b"], c))
        c += g["b"] - g["a"]

    def f(a):
        for ga, gb, c0 in bang:
            if a < ga:
                return round(c0, 3)
            if a <= gb:
                return round(c0 + (a - ga), 3)
        return round(c, 3)
    return f, bang


def giay_tp(a):
    """giây gốc → giây thành phẩm theo đề xuất cắt gần nhất (de_xuat đã chạy trong tiến trình này)"""
    if not _ANH_XA:
        return round(float(a), 3)
    c = 0.0
    for ga, gb, c0 in _ANH_XA:
        c = c0 + (gb - ga)
        if a < ga:
            return round(c0, 3)
        if a <= gb:
            return round(c0 + (a - ga), 3)
    return round(c, 3)


def giu_ai(catj):
    """1.2.23 (F-13): đoạn giữ của DÒNG THỜI GIAN AI ĐỌC khi viết mốc giây (`giu_doc`; cat-de-xuat.json ≤ 1.2.22 không có → `giu`).
    Mọi chỗ in giây thành phẩm cho AI (tóm tắt, bảng khung, kho video, công thức thử) ánh xạ theo đây — cong_thuc dời mốc từ đúng dòng
    thời gian này sang `giu` đang dùng, nên in lại sau khi đã cắt theo nhịp AI chọn cũng không bị dời hai lần."""
    if not isinstance(catj, dict):
        return []
    g = catj.get("giu_doc")
    if isinstance(g, list) and g:
        return [x for x in g if isinstance(x, dict)]
    return [x for x in (catj.get("giu") or []) if isinstance(x, dict)]


def dur_ai(catj, mac_dinh=0.0):
    """tổng thời lượng dòng thời gian AI đọc (giu_ai) | dur_sau | mac_dinh"""
    try:
        s = sum(float(g["b"]) - float(g["a"]) for g in giu_ai(catj))
    except (KeyError, TypeError, ValueError):
        s = 0.0
    return round(s, 3) if s > 0 else float((catj or {}).get("dur_sau") or mac_dinh or 0)


def nap_anh_xa(cat_json):
    """nạp ánh xạ từ cat-de-xuat.json (đường hoặc dict) để giay_tp dùng ở tiến trình khác"""
    global _ANH_XA
    d = chung.doc_json(cat_json, {}) if isinstance(cat_json, str) else (cat_json or {})
    _ANH_XA = [tuple(x) for x in d.get("anh_xa", [])]
    return giay_tp


def _nap_loi(loi_json, am16, du_an):
    if isinstance(loi_json, str):
        loi = chung.doc_json(loi_json, {}) or {}
        du_an = du_an or os.path.dirname(os.path.dirname(os.path.abspath(loi_json)))
    else:
        loi = loi_json or {}
    if not du_an:
        raise ValueError("cần du_an")
    dur = _dur_wav(am16) if am16 and os.path.isfile(am16) else 0.0
    dur = dur or float(loi.get("dur") or 0) or (loi["tu"][-1]["b"] if loi.get("tu") else 0.0)
    return loi, du_an, dur


def ngon_ngu_loi(loi):
    """1.2.23 (F-15): ngôn ngữ của lời trong loi.json — tệp ≤ 1.2.22 không có khoá = "vi" (khi đó Whisper bị ép vi); null = chưa rõ"""
    return (loi or {}).get("ngon_ngu", "vi")


def _phan_vi(ds, q):
    if not ds:
        return None
    ds = sorted(ds)
    return round(ds[min(len(ds) - 1, int(q * (len(ds) - 1) + 0.5))], 3)


def do_cat(loi, dur):
    """1.2.23 (F-13): SỐ ĐO để AI/kênh chọn nhịp cắt — không chọn gì: khoảng lặng an toàn (không dính lời), từ đệm, câu/cụm nói lặp"""
    tu, cau = loi.get("tu", []), loi.get("cau", [])
    lang = [b - a for a, b in _lang_an_toan(loi.get("lang", []), tu, dur)] if tu else []
    dem = [(float(d[1]) - float(d[0])) for d in loi.get("dem", [])]
    lap = []
    if tu:
        _tim_lap(tu, cau, lap)
    return {"lang": {"so": len(lang), "tong_giay": round(sum(lang), 3), "p50": _phan_vi(lang, 0.5), "p75": _phan_vi(lang, 0.75),
                     "p90": _phan_vi(lang, 0.9), "dai_nhat": round(max(lang), 3) if lang else None},
            "dem": {"so": len(dem), "tong_giay": round(sum(dem), 3)},
            "lap_ung_vien": lap[:60], "ngon_ngu": ngon_ngu_loi(loi),
            # F-15: từ đệm (lượt Whisper) + luật câu lặp mặc định chỉ cho tiếng Việt; ngôn ngữ khác AI tự bật bo_lap nếu muốn
            "bo_lap_mac_dinh": ngon_ngu_loi(loi) == "vi"}


def _giu_doc(giu_doc, giu_ds):
    """1.2.23 (F-13): đoạn giữ của dòng thời gian AI đọc lúc viết công thức. None (bước đọc gọi) → chính giu_ds lần này;
    cong_thuc tính lại theo nhịp AI chọn thì truyền giu_doc cũ để GIỮ nguyên (lần chuẩn hoá sau vẫn dời đúng từ dòng thời gian AI viết)"""
    ds = giu_ds if giu_doc is None else giu_doc
    return [{"src": int(g.get("src", 0) or 0), "a": round(float(g["a"]), 3), "b": round(float(g["b"]), 3)} for g in ds if isinstance(g, dict)]


def _chua_chon(loi_json, am16, du_an, src=0, giu_doc=None):
    """nhịp chưa chọn → cat-de-xuat.json giữ CẢ nguồn (ánh xạ đồng nhất) + số đo; AI/kênh chọn nhịp thì cong_thuc tính lại và dời mốc"""
    global _ANH_XA
    loi, du_an, dur = _nap_loi(loi_json, am16, du_an)
    giu_ds = [{"src": src, "a": 0.0, "b": round(dur, 3)}] if dur > 0 else []
    _, bang = tao_anh_xa(giu_ds)
    _ANH_XA = bang
    do = do_cat(loi, dur)
    ra = {"giu": giu_ds, "bo": [], "nhip": None, "nhip_nguon": "chua_chon", "dur_goc": round(dur, 3), "dur_sau": round(dur, 3),
          "anh_xa": [[round(a, 3), round(b, 3), round(c, 3)] for a, b, c in bang],
          "thong_ke": {"lang": 0, "dem": 0, "lap": 0, "ngan": 0, "keo_dai": 0, "mep_doi": 0}, "mep_doi": [], "lap_bo": [], "bo_lap": None,
          "co_loi": bool(loi.get("tu")), "do": do, "giu_doc": _giu_doc(giu_doc, giu_ds)}
    p = os.path.join(du_an, "doc", "cat-de-xuat.json")
    chung.ghi_json(p, ra)
    chung.log(du_an, f"cắt: CHƯA CHỌN nhịp → chưa cắt ({dur:.1f}s), chỉ đo: {do['lang']['so']} khoảng lặng ({do['lang']['tong_giay']}s), "
                     f"{do['dem']['so']} từ đệm, {len(do['lap_ung_vien'])} câu/cụm lặp — AI/kênh chọn cat_tu_dong để máy cắt")
    return p


def de_xuat(loi_json, am16, du_an=None, src=0, nhip=None, giu_doc=None):
    """loi_json: đường doc/loi.json (hoặc dict + du_an) → đường doc/cat-de-xuat.json
    {"giu":[{src,a,b}], "bo":[{a,b,ly_do}], "dur_goc", "dur_sau", "anh_xa":[[a,b,tp]], "nhip", "nhip_nguon"}
    nhip: AI/kênh truyền (tên trong NHIP | dict số | dict {nhip, trường đè}).
    1.2.23 (F-13): None → CHƯA CHỌN: không cắt (giu = cả nguồn), nhip_nguon="chua_chon", kèm `do` = số đo lặng/đệm/câu lặp cho AI chọn
    (trước: máy cắt sẵn theo "vua" và tóm tắt in thời lượng sau cắt đó → AI bị neo).
    giu_doc (tuỳ chọn, 1.2.23 F-13): đoạn giữ của dòng thời gian AI đã đọc khi viết mốc giây — ghi lại thành "giu_doc"; None (bước đọc)
    = chính đoạn giữ lần này. cong_thuc truyền giu_doc cũ khi đổi nhịp để mọi lần chuẩn hoá sau dời mốc từ đúng dòng thời gian đó."""
    if nhip is None or nhip == "":
        return _chua_chon(loi_json, am16, du_an, src, giu_doc=giu_doc)
    nhip_nguon = "ai"
    global _ANH_XA
    loi, du_an, dur = _nap_loi(loi_json, am16, du_an)
    tu, cau = loi.get("tu", []), loi.get("cau", [])
    ts = _tham_so(nhip, lap_mac_dinh=ngon_ngu_loi(loi) == "vi")   # 1.2.23 (F-15): luật câu lặp mặc định chỉ cho tiếng Việt
    ts = _so_theo_nguoi_noi(nhip, ts, loi)                          # 1.4.2 (L03-9)
    lang_toi_da, lang_giu, cat_dem = ts["lang_toi_da"], ts["lang_giu"], ts["cat_dem"]
    bo_lap, doan_toi_thieu = ts["bo_lap"], ts["doan_toi_thieu"]       # 1.2.23 (F-12): AI/kênh tắt luật lặp bằng cat_tu_dong.bo_lap=false
    lap_bo = []
    bo = []
    if tu:
        for a, b in _lang_an_toan(loi.get("lang", []), tu, dur):
            if b - a > lang_toi_da:
                bo.append([a + lang_giu / 2, b - lang_giu / 2, "lang"])
        if cat_dem:                 # "dem": ờ/à/ừm (lượt một + lượt hai nghe lại đoạn nghi) và đuôi từ đệm kéo dài ("keo_dai …")
            for d in loi.get("dem", []):
                bo.append([float(d[0]), float(d[1]), "dem"])
        if bo_lap:
            bo.extend(_tim_lap(tu, cau, lap_bo))
    bo = _gop(bo)
    # đoạn giữ = phần bù
    giu, truoc = [], 0.0
    for a, b, _ in bo:
        if a > truoc:
            giu.append([truoc, a])
        truoc = max(truoc, b)
    if dur > truoc:
        giu.append([truoc, dur])
    # gộp đoạn giữ cách nhau < 0.15 s (xoá vết cắt tí hon)
    g2 = []
    for g in giu:
        if g2 and g[0] - g2[-1][1] < GOP_DUOI:
            g2[-1][1] = g[1]
        else:
            g2.append(list(g))
    # bỏ đoạn giữ < 0.6 s (đánh dấu "ngan") — trừ khi đoạn chứa chữ thật (cắt ờ dày đặc dễ để lại mảnh ngắn có lời)
    dem_ds = [(float(d[0]), float(d[1])) for d in loi.get("dem", [])] if cat_dem else []
    giua_chu = [(float(t["a"]) + float(t["b"])) / 2 for t in tu]
    giua_chu = [m for m in giua_chu if not any(a <= m <= b for a, b in dem_ds)]
    giu = []
    for g in g2:
        if g[1] - g[0] >= doan_toi_thieu or (len(g2) == 1) or any(g[0] <= m <= g[1] for m in giua_chu):
            giu.append(g)
        else:
            bo.append([g[0], g[1], "ngan"])
    bo = [d for d in _gop(bo) if not any(d[0] < g[1] and d[1] > g[0] for g in giu)]
    giu_ds = [{"src": src, "a": round(a, 3), "b": round(b, 3)} for a, b in giu]
    # 1.2.22: mép còn tiếng nói (mốc Whisper của từ đệm/lặp/kéo dài lệch 50–150 ms) → dời về chỗ lặng thật gần nhất, không lấn từ đang giữ
    doi_mep = []
    if tu and am16 and os.path.isfile(am16):
        try:
            from doc import mep as _mep
            giu_ds, doi_mep = _mep.lam_min(giu_ds, tu, _mep.Do(am16), src=src)
        except Exception as ex:
            chung.log(du_an, f"không đo được mép cắt ({ex}) — giữ mép theo mốc lời")
    bo_ds = [{"a": round(a, 3), "b": round(b, 3), "ly_do": l} for a, b, l in bo]
    _, bang = tao_anh_xa(giu_ds)
    _ANH_XA = bang
    dur_sau = sum(g["b"] - g["a"] for g in giu_ds)
    ra = {"giu": giu_ds, "bo": bo_ds, "nhip": nhip, "nhip_nguon": nhip_nguon, "co_loi": bool(tu), "dur_goc": round(dur, 3), "dur_sau": round(dur_sau, 3),
          "anh_xa": [[round(a, 3), round(b, 3), round(c, 3)] for a, b, c in bang],
          "thong_ke": {"lang": sum(1 for d in bo_ds if d["ly_do"] == "lang"), "dem": sum(1 for d in bo_ds if d["ly_do"] == "dem"),
                       "lap": sum(1 for d in bo_ds if d["ly_do"] == "lap"), "ngan": sum(1 for d in bo_ds if d["ly_do"] == "ngan"),
                       "keo_dai": sum(1 for d in loi.get("dem", []) if cat_dem and str(d[2]).startswith("keo_dai")),
                       "mep_doi": len(doi_mep)},
          "mep_doi": doi_mep,
          # 1.2.23 (F-12): câu/cụm bị bỏ vì LẶP kèm lời — để AI thấy lời đã mất (tóm tắt chỉ in lời SAU cắt) và tắt bằng bo_lap=false nếu sai
          "lap_bo": [x for x in lap_bo if any(d["ly_do"] == "lap" and d["a"] < x["b"] and d["b"] > x["a"] for d in bo_ds)],
          "bo_lap": bo_lap,
          "giu_doc": _giu_doc(giu_doc, giu_ds)}
    p = os.path.join(du_an, "doc", "cat-de-xuat.json")
    chung.ghi_json(p, ra)
    chung.log(du_an, f"cắt đề xuất (nhịp {nhip}, AI/kênh chọn): "
                     f"{dur:.1f}s → {dur_sau:.1f}s, {len(giu_ds)} đoạn giữ, bỏ {ra['thong_ke']}")
    return p


if __name__ == "__main__":
    print(de_xuat(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None))
