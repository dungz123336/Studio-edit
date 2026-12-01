# © 2026 Studio dựng video. STUDIO-DUNG-VIDEO · BAN QUYEN.
# Phần mềm có bản quyền. CẤM sao chép, sửa đổi, dịch ngược, phân phối lại dưới mọi hình thức.
# Mọi hành vi dùng/chia sẻ trái phép đều bị truy vết theo mã bản quyền gắn trong bản giao.
"""1.2.21 (1h): DỌN RÁC — chỉ xoá thứ máy tạo lại được, không bao giờ đụng việc, hồ sơ, công thức, video đã giao ra Downloads.

    quet()                     → [{"nhom": "a|b|c", "duong", "mb", "so_tep", "tuoi_ngay", "dang_dung", "mo_ta", "can_xac_nhan"}]
    don(nhom_ds, ngay=None, duong_ds=None, xac_nhan=False) → {"xoa_mb", "so_tep", "so_muc", "loi": [...]}
    o_dia()                    → {"duong", "trong_gb", "tong_gb"}
    tom_tat(ds)                → {"a": {"mb", "so_tep", "so_muc", "dang_dung_mb"}, "b": …, "c": …}
    tu_dong_khi_thap()         → kết quả don() khi ổ chứa dự án trống < don_rac.o_trong_toi_thieu_gb (không thì None)
    xoa_dao_dien(vid)          → 1.4.0: xoá <DATA>/dao-dien/<vid>/ khi xoá việc
    cac_ban_dung_luong()       → 1.4.0: {"mb", "mb_lien_ket", "so_tep", "thu_muc"} của <thư mục giao>/cac-ban/ (chỉ báo, không dọn)

Nhóm:
  a — tái tạo được: cache trình duyệt cua-so/, .ban-cu/ trừ bản mới nhất, claude-*.log của việc đã xoá, hoc/<hs>/<ts>/ đã thành bài
      học (giữ spec/bài/ngữ pháp/ảnh), xem-trước kho của id không còn, %TEMP%/tro-ly-edit-video, %TEMP%/studio-ascii,
      %TEMP%/studio-web-trinh-duyet, %TEMP%/bg-am-*.wav, doi-chieu-*, .phieu-cu > 30 ngày, chan-doan cũ.
      1.4.0: dao-dien/<việc>/ (tệp Đạo diễn kênh) của việc đã xoá — xoá việc qua Studio thì xoá_dao_dien() dọn ngay.
      1.2.23: tai-len/ của việc đã đóng chỉ dọn tự động khi là LIÊN KẾT CỨNG (gốc còn trên máy); bản chép thật = can_xac_nhan
      (B-24). Bản chữ đọc được tai-len/doc-duoc/<việc>/ (D-16) và doc-duoc/<tên>.txt (bố cục cũ) là nhóm a thường; của việc còn
      mở = đang dùng. giong-thu/ (mẫu nghe thử, tạo lại TỐN LƯỢT giọng của khách) không còn bị kê (B-26).
      1.2.23 (T3-10): dung/thanh-pham-<giờ>.mp4 dự phòng đã bị thay (cũ hơn thành phẩm / có bản dự phòng mới hơn) + tệp tạm nối dở
      trong dung/ — bản dự phòng MỚI NHẤT khi thành phẩm chưa thay được thì giữ.
  b — cache dự án (sprite, khuc, base-*, alpha*, proxy*, am*, web*, 7-capcut/do-hoa sau khi khách xác nhận) của dự án đã đóng,
      không bước nào đang `chay`, không thuộc việc đang chạy trong DONG_CO. 1.2.23 (B-25): cả dự án BỎ DỞ (chưa giao, không thuộc
      việc nào còn HOẠT ĐỘNG — đang chạy / xếp hàng / chờ tự làm tiếp —, nhat-ky.txt cũ hơn giu_cache_ngay; việc dừng tay, lỗi
      8 lần, xoá chat đều là bỏ dở).
  c — đầu ra trùng: giao/<tên>.mp4 khi thư mục giao (Downloads) còn bản; base-* cũ hơn bản mới nhất.
Giữ: viec/, hồ sơ, cong-thuc/ke-hoach/phieu/doc/*.json, Downloads, giong/, dung/thanh-pham.mp4.
`dang_dung` = True thì chỉ liệt kê, không xoá (việc đang chạy / bước đang chạy / vừa ghi < 10 phút).
Server gán DANG_CHAY (ids việc đang chạy) và DU_AN_CUA (vid → thư mục dự án) trước khi dùng.
"""
import datetime, glob, json, os, re, shutil, sqlite3, sys, tempfile, threading, time, unicodedata

import du_lieu as D

DANG_CHAY = lambda: set()           # noqa: E731 — server gán: lambda: set(DONG_CO.chay)
DU_AN_CUA = lambda vid: []          # noqa: E731 — server gán: dong_co._du_an_cua
MOI_GHI_GIAY = 600                  # thứ vừa được ghi trong 10 phút → coi là đang dùng
DUOI_MEDIA_HOC = (".mp4", ".mov", ".mkv", ".webm", ".m4v", ".wav", ".m4a", ".aac", ".flac")
_CACHE = {"luc": 0, "ds": None}
_KHOA_QUET = threading.Lock()       # R1: hai request cùng lúc (GET /api/don-rac + luồng 6 giờ) không quét ổ hai lần song song


def _cap_nhat_do():
    """C-18: cờ SKILL/.dang-cap-nhat.json của cap_nhat.py còn không → (có cờ?, tên bản sao lần đó dùng để khôi phục | "")"""
    p = os.path.join(D.SKILL, ".dang-cap-nhat.json")
    if not os.path.exists(p):
        return False, ""
    try:
        with open(p, encoding="utf-8") as f:
            co = json.load(f)
        return True, (str(co.get("ban_sao") or "") if isinstance(co, dict) else "")
    except (OSError, ValueError):
        return True, ""                                   # cờ hỏng vẫn là cờ — không đụng bản sao nào


def _khoa_ban_cu(ten):
    """thứ tự bản sao .ban-cu/<phiên bản>-<YYYYmmdd-HHMMSS>: theo SỐ phiên bản rồi mốc giờ (R1: sắp theo chuỗi thì 1.2.10 < 1.2.9)"""
    ten = os.path.basename(ten.rstrip("\\/"))
    v, _, moc = ten.partition("-")
    try:
        return (0, tuple(int(x) for x in v.split(".")), moc)
    except ValueError:
        return (-1, (), ten)


# ---------------------------------------------------------------- cấu hình + đường dẫn
def cau_hinh():
    dr = (D.cai_dat() or {}).get("don_rac") or {}
    mac = D.MAC_DINH_CAI_DAT["don_rac"]
    try:
        o = float(dr.get("o_trong_toi_thieu_gb", mac["o_trong_toi_thieu_gb"]))
    except (TypeError, ValueError):
        o = mac["o_trong_toi_thieu_gb"]
    try:
        g = float(dr.get("giu_cache_ngay", mac["giu_cache_ngay"]))
    except (TypeError, ValueError):
        g = mac["giu_cache_ngay"]
    return {"tu_dong": bool(dr.get("tu_dong", mac["tu_dong"])), "o_trong_toi_thieu_gb": o, "giu_cache_ngay": g}


def _chung():
    try:
        v3 = os.path.join(D.SKILL, "v3")
        if v3 not in sys.path:
            sys.path.insert(0, v3)
        import chung
        return chung
    except Exception:
        return None


DU_AN_CU = "~/Videos/studio-du-an"          # nơi bản ≤ 1.2.22 tạo MỌI dự án (v2 cứng ~/Videos, kể cả Mac / khi đã đặt v3.du_an)


def thu_muc_du_an():
    """thư mục chứa mọi dự án lõi 1.3 (STUDIO_DU_AN đè được — dùng khi chạy thử). CÙNG nguồn với v3/chung.duong("du_an"),
    v2/chung.goc_du_an() và server._thu_muc_du_an() (1.2.23 D-14); lõi không nạp được → mặc định theo hệ (Mac ~/Movies)."""
    p = os.environ.get("STUDIO_DU_AN")
    if p:
        return os.path.expanduser(p)
    c = _chung()
    if c:
        try:
            return c.duong("du_an")
        except Exception as e:
            print(f"dọn rác: không đọc được thư mục dự án từ cấu hình lõi ({type(e).__name__}: {e}) — dùng mặc định theo hệ", flush=True)
    return os.path.expanduser("~/Movies/studio-du-an" if sys.platform == "darwin" else DU_AN_CU)


def cac_thu_muc_du_an():
    """1.2.23 (D-14): [thư mục dự án hiện tại] + thư mục CŨ ~/Videos/studio-du-an khi khác và còn tồn tại — dự án do bản ≤ 1.2.22 tạo
    nằm ở đó dù máy Mac (nay ~/Movies) hay cấu hình v3.du_an trỏ ổ khác; không quét thì cache GB của chúng không bao giờ được dọn.
    Chạy thử (STUDIO_DU_AN) chỉ dùng thư mục thử."""
    chinh = thu_muc_du_an()
    ds = [chinh]
    if os.environ.get("STUDIO_DU_AN"):
        return ds
    cu = os.path.expanduser(DU_AN_CU)
    try:
        if os.path.isdir(cu) and _khoa(cu) != _khoa(chinh):
            ds.append(cu)
    except (OSError, ValueError):
        pass
    return ds


