# © 2026 Studio dựng video. STUDIO-DUNG-VIDEO · BAN QUYEN.
# Phần mềm có bản quyền. CẤM sao chép, sửa đổi, dịch ngược, phân phối lại dưới mọi hình thức.
"""1.3.0 — BÁM CHỖ LẶNG cho mép cắt MỚI của rãnh video (vật lý, không phải gu).

Mốc từng từ của Whisper lệch vài chục ms nên mép đặt theo chữ (người cắt trong bản lời, AI cắt theo từ) hay rơi vào tiếng nói.
Ngay khi mép được TẠO, máy dời nó tới chỗ lặng thật GẦN NHẤT, không quá 0,3 s (xa hơn là thêm/bớt chữ người ta không chọn → giữ nguyên).
Mép cũ không bao giờ bị đụng; lúc dựng máy cũng không dời mép nữa (STUDIO_V4) → cái người dùng thấy trong trình chỉnh sửa = cái xuất.
"""
import os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(os.path.dirname(HERE))
V3 = os.path.join(APP, "v3")
if V3 not in sys.path:
    sys.path.insert(0, V3)
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import du_an as DA  # noqa: E402

XA_TOI_DA = 0.3


def mep(da):
    rv = next((r for r in da.get("ranh") or [] if r.get("loai") == "video"), None)
    ra = set()
    for x in (rv or {}).get("doan") or []:
        if not x.get("tat"):
            ra.add((int(x.get("nguon", 0)), round(float(x["vao"]), 3)))
            ra.add((int(x.get("nguon", 0)), round(float(x["vao"]) + float(x["dai"]), 3)))
    return ra


def _bam_am_hoc(d, ng, tu, moi_mep):
    """1.3.0: mép mới → điểm cắt VẬT LÝ theo lớp đo âm học (chỗ lặng liền ≥ 50 ms giữa từ giữ và từ kề; nói liền thì thung năng lượng
    giữa hai từ) — không vượt qua từ đang giữ. → {(src, mốc cũ): mốc mới} hoặc None khi không đo được"""
    try:
        sys.path.insert(0, os.path.join(APP, "v4", "ai"))
        import bien_kich as BK                 # nạp trước: tự thêm v3/doc vào đường tìm (am_hoc nằm ở đó)
        import am_hoc as AH
    except Exception:
        return None
    am16 = (ng.get("chinh") or {}).get("am16") or ng.get("am16")
    try:
        k = (am16, os.path.getmtime(am16))
        if _DO.get("k") != k:
            m = AH.do(AH.doc_wav(am16))
            _DO.update(k=k, m=m, tk=AH.thong_ke(m, tu), ct=None)
            _DO["ct"] = BK._co_tieng(m, _DO["tk"])
    except Exception:
        return None
    m, ct = _DO["m"], _DO["ct"]
    ra = {}
    W = [(float(w["a"]), float(w["b"])) for w in tu]
    for src, t in moi_mep:
        if src != 0:
            continue
        i_ = int(t * 100)
        if 0 <= i_ < len(ct) and not ct[max(0, i_ - 1):i_ + 2].any():
            # 1.4.2 (L03-1 — anh chê 25/11 «nghỉ giữa 2 câu ~0,06 s, nghe giật»): mép ĐÃ nằm trong lặng thật → KHÔNG dời (trước: ép mọi mép
            # về sát chữ với nghỉ cứng 0,06 s, xoá quãng nghỉ người/AI chọn). Chỉ mép rơi VÀO tiếng mới được dời ra (vật lý).
            continue
        # từ được giữ ở mép: mép vào → từ đầu tiên có TÂM sau t; mép ra → từ cuối cùng có TÂM trước t (mép đặt giữa một từ thì từ đó
        # thuộc về phía có nhiều tiếng hơn của nó — mép đặt sớm hơn tâm từ = người cắt muốn bỏ từ đó)
        sau = [i for i, (a, b) in enumerate(W) if (a + b) / 2 > t + 0.005]
        truoc = [i for i, (a, b) in enumerate(W) if (a + b) / 2 < t - 0.005]
        tv, _ = BK.mep_vao(ct, m, (W[sau[0] - 1][1] if sau and sau[0] > 0 else t - 0.3) - 0.06, (W[sau[0]][0] if sau else t) + 0.06, 0.06,
                           tam=t) if sau else (t, "")
        tr, _ = BK.mep_ra(ct, m, (W[truoc[-1]][1] if truoc else t) - 0.06, (W[truoc[-1] + 1][0] if truoc and truoc[-1] + 1 < len(W) else t + 0.3) + 0.06,
                          0.06, tam=t) if truoc else (t, "")
        ra[(src, round(t, 3))] = {"a": tv, "b": tr}
    return ra


