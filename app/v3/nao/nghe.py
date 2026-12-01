# -*- coding: utf-8 -*-
"""1.2.22 — "TAI" CHO AI: AI (Claude) không nhận tệp âm thanh → máy đổi tiếng thành SỐ + ẢNH để AI đọc. Máy chỉ ĐO và VẼ,
không phán hay/dở, không ngưỡng thẩm mỹ.

ban_do(du_an) → (dung/ban-do-nghe.jpg | None, [dòng số đo])   — 1.2.23: không ném lỗi (lỗi thành dòng "NGHE · …")
    Trộn riêng từng nhánh (giọng · nhạc · sfx) bằng đúng bộ lọc của dung/am.py, CẢ BA trong một lượt ffmpeg đọc theo luồng
    (có tiến độ + canh treo) → đường mức theo thời gian (RMS 50 ms); video dài thêm ảnh chi tiết dung/ban-do-nghe/trang-NN.jpg:
    dải giọng, dải nhạc, vạch từng SFX (tên tệp), vạch mối cắt. Số đo: nhạc thấp hơn giọng bao nhiêu dB lúc có lời / lúc nghỉ,
    SFX nào nổ lúc đang có lời, SFX dày nhất trong 5 s, mối cắt.
ung_vien(du_an) → (dung/ung-vien-nghe.jpg | None, số câu tra)
    Mỗi câu tra kho tiếng (sfx/nhạc) trong ke-hoach.tra_kho: 5 ứng viên, mỗi ứng viên một ô sóng + phổ (đen = lặng, sáng = to;
    dưới = trầm, trên = bổng) + chữ ký đo được. Ô đang dùng viền vàng. AI muốn đổi → ghi id ứng viên vào công thức.
"""
import os, re, sys, json, subprocess, copy
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import chung

SR = 16000
CUA = 0.05             # mức theo thời gian: RMS 50 ms
KHONG_O = 0x08000000 if os.name == "nt" else 0


def _font(co=13):
    from doc.khung import _font as f_
    return f_(co)


def _giai_ma(cmd, timeout=300):
    r = subprocess.run(chung.lenh_ngan(cmd), capture_output=True, timeout=timeout, creationflags=KHONG_O)
    return np.frombuffer(r.stdout, dtype="<f4")


def _tep_pcm(p, giay=None, sr=SR):
    cmd = [chung.duong("ffmpeg"), "-v", "error", "-nostdin"] + (["-t", f"{giay:.2f}"] if giay else []) + \
          ["-i", p, "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"]
    return _giai_ma(cmd)


def _bo_loc(du_an, kh):
    """bộ lọc trộn THẬT của dung/am.py (mức sfx/nhạc đặt theo giọng như lúc dựng) → (inputs, [đoạn lọc trừ dòng trộn cuối], [nhãn kênh])"""
    import re
    from dung import ghep, am as A
    k2 = copy.deepcopy(kh)
    nguon = ghep.nguon_cua(k2, du_an)
    cat = ghep.cat_cua(k2, du_an, nguon)
    tong = sum(float(s["b"]) - float(s["a"]) for s in cat) or float(k2.get("dur") or 0)
    nam = ghep.nguon_am_cua(k2, du_an, nguon)
    inp, fl, mp = A.bo_loc_am(k2, cat, nam, None, du_an=du_an, tong_dai=tong)
    if not mp:
        return None
    phan = fl.split(";")
    m = re.match(r"^((?:\[[^\]]+\])+)", phan[-1])
    return inp, phan[:-1], re.findall(r"\[[^\]]+\]", m.group(1)) if m else []


def _ten_nhanh(l, giu):
    """nhãn kênh của dòng trộn cuối (dung/am.py) thuộc làn nào. Làn giọng = giọng gốc ([giong…]) + lời đọc chèn ([ld<i>…], 1.2.23 X-LOIDOC)."""
    if giu == "giong":
        return l.startswith("[giong") or bool(re.match(r"\[ld\d", l))
    return l.startswith("[" + giu)


