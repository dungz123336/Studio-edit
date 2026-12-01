# -*- coding: utf-8 -*-
# © 2026 Studio dựng video. STUDIO-DUNG-VIDEO · BAN QUYEN.
# Phần mềm có bản quyền. CẤM sao chép, sửa đổi, dịch ngược, phân phối lại dưới mọi hình thức.
# Mọi hành vi dùng/chia sẻ trái phép đều bị truy vết theo mã bản quyền gắn trong bản giao.
"""Studio 1.3 — lệnh của giao diện + AI. Lõi dựng là v3/ (engine mở); tệp này chỉ giữ PHIẾU (mốc, hồ sơ, con trỏ việc)
và chuyển lệnh sang v3/cau_noi.py.

  python v2/st.py bat-dau <ten> --video a.mp4 [b.mp4] --ho-so <hs> [--phu c.mp4] [--mau mau.mp4] [--goi review]
                  [--yeu-cau "..."] [--chinh-mau] [--4k] [--nhin thua|vua|day] [--ngon-ngu vi|en|ja|…|auto]
  python v2/st.py nhanh doc                 # máy đọc hết → in BẢN TÓM TẮT + TỪ ĐIỂN CÔNG CỤ
  python v2/st.py nhanh tron                # kiểm luật + dựng + 8 khung xem lại + 3 bìa (sửa công thức rồi chạy lại: chỉ dựng phần đổi)
  python v2/st.py nhanh giao --bia 1        # giao + bìa chính
  python v2/st.py nhanh mat-na [--luc 3,7]  # xem trước mặt nạ tách người (doc/mat-na.jpg)
  python v2/st.py nhanh khung --tu A --den B [--fps N] [--o-lon]   # nhìn kỹ một đoạn (giây gốc) → doc/soi-A-B.jpg
  python v2/st.py gop-y "chữ to hơn"        # góp ý → sửa Style Spec của hồ sơ (hoàn tác: gop-y --hoan-tac)
  python v2/st.py phong-cach [ds | xem /review]
  python v2/st.py kho <loai|-> "<nghĩa>"    # tra kho theo nghĩa
  python v2/st.py capcut [--du-an D]        # xuất project CapCut
  python v2/st.py cho <log> [--chu XONG]    # chờ lệnh nền
  python v2/st.py xem | tiep
"""
import os, sys, argparse, time, json, subprocess, re, unicodedata
_SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(_SKILL, "studio"))
from moi_truong import python_da_chon
_SELECTED_PYTHON = python_da_chon()
_VENV = _SELECTED_PYTHON or os.path.join(_SKILL, ".venv",
                     "Scripts" if os.name == "nt" else "bin", "python.exe" if os.name == "nt" else "python")
if __name__ == "__main__" and not _SELECTED_PYTHON and os.path.exists(_VENV) and os.path.normcase(os.path.abspath(sys.executable)) != os.path.normcase(_VENV) \
        and not os.environ.get("_ST_DA_CHUYEN"):
    # gọi nhầm Python hệ thống → tự chạy lại bằng Python của Studio, cùng tham số
    sys.exit(subprocess.call([_VENV, os.path.abspath(__file__)] + sys.argv[1:], env=dict(os.environ, _ST_DA_CHUYEN="1")))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chung as C
import buoc as B
import quy_trinh2 as Q

V3 = os.path.join(C.SKILL, "v3")


def _env():
    return dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")


def _v3(*args):
    """chạy một lệnh của lõi 1.3 (tiến trình riêng) và thoát cùng mã"""
    sys.exit(subprocess.run([C.python_skill(), *args], cwd=C.SKILL, env=_env()).returncode)


