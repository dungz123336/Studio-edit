# -*- coding: utf-8 -*-
"""Tóm tắt dự án cho AI (≤ GIOI_HAN ký tự, lời ≥ LOI_TOI_THIEU) → doc/tom-tat.md: lời theo cụm với giây thành phẩm, thống kê, mặt + vùng trống,
cảnh, màu, nguồn phụ, từ khoá, hồ sơ, QUYẾT ĐỊNH KÊNH (quyet-dinh.json rút gọn đủ trường — hoặc dòng "KÊNH CHƯA CÓ QUYẾT ĐỊNH" + khuôn),
"Máy: …" (doc/nguon.json["may"], cờ hdr), KHO CHO VIDEO NÀY (bảng tài nguyên máy đo từ kho/goi_video.py + ảnh doc/kho-video.jpg).
Không áp phong cách, không gợi ý thủ pháp, không đoán cảm xúc nhạc; ngữ pháp bài học rút gọn ≤ 6 công thức × ≤ 300 ký tự (cache
HS/hoc/<ma>.json["ngu_phap_gon"])."""
import json, glob, os, sys, re, json
from collections import Counter
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import chung
from doc import cat as _cat

GIOI_HAN = 13000             # 1.2.21: + quyết định kênh (≤ ~2.600) + bảng kho; lời cắt cụm để vừa
LOI_TOI_THIEU = 3500         # R2: phần LỜI luôn được ít nhất chừng này (khuôn quyết định ~6.400 ký tự từng đẩy lời về 0 cụm)
GIOI_HAN_KHO = 3400          # 1.2.19: thêm chữ ký tiếng + số lần đã dùng
GIOI_HAN_HO_SO = 1600
NGU_PHAP_SO_CONG_THUC = 6    # 1.2.21: ngữ pháp bài học rút gọn
NGU_PHAP_DAI_DONG = 300
STOP = set("""và là của có không được một những các cho với này đó thì mà để từ ở trong ra vào lên xuống về khi nếu
cũng đã sẽ đang rất nhiều ít hơn nhất như vậy thế nào gì ai đâu bao nhiêu mình tôi bạn chúng ta anh chị em họ nó
cái con người việc điều lúc nơi tại bởi vì nên do nhưng hoặc hay còn lại đi đến làm nói biết thấy xem muốn cần
phải đây kia ấy đấy đó rồi nữa thôi à ờ ừm ừ ạ nhé nhỉ nha hả vâng dạ ok okay thật sự rằng là bị bằng theo sau
trước trên dưới giữa ngoài ngay luôn chỉ mỗi hết cả toàn đều hãy đừng chớ tất cả mọi vài một số vừa mới lần thể đưa nào này nọ
hôm nay mai qua năm tháng ngày giờ phút giây lắm quá cực kỳ thực ra kiểu như thế là thì sẽ bạn ơi các bạn""".split())

def _cum_loi(tu, giu, f_tp, toi_da=12, toi_thieu=6):
    """từ → cụm 6–12 từ (ngắt theo dấu câu/khoảng nghỉ), bỏ từ trong vùng cắt, giây thành phẩm"""
    def duoc_giu(t):
        return any(g["a"] - 0.02 <= t["a"] and t["b"] <= g["b"] + 0.02 for g in giu) if giu else True
    ws = [t for t in tu if duoc_giu(t)]
    cum, hien = [], []
    for i, t in enumerate(ws):
        hien.append(t)
        ket = bool(re.search(r"[.!?…]$", t["w"]))
        nghi = i + 1 < len(ws) and ws[i + 1]["a"] - t["b"] > 0.5
        if len(hien) >= toi_da or ((ket or nghi) and len(hien) >= toi_thieu) or i == len(ws) - 1:
            cum.append(hien)
            hien = []
    ra = []
    for c in cum:
        a, b = f_tp(c[0]["a"]), f_tp(c[-1]["b"])
        ra.append(f"[{a:.1f}–{b:.1f}] " + " ".join(t["w"] for t in c))
    return ra


_SO = re.compile(r"\d|\b(một|hai|ba|bốn|năm|sáu|bảy|tám|chín|mười|trăm|nghìn|ngàn|triệu|tỷ|phần trăm|%|nửa|đôi|vài|chục)\b", re.I)
_LIET_KE = re.compile(r"\b(thứ (nhất|hai|ba|tư|năm)|(một|hai|ba|bốn) là|đầu tiên|tiếp theo|tiếp đến|sau đó|cuối cùng|bước \d|cách \d|điều \d|gồm|bao gồm|như là|chẳng hạn|ví dụ)\b", re.I)
_SO_SANH = re.compile(r"\b(hơn|kém|so với|thay vì|khác với|giống như|ngang|trước đây|bây giờ|ngày xưa|hồi trước|thật ra|thực ra)\b", re.I)
_HOI = re.compile(r"\?|\b(có phải|đúng không|phải không|tại sao|vì sao|làm sao|làm thế nào|như thế nào|bao nhiêu|có biết|bạn có)\b", re.I)
_NHAN = re.compile(r"\b(rất|cực|cực kỳ|hoàn toàn|chỉ cần|duy nhất|quan trọng|nhớ|lưu ý|chú ý|tuyệt đối|không bao giờ|luôn luôn|bí quyết|sự thật|bất ngờ|miễn phí|ngay|lập tức)\b", re.I)
_KEU_GOI = re.compile(r"\b(bình luận|comment|theo dõi|follow|lưu lại|save|chia sẻ|share|nhắn|inbox|đăng ký|link|bấm|nhấn|tải|mua|đặt|liên hệ|gọi)\b", re.I)
_CHUYEN_Y = re.compile(r"^\s*(vậy|vậy thì|tóm lại|còn|nhưng|tuy nhiên|thế nên|cho nên|do đó|ngoài ra|bên cạnh đó|và cuối cùng|ok|okay|rồi)\b", re.I)


