# -*- coding: utf-8 -*-
"""1.2.22 — GIỐNG MẪU BAO NHIÊU %: so thành phẩm (ke-hoach.json — đúng thứ máy đã dựng) với video mẫu (bản ghi thi công
ban-ghi.json + so-lieu.json của bộ học — cùng ngôn ngữ lớp khoi/chu/the). Máy chỉ ĐO độ gần từng mặt; không phán giống là tốt
hay khác là xấu — người dùng chọn mức giống (sát mẫu / lấy ý / tham khảo), AI đọc số để quyết sửa hay giữ.

    kq = so(du_an, thu_mau=None)  → {"tong": %, "mat": [{ma, ten, phan_tram, mau, minh}], "giong": [...], "khac": [...]} | None
    dong_tom_tat(kq) → [dòng in cho AI / người dùng]
Mỗi mặt cho % = độ chồng hai phân bố (histogram) hoặc tỉ lệ nhỏ/lớn của hai con số; % chung = trung bình các mặt đo được
(trọng số đều; hồ sơ kênh đặt `so_mau_trong_so` {ma: số} thì dùng của kênh).
"""
import os, sys, glob, math
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import chung

KIEU_CHU = ("chu", "khoi", "the")
DOI_KIEU = {"word_by_word": "pop", "mask_reveal": "wipe", "doi_ky_tu": "typewriter", None: "none", "": "none"}


def _ti_le(a, b):
    a, b = abs(float(a or 0)), abs(float(b or 0))
    if a == 0 and b == 0:
        return 100.0
    return round(100.0 * min(a, b) / max(a, b), 0)


def _chong(da, db):
    """độ chồng hai phân bố {khoá: số đếm} → %"""
    ta, tb = sum(da.values()), sum(db.values())
    if not ta and not tb:
        return 100.0
    if not ta or not tb:
        return 0.0
    return round(100.0 * sum(min(da.get(k, 0) / ta, db.get(k, 0) / tb) for k in set(da) | set(db)), 0)