# ───────── nhận diện yêu cầu từ lời người dùng
# 1.2.23 (D-11): cụm CHỈNH MÀU phải nói rõ về màu/tông/LUT/độ sáng (bỏ "sáng" trần — "làm sáng tỏ", "làm đẹp video" không còn khớp).
# Phủ định xét theo TỪNG VẾ câu (cắt ở , . ; ! ? nhưng/mà/tuy nhiên) và NGHIÊNG VỀ AN TOÀN (luật cứng giữ 100 % màu gốc):
# vế có cụm chỉnh màu mà có BẤT KỲ từ phủ định nào (đứng trước hay sau, cách bao nhiêu từ: "anh không thích chỉnh màu",
# "chỉnh màu thì không cần", "chưa cần chỉnh màu") → vế đó KHÔNG mở quyền; vế ngắn ngay sau chỉ gồm lời phủ định
# ("chỉnh màu, khỏi nhé") cũng phủ định vế trước. Đoán sai về phía False chỉ làm mất một yêu cầu (AI vẫn mở được bằng --chinh-mau);
# đoán sai về phía True thì đổi màu trái ý khách — nên chỉ trả True khi lời khẳng định rõ.
_CHINH_MAU = re.compile(
    r"(?<!\w)(chỉnh sửa|chỉnh|sửa|đổi|nâng|cân|pha|chinh|sua|doi)\s+(lại\s+|lai\s+)?(màu|tone|tông|mau|tong)(?!\w)"
    r"|(?<!\w)cân\s+bằng\s+(màu|trắng)(?!\w)"
    r"|(?<!\w)(chỉnh|tăng|giảm|chinh|tang|giam)\s+(độ\s+|do\s+)?sáng(?!\w)|(?<!\w)(chinh|tang|giam)\s+(do\s+)?sang(?!\w)"
    r"|(?<!\w)tăng\s+(màu|bão hoà|bão hòa|tương phản|độ tương phản)(?!\w)"
    r"|(?<!\w)(màu|mau)\s+(điện ảnh|phim|cinematic|ấm|lạnh|vintage|film|retro|dien anh|am|lanh)(?!\w)"
    r"|(?<!\w)(tone|tông|tong)\s+(màu|mau|ấm|lạnh|phim|điện ảnh|cinematic|vintage|film|retro|am|lanh)(?!\w)"
    r"|(?<!\w)làm\s+(đẹp|tươi|rực)\s+(màu|mau)(?!\w)"
    r"|(?<!\w)(grade|grading|lut|luts)(?!\w)|color\s*grad|(?<!\w)blend\s+(màu|mau)(?!\w)", re.I)
# từ phủ định (có dấu + gõ không dấu; "dung" không dấu có thể là "dùng" — vẫn tính phủ định vì nghiêng về an toàn).
# Không đưa vào: "cam" (màu cam), "cho", "cha", "hong" (màu hồng) — trùng chữ thường gặp trong lời yêu cầu màu.
_PHU_DINH = {"không", "khong", "ko", "k", "kg", "hông", "khỏi", "khoi", "đừng", "dung", "chẳng", "chang", "chả",
             "chớ", "chưa", "chua", "miễn", "mien", "cấm"}
# cụm có chữ phủ định nhưng KHÔNG mang nghĩa phủ định — gỡ trước khi xét ("không chỉ cắt còn chỉnh màu", "chẳng hạn tone ấm")
_KHONG_PHAI_PHU_DINH = re.compile(
    r"(?<!\w)(không chỉ|không những|chẳng những|chẳng hạn|không gian|miễn là|khong chi|khong nhung|chang han|khong gian|mien la)(?!\w)")
# "thôi" chỉ phủ định khi đứng sau "thì/là" ("chỉnh màu thì thôi") — "chỉnh màu nhẹ thôi" là KHẲNG ĐỊNH
_THOI_PHU_DINH = re.compile(r"(?<!\w)(thì|là|thi|la)\s+(thôi|thoi)(?!\w)")
# "bỏ" chỉ phủ định khi đứng NGAY trước cụm chỉnh màu ("bỏ chỉnh màu", "bỏ LUT") — "bỏ đoạn thừa" không liên quan màu
_BO_TRUOC = re.compile(r"(?<!\w)(bỏ|bo)\s+(qua\s+|luôn\s+|phần\s+|hẳn\s+|đi\s+)*$")
_VE_CAU = re.compile(r"[,.;!?\n]|\s(?:nhưng|nhung|mà|ma|tuy nhiên|tuy nhien)\s")
# vế ngay sau CHỈ gồm lời phủ định + từ đệm ("khỏi nhé", "thì không cần đâu", "thì thôi") → phủ định vế trước;
# vế có việc khác ("không cắt lặng") thì không đụng tới vế trước
_DEM_PHU_DINH = {"cần", "can", "phải", "phai", "đâu", "dau", "nhé", "nhe", "nha", "nhá", "thì", "thi", "là", "la", "đi", "ạ", "a",
                 "anh", "em", "chị", "mình", "luôn", "nữa", "nua", "thôi", "thoi", "đó", "hết", "het", "có", "co", "làm", "lam",
                 "được", "duoc", "vậy", "vay", "cái", "đấy", "nhỉ", "hẳn", "đã", "da", "ấy", "này",
                 # vòng 3: vế sau kiểu "giữ nguyên đi", "giữ màu gốc nhé" (cụm giữ/để nguyên đã được gỡ trước khi so)
                 "nguyên", "nguyen", "gốc", "goc", "màu", "mau", "tone", "tông", "tong", "cũ", "như", "nhu", "vốn", "sau"}
