# -*- coding: utf-8 -*-
"""CÁC BƯỚC của lõi v3 cho cầu nối (`cau_noi.py`): đọc → cắt → tóm tắt → chuẩn hoá + kiểm → dựng → xem lại + bìa.
    cau_noi.lam_doc:  b_doc, b_cat, b_tom_tat        cau_noi.lam_tron: _chuan_hoa_kiem, b_dung, b_xem_lai
E-17 (1.2.23): đã gỡ đường điều phối cũ chay/sua/tao/b_ai1/b_ai2/b_giao/b_hoc/_bao_cao/b_bang_khung_day/b_kiem_ky_thuat
(không còn ai gọi; `claude -p` với acceptEdits + Bash không giới hạn, b_hoc ghi đè style-spec.json của hồ sơ) và nhánh alpha `tach_nen_som`
(không ai đặt — cầu nối tự tách người theo lời ở _tach_nguoi_som). Chạy tay `python v3/quy_trinh.py` chỉ in hướng dẫn.
E-17 (đợt 2, sua3-1): gỡ nốt b_chuan_hoa (+ _ghi_cho_ai/_go_cho_ai, import ai.dong_co) — Studio đi cau_noi → _chuan_hoa_kiem; b_chuan_hoa
chỉ còn bộ thử gọi (v3/kiem_thu không vào gói) và gọi dong_co.luot_1 (`claude -p` acceptEdits + Bash) đã gỡ ở ai/dong_co.py.
Mô-đun của người khác (doc/, dung/, bia/, kho/) import trong try/except — thiếu thì báo "mô-đun X chưa sẵn sàng".
"""
import importlib, os, shutil, sys, types
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import chung
from ai import cong_thuc
from nao import kiem as nao_kiem


def _mo_dun(ten):
    """import 'doc.proxy' … → module | None"""
    try:
        return importlib.import_module(ten)
    except Exception as ex:
        return None


def _can(ten):
    m = _mo_dun(ten)
    if m is None:
        raise RuntimeError(f"mô-đun {ten} chưa sẵn sàng")
    return m


class _Ctx:
    """ngữ cảnh đơn giản cho bia.ve / lớp py: W,H,fps, font(vai), mau, ke_hoach, mat(t)"""

    def __init__(self, du_an, kh):
        self.du_an, self.ke_hoach = du_an, kh
        self.W, self.H = kh.get("khung") or [1080, 1920]
        self.khung = (self.W, self.H)
        self.fps = kh.get("fps", 30)
        self.mau = kh.get("phong_cach") or {}
        self.phong_cach = self.mau
        self._font = kh.get("font") or {}
        self.nguon = kh.get("nguon") or []
        self.cat = kh.get("cat") or []
        self.mat_json = chung.doc_json(os.path.join(du_an, "doc", "mat.json")) or {}
        self.nguon_json = chung.doc_json(os.path.join(du_an, "doc", "nguon.json")) or {}
        self.quyet_dinh = kh.get("quyet_dinh") or {}          # 1.2.21: lớp/bìa đọc quyết định kênh

    def font(self, vai):
        if vai in self._font and self._font[vai]:
            return self._font[vai]
        gt = cong_thuc.GiaiTaiNguyen(self.du_an, self.mau, {}, [], [], [])
        return gt.font(vai, "ctx", vai if vai in cong_thuc.VAI_FONT else "nhan")

    def mat(self, t):
        m = nao_kiem.mat_trong_khoang(self.mat_json, self.cat, t, t + 0.2, self.W, self.H)
        return {k: m[k] for k in ("x", "y", "w", "h")} if m else None


# ---------------------------------------------------------------- bước ĐỌC
def ngon_ngu_viec(nn):
    """1.2.23 (F-15): ngôn ngữ của việc (viec.json `ngon_ngu`) → (mã yêu cầu, mã truyền Whisper). Thiếu = "vi" (anh quyết mặc định tiếng
    Việt); "auto" → Whisper tự nhận (truyền None)."""
    s = chung.NFC(str(nn or "")).strip().lower() or "vi"
    return s, (None if s == "auto" else s)


