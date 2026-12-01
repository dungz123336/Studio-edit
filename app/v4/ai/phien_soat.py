# © 2026 Studio dựng video. STUDIO-DUNG-VIDEO · BAN QUYEN.
# Phần mềm có bản quyền. CẤM sao chép, sửa đổi, dịch ngược, phân phối lại dưới mọi hình thức.
"""1.3.0 — PHIÊN SOÁT ĐỘC LẬP trước khi giao (kế hoạch C4.4): một lượt AI NGỮ CẢNH SẠCH, không biết phiên dựng đã nghĩ gì, chỉ nhận
phiếu yêu cầu + bộ não kênh + THÀNH PHẨM (ảnh tổng, ảnh hai bên từng mối cắt, số đo tiếng ở từng mối cắt) và tìm chỗ chưa đạt.

Máy chỉ chuẩn bị bằng chứng và chuyển kết quả cho phiên dựng; máy không chấm đẹp xấu. Kết quả gắn với đúng bản dựng (thời điểm tệp
thành phẩm): dựng lại thì soát lại. Soát tối đa SOAT_TOI_DA lần cho một video — lần cuối còn lỗi thì vẫn cho giao, nhưng phiên dựng phải
nói rõ lỗi còn lại với người dùng (không giao im lặng).
"""
import json, os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(os.path.dirname(HERE))
SOAT_TOI_DA = 2
SR = 16000

LOI_SOAT = """Bạn là NGƯỜI SOÁT video độc lập, như một biên tập viên khó tính xem bản dựng lần cuối trước khi giao cho khách. Bạn KHÔNG dựng,
không biết người dựng đã nghĩ gì. Nhiệm vụ: đối chiếu THÀNH PHẨM với PHIẾU YÊU CẦU và BỘ NÃO KÊNH, tìm mọi chỗ chưa đạt.

Bằng chứng (MỞ HẾT các ảnh bằng Read trước khi kết luận):
- Ảnh tổng thành phẩm: {anh_tong}
- Ảnh hai bên từng mối cắt (trái = ngay trước, phải = ngay sau): {anh_cat}
- Số đo tiếng ở từng mối cắt (máy đo trên tiếng thành phẩm): {so_do_cat}
- Sự thật máy đếm từ dự án: {su_that}
- Lời thoại còn giữ trong thành phẩm (theo thứ tự): {loi}

{phieu}

{bo_nao}

Xét: (1) từng mục phiếu có đạt thật không; (2) điều bộ não kênh đã dặn / đã chê có bị vi phạm không; (3) lỗi vật lý: chữ bị che /
tràn mép / đọc không kịp, hình nhảy giật ở mối cắt, viền tách người vỡ, tiếng cụt chữ hoặc lọt nửa chữ ở mối cắt (mức tiếng sát mối cắt
cao, quãng nghỉ quá ngắn), câu nói hỏng / nói lặp còn sót trong lời, con số trên hình không có trong lời.
Chỉ báo điều có bằng chứng trong ảnh / số đo / lời; ghi rõ giây thành phẩm. Không đòi thêm thứ phiếu và bộ não không yêu cầu.

CHỈ trả JSON: {{"dat": true|false, "loi": [{{"muc": "y01 | bo_nao:t0003 | vat_ly", "giay": 12.4, "mo_ta": "…", "muc_do": "phai_sua|nen_sua"}}],
"nhan_xet": "một câu"}}
"""


def _ffmpeg():
    try:
        sys.path.insert(0, os.path.join(APP, "v3"))
        import chung
        return chung.duong("ffmpeg")
    except Exception:
        return "ffmpeg"


def _khung(tp, giay, rong=300):
    import cv2, numpy as np
    r = subprocess.run([_ffmpeg(), "-nostdin", "-v", "error", "-ss", f"{max(0.0, giay):.3f}", "-i", tp, "-frames:v", "1", "-vf", f"scale={rong}:-2",
                        "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True, stdin=subprocess.DEVNULL, timeout=60,
                       creationflags=0x08000000 if os.name == "nt" else 0)
    im = cv2.imdecode(np.frombuffer(r.stdout, np.uint8), cv2.IMREAD_COLOR) if r.stdout else None
    if im is not None:
        cv2.rectangle(im, (0, 0), (96, 26), (0, 0, 0), -1)
        cv2.putText(im, f"{giay:.2f}s", (4, 19), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 210, 255), 2)
    return im