# 1.2.23 (D-11 vòng 3): cụm phủ định KHÔNG chứa chữ "không": GIỮ màu ("giữ nguyên tông màu", "giữ tone màu gốc", "để nguyên"),
# HOÃN ("chỉnh màu thì để sau", "tính sau"), hỏi vặn ("chỉnh màu làm gì") → vế đó không mở quyền chỉnh màu
_CUM_PHU_DINH = re.compile(r"(?<!\w)(giữ|giu|để nguyên|de nguyen|để vậy|để sau|de sau|tính sau|tinh sau|lúc khác|làm gì|lam gi)(?!\w)")
# cụm màu/tông nói về THỨ KHÁC video (chữ, phụ đề, giọng, logo…) — "đổi màu chữ", "tông giọng", "chỉnh màu sub" không phải màu video
_DOI_TUONG = (r"(chữ|chu|phụ đề|phu de|sub|subs|subtitle|caption|captions|text|title|tiêu đề|tieu de|giọng|giong|tiếng|tieng|"
              r"logo|viền|vien|icon|sticker|nút|nut|font|phông|emoji|khung chữ|nền chữ|hiệu ứng chữ)")
_DOI_TUONG_SAU = re.compile(r"^\s*((của|cho|ở|trên|cua|o|tren|các|cac|phần|phan)\s+)?" + _DOI_TUONG + r"(?!\w)")
_DOI_TUONG_TRUOC = re.compile(r"(?<!\w)" + _DOI_TUONG + r"\s*$")
# "sáng" trong "sáng tạo", "sáng sủa" (lời khen nội dung) không phải độ sáng hình
_SANG_KHAC = re.compile(r"^\s*(tạo|tao|kiến|kien|suốt|sủa)(?!\w)")


def _co_phu_dinh(ve):
    """vế câu có lời phủ định nào không (bất kể vị trí) — đã gỡ các cụm mang chữ phủ định mà không phủ định"""
    t = _KHONG_PHAI_PHU_DINH.sub(" ", ve)
    return bool(_THOI_PHU_DINH.search(t)) or bool(_CUM_PHU_DINH.search(t)) or any(w in _PHU_DINH for w in re.findall(r"\w+", t))


def _bi_phu_dinh(ve, dau):
    """cụm chỉnh màu bắt đầu ở `dau` trong vế `ve` có bị phủ định không: vế có lời phủ định ở bất kỳ đâu, hoặc "bỏ" ngay trước cụm"""
    return _co_phu_dinh(ve) or bool(_BO_TRUOC.search(ve[:dau]))


def _noi_ve_mau_video(ve, m):
    """cụm khớp _CHINH_MAU có thật nói về màu VIDEO không: không đi với chữ/phụ đề/giọng/logo…, "sáng" không phải "sáng tạo" """
    sau, truoc = ve[m.end():], ve[:m.start()]
    if _DOI_TUONG_SAU.search(sau) or _DOI_TUONG_TRUOC.search(truoc):
        return False
    if re.search(r"(sáng|sang)$", m.group(0)) and _SANG_KHAC.search(sau):
        return False
    return True