def nhan_loi(loi_m, du_an, am16, ngon_ngu=None, log=None):
    """1.2.23 (F-15): gọi doc.loi.nhan(du_an, am16, ngon_ngu) theo ngôn ngữ của việc.
    - Bộ nhớ đệm lời khoá theo CẢ ngôn ngữ: loi.json của lần trước nhận bằng ngôn ngữ khác (`ngon_ngu_yeu_cau`; tệp cũ ≤ 1.2.22 không có
      khoá = đã ép "vi") → bỏ để nhận lại (nhan() chỉ so băm âm + model).
    - Sau khi nhận: ghi `ngon_ngu_yeu_cau` vào loi.json; `ngon_ngu` = ngôn ngữ đã nhận (doc.loi ghi khi Whisper tự nhận; chưa có thì
      ghi mã đã yêu cầu, "auto" mà doc.loi chưa ghi → null để AI biết là chưa rõ)."""
    yc, truyen = ngon_ngu_viec(ngon_ngu)
    p = os.path.join(du_an, "doc", "loi.json")
    cu = chung.doc_json(p)
    if isinstance(cu, dict) and cu and (cu.get("ngon_ngu_yeu_cau") or "vi") != yc:
        try:
            os.remove(p)
            if log:
                log(du_an, f"lời: loi.json cũ nhận theo `{cu.get('ngon_ngu_yeu_cau') or 'vi'}`, việc này `{yc}` → nhận lại")
        except OSError as ex:
            raise RuntimeError(f"không bỏ được loi.json cũ (ngôn ngữ `{cu.get('ngon_ngu_yeu_cau') or 'vi'}` ≠ `{yc}`): {ex}") from ex
    ra = loi_m.nhan(du_an, am16, truyen)
    p_ra = ra if isinstance(ra, str) and ra else p
    lj = chung.doc_json(p_ra)
    if isinstance(lj, dict):
        doi = lj.get("ngon_ngu_yeu_cau") != yc or "ngon_ngu" not in lj
        lj["ngon_ngu_yeu_cau"] = yc
        lj.setdefault("ngon_ngu", truyen)
        if doi:
            chung.ghi_json(p_ra, lj)
    return ra


def b_doc(du_an, viec, log, bg):
    proxy = _can("doc.proxy")
    nguon = viec.get("nguon") or []
    if not nguon:
        raise RuntimeError("việc không có nguồn video")
    with chung.DoThoiGian(du_an, "proxy"):
        px = proxy.tao(du_an, nguon)
    am16, pr = px.get("am16"), px.get("proxy")
    loi_m, mat_m, khung_m = _mo_dun("doc.loi"), _mo_dun("doc.mat"), _mo_dun("doc.khung")
    kq = {"proxy": px}

    def chay_loi():
        if loi_m is None:
            log(du_an, "mô-đun doc.loi chưa sẵn sàng → loi.json rỗng")
            chung.ghi_json(os.path.join(du_an, "doc", "loi.json"), {"tu": [], "cau": [], "lang": [], "dem": [], "model": "khong"})
            return None
        with chung.DoThoiGian(du_an, "loi"):
            return nhan_loi(loi_m, du_an, am16, viec.get("ngon_ngu"), log)

    def chay_mat():
        if mat_m is None:
            log(du_an, "mô-đun doc.mat chưa sẵn sàng → không có mat.json / bang-khung.jpg")
            return None
        with chung.DoThoiGian(du_an, "mat"):
            return mat_m.quet(du_an, pr)

    def chay_khung():                                 # MẮT tầng 1: đo 100% khung (song song với lời + mặt)
        if khung_m is None:
            log(du_an, "mô-đun doc.khung chưa sẵn sàng → không có khung-so.json")
            return None
        try:
            with chung.DoThoiGian(du_an, "khung (tầng 1)"):
                return khung_m.do(du_an, pr)
        except Exception as ex:
            log(du_an, f"khung tầng 1 lỗi (bỏ qua): {ex}")
            return None

    def chay_broll():                                 # MẮT B-ROLL: video phụ người dùng đưa → bảng khung có giây, cắt cảnh, tiếng, mặt
        phu = [n.get("duong") for n in nguon if isinstance(n, dict) and n.get("vai") == "phu" and n.get("duong")]
        if not phu:
            return None
        try:
            from doc import broll as _BR
            with chung.DoThoiGian(du_an, "b-roll"):
                return _BR.quet(du_an, phu, log=lambda m: log(du_an, m), ten_goc="nguon_phu")
        except Exception as ex:
            log(du_an, f"b-roll lỗi (bỏ qua): {ex}")
            return None

    with ThreadPoolExecutor(max_workers=4) as ex:
        f1, f2, f3, f4 = ex.submit(chay_loi), ex.submit(chay_mat), ex.submit(chay_khung), ex.submit(chay_broll)
        kq["loi"], kq["mat"], kq["khung"], kq["broll"] = f1.result(), f2.result(), f3.result(), f4.result()
    kq["bang_khung"] = b_bang_khung(du_an, viec, log)
    try:                                              # KHUNG ỨNG VIÊN BÌA: máy đo (nét, miệng, mắt, động, lặng) → AI chọn khung_t
        from doc import bia_ung_vien as _BUV
        with chung.DoThoiGian(du_an, "bia-ung-vien"):
            kq["bia_uv"] = _BUV.quet(du_an, pr, log=lambda m: log(du_an, m))
    except Exception as ex:
        log(du_an, f"bìa ứng viên lỗi (bỏ qua): {ex}")
    return kq