def _du_an_con(goc_ds=None):
    """mọi thư mục con (ứng viên dự án) trong các thư mục dự án — glob.escape: tên có [ ] không thành ký tự đại diện"""
    ra = []
    for g in (cac_thu_muc_du_an() if goc_ds is None else goc_ds):
        ra += sorted(glob.glob(os.path.join(glob.escape(g), "*")))
    return ra


def du_lieu_v3():
    """thư mục dữ liệu lõi 1.3 (chỉ mục kho, xem trước, phan-cung.json, loi-daemon.json) — STUDIO_V3_DU_LIEU đè được"""
    p = os.environ.get("STUDIO_V3_DU_LIEU")
    if p:
        return os.path.expanduser(p)
    c = _chung()
    if c:
        try:
            return c.duong("du_lieu")
        except Exception:
            pass
    return os.path.join(D.DATA, "v3")


def thu_muc_giao():
    """mọi thư mục giao video (Downloads mặc định + ban_giao.thu_muc của từng hồ sơ)"""
    ds = [os.path.expanduser("~/Downloads")]
    for f in glob.glob(os.path.join(D.CN, "*", "cau-hinh.json")):
        t = ((D.doc_json(f) or {}).get("ban_giao") or {}).get("thu_muc")
        if t:
            ds.append(os.path.expanduser(t))
    return [d for d in dict.fromkeys(os.path.normpath(x) for x in ds) if os.path.isdir(d) and giao_hop_le(d)]


def giao_hop_le(d):
    """1.4.2 (L09-17): thư mục giao đặt nhầm là GỐC Ổ (D: gốc), thư mục nhà, hay thư mục hệ thống thì cả ổ thành vùng /media đọc được →
    không nhận làm vùng đọc (video vẫn giao vào đó được; chỉ không mở rộng quyền đọc)."""
    try:
        a = os.path.normcase(os.path.abspath(d))
    except (TypeError, ValueError):
        return False
    if os.path.dirname(a) == a:                                   # gốc ổ / «/»
        return False
    nha = os.path.normcase(os.path.abspath(os.path.expanduser("~")))
    if a == nha:
        return False
    he = [os.environ.get(k) for k in ("SystemRoot", "ProgramFiles", "ProgramFiles(x86)", "ProgramData", "APPDATA", "LOCALAPPDATA")]
    he += [os.path.join(nha, x) for x in ("AppData", "Library", ".ssh", ".config")] + ["/System", "/Library", "/usr", "/etc", "/bin"]
    for h in he:
        if h:
            h = os.path.normcase(os.path.abspath(h))
            if a == h or a.startswith(h + os.sep):
                return False
    return True


# ---------------------------------------------------------------- đo
def _co(duong):
    """(bytes, số tệp) — tệp hoặc cả cây thư mục"""
    try:
        if os.path.isfile(duong):
            return os.path.getsize(duong), 1
    except OSError:
        return 0, 0
    tong, n = 0, 0
    for goc, _, fs in os.walk(duong, onerror=lambda e: None):
        for f in fs:
            try:
                tong += os.path.getsize(os.path.join(goc, f)); n += 1
            except OSError:
                pass
    return tong, n


def _mtime(duong):
    try:
        return os.path.getmtime(duong)
    except OSError:
        return 0


def _tuoi_ngay(duong):
    m = _mtime(duong)
    return round((time.time() - m) / 86400, 1) if m else 0


def _moi_ghi(duong):
    return (time.time() - _mtime(duong)) < MOI_GHI_GIAY


def _muc(nhom, duong, mo_ta, dang_dung=False, can_xac_nhan=False, tuoi=None):
    b, n = _co(duong)
    return {"nhom": nhom, "duong": duong, "mb": round(b / 1e6, 1), "so_tep": n, "tuoi_ngay": _tuoi_ngay(duong) if tuoi is None else tuoi,
            "dang_dung": bool(dang_dung), "mo_ta": mo_ta, "can_xac_nhan": bool(can_xac_nhan)}


def o_dia(duong=None):
    duong = duong or thu_muc_du_an()
    try:
        os.makedirs(duong, exist_ok=True)
        u = shutil.disk_usage(duong)
        return {"duong": duong, "trong_gb": round(u.free / 1e9, 1), "tong_gb": round(u.total / 1e9, 1)}
    except OSError:
        return {"duong": duong, "trong_gb": None, "tong_gb": None}


# ---------------------------------------------------------------- việc đang mở → tệp tải lên còn cần
_VAI_DUNG_DO = ("loi", "hoi")                      # tin cuối là lỗi / Claude đang hỏi → việc dừng giữa chừng, khách sẽ quay lại
_VAI_DUNG_DO_CHUA_PHIEU = _VAI_DUNG_DO + ("he_thong",)   # chưa có phiếu mà tin cuối là thông báo hệ thống (hết hạn mức, mất mạng, dừng…)


def _vai_cuoi(v):
    for t in reversed(v.get("tin") or []):
        if isinstance(t, dict) and t.get("vai") != "cong_cu":
            return t.get("vai")
    return None


def _viec_mo():
    """{vid: việc} còn MỞ: đang chạy / xếp hàng / Claude đang hỏi / phiếu cuối chưa đóng / việc mới < 1 ngày chưa có phiếu.
    1.2.23 (T1-17): thêm — tin cuối là của NGƯỜI DÙNG (vừa gửi 'tiếp tục', Claude chưa nhận: _don_truoc_dung chạy TRƯỚC
    DONG_CO.gui nên lúc dọn việc chưa ở trong `chay`); tin cuối là lỗi / câu hỏi; việc CHƯA CÓ PHIẾU dừng vì lỗi / hạn mức /
    hệ thống (tin cuối loi|hoi|he_thong) — bất kể tuổi, vì khách quay lại 'tiếp tục' thì cần nguyên tư liệu."""
    chay = DANG_CHAY()
    ra = {}
    for tom in D.ds_viec():
        vid = tom["id"]
        try:
            v = D.doc_viec(vid)
        except KeyError:
            continue
        if vid in chay or v.get("cho_chu") or v.get("dang_lam") or v.get("cho_tra_loi"):
            ra[vid] = v; continue
        vai = _vai_cuoi(v)
        if vai == "nguoi_dung" or vai in _VAI_DUNG_DO:
            ra[vid] = v; continue
        try:
            ds2 = D.ds_phieu2(vid)
        except Exception:
            ds2 = []
        if ds2:
            if not ds2[-1].get("dong"):
                ra[vid] = v
        elif vai in _VAI_DUNG_DO_CHUA_PHIEU or time.time() - float(v.get("tao_luc") or 0) < 86400:
            ra[vid] = v
    return ra


# 1.2.23 (B-23): so tệp tải lên bằng ĐƯỜNG DẪN ĐẦY ĐỦ (lời gốc, dự án) hoặc TÊN + NGÀY tải (thư mục tai-len/<YYYY-MM-DD>/ khớp
# lúc gửi tin), không bao giờ chỉ bằng tên trên mọi ngày — IMG_0001.MOV của hai điện thoại khác ngày là hai tệp khác nhau.
_KEY_TEP = ("tep", "anh", "am", "tai_lieu", "mau", "lut", "font", "giong")
# tin gửi trong khoảng [ngày tải, ngày tải + 3] mới coi là cùng tệp (soạn nháp vài ngày rồi mới gửi).
# 1.2.23 (B-23 vòng 3): bỏ dung sai "ngày tải SAU ngày gửi 1 ngày" — tệp phải tải lên TRƯỚC khi gửi tin; dung sai đó làm xoá việc A
# (gửi IMG_0001.MOV hôm qua) xoá luôn IMG_0001.MOV KHÁC khách vừa thả vào ô soạn hôm nay (app.js tải lên ngay khi thả).
_NGAY_TRUOC, _NGAY_SAU = 3, 0
_TRE_GIAY = 600                         # tệp ghi xong muộn hơn lúc gửi tin quá ngần này → tải lên SAU tin → không phải tệp của tin


def _khoa(p):
    """khoá so đường dẫn: chuẩn NFC (macOS trả NFD), normpath, normcase (Windows không phân hoa/thường)"""
    return os.path.normcase(os.path.normpath(unicodedata.normalize("NFC", str(p))))


def _ngay_thu_muc(p):
    """tai-len/<YYYY-MM-DD>/… → date của thư mục ngày (None nếu tệp không nằm trong thư mục ngày)"""
    try:
        rel = os.path.relpath(p, D.TAI_LEN)
    except ValueError:
        return None
    dau = rel.replace("\\", "/").split("/", 1)[0]
    try:
        return datetime.date.fromisoformat(dau)
    except ValueError:
        return None


def _duong_tai_len_trong(obj, ra, sau=0):
    """gom mọi chuỗi trong JSON là đường dẫn nằm trong tai-len/"""
    if sau > 12:
        return
    if isinstance(obj, str):
        if len(obj) < 1024 and _khoa(obj).startswith(_khoa(D.TAI_LEN) + os.sep):
            ra.add(_khoa(obj))
    elif isinstance(obj, dict):
        for x in obj.values():
            _duong_tai_len_trong(x, ra, sau + 1)
    elif isinstance(obj, (list, tuple)):
        for x in obj:
            _duong_tai_len_trong(x, ra, sau + 1)


