# -*- coding: utf-8 -*-
"""1.2.24 — MÀU DA để đồng bộ màu kênh (đo vật lý, không phải gu).

Khách có LUT riêng: LUT chỉ "nhuộm" thêm lên độ lệch sẵn có giữa các clip (đèn phòng, giờ quay, máy) → áp cùng LUT mà video vẫn
lệch nhau. Đo 17/11 trên 10 clip, vùng da mặt: gốc lệch sáng 28,8 % / ấm-lạnh 20,2 %; LUT như cũ 27,4 % / 17,2 %;
cân da về cùng đích rồi mới LUT 18,4 % / 14,8 %.

    da = do_da(du_an)                 # [R,G,B] 0..1 trung bình vùng da giữa mặt (≤ 8 khung có mặt rõ) — cache doc/mau-da.json
    cb = he_so(da, dich)              # [gR,gG,gB] đưa da về đích; trần ±1 stop độ sáng, ±20 % cân trắng

Đích = màu da chuẩn của KÊNH (hồ sơ mau_kenh.da_chuan) — video đầu tiên của kênh bật «chuẩn hoá da» tự làm chuẩn (người dùng
đặt lại được trong hồ sơ). Áp bằng ghep.loc_can_bang (giữ vùng sáng — không cháy trắng)."""
import os, subprocess, json
import numpy as np
import chung

W_DO, H_DO = 216, 384
TRAN_SANG = 2.0        # ±1 stop
TRAN_CAN_TRANG = 1.2   # ±20 % mỗi kênh so với độ sáng


def _nguon_chinh(du_an):
    """proxy của nguồn vai «chinh» (src 0) theo doc/nguon.json — không có proxy thì video gốc"""
    n = chung.doc_json(os.path.join(du_an, "doc", "nguon.json")) or {}
    ds = n.get("nguon") if isinstance(n.get("nguon"), list) else []
    x = next((x for x in ds if isinstance(x, dict) and (x.get("vai") == "chinh" or int(x.get("src", -1)) == 0)), None)
    if x:                                       # proxy trước: đo TRUNG BÌNH vùng da nên 8-bit/960p đủ, nhanh hơn tua 4K HEVC 20–40 lần
        if x.get("proxy") and os.path.isfile(x["proxy"]):
            return x["proxy"]
        if x.get("duong") and os.path.isfile(x["duong"]):
            return x["duong"]
    c = n.get("chinh") if isinstance(n.get("chinh"), dict) else {}
    for k in ("duong", "proxy"):
        if c.get(k) and os.path.isfile(c[k]):
            return c[k]
    return n.get("proxy") if isinstance(n.get("proxy"), str) and os.path.isfile(n.get("proxy")) else None


def _khung(p, t, loc):
    vf = (loc + "," if loc else "") + f"scale={W_DO}:{H_DO}"          # ra RGB đủ dải (trước: out_range=tv nén dải → hệ số lệch)
    r = subprocess.run([chung.duong("ffmpeg"), "-v", "error", "-nostdin", "-ss", f"{t:.2f}", "-i", p, "-frames:v", "1", "-vf", vf,
                        "-f", "rawvideo", "-pix_fmt", "rgb48le", "-"], capture_output=True, timeout=120)
    if r.returncode != 0 or len(r.stdout) != W_DO * H_DO * 6:
        return None
    return np.frombuffer(r.stdout, dtype="<u2").reshape(H_DO, W_DO, 3).astype(np.float32) / 65535


def do_da(du_an, lam_moi=False):
    """→ [R,G,B] (0..1) trung bình vùng da giữa mặt (30–70 % ngang, 35–75 % dọc hộp mặt) trên ≤ 8 khung có mặt rõ
    (điểm > 0,85, mặt rộng > 15 % khung) — hoặc None (không có mặt / không đọc được). Kết quả nhớ ở doc/mau-da.json."""
    p_kq = os.path.join(du_an, "doc", "mau-da.json")
    src = _nguon_chinh(du_an)
    if not src or not os.path.isfile(src):
        return None
    khoa = chung.bam(src) + "-tam2"                # đổi cách đo (tâm mặt) → kết quả cũ trong doc/mau-da.json không dùng lại
    cu = chung.doc_json(p_kq) or {}
    if not lam_moi and cu.get("khoa") == khoa and isinstance(cu.get("da"), list):
        return cu["da"]
    mat = (chung.doc_json(os.path.join(du_an, "doc", "mat.json")) or {}).get("khung") or []
    kh = [k for k in mat if k.get("mat") and max(m.get("diem", 0) for m in k["mat"]) > 0.85 and max(m.get("w", 0) for m in k["mat"]) > 0.15]
    if not kh:
        chung.ghi_json(p_kq, {"khoa": khoa, "da": None, "ly_do": "không có khung mặt rõ"})
        return None
    chon = [kh[int(i * (len(kh) - 1) / 7)] for i in range(8)] if len(kh) >= 8 else kh
    loc = chung.loc_mau_vao(chung.ffprobe(src) or {}, giu_bit=True)
    da = []
    for k in chon:
        f = _khung(src, float(k["t"]), loc)
        if f is None:
            continue
        m = max(k["mat"], key=lambda z: z.get("w", 0))
        # mat.json ghi TÂM mặt (x, y) + cỡ (w, h) (doc/mat.py; khung YuNet lông mày → cằm). Vùng da: má + sống mũi quanh tâm, tránh mắt
        # và miệng. Bản đầu 1.2.24 hiểu (x, y) là góc trên-trái → đo lệch xuống cổ áo / tường (đo 18/11: 0090 bị nhân G ×1,84, ngả xanh)
        x0, x1 = int((m["x"] - 0.2 * m["w"]) * W_DO), int((m["x"] + 0.2 * m["w"]) * W_DO)
        y0, y1 = int((m["y"] - 0.05 * m["h"]) * H_DO), int((m["y"] + 0.2 * m["h"]) * H_DO)
        vung = f[max(0, y0):max(0, y1), max(0, x0):max(0, x1)].reshape(-1, 3)
        if len(vung):
            da.append(vung)
    if not da:
        chung.ghi_json(p_kq, {"khoa": khoa, "da": None, "ly_do": "không đọc được khung"})
        return None
    v = [round(float(x), 4) for x in np.concatenate(da).mean(0)]
    chung.ghi_json(p_kq, {"khoa": khoa, "da": v, "so_khung": len(da)})
    return v


def _y(c):
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def he_so(da, dich):
    """màu da hiện tại → hệ số nhân [gR,gG,gB] đưa về đích. Độ sáng kẹp ±1 stop, cân trắng kẹp ±20 %/kênh. Thiếu dữ liệu → None."""
    try:
        da = [max(1e-4, float(x)) for x in da][:3]
        dich = [max(1e-4, float(x)) for x in dich][:3]
    except (TypeError, ValueError):
        return None
    if len(da) != 3 or len(dich) != 3:
        return None
    gs = max(1 / TRAN_SANG, min(TRAN_SANG, _y(dich) / _y(da)))
    ra = []
    for i in range(3):
        rel = (dich[i] / da[i]) / (_y(dich) / _y(da))
        ra.append(round(gs * max(1 / TRAN_CAN_TRANG, min(TRAN_CAN_TRANG, rel)), 4))
    return ra
