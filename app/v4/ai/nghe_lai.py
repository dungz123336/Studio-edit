# © 2026 Studio dựng video. STUDIO-DUNG-VIDEO · BAN QUYEN.
# Phần mềm có bản quyền. CẤM sao chép, sửa đổi, dịch ngược, phân phối lại dưới mọi hình thức.
"""1.3.0 (kế hoạch B6) — MÁY NGHE LẠI THÀNH PHẨM sau mỗi lần dựng.

1. Tách tiếng thành phẩm → đo từng mối cắt (mức tiếng 40 ms hai bên, quãng nghỉ còn lại) bằng lớp âm học.
2. Nghe chữ trên tiếng THÀNH PHẨM (cùng bộ nghe chữ của Studio), so với lời đáng lẽ còn giữ (từ của nguồn nằm trong các đoạn giữ):
   quanh mỗi mối cắt (±0,6 s), từ có trong lời giữ mà thành phẩm không còn → «mất chữ»; từ không có trong lời giữ mà thành phẩm có → «lọt chữ».
   Xa mối cắt thì bỏ qua (máy nghe chữ sai lặt vặt không phải lỗi cắt).
3. Dò lại trên thành phẩm: lặng còn dài, âm kéo dài đứng yên còn sót.
Mất chữ / lọt chữ / mép còn tiếng là lỗi VẬT LÝ: cổng giao chặn cho tới khi AI sửa hoặc ghi lý do giữ (`nghiem_thu` → `giu_mep`).
Chạy: python v4/ai/nghe_lai.py <thư mục dự án>   → dung/nghe-lai.json + in tóm tắt
"""
import difflib, json, os, re, subprocess, sys, unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(os.path.dirname(HERE))
for _p in (os.path.join(APP, "v3"), os.path.join(APP, "v3", "doc"), os.path.join(APP, "v4", "du_an"), HERE):
    if _p not in sys.path:
        sys.path.insert(0, _p)
GAN = 0.6


def _chuan(w):
    w = unicodedata.normalize("NFC", str(w or "")).lower()
    return re.sub(r"[^\w]", "", w)


def _doc(p, m=None):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return m


def _khoa_nghe(d):
    """khoá «cùng tiếng»: các đoạn rãnh video (nguồn, vào, dài, có tắt tiếng) + lời đọc / thay giọng + mức giọng — đổi chữ, màu, đồ hoạ,
    nhạc, SFX không đổi khoá. Không đọc được → None (luôn nghe lại)."""
    try:
        import hashlib
        import du_an as DA
        da = DA.doc(d)
        rv = sorted([[int(x.get("nguon", 0)), round(float(x["vao"]), 3), round(float(x["dai"]), 3), bool(x.get("tat")), bool(x.get("tat_tieng"))]
                     for r in da.get("ranh") or [] if r.get("loai") == "video" for x in r.get("doan") or []], key=lambda z: z)
        ac = da.get("am_chung") or {}
        am = [[x.get("loai"), x.get("t"), x.get("dai")] for r in da.get("ranh") or [] if r.get("loai") == "am"
              for x in r.get("doan") or [] if x.get("loai") in ("loi_doc", "thay_giong")]
        return hashlib.sha256(json.dumps([rv, am, ac.get("giong_db"), ac.get("giong_lufs")], sort_keys=True).encode()).hexdigest()[:16]
    except Exception:
        return None