def chinh_mau_tu_loi(loi):
    """LUẬT CỨNG giữ màu gốc: chỉ chỉnh màu khi người dùng YÊU CẦU RÕ ("chỉnh màu", "màu điện ảnh", "tone ấm", "grade"…).
    Vế câu có lời phủ định ở bất kỳ đâu ("không cần phải chỉnh màu", "anh không thích chỉnh màu", "chỉnh màu thì khỏi",
    "chưa cần chỉnh màu"), lời GIỮ/HOÃN ("giữ nguyên tông màu", "chỉnh màu thì để sau", "chỉnh màu làm gì"), màu/tông của THỨ KHÁC video
    ("đổi màu chữ", "tông giọng", "chỉnh màu sub"), "sáng tạo", hoặc câu không nói về màu → False. Nhận cả NFC lẫn NFD (macOS).
    Đây là đoán NGHIÊNG VỀ AN TOÀN; AI hiểu lời mà thấy người dùng muốn chỉnh màu → mở phiếu với --chinh-mau (cờ tường minh, thắng đoán)."""
    if not loi:
        return False
    s = " ".join(unicodedata.normalize("NFC", str(loi)).lower().split())
    ds_ve = [" ".join(v.split()) for v in _VE_CAU.split(f" {s} ")]
    ds_ve = [v for v in ds_ve if v]
    for i, ve in enumerate(ds_ve):
        if not any(_noi_ve_mau_video(ve, m) and not _bi_phu_dinh(ve, m.start()) for m in _CHINH_MAU.finditer(ve)):
            continue
        sau = ds_ve[i + 1] if i + 1 < len(ds_ve) else ""
        tu_sau = re.findall(r"\w+", _CUM_PHU_DINH.sub(" ", sau))
        if _co_phu_dinh(sau) and all(w in _PHU_DINH or w in _DEM_PHU_DINH for w in tu_sau):
            continue                                   # "chỉnh màu, khỏi nhé" / "chỉnh màu ấm, thì không cần đâu"
        return True
    return False


# 1.2.23 (D-12): chỉ lời nói RÕ 4K / độ phân giải gốc mới bật xuat_4k ("nguyên bản lời nói", "chất lượng" trần không còn khớp);
# và máy không phóng nguồn ≤ 1080 lên 2160 (vật lý: không nét hơn, dựng chậm gấp nhiều lần, tệp rất to, máy RAM 8 GB dễ tràn).
_4K_RO = re.compile(r"(?<!\w)(4k|2160p?|uhd|ultra\s*hd)(?!\w)", re.I)
_GOC_RO = re.compile(r"chất lượng (gốc|như gốc|nguyên bản|bằng (video|file|bản) gốc)|độ phân giải (gốc|như gốc|nguyên bản)"
                     r"|(giữ|xuất)( nguyên| đúng)? (độ phân giải|chất lượng)( gốc| như gốc)?(?!\w)|bằng (với )?(video|file|bản) gốc"
                     r"|chat luong goc|do phan giai goc", re.I)
_FPS_RO = re.compile(r"(?<!\w)(50|60) ?fps(?!\w)|giữ (nguyên )?(fps|khung hình)|giu (nguyen )?fps", re.I)


def _canh_ngan_nguon(ds):
    """cạnh ngắn LỚN NHẤT của các video chính (khổ hiển thị) — đo bằng ffprobe; không đo được → None"""
    lon = None
    for v in ds:
        try:                                                # 1.2.23 (T2-13): ffprobe có hạn, không ném lỗi — None kèm lý do C.ly_do_ffprobe
            i = C.ffprobe(v)
            ly = None if i else (C.ly_do_ffprobe(v) or "ffprobe không đọc được")
        except Exception as e:                              # phòng thủ (hàm thay thế / bản cũ còn ném)
            i, ly = None, (str(e).strip().splitlines()[-1][:120] if str(e).strip() else type(e).__name__)
        if not i:
            print(f"  ! không đo được khổ {os.path.basename(v)} ({ly})")
            return None
        try:
            w, h = int(i.get("w") or 0), int(i.get("h") or 0)
        except (TypeError, ValueError):
            w = h = 0
        if w and h:
            lon = max(lon or 0, min(w, h))
    return lon