def _do_luong(cmd, du_an, buoc, so_kenh, dur=None):
    """chạy ffmpeg ra f32le `so_kenh` kênh SR Hz qua stdout, đọc THEO LUỒNG → mức RMS 50 ms từng kênh (list mảng dB).
    Không gom cả tiếng vào RAM; có tiến độ + canh 'không tiến' (nao.kiem._chay_do). ffmpeg lỗi/treo → RuntimeError có lý do."""
    from nao.kiem import _chay_do
    n = max(1, int(SR * CUA))
    khung = n * so_kenh                                        # số mẫu (xen kẽ kênh) của một ô 50 ms
    tt = {"du": b"", "le": np.zeros(0, np.float32), "o": []}

    def _nhan(b):
        b = tt["du"] + b
        k = len(b) // 4 * 4
        tt["du"] = b[k:]
        x = np.frombuffer(b[:k], dtype="<f4")
        if len(tt["le"]):
            x = np.concatenate([tt["le"], x])
        m = len(x) // khung
        if m:
            a = x[: m * khung].astype(np.float64).reshape(m, n, so_kenh)
            tt["o"].append((a * a).mean(axis=1))                # (m, so_kenh) bình phương trung bình mỗi ô
        tt["le"] = x[m * khung:].copy()
    ma, err, _ = _chay_do(cmd, du_an, buoc, dur=dur, doc_mau=_nhan, byte_moi_giay=SR * 4 * so_kenh)
    if ma != 0:
        ma_s = ma - (1 << 32) if isinstance(ma, int) and ma >= (1 << 31) else ma
        raise RuntimeError(f"ffmpeg {buoc} dừng (mã {ma_s}): " + " | ".join(x for x in err.strip().splitlines()[-3:])[-300:])
    if not tt["o"]:
        return [None] * so_kenh
    ms = np.concatenate(tt["o"], axis=0)
    return [20 * np.log10(np.sqrt(ms[:, c] + 1e-12) + 1e-9) for c in range(so_kenh)]