def _dau_hieu_cau(loi, f_tp, gioi_han=1300):
    """DẤU HIỆU TRONG LỜI — máy đánh dấu từng câu (số, liệt kê, so sánh, hỏi, nhấn, kêu gọi, chuyển ý, tên riêng, nhanh/chậm, nghỉ sau).
    Chỉ là dữ liệu để AI tự quyết chỗ nào cần gì; không kèm lời khuyên."""
    cau = loi.get("cau") or []
    tu = loi.get("tu") or []
    if not cau:
        return []
    tocs = []
    for c in cau:
        n = len(c["txt"].split()); d = max(0.2, c["b"] - c["a"])
        tocs.append(n / d)
    tb = sorted(tocs)[len(tocs) // 2] if tocs else 0
    dong = ["## Dấu hiệu trong lời (máy đánh dấu từng câu — dữ liệu, AI tự quyết dùng gì)"]
    n_tag = 0
    for i, c in enumerate(cau):
        t = c["txt"]
        tags = []
        if _SO.search(t):
            tags.append("số")
        if _LIET_KE.search(t):
            tags.append("liệt kê")
        if _SO_SANH.search(t):
            tags.append("so sánh")
        if _HOI.search(t):
            tags.append("hỏi")
        if _NHAN.search(t):
            tags.append("nhấn")
        if _KEU_GOI.search(t):
            tags.append("kêu gọi")
        if _CHUYEN_Y.search(t):
            tags.append("chuyển ý")
        rieng = [w for w in re.findall(r"\b\w[\w\-]{1,}\b", t[1:]) if w[0].isupper() and w.lower() not in ("tôi", "mình", "bạn", "anh", "em", "chị")]
        rieng = [w for w in rieng if not w.isupper() or len(w) <= 6]
        if rieng:
            tags.append("tên: " + ", ".join(dict.fromkeys(rieng))[:40])
        if tb and tocs[i] > 1.3 * tb:
            tags.append("nói nhanh")
        elif tb and tocs[i] < 0.7 * tb:
            tags.append("nói chậm")
        if i + 1 < len(cau):
            nghi = cau[i + 1]["a"] - c["b"]
            if nghi >= 0.6:
                tags.append(f"nghỉ {nghi:.1f}s sau")
        if not tags:
            continue
        n_tag += 1
        a, b = f_tp(c["a"]), f_tp(c["b"])
        dong.append(f"- [{a:.1f}–{b:.1f}] {' · '.join(tags)} — “{t[:70]}{'…' if len(t) > 70 else ''}”")
        if sum(len(x) + 1 for x in dong) > gioi_han:
            dong.append(f"… (còn {len(cau) - i - 1} câu; đủ ở cuối doc/loi-cum.md)")
            break
    return dong if n_tag else []


def _tu_khoa(tu, n=8, stop=None):
    """stop: bộ chữ dừng (1.2.23 F-15: STOP tiếng Việt CHỈ khi lời là tiếng Việt; ngôn ngữ khác → không lọc chữ dừng)"""
    stop = STOP if stop is None else stop
    dem = Counter()
    ws = [chung.NFC(re.sub(r"[\W_]+", "", t["w"]).lower()) for t in tu]
    ws = [w for w in ws if w and w not in stop and len(w) > 1 and not w.isdigit()]
    for w in ws:
        dem[w] += 1
    cum = Counter()
    for a, b in zip(ws, ws[1:]):   # cụm 2 từ hay gặp (tiếng Việt đa âm tiết)
        cum[a + " " + b] += 1
    chon = [c for c, k in cum.most_common(n) if k >= 2]
    da = set(w for c in chon for w in c.split())
    for w, _ in dem.most_common(n * 2):
        if len(chon) >= n:
            break
        if w not in da:
            chon.append(w)
    return chon[:n]


def _vung_trong(mt, W, H):
    """mặt trung bình (0..1) → vùng trống trên/dưới/trái/phải mặt trong vùng an toàn"""
    v = chung.vung_an_toan(W, H)
    tren_mat, duoi_cam = mt["y"] - mt["h"] / 2, mt["y"] + mt["h"] / 2
    trai_mat, phai_mat = mt["x"] - mt["w"] / 2, mt["x"] + mt["w"] / 2
    vung = {
        "trên mặt": (v["tren"], tren_mat - 0.02),
        "dưới cằm": (duoi_cam + 0.02, 1 - v["duoi"]),
        "trái mặt": (v["trai"], trai_mat - 0.02),
        "phải mặt": (phai_mat + 0.02, 1 - v["phai"]),
    }
    dong = []
    for ten, (a, b) in vung.items():
        if b - a > 0.04:
            dong.append(f"{ten}: {a:.2f}–{b:.2f} ({(b - a) * 100:.0f}% {'cao' if ten.startswith(('trên', 'dưới')) else 'rộng'})")
    tot = max(vung.items(), key=lambda kv: kv[1][1] - kv[1][0])
    return dong, tot[0]


def _ho_so(ten):
    if not ten:
        return None
    tm = os.path.join(chung.duong("ho_so"), ten)
    hs = chung.doc_json(os.path.join(tm, "ho-so.json"))
    if not hs:
        return None
    gon = {k: hs[k] for k in ("ten", "mau_khoa", "font_khoa", "luat_gu", "gu", "ghi_chu") if k in hs}
    gy = chung.doc_json(os.path.join(tm, "gop-y.json"), []) or hs.get("gop_y") or []
    gy = [g for g in gy if not (isinstance(g, dict) and g.get("cho_quyet_dinh"))] if isinstance(gy, list) else []   # E-05: in riêng ở mục quyết định kênh
    if gy:
        gon["gop_y_gan_nhat"] = gy[-5:]
    ss = chung.doc_json(os.path.join(tm, "style-spec.json"))
    if ss:
        ss = {k: v for k, v in ss.items() if not k.startswith("_") or k == "_nguon"}
        gon["style_spec"] = ss
        if (ss.get("_nguon") or {}).get("loai") == "video_dau_tien":
            gon["ban_sac"] = "NHÁP từ video đầu tiên của kênh — giữ nhất quán (màu, font, cách chữ hiện, nhịp) trừ khi yêu cầu/góp ý đổi"
    bai = []                                        # tab Học: bài Style Spec đang BẬT (bài kiểu cũ — id lớp lõi cũ — bỏ qua)
    for f in sorted(glob.glob(os.path.join(tm, "hoc", "*.json")), key=os.path.getmtime, reverse=True):
        c = chung.doc_json(f, {}) or {}
        if c.get("bat", True) and c.get("style_spec"):
            bai.append({"ten": c.get("ten"), "da_hoc": c.get("da_hoc"), "cau_truc": c.get("cau_truc"), "hop_noi_dung": c.get("hop_noi_dung"),
                        "dong_thoi_gian": c.get("dong_thoi_gian"), "style_spec": c["style_spec"], "ngu_phap_doc": c.get("ngu_phap_doc"),
                        "ngu_phap_gon": c.get("ngu_phap_gon"), "doi_chieu": c.get("doi_chieu"), "_tep": f})
    if bai:
        gon["bai_hoc_dang_bat"] = bai[:3]
    return gon


def _ban_sac_doc_duoc(ss):
    """Style Spec → các dòng ngắn đọc được (AI không phải đoán JSON bị cắt)"""
    if not isinstance(ss, dict):
        return []
    D = []
    pal = ss.get("palette") or {}
    if pal:
        D.append("- Màu: nhấn " + str(pal.get("nhan")) + (f" · nhấn 2 {pal.get('nhan2')}" if pal.get("nhan2") else "") + f" · sáng {pal.get('sang')} · tối {pal.get('toi')}")
    ts = ss.get("type_scale") or {}
    if ts:
        co = "; ".join(f"{k} {v.get('co')}px đậm {v.get('dam')}{' HOA' if v.get('hoa') else ''}" for k, v in ts.items() if isinstance(v, dict) and v.get("co"))
        D.append("- Chữ: " + (co or "") + (f" · nhóm font {', '.join(ts['nhom_font'])}" if ts.get("nhom_font") else "") + (f" · {ts['so_font_khac_nhau']} font" if ts.get("so_font_khac_nhau") else ""))
    mv = ss.get("motion_vocab") or {}
    if mv:
        vao = ", ".join(f"{x.get('kieu')} {x.get('dai', '')}s" + (f" {x.get('ease')}" if x.get("ease") else "") + (f" hướng {x.get('huong')}" if x.get("huong") else "")
                        + (f" ({x.get('tan_suat')})" if x.get("tan_suat") is not None else "") for x in (mv.get("vao") or [])[:4])
        D.append(f"- Chữ hiện: vào {vao or '?'} · tách {mv.get('tach', '?')} · nhịp động {mv.get('nhip_dong', '?')}")
    la = (ss.get("layout") or {}).get("anchors") or []
    if la:
        D.append("- Vị trí quen: " + "; ".join(f"{a.get('vai')} {a.get('anchor')} ({a.get('x')},{a.get('y')})" for a in la[:5]))
    rr = ss.get("rhythm_rules") or {}
    if rr:
        D.append("- Phụ đề/nhịp: " + ", ".join(f"{k} {v}" for k, v in rr.items()))
    cv = ss.get("camera_vocab") or {}                     # 1.2.22: trước đây học được mà không in ra → AI dựng không thấy
    if cv:
        D.append("- Camera: " + ", ".join(f"{k} {v}" for k, v in cv.items() if not isinstance(v, (dict, list)))
                 + "".join(f" · {k}: " + json.dumps(v, ensure_ascii=False)[:240] for k, v in cv.items() if isinstance(v, (dict, list))))
    sv = ss.get("sfx_vocab") or {}
    if sv:
        D.append("- Tiếng động: " + ", ".join(f"{k} {v}" for k, v in sv.items() if not isinstance(v, (dict, list)))
                 + "".join(f" · {k}: " + json.dumps(v, ensure_ascii=False)[:240] for k, v in sv.items() if isinstance(v, (dict, list))))
    am = ss.get("am_nhac") or {}
    if am:
        D.append(f"- Nhạc: {'có' if am.get('co') else 'không'} · mức {am.get('muc', '?')}" + (f" · {am.get('nghia')}" if am.get("nghia") else ""))
    ct = ss.get("cat") or {}
    if ct:
        D.append(f"- Cắt: nhịp {ct.get('nhip') or 'chưa đặt'}"       # 1.2.23 (F-21): không neo "vua" khi kênh chưa từng quyết nhịp
                 + "".join(f" · {k} {v}" for k, v in ct.items() if k != "nhip" and not isinstance(v, (dict, list))))
    dh = ss.get("do_hoa") or {}
    gv = ss.get("graphics_vocab") or {}
    if dh or gv:
        D.append("- ĐỒ HOẠ (sở thích kênh): mức " + str(dh.get("muc") or "chưa đặt")
                 + (f" · thích: {', '.join(dh['thich'])}" if dh.get("thich") else "")
                 + (f" · tránh: {', '.join(dh['tranh'])}" if dh.get("tranh") else "")
                 + (f" · minh hoạ {gv.get('hinh_minh_hoa')}" if gv.get("hinh_minh_hoa") else "")
                 + (f" · nền mới {gv.get('nen_moi')}" if gv.get("nen_moi") else "")
                 + (f" · thẻ {(gv.get('the') or {}).get('hinh')}{' có icon' if (gv.get('the') or {}).get('co_icon') else ''}" if gv.get("the") else ""))
    bia = ss.get("bia") or {}
    if bia:
        D.append("- Bìa quen: " + ", ".join(f"{k} {v}" for k, v in bia.items()))
    if ss.get("ghi_chu"):
        D.append("- Ghi chú: " + str(ss["ghi_chu"])[:400])
    return D


def _kho_so_do():
    """kho có gì (số đo, không câu tra cố định): số mục theo loại; AI tự viết nghĩa/tính chất khi tra"""
    try:
        from kho import tim as kt
    except Exception:
        return ["(kho chưa lập chỉ mục / chưa có kho.tim)"]
    dem = {}
    try:
        kt._nap()
        for m in (kt._bo or {}).get("muc") or []:
            dem[m.get("loai") or "khac"] = dem.get(m.get("loai") or "khac", 0) + 1
    except Exception:
        try:
            for loai in ("nhac", "sfx", "font", "icon", "nen", "video", "anh", "lut"):
                dem[loai] = len(kt.tim(loai, "", n=500) or [])
        except Exception as ex:
            return [f"(kho lỗi: {str(ex)[:80]})"]
    if not dem:
        return ["(kho rỗng — mọi tra kho sẽ bị bỏ qua, cảnh báo kho_khong_co_<loai>)"]
    return ["- Kho trên máy: " + ", ".join(f"{k} {v}" for k, v in sorted(dem.items(), key=lambda kv: -kv[1]))
            + " — tra theo nghĩa/tính chất tiếng → máy trả top-5 kèm số đo; loại nào = 0 thì đừng dùng loại đó"]


def _ngu_phap_gon(bai, p_bai, so=NGU_PHAP_SO_CONG_THUC, dai=NGU_PHAP_DAI_DONG):
    """ngữ pháp bài học rút gọn: ≤ so công thức (theo số lần xuất hiện), mỗi dòng ≤ dai ký tự, kèm khung JSON của công thức đầu;
    cache vào HS/hoc/<ma>.json["ngu_phap_gon"] (khoá theo băm ngu_phap_doc), không đổi mtime tệp bài"""
    npd = bai.get("ngu_phap_doc") or []
    if not npd:
        return []
    khoa = chung.bam(npd)
    c = bai.get("ngu_phap_gon")
    if isinstance(c, dict) and c.get("khoa") == khoa and isinstance(c.get("dong"), list):
        return c["dong"]
    dong, n_ct = [], 0
    for x in npd:
        x = str(x)
        if x.startswith("- "):
            if n_ct >= so:
                break
            n_ct += 1
            dong.append(_cat_ngan(x, dai))
        elif x.strip().startswith("khung JSON:") and n_ct == 1 and not any(d.startswith("    khung JSON") for d in dong):
            dong.append("    " + _cat_ngan(x.strip(), dai))
        elif x.startswith("    ·") and n_ct and n_ct <= so:
            dong.append(_cat_ngan(x, dai))
        elif x.startswith("ĐẶT SO VỚI MẶT"):
            dong.append(_cat_ngan(x, dai))
    tong = sum(1 for x in npd if str(x).startswith("- "))
    p_md = None
    if p_bai:                                              # 1.2.22: ngữ pháp ĐẦY ĐỦ ra tệp đọc được — tóm tắt chỉ là mục lục, không cắt mất luật
        p_md = os.path.splitext(p_bai)[0] + ".ngu-phap.md"
        try:
            noi = "\n".join(map(str, npd))
            if not os.path.isfile(p_md) or open(p_md, encoding="utf-8").read() != noi:
                open(p_md, "w", encoding="utf-8").write(noi)
        except Exception:
            p_md = None
    if tong > n_ct:
        dong.append(f"    (+{tong - n_ct} công thức khác)")
    if p_md:
        dong.append(f"    ĐỌC HẾT ngữ pháp ({tong} công thức, mọi tham số): {p_md}")
    if p_bai and os.path.isfile(p_bai):
        try:
            mt = os.path.getmtime(p_bai)
            b2 = chung.doc_json(p_bai, {}) or {}
            b2["ngu_phap_gon"] = {"khoa": khoa, "dong": dong}
            chung.ghi_json(p_bai, b2)
            os.utime(p_bai, (mt, mt))
        except Exception:
            pass
    return dong


def _gop_y_cho(ho_so_id):
    """1.2.23 (E-05): góp ý người dùng gửi khi kênh CHƯA có quyết định (hoc/gop_y.ghi_gop_y_cho → <hồ sơ>/gop-y.json, cho_quyet_dinh) mà
    quyết định kênh chưa được viết SAU đó (quyet-dinh.json không có / cũ hơn góp ý) → [câu]. Đã có quyết định viết sau → coi như đã tính."""
    if not ho_so_id:
        return []
    tm = os.path.join(chung.duong("ho_so"), ho_so_id)
    gy = chung.doc_json(os.path.join(tm, "gop-y.json"), [])
    if not isinstance(gy, list):
        return []
    try:
        moc = os.path.getmtime(os.path.join(tm, "quyet-dinh.json"))
    except OSError:
        moc = None
    ra = []
    for g in gy:
        if isinstance(g, dict) and g.get("cho_quyet_dinh") and g.get("cau"):
            try:
                ts = float(g.get("ts") or 0)
            except (TypeError, ValueError):
                ts = 0.0
            if moc is None or ts > moc:
                ra.append(str(g["cau"]))
    return ra[-10:]


def _font_da_giao(ho_so_id, qd):
    """1.4.2 (L04-4 — khách Sơn «giống phong cách cũ nhưng sai font»): font THẬT các video đã giao gần nhất (<hồ sơ>/font-da-giao.json,
    cau_noi.giao ghi) so với font của quyết định kênh. Lệch → nói cho AI (AI quyết có cập nhật quyết định kênh không; máy không tự đổi)."""
    try:
        ls = chung.doc_json(os.path.join(chung.duong("ho_so"), ho_so_id or "", "font-da-giao.json"), []) or []
    except Exception:
        return []
    if not isinstance(ls, list) or not ls:
        return []
    qf = (qd or {}).get("font") or {}
    D = []
    for vai in ("phu_de", "tieu_de", "nhan"):
        ds = [x.get(vai) for x in ls[-10:] if isinstance(x, dict) and x.get(vai)]
        if not ds:
            continue
        hay = max(set(ds), key=ds.count)
        if os.path.basename(str(hay)).lower() not in str(qf.get(vai) or "").lower() and str(qf.get(vai) or "").lower() not in os.path.basename(str(hay)).lower():
            D.append(f"- Font THẬT đã giao ({ds.count(hay)}/{len(ds)} video gần nhất) vai `{vai}`: `{os.path.basename(str(hay))}` — khác quyết định kênh "
                     f"`{qf.get(vai)}`. Bỏ trống font thì máy dùng quyết định kênh; nếu font đã giao mới là gu kênh, hãy cập nhật quyết định kênh.")
    return D


def _quyet_dinh_kenh(du_an, ho_so_id):
    """QUYẾT ĐỊNH KÊNH: bản rút gọn đủ mọi trường, hoặc dòng KÊNH CHƯA CÓ QUYẾT ĐỊNH + khuôn tối thiểu
    (+ 1.2.23 E-05: góp ý người dùng gửi khi kênh chưa có quyết định — AI tính vào khi viết)"""
    try:
        from ai import hop_dong as H
    except Exception as ex:
        return [f"(không nạp được ai.hop_dong: {ex})"]
    qd, nguon, loi = H.doc_quyet_dinh(du_an, ho_so_id, luu=False)
    if qd is None and not loi:
        try:
            viec = chung.doc_json(os.path.join(du_an, "viec.json"), {}) or {}
            if viec.get("goi"):
                from phong_cach import ap as _ap
                qd = _ap.quyet_dinh_cho(viec["goi"]); nguon = "goi:" + str(viec["goi"]) if qd else None
        except Exception:
            pass
    D = []
    if qd:
        D.append(f"## QUYẾT ĐỊNH KÊNH (nguồn: {nguon}; phiên {qd.get('phien')}) — mặc định cho MỌI trường công thức bỏ trống; trường ghi trong công thức thắng"
                 + (f"; lý do: {_cat_ngan(qd.get('ly_do'), 200)}" if qd.get("ly_do") else ""))
        D += H.quyet_dinh_gon(qd)
        D += _font_da_giao(ho_so_id, qd)
        D.append("Muốn đổi quyết định kênh (người dùng yêu cầu): Write `" + os.path.join(du_an, "quyet-dinh-kenh.json") + "` bản mới đủ trường (máy kiểm khuôn, lưu lịch sử).")
    elif loi:
        D.append("## QUYẾT ĐỊNH KÊNH SAI KHUÔN — sửa rồi Write lại `" + os.path.join(du_an, "quyet-dinh-kenh.json") + "`:")
        D += [f"- {l.get('duong')}: {l.get('goi_y')}" for l in loi[:20]]
        D.append(H.khuon_gon_md())                    # R2: khuôn gọn ≤ ~3k (đầy đủ: từ điển / hop_dong.py khuon)
    else:
        D.append("## KÊNH CHƯA CÓ QUYẾT ĐỊNH — Write `" + os.path.join(du_an, "quyet-dinh-kenh.json") + "` theo khuôn dưới đây TRƯỚC khi viết công thức "
                 "(máy không có số thẩm mỹ riêng: trường công thức bỏ trống mà không có quyết định → lỗi thieu_truong). Số là lựa chọn của bạn cho kênh này. "
                 "1.4.2: quyết định kênh sẽ áp cho MỌI video sau — nếu video này là clip THỬ / lạc chủ đề kênh (khách chưa nói đây là phong cách "
                 "kênh) thì ghi `ly_do` nói rõ «tạm từ video <tên>, chờ khách xác nhận» và để khách đổi được; đừng biến một clip thử thành gu kênh.")
        D.append(H.khuon_gon_md())                    # R2: khuôn gọn ≤ ~3k (đầy đủ: từ điển / hop_dong.py khuon)
    gy = _gop_y_cho(ho_so_id)
    if gy:
        D.append("GÓP Ý KÊNH người dùng đã gửi (khi kênh chưa có quyết định) — tính vào quyết định kênh bạn viết:")
        D += [f"- «{_cat_ngan(c, 300)}»" for c in gy]
    return D


def _may(nguon):
    """dòng "Máy: …" từ doc/nguon.json["may"] (A1 ghi: proxy, model nghe, mã hoá…) + cờ hdr"""
    may = nguon.get("may") if isinstance(nguon, dict) else None
    hdr = bool(nguon.get("hdr")) if isinstance(nguon, dict) else False
    hdr = hdr or (any(((n.get("ffprobe") or {}).get("hdr") or n.get("hdr")) for n in (nguon.get("nguon") or []) if isinstance(n, dict)) if isinstance(nguon, dict) else False)
    hdr = hdr or (bool((nguon.get("chinh") or {}).get("hdr")) if isinstance(nguon, dict) else False)
    D = []
    if isinstance(may, dict) and may.get("mo_ta"):
        D.append(str(may["mo_ta"]) if str(may["mo_ta"]).startswith("Máy") else "Máy: " + str(may["mo_ta"]))
    elif may:
        c = may if isinstance(may, str) else "; ".join(f"{k} {v}" for k, v in may.items() if k != "mo_ta")
        D.append(c if c.startswith("Máy") else "Máy: " + c)            # 1.4.2 (L02-4): proxy.py đã ghi «Máy: …» → không «Máy: Máy:»
    if hdr:
        D.append("Nguồn HDR (HLG/PQ/bt2020) → máy đã chuyển SDR bt709 khi đọc; màu đo trong canh.json là sau chuyển.")
    for n in (nguon.get("nguon") or []) if isinstance(nguon, dict) else []:       # 1.4.2: số đo nháy đèn (máy chỉ đo, AI quyết)
        nh = n.get("nhay_den") if isinstance(n, dict) else None
        if n.get("vai") == "chinh" and isinstance(nh, dict) and nh.get("dinh_hz"):
            D.append(f"Nguồn chính có NHÁY ĐÈN đo được: đỉnh {nh['dinh_hz']} Hz, mạnh ×{nh.get('do_manh')} so với nền phổ (nguồn "
                     f"{nh.get('fps_nguon')} fps). Có công cụ `xuat.khu_nhay: true` (trộn 2 khung nguồn vào 1 khung ra khi nguồn ≈ 2× fps ra — "
                     "giảm nháy, chuyển động mềm hơn một chút). Dùng hay không là quyết định của bạn.")
            break
    return D


def _cat_ngan(s, n):
    """cắt ở ranh giới từ"""
    s = re.sub(r"\s+", " ", str(s or "")).strip()
    if len(s) <= n:
        return s
    c = s[:n].rsplit(" ", 1)[0] if " " in s[:n] else s[:n]
    return c.rstrip(" ,.;:-–") + "…"


TEN_NHOM_SFX = {"it_dung": "ít dùng", "bat_kho": "bật ngay · khô", "bat_ngan": "bật ngay · ngân", "dang": "dâng dần", "cao": "cao", "tram": "trầm",
                "chuoi": "chuỗi", "nhieu": "nhiễu/gió", "ngan": "ngắn", "dai": "dài"}


def _kho_video(du_an, gioi_han=GIOI_HAN_KHO):
    """mục KHO CHO VIDEO NÀY (≤ gioi_han ký tự) từ doc/kho-video.json (kho/goi_video.goi — BẢNG SỐ ĐO, máy không chọn hộ):
    `kho` = có gì/bao nhiêu; `sfx` = dict theo CHỮ KÝ vật lý; nhac/icon/nen/lut = list; font = {so, du_dau, bang[], font_khoa_ho_so}.
    Chỉ in số đo; đủ bảng ở doc/kho-video.json."""
    try:
        from kho import goi_video
        g = goi_video.goi(du_an)
    except Exception as ex:
        return None, f"(bảng kho lỗi: {type(ex).__name__}: {str(ex)[:80]})"
    anh = os.path.join(du_an, g["anh"]).replace("\\", "/") if g.get("anh") else None
    kho = g.get("kho") or {}

    def them(ds, k):
        return f" (+{len(ds) - k} trong json)" if len(ds) > k else ""

    def muc(x, mo, co_dur=True):
        ck = (" · " + x["chu_ky"]) if x.get("chu_ky") else ""
        dd = f" · dùng {x['da_dung']}" if x.get("da_dung") else ""
        ng = f" · nghe: {x['nghe']}" if x.get("nghe") else ""          # 1.2.22: nhãn máy NGHE thật (CLAP)
        return f"{x['id']} ({_cat_ngan(x.get('mo_ta'), mo)}{ng}{ck}{dd})"

    def dung(k_nhac, k_sfx, k_icon, k_nen, mo, mo_sfx):
        D = [f"## KHO CHO VIDEO NÀY — bảng số đo, máy không chọn hộ (đủ: doc/kho-video.json; {g.get('tong')} mục trong bảng)"]
        if anh:
            D.append(f"Ảnh xem nhanh icon/nền/font (Read 1 ảnh): {anh}")
        if kho.get("theo_loai"):
            D.append("Kho có: " + ", ".join(f"{k} {v}" for k, v in sorted(kho["theo_loai"].items(), key=lambda kv: -kv[1]) if k != "khac")
                     + (f" · font đủ dấu {kho.get('font_du_dau')}" if kho.get("font_du_dau") is not None else "")
                     + (f" · chưa gán nghĩa {kho.get('chua_gan_nghia')}" if kho.get("chua_gan_nghia") else "") + " — loại = 0 thì đừng dùng loại đó")
        if isinstance(kho.get("cong_dung"), dict) and kho["cong_dung"].get("sfx"):
            D.append("Nhãn công dụng sfx phổ biến (số mục): " + ", ".join(f"{a} {n}" for a, n in kho["cong_dung"]["sfx"][:8]))
        if g.get("nhac"):
            D.append(f"Nhạc (video {g.get('dur')}s; id · mô tả · BPM/LUFS/dài){them(g['nhac'], k_nhac)}:")
            D += [f"- {muc(x, mo)}" for x in g["nhac"][:k_nhac]]
        sx = g.get("sfx") if isinstance(g.get("sfx"), dict) else {}
        if sx:
            D.append("SFX theo CHỮ KÝ vật lý (ghi id, hoặc TÊN NHÓM = khoá dưới đây, hoặc tính chất tiếng):")
            for k, ds in sx.items():
                if not ds:
                    continue
                D.append(f"- {k} ({TEN_NHOM_SFX.get(k, k)}): " + " · ".join(muc(x, mo_sfx) for x in ds[:k_sfx]) + them(ds, k_sfx))
        if g.get("icon"):
            D.append(f"Icon{them(g['icon'], k_icon)}: " + " · ".join(muc(x, mo) for x in g["icon"][:k_icon]))
        if g.get("nen"):
            D.append(f"Nền / lớp phủ{them(g['nen'], k_nen)}: " + " · ".join(muc(x, mo) for x in g["nen"][:k_nen]))
        f = g.get("font") or {}
        if f:
            D.append(f"Font: {f.get('so')} tệp, đủ dấu {f.get('du_dau')}" + (" · hồ sơ khoá: " + _cat_ngan(json.dumps(f["font_khoa_ho_so"], ensure_ascii=False), 100) if f.get("font_khoa_ho_so") else ""))
            for bg in (f.get("bang") or [])[:3]:
                ms = bg.get("muc") or []
                D.append(f"- {bg.get('mo_ta') or bg.get('theo')} ({bg.get('so_hop')}): " + " · ".join(f"{m['id']} ({m.get('chu_ky', '')})" for m in ms[:4]) + them(ms, 4))
        if g.get("lut"):
            D.append("LUT (CHỈ khi người dùng cho chỉnh màu): " + " · ".join(x["id"] for x in g["lut"][:6]))
        if g.get("huong_dan"):
            D.append(_cat_ngan(g["huong_dan"], 300))
        try:                                                     # hồ sơ này đã dùng mẫu/tài nguyên nào bao nhiêu lần (30 video gần nhất) — số đếm
            from kho import lich_su as _ls
            viec_ = chung.doc_json(os.path.join(du_an, "viec.json"), {}) or {}
            gd = _ls.gan_day(viec_.get("ho_so") or "", 30, bo=os.path.basename(du_an))
            mau_ = sorted(((v, k) for k, v in gd.items() if k.startswith("mau.")), reverse=True)[:8]
            tn_ = sorted(((v, k) for k, v in gd.items() if k.split(".")[0] in ("sfx", "nhac", "font", "nen")), reverse=True)[:8]
            if mau_ or tn_:
                D.append("Hồ sơ này đã dùng (số video trong 30 video gần nhất — số đếm): " + ", ".join(f"{k} {v}" for v, k in mau_ + tn_))
        except Exception:
            pass
        return "\n".join(D)
    txt = ""
    for cau_hinh in ((5, 4, 8, 6, 40, 22), (4, 3, 8, 5, 34, 20), (3, 3, 6, 4, 30, 18), (3, 2, 6, 4, 26, 18),
                     (2, 2, 5, 3, 24, 16), (2, 2, 4, 3, 22, 14), (2, 1, 4, 3, 20, 14), (1, 1, 3, 2, 18, 12)):
        txt = dung(*cau_hinh)
        if len(txt) <= gioi_han:
            return g, txt
    dong = txt.split("\n")                 # vẫn dài: cắt dòng cuối, ghi chú
    while len("\n".join(dong)) > gioi_han - 60 and len(dong) > 5:
        dong.pop()
    return g, "\n".join(dong) + "\n… (còn mục trong doc/kho-video.json)"


TRANG_CUM = 150                 # 1.2.23 (F-19): số cụm lời mỗi trang của doc/loi-cum.md (kỹ thuật: một lần Read thoải mái)
_MOC_CUM = re.compile(r"^\[(-?[\d.]+)–(-?[\d.]+)\]")


def _ghi_loi_cum(d, cum, dau_hieu=None, moi_trang=TRANG_CUM):
    """1.2.23 (F-19): doc/loi-cum.md = TOÀN BỘ cụm lời (giây thành phẩm) chia trang + mục lục số dòng ở đầu tệp, rồi dấu hiệu trong
    lời đầy đủ. → (đường tệp, [{"trang","cum_tu","cum_den","giay_tu","giay_den","dong_tu","dong_den"}]) — số dòng 1-based để Read offset."""
    p = os.path.join(d, "loi-cum.md")
    os.makedirs(d, exist_ok=True)
    trang = [cum[i:i + moi_trang] for i in range(0, len(cum), moi_trang)]

    def _moc(c, k):
        m = _MOC_CUM.match(c)
        return float(m.group(k)) if m else 0.0
    dau = [f"# Lời đầy đủ — {len(cum)} cụm, giây THÀNH PHẨM sau cắt đề xuất (máy ghi; đọc từng trang bằng Read offset/limit theo mục lục)",
           "## Mục lục trang"]
    n_dau = len(dau) + len(trang) + 1                      # + 1 dòng trống sau mục lục
    muc, dong = [], n_dau + 1
    for k, tr in enumerate(trang):
        muc.append({"trang": k + 1, "cum_tu": k * moi_trang + 1, "cum_den": k * moi_trang + len(tr),
                    "giay_tu": _moc(tr[0], 1), "giay_den": _moc(tr[-1], 2), "dong_tu": dong, "dong_den": dong + len(tr)})
        dong += len(tr) + 1                                # tiêu đề trang + các cụm
    than = dau + [f"- Trang {m['trang']}: cụm {m['cum_tu']}–{m['cum_den']}, giây {m['giay_tu']:.1f}–{m['giay_den']:.1f} → dòng {m['dong_tu']}–{m['dong_den']}"
                  for m in muc] + [""]
    for m, tr in zip(muc, trang):
        than.append(f"## Trang {m['trang']} — giây {m['giay_tu']:.1f}–{m['giay_den']:.1f}")
        than.extend(tr)
    if not cum:
        than.append("(không có lời nói)")
    if dau_hieu:
        than.append("")
        than.extend(dau_hieu)
    tam = p + ".tmp"
    with open(tam, "w", encoding="utf-8") as f:
        f.write("\n".join(than) + "\n")
    os.replace(tam, p)
    return p, muc


def _ghi_tu_lang(d, tu, am16):
    """1.2.24 (A2 + B3): doc/tu-va-lang.md = mốc TỪNG TỪ (giây GỐC) xen CHỖ LẶNG THẬT ‖a–b‖ (≤ nền + 6 dB liền ≥ 50 ms) — AI đặt mép `cat`
    trong ‖…‖ là sạch (máy không phải chặn/dời); một tệp gọn thay cho việc mở loi.json + Grep nhiều lần. → đường tệp | None"""
    if not tu or not am16 or not os.path.isfile(am16):
        return None
    from doc import mep as _mep
    do = _mep.Do(am16)
    lang = _mep._cac_lang(do)
    p = os.path.join(d, "tu-va-lang.md")
    dong = [f"# Mốc từng từ (giây GỐC, số trước mỗi từ = lúc từ bắt đầu) và CHỖ LẶNG THẬT ‖a–b‖ — {len(tu)} từ, {len(lang)} chỗ lặng",
            "Mép ra của đoạn `cat` (b) đặt trong ‖…‖ ≥ 30 ms sau a; mép vào (a) ≥ 30 ms trước b. Ngoài ‖…‖ là đang có tiếng.", ""]
    hang, j = [], 0
    for w in tu:
        try:
            wa = float(w["a"])
        except (KeyError, TypeError, ValueError):
            continue
        while j < len(lang) and lang[j][0] <= wa + 1e-3:
            hang.append(f"‖{lang[j][0]:.2f}–{lang[j][1]:.2f}‖")
            j += 1
        hang.append(f"{wa:.2f} {str(w.get('w', '')).strip()}")
        if len(hang) >= 14:
            dong.append(" ".join(hang)); hang = []
    while j < len(lang):
        hang.append(f"‖{lang[j][0]:.2f}–{lang[j][1]:.2f}‖"); j += 1
    if hang:
        dong.append(" ".join(hang))
    tam = p + ".tmp"
    with open(tam, "w", encoding="utf-8") as f:
        f.write("\n".join(dong) + "\n")
    os.replace(tam, p)
    return p


def _ten_nhip(nh):
    if isinstance(nh, dict):
        return ", ".join(f"{k}={v}" for k, v in nh.items() if v is not None) or "số AI ghi"
    return str(nh)


def _bo_trung_lap(ds):
    """mục lặp (câu + cụm n-gram cùng chỗ, cùng lời) chỉ in một lần"""
    ra, da = [], []
    for x in (ds if isinstance(ds, list) else []):
        if not isinstance(x, dict):
            continue
        try:
            a, b = float(x.get("a", 0)), float(x.get("b", 0))
        except (TypeError, ValueError):
            continue
        t = str(x.get("txt") or "").strip().lower()
        if any(t == t2 and a < b2 and b > a2 for t2, a2, b2 in da):
            continue
        da.append((t, a, b))
        ra.append(x)
    return ra


def _dong_cat(catj, dur_goc, dur_sau, f_tp):
    """1.2.23 (F-13): dòng cắt trong Thống kê. Chưa chọn nhịp → «CHƯA CẮT» + SỐ ĐO (`do`) để AI/kênh chọn cat_tu_dong (kiểu + miền, không số
    mẫu); đã cắt → thời lượng + nhịp + câu bị bỏ vì lặp (kèm lời). Trước: luôn in «sau cắt đề xuất Xs» (thời lượng cắt sẵn theo 'vua') → AI bị neo."""
    D = []
    if not isinstance(catj, dict) or not catj:
        D.append(f"- Thời lượng gốc {dur_goc:.1f}s (chưa có đề xuất cắt)")
        return D
    if catj.get("nhip_nguon") == "chua_chon" or (catj.get("nhip") is None and "do" in catj):
        D.append(f"- Thời lượng gốc {dur_goc:.1f}s — CHƯA CẮT (chưa chọn nhịp; giây bên dưới = giây gốc, máy tự dời khi cắt). "
                 "Muốn cắt lặng/đệm/câu nói lại thì ghi trong công thức `cat_tu_dong`: {nhip: " + "|".join(_cat.NHIP)
                 + " | hoặc số: lang_toi_da, lang_giu (giây ≥ 0), cat_dem, bo_lap (true|false), doan_toi_thieu (giây ≥ 0)}")
        do = catj.get("do") if isinstance(catj.get("do"), dict) else {}
        lg, dm = do.get("lang") or {}, do.get("dem") or {}
        if lg or dm:
            D.append(f"- Số đo (để chọn): {lg.get('so', 0)} khoảng lặng không dính lời, tổng {lg.get('tong_giay', 0)}s"
                     + (f", p50 {lg.get('p50')}s · p75 {lg.get('p75')}s · p90 {lg.get('p90')}s · dài nhất {lg.get('dai_nhat')}s" if lg.get("so") else "")
                     + f"; {dm.get('so', 0)} từ đệm (tổng {dm.get('tong_giay', 0)}s)")
        lap = _bo_trung_lap(do.get("lap_ung_vien"))
        if lap:
            D.append(f"- Câu/cụm nói lại (ứng viên bỏ khi bo_lap): {len(lap)}")
            for x in lap[:6]:
                D.append(f"  - [{f_tp(float(x.get('a', 0))):.1f}–{f_tp(float(x.get('b', 0))):.1f}] «{_cat_ngan(x.get('txt'), 90)}»"
                         + (f" → giữ câu sau «{_cat_ngan(x.get('giu_cau_sau'), 60)}»" if x.get("giu_cau_sau") else ""))
        return D
    giu_doc_khac = isinstance(catj.get("giu_doc"), list) and catj.get("giu_doc") and \
        [(round(float(g.get("a", 0)), 3), round(float(g.get("b", 0)), 3)) for g in catj["giu_doc"] if isinstance(g, dict)] != \
        [(round(float(g.get("a", 0)), 3), round(float(g.get("b", 0)), 3)) for g in (catj.get("giu") or []) if isinstance(g, dict)]
    sau_that = float(catj.get("dur_sau") or dur_sau or 0)
    if giu_doc_khac:
        D.append(f"- Thời lượng gốc {dur_goc:.1f}s → đã cắt theo nhịp {_ten_nhip(catj.get('nhip'))} còn {sau_that:.1f}s (bỏ {catj.get('thong_ke', {})}); "
                 f"giây bên dưới theo dòng thời gian lúc đọc ({dur_sau:.1f}s) — viết mốc theo đó, máy tự dời")
    else:
        D.append(f"- Thời lượng gốc {dur_goc:.1f}s → sau cắt {sau_that:.1f}s theo nhịp {_ten_nhip(catj.get('nhip'))} (bỏ {catj.get('thong_ke', {})})")
    lb = _bo_trung_lap(catj.get("lap_bo"))
    if lb:
        D.append(f"- Lời bị bỏ vì nói lại ({len(lb)}; tắt bằng cat_tu_dong.bo_lap=false nếu sai):")
        for x in lb[:6]:
            D.append(f"  - «{_cat_ngan(x.get('txt'), 90)}»")
    return D


def viet(du_an):
    """→ đường doc/tom-tat.md (+ doc/loi-cum.md: lời đầy đủ chia trang — F-19)"""
    d = os.path.join(du_an, "doc")
    viec = chung.doc_json(os.path.join(du_an, "viec.json"), {}) or {}
    nguon = chung.doc_json(os.path.join(d, "nguon.json"), {}) or {}
    loi = chung.doc_json(os.path.join(d, "loi.json"), {}) or {}
    mat = chung.doc_json(os.path.join(d, "mat.json"), {}) or {}
    canh = chung.doc_json(os.path.join(d, "canh.json"), {}) or {}
    catj = chung.doc_json(os.path.join(d, "cat-de-xuat.json"), {}) or {}
    # 1.2.23 (F-13): giây thành phẩm in cho AI theo dòng thời gian AI ĐỌC (giu_doc) — in lại sau khi cong_thuc đã cắt theo nhịp AI chọn
    # vẫn là dòng thời gian mà cong_thuc dời mốc từ đó (không dời hai lần); tệp cũ không có giu_doc → giu
    tu, giu = loi.get("tu", []), _cat.giu_ai(catj)
    f_tp, _ = _cat.tao_anh_xa(giu) if giu else (lambda a: round(a, 3), None)
    chinh = next((n for n in nguon.get("nguon", []) if n.get("vai") == "chinh"), (nguon.get("nguon") or [{}])[0])
    fp = chinh.get("ffprobe", {}) or {}
    W, H = fp.get("w") or 1080, fp.get("h") or 1920
    dur_goc = catj.get("dur_goc") or fp.get("dur") or loi.get("dur") or 0
    dur_sau = _cat.dur_ai(catj) or dur_goc
    so_tu = len(tu)
    noi = sum(c["b"] - c["a"] for c in loi.get("cau", [])) or dur_sau or 1
    toc_do = so_tu / noi * 60 if noi else 0
    nn_loi = _cat.ngon_ngu_loi(loi)                        # 1.2.23 (F-15): tệp cũ = vi; null = auto chưa rõ
    tk = _tu_khoa(tu, stop=STOP if nn_loi == "vi" else set())
    L = []
    L.append(f"# Tóm tắt dự án `{viec.get('ten') or os.path.basename(du_an)}`")
    if viec.get("yeu_cau"):
        L.append(f"Yêu cầu người dùng: {viec['yeu_cau']}")
    L.append(f"Khung {viec.get('khung', [1080, 1920])} · fps {viec.get('fps', 30)} · chế độ {viec.get('che_do', 'ky')} · nguồn chính {W}x{H} {fp.get('fps', 0):.0f}fps")
    L.extend(_may(nguon))
    L.append("")
    L.append("## Thống kê")
    L.extend(_dong_cat(catj, dur_goc, dur_sau, f_tp))
    L.append(f"- {so_tu} từ, {len(loi.get('cau', []))} câu, tốc độ nói ≈ {toc_do:.0f} từ/phút, {len(loi.get('dem', []))} từ đệm, {len(loi.get('lang', []))} khoảng lặng")
    if nn_loi != "vi" or (loi.get("ngon_ngu_yeu_cau") or "vi") != "vi":
        L.append(f"- Ngôn ngữ lời: `{nn_loi or 'chưa rõ'}` (việc yêu cầu `{loi.get('ngon_ngu_yeu_cau') or 'vi'}`)"
                 + ("" if nn_loi == "vi" else " — từ đệm và luật câu lặp mặc định chỉ có cho tiếng Việt: máy KHÔNG đánh dấu từ đệm; "
                    "muốn bỏ câu nói lại thì ghi cat_tu_dong.bo_lap=true"))
    if not tu:
        L.append("- Không có lời nói (nguồn không tiếng hoặc chỉ nhạc)")
    L.append("")
    L.append("## Mặt và vùng trống (toạ độ 0..1 khung gốc)")
    mt = mat.get("mat_tb")
    if mt:
        L.append(f"- Mặt trung bình: tâm ({mt['x']:.2f}, {mt['y']:.2f}), cỡ {mt['w']:.2f}×{mt['h']:.2f}; có người ở {mat.get('nguoi_ti_le', 0) * 100:.0f}% khung; độ nét TB {mat.get('net_tb', 0):.2f}")
        dong, tot = _vung_trong(mt, W, H)
        for x in dong:
            L.append(f"- Trống {x}")
        L.append(f"- Vùng đặt chữ rộng nhất: {tot}")
    else:
        L.append("- Không thấy mặt")
    L.append("")
    L.append("## Cảnh")
    cs = canh.get("canh", [])
    L.append(f"- {len(cs)} cảnh, {len(canh.get('cat', []))} cắt cảnh tại {canh.get('cat', [])[:12]}")
    for c in cs[:12]:
        L.append(f"  - [{c['a']:.1f}–{c['b']:.1f}] {c['kieu']} · sáng {c['sang']:.2f} · động {c['dong']:.3f}")
    L.append(f"- Màu chủ đạo: {', '.join(canh.get('mau_chu_dao', []))}")
    phu = [n for n in nguon.get("nguon", []) if n.get("vai") == "phu"]
    if phu:
        L.append("")
        L.append("## Nguồn phụ")
        for n in phu:
            f2 = n.get("ffprobe", {})
            L.append(f"- src {n['src']}: {f2.get('dur', 0):.1f}s {f2.get('w')}x{f2.get('h')} {'có tiếng' if f2.get('co_am') else 'không tiếng'} ({os.path.basename(n['duong'])})")
    try:                                                   # khung ứng viên bìa (doc/bia_ung_vien.py)
        from doc import bia_ung_vien as _BUV
        buv = _BUV.dong_tom_tat(d)
        if buv:
            L.append("")
            L.extend(buv)
    except Exception:
        pass
    try:                                                   # mắt B-roll (doc/broll.py): video phụ + thư mục đã quét bằng `nhanh broll`
        from doc import broll as _BR
        br = _BR.dong_tom_tat(d)
        if br:
            L.append("")
            L.extend(br)
    except Exception:
        pass
    L.append("")
    L.append(f"## Từ khoá nội dung: {', '.join(tk) if tk else '(không)'}")
    hs = _ho_so(viec.get("ho_so"))
    L.append("")
    L.append("## Hồ sơ kênh" + (f" — {hs.get('ten')}" if hs and hs.get("ten") else ""))
    if not hs:
        L.append("(không có hồ sơ)")
    else:
        if hs.get("mau_khoa") or hs.get("font_khoa"):
            L.append(f"- KHOÁ: màu {hs.get('mau_khoa')} · font {hs.get('font_khoa')}")
        gu = str(hs.get("gu") or "").strip()
        if gu and "Ghi gu, luật riêng của kênh ở đây" not in gu:
            L.append("- Gu người dùng ghi: " + gu.replace("\n", " ")[:500])
        for g in (hs.get("gop_y_gan_nhat") or [])[-3:]:
            L.append("- Góp ý gần: " + _cat_ngan(g if isinstance(g, str) else (g.get("noi_dung") or g.get("cau") or json.dumps(g, ensure_ascii=False)), 160))
        lg = {k: v for k, v in (hs.get("luat_gu") or {}).items() if isinstance(v, dict) and v.get("bat")}
        if lg:
            L.append("- Luật gu kênh bật: " + ", ".join(f"{k}={v.get('gia_tri')}" for k, v in lg.items()))
        ss = hs.get("style_spec")
        if ss:
            L.append("### Bản sắc kênh" + (" (NHÁP từ video đầu — giữ nhất quán trừ khi yêu cầu/góp ý đổi)" if hs.get("ban_sac") else " (đã học/đã duyệt)"))
            L.extend(_ban_sac_doc_duoc(ss))
        for b in (hs.get("bai_hoc_dang_bat") or [])[:3]:
            L.append(f"### Bài học đang bật: {b.get('ten')}")
            for y in (b.get("da_hoc") or [])[:10]:
                L.append(f"- {str(y)[:420]}")
            if b.get("cau_truc"):
                L.append("- Trình tự của video mẫu: " + " → ".join(str(x)[:160] for x in b["cau_truc"][:8]))
            if b.get("hop_noi_dung"):
                L.append("- Hợp nội dung: " + "; ".join(str(x)[:120] for x in b["hop_noi_dung"][:4]))
            npd = b.get("ngu_phap_doc") or []
            if npd:                                     # NGỮ PHÁP — rút gọn ≤ 6 công thức × ≤ 300 ký tự (đủ trong tệp bài học)
                L.append(f"- NGỮ PHÁP ĐÃ HỌC (rút gọn; đủ ở {b.get('_tep') or 'HS/hoc/<ma>.json'} → ngu_phap_doc; chữ của mẫu KHÔNG dùng; chọn công thức nào cho câu nào là việc của bạn):")
                L.extend("    " + x for x in _ngu_phap_gon(b, b.get("_tep")))
                if b.get("doi_chieu"):
                    L.append(f"    (máy đã dựng lại bản ghi so với gốc: vị trí IoU {b['doi_chieu'].get('vi_tri_iou_tv')}, đúng giờ {b['doi_chieu'].get('dung_gio_ti_le')})")
            dtg = b.get("dong_thoi_gian") or []
            if dtg and not npd:
                L.append("- DÒNG THỜI GIAN MẪU (máy đo từ video mẫu — để thấy nhịp, thứ tự, cái gì hiện lúc nào & ở đâu; áp vào LỜI của video này thế nào là việc của bạn):")
                L.extend("    " + str(x)[:220] for x in dtg[:40])
            ss_b = b.get("style_spec") or {}
            if json.dumps(ss_b.get("type_scale"), sort_keys=True) != json.dumps((ss or {}).get("type_scale"), sort_keys=True):
                L.extend(_ban_sac_doc_duoc(ss_b)[:8])
    L.append("")
    L.extend(_quyet_dinh_kenh(du_an, viec.get("ho_so")))
    L.append("")
    if viec.get("goi"):                                 # PHONG CÁCH NHANH người dùng chọn (/review…) → Style Spec của gói
        try:
            from phong_cach import ap as _ap
            sp = _ap.spec_cho(viec["goi"])
            p_sp = os.path.join(d, "phong-cach-goi.json"); chung.ghi_json(p_sp, sp)
            g_ = sp.get("_goi") or {}
            L.append(f"## Phong cách người dùng chọn: {g_.get('ten') or viec['goi']} — làm THEO Style Spec này (khoá màu/font của hồ sơ vẫn thắng)")
            L.extend(_ban_sac_doc_duoc(sp))                 # R2: dòng đọc được thay JSON cắt ở 1.100 ký tự
            L.append(f"Đủ spec (layout, sfx, bìa, điều không chép): {p_sp}")
            L.append("")
        except Exception as ex:
            L.append(f"(không nạp được phong cách `{viec.get('goi')}`: {ex})"); L.append("")
    g_kho, kho_txt = _kho_video(du_an)
    if g_kho:
        L.append(kho_txt)
    else:
        L.append("## Kho " + kho_txt)
        L.extend(_kho_so_do())
    L.append("")
    try:                                                   # tầng 1/2 khung hình (doc/khung.py — mũi Mắt): chuyển động, cắt cảnh, bảng ảnh
        from doc import khung as _khung
        kt = _khung.tom_tat(du_an)
        if kt:
            L.append(kt.strip()); L.append("")
    except Exception:
        pass
    dh = _dau_hieu_cau(loi, f_tp)
    if dh:
        L.extend(dh); L.append("")
    cum = _cum_loi(tu, giu, f_tp)
    # 1.2.23 (F-19): LỜI ĐẦY ĐỦ luôn ghi ra doc/loi-cum.md (mọi cụm, giây thành phẩm, chia trang có mục lục số dòng) — tóm tắt chỉ
    # chứa phần đầu; trước đây phần còn lại trỏ tới loi.json (JSON từng từ, giây gốc, video dài hàng chục nghìn dòng → AI không đọc hết)
    p_cum, muc_luc = None, []
    try:
        p_cum, muc_luc = _ghi_loi_cum(d, cum, _dau_hieu_cau(loi, f_tp, gioi_han=10 ** 9) if cum else [])
    except OSError as ex:
        chung.log(du_an, f"tóm tắt: không ghi được doc/loi-cum.md ({ex}) — AI chỉ thấy phần lời trong tóm tắt")
    try:                                                   # 1.2.24: mốc từng từ + chỗ lặng thật (giây gốc) cho mép `cat`
        am16_ = (nguon.get("chinh") or {}).get("am16") or nguon.get("am16")
        p_tl = _ghi_tu_lang(d, tu, am16_)
        if p_tl:
            L.append(f"## Mốc TỪNG TỪ + CHỖ LẶNG THẬT (giây GỐC, để đặt mép `cat`): {p_tl} — mép cat nằm trong ‖lặng‖ thì sạch; "
                     "rơi giữa lời → máy chặn `cat_giua_loi` một lần kèm hai cách sạch")
            L.append("")
    except Exception as ex:
        chung.log(du_an, f"tóm tắt: không ghi được doc/tu-va-lang.md ({type(ex).__name__}: {ex})")
    L.append("## Lời (giây THÀNH PHẨM sau cắt đề xuất)"
             + (f" — ĐỦ {len(cum)} cụm ở {p_cum}" if p_cum and cum else ""))
    dau = "\n".join(L) + "\n"
    con = max(GIOI_HAN - len(dau) - 40, LOI_TOI_THIEU)     # R2: không để lời = 0 cụm khi đầu tóm tắt dài (khuôn quyết định, bài học)
    than = ""
    for i, c in enumerate(cum):
        if len(than) + len(c) + 1 > con:
            if p_cum:
                trang = next((m for m in muc_luc if m["cum_den"] > i), None)
                than += (f"… (còn {len(cum) - i} cụm — ĐỌC TIẾP trong {p_cum}"
                         + (f": cụm {i + 1} nằm ở trang {trang['trang']} (dòng {trang['dong_tu']}–{trang['dong_den']}); mục lục trang ở đầu tệp"
                            if trang else "") + ")\n")
            else:
                than += f"… (còn {len(cum) - i} cụm — không ghi được tệp lời đầy đủ; xem nhật ký)\n"
            break
        than += c + "\n"
    md = dau + than
    p = os.path.join(d, "tom-tat.md")
    os.makedirs(d, exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(md)
    chung.log(du_an, f"tóm tắt: {len(md)} ký tự, {len(cum)} cụm lời")
    return p


if __name__ == "__main__":
    print(open(viet(sys.argv[1]), encoding="utf-8").read())