def xuat_4k_tu_loi(co_4k, yc, ds_video):
    """→ (xuat_4k, giu_fps, ghi chú|None). co_4k = cờ --4k (AI/người dùng yêu cầu tường minh)."""
    s = " ".join(unicodedata.normalize("NFC", yc or "").lower().split())
    goc = bool(_GOC_RO.search(s))
    muon = bool(co_4k) or bool(_4K_RO.search(s)) or goc
    giu_fps = bool(_FPS_RO.search(s)) or goc
    if not muon:
        return False, giu_fps, None
    canh = _canh_ngan_nguon(ds_video)
    if canh is not None and canh <= 1080:
        return False, giu_fps, (f"nguồn chỉ {canh}p — giữ đúng cỡ nguồn, KHÔNG phóng lên 4K "
                                "(phóng không nét hơn, dựng chậm gấp nhiều lần, tệp rất to)")
    return True, giu_fps, None


# 1.2.23 (F-15): ngôn ngữ nhận lời. Anh quyết: MẶC ĐỊNH tiếng Việt; ngôn ngữ khác chỉ khi người dùng yêu cầu (AI truyền --ngon-ngu).
# Mã ISO 639-1/639-2 Whisper hiểu (vi, en, ja, ko, zh, yue, haw…) hoặc "auto" (Whisper tự nhận rồi ghi ngôn ngữ đã nhận vào loi.json).
_MA_NGON_NGU = re.compile(r"^[a-z]{2,3}$")


def chuan_ngon_ngu(x):
    """--ngon-ngu → mã chữ thường | "auto"; bỏ trống → "vi". Sai dạng → ValueError (câu rõ, không đoán)."""
    s = unicodedata.normalize("NFC", str(x or "")).strip().lower()
    if not s:
        return "vi"
    if s == "auto" or _MA_NGON_NGU.match(s):
        return s
    raise ValueError(f"--ngon-ngu `{x}` không hợp lệ: ghi mã ngôn ngữ 2–3 chữ cái (vi, en, ja, ko, zh, fr…) hoặc auto")


def _tim_goi(lenh):
    sys.path.insert(0, V3)
    try:
        from phong_cach import ap
        return ap.tim(lenh)
    finally:
        sys.path.remove(V3)


# ───────── lệnh
def lenh_bat_dau(a):
    tt = {"video": [os.path.abspath(v) for v in a.video], "goi": None, "yeu_cau": a.yeu_cau, "muc_dich": a.muc_dich,
          "nen_tang": a.nen_tang, "can_duyet": bool(a.can_duyet),
          "mau_video": os.path.abspath(a.mau) if a.mau else None,
          "mau_muc": (a.mau_muc or "lay_y") if a.mau else None,     # 1.2.22: mức giống mẫu NGƯỜI DÙNG chọn — chỉ cho việc này
          # chỉ chỉnh màu khi người dùng yêu cầu hoặc CHỌN phong cách cho video này (video mẫu KHÔNG tính)
          "cho_chinh_mau": bool(a.chinh_mau) or bool(a.goi) or chinh_mau_tu_loi(a.yeu_cau),
          "phu": [os.path.abspath(v) for v in (a.phu or [])], "quy_trinh": "nhanh"}
    try:
        tt["ngon_ngu"] = chuan_ngon_ngu(getattr(a, "ngon_ngu", None))     # 1.2.23 (F-15): mặc định vi; khác khi người dùng yêu cầu
    except ValueError as ex:
        Q.chan(str(ex))
    if a.nhin:
        tt["nhin"] = a.nhin                       # mức nhìn khung cho AI (lõi 1.3 doc/khung.py); bỏ = hồ sơ kênh / cấu hình / vua
    # 1.4.0: tên thư mục / tệp lưu bằng dấu tổ hợp (NFD) mà đường nhận vào đã là dấu liền (NFC) → dò tên thật trên đĩa
    def _that(v):
        t = C.duong_co_that(v)
        if not t:
            Q.chan(f"không thấy tệp {v}")
        return t
    tt["video"] = [_that(v) for v in tt["video"]]
    tt["phu"] = [_that(v) for v in tt["phu"]]
    if tt["mau_video"]:
        tt["mau_video"] = _that(tt["mau_video"])
    if a.goi:
        g = _tim_goi(a.goi)
        if not g:
            Q.chan(f"không có phong cách `{a.goi}` — xem: python v2/st.py phong-cach ds")
        tt["goi"] = g
    tt["xuat_4k"], tt["giu_fps"], ghi_4k = xuat_4k_tu_loi(a.xuat_4k, a.yeu_cau or "", tt["video"])     # 1.2.23 (D-12)
    if ghi_4k:
        print(f"  · xuất: {ghi_4k}")
    Q.mo(a.ten, a.ho_so, a.thu_muc, tt, de=a.de)
    lenh_nap(a)
    print("▶ Chạy tiếp `python v2/st.py nhanh doc` (máy đọc hết + in bản tóm tắt cho AI)")