_DO = {}


def bam(d, cu_da=None, boi="may"):
    """dời các mép MỚI (so với cu_da; cu_da=None → mọi mép) về chỗ lặng gần nhất ≤ 0,3 s; ghi một lô thao tác. → số mép đã dời"""
    try:
        import chung
        from doc import mep as _M
    except Exception:
        return 0
    ng = chung.doc_json(os.path.join(d, "doc", "nguon.json")) or {}
    am16 = (ng.get("chinh") or {}).get("am16") or ng.get("am16")
    tu = (chung.doc_json(os.path.join(d, "doc", "loi.json")) or {}).get("tu") or []
    if not (am16 and os.path.isfile(am16) and tu):
        return 0
    da = DA.doc(d)
    moi_mep = mep(da) - (mep(cu_da) if cu_da else set())
    # 1.3.0 (L14): mép LIỀN (tách một đoạn: cuối đoạn trước = đầu đoạn sau cùng nguồn) không phải chỗ cắt → không bám, không làm lệch độ dài
    rv0 = sorted([x for r in da.get("ranh") or [] if r.get("loai") == "video" for x in r.get("doan") or [] if not x.get("tat")], key=lambda x: float(x["t"]))
    for x, y in zip(rv0, rv0[1:]):
        src = int(x.get("nguon", 0))
        if src == int(y.get("nguon", 0)) and abs(float(x["vao"]) + float(x["dai"]) - float(y["vao"])) < 2e-3:
            moi_mep.discard((src, round(float(x["vao"]) + float(x["dai"]), 3)))
            moi_mep.discard((src, round(float(y["vao"]), 3)))
    if not moi_mep:
        return 0
    rv = next(r for r in da["ranh"] if r.get("loai") == "video")
    am = _bam_am_hoc(d, ng, tu, moi_mep)
    do_ = _M.Do(am16) if am is None else None
    ops, n = [], 0
    for x in rv["doan"]:
        if x.get("tat"):
            continue
        src, a, b = int(x.get("nguon", 0)), float(x["vao"]), float(x["vao"]) + float(x["dai"])
        a2, b2 = a, b
        for m, gt in (("a", a), ("b", b)):
            if (src, round(gt, 3)) not in moi_mep:
                continue
            if am is not None:
                x2 = (am.get((src, round(gt, 3))) or {}).get(m)
                if x2 is not None and abs(x2 - gt) <= XA_TOI_DA + 0.1:
                    if m == "a":
                        a2 = x2
                    else:
                        b2 = x2
                continue
            _, doi = _M.sach_cat([{"src": src, "a": a, "b": b}], do_, tu, src=src, uu_tien="gan")
            for y in doi:
                if y.get("mep") == m and not y.get("noi") and abs(float(y["den"]) - gt) <= XA_TOI_DA:
                    if m == "a":
                        a2 = float(y["den"])
                    else:
                        b2 = float(y["den"])
        if (a2, b2) != (a, b) and b2 - a2 > 0.05:
            ops.append({"op": "sua_doan", "id": x["id"], "dat": {"vao": round(a2, 3), "dai": round(b2 - a2, 3)}})
            n += (a2 != a) + (b2 != b)
    if not ops:
        return 0
    # dời t các đoạn video theo thứ tự + dời mọi lớp phía sau đúng bằng độ lệch tích luỹ (lời–chữ vẫn khớp)
    da2, _ = DA.ap_dung(da, ops)
    rv2 = next(r for r in da2["ranh"] if r.get("loai") == "video")
    t, lech = 0.0, []                                  # [(mốc cũ, độ lệch)] theo thứ tự thời gian
    for x in sorted([y for y in rv2["doan"] if not y.get("tat")], key=lambda y: float(y["t"])):
        if abs(float(x["t"]) - t) > 1e-4:
            ops.append({"op": "sua_doan", "id": x["id"], "dat": {"t": round(t, 3)}})
            lech.append((float(x["t"]), t - float(x["t"])))
        t += float(x["dai"])
    if lech:
        for r in da2["ranh"]:
            if r.get("loai") == "video":
                continue
            for x in r.get("doan") or []:
                dl = 0.0
                for moc, dd in lech:
                    if float(x.get("t", 0)) >= moc - 1e-6:
                        dl = dd
                if abs(dl) > 1e-4:
                    ops.append({"op": "sua_doan", "id": x["id"], "dat": {"t": round(max(0.0, float(x["t"]) + dl), 3)}})
    DA.thuc_hien(d, ops, boi=boi, ghi_chu=f"máy dời {n} mép cắt mới về chỗ lặng thật (≤ {XA_TOI_DA} s)", gop=(boi == "may"))
    return n