def chay(d):
    import chung
    import am_hoc as AH
    import du_an as DA
    tp = os.path.join(d, "dung", "thanh-pham.mp4")
    if not os.path.isfile(tp):
        return {"loi": "chưa có thành phẩm"}
    thu = os.path.join(d, "dung", "nghe-lai")
    os.makedirs(os.path.join(thu, "doc"), exist_ok=True)
    khoa = _khoa_nghe(d)
    cu = _doc(os.path.join(d, "dung", "nghe-lai.json"), {}) or {}
    if khoa and cu.get("khoa") == khoa and not cu.get("loi") and not cu.get("loi_nghe"):
        cu["dung_lai"] = True                       # 1.4.2: mối cắt + lời không đổi từ lần nghe trước → không nghe lại (tiết kiệm tới ~5 phút)
        return cu
    wav = os.path.join(thu, "am16.wav")
    subprocess.run([chung.duong("ffmpeg"), "-nostdin", "-v", "error", "-y", "-i", tp, "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", wav],
                   stdin=subprocess.DEVNULL, capture_output=True, timeout=900)
    da = DA.doc(d)
    rv = sorted([x for r in da.get("ranh") or [] if r.get("loai") == "video" for x in r.get("doan") or [] if not x.get("tat")],
                key=lambda x: float(x.get("t") or 0))
    moc = [float(y["t"]) for x, y in zip(rv, rv[1:])
           if not (int(x.get("nguon", 0)) == int(y.get("nguon", 0)) and abs(float(x["vao"]) + float(x["dai"]) - float(y["vao"])) < 2e-3)]
    tu_goc = (_doc(os.path.join(d, "doc", "loi.json"), {}) or {}).get("tu") or []
    # lời đáng lẽ còn giữ, theo thứ tự thành phẩm, kèm giây thành phẩm
    mong, cut = [], []
    for x in rv:
        if int(x.get("nguon", 0)) != 0:
            continue
        a, b, t = float(x["vao"]), float(x["vao"]) + float(x["dai"]), float(x["t"])
        for w in tu_goc:
            wa, wb = float(w["a"]), float(w["b"])
            if wa >= a - 0.02 and wb <= b + 0.02:
                mong.append((_chuan(w["w"]), t + wa - a, w["w"]))
            elif wb > a and wa < b and min(wb, b) - max(wa, a) > 0.25 * max(0.01, wb - wa):
                # 1.4.2 (L03-4): chữ bị MÉP CẮT NGANG (một phần nằm trong đoạn giữ) — nghe thấy nửa chữ này là «chữ giữ bị cụt»,
                # trước đây bị báo ngược thành «lọt chữ / từ đã bỏ» khiến AI quen bỏ qua lỗi thật
                cut.append((_chuan(w["w"]), t + max(wa, a) - a, w["w"]))
    m = AH.do(AH.doc_wav(wav))
    tk = AH.thong_ke(m, None)
    ra = {"moi_cat": [], "loi_vat_ly": [], "lang_dai": [], "keo_dai": [], "ban": round(os.path.getmtime(tp), 2)}
    for t in moc:
        i = int(t * 100)
        tr = float(m["db_noi"][max(0, i - 4):i].max()) if i > 0 else -99
        sa = float(m["db_noi"][i:i + 4].max()) if i < len(m["db_noi"]) else -99
        mc = {"giay": round(t, 2), "db_truoc": round(tr, 1), "db_sau": round(sa, 1)}
        ra["moi_cat"].append(mc)
        if max(tr, sa) > tk["nguong"] + 0.5 * (tk["giong"] - tk["nguong"]):
            ra["loi_vat_ly"].append({"giay": round(t, 2), "loai": "mep_co_tieng",
                                     "chi_tiet": f"tiếng sát mối cắt {max(tr, sa):.1f} (sàn {tk['san']}, giọng {tk['giong']}) — có thể cụt / bập chữ"})
    # nghe chữ trên thành phẩm
    try:
        import loi as LOI
        nn = (_doc(os.path.join(d, "doc", "loi.json"), {}) or {}).get("ngon_ngu") or "vi"
        p = LOI.nhan(thu, wav, nn)
        nghe = (_doc(p, {}) or {}).get("tu") or []
    except Exception as e:
        nghe = []
        ra["loi_nghe"] = f"{type(e).__name__}: {e}"
    if nghe and mong:
        A = [x[0] for x in mong]
        B = [_chuan(w["w"]) for w in nghe]
        for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, A, B, autojunk=False).get_opcodes():
            if op == "replace" and i2 - i1 == j2 - j1 and all(difflib.SequenceMatcher(None, A[i1 + k], B[j1 + k]).ratio() >= 0.5
                                                             for k in range(i2 - i1)):
                continue                              # nghe gần giống («Nhấn» / «Nhất») — sai của máy nghe chữ, không phải lỗi cắt
            if op in ("delete", "replace"):
                for k in range(i1, i2):
                    t = mong[k][1]
                    gan = [c for c in moc if abs(c - t) <= GAN]
                    if gan:
                        ra["loi_vat_ly"].append({"giay": round(gan[0], 2), "loai": "mat_chu",
                                                 "chi_tiet": f"«{mong[k][2]}» (giây {t:.2f}) có trong lời giữ nhưng nghe thành phẩm không thấy"})
            if op in ("insert", "replace"):
                for k in range(j1, j2):
                    t = float(nghe[k]["a"])
                    gan = [c for c in moc if abs(c - t) <= GAN]
                    bi_cut = [c for c in cut if abs(c[1] - t) <= GAN and difflib.SequenceMatcher(None, c[0], _chuan(nghe[k]["w"])).ratio() >= 0.5]
                    if gan and bi_cut:
                        ra["loi_vat_ly"].append({"giay": round(gan[0], 2), "loai": "chu_bi_cut",
                                                 "chi_tiet": f"chữ «{bi_cut[0][2]}» bị mép cắt ngang (nghe thấy «{nghe[k]['w']}» ở giây {t:.2f}) — chữ giữ bị cụt, dời mép ra khỏi chữ"})
                        continue
                    if gan:
                        ra["loi_vat_ly"].append({"giay": round(gan[0], 2), "loai": "lot_chu",
                                                 "chi_tiet": f"nghe thấy «{nghe[k]['w']}» (giây {t:.2f}) không có trong lời giữ — có thể lọt nửa chữ / từ đã bỏ"})
    # gộp theo mối cắt
    gop = {}
    for x in ra["loi_vat_ly"]:
        k = (x["giay"], x["loai"])
        if k in gop:
            gop[k]["chi_tiet"] += "; " + x["chi_tiet"]
        else:
            gop[k] = dict(x)
    ra["loi_vat_ly"] = sorted(gop.values(), key=lambda x: x["giay"])
    ds_lang = AH.lang(m, tk)
    nghi = sorted(b - a for a, b in ds_lang)
    tv = nghi[len(nghi) // 2] if nghi else 0.3
    ra["lang_dai"] = [{"a": a, "b": b, "dai": round(b - a, 2)} for a, b in ds_lang if b - a > max(0.9, 3 * tv) and a > 0.3]
    ra["keo_dai"] = AH.keo_dai(m, AH.thong_ke(m, nghe or None))
    ra["khoa"] = khoa
    with open(os.path.join(d, "dung", "nghe-lai.json"), "w", encoding="utf-8") as f:
        json.dump(ra, f, ensure_ascii=False, indent=1)
    return ra


def tom_tat(ra):
    if ra.get("loi"):
        return f"NGHE LẠI THÀNH PHẨM: {ra['loi']}"
    dong = [f"NGHE LẠI THÀNH PHẨM (máy nghe chữ + đo âm trên tiếng thành phẩm): {len(ra['moi_cat'])} mối cắt."
            + (" (mối cắt và lời không đổi từ lần dựng trước → dùng lại kết quả nghe lần trước)" if ra.get("dung_lai") else "")]
    if ra["loi_vat_ly"]:
        dong.append("LỖI VẬT LÝ Ở MỐI CẮT (phải sửa, hoặc ghi lý do giữ bằng `nghiem_thu` → `giu_mep`):")
        dong += [f"- giây {x['giay']}: {x['loai']} — {x['chi_tiet']}" for x in ra["loi_vat_ly"]]
    else:
        dong.append("Không thấy mối cắt nào mất / lọt chữ.")
    if ra["lang_dai"]:
        dong.append("Lặng còn dài: " + ", ".join(f"{x['a']:.1f}s ({x['dai']}s)" for x in ra["lang_dai"]))
    if ra["keo_dai"]:
        dong.append("Âm kéo dài đứng yên còn sót (nghi «ừmmm / ờờờ»): " + ", ".join(f"{x['a']:.1f}s ({x['dai']}s)" for x in ra["keo_dai"]))
    if ra.get("loi_nghe"):
        dong.append(f"(Không nghe chữ được trên thành phẩm: {ra['loi_nghe']} — chỉ có số đo mức tiếng.)")
    return "\n".join(dong)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    r = chay(sys.argv[1])
    print(tom_tat(r))