def lenh_nap(a=None):
    ph = Q.doc_phieu()
    t0 = time.time()
    C.ghi(os.path.join(ph["du_an"], "01-ho-so.json"), {"ho_so": ph["ho_so"], "loi": "1.3", "yeu_cau": (ph.get("thong_tin") or {}).get("yeu_cau")})
    Q.danh_dau("0.2", "01-ho-so.json", "st.py nap (1.3)", time.time() - t0)


def lenh_nhanh(a):
    lenh_ = [os.path.join(V3, "cau_noi.py"), a.viec]
    if a.viec == "giao" and a.bia:
        lenh_ += ["--bia", str(a.bia)]
    if a.viec == "mau" and getattr(a, "id", None):
        lenh_ += ["--id", a.id]
    if a.viec == "mat-na" and a.luc:
        lenh_ += ["--luc", a.luc]
    if a.viec == "khung":
        for co, gt in (("--tu", a.tu), ("--den", a.den), ("--fps", a.fps), ("--nguon", getattr(a, "nguon", None))):
            if gt is not None:
                lenh_ += [co, str(gt)]
        if a.o_lon:
            lenh_ += ["--o-lon"]
    if a.viec == "broll":
        lenh_ += list(getattr(a, "duong", None) or [])
    _v3(*lenh_)


def lenh_cho(a):
    """chờ CHẶN tới khi file log có chữ đích (mặc định XONG) hoặc có lỗi — tối đa a.toi_da giây (≤ 590)"""
    t0 = time.time()
    het = min(float(a.toi_da or 590), 590)
    while time.time() - t0 < het:
        try:
            s = open(a.file, encoding="utf-8", errors="replace").read() if os.path.exists(a.file) else ""
        except OSError:
            s = ""
        if a.chu in s or any(x in s for x in ("Traceback", "CHẶN", "Lỗi:")):
            break
        if not os.path.exists(a.file) and time.time() - t0 > 30:
            print(f"✗ CHƯA CÓ LOG sau 30s — lệnh nền không chạy (thư mục {os.path.dirname(a.file)} có tồn tại không?)"); return
        time.sleep(5)
    s = open(a.file, encoding="utf-8", errors="replace").read() if os.path.exists(a.file) else "(chưa có log)"
    xong = a.chu in s
    print(("✓ XONG" if xong else ("✗ CÓ LỖI" if "Traceback" in s else "… CHƯA XONG — gọi lại `st.py cho` để chờ tiếp"))
          + f" sau {time.time() - t0:.0f}s")
    for dong in s.strip().splitlines()[-8:]:
        print(dong)


def lenh_capcut(a):
    from xuat import capcut as CC
    d = a.du_an or Q.doc_phieu()["du_an"]
    CC.gan_job_tien_trinh()                    # 1.2.23 (D-17): st.py bị giết (Studio hết giờ / tắt) → vẽ sprite + ffmpeg con chết theo
    CC.xuat(d, a.ten, do_hoa=not a.khong_do_hoa)          # 1.2.23 (D-13): --khong-do-hoa trước bị bỏ qua


def lenh_gop_y(a):
    """góp ý của người dùng → diff trên Style Spec của hồ sơ (v3/hoc/gop_y.py)"""
    ph = Q.doc_phieu(bat_buoc=False)
    hs = a.ho_so or (ph or {}).get("ho_so") or os.environ.get("HO_SO")
    if not hs:
        Q.chan("gop-y cần hồ sơ: --ho-so <hs> (hoặc có phiếu đang mở)")
    if a.hoan_tac:
        _v3(os.path.join(V3, "hoc", "gop_y.py"), "hoan-tac", hs)
    if a.khong is not None or not a.noi_dung:
        print("  Không có góp ý — giữ nguyên hồ sơ."); return
    _v3(os.path.join(V3, "hoc", "gop_y.py"), "ap", hs, a.noi_dung, *(["--thu"] if a.thu else []))