def _duong_du_an_tro_toi(d):
    """đường dẫn tai-len/ mà dự án d trỏ tới (phieu.json, viec.json — vd viec.json "nguon")"""
    ra = set()
    for f in ("phieu.json", "viec.json"):
        j = D.doc_json(os.path.join(d, f))
        if j:
            _duong_tai_len_trong(j, ra)
    return ra


def _tham_chieu(v, vid=None, du_an=True):
    """→ {"duong": {khoá đường đầy đủ}, "ten_luc": [(tên, lúc gửi)], "ten": {tên}} của mọi tư liệu việc v nhắc tới"""
    duong, ten_luc, ten = set(), [], set()
    chu = str(v.get("loi_goc") or "") + "\n" + str((v.get("cho_chu") or {}).get("chu") or "")
    for m in re.finditer(r"^- (.+)$", chu, re.M):
        s = m.group(1).strip()
        ten.add(os.path.basename(s))
        if os.path.isabs(s):
            duong.add(_khoa(s))
    for t in v.get("tin") or []:
        try:
            luc = float(t.get("luc") or 0)
        except (TypeError, ValueError):
            luc = 0.0
        for k in _KEY_TEP:
            x = t.get(k)
            for y in ([x] if isinstance(x, str) else x if isinstance(x, list) else []):
                b = os.path.basename(str(y))
                ten.add(b)
                ten_luc.append((b, luc))
                if os.path.isabs(str(y)):
                    duong.add(_khoa(y))
    if du_an and vid:
        try:
            for d in DU_AN_CUA(vid) or []:
                duong |= _duong_du_an_tro_toi(d)
        except Exception as e:
            print(f"dọn rác: không đọc được dự án của việc {vid}: {type(e).__name__}: {e}", flush=True)
    return {"duong": duong, "ten_luc": ten_luc, "ten": ten}


def _khop_chat(p, ref):
    """tệp p ĐÚNG là tệp việc nhắc tới: trùng đường đầy đủ, hoặc trùng tên VÀ thư mục ngày tải khớp lúc gửi tin"""
    if _khoa(p) in ref["duong"]:
        return True
    b = os.path.basename(p)
    ngay = _ngay_thu_muc(p)
    if ngay is None:
        return False
    for t, luc in ref["ten_luc"]:
        if t == b and luc:
            try:
                ngay_gui = datetime.date.fromtimestamp(luc)
            except (OverflowError, OSError, ValueError):     # mốc giờ hỏng trong tệp việc → không khớp chặt (không xoá)
                continue
            if -_NGAY_SAU <= (ngay_gui - ngay).days <= _NGAY_TRUOC and not _tai_sau(p, luc):
                return True
    return False


def _tai_sau(p, luc):
    """tệp p được ghi xong SAU lúc gửi tin (quá _TRE_GIAY) — cùng ngày, cùng tên đã bị server đổi -2, nhưng tệp tải lên lúc 00:05
    hôm sau một tin 23:58 vẫn cùng khoảng ngày → so thêm giờ ghi tệp. Không đọc được giờ → coi là không (giữ luật ngày)."""
    try:
        return os.path.getmtime(p) > float(luc) + _TRE_GIAY
    except (OSError, TypeError, ValueError):
        return False


def _khop_long(p, ref):
    """tệp p CÓ THỂ là tệp việc nhắc tới (dùng để GIỮ — thà giữ nhầm còn hơn xoá nhầm): trùng đường hoặc trùng tên ở bất kỳ ngày nào"""
    return _khoa(p) in ref["duong"] or os.path.basename(p) in ref["ten"]


def _ten_thu_ban_chu(vid):
    """tên thư mục bản chữ của việc trong tai-len/doc-duoc/ — ĐÚNG công thức server._p_ban_chu (D-16)"""
    return re.sub(r"[^a-z0-9-]", "", str(vid))[:60] or "chung"


def _ds_vid():
    """mọi mã việc có tệp viec/<vid>.json (kể cả tệp hỏng)"""
    try:
        return sorted(f[:-5] for f in os.listdir(D.VIEC) if f.endswith(".json"))
    except OSError:
        return []


def _du_an_chua_dong():
    """thư mục dự án chưa có dấu `dong` trong phieu.json (còn có thể dựng/sửa tiếp)"""
    ra = []
    for d in _du_an_con():                                   # 1.2.23 (D-14): cả thư mục dự án cũ ~/Videos (bản ≤ 1.2.22)
        if os.path.isdir(d) and not (D.doc_json(os.path.join(d, "phieu.json")) or {}).get("dong"):
            ra.append(d)
    return ra


def tep_tai_len_cua_viec(vid, tra_giu=False):
    """mọi tệp trong tai-len/ mà ĐÚNG việc này nhắc tới (xoá việc kèm bản tải lên).
    1.2.23 (B-23): so đường đầy đủ / tên + ngày tải; bỏ mọi tệp mà việc khác hoặc dự án chưa đóng của việc khác còn nhắc tới.
    tra_giu=True → (ds xoá, [(đường, lý do giữ)])."""
    try:
        v = D.doc_viec(vid)
    except KeyError:
        return ([], []) if tra_giu else []
    ref = _tham_chieu(v, vid)
    ung = []
    dd = os.path.join(D.TAI_LEN, "doc-duoc")
    if os.path.isdir(D.TAI_LEN):
        for goc, dirs, fs in os.walk(D.TAI_LEN):
            if _khoa(goc) == _khoa(dd):                # bản chữ đọc được: xét riêng ở dưới (cả cây doc-duoc/, kể cả doc-duoc/<việc>/)
                dirs[:] = []
                continue
            for f in fs:
                p = os.path.join(goc, f)
                if not f.endswith(".dang-tai") and _khop_chat(p, ref):
                    ung.append(p)
    # việc khác còn nhắc tới (đường đầy đủ, hoặc tên + ngày) → giữ
    khac, giu = [], []
    ten_viec = _ds_vid()
    for k in ten_viec:
        if k == vid:
            continue
        try:
            khac.append((k, _tham_chieu(D.doc_viec(k), k)))
        except Exception as e:                       # tệp việc hỏng (JSON lỗi) → không biết nó dùng tệp nào → giữ hết, báo rõ
            ly = f"không đọc được tệp việc {k} ({type(e).__name__}) — không chắc tệp này có còn được dùng, nên giữ lại"
            return ([], [(p, ly) for p in ung]) if tra_giu else []
    cua_minh = {_khoa(d) for d in (DU_AN_CUA(vid) or [])}
    du_an_khac = set()
    for d in _du_an_chua_dong():
        if _khoa(d) not in cua_minh:
            du_an_khac |= _duong_du_an_tro_toi(d)
    ra = []
    for p in ung:
        ly_do = next((f"việc {k} cũng dùng tệp này" for k, r in khac if _khop_chat(p, r)), None)
        if not ly_do and _khoa(p) in du_an_khac:
            ly_do = "một dự án chưa giao khác còn trỏ tới tệp này"
        if ly_do:
            giu.append((p, ly_do))
        else:
            ra.append(p)
    # bản chữ đọc được của tài liệu — 1.2.23 (B-23, theo D-16): bố cục thật là doc-duoc/<việc>/<tên.đuôi>-<băm>.txt, RIÊNG từng
    # việc → xoá cả thư mục doc-duoc/<việc này>/. Hai mã việc trùng tên thư mục (mã có ký tự lạ bị lọc) → giữ, báo.
    tbc = os.path.join(dd, _ten_thu_ban_chu(vid))
    if os.path.isdir(tbc):
        trung = [k for k in ten_viec if k != vid and _ten_thu_ban_chu(k) == _ten_thu_ban_chu(vid)]
        if trung:
            giu.append((tbc, f"thư mục bản chữ dùng chung tên với việc {trung[0]} — không tách được, giữ lại"))
        else:
            ra.append(tbc)
    # bố cục cũ (≤ 1.2.22): doc-duoc/<tên>.txt phẳng, dùng chung mọi việc — chỉ khi không còn tệp giữ lại nào cùng tên gốc
    goc_xoa = {os.path.splitext(os.path.basename(p))[0] for p in ra}
    goc_giu = {os.path.splitext(os.path.basename(p))[0] for p, _ in giu}
    for k, r in khac:
        goc_giu |= {os.path.splitext(t)[0] for t in r["ten"]}
    if os.path.isdir(dd):
        for f in os.listdir(dd):
            s = os.path.splitext(f)[0]
            if f.endswith(".txt") and os.path.isfile(os.path.join(dd, f)) and s in goc_xoa and s not in goc_giu:
                ra.append(os.path.join(dd, f))
    return (ra, giu) if tra_giu else ra


