# © 2026 Studio dựng video. STUDIO-DUNG-VIDEO · BAN QUYEN.
# Phần mềm có bản quyền. CẤM sao chép, sửa đổi, dịch ngược, phân phối lại dưới mọi hình thức.
"""1.3.0 (kế hoạch C3) — TIẾP NHẬN LÔ bằng AI, thay bộ bắt chữ «thành N video» (regex đòi N bằng đúng số tệp đếm được → lô 19 video
24/11 không tách vì đếm cả thư mục cảnh trám thành 21).

Máy chỉ gom SỰ THẬT về tệp (tên, thư mục, thời lượng, ngang/dọc, có tiếng). Một lượt AI ngữ cảnh sạch đọc tin khách + bảng tệp và quyết:
bao nhiêu video thành phẩm, mỗi video dùng tệp nào làm video chính, tệp nào là tư liệu (B-roll, quay màn hình, cảnh trám) của video nào
hoặc dùng chung. Không chắc → không tách (Đạo diễn của việc sẽ hỏi khách). AI lỗi / hết lượt → dùng lại bộ tách cũ, không chặn tin.
"""
import json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))

LOI = """Bạn là người TIẾP NHẬN việc dựng video. Khách gửi tin nhắn kèm các tệp video dưới đây. Quyết định khách muốn bao nhiêu VIDEO THÀNH PHẨM
và mỗi video dùng tệp nào. KHÔNG dựng gì.

- Mỗi video thành phẩm có ≥ 1 tệp «chinh» (clip người nói / video chính; nhiều clip ghép thành MỘT video khi khách muốn ghép) và có thể có
  tệp «phu» (B-roll, quay màn hình, cảnh trám, tư liệu chèn vào).
- Tệp tư liệu dùng chung cho nhiều video → đưa vào `phu_chung`.
- Khách nói rõ mỗi tệp một video, hoặc lời / tên thư mục cho thấy đó là nhiều video riêng → tách. Khách nói ghép / một video → không tách.
- Không chắc thì KHÔNG tách (tach = false) và ghi câu cần hỏi khách vào `hoi`.
- Chỉ dùng đúng đường dẫn có trong bảng; mỗi tệp «chinh» chỉ thuộc một video.

TIN KHÁCH:
{tin}

CÁC TỆP (đường dẫn · thời lượng · khung · tiếng):
{bang}

CHỈ trả JSON: {{"tach": true|false, "viec": [{{"chinh": ["…"], "phu": ["…"], "ten": "tên ngắn"}}], "phu_chung": ["…"], "hoi": "", "ly_do": "một câu"}}
"""


def _ffprobe():
    try:
        sys.path.insert(0, os.path.join(os.path.dirname(HERE), "v3"))
        import chung
        return chung.duong("ffprobe")
    except Exception:
        return "ffprobe"


def su_that(p):
    """→ (thời lượng giây, "ngang|dọc|vuông", có tiếng) — đọc được hay không thì vẫn trả (None…)"""
    try:
        r = subprocess.run([_ffprobe(), "-v", "error", "-show_entries", "format=duration:stream=codec_type,width,height", "-of", "json", p],
                           capture_output=True, text=True, timeout=30, stdin=subprocess.DEVNULL, creationflags=0x08000000 if os.name == "nt" else 0)
        o = json.loads(r.stdout or "{}")
        v = next((s for s in o.get("streams") or [] if s.get("codec_type") == "video"), {})
        w, h = int(v.get("width") or 0), int(v.get("height") or 0)
        khung = "ngang" if w > h * 1.1 else "dọc" if h > w * 1.1 else "vuông"
        return round(float((o.get("format") or {}).get("duration") or 0), 1), khung, any(s.get("codec_type") == "audio" for s in o.get("streams") or [])
    except Exception:
        return None, "?", None


def chay(noi, vids, vid=None, ho_so=None):
    """vids = mọi tệp video của tin (đã gom cả thư mục). → None (không tách / không quyết được) |
    {"viec": [{"chinh": [...], "phu": [...], "ten"}], "phu_chung": [...], "ly_do"}"""
    if len(vids) < 2:
        return None
    goc = os.path.commonpath([os.path.dirname(p) for p in vids]) if len(vids) > 1 else ""
    dong = []
    for p in vids[:200]:
        d, k, t = su_that(p)
        dong.append(f"- {p} · {d if d is not None else '?'} s · {k} · {'có tiếng' if t else 'không tiếng' if t is not None else '?'}"
                    + (f" · thư mục «{os.path.relpath(os.path.dirname(p), goc)}»" if goc else ""))
    hop = set(vids)

    def kiem(o):
        if not isinstance(o, dict) or "tach" not in o:
            return "cần {tach, viec, phu_chung}"
        if not o.get("tach"):
            return None
        vc = o.get("viec")
        if not isinstance(vc, list) or len(vc) < 2:
            return "tach = true thì `viec` phải có ≥ 2 video"
        da = set()
        for x in vc:
            ch = x.get("chinh") if isinstance(x, dict) else None
            if not ch or not isinstance(ch, list):
                return "mỗi video cần `chinh` (danh sách đường dẫn)"
            for q in ch + list(x.get("phu") or []):
                if q not in hop:
                    return f"đường dẫn không có trong bảng: {q}"
            for q in ch:
                if q in da:
                    return f"tệp {q} là «chinh» của hơn một video"
                da.add(q)
        for q in o.get("phu_chung") or []:
            if q not in hop:
                return f"đường dẫn không có trong bảng: {q}"
        return None
    try:
        sys.path.insert(0, HERE)
        import luot_phu, du_lieu as D
        cd = D.cai_dat()
        mdl = cd.get("model_phu") if cd.get("model_phu") not in (None, "", "giong_chinh") else cd.get("model")
        o, r = luot_phu.goi_json(LOI.format(tin=(noi or "(khách không ghi chữ)")[:8000], bang="\n".join(dong)), kiem=kiem, vid=vid,
                                 nhan="tiep_nhan", model=mdl, toi_da_giay=180, ho_so=ho_so)
    except Exception:
        return False
    if o is None:
        return False                                   # AI không chạy được → người gọi dùng bộ tách cũ
    if not o.get("tach"):
        if str(o.get("hoi") or "").strip() and len(vids) >= 3:
            return {"hoi": str(o["hoi"]).strip()[:800], "so_video": len(vids)}   # 1.4.2 (L07-10): chưa chắc → hỏi khách
        return None
    return {"viec": [{"chinh": list(x["chinh"]), "phu": [q for q in (x.get("phu") or []) if q not in x["chinh"]], "ten": str(x.get("ten") or "")[:60]}
                     for x in o["viec"]],
            "phu_chung": [q for q in (o.get("phu_chung") or [])], "ly_do": str(o.get("ly_do") or "")[:300]}