def _nhanh(bl, giu, du_an=None, dur=None):
    """mức theo thời gian của MỘT nhánh (giu: 'giong' | 'nhac' | 'sfx') — tách từ bộ lọc trộn thật (dự phòng khi lượt chung lỗi)"""
    if not bl:
        return None
    inp, phan, nhan = bl
    lay = [l for l in nhan if _ten_nhanh(l, giu)]
    if not lay:
        return None
    # giữ NGUYÊN dòng trộn (cùng thứ tự nhánh, duration=first theo giọng), nhánh khác hạ về 0 — không dùng anullsink: nhánh giọng
    # tách đôi (asplit) cho bộ né nhạc, bỏ một nửa vào anullsink làm đồ thị lọc kẹt chờ nhau
    them, vao = [], []
    for i, l in enumerate(nhan):
        if l in lay:
            vao.append(l)
        else:
            them.append(f"{l}volume=0[z{i}]"); vao.append(f"[z{i}]")
    them.append("".join(vao) + (f"amix=inputs={len(vao)}:normalize=0:duration=first:dropout_transition=0[o]" if len(vao) > 1 else "anull[o]"))
    r = _do_luong([chung.duong("ffmpeg"), "-v", "error", "-nostdin", *inp, "-filter_complex", ";".join(phan + them), "-map", "[o]",
                   "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], du_an, f"bản đồ nghe ({giu})", 1, dur)[0]
    return r if r is not None and len(r) else None


def _cac_nhanh(bl, du_an=None, dur=None):
    """1.2.23 (I-26, T3-13): mức giọng · nhạc · sfx trong MỘT lượt ffmpeg — mỗi nhãn của dòng trộn tách (asplit) cho từng nhánh, nhánh
    khác hạ về 0 như _nhanh, ba đầu ra mono SR ghép (amerge) thành 3 kênh f32le đọc theo luồng. Trước: 3 lượt giải mã cả đồ thị, mỗi
    lượt hạn 600 s, không tiến độ. Lượt chung lỗi → đo TỪNG nhánh riêng (nhánh lỗi thì thiếu nhánh đó, nhánh khác vẫn vẽ).
    → ({giu: mảng dB | None}, [dòng lỗi])"""
    ra = {"giong": None, "nhac": None, "sfx": None}
    if not bl:
        return ra, []
    inp, phan, nhan = bl
    co = [g for g in ("giong", "nhac", "sfx") if any(_ten_nhanh(l, g) for l in nhan)]
    if not co:
        return ra, []
    them = []
    for i, l in enumerate(nhan):
        them.append(f"{l}asplit={len(co)}" + "".join(f"[t{i}{g}]" for g in co) if len(co) > 1 else f"{l}anull[t{i}{co[0]}]")
    for g in co:
        vao = []
        for i, l in enumerate(nhan):
            if _ten_nhanh(l, g):
                vao.append(f"[t{i}{g}]")
            else:
                them.append(f"[t{i}{g}]volume=0[z{i}{g}]"); vao.append(f"[z{i}{g}]")
        tron = f"amix=inputs={len(vao)}:normalize=0:duration=first:dropout_transition=0," if len(vao) > 1 else ""
        them.append("".join(vao) + tron + f"aresample={SR},aformat=sample_fmts=flt:sample_rates={SR}:channel_layouts=mono[o{g}]")
    them.append("".join(f"[o{g}]" for g in co) + (f"amerge=inputs={len(co)}[o]" if len(co) > 1 else "anull[o]"))
    loi = []
    try:
        muc = _do_luong([chung.duong("ffmpeg"), "-v", "error", "-nostdin", *inp, "-filter_complex", ";".join(phan + them), "-map", "[o]",
                         "-f", "f32le", "-"], du_an, "bản đồ nghe", len(co), dur)
        for g, v in zip(co, muc):
            ra[g] = v if v is not None and len(v) else None
        return ra, loi
    except Exception as ex:
        chung.log(du_an, f"bản đồ nghe: lượt đo chung lỗi ({type(ex).__name__}: {str(ex)[:200]}) → đo từng nhánh")
    for g in co:
        try:
            ra[g] = _nhanh(bl, g, du_an, dur)
        except Exception as ex:
            loi.append(f"NGHE · không đo được nhánh {g}: {type(ex).__name__}: {str(ex)[:200]}")
    return ra, loi


def phach(p, giay=None):
    """mốc PHÁCH của một tệp nhạc (giây trong tệp) — dò bằng độ tăng phổ (spectral flux) + tự tương quan (60–180 BPM) + pha khớp nhất.
    1.2.23 (I-27): mặc định dò trên TOÀN tệp (trước chỉ 240 s đầu). → (bpm | None, [giây]). Chỉ đo, không chọn hộ chỗ cắt."""
    try:
        bpm, moc, _ = _phach_day(p, giay)
    except Exception as ex:
        chung.log(None, f"dò phách: {type(ex).__name__}: {str(ex)[:200]}")
        return None, []
    return bpm, moc


def _phach_day(p, giay=None, du_an=None):
    """phach() đầy đủ: giải mã theo luồng, phổ tính từng khối (RAM không theo độ dài bài); ffmpeg lỗi → RuntimeError.
    → (bpm | None, [giây trong tệp], độ dài tệp giây | None)"""
    from nao.kiem import _chay_do
    nf, hop = 1024, SR // 100                                      # 100 khung/giây
    cua_so = np.hanning(nf)
    tt = {"du": b"", "buf": np.zeros(0, np.float32), "truoc": None, "flux": [], "so_mau": 0}

    def _khoi(x):
        so_k = (len(x) - nf) // hop + 1 if len(x) >= nf else 0
        for a in range(0, so_k, 2048):
            b = min(so_k, a + 2048)
            idx = np.arange(nf)[None, :] + hop * np.arange(a, b)[:, None]
            S = np.log1p(np.abs(np.fft.rfft(x[idx] * cua_so, axis=1)))
            if tt["truoc"] is not None:
                S = np.vstack([tt["truoc"][None, :], S])
            elif len(S) < 2:
                tt["truoc"] = S[-1]
                continue
            tt["flux"].append(np.maximum(0, np.diff(S, axis=0)).sum(axis=1))
            tt["truoc"] = S[-1]
        return x[so_k * hop:] if so_k else x

    def _nhan(b):
        b = tt["du"] + b
        k = len(b) // 4 * 4
        tt["du"] = b[k:]
        x = np.frombuffer(b[:k], dtype="<f4")
        tt["so_mau"] += len(x)
        x = np.concatenate([tt["buf"], x]) if len(tt["buf"]) else x
        if len(x) >= nf + hop * 4096:
            tt["buf"] = _khoi(x).copy()
        else:
            tt["buf"] = x.copy()
    cmd = [chung.duong("ffmpeg"), "-v", "error", "-nostdin"] + (["-t", f"{giay:.2f}"] if giay else []) + \
          ["-i", p, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"]
    ma, err, _ = _chay_do(cmd, du_an, "dò phách", doc_mau=_nhan, byte_moi_giay=SR * 4)
    if ma != 0:
        ma_s = ma - (1 << 32) if isinstance(ma, int) and ma >= (1 << 31) else ma
        raise RuntimeError(f"ffmpeg đọc nhạc dừng (mã {ma_s}): " + " | ".join(err.strip().splitlines()[-2:])[-240:])
    if len(tt["buf"]) >= nf:
        _khoi(tt["buf"])
    dai = tt["so_mau"] / float(SR) if tt["so_mau"] else None
    if tt["so_mau"] < SR * 4 or not tt["flux"]:
        return None, [], dai
    flux = np.concatenate(tt["flux"])
    if len(flux) < 400:
        return None, [], dai
    flux = (flux - flux.mean()) / (flux.std() + 1e-9)
    lo, hi = int(100 * 60 / 180), int(100 * 60 / 60)
    ac = np.array([np.dot(flux[:-l], flux[l:]) / (len(flux) - l) for l in range(lo, hi + 1)])
    # trọng số log-chuẩn quanh 120 BPM (σ 1 quãng tám) — chỉ để chọn đúng quãng tám (tránh nhân đôi/chia đôi nhịp), như các bộ dò phách phổ biến
    bpm_l = 6000.0 / np.arange(lo, hi + 1)
    lag = lo + int(np.argmax(np.maximum(ac, 0) * np.exp(-0.5 * (np.log2(bpm_l / 120.0)) ** 2)))
    pha = max(range(lag), key=lambda o: flux[o::lag].sum())
    moc = []
    i = pha
    while i < len(flux):
        a, b = max(0, i - 3), min(len(flux), i + 4)
        moc.append(round((a + int(np.argmax(flux[a:b])) + 1) * hop / SR, 3))
        i += lag
    return round(6000.0 / lag, 1), moc, dai


def _phach_dem(p, du_an=None):
    """phach() có đệm theo (đường, cỡ, giờ sửa) trong <du_an>/dung/phach-tep.json — bài dài không dò lại mỗi lần `tron`"""
    try:
        st_ = os.stat(p)
        khoa = f"{os.path.abspath(p)}|{st_.st_size}|{int(st_.st_mtime)}"
    except OSError:
        khoa = None
    p_dem = os.path.join(du_an, "dung", "phach-tep.json") if du_an else None
    dem = (chung.doc_json(p_dem) or {}) if p_dem else {}
    if khoa and isinstance(dem.get(khoa), dict):
        d = dem[khoa]
        return d.get("bpm"), d.get("moc") or [], d.get("dai")
    bpm, moc, dai = _phach_day(p, du_an=du_an)
    if khoa and p_dem:
        dem = {k: v for k, v in dem.items() if not k.startswith(os.path.abspath(p) + "|")}
        dem[khoa] = {"bpm": bpm, "moc": moc, "dai": dai}
        try:
            os.makedirs(os.path.dirname(p_dem), exist_ok=True)
            chung.ghi_json(p_dem, dem)
        except Exception as ex:
            chung.log(du_an, f"bản đồ nghe: không ghi được đệm phách ({type(ex).__name__})")
    return bpm, moc, dai


def phach_thanh_pham(kh, du_an=None):
    """mốc phách theo GIÂY THÀNH PHẨM cho nhạc nền + các đoạn nhac_them → [{id, bpm, moc:[giây]}].
    1.2.23 (I-27): nhạc được dựng bằng -stream_loop -1 (dung/am.py) → mốc lặp theo độ dài tệp tới hết đoạn [tu, den]."""
    am = kh.get("am") or {}
    dur = float(kh.get("dur") or 0) or 1e9
    ra = []
    for d in ([am.get("nhac")] if am.get("nhac") else []) + list(am.get("nhac_them") or []):
        if not isinstance(d, dict) or not d.get("duong") or not os.path.isfile(d["duong"]):
            continue
        bpm, moc, dai = _phach_dem(d["duong"], du_an)
        if not bpm or not moc:
            continue
        tu, bd = float(d.get("tu") or 0), float(d.get("bat_dau") or 0)
        den = min(float(d["den"]) if d.get("den") is not None else dur, dur)
        L = den - tu
        tp, vong = [], 0
        while dai and dai > 1.0 and vong * dai - bd <= L + 1e-6 and vong < 100000:
            for m in moc:
                vt = m + vong * dai - bd
                if 0 <= vt <= L:
                    tp.append(round(tu + vt, 3))
            vong += 1
        if not dai:
            tp = [round(tu + m - bd, 3) for m in moc if 0 <= m - bd <= L]
        ra.append({"id": d.get("id"), "bpm": bpm, "moc": tp})
    return ra


TRANG_GIAY = 120.0     # 1.2.23 (I-27): video dài → thêm ảnh chi tiết mỗi 120 s (đọc được); ảnh tổng giữ nguyên tên


def _buoc_nhan(dai, px):
    """bước nhãn giây sao cho hai nhãn cách nhau ≥ 60 px"""
    for b in (1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 900, 1800, 3600):
        if px * b / max(dai, 1e-6) >= 60:
            return b
    return 3600


def _nhan_giay(gi):
    gi = int(round(gi))
    return f"{gi}s" if gi < 60 else (f"{gi // 60}:{gi % 60:02d}" if gi < 3600 else f"{gi // 3600}:{gi // 60 % 60:02d}:{gi % 60:02d}")


def _ve_ban_do(p, tu, den, g, n, s, moi, sfx, ph):
    """vẽ ảnh bản đồ nghe cho đoạn [tu, den] giây (3 dải mức + vạch mối cắt / SFX / phách + nhãn giây theo độ dài)"""
    from PIL import Image, ImageDraw
    W, Hd = 1600, 110
    im = Image.new("RGB", (W, Hd * 3 + 70), (16, 17, 22)); d = ImageDraw.Draw(im)
    dai = max(den - tu, 1.0)
    X = lambda tt: int(40 + (W - 60) * (tt - tu) / dai)
    i0, i1 = int(tu / CUA), int(min(len(g), np.ceil(den / CUA)))
    cot = W - 60
    for k, (ten, v, mau) in enumerate((("GIỌNG", g, (110, 200, 255)), ("NHẠC", n, (150, 230, 140)), ("SFX", s, (255, 200, 87)))):
        y0 = 10 + k * Hd; d.text((2, y0 + 2), ten, fill=(200, 200, 200), font=_font(11))
        d.rectangle([40, y0, W - 20, y0 + Hd - 12], outline=(50, 52, 60))
        doan = v[i0:i1]
        if not len(doan):
            continue
        bien = np.linspace(0, len(doan), min(cot, len(doan)) + 1).astype(int)     # mỗi cột điểm ảnh = mức LỚN NHẤT trong khoảng (không bỏ sót đỉnh)
        for a, b in zip(bien[:-1], bien[1:]):
            if b <= a:
                continue
            h = int((Hd - 14) * (max(-60.0, min(0.0, float(doan[a:b].max()))) + 60) / 60)
            x = X((i0 + a) * CUA)
            d.line([(x, y0 + Hd - 13), (x, y0 + Hd - 13 - h)], fill=mau)
    for m in moi:
        if tu <= m <= den:
            d.line([(X(m), 10), (X(m), 10 + 3 * Hd - 12)], fill=(255, 80, 80))
    for x in sfx:
        if tu <= float(x["t"]) <= den:
            d.line([(X(float(x["t"])), 10 + 2 * Hd), (X(float(x["t"])), 10 + 3 * Hd - 12)], fill=(255, 255, 255))
    for p_ in ph:
        for m in p_["moc"]:
            if tu <= m <= den:
                d.line([(X(m), 10 + Hd), (X(m), 10 + Hd + 10)], fill=(200, 255, 200))
    buoc = _buoc_nhan(dai, cot)
    gi = np.ceil(tu / buoc) * buoc
    while gi <= den + 1e-6:
        d.text((X(gi) - 8, 3 * Hd + 14), _nhan_giay(gi), fill=(160, 160, 160), font=_font(12))
        gi += buoc
    d.text((40, 3 * Hd + 40), f"{_nhan_giay(tu)}–{_nhan_giay(den)} · đỏ = mối cắt · trắng = mốc SFX · vạch xanh trên dải NHẠC = phách · "
           "chiều cao = mức (−60…0 dBFS, RMS 50 ms, mỗi cột = mức lớn nhất)", fill=(160, 160, 160), font=_font(13))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    im.save(p, quality=85)


def ban_do(du_an):
    """→ (dung/ban-do-nghe.jpg | None, [dòng]). 1.2.23 (T3-13): KHÔNG ném lỗi ra ngoài — lỗi từng phần thành dòng 'NGHE · …' (người gọi
    vẫn chạy tiếp ung_vien); đo 3 nhánh trong một lượt có tiến độ (I-26); video dài có thêm ảnh chi tiết theo trang (I-27)."""
    kh = chung.doc_json(os.path.join(du_an, "ke-hoach.json")) or {}
    if not kh:
        return None, []
    dong = []
    try:
        bl = _bo_loc(du_an, kh)
    except Exception as ex:
        bl = None
        dong.append(f"NGHE · không dựng được bộ lọc trộn để đo ({type(ex).__name__}: {str(ex)[:200]})")
    try:
        muc, loi_nhanh = _cac_nhanh(bl, du_an, float(kh.get("dur") or 0) or None)
    except Exception as ex:
        muc, loi_nhanh = {}, [f"NGHE · không đo được mức ({type(ex).__name__}: {str(ex)[:200]})"]
    dong += loi_nhanh
    g, n, s = muc.get("giong"), muc.get("nhac"), muc.get("sfx")
    if g is None and n is None and s is None:
        return None, dong
    try:
        return _ban_do_tiep(du_an, kh, g, n, s, dong)
    except Exception as ex:
        dong.append(f"NGHE · lỗi khi phân tích/vẽ bản đồ ({type(ex).__name__}: {str(ex)[:200]})")
        return None, dong


def _ban_do_tiep(du_an, kh, g, n, s, dong):
    L = max(len(v) for v in (g, n, s) if v is not None)
    pad = lambda v: np.concatenate([v, np.full(L - len(v), -90.0)]) if v is not None else np.full(L, -90.0)
    g, n, s = pad(g), pad(n), pad(s)
    t = np.arange(L) * CUA
    nen = float(np.percentile(g, 10)) if g.max() > -80 else -90.0
    co_loi = g > min(-32.0, max(nen + 10.0, -60.0))              # cùng thước ngưỡng lặng với doc/loi.do_lang
    if (n > -80).any() and co_loi.any():
        lech_loi = float(np.median((g - n)[co_loi & (n > -80)])) if (co_loi & (n > -80)).any() else None
        lech_nghi = float(np.median(n[~co_loi & (n > -80)])) if (~co_loi & (n > -80)).any() else None
        dong.append(f"NGHE · nhạc thấp hơn giọng trung vị {lech_loi:.0f} dB lúc có lời"
                    + (f" · lúc nghỉ nhạc ở {lech_nghi:.0f} dBFS" if lech_nghi is not None else "") if lech_loi is not None else "NGHE · nhạc")
    sfx = [x for x in ((kh.get("am") or {}).get("sfx") or []) if isinstance(x, dict) and x.get("t") is not None]
    if sfx:
        de_loi = []
        for x in sfx:
            i = int(float(x["t"]) / CUA)
            if 0 <= i < L and co_loi[max(0, i - 2): i + 3].any():
                de_loi.append(round(float(x["t"]), 2))
        ts = sorted(float(x["t"]) for x in sfx)
        day = max(((sum(1 for b in ts if a <= b < a + 5), a) for a in ts), default=(0, 0))
        dinh_s = [float(s[int(float(x["t"]) / CUA): int(float(x["t"]) / CUA) + 10].max()) for x in sfx if 0 <= int(float(x["t"]) / CUA) < L]
        dinh_g = [float(g[max(0, int(float(x["t"]) / CUA) - 10): int(float(x["t"]) / CUA) + 10].max()) for x in sfx if 0 <= int(float(x["t"]) / CUA) < L]
        hon = [round(a - b, 1) for a, b in zip(dinh_s, dinh_g)]
        dong.append(f"  SFX {len(sfx)} tiếng · {len(de_loi)} tiếng nổ lúc đang có lời"
                    + (f" (giây {', '.join(map(str, de_loi[:8]))})" if de_loi else "")
                    + f" · dày nhất {day[0]} tiếng trong 5 s từ giây {day[1]:.1f}"
                    + (f" · đỉnh SFX so với giọng quanh đó: {min(hon):+.0f}…{max(hon):+.0f} dB" if hon else ""))
    cat = kh.get("cat") or []
    moi = []
    c = 0.0
    for x in cat[:-1]:
        c += float(x["b"]) - float(x["a"]); moi.append(c)
    try:                                                   # phách nhạc theo giây thành phẩm + mối cắt/SFX cách phách gần nhất bao xa (chỉ số đo)
        ph = phach_thanh_pham(kh, du_an)
    except Exception as ex:
        ph = []
        dong.append(f"  PHÁCH · không dò được ({type(ex).__name__}: {str(ex)[:160]})")
    if ph:
        chung.ghi_json(os.path.join(du_an, "dung", "phach.json"), ph)
        tat_ca = np.array(sorted(m for p_ in ph for m in p_["moc"]))

        def lech(ts):
            if not len(tat_ca) or not ts:
                return []
            j = np.clip(np.searchsorted(tat_ca, ts), 1, len(tat_ca) - 1) if len(tat_ca) > 1 else np.zeros(len(ts), int)
            return [round(min(abs(a - tat_ca[k]), abs(a - tat_ca[k - 1]) if len(tat_ca) > 1 else 1e9) * 1000) for a, k in zip(ts, j)]
        lc, ls = lech(moi), lech([float(x["t"]) for x in sfx])
        for p_ in ph:
            buoc = round(60.0 / p_["bpm"], 3)
            dong.append(f"  PHÁCH «{p_['id']}» {p_['bpm']:.0f} BPM (mỗi {buoc}s) — mốc thành phẩm: {', '.join(f'{m:.2f}' for m in p_['moc'][:16])}"
                        + (" …" if len(p_["moc"]) > 16 else "") + f" (đủ {len(p_['moc'])} mốc trong dung/phach.json)")
        if lc or ls:
            dong.append("  cách phách gần nhất (ms): " + (f"mối cắt trung vị {sorted(lc)[len(lc) // 2]}" if lc else "")
                        + (f" · SFX trung vị {sorted(ls)[len(ls) // 2]}" if ls else ""))
    # --- ảnh: tổng (cả video) + chi tiết từng TRANG_GIAY giây khi video dài
    dur = max(t[-1] + CUA, 1.0)
    p = os.path.join(du_an, "dung", "ban-do-nghe.jpg")
    _ve_ban_do(p, 0.0, dur, g, n, s, moi, sfx, ph)
    thu_trang = os.path.join(du_an, "dung", "ban-do-nghe")
    if os.path.isdir(thu_trang):                           # trang của lần trước (video có thể đã ngắn lại)
        for f in os.listdir(thu_trang):
            if f.startswith("trang-") and f.endswith(".jpg"):
                try:
                    os.remove(os.path.join(thu_trang, f))
                except OSError as ex:
                    chung.log(du_an, f"bản đồ nghe: không xoá được trang cũ {f} ({ex})")
    if dur > TRANG_GIAY * 1.5:
        so = int(np.ceil(dur / TRANG_GIAY))
        for k in range(so):
            a, b = k * TRANG_GIAY, min(dur, (k + 1) * TRANG_GIAY)
            _ve_ban_do(os.path.join(thu_trang, f"trang-{k + 1:02d}.jpg"), a, b, g, n, s, moi, sfx, ph)
        dong.append(f"  BẢN ĐỒ NGHE chi tiết: {so} trang × {TRANG_GIAY:.0f} s ở {thu_trang} (trang-01.jpg = 0–{_nhan_giay(TRANG_GIAY)}, "
                    f"trang-NN.jpg = phút thứ {TRANG_GIAY / 60 * 1:.0f}·(NN−1)…) — ảnh tổng dồn {_nhan_giay(dur)} vào một khung")
    return p, dong


def _o_tieng(p, w=300, h=96, giay=8.0):
    """ô sóng (trên) + phổ (dưới) của một tệp tiếng — PIL Image | None"""
    from PIL import Image, ImageDraw
    try:
        x = _tep_pcm(p, giay=giay, sr=SR)
    except Exception:
        return None
    if len(x) < 400:
        return None
    if len(x) < 1024:                                      # tệp rất ngắn: đệm lặng cho đủ một cửa sổ phổ
        x = np.concatenate([x, np.zeros(1024 - len(x), dtype=x.dtype)])
    im = Image.new("RGB", (w, h), (12, 12, 16)); d = ImageDraw.Draw(im)
    hs = h // 3
    k = max(1, len(x) // w)
    for i in range(w):
        seg = x[i * k:(i + 1) * k]
        if len(seg):
            a = float(np.abs(seg).max()); y = int(a * (hs - 2))
            d.line([(i, hs // 2 - y // 2), (i, hs // 2 + y // 2)], fill=(255, 200, 87))
    nf = 512; hop = max(64, len(x) // w)
    cot = []
    for i in range(0, max(1, len(x) - nf), hop):
        f = np.abs(np.fft.rfft(x[i:i + nf] * np.hanning(nf)))
        cot.append(f)
        if len(cot) >= w:
            break
    if cot:
        S = 20 * np.log10(np.array(cot).T + 1e-6)                    # tần × thời gian
        bins = np.unique(np.geomspace(1, S.shape[0] - 1, 2 * h // 3).astype(int))
        S = S[bins][::-1]
        S = np.clip((S - (S.max() - 70)) / 70, 0, 1)
        sp = Image.fromarray((S * 255).astype(np.uint8)).resize((w, h - hs))
        im.paste(Image.merge("RGB", (sp, sp, sp)), (0, hs))
    return im


def ung_vien(du_an, toi_da_cau=10):
    kh = chung.doc_json(os.path.join(du_an, "ke-hoach.json")) or {}
    cau = [x for x in kh.get("tra_kho") or [] if isinstance(x, dict) and x.get("loai") in ("sfx", "nhac") and x.get("ung_vien")]
    if not cau:
        return None, 0
    try:
        from PIL import Image, ImageDraw
        from kho import tim as kho_tim
    except Exception:
        return None, 0
    da_xem, ds = set(), []
    for x in cau:
        k = (x.get("loai"), x.get("nghia"))
        if k not in da_xem:
            da_xem.add(k); ds.append(x)
    ds = ds[:toi_da_cau]
    ow, oh, nhan = 300, 96, 34
    W = 10 + 5 * (ow + 10); H = 10 + len(ds) * (oh + nhan + 30)
    im = Image.new("RGB", (W, H), (20, 21, 26)); d = ImageDraw.Draw(im)
    y = 10
    for x in ds:
        d.text((10, y), f"[{x.get('loai')}] “{x.get('nghia')}” — lớp {x.get('lop')} · đang dùng {x.get('id')}", fill=(230, 230, 230), font=_font(14))
        y += 22
        for j, u in enumerate(x["ung_vien"][:5]):
            m = None
            try:
                m = kho_tim.lay(u.get("id"))
            except Exception:
                pass
            o = _o_tieng(m["duong"], ow, oh, 30.0 if x.get("loai") == "nhac" else 8.0) if m and m.get("duong") and os.path.isfile(m["duong"]) else None
            x0 = 10 + j * (ow + 10)
            if o is not None:
                im.paste(o, (x0, y))
            if u.get("id") == x.get("id"):
                d.rectangle([x0 - 2, y - 2, x0 + ow + 1, y + oh + 1], outline=(255, 204, 0), width=3)
            d.text((x0, y + oh + 3), str(u.get("id"))[:44], fill=(255, 220, 120) if u.get("id") == x.get("id") else (200, 200, 200), font=_font(12))
            d.text((x0, y + oh + 17), ((f"nghe: {u['nghe']} · " if u.get("nghe") else "") + f"{u.get('chu_ky') or ''} · đã dùng {u.get('da_dung', 0)}")[:60],
                   fill=(150, 150, 150), font=_font(11))
        y += oh + nhan + 8
    p = os.path.join(du_an, "dung", "ung-vien-nghe.jpg"); os.makedirs(os.path.dirname(p), exist_ok=True)
    im.save(p, quality=85)
    return p, len(ds)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    da = sys.argv[1]
    p, dong = ban_do(da); print(p); print("\n".join(dong))
    print(ung_vien(da))