# ---------------------------------------------------------------- nhóm a
def _quet_a():
    ds = []
    # tai-len/ — 1.2.23 (B-24/T1-17): bản chép tư liệu kéo thả thường là bản DUY NHẤT Studio có → KHÔNG phải "tái tạo được":
    #   · tệp còn được việc mở nhắc tới (so lỏng: tên ở mọi ngày / đường đầy đủ) hoặc dự án chưa giao trỏ tới → đang dùng
    #   · liên kết cứng (gốc còn trên máy, xoá không mất gì) → dọn tự động được
    #   · còn lại → can_xac_nhan: tự dọn / "Dọn nhóm này" bỏ qua, chỉ xoá khi người dùng xác nhận
    viec_mo = _viec_mo()
    ref_mo = [_tham_chieu(v, vid) for vid, v in viec_mo.items()]
    thu_mo = {_ten_thu_ban_chu(vid) for vid in viec_mo}             # doc-duoc/<việc>/ của việc còn mở (D-16)
    thu_co = {_ten_thu_ban_chu(vid) for vid in _ds_vid()}           # … của việc còn tệp (mở hoặc đã đóng)
    goc_dd = os.path.join(D.TAI_LEN, "doc-duoc")
    dd = _khoa(goc_dd)
    du_an_mo = set()
    for d in _du_an_chua_dong():
        du_an_mo |= _duong_du_an_tro_toi(d)
    goc_txt = {os.path.splitext(t)[0] for r in ref_mo for t in r["ten"]}
    giu = cau_hinh()["giu_cache_ngay"]           # R1: tai-len của việc đã đóng chỉ kê khi tuổi ≥ giu_cache_ngay
    for goc, _, fs in os.walk(D.TAI_LEN):
        for f in fs:
            p = os.path.join(goc, f)
            if f.endswith(".dang-tai"):
                ds.append(_muc("a", p, "tải lên dở dang", dang_dung=_moi_ghi(p))); continue
            # bản chữ đọc được (tạo lại được từ tài liệu gốc): doc-duoc/<tên>.txt (bố cục cũ, so theo tên gốc) hoặc
            # doc-duoc/<việc>/<tên>-<băm>.txt (1.2.23 D-16, so theo mã việc) — nhóm a thường, không phải bản chép tư liệu gốc
            kg = _khoa(goc)
            doc_duoc, thu_bc = kg == dd, None
            if kg.startswith(dd + os.sep):
                doc_duoc, thu_bc = True, os.path.relpath(goc, goc_dd).replace(os.sep, "/").split("/")[0]
            if thu_bc is not None:
                dung = thu_bc in thu_mo
            elif doc_duoc:
                dung = os.path.splitext(f)[0] in goc_txt
            else:
                dung = any(_khop_long(p, r) for r in ref_mo) or _khoa(p) in du_an_mo
            dung = dung or _moi_ghi(p)
            if not dung and _tuoi_ngay(p) < giu:
                continue
            if doc_duoc:
                cua = "việc còn mở" if dung else "việc đã xoá" if thu_bc is not None and thu_bc not in thu_co else "việc đã đóng"
                ds.append(_muc("a", p, f"bản chữ đọc từ tài liệu kịch bản ({cua}) — tạo lại được từ tài liệu gốc", dang_dung=dung)); continue
            if _so_lien_ket(p) > 1:
                m = _muc("a", p, f"liên kết cứng tới tư liệu gốc vẫn còn trên máy (việc đã đóng, > {giu:g} ngày) — xoá không mất gì", dang_dung=dung)
                m["mb"] = 0.0                         # cùng dữ liệu với tệp gốc → xoá không giải phóng chỗ
                ds.append(m); continue
            ds.append(_muc("a", p, f"bản chép tư liệu gốc kéo thả vào Studio (việc đã đóng, > {giu:g} ngày) — có thể là bản DUY NHẤT, "
                                   "xoá thì không sửa tiếp video đó được; chỉ xoá khi bạn xác nhận", dang_dung=dung, can_xac_nhan=True))
    # cache trình duyệt của cửa sổ app
    cs = os.path.join(D.DATA, "cua-so")
    for mau in ("*/Cache", "*/Code Cache", "*/GPUCache", "*/DawnCache", "*/DawnGraphiteCache", "*/DawnWebGPUCache", "GrShaderCache", "ShaderCache",
                "*/Service Worker/CacheStorage", "*/Service Worker/ScriptCache", "GraphiteDawnCache", "*/blob_storage"):
        for p in glob.glob(os.path.join(cs, mau)):
            if os.path.isdir(p):
                ds.append(_muc("a", p, "cache trình duyệt cửa sổ Studio", dang_dung=_moi_ghi(p)))
    # .ban-cu/ trừ bản mới nhất. C-18 (đợt 2): còn cờ .dang-cap-nhat.json (lần cập nhật / quay về dở) → bản sao lần đó dùng để
    # khôi phục KHÔNG được kê (kể cả khi tên phiên bản lạ làm nó không đứng cuối thứ tự), các bản khác chỉ kê (đang dùng) tới khi
    # cap_nhat.py phuc-hoi xong. Thư mục ẩn .dang-sao-* / .xoa-* của cap_nhat không khớp "*" nên không bao giờ bị kê.
    co_do, sao_do = _cap_nhat_do()
    bc = sorted(glob.glob(os.path.join(D.SKILL, ".ban-cu", "*")), key=_khoa_ban_cu)
    for p in bc[:-1]:
        if co_do and os.path.basename(p) == sao_do:
            continue
        ds.append(_muc("a", p, "bản sao Studio cũ (đã có bản mới hơn)" +
                       (" — đang có lần cập nhật dở, giữ tới khi Studio tự khôi phục xong" if co_do else ""), dang_dung=co_do))
    # claude-*.log của việc đã xoá
    for p in glob.glob(os.path.join(D.DATA, "claude-*.log")):
        vid = os.path.basename(p)[7:-4]
        if not os.path.isfile(os.path.join(D.VIEC, vid + ".json")):
            ds.append(_muc("a", p, "nhật ký Claude của việc đã xoá"))
    # 1.4.0: <DATA>/dao-dien/<việc>/ (ảnh thẻ, lịch .ics, tệp dài Đạo diễn kênh tạo) của việc đã xoá
    for p in glob.glob(os.path.join(thu_muc_dao_dien(), "*")):
        vid = os.path.basename(p)
        if os.path.isdir(p) and not os.path.isfile(os.path.join(D.VIEC, vid + ".json")):
            ds.append(_muc("a", p, "tệp Đạo diễn kênh tạo cho đoạn chat đã xoá", dang_dung=_moi_ghi(p)))
    # hoc/<hs>/<ts>/: đã thành bài học → bỏ media, giữ spec/bài/ngữ pháp/ảnh
    chay = DANG_CHAY()
    thu_hoc_dang = set()
    for vid in chay:
        try:
            v = D.doc_viec(vid)
        except KeyError:
            continue
        if v.get("loai") == "hoc":
            thu_hoc_dang.add(v.get("ho_so"))
    for ts in glob.glob(os.path.join(D.DATA, "hoc", "*", "*")):
        if not os.path.isdir(ts):
            continue
        hs = os.path.basename(os.path.dirname(ts))
        dung = hs in thu_hoc_dang or _moi_ghi(ts) or _tuoi_ngay(ts) < 1
        for goc, dirs, fs in os.walk(ts):
            for d_ in list(dirs):
                if re.match(r"^(doi-chieu-.*|DA|khung.*|soi.*|cache|proxy.*)$", d_):
                    ds.append(_muc("a", os.path.join(goc, d_), "ảnh/khung trung gian của bộ học (bài học đã lưu)", dang_dung=dung)); dirs.remove(d_)
            for f in fs:
                if f.lower().endswith(DUOI_MEDIA_HOC) or f.startswith("doi-chieu-"):
                    ds.append(_muc("a", os.path.join(goc, f), "video/âm thanh mẫu đã học xong (bài học đã lưu)", dang_dung=dung))
    # xem trước kho của id không còn trong chỉ mục
    xt = os.path.join(du_lieu_v3(), "kho-chi-muc", "xem-truoc")
    ids = _id_kho()
    if ids is not None and os.path.isdir(xt):
        for f in os.listdir(xt):
            if f.startswith("_"):
                continue
            mid = f.split(".nghe.")[0] if ".nghe." in f else os.path.splitext(f)[0]
            if mid not in ids:
                ds.append(_muc("a", os.path.join(xt, f), "ảnh xem trước của tài nguyên không còn trong kho"))
    # A6: bảng AI cũ trong kho-chi-muc/bang-ai/*.jpg (bảng tạm để AI gắn nghĩa — tạo lại được)
    for p in glob.glob(os.path.join(du_lieu_v3(), "kho-chi-muc", "bang-ai", "*.jpg")):
        ds.append(_muc("a", p, "bảng ảnh tạm để AI gắn nghĩa kho", dang_dung=_moi_ghi(p)))
    # A3: tệp tạm bìa <dự án>/dung/_bia_khung-<pid>-*.png mồ côi (bình thường tự xoá; còn lại = tiến trình chết giữa chừng)
    for p in [x for d in _du_an_con() for x in glob.glob(os.path.join(glob.escape(d), "dung", "_bia_khung-*.png"))]:
        m = re.match(r"_bia_khung-(\d+)-", os.path.basename(p))
        song = bool(m) and _pid_song(int(m.group(1)))
        ds.append(_muc("a", p, "tệp tạm vẽ bìa (tiến trình đã dừng)", dang_dung=song or _moi_ghi(p)))
    # %TEMP%
    tmp = tempfile.gettempdir()
    for ten in ("tro-ly-edit-video", "studio-ascii", "studio-web-trinh-duyet"):
        p = os.path.join(tmp, ten)
        if os.path.isdir(p):
            ds.append(_muc("a", p, "tệp tạm của máy dựng", dang_dung=_moi_ghi(p) or bool(chay)))
    for p in glob.glob(os.path.join(tmp, "bg-am-*.wav")):
        ds.append(_muc("a", p, "âm tạm của bộ học", dang_dung=_moi_ghi(p)))
    # 1.2.23 (B-26): DATA/giong-thu (mẫu nghe thử giọng) KHÔNG kê — tạo lại tốn lượt giọng nói của khách, cỡ chỉ vài trăm KB
    # .phieu-cu > 30 ngày (đường thật: <skill>/.phieu-cu — bản cũ trỏ sai đường)
    for p in glob.glob(os.path.join(D.SKILL, ".phieu-cu", "*")):
        if _tuoi_ngay(p) > 30:
            ds.append(_muc("a", p, "phiếu cũ > 30 ngày"))
    # gói chẩn đoán: giữ 4
    for p in sorted(glob.glob(os.path.join(D.DATA, "chan-doan", "chan-doan-*.zip")))[:-4]:
        ds.append(_muc("a", p, "gói chẩn đoán cũ"))
    for p in glob.glob(os.path.join(D.DATA, "server.log.*")):
        ds.append(_muc("a", p, "nhật ký server đã xoay"))
    ds += _quet_phien_ai()
    return ds