def _trung_vi(xs):
    xs = sorted(x for x in xs if x is not None)
    return xs[len(xs) // 2] if xs else None


def _hex_lab(h):
    try:
        h = str(h).lstrip("#")[:6]
        r, g, b = (int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    except Exception:
        return None
    f = lambda c: ((c + 0.055) / 1.055) ** 2.4 if c > 0.04045 else c / 12.92
    r, g, b = f(r), f(g), f(b)
    x = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883
    t = lambda v: v ** (1 / 3) if v > 0.008856 else 7.787 * v + 16 / 116
    return 116 * t(y) - 16, 500 * (t(x) - t(y)), 200 * (t(y) - t(z))


def _dong(l):
    nd = l.get("noi_dung") if isinstance(l.get("noi_dung"), dict) else {}
    ds = nd.get("dong") if isinstance(nd.get("dong"), list) else []
    return [d for d in ds if isinstance(d, dict)] or [nd]


def _cum(l, W, H, mau_ghi=False, cao_co=None):
    """một lớp chữ → {t0, t1, x, y, co, vao, dai_vao, mau[]} (vị trí chuẩn hoá theo khung; co = cỡ chữ / CAO KHUNG).
    1.2.23 (J-17): cụm của BẢN GHI mẫu (mau_ghi) KHÔNG chia cao nguồn của mẫu (trước: mẫu 720×1280 → cỡ phóng ×1,5, 576×1024 → ×1,9;
    AI tăng cỡ chữ video khách để "giống mẫu"). Đơn vị cỡ của bản ghi: bản ghi ≥ 3 (J-06) — `co` = px của khung bản ghi (cao
    khung_ban_ghi[1]: dọc 1920, ngang 1080, 4:5 1350, vuông 1080), `_do.co_ti_le_cao` = cỡ / cao khung → dùng thẳng tỉ lệ (thiếu thì
    co ÷ cao `_do.khung` của dòng); bản ghi cũ (không khung_ban_ghi) — `co` = co_uoc_1920 → ÷ 1920.
    `cao_co` = cao khung là đơn vị của `co` (so() truyền theo phiên bản bản ghi; None → H)."""
    ds = _dong(l)
    anim = l.get("anim") if isinstance(l.get("anim"), dict) else {}
    a0 = ds[0].get("anim") if isinstance(ds[0].get("anim"), dict) else {}
    vao = (anim.get("vao") or a0.get("vao") or {}) if isinstance(anim.get("vao") or a0.get("vao") or {}, dict) else {}
    do = ds[0].get("_do") if isinstance(ds[0].get("_do"), dict) else {}
    kieu = do.get("vao") if mau_ghi and do.get("vao") else vao.get("kieu")
    x = y = None
    hop = do.get("hop")
    if isinstance(hop, list) and len(hop) == 4:
        x, y = (hop[0] + hop[2]) / 2, (hop[1] + hop[3]) / 2
    else:
        vt = l.get("vi_tri") if isinstance(l.get("vi_tri"), dict) else {}
        if vt.get("x") is not None and vt.get("y") is not None and str(vt.get("so_voi") or "khung") == "khung":
            x, y = float(vt["x"]), float(vt["y"])
            x, y = (x / W, y / H) if x > 1.5 or y > 1.5 else (x, y)
    if mau_ghi:
        tl = []
        for d in ds:
            dd = d.get("_do") if isinstance(d.get("_do"), dict) else {}
            if isinstance(dd.get("co_ti_le_cao"), (int, float)) and dd["co_ti_le_cao"] > 0:
                tl.append(float(dd["co_ti_le_cao"]))
            elif isinstance(d.get("co"), (int, float)) and d["co"] > 0:
                kd = dd.get("khung")
                cao_d = float(kd[1]) if isinstance(kd, list) and len(kd) == 2 and isinstance(kd[1], (int, float)) and kd[1] > 0 \
                    else float(cao_co or H or 0)
                if cao_d > 0:
                    tl.append(float(d["co"]) / cao_d)
        co_tl = max(tl) if tl else None
    else:
        co = max([float(d.get("co")) for d in ds if isinstance(d.get("co"), (int, float))] or [0]) or \
            (float((l.get("kieu_dang") or {}).get("co")) if isinstance((l.get("kieu_dang") or {}).get("co"), (int, float)) else None)
        cao = float(cao_co or H or 0)
        co_tl = (co / cao) if (co and cao) else None
    return {"t0": float(l.get("t0") or 0), "t1": float(l.get("t1") or 0), "x": x, "y": y, "co": co_tl,
            "vao": DOI_KIEU.get(kieu, kieu or "none"), "dai_vao": vao.get("dai"),
            "mau": [d.get("mau") for d in ds if isinstance(d.get("mau"), str)]}


def _o(x, y):
    return (min(2, int(x * 3)), min(4, int(y * 5))) if x is not None and y is not None and 0 <= x <= 1 and 0 <= y <= 1 else None


def _cung_luc(cs):
    ev = sorted([(c["t0"], 1) for c in cs] + [(c["t1"], -1) for c in cs])
    m = n = 0
    for _, d in ev:
        n += d; m = max(m, n)
    return m


def tim_mau(du_an):
    """thư mục mẫu để so: <dự án>/mau (mẫu gắn trong tin nhắn) → bài học kênh đang bật (tìm thư mục học theo tên nguồn)"""
    tm = os.path.join(du_an, "mau")
    if os.path.isfile(os.path.join(tm, "ban-ghi.json")):
        return tm
    viec = chung.doc_json(os.path.join(du_an, "viec.json")) or {}
    hs = viec.get("ho_so")
    if not hs:
        return None
    bai = sorted(glob.glob(os.path.join(chung.duong("ho_so"), hs, "hoc", "*.json")), key=os.path.getmtime, reverse=True)
    for f in bai:
        b = chung.doc_json(f) or {}
        if b.get("bat", True) and b.get("nguon"):
            goc = os.path.expanduser(os.environ.get("STUDIO_DATA") or "~/.studio-edit-video")   # thư mục dữ liệu của Studio (tab Học lưu ở đây)
            ung = sorted(glob.glob(os.path.join(goc, "hoc", hs, "*", str(b["nguon"]), "ban-ghi.json")), key=os.path.getmtime)
            if ung:
                return os.path.dirname(ung[-1])
    return None


def so(du_an, thu_mau=None):
    tm = thu_mau or tim_mau(du_an)
    kh = chung.doc_json(os.path.join(du_an, "ke-hoach.json")) or {}
    bg = chung.doc_json(os.path.join(tm, "ban-ghi.json")) if tm else None
    if not (kh and bg):
        return None
    sl = chung.doc_json(os.path.join(tm, "so-lieu.json")) or {}
    W, H = (kh.get("khung") or [1080, 1920])[:2]
    Wm, Hm = (bg.get("khung") or [sl.get("w") or 1080, sl.get("h") or 1920])[:2]
    # J-17: px trong bản ghi (cỡ, vi_tri dự phòng) theo khung BẢN GHI, không theo cỡ nguồn của mẫu. Bản ghi ≥ 3 (J-06) có khung_ban_ghi
    # (đúng tỉ lệ nguồn, cạnh ngắn 1080); bản ghi cũ: cỡ = co_uoc_1920 (quy về cao 1920)
    kb = bg.get("khung_ban_ghi")
    if isinstance(kb, list) and len(kb) == 2 and all(isinstance(v, (int, float)) and v > 0 for v in kb):
        Wm, Hm = kb
        cao_co_m = float(kb[1])
    else:
        cao_co_m = 1920.0
    dur = float(kh.get("dur") or 0) or 1.0
    dur_m = float(bg.get("dur") or sl.get("dur") or 0) or 1.0
    minh = [_cum(l, W, H) for l in kh.get("lop") or [] if isinstance(l, dict) and l.get("kieu") in KIEU_CHU and not str(l.get("id", "")).startswith("pd")]
    mau = [_cum(l, Wm, Hm, mau_ghi=True, cao_co=cao_co_m) for l in bg.get("cum") or [] if isinstance(l, dict)]
    mat = []

    def them(ma, ten, pt, a, b):
        if pt is not None:
            mat.append({"ma": ma, "ten": ten, "phan_tram": float(pt), "mau": a, "minh": b})

    # 1. nhịp cắt: cú cắt hình/phút (mẫu: số đo cắt cảnh; mình: mối cat + mép lớp video/B-roll + chuyển cảnh)
    cat_m = (sl.get("so_cat") if sl.get("so_cat") is not None else len(bg.get("cat") or [])) / dur_m * 60
    bien = set()
    for l in kh.get("lop") or []:
        if isinstance(l, dict) and l.get("kieu") == "video":
            bien |= {round(float(l.get("t0") or 0), 1), round(float(l.get("t1") or 0), 1)}
    cat_n = (max(0, len(kh.get("cat") or []) - 1) + len(bien) + len(kh.get("chuyen_canh") or [])) / dur * 60
    them("nhip_cat", "nhịp cắt", _ti_le(cat_m, cat_n), f"{cat_m:.0f} cắt/phút", f"{cat_n:.0f} cắt/phút")
    # 2. mật độ chữ: cụm/phút + nhiều nhất cùng lúc
    if mau or minh:
        a, b = len(mau) / dur_m * 60, len(minh) / dur * 60
        ca, cb = _cung_luc(mau), _cung_luc(minh)
        them("mat_do", "mật độ chữ", round((_ti_le(a, b) + _ti_le(ca, cb)) / 2), f"{a:.0f} cụm/phút, ≤{ca} cùng lúc", f"{b:.0f} cụm/phút, ≤{cb} cùng lúc")
    # 3. vị trí chữ trên khung (lưới 3×5)
    oa = {}; ob = {}
    for c in mau:
        k = _o(c["x"], c["y"]); oa[k] = oa.get(k, 0) + 1 if k else oa.get(k, 0)
    for c in minh:
        k = _o(c["x"], c["y"]); ob[k] = ob.get(k, 0) + 1 if k else ob.get(k, 0)
    oa.pop(None, None); ob.pop(None, None)
    if oa and ob:
        them("vi_tri", "vị trí chữ", _chong(oa, ob), f"{len(oa)} vùng", f"{len(ob)} vùng")
    # 4. cỡ chữ (cỡ chữ lớn nhất / cao khung, trung vị) — cả hai cùng đơn vị tỉ lệ cao khung, in quy về khung cao 1920 (J-17)
    ca, cb = _trung_vi([c["co"] for c in mau]), _trung_vi([c["co"] for c in minh])
    if ca and cb:
        them("co_chu", "cỡ chữ", _ti_le(ca, cb), f"{ca * 1920:.0f}px/1920", f"{cb * 1920:.0f}px/1920")
    # 5. kiểu chữ hiện ra + 6. thời lượng hiệu ứng vào
    ka, kb = {}, {}
    for c in mau:
        ka[c["vao"]] = ka.get(c["vao"], 0) + 1
    for c in minh:
        kb[c["vao"]] = kb.get(c["vao"], 0) + 1
    if ka and kb:
        top = lambda d: ", ".join(k for k, _ in sorted(d.items(), key=lambda x: -x[1])[:3])
        them("kieu_vao", "kiểu chữ hiện ra", _chong(ka, kb), top(ka), top(kb))
    da, db = _trung_vi([c["dai_vao"] for c in mau if isinstance(c["dai_vao"], (int, float))]), _trung_vi([c["dai_vao"] for c in minh if isinstance(c["dai_vao"], (int, float))])
    if da and db:
        them("dai_vao", "tốc độ chữ hiện", _ti_le(da, db), f"{da:.2f}s", f"{db:.2f}s")
    # 7. màu chữ: mỗi màu của mẫu → màu gần nhất của mình (ΔE76); % = 100 − ΔE trung bình
    ma_ = [x for x in (_hex_lab(m) for c in mau for m in c["mau"]) if x]
    mb_ = [x for x in (_hex_lab(m) for c in minh for m in c["mau"]) if x]
    if ma_ and mb_:
        de = sum(min(math.dist(a, b) for b in mb_) for a in ma_) / len(ma_)
        them("mau", "màu chữ", max(0.0, round(100 - de)), f"{len(set(m for c in mau for m in c['mau']))} màu", f"{len(set(m for c in minh for m in c['mau']))} màu")
    # 8. camera: cú phóng (punch)/phút
    pa = len(bg.get("punch") or []) / dur_m * 60
    pb = sum(1 for k in kh.get("camera") or [] if isinstance(k, dict) and float(k.get("z") or 1) > 1.005) / dur * 60
    them("camera", "phóng/thu khung", _ti_le(pa, pb), f"{pa:.1f}/phút", f"{pb:.1f}/phút")
    # 9. nháy sáng (flash)/phút
    fa = len(bg.get("flash") or []) / dur_m * 60
    fb = sum(1 for c in kh.get("chuyen_canh") or [] if isinstance(c, dict) and c.get("kieu") == "flash") / dur * 60
    them("flash", "nháy sáng", _ti_le(fa, fb), f"{fa:.1f}/phút", f"{fb:.1f}/phút")
    # 10. tiếng động: tỉ lệ cụm chữ có tiếng lúc vào (mẫu: ngữ pháp đo) vs mình (sfx trùng mốc vào của lớp ± 0,15 s)
    np_ = chung.doc_json(os.path.join(tm, "ngu-phap.json")) or {}
    ta = (np_.get("tieng_dong") or {}).get("ti_le_cum_co_tieng")
    if ta is not None and minh:
        sfx_t = [float(s.get("t") or 0) for s in (kh.get("am") or {}).get("sfx") or [] if isinstance(s, dict)]
        co = [l for l in kh.get("lop") or [] if isinstance(l, dict) and l.get("kieu") in KIEU_CHU and not str(l.get("id", "")).startswith("pd")]
        tb = sum(1 for l in co if (l.get("am") or {}).get("vao") or any(abs(t - float(l.get("t0") or 0)) <= 0.15 for t in sfx_t)) / max(1, len(co))
        them("tieng", "tiếng động theo chữ", _ti_le(ta, tb), f"{ta * 100:.0f}% cụm có tiếng", f"{tb * 100:.0f}% cụm có tiếng")
    if not mat:
        return None
    hs = (chung.doc_json(os.path.join(chung.duong("ho_so"), (chung.doc_json(os.path.join(du_an, "viec.json")) or {}).get("ho_so") or "", "ho-so.json")) or {})
    ts = hs.get("so_mau_trong_so") if isinstance(hs.get("so_mau_trong_so"), dict) else {}
    tong_ts = sum(float(ts.get(m["ma"], 1)) for m in mat)
    tong = round(sum(m["phan_tram"] * float(ts.get(m["ma"], 1)) for m in mat) / max(1e-6, tong_ts))
    xep = sorted(mat, key=lambda m: -m["phan_tram"])
    return {"tong": tong, "mat": mat, "giong": [m["ten"] for m in xep if m["phan_tram"] >= 70][:4],
            "khac": [m["ten"] for m in reversed(xep) if m["phan_tram"] < 50][:4], "mau": tm, "trong_so": ts or "deu"}


def dong_tom_tat(kq):
    if not kq:
        return []
    ra = [f"GIỐNG MẪU {kq['tong']:.0f}% (máy đo, mỗi mặt = độ chồng mẫu ↔ thành phẩm):"]
    ra.append("  " + " · ".join(f"{m['ten']} {m['phan_tram']:.0f}% (mẫu {m['mau']} | mình {m['minh']})" for m in kq["mat"]))
    if kq["giong"]:
        ra.append("  giống ở: " + ", ".join(kq["giong"]))
    if kq["khac"]:
        ra.append("  khác ở: " + ", ".join(kq["khac"]))
    return ra


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    k = so(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
    print("\n".join(dong_tom_tat(k)) or "không có mẫu để so")
