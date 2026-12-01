# -*- coding: utf-8 -*-
"""Chuẩn hoá công thức AI (cong-thuc.json) → ke-hoach.json (đủ trường, giải font/kho, kiểm giây).

chuan_hoa(du_an, cong_thuc) -> (ke_hoach, loi_chan[])
Máy KHÔNG thêm lớp, KHÔNG đổi kiểu hoạt ảnh, KHÔNG đổi màu, KHÔNG có số thẩm mỹ riêng (1.2.21):
mọi trường AI bỏ trống điền theo thứ tự  lớp → bài học/Style Spec đang bật (hoc/ap_spec) → QUYẾT ĐỊNH KÊNH (quyet-dinh.json,
ai/hop_dong.py) → lỗi `thieu_truong` (có `duong` = đường dẫn trường, vd lop[3].kieu_dang.co).
Mọi số máy buộc phải sửa (tràn thời lượng, font thiếu glyph, id kho không có) đều ghi vào ke_hoach["may_sua"].
Kho: nghĩa → top-5 kèm số đo (diem, chu_ky, da_dung, dur) ghi ke_hoach["tra_kho"][i]["ung_vien"], top-1 dùng để dựng bản xem;
kho không có LOẠI đó → một cảnh báo gộp `kho_khong_co_<loai>` (ke_hoach["canh_bao_chuan_hoa"]) thay vì lỗi chặn từng lớp.
"""
import glob, json, os, re, sys, time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import chung
from ai import hop_dong

try:
    from kho import tim as kho_tim          # kho.tim.tim(loai, nghia, n) / kho.tim.lay(id)
    KHO_SAN_SANG = True
    KHO_LOI_NAP = None
except Exception as _ex_kho:                # 1.2.23 (T3-09): giữ LÝ DO nạp mô-đun kho lỗi (thiếu DLL, onnxruntime…) để báo, không bỏ im
    kho_tim = None
    KHO_SAN_SANG = False
    KHO_LOI_NAP = f"{type(_ex_kho).__name__}: {str(_ex_kho)[:200]}"

KIEU_LOP = ("chu", "khoi", "the", "hinh", "video", "duong", "py", "mau", "web")
HOA_TRON = ("normal", "screen", "add", "multiply", "overlay", "soft_light", "lighten", "darken")
ANCHOR = ("tl", "tc", "tr", "ml", "mc", "mr", "bl", "bc", "br")
SO_VOI = ("khung", "mat", "duoi_cam", "tren_dau")
ANIM_KIEU = ("fade", "slide", "pop", "blur", "wipe", "typewriter", "flip", "tilt", "none")
EASE = ("linear", "in", "out", "in_out", "back", "spring", "expo", "step")
TACH = ("none", "tu", "ky_tu", "dong")
VAI_FONT = ("tieu_de", "phu_de", "nhan")
KHO_ID = re.compile(r"^(nhac|sfx|font|nen|icon|lut|video|anh)\.[a-z0-9][a-z0-9_\-]*$")
MAU_RE = re.compile(r"^#([0-9a-fA-F]{3,4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")
# 1.4.2 (L04-5): bộ ký tự tiếng Việt ĐẦY ĐỦ (mọi nguyên âm × 5 dấu thanh, hoa + thường, đ/Đ) — trước chỉ thử 8 ký tự nên font thiếu
# ĩ/ũ/ỷ (Leelawadee, Bahnschrift) vẫn được nhận làm font phụ đề và vẽ «CŨNG» thành «CƯNG»
KY_TU_VIET = "".join(sorted(set("aăâeêioôơuưyAĂÂEÊIOÔƠUƯYđĐ" + "àáảãạằắẳẵặầấẩẫậèéẻẽẹềếểễệìíỉĩịòóỏõọồốổỗộờớởỡợùúủũụừứửữựỳýỷỹỵ"
                                + "àáảãạằắẳẵặầấẩẫậèéẻẽẹềếểễệìíỉĩịòóỏõọồốổỗộờớởỡợùúủũụừứửữựỳýỷỹỵ".upper())))
FONT_MAC_DINH_DIR = chung.duong("font_mac_dinh")
SO_UNG_VIEN_KHO = 5
_FONT_DAU = {}
_FONT_CMAP = {}
_THIEU = object()


def _py_studio():
    """1.2.23 (K-12): đường Python .venv của Studio cho lời dặn AI (macOS không có `python`, Windows hay là lối tắt Microsoft Store)"""
    try:
        from kho.goi_video import python_studio
        return python_studio()
    except Exception:
        app = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        p = os.path.join(app, ".venv", "Scripts", "python.exe") if os.name == "nt" else os.path.join(app, ".venv", "bin", "python")
        return p if os.path.isfile(p) else sys.executable


def _lenh_tra_kho(loai, nghia="…"):
    """K-12: `"<Python venv>" v2/st.py kho <loai> "<nghĩa>"` (chạy trong thư mục app như mọi lệnh dong_co dặn)"""
    try:
        from kho.goi_video import lenh_tra_kho
        return lenh_tra_kho(loai, nghia)
    except Exception:
        return f'"{_py_studio()}" v2/st.py kho {loai} "{nghia}"'
_TAI_FONT = {}                 # 1.2.23 (F-05): khoá tên font → {luc, tep, ly_do} — tải Google Fonts một lần mỗi tên trong tiến trình
HAN_NHO_TAI_FONT = 600         # giây nhớ lần tải THẤT BẠI (mạng có lại thì lần chuẩn hoá sau thử lại)


# ---------------------------------------------------------------- tiện ích chung
def so(x, mac_dinh=None, lo=None, hi=None):
    """float(x); không đổi được → mac_dinh (None = không có số: trường thiếu, máy không bịa). Kẹp [lo, hi] = giới hạn vật lý."""
    try:
        v = float(x)
    except Exception:
        if mac_dinh is None:
            return None
        try:
            v = float(mac_dinh)
        except Exception:
            return None
    if lo is not None:
        v = max(lo, v)
    if hi is not None:
        v = min(hi, v)
    return v


def nguyen(x, mac_dinh=None, lo=None, hi=None):
    v = so(x, mac_dinh, lo, hi)
    return None if v is None else int(round(v))


def mau_chuan(m, mac_dinh=None):
    """'#fff' → '#FFFFFF', '#fffc' → '#FFFFFFCC' (chỉ đổi cách ghi, không đổi màu). Không hợp lệ → mac_dinh."""
    if not isinstance(m, str) or not MAU_RE.match(m.strip()):
        return mac_dinh
    s = m.strip()[1:]
    if len(s) in (3, 4):
        s = "".join(c * 2 for c in s)
    return "#" + s.upper()


def font_du_dau(duong):
    """font có glyph tiếng Việt? (fontTools cmap, cache)"""
    if not duong or not os.path.isfile(duong):
        return False
    if duong in _FONT_DAU:
        return _FONT_DAU[duong]
    ok = False
    try:
        from fontTools.ttLib import TTFont
        f = TTFont(duong, lazy=True, fontNumber=0)
        cmap = f.getBestCmap() or {}
        ok = all(ord(c) in cmap for c in KY_TU_VIET)
        f.close()
    except Exception:
        ok = False
    _FONT_DAU[duong] = ok
    return ok


def font_du_chu(duong, text):
    """font có đủ glyph cho CHỮ NÀY? (chữ tiếng Anh/không dấu không bị ép đổi font; cache cmap theo tệp)"""
    if not duong or not os.path.isfile(duong):
        return False
    can = {c for c in str(text or "") if not c.isspace()}
    if not can:
        return True
    cmap = _FONT_CMAP.get(duong)
    if cmap is None:
        try:
            from fontTools.ttLib import TTFont
            f = TTFont(duong, lazy=True, fontNumber=0)
            cmap = set((f.getBestCmap() or {}).keys())
            f.close()
        except Exception:
            cmap = set()
        _FONT_CMAP[duong] = cmap
    return all(ord(c) in cmap for c in can)


# ---------------------------------------------------------------- thời gian theo cat
def dur_cat(cat):
    return sum(max(0.0, c["b"] - c["a"]) for c in cat)


def goc_sang_tp(cat, t_goc, src=0):
    """giây gốc (của nguồn src) → giây thành phẩm; None nếu bị cắt bỏ."""
    d = 0.0
    for c in cat:
        if c.get("src", 0) == src and c["a"] - 1e-6 <= t_goc <= c["b"] + 1e-6:
            return d + (t_goc - c["a"])
        d += c["b"] - c["a"]
    return None


def tp_sang_goc(cat, t):
    """giây thành phẩm → (src, giây gốc)."""
    d = 0.0
    for c in cat:
        l = c["b"] - c["a"]
        if t <= d + l + 1e-6:
            return c.get("src", 0), c["a"] + max(0.0, t - d)
        d += l
    if cat:
        return cat[-1].get("src", 0), cat[-1]["b"]
    return 0, t


# ---------------------------------------------------------------- QUYẾT ĐỊNH KÊNH — nguồn mặc định duy nhất
def _lay_duong(d, khoa):
    cur = d
    for k in str(khoa).split("."):
        if not isinstance(cur, dict) or k not in cur:
            return _THIEU
        cur = cur[k]
    return cur


class QuyetDinh:
    """đọc quyet_dinh[khoa]; thiếu → ghi nhận thieu_truong (gộp theo khoá quyết định, kèm đường dẫn trường trong công thức)."""

    def __init__(self, qd, du_an="", im=False, may_sua=None):
        self.qd = qd if isinstance(qd, dict) else None
        self.du_an = du_an
        self.ms = may_sua
        self.im = im                   # True = quyết định đang lỗi khuôn → không báo thieu_truong lẻ (đã có lỗi quyet_dinh_sai)
        self.thieu = {}                # khoa → [duong…]
        self._da = set()
        self.rieng = []                # thieu_truong không gắn khoá quyết định (AI bắt buộc ghi)

    def co(self):
        return self.qd is not None

    def lay(self, khoa, duong):
        v = _lay_duong(self.qd or {}, khoa)
        if v is _THIEU:
            if (khoa, duong) not in self._da:
                self._da.add((khoa, duong))
                self.thieu.setdefault(khoa, []).append(duong)
            return None
        return json.loads(json.dumps(v)) if isinstance(v, (dict, list)) else v

    def dien(self, d, k, khoa, duong, khoa_phu=None):
        """d[k] nếu AI ghi (khác None) — không thì quyết định kênh[khoa] (→ [khoa_phu] nếu có, vd bia.chu.co → chu.co)"""
        if isinstance(d, dict) and d.get(k) is not None:
            return d[k]
        return self.lay2(khoa, khoa_phu, f"{duong}.{k}") if khoa_phu else self.lay(khoa, f"{duong}.{k}")

    def tuy(self, khoa):
        """giá trị tuỳ chọn của quyết định (không báo thiếu)"""
        v = _lay_duong(self.qd or {}, khoa)
        return None if v is _THIEU else (json.loads(json.dumps(v)) if isinstance(v, (dict, list)) else v)

    def lay2(self, khoa, khoa_phu, duong):
        """khoa (vd bia.chu.gian) → khoa_phu (vd chu.gian) → thieu_truong ghi theo khoa_phu"""
        v = _lay_duong(self.qd or {}, khoa)
        if v is not _THIEU:
            return json.loads(json.dumps(v)) if isinstance(v, (dict, list)) else v
        return self.lay(khoa_phu, duong)

    def bat_buoc(self, duong, ly_do):
        """trường AI BẮT BUỘC ghi (không có mặc định ở kênh)"""
        if duong not in self._da:
            self._da.add(duong)
            self.rieng.append((duong, ly_do))

    def ket(self, loi):
        if self.im:
            return
        for duong, ly_do in self.rieng:
            loi.append({"id": "thieu_truong", "lop": duong.split(".")[0], "duong": duong, "mo_ta": f"thiếu `{duong}` — {ly_do}"})
        if not self.thieu:
            return
        if self.qd is None:
            loi.insert(0, {"id": "thieu_truong", "lop": "quyet_dinh", "duong": "quyet_dinh", "khong_sua_duoc": False,
                           "mo_ta": f"KÊNH CHƯA CÓ QUYẾT ĐỊNH — Write `{os.path.join(self.du_an, 'quyet-dinh-kenh.json')}` theo khuôn "
                                    f"(`\"{_py_studio()}\" v3/ai/hop_dong.py khuon`) rồi Write lại công thức; "
                                    f"{sum(len(v) for v in self.thieu.values())} trường bỏ trống đang không có mặc định"})
        for khoa, ds in self.thieu.items():
            loi.append({"id": "thieu_truong", "lop": ds[0].split(".")[0], "duong": ds[0], "quyet_dinh": khoa, "so": len(ds), "cung": ds[1:8],
                        "mo_ta": f"thiếu `{ds[0]}`" + (f" (+{len(ds) - 1} chỗ khác)" if len(ds) > 1 else "")
                                 + f" — AI không ghi và quyết định kênh không có `{khoa}`: ghi vào công thức hoặc thêm `{khoa}` vào quyet-dinh-kenh.json"})