# ---------------------------------------------------------------- 1.2.24: nhật ký phiên AI (Claude Code) — gỡ ảnh nhúng
NEN_PHIEN_NGAY = 7          # phiên không đổi trong 7 ngày
NEN_PHIEN_TOI_THIEU = 2e6   # chỉ tệp ≥ 2 MB (ảnh khung/bìa AI đã xem nằm nguyên base64 trong nhật ký — đo 17/11: 2,1 GB / 1 máy)
_CHU_ANH_GO = "[ảnh đã gỡ khỏi nhật ký để tiết kiệm ổ đĩa — Studio 1.2.24]"


def thu_muc_phien_ai():
    """~/.claude/projects/<thư mục app mã hoá> — nơi Claude Code ghi nhật ký các phiên Studio gọi (cwd = thư mục app)"""
    goc = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")
    return os.path.join(goc, "projects", re.sub(r"[^A-Za-z0-9]", "-", os.path.abspath(D.SKILL)))


def _quet_phien_ai():
    """phiên AI cũ (không đổi ≥ NEN_PHIEN_NGAY ngày, ≥ 2 MB, không thuộc việc đang hoạt động) → mục nhóm a có cờ "nen": dọn = GỠ ẢNH
    NHÚNG (giữ toàn bộ chữ: khách nhắn sửa tiếp việc cũ, AI vẫn đọc lại được lịch sử), không xoá tệp."""
    d = thu_muc_phien_ai()
    if not os.path.isdir(d):
        return []
    phien_dang = set()
    try:
        for vid in _viec_hoat_dong():
            try:
                ph = (D.doc_viec(vid) or {}).get("phien")
                if ph:
                    phien_dang.add(str(ph))
            except KeyError:
                pass
    except Exception:
        pass
    ds = []
    for p in glob.glob(os.path.join(d, "*.jsonl")):
        try:
            if os.path.getsize(p) < NEN_PHIEN_TOI_THIEU or _tuoi_ngay(p) < NEN_PHIEN_NGAY:
                continue
        except OSError:
            continue
        m = _muc("a", p, "nhật ký phiên AI cũ — gỡ ảnh nhúng, GIỮ chữ (nhắn sửa tiếp việc cũ vẫn được)",
                 dang_dung=os.path.splitext(os.path.basename(p))[0] in phien_dang)
        m["nen"] = True
        ds.append(m)
    return ds


def _go_anh(o):
    """thay khối ảnh base64 (tin nhắn / kết quả công cụ) bằng một dòng chữ; → (đối tượng, số ảnh đã gỡ)"""
    if isinstance(o, list):
        n = 0; ra = []
        for x in o:
            if isinstance(x, dict) and x.get("type") == "image" and isinstance(x.get("source"), dict) and x["source"].get("type") == "base64":
                ra.append({"type": "text", "text": _CHU_ANH_GO}); n += 1
            else:
                y, k = _go_anh(x); ra.append(y); n += k
        return ra, n
    if isinstance(o, dict):
        n = 0; ra = {}
        for k_, v in o.items():
            y, k = _go_anh(v); ra[k_] = y; n += k
        return ra, n
    return o, 0


def nen_phien_ai(p):
    """gỡ ảnh nhúng trong một tệp nhật ký phiên (.jsonl) — ghi tệp tạm rồi os.replace, dòng hỏng giữ nguyên. → MB tiết kiệm"""
    truoc = os.path.getsize(p)
    tam = p + f".{os.getpid()}.nen.tmp"
    go = 0
    try:
        with open(p, encoding="utf-8", errors="surrogateescape") as f, open(tam, "w", encoding="utf-8", errors="surrogateescape", newline="") as g:
            for dong in f:
                if '"base64"' not in dong:
                    g.write(dong); continue
                try:
                    o = json.loads(dong)
                except ValueError:
                    g.write(dong); continue
                o2, k = _go_anh(o)
                go += k
                g.write(json.dumps(o2, ensure_ascii=False) + ("\n" if dong.endswith("\n") else ""))
        if go == 0:
            os.remove(tam)
            return 0.0
        st = os.stat(p)
        os.replace(tam, p)
        try:
            os.utime(p, (st.st_atime, st.st_mtime))       # giữ giờ sửa: tuổi phiên không bị "trẻ lại"
        except OSError:
            pass
    finally:
        if os.path.exists(tam):
            try:
                os.remove(tam)
            except OSError:
                pass
    return round((truoc - os.path.getsize(p)) / 1e6, 1)


def _so_lien_ket(p):
    """số liên kết cứng của tệp (Windows/NTFS và macOS đều có st_nlink); lỗi → 1 (coi là bản duy nhất, an toàn)"""
    try:
        return int(os.stat(p).st_nlink or 1)
    except (OSError, AttributeError, ValueError):
        return 1


def _pid_song(pid):
    try:
        import dong_co
        return dong_co._pid_song(pid)
    except Exception:
        return False


def _id_kho():
    """tập id trong chỉ mục kho (SQLite 1g hoặc danh-muc.jsonl); None = không có chỉ mục → không phán"""
    kcm = os.path.join(du_lieu_v3(), "kho-chi-muc")
    sq = os.path.join(kcm, "kho.sqlite")
    if os.path.isfile(sq):
        try:
            con = sqlite3.connect(f"file:{sq}?mode=ro", uri=True)
            try:
                return {r[0] for r in con.execute("SELECT id FROM muc")}
            finally:
                con.close()
        except Exception:
            pass
    jl = os.path.join(kcm, "danh-muc.jsonl")
    if os.path.isfile(jl):
        ids = set()
        try:
            with open(jl, encoding="utf-8") as f:
                for ln in f:
                    try:
                        ids.add(json.loads(ln).get("id"))
                    except Exception:
                        pass
            return ids
        except OSError:
            pass
    return None


# ---------------------------------------------------------------- nhóm b + c (dự án)
def _trang_thai_du_an(d, du_an_chay):
    """→ (dong, dang_dung)"""
    ph = D.doc_json(os.path.join(d, "phieu.json")) or {}
    dong = bool(ph.get("dong"))
    chay = False
    for f in glob.glob(os.path.join(glob.escape(d), ".v3-*.json")):       # 1.2.21: .v3-chan.json là DANH SÁCH lỗi chặn (không phải trạng thái bước) → chỉ xét dict
        st = D.doc_json(f)
        if isinstance(st, dict) and st.get("trang_thai") == "chay":
            chay = True; break
    dung = chay or os.path.normpath(d) in du_an_chay or _moi_ghi(os.path.join(d, "nhat-ky.txt"))
    return dong, dung


def _ban_giao_con(d, giao_ds):
    """thư mục giao (Downloads) còn bản của dự án d (dấu .du-an trỏ về d)? → {tên tệp mp4}"""
    co = set()
    for g in giao_ds:
        for dau in glob.glob(os.path.join(g, "*", ".du-an")):
            try:
                if os.path.normpath(open(dau, encoding="utf-8").read().strip()) == os.path.normpath(d):
                    for f in os.listdir(os.path.dirname(dau)):
                        if f.lower().endswith(".mp4"):
                            co.add((f, os.path.getsize(os.path.join(os.path.dirname(dau), f))))
            except OSError:
                pass
    return co


def _ban_giao_duong(d, giao_ds):
    """1.2.24 (B5): đường các tệp mp4 trong thư mục giao (Downloads) của dự án d (dấu .du-an trỏ về d)"""
    ra = []
    for g in giao_ds:
        for dau in glob.glob(os.path.join(g, "*", ".du-an")):
            try:
                if os.path.normpath(open(dau, encoding="utf-8").read().strip()) == os.path.normpath(d):
                    thu = os.path.dirname(dau)
                    ra += [os.path.join(thu, f) for f in os.listdir(thu) if f.lower().endswith(".mp4")]
            except OSError:
                pass
    return ra