def _luoi(anh, cot, p):
    import cv2, numpy as np
    anh = [a for a in anh if a is not None]
    if not anh:
        return None
    h = max(a.shape[0] for a in anh)
    w = max(a.shape[1] for a in anh)
    anh = [cv2.copyMakeBorder(a, 0, h - a.shape[0], 0, w - a.shape[1] + 4, cv2.BORDER_CONSTANT) for a in anh]
    hang = [np.hstack(anh[i:i + cot] + [np.zeros_like(anh[0])] * (cot - len(anh[i:i + cot]))) for i in range(0, len(anh), cot)]
    cv2.imwrite(p, np.vstack(hang), [cv2.IMWRITE_JPEG_QUALITY, 82])
    return p


def _tieng(tp):
    import numpy as np
    r = subprocess.run([_ffmpeg(), "-nostdin", "-v", "error", "-i", tp, "-vn", "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"],
                       capture_output=True, stdin=subprocess.DEVNULL, timeout=600, creationflags=0x08000000 if os.name == "nt" else 0)
    return np.frombuffer(r.stdout, np.int16).astype(float) / 32768


def _so_do_cat(x, moc):
    """mỗi mối cắt: mức tiếng 40 ms hai bên (dB), quãng nghỉ còn lại hai bên (giây, tính tương đối theo sàn ồn của chính bản này)"""
    import numpy as np
    if not len(x):
        return []
    n = SR // 100
    fr = np.array([20 * np.log10(np.sqrt((x[i:i + n] ** 2).mean()) + 1e-9) for i in range(0, len(x) - n, n)])
    san = float(np.percentile(fr, 10))
    giong = float(np.percentile(fr, 90))
    ng = san + (giong - san) * 0.25

    def db(a, b):
        y = x[max(0, int(a * SR)):max(0, int(b * SR))]
        return round(float(20 * np.log10(np.sqrt((y ** 2).mean()) + 1e-9)), 1) if len(y) else None

    def nghi(i, buoc):
        k = 0
        while 0 <= i < len(fr) and fr[i] < ng and k < 300:
            i += buoc
            k += 1
        return k / 100
    ra = []
    for t in moc:
        i = int(t * 100)
        ra.append({"giay": round(t, 2), "db_truoc": db(t - 0.04, t), "db_sau": db(t, t + 0.04),
                   "nghi_con_lai": round(nghi(i - 1, -1) + nghi(i, 1), 2)})
    return {"san_on_db": round(san, 1), "giong_db": round(giong, 1), "moi_cat": ra}


def chuan_bi(d, da, tu):
    """ảnh + số đo của THÀNH PHẨM hiện tại → dict bằng chứng (đường ảnh nằm trong dự án — phiên soát Read được)"""
    tp = os.path.join(d, "dung", "thanh-pham.mp4")
    rv = sorted([x for r in da.get("ranh") or [] if r.get("loai") == "video" for x in r.get("doan") or [] if not x.get("tat")],
                key=lambda x: float(x.get("t") or 0))
    dai = sum(float(x.get("dai") or 0) for x in rv) or 60.0
    moc = [float(y["t"]) for x, y in zip(rv, rv[1:])
           if not (int(x.get("nguon", 0)) == int(y.get("nguon", 0)) and abs(float(x["vao"]) + float(x["dai"]) - float(y["vao"])) < 2e-3)]
    thu = os.path.join(d, "dung", "soat")
    os.makedirs(thu, exist_ok=True)
    buoc = max(1.0, dai / 40)
    tong = _luoi([_khung(tp, t) for t in [i * buoc for i in range(int(dai / buoc) + 1)]], 8, os.path.join(thu, "tong.jpg"))
    anh_cat = []
    for i in range(0, len(moc), 12):
        cap = []
        for t in moc[i:i + 12]:
            cap += [_khung(tp, max(0.0, t - 0.12), 220), _khung(tp, t + 0.12, 220)]
        p = _luoi(cap, 6, os.path.join(thu, f"moi-cat-{i // 12 + 1}.jpg"))
        if p:
            anh_cat.append(p)
    loi = []
    for x in rv:                                         # lời còn giữ theo thứ tự thành phẩm (từ của lời gốc nằm trong đoạn giữ)
        a, b = float(x["vao"]), float(x["vao"]) + float(x["dai"])
        loi.append(" ".join(str(w.get("w")) for w in tu if int(x.get("nguon", 0)) == 0 and a - 0.02 <= float(w["a"]) and float(w["b"]) <= b + 0.02))
    return {"anh_tong": [tong] if tong else [], "anh_cat": anh_cat, "so_do_cat": _so_do_cat(_tieng(tp), moc), "loi": " ‖ ".join(loi)}


