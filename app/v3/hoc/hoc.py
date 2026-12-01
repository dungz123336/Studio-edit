# -*- coding: utf-8 -*-
"""HỌC NGÔN NGỮ THỊ GIÁC từ video mẫu → style-spec.json của hồ sơ (không học timeline).
Máy: bảng khung đều + dải khung quanh cắt cảnh + mặt + bảng khung dày toàn video (doc/khung.py trên proxy 540p)
+ mỗi sự kiện tiêu biểu: dải SOI 12 khung/s quanh lúc vào/ra + ảnh CẬN CHỮ từ video gốc (_bang_chung) + ĐỘNG HỌC ĐO MÁY (hoc/dong_hoc.py: kiểu vào/ra, thời lượng, easing,
neo so với mặt, cỡ/HOA/màu/viền/bóng/nền thẻ, đồ hoạ) → AI XÁC NHẬN bằng mắt và viết Style Spec từ SỐ ĐO
(hướng dẫn: hoc/HUONG-DAN-AI.md; điểm xuất phát: spec-may.json).
Lưu bài học vào hồ sơ CHỈ qua `cau_noi.py hoc-chuan-bi` → AI viết spec → `cau_noi.py hoc-luu` (kiểm schema). 1.2.23 (J-09): đã gỡ hoc()
(đường CLI ghi đè thẳng style-spec.json của hồ sơ, không kiểm schema).
    python v3/hoc/hoc.py --video mau.mp4 --chi-chuan-bi <thư mục>      # chỉ máy đo, không gọi AI
"""
import os, sys, json, time, glob, math, re, threading, subprocess
import numpy as np
import cv2

APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, APP)
import chung as C


def _yc_khung(info, ts, rong, nhan):
    """yêu cầu khung cả hình tại các giây ts, thu về rộng `rong` → {(nhan, i): (t, hộp cả khung, (w, h))} cho _doc_goc_nhieu
    (1.2.21: thay N lần ffmpeg mỗi khung bằng MỘT lượt đọc tuần tự cùng với dải soi / cận chữ)"""
    W, H = int(info.get("w") or 1080), int(info.get("h") or 1920)
    h = max(2, int(round(rong * H / float(W) / 2)) * 2)
    return {(nhan, i): (t, [0.0, 0.0, 1.0, 1.0], (int(rong), h)) for i, t in enumerate(ts)}


def _rgb(bgr):
    return None if bgr is None else cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)