def _cung_noi_dung(p1, p2, khuc=1 << 20):
    """hai tệp cùng cỡ và trùng đầu / giữa / cuối (mỗi chỗ 1 MB) — bản giao là bản chép nguyên của thành phẩm"""
    try:
        n = os.path.getsize(p1)
        if n != os.path.getsize(p2) or n == 0:
            return False
        with open(p1, "rb") as a, open(p2, "rb") as b:
            for vt in (0, max(0, n // 2 - khuc // 2), max(0, n - khuc)):
                a.seek(vt); b.seek(vt)
                if a.read(khuc) != b.read(khuc):
                    return False
        return True
    except OSError:
        return False


def _da_lien_ket(p1, p2):
    try:
        return os.path.samefile(p1, p2)
    except OSError:
        return False


def _ban_trung_giao(d, dung, giao_ds):
    """1.2.24 (B5): dung/thanh-pham.mp4 và giao/<tên>.mp4 là BẢN CHÉP RIÊNG của video đã giao ra Downloads (bản ≤ 1.2.23 chép, không
    liên kết) → mục nhóm a cờ "lien_ket": dọn = GỘP thành một bản trên ổ (liên kết cứng), không mất gì — cả hai chỗ vẫn mở được.
    Đo 18/11 trên máy anh: 77 thành phẩm chép riêng = 5,2 GB + giao/ 1,6 GB."""
    ra = []
    giao = _ban_giao_duong(d, giao_ds)
    if not giao:
        return ra
    ung = [os.path.join(d, "dung", "thanh-pham.mp4")]
    gd = os.path.join(d, "giao")
    if os.path.isdir(gd):
        ung += [os.path.join(gd, f) for f in os.listdir(gd) if f.lower().endswith(".mp4")]
    for p in ung:
        if not os.path.isfile(p):
            continue
        for g in giao:
            if _da_lien_ket(p, g):
                break
            try:                                                   # khác ổ / khác phân vùng (macOS: so st_dev) → không liên kết được
                khac_o = (os.path.splitdrive(os.path.abspath(p))[0].lower() != os.path.splitdrive(os.path.abspath(g))[0].lower()) if D.WIN                     else os.stat(p).st_dev != os.stat(g).st_dev
            except OSError:
                khac_o = True
            if khac_o:
                continue
            if _cung_noi_dung(p, g):
                x = _muc("a", p, f"bản chép riêng của video đã giao ({os.path.basename(g)} trong Downloads) → gộp thành một bản trên ổ "
                                 "(liên kết cứng, cả hai chỗ vẫn mở được)", dang_dung=dung or _moi_ghi(p))
                x["lien_ket"] = g
                ra.append(x)
                break
    return ra


def _gop_lien_ket(p, goc):
    """thay p bằng liên kết cứng tới goc (cùng nội dung). Lỗi giữa chừng → p giữ nguyên. → MB giải phóng"""
    if _da_lien_ket(p, goc) or not _cung_noi_dung(p, goc):
        return 0.0
    mb = os.path.getsize(p) / 1e6
    tam = p + ".lien-ket"
    try:
        os.remove(tam)
    except OSError:
        pass
    os.link(goc, tam)
    try:
        os.replace(tam, p)
    except BaseException:
        try:
            os.remove(tam)
        except OSError:
            pass
        raise
    return round(mb, 1)


_DAU_HOAT_DONG = ("cho_chu", "cho_tiep", "cho_trang", "dang_lam")    # dong_co ghi xuống viec.json: xếp hàng / tin chờ / chờ lượt-mạng-hạn mức (tự làm tiếp) / đang làm


def _viec_hoat_dong():
    """1.2.23 (B-25): việc CÒN HOẠT ĐỘNG = đang chạy (DONG_CO.chay), xếp hàng / chờ tự làm tiếp (cho_chu, cho_tiep, cho_trang —
    gồm cả chờ hết hạn mức rồi tự chạy), dấu dang_lam (Studio tắt giữa lượt, mở lại sẽ làm tiếp), hoặc tin cuối của NGƯỜI DÙNG
    (vừa gửi, chưa vào hàng). KHÁC _viec_mo(): việc đã DỪNG (khách bấm dừng, lỗi 8 lần «LỖI CẦN BÁO NHÀ SẢN XUẤT», Claude hỏi mà
    khách bỏ đi) KHÔNG tính — cache dự án tái tạo được, giữ mãi thì ổ đầy. Tư liệu gốc tai-len/ vẫn giữ theo _viec_mo (T1-17)."""
    chay = DANG_CHAY()
    ra = set()
    for tom in D.ds_viec():
        vid = tom["id"]
        try:
            v = D.doc_viec(vid)
        except KeyError:
            continue
        if vid in chay or any(v.get(k) for k in _DAU_HOAT_DONG) or _vai_cuoi(v) == "nguoi_dung":
            ra.add(vid)
    return ra


def _du_an_cua_viec_hoat_dong():
    """1.2.23 (B-25): thư mục dự án thuộc việc còn HOẠT ĐỘNG (_viec_hoat_dong)"""
    ra = set()
    for vid in _viec_hoat_dong():
        try:
            ra |= {_khoa(x) for x in (DU_AN_CUA(vid) or [])}
        except Exception as e:
            print(f"dọn rác: không đọc được dự án của việc {vid}: {type(e).__name__}: {e}", flush=True)
            raise                                     # không biết dự án nào còn mở → không được coi dự án nào là bỏ dở
    return ra


def _quet_du_an():
    ds = []
    du_an_chay = set()
    for vid in DANG_CHAY():
        try:
            du_an_chay |= {os.path.normpath(x) for x in DU_AN_CUA(vid)}
        except Exception:
            pass
    try:
        du_an_mo = _du_an_cua_viec_hoat_dong()
    except Exception as e:
        print(f"dọn rác: không xác định được việc nào còn hoạt động ({type(e).__name__}: {e}) — không coi dự án nào là bỏ dở", flush=True)
        du_an_mo = None                               # None = không phán "bỏ dở" (an toàn)
    giao_ds = thu_muc_giao()
    for d in _du_an_con():                            # 1.2.23 (D-14): thư mục dự án hiện tại + thư mục cũ ~/Videos (bản ≤ 1.2.22)
        if not os.path.isdir(d):
            continue
        try:
            ds += _quet_mot_du_an(d, du_an_chay, giao_ds, du_an_mo)
        except Exception as e:                        # 1.2.21: một dự án hỏng tệp không được làm hỏng cả lượt quét
            ds.append(_muc("b", d, f"không quét được dự án này: {e}", dang_dung=True))
    return ds


def _quet_mot_du_an(d, du_an_chay, giao_ds, du_an_mo=None):
    ds = []
    if True:
        dong, dung = _trang_thai_du_an(d, du_an_chay)
        tuoi = _tuoi_ngay(os.path.join(d, "nhat-ky.txt")) if os.path.isfile(os.path.join(d, "nhat-ky.txt")) else _tuoi_ngay(d)
        cache = os.path.join(d, "cache")
        bases = sorted(glob.glob(os.path.join(cache, "base-*.mp4")), key=_mtime)
        base_cu = {os.path.normpath(p) for p in bases[:-1]}          # base cũ hơn bản mới nhất → nhóm c (không kê trùng ở b)
        # b: cache của dự án đã đóng — 1.2.23 (B-25): hoặc BỎ DỞ (chưa giao, không thuộc việc nào còn HOẠT ĐỘNG — đang chạy / xếp
        #    hàng / chờ tự làm tiếp — và nhat-ky.txt cũ hơn giu_cache_ngay; việc dừng tay / lỗi 8 lần / xoá chat đều là bỏ dở).
        #    Trước đây dự án chưa giao bị coi "đang dùng" mãi → cache GB không bao giờ dọn được.
        bo_do = (not dong and not dung and du_an_mo is not None and _khoa(d) not in du_an_mo
                 and tuoi >= cau_hinh()["giu_cache_ngay"])
        b_dung = dung or (not dong and not bo_do)
        nhan = f" — dự án bỏ dở (chưa giao, {tuoi:g} ngày không động tới)" if bo_do else ""
        for ten in ("sprite", "khuc"):
            p = os.path.join(cache, ten)
            if os.path.isdir(p):
                ds.append(_muc("b", p, f"cache {ten} (dựng lại được){nhan}", dang_dung=b_dung, tuoi=tuoi))
        if os.path.isdir(cache):
            for f in os.listdir(cache):
                if f in ("sprite", "khuc") or os.path.normpath(os.path.join(cache, f)) in base_cu:
                    continue
                if re.match(r"^(base-|alpha|proxy|am|web)", f):
                    ds.append(_muc("b", os.path.join(cache, f), f"cache dựng (proxy/alpha/base/âm/web){nhan}", dang_dung=b_dung, tuoi=tuoi))
        # 1.4.2 (L10-5): bộ đệm của trình chỉnh sửa (v4/xem) — đặt tên theo băm, không giới hạn: xem-doan/, nen-xem-*.mp4, ban-xem-*,
        # cache/xem-phu/*.webp. Đều dựng lại được khi mở lại trình chỉnh sửa (proxy cũng dựng lại được từ nguồn — B1).
        dd = os.path.join(d, "dung")
        if os.path.isdir(os.path.join(dd, "xem-doan")):
            ds.append(_muc("b", os.path.join(dd, "xem-doan"), f"bộ đệm xem trình chỉnh sửa (dựng lại được){nhan}", dang_dung=b_dung, tuoi=tuoi))
        for f in sorted(glob.glob(os.path.join(dd, "nen-xem-*")) + glob.glob(os.path.join(dd, "ban-xem-*"))):
            ds.append(_muc("b", f, f"bản xem trình chỉnh sửa (dựng lại được){nhan}", dang_dung=b_dung, tuoi=tuoi))
        if os.path.isdir(os.path.join(cache, "xem-phu")):
            ds.append(_muc("b", os.path.join(cache, "xem-phu"), f"lớp phủ xem trước (dựng lại được){nhan}", dang_dung=b_dung, tuoi=tuoi))
        dh = os.path.join(d, "7-capcut", "do-hoa")
        if os.path.isdir(dh):
            ds.append(_muc("b", dh, "gói tách lớp CapCut (.mov) — xoá khi đã mở xong trong CapCut" + nhan, dang_dung=b_dung, can_xac_nhan=True, tuoi=tuoi))
        # c: đầu ra trùng
        gd = os.path.join(d, "giao")
        trung = _ban_trung_giao(d, dung, giao_ds)                  # 1.2.24 (B5): gộp bản chép trùng (nhóm a, tự dọn được)
        ds += trung
        da_gop = {os.path.normpath(x["duong"]) for x in trung}
        if os.path.isdir(gd):
            con = _ban_giao_con(d, giao_ds)
            for f in os.listdir(gd):
                p = os.path.join(gd, f)
                if f.lower().endswith(".mp4") and os.path.isfile(p) and os.path.normpath(p) not in da_gop:
                    try:
                        if (f, os.path.getsize(p)) in con:
                            ds.append(_muc("c", p, "bản video đã có trong thư mục giao (Downloads)", dang_dung=dung, tuoi=tuoi))
                    except OSError:
                        pass
        for p in bases[:-1]:
            ds.append(_muc("c", p, "base cũ hơn bản mới nhất", dang_dung=dung, tuoi=tuoi))
        ds += _thanh_pham_thua(d, dung)                               # 1.2.23 (T3-10)
    return ds


# 1.2.23 (T3-10): dung/ghep._thay_thanh_pham — thành phẩm cũ đang được mở (Windows: trình phát / Studio /media) → bản mới lưu thành
# dung/thanh-pham-<YYYYmmdd-HHMMSS>.mp4. v3/cau_noi._don_ban_du_phong xoá bản thừa khi lần dựng sau thay được thành phẩm, nhưng chỉ khi
# CÓ lần dựng sau (khách bỏ dở dự án → nằm mãi) và xoá không được lúc đó (tệp đang mở) thì «để lần sau». Dọn rác là lưới đỡ.
_BAN_DU_PHONG = re.compile(r"^thanh-pham-\d{8}-\d{6}\.mp4$")          # CÙNG mẫu với v3/cau_noi._BAN_DU_PHONG
_TAM_DUNG = re.compile(r"(\.tmp\.mp4|\.luot\d+\.mkv)$")                # nối / lượt trung gian ghi dở (tiến trình bị giết giữa chừng)


def _thanh_pham_thua(d, dung):
    """bản thành phẩm dự phòng THỪA trong <dự án>/dung/ → mục nhóm a:
    - cũ hơn (hoặc bằng) dung/thanh-pham.mp4 hiện tại = thành phẩm đã được thay bằng bản mới hơn;
    - không phải bản dự phòng mới nhất = đã có bản dự phòng mới hơn.
    Bản dự phòng MỚI NHẤT mà thành phẩm chưa thay được (hoặc không còn) → GIỮ, không kê: đó là lần dựng mới nhất của khách.
    Kèm tệp tạm nối dở (.tmp.mp4 / .luotN.mkv). Dự án đang dùng hoặc tệp vừa ghi < 10 phút → đang dùng (chỉ kê, không xoá)."""
    thu = os.path.join(d, "dung")
    try:
        ten = os.listdir(thu)
    except OSError:
        return []
    tp = os.path.join(thu, "thanh-pham.mp4")
    moc_tp = _mtime(tp) if os.path.isfile(tp) else 0
    dp = sorted((_mtime(os.path.join(thu, t)), t) for t in ten if _BAN_DU_PHONG.match(t) and os.path.isfile(os.path.join(thu, t)))
    ra = []
    for i, (m, t) in enumerate(dp):
        p = os.path.join(thu, t)
        if moc_tp and m <= moc_tp:
            ly = "thành phẩm đã được thay bằng bản mới hơn"
        elif i < len(dp) - 1:
            ly = "đã có bản dự phòng mới hơn"
        else:
            continue
        ra.append(_muc("a", p, f"bản thành phẩm dự phòng cũ (lần nối khi video đang được mở) — {ly}", dang_dung=dung or _moi_ghi(p)))
    for t in ten:
        p = os.path.join(thu, t)
        if _TAM_DUNG.search(t) and os.path.isfile(p):
            ra.append(_muc("a", p, "tệp tạm nối thành phẩm dở (lần dựng bị dừng giữa chừng)", dang_dung=dung or _moi_ghi(p)))
    return ra


# ---------------------------------------------------------------- API
def _quet_het():
    ds = []
    for f in (_quet_a, _quet_du_an):
        try:
            ds += f()
        except Exception as e:
            ds.append({"nhom": "a", "duong": "", "mb": 0, "so_tep": 0, "tuoi_ngay": 0, "dang_dung": True, "mo_ta": f"lỗi quét: {e}", "can_xac_nhan": False})
    return ds


def _loc(ds, nhom):
    return [x for x in ds if x["nhom"] == nhom] if nhom else list(ds)


def quet(nhom=None, moi=False, han_giay=None):
    """mọi mục rác (hoặc một nhóm). Kết quả nhớ 60 s (ổ lớn quét lâu) — moi=True quét lại.
    R1: han_giay=N → không chặn quá N giây: bộ nhớ còn mới thì trả ngay; không thì quét ở luồng phụ, chờ tối đa N giây,
    chưa xong → trả None (luồng phụ vẫn chạy tiếp và ghi vào bộ nhớ cho lần sau)."""
    if han_giay is not None:
        with _KHOA_QUET:
            if not moi and _CACHE["ds"] is not None and time.time() - _CACHE["luc"] <= 60:
                return _loc(_CACHE["ds"], nhom)
        kq = {}

        def lam():
            with _KHOA_QUET:
                kq["ds"] = _quet_het()
                _CACHE.update(luc=time.time(), ds=kq["ds"])
        t = threading.Thread(target=lam, daemon=True); t.start(); t.join(han_giay)
        return _loc(kq["ds"], nhom) if "ds" in kq else None
    with _KHOA_QUET:
        if moi or _CACHE["ds"] is None or time.time() - _CACHE["luc"] > 60:
            _CACHE.update(luc=time.time(), ds=_quet_het())
        ds = _CACHE["ds"]
    return _loc(ds, nhom)


def quet_nhanh_a(han_giay=5.0):
    """R1: chỉ nhóm a (tai-len, cache cửa sổ, tệp tạm…) ở luồng phụ, chờ tối đa han_giay → ds hoặc None (chưa xong)"""
    kq = {}

    def lam():
        try:
            kq["ds"] = _quet_a()
        except Exception:
            kq["ds"] = []
    t = threading.Thread(target=lam, daemon=True); t.start(); t.join(han_giay)
    return kq.get("ds")


def tom_tat(ds=None):
    ds = quet() if ds is None else ds
    ra = {k: {"mb": 0.0, "so_tep": 0, "so_muc": 0, "dang_dung_mb": 0.0, "can_xac_nhan_mb": 0.0} for k in ("a", "b", "c")}
    for x in ds:
        t = ra.setdefault(x["nhom"], {"mb": 0.0, "so_tep": 0, "so_muc": 0, "dang_dung_mb": 0.0, "can_xac_nhan_mb": 0.0})
        t["so_muc"] += 1
        if x["dang_dung"]:
            t["dang_dung_mb"] = round(t["dang_dung_mb"] + x["mb"], 1); continue
        if x.get("can_xac_nhan"):
            t["can_xac_nhan_mb"] = round(t["can_xac_nhan_mb"] + x["mb"], 1)
        t["mb"] = round(t["mb"] + x["mb"], 1); t["so_tep"] += x["so_tep"]
    return ra


def _xoa(p):
    if os.path.isdir(p) and not os.path.islink(p):
        shutil.rmtree(p)
    else:
        os.remove(p)


def _la_ban_sao(p):
    try:
        return os.path.normcase(os.path.dirname(os.path.normpath(p))) == os.path.normcase(os.path.join(D.SKILL, ".ban-cu"))
    except (TypeError, ValueError):
        return False


def don(nhom_ds, ngay=None, duong_ds=None, xac_nhan=False, ds=None):
    """xoá các mục thuộc nhom_ds (vd ["a","b"]) hoặc đúng các đường dẫn duong_ds (phải là mục quét ra). ngay: chỉ xoá mục có tuổi ≥ ngay
    (nhóm b mặc định giu_cache_ngay). Mục dang_dung không bao giờ xoá; mục can_xac_nhan chỉ xoá khi xac_nhan=True.
    R1: ds = danh sách đã quét sẵn (quet_nhanh_a / quet(han_giay=…)) → không quét lại cả ổ."""
    cfg = cau_hinh()
    nhom_ds = set(nhom_ds or [])
    chon = {os.path.normpath(x) for x in (duong_ds or [])}
    kq = {"xoa_mb": 0.0, "so_tep": 0, "so_muc": 0, "loi": []}
    for x in (list(ds) if ds is not None else quet(moi=True)):
        if not x["duong"]:
            continue
        if chon:
            if os.path.normpath(x["duong"]) not in chon:
                continue
        elif x["nhom"] not in nhom_ds:
            continue
        if x["dang_dung"] or (x.get("can_xac_nhan") and not xac_nhan):
            continue
        if _la_ban_sao(x["duong"]) and _cap_nhat_do()[0]:    # C-18: ds quét sẵn từ trước khi lần cập nhật bắt đầu → xét lại lúc xoá
            continue
        han = ngay if ngay is not None else (cfg["giu_cache_ngay"] if x["nhom"] == "b" else None)
        if han is not None and x["tuoi_ngay"] < float(han):
            continue
        try:
            if x.get("nen"):                                      # 1.2.24: nhật ký phiên AI — gỡ ảnh, không xoá tệp
                kq["xoa_mb"] = round(kq["xoa_mb"] + nen_phien_ai(x["duong"]), 1); kq["so_muc"] += 1
                continue
            if x.get("lien_ket"):                                 # 1.2.24 (B5): bản chép trùng bản giao — gộp, không xoá
                kq["xoa_mb"] = round(kq["xoa_mb"] + _gop_lien_ket(x["duong"], x["lien_ket"]), 1); kq["so_muc"] += 1
                continue
            _xoa(x["duong"])
            kq["xoa_mb"] = round(kq["xoa_mb"] + x["mb"], 1); kq["so_tep"] += x["so_tep"]; kq["so_muc"] += 1
        except Exception as e:
            kq["loi"].append(f"{x['duong']}: {type(e).__name__}: {e}")
    _CACHE["ds"] = None
    return kq


def tu_dong_khi_thap(ds_a=None):
    """trước khi gửi việc dựng / theo luồng: ổ chứa dự án trống < ngưỡng → dọn a rồi b. → kết quả hoặc None
    R1: ds_a = kết quả quet_nhanh_a() đã có → bước a không quét lại."""
    cfg = cau_hinh()
    if not cfg["tu_dong"]:
        return None
    o = o_dia()
    if o["trong_gb"] is None or o["trong_gb"] >= cfg["o_trong_toi_thieu_gb"]:
        return None
    kq = don(["a"], ds=ds_a)
    if o_dia()["trong_gb"] < cfg["o_trong_toi_thieu_gb"]:
        kb = don(["b"], ngay=0)
        kq = {"xoa_mb": round(kq["xoa_mb"] + kb["xoa_mb"], 1), "so_tep": kq["so_tep"] + kb["so_tep"], "so_muc": kq["so_muc"] + kb["so_muc"], "loi": kq["loi"] + kb["loi"]}
    kq["o_truoc_gb"], kq["o_sau_gb"] = o["trong_gb"], o_dia()["trong_gb"]
    return kq


def tu_dong_dinh_ky():
    """lúc mở Studio + mỗi 6 giờ: dọn nhóm a và cache dự án đóng quá giu_cache_ngay (khi don_rac.tu_dong bật)"""
    cfg = cau_hinh()
    if not cfg["tu_dong"]:
        return None
    return don(["a", "b"])


def _la_thu_muc_du_an(p):
    """R1 chốt an toàn: chỉ rmtree thư mục CÓ DẤU dự án (phieu.json / viec.json / cong-thuc.json) và KHÔNG phải gốc dự án, nhà, ổ, thư mục dữ liệu"""
    try:
        p = os.path.normpath(os.path.abspath(p))
    except Exception:
        return False
    if not os.path.isdir(p):
        return False
    cam = {os.path.normpath(os.path.abspath(x)) for x in (*cac_thu_muc_du_an(), os.path.expanduser("~"), D.DATA, D.SKILL, D.VIEC, D.TAI_LEN,
                                                          os.path.expanduser("~/Downloads"))}
    if p in cam or os.path.dirname(p) == p or any(c.startswith(p + os.sep) for c in cam):
        return False
    return any(os.path.isfile(os.path.join(p, f)) for f in ("phieu.json", "viec.json", "cong-thuc.json"))


def thu_muc_dao_dien():
    """1.4.0: <DATA>/dao-dien — mỗi việc Đạo diễn kênh một thư mục con (cùng chỗ với dao_dien_kenh.thu_ra)"""
    return os.path.join(D.DATA, "dao-dien")


def _thu_dao_dien(vid):
    """thư mục tệp Đạo diễn của việc vid | None khi mã việc lạ (chặn ../, tên rỗng)"""
    vid = str(vid or "")
    return os.path.join(thu_muc_dao_dien(), vid) if re.fullmatch(r"[a-z0-9-]{1,80}", vid) else None


def xoa_dao_dien(vid):
    """1.4.0: xoá việc → xoá luôn <DATA>/dao-dien/<vid>/ (chỉ máy tạo ra cho đoạn chat đó). → MB đã xoá (0 khi không có)"""
    p = _thu_dao_dien(vid)
    if not p or not os.path.isdir(p) or os.path.islink(p):
        return 0.0
    b, _ = _co(p)
    shutil.rmtree(p)
    _CACHE["ds"] = None
    return round(b / 1e6, 1)


def cac_ban_dung_luong():
    """1.4.0: dung lượng các bản đã giao được giữ (<thư mục giao>/cac-ban/) — chỉ BÁO, không bao giờ dọn ở đây (khách tự xoá bản cũ).
    → {"mb": chỗ thật sự chiếm, "mb_lien_ket": phần dùng chung dữ liệu với tệp khác (liên kết cứng, xoá không giải phóng),
       "so_tep", "thu_muc": [đường dẫn cac-ban/ có tệp]}"""
    import cac_ban
    ra = {"mb": 0.0, "mb_lien_ket": 0.0, "so_tep": 0, "thu_muc": []}
    tong, chung = 0, 0
    for g in thu_muc_giao():
        thu = os.path.join(g, cac_ban.THU_MUC)
        co = False
        for goc, _, fs in os.walk(thu, onerror=lambda e: None):
            for f in fs:
                p = os.path.join(goc, f)
                try:
                    b = os.path.getsize(p)
                except OSError:
                    continue
                co = True; ra["so_tep"] += 1
                if _so_lien_ket(p) > 1:
                    chung += b
                else:
                    tong += b
        if co:
            ra["thu_muc"].append(thu)
    ra["mb"], ra["mb_lien_ket"] = round(tong / 1e6, 1), round(chung / 1e6, 1)
    return ra


def xoa_cua_viec(vid, du_an_ds):
    """xoá việc KÈM thư mục dự án + bản tải lên + nhật ký + phiếu (nút xoá có ô «xoá cả thư mục dự án và bản tải lên»)"""
    kq = {"xoa_mb": 0.0, "so_tep": 0, "so_muc": 0, "loi": [], "giu_lai": []}
    ds = []
    for d in du_an_ds or []:
        if _la_thu_muc_du_an(d):
            ds.append(d)
        elif d:
            kq["loi"].append(f"{d}: không giống thư mục dự án (không có phieu.json/viec.json) hoặc là thư mục gốc — không xoá")
    tl, giu = tep_tai_len_cua_viec(vid, tra_giu=True)          # 1.2.23 (B-23): chỉ đúng tệp của việc này; tệp việc khác còn dùng → giữ, báo
    kq["giu_lai"] = [f"{p}: {ly}" for p, ly in giu]
    ds += tl + [os.path.join(D.DATA, f"claude-{vid}.log")]
    if _thu_dao_dien(vid):
        ds.append(_thu_dao_dien(vid))                            # 1.4.0: tệp Đạo diễn kênh của việc
    ds += glob.glob(os.path.join(D.PHIEU_VIEC, vid + "*")) + glob.glob(os.path.join(D.PHIEU2, vid + "*"))
    for p in ds:
        if not os.path.exists(p):
            continue
        b, n = _co(p)
        try:
            _xoa(p)
            kq["xoa_mb"] = round(kq["xoa_mb"] + b / 1e6, 1); kq["so_tep"] += n; kq["so_muc"] += 1
        except Exception as e:
            kq["loi"].append(f"{p}: {type(e).__name__}: {e}")
    _CACHE["ds"] = None
    return kq


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="dọn rác Studio")
    ap.add_argument("lenh", choices=["quet", "don"], nargs="?", default="quet")
    ap.add_argument("--nhom", default="a")
    ap.add_argument("--ngay", type=float, default=None)
    a = ap.parse_args()
    if a.lenh == "quet":
        print(json.dumps({"o": o_dia(), "tom_tat": tom_tat(), "muc": quet(moi=True)}, ensure_ascii=False, indent=1))
    else:
        print(json.dumps(don(list(a.nhom), a.ngay), ensure_ascii=False, indent=1))