def soat(d, hs, vid, da, tu, phieu, bo_nao, su_that):
    """→ (dat: bool, câu cho phiên dựng, kết quả thô). Lỗi máy / AI → (True, lời báo) — soát hỏng không được chặn giao."""
    tp = os.path.join(d, "dung", "thanh-pham.mp4")
    if not os.path.isfile(tp):
        return True, "", None
    p_kq = os.path.join(d, "dung", "soat", "ket-qua.json")
    cu = {}
    try:
        cu = json.load(open(p_kq, encoding="utf-8"))
    except (OSError, ValueError):
        pass
    mt = round(os.path.getmtime(tp), 2)
    if cu.get("ban") == mt and cu.get("o"):              # bản dựng này đã soát rồi
        o = cu["o"]
    else:
        lan = int(cu.get("lan") or 0)
        if lan >= SOAT_TOI_DA:
            return True, f"(Đã soát {lan} lần — lần này máy cho giao; lỗi còn lại của lần soát trước phải nói rõ với người dùng.)", cu.get("o")
        try:
            bc = chuan_bi(d, da, tu)
        except Exception as e:
            return True, f"(Phiên soát không chuẩn bị được bằng chứng: {type(e).__name__}: {e} — giao không qua soát.)", None
        sys.path.insert(0, os.path.join(APP, "studio"))
        import luot_phu
        loi = LOI_SOAT.format(anh_tong=json.dumps(bc["anh_tong"], ensure_ascii=False), anh_cat=json.dumps(bc["anh_cat"], ensure_ascii=False),
                              so_do_cat=json.dumps(bc["so_do_cat"], ensure_ascii=False), su_that=json.dumps(su_that, ensure_ascii=False),
                              loi=bc["loi"][:20000], phieu=phieu, bo_nao=bo_nao)

        def kiem(o):
            if not isinstance(o, dict) or "dat" not in o or not isinstance(o.get("loi", []), list):
                return "cần {dat, loi: [...]}"
            return None
        o, r = luot_phu.goi_json(loi, kiem=kiem, vid=vid, nhan="phien_soat", doc_duoc=[os.path.join(d, "dung", "soat")], ho_so=hs)
        if o is None:
            return True, f"(Phiên soát không chạy được: {r.get('loai_loi') or r.get('loi')} — giao không qua soát.)", None
        cu = {"ban": mt, "lan": lan + 1, "o": o, "luc": time.time()}
        with open(p_kq, "w", encoding="utf-8") as f:
            json.dump(cu, f, ensure_ascii=False, indent=1)
    phai = [x for x in o.get("loi") or [] if isinstance(x, dict) and x.get("muc_do") != "nen_sua"]
    nen = [x for x in o.get("loi") or [] if isinstance(x, dict) and x.get("muc_do") == "nen_sua"]
    dong = lambda x: f"- [{x.get('muc')}] giây {x.get('giay')}: {x.get('mo_ta')}"          # noqa: E731
    if not phai:
        return True, ("PHIÊN SOÁT ĐỘC LẬP: đạt." + (" Nên sửa thêm (tuỳ bạn):\n" + "\n".join(dong(x) for x in nen) if nen else "")), o
    return False, ("PHIÊN SOÁT ĐỘC LẬP (lần " + str(cu.get("lan")) + "/" + str(SOAT_TOI_DA) + ") thấy chỗ PHẢI SỬA:\n" + "\n".join(dong(x) for x in phai)
                   + ("\nNên sửa:\n" + "\n".join(dong(x) for x in nen) if nen else "")
                   + "\nẢnh soát: " + os.path.join(d, "dung", "soat") + ". Sửa → `dung` → chấm lại `nghiem_thu` → `giao` (máy soát lại bản mới)."), o