def b_bang_khung(du_an, viec, log, muc=None, ten="bang-khung"):
    """MẮT tầng 2: bảng ảnh cho AI, mật độ theo lượng thay đổi (doc/khung.py) → doc/bang-khung.jpg, -2, … ; trả meta (anh, so_khung…).
    Chưa có số đo tầng 1 → giữ bảng 12 khung của doc/mat.py (nếu có)."""
    km = _mo_dun("doc.khung")
    if km is None or not os.path.isfile(os.path.join(du_an, "doc", "khung-so.json")):
        return None
    try:
        with chung.DoThoiGian(du_an, "khung (tầng 2)"):
            return km.bang(du_an, muc=muc, ten=ten)
    except Exception as ex:
        log(du_an, f"khung tầng 2 lỗi (giữ bảng cũ): {ex}")
        return None


def _bang_khung(video, dur, ra, cot=4, hang=2, rong_o=400, t_list=None):
    """ghép n khung (có mốc giây) thành 1 ảnh. Trả đường dẫn hoặc None."""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except Exception:
        return None
    n = cot * hang
    ts = t_list or [dur * (i + 0.5) / n for i in range(n)]
    tam = os.path.join(os.path.dirname(ra), "_khung")
    os.makedirs(tam, exist_ok=True)
    anh = []
    for i, t in enumerate(ts):
        p = os.path.join(tam, f"k{i:02d}.jpg")
        chung.sh([chung.duong("ffmpeg"), "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", video, "-frames:v", "1", "-vf", f"scale={rong_o}:-2", "-q:v", "4", p], timeout=60)
        anh.append((t, p if os.path.isfile(p) else None))
    co = [Image.open(p) for _, p in anh if p]
    if not co:
        return None
    w, h = co[0].size
    tam_anh = Image.new("RGB", (cot * w, hang * (h + 22)), (20, 20, 24))
    dr = ImageDraw.Draw(tam_anh)
    try:
        f = ImageFont.truetype(os.path.join(chung.duong("font_mac_dinh"), "BeVietnamPro-SemiBold.ttf"), 16)   # 1.2.22: font đi kèm có dấu Việt mọi hệ
    except Exception:
        f = ImageFont.load_default()
    for i, (t, p) in enumerate(anh):
        x, y = (i % cot) * w, (i // cot) * (h + 22)
        if p:
            tam_anh.paste(Image.open(p).resize((w, h)), (x, y))
        dr.text((x + 6, y + h + 3), f"{t:.1f}s", font=f, fill=(255, 230, 0))
    tam_anh.save(ra, quality=82)
    shutil.rmtree(tam, ignore_errors=True)
    return ra


# ---------------------------------------------------------------- CẮT, TÓM TẮT
def _cat_kenh(du_an, viec):
    """mục `cat` của quyết định kênh (chỉ ĐỌC): ke-hoach.json (lần chuẩn hoá trước) → viec.json → <hồ sơ>/quyet-dinh.json → {}"""
    for src in (chung.doc_json(os.path.join(du_an, "ke-hoach.json")), viec):
        qd = src.get("quyet_dinh") if isinstance(src, dict) else None
        if isinstance(qd, dict) and isinstance(qd.get("cat"), dict):
            return qd["cat"]
    hs = (viec or {}).get("ho_so") if isinstance(viec, dict) else None
    if hs:
        qd = chung.doc_json(os.path.join(chung.duong("ho_so"), str(hs), "quyet-dinh.json"))
        if isinstance(qd, dict) and isinstance(qd.get("cat"), dict):
            return qd["cat"]
    return {}


def _nhip_cat(du_an, viec):
    """nhịp cắt lặng cho doc.cat.de_xuat — LỰA CHỌN của AI/kênh, máy không có nhịp mặc định:
    cong-thuc.json (cat_tu_dong số lang_toi_da+lang_giu → tên nhip) → quyết định kênh `cat` (số lang_toi_da+lang_giu → tên nhip; kèm
    cat_dem/bo_lap/doan_toi_thieu) → None = CHƯA CHỌN: doc.cat không cắt, chỉ đo (1.2.23 F-13; trước ghi "bảng vua").
    → tên (nhanh|vua|cham) | dict số (doc.cat._tham_so nhận) | None. Cùng dạng với ai/cong_thuc._nhip_so để bước trộn không tính lại thừa."""
    ct = chung.doc_json(os.path.join(du_an, "cong-thuc.json"))
    ct = ct if isinstance(ct, dict) else {}
    ctd = ct.get("cat_tu_dong") if isinstance(ct.get("cat_tu_dong"), dict) else {}
    ten_ai = str(ct.get("nhip") or ctd.get("nhip") or "").lower()
    ten_ai = ten_ai if ten_ai in ("nhanh", "vua", "cham") else None
    kenh = _cat_kenh(du_an, viec)
    try:                                                   # một nguồn sự thật với bước chuẩn hoá (cong_thuc._nhip_so)
        return cong_thuc._nhip_so(ctd, types.SimpleNamespace(tuy=lambda k: kenh if k == "cat" else None), ten_ai)
    except Exception as ex:                                # dạng số sai (chuỗi, âm…) → không đoán: chưa chọn, bước trộn báo AI
        chung.log(du_an, f"nhịp cắt: không đọc được số nhịp ({type(ex).__name__}: {ex}) — chưa cắt, chỉ đo")
        return None


def b_cat(du_an, viec, log, nhip=None):
    with chung.DoThoiGian(du_an, "cat"):
        m = _mo_dun("doc.cat")
        ra = os.path.join(du_an, "doc", "cat-de-xuat.json")
        ng = (chung.doc_json(os.path.join(du_an, "doc", "nguon.json")) or {}).get("chinh") or {}
        nhip = nhip or _nhip_cat(du_an, viec)
        if m is not None:
            try:
                return m.de_xuat(chung.doc_json(os.path.join(du_an, "doc", "loi.json")) or {}, ng.get("am16"), du_an=du_an, nhip=nhip)
            except Exception as ex:
                log(du_an, f"doc.cat lỗi ({ex}) → giữ toàn bộ")
        else:
            log(du_an, "mô-đun doc.cat chưa sẵn sàng → giữ toàn bộ")
        # dự phòng: giữ toàn bộ nguồn chính, bỏ lặng dài > 0.8 s theo loi.json nếu có
        src0 = (viec.get("nguon") or [{}])[0].get("duong")
        info = chung.ffprobe(src0) or {}
        dur = float(info.get("dur") or 0)
        giu, bo = [], []
        loi = chung.doc_json(os.path.join(du_an, "doc", "loi.json")) or {}
        cuoi = 0.0
        for a, b in loi.get("lang") or []:
            if b - a > 0.8 and a > cuoi:
                giu.append({"src": 0, "a": round(cuoi, 3), "b": round(a + 0.25, 3)})
                bo.append({"a": round(a + 0.25, 3), "b": round(b - 0.25, 3), "ly_do": "lang"})
                cuoi = b - 0.25
        if dur > cuoi:
            giu.append({"src": 0, "a": round(cuoi, 3), "b": round(dur, 3)})
        if not giu:
            giu = [{"src": 0, "a": 0.0, "b": round(dur, 3)}]
        chung.ghi_json(ra, {"giu": giu, "bo": bo, "dur_sau": round(cong_thuc.dur_cat(giu), 3)})
        return ra


def b_tom_tat(du_an, viec, log):
    with chung.DoThoiGian(du_an, "tom_tat"):
        m = _mo_dun("doc.tom_tat")
        if m is not None:
            try:
                return m.viet(du_an)
            except Exception as ex:
                log(du_an, f"doc.tom_tat lỗi ({ex}) → tóm tắt dự phòng")
        else:
            log(du_an, "mô-đun doc.tom_tat chưa sẵn sàng → tóm tắt dự phòng")
        return _tom_tat_du_phong(du_an, viec)


def _lenh_tra_kho(loai="<loai>", nghia="<nghĩa>"):
    """1.2.23 (K-12): lệnh tra kho cho AI = Python .venv của Studio + v2/st.py kho (kho.goi_video.lenh_tra_kho — một nguồn sự thật).
    Trước: `python v3/kho/tim.py …` — macOS không có lệnh `python`, Windows `python` là lối tắt Store / Python khác thiếu thư viện."""
    try:
        from kho import goi_video as _GV
        return _GV.lenh_tra_kho(loai, nghia)
    except Exception:                                      # dự phòng (gói kho lỗi nạp): cùng dạng lệnh, Python của tiến trình này
        return f'"{sys.executable}" v2/st.py kho {loai} "{nghia}"'


def _tom_tat_du_phong(du_an, viec):
    loi = chung.doc_json(os.path.join(du_an, "doc", "loi.json")) or {}
    mat = chung.doc_json(os.path.join(du_an, "doc", "mat.json")) or {}
    cat = chung.doc_json(os.path.join(du_an, "doc", "cat-de-xuat.json")) or {}
    giu = cat.get("giu") or [{"src": 0, "a": 0, "b": 0}]
    d = [f"# Tóm tắt (dự phòng) — {viec.get('ten')}", ""]
    d.append("## Nguồn")
    for i, n in enumerate(viec.get("nguon") or []):
        info = chung.ffprobe(n.get("duong"))
        if not info:                                        # T2-13: nói rõ vì sao không đọc được (tệp chỉ trên mây, hết giờ, hỏng…)
            ly = (chung.ly_do_ffprobe(n.get("duong")) if hasattr(chung, "ly_do_ffprobe") else None) or "không đọc được tệp"
            d.append(f"- src {i} ({n.get('vai', 'chinh')}): {os.path.basename(n.get('duong') or '')} — KHÔNG ĐỌC ĐƯỢC: {ly}")
            continue
        d.append(f"- src {i} ({n.get('vai', 'chinh')}): {os.path.basename(n.get('duong') or '')}, {float(info.get('dur') or 0):.1f} s, {info.get('w')}×{info.get('h')}, {'có' if info.get('co_am') else 'không'} tiếng")
    d += ["", f"## Lời theo giây thành phẩm (đề xuất cắt giữ {len(giu)} đoạn, {cat.get('dur_sau', 0)} s)"]
    cau = loi.get("cau") or []
    if cau:
        for c in cau[:120]:
            a = cong_thuc.goc_sang_tp(giu, c["a"]); b = cong_thuc.goc_sang_tp(giu, c["b"])
            if a is None and b is None:
                continue
            d.append(f"- [{(a if a is not None else 0):05.1f}–{(b if b is not None else a):05.1f}] {c.get('txt', '')}")
    else:
        d.append("- (không nhận được lời — video không tiếng hoặc Whisper chưa chạy)")
    tb = mat.get("mat_tb") or {}
    d += ["", "## Mặt"]
    if tb.get("w"):
        d.append(f"- Mặt trung bình: x={tb['x']:.2f} y={tb['y']:.2f} w={tb['w']:.2f} h={tb['h']:.2f} (tâm {tb['x'] + tb['w'] / 2:.2f}, {tb['y'] + tb['h'] / 2:.2f}); có mặt {100 * (mat.get('nguoi_ti_le') or 0):.0f}% thời gian; cằm y≈{tb['y'] + tb['h']:.2f}; đỉnh đầu y≈{tb['y']:.2f}")
        d.append(f"- Vùng trống: trên mặt y<{max(0, tb['y'] - 0.03):.2f}; dưới cằm y {tb['y'] + tb['h'] + 0.03:.2f}–0.78")
    else:
        d.append("- không phát hiện mặt (hoặc mô-đun mat chưa chạy)")
    canh = chung.doc_json(os.path.join(du_an, "doc", "canh.json")) or {}
    if canh.get("canh"):
        d += ["", "## Cảnh"] + [f"- [{c['a']:.1f}–{c['b']:.1f}] {c.get('kieu')} sáng {c.get('sang', 0):.2f}" for c in canh["canh"][:30]]
        if canh.get("mau_chu_dao"):
            d.append("- màu chủ đạo: " + ", ".join(canh["mau_chu_dao"]))
    # E-18 (1.2.23): KHÔNG truy vấn kho bằng chuỗi mang gu của máy (bản cũ in top-5 nhạc/SFX theo câu truy vấn cố định) — chỉ in SỐ LƯỢNG
    # tài nguyên theo loại (dữ liệu);
    # chọn gì, tra nghĩa gì là việc của AI / kênh.
    d += ["", f"## Kho (số tài nguyên theo loại — tự tra theo nghĩa của bạn: `{_lenh_tra_kho()}`)"]
    try:
        from kho import tim
        tl = (tim.thong_ke() or {}).get("theo_loai") or {}
        dem = {k: (len(v) if isinstance(v, (list, tuple, set, dict)) else v) for k, v in tl.items()}
        d.append("- " + (", ".join(f"{k}: {v}" for k, v in dem.items()) if dem else "kho trống"))
    except Exception as ex:
        d.append(f"- (không đọc được kho: {type(ex).__name__}: {str(ex)[:120]} — vẫn ghi nhạc/sfx theo nghĩa, máy tra lúc dựng)")
    p = os.path.join(du_an, "doc", "tom-tat.md")
    with open(p, "w", encoding="utf-8") as f:
        f.write("\n".join(d)[:6000])
    return p


# ---------------------------------------------------------------- AI, CHUẨN HOÁ
def _chuan_hoa_kiem(du_an, ct_path, log):
    kh, loi = cong_thuc.chuan_hoa(du_an, ct_path)
    kq = nao_kiem.kiem(du_an, kh)
    kh = chung.doc_json(os.path.join(du_an, "ke-hoach.json")) or kh
    chan = [l for l in kq["loi"] if not l.get("khong_sua_duoc")]
    log(du_an, f"chuẩn hoá: {len(kh['lop'])} lớp, {kh['dur']}s; kiểm: {len(kq['loi'])} lỗi, {len(kq['may_sua'])} máy sửa, {len(kq['canh_bao'])} cảnh báo")
    return kh, kq, chan


# ---------------------------------------------------------------- DỰNG, XEM LẠI, BÌA
def b_dung(du_an, viec, log, bg=None):
    kh = chung.doc_json(os.path.join(du_an, "ke-hoach.json"))
    if not kh:
        raise RuntimeError("chưa có ke-hoach.json — chạy bước chuan_hoa trước")
    d = _can("dung.dung")
    with chung.DoThoiGian(du_an, "dung"):
        kq = d.dung(du_an, kh)
    video = kq.get("video") if isinstance(kq, dict) else kq
    if not video or not os.path.isfile(video):
        raise RuntimeError("dung.dung không trả video")
    log(du_an, f"dựng xong: {os.path.basename(video)} ({kq.get('giay', '?')}s, cache sprite {kq.get('sprite_cache_hit', 0)})" if isinstance(kq, dict) else f"dựng xong: {video}")
    return video


def _video(du_an):
    for p in (os.path.join(du_an, "dung", "thanh-pham.mp4"),):
        if os.path.isfile(p):
            return p
    return None


def b_xem_lai(du_an, viec, log):
    video = _video(du_an)
    if not video:
        raise RuntimeError("chưa có dung/thanh-pham.mp4 — chạy bước dung trước")
    kh = chung.doc_json(os.path.join(du_an, "ke-hoach.json")) or {}
    with chung.DoThoiGian(du_an, "xem_lai"):
        d = _mo_dun("dung.dung")
        ra = os.path.join(du_an, "dung", "xem-lai.jpg")
        ok = None
        if d is not None and hasattr(d, "xem_lai"):
            try:
                ok = d.xem_lai(video, 8)
            except Exception as ex:
                log(du_an, f"dung.xem_lai lỗi ({ex}) → ghép khung dự phòng")
        if not ok:
            info = chung.ffprobe(video) or {}
            _bang_khung(video, float(info.get("dur") or 1), ra, cot=4, hang=2, rong_o=405)
    with chung.DoThoiGian(du_an, "bia"):
        bia = _ve_bia(du_an, kh, log)
    return {"xem_lai": ra, "bia": bia}


def _ghi_loi_bia(du_an, loi, log):
    """lỗi bìa (thiếu trường / engine lỗi) → kiem.json["loi"] + ["loi_dung"] dạng hợp đồng {"duong","ma","goi_y"} để AI sửa công thức"""
    try:
        p = os.path.join(du_an, "kiem.json")
        d = chung.doc_json(p) or {"loi": [], "may_sua": [], "canh_bao": []}
        d["loi"] = [l for l in d.get("loi") or [] if not (isinstance(l, dict) and l.get("lop") == "bia")] + loi
        d["loi_dung"] = [l for l in d.get("loi_dung") or [] if not (isinstance(l, dict) and l.get("lop") == "bia")] + loi
        chung.ghi_json(p, d)
    except Exception as ex:
        log(du_an, f"ghi lỗi bìa vào kiem.json lỗi: {ex}")
    for l in loi:
        log(du_an, f"bìa: ⛔ {l.get('duong')} [{l.get('ma')}] {l.get('mo_ta') or l.get('goi_y') or ''}")


def _ve_bia(du_an, kh, log):
    """1.2.21: KHÔNG còn bìa mặc định / bìa dự phòng của máy (gu nhà phát hành). AI phải ghi bia.thiet_ke (hoặc bia.phuong_an[]);
    thiếu → lỗi thieu_truong trả AI (kiem.json), trả []. Số bìa = số phương án AI ghi (bia.bia của A3).
    1.2.23 (F-06): AI ghi bỏ bìa (`bia: null` / `bia: {"bo": true}` → ke-hoach.bia.bo) → KHÔNG vẽ, KHÔNG báo thieu_truong, không tách
    người cho bìa; gỡ lỗi bìa cũ trong kiem.json và bìa của lần dựng trước (không giao nhầm bìa cũ)."""
    bia = kh.get("bia") or {}
    if isinstance(bia, dict) and bia.get("bo") is True:
        _ghi_loi_bia(du_an, [], log)                       # chỉ gỡ lỗi bìa cũ (lop == "bia")
        import glob as _glob
        bo = 0
        for p_ in _glob.glob(os.path.join(_glob.escape(os.path.join(du_an, "dung")), "bia-*")):
            try:
                os.remove(p_)
                bo += 1
            except OSError as ex:
                log(du_an, f"bìa: không xoá được bìa cũ {os.path.basename(p_)} ({ex}) — xoá tay trước khi giao")
        log(du_an, "bìa: công thức ghi bỏ bìa — không vẽ bìa" + (f" (gỡ {bo} tệp bìa của lần dựng trước)" if bo else ""))
        return []
    spec = dict(bia)
    pa = [p_ for p_ in (spec.get("phuong_an") or []) if isinstance(p_, dict) and p_.get("thiet_ke")]
    if not spec.get("thiet_ke") and not pa:
        _ghi_loi_bia(du_an, [{"id": "thieu_truong", "lop": "bia", "duong": "bia.phuong_an", "ma": "thieu_truong",
                              "goi_y": "ghi bia.phuong_an: [{khung_t, ten, thiet_ke:{nen, nguoi, chu[], khoi[], hinh[]}}] (≥ 1 phương án) hoặc bia.thiet_ke",
                              "mo_ta": "AI chưa ghi thiết kế bìa — máy không tự bịa bìa mặc định"}], log)
        return []
    m = _mo_dun("bia.bia")
    if m is None:
        _ghi_loi_bia(du_an, [{"id": "bia_loi", "lop": "bia", "duong": "bia", "ma": "khong_biet", "mo_ta": "mô-đun bia.bia chưa sẵn sàng"}], log)
        return []
    try:
        try:                                       # ngữ cảnh của engine (font_file, kho, nguồn đã giải) — giống lúc dựng
            from dung import dung as _dung_mod
            import copy as _copy
            ctx_b = _dung_mod.tao_ctx(du_an, _copy.deepcopy(kh))
        except Exception:
            ctx_b = _Ctx(du_an, kh)
        ds = m.ve(du_an, spec, ctx_b)
        ds = [p for p in (ds or []) if p and os.path.isfile(p)]
        if ds:
            return ds
        _ghi_loi_bia(du_an, [{"id": "bia_loi", "lop": "bia", "duong": "bia.phuong_an", "ma": "khong_biet", "mo_ta": "bia.ve không trả ảnh nào — xem bia-kiem.json"}], log)
    except Exception as ex:
        # R4a (1.2.21): bia.bia ném dung.chu.ThieuTruong (= lop.ThieuTruong, .loi() → dict) chứ KHÔNG phải chung.ThieuTruong (.loi là list)
        # → bắt theo tên lớp + gom cả hai dạng; trước đây rơi xuống "khong_biet", AI không thấy đường trường để sửa
        ds_tt = _thieu_truong_cua(ex)
        if ds_tt:
            _ghi_loi_bia(du_an, [dict(l, id="thieu_truong", lop="bia", ma=l.get("ma") or "thieu_truong") for l in ds_tt], log)
        else:
            _ghi_loi_bia(du_an, [{"id": "bia_loi", "lop": "bia", "duong": "bia", "ma": "khong_biet", "mo_ta": f"bia.ve lỗi: {ex}"}], log)
    return []


def _thieu_truong_cua(ex):
    """ThieuTruong của mọi mô-đun → [{"duong","ma","goi_y"|"mo_ta"}] : chung.ThieuTruong (.loi list) | dung.chu.ThieuTruong (.loi() dict); khác → None"""
    if type(ex).__name__ != "ThieuTruong":
        return None
    l = getattr(ex, "loi", None)
    try:
        l = l() if callable(l) else l
    except Exception:
        l = None
    if isinstance(l, dict):
        l = [l]
    if not isinstance(l, list):
        l = [{"duong": getattr(ex, "duong", str(ex)), "ma": "thieu_truong", "goi_y": getattr(ex, "goi_y", "")}]
    return [x for x in l if isinstance(x, dict)] or None


if __name__ == "__main__":
    print("v3/quy_trinh.py chỉ chứa các BƯỚC cho cầu nối (1.2.23 đã gỡ bộ điều phối cũ `python v3/quy_trinh.py <việc>`).\n"
          "Dùng: python v2/st.py nhanh doc … rồi nhanh tron … (Studio gọi v3/cau_noi.py).")
    sys.exit(2)