# ---------------------------------------------------------------- lớp giải font / kho
class GiaiTaiNguyen:
    def __init__(self, du_an, phong_cach, ho_so, may_sua, loi, tra_kho, Q=None, canh_bao=None):
        self.du_an, self.pc, self.ho_so = du_an, phong_cach or {}, ho_so or {}
        self.may_sua, self.loi, self.tra_kho = may_sua, loi, tra_kho
        self.Q = Q or QuyetDinh(None, du_an, im=True)
        self.canh_bao = canh_bao if canh_bao is not None else []
        self._font_cache = {}
        self._quet = None
        self._co_loai_cache = {}
        self._kho_loi = None                # 1.2.23 (T3-09): lý do kho LỖI (khác "kho không có") — báo một lần, AI không đổi nghĩa vô ích
        self._da_nap_lai = False
        self._da_bao_kho_loi = False
        self.lap_tieng = None               # 1.2.23 (K-17): None | "tranh_lap" | "giu_quen" — chuan_hoa đặt từ công thức → quyết định am.lap_tieng

    # ---- kho
    def _goi_kho(self, ham, *a, bo_neu_cu=(), **k):
        """gọi kho.tim.<ham>; lỗi → nạp lại chỉ mục (kho_tim.nap_lai) MỘT lần rồi thử lại; vẫn lỗi → nhớ lý do (self._kho_loi), trả _THIEU.
        Bản kho cũ không nhận tham số mới: xét bằng CHỮ KÝ hàm (inspect) TRƯỚC khi gọi — bỏ các tham số `bo_neu_cu` rồi gọi; vẫn không khớp
        → kho lỗi. Mọi ngoại lệ BÊN TRONG kho (kể cả TypeError của chỉ mục hỏng: 'NoneType' object is not subscriptable…) = kho lỗi,
        không ném lên người gọi (1.2.22 trả [] và chạy tiếp; vòng 1 của 1.2.23 để TypeError nổ lên chuan_hoa)."""
        import inspect
        f = getattr(kho_tim, ham, None)
        if f is not None:
            try:
                sig = inspect.signature(f)
            except (TypeError, ValueError):                      # hàm không đọc được chữ ký (C/builtin) → gọi thẳng
                sig = None
            if sig is not None:
                try:
                    sig.bind(*a, **k)
                except TypeError as ex_ck:
                    k2 = {x: v for x, v in k.items() if x not in bo_neu_cu}
                    try:
                        sig.bind(*a, **k2)
                        chung.log(self.du_an, f"kho bản cũ: kho.tim.{ham} không nhận {sorted(set(k) - set(k2))} — gọi không có các tham số đó")
                        k = k2
                    except TypeError:
                        self._kho_loi = self._kho_loi or f"kho.tim.{ham} không khớp chữ ký ({ex_ck}) — bộ kho trên máy lệch phiên bản"
                        self._bao_kho_loi()
                        return _THIEU
        for lan in (0, 1):
            try:
                if f is None:
                    raise AttributeError(f"mô-đun kho không có hàm `{ham}`")
                return f(*a, **k)
            except Exception as ex:
                if lan == 0 and not self._da_nap_lai and hasattr(kho_tim, "nap_lai"):
                    self._da_nap_lai = True
                    try:
                        kho_tim.nap_lai()
                        chung.log(self.du_an, f"kho lỗi ({type(ex).__name__}: {ex}) → đã nạp lại chỉ mục kho, thử lại")
                        continue
                    except Exception as ex2:
                        ex = ex2
                self._kho_loi = self._kho_loi or f"{type(ex).__name__}: {str(ex)[:200]}"
                self._bao_kho_loi()
                return _THIEU
        return _THIEU

    def _bao_kho_loi(self, ly_do=None):
        """lỗi CHẶN kho_loi một lần cho cả công thức (khong_sua_duoc: AI không sửa được bằng cách đổi nghĩa/id) + nhật ký"""
        if self._da_bao_kho_loi:
            return
        self._da_bao_kho_loi = True
        ly_do = ly_do or self._kho_loi or KHO_LOI_NAP or "không rõ"
        mo_ta = (f"KHO TÀI NGUYÊN ĐANG LỖI ({ly_do}) — đây KHÔNG phải kho thiếu nhạc/SFX/ảnh: đừng đổi nghĩa hay id. Máy "
                 + ("không nạp được mô-đun kho" if not KHO_SAN_SANG else "đã thử nạp lại chỉ mục mà vẫn lỗi" if self._da_nap_lai
                    else "không gọi được bộ kho trên máy")
                 + f". Cần chạy Bác sĩ máy (hoặc lập lại chỉ mục kho: `\"{_py_studio()}\" v3/kho/lap.py`) rồi chuẩn hoá lại; dựng lúc này video sẽ THIẾU mọi tài nguyên tra từ kho.")
        self.loi.append({"id": "kho_loi", "lop": "kho", "khong_sua_duoc": True, "mo_ta": mo_ta})
        try:
            chung.log(self.du_an, "⛔ " + mo_ta)
        except Exception as ex:
            self.canh_bao.append({"id": "kho_loi_log", "lop": "kho", "thong_tin": True, "mo_ta": f"không ghi được nhật ký lỗi kho: {ex}"})

    def _lay(self, id_):
        if not KHO_SAN_SANG:
            self._bao_kho_loi()
            return None
        r = self._goi_kho("lay", id_)
        return None if r is _THIEU else r

    def _tranh_kenh(self):
        """1.2.22: id tiếng/nhạc kênh này đã dùng ở các video gần đây (kho/lich_su) — tra theo nghĩa né trước, hết ứng viên thì bỏ né.
        1.2.23 (K-17): CHỈ khi kênh/AI chọn am.lap_tieng = "tranh_lap" (trước: máy luôn né → tiếng thương hiệu dùng mọi video bị xoay
        sang tệp khác). Không chọn / "giu_quen" → không né."""
        if getattr(self, "lap_tieng", None) != "tranh_lap":
            return set()
        if getattr(self, "_tk", None) is None:
            self._tk = set()
            try:
                from kho import lich_su as _ls
                hs = (chung.doc_json(os.path.join(self.du_an, "viec.json")) or {}).get("ho_so")
                if hs:
                    self._tk = set(_ls.gan_day(hs, bo=os.path.basename(os.path.abspath(self.du_an))))
            except Exception:
                pass
        return self._tk

    def _tim(self, loai, nghia, n=SO_UNG_VIEN_KHO, tranh=None, dur=None):
        """1.2.23 (T3-09): kho LỖI (chỉ mục hỏng, CLAP/onnxruntime không nạp…) không còn bị nuốt thành [] = "kho không có" —
        _goi_kho nạp lại một lần, vẫn lỗi thì ghi lỗi chặn kho_loi; người gọi xem self._kho_loi để không báo nhầm tai_nguyen_khong_co."""
        if not KHO_SAN_SANG:
            self._bao_kho_loi()
            return []
        if self._kho_loi:
            return []
        k_ = {}
        if str(loai) in ("sfx", "nhac") and getattr(self, "lap_tieng", None) == "giu_quen":
            k_["it_dung_truoc"] = False                  # K-17: kênh giữ tiếng quen → tắt 'ít dùng trước' kể cả khi cấu hình kho bật
        if str(loai) in ("sfx", "nhac") and nghia:
            tk = self._tranh_kenh()
            if tk:
                kq = self._goi_kho("tim", loai=loai, nghia=nghia, n=n, tranh=list(set(tranh or []) | tk), dur=dur,
                                   bo_neu_cu=("tranh", "dur", "it_dung_truoc"), **k_)
                if kq is not _THIEU and kq:
                    return kq
                if self._kho_loi:
                    return []
        kq = self._goi_kho("tim", loai=loai, nghia=nghia, n=n, tranh=list(tranh or []), dur=dur,
                           bo_neu_cu=("tranh", "dur", "it_dung_truoc"), **k_)   # bản kho cũ: chưa có tranh/dur/it_dung_truoc
        return [] if kq is _THIEU else (kq or [])

    def _co_loai(self, loai):
        """kho có mục nào thuộc loại này không (cache) — không có → cảnh báo gộp một lần, không chặn"""
        if loai in self._co_loai_cache:
            return self._co_loai_cache[loai]
        co = False
        if KHO_SAN_SANG:
            for l in str(loai).split(","):
                if self._tim(l.strip(), "", 1):
                    co = True
                    break
        self._co_loai_cache[loai] = co
        if not co and (not KHO_SAN_SANG or self._kho_loi):        # kho LỖI ≠ kho không có loại này → đã có lỗi kho_loi, không báo nhầm
            self._bao_kho_loi()
            return co
        if not co:
            ten = str(loai).replace(",", "_")
            self.canh_bao.append({"id": f"kho_khong_co_{ten}", "lop": "kho", "thong_tin": True,
                                  "mo_ta": f"kho trên máy không có mục loại `{loai}` — mọi chỗ tra loại này bị bỏ qua (không dựng được tài nguyên đó); lập chỉ mục kho hoặc đổi cách làm không cần {loai}"})
        return co

    @staticmethod
    def _ung_vien(kq):
        ra = []
        for m in kq[:SO_UNG_VIEN_KHO]:
            sd = m.get("so_do") or {}
            ra.append({"id": m.get("id"), "diem": m.get("diem"), "diem_td": m.get("diem_td"), "khop": m.get("khop"), "chu_ky": m.get("chu_ky"), "nghe": m.get("nghe"),
                       "da_dung": m.get("da_dung"), "dur": m.get("dur", sd.get("dur")), "ten": m.get("ten")})
        return ra

    def kho(self, gia_tri, loai, lop_id, bat_buoc=True, tranh=None, dur=None):
        """id kho | đường dẫn | nghĩa → đường dẫn file (None nếu không có). Nghĩa → tra top-5 kèm số đo (tra_kho[].ung_vien), dựng bằng top-1.
        Kho không có loại → cảnh báo gộp, không lỗi. Có loại nhưng không khớp nghĩa → lỗi tai_nguyen_khong_co nếu bat_buoc."""
        if gia_tri is None or gia_tri == "":
            return None
        g = str(gia_tri).strip()
        if os.path.isabs(g) and os.path.isfile(g):
            return g
        trong_du_an = os.path.join(self.du_an, g)
        if os.path.isfile(trong_du_an):
            return trong_du_an
        if KHO_ID.match(g):
            m = self._lay(g)
            if m and m.get("duong") and os.path.isfile(m["duong"]):
                return m["duong"]
            if not KHO_SAN_SANG or self._kho_loi:
                self._bao_kho_loi()
                return None
            if not self._co_loai(loai):
                return None
            # id không có → tra theo nghĩa lấy từ tên id (bỏ số), ghi may_sua
            nghia = re.sub(r"[-_]+", " ", g.split(".", 1)[1])
            nghia = re.sub(r"\d+", " ", nghia).strip()
            kq = self._tim(loai, nghia, SO_UNG_VIEN_KHO) if nghia else []
            kq = [m for m in kq if m.get("duong") and os.path.isfile(m["duong"])]
            if kq:
                self.may_sua.append({"lop": lop_id, "sua": "kho", "tu": g, "den": kq[0].get("id"), "mo_ta": f"id `{g}` không có → tra nghĩa “{nghia}” → {kq[0].get('id')}"})
                self.tra_kho.append({"lop": lop_id, "loai": loai, "nghia": nghia, "id": kq[0].get("id"), "duong": kq[0]["duong"], "tu_id": g, "ung_vien": self._ung_vien(kq)})
                return kq[0]["duong"]
            if bat_buoc and not self._kho_loi:
                self.loi.append({"id": "tai_nguyen_khong_co", "lop": lop_id, "mo_ta": f"không có id kho `{g}` ({loai}) và không có gì hợp nghĩa `{nghia}` — ghi id khác hoặc nghĩa khác"})
            return None
        # nghĩa
        if not KHO_SAN_SANG:
            self.tra_kho.append({"lop": lop_id, "loai": loai, "nghia": g, "id": None, "mo_ta": f"mô-đun kho không nạp được ({KHO_LOI_NAP}) — xem lỗi kho_loi", "ung_vien": []})
            self._bao_kho_loi()
            return None
        if not self._co_loai(loai):
            return None
        kq = self._tim(loai, g, SO_UNG_VIEN_KHO, tranh, dur) or (self._tim(loai, g, SO_UNG_VIEN_KHO, None, dur) if (tranh or dur) else [])
        kq = [m for m in kq if m.get("duong") and os.path.isfile(m["duong"])]
        if kq:
            self.tra_kho.append({"lop": lop_id, "loai": loai, "nghia": g, "id": kq[0].get("id"), "duong": kq[0]["duong"], "ung_vien": self._ung_vien(kq)})
            return kq[0]["duong"]
        if self._kho_loi:
            self.tra_kho.append({"lop": lop_id, "loai": loai, "nghia": g, "id": None, "mo_ta": f"kho lỗi ({self._kho_loi}) — chưa tra được", "ung_vien": []})
        elif bat_buoc:
            self.loi.append({"id": "tai_nguyen_khong_co", "lop": lop_id, "mo_ta": f"kho không có {loai} nào hợp nghĩa `{g}` — ghi nghĩa khác hoặc id kho (tra: `{_lenh_tra_kho(loai.split(',')[0])}`)"})
        return None

    # ---- font
    def _quet_font_kho(self):
        """quét ttf/otf trong kho_goc (dự phòng khi kho chưa lập chỉ mục); cache 1 file."""
        if self._quet is not None:
            return self._quet
        p = os.path.join(chung.duong("kho_chi_muc"), "font-quet.json")
        d = chung.doc_json(p)
        goc = chung.duong("kho_goc")
        if d and d.get("goc") == goc and d.get("ds"):
            self._quet = d["ds"]
            return self._quet
        ds = []
        if goc and os.path.isdir(goc):
            for ext in ("ttf", "otf", "TTF", "OTF"):
                ds += glob.glob(os.path.join(goc, "**", "*." + ext), recursive=True)
        ds = sorted(set(ds))[:2000]
        self._quet = [{"duong": f, "ten": os.path.splitext(os.path.basename(f))[0], "du_dau": font_du_dau(f)} for f in ds]
        chung.ghi_json(p, {"goc": goc, "ds": self._quet})
        return self._quet

    @staticmethod
    def _kieu_trong_ten(t):
        """'Montserrat ExtraBold Italic' → (họ 'montserrat', dam 800, nghieng True); không có từ kiểu → (họ, None, None)"""
        t_ = chung.khong_dau(str(t)).lower()
        bang = (("thin", 100), ("hairline", 100), ("extralight", 200), ("ultralight", 200), ("light", 300), ("regular", 400), ("book", 400), ("normal", 400),
                ("medium", 500), ("semibold", 600), ("demibold", 600), ("extrabold", 800), ("ultrabold", 800), ("black", 900), ("heavy", 900), ("bold", 700))
        dam = None
        for tu, d_ in bang:
            if re.search(r"\b" + tu + r"\b", t_.replace("-", " ").replace("_", " ")):
                dam = d_; break
        m_ = re.search(r"\b([1-9]00)\b", t_)
        if m_:
            dam = int(m_.group(1))
        ngh = True if re.search(r"\bitalic\b|\boblique\b", t_) else None
        ho = re.sub(r"\b(thin|hairline|extra ?light|ultra ?light|light|regular|book|normal|medium|semi ?bold|demi ?bold|extra ?bold|ultra ?bold|black|heavy|bold|italic|oblique|[1-9]00)\b", " ", t_)
        return chung.slug(ho), dam, ngh

    @staticmethod
    def _chon_font(kq, t, dam, nghieng, du):
        """trong kết quả tra kho: ưu tiên đúng HỌ, rồi đúng nghiêng, rồi gần độ đậm AI ghi (font biến thiên = mọi độ đậm), rồi đủ ký tự
        — đối sánh theo TÊN AI ghi, không có gu đậm/mảnh của máy"""
        ho_q, dam_t, ngh_t = GiaiTaiNguyen._kieu_trong_ten(t)
        ho_q = GiaiTaiNguyen._khoa_ten(ho_q)                      # R2: so họ không phân biệt khoảng trắng/gạch ("Be Vietnam Pro" ↔ "BeVietnamPro-Bold")
        dam = dam if dam is not None else dam_t
        nghieng = nghieng if nghieng is not None else ngh_t
        tot = None
        for i, m in enumerate(kq):
            p = m.get("duong")
            if not p or not os.path.isfile(p) or not du(p):
                continue
            sd = m.get("so_do") or {}
            ho_m = GiaiTaiNguyen._khoa_ten(str(sd.get("ho") or m.get("ten") or ""))
            diem = 0.0
            if ho_q and (ho_m.startswith(ho_q) or ho_q in ho_m):
                diem += 10
            elif ho_q:
                continue                                           # R2: KHÔNG đúng họ AI ghi → không chọn (trước lấy tệp đầu bảng BM25 khác họ)
            ng_m = bool(sd.get("nghieng")) or bool(re.search(r"italic|oblique", str(m.get("ten") or ""), re.I))
            if nghieng is not None:
                diem += 4 if ng_m == bool(nghieng) else -4
            elif ng_m:
                diem -= 2
            if dam is not None:
                if sd.get("var") and "wght" in (sd.get("truc") or []):
                    diem += 3
                else:
                    diem += 3 - min(3.0, abs(int(sd.get("dam") or 400) - int(dam)) / 100.0)
            diem -= i * 0.05
            if tot is None or diem > tot[0]:
                tot = (diem, p)
        return tot[1] if tot else None

    def _tim_font_ho(self, t):
        """tra font theo TÊN HỌ: không khử trùng họ (cần đủ mọi độ đậm/nghiêng của cùng họ để chọn đúng tệp)"""
        if not KHO_SAN_SANG:
            self._bao_kho_loi()
            return []
        if self._kho_loi:
            return []
        kq = self._goi_kho("tim", loai="font", nghia=t, n=40, da_dang=False, bo_neu_cu=("da_dang",))   # bản kho cũ: chưa có da_dang
        return [] if kq is _THIEU else (kq or [])

    @staticmethod
    def _khoa_ten(t):
        """'Be Vietnam Pro' / 'BeVietnamPro-Bold' → 'bevietnampro' / 'bevietnamprobold' (so khớp họ không phân biệt khoảng trắng/gạch)"""
        t = re.sub(r"\.(ttf|otf|ttc|woff2?)$", "", str(t or "").strip(), flags=re.I)   # 1.4.2 (L04-6): «Oswald-Var.ttf» → họ Oswald-Var
        return chung.slug(t).replace("-", "")

    def _font_trong_thu_muc_mac_dinh(self, t, du, dam=None):
        """font-mac-dinh/ của app: khớp theo TÊN HỌ AI ghi (không phân biệt khoảng trắng/gạch), chọn độ đậm gần `dam` AI ghi; không có gu đậm/mảnh"""
        kt = self._khoa_ten(t)
        if not kt or not os.path.isdir(FONT_MAC_DINH_DIR):
            return None
        ung = sorted(glob.glob(os.path.join(FONT_MAC_DINH_DIR, "*.[to]tf")) + glob.glob(os.path.join(FONT_MAC_DINH_DIR, "*.[TO]TF")))
        hop = []
        for u in ung:
            ten_u = os.path.splitext(os.path.basename(u))[0]
            if kt in self._khoa_ten(ten_u) and du(u):
                _, d_u, _ = self._kieu_trong_ten(ten_u)
                hop.append((abs((d_u if d_u is not None else 400) - (dam if dam is not None else 400)), ten_u, u))
        if not hop:
            return None
        hop.sort()
        return hop[0][2]

    def _giai_font(self, t, dam, nghieng, du, lop_id):
        """một tên/id/đường dẫn → (đường dẫn|None, lý do|None) — không tự bù font khác"""
        t = str(t or "").strip()
        if not t:
            return None, "không có tên font"
        if os.path.isfile(t):
            return (t, None) if du(t) else (None, f"font `{os.path.basename(t)}` thiếu glyph")
        if re.search(r"[\/]", t) and t.lower().endswith((".ttf", ".otf", ".ttc")):   # 1.4.2: đường dẫn font tuyệt đối mà tệp mất
            return None, f"TỆP FONT KHÔNG CÒN: {t} (ổ ngoài đã rút hoặc thư mục đã dời)"
        if KHO_ID.match(t):
            m = self._lay(t)
            d = m.get("duong") if m else None
            if not d:
                return None, (f"kho lỗi ({self._kho_loi or KHO_LOI_NAP}), không tra được `{t}`" if (self._kho_loi or not KHO_SAN_SANG) else f"không có id font `{t}`")
            if not os.path.isfile(d):                     # 1.4.2 (L04-3): tệp font mất (ổ rút / thư mục dời) — nói ĐÚNG lý do, không phải «thiếu glyph»
                return None, f"TỆP FONT KHÔNG CÒN: `{t}` trỏ tới {d} (ổ ngoài đã rút hoặc thư mục đã dời)"
            return (d, None) if du(d) else (None, f"font `{t}` thiếu glyph tiếng Việt")
        kq = self._tim_font_ho(t)
        d = self._chon_font(kq, t, dam, nghieng, du)
        if not d:
            d = self._font_trong_thu_muc_mac_dinh(t, du, dam)
        if not d:
            kt = self._khoa_ten(t)
            for m in self._quet_font_kho():
                if kt and kt in self._khoa_ten(m["ten"]) and du(m["duong"]):
                    d = m["duong"]; break
        ly_do_mang = None
        if not d and re.fullmatch(r"[A-Za-z][A-Za-z0-9 +\-]{1,40}", t):     # tên họ kiểu Google Fonts → máy tự tải
            tep, ly_do_mang, moi = self._tai_google(t)
            if tep:
                d = self._chon_font(self._tim_font_ho(t), t, dam, nghieng, du)
                if not d:
                    for p_ in tep:
                        if os.path.isfile(p_) and du(p_):
                            d = p_; break
                if d and moi:
                    self.may_sua.append({"lop": lop_id, "sua": "font_tai", "tu": t, "den": d, "mo_ta": f"font `{t}` chưa có trong kho → đã tải Google Fonts ({len(tep)} tệp)"})
        if not d:
            co_ten = any(self._khoa_ten(t) in self._khoa_ten(m.get("ten")) for m in kq)
            return None, (f"font `{t}` có trong kho nhưng thiếu glyph cần" if co_ten else
                          f"không tìm thấy font `{t}` (kho, font-mac-dinh, Google Fonts" + (f": {ly_do_mang}" if ly_do_mang else "") + ")"
                          # T3-09: kho LỖI thì nói rõ — không phải tên font sai, đổi tên vô ích
                          + (f" — KHO ĐANG LỖI ({self._kho_loi or KHO_LOI_NAP}), chưa tra được kho: xem lỗi kho_loi" if (self._kho_loi or not KHO_SAN_SANG) else ""))
        return d, None

    def _tai_google(self, t):
        """1.2.23 (F-05): tải họ font từ Google Fonts MỘT lần cho mỗi tên — nhớ cả thành công lẫn thất bại (theo tên, không theo chữ của lớp)
        trong tiến trình (thất bại nhớ HAN_NHO_TAI_FONT giây) → 40 lớp chữ cùng font lạ / máy offline không còn chờ mạng 40 lần.
        → (tệp[], lý do thất bại | None, mới_tải: bool)"""
        k = self._khoa_ten(t)
        c = _TAI_FONT.get(k)
        if c and (c["tep"] or time.time() - c["luc"] < HAN_NHO_TAI_FONT):
            return [p for p in c["tep"] if os.path.isfile(p)], c["ly_do"], False
        nhat_ky = []
        try:
            from kho import font_mang as _FM
            tep = _FM.tai(t, log=lambda *a: nhat_ky.append(" ".join(str(x) for x in a).strip())) or []
            ly_do = None if tep else ("; ".join(x for x in nhat_ky if x)[-200:] or "không kết nối được Google Fonts (máy offline / tường lửa / proxy)")
        except Exception as ex:
            tep, ly_do = [], f"lỗi tải Google Fonts: {type(ex).__name__}: {str(ex)[:160]}"
        _TAI_FONT[k] = {"luc": time.time(), "tep": list(tep), "ly_do": ly_do}
        if ly_do:
            self.canh_bao.append({"id": "font_khong_tai_duoc", "lop": "font", "thong_tin": True,
                                  "mo_ta": f"font `{t}` không có trên máy và không tải được ({ly_do}) — dùng font có sẵn trong kho hoặc ghi đường dẫn tệp font"})
        return tep, ly_do, bool(tep)

    def font(self, ten, lop_id, vai_mac_dinh="nhan", text=None, dam=None, nghieng=None, duong=None):
        """vai | font.<id> | tên họ | đường dẫn → đường dẫn font. text=None: phải đủ dấu Việt (phụ đề, font kênh);
        text="…": chỉ cần đủ ký tự của chữ đó. Không giải được → thử font của KÊNH cùng vai (quyết định) + may_sua; vẫn không → lỗi font_thieu_dau."""
        goc = ten
        vai = vai_mac_dinh
        if isinstance(ten, str) and ten in VAI_FONT:
            vai = ten
            ten = (self.pc.get("font") or {}).get(vai) or ""
            if ten in VAI_FONT:
                ten = ""
        du = (lambda d: font_du_chu(d, text)) if text is not None else font_du_dau
        khoa = (goc, vai, None if text is None else "".join(sorted({c for c in str(text) if not c.isspace()})), dam, nghieng)
        if khoa in self._font_cache:
            return self._font_cache[khoa]
        d, ly_do = (None, f"không có font cho vai `{vai}`") if not ten else self._giai_font(ten, dam, nghieng, du, lop_id)
        if not d and ten and text is not None:
            # chữ có ký tự lẻ font không có (vd "→", emoji): font vẫn đủ dấu Việt thì nhận; engine vẽ ký tự thiếu bằng font dự phòng và ghi may_sua (dung/chu.py)
            d2, _ = self._giai_font(ten, dam, nghieng, font_du_dau, lop_id)
            if d2:
                thieu = "".join(sorted({c for c in str(text) if not c.isspace() and not font_du_chu(d2, c)}))[:12]
                self.may_sua.append({"lop": lop_id, "sua": "font_glyph", "tu": str(ten), "den": d2, "mo_ta": f"font `{ten}` thiếu ký tự «{thieu}» trong chữ — giữ font (đủ dấu Việt), ký tự đó vẽ bằng font dự phòng lúc dựng"})
                d = d2
        if not d and ly_do and ly_do.startswith("TỆP FONT KHÔNG CÒN"):
            # 1.4.2 (L04-2/L04-3): font AI/kênh chọn đã mất tệp → KHÔNG lặng lẽ thay font khác (khách thấy «sai font»): báo lỗi để AI
            # chọn lại hoặc khách cắm lại ổ — máy không tự đổi gu
            self.loi.append({"id": "font_mat", "lop": lop_id, "mo_ta": f"{ly_do} — cắm lại ổ / chép font về, hoặc chọn font khác ở "
                                                                       f"{duong or ('phong_cach.font.' + vai)}"})
            self._font_cache[khoa] = None
            return None
        if not d:
            kenh = ((self.Q.qd or {}).get("font") or {}).get(vai) if self.Q.co() else None
            if kenh and str(kenh) != str(ten):
                d2, _ = self._giai_font(kenh, dam, nghieng, du, lop_id)
                if d2:
                    self.may_sua.append({"lop": lop_id, "sua": "font", "tu": str(ten), "den": d2, "mo_ta": f"{ly_do} → dùng font kênh `{kenh}` (quyet-dinh.font.{vai})"})
                    d = d2
        if not d:
            self.loi.append({"id": "font_thieu_dau", "lop": lop_id, "mo_ta": f"{ly_do} — ghi font khác (id kho / tên họ Google Fonts / đường dẫn) ở "
                                                                            f"{duong or ('phong_cach.font.' + vai)} hoặc quyet-dinh.font.{vai}"})
        self._font_cache[khoa] = d
        return d


# ---------------------------------------------------------------- chuẩn hoá từng phần (mặc định = quyết định kênh)
def _vien_ds(x):
    if isinstance(x, dict):
        return [x]
    if isinstance(x, list):
        return [i for i in x if isinstance(i, dict)]
    return []


def _vien_chuan(kd, Q, khoa, duong, khoa_phu=None):
    """vien: AI ghi mảng/object → từng mục cần w + mau (thiếu → thieu_truong); AI không ghi → quyết định kênh[khoa] (tuỳ chọn → [khoa_phu] → [])"""
    if "vien" in kd:
        if kd.get("vien") is None:
            return []
        ra = []
        for i, v in enumerate(_vien_ds(kd.get("vien"))):
            w = so(v.get("w"), None, 0, 60); m = mau_chuan(v.get("mau"))
            if w is None:
                Q.bat_buoc(f"{duong}.vien[{i}].w", "viền AI ghi phải có w (px)")
            if m is None:
                Q.bat_buoc(f"{duong}.vien[{i}].mau", "viền AI ghi phải có mau")
            if w is not None and m is not None:
                ra.append({"w": w, "mau": m})
        return ra
    v = Q.tuy(khoa)
    if v is None and khoa_phu:
        v = Q.tuy(khoa_phu)
    return [{"w": so(x.get("w"), 0, 0, 60), "mau": mau_chuan(x.get("mau"), "#000000")} for x in _vien_ds(v)] if v else []


def _bong_chuan(kd, Q, khoa, duong, khoa_phu=None):
    """bong: x/y/mo bỏ = 0 (không lệch, không nhoè — không phải gu); mau bắt buộc khi AI ghi mục; AI không ghi → quyết định (tuỳ chọn) → []"""
    if "bong" in kd:
        if kd.get("bong") is None:
            return []
        ra = []
        for i, b in enumerate(_vien_ds(kd.get("bong"))):
            m = mau_chuan(b.get("mau"))
            if m is None:
                Q.bat_buoc(f"{duong}.bong[{i}].mau", "bóng AI ghi phải có mau")
                continue
            ra.append({"x": so(b.get("x"), 0), "y": so(b.get("y"), 0), "mo": so(b.get("mo"), 0, 0, 120), "mau": m})
        return ra
    v = Q.tuy(khoa)
    if v is None and khoa_phu:
        v = Q.tuy(khoa_phu)
    return [{"x": so(b.get("x"), 0), "y": so(b.get("y"), 0), "mo": so(b.get("mo"), 0, 0, 120), "mau": mau_chuan(b.get("mau"), "#000000")} for b in _vien_ds(v)] if v else []


def _nen_chu_chuan(kd, Q, khoa, duong, khoa_phu=None):
    """nen chữ: AI null/[] = cố ý không nền; AI {mau[, dem, bo]} → thiếu dem/bo lấy ở quyết định[khoa] (dict) → thieu_truong;
    AI không ghi → quyết định[khoa] (null | {mau,dem,bo}; tuỳ chọn → [khoa_phu])"""
    q = Q.tuy(khoa)
    if q is None and khoa_phu:
        q = Q.tuy(khoa_phu)
    if "nen" in kd:
        n = kd.get("nen")
        if not isinstance(n, dict) or not n:
            return None
        m = mau_chuan(n.get("mau"))
        if m is None:
            Q.bat_buoc(f"{duong}.nen.mau", "nền chữ AI ghi phải có mau")
            return None
        dem = n.get("dem") if isinstance(n.get("dem"), list) and len(n.get("dem")) >= 2 else (q.get("dem") if isinstance(q, dict) else None)
        bo = so(n.get("bo"), None, 0, 200)
        if bo is None and isinstance(q, dict):
            bo = so(q.get("bo"), None, 0, 200)
        if not dem or bo is None:                     # quyết định chu.nen = null → đệm/bo THẺ của kênh (the.dem/the.bo, bắt buộc trong khuôn)
            the_q = Q.tuy("the") or {}
            if not dem and isinstance(the_q.get("dem"), list) and len(the_q["dem"]) >= 2:
                dem = the_q["dem"]
            if bo is None:
                bo = so(the_q.get("bo"), None, 0, 200)
            if dem and bo is not None and Q.ms is not None:
                Q.ms.append({"lop": duong.split(".")[0], "sua": "nen", "mo_ta": f"{duong}.nen thiếu dem/bo và quyết định chu.nen = null → dùng the.dem/the.bo của kênh ({dem}, {bo})"})
        if not dem:
            Q.bat_buoc(f"{duong}.nen.dem", "nền chữ cần dem [x,y] (quyết định kênh chu.nen = null, the.dem không có)")
        if bo is None:
            Q.bat_buoc(f"{duong}.nen.bo", "nền chữ cần bo (px)")
        if not dem or bo is None:
            return None
        return {"mau": m, "dem": [so(dem[0], 0, 0, 200), so(dem[-1], 0, 0, 200)], "bo": bo}
    if isinstance(q, dict) and q.get("mau"):
        dem = q.get("dem") or [0, 0]
        return {"mau": mau_chuan(q.get("mau"), "#000000"), "dem": [so(dem[0], 0, 0, 200), so(dem[-1], 0, 0, 200)], "bo": so(q.get("bo"), 0, 0, 200)}
    return None


def _kieu_dang_chu(kd, Q, duong, goc="chu", font_vai="tieu_de"):
    """kiểu dáng chữ (lớp chu, dòng khoi, chữ bìa, phụ đề): trường trống → quyết định kênh[goc].* → (goc ≠ chu) chu.*.
    hoa/gian bỏ ở cả hai = không đổi chữ (False / 0 — phép đồng nhất, không phải gu)."""
    kd = dict(kd) if isinstance(kd, dict) else {}
    phu = "chu" if goc != "chu" else None

    def g(k, bat_buoc=True):
        if kd.get(k) is not None:
            return kd[k]
        if not bat_buoc:
            v = Q.tuy(f"{goc}.{k}")
            return v if v is not None else (Q.tuy(f"chu.{k}") if phu else None)
        return Q.dien(kd, k, f"{goc}.{k}", duong, khoa_phu=(f"chu.{k}" if phu else None))
    hoa = g("hoa", False)
    can = g("can")
    gr_q = kd.get("gradient") if "gradient" in kd else (Q.tuy(f"{goc}.gradient") if Q.tuy(f"{goc}.gradient") is not None else (Q.tuy("chu.gradient") if phu else None))
    ra = {
        "font": kd.get("font") or Q.tuy(f"{goc}.font") or font_vai,      # R2: lớp chu cũng đọc quyết định chu.font (trước bỏ qua)
        "co": so(g("co"), None, 10, 600),
        "dam": nguyen(g("dam"), None, 100, 900),
        "mau": mau_chuan(g("mau")),
        "hoa": bool(hoa) if hoa is not None else False,
        "gian": so(g("gian", False), 0, -0.2, 0.5),
        "nghieng": so(kd.get("nghieng"), 0, -30, 30),
        "dong": so(g("dong"), None, 0.7, 2.5),
        "can": can if can in ("trai", "giua", "phai") else None,
        "vien": _vien_chuan(kd, Q, f"{goc}.vien", duong, khoa_phu=(f"chu.vien" if phu else None)),
        "bong": _bong_chuan(kd, Q, f"{goc}.bong", duong, khoa_phu=(f"chu.bong" if phu else None)),
        "nen": _nen_chu_chuan(kd, Q, f"{goc}.nen", duong, khoa_phu=(f"chu.nen" if phu else None)),
        "gradient": None, "noi_3d": None,
        "rong_max": so(g("rong_max"), None, 0.2, 1),
    }
    # 1.2.23 (G-18): chống mồ côi là LỰA CHỌN của AI/kênh (kieu_dang → quyết định <goc>.chong_mo_coi → chu.chong_mo_coi); không ghi = false
    # = engine ngắt dòng tham lam thuần, không can thiệp (không phải gu). Trước đây dict `ra` làm rơi trường AI ghi.
    cmc = kd.get("chong_mo_coi") if kd.get("chong_mo_coi") is not None else g("chong_mo_coi", False)
    if cmc is not None and not isinstance(cmc, bool):
        Q.bat_buoc(f"{duong}.chong_mo_coi", f"chong_mo_coi `{cmc}` phải là true|false")
        cmc = None
    ra["chong_mo_coi"] = bool(cmc)
    if "gradient" not in kd and isinstance(gr_q, dict):
        kd["gradient"] = gr_q
    n3 = kd.get("noi_3d")
    if isinstance(n3, dict):
        sau, goc3, m3 = so(n3.get("sau"), None, 0, 120), so(n3.get("goc"), None, -360, 360), mau_chuan(n3.get("mau"))
        for k_, v_ in (("sau", sau), ("goc", goc3), ("mau", m3)):
            if v_ is None:
                Q.bat_buoc(f"{duong}.noi_3d.{k_}", "chữ nổi khối AI chọn phải ghi đủ sau (px), goc (độ), mau")
        if sau is not None and goc3 is not None and m3 is not None:
            ra["noi_3d"] = {"sau": sau, "goc": goc3, "mau": m3}
            if mau_chuan(n3.get("mau2")):
                ra["noi_3d"]["mau2"] = mau_chuan(n3.get("mau2"))
    gr = kd.get("gradient")
    if isinstance(gr, dict):
        ms = [mau_chuan(m) for m in (gr.get("mau") if isinstance(gr.get("mau"), list) else [])][:4]
        ms = [m for m in ms if m]
        goc_g = so(gr.get("goc"), None, -360, 360)
        if len(ms) < 2:
            Q.bat_buoc(f"{duong}.gradient.mau", "gradient AI chọn cần ≥ 2 màu hợp lệ")
        if goc_g is None:
            Q.bat_buoc(f"{duong}.gradient.goc", "gradient AI chọn phải ghi goc (độ)")
        if len(ms) >= 2 and goc_g is not None:
            ra["gradient"] = {"mau": ms, "goc": goc_g}
    return ra