def lenh_phong_cach(a):
    lenh_ = [os.path.join(V3, "phong_cach", "ap.py"), a.viec or "ds"]
    if a.goi_ten:
        lenh_.append(a.goi_ten)
    _v3(*lenh_)


def lenh_kho(a):
    _v3(os.path.join(V3, "kho", "tim.py"), *(a.con or []))


def lenh_tiep(a):
    """1.2.21 (1j): nối đúng bước theo viec.json["buoc_xong"] của lõi 1.3 (doc → tron → giao); tiến trình nền còn chạy thì bảo chờ"""
    ph = Q.doc_phieu()
    if ph.get("dong"):
        print("Phiếu đã giao xong."); return
    d = ph.get("du_an") or ""
    try:
        v = json.load(open(os.path.join(d, "viec.json"), encoding="utf-8"))
    except Exception:
        v = {}
    bx = set((v or {}).get("buoc_xong") or [])
    cu_1220 = "buoc_xong" not in (v or {})                 # R4a: dự án 1.2.20 chưa có buoc_xong → suy từ .v3-<bước>.json trang_thai=xong
    for buoc in ("doc", "tron"):                           # tiến trình nền đang chạy / bị ngắt dở
        try:
            st = json.load(open(os.path.join(d, f".v3-{buoc}.json"), encoding="utf-8"))
        except Exception:
            st = {}
        if st.get("trang_thai") == "chay":
            print(f"Bước `{buoc}` đang chạy nền → chạy lại `python v2/st.py nhanh {buoc}` để chờ tiếp (máy không làm lại từ đầu)."); return
        if st.get("trang_thai") == "loi" and st.get("loai") == "cho":      # 1.2.23 (T2-05): dừng vì CHỜ LƯỢT MÁY NẶNG — việc KHÔNG hỏng
            print(f"Bước `{buoc}` đang CHỜ LƯỢT MÁY NẶNG (máy bận dựng video khác, việc KHÔNG hỏng) → chạy lại "
                  f"`python v2/st.py nhanh {buoc}` để xếp hàng tiếp (chỗ xếp hàng vẫn giữ)."); return
        if cu_1220 and st.get("trang_thai") == "xong":
            bx.add(buoc)
    if "giao" in bx:
        print("Đã giao. Sửa thêm: sửa cong-thuc.json → nhanh tron → nhanh giao."); return
    if "tron" in bx and os.path.isfile(os.path.join(d, "dung", "thanh-pham.mp4")):
        phan, l = 2, "mở dung/xem-lai.jpg + bìa → sửa công thức + `python v2/st.py nhanh tron`, hoặc `python v2/st.py nhanh giao --bia <n>`"
    elif "doc" in bx and os.path.isfile(os.path.join(d, "doc", "tom-tat.md")):
        phan, l = 1, ("sửa cong-thuc.json rồi `python v2/st.py nhanh tron` (lần trước dừng giữa chừng — proxy/lời/base/khúc đã có sẽ dùng lại)"
                      if os.path.isfile(os.path.join(d, "cong-thuc.json")) else "viết cong-thuc.json theo từ điển công cụ → `python v2/st.py nhanh tron`")
    else:
        phan, l = 0, "python v2/st.py nhanh doc" + (" (lần trước dừng giữa chừng — proxy/lời đã có sẽ dùng lại)" if os.path.isdir(os.path.join(d, "cache")) else "")
    print(f"Phần {phan + 1}/3 · {B.PHAN[phan][0]}" + (f" · đã xong: {', '.join(sorted(bx))}" if bx else ""))
    print(f"  → {l}")


