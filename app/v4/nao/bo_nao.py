# © 2026 Studio dựng video. STUDIO-DUNG-VIDEO · BAN QUYEN.
# Phần mềm có bản quyền. CẤM sao chép, sửa đổi, dịch ngược, phân phối lại dưới mọi hình thức.
"""1.3.0 — BỘ NÃO TỪNG HỒ SƠ KÊNH. Trí nhớ nằm trong TỆP của hồ sơ, không nằm trong đoạn chat: máy ghi, máy nạp.

Thư mục `nao/ca-nhan/<hồ sơ>/bo-nao/`:
  su-kien/<năm-tháng>.jsonl   SỔ SỰ KIỆN — máy ghi, chỉ nối thêm (tin khách nguyên văn, giao video, sửa tay, dữ liệu cũ, kết quả xử lý).
  tri-nho.json                THẺ NHỚ — AI ghi, máy kiểm khuôn. Thẻ không bao giờ bị xoá: điều mới thay điều cũ thì thẻ cũ «đã thay».
  video/<mã dự án>.json       THẺ VIDEO — máy ghi lúc giao (yêu cầu, nghiệm thu, đã dùng gì, góp ý sau giao).
  tu-dien.json                TỪ RIÊNG của kênh (tên riêng, thuật ngữ) cho bước nghe chữ và phụ đề.
  trang-thai.json             chỉ mục dựng lại được từ sổ sự kiện (tin chưa xử lý, khoá chống trùng, phiên bản bộ não).
  sao-luu/                    20 bản thẻ nhớ gần nhất.
`nao/ca-nhan/<hồ sơ>/BAN-SAC.md` là BẢN HIỆN HÀNH do máy dựng lại từ các thẻ còn hiệu lực (người đọc được).

Mô-đun này KHÔNG mang gu: không ngưỡng thẩm mỹ, không dò nghĩa câu chữ của khách. Máy chỉ ghi, kiểm khuôn, xếp, nạp.
Chỉ dùng thư viện chuẩn — nạp được từ máy chủ Studio, máy chủ công cụ (MCP) và script cập nhật.
"""
import contextlib, json, os, re, shutil, threading, time, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(os.path.dirname(HERE))
HS_RE = re.compile(r"[\w.-]{1,80}")
SCHEMA = 1
GIU_SAO_LUU = 20

# nguồn của thẻ, xếp theo độ tin cậy (đầu = mạnh nhất). Thẻ nguồn yếu hơn không thay được thẻ nguồn mạnh hơn.
NGUON = ("khach_noi", "sua_tay", "video_mau", "du_lieu_cu", "ai_quan_sat")
NGUON_TEN = {"khach_noi": "khách nói", "sua_tay": "khách sửa tay", "video_mau": "video mẫu", "du_lieu_cu": "dữ liệu bản cũ",
             "ai_quan_sat": "AI nhận xét"}
# chủ đề chỉ để XẾP bản hiện hành (không phải luật): chủ đề lạ vẫn nhận, in ở cuối
CHU_DE = ("cat", "nhip", "chu", "phu_de", "mau", "broll", "chuyen_canh", "hieu_ung", "am", "bia", "bo_cuc", "tu_rieng", "quy_trinh", "khac")
CHU_DE_TEN = {"cat": "Cắt, xử lý thô", "nhip": "Nhịp", "chu": "Chữ trên hình", "phu_de": "Phụ đề", "mau": "Màu", "broll": "B-roll, cảnh chèn",
              "chuyen_canh": "Chuyển cảnh, zoom", "hieu_ung": "Hiệu ứng, đồ hoạ", "am": "Nhạc, tiếng động, giọng", "bia": "Bìa",
              "bo_cuc": "Bố cục", "tu_rieng": "Tên riêng, cách viết", "quy_trinh": "Cách làm việc", "khac": "Khác"}
LOAI_THE = ("gu", "loi_da_gap")
PHAM_VI = ("kenh", "loai_video", "video")
LOAI_SK = ("tin_khach", "giao", "sua_tay", "tra_loi_ai", "du_lieu_cu", "nghiem_thu", "xu_ly", "the", "nhap")
XU_LY = ("the", "chi_video", "khong_gop_y", "da_co")

_GIU = threading.local()


class LoiBoNao(Exception):
    """sai khuôn / sai hồ sơ — nội dung lỗi nói rõ cần sửa gì"""


# ───────────────────────────── đường dẫn + khoá ─────────────────────────────
def goc_ca_nhan():
    return os.environ.get("STUDIO_CA_NHAN") or os.path.join(APP, "nao", "ca-nhan")


def thu_muc_ho_so(hs):
    if not isinstance(hs, str) or not HS_RE.fullmatch(hs) or hs in (".", ".."):
        raise LoiBoNao(f"mã hồ sơ không hợp lệ: {hs!r}")
    return os.path.join(goc_ca_nhan(), hs)


def thu_muc(hs):
    return os.path.join(thu_muc_ho_so(hs), "bo-nao")


def co(hs):
    try:
        return os.path.isdir(thu_muc(hs))
    except LoiBoNao:
        return False