def _kieu_dang_the(kd, Q, duong):
    kd = dict(kd) if isinstance(kd, dict) else {}
    chu = kd.get("chu") if isinstance(kd.get("chu"), dict) else {}

    def g(k):
        return Q.dien(kd, k, f"the.{k}", duong)

    def gc(k):
        return Q.dien(chu, k, f"the.chu.{k}", f"{duong}.chu")
    hinh = g("hinh")
    dem = g("dem")
    vien = None
    if "vien" in kd:
        v = kd.get("vien")
        v = v[0] if isinstance(v, list) and v else (v if isinstance(v, dict) else None)
        if v:
            w, m = so(v.get("w"), None, 0, 40), mau_chuan(v.get("mau"))
            if w is None:
                Q.bat_buoc(f"{duong}.vien.w", "viền thẻ AI ghi phải có w")
            if m is None:
                Q.bat_buoc(f"{duong}.vien.mau", "viền thẻ AI ghi phải có mau")
            if w is not None and m is not None:
                vien = {"w": w, "mau": m}
    else:
        q = Q.tuy("the.vien")
        if isinstance(q, dict) and q.get("mau"):
            vien = {"w": so(q.get("w"), 0, 0, 40), "mau": mau_chuan(q.get("mau"), "#FFFFFF")}
    return {
        "hinh": hinh if hinh in ("pill", "rect", "circle") else None,
        "mau": mau_chuan(g("mau")),
        "vien": vien,
        "bo": so(g("bo"), None, 0, 300),
        "bong": _bong_chuan(kd, Q, "the.bong", duong),
        "dem": [so(dem[0], 0, 0, 200), so(dem[-1], 0, 0, 200)] if isinstance(dem, list) and len(dem) >= 2 else None,
        "chu": {"co": so(gc("co"), None, 10, 300), "mau": mau_chuan(gc("mau")), "font": gc("font") or "nhan", "dam": nguyen(gc("dam"), None, 100, 900)},
    }


def _anim_buoc(d, Q, khoa, duong, may_sua, lop_id):
    """một bước vào/ra: AI ghi gì giữ nấy, trống → quyết định kênh[khoa].*; kiểu không có → máy đổi sang kiểu kênh và ghi may_sua"""
    d = dict(d) if isinstance(d, dict) else {}
    k = Q.dien(d, "kieu", f"{khoa}.kieu", duong)
    if k is not None and k not in ANIM_KIEU:
        k2 = Q.lay(f"{khoa}.kieu", f"{duong}.kieu")
        may_sua.append({"lop": lop_id, "sua": "anim", "tu": k, "den": k2, "mo_ta": f"kiểu anim `{k}` không có → {k2} (quyết định kênh)"})
        k = k2
    if k == "none":                          # không hoạt ảnh: dai 0 / ease linear là phép đồng nhất, không cần quyết định
        return {"kieu": "none", "dai": 0.0, "ease": "linear"}
    e = Q.dien(d, "ease", f"{khoa}.ease", duong)
    ra = {"kieu": k, "dai": so(Q.dien(d, "dai", f"{khoa}.dai", duong), None, 0, 3), "ease": e if e in EASE else (None if e is None else "linear")}
    if e is not None and e not in EASE:
        may_sua.append({"lop": lop_id, "sua": "anim", "tu": e, "den": "linear", "mo_ta": f"ease `{e}` không có → linear"})
    for kh in ("tu", "toi"):
        if isinstance(d.get(kh), dict):
            ra[kh] = d[kh]
    if "kieu" not in d:                      # AI không ghi gì cho bước này → lấy cả tu/toi của kênh (nếu có)
        q = Q.lay(khoa, duong) if Q.co() else None
        if isinstance(q, dict):
            for kh in ("tu", "toi"):
                if isinstance(q.get(kh), dict) and kh not in ra:
                    ra[kh] = q[kh]
    return ra


def _anim_chuan(a, Q, duong, may_sua, lop_id, goc="anim"):
    a = dict(a) if isinstance(a, dict) else {}
    ra = {"vao": _anim_buoc(a.get("vao"), Q, f"{goc}.vao", f"{duong}.vao", may_sua, lop_id),
          "ra": _anim_buoc(a.get("ra"), Q, f"{goc}.ra", f"{duong}.ra", may_sua, lop_id)}
    ra["nhoe_dong"] = so(a.get("nhoe_dong"), None, 0, 4)
    if ra["nhoe_dong"] is None:
        ra["nhoe_dong"] = so(Q.tuy("anim.nhoe_dong"), 0, 0, 4) if goc == "anim" else 0.0      # tuỳ chọn; thiếu = 0 (tắt)
    for kh_, tt_ in (("vao", "tu"), ("ra", "toi")):                                           # trạng thái đầu/cuối có SỐ → quyết định anim.kieu.<kieu>
        b_ = ra[kh_]
        if isinstance(b_, dict) and b_.get("kieu") in ("slide", "pop", "blur", "flip", "tilt") and not isinstance(b_.get(tt_), dict):
            st_ = Q.lay(f"anim.kieu.{b_['kieu']}", f"{duong}.{kh_}.{tt_}")
            if isinstance(st_, dict):
                b_[tt_] = st_
    t = a.get("tach", "none")
    ra["tach"] = t if t in TACH else "none"
    if ra["tach"] != "none":
        ra["so_le"] = so(a.get("so_le"), None, 0, 1)
        if ra["so_le"] is None:
            ra["so_le"] = so(Q.lay("anim.so_le", f"{duong}.so_le"), 0, 0, 1)
    else:
        ra["so_le"] = 0.0
    kf = []
    for i, k in enumerate(a.get("keyframes") or []):
        if isinstance(k, dict) and "t" in k:
            k = dict(k)
            k["t"] = so(k["t"], 0, 0)
            dai = so(k.get("dai"), None, 0, 5)
            k["dai"] = dai if dai is not None else so(Q.lay("anim.keyframe_dai", f"{duong}.keyframes[{i}].dai"), 0, 0, 5)
            e = k.get("ease")
            k["ease"] = e if e in EASE else (Q.lay("anim.keyframe_ease", f"{duong}.keyframes[{i}].ease") or "linear")
            kf.append(k)
    ra["keyframes"] = sorted(kf, key=lambda k: k["t"])
    if "ken_burns" in a and isinstance(a["ken_burns"], dict):
        z = a["ken_burns"].get("z")
        if not (isinstance(z, list) and len(z) >= 2):
            z = Q.lay("anim.ken_burns", f"{duong}.ken_burns.z") or [1.0, 1.0]
        ra["ken_burns"] = {"z": [so(z[0], 1, 1, 2), so(z[-1], 1, 1, 2)]}
    return ra


def _vi_tri_chuan(v, kieu, Q, duong, may_sua, lop_id):
    """anchor/so_voi trống → quyết định vi_tri.*; x,y: so_voi=khung bắt buộc AI ghi, so_voi theo mặt bỏ = 0 (không lệch); w,h → hop_mac_dinh[kieu]"""
    v = dict(v) if isinstance(v, dict) else {}
    an = Q.dien(v, "anchor", "vi_tri.anchor", duong)
    if an is not None and an not in ANCHOR:
        an2 = Q.lay("vi_tri.anchor", f"{duong}.anchor")
        may_sua.append({"lop": lop_id, "sua": "anchor", "tu": an, "den": an2, "mo_ta": f"anchor `{an}` không có → {an2} (quyết định kênh)"})
        an = an2
    sv = Q.dien(v, "so_voi", "vi_tri.so_voi", duong)
    if sv is not None and sv not in SO_VOI:
        may_sua.append({"lop": lop_id, "sua": "so_voi", "tu": sv, "den": "khung", "mo_ta": f"so_voi `{sv}` không có → khung"})
        sv = "khung"
    ra = {"anchor": an, "so_voi": sv}
    for k in ("x", "y"):
        val = so(v.get(k), None, -1, 2)
        if val is None:
            if sv == "khung" or sv is None:
                Q.bat_buoc(f"{duong}.{k}", "vị trí trong khung là quyết định của AI (0..1)")
            else:
                val = 0.0
        ra[k] = val
    can_wh = kieu in ("hinh", "video", "py", "mau", "web")
    hop = None
    for k in ("w", "h"):
        if k in v or can_wh:
            val = so(v.get(k), None, 0.02, 4000 if kieu == "web" else 1)
            if val is None and can_wh:
                if hop is None:
                    hop = Q.lay(f"vi_tri.hop_mac_dinh.{kieu}", f"{duong}.{k}") or [None, None]      # R2: video cũng đọc quyết định hop_mac_dinh.video (không còn [1,1] máy)
                val = so(hop[0 if k == "w" else 1], None, 0.02, 4000 if kieu == "web" else 1)
            if val is not None:
                ra[k] = val
    if v.get("theo_mat") and sv in ("tren_dau", "duoi_cam", "mat"):      # y (và x với "mat") tính theo chiều cao/rộng mặt
        ra["theo_mat"] = True
    if v.get("nhom"):                      # xếp chồng: lớp cùng nhóm đang hiện cùng lúc → engine xếp cột/hàng không chồng
        ra["nhom"] = str(v["nhom"])[:40]
        xep = Q.dien(v, "xep", "vi_tri.xep", duong)
        ra["xep"] = xep if xep in ("doc", "ngang") else "doc"
        c = so(v.get("cach"), None, 0, 400)
        ra["cach"] = c if c is not None else so(Q.lay("vi_tri.cach_nhom", f"{duong}.cach"), 0, 0, 400)
    return ra


def _kd_phu(kd, may_sua, lid, video=True):
    """trường lớp phủ video/ảnh: hoa_tron, do_trong 0..1, lap, toc_do (bỏ = không hoà trộn/không trong/không lặp/tốc độ 1 — không phải gu)"""
    ra = {}
    ht = kd.get("hoa_tron")
    if ht is not None:
        if ht not in HOA_TRON:
            may_sua.append({"lop": lid, "sua": "hoa_tron", "tu": ht, "den": "normal", "mo_ta": f"hoa_tron `{ht}` không có → normal"})
            ht = "normal"
        ra["hoa_tron"] = ht
    if kd.get("do_trong") is not None:
        ra["do_trong"] = so(kd.get("do_trong"), 1, 0, 1)
    if video:
        if kd.get("lap") is not None:
            ra["lap"] = bool(kd.get("lap"))
        if kd.get("toc_do") is not None:
            ra["toc_do"] = so(kd.get("toc_do"), 1, 0.25, 4)
    return ra


def _kd_hinh(kd, Q, duong, may_sua, lid, video):
    fit = Q.dien(kd, "fit", "hinh.fit", duong)
    vien = None
    if "vien" in kd:
        vs = _vien_ds(kd.get("vien"))
        if vs:
            w, m = so(vs[0].get("w"), None, 0, 40), mau_chuan(vs[0].get("mau"))
            if w is None:
                Q.bat_buoc(f"{duong}.vien.w", "viền AI ghi phải có w")
            if m is None:
                Q.bat_buoc(f"{duong}.vien.mau", "viền AI ghi phải có mau")
            if w is not None and m is not None:
                vien = {"w": w, "mau": m}
    else:
        q = Q.tuy("hinh.vien")
        if isinstance(q, dict) and q.get("mau"):
            vien = {"w": so(q.get("w"), 0, 0, 40), "mau": mau_chuan(q.get("mau"), "#FFFFFF")}
    ra = {"fit": fit if fit in ("cover", "contain") else None, "bo": so(Q.dien(kd, "bo", "hinh.bo", duong), None, 0, 300),
          "vien": vien, "bong": _bong_chuan(kd, Q, "hinh.bong", duong)}
    ra.update(_kd_phu(kd, may_sua, lid, video=video))
    return ra


def _bang_doan(giu):
    """[{src,a,b}] (thứ tự THÀNH PHẨM, không bắt tăng dần, có thể nhiều nguồn) → [(src, a, b, tp_dau, tp_cuoi)]"""
    ra, tp = [], 0.0
    for g in giu or []:
        try:
            a, b = float(g["a"]), float(g["b"])
        except (KeyError, TypeError, ValueError):
            continue
        if b <= a:
            continue
        src = int(so(g.get("src", 0), 0, 0))
        ra.append((src, a, b, tp, tp + (b - a)))
        tp += b - a
    return ra


def _doi_moc_mot(t, cu, moi, huong=0):
    """1.2.23 (F-01): giây thành phẩm theo cat cũ → giây thành phẩm theo cat mới, ĐI QUA (đoạn, nguồn, giây gốc) — không suy ngược qua
    giây gốc trần (AI đảo đoạn / ghép nhiều nguồn thì giây gốc không tăng dần theo thành phẩm).
    huong: +1 (t0 — mốc rơi vào phần bị cắt thì sang ĐẦU đoạn giữ kế tiếp), −1 (t1 — về CUỐI đoạn giữ trước), 0 (gần nhất).
    → (giây mới, đổi_được). Không có đoạn mới nào cùng nguồn → (t kẹp trong thời lượng mới, False)."""
    t = float(t)
    if not cu:
        return t, False
    tong_moi = moi[-1][4] if moi else 0.0
    if t <= 0:
        k = 0
    elif t >= cu[-1][4]:
        k = len(cu) - 1
    else:
        trong = [i for i, d in enumerate(cu) if d[3] - 1e-6 <= t <= d[4] + 1e-6]
        k = (trong[-1] if huong > 0 else trong[0]) if trong else len(cu) - 1     # mốc đúng mối cắt: t0 thuộc đoạn sau, t1 thuộc đoạn trước
    src, a, b, s, e = cu[k]
    t_goc = min(b, max(a, a + (t - s)))
    tot = None
    for j, (src2, a2, b2, s2, e2) in enumerate(moi):
        if src2 != src:
            continue
        if a2 - 1e-6 <= t_goc <= b2 + 1e-6:
            kc, ben, pos = 0.0, 0, s2 + min(b2 - a2, max(0.0, t_goc - a2))
        elif t_goc < a2:
            kc, ben, pos = a2 - t_goc, 1, s2
        else:
            kc, ben, pos = t_goc - b2, -1, e2
        khoa = (0 if kc == 0 else 1, 0 if (kc == 0 or huong == 0 or ben == huong) else 1, kc, 0 if j == k else 1, abs(pos - t))
        if tot is None or khoa < tot[0]:
            tot = (khoa, pos)
    if tot is None:
        return min(max(0.0, t), tong_moi), False
    return tot[1], True


def _khoa_giu(giu):
    """1.2.23 (F-13): danh sách đoạn giữ → bộ so sánh được (src, a, b làm tròn ms) — biết hai dòng thời gian có khác nhau không"""
    ra = []
    for g in giu or []:
        if isinstance(g, dict):
            try:
                ra.append((int(g.get("src", 0) or 0), round(float(g.get("a", 0)), 3), round(float(g.get("b", 0)), 3)))
            except (TypeError, ValueError):
                ra.append((str(g.get("src")), str(g.get("a")), str(g.get("b"))))
    return tuple(ra)


def _tong_giu(giu):
    return sum(max(0.0, b - a) for _, a, b in _khoa_giu(giu) if isinstance(a, float) and isinstance(b, float))


def _doi_moc_cong_thuc(ct, giu_cu, giu_moi):
    """mốc giây THÀNH PHẨM theo cat cũ → giây thành phẩm theo cat mới (lớp, sfx, camera, chuyển cảnh, nền mới).
    1.2.23 (F-01): đổi theo (đoạn, nguồn, giây gốc) — đúng cả khi AI đảo thứ tự đoạn (hook lên đầu) hay xen nhiều nguồn.
    1.2.23 (F-04): lớp có t1 ≤ t0 sau khi dời (toàn bộ lời lớp đó đã bị cắt) → LOẠI khỏi công thức và báo, không tự cho hiện 0,5 s.
    → {"bo_lop": [{id, t0_cu, t1_cu}], "bo_nen": n, "khong_doi": n} (người gọi ghi may_sua / cảnh báo)."""
    cu, moi = _bang_doan(giu_cu), _bang_doan(giu_moi)
    bao = {"bo_lop": [], "bo_nen": 0, "khong_doi": 0}

    def doi(t, huong=0):
        try:
            v, ok = _doi_moc_mot(float(t), cu, moi, huong)
        except (TypeError, ValueError):
            return t                                  # không phải số → để nguyên, chuẩn hoá phía sau báo lỗi đúng trường
        if not ok:
            bao["khong_doi"] += 1
        return round(v, 3)
    giu_lop = []
    for i, l in enumerate(ct.get("lop") or []):
        if isinstance(l, dict):
            t0_cu, t1_cu = l.get("t0"), l.get("t1")
            if l.get("t0") is not None:
                l["t0"] = doi(l["t0"], +1)
            if l.get("t1") is not None:
                l["t1"] = doi(l["t1"], -1)
            if isinstance(l.get("t1"), (int, float)) and isinstance(l.get("t0"), (int, float)) and l["t1"] - l["t0"] < 0.05:
                bao["bo_lop"].append({"id": str(l.get("id") or f"lop{i + 1}"), "t0_cu": t0_cu, "t1_cu": t1_cu})
                continue
        giu_lop.append(l)
    if isinstance(ct.get("lop"), list):
        ct["lop"] = giu_lop
    for s_ in ((ct.get("am") or {}).get("sfx") or []):
        if isinstance(s_, dict) and s_.get("t") is not None:
            s_["t"] = doi(s_["t"])
    for c in ct.get("camera") or []:
        if isinstance(c, dict) and c.get("t") is not None:
            c["t"] = doi(c["t"])
    for c in ct.get("chuyen_canh") or []:
        if isinstance(c, dict) and c.get("t") is not None:
            c["t"] = doi(c["t"])
    for n in ct.get("nen_moi") or []:
        if isinstance(n, dict):
            if n.get("t0") is not None:
                n["t0"] = doi(n["t0"], +1)
            if n.get("t1") is not None:
                n["t1"] = doi(n["t1"], -1)
            if isinstance(n.get("t1"), (int, float)) and isinstance(n.get("t0"), (int, float)) and n["t1"] <= n["t0"]:
                bao["bo_nen"] += 1
    return bao


def _bao_doi_moc(bao, may_sua, canh_bao, ly_do):
    """ghi kết quả _doi_moc_cong_thuc cho AI: lớp bị loại (lời của nó đã bị cắt), mốc không đổi được"""
    if not bao:
        return
    if bao.get("bo_lop"):
        ds = bao["bo_lop"]
        may_sua.append({"lop": "cat", "sua": "bo_lop", "mo_ta": f"{ly_do}: {len(ds)} lớp nằm trọn trong phần bị cắt → đã loại: "
                        + ", ".join(f"{x['id']} [{x['t0_cu']}–{x['t1_cu']}]" for x in ds[:12]) + (" …" if len(ds) > 12 else ""), "chi_tiet": ds[:40]})
        canh_bao.append({"id": "lop_bi_cat", "lop": "cat", "so": len(ds),
                         "mo_ta": f"{len(ds)} lớp bị loại vì toàn bộ đoạn của nó đã bị cắt ({ly_do}): " + ", ".join(x["id"] for x in ds[:12])
                                  + " — muốn giữ thì đặt lại t0/t1 vào phần lời còn được giữ"})
    if bao.get("bo_nen"):
        canh_bao.append({"id": "nen_moi_bi_cat", "lop": "nen_moi", "thong_tin": True, "so": bao["bo_nen"],
                         "mo_ta": f"{bao['bo_nen']} đoạn nền mới nằm trọn trong phần bị cắt ({ly_do}) → bỏ"})
    if bao.get("khong_doi"):
        canh_bao.append({"id": "moc_khong_doi_duoc", "lop": "cat", "so": bao["khong_doi"],
                         "mo_ta": f"{bao['khong_doi']} mốc giây không dời được ({ly_do}: cat mới không còn đoạn nào của nguồn đó) — đã kẹp trong thời lượng mới, kiểm lại vị trí lớp/sfx/camera"})


def _the_mau(mid):
    try:
        from dung import mau as _M
        r = _M.lay(mid)
        return (r or {}).get("the") or {}
    except Exception:
        return {}