def main():
    ap = argparse.ArgumentParser(prog="st.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="lenh")
    p = sp.add_parser("bat-dau"); p.add_argument("ten"); p.add_argument("--video", nargs="+", required=True)
    p.add_argument("--ho-so", required=True); p.add_argument("--goi"); p.add_argument("--yeu-cau"); p.add_argument("--muc-dich")
    p.add_argument("--nen-tang"); p.add_argument("--thu-muc"); p.add_argument("--de", action="store_true")
    p.add_argument("--can-duyet", action="store_true", help="người dùng muốn xem/duyệt trước khi dựng")
    p.add_argument("--mau", help="video MẪU để học cách làm (bố cục, chữ, đồ hoạ, nhịp) — KHÔNG đổi màu video")
    p.add_argument("--mau-muc", choices=["sat", "lay_y", "tham_khao"], help="mức giống mẫu người dùng chọn: sat = sát mẫu · lay_y = lấy ý · tham_khao = chỉ tham khảo")
    p.add_argument("--nhanh", action="store_true", help=argparse.SUPPRESS)          # tương thích lời dặn cũ
    p.add_argument("--loi-co-san", help=argparse.SUPPRESS)
    p.add_argument("--chinh-mau", action="store_true", help="người dùng YÊU CẦU chỉnh màu (mặc định giữ 100%% màu gốc)")
    p.add_argument("--4k", dest="xuat_4k", action="store_true", help="người dùng YÊU CẦU xuất 4K")
    p.add_argument("--phu", nargs="*", default=[], help="video PHỦ (B-roll, quay màn hình) — đặt lên video chính, không nối tiếp")
    p.add_argument("--nhin", choices=["thua", "vua", "day"], help="mức nhìn khung cho AI (bỏ = theo hồ sơ kênh / cấu hình)")
    p.add_argument("--ngon-ngu", default="vi", help="ngôn ngữ lời nói trong video: vi (mặc định), en, ja, ko, zh… hoặc auto (máy tự nhận) — "
                                                     "chỉ đổi khi người dùng yêu cầu ngôn ngữ khác")
    p = sp.add_parser("nhanh"); p.add_argument("viec", choices=["doc", "tron", "giao", "mat-na", "khung", "mau", "broll", "huy-buoc"])
    p.add_argument("duong", nargs="*", help="(broll) tệp video / thư mục B-roll")
    p.add_argument("--nguon", default=None, help="(khung) chỉ số hoặc đường dẫn B-roll")
    p.add_argument("--bia", default=None, help="(giao) số bìa chính 1|2|3")
    p.add_argument("--luc", default=None, help="(mat-na) các giây cần xem, cách nhau dấu phẩy")
    p.add_argument("--id", default=None, help="(mau) id mẫu cần xem kỹ")
    p.add_argument("--tu", type=float, default=None, help="(khung) từ giây gốc")
    p.add_argument("--den", type=float, default=None, help="(khung) đến giây gốc")
    p.add_argument("--fps", type=float, default=None, help="(khung) số khung mỗi giây, tới 30 (bỏ = vừa một bảng)")
    p.add_argument("--o-lon", action="store_true", help="(khung) ô lớn hơn")
    p = sp.add_parser("capcut"); p.add_argument("--du-an"); p.add_argument("--ten"); p.add_argument("--khong-do-hoa", action="store_true")
    p = sp.add_parser("cho"); p.add_argument("file"); p.add_argument("--chu", default="XONG"); p.add_argument("--toi-da", type=float, default=590)
    p = sp.add_parser("gop-y"); p.add_argument("noi_dung", nargs="?"); p.add_argument("--khong"); p.add_argument("--ho-so")
    p.add_argument("--hoan-tac", action="store_true"); p.add_argument("--thu", action="store_true")
    p.add_argument("--loai", help=argparse.SUPPRESS); p.add_argument("--khoa", help=argparse.SUPPRESS); p.add_argument("--gia-tri", help=argparse.SUPPRESS)
    p = sp.add_parser("phong-cach"); p.add_argument("viec", nargs="?"); p.add_argument("goi_ten", nargs="?")
    p = sp.add_parser("kho"); p.add_argument("con", nargs=argparse.REMAINDER)
    sp.add_parser("nap"); sp.add_parser("tiep"); sp.add_parser("xem")
    a = ap.parse_args()
    bang = {"bat-dau": lenh_bat_dau, "nap": lenh_nap, "nhanh": lenh_nhanh, "cho": lenh_cho, "capcut": lenh_capcut,
            "gop-y": lenh_gop_y, "phong-cach": lenh_phong_cach, "kho": lenh_kho, "tiep": lenh_tiep, "xem": lambda a: Q.trang_thai()}
    if a.lenh not in bang:
        ap.print_help(); return
    try:
        bang[a.lenh](a)
    except Q.Chan as e:
        if e.code not in (1, None):
            print(e.code)
        sys.exit(2)


if __name__ == "__main__":
    main()