@contextlib.contextmanager
def khoa(hs, toi_da=30):
    """khoá tệp của MỘT hồ sơ (nhiều việc chạy song song, nhiều tiến trình cùng ghi). Vào lại được trong cùng luồng.
    Khoá bỏ quên > 20 s (tiến trình chết) tự gỡ — mọi thao tác dưới khoá đều ngắn."""
    d = thu_muc(hs)
    os.makedirs(d, exist_ok=True)
    giu = getattr(_GIU, "n", None)
    if giu is None:
        giu = _GIU.n = {}
    if giu.get(hs):
        giu[hs] += 1
        try:
            yield
        finally:
            giu[hs] -= 1
        return
    p = os.path.join(d, ".khoa")
    han = time.time() + toi_da
    fd = None
    while True:
        try:
            fd = os.open(p, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            break
        except FileExistsError:
            with contextlib.suppress(OSError):
                if time.time() - os.path.getmtime(p) > 20:
                    os.remove(p)
                    continue
            if time.time() > han:
                raise LoiBoNao(f"không lấy được khoá bộ não của hồ sơ {hs} sau {toi_da} s")
            time.sleep(0.02)
        except PermissionError:                     # Windows: tệp khoá đang bị xoá dở
            if time.time() > han:
                raise LoiBoNao(f"không lấy được khoá bộ não của hồ sơ {hs} sau {toi_da} s")
            time.sleep(0.02)
    giu[hs] = 1
    _GIU.tt = getattr(_GIU, "tt", None) or {}
    _GIU.tt[hs] = {"tt": None, "ban": False, "khoa": p, "cham": time.time()}
    try:
        yield
    finally:
        try:
            o = _GIU.tt.pop(hs, None)
            if o and o["ban"] and o["tt"] is not None:      # chỉ mục ghi MỘT lần cho cả lô thao tác dưới khoá
                _ghi_json(_p_tt(hs), o["tt"], bak=False, ben=False)
        finally:
            giu[hs] = 0
            with contextlib.suppress(OSError):
                os.close(fd)
            with contextlib.suppress(OSError):
                os.remove(p)


def _cham_khoa(hs):
    """lô thao tác dài dưới khoá (di trú hàng nghìn tin): chạm tệp khoá để tiến trình khác không coi là khoá bỏ quên"""
    o = (getattr(_GIU, "tt", None) or {}).get(hs)
    if o and time.time() - o["cham"] > 5:
        o["cham"] = time.time()
        with contextlib.suppress(OSError):
            os.utime(o["khoa"], None)


def _doc_json(p, mac_dinh=None):
    for q in (p, p + ".bak"):
        try:
            with open(q, encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            continue
    return mac_dinh


def _ghi_json(p, o, bak=True, ben=True):
    """ghi nguyên tử: tệp tạm → fsync → đổi tên; giữ bản lành trước đó làm .bak (mất điện giữa lúc ghi không làm hỏng tệp).
    ben=False: bỏ fsync cho tệp DỰNG LẠI ĐƯỢC (chỉ mục) — nhanh hơn nhiều khi bộ não lớn."""
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tam = f"{p}.{os.getpid()}.{threading.get_ident()}.tmp"
    try:
        with open(tam, "w", encoding="utf-8") as f:
            json.dump(o, f, ensure_ascii=False, **({"indent": 1} if ben else {"separators": (",", ":")}))
            f.flush()
            if ben:
                os.fsync(f.fileno())
        if bak and os.path.isfile(p):
            with contextlib.suppress(OSError):
                shutil.copy2(p, p + ".bak")
        for i in range(40):
            try:
                os.replace(tam, p)
                break
            except PermissionError:
                if i == 39:
                    raise
                time.sleep(0.05)
    except BaseException:
        with contextlib.suppress(OSError):
            os.remove(tam)
        raise


def _ghi_chu(p, s):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tam = f"{p}.{os.getpid()}.{threading.get_ident()}.tmp"
    with open(tam, "w", encoding="utf-8") as f:
        f.write(s)
        f.flush()
        os.fsync(f.fileno())
    for i in range(40):
        try:
            os.replace(tam, p)
            return
        except PermissionError:
            if i == 39:
                raise
            time.sleep(0.05)


# ───────────────────────────── trạng thái (chỉ mục dựng lại được) ─────────────────────────────
def _p_tt(hs):
    return os.path.join(thu_muc(hs), "trang-thai.json")


def _tt_rong():
    return {"schema": SCHEMA, "phien_ban": 0, "cho_xu_ly": {}, "da_co": {}, "so_su_kien": 0, "da_chuyen": {}}


def _su_kien_moi_hon(hs):
    """sổ sự kiện có dòng ghi SAU lần ghi chỉ mục gần nhất (tiến trình chết giữa lô) → chỉ mục cũ, phải dựng lại"""
    try:
        m = os.path.getmtime(_p_tt(hs))
        d = os.path.join(thu_muc(hs), "su-kien")
        return any(os.path.getmtime(os.path.join(d, x)) > m + 2 for x in os.listdir(d) if x.endswith(".jsonl"))
    except OSError:
        return False


def trang_thai(hs):
    o = (getattr(_GIU, "tt", None) or {}).get(hs)
    if o is not None and o["tt"] is not None:        # đang giữ khoá: dùng bản trong bộ nhớ của lô này
        return o["tt"]
    tt = _doc_json(_p_tt(hs))
    co_so = os.path.isdir(os.path.join(thu_muc(hs), "su-kien"))
    if (not isinstance(tt, dict) or not isinstance(tt.get("cho_xu_ly"), dict) or not isinstance(tt.get("da_co"), dict)
            or (co_so and _su_kien_moi_hon(hs))):
        tt = _dung_lai(hs, tt) if co_so else _tt_rong()
        if o is not None:
            o["ban"] = True
    for k, v in _tt_rong().items():
        tt.setdefault(k, v)
    if o is not None:
        o["tt"] = tt
    return tt


def _luu_tt(hs, tt):
    o = (getattr(_GIU, "tt", None) or {}).get(hs)
    if o is not None:                                # dưới khoá: đánh dấu, nhả khoá ngoài cùng mới ghi đĩa
        o["tt"], o["ban"] = tt, True
        _cham_khoa(hs)
        return
    _ghi_json(_p_tt(hs), tt, bak=False, ben=False)


def phien_ban(hs):
    """số tăng mỗi lần bộ não đổi (thẻ mới / thay / gỡ, tin khách mới) — phiên AI nhớ «phiên bản đã thấy» để máy nạp phần mới"""
    try:
        return int(trang_thai(hs).get("phien_ban") or 0)
    except LoiBoNao:
        return 0


def _dung_lai(hs, cu=None):
    tt = _tt_rong()
    if isinstance(cu, dict) and isinstance(cu.get("da_chuyen"), dict):
        tt["da_chuyen"] = cu["da_chuyen"]
    pb_cu = int(cu.get("phien_ban") or 0) if isinstance(cu, dict) and str(cu.get("phien_ban") or "0").isdigit() else 0
    for sk in doc_su_kien(hs):
        tt["so_su_kien"] += 1
        tt["phien_ban"] += 1
        if sk.get("khoa_trung"):
            tt["da_co"][sk["khoa_trung"]] = sk["id"]
        if sk.get("loai") in ("tin_khach", "du_lieu_cu") and sk.get("can_xu_ly", True):
            tt["cho_xu_ly"][sk["id"]] = {"luc": sk.get("luc"), "loai": sk["loai"], "viec": sk.get("viec")}
        elif sk.get("loai") == "xu_ly":
            tt["cho_xu_ly"].pop(sk.get("cho"), None)
    tt["phien_ban"] = max(tt["phien_ban"], pb_cu) + 1          # phiên bản chỉ tăng — phiên AI đang chạy luôn thấy «có thay đổi»
    return tt


def dung_lai_trang_thai(hs):
    """trang-thai.json hỏng / mất / cũ hơn sổ → dựng lại từ sổ sự kiện (nguồn sự thật)"""
    with khoa(hs):
        o = _GIU.tt[hs]
        o["tt"] = None
        tt = _dung_lai(hs, _doc_json(_p_tt(hs)))
        _luu_tt(hs, tt)
        return tt


# ───────────────────────────── sổ sự kiện ─────────────────────────────
def _tep_su_kien(hs, luc):
    return os.path.join(thu_muc(hs), "su-kien", time.strftime("%Y-%m", time.localtime(luc)) + ".jsonl")


def ghi_su_kien(hs, loai, noi_dung="", luc=None, khoa_trung=None, **them):
    """nối MỘT dòng vào sổ sự kiện (không bao giờ sửa / xoá dòng cũ). → sự kiện đã ghi (hoặc sự kiện cũ nếu `khoa_trung` đã có).
    `tin_khach` và `du_lieu_cu` được đưa vào hàng CHỜ XỬ LÝ: AI phải phân loại (thành thẻ / chỉ video này / không phải góp ý)."""
    if loai not in LOAI_SK:
        raise LoiBoNao(f"loại sự kiện lạ: {loai}")
    luc = float(luc or time.time())
    with khoa(hs):
        tt = trang_thai(hs)
        if khoa_trung and khoa_trung in tt["da_co"]:
            return {"id": tt["da_co"][khoa_trung], "trung": True}
        sk = {"id": f"sk-{int(luc * 1000):013d}-{os.urandom(2).hex()}", "luc": luc,
              "ngay": time.strftime("%Y-%m-%d %H:%M", time.localtime(luc)), "loai": loai, "noi_dung": noi_dung}
        if khoa_trung:
            sk["khoa_trung"] = khoa_trung
        sk.update({k: v for k, v in them.items() if v is not None})
        p = _tep_su_kien(hs, luc)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "a", encoding="utf-8") as f:
            f.write(json.dumps(sk, ensure_ascii=False) + "\n")
            f.flush()
            os.fsync(f.fileno())
        tt["so_su_kien"] = int(tt.get("so_su_kien") or 0) + 1
        if khoa_trung:
            tt["da_co"][khoa_trung] = sk["id"]
        if loai in ("tin_khach", "du_lieu_cu") and sk.get("can_xu_ly", True):
            tt["cho_xu_ly"][sk["id"]] = {"luc": luc, "loai": loai, "viec": sk.get("viec")}
            tt["phien_ban"] = int(tt.get("phien_ban") or 0) + 1
        elif loai == "xu_ly":
            tt["cho_xu_ly"].pop(sk.get("cho"), None)
        _luu_tt(hs, tt)
        return sk


def doc_su_kien(hs, loai=None, viec=None, tu_luc=0.0):
    """đọc sổ sự kiện theo thứ tự thời gian (dòng hỏng do mất điện giữa lúc ghi bị bỏ qua, không làm nổ)"""
    d = os.path.join(thu_muc(hs), "su-kien")
    try:
        ds = sorted(x for x in os.listdir(d) if x.endswith(".jsonl"))
    except OSError:
        return
    for ten in ds:
        try:
            f = open(os.path.join(d, ten), encoding="utf-8", errors="replace")
        except OSError:
            continue
        with f:
            for dong in f:
                try:
                    sk = json.loads(dong)
                except ValueError:
                    continue
                if not isinstance(sk, dict) or not sk.get("id"):
                    continue
                if loai and sk.get("loai") not in ((loai,) if isinstance(loai, str) else loai):
                    continue
                if viec and sk.get("viec") != viec:
                    continue
                if tu_luc and float(sk.get("luc") or 0) < tu_luc:
                    continue
                yield sk


def su_kien_theo_id(hs, ds_id):
    can = set(ds_id or [])
    ra = {}
    if not can:
        return ra
    for sk in doc_su_kien(hs):
        if sk["id"] in can:
            ra[sk["id"]] = sk
            if len(ra) == len(can):
                break
    return ra


def cho_xu_ly(hs, viec=None):
    """các sự kiện (tin khách, dữ liệu cũ) CHƯA được phân loại — nguyên văn, cũ trước"""
    tt = trang_thai(hs)
    ids = [i for i, x in tt["cho_xu_ly"].items() if not viec or x.get("viec") == viec]
    if not ids:
        return []
    return sorted(su_kien_theo_id(hs, ids).values(), key=lambda s: s.get("luc") or 0)


def danh_dau_xu_ly(hs, sk_id, kq, the=None, ly_do=""):
    """AI (hoặc lượt thủ thư) báo đã phân loại một sự kiện: kq = the (kèm mã thẻ) | chi_video | khong_gop_y | da_co"""
    if kq not in XU_LY:
        raise LoiBoNao(f"`xu_ly` phải là một trong {XU_LY}")
    with khoa(hs):
        if sk_id not in trang_thai(hs)["cho_xu_ly"]:
            return None
        return ghi_su_kien(hs, "xu_ly", "", cho=sk_id, kq=kq, the=the, ly_do=(ly_do or "")[:500])


# ───────────────────────────── thẻ nhớ ─────────────────────────────
def _p_the(hs):
    return os.path.join(thu_muc(hs), "tri-nho.json")


def doc_the(hs, ca_cu=False):
    d = _doc_json(_p_the(hs), {})
    ds = [t for t in (d.get("the") or []) if isinstance(t, dict) and t.get("id")]
    return ds if ca_cu else [t for t in ds if t.get("trang_thai") == "hieu_luc"]


def _luu_the(hs, ds, ly_do=""):
    p = _p_the(hs)
    if os.path.isfile(p):                           # sao lưu trước mỗi lần đổi (giữ GIU_SAO_LUU bản) — gom sai / AI ghi sai còn lùi được
        sl = os.path.join(thu_muc(hs), "sao-luu")
        os.makedirs(sl, exist_ok=True)
        with contextlib.suppress(OSError):
            shutil.copy2(p, os.path.join(sl, f"tri-nho-{int(time.time() * 1000)}.json"))
            cu = sorted(x for x in os.listdir(sl) if x.startswith("tri-nho-"))
            for x in cu[:-GIU_SAO_LUU]:
                os.remove(os.path.join(sl, x))
    tt = trang_thai(hs)
    tt["phien_ban"] = int(tt.get("phien_ban") or 0) + 1
    _ghi_json(p, {"schema": SCHEMA, "phien_ban": tt["phien_ban"], "cap_nhat": time.time(), "the": ds})
    _luu_tt(hs, tt)
    dung_ban_hien_hanh(hs, ds)


def _ma_moi(ds):
    so = [int(m.group(1)) for t in ds for m in [re.fullmatch(r"t(\d+)", str(t.get("id")))] if m]
    return f"t{(max(so) + 1 if so else 1):04d}"


def chuan_chu_de(cd):
    """1.4.2 (L03-7): chủ đề thẻ AI/khách ghi có dấu / hoa / khoảng trắng («Cắt», «phụ đề», «B-roll») → mã trong CHU_DE; lạ → «khac»"""
    import unicodedata
    s = unicodedata.normalize("NFD", str(cd or "").strip().lower()).replace("đ", "d")
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    s = re.sub(r"[^a-z0-9]+", "_", s).strip("_")[:40]
    ban_do = {"cat_tho": "cat", "cat_lang": "cat", "nhip_cat": "nhip", "phude": "phu_de", "b_roll": "broll", "chuyen": "chuyen_canh",
              "am_thanh": "am", "nhac": "am", "sfx": "am", "font": "chu", "bo_cuc_khung": "bo_cuc", "mau_sac": "mau"}
    s = ban_do.get(s, s)
    return s if s in CHU_DE else "khac"


def the_ap_cho(t, ma_du_an=None, loai_video=None):
    """1.4.2 (L03-7): thẻ có áp cho video này không — phạm vi `video` chỉ đúng mã dự án đó, `loai_video` chỉ khi khớp loại"""
    pv = t.get("pham_vi") or {"kieu": "kenh"}
    k = pv.get("kieu") if isinstance(pv, dict) else pv
    if k in (None, "", "kenh"):
        return True
    gt = str((pv or {}).get("gia_tri") or "").strip().lower() if isinstance(pv, dict) else ""
    if k == "video":
        return bool(ma_du_an) and gt and (gt in str(ma_du_an).lower() or str(ma_du_an).lower() in gt)
    if k == "loai_video":
        return bool(loai_video) and gt and gt in str(loai_video).lower()
    return True


def _chuan_pham_vi(pv):
    if pv in (None, "", "kenh"):
        return {"kieu": "kenh"}
    if isinstance(pv, str):
        pv = {"kieu": pv}
    if not isinstance(pv, dict) or pv.get("kieu") not in PHAM_VI:
        raise LoiBoNao(f"`pham_vi.kieu` phải là một trong {PHAM_VI}")
    if pv["kieu"] != "kenh" and not str(pv.get("gia_tri") or "").strip():
        raise LoiBoNao("`pham_vi` loại `loai_video` / `video` cần `gia_tri` (tên loại video / mã dự án)")
    return {"kieu": pv["kieu"], **({"gia_tri": str(pv["gia_tri"]).strip()[:200]} if pv["kieu"] != "kenh" else {})}


def ghi_the(hs, the, thay=None, boi="ai"):
    """thêm MỘT thẻ nhớ. `thay` = mã các thẻ còn hiệu lực mà thẻ này thay thế (thẻ cũ chuyển «đã thay», vẫn tra lại được).
    Máy kiểm KHUÔN, không kiểm nội dung:
      - `dieu` (điều cần nhớ) bắt buộc; nguồn `khach_noi` bắt buộc có `nguyen_van` (lời khách, không diễn giải).
      - thẻ nguồn yếu hơn không thay được thẻ nguồn mạnh hơn (AI nhận xét không đè lời khách).
    → thẻ đã ghi."""
    if not isinstance(the, dict):
        raise LoiBoNao("thẻ phải là object")
    dieu = str(the.get("dieu") or "").strip()
    if not dieu:
        raise LoiBoNao("thẻ thiếu `dieu` (điều cần nhớ, viết đủ ý để người khác đọc hiểu)")
    nguon = the.get("nguon") or "ai_quan_sat"
    if nguon not in NGUON:
        raise LoiBoNao(f"`nguon` phải là một trong {NGUON}")
    nv = str(the.get("nguyen_van") or "").strip()
    if nguon == "khach_noi" and not nv:
        raise LoiBoNao("thẻ nguồn `khach_noi` cần `nguyen_van` = đúng lời khách (chép nguyên, không diễn giải)")
    loai = the.get("loai") or "gu"
    if loai not in LOAI_THE:
        raise LoiBoNao(f"`loai` phải là một trong {LOAI_THE}")
    cd = chuan_chu_de(the.get("chu_de"))              # 1.4.2 (L03-7): «cắt» (có dấu) → cat — trước đây lọt ngoài CHU_DE nên không tới biên kịch
    pv = _chuan_pham_vi(the.get("pham_vi"))
    thay = [str(x) for x in (thay or []) if x]
    with khoa(hs):
        ds = doc_the(hs, ca_cu=True)
        theo_id = {t["id"]: t for t in ds}
        for i in thay:
            cu = theo_id.get(i)
            if not cu or cu.get("trang_thai") != "hieu_luc":
                raise LoiBoNao(f"`thay`: không có thẻ còn hiệu lực mã {i}")
            if NGUON.index(nguon) > NGUON.index(cu.get("nguon") or "ai_quan_sat") and boi != "nguoi":
                raise LoiBoNao(f"thẻ nguồn «{NGUON_TEN[nguon]}» không thay được thẻ {i} nguồn «{NGUON_TEN.get(cu.get('nguon'), cu.get('nguon'))}» "
                               "— điều khách đã nói chỉ đổi khi khách nói khác đi")
        moi = {"id": _ma_moi(ds), "chu_de": cd, "dieu": dieu[:4000], "nguyen_van": nv[:8000], "pham_vi": pv, "nguon": nguon, "loai": loai,
               "su_kien": [str(x) for x in (the.get("su_kien") or []) if x][:50], "video": str(the.get("video") or "")[:200],
               "tao_luc": time.time(), "ngay": (str(the.get("ngay") or "")[:10] if re.fullmatch(r"\d{4}-\d\d-\d\d", str(the.get("ngay") or "")[:10])
                                                 else time.strftime("%Y-%m-%d")), "trang_thai": "hieu_luc", "thay_cho": thay, "xac_nhan": 0, "boi": boi}
        for i in thay:
            theo_id[i].update(trang_thai="da_thay", thay_boi=moi["id"], thay_luc=time.time())
        ds.append(moi)
        _luu_the(hs, ds)
        ghi_su_kien(hs, "the", dieu[:300], the=moi["id"], thao_tac="them", thay=thay, nguon=nguon, boi=boi)
        return moi


def sua_the(hs, ma, boi="nguoi", **doi):
    """người dùng (tab Bộ não) sửa / gỡ / xác nhận / đổi phạm vi một thẻ. `doi`: dieu, chu_de, pham_vi, trang_thai (hieu_luc|da_go),
    xac_nhan=True (khách xác nhận thẻ «AI nhận xét» → thành nguồn khách nói). Thẻ gỡ vẫn nằm trong tệp (tra lại được)."""
    with khoa(hs):
        ds = doc_the(hs, ca_cu=True)
        t = next((x for x in ds if x["id"] == ma), None)
        if not t:
            raise LoiBoNao(f"không có thẻ {ma}")
        truoc = {k: t.get(k) for k in ("dieu", "chu_de", "pham_vi", "trang_thai", "nguon")}
        if "dieu" in doi:
            d = str(doi["dieu"] or "").strip()
            if not d:
                raise LoiBoNao("`dieu` không được trống")
            t["dieu"] = d[:4000]
        if "chu_de" in doi:
            t["chu_de"] = str(doi["chu_de"] or "khac").strip().lower()[:40] or "khac"
        if "pham_vi" in doi:
            t["pham_vi"] = _chuan_pham_vi(doi["pham_vi"])
        if doi.get("trang_thai") in ("hieu_luc", "da_go"):
            t["trang_thai"] = doi["trang_thai"]
        if doi.get("xac_nhan"):
            t["xac_nhan"] = int(t.get("xac_nhan") or 0) + 1
            if boi == "nguoi" and t.get("nguon") in ("ai_quan_sat", "du_lieu_cu", "video_mau"):
                t["nguon_goc"] = t.get("nguon")
                t["nguon"] = "khach_noi"
                t["nguyen_van"] = t.get("nguyen_van") or f"(khách xác nhận trong tab Bộ não ngày {time.strftime('%Y-%m-%d')})"
        t.setdefault("lich_su", []).append({"luc": time.time(), "boi": boi, "truoc": truoc})
        t["lich_su"] = t["lich_su"][-30:]
        _luu_the(hs, ds)
        ghi_su_kien(hs, "the", str(t.get("dieu"))[:300], the=ma, thao_tac="sua", boi=boi, doi={k: (v if isinstance(v, (str, int, float, bool, dict)) else str(v))
                                                                                             for k, v in doi.items()})
        return t


def xac_nhan_lai(hs, ma):
    """khách nhắc lại đúng điều đã có thẻ → tăng số lần xác nhận (không sinh thẻ trùng)"""
    with khoa(hs):
        ds = doc_the(hs, ca_cu=True)
        t = next((x for x in ds if x["id"] == ma and x.get("trang_thai") == "hieu_luc"), None)
        if not t:
            return None
        t["xac_nhan"] = int(t.get("xac_nhan") or 0) + 1
        t["xac_nhan_luc"] = time.time()
        _luu_the(hs, ds)
        return t


# ───────────────────────────── bản hiện hành (BAN-SAC.md do máy dựng) ─────────────────────────────
def _dong_pham_vi(pv):
    pv = pv or {}
    if pv.get("kieu") == "loai_video":
        return f"chỉ cho loại video «{pv.get('gia_tri')}»"
    if pv.get("kieu") == "video":
        return f"chỉ cho video {pv.get('gia_tri')}"
    return "cả kênh"


def _dong_the(t):
    nv = (t.get("nguyen_van") or "").strip()
    them = f" — lời khách: «{nv}»" if nv and t.get("nguon") == "khach_noi" else (f" — gốc: «{nv}»" if nv else "")
    xn = f", khách nhắc lại {t['xac_nhan']} lần" if int(t.get("xac_nhan") or 0) > 0 else ""
    return f"- [{t['id']}] {t['dieu']}{them} ({NGUON_TEN.get(t.get('nguon'), t.get('nguon'))}, {t.get('ngay')}{xn}; {_dong_pham_vi(t.get('pham_vi'))})"


def van_ban_hien_hanh(hs, ds=None, cho_ai=False):
    """bản đọc được của các thẻ CÒN HIỆU LỰC, chia theo chủ đề. Thẻ «AI nhận xét» in riêng, ghi rõ KHÔNG ràng buộc."""
    ds = [t for t in (doc_the(hs, ca_cu=True) if ds is None else ds) if t.get("trang_thai") == "hieu_luc"]
    rb = [t for t in ds if t.get("nguon") != "ai_quan_sat" and t.get("loai") != "loi_da_gap"]
    loi = [t for t in ds if t.get("loai") == "loi_da_gap" and t.get("nguon") != "ai_quan_sat"]
    ai = [t for t in ds if t.get("nguon") == "ai_quan_sat"]
    ra = []
    cd_co = sorted({t.get("chu_de") or "khac" for t in rb}, key=lambda c: (CHU_DE.index(c) if c in CHU_DE else len(CHU_DE), c))
    for cd in cd_co:
        ra.append(f"\n## {CHU_DE_TEN.get(cd, cd)}")
        ra += [_dong_the(t) for t in sorted((t for t in rb if (t.get("chu_de") or "khac") == cd), key=lambda t: t.get("tao_luc") or 0)]
    if loi:
        ra.append("\n## Lỗi đã gặp ở kênh này (lỗi làm sai, không phải gu — đừng lặp lại)")
        ra += [_dong_the(t) for t in sorted(loi, key=lambda t: t.get("tao_luc") or 0)]
    if ai:
        ra.append("\n## AI nhận xét — CHƯA AI XÁC NHẬN (không ràng buộc; khách chưa từng dặn những điều này)")
        ra += [_dong_the(t) for t in sorted(ai, key=lambda t: t.get("tao_luc") or 0)]
    if not ra:
        ra.append("\n(Kênh chưa có điều gì được ghi nhớ.)")
    dau = ("" if cho_ai else "# Bộ não kênh — bản hiện hành\n\nTệp này do MÁY dựng lại từ các thẻ nhớ còn hiệu lực (bo-nao/tri-nho.json). "
           "Đừng sửa tay ở đây: sửa trong tab «Bộ não kênh» của Studio.\n")
    return dau + "\n".join(ra).strip() + "\n"


def dung_ban_hien_hanh(hs, ds=None):
    try:
        _ghi_chu(os.path.join(thu_muc_ho_so(hs), "BAN-SAC.md"), van_ban_hien_hanh(hs, ds))
    except OSError:
        pass


# ───────────────────────────── thẻ video ─────────────────────────────
def _ma_video(ma):
    ma = os.path.basename(str(ma or "").rstrip("\\/"))
    if not re.fullmatch(r"[\w.-]{1,120}", ma):
        raise LoiBoNao(f"mã video không hợp lệ: {ma!r}")
    return ma


def _p_video(hs, ma):
    return os.path.join(thu_muc(hs), "video", _ma_video(ma) + ".json")


def doc_the_video(hs, ma):
    return _doc_json(_p_video(hs, ma))


def _p_cm_video(hs):
    return os.path.join(thu_muc(hs), "video-chi-muc.json")


def ghi_the_video(hs, ma, **dl):
    """máy ghi / cập nhật thẻ của MỘT video (trộn nông: trường mới đè trường cũ; danh sách `gop_y` nối thêm)"""
    ma = _ma_video(ma)
    with khoa(hs):
        cu = doc_the_video(hs, ma) or {"ma": ma, "tao_luc": time.time(), "gop_y": []}
        gy = dl.pop("them_gop_y", None)
        cu.update({k: v for k, v in dl.items() if v is not None})
        if gy:
            co_ = {g.get("su_kien") for g in cu.get("gop_y") or []}
            if gy.get("su_kien") not in co_:
                cu.setdefault("gop_y", []).append(gy)
        cu["cap_nhat"] = time.time()
        _ghi_json(_p_video(hs, ma), cu)
        cm = _doc_json(_p_cm_video(hs))
        if isinstance(cm, dict) and isinstance(cm.get("video"), dict):     # chỉ mục gộp (dựng lại được) — nạp bộ não không phải mở từng tệp
            cm["video"][ma] = cu
            _ghi_json(_p_cm_video(hs), cm, bak=False, ben=False)
        return cu


def _bu_nguon(v):
    """1.4.2 (L05-10): thẻ giao trước 1.3.x không ghi `nguon` → đọc lại từ du-an.json / doc/nguon.json của dự án; kèm `nguon_con`
    (đường còn trên máy) để AI biết cảnh nào lấy lại được. Không ghi đè thẻ gốc."""
    v = dict(v)
    ds = [str(x) for x in (v.get("nguon") or []) if x]
    d = str(v.get("du_an") or "")
    if not ds and d and os.path.isdir(d):
        for p_, k in ((os.path.join(d, "du-an.json"), "nguon"), (os.path.join(d, "doc", "nguon.json"), "nguon")):
            j = _doc_json(p_)
            for n in (j.get(k) or []) if isinstance(j, dict) else []:
                q = n.get("duong") if isinstance(n, dict) else n
                if q and str(q) not in ds:
                    ds.append(str(q))
            if ds:
                break
        if ds:
            v["nguon"] = ds
    if ds:
        v["nguon_con"] = [x for x in ds if os.path.isfile(x)]
    return v


def ds_the_video(hs):
    """mọi thẻ video của kênh, cũ trước. Đọc từ chỉ mục gộp; chỉ mục thiếu / lệch số tệp → dựng lại từ các tệp thẻ."""
    d = os.path.join(thu_muc(hs), "video")
    try:
        ds = [x for x in os.listdir(d) if x.endswith(".json")]
    except OSError:
        return []
    cm = _doc_json(_p_cm_video(hs))
    if not (isinstance(cm, dict) and isinstance(cm.get("video"), dict) and len(cm["video"]) == len(ds)):
        cm = {"schema": SCHEMA, "video": {}}
        for x in ds:
            v = _doc_json(os.path.join(d, x))
            if isinstance(v, dict) and v.get("ma"):
                cm["video"][v["ma"]] = v
        if len(cm["video"]) == len(ds):
            with contextlib.suppress(OSError, LoiBoNao):
                with khoa(hs):
                    _ghi_json(_p_cm_video(hs), cm, bak=False, ben=False)
    return sorted(cm["video"].values(), key=lambda v: v.get("luc_giao") or v.get("tao_luc") or 0)


# ───────────────────────────── từ riêng ─────────────────────────────
def _p_tu(hs):
    return os.path.join(thu_muc(hs), "tu-dien.json")


def doc_tu_dien(hs):
    d = _doc_json(_p_tu(hs), {})
    return [x for x in (d.get("tu") or []) if isinstance(x, dict) and x.get("tu")]


def ghi_tu_rieng(hs, tu, nghe_nham=None, ghi_chu=""):
    """ghi một tên riêng / thuật ngữ kênh hay nói + các cách máy nghe nhầm đã gặp (để bước nghe chữ và phụ đề viết đúng)"""
    tu = str(tu or "").strip()[:80]
    if not tu:
        raise LoiBoNao("cần `tu`")
    with khoa(hs):
        ds = doc_tu_dien(hs)
        x = next((y for y in ds if y["tu"].lower() == tu.lower()), None)
        if not x:
            x = {"tu": tu, "nghe_nham": [], "tao_luc": time.time()}
            ds.append(x)
        for n in nghe_nham or []:
            n = str(n).strip()[:80]
            if n and n.lower() not in [z.lower() for z in x["nghe_nham"]] and n.lower() != tu.lower():
                x["nghe_nham"].append(n)
        if ghi_chu:
            x["ghi_chu"] = str(ghi_chu)[:300]
        _ghi_json(_p_tu(hs), {"schema": SCHEMA, "tu": ds})
        return x


# ───────────────────────────── khối nạp vào phiên AI ─────────────────────────────
def _dong_video(v, day_du=False):
    luc = v.get("luc_giao") or v.get("tao_luc") or 0
    dd = v.get("da_dung") or {}
    nt = v.get("nghiem_thu") or {}
    ra = [f"- {v['ma']} ({time.strftime('%Y-%m-%d', time.localtime(luc))})"
          + (f" — dài {v['dai']} s" if v.get("dai") else "")
          + (f"; nghiệm thu: {nt.get('dat', 0)} đạt / {nt.get('chua', 0)} chưa" if nt else "")
          + (" — KHÁCH CHƯA ƯNG" if v.get("chua_ung") else "")]
    if dd:
        ra.append("  đã dùng: " + json.dumps(dd, ensure_ascii=False))
    if day_du:
        for m in (v.get("yeu_cau") or []):
            ra.append(f"  yêu cầu: «{m.get('nguyen_van') or m.get('hieu_la')}» → {m.get('trang_thai') or 'chưa chấm'}"
                      + (f" ({m.get('chung')})" if m.get("chung") else ""))
    for g in v.get("gop_y") or []:
        ra.append(f"  góp ý sau giao ({g.get('ngay')}): «{g.get('noi_dung')}»")
    st = v.get("sua_tay") or {}
    if st:
        ra.append("  khách tự sửa tay: " + "; ".join(f"`{k}` {n} lần" for k, n in sorted(st.items(), key=lambda kv: -kv[1])))
    return "\n".join(ra)


def tong_sua_tay(hs, vs=None):
    """gộp số lần khách TỰ SỬA TAY từng thuộc tính qua mọi video của kênh (từ thẻ video — không giới hạn số dự án)"""
    dem = {}
    for v in (ds_the_video(hs) if vs is None else vs):
        for k, n in (v.get("sua_tay") or {}).items():
            x = dem.setdefault(k, {"lan": 0, "video": 0, "gan_nhat": None})
            x["lan"] += int(n or 0)
            x["video"] += 1
            x["gan_nhat"] = (v.get("sua_tay_gia_tri") or {}).get(k, x["gan_nhat"])
    return dem


def khoi_nap(hs, viec=None, video_gan=5):
    """KHỐI «BỘ NÃO KÊNH» máy chèn vào tin đầu của mọi phiên AI (và chèn lại sau khi nén ngữ cảnh / khi bộ não đổi).
    Thẻ còn hiệu lực: IN ĐỦ, không cắt. Lịch sử video: video khách chưa ưng in đủ; còn lại `video_gan` video gần nhất,
    video cũ hơn báo số lượng + cách tra (`bo_nao_tim`) — máy không tự vứt thứ gì, chỉ chia trang."""
    ra = [f"══ BỘ NÃO KÊNH `{hs}` (phiên bản {phien_ban(hs)}) — máy nạp, bạn PHẢI làm theo các điều khách đã dặn dưới đây ══",
          "Điều nào video này không làm theo được thì nói rõ vì sao trong câu trả lời. Chi tiết / video cũ: công cụ `bo_nao_tim`.",
          "", "── ĐIỀU KÊNH ĐÃ DẶN / ĐÃ CHÊ (thẻ còn hiệu lực) ──", van_ban_hien_hanh(hs, cho_ai=True).strip()]
    td = doc_tu_dien(hs)
    if td:
        ra += ["", "── TỪ RIÊNG CỦA KÊNH (viết đúng như sau ở phụ đề và chữ trên hình) ──"]
        ra += [f"- {x['tu']}" + (f" (máy hay nghe nhầm thành: {', '.join(x['nghe_nham'])})" if x.get("nghe_nham") else "") for x in td]
    vs = ds_the_video(hs)
    st = tong_sua_tay(hs, vs)
    if st:
        ra += ["", "── KHÁCH TỰ SỬA TAY (gộp mọi video; đây là gu thật — giữ theo) ──"]
        ra += [f"- `{k}`: {x['lan']} lần ở {x['video']} video" + (f", giá trị gần nhất {x['gan_nhat']}" if x.get("gan_nhat") is not None else "")
               for k, x in sorted(st.items(), key=lambda kv: -kv[1]["lan"])]
    if vs:
        chua = [v for v in vs if v.get("chua_ung")]
        gan = [v for v in vs if not v.get("chua_ung")][-video_gan:]
        # 1.4.2 (token — đo 30/11: «10 video gần nhất» in đủ từng yêu cầu = 20 nghìn ký tự, đọc lại ở MỌI lần gọi công cụ): video chưa ưng
        # in đủ 3 cái mới nhất; video gần nhất in gọn (đã dùng gì, góp ý, sửa tay) — chi tiết từng yêu cầu tra bằng `bo_nao_tim` loai video
        if chua:
            ra += ["", "── VIDEO KHÁCH CHƯA ƯNG (đọc kỹ lý do — không lặp lại) ──"] + [_dong_video(v, i >= len(chua) - 3) for i, v in enumerate(chua)]
        if gan:
            ra += ["", f"── {len(gan)} VIDEO GẦN NHẤT CỦA KÊNH (gọn — chi tiết: `bo_nao_tim` loai video) ──"] + [_dong_video(v, False) for v in gan]
        con = len(vs) - len(chua) - len(gan)
        if con > 0:
            ra.append(f"(còn {con} video cũ hơn — `bo_nao_tim` với `loai: video` để xem)")
    ra += _khoi_cho(hs, viec)
    return "\n".join(ra)


TRAN_CHO = 8               # 1.4.2 (L07-2): số mục chờ phân loại in nguyên văn mỗi lần (còn lại: báo số + cách tra)
TRAN_KY_TU_MUC = 900


def _khoi_cho(hs, viec, tu_luc=0.0):
    """1.4.2 (L07-2 — 0119 nhận ~116 nghìn ký tự tin chờ của CẢ hồ sơ): chỉ tin chờ của ĐÚNG việc này (và dữ liệu cũ không gắn việc),
    tối đa TRAN_CHO mục, mỗi mục ≤ TRAN_KY_TU_MUC ký tự; tin chờ của việc KHÁC không còn được coi là lời dặn cho việc này."""
    cho = [sk for sk in cho_xu_ly(hs) if (not sk.get("viec") or sk.get("viec") == viec) and float(sk.get("luc") or 0) > tu_luc]
    if not cho:
        return []
    ra = ["", "── TIN KHÁCH / DỮ LIỆU CŨ CHƯA ĐƯỢC PHÂN LOẠI (của việc này, nguyên văn) — coi như lời dặn còn hiệu lực cho tới khi được phân loại; "
              "phân loại bằng `bo_nao_ghi` (mỗi mục một `xu_ly`) ──"]
    for sk in cho[-TRAN_CHO:]:
        dau = f"[{sk['id']}] {sk.get('ngay')}" + (f" · việc {sk.get('viec')}" if sk.get("viec") else "") + (f" · {sk.get('ten_tep')}" if sk.get("ten_tep") else "") \
            + (" · từ nút Sửa nhanh → chỉ video này (xu_ly chi_video) trừ khi khách nói rõ cho cả kênh" if sk.get("nguon_tin") == "sua_nhanh" else "")
        nd = str(sk.get("noi_dung") or "")
        if len(nd) > TRAN_KY_TU_MUC:
            nd = nd[:TRAN_KY_TU_MUC] + f"… (còn {len(nd) - TRAN_KY_TU_MUC} ký tự — `bo_nao_tim` loai su_kien để đọc đủ)"
        ra.append(f"{dau}\n«{nd}»")
    if len(cho) > TRAN_CHO:
        ra.append(f"(còn {len(cho) - TRAN_CHO} mục chờ cũ hơn — `bo_nao_tim` với `loai: su_kien` để đọc)")
    return ra


def khoi_cap_nhat(hs, tu_phien_ban, viec=None, tu_luc=None):
    """phần MỚI của bộ não kể từ lần phiên này đọc — chèn vào lượt kế của phiên đang chạy.
    1.4.2 (L07-1 — mỗi tin khách làm phiên bản tăng nên lượt nào cũng chèn lại CẢ khối ~48 nghìn ký tự): có `tu_luc` (giờ phiên đọc bộ
    não lần trước) → CHỈ in thẻ mới / thẻ bị thay / bị gỡ sau mốc đó và tin chờ mới của việc này. Không có gì đổi về thẻ → chuỗi rỗng."""
    tt = trang_thai(hs)
    if int(tt.get("phien_ban") or 0) <= int(tu_phien_ban or 0):
        return ""
    if tu_luc is None:
        return ("[STUDIO] BỘ NÃO KÊNH vừa có thay đổi (phiên bản " + str(tt.get("phien_ban")) + ") — bản đầy đủ mới nhất dưới đây THAY bản bạn đã đọc:\n"
                + khoi_nap(hs, viec))
    moi, thay, go = [], [], []
    for t in doc_the(hs, ca_cu=True):
        if float(t.get("tao_luc") or 0) > tu_luc and t.get("trang_thai") == "hieu_luc":
            moi.append(t)
        elif float(t.get("thay_luc") or 0) > tu_luc:
            thay.append(t)
        elif any(float(x.get("luc") or 0) > tu_luc for x in t.get("lich_su") or []):
            (go if t.get("trang_thai") == "da_go" else moi).append(t)
    cho = _khoi_cho(hs, viec, tu_luc)
    if not (moi or thay or go or cho):
        return ""
    ra = [f"[STUDIO] BỘ NÃO KÊNH — PHẦN MỚI từ lần bạn đọc (phiên bản {tt.get('phien_ban')}); phần còn lại không đổi:"]
    if moi:
        ra += ["── THẺ MỚI / VỪA SỬA (làm theo) ──"] + [_dong_the(t) for t in moi]
    if thay:
        ra += ["── THẺ ĐÃ BỊ THAY (bỏ, theo thẻ mới) ──"] + [f"- {t['id']} → {t.get('thay_boi')}" for t in thay]
    if go:
        ra += ["── THẺ ĐÃ GỠ (không làm theo nữa) ──"] + [f"- {t['id']}: {str(t.get('dieu') or '')[:120]}" for t in go]
    ra += cho
    return "\n".join(ra)


# ───────────────────────────── tra cứu (chia trang, không cắt âm thầm) ─────────────────────────────
def tim(hs, tu=None, chu_de=None, video=None, loai="the", trang=1, moi_trang=30):
    """tra bộ não. loai: the (mọi thẻ kể cả đã thay / đã gỡ) | su_kien (sổ gốc) | video (thẻ video). Lọc theo từ (không phân biệt hoa thường),
    chủ đề, mã video. Trả {"tong", "trang", "so_trang", "muc"} — có nhiều hơn một trang thì nói rõ còn bao nhiêu."""
    tu = (tu or "").strip().lower()
    muc = []
    if loai == "the":
        for t in doc_the(hs, ca_cu=True):
            if chu_de and (t.get("chu_de") or "khac") != chu_de:
                continue
            if video and (t.get("video") or (t.get("pham_vi") or {}).get("gia_tri")) != video:
                continue
            if tu and tu not in json.dumps(t, ensure_ascii=False).lower():
                continue
            muc.append(t)
    elif loai == "su_kien":
        for sk in doc_su_kien(hs):
            if sk.get("loai") in ("xu_ly", "the"):
                continue
            if video and os.path.basename(str(sk.get("du_an") or "")) != video:
                continue
            if tu and tu not in json.dumps(sk, ensure_ascii=False).lower():
                continue
            muc.append(sk)
    elif loai == "video":
        for v in ds_the_video(hs):
            if video and v["ma"] != video:
                continue
            if tu and tu not in json.dumps(v, ensure_ascii=False).lower():
                continue
            muc.append(_bu_nguon(v))
    else:
        raise LoiBoNao("`loai` phải là the | su_kien | video")
    muc = muc[::-1]                                  # mới nhất trước
    moi_trang = max(1, int(moi_trang or 30))
    so_trang = max(1, -(-len(muc) // moi_trang))
    trang = min(max(1, int(trang or 1)), so_trang)
    return {"tong": len(muc), "trang": trang, "so_trang": so_trang, "muc": muc[(trang - 1) * moi_trang: trang * moi_trang]}


# ───────────────────────────── xuất / nhập (đổi máy, cài lại) ─────────────────────────────
def xuat(hs, tep):
    """gói cả bộ não của hồ sơ thành MỘT tệp .zip (sổ sự kiện, thẻ nhớ, thẻ video, từ riêng)"""
    d = thu_muc(hs)
    if not os.path.isdir(d):
        raise LoiBoNao(f"hồ sơ {hs} chưa có bộ não")
    with khoa(hs):
        os.makedirs(os.path.dirname(os.path.abspath(tep)), exist_ok=True)
        with zipfile.ZipFile(tep, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("BO-NAO.json", json.dumps({"schema": SCHEMA, "ho_so": hs, "xuat_luc": time.time()}, ensure_ascii=False))
            for goc, _, tep_ in os.walk(d):
                if os.path.basename(goc) == "sao-luu":
                    continue
                for x in tep_:
                    if x.startswith(".") or x.endswith((".tmp", ".bak")):
                        continue
                    p = os.path.join(goc, x)
                    z.write(p, os.path.relpath(p, d).replace("\\", "/"))
    return tep


def nhap(hs, tep):
    """nhập bộ não từ tệp .zip đã xuất: sự kiện GỘP (không trùng theo id), thẻ nhớ / thẻ video / từ riêng: bản trong tệp nhập đè lên
    khi chưa có, thẻ trùng mã mà khác nội dung được thêm với mã mới (không mất bản nào). Tên trong zip được kiểm (không thoát thư mục)."""
    d = thu_muc(hs)
    with zipfile.ZipFile(tep) as z:
        ten = z.namelist()
        if "BO-NAO.json" not in ten:
            raise LoiBoNao("tệp này không phải bộ não Studio đã xuất (thiếu BO-NAO.json)")
        for n in ten:
            if n.startswith(("/", "\\")) or ".." in n.replace("\\", "/").split("/") or ":" in n:
                raise LoiBoNao(f"tệp nhập có đường dẫn lạ: {n}")
        with khoa(hs, toi_da=60):
            da_co = {sk["id"] for sk in doc_su_kien(hs)}
            them = 0
            for n in sorted(x for x in ten if x.startswith("su-kien/") and x.endswith(".jsonl")):
                dong_moi = []
                for dong in z.read(n).decode("utf-8", "replace").splitlines():
                    try:
                        sk = json.loads(dong)
                    except ValueError:
                        continue
                    if isinstance(sk, dict) and sk.get("id") and sk["id"] not in da_co:
                        da_co.add(sk["id"])
                        dong_moi.append(json.dumps(sk, ensure_ascii=False))
                if dong_moi:
                    p = os.path.join(d, n.replace("/", os.sep))
                    os.makedirs(os.path.dirname(p), exist_ok=True)
                    with open(p, "a", encoding="utf-8") as f:
                        f.write("\n".join(dong_moi) + "\n")
                    them += len(dong_moi)
            if "tri-nho.json" in ten:
                try:
                    vao = [t for t in (json.loads(z.read("tri-nho.json").decode("utf-8")).get("the") or []) if isinstance(t, dict) and t.get("id")]
                except ValueError:
                    vao = []
                ds = doc_the(hs, ca_cu=True)
                theo_id = {t["id"]: t for t in ds}
                for t in vao:
                    cu = theo_id.get(t["id"])
                    if cu is None:
                        ds.append(t)
                        theo_id[t["id"]] = t
                    elif (cu.get("dieu"), cu.get("tao_luc")) != (t.get("dieu"), t.get("tao_luc")):
                        t = dict(t, id=_ma_moi(ds), nhap_tu=t["id"])
                        ds.append(t)
                        theo_id[t["id"]] = t
                _luu_the(hs, ds)
            for n in ten:
                if n.startswith("video/") and n.endswith(".json"):
                    p = os.path.join(d, n.replace("/", os.sep))
                    if not os.path.isfile(p):
                        os.makedirs(os.path.dirname(p), exist_ok=True)
                        with open(p, "wb") as f:
                            f.write(z.read(n))
            if "tu-dien.json" in ten:
                try:
                    for x in json.loads(z.read("tu-dien.json").decode("utf-8")).get("tu") or []:
                        if isinstance(x, dict) and x.get("tu"):
                            ghi_tu_rieng(hs, x["tu"], x.get("nghe_nham"), x.get("ghi_chu") or "")
                except ValueError:
                    pass
            dung_lai_trang_thai(hs)
            ghi_su_kien(hs, "nhap", os.path.basename(tep), su_kien_them=them, can_xu_ly=False)
    return {"su_kien_them": them, "the": len(doc_the(hs, ca_cu=True))}