def _moc_tu_loi(du_an, cat, t0, t1, chu):
    """giây (tính từ t0) từng từ của `chu` theo loi.json trong [t0, t1] thành phẩm — khớp từ (bỏ dấu, bỏ câu cú), từ không khớp
    thì nội suy. Không có chữ → mốc của các từ lời trong khoảng. Không có lời → None."""
    loi = chung.doc_json(os.path.join(du_an, "doc", "loi.json")) or {}
    tus = []
    for w in loi.get("tu") or []:
        a = goc_sang_tp(cat, float(w["a"]), int(w.get("src", 0)))
        if a is not None and t0 - 0.15 <= a < t1:
            tus.append((max(0.0, a - t0), re.sub(r"[^0-9a-z]", "", chung.khong_dau(w.get("w", "")))))
    if not tus:
        return None
    ws = [re.sub(r"[^0-9a-z]", "", chung.khong_dau(x)) for x in chu.split()] if chu.strip() else []
    if not ws:
        return [round(a, 3) for a, _ in tus]
    moc, j = [None] * len(ws), 0
    for i, w in enumerate(ws):
        for k in range(j, min(len(tus), j + 4)):
            if w and tus[k][1] == w:
                moc[i] = tus[k][0]; j = k + 1
                break
    if all(m is None for m in moc):
        if abs(len(tus) - len(ws)) <= max(1, len(ws) // 4):      # cùng số từ ~ → ghép theo thứ tự
            moc = [tus[min(i, len(tus) - 1)][0] for i in range(len(ws))]
        else:
            return None
    biet = [(i, m) for i, m in enumerate(moc) if m is not None]
    for i in range(len(moc)):
        if moc[i] is None:
            truoc = max((b for b in biet if b[0] < i), default=None, key=lambda b: b[0])
            sau = min((b for b in biet if b[0] > i), default=None, key=lambda b: b[0])
            if truoc and sau:
                moc[i] = truoc[1] + (sau[1] - truoc[1]) * (i - truoc[0]) / (sau[0] - truoc[0])
            elif truoc:
                moc[i] = truoc[1] + 0.25 * (i - truoc[0])
            else:
                moc[i] = max(0.0, sau[1] - 0.25 * (sau[0] - i))
    return [round(min(m, max(0.0, t1 - t0 - 0.05)), 3) for m in moc]


class _NhomSfx:
    """nhóm SFX của GÓI KHO video (doc/kho-video.json, kho/goi_video.py): tên nhóm → XOAY VÒNG các id trong nhóm, bỏ id vừa dùng liền trước"""

    def __init__(self, du_an):
        d = chung.doc_json(os.path.join(du_an, "doc", "kho-video.json")) or {}
        sx = d.get("sfx") if isinstance(d.get("sfx"), dict) else {}
        self.nhom = {k: [m["id"] for m in v if isinstance(m, dict) and m.get("id")] for k, v in sx.items() if isinstance(v, list)}
        self.i = {}

    def lay(self, ten, tranh=()):
        ten = str(ten or "").strip()
        k = ten if ten in self.nhom else chung.slug(ten).replace("-", "_")
        ds = self.nhom.get(k)
        if not ds:
            return None
        for _ in range(len(ds)):
            j = self.i.get(k, 0); self.i[k] = j + 1
            if ds[j % len(ds)] not in tranh:
                return ds[j % len(ds)]
        return ds[0]


def _sfx_lop(lop, am_sfx, gt, dur, may_sua, ns=None, Q=None, canh_bao=None):
    """SFX GẮN VÀO LỚP: lop.am {vao, ra: id kho|nghĩa, db, lech} → thêm vào am.sfx đúng lúc lớp hiện (t0+lech) / bắt đầu
    ra (t1 − dài anim ra đã giải). db bỏ → quyết định am.sfx.db. Không tìm thấy → GOM thành một cảnh báo (không chặn từng lớp).
    1.2.23 (H-07): bỏ "tu_dong" (máy xoay vòng sfx_goi_y của thẻ mẫu = loại tiếng người viết mẫu chọn, mọi kênh cùng bộ) — gặp thì
    may_sua + bỏ tiếng đó, AI ghi id kho / tính chất tiếng."""
    can = []
    db_kenh = None
    for l in lop:
        a = l.get("am") or {}
        for khi in ("vao", "ra"):
            g = a.get(khi)
            if not g:
                continue
            if isinstance(g, dict):
                db = g.get("db", a.get("db")); lech = g.get("lech", a.get("lech")); g = g.get("id")
            else:
                db, lech = a.get("db"), a.get("lech")
            if not g:
                continue
            if khi == "vao":
                t = l["t0"] + so(lech, 0, -1, 1)
            else:
                dr = so(((l.get("anim") or {}).get("ra") or {}).get("dai"), 0, 0, 3)
                t = max(l["t0"], l["t1"] - dr) + so(lech, 0, -1, 1)
            if isinstance(g, str) and g.strip().lower() == "tu_dong":
                may_sua.append({"lop": l["id"], "sua": "am", "tu": "tu_dong", "duong": f"lop[{l['id']}].am.{khi}",
                                "mo_ta": f"am.{khi} \"tu_dong\": mẫu không gợi ý tiếng — bỏ tiếng này; muốn có tiếng thì ghi id kho (sfx.<id>) "
                                         "hoặc tính chất tiếng (vd từ tượng thanh) vào am." + khi})
                continue
            if db is None:
                if db_kenh is None and Q is not None:
                    db_kenh = so(Q.lay("am.sfx.db", f"lop[{l['id']}].am.db"), None, -40, 6)
                db = db_kenh
            if db is None:
                continue
            can.append({"t": round(max(0.0, min(t, dur - 0.05) if dur else t), 3), "id": g, "db": so(db, -40, -40, 6),
                        "lop": l["id"], "khi": khi})
    if not can:
        return am_sfx
    tat_ca = sorted([dict(s, _cu=True) for s in am_sfx] + can, key=lambda s: s["t"])
    ra, truoc, khong_thay = [], None, []
    for s in tat_ca:
        if s.pop("_cu", False):
            ra.append(s); truoc = s.get("id_kho") or s.get("id"); continue
        tranh = [truoc] if truoc and KHO_ID.match(str(truoc)) else []
        n_tra = len(gt.tra_kho)
        g_nhom = ns.lay(s["id"], tranh) if ns is not None else None          # tên nhóm của gói kho video → xoay vòng id
        # tiếng ghép theo VẬT LÝ hoạt ảnh — tiếng gợi ý của mẫu không dài hơn hoạt ảnh + 0,8 s (đo được, không phải gu)
        dur_rb = None                                       # 1.2.22: bỏ lọc "tiếng ≤ hoạt ảnh + 0,8 s" (gu "tiếng gọn" của máy) — AI cắt bằng `dai` nếu muốn
        p = gt.kho(g_nhom or s["id"], "sfx", f"{s['lop']}.am.{s['khi']}", bat_buoc=False, tranh=tranh, dur=dur_rb)
        if g_nhom and p:
            gt.tra_kho.append({"lop": s["lop"], "loai": "sfx", "nghia": f"nhóm {s['id']}", "id": g_nhom, "duong": p, "ung_vien": []})
        if not p:
            khong_thay.append(f"{s['lop']}.am.{s['khi']}=«{str(s['id'])[:40]}»")
            continue
        id_kho = gt.tra_kho[-1].get("id") if len(gt.tra_kho) > n_tra else s["id"]
        if tranh and id_kho == tranh[0]:
            may_sua.append({"lop": s["lop"], "sua": "am", "mo_ta": f"sfx {id_kho} trùng sfx liền trước (AI ghi id) — giữ"})
        ra.append({"t": s["t"], "id": s["id"], "id_kho": id_kho, "duong": p, "db": s["db"], "lop": s["lop"], "khi": s["khi"]})
        truoc = id_kho
    if khong_thay and canh_bao is not None and gt._co_loai("sfx"):
        canh_bao.append({"id": "sfx_khong_tim_thay", "lop": "am.sfx", "so": len(khong_thay),
                         "mo_ta": f"{len(khong_thay)} tiếng gắn lớp không tìm thấy trong kho (bỏ qua, không chặn): " + "; ".join(khong_thay[:12])
                                  + (" …" if len(khong_thay) > 12 else "") + f" — ghi id kho hoặc tính chất tiếng khác (tra: `{_lenh_tra_kho('sfx')}`)"})
    return ra



# ---------------------------------------------------------------- quyết định kênh: nạp
def nap_quyet_dinh(du_an, viec, loi):
    """→ (qd|None, nguon). Thứ tự: <dự án>/quyet-dinh-kenh.json (kiểm khuôn → lưu hồ sơ, lịch sử 20) → hồ sơ → gói phong cách (viec.goi) → None.
    Lỗi khuôn → loi `quyet_dinh_sai` (chặn) và qd=None."""
    qd, nguon, loi_qd = hop_dong.doc_quyet_dinh(du_an, viec.get("ho_so"))
    if loi_qd:
        for l in loi_qd[:40]:
            loi.append({"id": "quyet_dinh_sai", "lop": "quyet_dinh", "duong": l.get("duong"), "ma": l.get("ma"),
                        "mo_ta": f"{l.get('duong')}: {l.get('goi_y')} — sửa {'quyet-dinh-kenh.json trong dự án' if nguon == 'du_an' else 'quyet-dinh.json của hồ sơ'}"})
        return None, nguon, True
    if qd is None and viec.get("goi"):
        try:
            from phong_cach import ap as _apg
            qd = _apg.quyet_dinh_cho(viec["goi"])
            nguon = "goi:" + str(viec["goi"]) if qd else None
        except Exception:
            qd = None
    return qd, nguon, False


def cho_lay_mau_mau(yeu_cau):
    """câu lệnh người dùng có CHO lấy màu/font của video mẫu không (vd "lấy màu theo mẫu", "dùng font giống mẫu") — có phủ định thì không"""
    import unicodedata
    yc = unicodedata.normalize("NFC", str(yeu_cau or "")).lower()            # GIỮ DẤU: bỏ dấu thì "màu" = "mẫu"
    cau = [c for c in re.split(r"[.\n!?;]", yc) if "mẫu" in c and re.search(r"màu|font|phông", c)]
    for c in cau:
        if re.search(r"\b(không|đừng|giữ)\b", c):
            continue
        if re.search(r"(lấy|theo|dùng|giống|copy|bê|y hệt|như)", c):
            return True
    return False


def _so_do_camera(cam, moi_cat, dur, chuyen, fps=30):
    """1.4.2 (L03-8, mục 2.4 — đo 30/11: lô 25/11 đổi khung 13,7 lần/phút so với 4,4 của bản 10/2026; 15/50 mối cắt đổi zoom tức thì
    1.00↔1.10 không có chuyển cảnh che): máy chỉ ĐO và báo AI — nhịp camera là lựa chọn của AI / hồ sơ kênh, không có luật máy.
    → canh_bao thông tin hoặc None"""
    try:
        from dung import camera as _cam
    except Exception:
        return None
    k_ = 1.0 / max(1, fps)
    doi = [k for k in cam[1:]]
    tuc_thi_giua = [k for k in doi if float(k.get("dai") or 0) <= 2 * k_ + 1e-6
                    and not any(abs(float(k["t"]) - m) <= 2 * k_ + 1e-6 for m in (moi_cat or []))]
    che = {round(float(c["t"]), 2) for c in chuyen or []}
    nhay_cat = []
    for m in moi_cat or []:
        z1 = _cam.gia_tri_tai(cam, max(0.0, m - k_), "linear")[0]
        z2 = _cam.gia_tri_tai(cam, m + k_ * 0.5, "linear")[0]
        if abs(z2 - z1) >= 0.05 and not any(abs(m - t) <= 0.1 for t in che):
            nhay_cat.append(f"{m:.2f}s ({z1:.2f}→{z2:.2f})")
    phut = max(1e-6, float(dur or 0) / 60)
    if not doi:
        return None
    return {"id": "so_do_camera", "lop": "camera", "thong_tin": True,
            "mo_ta": f"Số đo camera: {len(doi)} lần đổi khung ({len(doi) / phut:.1f}/phút), {len(tuc_thi_giua)} zoom tức thì GIỮA cảnh"
                     + (f"; zoom đổi tức thì ngay mối cắt không có chuyển cảnh che: {len(nhay_cat)}/{len(moi_cat or [])} mối — " + ", ".join(nhay_cat[:8])
                        if nhay_cat else "") + ". Đây là số đo, không phải luật — nhịp camera là lựa chọn của bạn / hồ sơ kênh."}


def _luong_tu_cat(cat, fps, may_sua):
    """1.4.2 (giật/lệch tiếng — đo 30/11: 0122 dư 2 khung, lệch tăng dần theo số mối cắt): mỗi đoạn qua `fps=` riêng nên số khung bị
    làm tròn lên → ảnh trôi dần so với dòng thời gian (camera/chữ/âm tính theo giây). Nay mép đoạn bám LƯỚI KHUNG của đầu ra
    (a lùi xuống, b tiến lên — không bao giờ cắt bớt phần AI giữ) để mỗi đoạn đúng số nguyên khung. Đoạn liền nhau cùng nguồn chồng
    nhau sau khi bám lưới → nối lại (không lặp khung); còn dưới 2 khung → bỏ (khúc 1 khung = nháy — chặn vật lý, không phải gu)."""
    import math
    f = float(fps or 30)
    ra = []
    for c in cat:
        a = math.floor(float(c["a"]) * f + 1e-6) / f
        b = math.ceil(float(c["b"]) * f - 1e-6) / f
        if ra and ra[-1]["src"] == c["src"] and a <= ra[-1]["b"] + 1e-6 and a >= ra[-1]["a"]:
            ra[-1]["b"] = round(max(ra[-1]["b"], b), 6)                    # chồng / chạm đoạn trước cùng nguồn → nối liền
            continue
        ra.append(dict(c, a=round(a, 6), b=round(b, 6)))
    bo = [x for x in ra if x["b"] - x["a"] < 2 / f - 1e-6]
    if bo:
        ra = [x for x in ra if x not in bo]
        may_sua.append({"lop": "cat", "sua": "khuc_ngan", "mo_ta": f"{len(bo)} đoạn cắt ngắn hơn 2 khung (nháy 1 khung) → bỏ: "
                                                                   + ", ".join(f"[{x['a']:.3f}–{x['b']:.3f}]" for x in bo[:6])})
    return ra


def _zoom_chuyen_canh(cam, chuyen, moi_cat=None, fps=30):
    """1.2.22: chuyển cảnh `zoom` {t, dai, z} → keyframe camera quanh mối cắt (độ phóng z, độ dài dai do AI/kênh ghi).
    1.4.2 (video giật — đo 30/11 trên 19 video lô 25/11: 55/129 mối cắt): bản cũ phóng tới z bằng ease «in» (nhanh nhất SÁT mối cắt)
    rồi thu về bằng ease «out» (nhanh nhất NGAY SAU mối cắt) → vận tốc đổi dấu ở mức lớn nhất trong 1 khung, nền đứng yên nhìn như máy
    giật; keyframe thu về z0 còn đè mất cú zoom của AI ở cùng mối cắt, và lệch mối cắt vài ms → nháy 1 khung. Sửa VẬT LÝ (không đổi
    ý đồ: vẫn đúng z, dai của AI):
      · mốc t bám đúng mối cắt thật gần nhất (≤ 2 khung) — không còn khung kẹt giữa hai keyframe;
      · hai nửa dùng ease «inout»: tới mối cắt với vận tốc ≈ 0, rời mối cắt từ vận tốc ≈ 0 → không đảo chiều đột ngột;
      · AI đã đặt cú zoom tức thì (dai ≤ 2 khung) đúng mối cắt → nửa sau KHÔNG thu về z0 (khung sau cắt là của AI)."""
    zs = [c for c in chuyen if c.get("kieu") == "zoom" and c.get("z") and c.get("dai")]
    if not zs:
        return cam
    from dung import camera as _cam
    khung_ = 1.0 / max(1, fps)
    them = []
    for c in zs:
        t, d = float(c["t"]), float(c["dai"])
        if moi_cat:
            gan = min(moi_cat, key=lambda m: abs(m - t))
            if abs(gan - t) <= 2 * khung_ + 1e-6:
                t = gan
        z0, x0, y0 = _cam.gia_tri_tai(cam, max(0.0, t - d / 2), "linear")
        them.append({"t": round(max(0.0, t - d / 2), 4), "z": min(2.0, z0 * c["z"]), "x": x0, "y": y0, "ease": "inout", "dai": d / 2})
        ai_tai_cat = any(abs(float(k["t"]) - t) <= 2 * khung_ + 1e-6 and float(k.get("dai") or 0) <= 2 * khung_ + 1e-6 for k in cam[1:])
        if not ai_tai_cat:
            them.append({"t": round(t, 4), "z": z0, "x": x0, "y": y0, "ease": "inout", "dai": d / 2})
    # keyframe AI trùng mốc với keyframe chuyển cảnh: của AI đứng SAU (thắng) — sort ổn định giữ thứ tự cam trước them nên đặt them trước
    return sorted(them + cam, key=lambda k: k["t"])


def _mau_kenh(du_an, viec, ho_so, mau_video, gt, may_sua, canh_bao):
    """1.2.24: MÀU KÊNH — người dùng đặt trong hồ sơ (cau-hinh.json → mau_kenh) một lần:
    {bat, lut (tên kho / đường .cube/.3dl), cuong_do 0..1, chuan_hoa_da, ap_lop_video, da_chuan [R,G,B]}.
    - Bật mà công thức KHÔNG có mau_video → máy áp đúng LUT + cường độ đó cho MỌI video của kênh (người dùng đã chọn ở hồ sơ = quyền chỉnh
      màu; không đoán, không đổi theo video) — hết cảnh mỗi video một LUT / một độ mạnh.
    - Công thức CÓ mau_video (người dùng xin chỉnh màu riêng cho video này) → giữ của công thức, chỉ thêm cân da nếu kênh bật.
    - chuan_hoa_da: đo màu da giữa mặt (doc/mau_da) → hệ số nhân đưa về da_chuan của kênh, làm TRƯỚC LUT; kênh chưa có da_chuan →
      video này làm chuẩn (ghi vào hồ sơ, người dùng đặt lại được)."""
    mk = ho_so.get("mau_kenh") if isinstance(ho_so.get("mau_kenh"), dict) else None
    if not mk or mk.get("bat") is False:
        return mau_video
    if not (isinstance(mk.get("da_chuan"), list) and len(mk["da_chuan"]) == 3):
        # ho-so.json là bản chụp lúc mở dự án — video khác của kênh có thể vừa đặt da_chuan vào cau-hinh.json (đo 18/11: 3 video liên tiếp
        # đều tưởng «kênh chưa có màu da chuẩn») → đọc lại bản sống
        song = (chung.doc_json(os.path.join(chung.duong("ho_so"), viec.get("ho_so") or "", "cau-hinh.json"), {}) or {}).get("mau_kenh")
        if isinstance(song, dict) and isinstance(song.get("da_chuan"), list) and len(song["da_chuan"]) == 3:
            mk = dict(mk, da_chuan=song["da_chuan"])
    mv = dict(mau_video) if mau_video else None
    if mv is None and mk.get("lut"):
        pl = gt.kho(mk["lut"], "lut", "mau_kenh", bat_buoc=False)
        if not pl or not str(pl).lower().endswith((".cube", ".3dl")):
            canh_bao.append({"id": "mau_kenh_khong_co_lut", "lop": "mau_video", "thong_tin": True,
                             "mo_ta": f"hồ sơ kênh bật Màu kênh nhưng không đọc được LUT `{mk.get('lut')}` (.cube/.3dl) — video giữ màu gốc; "
                                      "chọn lại LUT ở Hồ sơ → Màu kênh"})
        else:
            mv = {"cuong_do": so(mk.get("cuong_do"), 1.0, 0, 1), "lut": mk["lut"], "duong": pl, "nguon": "mau_kenh"}
            if mk.get("ap_lop_video"):
                mv["ap_lop_video"] = True
            may_sua.append({"lop": "mau_video", "sua": "mau_kenh", "mo_ta": f"áp Màu kênh của hồ sơ: LUT {os.path.basename(str(pl))}, "
                            f"cường độ {mv['cuong_do']:.2f}" + (", cả lớp video" if mv.get("ap_lop_video") else "")})
    if mk.get("chuan_hoa_da"):
        try:
            from doc import mau_da as _md
            da = _md.do_da(du_an)
            if not da:
                canh_bao.append({"id": "mau_kenh_khong_do_da", "lop": "mau_video", "thong_tin": True,
                                 "mo_ta": "Màu kênh bật chuẩn hoá da nhưng video không có khung mặt rõ — không cân da (vẫn áp LUT nếu có)"})
            elif isinstance(mk.get("da_chuan"), list) and len(mk["da_chuan"]) == 3:
                cb = _md.he_so(da, mk["da_chuan"])
                if cb and any(abs(x - 1) > 0.01 for x in cb):
                    mv = dict(mv or {"cuong_do": 0.0}, can_bang=cb)
                    may_sua.append({"lop": "mau_video", "sua": "can_bang", "mo_ta": f"cân da về chuẩn kênh: da {da} → chuẩn {mk['da_chuan']}, "
                                    f"nhân R/G/B {cb} (giữ vùng sáng, trần ±1 stop / ±20 %)"})
            else:
                _ghi_da_chuan(viec.get("ho_so"), da)
                may_sua.append({"lop": "mau_video", "sua": "da_chuan", "mo_ta": f"kênh chưa có màu da chuẩn → lấy video này làm chuẩn {da} "
                                "(các video sau cân về đây; đặt lại ở Hồ sơ → Màu kênh)"})
        except Exception as ex:
            canh_bao.append({"id": "mau_kenh_loi", "lop": "mau_video", "thong_tin": True, "mo_ta": f"không đo được màu da ({type(ex).__name__}: {ex})"})
    return mv


def _ghi_da_chuan(ho_so_ten, da):
    """ghi mau_kenh.da_chuan vào cau-hinh.json của hồ sơ (chỉ khi còn trống — video ghi trước thắng)"""
    if not ho_so_ten:
        return
    p = os.path.join(chung.duong("ho_so"), ho_so_ten, "cau-hinh.json")
    ch = chung.doc_json(p, {}) or {}
    mk = ch.get("mau_kenh") if isinstance(ch.get("mau_kenh"), dict) else None
    if mk is None or (isinstance(mk.get("da_chuan"), list) and len(mk["da_chuan"]) == 3):
        return
    mk["da_chuan"] = list(da)
    ch["mau_kenh"] = mk
    chung.ghi_json(p, ch)


def _kep_vat_ly(ct, may_sua):
    """1.2.24: hai lỗi hợp đồng chỉ là GIỚI HẠN SỐ (không phải gu) mà AI hay ghi lố → máy kẹp, giữ đúng ý AI, ghi may_sua để AI thấy:
    - lop[].z ngoài -10..10 (AI ghi 20/50 nghĩa là "trên cùng"): z chỉ dùng để XẾP CHỒNG, nên đổi sang thứ hạng giữ nguyên thứ tự
      (z > 0 → 1, 2, 3…; z < 0 → -1, -2…; z = 0 / không ghi giữ 0). Quá 10 bậc một phía → kẹp như cũ (có thể trùng bậc).
    - anim.keyframes[].dai ngoài 0..5 → kẹp vào 0..5.
    Đo 17/11 (4 video AI một lần): 3/4 lần máy chặn chỉ vì z — mỗi lần phải gọi AI thêm một lượt."""
    lop = ct.get("lop") if isinstance(ct, dict) else None
    if not isinstance(lop, list):
        return
    def _so(v):
        try:
            return float(v)
        except (TypeError, ValueError):
            return None
    zs = [_so(l.get("z")) if isinstance(l, dict) else None for l in lop]
    if any(z is not None and (z > 10 or z < -10) for z in zs):
        duong = sorted({z for z in zs if z is not None and z > 0})
        am = sorted({z for z in zs if z is not None and z < 0}, reverse=True)
        if len(duong) <= 10 and len(am) <= 10:
            bac = {z: i + 1 for i, z in enumerate(duong)}
            bac.update({z: -(i + 1) for i, z in enumerate(am)})
        else:
            bac = {z: int(max(-10, min(10, round(z)))) for z in duong + am}
        doi = []
        for i, l in enumerate(lop):
            z = zs[i]
            if z is None or z == 0:
                continue
            m = bac[z]
            if m != l.get("z"):
                doi.append(f"{l.get('id') or i}: {l.get('z')}→{m}")
                l["z"] = m
        if doi:
            may_sua.append({"lop": "lop", "sua": "z", "mo_ta": "z ngoài -10..10 → đổi sang thứ hạng xếp chồng, GIỮ NGUYÊN thứ tự trên/dưới: "
                            + ", ".join(doi[:20])})
    kf_doi = []
    for i, l in enumerate(lop):
        kfs = ((l.get("anim") or {}).get("keyframes") if isinstance(l, dict) and isinstance(l.get("anim"), dict) else None)
        if not isinstance(kfs, list):
            continue
        for j, k in enumerate(kfs):
            if isinstance(k, dict) and "dai" in k:
                v = _so(k.get("dai"))
                if v is not None and (v < 0 or v > 5):
                    k["dai"] = max(0.0, min(5.0, v))
                    kf_doi.append(f"{l.get('id') or i}.keyframes[{j}].dai {v:g}→{k['dai']:g}")
    if kf_doi:
        may_sua.append({"lop": "lop", "sua": "keyframes.dai", "mo_ta": "keyframe dai ngoài 0..5 s → kẹp: " + ", ".join(kf_doi[:20])})


def _mep_cat_ai(du_an, ct, cat, may_sua, canh_bao, loi=None):
    """1.2.22: mép cat AI ghi mà còn tiếng nói (cụt chữ — AI chỉ thấy lời theo cụm 0,1 s) → máy dời về chỗ lặng thật gần nhất
    trong khe hai từ (vật lý, không phải gu); mốc giây thành phẩm các lớp dời theo để lời–chữ vẫn khớp. Mép nằm giữa lời nói liền
    (không có chỗ lặng) → không tự dời, báo AI kèm số đo. → cat mới"""
    try:
        from doc import mep as _mep
        ng_ = chung.doc_json(os.path.join(du_an, "doc", "nguon.json")) or {}
        am16 = (ng_.get("chinh") or {}).get("am16") or ng_.get("am16")
        tu_ = (chung.doc_json(os.path.join(du_an, "doc", "loi.json")) or {}).get("tu") or []
        if not (am16 and os.path.isfile(am16) and tu_):
            return cat
        do_ = _mep.Do(am16)
        if os.environ.get("STUDIO_V4") == "1":
            # 1.3.0: mép cắt trong du-an.json là CHÂN LÝ (người hoặc AI đặt; máy đã bám chỗ lặng MỘT lần lúc mép được tạo — v4/du_an/bam_lang.py).
            # Lúc dựng máy KHÔNG dời mép nữa (trước: dựng lại là nối lại lời người dùng vừa cắt) — chỉ ĐO mép còn tiếng cho AI / trình chỉnh sửa.
            con = [x for x in _mep.soi_mep(cat, do_) if x["cut"]]
            if con:
                canh_bao.append({"id": "mep_con_tieng", "lop": "cat", "mo_ta": f"{len(con)} mép cắt còn tiếng nói (không tự dời — nghe lại, muốn sạch thì "
                                 "kéo mép trong trình chỉnh sửa / thao tác của AI): " + ", ".join(f"đoạn {x['doan']} mép {x['mep']} {x['muc_db']:.0f} dB" for x in con[:12])})
            return cat
        moi, doi = _mep.lam_min(cat, tu_, do_)
        if doi:
            _bao_doi_moc(_doi_moc_cong_thuc(ct, cat, moi), may_sua, canh_bao, "dời mép cắt về chỗ lặng")
            may_sua.append({"lop": "cat", "sua": "mep", "mo_ta": f"{len(doi)} mép cắt còn tiếng nói → dời về chỗ lặng thật gần nhất "
                            f"(xa nhất {max(abs(x['den'] - x['tu']) for x in doi) * 1000:.0f} ms); mốc giây các lớp/sfx/camera đã dời theo",
                            "chi_tiet": doi[:20]})
            cat = moi
        # 1.2.24 (A2): BẢO ĐẢM không cắt vào lời đang nói. Mép còn rơi giữa lời sau lượt trên:
        #  - lần ĐẦU của dự án → CHẶN, đưa AI hai cách sạch (giữ thêm lời / bỏ bớt lời, kèm chữ) để AI chọn theo ý câu;
        #  - các lần sau (AI đã được báo một lần) → máy tự dời tới chỗ lặng thật, ưu tiên GIỮ lời (không bỏ chữ AI chọn giữ), báo may_sua.
        ban = _mep.mep_ban(cat, do_, tu_)
        p_chan = os.path.join(du_an, "doc", ".cat-giua-loi.json")
        da_chan = int((chung.doc_json(p_chan) or {}).get("da_chan") or 0)
        if ban and loi is not None and da_chan < 1:
            tp_, moc_ = 0.0, {}
            for k, g in enumerate(cat):
                moc_[(k, "a")] = tp_; tp_ += float(g["b"]) - float(g["a"]); moc_[(k, "b")] = tp_

            def _cach(x, ten):
                c = x.get(ten)
                if not c:
                    return f"{ten}: không có"
                return f"{ten} → {x['mep']}={c['den']:.3f}" + (f" («{c['loi']}»)" if c.get("loi") else " (không đổi chữ)")
            loi.append({"id": "cat_giua_loi", "lop": "cat", "duong": "cat",
                        "mo_ta": f"{len(ban)} mép cat rơi GIỮA LỜI ĐANG NÓI (phía được phát chưa lặng 30 ms; ngưỡng lặng {min(do_.nguong, do_.nen + 6):.0f} dB). "
                                 "Sửa trong `cat` (giây GỐC) theo ý câu — mỗi mép có hai chỗ lặng thật gần nhất: "
                                 + "; ".join(f"[giây {moc_[(x['doan'], x['mep'])]:.2f} thành phẩm · cat[{x['doan']}].{x['mep']}={x['t']:.3f}] "
                                             + _cach(x, "giu_them") + " | " + _cach(x, "bo_bot") for x in ban[:12])
                                 + ". Nói vấp / nói lại thì thường bỏ trọn câu hỏng (bo_bot ở mép ra). Máy chỉ chặn MỘT lần: lần sau còn mép như vậy "
                                   "máy tự dời theo hướng giữ lời."})
            try:
                chung.ghi_json(p_chan, {"da_chan": da_chan + 1, "luc": time.time(), "so_mep": len(ban)})
            except Exception:
                pass
            return cat
        moi2, doi2 = _mep.sach_cat(cat, do_, tu_)
        if doi2:
            _bao_doi_moc(_doi_moc_cong_thuc(ct, cat, moi2), may_sua, canh_bao, "dời mép cắt ra khỏi lời đang nói")
            them = [f"«{x['them_loi']}»" for x in doi2 if x.get("them_loi")]
            bot = [f"«{x['bo_loi']}»" for x in doi2 if x.get("bo_loi")]
            may_sua.append({"lop": "cat", "sua": "mep_lang", "mo_ta": f"{len(doi2)} mép cắt rơi giữa lời đang nói → dời tới chỗ lặng thật gần nhất "
                            f"({sum(1 for x in doi2 if x.get('noi'))} mối nối liền vì không có chỗ lặng giữa hai đoạn)"
                            + (f"; lời được GIỮ THÊM: {', '.join(them[:8])}" if them else "")
                            + (f"; lời BỎ BỚT: {', '.join(bot[:8])}" if bot else "")
                            + " — muốn bỏ trọn câu nói lại thì đặt mép cat ở chỗ ngắt hơi trước/sau câu đó", "chi_tiet": doi2[:20]})
            cat = moi2
        tp, moc = 0.0, {}
        for k, g in enumerate(cat):
            moc[(k, "a")] = tp; tp += float(g["b"]) - float(g["a"]); moc[(k, "b")] = tp
        con = [x for x in _mep.soi_mep(cat, do_) if x["cut"]]
        if con:
            canh_bao.append({"id": "mep_con_tieng", "lop": "cat", "thong_tin": True,
                             "mo_ta": f"{len(con)} mép cắt vẫn nằm giữa lời nói liền (khe hai từ không có chỗ lặng, ngưỡng lặng {do_.nguong:.0f} dB): "
                                      + ", ".join(f"giây {moc[(x['doan'], x['mep'])]:.2f} (đoạn {x['doan']} mép {x['mep']}, {x['muc_db']:.0f} dB)" for x in con[:12])
                                      + " — máy đã mờ 8 ms nên không 'bụp', nhưng chữ có thể nghe cụt: nghe lại, muốn sạch thì dời mép sang chỗ ngắt câu"})
        lm = _mep.lien_mach(cat, do_, tu_)                  # 1.2.24: mối cắt giữa lời liền (± 150 ms không có chỗ lặng) — báo số đo
        if lm:
            canh_bao.append({"id": "moi_cat_lien_mach", "lop": "cat", "thong_tin": True,
                             "mo_ta": f"{len(lm)} mép cắt nằm giữa lời nói liền (± 150 ms quanh mép không xuống dưới nền + 10 dB, nền {do_.nen:.0f} dB): "
                                      + ", ".join(f"giây {moc[(x['doan'], x['mep'])]:.2f} (đoạn {x['doan']} mép {x['mep']}, thấp nhất {x['thap_nhat_db']:.0f} dB)"
                                                  for x in lm[:12])
                                      + " — dời vài trăm ms không sạch được: thường là câu nói lại ngay sau khi vấp. Quyết ở mức CÂU "
                                        "(bỏ trọn câu/cụm bị nói lại tới chỗ ngắt hơi, hoặc che mối cắt bằng cảnh chèn/zoom)"})
    except Exception as ex:
        canh_bao.append({"id": "mep_khong_do", "lop": "cat", "thong_tin": True, "mo_ta": f"không đo được mép cắt ({type(ex).__name__}: {ex})"})
    return cat


FPS_CHUAN = (24000 / 1001, 24, 25, 30000 / 1001, 30, 48, 50, 60000 / 1001, 60)


def _fps_chuan(v):
    """1.2.23 (F-03): fps (số / chuỗi '30000/1001') → fps ra: gần một fps chuẩn (lệch ≤ 0,3 %) thì lấy đúng giá trị chuẩn
    (23.976 → 24000/1001), không thì làm tròn 3 số; kẹp [10, 60]. Không phải số → None."""
    if isinstance(v, str) and "/" in v:
        try:
            a_, b_ = v.split("/", 1)
            v = float(a_) / float(b_)
        except (ValueError, ZeroDivisionError):
            return None
    v = so(v)
    if v is None or v <= 0:
        return None
    v = min(60.0, max(10.0, v))
    gan = min(FPS_CHUAN, key=lambda c: abs(c - v))
    if abs(gan - v) / gan <= 0.003:
        return int(gan) if float(gan).is_integer() else round(gan, 6)
    return round(v, 3)


def _ti_le_khung(v, canh):
    """1.2.23 (F-02): vi_tri.w/h → tỉ lệ khung (0 < v ≤ 1 giữ nguyên; v > 1 = pixel → chia cạnh khung); thiếu/sai → 0"""
    v = so(v, 0)
    if v <= 0:
        return 0.0
    return v if v <= 1 else v / float(max(1, canh or 1))


def _tep_loi_doc(du_an, duong):
    """X-LOIDOC: đường tệp lời đọc AI ghi → đường tuyệt đối tồn tại | None. Nhận đường tuyệt đối, ~, hoặc tương đối thư mục dự án; thử cả dạng
    Unicode NFC/NFD (macOS lưu tên có dấu dạng NFD, AI/người dùng gõ NFC) và bỏ ngoặc kép thừa. Không tra kho (lời đọc là tệp cụ thể)."""
    import unicodedata
    if not isinstance(duong, str) or not duong.strip():
        return None
    g = os.path.expanduser(duong.strip().strip('"').strip("'"))
    if g.lower().startswith("file://"):
        g = g[7:]
    ung = []
    for dang in (g, unicodedata.normalize("NFC", g), unicodedata.normalize("NFD", g)):
        ung.append(dang if os.path.isabs(dang) else os.path.join(du_an, dang))
    for p in ung:
        if os.path.isfile(p):
            return os.path.abspath(p)
    # thư mục cha có tên chuẩn hoá khác dạng với tệp → so từng mục trong thư mục theo NFC
    for p in ung[:1]:
        cha, ten = os.path.split(p)
        try:
            for f in os.listdir(cha):
                if unicodedata.normalize("NFC", f) == unicodedata.normalize("NFC", ten) and os.path.isfile(os.path.join(cha, f)):
                    return os.path.abspath(os.path.join(cha, f))
        except OSError:
            pass
    return None


def _loi_doc_chuan(du_an, am_ai, dur, che_do_pd, may_sua, loi, canh_bao, Q):
    """X-LOIDOC (A-04/E-02/F-20): am.loi_doc[{duong, tu, den?, bat_dau?, db?, thay_giong_goc?}] → danh sách đoạn lời đọc cho dung/am.py:
    {duong (tuyệt đối), tu, den (giây thành phẩm, đã giải: bỏ den = hết tệp), bat_dau, db (−12..6, lệch so với mức giọng đích giong_lufs),
    thay_giong_goc, dur_tep}. Tệp không có / không có tiếng → lỗi chặn rõ cho AI; tu ≥ 0, den > tu, kẹp trong thời lượng thành phẩm; các đoạn
    chồng nhau được phép nhưng báo AI (canh_bao loi_doc_chong)."""
    ra = []
    ds_ = am_ai.get("loi_doc")
    if ds_ is None:
        return ra
    if not isinstance(ds_, list):
        loi.append({"id": "hop_dong", "lop": "am.loi_doc", "duong": "am.loi_doc", "mo_ta": "am.loi_doc phải là mảng [{duong, tu, den?, bat_dau?, db?, thay_giong_goc?}]"})
        return ra
    for i, ld in enumerate(ds_):
        Dl = f"am.loi_doc[{i}]"
        if not isinstance(ld, dict):
            loi.append({"id": "hop_dong", "lop": "am.loi_doc", "duong": Dl, "mo_ta": f"{Dl} phải là object {{duong, tu, den?, bat_dau?, db?, thay_giong_goc?}}"})
            continue
        if not ld.get("duong"):
            Q.bat_buoc(f"{Dl}.duong", "đoạn lời đọc cần `duong` = đường dẫn tệp âm thanh (tệp Giọng nói AI / tệp người dùng gửi)")
            continue
        p = _tep_loi_doc(du_an, ld.get("duong"))
        if not p:
            loi.append({"id": "tai_nguyen_khong_co", "lop": "am.loi_doc", "duong": f"{Dl}.duong",
                        "mo_ta": f"tệp lời đọc `{str(ld.get('duong'))[:200]}` không có trên máy — ghi đường dẫn TUYỆT ĐỐI của tệp (hoặc tương đối thư mục dự án); "
                                 "tệp giọng vừa tạo mà không thấy thì tạo lại giọng"})
            continue
        info = chung.ffprobe(p)
        if not (info or {}).get("co_am"):
            try:
                ly_ = chung.ly_do_ffprobe(p) if info is None else "tệp không có luồng âm thanh"
            except Exception as ex:
                ly_ = f"{type(ex).__name__}: {ex}"
            loi.append({"id": "tai_nguyen_khong_co", "lop": "am.loi_doc", "duong": f"{Dl}.duong",
                        "mo_ta": f"tệp `{os.path.basename(p)}` không dùng làm lời đọc được: {str(ly_ or 'không đọc được')[:200]} (hỏng / không phải tệp âm thanh)"})
            continue
        info = info or {}
        dur_tep = so(info.get("dur"), 0, 0) or 0.0
        tu = so(ld.get("tu"))
        if tu is None:
            Q.bat_buoc(f"{Dl}.tu", "giây THÀNH PHẨM bắt đầu lời đọc (số ≥ 0)")
            continue
        if tu < 0:
            may_sua.append({"lop": "am.loi_doc", "sua": "giay", "tu": tu, "den": 0, "mo_ta": f"{Dl}.tu < 0 → 0"})
            tu = 0.0
        if dur and tu >= dur - 0.02:
            loi.append({"id": "thoi_gian", "lop": "am.loi_doc", "duong": f"{Dl}.tu", "t": tu, "mo_ta": f"{Dl}.tu = {tu:.2f}s nằm ngoài video ({dur:.2f}s)"})
            continue
        bd = so(ld.get("bat_dau"), 0, 0)
        if dur_tep and bd >= dur_tep - 0.02:
            loi.append({"id": "thoi_gian", "lop": "am.loi_doc", "duong": f"{Dl}.bat_dau", "mo_ta": f"{Dl}.bat_dau = {bd:.2f}s ≥ độ dài tệp ({dur_tep:.2f}s)"})
            continue
        con = (dur_tep - bd) if dur_tep else None
        thay = ld.get("thay_giong_goc") is True
        den = so(ld.get("den"))
        if den is None:
            if con is None:
                den = dur
                canh_bao.append({"id": "loi_doc_khong_do", "lop": "am.loi_doc", "thong_tin": True,
                                 "mo_ta": f"{Dl}: không đo được độ dài tệp `{os.path.basename(p)}` → đoạn lời đọc tới hết video; ghi `den` nếu cần"})
            else:
                den = tu + con
        elif den <= tu:
            loi.append({"id": "thoi_gian", "lop": "am.loi_doc", "duong": f"{Dl}.den", "t": tu, "mo_ta": f"{Dl}: den ({den}) phải > tu ({tu})"})
            continue
        elif con is not None and den - tu > con + 0.05:
            if thay:
                canh_bao.append({"id": "loi_doc_het_tep", "lop": "am.loi_doc", "thong_tin": True,
                                 "mo_ta": f"{Dl}: tệp chỉ còn {con:.2f}s sau bat_dau → lời đọc hết ở giây {tu + con:.2f}; tới den {den:.2f} là KHOẢNG LẶNG "
                                          "(tiếng gốc đang tắt vì thay_giong_goc)"})
            else:
                may_sua.append({"lop": "am.loi_doc", "sua": "giay", "tu": den, "den": round(tu + con, 3),
                                "mo_ta": f"{Dl}: tệp hết trước den → den = {tu + con:.2f}s (hết tệp)"})
                den = tu + con
        if dur and den > dur + 0.02:
            may_sua.append({"lop": "am.loi_doc", "sua": "giay", "tu": den, "den": round(dur, 3), "mo_ta": f"{Dl}.den vượt thời lượng video {dur:.2f}s → cắt"})
            den = dur
        db_ai = ld.get("db")
        db = so(db_ai, 0, -12, 6)
        if db_ai is not None and so(db_ai) is not None and abs(so(db_ai) - db) > 1e-9:
            may_sua.append({"lop": "am.loi_doc", "sua": "db", "tu": db_ai, "den": db, "mo_ta": f"{Dl}.db ngoài −12..6 dB → {db}"})
        ra.append({"duong": p, "tu": round(tu, 3), "den": round(den, 3), "bat_dau": round(bd, 3), "db": db, "thay_giong_goc": thay,
                   "dur_tep": round(dur_tep, 3) if dur_tep else None})
    ra.sort(key=lambda x: x["tu"])
    chong = [(a, b) for a, b in zip(ra, ra[1:]) if b["tu"] < a["den"] - 0.02]
    if chong:
        canh_bao.append({"id": "loi_doc_chong", "lop": "am.loi_doc", "thong_tin": True,
                         "mo_ta": f"{len(chong)} chỗ hai đoạn lời đọc CHỒNG nhau: " + "; ".join(f"[{a['tu']:.2f}–{a['den']:.2f}] với [{b['tu']:.2f}–{b['den']:.2f}]"
                                                                                       for a, b in chong[:6]) + " — hai giọng sẽ nói cùng lúc; cố ý thì giữ, không thì dời tu/den"})
    if any(x["thay_giong_goc"] for x in ra) and che_do_pd not in (None, "tat"):
        canh_bao.append({"id": "loi_doc_phu_de", "lop": "am.loi_doc", "thong_tin": True,
                         "mo_ta": "phụ đề máy làm theo LỜI GỐC của video: trong các đoạn thay_giong_goc tiếng gốc tắt nhưng phụ đề vẫn là lời gốc — muốn chữ theo "
                                  "lời đọc thì ghi lớp chữ, tắt phụ đề (phu_de.che_do tat) hoặc dùng phu_de.an_khi_lop_chu; video CHỈ có lời đọc thì ghép giọng vào "
                                  "hình thành clip rồi bắt đầu việc mới với clip đó (máy nghe lời, làm phụ đề theo giọng)"})
    return ra


def _nhip_so(ctd, Q, ten_ai):
    """1.2.23 (F-12/F-13): nhịp cắt lặng đưa cho doc.cat.de_xuat. Thứ tự: số AI ghi (cat_tu_dong.lang_toi_da + lang_giu) → TÊN AI chọn
    (nhanh|vua|cham) → số trong quyết định kênh (cat.lang_toi_da + cat.lang_giu) → tên kênh (cat.nhip) → None (chưa chọn: máy KHÔNG cắt).
    Trường riêng cat_dem / bo_lap / doan_toi_thieu: AI → kênh; có thì gửi dạng dict (tên làm nền + trường đè)."""
    ctd = ctd if isinstance(ctd, dict) else {}
    kenh = Q.tuy("cat") if Q is not None else None
    kenh = kenh if isinstance(kenh, dict) else {}

    def co_so(d):
        return isinstance(d.get("lang_toi_da"), (int, float)) and isinstance(d.get("lang_giu"), (int, float)) \
            and not isinstance(d.get("lang_toi_da"), bool) and not isinstance(d.get("lang_giu"), bool)

    def lay(k):
        return ctd.get(k) if ctd.get(k) is not None else kenh.get(k)
    goc = None
    for d in ((ctd if co_so(ctd) else None), ten_ai, (kenh if co_so(kenh) else None), str(kenh.get("nhip") or "").lower()):
        if isinstance(d, dict):
            goc = {"lang_toi_da": round(max(0.1, float(d["lang_toi_da"])), 3), "lang_giu": round(max(0.0, float(d["lang_giu"])), 3)}
            break
        if d in ("nhanh", "vua", "cham"):
            goc = d
            break
    if goc is None:
        return None
    de = {}
    if isinstance(lay("cat_dem"), bool):
        de["cat_dem"] = lay("cat_dem")
    if isinstance(lay("bo_lap"), bool):
        de["bo_lap"] = lay("bo_lap")
    if isinstance(lay("doan_toi_thieu"), (int, float)) and not isinstance(lay("doan_toi_thieu"), bool):
        de["doan_toi_thieu"] = round(max(0.0, float(lay("doan_toi_thieu"))), 3)
    if isinstance(goc, dict):
        goc["cat_dem"] = True                        # như 1.2.22 khi AI ghi số mà bỏ cat_dem; de (AI/kênh ghi) đè ngay dưới
        goc.update(de)
        return goc
    return dict(nhip=goc, **de) if de else goc


# ---------------------------------------------------------------- chính
def chuan_hoa(du_an, cong_thuc):
    """→ (ke_hoach, loi_chan[]). Ghi du_an/ke-hoach.json (có "quyet_dinh" = bản quyết định kênh đã dùng)."""
    du_an = os.path.abspath(du_an)
    if isinstance(cong_thuc, str):
        cong_thuc = chung.doc_json(cong_thuc) or {}
    ct = cong_thuc if isinstance(cong_thuc, dict) else {}
    viec = chung.doc_json(os.path.join(du_an, "viec.json")) or {}
    cfg = chung.cau_hinh()
    ho_so = chung.doc_json(os.path.join(chung.duong("ho_so"), viec.get("ho_so") or "", "ho-so.json")) or {}
    may_sua, loi, tra_kho, canh_bao = [], [], [], []

    # --- khung, fps
    khung = ct.get("khung") or viec.get("khung") or cfg.get("khung_mac_dinh") or [1080, 1920]
    try:
        W, H = int(khung[0]), int(khung[1])
    except Exception:
        W, H = 1080, 1920
    if viec.get("khung") and [W, H] != [int(viec["khung"][0]), int(viec["khung"][1])]:
        # 1.2.23 (E-03 đợt 2): AI ĐỔI ĐƯỢC khung bằng `khung` trong công thức — cau_noi._ap_khung_cong_thuc ghi khung đó vào viec.json trước
        # bước này. Còn lệch chỉ vì: cạnh lẻ (đã làm chẵn), ngoài miền / không phải số (giữ khung việc), hoặc chưa qua bước trộn của Studio.
        vk = [int(viec["khung"][0]), int(viec["khung"][1])]
        if 16 <= W <= 8192 and 16 <= H <= 8192 and [W // 2 * 2, H // 2 * 2] == vk:
            ly = f"khung công thức {W}×{H} làm chẵn cạnh → {vk[0]}×{vk[1]} (bộ mã hoá yuv420p cần cạnh chẵn)"
        elif not (16 <= W <= 8192 and 16 <= H <= 8192) or not isinstance(ct.get("khung"), (list, tuple)):
            ly = (f"`khung` trong công thức ({ct.get('khung')}) không dùng được — cần [W, H] số nguyên chẵn 16..8192; dựng theo khung hiện tại "
                  f"của việc {vk[0]}×{vk[1]}. Muốn khung khác: ghi lại `khung` hợp lệ")
        else:
            ly = (f"khung công thức {W}×{H} chưa được áp vào việc (việc đang {vk[0]}×{vk[1]}) — chạy lại bước trộn của Studio để máy áp "
                  f"khung công thức (và in phần hình gốc bị cắt); lần này dựng theo khung việc")
        may_sua.append({"lop": "khung", "sua": "khung", "tu": [W, H], "den": viec["khung"], "mo_ta": ly})
        W, H = vk
    fps = int(so(viec.get("fps") or cfg.get("fps_mac_dinh") or 30, 30, 10, 60))

    # --- QUYẾT ĐỊNH KÊNH + hợp đồng công thức (hop_dong) — trước khi điền
    qd, nguon_qd, qd_loi = nap_quyet_dinh(du_an, viec, loi)
    Q = QuyetDinh(qd, du_an, im=qd_loi, may_sua=may_sua)
    tin_qd = hop_dong.tin_bo_qua(du_an) if hasattr(hop_dong, "tin_bo_qua") else None
    if tin_qd:                                         # E-04 vòng 3: tệp quyết định của dự án bị bỏ qua → AI thấy lý do (không im lặng)
        canh_bao.append({"id": "quyet_dinh_du_an_bo_qua", "lop": "quyet_dinh", "thong_tin": True, "mo_ta": tin_qd})
    _kep_vat_ly(ct, may_sua)                           # 1.2.24: z/keyframe ngoài miền → máy kẹp giữ nguyên ý (không phải gọi AI lại)
    hd = hop_dong.kiem_cong_thuc(ct, (W, H))
    for l in hd["loi"]:
        loi.append({"id": "hop_dong", "lop": (l.get("duong") or "").split(".")[0] or "cong_thuc", "duong": l.get("duong"), "ma": l.get("ma"),
                    "mo_ta": f"{l.get('duong')}: {l.get('goi_y')}"})
    for c in hd["canh_bao"]:
        canh_bao.append({"id": "hop_dong_" + str(c.get("ma")), "lop": c.get("duong"), "thong_tin": True, "mo_ta": f"{c.get('duong')}: {c.get('goi_y')}"})

    # --- BẢN SẮC KÊNH áp bằng MÁY: trường AI bỏ trống lấy từ bài học/Style Spec đang bật (ánh xạ, không chấm điểm) — trước quyết định
    try:
        spec_ap = None
        p_mau = os.path.join(du_an, "mau", "style-spec.json")             # 1.2.22: mẫu GẮN TRONG TIN NHẮN → chỉ việc này, thắng bản sắc kênh
        if viec.get("mau_video") and (viec.get("mau_muc") or "lay_y") != "tham_khao" and os.path.isfile(p_mau):
            spec_ap = chung.doc_json(p_mau)
            if isinstance(spec_ap, dict):
                may_sua.append({"lop": "phong_cach", "sua": "spec_mau", "mo_ta": "áp Style Spec của video mẫu gắn trong tin nhắn (chỉ video này) cho trường AI bỏ trống — trước bài học/bản sắc kênh"})
                if not cho_lay_mau_mau(viec.get("yeu_cau")):           # luật anh 12/11: màu + font giữ của KÊNH, trừ khi câu lệnh cho lấy
                    spec_ap = json.loads(json.dumps(spec_ap))
                    spec_ap.pop("palette", None)
                    for v_ in (spec_ap.get("type_scale") or {}).values():
                        if isinstance(v_, dict):
                            for k_ in ("font_goi_y", "mau", "font"):
                                v_.pop(k_, None)
                    if isinstance(spec_ap.get("type_scale"), dict):
                        spec_ap["type_scale"].pop("nhom_font", None)
                    may_sua.append({"lop": "phong_cach", "sua": "mau_font_kenh", "mo_ta": "màu + font giữ của kênh (câu lệnh không cho lấy màu/font của mẫu)"})
            else:
                spec_ap = None
        if viec.get("mau_video") and (viec.get("mau_muc") or "lay_y") != "tham_khao" and not ((ct.get("y_do") or {}) if isinstance(ct.get("y_do"), dict) else {}).get("hoc_mau"):
            canh_bao.append({"id": "thieu_hoc_mau", "lop": "y_do", "thong_tin": True,
                             "mo_ta": "việc có video mẫu nhưng y_do chưa có `hoc_mau` [{quy_tac, ap_vao, khac_mau}] — ghi để người dùng thấy học được gì từ mẫu"})
        if not spec_ap and viec.get("goi"):
            from phong_cach import ap as _apg
            spec_ap = _apg.spec_cho(viec["goi"])
        if not spec_ap:                                    # bài học đang BẬT mới nhất (tab Học) thắng bản nháp/góp ý
            tm_hs = os.path.join(chung.duong("ho_so"), viec.get("ho_so") or "")
            bai = sorted(glob.glob(os.path.join(tm_hs, "hoc", "*.json")), key=os.path.getmtime, reverse=True)
            for f_ in bai:
                b_ = chung.doc_json(f_, {}) or {}
                if b_.get("bat", True) and isinstance(b_.get("style_spec"), dict):
                    spec_ap = b_["style_spec"]; break
        if not spec_ap:
            spec_ap = chung.doc_json(os.path.join(chung.duong("ho_so"), viec.get("ho_so") or "", "style-spec.json"))
        if spec_ap:
            from hoc import ap_spec as _aps
            ct = json.loads(json.dumps(ct))
            _aps.ap_vao_cong_thuc(ct, spec_ap, ghi=may_sua, qd=qd)
    except Exception as ex:
        may_sua.append({"lop": "phong_cach", "sua": "ban_sac", "mo_ta": f"không áp được bản sắc kênh: {ex}"})

    # --- nguồn
    nguon = []
    nguon_cache = chung.doc_json(os.path.join(du_an, "doc", "nguon-ffprobe.json")) or {}
    doi = False
    for i, n in enumerate(viec.get("nguon") or []):
        p = n.get("duong") if isinstance(n, dict) else str(n)
        k = f"{p}|{chung.bam(p) if os.path.isfile(p) else ''}"
        info = nguon_cache.get(k)
        if not info:
            info = chung.ffprobe(p) if os.path.isfile(p) else None
            info = info or {"dur": 0, "w": 0, "h": 0, "fps": 30, "co_am": False}
            nguon_cache[k] = info
            doi = True
        nguon.append({"i": i, "duong": p, "vai": (n.get("vai") if isinstance(n, dict) else "chinh") or "chinh", "dur": float(info.get("dur") or 0),
                      "w": info.get("w", 0), "h": info.get("h", 0), "fps": info.get("fps", 30), "co_am": info.get("co_am", False)})
    if doi:
        chung.ghi_json(os.path.join(du_an, "doc", "nguon-ffprobe.json"), nguon_cache)

    def dur_nguon(src):
        return nguon[src]["dur"] if 0 <= src < len(nguon) else 0.0

    # --- xuất: khổ ra (cạnh ngắn 1080|1440|2160) + fps (AI ghi / giữ fps nguồn — 1.2.23) — theo viec.json xuat_4k / giu_fps hoặc công thức `xuat`
    xu_ai = ct.get("xuat") if isinstance(ct.get("xuat"), dict) else {}
    cao = xu_ai.get("cao") or (2160 if viec.get("xuat_4k") else None)
    xuat = {}
    if cao:
        c_ = int(so(cao, 1080))
        c_ = min((1080, 1440, 2160), key=lambda v: abs(v - c_))
        if c_ != int(so(cao, 1080)):
            may_sua.append({"lop": "xuat", "sua": "cao", "tu": cao, "den": c_, "mo_ta": "xuat.cao chỉ nhận 1080|1440|2160"})
        # 1.2.23 (D-12): CHẶN VẬT LÝ — không phóng quá cỡ nguồn. Cạnh ngắn của nguồn chính (ffprobe; không có hình thì nguồn có hình lớn nhất)
        # < mức xuất → lấy mức chuẩn lớn nhất ≤ cạnh nguồn (không dưới khung việc). xuat_4k từ lời "chất lượng gốc" với nguồn 1440p → 1440, không 2160.
        co_hinh = [n for n in nguon if so(n.get("w"), 0) > 0 and so(n.get("h"), 0) > 0]
        n_hinh = next((n for n in co_hinh if n.get("vai") == "chinh"), None) or (max(co_hinh, key=lambda n: min(n["w"], n["h"])) if co_hinh else None)
        canh_nguon = int(min(n_hinh["w"], n_hinh["h"])) if n_hinh else 0
        if canh_nguon and c_ > max(canh_nguon, min(W, H)):
            c2 = max([v for v in (1080, 1440, 2160) if v <= canh_nguon] or [min(W, H)])
            may_sua.append({"lop": "xuat", "sua": "cao", "tu": c_, "den": c2,
                            "mo_ta": f"xuất {c_} nhưng nguồn chỉ {canh_nguon}p (cạnh ngắn) → {c2}: không phóng to quá cỡ nguồn "
                                     f"(phóng không nét hơn, chỉ dựng chậm + tệp to){' — cờ xuat_4k của việc' if not xu_ai.get('cao') else ''}"})
            c_ = c2
        elif not canh_nguon and not xu_ai.get("cao"):
            canh_bao.append({"id": "xuat_khong_do_nguon", "lop": "xuat", "thong_tin": True,
                             "mo_ta": f"việc bật xuất {c_} nhưng không đo được cỡ hình nguồn (ffprobe) — máy không chặn phóng; nguồn nhỏ hơn thì ghi xuat.cao"})
        if c_ != min(W, H):
            xuat["cao"] = c_
    # 1.2.23 (F-03): fps ra = đúng fps AI ghi / fps nguồn chính khi giữ fps (24/25/30/50/60, 23.976/29.97/59.94 giữ đúng phân số) —
    # trước ép 30|60 nên nguồn 25/50 fps (PAL) bị lặp khung, giật. Trên 60 → 60 (giới hạn nền tảng, báo may_sua).
    f_ai, nguon_fps = xu_ai.get("fps"), "ai"
    # 1.4.2 (L06-5): AI không ghi fps → MẶC ĐỊNH THEO NGUỒN (không còn số 30 cố định của việc): nguồn 24 ra 24 (không judder 3:2),
    # 25 ra 25; nguồn 48/50/60 (quay nhanh) ra đúng một nửa — mỗi khung ra = 2 khung nguồn, không lặp/rơi khung. AI/khách muốn khác thì ghi xuat.fps.
    if f_ai is None and nguon:
        n_chinh = next((n for n in nguon if n.get("vai") == "chinh"), nguon[0])
        f_ng = so(n_chinh.get("fps"), 0)
        if f_ng:
            f_ai, nguon_fps = (f_ng / 2 if f_ng > 45 and not viec.get("giu_fps") else f_ng), "nguon"
        elif viec.get("giu_fps"):
            may_sua.append({"lop": "xuat", "sua": "fps", "tu": n_chinh.get("fps"), "den": None, "mo_ta": "giữ fps nhưng không đo được fps nguồn chính → theo fps của việc"})
    if xu_ai.get("khu_nhay") is True:                     # 1.4.2: AI chọn khử nháy đèn (máy chỉ đo và đưa số ở tóm tắt)
        xuat["khu_nhay"] = True
    if f_ai is not None:
        f_ = _fps_chuan(f_ai)
        if f_ is None:
            loi.append({"id": "hop_dong", "lop": "xuat", "duong": "xuat.fps", "mo_ta": f"xuat.fps `{f_ai}` không phải số"})
        else:
            if so(f_ai, 0) > 60.5:
                may_sua.append({"lop": "xuat", "sua": "fps", "tu": f_ai, "den": f_, "mo_ta": f"fps {'nguồn' if nguon_fps == 'nguon' else 'AI ghi'} {so(f_ai, 0):g} > 60 → xuất 60 (giới hạn nền tảng)"})
            xuat["fps"] = f_
            fps = f_

    # --- cat (nhịp cắt lặng: công thức cat_tu_dong.nhip → quyết định cat.nhip → thieu_truong)
    cat_goc = ct.get("cat")
    nguon_cat = "ai"
    nhip_dung = None
    if not isinstance(cat_goc, list) or not cat_goc:
        dx = chung.doc_json(os.path.join(du_an, "doc", "cat-de-xuat.json")) or {}
        ctd = ct.get("cat_tu_dong") if isinstance(ct.get("cat_tu_dong"), dict) else {}
        nhip_ai = str(ctd.get("nhip") or ct.get("nhip") or "").lower()           # cong-thuc.nhip (A1) hoặc cat_tu_dong.nhip
        nhip_dung = _nhip_so(ctd, Q, nhip_ai if nhip_ai in ("nhanh", "vua", "cham") else None)
        if nhip_dung is None and dx.get("giu") and dx.get("co_loi", True):
            # 1.2.22: nhịp cắt là LỰA CHỌN (gu) → AI/kênh phải chọn; máy không lặng lẽ áp nhịp "vua"
            Q.bat_buoc("cat_tu_dong.nhip", "chọn nhịp cắt lặng cho video này: cat_tu_dong {nhip: nhanh|vua|cham} hoặc {lang_toi_da, lang_giu (giây)} "
                                           "(+ tuỳ chọn cat_dem, bo_lap, doan_toi_thieu) — hoặc tự ghi `cat`, hoặc đặt cho cả kênh trong quyết định "
                                           "cat {nhip | lang_toi_da + lang_giu, cat_dem, bo_lap, doan_toi_thieu}")
        # 1.2.23 (F-13): mốc giây trong cong-thuc.json AI viết theo dòng thời gian LÚC ĐỌC (giu_doc của cat-de-xuat; tệp cũ không có → giu
        # hiện tại). chuan_hoa không ghi lại cong-thuc.json, nên MỖI lần chuẩn hoá đều dời từ giu_doc → giu đang dùng — không dựa vào
        # việc nhịp mới khác nhịp đã ghi (vòng 1: lần chuẩn hoá thứ hai cùng công thức thấy cùng nhịp → không dời → lệch đúng phần đã cắt).
        giu_ai = dx.get("giu_doc") if isinstance(dx.get("giu_doc"), list) and dx.get("giu_doc") else (dx.get("giu") or [])
        if nhip_dung and nhip_dung != dx.get("nhip") and dx.get("giu"):
            # nhịp khác đề xuất đã có → tính lại đề xuất (giữ giu_doc = dòng thời gian AI đã đọc)
            try:
                from doc import cat as _catm
                ng_ = chung.doc_json(os.path.join(du_an, "doc", "nguon.json")) or {}
                am16 = (ng_.get("chinh") or {}).get("am16") or ng_.get("am16")
                _catm.de_xuat(os.path.join(du_an, "doc", "loi.json"), am16, du_an, nhip=nhip_dung, giu_doc=giu_ai)
                dx = chung.doc_json(os.path.join(du_an, "doc", "cat-de-xuat.json")) or {}
                may_sua.append({"lop": "cat", "sua": "nhip", "den": nhip_dung, "mo_ta": f"nhịp cắt `{nhip_dung}`: {dx.get('dur_goc')}s → {dx.get('dur_sau')}s"})
            except Exception as ex:
                may_sua.append({"lop": "cat", "sua": "nhip", "mo_ta": f"không đổi được nhịp cắt ({ex}) — giữ đề xuất cũ"})
                canh_bao.append({"id": "nhip_cat_loi", "lop": "cat", "mo_ta": f"không tính lại được cắt theo nhịp `{nhip_dung}` ({type(ex).__name__}: {ex}) — "
                                 f"video đang theo đề xuất cũ ({dx.get('dur_sau')}s{', CHƯA cắt' if not dx.get('nhip') else ''}); ghi `cat` tự cắt hoặc chạy lại"})
        giu_dx = dx.get("giu") or []
        if giu_ai and giu_dx and _khoa_giu(giu_ai) != _khoa_giu(giu_dx):
            # DỜI mọi mốc giây thành phẩm của công thức từ dòng thời gian AI đọc sang dòng thời gian đã cắt (lặp lại được mỗi lần chuẩn hoá)
            _bao_doi_moc(_doi_moc_cong_thuc(ct, giu_ai, giu_dx), may_sua, canh_bao, "cắt theo nhịp")
            may_sua.append({"lop": "cat", "sua": "doi_moc", "mo_ta": f"mốc giây trong cong-thuc.json theo dòng thời gian lúc đọc ({_tong_giu(giu_ai):.2f}s) → máy dời sang "
                            f"dòng thời gian đã cắt ({_tong_giu(giu_dx):.2f}s) mỗi lần chuẩn hoá; KHÔNG tự dời tay trong công thức (sẽ bị dời hai lần)"})
        if dx.get("lap_bo"):                         # 1.2.23 (F-12): lời đã bị bỏ vì lặp — AI thấy để tắt (bo_lap=false) nếu là câu song song cố ý
            lb = dx["lap_bo"]
            canh_bao.append({"id": "cat_bo_lap", "lop": "cat", "thong_tin": True, "so": len(lb),
                             "mo_ta": f"máy bỏ {len(lb)} câu/cụm vì nói lặp: " + "; ".join(f"[{x['a']:.1f}–{x['b']:.1f}s gốc] «{x['txt'][:60]}»" for x in lb[:8])
                                      + (" …" if len(lb) > 8 else "") + " — câu cố ý lặp (nhấn mạnh) thì ghi cat_tu_dong.bo_lap=false"})
        cat_goc = dx.get("giu") or []
        nguon_cat = "de_xuat"
    if not cat_goc:
        cat_goc = [{"src": 0, "a": 0.0, "b": dur_nguon(0)}]
        nguon_cat = "toan_bo"
    cat = []
    for c in cat_goc:
        if not isinstance(c, dict):
            continue
        src = int(so(c.get("src", 0), 0, 0))
        a, b = so(c.get("a", 0), 0, 0), so(c.get("b", 0), 0, 0)
        dn = dur_nguon(src)
        if src >= len(nguon):
            loi.append({"id": "thoi_gian", "lop": "cat", "t": a, "mo_ta": f"cat dùng src {src} nhưng chỉ có {len(nguon)} nguồn"})
            continue
        if dn > 0 and b > dn + 0.05:
            may_sua.append({"lop": "cat", "sua": "giay", "tu": b, "den": round(dn, 3), "mo_ta": f"cat b={b} vượt thời lượng nguồn {dn:.2f}s → cắt bớt"})
            b = dn
        if b - a < 0.04:
            loi.append({"id": "thoi_gian", "lop": "cat", "t": a, "mo_ta": f"đoạn cat [{a}, {b}] rỗng hoặc b ≤ a"})
            continue
        cat.append({"src": src, "a": round(a, 3), "b": round(b, 3)})
    if cat and nguon_cat == "ai":
        cat = _mep_cat_ai(du_an, ct, cat, may_sua, canh_bao, loi)
    elif cat and nguon_cat == "de_xuat":
        # 1.2.24 (A2): mối cắt MÁY tự đề xuất (cat_tu_dong) cũng phải nằm ở chỗ lặng thật — máy tự dời (không chặn AI: không phải lựa
        # chọn của AI). Đo lô 18/11: 1/23 mối của bản giao 0098 (máy đề xuất) còn rơi sát đuôi tiếng.
        cat = _mep_cat_ai(du_an, ct, cat, may_sua, canh_bao, None)
    if cat:
        cat = _luong_tu_cat(cat, fps, may_sua)
    if not cat:
        loi.append({"id": "thoi_gian", "lop": "cat", "t": 0, "mo_ta": "không còn đoạn cat nào hợp lệ"})
        dur = dur_nguon(0)
    else:
        dur = round(dur_cat(cat), 3)

    # --- phong cách: màu (AI → hồ sơ khoá → quyết định bang_mau → thieu_truong), font (AI → hồ sơ khoá → quyết định font → thieu_truong)
    pc_ai = ct.get("phong_cach") if isinstance(ct.get("phong_cach"), dict) else {}
    bm = Q.lay("bang_mau", "phong_cach") if Q.co() else None
    pc = {"font": {}, "cam_giac": str(pc_ai.get("cam_giac") or "")}
    for k_ct, k_qd in (("mau_nhan", "nhan"), ("mau_nhan2", "nhan2"), ("mau_sang", "sang"), ("mau_toi", "toi")):
        m = mau_chuan(pc_ai.get(k_ct))
        if m is None and isinstance(bm, dict):
            m = mau_chuan(bm.get(k_qd))
        if m is None:
            Q.bat_buoc(f"phong_cach.{k_ct}", "quyết định kênh bang_mau = null (hoặc chưa có) → mỗi video AI phải ghi phong_cach.mau_nhan/mau_nhan2/mau_sang/mau_toi")
        pc[k_ct] = m
    mau_hs = ho_so.get("mau") if isinstance(ho_so.get("mau"), dict) else {}
    if mau_hs.get("khoa") and mau_chuan(mau_hs.get("nhan")):
        mk = mau_chuan(mau_hs["nhan"])
        if mk != pc["mau_nhan"]:
            may_sua.append({"lop": "phong_cach", "sua": "mau_khoa", "tu": pc["mau_nhan"], "den": mk, "mo_ta": "hồ sơ khoá màu nhấn → dùng màu khoá"})
            pc["mau_nhan"] = mk
    f_ai = pc_ai.get("font") if isinstance(pc_ai.get("font"), dict) else {}
    f_hs = ho_so.get("font") if isinstance(ho_so.get("font"), dict) else {}
    for vai in VAI_FONT:
        f_ = f_ai.get(vai)
        f_ = "" if f_ in VAI_FONT else f_                     # R2: AI ghi tên vai (vd "tieu_de") = dùng mặc định → rơi xuống hồ sơ/quyết định, không may_sua
        f_ = f_ or f_hs.get(vai) or Q.lay(f"font.{vai}", f"phong_cach.font.{vai}") or ""
        pc["font"][vai] = f_ if f_ not in VAI_FONT else ""
    if f_hs.get("khoa"):
        for vai in ("tieu_de", "phu_de"):
            if f_hs.get(vai) and f_ai.get(vai) and f_ai.get(vai) != f_hs.get(vai):
                may_sua.append({"lop": "phong_cach", "sua": "font_khoa", "tu": f_ai[vai], "den": f_hs[vai], "mo_ta": f"hồ sơ khoá font {vai}"})
                pc["font"][vai] = f_hs[vai]
    gt = GiaiTaiNguyen(du_an, pc, ho_so, may_sua, loi, tra_kho, Q=Q, canh_bao=canh_bao)
    # 1.2.23 (K-17): chính sách lặp tiếng/nhạc qua các video — công thức am.lap_tieng → quyết định am.lap_tieng → không áp (None)
    _am0 = ct.get("am") if isinstance(ct.get("am"), dict) else {}
    _lt = _am0.get("lap_tieng") if _am0.get("lap_tieng") is not None else Q.tuy("am.lap_tieng")
    if _lt is not None and _lt not in hop_dong.LAP_TIENG:
        Q.bat_buoc("am.lap_tieng", f"am.lap_tieng `{str(_lt)[:30]}` không có — {' | '.join(hop_dong.LAP_TIENG)} hoặc bỏ trống (máy không né, không ưu tiên)")
        _lt = None
    gt.lap_tieng = _lt
    font_vai = {vai: gt.font(vai, "phong_cach", vai, duong=f"phong_cach.font.{vai}") for vai in VAI_FONT}

    # --- camera
    cam = []
    for i, k in enumerate(ct.get("camera") or []):
        if not isinstance(k, dict):
            continue
        e = Q.dien(k, "ease", "camera.ease", f"camera[{i}]")
        cam.append({"t": so(k.get("t", 0), 0, 0), "z": so(k.get("z"), 1, 1, 2), "x": so(k.get("x"), 0.5, 0, 1), "y": so(k.get("y"), 0.5, 0, 1),
                    "ease": e if e in EASE else "linear", "dai": so(k.get("dai") if k.get("dai") is not None else Q.tuy("camera.dai"), 0, 0, 10)})
    cam.sort(key=lambda k: k["t"])
    if not cam or cam[0]["t"] > 0:
        cam.insert(0, {"t": 0, "z": 1.0, "x": 0.5, "y": 0.5, "ease": "linear", "dai": 0})      # khung đầu = nguyên bản (không zoom)
    cam = [k for k in cam if k["t"] <= dur + 1e-6]
    # 1.2.22: cú zoom NHẢY (dai ≤ 2 khung) lệch mối cắt 1–2 khung → mắt thấy hai cú giật liền nhau ("giật đôi") — vật lý của khung hình,
    # không phải gu: kéo trùng đúng mối cắt và báo. Zoom TRƯỢT (dai dài hơn) gần mối cắt là ý đồ → giữ nguyên.
    if cat and len(cat) > 1 and cam:
        khung_ = 1.0 / max(1, fps)
        moi_cat, c_ = [], 0.0
        for s_ in cat[:-1]:
            c_ += float(s_["b"]) - float(s_["a"]); moi_cat.append(round(c_, 4))
        keo = []
        for k in cam[1:]:
            if k["dai"] > 2 * khung_ + 1e-6:
                continue
            gan = min(moi_cat, key=lambda m: abs(m - k["t"]))
            if 1e-4 < abs(gan - k["t"]) <= 2 * khung_ + 1e-6:
                keo.append(f"{k['t']:.3f}→{gan:.3f}")
                k["t"] = gan
        if keo:
            cam.sort(key=lambda k: k["t"])
            may_sua.append({"lop": "camera", "sua": "trung_cat", "mo_ta": f"{len(keo)} cú zoom nhảy lệch mối cắt ≤ 2 khung → kéo trùng mối cắt ({', '.join(keo[:6])})"})

    # --- lớp
    lop = []
    ids = set()
    for i, l in enumerate(ct.get("lop") or []):
        if not isinstance(l, dict):
            continue
        lid = str(l.get("id") or f"lop{i + 1}")
        if lid in ids:
            lid = f"{lid}_{i + 1}"
        ids.add(lid)
        D = f"lop[{i}]"
        kieu = l.get("kieu")
        if kieu not in KIEU_LOP:
            loi.append({"id": "cong_thuc_sai", "lop": lid, "duong": f"{D}.kieu", "mo_ta": f"kiểu lớp `{kieu}` không có ({'|'.join(KIEU_LOP)})"})
            continue
        try:
            t0, t1 = so(l.get("t0"), 0, 0), so(l.get("t1"), 0, 0)
            if t0 < 0:
                may_sua.append({"lop": lid, "sua": "giay", "tu": t0, "den": 0, "mo_ta": "t0 < 0 → 0"})
                t0 = 0.0
            if dur > 0 and t1 > dur + 0.02:
                may_sua.append({"lop": lid, "sua": "giay", "tu": t1, "den": dur, "mo_ta": f"t1 vượt thời lượng {dur:.2f}s → cắt"})
                t1 = dur
            if t1 - t0 < 0.05:
                loi.append({"id": "thoi_gian", "lop": lid, "t": t0, "duong": f"{D}.t1", "mo_ta": f"t1 ({t1}) ≤ t0 ({t0}) hoặc ngoài [0, {dur:.2f}]"})
                continue
            nd = l.get("noi_dung") if isinstance(l.get("noi_dung"), dict) else {}
            kd_goc = l.get("kieu_dang") if isinstance(l.get("kieu_dang"), dict) else {}
            m = {"id": lid, "kieu": kieu, "t0": round(t0, 3), "t1": round(t1, 3), "noi_dung": {}, "kieu_dang": {},
                 "vi_tri": None, "anim": _anim_chuan(l.get("anim"), Q, f"{D}.anim", may_sua, lid)}
            if kieu != "mau":
                m["vi_tri"] = _vi_tri_chuan(l.get("vi_tri"), kieu, Q, f"{D}.vi_tri", may_sua, lid)
            if kieu == "chu":
                text = str(nd.get("text") or "").replace("\\n", "\n")
                if not text.strip():
                    loi.append({"id": "cong_thuc_sai", "lop": lid, "duong": f"{D}.noi_dung.text", "mo_ta": "lớp chu thiếu noi_dung.text"})
                    continue
                m["noi_dung"] = {"text": text, "theo_loi": bool(nd.get("theo_loi", False))}
                kd = _kieu_dang_chu(kd_goc, Q, f"{D}.kieu_dang", "chu", "tieu_de")
                kd["font_duong"] = gt.font(kd["font"], lid, "tieu_de", text=text, dam=kd.get("dam"), nghieng=(True if kd.get("nghieng") else None), duong=f"{D}.kieu_dang.font")
                m["kieu_dang"] = kd
            elif kieu == "khoi":
                # khối chữ nhiều dòng — mỗi dòng kiểu dáng riêng; kieu_dang của lớp = mặc định cho dòng + can/cach_dong/rong_max (quyết định khoi.*)
                ds = nd.get("dong") if isinstance(nd.get("dong"), list) else []
                dong = []
                RIENG = ("text", "lech", "kieu_dang", "xoay", "dx", "dy", "tre", "anim")
                for j, d in enumerate(ds):
                    if isinstance(d, str):
                        d = {"text": d}
                    if not isinstance(d, dict):
                        continue
                    text = str(d.get("text") or "").replace("\\n", "\n")
                    if not text.strip():
                        continue
                    hop = {k: v for k, v in kd_goc.items() if k not in ("can", "cach_dong", "rong_max", "dong")}
                    hop.update({k: v for k, v in d.items() if k not in RIENG})
                    if isinstance(d.get("kieu_dang"), dict):
                        hop.update(d["kieu_dang"])
                    hop.setdefault("dong", 1.0)              # dòng của khối xếp sát theo cach_dong (không phải khoảng dòng của chữ)
                    Dd = f"{D}.noi_dung.dong[{j}]"
                    kd = _kieu_dang_chu(hop, Q, Dd, "chu", kd_goc.get("font") or "tieu_de")
                    kd["font_duong"] = gt.font(kd["font"], lid, "tieu_de", text=text, dam=kd.get("dam"), nghieng=(True if kd.get("nghieng") else None), duong=f"{Dd}.font")
                    d_ra = {"text": text, "kieu_dang": kd, "lech": so(d.get("lech"), 0, -1, 1)}
                    if d.get("xoay") is not None:
                        d_ra["xoay"] = so(d.get("xoay"), 0, -60, 60)
                    for k_ in ("dx", "dy"):
                        if d.get(k_) is not None:
                            d_ra[k_] = so(d.get(k_), 0, -1080, 1080)
                    if d.get("tre") is not None:
                        d_ra["tre"] = so(d.get("tre"), 0, 0, 10)
                    if isinstance(d.get("anim"), dict):
                        an_ = _anim_chuan(d["anim"], Q, f"{Dd}.anim", may_sua, f"{lid}.dong")
                        d_ra["anim"] = {k_: an_[k_] for k_ in ("vao", "ra", "nhoe_dong") if k_ in d["anim"]}
                    dong.append(d_ra)
                if not dong:
                    loi.append({"id": "cong_thuc_sai", "lop": lid, "duong": f"{D}.noi_dung.dong", "mo_ta": "lớp khoi thiếu noi_dung.dong [{text, co, mau, font, dam, nghieng…}]"})
                    continue
                m["noi_dung"] = {"dong": dong}
                can = Q.dien(kd_goc, "can", "khoi.can", f"{D}.kieu_dang", khoa_phu="chu.can")
                m["kieu_dang"] = {"can": can if can in ("trai", "giua", "phai") else None,
                                  "cach_dong": so(Q.dien(kd_goc, "cach_dong", "khoi.cach_dong", f"{D}.kieu_dang"), None, 0.3, 2.0),
                                  "rong_max": so(Q.dien(kd_goc, "rong_max", "khoi.rong_max", f"{D}.kieu_dang", khoa_phu="chu.rong_max"), None, 0.2, 1)}
            elif kieu == "the":
                text = str(nd.get("text") or "")
                icon = nd.get("icon")
                m["noi_dung"] = {"text": text, "icon": icon, "icon_duong": gt.kho(icon, "icon", lid, bat_buoc=False) if icon else None}
                if icon and not m["noi_dung"]["icon_duong"]:
                    may_sua.append({"lop": lid, "sua": "icon", "tu": icon, "den": None, "mo_ta": f"không có icon `{icon}` → thẻ không icon"})
                kd = _kieu_dang_the(kd_goc, Q, f"{D}.kieu_dang")
                kd["chu"]["font_duong"] = gt.font(kd["chu"]["font"], lid, "nhan", text=text, dam=kd["chu"].get("dam"), duong=f"{D}.kieu_dang.chu.font")
                m["kieu_dang"] = kd
            elif kieu == "hinh":
                d = nd.get("duong")
                p = gt.kho(d, "anh,nen", lid) if d else None
                if not d:
                    loi.append({"id": "cong_thuc_sai", "lop": lid, "duong": f"{D}.noi_dung.duong", "mo_ta": "lớp hinh thiếu noi_dung.duong"})
                m["noi_dung"] = {"duong": d, "duong_giai": p}
                m["kieu_dang"] = _kd_hinh(kd_goc, Q, f"{D}.kieu_dang", may_sua, lid, video=False)
            elif kieu == "video" and (nd.get("duong") or nd.get("id")):
                # video KHO (nền động, ánh sáng/light leak, bokeh, khói…) hoặc đường dẫn — có hoà trộn / lặp / tốc độ
                d = nd.get("duong") or nd.get("id")
                p = gt.kho(d, "video,nen", lid)
                a = so(nd.get("a"), 0, 0)
                kdp = _kd_hinh(kd_goc, Q, f"{D}.kieu_dang", may_sua, lid, video=True)
                if p:
                    dv = float((chung.ffprobe(p) or {}).get("dur") or 0)
                    if dv > 0 and not kdp.get("lap") and a + (t1 - t0) * kdp.get("toc_do", 1.0) > dv + 0.05:
                        t1m = round(t0 + (dv - a) / kdp.get("toc_do", 1.0), 3)
                        if t1m - t0 >= 0.3:
                            may_sua.append({"lop": lid, "sua": "giay", "tu": t1, "den": t1m, "mo_ta": f"video kho dài {dv:.1f}s hết trước t1 → rút t1 (hoặc ghi kieu_dang.lap=true)"})
                            m["t1"] = t1m
                        else:
                            kdp["lap"] = True
                            may_sua.append({"lop": lid, "sua": "lap", "mo_ta": f"video kho dài {dv:.1f}s ngắn hơn lớp → lặp"})
                m["noi_dung"] = {"duong": d, "duong_giai": p, "a": a}
                if kd_goc.get("am_db") is not None:
                    m["am_db"] = so(kd_goc.get("am_db"), -40, -40, 6)
                    if so(kd_goc.get("am_mo"), None, 0, 2) is not None:   # 1.2.23 (F-04)
                        m["am_mo"] = so(kd_goc.get("am_mo"), None, 0, 2)
                m["kieu_dang"] = kdp
            elif kieu == "video":
                src = int(so(nd.get("src"), 1, 0))
                a = so(nd.get("a"), 0, 0)
                if src >= len(nguon):
                    loi.append({"id": "tai_nguyen_khong_co", "lop": lid, "duong": f"{D}.noi_dung.src", "mo_ta": f"lớp video dùng src {src} nhưng chỉ có {len(nguon)} nguồn"})
                elif dur_nguon(src) > 0 and a >= dur_nguon(src):
                    loi.append({"id": "thoi_gian", "lop": lid, "t": t0, "duong": f"{D}.noi_dung.a", "mo_ta": f"a={a} vượt thời lượng nguồn {src} ({dur_nguon(src):.2f}s)"})
                elif dur_nguon(src) > 0 and a + (t1 - t0) > dur_nguon(src) + 0.05:
                    t1m = round(t0 + (dur_nguon(src) - a), 3)
                    may_sua.append({"lop": lid, "sua": "giay", "tu": t1, "den": t1m, "mo_ta": "nguồn phụ hết trước t1 → rút t1"})
                    m["t1"] = t1m
                m["noi_dung"] = {"src": src, "a": a, "duong": nguon[src]["duong"] if src < len(nguon) else None}
                if kd_goc.get("am_db") is not None:                 # tiếng của B-roll (dB so với giọng) — trộn như sfx đúng đoạn
                    m["am_db"] = so(kd_goc.get("am_db"), -40, -40, 6)
                    if so(kd_goc.get("am_mo"), None, 0, 2) is not None:   # 1.2.23 (F-04): mờ vào/ra tiếng B-roll (giây) — AI chọn
                        m["am_mo"] = so(kd_goc.get("am_mo"), None, 0, 2)
                m["kieu_dang"] = _kd_hinh(kd_goc, Q, f"{D}.kieu_dang", may_sua, lid, video=True)
                m["kieu_dang"]["am"] = bool(kd_goc.get("am", False))
            elif kieu == "duong":
                loai = nd.get("loai")
                if loai not in ("gach_chan", "mui_ten", "khung", "khoanh"):
                    loi.append({"id": "cong_thuc_sai", "lop": lid, "duong": f"{D}.noi_dung.loai", "mo_ta": f"lớp duong loai `{loai}` không có"})
                    continue
                tu, den = nd.get("tu"), nd.get("den")
                if not (isinstance(tu, list) and len(tu) >= 2 and isinstance(den, list) and len(den) >= 2):
                    Q.bat_buoc(f"{D}.noi_dung.tu", "lớp duong phải ghi tu [x,y] và den [x,y]")
                    continue
                m["noi_dung"] = {"loai": loai, "tu": [so(tu[0], 0, 0, 1), so(tu[-1], 0, 0, 1)], "den": [so(den[0], 0, 0, 1), so(den[-1], 0, 0, 1)]}
                m["kieu_dang"] = {"w": so(Q.dien(kd_goc, "w", "duong.w", f"{D}.kieu_dang"), None, 1, 80),
                                  "mau": mau_chuan(kd_goc.get("mau") if kd_goc.get("mau") is not None else (Q.tuy("duong.mau") or Q.lay("bang_mau.nhan", f"{D}.kieu_dang.mau"))),
                                  "ease": kd_goc.get("ease") if kd_goc.get("ease") in EASE else Q.lay("duong.ease", f"{D}.kieu_dang.ease"),
                                  "ve": so(Q.dien(kd_goc, "ve", "duong.ve", f"{D}.kieu_dang"), None, 0, 5)}
                if loai == "mui_ten":
                    # 1.2.23 (G-04): đầu mũi tên (dai = × độ dày nét, goc = nửa góc mở, độ) — AI → quyết định duong.mui_ten → thieu_truong
                    mt_ = kd_goc.get("mui_ten") if isinstance(kd_goc.get("mui_ten"), dict) else {}
                    dai_m = so(mt_.get("dai"), None, 0, 20)
                    if dai_m is None:
                        dai_m = so(Q.lay("duong.mui_ten.dai", f"{D}.kieu_dang.mui_ten.dai"), None, 0, 20)
                    goc_m = so(mt_.get("goc"), None, 5, 80)
                    if goc_m is None:
                        goc_m = so(Q.lay("duong.mui_ten.goc", f"{D}.kieu_dang.mui_ten.goc"), None, 5, 80)
                    m["kieu_dang"]["mui_ten"] = {"dai": dai_m, "goc": goc_m} if dai_m is not None and goc_m is not None else None
                x0, x1 = sorted([m["noi_dung"]["tu"][0], m["noi_dung"]["den"][0]])
                y0, y1 = sorted([m["noi_dung"]["tu"][1], m["noi_dung"]["den"][1]])
                m["vi_tri"] = {"anchor": "tl", "so_voi": "khung", "x": x0, "y": y0, "w": max(x1 - x0, 0.01), "h": max(y1 - y0, 0.01)}
            elif kieu == "py":
                f = str(nd.get("file") or "")
                p = os.path.normpath(os.path.join(du_an, f)) if f else ""
                trong = p.startswith(os.path.normpath(os.path.join(du_an, "lop-rieng")) + os.sep)
                if not f or not os.path.isfile(p) or not trong or not p.endswith(".py"):
                    loi.append({"id": "tai_nguyen_khong_co", "lop": lid, "duong": f"{D}.noi_dung.file", "mo_ta": f"file lớp py `{f}` không có (phải nằm trong lop-rieng/ của dự án)"})
                m["noi_dung"] = {"file": f, "duong": p if trong else None}
                m["kieu_dang"] = {}
            elif kieu == "mau":
                mid = str(nd.get("mau") or "")
                if mid and not mid.startswith("mau."):
                    mid = "mau." + mid
                the = _the_mau(mid)
                if not the:
                    loi.append({"id": "tai_nguyen_khong_co", "lop": lid, "duong": f"{D}.noi_dung.mau", "mo_ta": f"không có mẫu `{mid}` trong thư viện — xem DANH MỤC MẪU"})
                    continue
                ts = nd.get("tham_so") if isinstance(nd.get("tham_so"), dict) else {}
                m["noi_dung"] = {"mau": mid, "tham_so": ts}
                vt_ai = l.get("vi_tri") if isinstance(l.get("vi_tri"), dict) else {}
                vt = dict(the.get("hop") or {}); vt.update(vt_ai)          # hộp của mẫu (thuộc mẫu), AI ghi đè
                m["vi_tri"] = _vi_tri_chuan(vt, "mau", Q, f"{D}.vi_tri", may_sua, lid)
                m["kieu_dang"] = {k: v for k, v in kd_goc.items() if k in ("do_trong",)}
                if the.get("toan_khung"):
                    m["toan_khung"] = True; m["ne_mat"] = False
                try:
                    from dung.lop import lam_nen_cua as _lnc
                    ln = _lnc(the, dict(the.get("mac_dinh") or {}, **ts))
                except Exception:
                    ln = bool(the.get("lam_nen")) and not isinstance(the.get("lam_nen"), str)
                if ln:
                    m["lam_nen"] = True
                if the.get("ne_mat") is False or (the.get("ne_mat") is None and (the.get("toan_khung") or ln)):
                    m["ne_mat"] = False                # mẫu tự xử lý người (chữ sau người…) — không dời khỏi mặt
                if the.get("nhom") == "chuyen_canh":           # mẫu chuyển cảnh tự lo đường cong cường độ → vào/ra none nếu AI không ghi
                    an_ai = l.get("anim") if isinstance(l.get("anim"), dict) else {}
                    for k_ in ("vao", "ra"):
                        if k_ not in an_ai:
                            m["anim"][k_] = {"kieu": "none", "dai": 0.0, "ease": "linear"}
                mo_ta_moc = str((the.get("tham_so") or {}).get("moc") or "")
                if "moc" not in ts and "từ" in mo_ta_moc and ("lời" in mo_ta_moc or "giây" in mo_ta_moc):
                    moc = _moc_tu_loi(du_an, cat, t0, t1, str(ts.get("chu") or ""))
                    if moc:
                        m["noi_dung"]["tham_so"] = dict(ts, moc=moc)
                        may_sua.append({"lop": lid, "sua": "moc", "mo_ta": f"mẫu {mid}: tự điền moc ({len(moc)} từ) theo lời trong [{t0}, {t1}]"})
                sai = [k for k in ts if the.get("tham_so") and k not in the["tham_so"]]
                if sai:
                    may_sua.append({"lop": lid, "sua": "tham_so", "mo_ta": f"mẫu {mid} không có tham số {sai} (bỏ qua) — có: {list(the.get('tham_so') or {})}"})
            elif kieu == "web":
                m["noi_dung"] = dict(nd)
                m["kieu_dang"] = dict(kd_goc)
            # --- trường chung
            if l.get("z") is not None:
                m["z"] = int(so(l.get("z"), 0, -10, 10))
            if l.get("ne_mat") is False:
                m["ne_mat"] = False
            if l.get("toan_khung"):                   # R2: toan_khung:true trên MỌI kiểu lớp (chu/khoi/the — dựng lại bản chép hoc/dung_lai cần) → chép sang kế hoạch
                m["toan_khung"] = True; m["ne_mat"] = False
            if isinstance(l.get("ap_mau"), bool):
                m["ap_mau"] = l["ap_mau"]                         # 1.2.24: lớp video nhận / không nhận LUT màu kênh
            if l.get("sau_nguoi"):
                m["sau_nguoi"] = True; m["ne_mat"] = False       # lớp nằm SAU người: máy tách người che phần chồng → cố ý chồng mặt/vai
            if kieu in ("video", "hinh", "web", "py", "mau") and m.get("vi_tri"):
                vt = m["vi_tri"]
                # 1.2.23 (F-02): w/h > 1 là PIXEL (lớp web tới 4000 px) → quy về tỉ lệ khung trước khi so; hộp 600×300 px không phải toàn khung
                tk_ = _ti_le_khung(vt.get("w"), W) >= 0.9 and _ti_le_khung(vt.get("h"), H) >= 0.9
                if (m["kieu_dang"].get("hoa_tron") not in (None, "normal")) or tk_:
                    m["ne_mat"] = False              # lớp phủ ánh sáng / lớp toàn khung: không phải vật che mặt
                    if tk_:
                        m["toan_khung"] = True
            if l.get("co_y"):
                m["co_y"] = True                      # AI CỐ Ý (chữ nhanh/chồng có chủ đích) → luật đọc-kịp/chồng-lớp chỉ cảnh báo
            am_l = l.get("am") if l.get("am") is not None else l.get("sfx")
            if isinstance(am_l, (str, dict)):
                if isinstance(am_l, str):
                    am_l = {"vao": am_l}
                m["am"] = {k: am_l.get(k) for k in ("vao", "ra", "db", "lech") if am_l.get(k) is not None}
            lop.append(m)
        except Exception as ex:
            loi.append({"id": "cong_thuc_sai", "lop": lid, "duong": D, "mo_ta": f"lớp {lid} không chuẩn hoá được: {type(ex).__name__}: {str(ex)[:160]}"})
    lop.sort(key=lambda l: (l["t0"], l["t1"]))
    # 1.2.23 (H-01/H-01b đợt 2): KHÔNG còn cảnh báo `lam_nen_che_lop` — engine (dung._ghep_duoi + lop.Ctx.lay_nen) cấp cho mẫu
    # che_lop_duoi khung ĐÃ GHÉP mọi lớp z thấp hơn (biến dạng cùng); lớp z cao hơn nằm trên như mọi lớp. Ghép hỏng → dung.py báo
    # `che_lop_duoi_khong_ghep`. Cảnh báo cũ (tả hành vi base trần) nay sai, đẩy AI dời mẫu / đổi z vô ích.

    # --- phụ đề (mọi trường trống → quyết định phu_de.*)
    pd_ai = ct.get("phu_de") if isinstance(ct.get("phu_de"), dict) else {}
    che_do = Q.dien(pd_ai, "che_do", "phu_de.che_do", "phu_de")
    if che_do is not None and che_do not in ("cum", "tu", "tat"):
        # 1.2.23 (F-04): giá trị lạ → về lựa chọn của KÊNH (quyết định phu_de.che_do) + may_sua; kênh cũng không có/lạ → thieu_truong (máy không tự ép "cum")
        k_ = Q.tuy("phu_de.che_do") if pd_ai.get("che_do") is not None else None
        if k_ in ("cum", "tu", "tat"):
            may_sua.append({"lop": "phu_de", "sua": "che_do", "tu": che_do, "den": k_, "mo_ta": f"phu_de.che_do `{che_do}` không có (cum|tu|tat) → `{k_}` theo quyết định kênh"})
            che_do = k_
        else:
            Q.bat_buoc("phu_de.che_do", f"phu_de.che_do `{che_do}` không có — chọn cum | tu | tat (công thức hoặc quyết định kênh)")
            che_do = None
    kd_pd = _kieu_dang_chu(pd_ai.get("kieu_dang"), Q, "phu_de.kieu_dang", "phu_de.kieu_dang", "phu_de")
    kd_ai_pd = pd_ai.get("kieu_dang") if isinstance(pd_ai.get("kieu_dang"), dict) else {}
    kd_pd["mau_noi"] = mau_chuan(kd_ai_pd.get("mau_noi") if kd_ai_pd.get("mau_noi") is not None else (Q.tuy("phu_de.kieu_dang.mau_noi") or Q.lay("phu_de.mau_noi", "phu_de.kieu_dang.mau_noi")))
    kd_pd["font_duong"] = gt.font(kd_pd["font"], "phu_de", "phu_de", dam=kd_pd.get("dam"), duong="phu_de.kieu_dang.font")
    vt_pd = pd_ai.get("vi_tri") if isinstance(pd_ai.get("vi_tri"), dict) else Q.lay("phu_de.vi_tri", "phu_de.vi_tri")
    vt_pd = _vi_tri_chuan(vt_pd or {}, "chu", Q, "phu_de.vi_tri", may_sua, "phu_de")
    an_pd = pd_ai.get("anim") if isinstance(pd_ai.get("anim"), dict) else Q.lay("phu_de.anim", "phu_de.anim")
    hien = pd_ai.get("hien") if pd_ai.get("hien") is not None else Q.tuy("phu_de.hien")
    khi_chong = pd_ai.get("khi_chong") if pd_ai.get("khi_chong") is not None else Q.tuy("phu_de.khi_chong")
    karaoke = Q.dien(pd_ai, "karaoke", "phu_de.karaoke", "phu_de")
    an_khi = pd_ai.get("an_khi_lop_chu") if pd_ai.get("an_khi_lop_chu") is not None else Q.tuy("phu_de.an_khi_lop_chu")
    phu_de = {"che_do": che_do, "toi_da_chu": nguyen(Q.dien(pd_ai, "toi_da_chu", "phu_de.toi_da_chu", "phu_de"), None, 8, 60),
              "karaoke": bool(karaoke) if karaoke is not None else None,
              "hien": hien if hien in ("noi", "dan") else None,
              "khi_chong": khi_chong if khi_chong in ("doi", "an") else None,
              "an_khi_lop_chu": bool(an_khi) if an_khi is not None else None,
              "kieu_dang": kd_pd, "vi_tri": vt_pd, "anim": _anim_chuan(an_pd or {}, Q, "phu_de.anim", may_sua, "phu_de", goc="phu_de.anim"),
              "mau_noi": kd_pd["mau_noi"]}
    for k_ in ("keo_dai", "lang_ngat", "tween", "nhuong_cho"):                 # nhịp phụ đề (engine đọc): công thức → quyết định phu_de.*
        v_ = so(pd_ai.get(k_), None, 0, 5)
        phu_de[k_] = v_ if v_ is not None else so(Q.lay(f"phu_de.{k_}", f"phu_de.{k_}"), None, 0, 5)
    # 1.2.23 (G-04): luật gom cụm phụ đề là của KÊNH — ngat_dau_cau (0..1: cụm dài ≥ tỉ lệ × toi_da_chu thì ngắt ở dấu câu) + gop_mot_tu
    # (cụm 1 từ nhập cụm trước). Công thức → quyết định phu_de.* → thieu_truong; chỉ cần khi phụ đề gom theo cụm (che_do cum).
    v_ = pd_ai.get("ngat_dau_cau") if pd_ai.get("ngat_dau_cau") is not None else Q.tuy("phu_de.ngat_dau_cau")
    if v_ is not None and (isinstance(v_, bool) or so(v_) is None):
        Q.bat_buoc("phu_de.ngat_dau_cau", f"phu_de.ngat_dau_cau `{v_}` không phải số 0..1")
        v_ = None
    if v_ is None and che_do == "cum":
        v_ = Q.lay("phu_de.ngat_dau_cau", "phu_de.ngat_dau_cau")
    phu_de["ngat_dau_cau"] = so(v_, None, 0, 1)
    v_ = pd_ai.get("gop_mot_tu") if pd_ai.get("gop_mot_tu") is not None else Q.tuy("phu_de.gop_mot_tu")
    if v_ is not None and not isinstance(v_, bool):
        Q.bat_buoc("phu_de.gop_mot_tu", f"phu_de.gop_mot_tu `{v_}` phải là true|false")
        v_ = None
    if v_ is None and che_do == "cum":
        v_ = Q.lay("phu_de.gop_mot_tu", "phu_de.gop_mot_tu")
    phu_de["gop_mot_tu"] = v_ if isinstance(v_, bool) else None
    if isinstance(pd_ai.get("sua"), dict):                 # sửa lỗi nhận dạng giọng: {"cụm sai": "cụm đúng"}
        phu_de["sua"] = {str(k_)[:60]: str(v_)[:80] for k_, v_ in list(pd_ai["sua"].items())[:60] if str(k_).strip()}

    # --- nền mới
    nen_moi = []
    for i, n in enumerate(ct.get("nen_moi") or []):
        if not isinstance(n, dict):
            continue
        Dn = f"nen_moi[{i}]"
        nn = n.get("nen") if isinstance(n.get("nen"), dict) else {}
        kieu_n = nn.get("kieu") if nn.get("kieu") in ("mau", "gradient", "anh", "video", "kho", "mo") else Q.lay("nen_moi.kieu", f"{Dn}.nen.kieu")
        if kieu_n not in ("mau", "gradient", "anh", "video", "kho", "mo"):        # R2: thiếu cả hai → thieu_truong nen_moi[i].nen.kieu (không tự "mau")
            continue
        gia_tri = nn.get("gia_tri")
        giai = None
        if kieu_n in ("anh", "video", "kho"):
            giai = gt.kho(gia_tri, "video" if kieu_n == "video" else "nen", "nen_moi")
        elif kieu_n == "mau":
            gia_tri = mau_chuan(gia_tri) or mau_chuan(Q.lay("nen_moi.mau", f"{Dn}.nen.gia_tri"))
        elif kieu_n == "gradient":
            gia_tri = [mau_chuan(x) for x in (gia_tri if isinstance(gia_tri, list) else [])][:4]
            gia_tri = [x for x in gia_tri if x]
            if len(gia_tri) < 2:
                Q.bat_buoc(f"{Dn}.nen.gia_tri", "nền gradient cần ≥ 2 màu")
        mo = so(nn.get("mo"), None, 0, 1)
        if mo is None:
            mo = so(Q.tuy("nen_moi.mo"), None, 0, 1)                  # độ mờ chỉ dùng khi kieu = "mo"
        if kieu_n == "mo" and mo is None and nn.get("mo_sigma") is None and Q.tuy("nen_moi.mo_sigma") is None:
            Q.bat_buoc(f"{Dn}.nen.mo", "nền mờ cần độ mờ (mo 0–1 hoặc mo_sigma) — 1.4.2: máy không tự chọn độ mờ")
        mo = 0 if mo is None else mo
        vs = None
        if "vien_sang" in n:
            v = n.get("vien_sang")
            if isinstance(v, dict):
                q_ = Q.tuy("nen_moi.vien_sang") or {}
                w_ = so(v.get("w"), None, 0, 40); m_ = mau_chuan(v.get("mau"))
                if w_ is None:
                    w_ = so(q_.get("w"), None, 0, 40)
                if m_ is None:
                    m_ = mau_chuan(q_.get("mau"))
                if w_ is None:
                    Q.bat_buoc(f"{Dn}.vien_sang.w", "viền sáng cần w (px)")
                if m_ is None:
                    Q.bat_buoc(f"{Dn}.vien_sang.mau", "viền sáng cần mau")
                if w_ is not None and m_ is not None:
                    vs = {"w": w_, "mau": m_}
        else:
            q = Q.tuy("nen_moi.vien_sang")
            if isinstance(q, dict) and q.get("mau"):
                vs = {"w": so(q.get("w"), 0, 0, 40), "mau": mau_chuan(q.get("mau"), "#FFFFFF")}
        nen_moi.append({"t0": so(n.get("t0"), 0, 0, dur or 1e9), "t1": so(n.get("t1"), dur, 0, dur or 1e9),
                        "nen": {"kieu": kieu_n, "gia_tri": gia_tri, "duong": giai, "mo": mo,
                                "mo_sigma": so(nn.get("mo_sigma"), None, 0, 200) if nn.get("mo_sigma") is not None else so(Q.lay("nen_moi.mo_sigma", f"{Dn}.nen.mo_sigma"), None, 0, 200),
                                "toi": so(nn.get("toi"), None, 0, 1) if nn.get("toi") is not None else so(Q.lay("nen_moi.toi", f"{Dn}.nen.toi"), None, 0, 1)},
                        "vien_sang": vs})
    nen_moi = [n for n in nen_moi if n["t1"] > n["t0"]]

    # --- chuyển cảnh
    chuyen = []
    for i, c in enumerate(ct.get("chuyen_canh") or []):
        if isinstance(c, dict) and c.get("kieu") in ("flash", "zoom", "cut"):
            dai = so(c.get("dai"), None, 0, 2)
            if dai is None:
                dai = 0.0 if c["kieu"] == "cut" else so(Q.tuy(f"chuyen_canh.{c['kieu']}_dai") if Q.tuy(f"chuyen_canh.{c['kieu']}_dai") is not None else Q.lay(f"chuyen_canh.{c['kieu']}_dai", f"chuyen_canh[{i}].dai"), None, 0, 2)
            muc_z = None
            if c["kieu"] == "zoom":                         # 1.2.22: zoom chuyển cảnh được DỰNG (trước chỉ flash) — độ phóng do AI/kênh ghi
                muc_z = so(c.get("z"), None, 1.01, 2)
                if muc_z is None:
                    muc_z = so(Q.lay("chuyen_canh.zoom_z", f"chuyen_canh[{i}].z"), None, 1.01, 2)
                if muc_z is None:
                    continue
            len_ = None
            if c["kieu"] == "flash":                         # 1.2.22: dáng flash (phần sáng lên / dai) do AI/kênh ghi — trước máy hàn 30/70
                len_ = so(c.get("len"), None, 0.05, 0.95)
                if len_ is None:
                    len_ = so(Q.lay("chuyen_canh.flash_len", f"chuyen_canh[{i}].len"), None, 0.05, 0.95)
                if len_ is None:
                    continue
            chuyen.append({"t": so(c.get("t", 0), 0, 0, dur or 1e9), "kieu": c["kieu"], "dai": dai, **({"z": muc_z} if muc_z else {}),
                           **({"len": len_} if len_ is not None else {})})
    chuyen.sort(key=lambda c: c["t"])
    _mc, _c = [], 0.0
    for _s in (cat or [])[:-1]:
        _c += float(_s["b"]) - float(_s["a"]); _mc.append(round(_c, 4))
    cam = _zoom_chuyen_canh(cam, chuyen, _mc, fps)          # 1.4.2: bám đúng mối cắt thật (trước đây lệch vài ms → nháy 1 khung)
    _sd_cam = _so_do_camera(cam, _mc, dur, chuyen, fps)
    if _sd_cam:
        canh_bao.append(_sd_cam)

    # --- âm
    am_ai = ct.get("am") if isinstance(ct.get("am"), dict) else {}
    nhac = None
    na = am_ai.get("nhac")
    if isinstance(na, str):
        na = {"id": na}
    muc_nhac = str((na or {}).get("muc") or "").lower() if isinstance(na, dict) else ""
    if isinstance(na, dict) and na.get("id") and muc_nhac != "khong":
        p = gt.kho(na["id"], "nhac", "am.nhac")
        if p:
            # mức nhạc = LU DƯỚI GIỌNG: `muc` nhe|vua|noi hoặc `db`; không ghi → quyết định am.nhac.db (máy đo giọng + tệp nhạc rồi đặt đúng)
            if muc_nhac not in ("nhe", "vua", "noi"):
                muc_nhac = ""
            db_ = so(na.get("db"), None, -40, -4)
            if db_ is None and not muc_nhac:
                db_ = so(Q.lay("am.nhac.db", "am.nhac.db"), None, -40, -4)
            ne = Q.dien(na, "ne_giong", "am.nhac.ne_giong", "am.nhac")
            nhac = {"id": na["id"], "duong": p, "muc": muc_nhac or None, "db": db_, "ne_giong": bool(ne) if ne is not None else True,
                    "vao": so(Q.dien(na, "vao", "am.nhac.vao", "am.nhac"), 0, 0, 10), "ra": so(Q.dien(na, "ra", "am.nhac.ra", "am.nhac"), 0, 0, 10),
                    "bat_dau": so(na.get("bat_dau"), 0, 0)}
            for k_ in ("tu", "den"):                    # 1.2.22: nhạc chỉ chạy trong [tu, den] giây thành phẩm; lang = các khoảng tắt nhạc (chỗ nhấn)
                if na.get(k_) is not None:
                    nhac[k_] = so(na.get(k_), 0, 0, dur or 1e9)
            lang = [[so(x[0], 0, 0), so(x[1], 0, 0)] for x in (na.get("lang") or []) if isinstance(x, (list, tuple)) and len(x) == 2]
            if lang:
                nhac["lang"] = [x for x in lang if x[1] > x[0]]
    elif isinstance(na, dict) and na.get("id") and muc_nhac == "khong":
        may_sua.append({"lop": "am.nhac", "sua": "bo", "mo_ta": "am.nhac.muc = khong → không nhạc nền"})
    nhac_them = []                                       # 1.2.22: thêm đoạn nhạc khác (đổi bài giữa video)
    for i_n, nt in enumerate(am_ai.get("nhac_them") or []):
        if not (isinstance(nt, dict) and nt.get("id")):
            continue
        p = gt.kho(nt["id"], "nhac", f"am.nhac_them[{i_n}]")
        if not p:
            continue
        mn = str(nt.get("muc") or "").lower()
        db_ = so(nt.get("db"), None, -40, -4)
        if db_ is None and mn not in ("nhe", "vua", "noi"):
            db_ = (nhac or {}).get("db") if nhac else so(Q.lay("am.nhac.db", f"am.nhac_them[{i_n}].db"), None, -40, -4)
        nhac_them.append({"id": nt["id"], "duong": p, "muc": mn if mn in ("nhe", "vua", "noi") else None, "db": db_,
                          "tu": so(nt.get("tu"), 0, 0, dur or 1e9), "den": so(nt.get("den"), None, 0, dur or 1e9),
                          "bat_dau": so(nt.get("bat_dau"), 0, 0),
                          # 1.2.23 (F-04): mờ vào/ra như nhạc chính — AI → quyết định am.nhac.vao/ra → thieu_truong (trước máy tự 0,5 s)
                          "vao": so(Q.dien(nt, "vao", "am.nhac.vao", f"am.nhac_them[{i_n}]"), 0, 0, 10),
                          "ra": so(Q.dien(nt, "ra", "am.nhac.ra", f"am.nhac_them[{i_n}]"), 0, 0, 10)})
    sfx = []
    ns_sfx = _NhomSfx(du_an)
    db_sfx_kenh = _THIEU
    for i_s, s in enumerate(am_ai.get("sfx") or []):
        if not isinstance(s, dict) or not s.get("id"):
            continue
        t = so(s.get("t", 0), 0, 0)
        if dur and t > dur:
            may_sua.append({"lop": "am.sfx", "sua": "giay", "tu": t, "den": None, "mo_ta": f"sfx t={t} ngoài thời lượng → bỏ"})
            continue
        db = so(s.get("db"), None, -40, 6)
        if db is None:
            if db_sfx_kenh is _THIEU:
                db_sfx_kenh = so(Q.lay("am.sfx.db", f"am.sfx[{i_s}].db"), None, -40, 6)      # R2: đường đúng cú pháp JSON (trước `am.sfx[@t]`)
            db = db_sfx_kenh
        if db is None:
            continue
        n_tra = len(gt.tra_kho)
        g_nhom = ns_sfx.lay(s["id"])
        p = gt.kho(g_nhom or s["id"], "sfx", f"am.sfx@{t}", bat_buoc=False)
        if g_nhom and p:
            gt.tra_kho.append({"lop": f"am.sfx@{t}", "loai": "sfx", "nghia": f"nhóm {s['id']}", "id": g_nhom, "duong": p, "ung_vien": []})
        if p:
            moi_sfx = {"t": round(t, 3), "id": s["id"], "id_kho": gt.tra_kho[-1].get("id") if len(gt.tra_kho) > n_tra else s["id"], "duong": p, "db": db}
            for k_ in ("tu", "dai", "mo", "mo_ra", "cao_do"):           # 1.2.22: cắt / mờ / cao độ tiếng động
                if isinstance(s.get(k_), (int, float)):
                    moi_sfx[k_] = float(s[k_])
            if isinstance(s.get("loc"), dict):
                moi_sfx["loc"] = {k_: float(v_) for k_, v_ in s["loc"].items() if k_ in ("thap_hz", "cao_hz") and isinstance(v_, (int, float))}
            sfx.append(moi_sfx)
        elif gt._co_loai("sfx"):
            canh_bao.append({"id": "sfx_khong_tim_thay", "lop": f"am.sfx@{t}", "mo_ta": f"am.sfx t={t} «{str(s['id'])[:40]}» không tìm thấy trong kho — bỏ qua"})
    for l_ in lop:                                                     # tiếng của lớp video (B-roll) có am_db
        if l_.get("kieu") == "video" and l_.get("am_db") is not None:
            p_ = (l_.get("noi_dung") or {}).get("duong_giai") or (l_.get("noi_dung") or {}).get("duong")
            if not p_ or not os.path.isfile(p_):
                continue
            if not (chung.ffprobe(p_) or {}).get("co_am"):
                may_sua.append({"lop": l_["id"], "sua": "am", "mo_ta": "am_db nhưng video không có tiếng → bỏ"})
                continue
            moi_ = {"t": round(float(l_["t0"]), 3), "id": f"lop:{l_['id']}", "id_kho": None, "duong": p_, "db": float(l_["am_db"]),
                    "tu": round(float((l_.get("noi_dung") or {}).get("a") or 0), 3), "dai": round(float(l_["t1"]) - float(l_["t0"]), 3),
                    "lop": l_["id"], "khi": "video"}
            # 1.2.23 (F-04): độ mờ tiếng B-roll do AI ghi (kieu_dang.am_mo, giây); không ghi → engine chỉ chống tách vật lý (am.py: 8 ms vào / 40 ms ra)
            if l_.get("am_mo") is not None:
                moi_["mo"] = l_["am_mo"]
            sfx.append(moi_)
    sfx = _sfx_lop(lop, sfx, gt, dur, may_sua, ns_sfx, Q=Q, canh_bao=canh_bao)
    sfx.sort(key=lambda s: s["t"])
    loi_doc = _loi_doc_chuan(du_an, am_ai, dur, phu_de.get("che_do"), may_sua, loi, canh_bao, Q)     # X-LOIDOC (1.2.23)
    am = {"nhac": nhac, "nhac_them": nhac_them, "sfx": sfx, "loi_doc": loi_doc,
          "sidechain": (am_ai.get("sidechain") if isinstance(am_ai.get("sidechain"), dict) else Q.tuy("am.sidechain")),
          "giong_lufs": so(Q.lay("am.giong_lufs", "am.giong_lufs"), None, -30, -8),
          "giong_db": so(am_ai.get("giong_db") if am_ai.get("giong_db") is not None else Q.tuy("am.giong_db"), 0, -6, 6),
          **({"giong_xu_ly": dict(am_ai["giong_xu_ly"])} if isinstance(am_ai.get("giong_xu_ly"), dict) and am_ai["giong_xu_ly"] else {}),
          "dinh_dbtp": so(Q.lay("am.dinh_dbtp", "am.dinh_dbtp"), None, -6, 0)}

    # --- chỉnh màu / LUT (chỉ khi người dùng cho phép: viec.json cho_chinh_mau)
    mau_video = None
    mv_ai = ct.get("mau_video")
    if isinstance(mv_ai, str):
        mv_ai = {"lut": mv_ai}
    if isinstance(mv_ai, dict) and mv_ai:
        if not viec.get("cho_chinh_mau"):
            # 1.2.23 (D-11 đợt 2): máy chỉ ĐOÁN quyền chỉnh màu từ lời (nghiêng về giữ màu gốc) — đoán sót thì yêu cầu của người dùng bị
            # bỏ mà không ai nói. Câu này đưa lời gốc + cách mở quyền đúng (cờ --chinh-mau) để AI tự đọc lời và quyết, không bỏ im lặng.
            yc = " ".join(str(viec.get("yeu_cau") or "").split())
            loi.append({"id": "chinh_mau_khong_cho_phep", "lop": "mau_video", "khong_sua_duoc": False,
                        "mo_ta": "việc này chưa có quyền chỉnh màu/LUT (viec.json cho_chinh_mau=false — máy giữ 100% màu gốc; quyền chỉ mở khi "
                                 "phiếu có cờ `--chinh-mau` hoặc lời yêu cầu nói rõ chỉnh màu). Yêu cầu gốc: "
                                 + (f"«{yc[:300]}{'…' if len(yc) > 300 else ''}»" if yc else "(trống)")
                                 + ". Đọc lời đó: người dùng THẬT SỰ xin chỉnh màu/tông/LUT/độ sáng của video → mở lại phiếu `bat-dau` như lần đầu "
                                   "và thêm `--chinh-mau` (không chắc thì hỏi người dùng); KHÔNG xin → bỏ `mau_video` khỏi công thức. "
                                   "Không bỏ yêu cầu của người dùng mà không nói với họ."})
        else:
            mau_video = {"cuong_do": so(mv_ai.get("cuong_do"), 1.0, 0, 1)}
            for k in ("sang", "tuong_phan", "bao_hoa", "am_lanh"):
                if mv_ai.get(k) is not None:
                    mau_video[k] = so(mv_ai.get(k), 0, -1, 1)
            if mv_ai.get("lut"):
                pl = gt.kho(mv_ai["lut"], "lut", "mau_video")
                if pl and not pl.lower().endswith((".cube", ".3dl")):
                    loi.append({"id": "tai_nguyen_khong_co", "lop": "mau_video", "mo_ta": f"`{mv_ai['lut']}` không phải LUT .cube/.3dl"})
                    pl = None
                mau_video["lut"] = mv_ai["lut"]; mau_video["duong"] = pl
            if mv_ai.get("ap_lop_video") is not None:
                mau_video["ap_lop_video"] = bool(mv_ai.get("ap_lop_video"))
            ld_ai = mv_ai.get("lam_dep") if isinstance(mv_ai.get("lam_dep"), dict) else None
            if ld_ai and any(float(ld_ai.get(k) or 0) > 0 for k in ("muot", "sang_da", "moi", "thon")):
                # 1.4.2 (anh: «chỉ làm mịn khi khách bật»): làm đẹp MẶC ĐỊNH TẮT — nhận khi khách tự bật (Bàn dựng / Trình chỉnh sửa ghi boi=khach)
                # hoặc chính lời khách của việc này xin làm đẹp. Mức là lựa chọn của AI / khách (không có mức đặt sẵn của máy).
                xin = re.search(r"làm đẹp|mịn da|da mịn|đẹp da|sáng da|trắng da|môi hồng|hồng môi|thon mặt|mặt thon|gọn mặt|beauty|filter da",
                                str(viec.get("yeu_cau") or "") + " " + str(viec.get("ghi_chu") or ""), re.I)
                if ld_ai.get("boi") == "khach" or xin:
                    mau_video["lam_dep"] = {k: so(ld_ai.get(k), 0, 0, 1) for k in ("muot", "sang_da", "moi", "thon") if ld_ai.get(k) is not None}
                    if ld_ai.get("boi") == "khach":
                        mau_video["lam_dep"]["boi"] = "khach"
                else:
                    may_sua.append({"lop": "mau_video", "sua": "lam_dep", "mo_ta": "làm đẹp mặt chỉ chạy khi khách bật hoặc khách xin trong lời yêu cầu "
                                                                                 "— video này khách chưa xin, bỏ lam_dep"})
            if not mau_video.get("duong") and len(mau_video) == 1:
                mau_video = None
    mau_video = _mau_kenh(du_an, viec, ho_so, mau_video, gt, may_sua, canh_bao)

    # --- bìa: phuong_an[1..N] do AI (khung_t + thiet_ke); không có khung ứng viên máy chọn, không bù biến thể
    bia_ai = ct.get("bia") if isinstance(ct.get("bia"), dict) else {}
    dn0 = dur_nguon(0) if dur_nguon(0) else 1e9

    def _chuan_tk(thiet_ke, Db):
        tk = json.loads(json.dumps(thiet_ke))
        for j, c in enumerate(tk.get("chu") or []):
            if isinstance(c, dict):
                Dc = f"{Db}.chu[{j}]"
                kd = _kieu_dang_chu(c.get("kieu_dang"), Q, f"{Dc}.kieu_dang", "bia.chu", "tieu_de")
                kd["font_duong"] = gt.font(kd["font"], "bia", "tieu_de", text=str(c.get("text") or ""), dam=kd.get("dam"), nghieng=(True if kd.get("nghieng") else None), duong=f"{Dc}.kieu_dang.font")
                c["kieu_dang"] = kd
                c["vi_tri"] = _vi_tri_chuan(c.get("vi_tri"), "chu", Q, f"{Dc}.vi_tri", may_sua, "bia")
        for h in tk.get("hinh") or []:
            if isinstance(h, dict) and h.get("duong"):
                h["duong_giai"] = gt.kho(h["duong"], "anh", "bia.hinh", bat_buoc=False)
        nen_b = tk.get("nen") if isinstance(tk.get("nen"), dict) else None
        if nen_b is None:
            nen_b = Q.lay("bia.nen", f"{Db}.nen") or {}
        else:
            nen_b = dict(nen_b)
            for k_ in ("kieu", "mo", "toi"):
                if nen_b.get(k_) is None:
                    v_ = Q.lay(f"bia.nen.{k_}", f"{Db}.nen.{k_}")
                    if v_ is not None:
                        nen_b[k_] = v_
        if nen_b.get("kieu") == "gradient":
            # 1.2.23 (G-21): góc gradient bìa — thiết kế → quyết định bia.nen.goc → thieu_truong ngay ở chuẩn hoá (bia.py không còn 90° mặc định)
            g_ = nen_b.get("goc")
            if g_ is not None and (isinstance(g_, bool) or so(g_) is None or not -360 <= so(g_) <= 360):
                Q.bat_buoc(f"{Db}.nen.goc", f"góc gradient `{g_}` phải là số độ -360..360 (0 = trái→phải, 90 = trên→dưới)")
            elif g_ is None:
                v_ = Q.lay("bia.nen.goc", f"{Db}.nen.goc")
                if v_ is not None:
                    nen_b["goc"] = v_
        if nen_b.get("kieu") in ("anh", "kho") and nen_b.get("gia_tri"):
            nen_b["duong"] = gt.kho(nen_b["gia_tri"], "nen", "bia.nen", bat_buoc=False)
        tk["nen"] = nen_b
        ng = tk.get("nguoi")
        if isinstance(ng, dict):
            for k_ in ("co", "x", "y", "bong"):
                if ng.get(k_) is None:
                    v_ = Q.lay(f"bia.nguoi.{k_}", f"{Db}.nguoi.{k_}")
                    if v_ is not None:
                        ng[k_] = v_
            if ng.get("lat") is None and Q.tuy("bia.nguoi.lat") is not None:   # R2: lat tuỳ chọn trong khuôn → không báo thieu_truong
                ng["lat"] = Q.tuy("bia.nguoi.lat")
            if "vien_sang" not in ng:
                q = Q.lay("bia.nguoi.vien_sang", f"{Db}.nguoi.vien_sang")
                ng["vien_sang"] = {"w": q.get("w"), "mau": q.get("mau")} if isinstance(q, dict) and q.get("mau") else None
            elif ng.get("vien_sang") is True:
                q = Q.lay("bia.nguoi.vien_sang", f"{Db}.nguoi.vien_sang")
                ng["vien_sang"] = dict(q) if isinstance(q, dict) else None
            if ng.get("bong") is True or "bong" not in ng:
                q = Q.lay("bia.nguoi.bong", f"{Db}.nguoi.bong")
                ng["bong"] = dict(q) if isinstance(q, dict) else None
            elif isinstance(ng.get("bong"), dict) and mau_chuan(ng["bong"].get("mau")) is None:
                Q.bat_buoc(f"{Db}.nguoi.bong.mau", "bóng người AI ghi cần mau")
        return tk

    phuong_an = []
    # 1.2.23 (F-06): KHÔNG CẦN BÌA (khách nói / chỉ cắt nhanh) — AI ghi `bia: null` hoặc `bia: {"bo": true}` → bỏ bước bìa, không bắt thiết kế
    bo_bia = ("bia" in ct and ct.get("bia") is None) or bia_ai.get("bo") is True
    pa_ai = bia_ai.get("phuong_an") if isinstance(bia_ai.get("phuong_an"), list) else (ct.get("bia") if isinstance(ct.get("bia"), list) else [])
    if bo_bia:
        if pa_ai or isinstance(bia_ai.get("thiet_ke"), dict):
            canh_bao.append({"id": "bia_bo_co_thiet_ke", "lop": "bia", "thong_tin": True,
                             "mo_ta": "bia.bo = true nhưng vẫn ghi phương án/thiết kế bìa — theo bo: KHÔNG làm bìa (muốn bìa thì bỏ `bo`)"})
        pa_ai = []
        may_sua.append({"lop": "bia", "sua": "bo", "mo_ta": "AI ghi không cần bìa (bia null / bia.bo) → bỏ bước bìa"})
    if not pa_ai and isinstance(bia_ai.get("thiet_ke"), dict):
        pa_ai = [{"ten": "thiết kế", "khung_t": bia_ai.get("khung_t"), "thiet_ke": bia_ai["thiet_ke"]}]
        may_sua.append({"lop": "bia", "sua": "phuong_an", "mo_ta": "bia.thiet_ke đơn → coi là bia.phuong_an[0] (1 bìa); nhiều bìa thì ghi phuong_an[]"})
    for i, pa in enumerate(pa_ai[:8]):
        if not isinstance(pa, dict):
            continue
        Db = f"bia.phuong_an[{i}]"
        tk_ = pa.get("thiet_ke") if isinstance(pa.get("thiet_ke"), dict) else (pa if any(k in pa for k in ("nen", "chu", "khoi", "nguoi", "hinh")) else None)
        if not tk_:
            loi.append({"id": "bia", "lop": Db, "duong": f"{Db}.thiet_ke", "khong_sua_duoc": False, "mo_ta": "phương án bìa thiếu thiet_ke{nen,nguoi,khoi,chu,hinh}"})
            continue
        kt_ = so(pa.get("khung_t"), None, 0, dn0)
        if kt_ is None:
            Q.bat_buoc(f"{Db}.khung_t", "giây gốc lấy khung bìa là lựa chọn của AI (xem bia-ung-vien.jpg / bang-khung.jpg)")
            continue
        phuong_an.append({"ten": str(pa.get("ten") or pa.get("y_tuong") or f"phương án {i + 1}")[:60], "khung_t": round(kt_, 3), "thiet_ke": _chuan_tk(tk_, Db)})
    if not bo_bia and not phuong_an and not any((l.get("duong") or "").startswith("bia") for l in loi) and not any(d.startswith("bia") for d, _ in Q.rieng):
        Q.bat_buoc("bia.phuong_an", "bìa là thiết kế của AI: phuong_an[{ten, khung_t, thiet_ke}] ≥ 1; máy không có bìa mặc định "
                                    "(khách không cần bìa thì ghi `bia: {\"bo\": true}`)")
    so_pa = nguyen(Q.lay("bia.so_phuong_an", "bia.so_phuong_an"), None, 1, 8) if phuong_an else None
    if so_pa and len(phuong_an) != so_pa:
        canh_bao.append({"id": "bia_so_phuong_an", "lop": "bia", "thong_tin": True, "mo_ta": f"AI ghi {len(phuong_an)} phương án bìa, quyết định kênh ghi {so_pa} — máy vẽ đúng {len(phuong_an)} bìa AI ghi"})
    bia = {"khung_t": phuong_an[0]["khung_t"] if phuong_an else None, "thiet_ke": phuong_an[0]["thiet_ke"] if phuong_an else None, "phuong_an": phuong_an}
    if bo_bia:
        bia["bo"] = True
    can_alpha = bool(nen_moi) or any((p_.get("thiet_ke") or {}).get("nguoi") for p_ in phuong_an) or any(l.get("lam_nen") for l in lop)

    # --- lỗi thieu_truong gộp + gộp may_sua trùng
    Q.ket(loi)
    da, ms2 = set(), []
    for m in may_sua:
        k = json.dumps(m, sort_keys=True, ensure_ascii=False, default=str)
        if k not in da:
            da.add(k); ms2.append(m)
    may_sua[:] = ms2
    ke_hoach = {
        "phien_ban": 2, "du_an": du_an, "ten": viec.get("ten") or os.path.basename(du_an), "ho_so": viec.get("ho_so"),
        "khung": [W, H], "fps": fps, "dur": dur, "vung_an_toan": chung.vung_an_toan(W, H),
        "nguon": nguon, "cat": cat, "nguon_cat": nguon_cat, "y_do": ct.get("y_do") if isinstance(ct.get("y_do"), (dict, str)) else None,
        "cat_tu_dong": {"nhip": nhip_dung or (chung.doc_json(os.path.join(du_an, "doc", "cat-de-xuat.json")) or {}).get("nhip")} if nguon_cat == "de_xuat" else (ct.get("cat_tu_dong") or None),
        "phong_cach": pc, "font": font_vai,
        "quyet_dinh": (dict(qd, _nguon=nguon_qd) if isinstance(qd, dict) else None), "quyet_dinh_nguon": nguon_qd,
        "camera": cam, "lop": lop, "phu_de": phu_de, "nen_moi": nen_moi, "chuyen_canh": chuyen, "am": am, "bia": bia,
        "mau_video": mau_video, "xuat": xuat or None,
        "can_alpha": can_alpha, "tra_kho": tra_kho, "may_sua": may_sua, "loi_chuan_hoa": loi, "canh_bao_chuan_hoa": canh_bao,
        "ghi_chu": str(ct.get("ghi_chu") or ""), "kho_san_sang": KHO_SAN_SANG,
        "kho_loi": gt._kho_loi or (None if KHO_SAN_SANG else KHO_LOI_NAP),
    }
    chung.ghi_json(os.path.join(du_an, "ke-hoach.json"), ke_hoach)
    return ke_hoach, loi


if __name__ == "__main__":
    import pprint
    if len(sys.argv) > 1:
        da = sys.argv[1]
        kh, l = chuan_hoa(da, os.path.join(da, "cong-thuc.json"))
        print("lớp:", len(kh["lop"]), "dur:", kh["dur"], "font:", kh["font"], "quyết định:", kh.get("quyet_dinh_nguon"))
        pprint.pprint(l)
        pprint.pprint(kh["may_sua"])
        pprint.pprint(kh["canh_bao_chuan_hoa"])