def _bang(khung_list, nhan, cot, duong, ten_tren=None):
    """ghép lưới ảnh có nhãn → jpg"""
    from PIL import Image, ImageDraw
    ks = [k for k in khung_list if k is not None]
    if not ks:
        return None
    w, h = ks[0].shape[1], ks[0].shape[0]
    hang = (len(khung_list) + cot - 1) // cot
    dau = 36 if ten_tren else 0
    im = Image.new("RGB", (cot * (w + 6) + 6, dau + hang * (h + 26) + 6), (18, 18, 22))
    d = ImageDraw.Draw(im)
    ft = _fnt(16, True)        # 1.2.23 (J-10): font ĐẬM có sẵn trong v3/font-mac-dinh (tệp SemiBold cũ không có trong gói → luôn rơi về font nhỏ)
    if ten_tren:
        d.text((8, 8), ten_tren, fill=(240, 240, 240), font=ft)
    for i, k in enumerate(khung_list):
        x = 6 + (i % cot) * (w + 6); y = dau + 6 + (i // cot) * (h + 26)
        if k is not None:
            im.paste(Image.fromarray(k), (x, y))
        d.text((x + 4, y + h + 4), str(nhan[i]), fill=(255, 210, 0), font=ft)
    im.save(duong, quality=88)
    return duong


# ═════════════════════════════════════════════ BẰNG CHỨNG NHÌN RÕ (cho AI tự nhìn font/viền/bóng/nền thẻ/cách chữ hiện)
# Máy KHÔNG kết luận gì ở đây — chỉ đưa ảnh đủ to. Các số là KỸ THUẬT (cỡ ảnh AI đọc được, mật độ khung), không phải gu.
BC = {
    "proxy_cao": 540,          # proxy cho doc/khung.py (tầng 1 + 2) và dải soi
    "bang_muc": "day",         # mức tầng 2 cho video mẫu
    "toi_da_su_kien": 12,      # số sự kiện có dải soi + cận chữ
    "soi_fps": 12.0,           # khung/giây dải soi
    "o_soi": 260,              # cạnh ngắn tối thiểu một ô soi (px)
    "canh_bang": 1568,         # cạnh dài tối đa một ảnh (AI thu ảnh về cỡ này)
    "vao_truoc": 0.3, "vao_sau": 0.8, "vao_toi_da": 1.6,      # cửa sổ soi lúc VÀO (giây)
    "ra_truoc": 0.4, "ra_sau": 0.3, "ra_toi_da": 1.0,         # cửa sổ soi lúc RA
    "can_rong": 600, "can_cao": 180, "can_rong_max": 1400, "can_cao_max": 820, "can_phong_max": 6.0,   # ảnh cận chữ (video GỐC)
}
_DEN = (18, 18, 22)


def _fnt(co, dam=False):
    from PIL import ImageFont
    for p in (os.path.join(C.duong("font_mac_dinh"), "BeVietnamPro-Bold.ttf" if dam else "BeVietnamPro-Regular.ttf"),
              "arialbd.ttf" if dam else "arial.ttf"):
        try:
            return ImageFont.truetype(p, co)
        except Exception:
            pass
    try:                                    # Pillow ≥ 10.1: font mặc định có cỡ (vẫn đọc được); bản cũ chỉ có font bitmap nhỏ
        return ImageFont.load_default(co)
    except TypeError:
        return ImageFont.load_default()


def _nap_khung_doc():
    from doc import khung as K
    return K


def _proxy_mau(video, thu_muc, info, log=print):
    """proxy 540p (cache thu_muc/cache) + thu_muc/doc/nguon.json {"chinh": {"proxy"}} để doc/khung.py dùng được → (proxy, fps)"""
    from doc import proxy as PX
    cache = os.path.join(thu_muc, "cache")
    os.makedirs(cache, exist_ok=True)
    os.makedirs(os.path.join(thu_muc, "doc"), exist_ok=True)
    dst = os.path.join(cache, f"proxy{BC['proxy_cao']}-{C.bam(video)}.mp4")
    dur = float(info.get("dur") or 0)

    def _du_dai(p):
        """R5: proxy phải dài ≥ 97 % nguồn — card lỗi giữa chừng (cuda) → ffmpeg vẫn thoát mã 0 với tệp CỤT (gặp thật: 29,9/71,7 s),
        tầng 1–2 + lưới mặt nạ người chỉ phủ nửa video mà không ai báo"""
        d = float((C.ffprobe(p) or {}).get("dur") or 0)
        return d >= 0.97 * dur - 0.5, d

    hw = (C.phan_cung() or {}).get("hwaccel", "none")
    if PX._ok(dst):
        ok, d = _du_dai(dst)
        if not ok:
            log(f"(proxy mẫu cũ cụt {d:.1f}/{dur:.1f}s → tạo lại bằng CPU)")
            os.remove(dst)
    if not PX._ok(dst):
        ok, err = PX._ffmpeg_proxy(video, dst, info, BC["proxy_cao"], 30, hw, False, None)
        if ok and hw != "none":
            ok, d = _du_dai(dst)
            if not ok:
                log(f"(proxy mẫu ({hw}) cụt {d:.1f}/{dur:.1f}s → tạo lại bằng CPU)")
                err = f"proxy {hw} cụt {d:.1f}/{dur:.1f}s"
        if not ok and hw != "none":
            ok, err = PX._ffmpeg_proxy(video, dst, info, BC["proxy_cao"], 30, "none", False, None)
        if not ok:
            raise RuntimeError(f"ffmpeg proxy lỗi: {str(err)[-300:]}")
        ok, d = _du_dai(dst)
        if not ok:
            log(f"(proxy mẫu chỉ dài {d:.1f}/{dur:.1f}s — nguồn có thể hỏng/cụt; học trên phần giải mã được)")
    pi = C.ffprobe(dst) or {}
    C.ghi_json(os.path.join(thu_muc, "doc", "nguon.json"),
               {"nguon": [{"src": 0, "duong": video, "vai": "chinh", "ffprobe": info, "proxy": dst,
                           "proxy_w": pi.get("w"), "proxy_h": pi.get("h"), "proxy_fps": pi.get("fps")}],
                "chinh": {"proxy": dst, "am16": None, "am48": None, "fps": pi.get("fps")}})
    return dst, float(pi.get("fps") or 30.0)


def _chon_su_kien(dh, toi_da, toi_da_vet=3):
    """→ tối đa `toi_da` sự kiện để soi + cận:
    · VỆT CHỮ thô (OCR mỗi 0,5 s) mà máy CHƯA đo dày được (bỏ qua/lỗi — thường là chữ hook to nhất), tối đa `toi_da_vet`, ưu tiên chữ cao,
      bỏ vệt trùng chỗ/giờ với sự kiện đo được;
    · phần còn lại: sự kiện đo được (có tinh.hop), ưu tiên ĐA DẠNG (vai, kiểu vào, kiểu ra), rải theo thời gian; kiểu không đo được xếp sau."""
    ds = []
    for s in dh.get("su_kien") or []:
        if s.get("bo_qua") or s.get("loi") or not (s.get("tinh") or {}).get("hop"):
            continue
        h = _hop_su_kien(s)
        if (h[2] - h[0]) < 0.012 or (h[3] - h[1]) < 0.008:
            continue
        ds.append(s)

    def trung(h1, a1, b1, h2, a2, b2):
        x = max(0.0, min(h1[2], h2[2]) - max(h1[0], h2[0])) * max(0.0, min(h1[3], h2[3]) - max(h1[1], h2[1]))
        nho = min((h1[2] - h1[0]) * (h1[3] - h1[1]), (h2[2] - h2[0]) * (h2[3] - h2[1])) or 1e-6
        return x / nho > 0.3 and min(b1, b2) - max(a1, a2) > -0.05

    da = [(_hop_su_kien(s), float(s.get("t_vao") or 0), float(s.get("t_ra") or (s.get("t_vao") or 0) + 1.0)) for s in ds]
    vet_chon = []
    for v in sorted(dh.get("vet_chu") or [], key=lambda v: (-float(v.get("cao_dong") or 0), v.get("t_dau") or 0)):
        if len(vet_chon) >= min(toi_da_vet, toi_da):
            break
        h = v.get("hop")
        if not h or (h[2] - h[0]) < 0.03 or float(v.get("t_ra") or 0) - float(v.get("t_dau") or 0) < 0.4:
            continue
        a1, b1 = float(v["t_dau"]), float(v["t_ra"])
        if any(hd and trung(h, a1, b1, hd, a2, b2) for hd, a2, b2 in da):
            continue
        vet_chon.append({"id": f"v{len(vet_chon) + 1:02d}", "vai": f"vet_{v.get('vai')}", "t_vao": round(a1, 2), "t_ra": round(b1, 2), "_vet": True,
                         "tinh": {"hop": [float(x) for x in h]}, "vao": {"t_bat_dau": round(max(0.0, a1 - 0.45), 2), "t_du": round(a1 + 0.05, 2)}})
        da.append((h, a1, b1))
    nhom = {}
    for s in sorted(ds, key=lambda s: s.get("t_vao") or 0):
        k = (s["vai"], (s.get("vao") or {}).get("kieu"), (s.get("ra") or {}).get("kieu"))
        nhom.setdefault(k, []).append(s)

    def rai(l):                                   # đầu, cuối, rồi giữa ra
        n = len(l)
        if n <= 2:
            return l
        return [l[0], l[-1]] + [l[i] for i in sorted(range(1, n - 1), key=lambda i: abs(i - (n - 1) / 2.0))]

    hang = {k: rai(v) for k, v in nhom.items()}
    thu_tu = {"tieu_de": 0, "nhan": 1, "do_hoa": 2, "phu_de": 3}
    keys = sorted(hang, key=lambda k: (k[1] in (None, "khong_do_duoc"), thu_tu.get(k[0], 9), hang[k][0].get("t_vao") or 0))
    chon, r, con = [], 0, toi_da - len(vet_chon)
    while len(chon) < con and any(r < len(hang[k]) for k in keys):
        for k in keys:
            if r < len(hang[k]) and len(chon) < con:
                chon.append(hang[k][r])
        r += 1
    return sorted(chon + vet_chon, key=lambda s: s.get("t_vao") or 0)


def _moc(sk, dur):
    """các mốc giây của một sự kiện: (t_bd, t_du, t_ra|None, t_ra_bd|None, t_ra_het|None, t_du_hien)"""
    v = sk.get("vao") or {}
    t_vao = float(sk.get("t_vao") or 0)
    t_bd = v.get("t_bat_dau"); t_du = v.get("t_du")
    t_bd = float(t_bd) if t_bd is not None else t_vao
    t_du = float(t_du) if t_du is not None else t_bd + 0.4
    t_ra = sk.get("t_ra")
    t_ra = float(t_ra) if t_ra is not None and float(t_ra) < dur - 0.1 else None
    r = sk.get("ra") or {}
    r_bd = float(r["t_bat_dau"]) if r.get("t_bat_dau") is not None else None
    r_het = float(r["t_het"]) if r.get("t_het") is not None else None
    tran = (r_bd if r_bd is not None else t_ra) if t_ra is not None else dur
    hien = max(t_du + 0.12, t_vao + 0.3)               # lúc chữ ĐỦ (đã chốt), chưa ra
    hien = max(min(hien, tran - 0.08, dur - 0.05), min(t_du, dur - 0.05))
    return t_bd, t_du, t_ra, r_bd, r_het, hien


def _hop_su_kien(sk):
    """hộp cần nhìn = hộp đo lúc đủ ∪ thẻ nền ∪ hộp OCR thô (hộp đo có lúc chỉ bám một mẩu nét/vai áo; hộp OCR thô giữ đủ dòng chữ)"""
    t = sk.get("tinh") or {}
    h = list(t.get("hop"))
    for nh in ((t.get("nen") or {}).get("hop"), sk.get("hop_tho")):
        if nh:
            h = [min(h[0], nh[0]), min(h[1], nh[1]), max(h[2], nh[2]), max(h[3], nh[3])]
    return [min(max(x, 0.0), 1.0) for x in h]


def _roi_soi(sk, W, H):
    """vùng soi (px video gốc W×H) quanh chữ + lề ~0,6 cao chữ, gồm đường vào (slide/pop), tỉ lệ rộng/cao 0,75–1,48"""
    h = _hop_su_kien(sk)
    x0, y0, x1, y1 = h[0] * W, h[1] * H, h[2] * W, h[3] * H
    bw, bh = x1 - x0, y1 - y0
    p = max(0.6 * bh, 0.03 * W)
    x0 -= p; x1 += p; y0 -= p; y1 += p
    v = sk.get("vao") or {}
    kieu, huong = v.get("kieu"), v.get("huong")
    if kieu == "slide":
        if huong == "tu_phai": x1 += 0.6 * bw
        elif huong == "tu_trai": x0 -= 0.6 * bw
        elif huong == "tu_duoi": y1 += 1.5 * bh
        elif huong == "tu_tren": y0 -= 1.5 * bh
    elif kieu == "pop":
        x0 -= 0.15 * bw; x1 += 0.15 * bw; y0 -= 0.3 * bh; y1 += 0.3 * bh
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    w, h_ = x1 - x0, y1 - y0
    can = 0.15 * min(W, H)                             # tối thiểu một chút bối cảnh quanh chữ/icon nhỏ
    w, h_ = max(w, can), max(h_, can)
    if w / h_ > 1.48:                                  # 1,48 × 260 px → 4 ô một hàng trong 1568 px
        h_ = w / 1.48
    elif w / h_ < 0.75:
        w = h_ * 0.75
    w, h_ = min(w, W), min(h_, H)
    x0 = int(min(max(cx - w / 2, 0), W - w)) // 2 * 2; y0 = int(min(max(cy - h_ / 2, 0), H - h_)) // 2 * 2
    return x0, y0, min(int(w) // 2 * 2, W - x0), min(int(h_) // 2 * 2, H - y0)


def _luoi_ts(a, b, fps, dur):
    a, b = max(0.0, a), min(dur - 0.02, b)
    if b <= a:
        return []
    n = int(math.floor((b - a) * fps + 1e-6)) + 1
    return [round(a + k / fps, 3) for k in range(n)]


def _cua_so_soi(sk, dur):
    """→ [("VÀO", [ts]), ("RA", [ts])] theo mốc máy đo"""
    t_bd, t_du, t_ra, r_bd, r_het, _ = _moc(sk, dur)
    t_vao = float(sk.get("t_vao") or t_bd)
    a = min(t_vao, t_bd) - BC["vao_truoc"]
    b = max(t_vao + BC["vao_sau"], t_du + 0.15)
    b = min(b, a + BC["vao_toi_da"])
    ra = [("VÀO", _luoi_ts(a, b, BC["soi_fps"], dur))]
    if t_ra is not None:
        if r_bd is not None and r_het is not None:
            a2, b2 = min(r_bd, r_het) - 0.3, max(r_bd, r_het) + 0.25
        else:
            a2, b2 = t_ra - BC["ra_truoc"], t_ra + BC["ra_sau"]
        if b2 - a2 > BC["ra_toi_da"]:
            a2 = b2 - BC["ra_toi_da"]
        a2 = max(a2, b + 1.0 / BC["soi_fps"])          # không lặp lại khung của cửa sổ VÀO
        ts2 = _luoi_ts(a2, b2, BC["soi_fps"], dur) if b < t_ra + 0.2 else []   # cửa sổ VÀO đã phủ lúc ra → khỏi tách
        if len(ts2) >= 3:
            ra.append(("RA", ts2))
    return ra


def _ghi_trang(khoi, rong, duong_ham, tieu_de, chat=88):
    """khoi: list ảnh numpy RGB (mỗi khối là một hàng đã dựng) → phân trang cao ≤ canh_bang, tiêu đề lặp mỗi trang → [đường]"""
    from PIL import Image
    tran = BC["canh_bang"]
    trang, cur, cao = [], [], tieu_de.shape[0]
    for k in khoi:
        if cur and cao + k.shape[0] > tran:
            trang.append(cur); cur, cao = [], tieu_de.shape[0]
        cur.append(k); cao += k.shape[0]
    if cur:
        trang.append(cur)
    ra = []
    for i, ks in enumerate(trang):
        tong = np.full((tieu_de.shape[0] + sum(k.shape[0] for k in ks), rong, 3), _DEN, np.uint8)
        tong[:tieu_de.shape[0], :tieu_de.shape[1]] = tieu_de
        y = tieu_de.shape[0]
        for k in ks:
            tong[y:y + k.shape[0], :k.shape[1]] = k
            y += k.shape[0]
        p = duong_ham(i)
        Image.fromarray(tong).save(p, quality=chat)
        ra.append(p)
    return ra


def _khoi_chu(dong, rong, co=18, mau=(235, 235, 235), dam_dau=True):
    """các dòng chữ → ảnh RGB rộng `rong` (tự xuống dòng theo bề rộng)"""
    from PIL import Image, ImageDraw
    f0, f1 = _fnt(co + 2, True), _fnt(co)
    tmp = ImageDraw.Draw(Image.new("RGB", (8, 8)))
    hang = []
    for i, d in enumerate(dong):
        f = f0 if (i == 0 and dam_dau) else f1
        tu, cur = d.split(" "), ""
        for w in tu:
            thu = (cur + " " + w).strip()
            if tmp.textlength(thu, font=f) > rong - 16 and cur:
                hang.append((cur, f)); cur = w
            else:
                cur = thu
        hang.append((cur, f))
    lh = co + 9
    im = Image.new("RGB", (rong, 8 + lh * len(hang) + 4), _DEN)
    dr = ImageDraw.Draw(im)
    for i, (s, f) in enumerate(hang):
        dr.text((8, 6 + i * lh), s, font=f, fill=(255, 210, 0) if f is f0 else mau)
    return np.asarray(im)


def _hang_o(o_ds, cw, ch, rong, nhan_co=15):
    """o_ds: [(BGR|None, nhãn, màu viền|None)] cùng cỡ cw×ch → list khối hàng RGB"""
    from PIL import Image, ImageDraw
    gap = 4
    cot = max(1, (rong - gap) // (cw + gap))
    f = _fnt(nhan_co, True)
    ra = []
    for r0 in range(0, len(o_ds), cot):
        phan = o_ds[r0:r0 + cot]
        im = np.full((ch + gap, rong, 3), _DEN, np.uint8)
        for c, (bgr, _, vien) in enumerate(phan):
            x = gap + c * (cw + gap)
            if bgr is None:
                continue
            o = cv2.resize(bgr, (cw, ch), interpolation=cv2.INTER_AREA if bgr.shape[1] >= cw else cv2.INTER_CUBIC)
            o = cv2.cvtColor(o, cv2.COLOR_BGR2RGB)
            if vien:
                cv2.rectangle(o, (0, 0), (cw - 1, ch - 1), vien, 3)
            im[0:ch, x:x + cw] = o
        pi = Image.fromarray(im)
        dr = ImageDraw.Draw(pi)
        for c, (_, nh, vien) in enumerate(phan):
            if not nh:
                continue
            x = gap + c * (cw + gap)
            x0, y0, x1, y1 = dr.textbbox((x + 5, 3), nh, font=f)
            dr.rectangle((x + 1, 1, x1 + 4, y1 + 3), fill=vien if vien else (0, 0, 0))
            dr.text((x + 5, 3), nh, font=f, fill=(0, 0, 0) if vien else (255, 255, 255))
        ra.append(np.asarray(pi))
    return ra


# Đọc khung VIDEO GỐC theo THỜI GIAN THẬT (1.2.23, J-08). Số KỸ THUẬT (tốc độ / độ dài dòng lệnh / hạn chờ), không phải gu.
DOC_GOC = {
    "gop_giay": 3.0,       # hai mốc cách nhau ≤ ngần này giây → chung một lượt ffmpeg (giải mã tiếp rẻ hơn tua lại từ khung khoá)
    "toi_da_moc": 80,      # tối đa ngần này mốc một lượt (biểu thức select ngắn, xa trần độ dài dòng lệnh Windows 32 767 ký tự)
    "lui_giay": (0.25, 4.0, 30.0, None),   # ffprobe đọc gói từ (mốc đầu − ngần này) — khung khoá ≤ đó; chưa thấy khung ≤ mốc đầu (tệp tua
                           # không chuẩn) → lùi xa hơn; None = từ đầu tệp (chỉ đọc gói, không giải mã)
    "vuot_giay": 1.0,      # đọc gói tới quá mốc cuối ngần này giây (khung B sắp lại thứ tự không bị cắt mất)
    "lui_ss": (0.02, 3.0, 20.0, None),   # ffmpeg tua tới trước khung sớm nhất cần lấy ngần này giây (tua chính xác bỏ khung có pts < điểm
                           # tua); ffmpeg xong mà thiếu khung (MPEG-TS / tệp không chỉ mục: tua rơi SAU điểm tua) → lùi xa hơn; None = từ đầu tệp
    "han_toi_da": 1200.0,  # trần hạn một lần ffmpeg (kể cả lần giải mã lại từ đầu tệp) — không chờ vô hạn
    "nua_khe": 0.45,       # cửa sổ chọn một khung = pts ± 0,45 × khoảng tới khung kề (không chồng khung bên cạnh, chịu sai số làm tròn tick)
    "han_giay": 90.0,      # hạn một lượt = han_giay + han_moi_giay × độ dài lượt (CPU chậm + 4K HEVC); quá hạn → giết, báo rõ
    "han_moi_giay": 20.0,
    "sai_so_pts": 1e-3,    # mốc trùng pts khung (lệch ≤ 1 ms do làm tròn) → tính là khung đó đã hiện
}


class _LoiMoc(RuntimeError):
    """không đọc được mốc thời gian khung (ffprobe) — lỗi của TỆP, đọc lại không đổi màu cũng không cứu được"""


def _co_giu_khung():
    """khung ra đúng 1:1 khung chọn (không nhân/bỏ khung theo nhịp CFR của bộ ghi rawvideo). `-fps_mode` chỉ có từ ffmpeg 5.1 —
    bản cũ hơn dùng `-vsync` (cùng cách G-08 của dung/ghep.py)."""
    try:
        v = int(C._ff_ban_chinh())
    except Exception:
        v = 7
    return ["-fps_mode", "passthrough"] if v >= 6 else ["-vsync", "passthrough"]


def _cum_moc(ts):
    """mốc (giây, đã sắp) → các lượt: liền nhau ≤ gop_giay và ≤ toi_da_moc mốc một lượt"""
    cum = []
    for t in ts:
        if cum and t - cum[-1][-1] <= DOC_GOC["gop_giay"] and len(cum[-1]) < DOC_GOC["toi_da_moc"]:
            cum[-1].append(t)
        else:
            cum.append([t])
    return cum


def _bat_dau_tep(video):
    """start_time của tệp (giây, pts tuyệt đối của mốc 0 — ffmpeg trừ đúng số này khi đọc). Lỗi → _LoiMoc tiếng Việt."""
    ma, out, err = C.sh([C.duong("ffprobe"), "-v", "error", "-show_entries", "format=start_time", "-of", "json", video],
                        timeout=DOC_GOC["han_giay"])
    if ma != 0:
        raise _LoiMoc(f"ffprobe không đọc được mốc đầu của video mẫu {os.path.basename(video)} (mã {ma}"
                      + (", quá hạn" if ma == 124 else "") + f"): {' '.join(err.split())[-200:] or 'không có thông báo'}")
    try:
        v = (json.loads(out or "{}").get("format") or {}).get("start_time")
        return float(v) if v not in (None, "", "N/A") else 0.0
    except (ValueError, TypeError) as ex:
        raise _LoiMoc(f"ffprobe trả mốc đầu hỏng cho {os.path.basename(video)} ({type(ex).__name__})")


def _pts_goi(video, a, b, han):
    """ffprobe đọc GÓI luồng hình (KHÔNG giải mã) từ khung khoá ≤ a tới pts ≥ b (giây tuyệt đối; a None = đầu tệp)
    → [pts giây tuyệt đối, đã sắp, bỏ gói đánh dấu bỏ (D, vd đầu danh sách sửa của MOV)]. Lỗi / quá hạn → _LoiMoc tiếng Việt."""
    khoang = (f"{a:.6f}" if a is not None else "") + f"%{b:.6f}"
    ma, out, err = C.sh([C.duong("ffprobe"), "-v", "error", "-select_streams", "v:0", "-read_intervals", khoang,
                         "-show_entries", "packet=pts_time,dts_time,flags", "-of", "json", video], timeout=han)
    if ma != 0:
        raise _LoiMoc(f"ffprobe không đọc được mốc thời gian khung của video mẫu {os.path.basename(video)} ở {khoang} (mã {ma}"
                      + (f", quá {han:.0f}s" if ma == 124 else "") + f"): {' '.join(err.split())[-200:] or 'không có thông báo'}")
    try:
        goi = json.loads(out or "{}").get("packets") or []
    except ValueError as ex:
        raise _LoiMoc(f"ffprobe trả danh sách khung hỏng cho {os.path.basename(video)} ({type(ex).__name__})")
    ra = set()
    for g in goi:
        if "D" in str(g.get("flags") or ""):
            continue
        for k in ("pts_time", "dts_time"):
            try:
                ra.add(round(float(g[k]), 6))
                break
            except (KeyError, TypeError, ValueError):
                continue
    return sorted(ra)


def _khung_hien(pts, muc):
    """chỉ số khung ĐANG HIỆN tại giây tuyệt đối `muc` = khung CUỐI có pts ≤ mốc (+ sai số làm tròn); mốc trước khung đầu → khung đầu"""
    import bisect
    return max(0, bisect.bisect_right(pts, muc + DOC_GOC["sai_so_pts"]) - 1)


def _doc_mot_luot(video, info, W, H, fps, moc, xu_ly, dung_loc=True, bat_dau=0.0, log=None):
    """MỘT lượt (CPU, không -hwaccel) cho các mốc (giây theo mốc 0 của tệp, đã sắp):
    1) ffprobe đọc gói quanh lượt (không giải mã) → pts THẬT của mọi khung → mỗi mốc lấy khung ĐANG HIỆN = khung cuối có pts ≤ mốc
       (đúng cả VFR có khoảng đứng yên dài như quay màn hình: mốc giữa khoảng tĩnh → khung trước khoảng tĩnh, không phải khung sau);
    2) ffmpeg tua tới trước khung sớm nhất cần lấy → `select` ĐÚNG các pts đó (cửa sổ ± nửa khe tới khung kề) → loc_mau_vao (HDR/10-bit
       → SDR như proxy/dựng) CHỈ trên khung được chọn → showinfo (pts khung ra) → rawvideo BGR W×H. Gọi xu_ly(mốc, BGR) cho mỗi mốc.
    → số mốc đã có khung. Lỗi / quá hạn → RuntimeError tiếng Việt (_LoiMoc khi lỗi ở bước đọc mốc)."""
    log = log or (lambda m: C.log(None, m))
    sai = DOC_GOC["sai_so_pts"]
    dau, cuoi = bat_dau + moc[0], bat_dau + moc[-1]
    pts = []
    for lui in DOC_GOC["lui_giay"]:
        a = (dau - lui) if lui is not None else None
        if a is not None and a <= bat_dau:
            a = None
        b = cuoi + DOC_GOC["vuot_giay"]
        han_p = DOC_GOC["han_giay"] + 0.05 * (b - (a if a is not None else bat_dau))     # chỉ đọc gói: 60 phút từ đầu tệp ≤ 4,5 phút
        pts = _pts_goi(video, a, b, han_p)
        if (pts and pts[0] <= dau + sai) or a is None:
            break
    if not pts:
        raise _LoiMoc(f"video mẫu {os.path.basename(video)} không có khung hình nào ở {moc[0]:.2f}–{moc[-1]:.2f}s (ffprobe không thấy gói)")
    chon = {}                                                  # chỉ số khung → [mốc]
    for t in moc:
        chon.setdefault(_khung_hien(pts, bat_dau + t), []).append(t)
    ds = sorted(chon)
    p_rel = {i: pts[i] - bat_dau for i in ds}                  # giây theo mốc 0 của tệp (ffmpeg trừ start_time khi đọc)
    loc = ""
    try:
        loc = (C.loc_mau_vao(info) or "") if dung_loc else ""
    except Exception as ex:
        log(f"(học mẫu: không dựng được bộ lọc màu cho {os.path.basename(video)} ({type(ex).__name__}: {ex}) — đọc khung không đổi màu)")
    cfg = C.cau_hinh() or {}
    flags = getattr(C, "_NO_WINDOW", 0) | (0x00004000 if (os.name == "nt" and cfg.get("hoc_ffmpeg_uu_tien_thap")) else 0)
    re_pts = re.compile(r"pts_time:\s*(-?[0-9.]+(?:e-?\d+)?)")
    n = W * H * 3

    def _giai_ma(ds_con, lui_ss):
        """một lần ffmpeg cho các khung ds_con, tua tới (khung sớm nhất − lui_ss) (None = từ đầu tệp) → (tập khung đã có, mã thoát,
        ffmpeg tự kết thúc?, đuôi stderr). Quá hạn → RuntimeError."""
        ss = 0.0 if lui_ss is None else math.floor(max(0.0, min(p_rel[k] for k in ds_con) - lui_ss) * 1000) / 1000.0
        if ss < 0.001:
            ss = 0.0
        cua = {}                                               # chỉ số khung → (lo, hi) giây theo điểm tua
        for k in ds_con:
            r = p_rel[k] - ss
            k_truoc = pts[k] - pts[k - 1] if k > 0 else None
            k_sau = pts[k + 1] - pts[k] if k + 1 < len(pts) else None
            k_truoc = k_truoc or k_sau or 0.05
            k_sau = k_sau or k_truoc
            cua[k] = (r - DOC_GOC["nua_khe"] * k_truoc, r + DOC_GOC["nua_khe"] * k_sau)
        den = max(h for _, h in cua.values()) + 0.25
        bt = "+".join(f"between(t,{lo:.6f},{hi:.6f})" for lo, hi in (cua[k] for k in ds_con))
        vf = f"select='{bt}'," + (loc + "," if loc else "") + f"showinfo,scale={W}:{H}:flags=bicubic"
        cmd = [C.duong("ffmpeg"), "-hide_banner", "-nostdin", "-nostats", "-loglevel", "info"]
        if ss > 0:
            cmd += ["-ss", f"{ss:.3f}"]
        cmd += ["-t", f"{den:.3f}", "-i", video, "-map", "0:v:0", "-an", "-sn", "-dn", "-vf", vf] + _co_giu_khung() + \
            ["-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
        p = subprocess.Popen([str(c) for c in cmd], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             creationflags=flags)
        t_ra_ds, duoi, trang = [], [], {"xong": False, "het_gio": False, "tu_xong": False}
        cv = threading.Condition()

        def _doc_loi():
            try:
                for dong in iter(p.stderr.readline, b""):
                    s = dong.decode("utf-8", "replace")
                    m = re_pts.search(s) if "showinfo" in s.lower() else None
                    with cv:
                        if m:
                            t_ra_ds.append(float(m.group(1)))
                        else:
                            duoi.append(s.strip())
                            del duoi[:-25]
                        cv.notify_all()
            finally:
                with cv:
                    trang["xong"] = True
                    cv.notify_all()

        han = min(DOC_GOC["han_giay"] + DOC_GOC["han_moi_giay"] * den, DOC_GOC["han_toi_da"])

        def _giet():
            trang["het_gio"] = True
            try:
                p.kill()
            except Exception:
                pass

        th = threading.Thread(target=_doc_loi, daemon=True)
        th.start()
        hen = threading.Timer(han, _giet)
        hen.daemon = True
        hen.start()
        i = 0
        con = set(ds_con)
        try:
            while con:
                buf = p.stdout.read(n)
                if not buf or len(buf) < n:
                    trang["tu_xong"] = True                    # ffmpeg tự hết (không phải mình giết vì đủ khung)
                    break
                with cv:
                    cv.wait_for(lambda: len(t_ra_ds) > i or trang["xong"], timeout=30)
                    if len(t_ra_ds) <= i:
                        raise RuntimeError(f"ffmpeg ra khung thứ {i + 1} mà không có mốc thời gian (showinfo) — không khớp được khung với giây")
                    t_ra = t_ra_ds[i]
                i += 1
                k = next((k for k in ds_con if k in con and cua[k][0] <= t_ra <= cua[k][1]), None)
                if k is None:
                    continue                                   # khung ngoài mọi cửa sổ → bỏ, không gán sai mốc
                con.discard(k)
                f = np.frombuffer(buf, np.uint8).reshape(H, W, 3)
                for t in chon[k]:
                    xu_ly(t, f)
        finally:
            try:
                p.kill()                   # đủ khung rồi (hoặc lỗi) → không chờ ffmpeg giải mã nốt phần thừa của lượt
            except Exception:
                pass
            try:
                p.stdout.close()
            except Exception:
                pass
            p.wait()
            hen.cancel()
            th.join(timeout=5)
        if trang["het_gio"]:
            raise RuntimeError(f"đọc khung video mẫu {os.path.basename(video)} quá {han:.0f}s ở đoạn {moc[0]:.2f}–{moc[-1]:.2f}s "
                               "(máy quá tải / tệp ở ổ chậm) — đã dừng lượt này")
        return set(ds_con) - con, p.returncode, trang["tu_xong"], duoi

    con = set(ds)
    so_moc = 0
    lan = 0
    for lui_ss in DOC_GOC["lui_ss"]:
        duoc, ma, tu_xong, duoi = _giai_ma(sorted(con), lui_ss)
        lan += 1
        con -= duoc
        so_moc += sum(len(chon[k]) for k in duoc)
        if not con:
            break
        if ma not in (0, None) and not duoc:
            # ffmpeg BÁO LỖI mà không ra khung (vd bộ lọc màu không dựng được với tệp này) → _doc_goc_nhieu quyết (đọc lại không đổi màu)
            raise RuntimeError(f"ffmpeg không ra khung nào của video mẫu ở {moc[0]:.2f}–{moc[-1]:.2f}s (mã {ma}): "
                               + (" | ".join(x for x in duoi[-4:] if x)[-300:] or "không có thông báo"))
        if lui_ss is None or min(p_rel[k] for k in con) <= lui_ss:
            break                                              # lần này đã giải mã từ đầu tệp — lùi nữa không thêm được gì
        # ffmpeg kết thúc bình thường mà thiếu khung: bộ tách tua rơi SAU điểm tua (MPEG-TS / tệp không chỉ mục) → lùi xa hơn cho khung còn thiếu
    if so_moc == 0:
        raise RuntimeError(f"ffmpeg không ra khung nào của video mẫu ở {moc[0]:.2f}–{moc[-1]:.2f}s sau {lan} lần tua")
    if lan > 1:
        log(f"(đọc khung video mẫu {os.path.basename(video)}: tua không chính xác ở {moc[0]:.2f}–{moc[-1]:.2f}s — đã đọc lại lùi xa hơn ({lan} lần))")
    if con:
        log(f"(đọc khung video mẫu: lượt {moc[0]:.2f}–{moc[-1]:.2f}s của {os.path.basename(video)} thiếu {len(con)}/{len(ds)} khung "
            f"(pts {', '.join(f'{p_rel[k]:.3f}' for k in sorted(con)[:5])}s không ra khỏi bộ giải mã))")
    return so_moc


def _doc_goc_nhieu(video, info, yeu_cau, log=None):
    """Khung VIDEO GỐC (độ phân giải đầy đủ) tại các GIÂY yêu cầu. 1.2.23 (J-08): trước đây cv2 đọc tuần tự từ khung 0 tới khung cuối cần
    (giải mã CẢ video 4K để lấy vài chục ảnh) và lấy khung theo round(t × fps trung bình) — lệch giờ với video VFR (iPhone, quay màn hình),
    không đổi màu HDR/10-bit → ảnh bệt. Nay: pts THẬT từng khung (ffprobe đọc gói, không giải mã) → mỗi mốc lấy khung ĐANG HIỆN (khung cuối
    có pts ≤ mốc — đúng cả VFR có khoảng đứng yên), ffmpeg chọn đúng pts đó, gom mốc gần nhau thành lượt (tua tới từng lượt), cùng bộ lọc
    màu loc_mau_vao như proxy/dựng.
    yeu_cau: {khoá: (giây, hộp chuẩn hoá [x0,y0,x1,y1], (rộng, cao) đích | None)} → {khoá: BGR đã cắt (và thu/phóng nếu có đích)}.
    Lượt lỗi → ghi log rõ, các khoá của lượt đó vắng; MỌI lượt lỗi → RuntimeError."""
    log = log or (lambda m: C.log(None, m))
    W, H = int(info.get("w") or 0), int(info.get("h") or 0)
    if W < 2 or H < 2:
        raise RuntimeError(f"không biết kích thước khung của {os.path.basename(video)} (ffprobe không thấy luồng hình)")
    fps = float(info.get("fps") or 30.0) or 30.0
    dur = float(info.get("dur") or 0)
    if not yeu_cau:
        return {}
    theo_t = {}
    for k, (t, hop, dich) in yeu_cau.items():
        t = max(0.0, float(t))
        if dur > 0:
            t = min(t, dur)                                 # mốc qua đuôi → khung cuối (khung đang hiện = khung cuối có pts ≤ mốc)
        theo_t.setdefault(round(t, 4), []).append((k, hop, dich))
    ra = {}
    bat_dau = _bat_dau_tep(video)                           # lỗi (tệp hỏng / không đọc được) → _LoiMoc tiếng Việt lên trên

    def xu_ly(t, f):
        for k, hop, dich in theo_t.get(t) or []:
            x0, y0 = int(hop[0] * W), int(hop[1] * H)
            x1, y1 = max(x0 + 2, int(math.ceil(hop[2] * W))), max(y0 + 2, int(math.ceil(hop[3] * H)))
            c = f[y0:y1, x0:x1]
            if dich:
                c = cv2.resize(c, dich, interpolation=cv2.INTER_AREA if c.shape[1] >= dich[0] else cv2.INTER_CUBIC)
            ra[k] = np.ascontiguousarray(c)

    luot = _cum_moc(sorted(theo_t))
    loi = []
    dung_loc = True
    for moc in luot:
        try:
            _doc_mot_luot(video, info, W, H, fps, moc, xu_ly, dung_loc=dung_loc, bat_dau=bat_dau, log=log)
        except _LoiMoc as ex:                               # lỗi đọc mốc (tệp) — đọc lại không đổi màu không cứu được
            loi.append(f"{type(ex).__name__}: {str(ex)[:240]}")
            continue
        except Exception as ex:
            loc = ""
            try:
                loc = C.loc_mau_vao(info) or "" if dung_loc else ""
            except Exception:
                loc = "?"
            if not loc:
                loi.append(f"{type(ex).__name__}: {str(ex)[:240]}")
                continue
            # bộ lọc màu (HDR/10-bit → SDR) hỏng với tệp này (vd gắn thẻ BT.2020 mà không ghi hàm truyền → zscale "no path between
            # colorspaces"): đọc lại KHÔNG đổi màu cho mọi lượt còn lại — ảnh vẫn đúng giờ, màu có thể bệt; báo rõ trong log
            dung_loc = False
            log(f"(đọc khung video mẫu: bộ lọc màu «{loc[:60]}…» lỗi ({str(ex)[:160]}) — đọc lại KHÔNG đổi màu HDR/10-bit, màu ảnh soi có thể "
                "bệt; tin số đo màu của máy hơn mắt)")
            try:
                _doc_mot_luot(video, info, W, H, fps, moc, xu_ly, dung_loc=False, bat_dau=bat_dau, log=log)
            except Exception as ex2:
                loi.append(f"{type(ex2).__name__}: {str(ex2)[:240]}")
    if loi:
        if not ra and yeu_cau:
            raise RuntimeError(f"không đọc được khung nào của video mẫu ({len(loi)}/{len(luot)} lượt lỗi): {loi[0]}")
        log(f"(đọc khung video mẫu: {len(loi)}/{len(luot)} lượt lỗi — thiếu {len(yeu_cau) - len(ra)}/{len(yeu_cau)} ảnh: {loi[0]})")
    elif len(ra) < len(yeu_cau):
        log(f"(đọc khung video mẫu: thiếu {len(yeu_cau) - len(ra)}/{len(yeu_cau)} ảnh — bộ giải mã không trả khung ở vài mốc)")
    return ra


def _crop_goc(sk, Wo, Ho):
    """hộp chữ (+ thẻ nền) lúc đủ, px video gốc, có lề để thấy viền/bóng/bo góc"""
    h = _hop_su_kien(sk)
    x0, y0, x1, y1 = h[0] * Wo, h[1] * Ho, h[2] * Wo, h[3] * Ho
    bh = y1 - y0
    p = max(0.35 * bh, 0.015 * Wo)
    x0 = max(0, int(x0 - p)) // 2 * 2; y0 = max(0, int(y0 - p)) // 2 * 2
    x1 = min(Wo, int(math.ceil(x1 + p))); y1 = min(Ho, int(math.ceil(y1 + p)))
    w = max(16, (x1 - x0) // 2 * 2); hh = max(16, (y1 - y0) // 2 * 2)
    w = min(w, Wo - x0); hh = min(hh, Ho - y0)
    return x0, y0, w, hh


def _phong(bgr, s):
    if abs(s - 1.0) < 1e-3:
        return bgr
    w, h = max(2, int(round(bgr.shape[1] * s))), max(2, int(round(bgr.shape[0] * s)))
    return cv2.resize(bgr, (w, h), interpolation=cv2.INTER_LANCZOS4 if s > 1 else cv2.INTER_AREA)


def _nhan_sk(sk, t_bd, t_du):
    t = sk.get("tinh") or {}
    v = sk.get("vao") or {}
    r = sk.get("ra") or {}
    nen = t.get("nen") or {}
    if sk.get("_vet"):
        return [f"{sk['id']} · {sk['vai']} (vệt chữ OCR thô, máy CHƯA đo dày — chỉ có mắt bạn)",
                f"có chữ trong khoảng {sk['t_vao']}–{sk['t_ra']}s (bước dò 0,5 s: lúc vào thật nằm trong ~0,5 s trước {sk['t_vao']}s)",
                "không có số đo kiểu vào/ra, font, màu — tự nhìn"]
    d1 = f"{sk['id']} · {sk['vai']} · OCR «{(t.get('chu_ocr') or '').strip()[:70]}»"
    d2 = (f"VÀO {v.get('kieu')}{('/' + v['huong']) if v.get('huong') else ''} {v.get('dai', '?')}s {v.get('ease') or ''}"
          f" (máy: bắt đầu {t_bd:.2f}s → đủ {t_du:.2f}s)"
          + (f" · RA {r.get('kieu')} {r.get('dai', '')}s" if r else (f" · RA ? (chưa đo, biến mất ~{sk['t_ra']}s)" if sk.get("t_ra") else ""))
          + (f" · THẺ vào {sk['vao_nen'].get('kieu')} {sk['vao_nen'].get('dai', '')}s" if sk.get("vao_nen") else ""))
    d3 = ("máy đo: " + ", ".join(x for x in (
        f"mực {t.get('cao_muc_px_1920')}px/1920" if t.get("cao_muc_px_1920") else "",
        f"{t.get('hoa')}" if t.get("hoa") else "", f"đậm~{t.get('dam_uoc')}" if t.get("dam_uoc") else "",
        f"chữ {t.get('mau_chu')}" if t.get("mau_chu") else "", f"viền={t.get('vien_chu')}" if "vien_chu" in t else "",
        f"bóng={t.get('bong_chu')}" if "bong_chu" in t else "",
        f"nền {nen.get('hinh')} bo{nen.get('bo_px_1080')} {nen.get('mau')}" if nen else "nền: không đo thấy",
        f"{(t.get('so_voi_mat') or {}).get('vi_tri')}" if t.get("so_voi_mat") else "") if x))
    return [d1, d2, d3]


def _lien_ket(p, q):
    """đặt tệp p ở tên q mà KHÔNG chép đôi: hardlink (cùng ổ) → không được thì dời"""
    try:
        if os.path.exists(q):
            os.remove(q)
        os.link(p, q)
    except OSError:
        os.replace(p, q)
    return q


def _bang_chung(video, thu_muc, dh, info, log=print, yc_them=None):
    """proxy 540p → khung.do + khung.bang(day); mỗi sự kiện tiêu biểu: dải SOI (12 khung/s, ô ≥ 260 px) + CẬN CHỮ — cả hai cắt từ
    VIDEO GỐC trong một lượt đọc → {"khung": [jpg], "soi": [jpg], "chi_tiet": [jpg], "su_kien": [id], "giay": {...}, "goc_them": {...}}
    yc_them: yêu cầu khung thêm (bảng đều / bảng sự kiện của chuan_bi) đọc chung lượt → trả ở "goc_them"."""
    t0 = time.time()
    g = {}
    for m in ("bang-su-kien-khung-*.jpg", "bang-su-kien-soi-*.jpg", "bang-su-kien-chi-tiet-chu-*.jpg"):
        for p in glob.glob(os.path.join(glob.escape(thu_muc), m)):
            try:
                os.remove(p)
            except OSError:
                pass
    ra = {"khung": [], "soi": [], "chi_tiet": [], "su_kien": [], "goc_them": {}, "loi": {}, "su_kien_loi": {}}
    dur = float(info.get("dur") or 0)
    proxy, fps_p = _proxy_mau(video, thu_muc, info, log)
    g["proxy"] = round(time.time() - t0, 1)
    K = _nap_khung_doc()
    # ---- tầng 1 + 2 của mắt ba tầng: toàn video dày
    try:
        t1 = time.time()
        K.do(thu_muc, proxy)
        g["tang1"] = round(time.time() - t1, 1)
        t1 = time.time()
        bk = K.bang(thu_muc, BC["bang_muc"], ten="bang-khung")
        for i, p in enumerate(bk.get("anh") or []):
            # 1.2.21: không chép đôi — doc/bang-khung*.jpg ghi một lần, tên bang-su-kien-khung-N là hardlink (hoặc dời)
            ra["khung"].append(_lien_ket(p, os.path.join(thu_muc, f"bang-su-kien-khung-{i + 1}.jpg")))
        g["tang2"] = round(time.time() - t1, 1)
        ra["khung_meta"] = {"so_khung": bk.get("so_khung"), "muc": bk.get("muc"),
                            "khoang": [[b.get("tu"), b.get("den")] for b in bk.get("bang") or []]}
        if not ra["khung"]:
            ra["loi"]["bang_khung"] = "doc/khung.py không ra bảng khung nào"
    except Exception as e:
        ra["loi"]["bang_khung"] = f"{type(e).__name__}: {str(e)[:200]}"          # T4-03: báo lên chuan_bi (trước: chỉ một dòng log)
        log(f"(bảng khung tầng 1–2 chưa chạy được: {str(e)[:200]})")
    chon = _chon_su_kien(dh or {}, BC["toi_da_su_kien"])
    ra["so_chon"] = len(chon)
    if not chon:
        if yc_them:
            t1 = time.time()
            ra["goc_them"] = _doc_goc_nhieu(video, info, dict(yc_them), log=log)
            g["doc_goc"] = round(time.time() - t1, 1)
        g["tong"] = round(time.time() - t0, 1)
        ra["giay"] = g
        return ra
    cap = cv2.VideoCapture(proxy)
    Wp, Hp = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    n_p = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    cap.release()
    Wo, Ho = int(info["w"]), int(info["h"])
    fps_o = float(info.get("fps") or 30.0) or 30.0
    jt = lambda t: max(0, min(n_p - 1 if n_p else 10 ** 9, int(round(t * fps_p))))
    # ---- kế hoạch: mọi khung cần cắt từ video gốc (một lượt đọc)
    ke_hoach, yc, can_j = [], {}, set()
    for sk in chon:
        moc = _moc(sk, dur)
        t_bd, t_du, t_ra, r_bd, r_het, t_hien = moc
        cs = _cua_so_soi(sk, dur)
        x, y, w, h = _roi_soi(sk, Wo, Ho)
        s = BC["o_soi"] / float(min(w, h))                 # cạnh ngắn ô soi = o_soi
        cw, ch = max(2, int(round(w * s))), max(2, int(round(h * s)))
        roi_n = [x / Wo, y / Ho, (x + w) / Wo, (y + h) / Ho]
        for pha, ts in cs:
            for t in ts:
                yc[(sk["id"], "soi", pha, t)] = (t, roi_n, (cw, ch))
        cx, cy, cw2, ch2 = _crop_goc(sk, Wo, Ho)
        crop_n = [cx / Wo, cy / Ho, (cx + cw2) / Wo, (cy + ch2) / Ho]
        dai = t_du - t_bd
        if sk.get("_vet"):
            t30, t70 = t_bd, float(sk["t_vao"])
            n30, n70 = f"~0,45 s trước khi máy dò thấy · {t30:.2f}s", f"lúc máy dò thấy · {t70:.2f}s"
        elif dai >= 2.0 / fps_o:
            t30, t70 = t_bd + 0.3 * dai, t_bd + 0.7 * dai
            n30, n70 = f"30% quá trình vào · {t30:.2f}s", f"70% quá trình vào · {t70:.2f}s"
        else:
            t30, t70 = max(0.0, t_bd - 0.1), t_du
            n30, n70 = f"trước khi vào · {t30:.2f}s (máy: bật ngay)", f"khung vừa hiện · {t70:.2f}s"
        for ten, t in (("du", t_hien), ("30", t30), ("70", t70)):
            yc[(sk["id"], "can", ten, 0)] = (t, crop_n, None)
        can_j.add(jt(t_hien))
        ke_hoach.append(dict(sk=sk, moc=moc, cs=cs, o=(cw, ch, s), can=(cx, cy, cw2, ch2), t3=(t30, t70, n30, n70)))
    t1 = time.time()
    if yc_them:
        yc.update(yc_them)
    goc = _doc_goc_nhieu(video, info, yc, log=log)
    if yc_them:
        ra["goc_them"] = {k: goc.pop(k) for k in list(yc_them) if k in goc}
    g["doc_goc"] = round(time.time() - t1, 1)
    t1 = time.time()
    kh = K._doc_khung(proxy, sorted(can_j))
    g["doc_proxy"] = round(time.time() - t1, 1)
    t1 = time.time()
    rong = BC["canh_bang"]
    for kh_ in ke_hoach:
        sk = kh_["sk"]
        sid = sk["id"]
        try:
            t_bd, t_du, t_ra, r_bd, r_het, t_hien = kh_["moc"]
            nhan = _nhan_sk(sk, t_bd, t_du)
            # (a) dải SOI
            cw, ch, s = kh_["o"]
            tieu = _khoi_chu(nhan + [f"DẢI SOI {BC['soi_fps']:.0f} khung/s, vùng quanh chữ cắt từ video gốc (×{s:.2f}) "
                                     f"(vàng = máy đo bắt đầu, xanh = máy đo đủ, đỏ = hết lúc ra)"], rong)
            khoi = []
            for pha, ts in kh_["cs"]:
                khoi.append(_khoi_chu([f"— {pha} —"], rong, co=15))
                if pha == "VÀO":
                    kb = min(ts, key=lambda t: abs(t - t_bd)); kd = min(ts, key=lambda t: abs(t - t_du))
                    mb, md = (255, 215, 0), (60, 220, 90)
                else:
                    kb = min(ts, key=lambda t: abs(t - r_bd)) if r_bd is not None else None
                    kd = min(ts, key=lambda t: abs(t - (r_het if r_het is not None else t_ra)))
                    mb, md = (255, 215, 0), (240, 70, 60)
                if sk.get("_vet"):
                    kb = kd = None
                o = [(goc.get((sid, "soi", pha, t)), f"{t:.2f}s", mb if t == kb else md if t == kd else None) for t in ts]
                khoi += _hang_o(o, cw, ch, rong)
            ra["soi"] += _ghi_trang(khoi, rong, lambda i: os.path.join(thu_muc, f"bang-su-kien-soi-{sid}.jpg" if i == 0 else f"bang-su-kien-soi-{sid}-{i + 1}.jpg"), tieu)
            # (b) CẬN CHỮ
            cx, cy, cw2, ch2 = kh_["can"]
            t30, t70, n30, n70 = kh_["t3"]
            du = goc.get((sid, "can", "du", 0))
            if du is None:
                raise RuntimeError("không đọc được khung gốc lúc đủ")
            cw2, ch2 = du.shape[1], du.shape[0]
            sc = max(BC["can_rong"] / float(cw2), BC["can_cao"] / float(ch2), 1.0)
            sc = min(sc, BC["can_rong_max"] / float(cw2), BC["can_cao_max"] / float(ch2), BC["can_phong_max"])
            to = _phong(du, sc)
            sc2 = sc if 2 * to.shape[1] + 24 <= rong else (rong - 24) / (2.0 * cw2)
            if ch2 > cw2:                                      # cận dọc (đồ hoạ cao): 30%/70% nửa cỡ, đứng cạnh ảnh đủ
                sc2 = 0.5 * sc
            nho = [(_phong(goc[(sid, "can", k, 0)], sc2) if goc.get((sid, "can", k, 0)) is not None else None) for k in ("30", "70")]
            fp = kh.get(jt(t_hien))
            toan = None
            if fp is not None:
                fp = fp.copy()
                cv2.rectangle(fp, (int(cx * Wp / Wo), int(cy * Hp / Ho)), (int((cx + cw2) * Wp / Wo), int((cy + ch2) * Hp / Ho)), (0, 140, 255), 2)
                th = int(min(560, max(300, to.shape[0])))
                toan = cv2.resize(fp, (max(2, int(round(th * Wp / float(Hp)))), th), interpolation=cv2.INTER_AREA)
            khoi, cur, cur_w = [], [], 6
            for anh, nh in ((to, f"ĐỦ · {t_hien:.2f}s · gốc {Wo}×{Ho}, phóng ×{sc:.1f}"), (toan, "toàn khung (proxy) · ô cam = vùng cận"),
                            (nho[0], n30), (nho[1], n70)):
                if anh is None:
                    continue
                wo = max(anh.shape[1], int(_fnt(15, True).getlength(nh)) + 4)
                if cur and cur_w + wo + 6 > rong:
                    khoi.append(_ghep_ngang(cur, cur_w)); cur, cur_w = [], 6
                cur.append((anh, nh)); cur_w += wo + 6
            if cur:
                khoi.append(_ghep_ngang(cur, cur_w))
            rong2 = min(rong, max(900, max(k.shape[1] for k in khoi)))
            khoi = [_le_phai(k, rong2) for k in khoi]
            tieu2 = _khoi_chu(nhan + ["CẬN CHỮ từ VIDEO GỐC: nhìn font (có chân/không chân, đậm, HOA), viền, bóng, nền thẻ, bo góc, màu, "
                                      "cách chữ hiện (từng ký tự / từng từ / mặt nạ / mờ / phóng)"], rong2)
            ra["chi_tiet"] += _ghi_trang(khoi, rong2, lambda i: os.path.join(thu_muc, f"bang-su-kien-chi-tiet-chu-{sid}.jpg" if i == 0 else f"bang-su-kien-chi-tiet-chu-{sid}-{i + 1}.jpg"), tieu2, chat=92)
            ra["su_kien"].append(sid)
        except Exception as e:
            import traceback
            ra["su_kien_loi"][sid] = f"{type(e).__name__}: {str(e)[:160]}"
            log(f"  (bằng chứng {sid} lỗi: {traceback.format_exc(limit=2)[-300:]})")
    g["ve"] = round(time.time() - t1, 1)
    g["tong"] = round(time.time() - t0, 1)
    ra["giay"] = g
    log(f"  bằng chứng nhìn rõ: {len(ra['khung'])} bảng khung, {len(ra['soi'])} dải soi, {len(ra['chi_tiet'])} cận chữ "
        f"({len(ra['su_kien'])} sự kiện) trong {g['tong']}s {g}")
    return ra


def _ghep_ngang(ds, rong):
    """[(BGR, nhãn)] → một hàng RGB: nhãn trên, ảnh dưới; mỗi ô rộng = max(ảnh, nhãn) để nhãn không chồng nhau"""
    from PIL import Image, ImageDraw
    f = _fnt(15, True)
    cao = max(a.shape[0] for a, _ in ds) + 26
    o = [max(a.shape[1], int(f.getlength(nh)) + 4) for a, nh in ds]
    rong = int(min(BC["canh_bang"], max(rong, 6 + sum(w + 6 for w in o))))
    im = np.full((cao, rong, 3), _DEN, np.uint8)
    x = 6
    for (a, _), w in zip(ds, o):
        ww = min(a.shape[1], rong - x)
        if ww > 0:
            im[22:22 + a.shape[0], x:x + ww] = cv2.cvtColor(a[:, :ww], cv2.COLOR_BGR2RGB)
        x += w + 6
    pi = Image.fromarray(im)
    dr = ImageDraw.Draw(pi)
    x = 6
    for (a, nh), w in zip(ds, o):
        dr.text((x, 2), nh, font=f, fill=(255, 210, 0))
        x += w + 6
    return np.asarray(pi)


def _le_phai(k, rong):
    if k.shape[1] == rong:
        return k
    if k.shape[1] > rong:
        return k[:, :rong]
    ra = np.full((k.shape[0], rong, 3), _DEN, np.uint8)
    ra[:, :k.shape[1]] = k
    return ra


HUONG_DAN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "HUONG-DAN-AI.md")


TEN_PHA = {"proxy": "proxy 540p", "mat": "mặt trung bình", "dong_hoc": "động học (kiểu chữ vào/ra, thời lượng, cỡ, màu đo máy)",
           "bang_chung": "bằng chứng nhìn rõ (dải soi + cận chữ)", "bang_khung": "bảng khung dày toàn video",
           "bang_deu": "bảng khung đều + khung quanh cắt cảnh"}
PHA_COT_LOI = ("dong_hoc", "bang_chung", "bang_khung", "bang_deu")   # thiếu một trong các pha này → KHÔNG coi là đã đo xong


class HocThieu(RuntimeError):
    """1.2.23 (T4-03): chuan_bi đo THIẾU pha cốt lõi. so-lieu.json KHÔNG được ghi (nơi gọi coi so-lieu.json là dấu 'đã đo xong' →
    lần sau chạy lại; pha đã xong được dùng lại). Phần đo được: .kq (cùng dạng kết quả chuan_bi); pha thiếu: .thieu [{"pha", "ly_do"}];
    số lần liên tiếp đã thiếu: .lan (≥ 2 → thông báo mở đầu 'LỖI CẦN BÁO NHÀ SẢN XUẤT')."""

    def __init__(self, thong_bao, kq=None, thieu=None, lan=1):
        super().__init__(thong_bao)
        self.kq, self.thieu, self.lan = kq or {}, list(thieu or []), int(lan or 1)


def _thoi_luong_du_phong(video, han=180):
    """1.2.23 (J-07): dur khi header không ghi (webm quay màn hình bằng trình duyệt, tệp đang ghi dở): ffmpeg chép luồng hình sang null
    (KHÔNG giải mã, nhanh) → mốc time= cuối cùng. → giây (0 khi không đọc được)."""
    ma, _, err = C.sh([C.duong("ffmpeg"), "-hide_banner", "-nostdin", "-i", video, "-map", "0:v:0", "-c", "copy", "-f", "null", "-"], timeout=han)
    ts = re.findall(r"time=\s*(\d+):(\d+):(\d+(?:\.\d+)?)", err or "")
    if not ts:
        return 0.0
    h, m, s = ts[-1]
    return int(h) * 3600 + int(m) * 60 + float(s)


def _xoa(p, log):
    try:
        if os.path.isfile(p):
            os.remove(p)
    except OSError as ex:
        log(f"(không xoá được {os.path.basename(p)}: {ex})")


def _dh_cu(thu_muc, video, truoc, DH):
    """lần trước THIẾU nhưng pha động học đã xong (cùng video, cùng phiên bộ đo) → dùng lại dong_hoc.json, không đo lại (đo dày tốn nhất)"""
    if not truoc or truoc.get("khoa_video") != C.bam(video) or (truoc.get("pha") or {}).get("dong_hoc") != "ok":
        return None
    dh = C.doc_json(os.path.join(thu_muc, "dong_hoc.json"))
    if not isinstance(dh, dict) or dh.get("phien_ban") != getattr(DH, "PHIEN_BAN", None) or not isinstance(dh.get("spec_may"), dict):
        return None
    if (dh.get("ocr_loi") or {}).get("tong"):                # T4-02 vòng 3: lần trước có khung OCR lỗi (dưới ngưỡng) → đo lại, không dùng lại
        return None
    dh["anh"] = [p for p in dh.get("anh") or [] if os.path.isfile(p)]
    dh["duong"] = os.path.join(thu_muc, "dong_hoc.json")
    return dh


def chuan_bi(video, thu_muc, log=print, dong_hoc=True, bang_chung=True):
    """→ {"bang_deu": jpg, "bang_su_kien": [jpg...], "so_lieu": {...}, "dong_hoc": json, "spec_may": json,
          "bang_khung": [jpg], "soi": [jpg], "chi_tiet_chu": [jpg]} — máy đo, chưa gọi AI.
    bang_su_kien (thứ tự mở): bang-su-kien-N (quanh cắt cảnh) → bang-su-kien-khung-N (khung dày toàn video, tầng 2 mức "day")
    → bang-su-kien-dong-hoc-N (dải động học) → mỗi sự kiện tiêu biểu: bang-su-kien-soi-<id> + bang-su-kien-chi-tiet-chu-<id>
    1.2.21: cắt cảnh lấy từ quét thô của dong_hoc (không còn ffmpeg scene-detect riêng); bảng đều + bảng sự kiện + dải soi + cận chữ
    đọc video gốc; proxy 540p tạo trước để dong_hoc/ban_ghi dùng cho mặt nạ người.
    1.2.23: video không đọc được → RuntimeError tiếng Việt (J-07; trước: SystemExit lọt qua `except Exception` của nơi gọi, giết cả bước
    đọc). Trạng thái TỪNG PHA ghi ở so_lieu["pha"] (ok | lỗi: … | bo); thiếu pha cốt lõi (PHA_COT_LOI) → KHÔNG ghi so-lieu.json, ghi
    so-lieu-thieu.json rồi ném HocThieu (T4-03; trước: lỗi bị đóng dấu 'đã xong' vĩnh viễn)."""
    os.makedirs(thu_muc, exist_ok=True)
    t_all = time.time()
    g = {}
    ten = os.path.basename(video)
    info = C.ffprobe(video)
    if not info:
        ly = (C.ly_do_ffprobe(video) if hasattr(C, "ly_do_ffprobe") else None) or "ffprobe không đọc được"
        raise RuntimeError(f"không đọc được video mẫu {ten}: {ly} — tệp hỏng, tải chưa xong hoặc không phải video; gửi lại tệp mẫu khác")
    if not info.get("w") or not info.get("h"):
        raise RuntimeError(f"video mẫu {ten} không có luồng hình (chỉ có tiếng / tệp hỏng) — gửi lại tệp mẫu khác")
    dur = float(info.get("dur") or 0)
    if dur <= 0:
        dur = _thoi_luong_du_phong(video)
        if dur <= 0:
            raise RuntimeError(f"không đọc được thời lượng video mẫu {ten} (header không ghi, chép luồng hình cũng không ra mốc giờ) — "
                               "tệp đang ghi dở / tải dở; mở và xuất lại thành mp4 rồi gửi lại")
        info = dict(info, dur=dur)
        log(f"(video mẫu không ghi thời lượng trong header — đo bằng cách chép luồng hình: {dur:.2f}s)")
    p_thieu = os.path.join(thu_muc, "so-lieu-thieu.json")
    truoc = C.doc_json(p_thieu)
    truoc = truoc if isinstance(truoc, dict) else None
    pha = {}
    canh_bao = []
    so_lieu = {"dur": dur, "w": info.get("w"), "h": info.get("h"), "fps": info.get("fps"), "khoa_video": C.bam(video), "pha": pha}
    # 0) proxy 540p trước (dong_hoc/ban_ghi tách người trên proxy; bằng chứng dùng lại)
    try:
        t1 = time.time()
        _proxy_mau(video, thu_muc, info, log)
        g["proxy"] = round(time.time() - t1, 1)
        pha["proxy"] = "ok"
    except Exception as e:
        pha["proxy"] = f"lỗi: {type(e).__name__}: {str(e)[:200]}"
        log(f"(proxy mẫu chưa tạo được: {str(e)[:160]})")
    # 1) mặt trung bình nếu có doc.mat
    try:
        t1 = time.time()
        from doc import mat as M
        tmp = os.path.join(thu_muc, "_mat")
        os.makedirs(tmp, exist_ok=True)
        M.quet(tmp, video)
        mj = C.doc_json(os.path.join(tmp, "doc", "mat.json"), {}) or {}
        so_lieu["mat_tb"] = mj.get("mat_tb")
        so_lieu["nguoi_ti_le"] = mj.get("nguoi_ti_le")
        g["mat"] = round(time.time() - t1, 1)
        pha["mat"] = "ok"
    except Exception as e:
        so_lieu["mat_tb"] = None
        pha["mat"] = f"lỗi: {type(e).__name__}: {str(e)[:200]}"
        canh_bao.append(f"mắt máy chưa sẵn sàng ({type(e).__name__}: {str(e)[:120]}) — không có mặt trung bình; neo chữ so với mặt tự nhìn ảnh")
        log(f"(mắt máy chưa sẵn sàng: {e})")
    # 2) ĐỘNG HỌC đo máy (D2 chữ + D3 đồ hoạ) — cũng cho cắt cảnh (histogram quét thô). Ảnh "bang-su-kien-dong-hoc-N.jpg" để cau_noi in cho AI mở.
    kq = {"bang_deu": None, "bang_su_kien": [], "so_lieu": so_lieu}
    dh = None
    cat = []
    if dong_hoc:
        try:
            t1 = time.time()
            DH = nap_dong_hoc()
            dh = _dh_cu(thu_muc, video, truoc, DH)
            if dh is not None:
                log("  động học: dùng lại kết quả lần trước (pha này đã xong, lần trước chỉ thiếu pha khác)")
            else:
                tm = thu_muc.replace("\\", "/")
                hd = HUONG_DAN.replace("\\", "/")
                # J-07: webm không ghi thời lượng — DH.phan_tich tự bù (dong_hoc._info_video), không cần truyền info xuống
                dh = DH.phan_tich(video, thu_muc, log=log, ten_anh="bang-su-kien-dong-hoc",
                                  dong_dau_anh=f"AI: đọc {hd} · số đo {tm}/dong_hoc.json · spec máy {tm}/spec-may.json — viết spec TỪ SỐ ĐO, mắt chỉ xác nhận")
            C.ghi_json(os.path.join(thu_muc, "spec-may.json"), dh["spec_may"])
            tt = dh.get("tong_hop") or {}
            so_lieu["dong_hoc"] = {
                "duong": dh["duong"], "spec_may": os.path.join(thu_muc, "spec-may.json"), "huong_dan_ai": HUONG_DAN,
                "vao_chu": [f"{r['kieu']} {r['tan_suat']:.0%} {r['dai_tv']}s {r.get('ease') or ''}".strip() for r in (tt.get("vao_chu") or [])[:4]],
                "ra_chu": [f"{r['kieu']} {r['tan_suat']:.0%} {r['dai_tv']}s" for r in (tt.get("ra_chu") or [])[:3]],
                "vao_phu_de": [f"{r['kieu']} {r['tan_suat']:.0%}" for r in (tt.get("vao_phu_de") or [])[:2]],
                "so_lop_chu": tt.get("so_lop_chu"), "giay": dh.get("giay"),
                "so_vet_nghi_ngo": sum(1 for v in (dh.get("vet_chu") or []) if v.get("nghi_ngo"))}
            kq["dong_hoc"] = dh["duong"]
            kq["spec_may"] = os.path.join(thu_muc, "spec-may.json")
            cat = [float(c["t"]) if isinstance(c, dict) else float(c) for c in (dh.get("cat") or [])]
            g["dong_hoc"] = round(time.time() - t1, 1)
            pha["dong_hoc"] = "ok"
            if (dh.get("ocr_loi") or {}).get("tong"):           # T4-02 vòng 3: lỗi OCR dưới ngưỡng — nói thẳng cho AI, không im lặng
                ol = dh["ocr_loi"]
                so_lieu["dong_hoc"]["ocr_loi"] = ol
                canh_bao.append(f"OCR lỗi {ol['tong']} lượt (quét thô {ol.get('quet_tho', 0)}, đo dày {ol.get('do_day', 0)}) — vài vệt chữ có thể "
                                "thiếu / lệch giờ vào; khung lỗi KHÔNG phải 'không có chữ'. Nếu lặp lại: mở Bác sĩ Studio cài lại gói OCR")
        except Exception as e:
            import traceback
            dh = None
            # T4-02: OcrKhongChay mang cách sửa (Bác sĩ Studio → cài lại gói OCR) ở cuối câu — giữ đủ để HocThieu đưa tới người dùng/AI
            gh = 600 if type(e).__name__ in ("OcrKhongChay", "DocLoi", "DocDungIm") else 200
            so_lieu["dong_hoc"] = {"loi": str(e)[:max(300, gh)]}
            pha["dong_hoc"] = f"lỗi: {type(e).__name__}: {str(e)[:gh]}"
            log(f"(động học chưa chạy được: {traceback.format_exc(limit=3)[-400:]})")
    else:
        pha["dong_hoc"] = "bo"
    cat = sorted(t for t in cat if 0.3 < t < dur - 0.3)
    so_lieu.update({"so_cat": len(cat), "canh_tb_s": round(dur / (len(cat) + 1), 2), "cat": [round(t, 2) for t in cat]})
    # 3) kế hoạch khung: bảng đều 24 khung + dải 4 khung quanh mỗi sự kiện (−0.3 / 0 / +0.4 / +1.0 s, tối đa 16 sự kiện) — đọc gốc cùng lượt (4)
    ts = [dur * (i + 0.5) / 24 for i in range(24)]
    su_kien = cat[:16] if cat else [dur * i / 8 for i in range(1, 8)]
    ts2 = [max(0.0, min(dur - 0.05, x)) for t in su_kien for x in (t - 0.3, t, t + 0.4, t + 1.0)]
    yc = _yc_khung(info, ts, 270, "deu")
    yc.update(_yc_khung(info, ts2, 220, "sk"))
    # 4) BẰNG CHỨNG NHÌN RÕ: bảng khung dày toàn video (doc/khung.py tầng 1+2 trên proxy 540p) + mỗi sự kiện tiêu biểu một dải SOI
    # (12 khung/s quanh lúc vào/ra) và một ảnh CẬN CHỮ từ video gốc — chung lượt đọc với (3).
    goc = {}
    bc = None
    if bang_chung:
        try:
            t1 = time.time()
            bc = _bang_chung(video, thu_muc, dh if dong_hoc else None, info, log=log, yc_them=yc)
            goc = bc.get("goc_them") or {}
            g["bang_chung"] = round(time.time() - t1, 1)
            if bc.get("so_chon") and not bc["su_kien"]:
                pha["bang_chung"] = "lỗi: mọi sự kiện đều hỏng — " + "; ".join(f"{k}: {v}" for k, v in list(bc["su_kien_loi"].items())[:2])
            else:
                pha["bang_chung"] = "ok"
                if bc.get("su_kien_loi"):
                    canh_bao.append(f"bằng chứng {len(bc['su_kien_loi'])}/{bc.get('so_chon')} sự kiện hỏng ({', '.join(bc['su_kien_loi'])}) — "
                                    "các sự kiện đó chỉ có số đo, không có dải soi/cận chữ")
            pha["bang_khung"] = f"lỗi: {bc['loi']['bang_khung']}" if (bc.get("loi") or {}).get("bang_khung") else "ok"
        except Exception as e:
            import traceback
            so_lieu["bang_chung"] = {"loi": str(e)[:300]}
            pha["bang_chung"] = f"lỗi: {type(e).__name__}: {str(e)[:200]}"
            log(f"(bằng chứng nhìn rõ chưa chạy được: {traceback.format_exc(limit=3)[-400:]})")
    else:
        pha["bang_chung"] = pha["bang_khung"] = "bo"
    loi_doc = None
    if not goc:
        t1 = time.time()
        try:
            goc = _doc_goc_nhieu(video, info, yc, log=log)
        except Exception as e:
            loi_doc = f"{type(e).__name__}: {str(e)[:200]}"
            log(f"(đọc khung video mẫu lỗi: {loi_doc})")
        g["doc_goc"] = round(time.time() - t1, 1)
    t1 = time.time()
    ks = [_rgb(goc.get(("deu", i))) for i in range(len(ts))]
    bang_deu = _bang(ks, [f"{t:.1f}s" for t in ts], 6, os.path.join(thu_muc, "bang-deu.jpg"), f"{ten} · {dur:.0f}s · 24 khung đều")
    pha["bang_deu"] = "ok" if bang_deu else f"lỗi: {loi_doc or 'không đọc được khung nào của video mẫu'}"
    bangs = []
    for j in range(0, len(su_kien), 8):
        nhom = su_kien[j:j + 8]
        ks2, nhan = [], []
        for jj, t in enumerate(nhom):
            for kk, x in enumerate((t - 0.3, t, t + 0.4, t + 1.0)):
                ks2.append(_rgb(goc.get(("sk", (j + jj) * 4 + kk)))); nhan.append(f"{x:.2f}s")
        p = _bang(ks2, nhan, 4, os.path.join(thu_muc, f"bang-su-kien-{j // 8 + 1}.jpg"), "mỗi hàng = một sự kiện: −0.3s · 0 · +0.4s · +1.0s")
        if p:
            bangs.append(p)
    g["ve_bang"] = round(time.time() - t1, 1)
    kq["bang_deu"] = bang_deu
    kq["bang_su_kien"] = bangs + list((dh or {}).get("anh") or [])
    if bc is not None:
        theo_sk = []
        for sid in bc["su_kien"]:
            theo_sk += [p for p in bc["soi"] if os.path.basename(p).startswith(f"bang-su-kien-soi-{sid}")]
            theo_sk += [p for p in bc["chi_tiet"] if os.path.basename(p).startswith(f"bang-su-kien-chi-tiet-chu-{sid}")]
        kq["bang_su_kien"] = bangs + bc["khung"] + list((dh or {}).get("anh") or []) + theo_sk
        kq["bang_khung"], kq["soi"], kq["chi_tiet_chu"] = bc["khung"], bc["soi"], bc["chi_tiet"]
        so_lieu["bang_chung"] = {"su_kien": bc["su_kien"], "bang_khung": bc.get("khung_meta"), "giay": bc.get("giay"),
                                 "so_anh": {"khung": len(bc["khung"]), "soi": len(bc["soi"]), "chi_tiet_chu": len(bc["chi_tiet"])},
                                 "su_kien_loi": bc.get("su_kien_loi") or {}}
    g["tong"] = round(time.time() - t_all, 1)
    so_lieu["giay"] = g
    so_lieu["canh_bao"] = canh_bao
    thieu = [{"pha": k, "ly_do": str(pha[k])[len("lỗi: "):]} for k in PHA_COT_LOI if str(pha.get(k, "")).startswith("lỗi")]
    kq["canh_bao"] = canh_bao
    if thieu:
        lan = int(truoc.get("lan") or 0) + 1 if (truoc and truoc.get("khoa_video") == so_lieu["khoa_video"]) else 1
        so_lieu.update({"thieu": thieu, "lan": lan, "luc": time.strftime("%Y-%m-%d %H:%M:%S")})
        C.ghi_json(p_thieu, so_lieu)
        _xoa(os.path.join(thu_muc, "so-lieu.json"), log)          # dấu 'đã đo xong' cũ (lần trước) không còn đúng với ảnh vừa vẽ lại
        mo_ta = "; ".join(f"{TEN_PHA.get(x['pha'], x['pha'])} vì {x['ly_do']}" for x in thieu)
        may_khach = all(x["ly_do"].startswith("OcrKhongChay") for x in thieu)      # T4-02: gói OCR trên máy khách hỏng — tự sửa được
        if lan >= 2 and may_khach:
            tb = (f"học mẫu {ten} thiếu {mo_ta} (đã thử {lan} lần) — lỗi gói OCR TRÊN MÁY (không phải lỗi sản phẩm): người dùng mở "
                  "Bác sĩ Studio cài lại gói OCR rồi học lại; KHÔNG viết Style Spec từ dữ liệu thiếu")
        elif lan >= 2:
            tb = (f"LỖI CẦN BÁO NHÀ SẢN XUẤT: học mẫu {ten} thiếu {mo_ta} (đã thử {lan} lần, lỗi lặp lại) — KHÔNG viết Style Spec từ dữ liệu "
                  "thiếu; nói thẳng với người dùng phần nào máy không đo được")
        else:
            tb = (f"học mẫu {ten} thiếu {mo_ta} — chạy lại bước học để đo lại phần thiếu (phần đã xong được dùng lại); "
                  "KHÔNG viết Style Spec từ dữ liệu thiếu")
        log(f"  ! {tb}")
        kq["thieu"] = thieu
        raise HocThieu(tb, kq=kq, thieu=thieu, lan=lan)
    log(f"  chuẩn bị xong {g['tong']}s {g}")
    C.ghi_json(os.path.join(thu_muc, "so-lieu.json"), so_lieu)
    _xoa(p_thieu, log)
    return kq


def nap_dong_hoc():
    """nạp hoc/dong_hoc.py theo đường dẫn (an toàn cả khi `hoc` trên sys.path là tệp hoc.py chứ không phải gói)"""
    try:
        from hoc import dong_hoc as DH
        return DH
    except Exception:
        import importlib.util
        if "hoc_dong_hoc" in sys.modules:
            return sys.modules["hoc_dong_hoc"]
        sp = importlib.util.spec_from_file_location("hoc_dong_hoc", os.path.join(os.path.dirname(os.path.abspath(__file__)), "dong_hoc.py"))
        m = importlib.util.module_from_spec(sp)
        sys.modules["hoc_dong_hoc"] = m
        sp.loader.exec_module(m)
        return m


class _AnToan(dict):
    def __missing__(self, k):
        return "{" + k + "}"


def prompt_ai(ra, schema, cu, nl, anh):
    """prompt cho AI viết Style Spec: HUONG-DAN-AI.md (phần sau dấu ---8<---) + số đo máy, spec_may làm điểm xuất phát.
    1.2.23 (J-09): CHỈ bộ thử nội bộ v3/kiem_thu/hoc_vong.py dùng (không đóng gói). Studio học mẫu qua cau_noi hoc-chuan-bi / hoc-luu."""
    mau = open(HUONG_DAN, encoding="utf-8").read() if os.path.isfile(HUONG_DAN) else "Viết {ra} theo schema {schema}. Số đo: {so_lieu}. Ảnh: {anh}"
    if "---8<---" in mau:
        mau = mau.rsplit("---8<---", 1)[1]
    sm = C.doc_json(nl.get("spec_may") or "", None)
    du = {"ra": ra.replace("\\", "/"), "schema": json.dumps(schema, ensure_ascii=False), "cu": json.dumps(cu, ensure_ascii=False) if cu else "chưa có",
          "so_lieu": json.dumps(nl.get("so_lieu"), ensure_ascii=False), "anh": "\n".join("- " + a.replace("\\", "/") for a in anh),
          "dong_hoc": (nl.get("dong_hoc") or "(không có)").replace("\\", "/"), "spec_may": json.dumps(sm, ensure_ascii=False) if sm else "(không có)",
          "huong_dan": HUONG_DAN.replace("\\", "/")}
    return mau.format_map(_AnToan(du))


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="máy đo video mẫu (không gọi AI). Lưu bài học vào hồ sơ: cau_noi.py hoc-chuan-bi → hoc-luu.")
    ap.add_argument("--video", required=True)
    ap.add_argument("--chi-chuan-bi", metavar="THU_MUC", required=True, help="chạy máy đo vào thư mục này")
    ap.add_argument("--khong-bang-chung", action="store_true", help="bỏ bảng khung dày / dải soi / cận chữ")
    a = ap.parse_args()
    try:
        r = chuan_bi(a.video, a.chi_chuan_bi, bang_chung=not a.khong_bang_chung)
    except HocThieu as ex:
        print(str(ex)); sys.exit(3)
    except RuntimeError as ex:
        print(f"CHẶN: {ex}"); sys.exit(2)
    print(json.dumps({k: v for k, v in r.items() if k != "so_lieu"}, ensure_ascii=False, indent=1))
    print(json.dumps(r["so_lieu"].get("dong_hoc"), ensure_ascii=False, indent=1))
    print(json.dumps(r["so_lieu"].get("bang_chung"), ensure_ascii=False))
