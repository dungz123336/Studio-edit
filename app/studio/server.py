#!/usr/bin/env python3
# © 2026 Studio dựng video. STUDIO-DUNG-VIDEO · BAN QUYEN.
# Phần mềm có bản quyền. CẤM sao chép, sửa đổi, dịch ngược, phân phối lại dưới mọi hình thức.
# Mọi hành vi dùng/chia sẻ trái phép đều bị truy vết theo mã bản quyền gắn trong bản giao.
"""Server của Studio — chỉ nghe 127.0.0.1, chỉ dùng thư viện chuẩn. Bật bằng `studio/mo.py`."""
import unicodedata, glob, json, mimetypes, os, re, shutil, socket, subprocess, sys, threading, time, urllib.parse, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import du_lieu as D  # noqa: E402
import dong_co  # noqa: E402
import bac_si  # noqa: E402
import don_rac  # noqa: E402
import nao_noi  # noqa: E402  (1.3.0: bộ não hồ sơ — máy ghi, máy nạp)
import dien_hoa  # noqa: E402  (1.4.3: tìm lại video bị dời chỗ + kịch bản phát lại cho Diễn hoạ 3D)
import dao_dien_kenh  # noqa: E402  (1.3.0: khối «Đạo diễn kênh» ở đầu hồ sơ — việc loai dao_dien)

sys.path.insert(0, D.SCRIPTS)
try:
    import kit  # noqa: E402
except Exception:  # skill hỏng cấu hình vẫn mở được Studio để báo lỗi
    kit = None
try:                 # 1.2.23 (BAO-LOI): báo lỗi tự động — scripts/bao_loi.py (mọi hàm ghi/gửi không bao giờ ném lỗi)
    import bao_loi  # noqa: E402
    BAO_LOI_NAP = ""
except Exception as _e_bl:  # thiếu/hỏng mô-đun không được làm Studio không mở được — /api/bao-loi báo lý do
    bao_loi = None
    BAO_LOI_NAP = f"{type(_e_bl).__name__}: {_e_bl}"
try:                 # 1.2.25 (SỐ ĐO): số token / lượt gửi về máy chủ — scripts/so_do.py (không bao giờ ném lỗi)
    import so_do  # noqa: E402
    SO_DO_NAP = ""
except Exception as _e_sd:
    so_do = None
    SO_DO_NAP = f"{type(_e_sd).__name__}: {_e_sd}"

CONG =int(os.environ.get("STUDIO_PORT", "4777"))
WEB = os.path.join(HERE, "web")
_V4API = []


def _v4api():
    """1.3.0: API trình chỉnh sửa (v4/xem/api.py) — nạp lần đầu dùng (engine dựng nặng, không làm chậm lúc mở Studio)"""
    if not _V4API:
        sys.path.insert(0, os.path.join(os.path.dirname(HERE), "v4", "xem"))
        import api as _a
        _V4API.append(_a)
    return _V4API[0]
DONG_CO = None
DUOI_VIDEO = (".mp4", ".mov", ".m4v", ".mkv", ".avi", ".webm", ".mts", ".insv")
# /media chỉ phát tệp đa phương tiện — không bao giờ trả mã nguồn, cấu hình, thẻ bản quyền
DUOI_MEDIA = DUOI_VIDEO + (".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg", ".aif", ".aiff", ".png", ".jpg", ".jpeg",
                           ".webp", ".gif", ".ttf", ".otf", ".woff", ".woff2")
# 1.2.11: Studio nhận đủ loại tư liệu — ảnh, âm thanh, kịch bản (sheet/văn bản), thư mục, video mẫu
DUOI_ANH = (".png", ".jpg", ".jpeg", ".webp", ".heic", ".bmp", ".gif")
DUOI_AM = (".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg", ".aif", ".aiff")
DUOI_TL = (".xlsx", ".xlsm", ".xls", ".docx", ".pptx", ".csv", ".tsv", ".txt", ".md", ".srt", ".vtt", ".rtf", ".pdf")
DUOI_LUT = (".cube", ".3dl")
DUOI_FONT = (".ttf", ".otf")
DUOI_NHAN = DUOI_VIDEO + DUOI_ANH + DUOI_AM + DUOI_TL + DUOI_LUT + DUOI_FONT


def loai_tep(p):
    d = os.path.splitext(str(p))[1].lower()
    return ("video" if d in DUOI_VIDEO else "anh" if d in DUOI_ANH else "am" if d in DUOI_AM
            else "tai_lieu" if d in DUOI_TL else "lut" if d in DUOI_LUT else "font" if d in DUOI_FONT else None)


def p_ket_noi():
    return os.path.join(D.DATA, "thu-muc-ket-noi.json")


_KHOA_KET_NOI = threading.Lock()       # 1.2.23 (T1-06): hai lần gửi việc cùng lúc không làm mất thư mục của nhau (đọc–sửa–ghi)


def ket_noi_ds():
    """thư mục người dùng đã kết nối (Studio được đọc media trong đó). 1.2.23 (T1-06): đọc qua D.doc_json — tệp hỏng (mất điện giữa
    lúc ghi) thì lấy bản .bak; tệp sai dạng → rỗng (bỏ phần tử không phải chuỗi), không nổ."""
    ds = D.doc_json(p_ket_noi(), [])
    if not isinstance(ds, list):
        return []
    return [x for x in ds if isinstance(x, str) and x and os.path.isdir(x)]


def ket_noi_them(ds):
    """1.2.23 (T1-06): ghi NGUYÊN TỬ + bền (D.ghi_json, giữ .bak) — bản cũ `open(…, "w")` + `except OSError: pass`: mất điện / ổ đầy giữa
    lúc ghi để lại tệp rỗng (mất hết thư mục đã kết nối → xem trước media báo 403) mà không ai biết. Ghi lỗi → nhật ký, trả False
    (không làm hỏng việc gửi: AI vẫn được cấp quyền đọc qua --add-dir của việc)."""
    with _KHOA_KET_NOI:
        cu = ket_noi_ds()
        for x in ds:
            x = os.path.normpath(x)
            if os.path.isdir(x) and x not in cu:
                cu.append(x)
        try:
            D.ghi_json(p_ket_noi(), cu[-60:])
            return True
        except OSError as e:
            _nk(f"không ghi được danh sách thư mục kết nối {p_ket_noi()} ({'ổ đầy' if _la_o_day(e) else type(e).__name__}: {e}) "
                "— xem trước media trong thư mục mới có thể bị từ chối tới lần gửi sau")
            return False


GHEP = re.compile(r"gh[ée]p|g[ộo]p|n[ốo]i (c[áa]c|l[ạa]i|th[àa]nh)|th[àa]nh (1|m[ộo]t) video|chung (1|m[ộo]t) video|1 video duy nh[ấa]t")
# 1.2.15: CHỈ tách thành nhiều việc khi người dùng NÓI RÕ là nhiều video thành phẩm riêng. Mặc định nhiều clip = tư liệu của MỘT video
# (khách hay quay nhiều đoạn cho một video — 1.2.14 tách nhầm mỗi clip thành một đoạn chat).
TACH = re.compile(r"m[ỗo]i (video|clip|file|t[ệe]p|c[áa]i)[^.\n]{0,25}(ri[êe]ng|m[ộo]t video|1 video|th[àa]nh ph[ẩa]m)"
                  r"|t[ừu]ng (video|clip|file)[^.\n]{0,20}ri[êe]ng|ri[êe]ng (t[ừu]ng|l[ẻe]|bi[ệe]t)|(video|clip) ri[êe]ng (bi[ệe]t|l[ẻe])"
                  r"|(\d+|hai|ba|b[ốo]n|n[ăa]m|nhi[ềe]u) video (ri[êe]ng|kh[áa]c nhau|đ[ộo]c l[ậa]p)|t[áa]ch (ra |th[àa]nh )?(t[ừu]ng|nhi[ềe]u|\d+) video"
                  r"|kh[ôo]ng gh[ée]p|đ[ừu]ng gh[ée]p|edit (ri[êe]ng|l[ầa]n l[ưu][ợo]t)|l[ầa]n l[ưu][ợo]t t[ừu]ng")


# 1.2.23 (D-18): xuất CapCut theo dõi bằng NHỊP TIM của chính lần xuất (7-capcut/.dang-xuat.json do v2/xuat/capcut.py ghi: buoc, xong,
# tong, luc = lần cuối có tiến độ thật, song = tiến trình còn sống) thay cho trần cứng 1800 s (video 60 phút bị giết giữa chừng) và lời
# hứa «lần sau Studio tự xuất ngay lúc dựng, 1–3 phút» (không có mã nào tự xuất lúc dựng; thư mục 4-dung/_capcut_lop là của lõi v2,
# dự án v3 không bao giờ có).
CAPCUT_IM_TOI_DA = 30 * 60       # không có tiến độ (nhịp tim `luc`, đổi bước, dòng in) quá mức này → tiến trình đứng, dừng cả cây
CAPCUT_TOI_DA = 6 * 3600         # trần cứng cho một lần xuất (video dài trên máy yếu) — không bao giờ chờ vô hạn
CAPCUT_BAO_NHIP = 5 * 60         # báo tiến độ vào khung chat tối đa mỗi 5 phút, chỉ khi bước/tiến độ đổi
CAPCUT_HOI = 2.0                 # nhịp vòng canh (giây)


def _nhip_capcut(du_an):
    """nhịp tim của lần xuất CapCut đang chạy cho dự án (không có / hỏng → {})"""
    d = D.doc_json(os.path.join(du_an, "7-capcut", ".dang-xuat.json"), {})
    return d if isinstance(d, dict) else {}


def _so(x, mac=0.0):
    try:
        return float(x)
    except (TypeError, ValueError):
        return mac


def xuat_capcut_nen(vid, du_an, ten):
    """chạy `st.py capcut` cho một dự án đã giao (chạy nền), báo tiến độ + kết quả vào khung chat của việc.
    1.2.23 (D-18): báo thời gian trung thực (vẽ lại lớp hiệu ứng, tuỳ độ dài) — không hứa tính năng không có; dừng cả cây tiến trình
    khi đứng (CAPCUT_IM_TOI_DA không tiến độ) hoặc quá CAPCUT_TOI_DA; mọi kết cục có một dòng trong chat."""
    def bao(chu):
        if vid:
            try:
                D.them_tin(vid, "he_thong", chu)
            except Exception as e:
                _nk(f"xuất CapCut: không ghi được tin vào việc {vid} ({type(e).__name__}: {e}) — tin: {chu[:200]}")
    bao("🎬 Đang xuất sang CapCut… Máy vẽ lại các lớp hiệu ứng của video đã giao — thời gian tuỳ độ dài video, số lớp và tốc độ máy "
        "(đoạn có xoá nền lâu hơn). Cứ để chạy, Studio báo tiến độ và kết quả ở đây.")
    p = job = None
    dong = []                                          # dòng in của st.py capcut (giữ 400 dòng cuối)
    moc = {"dong": time.time(), "het": False}

    def doc():
        try:
            for d in p.stdout:
                dong.append(d.rstrip("\r\n"))
                del dong[:-400]
                moc["dong"] = time.time()
        except Exception as e:
            dong.append(f"(đọc nhật ký xuất CapCut lỗi: {type(e).__name__})")
        moc["het"] = True
    try:
        kw = dict(stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                  cwd=D.SKILL, env=D.env_con())
        if D.WIN:
            kw["creationflags"] = D.KHONG_CUA_SO
        else:
            kw["start_new_session"] = True                # killpg được cả cây (ffmpeg, python vẽ lớp)
        t0 = time.time()
        p = subprocess.Popen([D.py_skill(), os.path.join(D.SKILL, "v2", "st.py"), "capcut", "--du-an", du_an, "--ten", ten], **kw)
        job = _job_gan(p)
        luong = threading.Thread(target=doc, daemon=True, name="doc-capcut")
        luong.start()
        ly_do, bao_luc, bao_dau = "", t0, None
        while True:
            if p.poll() is not None:
                luong.join(timeout=5)                      # tiến trình cháu còn giữ ống → không chờ EOF mãi
                break
            time.sleep(CAPCUT_HOI)
            bay = time.time()
            nh = _nhip_capcut(du_an)
            # nhịp tim của CHÍNH lần xuất này (bat_dau ≥ lúc bật; pid trong tệp có thể khác p.pid — python của venv Windows là
            # trình khởi chạy sinh tiến trình con); tệp sót của lần xuất cũ bị ngắt không được tính là tiến độ
            cua_toi = _so(nh.get("bat_dau")) >= t0 - 5
            tien = max(t0, moc["dong"], _so(nh.get("luc")) if cua_toi else 0)
            if not cua_toi:
                nh = {}
            if bay - t0 > CAPCUT_TOI_DA:
                ly_do = f"quá {_thoi_luong(CAPCUT_TOI_DA)} cho một lần xuất"
            elif bay - tien > CAPCUT_IM_TOI_DA:
                ly_do = (f"không có tiến độ nào trong {_thoi_luong(CAPCUT_IM_TOI_DA)}"
                         + (f" (dừng ở bước «{nh.get('buoc')}»)" if nh.get("buoc") else "") + " — tiến trình xuất bị đứng")
            if ly_do:
                break
            dau = (nh.get("buoc"), nh.get("xong"), nh.get("tong"))
            if nh.get("buoc") and dau != bao_dau and bay - bao_luc >= CAPCUT_BAO_NHIP:
                bao_luc, bao_dau = bay, dau
                tl = (f" ({nh.get('xong')}/{nh.get('tong')})" if nh.get("tong") else "")
                bao(f"🎬 CapCut: đang {nh.get('buoc')}{tl} — đã {_thoi_luong(bay - t0)}, cứ để chạy.")
        if ly_do:
            _giet_cay_proc(p, job); job = None
            try:
                p.wait(timeout=30)
            except subprocess.TimeoutExpired:
                pass
            _nk(f"xuất CapCut {du_an}: dừng — {ly_do}")
            bao(f"⚠ Đã dừng xuất CapCut: {ly_do}. Phần đã xong được giữ — bấm «Xuất sang CapCut» lần nữa để làm tiếp; "
                "lặp lại thì «Xuất gói chẩn đoán» gửi người bán.")
            return
        rc = p.wait(timeout=30)
        out = "\n".join(dong)
        xong = next((l for l in dong if l.startswith("XONG CAPCUT")), None)
        if rc == 0 and xong:
            ten_cc = os.path.basename(xong.split(" ", 2)[-1].strip())
            dang_mo = "CapCut đang mở" in out
            lech = "LỆCH BẢN" in out
            tl = next((l.split("gói tách lớp:", 1)[-1].strip() for l in dong if "gói tách lớp:" in l), "")
            bao(f"🎬 Đã tạo project CapCut «{ten_cc}» (mất {_thoi_luong(time.time() - t0)}). Mở CapCut → Dự án → chọn project đó"
                + (" (CapCut đang mở: thoát hẳn rồi mở lại để thấy)" if dang_mo else "") + "."
                + (" ⚠ Mẫu gieo chưa cùng bản với CapCut đang cài: nếu CapCut không mở được, tạo một dự án trống trong CapCut, thoát CapCut, rồi bấm Xuất lại." if lech else "")
                + (f" Kèm GÓI TÁCH LỚP (phụ đề .srt + từng lớp .mov trong suốt + âm thanh, có HUONG-DAN.txt) ở {tl} — dùng được với CapCut 10.x, Premiere, DaVinci." if tl else ""))
        else:
            bao("⚠ Chưa xuất được CapCut: " + ([l for l in dong if l.strip()] or [f"không rõ lỗi (mã {rc})"])[-1][:300])
    except Exception as e:
        _nk(f"xuất CapCut {du_an} lỗi: {type(e).__name__}: {e}")
        bao(f"⚠ Xuất CapCut lỗi: {type(e).__name__}: {e}")
        if p is not None and p.poll() is None:
            _giet_cay_proc(p, job); job = None
    finally:
        if job:                                            # st.py đã xong: tiến trình cháu sót trong job (giữ ống) → dọn
            _job_dong(job, giet=True)


def tach_lo(vid, noi, tep, thu):
    """MỘT việc giao NHIỀU video → danh sách video để tách thành từng việc riêng chạy song song.
    1.2.15: CHỈ tách khi người dùng nói rõ mỗi file là một video riêng (TACH) — mặc định nhiều clip là tư liệu của MỘT video.
    Không tách khi: việc đã có tin trước (đang trao đổi dở), không phải việc dựng, hoặc người dùng muốn GHÉP."""
    try:
        v = D.doc_viec(vid)
    except KeyError:
        return None
    s = (noi or "").lower()
    if v.get("loai", "dung") != "dung":
        return None
    vids = [x for x in tep if x.lower().endswith(DUOI_VIDEO)]
    for d_ in thu:
        for goc, dirs, files in os.walk(d_):
            dirs[:] = sorted(x for x in dirs if not x.startswith("."))
            vids += [os.path.join(goc, f) for f in sorted(files) if f.lower().endswith(DUOI_VIDEO) and not f.startswith(".")]
    vids = list(dict.fromkeys(os.path.normpath(x) for x in vids))
    if len(vids) < 2:
        return None
    # 1.2.17: "dựng/làm/edit/ra/xuất thành N video" với N = đúng số clip gửi → cũng là nói rõ mỗi clip một video
    SO = {"hai": 2, "ba": 3, "bốn": 4, "bon": 4, "năm": 5, "nam": 5, "sáu": 6, "sau": 6, "bảy": 7, "bay": 7, "tám": 8, "tam": 8, "chín": 9, "chin": 9, "mười": 10, "muoi": 10}
    m_so = re.search(r"(?:th[àa]nh|ra|l[àa]m|d[ựu]ng|edit|xu[ấa]t|c[ắa]t|t[ạa]o)\s+(?:th[àa]nh\s+|ra\s+)?(\d+|hai|ba|b[ốo]n|n[ăa]m|s[áa]u|b[ảa]y|t[áa]m|ch[íi]n|m[ưu][ờo]i)\s+video", s)
    n_noi = None
    if m_so:
        g = m_so.group(1)
        n_noi = int(g) if g.isdigit() else SO.get(g)
    khop_so = n_noi is not None and n_noi >= 2 and n_noi == len(vids)
    # 1.2.15: tách được cả khi đoạn chat đã có tin trước (người dùng NÓI RÕ "riêng từng video" — không còn tách nhầm)
    s_ghep = re.sub(r"c[ắa]t\s*gh[ée]p", "cat-xxxx", s)           # "cắt ghép" = dựng video, không phải "ghép thành một"
    if not (TACH.search(s) or khop_so) or (GHEP.search(s_ghep) and not re.search(r"kh[ôo]ng gh[ée]p|đ[ừu]ng gh[ée]p", s)):
        return None
    return vids


def liet_ke_thu_muc(d, toi_da=400):
    """thư mục người dùng kết nối → danh sách tư liệu dùng được (đệ quy, bỏ thư mục/tệp ẩn)"""
    ra, bo = [], 0
    for goc, dirs, files in os.walk(d):
        dirs[:] = sorted(x for x in dirs if not x.startswith(".") and x not in ("node_modules", "__pycache__"))
        for f in sorted(files):
            if f.startswith(".") or not loai_tep(f):
                continue
            if len(ra) >= toi_da:
                bo += 1
                continue
            p = os.path.join(goc, f)
            try:
                mb = round(os.path.getsize(p) / 1e6, 1)
            except OSError:
                mb = None
            ra.append((loai_tep(f), p, mb))
    return ra, bo


def _viec_con_song(vid):
    """1.4.0 (rà soát N3): việc đang có lượt Claude, đang CHỜ (lượt / mạng / quá tải — vẫn trong DONG_CO.chay), có tin xếp hàng
    (cho_viec) hoặc nằm trong hàng việc nặng (cho_nang). `trang_thai()["dang_chay"]` cố ý bỏ việc đang chờ nên không dùng được ở đây."""
    if DONG_CO is None:
        return False
    with DONG_CO.khoa:
        return (vid in DONG_CO.chay or bool(DONG_CO.cho_viec.get(vid))
                or any(j.get("viec") == vid for j in DONG_CO.cho_nang))


def _dang_xuat_nen(du_an_ds):
    """1.4.0 (rà soát N3): trình chỉnh sửa / Bàn dựng đang xuất nền một trong các dự án này («Áp dụng thành bản mới», «Xuất video»)"""
    if not du_an_ds or not _V4API:                      # chưa nạp API trình chỉnh sửa = chưa có lần xuất nền nào
        return False
    dung = getattr(_V4API[0], "_DUNG", {}) or {}
    ds = {os.path.normcase(os.path.abspath(d)) for d in du_an_ds if d}
    return any(x.get("dang") and os.path.normcase(os.path.abspath(k)) in ds for k, x in list(dung.items()))


TEP_HO_SO_DU_AN = ("phieu.json", "viec.json", "01-ho-so.json", "cong-thuc.json", "ke-hoach.json")   # tệp dự án có ghi `ho_so`


def gop_ho_so(tu, vao):
    """GenOS 1.3.x: hai hồ sơ kênh trùng nhau (gõ nhầm tên) → mọi việc của `tu` chuyển sang `vao`, rồi `tu` vào lưu trữ
    (nao/ca-nhan/.luu-tru/, lấy lại được bằng tay). Màu, font, gu, bộ não của `vao` được giữ; của `tu` nằm trong bản lưu trữ."""
    if not re.fullmatch(r"[\w-]+", tu or "") or not re.fullmatch(r"[\w-]+", vao or "") or tu == vao or tu.startswith(("_", ".")) or vao.startswith(("_", ".")):
        raise ValueError("hai hồ sơ cần gộp không hợp lệ")
    if not os.path.isdir(os.path.join(D.CN, tu)) or not os.path.isdir(os.path.join(D.CN, vao)):
        raise ValueError("không tìm thấy một trong hai hồ sơ")
    if os.path.normcase(tu) == os.path.normcase(vao) or os.path.samefile(os.path.join(D.CN, tu), os.path.join(D.CN, vao)):
        raise ValueError("hai hồ sơ này là một (ổ đĩa không phân biệt hoa thường) — không gộp")
    viec = [v["id"] for v in D.ds_viec(tu)]
    if any(_viec_con_song(i) for i in viec):            # 1.4.0 (N3): cả việc đang CHỜ lượt / mạng và việc xếp hàng
        raise ValueError("hồ sơ này đang có việc chạy hoặc đang chờ chạy — đợi AI làm xong (hoặc bấm Dừng) rồi gộp")
    if _dang_xuat_nen([d for i in viec for d in dong_co._du_an_cua(i)]):
        raise ValueError("một video của hồ sơ này đang được xuất — đợi xuất xong rồi gộp")

    def doi(v):
        v["ho_so"] = vao
        v["bo_nao_nap_lai"] = True                      # 1.4.0 (N2): lượt sau nạp lại bộ não của hồ sơ `vao`
        v.pop("phien_v4", None)                         # phiên Claude cũ mang bộ não của `tu` → mở phiên mới
    chuyen, loi = [], []
    for i in viec:                                      # 1.4.0 (N4): lỗi một việc không dừng cả lượt gộp
        try:
            D.sua_viec(i, doi)
        except Exception as e:
            loi.append({"viec": i, "loi": f"{type(e).__name__}: {e}"})
            continue
        chuyen.append(i)
        # 1.4.0 (N2): mọi tệp của dự án còn ghi hồ sơ cũ (phiếu, viec.json của lõi, 01-ho-so, công thức, kế hoạch) → sửa / giao lại
        # video cũ đọc đúng màu, font, gu, thư mục giao của `vao` (không còn đọc hồ sơ đã cất)
        for d in dong_co._du_an_cua(i):
            for ten in TEP_HO_SO_DU_AN:
                pp = os.path.join(d, ten)
                try:
                    ph = D.doc_json(pp, None) if os.path.isfile(pp) else None
                    if isinstance(ph, dict) and ph.get("ho_so") == tu:
                        ph["ho_so"] = vao
                        D.ghi_json(pp, ph)
                except Exception as e:
                    _nk(f"gộp hồ sơ: chưa đổi được hồ sơ trong {pp} (việc {i}): {type(e).__name__}: {e}")
    if loi:                                             # còn việc ở `tu` → KHÔNG cất `tu` (cất sẽ kéo theo các việc chưa chuyển)
        return {"ok": False, "chuyen": len(chuyen), "vao": vao, "loi_viec": loi,
                "loi": f"chuyển được {len(chuyen)}/{len(viec)} việc; {len(loi)} việc chưa chuyển được nên hồ sơ cũ CHƯA được cất — "
                       "thử gộp lại sau (tệp việc có thể đang bị khoá)"}
    # 1.4.0 (mục nhỏ 8): Bộ não Đạo diễn của `tu` chép sang `vao` khi `vao` chưa có (không đè Bộ não đã có của `vao`)
    try:
        import dao_dien_kenh as _ddk
        bn_tu, bn_vao = _ddk.p_bo_nao(tu), _ddk.p_bo_nao(vao)
        if os.path.isfile(bn_tu) and not os.path.isfile(bn_vao):
            shutil.copy2(bn_tu, bn_vao)
    except Exception as e:
        _nk(f"gộp hồ sơ: chưa chép được Bộ não Đạo diễn {tu} → {vao}: {type(e).__name__}: {e}")
    D.luu_tru_ho_so(tu)
    return {"ok": True, "chuyen": len(chuyen), "vao": vao}


def dung_ban_cu(vid, tep):
    """GenOS 1.3.x: đưa một bản đã giữ (cac-ban/) về làm tệp giao chính. Bản đang là chính được giữ lại trước, nên thao tác này
    không làm mất bản nào. CHỈ đổi tệp giao — dự án dựng (công thức) vẫn ở trạng thái bản mới nhất, tin báo nói rõ điều đó."""
    import cac_ban
    v = D.doc_viec(vid)
    t = next((x for x in v.get("tin") or [] if x.get("vai") == "video" and x.get("tep") == tep and x.get("tep_goc")), None)
    if not t or not cac_ban.la_ban_giu(tep) or not os.path.isfile(tep):
        raise ValueError("bản này không còn tệp để lấy lại")
    chinh = t["tep_goc"]
    if not media_hop_le(chinh, goc_duoc_doc()) or not media_hop_le(tep, goc_duoc_doc()):
        raise ValueError("tệp nằm ngoài vùng Studio được đọc")
    if _viec_con_song(vid):                             # 1.4.0 (N3): cả lúc chờ lượt / mạng, tin xếp hàng
        raise ValueError("việc này đang chạy hoặc đang chờ chạy — đợi AI làm xong rồi lấy lại bản")
    if _dang_xuat_nen(dong_co._du_an_cua(vid)):          # 1.4.0 (N3): «Áp dụng thành bản mới» / «Xuất video» đang xuất
        raise ValueError("video này đang được xuất bản mới — đợi xuất xong rồi lấy lại bản")
    tam = chinh + ".tam-dung-ban"
    try:
        shutil.copyfile(tep, tam)                       # RÀ SOÁT (nặng): chép bản muốn lấy lại ra tệp tạm TRƯỚC — cac_ban.giu() bên dưới dọn bản cũ nhất
        m_cu = os.path.getmtime(chinh) if os.path.isfile(chinh) else None   # khi vượt số bản giữ, bản bị dọn có thể chính là `tep`
        giu = cac_ban.giu(chinh) if m_cu is not None else None
        if m_cu is not None and not giu:                # 1.4.0 (N1): chưa giữ được bản đang giao → KHÔNG đè (mất bản đó)
            raise ValueError("chưa giữ được bản đang giao (ổ đầy hoặc không ghi được thư mục cac-ban) — chưa đổi gì")
        os.replace(tam, chinh)
    finally:
        if os.path.exists(tam):
            try:
                os.remove(tam)
            except OSError:
                pass

    # 1.4.2 (L06-4): lấy lại cả BÌA của bản đó — bìa giữ trong cac-ban/ có giờ sửa gần nhất mà không muộn hơn lúc thẻ được báo
    bia_chinh = t.get("tep_bia_goc") or t.get("bia")
    if bia_chinh and not cac_ban.la_ban_giu(bia_chinh):
        try:
            ung = [x for m, x in cac_ban.ds(bia_chinh) if m <= float(t.get("luc") or 0) + 2]
            if ung and media_hop_le(bia_chinh, goc_duoc_doc()):
                tam_b = bia_chinh + ".tam-dung-ban.png"
                shutil.copyfile(ung[-1], tam_b)
                if not os.path.isfile(bia_chinh) or cac_ban.giu(bia_chinh):
                    os.replace(tam_b, bia_chinh)
                elif os.path.exists(tam_b):
                    os.remove(tam_b)
        except OSError as e:
            print(f"lấy lại bìa của bản cũ chưa được: {type(e).__name__}: {e}", flush=True)

    def f(vv):
        if giu:                                         # chỉ thẻ của bản ĐANG là chính (báo sau khi tệp đó ra đời); thẻ cũ hơn chưa có bản giữ thì để nguyên
            for x in vv.get("tin") or []:
                if x.get("vai") == "video" and x.get("tep") == chinh and float(x.get("luc") or 0) >= m_cu - 2:
                    x["tep_goc"] = chinh; x["tep"] = giu
    D.sua_viec(vid, f)
    luc = time.strftime("%H:%M %d/%m", time.localtime(float(t.get("luc") or 0)))
    D.them_tin(vid, "video", f"Đã lấy lại bản giao lúc {luc} làm bản chính. Lưu ý: dự án dựng vẫn ở trạng thái bản mới nhất, "
                             "nếu nhờ AI sửa tiếp thì AI sửa từ bản mới nhất chứ không phải từ bản này.",
               tep=chinh, bia=t.get("bia"), thu_muc=os.path.dirname(chinh), lay_lai=True)   # lay_lai: Bàn dựng khoá chỉnh màu / dòng thời gian (dự án vẫn là bản AI dựng gần nhất)
    return {"ok": True, "tep": chinh}


def la_unc(f):
    """1.4.2 (L09-1/L09-2): đường mạng \\\\máy\\share hoặc //máy/share (và \\\\?\\UNC\\…) — không bao giờ mở (SMB tự gửi băm NTLM)"""
    s = str(f or "").strip().replace("/", "\\")
    return s.startswith("\\\\") and not s.lower().startswith("\\\\?\\") or s.lower().startswith("\\\\?\\unc\\")


_DA_CHON = {"tep": None, "khoa": threading.Lock()}


def _tep_da_chon():
    return os.path.join(D.DATA, "da-chon.json")


def them_da_chon(ds):
    """1.4.2: tệp/thư mục khách TỰ chọn (hộp chọn, kéo thả, gửi kèm tin) — ảnh thu nhỏ/phát được dù nằm ngoài vùng mặc định.
    Lưu tối đa 3000 mục mới nhất ở <DATA>/da-chon.json để sau khi mở lại Studio thẻ cũ vẫn có ảnh."""
    ds = [os.path.normpath(str(x)) for x in (ds or []) if x and not la_unc(x)]
    if not ds:
        return
    with _DA_CHON["khoa"]:
        cu = _doc_da_chon()
        moi = [x for x in cu if x not in ds] + ds
        _DA_CHON["tep"] = moi[-3000:]
        try:
            D.ghi_json(_tep_da_chon(), _DA_CHON["tep"], giu_bak=False)
        except Exception as e:
            print(f"ghi da-chon.json lỗi: {type(e).__name__}: {e}", flush=True)


def _doc_da_chon():
    if _DA_CHON["tep"] is None:
        try:
            _DA_CHON["tep"] = [str(x) for x in json.load(open(_tep_da_chon(), encoding="utf-8"))][-3000:]
        except Exception:
            _DA_CHON["tep"] = []
    return _DA_CHON["tep"]


def da_chon(f):
    """tệp f = một tệp khách đã chọn, hoặc nằm trong thư mục khách đã chọn (không qua thư mục ẩn)"""
    if not f or la_unc(f):
        return False
    f = os.path.normpath(str(f))
    for x in _doc_da_chon():
        if os.path.normcase(x) == os.path.normcase(f):
            return True
        if trong(f, x) and os.path.isdir(x):
            rel = os.path.relpath(chuan(f), chuan(x))
            if not any(p.startswith(".") for p in rel.split(os.sep)):
                return True
    return False


def media_hop_le(f, goc_ds):
    """đúng đuôi media, nằm trong một vùng được phép, và phần đường dẫn BÊN TRONG vùng đó không có thư mục/tệp ẩn"""
    if not f.lower().endswith(DUOI_MEDIA):
        return False
    for g in goc_ds:
        if trong(f, g):
            rel = os.path.relpath(chuan(f), chuan(g))
            if not any(x.startswith(".") for x in rel.split(os.sep)):
                return True
    return False


for ext, mt in ((".cube", "text/plain"), (".ttf", "font/ttf"), (".otf", "font/otf"), (".woff2", "font/woff2"),
                (".m4a", "audio/mp4"), (".mov", "video/quicktime"), (".js", "text/javascript"),
                (".css", "text/css"), (".svg", "image/svg+xml")):
    mimetypes.add_type(mt, ext)


# ---------------------------------------------------------------- nhật ký an toàn (T1-14 vòng 2)
# server.log nằm trong thư mục dữ liệu (mo.py chuyển stdout/stderr của server vào đó) — CÙNG ổ với dữ liệu. Ổ đầy thì mọi print(flush)
# ném OSError: trong bộ xử lý request điều đó làm mất phản hồi («Failed to fetch»), trong luồng nền làm luồng chết. Ghi nhật ký không
# bao giờ được làm hỏng việc chính: lỗi ghi được ĐẾM + giữ câu cuối (NHAT_KY) và báo ra ở /api/tong-quan («nhat_ky») + gói chẩn đoán.
NHAT_KY = {"loi": 0, "chu": "", "luc": 0.0}


def _nk_hong(e):
    NHAT_KY["loi"] += 1
    NHAT_KY["chu"] = f"{type(e).__name__}: {e}"[:200]
    NHAT_KY["luc"] = time.time()


def _nk(chu, tep=None):
    """một dòng vào server.log (stderr) — không bao giờ ném"""
    try:
        print(chu, file=tep or sys.stderr, flush=True)
    except Exception as e:                  # ổ đầy / tệp nhật ký bị khoá / luồng đã đóng → đếm, không làm mất phản hồi
        _nk_hong(e)


class _LuongAnToan:
    """bọc sys.stdout / sys.stderr: ghi/đẩy lỗi (ổ đầy) thì đếm vào NHAT_KY thay vì ném vào hàm đang chạy"""
    def __init__(self, goc):
        self._goc = goc

    def write(self, chu):
        try:
            return self._goc.write(chu)
        except (OSError, ValueError) as e:
            _nk_hong(e)
            return len(chu)

    def flush(self):
        try:
            self._goc.flush()
        except (OSError, ValueError) as e:
            _nk_hong(e)

    def __getattr__(self, k):
        return getattr(self._goc, k)


def _bat_nhat_ky_an_toan():
    for ten in ("stdout", "stderr"):
        g = getattr(sys, ten, None)
        if g is not None and not isinstance(g, _LuongAnToan):
            setattr(sys, ten, _LuongAnToan(g))


# ---------------------------------------------------------------- báo lỗi tự động (1.2.23, BAO-LOI)
# Ghi: ngoại lệ của route (≥ 500, trừ ổ đầy / hết giờ đã biết), ngoại lệ chưa bắt trong luồng nền (threading.excepthook) và tiến trình
# chính (sys.excepthook). Gửi: luồng nền 60 s sau khi mở rồi mỗi 10 phút (bao_loi.gui tự lùi khi mất mạng, tự bỏ qua khi người dùng tắt
# / chưa đồng ý điều khoản 1.1 mục 5.4). Nội dung đã được bao_loi làm sạch (không đường dẫn, tên tệp, khoá) trước khi vào hàng chờ.
BAO_LOI_TRE, BAO_LOI_NHIP = 60, 600
BAO_LOI_GUI_TOI_DA = 120             # một lần gửi treo quá mức này (DNS không có hạn chờ…) → bỏ lượt, lượt sau thử lại
BAO_LOI_TT = {"luc": 0.0, "kq": None, "dang": False}
_BAO_LOI_KHOA_GUI = threading.Lock()


def _duong_chung(p):
    """đường API → dạng chung để gộp báo lỗi (bỏ tên hồ sơ / mã việc / tên tệp khỏi đường)"""
    p = re.sub(r"^(/api/(?:ho-so|viec))/[^/]+", r"\1/<id>", str(p or ""))
    p = re.sub(r"^(/api/ho-so/<id>/hoc)/[^/]+", r"\1/<id>", p)
    return re.sub(r"^(/api/chan-doan/tai)/.+", r"\1/<tệp>", p)[:120]


def bl_ghi_ngoai_le(e, buoc="", viec=""):
    """ngoại lệ → hàng chờ báo lỗi (loai "server"). Không bao giờ ném."""
    if bao_loi is None or e is None:
        return False
    try:
        return bool(bao_loi.ghi_ngoai_le("server", e, buoc=buoc, viec=viec))
    except Exception:
        return False


def _bat_bao_loi_ngoai_le():
    """threading.excepthook + sys.excepthook → báo lỗi, rồi gọi hook gốc (vẫn in traceback vào server.log). Gọi nhiều lần không lồng."""
    if getattr(threading.excepthook, "_studio_bl", False):
        return
    goc_t, goc_s = threading.excepthook, sys.excepthook

    def t_hook(a):
        try:
            if a.exc_type is not None and not issubclass(a.exc_type, SystemExit):
                bl_ghi_ngoai_le(a.exc_value, buoc="luồng nền " + str(getattr(a.thread, "name", "") or "?")[:40])
        except Exception:
            pass
        try:
            goc_t(a)
        except Exception:
            pass

    def s_hook(t, v, tb):
        try:
            if t is not None and not issubclass(t, (KeyboardInterrupt, SystemExit)):
                bl_ghi_ngoai_le(v, buoc="tiến trình chính")
        except Exception:
            pass
        goc_s(t, v, tb)
    t_hook._studio_bl = s_hook._studio_bl = True
    threading.excepthook, sys.excepthook = t_hook, s_hook


def bl_gui(ep=False, cho=BAO_LOI_GUI_TOI_DA):
    """gửi một lô báo lỗi ở luồng riêng, chờ tối đa `cho` giây — không bao giờ treo người gọi, không gửi hai lô song song.
    → dict kết quả của bao_loi.gui, hoặc {"dang_gui": True} khi lượt gửi trước còn chạy / chưa xong trong `cho` giây."""
    if bao_loi is None:
        return {"gui": 0, "loi": "không nạp được mô-đun báo lỗi: " + BAO_LOI_NAP}
    if not _BAO_LOI_KHOA_GUI.acquire(blocking=False):
        return {"gui": 0, "dang_gui": True}
    kq = {}

    def lam():
        try:
            kq["kq"] = bao_loi.gui(ep=ep)
        except Exception as e:                       # bao_loi.gui không ném — phòng hờ, lỗi của chính nó không được làm chết luồng
            kq["kq"] = {"gui": 0, "loi": f"{type(e).__name__}: {e}"[:200]}
        finally:
            BAO_LOI_TT.update(luc=time.time(), kq=kq.get("kq"), dang=False)
            _BAO_LOI_KHOA_GUI.release()
    BAO_LOI_TT["dang"] = True
    t = threading.Thread(target=lam, daemon=True, name="bao-loi-gui")
    t.start()
    t.join(max(0.0, float(cho)))
    return kq.get("kq") or {"gui": 0, "dang_gui": True}


def _gui_bao_loi_nen():
    """luồng nền: chờ BAO_LOI_TRE giây sau khi mở, rồi mỗi BAO_LOI_NHIP giây gửi một lô. Nuốt mọi lỗi của chính nó."""
    time.sleep(BAO_LOI_TRE)
    while True:
        try:
            bl_gui()
        except Exception:
            pass
        try:                                         # 1.2.25: số đo sử dụng đi cùng nhịp (so_do.gui tự bỏ qua khi chưa được phép / lùi khi mất mạng)
            if so_do is not None:
                SO_DO_TT.update(luc=time.time(), kq=so_do.gui())
        except Exception:
            pass
        time.sleep(BAO_LOI_NHIP)


SO_DO_TT = {"luc": 0, "kq": None}


def sd_trang_thai():
    """GET /api/so-do → trạng thái gửi + thống kê token 7 ngày trên máy + 10 bản ghi đang chờ (đúng thứ sẽ gửi: chỉ số)"""
    if so_do is None:
        return {"co": False, "cho_phep": False, "loi": "không nạp được mô-đun số đo: " + SO_DO_NAP}
    kq = {"co": True}
    for k, f in (("", so_do.trang_thai), ("thong_ke", so_do.thong_ke), ("hang", so_do.xem_hang)):
        try:
            r = f()
            if k:
                kq[k] = r
            else:
                kq.update(r)
        except Exception as e:
            kq["loi_" + (k or "trang_thai")] = f"{type(e).__name__}: {e}"[:300]
    kq["nen"] = dict(SO_DO_TT)
    try:
        cd = D.cai_dat()
        import phien as _ph
        kq["nguong_phien"] = _ph.nguong()
        kq["model_phu"] = cd.get("model_phu", "sonnet")
    except Exception:
        pass
    return kq


def sd_dat(b):
    """POST /api/so-do — {bat: true|false} → cai-dat.json so_do = "bat"/"tat"; {gui: true} gửi ngay"""
    if so_do is None:
        raise ValueError("không nạp được mô-đun số đo: " + SO_DO_NAP)
    if "bat" not in b and not b.get("gui"):
        raise ValueError("cần {bat: true|false} hoặc {gui: true}")
    if "bat" in b:
        if not isinstance(b["bat"], bool):
            raise ValueError("bat phải là true hoặc false")
        with D.khoa():
            cd = D.cai_dat()
            cd["so_do"] = "bat" if b["bat"] else "tat"
            D.ghi_json(D.CAI_DAT, cd)
    kq = {}
    if b.get("gui"):
        try:
            kq["ket_qua_gui"] = so_do.gui(ep=True)
        except Exception as e:
            kq["ket_qua_gui"] = {"gui": 0, "loi": f"{type(e).__name__}: {e}"[:200]}
    return dict(sd_trang_thai(), **kq, ok=True)


THAY_DOI_TOI_DA = 60_000


def thay_doi(n=6):
    """GET /api/thay-doi → các mục «có gì mới» gần nhất trong THAY-DOI.md (bản đang chạy) — hiện trong tab Phiên bản"""
    try:
        with open(os.path.join(D.SKILL, "THAY-DOI.md"), encoding="utf-8") as f:
            s = f.read(THAY_DOI_TOI_DA)
    except OSError:
        return {"muc": []}
    muc, cur = [], None
    for dong in s.splitlines():
        m_ = re.match(r"^##\s+(.+)$", dong)
        if m_:
            if cur:
                muc.append(cur)
            if len(muc) >= n:
                cur = None
                break
            cur = {"tieu_de": m_.group(1).strip()[:120], "noi_dung": []}
        elif cur is not None and len(cur["noi_dung"]) < 40:
            cur["noi_dung"].append(dong[:400])
    if cur and len(muc) < n:
        muc.append(cur)
    for x in muc:
        x["noi_dung"] = "\n".join(x["noi_dung"]).strip()
    return {"muc": muc, "phien_ban": D.phien_ban()}


def bl_trang_thai():
    """GET /api/bao-loi → trạng thái + 20 báo cáo đang chờ (đúng nội dung sẽ gửi, đã làm sạch)"""
    if bao_loi is None:
        return {"co": False, "cho_phep": False, "loi": "không nạp được mô-đun báo lỗi: " + BAO_LOI_NAP, "hang": []}
    kq = {"co": True}
    try:
        kq.update(bao_loi.trang_thai())
    except Exception as e:
        kq["loi"] = f"không đọc được trạng thái báo lỗi: {type(e).__name__}: {e}"[:300]
    try:
        kq["hang"] = bao_loi.xem_hang(20)
    except Exception as e:
        kq["hang"] = []
        kq["loi_hang"] = f"không đọc được hàng chờ: {type(e).__name__}: {e}"[:300]
    kq["nen"] = {"luc": BAO_LOI_TT["luc"], "kq": BAO_LOI_TT["kq"], "dang_gui": BAO_LOI_TT["dang"]}
    return kq


def bl_dat(b):
    """POST /api/bao-loi — {bat: true|false} ghi cai-dat.json khoá bao_loi = "bat"/"tat"; {gui: true} gửi ngay (bỏ qua lùi chờ)."""
    if "bat" not in b and not b.get("gui"):
        raise ValueError("cần {bat: true|false} hoặc {gui: true}")
    if "bat" in b:
        if not isinstance(b["bat"], bool):
            raise ValueError("bat phải là true hoặc false")
        with D.khoa():                                # đọc-sửa-ghi cai-dat.json trong khoá dữ liệu như D.luu_cai_dat
            cd = D.cai_dat()
            cd["bao_loi"] = "bat" if b["bat"] else "tat"
            D.ghi_json(D.CAI_DAT, cd)
    kq = bl_trang_thai()
    if b.get("gui"):
        kq["ket_qua_gui"] = bl_gui(ep=True, cho=45)
        kq.update({k: v for k, v in bl_trang_thai().items() if k != "nen"})
    return dict(kq, ok=True)


# ---------------------------------------------------------------- bác sĩ máy (kiểm + tự sửa môi trường)
BS = {"kq": None, "luc": 0, "dang_kiem": False, "dang_sua": False, "log": [],
      "muc": None, "huy": False, "bat_dau": 0, "tran": 0, "tien_do": {}, "ket_qua": ""}      # 1.2.23 (T1-07)
BS_RE = ("ffmpeg", "claude_cai", "claude", "ban_quyen", "o_dia")     # 1.2.21: mục RẺ — kiểm định kỳ; mục nặng chỉ lúc mở / bấm nút


def bs_kiem(ep=False):
    """ep=True (lúc mở, bấm "Kiểm tra lại"): kiểm đủ mọi mục. Định kỳ 10 phút (từ /api/tong-quan): CHỈ mục rẻ (ffmpeg, claude, bản quyền,
    ổ) — bản cũ chạy ~15 tiến trình con mỗi 600 s (import faster_whisper, quét Downloads) làm máy yếu khựng khi đang dựng."""
    if BS["dang_kiem"] or BS["dang_sua"] or (not ep and BS["kq"] and time.time() - BS["luc"] < 600):
        return
    BS["dang_kiem"] = True
    day_du = ep or not BS["kq"]

    def lam():
        try:
            if day_du:
                BS["kq"] = bac_si.kiem()
            else:
                bac_si.them_path()
                moi = {}
                for ma, ten, fk, fs, bat_buoc in bac_si.MUC:
                    if ma not in BS_RE:
                        continue
                    try:
                        ok, ct = fk()
                    except Exception as e:
                        ok, ct = False, f"lỗi khi kiểm: {e}"
                    moi[ma] = {"ma": ma, "ten": ten, "ok": ok, "chi_tiet": ct, "sua_duoc": fs is not None, "bat_buoc": bat_buoc}
                BS["kq"] = [moi.get(x.get("ma"), x) for x in (BS["kq"] or [])]
            BS["luc"] = time.time()
        finally:
            BS["dang_kiem"] = False
    threading.Thread(target=lam, daemon=True).start()


# 1.2.23 (T1-07): bác sĩ sửa có TRẦN — không còn chờ vô hạn, cờ dang_sua luôn về False.
# Mục thiếu thì CHẶN GỬI VIỆC (việc dựng cần đúng mấy thứ này); mục khác (kho, chỉ mục kho, đo máy…) sửa nền, vẫn gửi việc được.
BS_CHAN_GUI = ("utf8", "ffmpeg", "uv", "venv", "goi")
# trần từng mục (giây), tính từ dòng «→ Đang sửa» tới dòng «✓ Đã sửa / ✗ Chưa sửa được» = TỔNG trần nội bộ của bac_si.py cho mục đó
# (mọi lệnh của hàm sửa + kiểm lại, mỗi lệnh hết hạn còn tốn tới 60 s giết cây: taskkill 30 + chờ 30) + biên — quá mức này là tiến trình
# treo, không phải đang chậm. Vòng 2 (kiểm đối nghịch): bản trước venv 900 / gpu 600 THẤP hơn trần thật → máy mạng chậm bị giết đúng mốc
# mỗi lần bấm. Cách tính (bac_si.py / sua_venv.py 1.2.23):
#   utf8 · ffmpeg · uv · git: ngân sách nội bộ bac_si.TRAN_MUC (120 · 1350 · 750 · 1350) + ≥ 150 s (kiểm lại + giết cây)
#   venv: sua_venv.chua (uv python install 900 + thử ứng viên/chốt gốc ≤ 200) + s_cai_dat 3600 + 60 + kiểm lại → 4800 + biên 200
#   goi / nhan_giong: s_goi (uv pip 1800 + onnxruntime 900 + 2×60) + kiểm lại (k_goi 120+60 / k_nhan_giong 60+120, + giết) → 3120 + 180
#   kho: s_cai_dat 3660 + k_kho (60 + k_kho_v3 120 + giết) → 3960 + 240 · kho_v3: lap.py 3660 + 180 → 3840 + 260
#   bo_qua: kit tim-bo-mua 360 + lap.py 3660 + k_bo_qua (60 + 300 + giết) → 4500 + 200 · claude_cai: 1260 + 120 → 1380 + 220
#   chuan_may: 180 + 60 + k_chuan 120 → 360 + 240 · gpu: uv pip 3600 + 60 + k_gpu (300 + 60 + giết) → 4140 + 260
# (thu_B2 đọc bảng này bằng ast.literal_eval — giữ dạng chữ thuần)
BS_TRAN_MUC = {"utf8": 300, "ffmpeg": 1500, "uv": 900, "venv": 5000, "goi": 3300, "nhan_giong": 3300, "kho": 4200, "kho_v3": 4100,
               "bo_qua": 4700, "git": 1500, "claude_cai": 1600, "chuan_may": 600, "gpu": 4400}
BS_TRAN_MUC_MAC = 1500
BS_CHI_WINDOWS = ("git",)                              # B-19: mục sửa chỉ có nghĩa trên Windows (Git for Windows)
# trần cả lượt = tổng trần các mục sẽ sửa + BS_KIEM_TOI_DA (kiểm trước/kiểm các mục còn lại). Vòng 2: bỏ trần cố định 45/120 phút —
# nó NHỎ hơn trần thật của venv/goi nên lần nào tự sửa cũng bị giết đúng mốc. Treo thật đã có trần từng mục + canh im + nút Huỷ.
BS_KIEM_TOI_DA = 1200
BS_IM_TOI_DA = 5 * 60                                  # tiến trình sửa có nhịp 60 s; im quá mức này = đứng hẳn
BS_NHIP = 60
# chạy bac_si.sua() trong tiến trình con, CHỈ các mục được chọn (argv[1] = "ma1,ma2"; rỗng = mọi mục hỏng sửa được),
# in nhịp "… vẫn đang sửa" mỗi BS_NHIP giây để server phân biệt "đang tải chậm" với "đứng hẳn".
_BS_CHAY = r'''
import sys, threading, time
sys.path.insert(0, sys.argv[3])
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
import bac_si as B
chon = [x for x in sys.argv[1].split(",") if x]
if chon:
    B.MUC[:] = [m for m in B.MUC if m[0] in chon]
nhip = float(sys.argv[2])
dang = {"ten": "", "luc": time.time()}
ghi_goc = B.ghi
def ghi(chu):
    if str(chu).startswith("→ Đang sửa:"):
        con = str(chu)[len("→ Đang sửa:"):].strip()
        m = max((m for m in B.MUC if con.startswith(m[1])), key=lambda m: len(m[1]), default=None)
        dang.update(ten=m[1] if m else con.split(" (")[0], luc=time.time())
        print("§DANG " + (m[0] if m else ""), flush=True)       # dòng máy: mã mục đang sửa (server tính trần theo mục)
    ghi_goc(chu)
B.ghi = ghi
def nhip_tim():
    while True:
        time.sleep(nhip)
        if dang["ten"]:
            print(f"… vẫn đang sửa {dang['ten']} ({int((time.time() - dang['luc']) // 60)} phút)", flush=True)
        else:
            print("… đang kiểm", flush=True)
threading.Thread(target=nhip_tim, daemon=True).start()
try:
    import inspect
    # vòng 2: truyền danh sách mục cho bac_si.sua(chi) (B-19) — mục TUỲ CHỌN được chọn rõ (vd gpu, chuan_may) mới được sửa;
    # bản trước chỉ lọc MUC rồi gọi sua() → k_gpu trả None → mục bị bỏ qua dù người dùng bấm sửa
    if chon and inspect.signature(B.sua).parameters:
        B.sua(chon)
    else:
        B.sua()
except Exception as e:
    print(f"✗ Bác sĩ dừng vì lỗi: {type(e).__name__}: {e}", flush=True)
    sys.exit(2)
print("XONG", flush=True)
'''


def _job_gan(p):
    """Windows: gắn tiến trình vào một Job Object → giết được CẢ CÂY (kể cả cháu đã mất cha) bằng TerminateJobObject.
    Không gắn được (Windows cũ / chính sách) → None, rơi về taskkill /T."""
    if not D.WIN:
        return None
    try:
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CreateJobObjectW.restype = wintypes.HANDLE
        k32.CreateJobObjectW.argtypes = (ctypes.c_void_p, wintypes.LPCWSTR)
        k32.AssignProcessToJobObject.argtypes = (wintypes.HANDLE, wintypes.HANDLE)
        k32.AssignProcessToJobObject.restype = wintypes.BOOL
        job = k32.CreateJobObjectW(None, None)
        if not job:
            return None
        if not k32.AssignProcessToJobObject(job, int(p._handle)):
            k32.CloseHandle(wintypes.HANDLE(job))
            return None
        return job
    except Exception as e:
        print(f"bác sĩ: không gắn Job Object ({type(e).__name__}: {e}) — dừng bằng taskkill /T", flush=True)
        return None


def _job_dong(job, giet=False):
    if not job:
        return
    try:
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        if giet:
            k32.TerminateJobObject.argtypes = (wintypes.HANDLE, wintypes.UINT)
            k32.TerminateJobObject(wintypes.HANDLE(job), 1)
        k32.CloseHandle.argtypes = (wintypes.HANDLE,)
        k32.CloseHandle(wintypes.HANDLE(job))
    except Exception as e:
        print(f"bác sĩ: lỗi đóng Job Object: {type(e).__name__}: {e}", flush=True)


def _giet_cay_proc(p, job=None):
    """giết tiến trình con + mọi tiến trình nó sinh ra (Job Object → taskkill /T → killpg)"""
    _job_dong(job, giet=True)
    if p.poll() is None or D.WIN:
        if D.WIN:
            try:
                subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True, timeout=30, creationflags=D.KHONG_CUA_SO)
            except Exception as e:
                print(f"bác sĩ: taskkill lỗi: {type(e).__name__}: {e}", flush=True)
        else:
            import signal
            try:
                os.killpg(p.pid, signal.SIGKILL)          # Popen(start_new_session=True) → nhóm riêng = cả cây
            except Exception:
                try:
                    p.kill()
                except Exception:
                    pass


def _thoi_luong(giay):
    giay = int(giay)
    return f"{giay // 60} phút" if giay >= 120 else f"{giay} giây"


def bs_muc_chan_gui():
    """mục bắt buộc cho việc dựng mà lượt sửa đang chạy ĐANG sửa hoặc CÒN XẾP SAU → [tên]; rỗng = cho gửi việc trong lúc sửa.
    1.2.23 (T1-07 vòng 3): mục đã xét xong trong lượt này (tien_do.da_xong — «✓ Đã sửa / ✗ Chưa sửa được», hoặc đã qua vì bac_si đi
    lần lượt theo MUC) KHÔNG còn chặn: bản trước chặn theo danh sách cả lượt → ['goi','kho_v3'] thì goi xong vài phút vẫn chặn gửi
    việc suốt ~1 giờ lập chỉ mục kho."""
    if not BS.get("dang_sua"):
        return []
    muc = BS.get("muc")
    if muc is None:                     # sửa mọi mục hỏng → mục hỏng trong lần kiểm gần nhất
        muc = [x.get("ma") for x in (BS.get("kq") or []) if x.get("ok") is False and x.get("sua_duoc")]
    da_xong = set((BS.get("tien_do") or {}).get("da_xong") or [])
    ten = {x.get("ma"): x.get("ten") for x in (BS.get("kq") or [])}
    return [ten.get(m) or m for m in muc if m in BS_CHAN_GUI and m not in da_xong]


def _bs_da_qua(td, ma, thu_tu, ca_no=True):
    """bac_si.sua() xét lần lượt theo MUC: thấy dòng của mục `ma` → mọi mục đứng TRƯỚC nó trong MUC đã xét xong (đã sửa, hoặc bỏ qua
    vì đã lành); ca_no → chính `ma` cũng xong. Ghi vào td["da_xong"] (danh sách mã, theo thứ tự MUC)."""
    xong = set(td.get("da_xong") or [])
    if ma in thu_tu:
        xong.update(thu_tu[:thu_tu.index(ma)])
    if ca_no and ma:
        xong.add(ma)
    td["da_xong"] = sorted(xong, key=lambda m: thu_tu.index(m) if m in thu_tu else len(thu_tu))


def _bs_doc_dong(d, td, ten_ma, thu_tu, bay):
    """cập nhật tiến độ lượt sửa theo một dòng in của bac_si.sua (dạng dòng: xem bac_si.sua)"""
    if d.startswith("→ Đang sửa:"):
        if td.get("dang"):
            td["xong"] = td.get("xong", 0) + 1
            _bs_da_qua(td, td.get("dang_ma"), thu_tu)
        con_lai = d[len("→ Đang sửa:"):].strip()
        ten = max((t for t in ten_ma if con_lai.startswith(t)), key=len, default="") or con_lai.split(" (")[0]
        td.update(dang=ten, dang_luc=bay, dang_ma=td.pop("ma_sap", "") or ten_ma.get(ten, ""))
        _bs_da_qua(td, td["dang_ma"], thu_tu, ca_no=False)
    elif d.startswith(("✓ Đã sửa", "✗ Chưa sửa được")):
        if td.get("dang"):
            td["xong"] = td.get("xong", 0) + 1
        con_lai = d.split(":", 1)[1].strip() if ":" in d else ""
        ten = max((t for t in ten_ma if con_lai.startswith(t)), key=len, default="")
        _bs_da_qua(td, ten_ma.get(ten) or td.get("dang_ma"), thu_tu)
        td.update(dang="", dang_ma="")
    elif d[:2] in ("✓ ", "· ", "✗ "):                      # mục được xét mà không cần sửa / không sửa được: «✓ <tên>: …»
        ten = max((t for t in ten_ma if d[2:].startswith(t + ":")), key=len, default="")
        if ten:
            _bs_da_qua(td, ten_ma[ten], thu_tu)


def bs_dang_sua_chu():
    """một câu cho lời chặn: đang sửa gì, đã bao lâu, tối đa bao lâu"""
    td = BS.get("tien_do") or {}
    da = int((time.time() - (BS.get("bat_dau") or time.time())) // 60)
    tran = int((BS.get("tran") or 0) // 60)
    return (f"đang sửa {td.get('dang') or 'môi trường máy'}" + (f" (mục {td.get('xong', 0) + 1}/{td['tong']})" if td.get("tong") else "")
            + f", đã {da} phút, tự dừng sau tối đa {tran} phút")


def bs_huy():
    """POST /api/bac-si/huy — dừng lượt sửa đang chạy (giết cả cây tiến trình sửa)"""
    if not BS.get("dang_sua"):
        return False
    BS["huy"] = True
    return True


def bs_sua(muc=None, tu_dong=False):
    """1.2.23 (T1-07): chạy bác sĩ sửa ở tiến trình con có TRẦN.
    muc = danh sách mã cần sửa (None = mọi mục hỏng sửa được, như nút "Tự sửa máy"); tu_dong = lượt tự sửa lúc mở (ghi vào BS).
    Dừng (giết cả cây) khi: người dùng huỷ, quá trần cả lượt (= tổng BS_TRAN_MUC các mục sẽ sửa + BS_KIEM_TOI_DA), một mục chạy quá
    trần của nó (≥ trần nội bộ thật của bac_si cho mục đó), hoặc im > BS_IM_TOI_DA.
    Mọi kết cục đều ghi một dòng vào BS["log"] + server.log; cờ dang_sua luôn về False."""
    if BS["dang_sua"]:
        return False
    muc = [str(x) for x in muc] if muc else None
    hong = [x.get("ma") for x in (BS.get("kq") or []) if x.get("ok") is False and x.get("sua_duoc")]
    if muc:
        se_sua = muc
    elif BS.get("kq"):
        se_sua = hong
    else:                                   # chưa kiểm lần nào → tính như mọi mục bắt buộc sửa được đều hỏng
        se_sua = [m[0] for m in getattr(bac_si, "MUC", []) if len(m) > 4 and m[3] is not None and m[4]]
    tran = sum(BS_TRAN_MUC.get(m, BS_TRAN_MUC_MAC) for m in se_sua) + BS_KIEM_TOI_DA
    tong = len(muc) if muc else len(hong) or None
    BS.update(dang_sua=True, log=[], muc=muc, huy=False, bat_dau=time.time(), tran=tran, ket_qua="", tu_dong=bool(tu_dong),
              tien_do={"xong": 0, "tong": tong, "dang": "", "dang_luc": 0, "dang_ma": "", "da_xong": []})
    ten_ma = {ten: ma for ma, ten, *_ in getattr(bac_si, "MUC", [])}
    thu_tu = [m[0] for m in getattr(bac_si, "MUC", [])]
    if any(m in LAP_KHO_MUC for m in se_sua):            # K-07: Bác sĩ sắp chạy lap.py → dừng lập kho nền (không hai tiến trình ghi kho.sqlite)
        try:
            dung_lap_kho_nen("Tự sửa máy đang lập chỉ mục kho")
        except Exception as e:
            _nk(f"không dừng được lập chỉ mục kho nền: {type(e).__name__}: {e}")

    def ghi(chu):
        BS["log"].append(chu)
        print("bác sĩ: " + chu, flush=True)

    def lam():
        import queue
        p = job = None
        ly_do = ""
        try:
            kw = dict(stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=D.env_con(), cwd=HERE)
            if D.WIN:
                kw["creationflags"] = D.KHONG_CUA_SO
            else:
                kw["start_new_session"] = True
            p = subprocess.Popen([sys.executable, "-c", _BS_CHAY, ",".join(muc or []), str(BS_NHIP), HERE], **kw)
            job = _job_gan(p)
            hang = queue.Queue()

            def doc():
                try:
                    for d in p.stdout:
                        hang.put(d.decode("utf-8", "replace").rstrip())
                except Exception as e:
                    hang.put(f"(đọc nhật ký sửa lỗi: {type(e).__name__})")
                hang.put(None)
            threading.Thread(target=doc, daemon=True).start()
            cuoi = time.time()
            td = BS["tien_do"]
            thay_xong = False
            while True:
                try:
                    d = hang.get(timeout=1.0)
                except queue.Empty:
                    d = ""
                bay = time.time()
                if d is None:
                    break
                if d:
                    cuoi = bay
                    if d.startswith("§DANG"):                    # dòng máy của _BS_CHAY: mã mục sắp sửa
                        td["ma_sap"] = d[len("§DANG"):].strip()
                        continue
                    _bs_doc_dong(d, td, ten_ma, thu_tu, bay)     # T1-07 vòng 3: ghi cả mục đã xét xong (bs_muc_chan_gui)
                    if d == "XONG":
                        thay_xong = True
                    if not d.startswith("… "):              # nhịp tim không chiếm chỗ nhật ký hiện trên giao diện
                        BS["log"].append(d)
                if BS.get("huy"):
                    ly_do = "người dùng bấm huỷ"
                elif bay - BS["bat_dau"] > tran:
                    ly_do = f"quá trần {_thoi_luong(tran)} cho lượt sửa này"
                elif td.get("dang") and bay - td.get("dang_luc", bay) > BS_TRAN_MUC.get(td.get("dang_ma"), BS_TRAN_MUC_MAC):
                    ly_do = f"«{td['dang']}» chạy quá {_thoi_luong(BS_TRAN_MUC.get(td.get('dang_ma'), BS_TRAN_MUC_MAC))} (tiến trình cài đứng)"
                elif bay - cuoi > BS_IM_TOI_DA:
                    ly_do = f"tiến trình sửa không phản hồi {_thoi_luong(BS_IM_TOI_DA)}"
                elif p.poll() is not None and bay - cuoi > 5:
                    break                                   # bác sĩ đã thoát; tiến trình cháu (nếu có) còn giữ ống → dọn ở dưới
                if ly_do:
                    break
            if ly_do:
                _giet_cay_proc(p, job); job = None
                ghi(f"✗ Đã dừng tự sửa: {ly_do}. Mục chưa xong sẽ được kiểm lại; bấm «Tự sửa máy» để thử lại"
                    + (" (thư viện đã tải được giữ trong bộ nhớ đệm, lần sau nhanh hơn)." if "huỷ" not in ly_do else "."))
            try:
                rc = p.wait(timeout=15)
            except subprocess.TimeoutExpired:
                _giet_cay_proc(p, job); job = None
                rc = p.wait(timeout=15)
            if not ly_do and (rc != 0 or not thay_xong):
                ghi(f"✗ Tự sửa kết thúc bất thường (mã {rc}) — xem dòng lỗi ở trên; bấm «Tự sửa máy» để thử lại.")
            if job:                                         # bác sĩ đã xong: tiến trình cháu còn sót (giữ ống) → dọn
                _job_dong(job, giet=True); job = None
            elif not D.WIN and not ly_do:                   # T1-07 vòng 3 (macOS): cháu sót trong nhóm tiến trình riêng của lượt sửa → dọn
                try:
                    import signal
                    os.killpg(p.pid, signal.SIGKILL)
                except (ProcessLookupError, PermissionError, OSError):
                    pass                                    # nhóm đã trống — bình thường
            BS["ket_qua"] = "huy" if "huỷ" in ly_do else ("dung" if ly_do else ("xong" if rc == 0 and thay_xong else "loi"))
        except Exception as e:
            BS["ket_qua"] = "loi"
            ghi(f"✗ Không chạy được tự sửa: {type(e).__name__}: {e}")
            if p is not None and p.poll() is None:
                _giet_cay_proc(p, job); job = None
        finally:
            _job_dong(job)
            BS["dang_sua"] = False
            BS["huy"] = False
            D._CACHE.pop("bq", None)
            bs_kiem(ep=True)
    threading.Thread(target=lam, daemon=True).start()
    return True


# 1.2.23 (A-17/B-28): bộ lọc SINH từ DUOI_* (thường + HOA) và truyền vào hộp chọn dưới dạng JSON — bản cũ gõ tay, nối hai chuỗi liền
# kề thiếu dấu cách ("*.GIF" "*.mp3" → "*.GIF*.mp3") và thiếu đuôi Studio vẫn nhận (.cube, .ttf, .aif, .tsv, .vtt, .bmp…).
# 1.2.23 (T1-19): hộp chọn lỗi (thiếu tkinter/Tk) KHÔNG còn trả danh sách rỗng im lặng — in "LOI_HOP_CHON …" và thoát mã 3.
CHON_TEP = r'''
import json, sys
try:
    import tkinter as tk
    from tkinter import filedialog
except Exception as e:
    print("LOI_HOP_CHON " + json.dumps(f"Python của máy không có thư viện hộp thoại (tkinter): {type(e).__name__}: {e}"), flush=True)
    sys.exit(3)
cau = json.loads(sys.argv[1])
r = None
try:
    r = tk.Tk(); r.withdraw(); r.attributes("-topmost", 1); r.update()
    if sys.platform == "darwin":             # đưa ứng dụng hộp chọn lên trước (hộp chọn macOS hay mở sau cửa sổ trình duyệt)
        try:
            r.lift(); r.focus_force()
        except Exception:
            pass
    if cau.get("thu_muc"):
        x = filedialog.askdirectory(parent=r, title=cau["tieu_de"], mustexist=True)
        p = [x] if x else []
    else:
        ft = [(t, m) for t, m in cau["loc"]] + [("Tất cả", "*.*")]
        if cau.get("nhieu"):
            p = list(filedialog.askopenfilenames(parent=r, title=cau["tieu_de"], filetypes=ft))
        else:
            x = filedialog.askopenfilename(parent=r, title=cau["tieu_de"], filetypes=ft)
            p = [x] if x else []
    print("CHON " + json.dumps(p), flush=True)
except Exception as e:
    print("LOI_HOP_CHON " + json.dumps(f"không mở được hộp thoại của máy (Tk): {type(e).__name__}: {e}"), flush=True)
    sys.exit(3)
finally:
    if r is not None:
        r.destroy()
'''
DUOI_AUDIO = (".mp3", ".wav", ".m4a", ".aac", ".ogg")
KHOA_CHON_TEP = threading.Lock()
CHON = {"proc": None, "luc": 0.0, "huy": False}       # 1.2.23 (T1-19): hộp chọn đang mở (để báo + huỷ)
CHON_TOI_DA = 900
HOP_CHON_HONG = {"ma": "khong_co_hop_chon"}          # 1.2.23 (B-06): mã máy đọc khi hộp chọn của máy hỏng → app.js lùi về <input type=file>


def _mau_loc(duoi):
    """(".mp4", ".mov") → "*.mp4 *.mov *.MP4 *.MOV" — Tk trên macOS/Linux phân biệt hoa thường"""
    ds = list(dict.fromkeys(str(d).lower() for d in duoi))
    return " ".join([f"*{d}" for d in ds] + [f"*{d.upper()}" for d in ds])


def cau_hinh_chon(loai):
    """loai → {tieu_de, loc: [(tên, mẫu)], nhieu, thu_muc} — bộ lọc sinh từ DUOI_* (A-17/B-28)"""
    if loai == "thu-muc":
        return {"tieu_de": "Chọn thư mục tư liệu để Claude đọc", "loc": [], "nhieu": False, "thu_muc": True}
    if loai == "audio":
        return {"tieu_de": "Chọn giọng mẫu (.mp3)", "loc": [("Âm thanh", _mau_loc(DUOI_AUDIO))], "nhieu": False}
    if loai == "mau":
        return {"tieu_de": "Chọn VIDEO MẪU để copy phong cách edit", "loc": [("Video mẫu", _mau_loc(DUOI_VIDEO))], "nhieu": False}
    if loai == "lut":                                     # 1.2.24: Màu kênh — LUT của khách
        return {"tieu_de": "Chọn LUT màu của kênh (.cube / .3dl)", "loc": [("LUT màu", _mau_loc(DUOI_LUT))], "nhieu": False}
    if loai == "tu-lieu":                                 # 1.3.0: trình chỉnh sửa — ảnh / video / âm thanh của khách
        return {"tieu_de": "Thêm ảnh, video hoặc âm thanh vào video đang sửa",
                "loc": [("Ảnh, video, âm thanh", _mau_loc(DUOI_VIDEO + DUOI_ANH + DUOI_AM)), ("Video", _mau_loc(DUOI_VIDEO)), ("Ảnh", _mau_loc(DUOI_ANH)),
                        ("Âm thanh", _mau_loc(DUOI_AM))], "nhieu": True}
    if loai == "anh":                                     # 1.4.2: ảnh (logo hồ sơ, ảnh Đạo diễn)
        return {"tieu_de": "Chọn ảnh", "loc": [("Ảnh", _mau_loc(DUOI_ANH))], "nhieu": False}
    if loai == "font":
        return {"tieu_de": "Chọn tệp font (.ttf / .otf)", "loc": [("Font", _mau_loc(DUOI_FONT))], "nhieu": True}
    if loai == "tat-ca":
        return {"tieu_de": "Chọn video, ảnh, âm thanh hoặc file kịch bản",
                "loc": [("Video, ảnh, âm thanh, kịch bản", _mau_loc(DUOI_NHAN)), ("Video", _mau_loc(DUOI_VIDEO)), ("Ảnh", _mau_loc(DUOI_ANH)),
                        ("Âm thanh", _mau_loc(DUOI_AM)), ("Kịch bản / tài liệu", _mau_loc(DUOI_TL)), ("LUT màu", _mau_loc(DUOI_LUT)),
                        ("Font", _mau_loc(DUOI_FONT))], "nhieu": True}
    return {"tieu_de": "Chọn video quay thô", "loc": [("Video", _mau_loc(DUOI_VIDEO))], "nhieu": True}


def chon_huy():
    """POST /api/chon-tep/huy — đóng hộp chọn đang mở (khách không thấy nó: nằm sau cửa sổ, màn hình khác…)"""
    p = CHON.get("proc")
    if not p or p.poll() is not None:
        return False
    CHON["huy"] = True
    try:
        p.kill()
    except Exception as e:
        print(f"không đóng được hộp chọn: {e}", flush=True)
    return True


def chon_tep(loai="video"):
    if not KHOA_CHON_TEP.acquire(blocking=False):
        raise LoiTraVe(409, "Hộp chọn tệp đang mở. Chọn xong hoặc đóng hộp đó rồi bấm lại.")
    try:
        return _chon_tep(loai)
    finally:
        KHOA_CHON_TEP.release()


def _chon_tep(loai="video"):
    """Hộp chọn file của hệ điều hành → đường dẫn thật, không chép file nặng vào Studio.
    1.2.23 (T1-19): người dùng bấm Huỷ trong hộp / huỷ từ Studio → []; hộp chọn LỖI (thiếu tkinter, Tk hỏng, tiến trình
    chết, kết quả hỏng…) → LoiTraVe 503 {"loi": lý do, "ma": "khong_co_hop_chon"} (B-06: app.js mở hộp chọn của trình duyệt); đang có một hộp mở → 409; mở quá 15 phút → đóng và báo 504."""
    p0 = CHON.get("proc")
    if p0 is not None and p0.poll() is None:
        raise LoiTraVe(409, "Hộp chọn tệp của máy đang mở (có thể nằm SAU cửa sổ Studio — xem thanh tác vụ / Dock). "
                            "Chọn xong hoặc đóng hộp đó rồi bấm lại.")
    kw = dict(stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1"),
              creationflags=0x08000000 if os.name == "nt" else 0)
    try:
        p = subprocess.Popen([sys.executable, "-c", CHON_TEP, json.dumps(cau_hinh_chon(loai), ensure_ascii=False)], **kw)
    except OSError as e:
        raise LoiTraVe(503, f"Không mở được hộp chọn tệp của máy ({type(e).__name__}: {e}) — kéo thả tệp vào ô chat hoặc dùng hộp chọn của trình duyệt.",
                       HOP_CHON_HONG)
    CHON.update(proc=p, luc=time.time(), huy=False)
    try:
        out, err = p.communicate(timeout=CHON_TOI_DA)
    except subprocess.TimeoutExpired:
        p.kill()
        p.communicate()
        raise LoiTraVe(504, f"Hộp chọn tệp mở quá {CHON_TOI_DA // 60} phút mà chưa chọn — Studio đã đóng hộp đó. Bấm lại để chọn.")
    finally:
        CHON["proc"] = None
    if CHON.get("huy"):
        return []
    out = out.decode("utf-8", "replace")
    m = re.search(r"^CHON (.+)$", out, re.M)
    if p.returncode != 0 or not m:
        ml = re.search(r"^LOI_HOP_CHON (.+)$", out, re.M)
        try:
            ly = json.loads(ml.group(1)) if ml else ""
        except ValueError:
            ly = ml.group(1)
        ly = ly or ((err.decode("utf-8", "replace").strip().splitlines() or [f"mã thoát {p.returncode}"])[-1])[:300]
        print(f"hộp chọn tệp lỗi ({loai}): {ly}", flush=True)
        raise LoiTraVe(503, f"Hộp chọn tệp của máy không mở được: {ly}. Kéo thả tệp vào ô chat hoặc dùng hộp chọn của trình duyệt.",
                       HOP_CHON_HONG)
    try:
        ds = json.loads(m.group(1))
        if not isinstance(ds, list) or any(not isinstance(x, str) for x in ds):
            raise ValueError("cần một danh sách đường dẫn")
        ds = [x for x in ds if x]
    except (ValueError, TypeError) as e:
        raise LoiTraVe(503, f"Hộp chọn tệp trả kết quả hỏng ({e}) — chọn lại, kéo thả tệp vào ô chat hoặc dùng hộp chọn của trình duyệt.",
                       HOP_CHON_HONG)
    if loai == "thu-muc":
        return [os.path.normpath(x) for x in ds if os.path.isdir(x)]
    # 1.4.2 (L02-1): lọc đuôi THEO ĐÚNG LOẠI hộp chọn (trước: mọi loại ngoài audio/tat-ca đều lọc theo đuôi VIDEO → «Chọn LUT…» không
    # thấy .cube, «Nhập tệp» của trình chỉnh sửa / tab ảnh Đạo diễn mất ảnh và âm thanh, không báo gì)
    duoi = {"audio": DUOI_AUDIO, "tat-ca": DUOI_NHAN, "lut": DUOI_LUT, "tu-lieu": DUOI_VIDEO + DUOI_ANH + DUOI_AM,
            "anh": DUOI_ANH, "font": DUOI_FONT}.get(loai, DUOI_VIDEO)
    return [os.path.normpath(x) for x in ds if os.path.isfile(x) and x.lower().endswith(duoi)]


class LoiTraVe(Exception):
    """1.2.23: lỗi đã biết rõ, trả về giao diện đúng mã HTTP + câu tiếng Việt (vd 504 hết giờ chờ máy chủ ngoài, 507 ổ đầy).
    them = trường máy đọc gửi kèm trong JSON lỗi (vd {"ma": "khong_co_hop_chon"} — B-06)."""
    def __init__(self, ma, chu, them=None):
        super().__init__(chu)
        self.ma, self.chu, self.them = ma, chu, dict(them or {})


_TEN_VIEC = (("/api/chan-doan", "xuất gói chẩn đoán"), ("/api/kich-hoat", "kích hoạt bản quyền"), ("/api/tai-len", "nhận tệp tải lên"),
             ("/api/giong", "dùng Giọng nói AI"), ("/api/cap-nhat", "cập nhật Studio"), ("/api/chon-tep", "mở hộp chọn tệp"),
             ("/api/bac-si", "kiểm/sửa máy"), ("/api/don-rac", "dọn rác"), ("/api/may", "đo máy"), ("/api/tai-mau", "tải video mẫu"),
             ("/api/capcut", "xuất CapCut"), ("/api/tong-quan", "đọc trạng thái Studio"), ("/api/cai-dat", "lưu cài đặt"),
             ("/api/bao-loi", "báo lỗi tự động"))


def _ten_viec(lenh, p):
    """đường API → việc người dùng đang làm (cho câu báo lỗi)"""
    if re.fullmatch(r"/api/viec/[a-z0-9-]+/gui", p or ""):
        return "gửi tin cho Claude"
    if re.match(r"/api/(ho-so|viec)", p or ""):
        return "lưu hồ sơ / việc" if lenh == "POST" else "đọc hồ sơ / việc"
    return next((t for k, t in _TEN_VIEC if (p or "").startswith(k)), f"xử lý yêu cầu {p}")


def _la_o_day(e):
    """ngoại lệ là "ổ đầy" (ENOSPC / Windows ERROR_DISK_FULL 112, ERROR_HANDLE_DISK_FULL 39)"""
    import errno
    return isinstance(e, OSError) and (e.errno == errno.ENOSPC or getattr(e, "winerror", None) in (112, 39))


BIEN_O_GB = 3.0      # 1.2.23 (T1-18): chỗ trống phải CÒN LẠI sau khi nhận một tệp — để ffmpeg của việc đang dựng không gặp "No space left"


def _thieu_cho(thu, can_byte):
    """đủ chỗ cho can_byte + BIEN_O_GB trong ổ chứa thu → None; thiếu → câu báo có con số (route trả 507)"""
    try:
        trong = shutil.disk_usage(thu).free
    except OSError:
        return None                                   # không đo được → để thao tác ghi tự báo nếu đầy
    if trong >= can_byte + BIEN_O_GB * 1e9:
        return None
    co = f"{can_byte / 1e9:.1f} GB" if can_byte >= 1e8 else f"{max(1, round(can_byte / 1e6))} MB"
    return (f"Ổ chứa dữ liệu Studio chỉ còn {trong / 1e9:.1f} GB trống — tệp này {co}, cần chừa thêm {BIEN_O_GB:g} GB "
            "cho các video đang dựng. Chưa nhận tệp. Cách khác: bấm nút «+» để chọn tệp (Studio dùng thẳng tệp gốc, không chép), "
            "hoặc «Dọn rác» / xoá bớt dự án cũ rồi thử lại.")


def _mo_ta_loi(e, viec):
    """ngoại lệ chưa ai bắt → (mã HTTP, câu tiếng Việt kèm mã lỗi ngắn để tra server.log)"""
    ma = time.strftime("%H%M%S") + "-" + os.urandom(2).hex()
    if isinstance(e, subprocess.TimeoutExpired):
        return 504, (f"Studio chờ quá {int(e.timeout or 0)} giây khi {viec} (mạng chậm, proxy chặn hoặc máy chủ không trả lời) — "
                     f"thử lại sau ít phút. Mã lỗi {ma}.")
    if _la_o_day(e):
        return 507, (f"Ổ đĩa đầy khi {viec} — xoá bớt tệp/dự án cũ hoặc dùng «Dọn rác» trong Cài đặt rồi thử lại. Mã lỗi {ma}.")
    if isinstance(e, PermissionError):
        return 500, (f"Không có quyền đọc/ghi tệp khi {viec}: {e.filename or ''} — tệp đang mở ở chương trình khác (Excel, trình phát…) "
                     f"hoặc bị phần mềm diệt virus khoá; đóng chương trình đó rồi thử lại. Mã lỗi {ma}.")
    if isinstance(e, OSError):
        return 500, f"Lỗi đọc/ghi tệp khi {viec}: {e.strerror or e} {e.filename or ''} — thử lại; lặp lại thì «Xuất gói chẩn đoán» gửi người bán. Mã lỗi {ma}."
    return 500, (f"Studio gặp lỗi khi {viec} ({type(e).__name__}: {str(e)[:200]}) — đã ghi vào nhật ký; lặp lại thì bấm «Xuất gói chẩn đoán» "
                 f"gửi người bán. Mã lỗi {ma}.")


def _giong_json(out, mac):
    try:
        return json.loads((out or "").strip().splitlines()[-1])
    except Exception:
        return mac


# 1.2.23 (T2-09): giong_noi.py in lỗi kèm `loai` (het_luot | khoa_sai | ban | mang | cho | viec_hong | dang_chay | dau_vao | loi_may),
# `ma_http`, `mo_lai` ("HH:MM dd/mm"), `mo_lai_luc`, `ma_viec` — route giữ NGUYÊN các trường đó cho giao diện / AI, chỉ thêm câu đầu rõ
# và hai cờ máy đọc: loi_studio (False = không phải lỗi của Studio — không báo nhà sản xuất), thu_lai (có nên thử lại không).
GN_LOAI_KHONG_PHAI_LOI = {"het_luot", "khoa_sai", "ban", "mang", "cho", "dang_chay", "dau_vao"}
GN_LOAI_THU_LAI = {"ban", "mang", "cho", "dang_chay"}


def _giong_ket_qua_loi(kq):
    """kết quả lỗi của giong_noi → thêm câu đầu theo loai + loi_studio / thu_lai; không đổi loai/mo_lai/ma_viec/ma_http"""
    if not isinstance(kq, dict) or kq.get("ok"):
        return kq
    loai, mo = str(kq.get("loai") or ""), str(kq.get("mo_lai") or "").strip()
    goc = str(kq.get("loi") or "").strip()
    dau = {"het_luot": "Hết lượt Giọng nói AI" + (f" — mở lại lúc {mo}" if mo else " — chờ tới kỳ lượt mới hoặc nạp thêm lượt")
                       + ". Không phải lỗi Studio; đừng thử lại trước giờ đó.",
           "khoa_sai": "Khoá Giọng nói AI không đúng hoặc đã bị khoá — nhập lại khoá ở hộp Giọng nói AI.",
           "ban": "Máy chủ giọng nói đang bận / giới hạn tốc độ — thử lại " + (f"lúc {mo}." if mo else "sau ít phút."),
           "mang": "Không nối được máy chủ giọng nói (mạng / proxy) — kiểm tra mạng rồi thử lại."}.get(loai)
    if dau and dau.split(" — ")[0] not in goc:
        kq["loi"] = f"{dau} {goc}".strip()
    if loai:
        kq.setdefault("loi_studio", loai not in GN_LOAI_KHONG_PHAI_LOI)
        kq.setdefault("thu_lai", loai in GN_LOAI_THU_LAI)
    return kq


def _chay_giong(*args, toi_da, viec, nhap=None):
    """1.2.23 (A-07): mọi lệnh giong_noi.py của route đi qua đây — hết giờ chờ thì báo 504 bằng câu rõ, không để request nổ
    (bản cũ: TimeoutExpired lọt khỏi do_GET/do_POST → giao diện chỉ thấy «Failed to fetch»)"""
    try:
        return D.chay_script("giong_noi.py", *args, toi_da=toi_da, nhap=nhap)
    except subprocess.TimeoutExpired:
        raise LoiTraVe(504, f"Máy chủ giọng nói không trả lời trong {int(toi_da)} giây khi {viec} — mạng chậm, proxy chặn hoặc máy chủ đang bận. "
                            "Thử lại sau ít phút.", {"loai": "mang", "thu_lai": True, "loi_studio": False})


GIONG_KY_TU_MOT_LAN = 120000      # chặn thân request vô lý (≈ 2 giờ đọc); quá thì TỪ CHỐI kèm con số, không cắt im lặng


# trần nội bộ của scripts/giong_noi.py 1.2.23 (đối chiếu khi sửa giong_noi): POST_TOI_DA 60 s (clone + cỡ mẫu/100000 s), _cho_xong
# chờ W = max(180, min(900, 120 + ký_tự/40·3)) — vòng cuối bắt đầu ngay trước mốc W còn ngủ 3 s + hỏi trạng thái ≤ 20 s, TAI_TOI_DA 240 s,
# _sua_dinh_dang ffmpeg ≤ 120 s; một lần: hỏi lượt ≤ 15 s, ghép ffmpeg ≤ 600 s (nhiều đoạn), chuẩn hoá mẫu clone ≤ 60 + 120 + 120 s.
# T2-09 (đã đối chiếu giong_noi 1.2.23): POST /tts|/clone POST_TOI_DA = 60 s (+ cỡ mẫu/100000 s), _kiem_luot hỏi /quota MỘT lần ≤ 15 s
# trước khi gửi đoạn mới (GN_HOI_LUOT) — hết lượt thì giong_noi dừng ngay, không gửi gì.
GN_GUI, GN_NHIP_CUOI, GN_TAI, GN_SUA_DD, GN_GHEP, GN_CHUAN_MAU, GN_HOI_LUOT = 60, 23, 240, 120, 600, 300, 15
GN_BIEN_DOAN, GN_BIEN_CHUNG = 30, 120          # khởi động Python + đọc/ghi bản ghi việc + ffmpeg chậm trên máy yếu


def _giong_gioi_han(doan, mau_byte=None):
    """trần chờ (giây) cho cả lượt tạo giọng — LỚN HƠN tổng trần nội bộ thật của giong_noi.py (mỗi đoạn: gửi + chờ W + nhịp hỏi cuối +
    tải + sửa định dạng; một lần: hỏi lượt, ghép, và với clone: chuẩn hoá mẫu + gửi mẫu cỡ mau_byte mỗi đoạn).
    mau_byte = None → tạo giọng thường; số → clone với mẫu (sau chuẩn hoá) cỡ đó.
    Vòng 2 (kiểm đối nghịch): bản trước thiếu ~69 s/3 đoạn (sửa định dạng 120 chỉ tính 60, quên nhịp hỏi cuối) và thiếu cả gửi mẫu
    clone → route giết giong_noi giữa chừng sau khi các đoạn đầu đã trừ lượt."""
    t = float(GN_BIEN_CHUNG + GN_HOI_LUOT)
    clone = mau_byte is not None
    if clone:
        t += GN_CHUAN_MAU
    for d in doan:
        cho = max(180.0, min(900.0, 120.0 + len(d) / 40.0 * 3.0))
        gui = GN_GUI + (int(mau_byte) // 100000 if clone else 0)
        t += gui + cho + GN_NHIP_CUOI + GN_TAI + GN_SUA_DD + GN_BIEN_DOAN
    return int(t + (GN_GHEP if len(doan) > 1 else 0))


def _giong_mau_byte(mau):
    """cỡ (byte) mẫu giọng sẽ gửi — dùng để tính trần chờ clone. Có ffmpeg: mẫu được chuẩn hoá thành mp3 mono 128 kb/s ≤ 60 s (≈ 1 MB) —
    lấy số lớn hơn giữa cỡ tệp gốc và 1,1 MB cho chắc; không có ffmpeg: gửi nguyên tệp (giong_noi chặn > 25 MB)."""
    try:
        co = os.path.getsize(mau)
    except (OSError, TypeError, ValueError):
        co = 0
    return min(max(co, 1_100_000), 25 * 1024 * 1024)


def _giong_tep(ten):
    """tệp ra cho một lần tạo giọng. 1.2.23 (B-02): thêm phần ngẫu nhiên — hai yêu cầu cùng lời trong cùng giây (hai tab, AI gọi song song)
    không còn ghi đè một tệp; tên chuẩn NFC (macOS gửi NFD thì dấu không bị lọc mất)."""
    d = os.path.join(D.DATA, "giong")
    os.makedirs(d, exist_ok=True)
    s = re.sub(r"[^0-9A-Za-zÀ-ỹ ]+", "", unicodedata.normalize("NFC", str(ten))).strip().replace(" ", "-")[:40] or "giong"
    while True:
        p = os.path.join(d, f"{s}-{time.strftime('%H%M%S')}-{os.urandom(3).hex()}.mp3")
        if not os.path.exists(p):
            return p


def _giong_dem_doan(GN, doan, loai, dau):
    """1.2.23 (A-06 vòng 3): đếm đoạn theo bản ghi việc của giong_noi (cùng khoá việc giong_noi dùng) → (mới, treo, đã có).
    Đoạn đã có mã việc / đã tải mp3 KHÔNG trừ lượt lại; đoạn 'treo' (đã gửi, mất trả lời) gửi lại cùng mã chống trùng — cũng không tính.
    Không đọc được bản ghi → None (route không tự chặn, để giong_noi._kiem_luot quyết)."""
    try:
        khoa = GN.khoa_hien(None)
        tt = [GN._trang_thai_doan(GN._khoa_viec(khoa, loai, dau, d)) for d in doan]
        return tt.count("moi"), tt.count("treo"), len(tt) - tt.count("moi") - tt.count("treo")
    except Exception as e:
        _nk(f"giọng nói: không đọc được bản ghi việc ({type(e).__name__}: {e}) — để giong_noi tự đối chiếu lượt")
        return None


def _tep_nghe_thu(nho, idx, ten):
    """1.2.23 (B-26): mẫu nghe thử do máy tạo khoá theo số thứ tự + TÊN giọng — danh sách giọng phía máy chủ đổi thứ tự thì không phát
    nhầm giọng cũ. Không có tên (giao diện cũ) → tệp cũ giong-<idx>.mp3. Tệp cũ không có tên thì KHÔNG dùng cho yêu cầu có tên
    (không biết là giọng nào)."""
    import hashlib
    ten = unicodedata.normalize("NFC", str(ten or "")).strip()
    if not ten:
        return os.path.join(nho, f"giong-{idx}.mp3")
    return os.path.join(nho, f"giong-{idx}-{hashlib.sha1(ten.encode('utf-8')).hexdigest()[:10]}.mp3")


def ping():
    """GET /api/ping — {app, luc, ma_data, ban}. Lỗi đọc phiên bản / mã dữ liệu không được làm ping hỏng (mo.py dùng ping để biết Studio sống)."""
    kq = {"app": "studio-edit-video", "luc": time.time()}
    for k, f in (("ma_data", D.ma_data), ("ban", D.phien_ban)):
        try:
            kq[k] = f()
        except Exception as e:
            _nk(f"ping: không lấy được {k} ({type(e).__name__}: {e})")
    if "ban" in kq:
        # 1.2.23 (T2-16): D.phien_ban() = VERSION lúc máy chủ NẠP (mã đang chạy trong RAM), không đọc lại đĩa — mo.py / bộ cài so với
        # VERSION trên đĩa: khác = vừa chép bản mới dưới máy chủ cũ → tắt rồi bật lại. `phien_ban` cùng giá trị (tên như he_thong).
        kq["phien_ban"] = kq["ban"]
    return kq


def tao_giong(b):
    """POST /api/giong/tao — 1.2.23 (A-06): KHÔNG cắt lời. Lời dài → giong_noi.py tự chia theo câu (mỗi đoạn ≤ GIOI_HAN ký tự, một lượt)
    và nối thành một tệp; route đếm trước số đoạn, đối chiếu lượt còn lại (nhiều đoạn) và từ chối kèm con số khi không đủ.
    Lời đọc gửi qua tệp UTF-8 (--tep-loi): dòng lệnh Windows giới hạn ~32 nghìn ký tự, lời dài/ngoặc kép không vỡ.
    b.uoc_tinh = true → chỉ trả số đoạn / số lượt sẽ dùng / lượt còn, không tạo."""
    import tempfile
    import giong_noi as GN
    text = unicodedata.normalize("NFC", str(b.get("text") or "")).strip()
    if not text:
        raise ValueError("chưa nhập lời đọc")
    if len(text) > GIONG_KY_TU_MOT_LAN:
        raise ValueError(f"Lời đọc dài {len(text)} ký tự — vượt mức một lần tạo ({GIONG_KY_TU_MOT_LAN} ký tự). "
                         "Chia kịch bản thành vài phần rồi tạo từng phần.")
    doan = GN.chia_loi(text)
    so_doan = len(doan)
    clone = bool(str(b.get("clone") or "") and b.get("mau"))
    voice = str(b.get("voice") or "0")
    if not clone and not re.fullmatch(r"\d{1,4}", voice):
        raise ValueError("giọng không hợp lệ")
    # 1.2.23 (A-06 vòng 3): số lượt SẼ trừ = số đoạn CHƯA gửi bao giờ (theo bản ghi việc của giong_noi) — bản trước đòi đủ lượt cho
    # MỌI đoạn nên khách hết giờ chờ (lượt đã trừ, giong_noi giữ việc) bấm tạo lại bị chặn «chỉ còn 0 lượt» dù không tốn thêm lượt nào.
    # Clone: khoá việc theo mẫu SAU chuẩn hoá (ffmpeg trong giong_noi) — route không tính trước được → không tự chặn, giong_noi
    # (_kiem_luot) đối chiếu đúng số đoạn mới trước khi gửi và trả câu het_luot «chưa gửi gì, chưa trừ lượt».
    dem = None if clone else _giong_dem_doan(GN, doan, "tao", int(voice))
    moi, treo, da_co = dem if dem else (so_doan, 0, 0)
    con, quota = None, {}
    if moi > 0 and (so_doan > 1 or b.get("uoc_tinh")):
        try:
            rc, out = D.chay_script("giong_noi.py", "trang-thai", toi_da=40)
            quota = (_giong_json(out, {}) or {}).get("quota") or {}
            quota = quota if isinstance(quota, dict) else {}
            con = quota.get("con")
        except subprocess.TimeoutExpired:
            con = None                                            # không hỏi được lượt → vẫn tạo; giong_noi báo rõ nếu hết lượt giữa chừng
    uoc = {"so_doan": so_doan, "so_luot": moi, "so_ky_tu": len(text), "con": con, "ky_tu_moi_doan": GN.GIOI_HAN,
           "doan_da_co": da_co, "doan_cho_lai": treo, "so_luot_chinh_xac": dem is not None}
    if b.get("uoc_tinh"):
        return dict(uoc, ok=True)
    try:
        con_so = int(con) if con is not None else None
    except (TypeError, ValueError):
        con_so = None
    if dem is not None and con_so is not None and con_so < moi:
        cu = (f" ({da_co + treo} đoạn đã gửi ở lần trước được giữ, không trừ lại)" if da_co + treo else "")
        mo = quota.get("mo_lai")                                  # 1.2.23 (T2-09): giờ mở lại lượt (máy chủ cho biết) + loai máy đọc
        return _giong_ket_qua_loi(dict(
            uoc, ok=False, loai="het_luot", ma_http=None, mo_lai=mo, mo_lai_luc=quota.get("mo_lai_luc"), ma_viec=None,
            loi=f"Lời đọc dài {len(text)} ký tự cần {moi} lượt cho {moi} đoạn chưa gửi (mỗi lượt tối đa "
                f"{GN.GIOI_HAN} ký tự){cu}, khoá giọng nói chỉ còn {con_so} lượt — lần này chưa gửi gì, chưa trừ "
                "lượt. Nạp thêm lượt" + (f", chờ tới {mo}" if mo else "") + " hoặc rút ngắn lời."))
    ra = _giong_tep(b.get("ten") or text[:40])
    fd, tep_loi = tempfile.mkstemp(prefix="loi-", suffix=".txt", dir=os.path.dirname(ra))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        if clone:
            gioi_han = _giong_gioi_han(doan, _giong_mau_byte(str(b.get("mau"))))
            rc, out = _chay_giong("clone", "--tep-loi", tep_loi, "--mau", str(b.get("mau")), "--ra", ra, toi_da=gioi_han,
                                  viec=f"tạo giọng nhân bản ({so_doan} đoạn)")
        else:
            gioi_han = _giong_gioi_han(doan)
            rc, out = _chay_giong("tao", "--tep-loi", tep_loi, "--voice", voice, "--ra", ra, toi_da=gioi_han,
                                  viec=f"tạo giọng ({so_doan} đoạn)")
    finally:
        try:
            os.remove(tep_loi)
        except OSError:
            pass
    kq = _giong_json(out, None)
    if not isinstance(kq, dict):
        kq = {"ok": False, "loi": "giọng nói không trả kết quả: " + ((out or "").strip().splitlines() or ["(trống)"])[-1][:300]}
    kq.update(uoc)
    if kq.get("ok") and os.path.isfile(ra):
        kq["tep"] = ra
        if so_doan > 1:
            kq["chu"] = (f"Lời dài {len(text)} ký tự: đã tạo {so_doan} đoạn và nối thành một tệp"
                         + (f" ({moi} lượt mới, {da_co + treo} đoạn lấy lại từ lần trước không trừ lượt)." if dem and da_co + treo
                            else f" ({moi} lượt)." if dem else "."))
    elif kq.get("ok"):
        kq.update(ok=False, loi="giọng nói báo xong nhưng không thấy tệp mp3: " + ra)
    if not kq.get("ok") and kq.get("loai") == "cho" and kq.get("ma_viec"):
        kq["lay_lai"] = True              # 1.2.23 (C-14): giao diện hiện «Lấy lại» (POST /api/giong/lay-lai) — lượt đã trừ không mất
    return _giong_ket_qua_loi(kq)         # 1.2.23 (T2-09): giữ loai / mo_lai / ma_viec, thêm câu đầu + loi_studio / thu_lai


# 1.2.23 (C-14): giọng đã gửi (đã trừ lượt) mà hết giờ chờ máy chủ → giong_noi giữ bản ghi việc (mã việc). Hai route để LẤY VỀ theo mã
# việc, không POST /tts mới, không trừ lượt lần hai.
GN_MA_VIEC = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}")      # mã việc máy chủ trả; không cho bắt đầu bằng '-' (khỏi thành cờ CLI)


def _giong_tran_lay_lai():
    """trần chờ cho `giong_noi.py tai <mã>` — LỚN HƠN trần nội bộ: _cho_xong không có lời chờ 60 × 3 s = 180 s (+ nhịp hỏi cuối),
    tải ≤ TAI_TOI_DA, sửa định dạng ≤ 120 s, + khởi động / đọc bản ghi"""
    return int(GN_BIEN_CHUNG + 180 + GN_NHIP_CUOI + GN_TAI + GN_SUA_DD + GN_BIEN_DOAN)


def giong_viec_cho():
    """GET /api/giong/viec-cho → {ok, viec: [...], lay_duoc: [việc có mã việc], so}. Mỗi mục là MỘT ĐOẠN lời đã gửi máy chủ
    (giong_noi.viec_cho: ma_viec, loai, so_ky_tu, dau_loi, luc, da_tai). Không gọi mạng."""
    rc, out = _chay_giong("viec-cho", toi_da=40, viec="xem giọng đã gửi chưa lấy về")
    j = _giong_json(out, None)
    if isinstance(j, dict) and not j.get("ok", True):
        return dict(j, ok=False, viec=[], lay_duoc=[], so=0)
    if not isinstance(j, list):
        return {"ok": False, "viec": [], "lay_duoc": [], "so": 0,
                "loi": "giọng nói không trả danh sách việc chờ: " + ((out or "").strip().splitlines() or ["(trống)"])[-1][:300]}
    ds = [x for x in j if isinstance(x, dict)]
    lay = [x for x in ds if isinstance(x.get("ma_viec"), str) and GN_MA_VIEC.fullmatch(x["ma_viec"])]
    return {"ok": True, "viec": ds, "lay_duoc": lay, "so": len(lay)}


def giong_lay_lai(b):
    """POST /api/giong/lay-lai {ma_viec, ten?} → `giong_noi.py tai <mã> --ra <tệp mới>`: chờ việc đã gửi xong rồi tải về, so_luot 0.
    Lời NHIỀU đoạn: mỗi mã việc là một đoạn — muốn đủ cả lời thì bấm «Tạo giọng» lại đúng lời + giọng cũ (giong_noi tự lấy các đoạn
    đã gửi, chỉ trừ lượt đoạn chưa gửi)."""
    ma = str(b.get("ma_viec") or "").strip()
    if not GN_MA_VIEC.fullmatch(ma):
        raise ValueError("mã việc giọng nói không hợp lệ")
    ra = _giong_tep(b.get("ten") or f"lay lai {ma}")
    rc, out = _chay_giong("tai", ma, "--ra", ra, toi_da=_giong_tran_lay_lai(), viec=f"lấy lại giọng của việc {ma}")
    kq = _giong_json(out, None)
    if not isinstance(kq, dict):
        kq = {"ok": False, "loi": "giọng nói không trả kết quả: " + ((out or "").strip().splitlines() or ["(trống)"])[-1][:300]}
    kq.setdefault("ma_viec", ma)
    if kq.get("ok") and os.path.isfile(ra):
        kq.update(tep=ra, so_luot=0, chu=f"Đã lấy lại giọng của việc {ma} — không trừ lượt mới.")
    elif kq.get("ok"):
        kq.update(ok=False, loi="giọng nói báo xong nhưng không thấy tệp mp3: " + ra)
    else:
        kq["so_luot"] = 0                    # lấy lại không bao giờ gửi việc mới
    return kq


_DANG_NHAP = {"luc": 0.0}


def mo_dang_nhap_claude():
    """Mở MỘT cửa sổ đăng nhập Claude Code (chưa có thì cài trước) — Studio tự nhận sau ~15 giây.
    1.2.22: chạy `claude auth login` (đăng nhập xong tự thoát; không vào màn hỏi đáp nên không có câu "trust this folder"), chạy trong
    thư mục app; chặn bấm lặp 3 phút (trước: mỗi lần bấm mở thêm một cửa sổ); Mac mở đúng một cửa sổ Terminal; Linux tự mở terminal."""
    if time.time() - _DANG_NHAP["luc"] < 180:
        return {"ok": True, "co_san": True, "da_mo": True, "chu": "Cửa sổ đăng nhập Claude đang mở — làm xong trong cửa sổ đó, Studio tự nhận."}
    _DANG_NHAP["luc"] = time.time()
    exe = bac_si.tim_claude()
    loi = ("Đăng nhập Claude: trình duyệt sẽ mở — chọn đúng tài khoản Claude Pro/Max, bấm Authorize. Trình duyệt không mở thì chép link "
           "hiện ra dán vào trình duyệt, rồi dán mã trả về vào đây. Xong cửa sổ tự đóng.")
    if D.WIN:
        cd = f"Set-Location -LiteralPath '{D.SKILL.replace(chr(39), chr(39) * 2)}'; "
        if exe:
            lenh = f"{cd}Write-Host '{loi}' -ForegroundColor Cyan; & '{exe.replace(chr(39), chr(39) * 2)}' auth login; exit"
        else:
            lenh = (f"{cd}Write-Host 'Đang cài Claude Code (bộ cài chính thức của Anthropic)…' -ForegroundColor Cyan; "
                    "irm https://claude.ai/install.ps1 | iex; "
                    f"Write-Host '{loi}' -ForegroundColor Cyan; & \"$env:USERPROFILE\\.local\\bin\\claude.exe\" auth login; exit")
        subprocess.Popen(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command",
                          "[Console]::OutputEncoding=[Text.Encoding]::UTF8; " + lenh],
                         creationflags=subprocess.CREATE_NEW_CONSOLE)
        return {"ok": True, "co_san": bool(exe)}

    def q(s):
        return "'" + str(s).replace("'", "'\\''") + "'"
    sh_ = (f"cd {q(D.SKILL)}; echo {q(loi)}; "
           + (f"{q(exe)} auth login" if exe else "curl -fsSL https://claude.ai/install.sh | bash && ~/.local/bin/claude auth login")
           + "; echo; echo 'Xong — có thể đóng cửa sổ này.'")
    if sys.platform == "darwin":                 # một tệp .command + `open -a Terminal` = đúng MỘT cửa sổ (do script khi Terminal chưa mở ra 2)
        import tempfile
        p = os.path.join(tempfile.gettempdir(), "studio-dang-nhap-claude.command")
        with open(p, "w", encoding="utf-8") as f:
            f.write("#!/bin/bash\n" + sh_ + "\n")
        os.chmod(p, 0o755)
        subprocess.Popen(["open", "-a", "Terminal", p])
        return {"ok": True, "co_san": bool(exe)}
    for t in (["x-terminal-emulator", "-e"], ["gnome-terminal", "--"], ["konsole", "-e"], ["xfce4-terminal", "-x"], ["xterm", "-e"]):
        if shutil.which(t[0]):
            subprocess.Popen(t + ["bash", "-c", sh_ + "; read -p 'Enter để đóng'"], start_new_session=True)
            return {"ok": True, "co_san": bool(exe)}
    _DANG_NHAP["luc"] = 0.0
    return {"ok": False, "co_san": bool(exe),
            "chu": f"Mở Terminal và chạy:  {(exe or '~/.local/bin/claude')} auth login  → đăng nhập tài khoản Claude. Studio tự nhận sau ~15 giây."}


def kiem_ban_moi():
    """Hỏi máy chủ có bản mới không (chữ ký đã kiểm trong cap_nhat.py). Lưu vào bộ nhớ để giao diện hiện dòng báo."""
    try:
        rc, out = D.chay_script("cap_nhat.py", "kiem", toi_da=30)
    except subprocess.TimeoutExpired:
        rc, out = 124, "Không kiểm được bản mới (máy chủ không phản hồi trong 30 giây) — dùng tiếp bản " + D.phien_ban() + "."
    except Exception as e:
        rc, out = 1, f"Không kiểm được bản mới ({type(e).__name__}) — dùng tiếp bản {D.phien_ban()}."
    m = re.search(r"CÓ BẢN MỚI\s+([\d.]+)", out)
    kq = {"chu": out, "co_moi": bool(m), "ban": m.group(1) if m else ""}
    cd = D.cai_dat() or {}
    # 1.2.19 (Thêm 5): bản mới là BẮT BUỘC (khách phải lên bản mới mới dùng tiếp) — trừ khi cai-dat ghi cap_nhat_tuy_chon=true,
    # hoặc 1.2.21: người bán ghi `bat_buoc: false` trong phat-hanh.json/latest cho bản đó (cap_nhat.py in "BẮT BUỘC: 0")
    nguoi_ban_ep = not re.search(r"^BẮT BUỘC:\s*0\b", out, re.M)
    kq["bat_buoc"] = bool(m) and nguoi_ban_ep and not bool(cd.get("cap_nhat_tuy_chon"))
    try:
        hoan = float(cd.get("cn_hoan") or 0)                 # 1.2.21: lưu trong cai-dat.json (bản cũ chỉ RAM → mở lại là quên)
    except (TypeError, ValueError):
        hoan = 0
    if kq["bat_buoc"] and hoan > time.time():                # 1.2.19: cài bản mới hỏng ≥ 2 lần → tạm không ép 24 giờ (khách không bị khoá chết)
        kq["bat_buoc"] = False
        kq["chu"] += "\n(Cập nhật tự động chưa cài được trên máy này — tạm cho dùng tiếp tới " + time.strftime("%H:%M %d/%m", time.localtime(hoan)) + "; liên hệ người bán.)"
    D._CACHE["cn"] = (time.time(), kq)
    return kq


def tu_kiem_ban_moi():
    """Mở Studio là tự kiểm (sau 20 giây), rồi 6 giờ một lần. Chỉ BÁO — cài là do người dùng bấm, không cài ngầm.
    1.2.23 (T2-06): bản BẮT BUỘC → tự TẢI nền (chỉ tải, không cài) để lúc khoá gửi việc thì gói đã sẵn, cài chỉ còn vài giây."""
    time.sleep(20)
    while True:
        try:
            kq = kiem_ban_moi()
            if isinstance(kq, dict) and kq.get("co_moi") and kq.get("bat_buoc") and not cn_da_tai(kq.get("ban")):
                cn_bat_dau(cai=False, ly_do="bản bắt buộc — tải nền")
        except Exception as e:
            _nk(f"tự kiểm bản mới lỗi: {type(e).__name__}: {e}")
        time.sleep(6 * 3600)


# ---------------------------------------------------------------- 1.2.23 (T2-06/T2-07): cập nhật = TẢI nền rồi CÀI khi rảnh
# Bản cũ: route chạy `cap_nhat.py cai` đồng bộ (subprocess.run, trần tổng 30 phút): mạng 25 KB/s không bao giờ tải xong gói 50 MB, giao
# diện quay vòng câm (dòng «TẢI x/y MB» chỉ hiện khi xong), mỗi lần hỏng đếm cn_hong, hai tab bấm là hai lượt song song.
# Nay: MỘT lượt mỗi lúc trong Studio (CN + _KHOA_CN — tab thứ hai NHẬP vào lượt đang chạy, không khởi chạy lượt mới; cap_nhat.py còn khoá
# hệ điều hành riêng, mã 75). Bước 1 `cap_nhat.py tai` chạy nền bằng Popen, đọc từng dòng → he_thong.cap_nhat.tien_do; không trần tổng
# (cap_nhat.py tự canh đứng im + tải tiếp bằng Range), chỉ lưới an toàn CN_CHO_IM không một dòng nào. Bước 2 `cai` (vài giây vì gói đã
# đủ) chỉ khi Claude không chạy việc và Bác sĩ không sửa máy. Lỗi TẢI (mạng, máy chủ) không đếm cn_hong — bản bắt buộc chỉ khoá gửi việc
# khi gói đã tải đủ, nên tải hỏng không khoá ai; chỉ CÀI hỏng mới đếm. Mã 75 (lượt khác) không phải lỗi.
CN = {"dang": False, "buoc": "", "cai": False, "tien_do": "", "bat_dau": 0.0, "ket_qua": None, "tai_du": "", "ly_do": "",
      "xong": None}
_KHOA_CN = threading.Lock()
CN_DUNG = threading.Event()                      # tat_sach: dừng bước TẢI (phần đã tải được giữ; bước CÀI không bị cắt ngang)
CN_CHO_IM = 900                                  # giây không một dòng từ cap_nhat.py tai (nó tự in mỗi 10 s / mỗi lần thử lại) = kẹt thật
CN_CAI_TOI_DA = 1800                             # trần bước cài (gói đã tải đủ — thường vài giây; cap_nhat.py tự quay về khi bị ngắt, C-18)
CN_CHO_RANH_TOI_DA = 6 * 3600                    # chờ máy rảnh để cài — quá thì thôi, báo bấm lại (không chờ vô hạn)
CN_CHO_RANH_NHIP = 5.0
CN_TRA_LOI_TOI_DA = 29 * 60                      # route chờ lượt xong tối đa (app.js chờ 31 phút) — quá thì trả «đang cập nhật nền»
CN_MA_LUOT_KHAC = 75                             # cap_nhat.MA_DANG_BAN
CN_TRE_KHOI_DONG_LAI = 2.0                       # cài xong → đợi route kịp trả lời rồi mới tắt máy chủ để mở lại bản mới
SRV = {"srv": None}                              # máy chủ HTTP đang chạy (main) — luồng cập nhật cần để khởi động lại


def _cn_ten(ban):
    """tên tệp gói như cap_nhat._ten_an_toan"""
    return re.sub(r"[^0-9A-Za-z.]", "_", str(ban))[:40] or "x"


def cn_da_tai(ban):
    """gói của bản `ban` đã tải đủ chưa: lượt này đã in «ĐÃ TẢI ĐỦ <ban>», hoặc <DATA>/cap-nhat-tam/<ban>-<sha16>.zip còn trên đĩa
    (cap_nhat.py chỉ đổi .part → .zip khi đúng sha256)"""
    ban = str(ban or "").strip()
    if not ban:
        return False
    if CN.get("tai_du") == ban:
        return True
    goc = os.path.join(D.DATA, "cap-nhat-tam")
    try:
        mau = re.compile(re.escape(_cn_ten(ban)) + r"-[0-9A-Za-z_]{1,16}\.zip")
        return any(mau.fullmatch(f) and os.path.isfile(os.path.join(goc, f)) for f in os.listdir(goc))
    except OSError:
        return False


def _cn_dong(d):
    """một dòng của cap_nhat.py → tiến độ cho giao diện (mọi tab)"""
    d = (d or "").strip()
    if not d:
        return
    m = re.match(r"ĐÃ TẢI ĐỦ\s+(\S+)", d)
    if m:
        CN["tai_du"] = m.group(1)
        CN["tien_do"] = "Đã tải đủ gói bản mới."
        return
    if d.startswith(("TẢI ", "Mạng gián đoạn", "Máy chủ", "Gói bản mới đã tải đủ", "Tệp tải về", "ĐANG CÀI", "ĐANG CẬP NHẬT")):
        CN["tien_do"] = d[:300]


def _cn_ranh():
    try:
        return not DONG_CO.trang_thai().get("viec_chay") and not BS.get("dang_sua")
    except Exception:
        return False


def _cn_dem_hong(dem):
    """1.2.19/1.2.21: CÀI hỏng → đếm; 2 lần → tạm không ép bản bắt buộc 24 giờ. Thành công → về 0."""
    try:
        if dem:
            hong = int((D.cai_dat().get("cn_hong") or 0)) + 1
            moi = {"cn_hong": hong}
            if hong >= 2:
                moi["cn_hoan"] = time.time() + 24 * 3600
            D.luu_cai_dat(moi)
        else:
            D.luu_cai_dat({"cn_hong": 0, "cn_hoan": 0})
    except Exception as e:
        _nk(f"cập nhật: không ghi được số lần hỏng ({type(e).__name__}: {e})")


# ---- 1.2.23 (C-18, đợt 2): lần CÀI bị ngắt giữa lúc thay tệp (tắt máy, tiến trình bị giết ở trần CN_CAI_TOI_DA, cài hỏng mà
# cap_nhat.py chưa kịp tự quay về) để lại cờ SKILL/.dang-cap-nhat.json + bộ tệp nửa mới nửa cũ → toan_ven khoá Studio «file … đã bị
# sửa — cài lại từ link chính chủ», VERSION có thể đã là bản mới nên nút cập nhật không hiện. mo.py gỡ trước khi bật server (W4);
# server làm lại cùng bước khi được bật KHÔNG qua mo.py, và ngay sau bước `cai` hỏng trong luồng cập nhật.
CN_PHUC_HOI_TOI_DA = 300                         # giây — chép lại vài trăm tệp nhỏ (HDD + diệt virus giữ tệp vẫn dư); quá thì dừng, cờ còn → lần sau làm tiếp
PHUC_HOI_CN = {}                                 # lần gỡ gần nhất: {luc, nguon, ma, khoi_phuc, ok, chu} — he_thong.cap_nhat.phuc_hoi


def _co_cap_nhat_do():
    return os.path.join(D.SKILL, ".dang-cap-nhat.json")


def cn_phuc_hoi(nguon, lam_moi_bq=False):
    """còn cờ cập nhật dở → chạy `cap_nhat.py phuc-hoi` (trần CN_PHUC_HOI_TOI_DA, dừng cả cây khi quá). Không ném.
    → {} khi không có cờ; còn lại {co: True, ma, khoi_phuc (đã quay về bản trước), ok (gói đã nhất quán), luot_khac, chu}."""
    if not os.path.exists(_co_cap_nhat_do()):
        return {}
    _nk(f"cập nhật: thấy cờ cập nhật dở ({nguon}) → chạy cap_nhat.py phuc-hoi")
    try:
        rc, out = D.chay_script_dong("cap_nhat.py", "phuc-hoi", toi_da=CN_PHUC_HOI_TOI_DA)
    except Exception as e:
        rc, out = 127, f"không chạy được cap_nhat.py phuc-hoi: {type(e).__name__}: {e}"
    dong = [d.strip() for d in (out or "").splitlines()
            if d.strip() and not d.lstrip().startswith(("Traceback", "File \""))]
    khoi_phuc = rc == 0 and any(d.startswith("ĐÃ KHÔI PHỤC") for d in dong)
    kq = {"co": True, "ma": rc, "khoi_phuc": khoi_phuc, "ok": rc == 0 and not os.path.exists(_co_cap_nhat_do()),
          "luot_khac": rc == CN_MA_LUOT_KHAC, "luc": time.time(), "nguon": nguon}
    if rc == CN_MA_LUOT_KHAC:
        kq["chu"] = ("Một lượt cập nhật khác đang chạy trên máy này (đang giữ khoá) — chưa gỡ lần cập nhật dở; lượt đó xong thì đóng "
                     "rồi mở lại Studio.")
    elif khoi_phuc:
        kq["chu"] = ("Lần cập nhật Studio trước bị ngắt giữa chừng — Studio đã tự quay về bản trước ("
                     + next(d for d in dong if d.startswith("ĐÃ KHÔI PHỤC"))[len("ĐÃ KHÔI PHỤC"):].strip()
                     + " Hồ sơ, bài học, cấu hình giữ nguyên. Bấm «Cập nhật ngay» để cài lại bản mới.")
    elif rc == 0:
        kq["chu"] = ""                                    # cờ thừa (lần cài đã xong từ trước) — cap_nhat.py đã dọn
    else:
        loi = [d for d in dong if d.startswith("DỪNG")] or dong[-1:] or [f"mã thoát {rc}"]
        kq["chu"] = ("Lần cập nhật Studio trước bị ngắt giữa chừng và Studio chưa tự khôi phục được: " + loi[-1][:600]
                     + (f" (quá {CN_PHUC_HOI_TOI_DA} giây — cờ còn nên lần mở sau Studio làm tiếp)" if rc == 124 else "")
                     + " — đóng phần mềm diệt virus rồi đóng và mở lại Studio; vẫn không được thì cài lại từ link chính chủ "
                     "(hồ sơ, bài học, cấu hình giữ nguyên).")
        if bao_loi is not None and rc in (124, 127):     # các mã còn lại cap_nhat.py đã tự ghi báo lỗi
            try:
                bao_loi.ghi("cap_nhat", f"phuc-hoi ({nguon}) mã {rc}: {loi[-1][:300]}", buoc="server cn_phuc_hoi")
            except Exception:
                pass
    _nk(f"cập nhật: phuc-hoi ({nguon}) → mã {rc}: " + " ⏎ ".join(dong[-6:])[:1200])
    D._CACHE.pop("cn", None)
    if lam_moi_bq:                                        # toàn vẹn / bản quyền đo lúc gói nửa mới nửa cũ → đo lại
        try:
            D.ban_quyen(lam_moi=True)
        except Exception as e:
            _nk(f"cập nhật: đo lại bản quyền sau phuc-hoi lỗi {type(e).__name__}: {e}")
    PHUC_HOI_CN.clear()
    PHUC_HOI_CN.update(kq)
    if kq.get("chu"):                                     # còn sau khi Studio tự mở lại (khôi phục lúc mở → tiến trình mới)
        try:
            D.ghi_json(_tep_phuc_hoi(), kq)
        except Exception as e:
            _nk(f"cập nhật: không ghi được {_tep_phuc_hoi()} ({type(e).__name__}: {e})")
    return kq


def _tep_phuc_hoi():
    return os.path.join(D.DATA, "cap-nhat-phuc-hoi.json")


PHUC_HOI_HIEN_GIAY = 24 * 3600


def _phuc_hoi_hien():
    """lần gỡ cập nhật dở gần nhất (trong 24 giờ) cho he_thong.cap_nhat.phuc_hoi — RAM, hoặc tệp do tiến trình trước ghi"""
    kq = PHUC_HOI_CN if PHUC_HOI_CN.get("chu") else (D.doc_json(_tep_phuc_hoi(), {}) or {})
    try:
        if not isinstance(kq, dict) or not kq.get("chu") or time.time() - float(kq.get("luc") or 0) > PHUC_HOI_HIEN_GIAY:
            return None
    except (TypeError, ValueError):
        return None
    return {k: kq.get(k) for k in ("luc", "khoi_phuc", "ok", "chu")}


def _cn_xong(kq):
    CN.update(dang=False, buoc="", ket_qua=kq)
    ev = CN.get("xong")
    if ev is not None:
        ev.set()


def _cn_chay():
    """luồng nền của MỘT lượt cập nhật: tải → (nếu được yêu cầu cài) chờ rảnh → cài → khởi động lại. Mọi kết cục đều ghi ket_qua."""
    kq = {"ok": False, "chu": "", "khoi_dong_lai": False}
    da_xong = False
    try:
        CN.update(buoc="tai", tien_do="Đang hỏi máy chủ cập nhật…")
        rc, out = D.chay_script_dong("cap_nhat.py", "tai", moi_dong=_cn_dong, cho_im=CN_CHO_IM, dung=CN_DUNG)
        if rc == CN_MA_LUOT_KHAC:
            kq.update(chu=out, luot_khac=True)
            return
        if rc != 0:                                   # mạng / máy chủ / ổ đầy: phần đã tải được giữ — KHÔNG đếm cn_hong
            ly = {124: " (cap_nhat.py không phản hồi — đã dừng; bấm cập nhật lại sẽ tải tiếp từ chỗ dừng)",
                  130: " (Studio dừng lượt tải — phần đã tải được giữ)"}.get(rc, "")
            kq.update(chu=(out or f"cap_nhat.py tai thoát mã {rc}") + ly, loi_tai=True)
            _nk(f"cập nhật: tải chưa xong (mã {rc}): {(out or '').strip().splitlines()[-1:] or ''}")
            return
        if "ĐÃ TẢI ĐỦ" not in out:                     # máy chủ nói không có bản mới / không kiểm được — không có gì để cài
            D._CACHE.pop("cn", None)
            kq.update(chu=out or "Không có bản mới để cài.", khong_co_moi=True)
            return
        with _KHOA_CN:                                 # quyết «chỉ tải» CÙNG khoá với cn_bat_dau: tab bấm cài đúng lúc này không bị bỏ rơi
            if not CN.get("cai"):
                kq.update(ok=True, chu=out, tai_du=True)
                _cn_xong(kq)
                da_xong = True
                return
        CN.update(buoc="cho_ranh")
        het = time.time() + CN_CHO_RANH_TOI_DA
        while not _cn_ranh():
            if CN_DUNG.is_set() or time.time() > het:
                kq.update(chu=out + "\nĐã tải đủ gói nhưng máy chưa rảnh để cài (Claude đang làm việc / Bác sĩ đang sửa máy) — "
                                    "bấm «Cập nhật ngay» lại khi xong; lần đó chỉ cài vài giây.", tai_du=True)
                return
            CN["tien_do"] = "Đã tải đủ gói — chờ việc đang chạy xong để cài (vài giây)."
            time.sleep(CN_CHO_RANH_NHIP)
        CN.update(buoc="cai", tien_do="Đang cài bản mới (vài giây)…")
        rc, out2 = D.chay_script_dong("cap_nhat.py", "cai", moi_dong=_cn_dong, toi_da=CN_CAI_TOI_DA)
        D._CACHE.pop("cn", None)
        if rc == CN_MA_LUOT_KHAC:
            kq.update(chu=out2, luot_khac=True)
            return
        ok = rc == 0 and "ĐÃ CẬP NHẬT" in out2
        khong_moi = rc == 0 and not ok and ("không mới hơn" in out2 or "mới nhất" in out2)
        if not khong_moi:
            _cn_dem_hong(dem=not ok)
        kq.update(ok=ok, chu=out2, khoi_dong_lai=ok)
        if not ok:
            _nk(f"cập nhật: cài chưa xong (mã {rc}): {(out2 or '').strip().splitlines()[-1:] or ''}")
            ph = cn_phuc_hoi("cài hỏng (mã %s)" % rc, lam_moi_bq=True)   # C-18: bị giết ở trần / hỏng trước khi tự quay về → gỡ ngay
            if ph:
                kq["phuc_hoi"] = {k: ph.get(k) for k in ("ma", "khoi_phuc", "ok", "chu")}
                if ph.get("chu"):
                    kq["chu"] = ((out2 or "").rstrip() + "\n" + ph["chu"]).strip()
    except Exception as e:
        kq.update(ok=False, chu=f"Không chạy được cập nhật: {type(e).__name__}: {e}")
        _nk(f"cập nhật: lỗi lạ {type(e).__name__}: {e}")
        bl_ghi_ngoai_le(e, buoc="cập nhật nền")
    finally:
        if not da_xong:
            with _KHOA_CN:
                _cn_xong(kq)
        if kq.get("khoi_dong_lai"):
            time.sleep(CN_TRE_KHOI_DONG_LAI)
            srv = SRV.get("srv")
            if srv is not None:
                khoi_dong_lai(srv)
            else:
                _nk("cập nhật: đã cài xong nhưng không có máy chủ để khởi động lại — đóng rồi mở lại Studio")


def cn_bat_dau(cai, ly_do=""):
    """bắt đầu (hoặc NHẬP vào) lượt cập nhật. → Event báo lượt xong. Lượt đang chạy chỉ tải mà giờ cần cài → bật cờ cài cho chính lượt đó."""
    with _KHOA_CN:
        if CN["dang"]:
            if cai:
                CN["cai"] = True
            return CN["xong"]
        ev = threading.Event()
        CN.update(dang=True, buoc="bat_dau", cai=bool(cai), tien_do="", bat_dau=time.time(), ket_qua=None, ly_do=ly_do, xong=ev)
        CN_DUNG.clear()
        try:
            threading.Thread(target=_cn_chay, daemon=True, name="cap-nhat").start()
        except Exception:
            CN.update(dang=False, xong=None)
            raise
        return ev


def cn_trang_thai():
    """phần thêm vào he_thong.cap_nhat cho giao diện (mọi tab): dang_cap_nhat, buoc, tien_do, tai_du, ket_qua lượt trước"""
    kq = CN.get("ket_qua") or {}
    return {"dang_cap_nhat": bool(CN["dang"]), "buoc": CN["buoc"], "tien_do": CN["tien_do"] if CN["dang"] else "",
            "bat_dau_cn": CN["bat_dau"] if CN["dang"] else 0, "tai_du": CN.get("tai_du") or "",
            "ket_qua_cn": {k: kq.get(k) for k in ("ok", "chu", "luot_khac", "loi_tai", "tai_du") if k in kq} if kq else None,
            "phuc_hoi": _phuc_hoi_hien()}


def cn_cai(cho=None):
    """POST /api/cap-nhat/cai: bắt đầu / nhập vào lượt cập nhật (tải nếu chưa có → cài khi rảnh) và chờ tối đa `cho` giây.
    → {ok, chu, khoi_dong_lai[, dang_cap_nhat, luot_khac]}. Khởi động lại do luồng cập nhật làm sau khi route đã trả lời."""
    ev = cn_bat_dau(cai=True, ly_do="người dùng bấm cập nhật")
    if ev is None or not ev.wait(CN_TRA_LOI_TOI_DA if cho is None else cho):
        td = CN.get("tien_do") or ""
        return {"ok": False, "dang_cap_nhat": True, "khoi_dong_lai": False,
                "chu": ("Studio vẫn đang tải bản mới ở nền" + (f" ({td})" if td else "") + " — cứ để Studio mở; tải xong Studio tự cài "
                        "(khi không có việc đang chạy) rồi mở lại. Phần đã tải được giữ.")}
    kq = dict(CN.get("ket_qua") or {"ok": False, "chu": "lượt cập nhật kết thúc không có kết quả"})
    kq.setdefault("khoi_dong_lai", False)
    return kq


# ---------------------------------------------------------------- 1.2.21: tiến trình con có chủ — tắt sạch, khởi động lại đúng
KHO_PROC = {"proc": None}


def _pid_theo_lenh(*mau):
    """[(pid, ppid, dòng lệnh)] các tiến trình có dòng lệnh chứa MỌI chuỗi trong mau (không phân biệt hoa thường)"""
    ra = []
    try:
        if D.WIN:
            r = subprocess.run(["powershell", "-NoProfile", "-Command", "[Console]::OutputEncoding=[Text.Encoding]::UTF8; "
                                "Get-CimInstance Win32_Process | ForEach-Object { '' + $_.ProcessId + '|' + $_.ParentProcessId + '|' + $_.CommandLine }"],
                               capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=40, creationflags=D.KHONG_CUA_SO)
            dong = (r.stdout or "").splitlines()
        else:
            r = subprocess.run(["ps", "-eo", "pid=,ppid=,args="], capture_output=True, text=True, timeout=20)
            dong = [re.sub(r"^\s*(\d+)\s+(\d+)\s+", r"\1|\2|", l) for l in (r.stdout or "").splitlines()]
        for l in dong:
            p = l.split("|", 2)
            if len(p) == 3 and p[0].strip().isdigit() and p[2] and all(m.lower() in p[2].lower() for m in mau):
                ra.append((int(p[0]), int(p[1]) if p[1].strip().isdigit() else 0, p[2]))
    except Exception:
        pass
    return ra


def _giet(pid):
    """giết cả cây tiến trình (không qua kiểm "là tiến trình dựng" của dong_co — dùng cho kho / trình duyệt do Studio mở)"""
    try:
        if D.WIN:
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(int(pid))], capture_output=True, timeout=30, creationflags=D.KHONG_CUA_SO)
        else:
            import signal
            try:
                os.killpg(int(pid), signal.SIGKILL)
            except Exception:
                os.kill(int(pid), signal.SIGKILL)
    except Exception:
        pass


def _tat_daemon_loi():
    """gửi lệnh `thoat` cho daemon Whisper của lõi (v3/doc/loi_daemon.py: nghe 127.0.0.1:<port> ghi ở <du_lieu v3>/loi-daemon.json)"""
    p = os.path.join(don_rac.du_lieu_v3(), "loi-daemon.json")
    d = D.doc_json(p) or {}
    if not d.get("port"):
        return False
    try:
        s = socket.create_connection(("127.0.0.1", int(d["port"])), timeout=3)
        s.settimeout(5)
        s.sendall(b'{"lenh": "thoat"}\n')
        try:
            s.recv(4096)
        except Exception:
            pass
        s.close()
        return True
    except Exception:
        if d.get("pid") and dong_co._pid_song(d["pid"]):
            for pid, _, cmd in _pid_theo_lenh("loi_daemon.py", "--chay"):
                if pid == int(d["pid"]):
                    _giet(pid)
                    return True
        return False
    finally:
        try:
            if os.path.isfile(p) and not (d.get("pid") and dong_co._pid_song(d["pid"])):
                os.remove(p)
        except OSError:
            pass


_DA_TAT_SACH = {"roi": False}


def tat_sach(ly_do="tắt Studio"):
    """1.2.21: /api/tat, mo.py --tat, main() finally, trước khởi động lại — giết cây tiến trình mọi việc (claude/ffmpeg/cau_noi),
    tắt máy chủ kho (server_thu.py), bảo daemon Whisper thoát, đóng trình duyệt lớp web mồ côi (profile studio-web-trinh-duyet).
    R1: chạy MỘT lần — /api/tat và khoi_dong_lai đã gọi rồi thì `finally` của main() không chạy lại (mỗi lần ~10 s PowerShell,
    giữ cổng thêm → tiến trình chờ cổng rảnh của khoi_dong_lai (30 s) có thể hết hạn → mo.py bật server mới khi cổng chưa rảnh)."""
    if _DA_TAT_SACH["roi"]:
        return
    _DA_TAT_SACH["roi"] = True
    try:
        if DONG_CO:
            DONG_CO.dung()
    except Exception:
        pass
    CN_DUNG.set()                                                         # 1.2.23 (T2-06): dừng bước TẢI cập nhật (phần đã tải giữ)
    try:                                                                  # 1.2.22: tiến trình nghe kho (CLAP) chạy nền
        p_ = CLAP_PROC.get("proc")
        if p_ and p_.poll() is None:
            _giet(p_.pid)                                                 # 1.2.23: cả cây (ffmpeg/torch con), không chỉ tiến trình cha
    except Exception:
        pass
    try:                                                                  # 1.2.23 (K-07): lập chỉ mục kho nền — phần đã ghi theo lô được giữ
        LAP_KHO["cho_lap"] = False
        p_ = LAP_KHO.get("proc")
        if p_ and p_.poll() is None:
            p_._studio_dung = True
            LAP_KHO["ket_qua"] = f"dừng: {ly_do}"
            _giet(p_.pid)
    except Exception:
        pass
    # R1: chỉ tắt kho DO STUDIO NÀY bật — KHO_PROC, hoặc pid trong server_thu.pid khi dòng 2 (cổng) == cong_kho() của Studio này
    # và dòng lệnh thật là `server_thu.py <cổng đó>`; KHÔNG quét giết mọi server_thu.py (hai Studio trên một máy từng tắt kho của nhau).
    # server_thu.pid chỉ xoá khi là của mình (đã tắt / đã chết).
    p = KHO_PROC.get("proc")
    pid_cua_toi = set()
    if p is not None:
        pid_cua_toi.add(p.pid)
        if p.poll() is None:
            _giet(p.pid)
    pf = os.path.join(don_rac.du_lieu_v3(), "kho-chi-muc", f"server_thu-{cong_kho()}.pid")   # 1.2.21: pid theo cổng (khớp v3/kho/server_thu.py)
    try:
        with open(pf, encoding="utf-8") as f:
            pid_kho = int((f.readline() or "0").strip() or 0)
            cong_pf = (f.readline() or "").strip()
        cua_toi = pid_kho in pid_cua_toi
        if not cua_toi and pid_kho and pid_kho != os.getpid() and cong_pf == str(cong_kho()) and dong_co._pid_song(pid_kho):
            for p_, _, cmd in _pid_theo_lenh("server_thu.py", cong_pf):
                if p_ == pid_kho and re.search(r"server_thu\.py\"?\s+" + re.escape(cong_pf) + r"\b", cmd):
                    _giet(pid_kho); cua_toi = True
                    break
        if cua_toi and not dong_co._pid_song(pid_kho):
            os.remove(pf)
    except (OSError, ValueError):
        pass
    try:
        _tat_daemon_loi()
    except Exception:
        pass
    for pid, ppid, _ in _pid_theo_lenh("studio-web-trinh-duyet"):
        if not dong_co._pid_song(ppid):                 # chỉ đóng cái không còn cha (cây việc đang chạy đã bị giết ở trên)
            _giet(pid)
    print(f"đã tắt sạch tiến trình con ({ly_do})", flush=True)


def khoi_dong_lai(server):
    """Sau khi cài bản mới: tắt sạch tiến trình con, rồi một tiến trình nhỏ CHỜ CỔNG RẢNH THẬT (thử bind, tối đa 30 s) mới gọi mo.py
    (bản cũ ngủ 2 s rồi gọi — mo.py thấy server cũ còn trả lời ping nên tưởng đang chạy, không bật lại)."""
    tat_sach("khởi động lại sau cập nhật")
    _hen_mo_lai()
    threading.Thread(target=server.shutdown, daemon=True).start()


def _hen_mo_lai():
    """tiến trình nhỏ tách rời: chờ cổng CONG rảnh thật (≤ 30 s) rồi gọi mo.py --chi-bat (dùng chung cho khởi động lại sau cập nhật
    và sau khi gỡ lần cập nhật dở lúc mở — C-18)."""
    ma = ("import socket, subprocess, sys, time\n"
          f"cong = {CONG}\n"
          "het = time.time() + 30\n"
          "while time.time() < het:\n"
          "    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)\n"
          "    try:\n"
          "        s.bind(('127.0.0.1', cong)); s.close(); break\n"
          "    except OSError:\n"
          "        s.close(); time.sleep(0.5)\n"
          f"subprocess.Popen([sys.executable, {os.path.join(HERE, 'mo.py')!r}, '--chi-bat'])\n")
    lenh = [sys.executable, "-c", ma]
    kw = dict(stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True)
    if D.WIN:
        subprocess.Popen(lenh, creationflags=0x00000200 | 0x08000000, **kw)  # nhóm tiến trình mới + console ẩn (không hiện cửa sổ CMD)
    else:
        subprocess.Popen(lenh, start_new_session=True, **kw)


# ---------------------------------------------------------------- 1.2.21 (1b): năng lực máy — đo lại, hiện bản kê
MAY = {"dang_do": False, "luc": 0, "loi": ""}
_MA_DO_LAI = ("import sys, json; sys.path.insert(0, 'v3'); import chung; chung.do_chuan(lam_moi=True); "
              "print('MO_TA_MAY ' + json.dumps(chung.hang_may()['mo_ta_may'], ensure_ascii=False))")
_MA_MO_TA = "import sys, json; sys.path.insert(0, 'v3'); import chung; print('MO_TA_MAY ' + json.dumps(chung.hang_may()['mo_ta_may'], ensure_ascii=False))"


def _tep_phan_cung():
    try:
        sys.path.insert(0, os.path.join(D.SKILL, "v3"))
        import chung as _c
        return os.path.join(_c.duong("du_lieu"), "phan-cung.json")
    except Exception:
        return os.path.join(don_rac.du_lieu_v3(), "phan-cung.json")


def _mo_ta_may(out):
    m = re.search(r"^MO_TA_MAY (.+)$", out or "", re.M)
    try:
        return json.loads(m.group(1)) if m else ""
    except Exception:
        return ""


def thong_tin_may():
    """GET /api/may → nang_luc + mo_ta_may + encoder_loi/hwaccel_loi (phan-cung.json của lõi) + trạng thái đang đo"""
    pc = D.doc_json(_tep_phan_cung()) or {}

    def mo_ta():
        try:
            r = subprocess.run([D.py_skill(), "-c", _MA_MO_TA], capture_output=True, cwd=D.SKILL, env=D.env_con(), timeout=60, creationflags=D.KHONG_CUA_SO)
            return _mo_ta_may(r.stdout.decode("utf-8", "replace"))
        except Exception:
            return ""
    return {"nang_luc": pc.get("nang_luc") or {}, "encoder_loi": pc.get("encoder_loi") or {}, "hwaccel_loi": pc.get("hwaccel_loi") or {},
            "gpu": pc.get("gpu"), "encoder": pc.get("encoder"), "hwaccel": pc.get("hwaccel"), "luong": pc.get("luong"), "ram_gb": pc.get("ram_gb"),
            "mo_ta_may": D._nho("mo_ta_may", 600, mo_ta) if pc else "", "dang_do": MAY["dang_do"], "do_luc": MAY["luc"], "loi": MAY["loi"]}


def do_lai_may():
    """POST /api/may/do-lai → chạy chung.do_chuan(lam_moi=True) ở tiến trình con (trần 90 s), xoá encoder_loi/hwaccel_loi để thử lại GPU"""
    if MAY["dang_do"]:
        raise ValueError("đang đo máy — đợi xong (khoảng 1 phút)")
    if DONG_CO and DONG_CO.trang_thai()["viec_chay"]:
        raise ValueError("Claude đang làm việc — đo lúc máy rảnh mới đúng; đợi xong rồi bấm lại")
    MAY.update(dang_do=True, loi="")
    try:
        r = subprocess.run([D.py_skill(), "-c", _MA_DO_LAI], capture_output=True, cwd=D.SKILL, env=D.env_con(), timeout=90, creationflags=D.KHONG_CUA_SO)
        out = r.stdout.decode("utf-8", "replace") + r.stderr.decode("utf-8", "replace")
        if r.returncode:
            MAY["loi"] = (out.strip().splitlines() or ["đo lỗi"])[-1][:300]
        D._CACHE["mo_ta_may"] = (time.time(), _mo_ta_may(out))
    except subprocess.TimeoutExpired:
        MAY["loi"] = "đo quá 90 giây — máy đang bận hoặc card đồ hoạ treo; thử lại khi rảnh"
    except Exception as e:
        MAY["loi"] = f"{type(e).__name__}: {e}"
    finally:
        MAY.update(dang_do=False, luc=time.time())
    return thong_tin_may()


def gop_y_kenh(hs, cau, dung_ai=True):
    """A4: gọi v3/hoc/gop_y.gop_y(hs, cau) ở tiến trình con (AI chuyển góp ý thành quyết định kênh, ≤ 10 phút).
    → kết quả gop_y + can_ai (máy không có AI → chỉ là lời nhắc, không phải lỗi) + phien (quyết định kênh đã lưu)"""
    ma = ("import sys, json; sys.path.insert(0, 'v3'); from hoc import gop_y as G; "
          f"r = G.gop_y({hs!r}, {cau!r}, dung_ai={bool(dung_ai)!r}); print('GOP_Y ' + json.dumps(r, ensure_ascii=False, default=str))")
    try:
        r = subprocess.run([D.py_skill(), "-c", ma], capture_output=True, cwd=D.SKILL, env=D.env_con(), timeout=600, creationflags=D.KHONG_CUA_SO)
    except subprocess.TimeoutExpired:
        raise RuntimeError("góp ý quá 10 phút — AI không phản hồi, thử lại sau")
    out = r.stdout.decode("utf-8", "replace") + r.stderr.decode("utf-8", "replace")
    mm = re.search(r"^GOP_Y (.+)$", out, re.M)
    if not mm:
        raise RuntimeError("không chuyển được góp ý: " + (out.strip().splitlines() or ["không rõ"])[-1][:300])
    kq = json.loads(mm.group(1))
    kq["can_ai"] = bool(kq.get("can_ai")) or (not kq.get("quyet_dinh") and not kq.get("diff") and str(kq.get("tom_tat", "")).startswith("Cần AI"))
    qd = kq.get("quyet_dinh") or {}
    kq["phien"] = qd.get("phien") if isinstance(qd, dict) else None
    kq.pop("quyet_dinh", None)                              # giao diện chỉ cần tóm tắt + phiên; bản đầy đủ nằm trong hồ sơ
    return kq


DU_AN_CU = "~/Videos/studio-du-an"     # nơi st.py ≤ 1.2.22 tạo MỌI dự án (v2/chung.goc_du_an cứng) — kể cả trên Mac / khi đặt v3.du_an


def _thu_muc_du_an():
    """thư mục dự án lõi 1.3 — CÙNG nguồn với v2/chung.goc_du_an() và don_rac.thu_muc_du_an() (1.2.23 D-14): STUDIO_DU_AN (chạy thử)
    → v3/chung.duong("du_an") (cau-hinh.json v3.du_an) → mặc định theo hệ: Mac ~/Movies/studio-du-an (CapCut Mac chỉ đọc ~/Movies),
    Windows ~/Videos/studio-du-an. Bản cũ lùi về ~/Videos cả trên Mac."""
    p = os.environ.get("STUDIO_DU_AN")
    if p:
        return os.path.expanduser(p)
    try:
        sys.path.insert(0, os.path.join(D.SKILL, "v3"))
        import chung as _c
        return _c.duong("du_an")
    except Exception as e:
        _nk(f"không đọc được thư mục dự án từ cấu hình lõi ({type(e).__name__}: {e}) — dùng mặc định theo hệ")
        return os.path.expanduser("~/Movies/studio-du-an" if sys.platform == "darwin" else DU_AN_CU)


def _thu_muc_du_an_ds():
    """[thư mục dự án hiện tại] + thư mục CŨ ~/Videos/studio-du-an khi khác và còn tồn tại (1.2.23 D-14: dự án do bản ≤ 1.2.22 tạo
    nằm ở đó dù máy Mac / cấu hình v3.du_an trỏ chỗ khác) — gói chẩn đoán gom nhật ký dự án ở cả hai."""
    chinh = _thu_muc_du_an()
    ds = [chinh]
    cu = os.path.expanduser(DU_AN_CU)
    try:
        if os.path.isdir(cu) and os.path.normcase(os.path.abspath(cu)) != os.path.normcase(os.path.abspath(chinh)):
            ds.append(cu)
    except (OSError, ValueError):
        pass
    return ds


CHAN_DOAN_RAM = {"ten": "", "b": b"", "luc": 0.0}     # T1-14 vòng 2: gói chẩn đoán giữ trong bộ nhớ khi KHÔNG ổ nào ghi được
CHAN_DOAN_CAN_MB = 30                                   # chỗ trống tối thiểu để thử ghi gói vào một thư mục (gói thường 1–10 MB)


def _cho_trong_mb(thu):
    """MB trống của ổ chứa thu (thư mục chưa có → đo thư mục cha gần nhất); không đo được → None"""
    d = os.path.abspath(thu)
    while d and not os.path.isdir(d):
        cha = os.path.dirname(d)
        if cha == d:
            break
        d = cha
    try:
        return shutil.disk_usage(d).free / 1e6
    except OSError:
        return None


def goi_chan_doan():
    """zip: server.log, claude-<việc>.log của 5 việc mới nhất (+ 5 log mới nhất), viec/*.json (5 mới nhất), phan-cung.json (thư mục dữ
    liệu lõi v3), thoi-gian.json, cai-dat.json (bỏ khoá), trạng thái giọng nói (KHÔNG kèm khoá), bác sĩ, VERSION,
    3 dự án mới nhất: nhat-ky.txt + .v3-*.json + v3-*.log (đuôi). → DATA/chan-doan/chan-doan-<giờ>.zip;
    1.2.23 (T1-14): ổ dữ liệu đầy / không ghi được → làm lại trong thư mục tạm của máy.
    Vòng 2: thư mục tạm thường CÙNG ổ C: với dữ liệu → ổ C đầy thì cả hai hỏng; khi đó gói được dựng TRONG BỘ NHỚ và trả link
    /api/chan-doan/tai/<tên> để trình duyệt tải về (người dùng chọn ổ khác / USB). Ghi nhật ký qua _nk (không ném khi ổ đầy)."""
    import io
    import tempfile
    ten_zip = time.strftime("chan-doan-%Y%m%d-%H%M%S.zip")
    ra_d = os.path.join(D.DATA, "chan-doan")
    try:
        os.makedirs(ra_d, exist_ok=True)
        for f in sorted(glob.glob(os.path.join(glob.escape(ra_d), "chan-doan-*.zip")))[:-4]:
            try:
                os.remove(f)
            except OSError as e:
                _nk(f"chẩn đoán: không xoá được gói cũ {f}: {e}")
    except OSError as e:
        _nk(f"chẩn đoán: không tạo được {ra_d}: {e}")
    loi = []                                                      # [(nơi, lý do)] — báo hết cho người dùng
    for noi, thu in (("thư mục dữ liệu Studio", ra_d), ("thư mục tạm của máy", os.path.join(tempfile.gettempdir(), "studio-chan-doan"))):
        trong = _cho_trong_mb(thu)
        if trong is not None and trong < CHAN_DOAN_CAN_MB:
            loi.append((noi, f"ổ chỉ còn {trong:.0f} MB trống"))
            continue
        ra = os.path.join(thu, ten_zip)
        try:
            os.makedirs(thu, exist_ok=True)
            _viet_zip_chan_doan(ra)
            kq = {"ok": True, "tep": ra, "mb": round(os.path.getsize(ra) / 1e6, 2)}
            if loi:
                kq["canh_bao"] = ("Không ghi được vào " + "; ".join(f"{n} ({l})" for n, l in loi)
                                  + f" — gói chẩn đoán nằm ở {noi}: {ra}")
            return kq
        except OSError as e:
            try:
                os.remove(ra)                                      # zip dở (ổ đầy giữa chừng) không để lại
            except OSError:
                pass
            loi.append((noi, ("ổ đầy" if _la_o_day(e) else f"{type(e).__name__}: {e.strerror or e}")))
            _nk(f"chẩn đoán: không ghi được {ra}: {e}")
    # không ổ nào ghi được → dựng trong bộ nhớ, trình duyệt tải về
    buf = io.BytesIO()
    _viet_zip_chan_doan(buf)
    CHAN_DOAN_RAM.update(ten=ten_zip, b=buf.getvalue(), luc=time.time())
    duong = f"/api/chan-doan/tai/{ten_zip}"
    return {"ok": True, "trong_bo_nho": True, "tai": duong, "tep": f"http://127.0.0.1:{CONG}{duong}",
            "mb": round(len(CHAN_DOAN_RAM["b"]) / 1e6, 2),
            "canh_bao": ("Ổ đĩa không ghi được: " + "; ".join(f"{n} ({l})" for n, l in loi)
                         + f". Gói chẩn đoán đang giữ trong bộ nhớ Studio — mở http://127.0.0.1:{CONG}{duong} để tải về "
                         "(lưu vào ổ khác hoặc USB rồi gửi người bán). Xoá bớt tệp / «Dọn rác» để Studio chạy lại bình thường.")}


def _viet_zip_chan_doan(ra):
    """1.2.23 (A-16): ghi nội dung gói chẩn đoán vào ra (zip)"""
    import zipfile

    def duoi(p, n=200000):
        try:
            with open(p, "rb") as f:
                f.seek(0, 2); k = f.tell(); f.seek(max(0, k - n)); return f.read()
        except OSError as e:
            return f"(không đọc được: {type(e).__name__}: {e})".encode("utf-8")

    def moi_nhat_ds(maus, n):
        def mt(f):
            try:
                return os.path.getmtime(f)
            except OSError:
                return 0
        return sorted({f for m in maus for f in glob.glob(m)}, key=mt)[-n:]

    def moi_nhat(mau, n):
        return moi_nhat_ds([mau], n)
    with zipfile.ZipFile(ra, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("VERSION.txt", f"{D.phien_ban()}\n{sys.platform} {sys.version}\n{time.strftime('%Y-%m-%d %H:%M:%S')}\n")
        viec = moi_nhat(os.path.join(glob.escape(D.VIEC), "*.json"), 5)            # bản cũ: một mẫu "*.json *.JSON" có dấu cách → không khớp tệp nào
        log_viec = [os.path.join(D.DATA, "claude-" + os.path.splitext(os.path.basename(f))[0] + ".log") for f in viec]
        for f in list(dict.fromkeys([os.path.join(D.DATA, "server.log"), os.path.join(D.DATA, "server.log.1")] + log_viec
                                    + moi_nhat(os.path.join(glob.escape(D.DATA), "claude-*.log"), 5))):
            if os.path.isfile(f):
                z.writestr("log/" + os.path.basename(f), duoi(f))
        for f in viec:
            z.writestr("viec/" + os.path.basename(f), duoi(f, 400000))
        for ten, f in (("phan-cung.json", _tep_phan_cung()), ("thoi-gian.json", os.path.join(D.DATA, "thoi-gian.json"))):
            if os.path.isfile(f):                                      # phan-cung.json ở thư mục dữ liệu lõi v3 (bản cũ tìm nhầm ở DATA)
                z.writestr(ten, duoi(f))
            else:
                z.writestr(ten + ".KHONG-CO.txt", f"không có tệp {f}\n")
        cd = {k: v for k, v in (D.cai_dat() or {}).items() if "khoa" not in k and "key" not in k}
        z.writestr("cai-dat.json", json.dumps(cd, ensure_ascii=False, indent=1))
        gn = D.doc_json(os.path.join(D.DATA, "giong-noi.json"))
        z.writestr("giong-noi.json", json.dumps({"co_tep": gn is not None, "co_khoa": bool(isinstance(gn, dict) and gn.get("khoa")),
                                                 **({k: v for k, v in gn.items() if "khoa" not in k and "key" not in k} if isinstance(gn, dict) else {})},
                                                ensure_ascii=False, indent=1))
        z.writestr("bac-si.json", json.dumps({"kq": BS.get("kq"), "log": (BS.get("log") or [])[-60:], "ket_qua": BS.get("ket_qua")},
                                             ensure_ascii=False, indent=1))
        if NHAT_KY["loi"]:                                             # T1-14 vòng 2: server.log có dòng không ghi được (ổ đầy)
            z.writestr("nhat-ky-loi.json", json.dumps(NHAT_KY, ensure_ascii=False, indent=1))
        try:
            # 1.2.23 (D-14): 3 dự án mới nhất trên MỌI thư mục dự án (hiện tại + ~/Videos cũ của bản ≤ 1.2.22); glob.escape — đường dẫn
            # có [ ] (tên người dùng / ổ) không bị hiểu là mẫu
            for d in moi_nhat_ds([os.path.join(glob.escape(g), "*") for g in _thu_muc_du_an_ds()], 3):
                de = glob.escape(d)
                for f in glob.glob(os.path.join(de, "nhat-ky.txt")) + glob.glob(os.path.join(de, ".v3-*.json")) + glob.glob(os.path.join(de, "v3-*.log")):
                    z.writestr("du-an/" + os.path.basename(d) + "/" + os.path.basename(f), duoi(f))
        except OSError:
            raise                                                      # ổ đầy khi ghi zip → goi_chan_doan thử thư mục tạm
        except Exception as e:
            z.writestr("du-an/LOI.txt", f"không gom được dự án: {type(e).__name__}: {e}\n")


def _don_rac_dinh_ky():
    """1.2.21 (1h): thay don_tai_len/don_du_lieu — dọn lúc mở (sau 30 s) rồi mỗi 6 giờ: nhóm a + cache dự án đóng quá giu_cache_ngay
    (khi don_rac.tu_dong bật). Chỉ xoá thứ máy tạo lại được; mục đang dùng không bao giờ bị đụng."""
    time.sleep(30)
    while True:
        try:
            kq = don_rac.tu_dong_dinh_ky()
            if kq and (kq["so_muc"] or kq["loi"]):
                print(f"dọn rác: {kq['xoa_mb']} MB, {kq['so_tep']} tệp, {len(kq['loi'])} lỗi"
                      + "".join(("\n  · " + str(x))[:300] for x in kq["loi"][:10]), flush=True)   # 1.4.2 (L10-13): ghi mục nào kẹt
        except Exception as e:
            print(f"dọn rác lỗi: {type(e).__name__}: {e}", flush=True)
        time.sleep(6 * 3600)


_DON_NEN = {"chay": False}


def _don_truoc_dung(vid, han_giay=5.0):
    """trước khi gửi việc DỰNG: ổ chứa dự án trống < don_rac.o_trong_toi_thieu_gb → dọn, báo một dòng hệ thống vào việc.
    R1: KHÔNG quét đồng bộ cả ổ trong request — dùng kết quả quet() còn mới (60 s) nếu có, không thì chỉ quét nhanh nhóm a tối đa
    han_giay; phần còn lại (a đầy đủ → b) dọn ở luồng nền và báo `he_thong` khi xong. Nút Gửi không chờ quá ~5 s vì dọn rác."""
    try:
        cfg = don_rac.cau_hinh()
        if not cfg["tu_dong"]:
            return
        o = don_rac.o_dia()
        if o["trong_gb"] is None or o["trong_gb"] >= cfg["o_trong_toi_thieu_gb"]:
            return
        nguong = f"{cfg['o_trong_toi_thieu_gb']:g}"
        ds = don_rac.quet(han_giay=0)                       # bộ nhớ 60 s còn mới → cả a/b/c ngay; không thì None (không chờ)
        ds_a = ds if ds is not None else don_rac.quet_nhanh_a(han_giay)
        if ds_a is not None:
            kq = don_rac.don(["a"], ds=ds_a)
            o2 = don_rac.o_dia()["trong_gb"]
            D.them_tin(vid, "he_thong", f"🧹 Ổ chứa dự án chỉ còn {o['trong_gb']} GB (dưới ngưỡng {nguong} GB) — Studio đã dọn nhanh "
                                        f"{kq['xoa_mb'] / 1000:.1f} GB thứ tạo lại được ({kq['so_tep']} tệp), còn {o2} GB."
                                        + (f" {len(kq['loi'])} mục chưa xoá được." if kq["loi"] else "")
                                        + (" Vẫn dưới ngưỡng — đang dọn tiếp cache dự án đã đóng ở nền." if (o2 or 0) < cfg["o_trong_toi_thieu_gb"] else ""))
        else:
            D.them_tin(vid, "he_thong", f"🧹 Ổ chứa dự án chỉ còn {o['trong_gb']} GB (dưới ngưỡng {nguong} GB) — ổ lớn, Studio dọn ở nền và báo khi xong.")
    except Exception as e:
        print(f"dọn rác trước dựng lỗi: {e}", flush=True)
        return
    if _DON_NEN["chay"]:
        return

    def nen():
        try:
            kq = don_rac.tu_dong_khi_thap()                 # quét đủ, dọn a rồi b nếu còn thấp
            if kq and (kq["so_muc"] or kq["loi"]):
                D.them_tin(vid, "he_thong", f"🧹 Dọn nền xong: {kq['xoa_mb'] / 1000:.1f} GB ({kq['so_tep']} tệp), ổ còn {kq['o_sau_gb']} GB."
                                            + (f" {len(kq['loi'])} mục chưa xoá được." if kq["loi"] else "")
                                            + (" Vẫn dưới ngưỡng — nên xoá bớt video/dự án cũ." if (kq["o_sau_gb"] or 0) < cfg["o_trong_toi_thieu_gb"] else ""))
        except Exception as e:
            print(f"dọn rác nền lỗi: {e}", flush=True)
        finally:
            _DON_NEN["chay"] = False
    _DON_NEN["chay"] = True
    threading.Thread(target=nen, daemon=True).start()


def kho_goc():
    try:
        return kit.kho() if kit else ""
    except Exception:
        return ""


def bo_mua():
    try:
        return kit.bo_mua() if kit else ""
    except Exception:
        return ""


# ---------------------------------------------------------------- đường dẫn được phép đọc
def chuan(p):
    p = os.path.realpath(p)
    if p.startswith("\\\\?\\"):
        p = p[4:]
    return os.path.normcase(p)


def trong(p, goc):
    try:
        return os.path.commonpath([chuan(p), chuan(goc)]) == chuan(goc)
    except ValueError:
        return False


def goc_duoc_doc():
    nha = os.path.expanduser("~")
    ds = [D.SKILL, D.DATA, kho_goc(), bo_mua()] + [os.path.join(nha, x) for x in
                                                   ("Downloads", "Videos", "Movies", "Desktop", "Documents")] + ket_noi_ds()
    try:                                     # 1.4.0: thư mục giao của từng hồ sơ (ban_giao.thu_muc, vd F:\EditVideo) — video Studio
        ds += don_rac.thu_muc_giao()         # tự giao ra đó phải phát được trong chat / Bàn dựng (trước đây /media trả 403)
        ds.append(don_rac.thu_muc_du_an())   # 1.4.3: ảnh bảng khung / bìa ứng viên của dự án cho Diễn hoạ 3D (chỉ đuôi media)
    except Exception:
        pass
    return [d for d in ds if d and os.path.isdir(d)]


# ---------------------------------------------------------------- kho (chỉ đọc bản đồ kho của skill)
# 1.2.23 (I-12): mọi gọi máy chủ CỤC BỘ (127.0.0.1 — máy chủ kho) đi THẲNG, không qua proxy. urlopen mặc định đọc proxy hệ thống
# (Windows: registry ProxyServer; «<local>» chỉ bỏ qua tên không có dấu chấm nên 127.0.0.1 vẫn đi qua proxy) và HTTP_PROXY không kèm
# NO_PROXY → máy khách có proxy mua ngoài: tra kho luôn rỗng, _bat_kho_moi tưởng kho chưa chạy và bật thêm một máy chủ kho trùng cổng.
# (Gọi ra Internet — cập nhật, bản quyền, Claude — vẫn theo proxy của máy, KHÔNG dùng opener này.)
_MO_CUC_BO_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
_LOI_KHO_TIM = {"luc": 0.0}


def _mo_cuc_bo(url, timeout):
    """mở URL http://127.0.0.1:… không qua proxy (chỉ dùng cho máy chủ cục bộ)"""
    if not str(url).startswith(("http://127.0.0.1:", "http://localhost:", "http://[::1]:")):
        raise ValueError("_mo_cuc_bo chỉ dùng cho máy chủ cục bộ")
    return _MO_CUC_BO_OPENER.open(url, timeout=timeout)


_KHO = {"mtime": 0, "ds": []}


def _kho_json():
    p = os.path.join(kho_goc(), "ban-do-kho", "kho.json")
    try:
        mt = os.path.getmtime(p)
    except OSError:
        return []
    if mt != _KHO["mtime"]:
        ds = D.doc_json(p, [])
        mua = bo_mua()
        for x in ds:
            x["ten"] = os.path.basename(x.get("duong", ""))
            cha = os.path.dirname(x.get("duong", ""))
            x["nhom"] = os.path.basename(cha)
            x["nguon"] = "bộ quà tặng" if mua and trong(x.get("duong", ""), mua) else "kho sạch"
            x["_tim"] = D.khong_dau(x["duong"] + " " + " ".join(x.get("the") or [])).lower()
        _KHO.update(mtime=mt, ds=ds)
    return _KHO["ds"]


def _hieu_ung_v3():
    """1.4.2 (L05-2): kho-hieu-ung.md đã xoá từ 1.3 → đọc danh mục hiệu ứng của kho mới (kho-chi-muc/hieu-ung/danh-sach.json:
    dạng {muc:[…]} của 1.3+, hoặc list trần của 1.2.22)"""
    j = D.doc_json(os.path.join(don_rac.du_lieu_v3(), "kho-chi-muc", "hieu-ung", "danh-sach.json"), None)
    ds = j.get("muc") if isinstance(j, dict) else j if isinstance(j, list) else []
    kq = []
    for i, m in enumerate(ds or [], 1):
        if isinstance(m, dict) and m.get("id"):
            kq.append({"loai": "hieu_ung", "so": i, "ten": str(m.get("ten") or m["id"]), "ham": str(m["id"]), "nhom": str(m.get("nhom") or ""),
                       "dung_khi": str(m.get("mo_ta") or ""), "che": False})
    return kq


def hieu_ung():
    s = D.doc_chu(os.path.join(D.SKILL, "kho", "kho-hieu-ung.md"))
    if not s:
        return _hieu_ung_v3()
    kq = []
    for ln in s.splitlines():
        m = re.match(r"\|\s*(\d+)\s*\|\s*(.+?)\s*\|\s*`?([\w\[\]\"()]+?)`?.*?\|\s*(.+?)\s*\|\s*(.+?)\s*\|", ln)
        if m:
            ten = re.sub(r"[*~⚠]", "", m.group(2)).strip()
            kq.append({"loai": "hieu_ung", "so": int(m.group(1)), "ten": ten, "ham": m.group(3).split("(")[0],
                       "nhom": m.group(4).strip(), "dung_khi": m.group(5).strip(),
                       "che": "chê" in ln or "~~" in ln})
    return kq


# 1.2.23 (D-04, kiểm đối nghịch đợt 2): Kho chỉ liệt kê kiểu mà lệnh AI được dặn chạy (`scripts/kieu_chu.py v3 <mã>` → kieu_chu.lop_v3)
# DỰNG ĐƯỢC. Bản cũ liệt kê mọi mục của kieu-chu-day-du.json + KIEU → 15/105 mục (nhóm "canh", cụm rải rác bị du_lieu() bỏ) báo
# «Chưa có kiểu»: khách ghim mà không nhận được đúng thứ đã chọn. Thử THẬT từng mã Kho định hiện bằng chính mô-đun kieu_chu (cùng dữ
# liệu, cùng đường kho với CLI) — đúng dù kieu_chu.py mở rộng hay thu hẹp phạm vi. Kết quả nhớ theo mã, xoá khi mtime tệp mã/dữ liệu đổi.
_KC = {"khoa": None, "kq": {}, "loi": ""}
_KHOA_KC = threading.Lock()


def _kc_nguon_json():
    return [os.path.join(kho_goc(), "presets", "kieu-chu-day-du.json"),
            os.path.join(D.SKILL, "tai-nguyen", "presets", "kieu-chu-day-du.json"),
            os.path.join(D.SCRIPTS, "kieu-chu-day-du.json")]


def _mtime(p):
    try:
        return os.stat(p).st_mtime_ns
    except OSError:
        return None


def kieu_chu_dung_duoc(ung_vien):
    """tập con của `ung_vien` (mã kiểu chữ) mà `kieu_chu.lop_v3(mã)` trả định nghĩa (= lệnh `kieu_chu.py v3 <mã>` chạy được).
    Không nạp được kieu_chu → tập rỗng + ghi nhật ký (AI cũng không chạy được lệnh đó — không liệt kê thứ không dựng được)."""
    khoa = (_mtime(os.path.join(D.SCRIPTS, "kieu_chu.py")),) + tuple(_mtime(p) for p in _kc_nguon_json())
    with _KHOA_KC:
        if _KC["khoa"] != khoa:
            _KC.update(kq={}, loi="", nap_lai=_KC["khoa"] is not None, khoa=khoa)
        chua = [m for m in dict.fromkeys(ung_vien) if m and m not in _KC["kq"]]
        if chua:
            loi = ""
            try:
                import importlib
                import kieu_chu as K
                if _KC.pop("nap_lai", False):           # tệp mã / dữ liệu đổi sau lần trước → nạp lại (xoá cả bộ nhớ dữ liệu của mô-đun)
                    K = importlib.reload(K)
                for m in chua:
                    try:
                        _KC["kq"][m] = bool(K.lop_v3(m))
                    except Exception:
                        _KC["kq"][m] = False
            except Exception as e:
                loi = f"{type(e).__name__}: {e}"        # không ghi kq → lần sau thử nạp lại
            if loi and loi != _KC["loi"]:
                _nk(f"kiểu chữ (Kho): không nạp được scripts/kieu_chu.py — {loi}")
            _KC["loi"] = loi
        return frozenset(m for m in ung_vien if _KC["kq"].get(m))


def kieu_chu():
    kq = []
    p = next((x for x in _kc_nguon_json() if os.path.isfile(x)), "")
    for x in D.doc_json(p, []) or []:
        lop = x.get("lop") or []
        kq.append({"loai": "kieu_chu", "ten": x.get("ma"), "nhom": "CapCut", "dung_khi": x.get("goc", ""),
                   "mau": [l.get("mau") for l in lop[:3] if l.get("mau")],
                   "chu": " / ".join(dict.fromkeys(l.get("chu", "") for l in lop if l.get("chu")))[:40]})
    s = D.doc_chu(os.path.join(D.SCRIPTS, "kieu_chu.py"))
    tay = re.findall(r'^\s*"([a-z0-9-]+)":\s*dict\(ham=_k_\w+,.*?ten="([^"]+)",\s*goc="([^"]*)"', s, re.M)
    kq[:0] = [{"loai": "kieu_chu", "ten": ma, "nhom": "chỉnh tay", "dung_khi": f"{ten} — mẫu gốc: {goc}", "mau": [],
               "chu": goc} for ma, ten, goc in tay]
    dung = kieu_chu_dung_duoc([x.get("ten") for x in kq])   # D-04: chỉ kiểu dựng được trong lõi v3, mỗi mã một lần
    da = set()
    return [x for x in kq if x.get("ten") in dung and not (x["ten"] in da or da.add(x["ten"]))]


LOAI_KHO = {"nhac": "Nhạc nền", "sfx": "Tiếng động", "font": "Font", "nen": "Nền", "chong": "Lớp chồng",
            "lut": "LUT màu", "video": "Video", "icon": "Icon", "anh": "Ảnh"}


def tim_kho(loai, q, trang=0, moi_trang=60):
    q = D.khong_dau(q or "").lower().split()
    if loai == "hieu_ung":
        ds = hieu_ung()
        ds = [x for x in ds if all(t in D.khong_dau(f"{x['ten']} {x['ham']} {x['dung_khi']}").lower() for t in q)]
    elif loai == "kieu_chu":
        ds = [x for x in kieu_chu() if all(t in D.khong_dau(f"{x['ten']} {x['dung_khi']} {x['chu']}").lower() for t in q)]
    else:
        ds = [x for x in _kho_json() if x.get("loai") == loai and all(t in x["_tim"] for t in q)]
        if not ds and not _kho_json():                   # 1.3: không còn bản đồ kho cũ → tra chỉ mục kho mới (máy chủ kho, cổng cai_dat.cong_kho)
            try:
                can = moi_trang * (trang + 1)
                with _mo_cuc_bo(f"http://127.0.0.1:{cong_kho()}/api/kho/tim?loai={urllib.parse.quote(loai)}&q={urllib.parse.quote(' '.join(q))}&n={can + 1}", 4) as r:
                    muc = json.loads(r.read().decode("utf-8")).get("muc") or []
                ds = [{"id": m.get("id"), "ten": m.get("ten"), "duong": m.get("duong"), "loai": m.get("loai"), "nhom": os.path.basename(os.path.dirname(m.get("duong") or "")),
                       "nguon": "kho mới", "the": (m.get("ai") or {}).get("tu_khoa") or []} for m in muc if m.get("loai") == loai]
                # 1.4.2 (L05-3): trước `tong` = số đã lấy (≤ 60) → «Xem thêm» không bao giờ hiện. Không gõ gì → tổng thật của loại
                # (thống kê kho); có gõ → còn mục phía sau thì tổng = số đã lấy (đã xin thừa 1) để nút hiện.
                tong = len(ds)
                if not q:
                    tong = max(tong, int((_kho_thong_ke().get("theo_loai") or {}).get(loai) or 0))
                return {"tong": tong, "ds": ds[trang * moi_trang:(trang + 1) * moi_trang]}
            except Exception as e:                       # 1.2.23: không nuốt im lặng — ghi nhật ký (thưa: tối đa mỗi phút một dòng)
                if time.time() - _LOI_KHO_TIM["luc"] > 60:
                    _LOI_KHO_TIM["luc"] = time.time()
                    _nk(f"tra kho mới (máy chủ kho cổng {cong_kho()}) lỗi: {type(e).__name__}: {e}")
                ds = []
        if loai == "font":
            ds = [x for x in ds if x.get("viet", True) is not False]
        ds = [{k: v for k, v in x.items() if not k.startswith("_")} for x in ds]
    return {"tong": len(ds), "ds": ds[trang * moi_trang:(trang + 1) * moi_trang]}


_TK_KHO = {"luc": 0.0, "tk": {}}


def _kho_thong_ke():
    """thống kê máy chủ kho mới (đệm 30 s) — {} khi kho chưa chạy"""
    if time.time() - _TK_KHO["luc"] < 30 and _TK_KHO["tk"]:
        return _TK_KHO["tk"]
    try:
        with _mo_cuc_bo(f"http://127.0.0.1:{cong_kho()}/api/kho/thong-ke", 3) as r:
            tk = json.loads(r.read().decode("utf-8"))
        if isinstance(tk, dict):
            _TK_KHO.update(luc=time.time(), tk=tk)
            return tk
    except Exception:
        pass
    return {}


def dem_kho():
    ds = _kho_json()
    dem = {}
    for x in ds:
        dem[x.get("loai")] = dem.get(x.get("loai"), 0) + 1
    if not ds:                                   # 1.4.2 (L05-1): bản đồ kho cũ đã bỏ từ 1.3 → đếm theo chỉ mục kho mới
        dem = {k: int(v or 0) for k, v in (_kho_thong_ke().get("theo_loai") or {}).items()}
    kq = [{"ma": "hieu_ung", "ten": "Hiệu ứng", "so": len(hieu_ung())},
          {"ma": "kieu_chu", "ten": "Kiểu chữ", "so": len(kieu_chu())}]
    kq += [{"ma": k, "ten": v, "so": dem.get(k, 0)} for k, v in LOAI_KHO.items() if dem.get(k)]
    try:
        lk = kit.link_bo_qua() if kit and hasattr(kit, "link_bo_qua") else ""
    except Exception:
        lk = ""
    return {"nhom": kq, "co_ban_do": bool(ds) or bool(dem), "goc": kho_goc(), "bo_mua": bo_mua(), "link_bo_qua": lk}


# ---------------------------------------------------------------- tin nhắn gửi Claude
def lenh_phong_cach(chu):
    """'/review …' → (gói phong cách, phần còn lại) — lệnh chọn phong cách nhanh của Studio 2.0"""
    m = re.match(r"^\s*/([\w-]+)\s*(.*)$", chu, re.S)
    if not m:
        return None, chu
    k = unicodedata.normalize("NFD", m.group(1).lower())
    k = "".join(c for c in k if unicodedata.category(c) != "Mn").replace("đ", "d")
    for g in D.phong_cach_nhanh():
        ds = {x.lstrip("/").lower() for x in g.get("lenh", [])} | {str(g.get("id"))}
        if k in ds:
            return g, m.group(2).strip()
    return None, chu


# 1.2.23 (A-04, F-20 — X-LOIDOC): giọng gửi kèm đi QUA công thức (`am.loi_doc`) để máy chuẩn mức theo giọng đích, né nhạc, kiểm đỉnh
# và dựng lại khi sửa — bản cũ bảo AI "lồng… (ffmpeg), cân âm lượng theo hồ sơ" (trộn tay ngoài pipeline, hồ sơ không có trường đó)
# rồi "id trong am.sfx" (chịu trần SFX). Chỉ mô tả trường (kiểu + miền), không giá trị mẫu.
CACH_DUNG_GIONG = (
    "Dùng giọng CHỈ qua Studio, không trộn tay ngoài pipeline: (1) giọng là LỜI CHÍNH của cả video (video không có lời, chỉ hình/B-roll) → "
    "ghép giọng vào hình thành một clip rồi `bat-dau` với clip đó (máy nghe lời, cắt và làm chữ theo giọng); (2) chèn lời đọc vào video "
    "đã có lời → khai trong công thức trường `am.loi_doc`: danh sách đoạn {`duong`: tệp giọng, `tu`: giây thành phẩm bắt đầu ≥ 0, "
    "`den`: giây kết thúc > tu (tuỳ chọn, mặc định hết tệp), `bat_dau`: giây trong tệp (tuỳ chọn), `db`: lệch so với mức giọng đích "
    "trong -12..6 (tuỳ chọn), `thay_giong_goc`: true|false — tắt tiếng gốc trong khoảng đó (tuỳ chọn)}; máy tự chuẩn mức theo giọng "
    "đích, né nhạc theo cả lời đọc và kiểm đỉnh. Không đặt tệp giọng vào am.sfx / am.nhac:")

GIONG_HOI = re.compile(r"\bvoice\b|giọng|lồng tiếng|thuyết minh|đọc (lời|thành|văn bản|nội dung)|\btts\b|text.to.speech", re.I)


def soan_loi(noi_dung, tep, kho, giong=None, them=None, lo=None):
    """lo = (thứ tự, tổng) khi đây là một việc con của lô (1.2.23, A-23) — giọng gửi kèm là của CẢ LÔ, không phải riêng video này"""
    chu = noi_dung.strip()
    g, phan_con = lenh_phong_cach(chu)
    if g:
        chu = (f"Người dùng chọn PHONG CÁCH NHANH `{g['id']}` ({g['ten']}) bằng lệnh /{chu.split()[0].lstrip('/')}. "
               f"Mở phiếu với --goi {g['id']}: Style Spec của gói vào bản tóm tắt — làm theo nó, nội dung video vẫn quyết chi tiết.\n"
               + (phan_con or "Dựng video vừa thả theo phong cách này."))
    if tep and not chu:                                    # 1.2.19 (Thêm 3): thả video mà không ghi gì → vẫn dựng, theo hồ sơ kênh
        chu = ("Người dùng thả video và KHÔNG ghi yêu cầu. Hãy tự dựng video hoàn chỉnh theo hồ sơ kênh và nội dung video "
               "(mục đích, nền tảng, độ dài do bạn suy từ lời nói trong video). Chỉ hỏi lại bằng [HỎI] khi thật sự không thể quyết "
               "(vd nhiều video rời không rõ là một hay nhiều thành phẩm).")
    if tep:
        chu += "\n\nFile video người dùng vừa thả vào Studio (đã nằm trên máy):\n" + "\n".join(f"- {p}" for p in tep)
    chu += _phan_them(them or {})
    if giong and lo:
        chu += (f"\n\nFile GIỌNG NÓI (voiceover) người dùng gửi kèm cho CẢ LÔ {lo[1]} video, KHÔNG gắn riêng video nào — "
                f"trước khi dùng cho video {lo[0]}/{lo[1]} này, đối chiếu lời trong giọng với nội dung/lời nói của video này: khớp thì dùng, "
                "không khớp thì KHÔNG lồng và nói rõ trong câu trả lời (giọng đó thuộc video khác của lô). " + CACH_DUNG_GIONG + "\n"
                + "\n".join(f"- {p}" for p in giong))
    elif giong:
        chu += ("\n\nFile GIỌNG NÓI (voiceover) người dùng đã tạo và muốn dùng cho video này. " + CACH_DUNG_GIONG + "\n"
                + "\n".join(f"- {p}" for p in giong))
    if GIONG_HOI.search(unicodedata.normalize("NFC", noi_dung or "")):      # 1.2.23: phiên Claude cũ (lời dặn trước bản này) vẫn biết Studio có Giọng nói AI
        chu += ("\n\n[STUDIO] Studio CÓ Giọng nói AI (aizening, khoá riêng của người dùng): "
                f"`\"{D.py_skill()}\" scripts/giong_noi.py trang-thai` (có khoá chưa, còn bao nhiêu lượt) · "
                "`… clone --tep-loi <tệp lời UTF-8> --mau <tệp giọng mẫu> [--ra <mp3>]` (nhân bản giọng từ tệp mẫu) · "
                "`… voices` / `… tao --tep-loi <…> --voice <index>` (giọng có sẵn). In JSON ok/tep/so_luot/loi. "
                "Tệp giọng tạo xong: chèn vào video có sẵn bằng trường công thức `am.loi_doc`; làm lời chính cả video thì ghép vào hình "
                "rồi `bat-dau`. "
                "Chưa có khoá → hướng dẫn người dùng bấm nút mic dán khoá (thiếu đầu vào, không phải lỗi). "
                "Không gắn nhãn «LỖI CẦN BÁO NHÀ SẢN XUẤT» cho việc này.")
    if kho:
        chu += ("\n\nTài nguyên người dùng tự chọn từ kho — dùng đúng thứ này nếu hợp nghĩa câu/mood, "
                "không hợp thì nói lý do (luật não vẫn áp dụng):\n"
                + "\n".join(f"- {k.get('loai_ten') or k.get('loai')}: {k.get('ten')}"
                            + (f" — `{k['ham']}`" if k.get("ham") else "")
                            + (f" — {k['duong']}" if k.get("duong") else "")
                            + (_cach_lay_kieu_chu(k.get("ten")) if k.get("loai") == "kieu_chu" else "") for k in kho))
    return chu or "(người dùng không ghi gì)"


KIEU_CHU_MA = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")


def _cach_lay_kieu_chu(ma):
    """1.2.23 (D-04): kiểu chữ khách ghim từ Kho → kèm CÁCH LẤY định nghĩa của chính kiểu đó dưới dạng lớp `khoi` lõi v3
    (scripts/kieu_chu.py v3 — đọc dữ liệu kiểu, không thêm gì của máy). Bản cũ chỉ ghi "- kiểu chữ: <tên>": lõi v3 không đọc kieu_chu,
    AI không được đọc mã app → tự chế kiểu khác hoặc báo không làm được. Chỉ mô tả cách lấy + trường, không giá trị mẫu.
    Mã lạ (không đúng dạng mã kiểu) → không chèn lệnh (không đưa chuỗi tuỳ ý vào dòng lệnh AI chạy)."""
    ma = str(ma or "")
    if not KIEU_CHU_MA.fullmatch(ma):
        return " (tên kiểu không đúng dạng mã — bỏ qua, nói rõ với người dùng)"
    if ma not in kieu_chu_dung_duoc([ma]):              # ghim từ trước khi Kho lọc / tab cũ: kiểu này lõi v3 không dựng được
        return (" (Studio chưa dựng được kiểu này trong lõi hiện tại — KHÔNG tự chế kiểu khác thay vào; nói rõ với người dùng "
                "và mời chọn kiểu khác trong Kho)")
    return (f" — lấy định nghĩa: `\"{D.py_skill()}\" scripts/kieu_chu.py v3 {ma} \"<Dòng 1|Dòng 2>\" --khung <rộng>x<cao>` "
            "(chữ thật của câu, khung đúng cỡ video) → JSON lớp `khoi` của lõi: dựng ĐÚNG các dòng của kiểu "
            "(`dong[].text/dx/dy/tre/kieu_dang` cỡ·màu·giãn·viền·bóng, `anim.vao`); các trường trong `ai_quyet` (thời điểm, vị trí, "
            "font, canh…) tự quyết theo kênh và câu; phần `ghi_chu` (kiểu có thứ v3 chưa dựng được) thì nói rõ với người dùng. "
            "Lệnh báo «Chưa có kiểu» → nói với người dùng, không tự chế kiểu khác")


TEN_LOAI = {"video": "video", "anh": "ảnh", "am": "âm thanh", "tai_lieu": "kịch bản/tài liệu", "lut": "LUT màu", "font": "font"}


def _phan_them(them):
    """1.2.11: lời nhắn cho Claude về video mẫu / ảnh / âm thanh / kịch bản / thư mục người dùng gửi kèm"""
    chu = ""
    if them.get("mau"):
        muc = them.get("mau_muc") if them.get("mau_muc") in ("sat", "lay_y", "tham_khao") else "lay_y"
        theo = {"sat": "làm SÁT MẪU: nhịp cắt, mật độ chữ, thứ tự lớp, vị trí, cách chữ hiện, nháy sáng, tiếng động theo mẫu — THẮNG gu thưa/ít của kênh; "
                       "chỉ MÀU và FONT giữ của kênh (lấy màu/font của mẫu khi người dùng cho phép rõ trong câu lệnh)",
                "lay_y": "LẤY Ý: giữ ngữ pháp của mẫu (kiểu cụm chữ, cách hiện, cỡ theo vai), đổi chi tiết theo nội dung; màu và font giữ của kênh trừ khi người dùng cho lấy",
                "tham_khao": "CHỈ THAM KHẢO: xem cách làm của mẫu, bản sắc kênh vẫn là chính, KHÔNG theo timeline của mẫu"}[muc]
        chu += ("\n\nVIDEO MẪU — người dùng muốn HỌC CÁCH LÀM của video này (bố cục, chữ hiện ra thế nào, đồ hoạ, nhịp, chuyển cảnh, "
                f"SFX/nhạc), KHÔNG phải footage để dựng. Mức giống người dùng chọn: {theo}. Mẫu này CHỈ cho tin nhắn/việc này — không lưu vào hồ sơ kênh. "
                f"Mở phiếu với `--mau <file> --mau-muc {muc}`: `nhanh doc` tự đo mẫu (bản ghi thi công + ngữ pháp) và in đường dẫn — MỞ HẾT ảnh, đọc hết ngữ pháp, "
                "làm theo hướng dẫn nó in (Style Spec của mẫu cho video này, y_do.hoc_mau) rồi viết công thức bằng công cụ "
                "của Studio (mẫu đồ hoạ, lớp chữ/thẻ, web). Sau khi dựng máy in GIỐNG MẪU x% từng mặt — trả lời người dùng kèm con số đó và "
                "giống ở đâu / khác ở đâu. Không chép chữ, logo, watermark, mặt người. Không đổi màu video theo mẫu "
                "trừ khi người dùng cho chỉnh màu.\n" + "\n".join(f"- {p}" for p in them["mau"]))
    if them.get("anh"):
        chu += ("\n\nẢNH người dùng gửi kèm — dùng làm B-roll/ảnh minh hoạ đúng câu đang nói về nó bằng lớp `hinh` "
                "(noi_dung.duong = đường dẫn ảnh; cần w,h; fit cover|contain) hoặc trong mẫu đồ hoạ nhận ảnh; "
                "ảnh không hợp thì nói lý do:\n" + "\n".join(f"- {p}" for p in them["anh"]))
    if them.get("am"):
        chu += ("\n\nÂM THANH người dùng gửi kèm (nhạc nền / SFX / lời đọc / GIỌNG MẪU) — làm nhạc hay SFX thì dùng THẲNG đường dẫn "
                "file làm `id` trong am.nhac, am.sfx hoặc trường am của lớp; là LỜI ĐỌC thì chèn bằng trường công thức `am.loi_doc` "
                "(lời chính cả video thì ghép vào hình rồi `bat-dau`); người dùng muốn tạo giọng đọc BẰNG giọng trong file này "
                "thì đó là giọng mẫu cho Giọng nói AI (`scripts/giong_noi.py clone --mau <file>`). Không rõ dùng làm gì thì tự phán "
                "theo lời người dùng và ghi lựa chọn trong câu trả lời:\n" + "\n".join(f"- {p}" for p in them["am"]))
    if them.get("lut"):
        chu += ("\n\nLUT MÀU người dùng gửi — đây là YÊU CẦU CHỈNH MÀU: mở phiếu với `--chinh-mau`, ghi công thức "
                "`mau_video: {lut: <đường dẫn LUT>, cuong_do: 0..1}`. Chỉ áp đúng LUT này. LUT cho footage Log (tên có log/slog/dlog) "
                "mà video quay màu thường → hỏi trước:\n" + "\n".join(f"- {p}" for p in them["lut"]))
    if them.get("font"):
        chu += ("\n\nFONT người dùng gửi — dùng cho chữ của video và bìa: `phong_cach.font = {tieu_de|phu_de|nhan: <đường dẫn font>}` "
                "đúng vai họ muốn. Máy kiểm đủ dấu tiếng Việt; thiếu dấu thì nói rõ và hỏi trước khi dùng:\n"
                + "\n".join(f"- {p}" for p in them["font"]))
    if them.get("tai_lieu"):
        chu += ("\n\nFILE KỊCH BẢN / TÀI LIỆU người dùng gửi — ĐỌC trước khi dựng (sheet/Word/PowerPoint đã chuyển sẵn sang bản chữ; "
                "PDF đọc thẳng). Bám kịch bản: thứ tự ý, chữ trên màn, cảnh cần chèn; lệch với lời nói thì nói rõ:\n"
                + "\n".join(f"- {x[0]}" + (f"  (bản chữ: {x[1]})" if x[1] and x[1] != x[0] else "")
                            + (f"  (Studio chưa chuyển được sang chữ: {x[2]} — tự đọc tệp gốc nếu được, không thì hỏi người dùng)" if len(x) > 2 else "")
                            for x in them["tai_lieu"]))
    for d, ds, bo in them.get("thu_muc") or []:
        dem = {}
        for l, _, _ in ds:
            dem[l] = dem.get(l, 0) + 1
        chu += (f"\n\nTHƯ MỤC người dùng KẾT NỐI để bạn đọc: {d}\n("
                + (", ".join(f"{n} {TEN_LOAI.get(l, l)}" for l, n in dem.items()) or "không có tư liệu dùng được")
                + (f", còn {bo} file nữa không liệt kê" if bo else "") + "). Được Read/Glob trong thư mục này. "
                "Tự xếp: video quay thô / B-roll / video mẫu, ảnh, nhạc, kịch bản — không rõ file nào là chính thì hỏi:\n"
                + "\n".join(f"- [{TEN_LOAI.get(l, l)}] {p}" + (f" · {mb} MB" if mb else "") for l, p, mb in ds[:150])
                + ("\n- … (xem thêm bằng Glob)" if len(ds) > 150 else ""))
    return chu


def loi_hoc_v3(ho_so, nguon, thu, ghi_chu):
    """1.3: tab Học — học NGÔN NGỮ THỊ GIÁC (bố cục so với mặt, chữ hiện ra thế nào, đồ hoạ, nhịp theo lời) → Style Spec,
    lưu thành bài trong thư viện học của hồ sơ; bài đang bật tự vào bản tóm tắt mỗi lần dựng."""
    py = D.py_skill()
    t = thu.replace("\\", "/")
    return (f"[HỌC CHO HỒ SƠ `{ho_so}` · lõi 1.3] Học CÁCH LÀM từ {len(nguon)} video — KHÔNG học theo dòng thời gian, KHÔNG chép chữ, logo, "
            "tên kênh, mặt/giọng. Không đọc mã .py. Các bước:\n"
            f"1. MỘT lệnh Bash (timeout 600000): `\"{py}\" v3/cau_noi.py hoc-chuan-bi --thu \"{t}\"` — máy tải/gắn video, dựng bảng khung đều "
            "+ dải khung quanh từng sự kiện (−0,3 s · 0 · +0,4 s · +1 s), in đường ảnh.\n"
            "2. MỞ (Read) HẾT ảnh nó in và ĐỌC `ban-ghi.md` + `ngu-phap.md` nó in (1.2.20: bản ghi thi công từng cụm chữ ở mức đường cong + ngữ pháp "
            "công thức có tham số — máy đo; bạn xác nhận họ font/chỗ máy đo sai bằng ảnh cận chữ, ghi vào bai-hoc.json). Với mỗi video viết `style-spec.json` đúng khuôn schema nó chỉ (palette, type_scale, layout: anchor "
            "so với MẶT, motion_vocab: kiểu chữ vào/ra + thời lượng + easing + tách từ/ký tự, graphics_vocab, camera_vocab, sfx_vocab, "
            "rhythm_rules theo LỜI) và `bai-hoc.json` (ten, ≥3 ý da_hoc là chi tiết kỹ thuật cụ thể, hop_noi_dung, cau_truc).\n"
            f"3. `\"{py}\" v3/cau_noi.py hoc-luu --thu \"{t}\" --ho-so {ho_so}`.\n"
            "4. Trả lời người dùng: mỗi video một mục — **Đã học** (gạch đầu dòng) và cách AI sẽ dùng khi dựng. Bài nằm trong tab Học, bật/tắt được.\n"
            + (f"Ghi chú của người dùng: {ghi_chu}\n" if ghi_chu else "")
            + "Nguồn:\n" + "\n".join(f"- {u}" for u in nguon))


# ---------------------------------------------------------------- HTTP
def _p_ban_chu(vid, p_):
    """1.2.23 (D-16): bản chữ của một tài liệu = TAI_LEN/doc-duoc/<việc>/<tên gốc kèm đuôi>-<băm 8>.txt — riêng từng việc, khác đuôi
    không đè nhau (kich-ban.docx ≠ kich-ban.xlsx), cùng tên khác thư mục / đã sửa nội dung thì khác băm (băm đường dẫn + cỡ + giờ sửa).
    Bản cũ: doc-duoc/<tên không đuôi>.txt dùng chung mọi việc → việc A làm tiếp đọc nhầm kịch bản của việc B."""
    import hashlib
    try:
        st = os.stat(p_)
        dau = f"{st.st_size}|{st.st_mtime_ns}"
    except OSError:
        dau = ""
    bam = hashlib.sha1(f"{os.path.normcase(os.path.abspath(p_))}|{dau}".encode("utf-8", "replace")).hexdigest()[:8]
    ten = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", os.path.basename(p_))[:80]
    return os.path.join(D.TAI_LEN, "doc-duoc", re.sub(r"[^a-z0-9-]", "", str(vid))[:60] or "chung", f"{ten}-{bam}.txt")


def chuan_bi_them(vid, tep, giong, anh, am, tl, mau, thu, lut=(), font=(), mau_muc=None):
    them = {"anh": anh, "am": am, "mau": mau, "mau_muc": mau_muc, "tai_lieu": [], "thu_muc": [], "lut": list(lut), "font": list(font)}
    ban_chu = set()
    for p_ in tl:                          # sheet / Word / PowerPoint → bản chữ để Claude đọc được
        q, loi_ = None, ""
        try:
            v2 = os.path.join(D.SKILL, "v2")
            if v2 not in sys.path:
                sys.path.insert(0, v2)
            from doc import tai_lieu as TL
            ra = _p_ban_chu(vid, p_)
            os.makedirs(os.path.dirname(ra), exist_ok=True)
            q = TL.chuyen(p_, ra)
            if q == ra:
                ban_chu.add(os.path.dirname(ra))
            else:
                try:
                    os.rmdir(os.path.dirname(ra))           # tệp vốn đọc được (txt/pdf…) → không để thư mục rỗng
                except OSError:
                    pass
        except Exception as e:                              # 1.2.23: không nuốt im lặng — AI được biết vì sao không có bản chữ
            q, loi_ = None, f"{type(e).__name__}: {e}"[:200]
            print(f"chuyển tài liệu sang chữ lỗi ({p_}): {loi_}", flush=True)
        them["tai_lieu"].append((p_, q) if not loi_ else (p_, q, loi_))
    for d_ in thu:
        ds, bo = liet_ke_thu_muc(d_)
        them["thu_muc"].append((d_, ds, bo))
    # Claude chạy ngầm chỉ được đọc thư mục skill → cấp thêm thư mục chứa tư liệu (kể cả thư mục kết nối) qua --add-dir
    cap = set(thu) | ban_chu | {os.path.dirname(x) for x in tep + anh + am + tl + mau + giong + list(lut) + list(font)}
    cap = {c for c in cap if c and os.path.isdir(c) and not trong(c, D.SKILL)}
    if cap:
        ket_noi_them(sorted(cap))
        D.sua_viec(vid, lambda v: v.__setitem__("thu_muc_doc", sorted(set(v.get("thu_muc_doc") or []) | cap)[-30:]))
    return them


# 1.2.23 (C-21): .venv thiếu cryptography (lần cài gói chưa trọn) → ky_so báo «thiếu thư viện», KHÔNG phải gói bị sửa. ban_quyen.gac()
# bản mới trả loai "thieu-thu-vien"; bản chưa đổi vẫn trả "toan-ven" kèm lời của toan_ven.kiem() (đã nói thiếu thư viện) → server
# nhận ra theo lời để giao diện hiện nút «Tự sửa tất cả» thay cho màn «Bộ cài đã bị thay đổi — cài lại».
_THIEU_THU_VIEN_RE = re.compile(r"thiếu thư viện|cryptography", re.I)


def _la_thieu_thu_vien(e):
    """ngoại lệ là thiếu thư viện kiểm chữ ký (ky_so.ThieuThuVien / ImportError của cryptography)"""
    return (type(e).__name__ == "ThieuThuVien"
            or (isinstance(e, ImportError) and "cryptography" in f"{getattr(e, 'name', '') or ''} {e}"))


def loai_ban_quyen(loai, chu):
    """chuẩn loại lỗi bản quyền: "toan-ven" mà lời là thiếu thư viện → "thieu-thu-vien"; còn lại giữ nguyên"""
    if loai == "toan-ven" and _THIEU_THU_VIEN_RE.search(unicodedata.normalize("NFC", str(chu or ""))):
        return "thieu-thu-vien"
    return loai


def _bq_hien(bq):
    """ban_quyen của /api/tong-quan (D.he_thong) sau khi chuẩn loại (C-21) — không đổi dạng dữ liệu, chỉ đổi giá trị `loai`"""
    if isinstance(bq, dict) and not bq.get("hop_le") and bq.get("loai"):
        moi = loai_ban_quyen(bq.get("loai"), bq.get("chu"))
        if moi != bq.get("loai"):
            return dict(bq, loai=moi)
    return bq


BQ_THU_LAI_GIAY = 1.0

# 1.2.23 (T2-10, kiểm đối nghịch đợt 2): câu chặn gửi theo ĐÚNG loai/lời của ban_quyen.gac(). Bản cũ gộp mọi loai còn lại vào
# «Chưa kích hoạt bản quyền — nhập mã…» + tb → gói tháng hết hạn (tb = link gia hạn) và thẻ ngắn hạn hết hạn khi máy mất mạng
# (tb: «… Studio tự gia hạn (không cần nhập lại mã)») bị bảo nhập mã — câu tự mâu thuẫn. Chỉ máy CHƯA TỪNG kích hoạt mới được bảo nhập mã.
_BQ_CHUA_KICH_HOAT = re.compile(r"^\s*(chưa kích hoạt|chưa có mã)", re.I)
_BQ_TU_GIA_HAN = re.compile(r"tự gia hạn|tự kích hoạt lại", re.I)
_BQ_NGUOI_BAN = re.compile(r"người bán", re.I)
_BQ_KHONG_TU_GIA_HAN = re.compile(r"không tự gia hạn", re.I)
_BQ_BANG = "bảng “Máy, bản quyền” (góc dưới bên trái)"
_BQ_CHUA_GUI = "Tin CHƯA gửi, nội dung vẫn còn trong ô soạn"


def cau_chan_ban_quyen(loai, tb):
    """câu báo khi cổng bản quyền chặn tin mới (loai ngoài toan-ven / thieu-thu-vien / loi / dieu-khoan — các loai đó có nhánh riêng)."""
    tb = unicodedata.normalize("NFC", str(tb or "")).strip()
    if loai == "het-han":
        return (f"Gói Studio đã hết hạn — gia hạn" + (f" tại {tb} " if tb else f" ở {_BQ_BANG} ")
                + f"rồi gửi lại tin này (các việc và phần đã làm vẫn giữ nguyên). {_BQ_CHUA_GUI}.")
    if not tb or _BQ_CHUA_KICH_HOAT.search(tb):          # máy chưa từng có mã
        return (f"Chưa kích hoạt bản quyền — nhập mã trong thư giao hàng ở {_BQ_BANG} rồi gửi lại. {_BQ_CHUA_GUI}.")
    if _BQ_NGUOI_BAN.search(tb) or _BQ_KHONG_TU_GIA_HAN.search(tb):   # thẻ ngoại tuyến hết hạn («không tự gia hạn»): thẻ mới từ người bán
        return f"Bản quyền chưa hợp lệ: {tb}. {_BQ_CHUA_GUI}."
    if _BQ_TU_GIA_HAN.search(tb):                         # thẻ ngắn hạn hết hạn / tệp thẻ hỏng còn mã: KHÔNG bảo nhập mã
        return (f"Bản quyền chưa hợp lệ: {tb}. {_BQ_CHUA_GUI} — có mạng thì gửi lại, Studio tự gia hạn ngay lúc gửi; "
                "không cần nhập lại mã.")
    return f"Bản quyền chưa hợp lệ: {tb}. {_BQ_CHUA_GUI} — làm theo hướng dẫn ở {_BQ_BANG} rồi gửi lại."


def _kiem_cong_gui():
    """1.2.23 (T1-11): kiểm ĐÚNG các cổng mà DONG_CO.gui sẽ kiểm (ban_quyen.gac() trực tiếp — không dùng kết quả nhớ 300 s của D.gac;
    Claude Code đã sẵn sàng) TRƯỚC khi ghi tin người dùng. Hỏng → ValueError: tin không được ghi, nội dung còn nguyên trong ô soạn."""
    ok, loai, tb = False, "loi", ""
    for lan in range(2):              # 1.2.23 (T1-13): lỗi KIỂM (tệp thẻ đang được ghi, ổ bận…) thử lại một lần sau 1 s
        try:
            import ban_quyen
            ok, loai, tb = ban_quyen.gac()
            break
        except Exception as e:
            ok, loai, tb = False, ("thieu-thu-vien" if _la_thieu_thu_vien(e) else "loi"), f"không kiểm được bản quyền ({type(e).__name__}: {e})"
            if loai != "loi" or lan:
                break
            time.sleep(BQ_THU_LAI_GIAY)
    if not ok:
        loai = loai_ban_quyen(loai, tb)
        if loai == "loi":                               # 1.2.23 (T1-13): KHÔNG KIỂM ĐƯỢC ≠ chưa kích hoạt — không bảo khách nhập lại mã
            try:
                van_hop_le = bool((D.ban_quyen() or {}).get("hop_le"))
            except Exception:
                van_hop_le = False
            raise ValueError("Studio chưa kiểm xong bản quyền (máy đang bận hoặc tệp bản quyền đang được ghi) — KHÔNG cần nhập lại mã"
                             + (", bản quyền của máy này vẫn đang hợp lệ" if van_hop_le else "")
                             + ". Tin CHƯA gửi, nội dung vẫn còn trong ô soạn: gửi lại sau khoảng 30 giây. " + tb)
        if loai == "thieu-thu-vien":                    # 1.2.23 (C-21): KHÔNG phải gói bị sửa — chỉ cần Bác sĩ cài lại thư viện
            raise ValueError("Studio thiếu thư viện kiểm bản quyền (cryptography) — bấm «Tự sửa tất cả» trong bảng “Máy, bản quyền” "
                             "(góc dưới bên trái) để cài lại, rồi gửi lại. Không cần tải lại Studio; hồ sơ kênh giữ nguyên. " + tb)
        if loai == "toan-ven":
            raise ValueError("Bộ cài đã bị thay đổi — cài lại Studio từ link chính chủ trong thư giao hàng. " + tb)
        if loai == "dieu-khoan":
            raise ValueError("Cần đọc và đồng ý Điều khoản sử dụng (bảng “Máy, bản quyền”, góc dưới bên trái) rồi gửi lại. " + tb)
        raise ValueError(cau_chan_ban_quyen(loai, tb))
    if DONG_CO is not None and not getattr(DONG_CO, "exe", None):
        if not getattr(DONG_CO, "da_kiem", True):
            ly = "Studio vừa mở và đang kiểm Claude Code (thường dưới 1 phút)"
        else:
            ly = getattr(DONG_CO, "ly_do", "") or "Claude Code chưa sẵn sàng"
        raise ValueError(f"{ly} — tin CHƯA gửi, nội dung vẫn còn trong ô soạn; gửi lại khi chấm «Claude» chuyển xanh.")


def _ly_do_loi(e):
    return str(e) if isinstance(e, (ValueError, RuntimeError)) else f"{type(e).__name__}: {e}"


# ---- 1.2.23 (T1-10): mỗi tin MỘT lần theo ma_tin (mã do giao diện sinh cho mỗi tin; gửi lại sau quá hạn 180 s dùng lại CÙNG mã).
# Bản cũ: Enter hai lần / hai tab / trình duyệt tự gửi lại → hai tin, Claude làm hai lượt, tốn lượt. Nay: tin cùng (việc, ma_tin)
# đang xử lý → yêu cầu sau CHỜ yêu cầu đầu rồi trả cùng kết quả; đã nhận rồi (RAM ≥ TIN_GIU_GIAY, hoặc viec.json ma_tin_nhan — còn sau
# khi Studio mở lại) → trả lại kết quả cũ, không ghi tin, không xếp lượt Claude mới. Yêu cầu đầu LỖI → không nhớ (gửi lại được).
MA_TIN_RE = re.compile(r"[A-Za-z0-9_-]{8,80}")
TIN_GIU_GIAY = 1800              # ≥ 10 phút (app.js gửi lại cùng mã sau hạn 180 s; khách có thể bấm lại muộn hơn)
TIN_CHO_TRUNG = 200              # yêu cầu trùng chờ yêu cầu đầu tối đa (> hạn 180 s của app.js) — không chờ vô hạn
TIN_NHO_MOI_VIEC = 50            # số ma_tin gần nhất lưu trong viec.json
_TIN = {}
_KHOA_TIN = threading.Lock()


def _ma_tin(b):
    m = b.get("ma_tin") if isinstance(b, dict) else None
    return m if isinstance(m, str) and MA_TIN_RE.fullmatch(m) else None


def _tin_da_luu(vid, ma):
    try:
        return ma in ((D.doc_viec(vid) or {}).get("ma_tin_nhan") or [])
    except Exception:
        return False


def _luu_ma_tin(vid, ma):
    def f(v):
        ds = [x for x in (v.get("ma_tin_nhan") or []) if isinstance(x, str) and x != ma]
        v["ma_tin_nhan"] = (ds + [ma])[-TIN_NHO_MOI_VIEC:]
    try:
        D.sua_viec(vid, f)
    except Exception as e:                       # việc vừa bị xoá / ổ đầy — RAM vẫn nhớ TIN_GIU_GIAY
        _nk(f"không lưu được mã tin của việc {vid} ({type(e).__name__}: {e})")


def bo_nao_xem(hs):
    """1.3.0 (A6): dữ liệu tab «Bộ não kênh» — mọi thẻ (cả đã thay / đã gỡ), tin chờ phân loại, thẻ video, từ riêng"""
    D.chi_tiet_ho_so(hs)                                  # hồ sơ không có → lỗi rõ
    BN = nao_noi.BN
    vs = BN.ds_the_video(hs)
    return {"the": BN.doc_the(hs, ca_cu=True), "cho": BN.cho_xu_ly(hs), "tu": BN.doc_tu_dien(hs), "phien_ban": BN.phien_ban(hs),
            "chu_de": BN.CHU_DE_TEN, "nguon": BN.NGUON_TEN,
            "video": [{k: v.get(k) for k in ("ma", "luc_giao", "dai", "chua_ung", "nghiem_thu", "gop_y", "du_an", "tu_ban_cu")} for v in vs[::-1][:300]],
            "so_video": len(vs)}


def bo_nao_lam(hs, viec_, b):
    D.chi_tiet_ho_so(hs)
    BN = nao_noi.BN
    try:
        if viec_ == "sua":
            doi = {k: b[k] for k in ("dieu", "chu_de", "pham_vi", "trang_thai", "xac_nhan") if k in b}
            return {"the": BN.sua_the(hs, str(b.get("ma") or ""), boi="nguoi", **doi)}
        if viec_ == "dan":
            dieu = str(b.get("dieu") or "").strip()
            if not dieu:
                raise ValueError("chưa ghi điều cần dặn")
            sk = BN.ghi_su_kien(hs, "tin_khach", dieu, can_xu_ly=False, tu_tab_bo_nao=True)
            return {"the": BN.ghi_the(hs, {"dieu": dieu, "nguyen_van": dieu, "nguon": "khach_noi", "chu_de": b.get("chu_de") or "khac",
                                           "pham_vi": b.get("pham_vi") or {"kieu": "kenh"}, "su_kien": [sk.get("id")]}, boi="nguoi")}
        if viec_ == "xuat":
            p = os.path.join(os.path.expanduser("~"), "Downloads", f"bo-nao-{hs}-{time.strftime('%Y%m%d-%H%M')}.zip")
            return {"tep": BN.xuat(hs, p)}
        if viec_ == "nhap":
            p = str(b.get("tep") or "").strip().strip('"')
            if not (p.lower().endswith(".zip") and os.path.isfile(p)):
                raise ValueError("cần đường dẫn tệp .zip bộ não đã xuất")
            return BN.nhap(hs, p)
        if viec_ == "phan-loai":
            nao_noi.thu_thu_nen(hs)
            return {"ok": True, "cho": len(BN.cho_xu_ly(hs))}
    except BN.LoiBoNao as e:
        raise ValueError(str(e))
    raise ValueError("thao tác bộ não không có")


def tach_lo_ai(vid, noi, tep, thu):
    """1.3.0 (C3): tiếp nhận lô bằng AI (studio/tiep_nhan.py) khi tin có ≥ 2 tệp video ở chế độ Đạo diễn; AI không chạy được → bộ tách cũ"""
    try:
        v = D.doc_viec(vid)
    except KeyError:
        return None
    if v.get("loai", "dung") != "dung" or str(D.cai_dat().get("che_do_ai") or "v4") != "v4":
        return tach_lo(vid, noi, tep, thu)
    vids = [x for x in tep if x.lower().endswith(DUOI_VIDEO)]
    for d_ in thu:
        for goc, dirs, files in os.walk(d_):
            dirs[:] = sorted(x for x in dirs if not x.startswith("."))
            vids += [os.path.join(goc, f) for f in sorted(files) if f.lower().endswith(DUOI_VIDEO) and not f.startswith(".")]
    vids = list(dict.fromkeys(os.path.normpath(x) for x in vids))
    if len(vids) < 2:
        return None
    try:
        import tiep_nhan
        kq = tiep_nhan.chay(noi, vids, vid=vid, ho_so=v.get("ho_so"))
    except Exception as e:
        print(f"tiếp nhận AI lỗi ({type(e).__name__}: {e}) — dùng bộ tách cũ", flush=True)
        kq = False
    if kq is False:
        return tach_lo(vid, noi, tep, thu)
    if not kq:
        return None
    if kq.get("hoi"):                                  # 1.4.2 (L07-10): AI tiếp nhận chưa chắc cách tách → người gọi hỏi khách
        return kq
    return [dict(x, phu=list(x.get("phu") or []) + [q for q in kq.get("phu_chung") or [] if q not in x["chinh"]]) for x in kq["viec"]]


def gui_mot_lan(vid, ma, lam):
    """chạy lam() (gửi tin) đúng MỘT lần cho (vid, ma). ma None (giao diện cũ) → chạy như cũ. → kết quả của lam() (bản trùng thêm trung=True)."""
    if not ma:
        return lam()
    khoa = (vid, ma)
    het = time.time() + TIN_CHO_TRUNG
    while True:
        with _KHOA_TIN:
            bay = time.time()
            for k in [k for k, x in _TIN.items() if x["kq"] is not None and bay - x["luc"] > TIN_GIU_GIAY]:
                _TIN.pop(k, None)
            x = _TIN.get(khoa)
            if x is None:
                if _tin_da_luu(vid, ma):
                    return {"ok": True, "trung": True, "chu": "Tin này Studio đã nhận trước đó — không gửi lại lần nữa."}
                x = _TIN[khoa] = {"luc": bay, "ev": threading.Event(), "kq": None}
                break
            if x["kq"] is not None:
                return dict(x["kq"], trung=True)
            ev = x["ev"]
        con = het - time.time()
        if con <= 0 or not ev.wait(con):
            raise LoiTraVe(409, "Tin này đang được Studio xử lý ở một yêu cầu khác (tab khác hoặc lần bấm trước) — xem đoạn chat; "
                                "Studio không nhận trùng.", {"ma": "tin_dang_xu_ly"})
        # yêu cầu đầu xong (được → lượt sau trả kết quả đó; lỗi → mục đã gỡ, lượt sau tự gửi)
    try:
        kq = lam()
    except BaseException:
        with _KHOA_TIN:
            _TIN.pop(khoa, None)
        x["ev"].set()
        raise
    with _KHOA_TIN:
        x.update(kq=dict(kq) if isinstance(kq, dict) else {"ok": True}, luc=time.time())
    _luu_ma_tin(vid, ma)
    x["ev"].set()
    return kq


def _gui_hoac_bao(vid, loi_, nang=None):
    """DONG_CO.gui; động cơ vẫn từ chối (cửa sổ hẹp sau _kiem_cong_gui) → ghi tin LỖI ngay dưới tin người dùng + báo giao diện,
    không để tin nằm trong chat như đã gửi mà không có gì chạy"""
    try:
        DONG_CO.gui(vid, loi_, nang=nang)
    except Exception as e:
        ly = _ly_do_loi(e)
        print(f"gửi việc {vid} lỗi: {ly}", flush=True)
        D.them_tin(vid, "loi", f"Tin trên CHƯA được gửi cho Claude: {ly}. Gửi lại khi đã khắc phục.")
        raise ValueError(f"Chưa gửi được cho Claude: {ly}")


def gui_lo(vid, lo, noi, tep, kho, giong, anh, am, tl, mau, thu, lut, font, che_do, mau_muc, ma_tin=None):
    """1.3: một tin giao NHIỀU video → mỗi video một việc con (phiên AI riêng).
    1.2.23 (T1-11): cổng đã kiểm trước (_kiem_cong_gui); mỗi việc con soạn lời → ghi tin → gửi trong try: lỗi giữa chừng thì việc con
    đó có tin LỖI, dừng tạo việc con mới, việc cha ghi rõ video nào đã chạy / chưa; không việc con nào chạy được → xoá việc con vừa tạo
    và báo lỗi (tin cha không bị ghi, nội dung còn trong ô soạn).
    1.2.23 (A-23): tư liệu kèm (giọng, ảnh, âm thanh, kịch bản) là CHUNG cho cả lô — lời cho AI nói rõ chỉ dùng thứ khớp video đó."""
    hs_ = D.doc_viec(vid).get("ho_so")
    # 1.3.0 (C3): tiếp nhận AI trả mỗi video {chinh: [...], phu: [...], ten} — bộ tách cũ trả đường dẫn đơn
    muc = [(list(x["chinh"]), list(x.get("phu") or []), x.get("ten") or "") if isinstance(x, dict) else ([x], [], "") for x in lo]
    lo = [m_[0][0] for m_ in muc]
    them_anh, them_am, them_tl = list(anh), list(am), list(tl)
    co_vid = {d_ for d_ in thu if any(trong(p_, d_) for p_ in lo)}
    thu_tl = [d_ for d_ in thu if d_ not in co_vid]       # thư mục tư liệu (ảnh…) → giữ NGUYÊN thư mục, AI tự chọn
    for d_ in co_vid:     # tư liệu lẻ nằm cùng thư mục video (ảnh, nhạc, kịch bản) → chia cho mọi video
        for goc, dirs, files in os.walk(d_):
            dirs[:] = [x for x in dirs if not x.startswith(".")]
            for f in files:
                lt, p_ = loai_tep(f), os.path.join(goc, f)
                if lt == "anh" and len(them_anh) < 40:
                    them_anh.append(p_)
                elif lt == "am" and len(them_am) < 40:
                    them_am.append(p_)
                elif lt == "tai_lieu" and len(them_tl) < 12:
                    them_tl.append(p_)
    n = len(lo)
    co_chung = bool(giong or them_anh or them_am or them_tl or kho or mau or lut or font or thu_tl)
    con, con_hong, ly, con_lai = [], [], "", []
    for i, p_ in enumerate(lo):
        chinh_, phu_, ten_ai = muc[i]
        ten_ = ten_ai or os.path.splitext(os.path.basename(p_))[0]
        c = None
        try:
            c = D.tao_viec(hs_, f"{i + 1}/{n} · {ten_[:48]}")
            D.sua_viec(c["id"], lambda v: (v.__setitem__("lo", vid), v.__setitem__("che_do", che_do)))
            ghi = (f"{noi}\n\n[LÔ {n} VIDEO — việc này là video {i + 1}/{n}: {', '.join(os.path.basename(x) for x in chinh_)}"
                   + (f" (tư liệu: {', '.join(os.path.basename(x) for x in phu_)})" if phu_ else "") + ". Chỉ dựng ĐÚNG video này. "
                   "Các video khác trong lô chạy ở việc riêng song song — giữ ý tưởng, kiểu chữ, bìa KHÁC các video cùng lô."
                   + (" Tư liệu gửi kèm (giọng nói, ảnh, âm thanh, kịch bản, tài nguyên kho) là CHUNG cho cả lô, người dùng không gắn riêng "
                      "cho video nào — chỉ dùng thứ khớp nội dung video này, không khớp thì bỏ và nói rõ." if co_chung else "") + "]")
            loi_c = soan_loi(ghi, chinh_ + phu_, kho, giong, chuan_bi_them(c["id"], chinh_ + phu_, giong, them_anh, them_am, them_tl, mau, thu_tl, lut, font,
                                                                    mau_muc=mau_muc), lo=(i + 1, n))
            D.them_tin(c["id"], "nguoi_dung", ghi, tep=[os.path.basename(x) for x in chinh_ + phu_], anh=[os.path.basename(x) for x in them_anh],
                       am=[os.path.basename(x) for x in them_am], tai_lieu=[os.path.basename(x) for x in them_tl],
                       giong=[os.path.basename(x) for x in giong])
            DONG_CO.gui(c["id"], loi_c, nang=True)
            con.append(c["id"])
        except Exception as e:
            ly = _ly_do_loi(e)
            print(f"lô {vid}: video {i + 1}/{n} chưa gửi được: {ly}", flush=True)
            if c:
                con_hong.append(c["id"])
                D.them_tin(c["id"], "loi", f"Video {i + 1}/{n} ({os.path.basename(p_)}) CHƯA được gửi cho Claude: {ly}. "
                                           "Gửi lại video này ở đây khi đã khắc phục.")
            con_lai = [os.path.basename(x) for x in lo[i + 1:]]
            break
    if not con:                                   # không video nào chạy → không để việc con mồ côi, tin cha không ghi
        for x in con_hong:
            try:
                D.xoa_viec(x)
            except Exception as e:
                print(f"lô {vid}: không xoá được việc con {x}: {e}", flush=True)
        raise ValueError(f"Chưa tách được lô {n} video: {ly} — nội dung vẫn còn trong ô soạn.")
    D.them_tin(vid, "nguoi_dung", noi, tep=[os.path.basename(x) for x in tep],
               thu_muc=[os.path.basename(x.rstrip("\\/")) or x for x in thu], **({"ma_tin": ma_tin} if ma_tin else {}))
    k = DONG_CO.tai.toi_da_nang()
    D.them_tin(vid, "he_thong", f"Đã tách thành {len(con)} việc riêng (mỗi video một phiên AI) — máy này chạy {k} video cùng lúc, "
                                "video còn lại tự chạy khi có chỗ trống. Trong lúc AI của video này nghĩ, máy dựng video kia — "
                                "nhanh gần gấp đôi làm lần lượt. Theo dõi từng video ở cột trái.")
    if con_hong or con_lai:
        D.them_tin(vid, "loi", f"Lô {n} video mới chạy được {len(con)} video. Dừng ở video {len(con) + 1}: {ly}."
                               + (f" Chưa tạo việc cho: {', '.join(con_lai)}." if con_lai else "")
                               + " Gửi lại các video còn thiếu khi đã khắc phục.")
    D.sua_viec(vid, lambda v: (v.__setitem__("ten", f"Lô {n} video — {noi[:40]}"), v.__setitem__("con", con + con_hong)))
    _don_truoc_dung(vid)                                  # 1.2.21: ổ thấp → dọn trước khi dựng
    return {"ok": True, "tach": con, **({"loi": ly, "chua_chay": n - len(con)} if (con_hong or con_lai) else {})}


def _cong_truoc_gui(dang_do=False):
    """1.4.0 (rà soát N7): hai cổng đầu của gui_tin, dùng chung cho thẻ Đạo diễn (dao_dien_kenh.bat_dau): có bản BẮT BUỘC đã tải đủ →
    phải cập nhật (việc đang dở vẫn trả lời được: dang_do); máy đang tự sửa đúng thứ cần (Python, ffmpeg, thư viện…) → chưa gửi."""
    cn = D._CACHE.get("cn", (0, None))[1] or {}
    if cn.get("co_moi") and cn.get("bat_buoc") and not dang_do:   # 1.2.19 (Thêm 5): có bản mới → phải cập nhật mới dùng tiếp (việc đang dở vẫn trả lời được)
        # 1.2.23 (T2-06): CHỈ khoá khi gói đã tải đủ (cài còn vài giây) — chưa đủ thì tải nền và cho gửi tiếp (mạng yếu
        # không còn bị khoá chờ một lần tải không bao giờ xong)
        if cn_da_tai(cn.get("ban")):
            raise ValueError(f"Có bản Studio mới {cn.get('ban') or ''} — bắt buộc cập nhật trước khi dùng tiếp (bấm “Cập nhật ngay” "
                             "ở bảng trên; gói đã tải sẵn, cài chỉ vài giây).")
        try:
            cn_bat_dau(cai=False, ly_do="bản bắt buộc — tải nền")
        except Exception as e:
            _nk(f"cập nhật: không bật được tải nền ({type(e).__name__}: {e})")
    chan = bs_muc_chan_gui()          # 1.2.23 (T1-07): chỉ chặn khi đang sửa đúng thứ việc dựng cần (ffmpeg, Python, thư viện…)
    if chan:
        raise ValueError(f"Studio đang sửa {', '.join(chan)} cho máy — việc dựng cần mục này nên chưa gửi được "
                         f"({bs_dang_sua_chu()}). Nội dung vẫn còn trong ô soạn: gửi lại khi chấm «Máy» hết vàng.")


def gui_tin(vid, b, ma_tin=None):
    """POST /api/viec/<id>/gui (thân route cũ, 1.2.23 tách ra để chống trùng theo ma_tin) → dict trả giao diện. Lỗi đầu vào / cổng → ValueError."""
    _cong_truoc_gui(vid in DONG_CO.chay or bool((D.doc_viec(vid) or {}).get("cho_tra_loi")))
    noi = str(b.get("noi_dung") or "")[:12000]
    tep = [str(x) for x in (b.get("tep") or [])][:20]
    kho = [x for x in (b.get("kho") or []) if isinstance(x, dict)][:30]
    def _tep_that(x):
        """1.4.2 (L02-7): đường lệch dạng NFC/NFD (tệp chép từ macOS / ổ ngoài) vẫn nhận — trước bị bỏ im lặng"""
        x = str(x or "")
        for y in dict.fromkeys((x, unicodedata.normalize("NFC", x), unicodedata.normalize("NFD", x))):
            if y and os.path.isfile(y):
                return y
        return None

    giong = [y for y in (_tep_that(x) for x in (b.get("giong") or [])) if y][:8]

    def ds_(k, n=40):
        return [os.path.normpath(y) for y in (_tep_that(x) for x in (b.get(k) or [])) if y][:n]
    anh, am, tl, mau = ds_("anh"), ds_("am"), ds_("tai_lieu", 12), ds_("mau", 3)
    lut, font = ds_("lut", 6), ds_("font", 12)
    thu = [os.path.normpath(str(x)) for x in (b.get("thu_muc") or []) if os.path.isdir(str(x))][:5]
    them_da_chon([x for x in tep if not la_unc(x) and os.path.exists(x)] + giong + anh + am + tl + mau + lut + font + thu)
    if not noi.strip() and not tep and not kho and not giong and not (anh or am or tl or mau or thu or lut or font):
        raise ValueError("chưa có nội dung")
    _kiem_cong_gui()          # 1.2.23 (T1-11): MỌI cổng của DONG_CO.gui (bản quyền trực tiếp, Claude sẵn sàng) kiểm TRƯỚC khi ghi tin
    if dao_dien_kenh.la_viec(D.doc_viec(vid)):            # việc Đạo diễn kênh: không sổ sự kiện dựng, không tách lô, không lời dặn dựng
        return dao_dien_kenh.gui_tiep(sys.modules[__name__], vid, b, ma_tin)
    hs_tin = (D.doc_viec(vid) or {}).get("ho_so")
    # 1.3.0: tin khách vào SỔ SỰ KIỆN của hồ sơ TRƯỚC khi gọi AI — góp ý mặc định được nhớ, AI hỏng giữa chừng vẫn còn nguyên văn
    sk_tin = nao_noi.ghi_tin(vid, hs_tin, noi, list(tep) + list(thu), ma_tin)
    # 1.4.0 (rà soát N5): «Thông số dựng» (genos.js) gửi trong trường RIÊNG — chỉ cho video này: KHÔNG vào sổ sự kiện / bộ não kênh
    # (ghi_tin ở trên chỉ nhận lời khách gõ), ghép vào lời cho AI và tin hiển thị SAU khi đã ghi sổ. Cắt riêng, không bị noi[:12000] cắt mất.
    ts = str(b.get("thong_so") or "").strip()[:6000]
    if ts:
        noi = (noi + "\n\n" if noi.strip() else "") + ts
    che_do = "nhanh" if b.get("nhanh") else None        # 1.3: công tắc "⚡ Làm nhanh" trong khung chat
    if che_do or D.doc_viec(vid).get("che_do"):
        D.sua_viec(vid, lambda v: v.__setitem__("che_do", che_do))
    # 1.2.21: form Đơn giản đã ghi rõ vai từng clip → không dò chữ trong ghi chú để tách việc; đường cũ giữ nguyên
    lo = None if b.get("don_gian") is True else tach_lo_ai(vid, noi, tep, thu)
    if isinstance(lo, dict) and lo.get("hoi"):
        # 1.4.2 (L07-10): nhiều video mà chưa rõ tách thế nào → HỎI, không dồn cả lô vào một phiên AI (mỗi lần gọi đọc lại cả ngữ cảnh)
        D.them_tin(vid, "nguoi_dung", noi, tep=[os.path.basename(x) for x in tep],
                   thu_muc=[os.path.basename(x.rstrip("\\/")) or x for x in thu], **({"ma_tin": ma_tin} if ma_tin else {}))
        D.them_tin(vid, "claude", f"Em thấy {lo.get('so_video')} video nhưng chưa chắc cách chia việc: {lo['hoi']}\n\n"
                                  "Anh/chị trả lời giúp em (ví dụ «mỗi video một bài» hoặc «gộp tất cả thành một video») rồi em làm ngay.")
        D.sua_viec(vid, lambda v: v.__setitem__("cho_tra_loi", True))
        return {"ok": True, "hoi": True}
    if lo:                    # 1.3: nhiều video → mỗi video một việc riêng (phiên AI riêng), chạy song song theo sức máy
        kq_lo = gui_lo(vid, lo, noi, tep, kho, giong, anh, am, tl, mau, thu, lut, font, che_do, b.get("mau_muc"), ma_tin=ma_tin)
        nao_noi.thu_thu_nen(hs_tin)                       # tin của việc cha (không có lượt AI) → thủ thư phân loại nền
        return kq_lo
    # 1.2.23 (T1-11): soạn lời (chuyển tài liệu, cấp thư mục) TRƯỚC khi ghi tin — lỗi ở bước này không để lại tin "ma"
    loi_ = soan_loi(noi, tep, kho, giong, chuan_bi_them(vid, tep, giong, anh, am, tl, mau, thu, lut, font, mau_muc=b.get("mau_muc")))
    loi_ += nao_noi.dau_ma(sk_tin)
    D.them_tin(vid, "nguoi_dung", noi, tep=[os.path.basename(x) for x in tep],
               kho=[{"loai": k.get("loai"), "ten": k.get("ten")} for k in kho],
               giong=[os.path.basename(x) for x in giong],
               anh=[os.path.basename(x) for x in anh], am=[os.path.basename(x) for x in am],
               tai_lieu=[os.path.basename(x) for x in tl], mau=[os.path.basename(x) for x in mau],
               lut=[os.path.basename(x) for x in lut], font=[os.path.basename(x) for x in font],
               thu_muc=[os.path.basename(x.rstrip("\\/")) or x for x in thu], **({"ma_tin": ma_tin} if ma_tin else {}))
    if b.get("nang") or dong_co.NANG.search(loi_):
        _don_truoc_dung(vid)                                  # 1.2.21: việc dựng + ổ thấp → dọn a→b trước, báo một dòng
    _gui_hoac_bao(vid, loi_)
    return {"ok": True}


MEDIA_KHUC = 1 << 18          # 256 KB mỗi lần mở-đọc-đóng (T3-10)


class XuLy(BaseHTTPRequestHandler):
    server_version = "Studio/2"
    timeout = 120          # 1.4.2 (L10-8): socket chờ tối đa 120 s mỗi lần đọc/ghi — request hứa Content-Length lớn hơn thân thật không treo luồng mãi

    def log_message(self, fmt, *a):
        if not self.path.startswith(("/api/tong-quan", "/api/viec/", "/media")):
            _nk("%s %s" % (time.strftime("%Y-%m-%d %H:%M:%S"), fmt % a))      # T1-14 vòng 2; 1.4.2 (L10-14): có ngày

    def host_ok(self):
        return (self.headers.get("Host") or "").split(":")[0] in ("127.0.0.1", "localhost")

    def json_(self, o, ma=200):
        b = json.dumps(o, ensure_ascii=False).encode("utf-8")
        self.send_response(ma)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(b)

    def loi(self, ma, tb):
        self.json_({"loi": tb}, ma)

    def tep(self, p, cache=False):
        try:
            n = os.path.getsize(p)
        except OSError:
            return self.loi(404, "không thấy file")
        mt = mimetypes.guess_type(p)[0] or "application/octet-stream"
        a, b, ma = 0, n - 1, 200
        m = re.match(r"bytes=(\d*)-(\d*)", self.headers.get("Range") or "")
        if m and not m.group(1) and not m.group(2):
            m = None                                 # 1.4.2 (L09-15): «bytes=-» vô nghĩa → bỏ qua Range, trả 200 cả tệp (trước: 400)
        if m and n:
            if m.group(1):
                a = int(m.group(1)); b = int(m.group(2)) if m.group(2) else n - 1
            else:
                a = max(0, n - int(m.group(2)))
            b = min(b, n - 1)
            if a > b:
                self.send_response(416); self.send_header("Content-Range", f"bytes */{n}"); self.end_headers(); return
            ma = 206
        self.send_response(ma)
        self.send_header("Content-Type", mt)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(b - a + 1 if n else 0))
        if ma == 206:
            self.send_header("Content-Range", f"bytes {a}-{b}/{n}")
        self.send_header("Cache-Control", "max-age=86400" if cache else "no-cache")
        self.end_headers()
        if self.command == "HEAD" or not n:
            return
        # 1.2.23 (T3-10): KHÔNG giữ tệp mở suốt lúc truyền — trình duyệt tạm dừng video giữ kết nối rất lâu, mà open() của Python trên
        # Windows không có FILE_SHARE_DELETE → bước nối của lần dựng mới (os.replace thành phẩm) ném WinError 5/32 ở giây cuối. Mỗi khúc:
        # mở → đọc → ĐÓNG rồi mới ghi ra mạng (lúc ghi bị chặn vì trình duyệt chưa cần thêm thì tệp không bị giữ). Tệp bị thay giữa chừng
        # (cỡ / mtime đổi) → dừng phản hồi này (đóng kết nối); trình duyệt hỏi lại Range và nhận tệp mới, không ghép lẫn hai bản.
        try:
            st0 = os.stat(p)
            dau = (n, st0.st_mtime_ns)                # n = cỡ đã ghi vào Content-Length
        except OSError:
            self.close_connection = True
            return
        vt, con = a, b - a + 1
        try:
            while con > 0:
                try:
                    st = os.stat(p)
                    if (st.st_size, st.st_mtime_ns) != dau:
                        self.close_connection = True
                        return
                    with open(p, "rb") as f:
                        f.seek(vt)
                        k = f.read(min(MEDIA_KHUC, con))
                except OSError:                       # tệp vừa bị xoá / đang được thay → dừng phản hồi này
                    self.close_connection = True
                    return
                if not k:
                    break
                self.wfile.write(k)
                vt += len(k); con -= len(k)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    def body(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > 4_000_000:
            raise ValueError("dữ liệu quá lớn")
        return json.loads(self.rfile.read(n) or b"{}")

    def do_HEAD(self):
        self.do_GET()

    # ---- 1.2.23 (T1-14): mọi lỗi của một request đều thành MỘT phản hồi JSON tiếng Việt (không còn đóng kết nối im lặng →
    # giao diện chỉ thấy «Failed to fetch»). Lỗi đã biết (LoiTraVe), hết giờ chờ (504), ổ đầy (507), không có quyền tệp, lỗi lạ (500
    # kèm mã ngắn) — traceback đầy đủ ghi server.log theo mã đó.
    def send_response(self, *a, **k):
        self._da_tra = True
        super().send_response(*a, **k)

    def _bao_ve(self, fn, p):
        self._da_tra = False
        try:
            return fn()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            return                                     # trình duyệt đã đóng kết nối — không còn ai để trả lời
        except LoiTraVe as e:
            return self._tra_loi(e.ma, e.chu, p, e)
        except Exception as e:
            return self._tra_loi(*_mo_ta_loi(e, _ten_viec(self.command, p)), p, e)

    def _tra_loi(self, ma_http, chu, p, e):
        import traceback
        if ma_http >= 500:                            # T1-14 vòng 2: _nk không ném — ổ đầy (507) vẫn trả được câu lỗi
            try:
                vet = "".join(traceback.format_exception(type(e), e, e.__traceback__))
            except Exception as e2:
                vet = f"(không lấy được traceback: {type(e2).__name__})"
            _nk(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] LỖI {self.command} {p} → {ma_http}: {chu}\n" + vet)
            # 1.2.23 (BAO-LOI): lỗi của Studio → hàng chờ báo lỗi. Bỏ ổ đầy (507, do máy khách) và hết giờ chờ máy chủ ngoài đã biết
            # (LoiTraVe 504 — mạng). Ngoại lệ lạ (500), hộp chọn hỏng (503)… thì báo.
            if ma_http != 507 and not (isinstance(e, LoiTraVe) and ma_http == 504):
                m = re.match(r"/api/viec/([a-z0-9-]+)", p or "")
                bl_ghi_ngoai_le(e, buoc=f"{self.command} {_duong_chung(p)} → {ma_http}", viec=m.group(1) if m else "")
        if getattr(self, "_da_tra", False):           # đã gửi đầu phản hồi rồi → chỉ ghi nhật ký được
            return
        try:
            them = getattr(e, "them", None)
            if isinstance(them, dict) and them:       # LoiTraVe kèm trường máy đọc (vd {"ma": "khong_co_hop_chon"}, B-06)
                return self.json_({**them, "loi": chu}, ma_http)
            return self.loi(ma_http, chu)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            return

    def do_GET(self):
        return self._bao_ve(self._get, urllib.parse.urlparse(self.path).path)

    def do_POST(self):
        return self._bao_ve(self._post, urllib.parse.urlparse(self.path).path)

    def nguon_ok(self, nguon):
        """1.4.2 (L10-11): Origin/Referer phải là CHÍNH Studio (đúng cả cổng) hoặc trang Kho của nó — trang của chương trình khác
        chạy trên 127.0.0.1:<cổng khác> không được gọi"""
        try:
            u = urllib.parse.urlparse(nguon)
        except ValueError:
            return False
        if u.hostname not in ("127.0.0.1", "localhost"):
            return False
        try:
            ck = cong_kho()                      # 1.4.2: cổng kho THẬT (có thể là cổng riêng khi cổng cài đặt bị Studio khác giữ)
        except Exception:
            ck = 4789
        return (u.port or 80) in (CONG, ck)

    def lien_trang_ok(self, p):
        """1.4.2 (L09-1/L10-1/L10-6): GET có tác dụng phụ hoặc trả dữ liệu riêng (API, /media, ảnh thu nhỏ) chỉ nhận khi trình duyệt
        báo cùng nguồn (Sec-Fetch-Site same-origin/none) — trang web lạ chèn <img>/<video> trỏ vào đây bị chặn.
        Công cụ không gửi Sec-Fetch-Site (curl, MCP, mo.py) vẫn được — họ đã chạy trên máy này."""
        if not (p.startswith("/api/") or p == "/media"):
            return True
        sfs = (self.headers.get("Sec-Fetch-Site") or "").lower()
        if sfs in ("", "same-origin", "none"):
            return True
        if sfs == "same-site":                       # trang Kho (cổng kho) nhúng ảnh/âm thanh của Studio
            return self.nguon_ok(self.headers.get("Origin") or self.headers.get("Referer") or "")
        return False

    def _get(self):
        if not self.host_ok():
            return self.loi(403, "chỉ mở được từ máy này")
        if not self.lien_trang_ok(urllib.parse.urlparse(self.path).path):
            return self.loi(403, "nguồn gọi không hợp lệ")
        u = urllib.parse.urlparse(self.path)
        q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
        p = u.path
        try:
            if p.startswith("/api/v4/"):                     # 1.3.0: trình chỉnh sửa
                return _v4api().get(self, p, q)
            if p.startswith("/api/chan-doan/tai/"):          # T1-14 vòng 2: gói chẩn đoán giữ trong bộ nhớ (ổ đầy)
                ten = p.rsplit("/", 1)[-1]
                if not CHAN_DOAN_RAM["b"] or ten != CHAN_DOAN_RAM["ten"]:
                    return self.loi(404, "Gói chẩn đoán này không còn trong bộ nhớ Studio — bấm «Xuất gói chẩn đoán» lại.")
                b = CHAN_DOAN_RAM["b"]
                self.send_response(200)
                self.send_header("Content-Type", "application/zip")
                self.send_header("Content-Disposition", f'attachment; filename="{CHAN_DOAN_RAM["ten"]}"')
                self.send_header("Content-Length", str(len(b)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(b)
                return
            if p == "/api/ping":
                # 1.2.23 (C-02): kèm ma_data (định danh thư mục dữ liệu ≈ tài khoản) + phiên bản — mo.py / bộ cài phân biệt Studio của
                # tài khoản khác và biết máy chủ cũ còn chạy sau khi chép bản mới
                return self.json_(ping())
            if p == "/api/tong-quan":
                bs_kiem()
                ht = D.he_thong()
                if isinstance(ht, dict) and "ban_quyen" in ht:
                    ht["ban_quyen"] = _bq_hien(ht["ban_quyen"])               # 1.2.23 (C-21): thiếu thư viện ≠ gói bị sửa
                if isinstance(ht, dict) and (CN["dang"] or CN.get("ket_qua") or CN.get("tai_du")):
                    # 1.2.23 (T2-06/T2-07): lượt cập nhật đang chạy (bất kỳ tab nào bấm) + tiến độ tải → mọi tab cùng thấy
                    ht["cap_nhat"] = {**(ht.get("cap_nhat") if isinstance(ht.get("cap_nhat"), dict) else {}), **cn_trang_thai()}
                ht["o_dia"] = D._nho("o_dia", 60, don_rac.o_dia)            # 1.2.21: chân cột trái đỏ khi ổ dự án < 10 GB
                ht["o_trong_toi_thieu_gb"] = don_rac.cau_hinh()["o_trong_toi_thieu_gb"]
                return self.json_({"he_thong": ht, "dong_co": DONG_CO.trang_thai(),
                                   "ho_so": D.ds_ho_so(), "dang_dung": D.ho_so_dang_dung(),
                                   "phieu": D.phieu(q.get("viec")), "phieu_ds": D.ds_phieu(q.get("viec")),
                                   "phieu2_ds": D.ds_phieu2(q.get("viec")),
                                   "moc_viec": D.dau_moc_viec(),
                                   # T1-14 vòng 2: server.log không ghi được (ổ đầy / bị khoá) — giao diện có thể báo
                                   "nhat_ky": {"loi": NHAT_KY["loi"], "chu": NHAT_KY["chu"], "luc": NHAT_KY["luc"]},
                                   "bac_si": {"kq": BS["kq"], "dang_kiem": BS["dang_kiem"],
                                              "dang_sua": BS["dang_sua"], "log": BS["log"][-60:],
                                              # 1.2.23 (T1-07): tiến độ + trần để giao diện hiện % / thời gian và nút Huỷ (POST /api/bac-si/huy)
                                              "tien_do": {k: v for k, v in (BS.get("tien_do") or {}).items() if k in ("xong", "tong", "dang")},
                                              "bat_dau": BS.get("bat_dau") or 0, "tran_giay": BS.get("tran") or 0,
                                              "chan_gui": bs_muc_chan_gui(), "ket_qua": BS.get("ket_qua") or ""},
                                   # 1.2.23 (T1-19): hộp chọn tệp của máy đang mở (giao diện báo "có thể nằm sau cửa sổ này" + nút Huỷ)
                                   "hop_chon": {"mo": bool(CHON.get("proc")), "tu": CHON.get("luc") or 0},
                                   # 1.2.23 (K-07): lập chỉ mục kho chạy NỀN (không chặn gửi việc) — giao diện có thể hiện một dòng
                                   "lap_kho": {"dang": lap_kho_dang_chay(), "tu": LAP_KHO.get("luc") or 0,
                                               "ly_do": LAP_KHO.get("ly_do") or "", "ket_qua": LAP_KHO.get("ket_qua") or ""}})
            if p == "/api/dieu-khoan":                    # 1.2.22
                return self.json_(D.dieu_khoan())
            if p == "/api/bao-loi":                       # 1.2.23 (BAO-LOI): trạng thái + 20 báo cáo chờ gửi (đúng nội dung sẽ gửi)
                return self.json_(bl_trang_thai())
            if p == "/api/so-do":                         # 1.2.25 (SỐ ĐO): token / lượt trên máy + trạng thái gửi
                return self.json_(sd_trang_thai())
            if p == "/api/thay-doi":                      # 1.2.25: «có gì mới» cho tab Phiên bản
                return self.json_(thay_doi())
            if p == "/api/cai-dat":
                return self.json_({**D.cai_dat_cong_khai(), "ten_model": D.TEN_MODEL, "toi_da_nang": DONG_CO.tai.toi_da_nang(),
                                   "luong": os.cpu_count() or 1, "ram_gb": round(DONG_CO.tai.ram_trong_gb()[1] or 0, 1)})
            if p == "/api/khoi-dau":
                # 1.2.23 (C-26/C-27): bỏ "bo" (bộ phong cách mẫu của người bán — đã gỡ khỏi gói và khỏi lựa chọn tạo hồ sơ)
                return self.json_({"ten_buoc": D.ten_buoc(), "kho": dem_kho(),
                                   "buoc2": D.buoc2(), "phong_cach_nhanh": D.phong_cach_nhanh(), "cong_kho": cong_kho()})
            if p == "/api/cau-hinh-kho":                  # 1.2.21 (A6): cấu hình kho mới cau-hinh.json → v3.kho
                return self.json_(cau_hinh_kho())
            if p == "/api/may":                           # 1.2.21 (1b): bản kê năng lực máy
                return self.json_(thong_tin_may())
            if p == "/api/don-rac":                       # 1.2.21 (1h): quét rác (nhớ 60 s; ?moi=1 quét lại)
                ds = don_rac.quet(moi=q.get("moi") == "1")
                muc = sorted(ds, key=lambda x: -x["mb"])[:300]
                try:
                    cb = don_rac.cac_ban_dung_luong()             # 1.4.0: các bản đã giao được giữ — chỉ báo
                except Exception:
                    cb = None
                return self.json_({"o": don_rac.o_dia(), "cau_hinh": don_rac.cau_hinh(), "tom_tat": don_rac.tom_tat(ds), "muc": muc,
                                   "so_muc": len(ds), "cac_ban": cb})
            m = re.fullmatch(r"/api/ho-so/([\w-]+)", p)
            if m:
                return self.json_(D.chi_tiet_ho_so(m.group(1)))
            if p == "/api/ky-thuat-vien":                 # 1.3.0: lần chỉnh cấu hình gần nhất của kỹ thuật viên AI
                import ky_thuat_vien
                return self.json_(ky_thuat_vien.trang_thai())
            m = re.fullmatch(r"/api/ho-so/([\w-]+)/dao-dien/lich", p)
            if m:                                   # 1.4.2: lịch tự động của Đạo diễn (2 lịch mặc định, sửa ở trang Lịch)
                import lich_dao_dien as LDD
                D.chi_tiet_ho_so(m.group(1))
                return self.json_(LDD.doc(m.group(1)))
            m = re.fullmatch(r"/api/ho-so/([\w-]+)/dao-dien", p)
            if m:                                   # 1.3.0: khối «Đạo diễn kênh» — bảng việc + trạng thái Bộ não Đạo diễn
                if q.get("phieu"):                             # phiếu Word để điền tay rồi nhập lại (góc «Bộ não của kênh»)
                    D.chi_tiet_ho_so(m.group(1))
                    return self.tep(dao_dien_kenh.p_phieu())
                return self.json_(dao_dien_kenh.bang(m.group(1)))
            m = re.fullmatch(r"/api/ho-so/([\w-]+)/bo-nao", p)
            if m:                                   # 1.3.0 (A6): tab «Bộ não kênh»
                return self.json_(bo_nao_xem(m.group(1)))
            m = re.fullmatch(r"/api/ho-so/([\w-]+)/hoc/([\w.-]+)\.jpg", p)
            if m:                                   # 1.2.15: ảnh so sánh gốc | máy dựng lại của một bài học
                return self.tep(os.path.join(D.CN, m.group(1), "hoc", m.group(2) + ".jpg"), cache=True)
            if p == "/api/viec":
                return self.json_(D.ds_viec(q.get("ho_so")))
            if p == "/api/tim-viec":                # 1.4.2 (V8-5): tìm cả nội dung chat
                return self.json_(D.tim_viec(q.get("q", ""), 20))
            m = re.fullmatch(r"/api/viec/([a-z0-9-]+)", p)
            if m:                                   # 1.4.3: thẻ video trỏ tệp đã bị dời / đổi tên thư mục → tự tìm lại theo dấu .du-an
                try:
                    return self.json_(dien_hoa.tim_lai_video(m.group(1), D.doc_viec(m.group(1))))
                except Exception as e:
                    print(f"tìm lại video lỗi: {type(e).__name__}: {e}", flush=True)
                    return self.json_(D.doc_viec(m.group(1)))
            if p == "/api/dien-hoa":                # 1.4.3: kịch bản phát lại quá trình dựng thật cho Diễn hoạ 3D (chỉ đọc)
                vid = q.get("viec", "")
                if not re.fullmatch(r"[a-z0-9-]{6,64}", vid or ""):
                    return self.loi(400, "mã việc không hợp lệ")
                return self.json_(dien_hoa.kich_ban(vid))
            if p == "/api/kho":
                return self.json_(tim_kho(q.get("loai", "nhac"), q.get("q", ""), int(q.get("trang", 0)),
                                          max(1, min(1000, int(q.get("n", 60))))))
            if p == "/api/cap-nhat":
                return self.json_(kiem_ban_moi())
            if p == "/api/giong":                       # 1.2.23 (A-07): hết giờ → 504 câu rõ (giao diện hiện lỗi mạng, không coi là chưa có khoá)
                rc, out = _chay_giong("trang-thai", toi_da=40, viec="hỏi trạng thái khoá giọng nói")
                return self.json_(_giong_json(out, {"co_khoa": False}))
            if p == "/api/giong/viec-cho":               # 1.2.23 (C-14): giọng đã gửi (đã trừ lượt) chưa lấy về
                return self.json_(giong_viec_cho())
            if p == "/api/giong/voices":
                rc, out = _chay_giong("voices", toi_da=40, viec="lấy danh sách giọng")
                j = _giong_json(out, [])
                return self.json_({"voices": j} if isinstance(j, list) else j)
            if p == "/api/thumb":
                # 1.4.2 (L09-1/L10-1): kiểm vùng TRƯỚC khi chạm đĩa — chặn UNC (\\máy\share → Windows mở SMB, lộ băm NTLM),
                # chỉ tệp trong vùng Studio đọc hoặc tệp khách đã tự chọn/gửi
                f = q.get("p", "")
                if la_unc(f) or not (media_hop_le(f, goc_duoc_doc()) or da_chon(f)):
                    return self.loi(403, "file nằm ngoài vùng Studio được đọc")
                a = anh_thu_nho(f)
                return self.tep(a, cache=True) if a else self.loi(404, "không có ảnh thu nhỏ")
            if p == "/media":
                f = q.get("p", "")
                # 1.4.2 (L09-2): kiểm vùng + UNC trước os.path.isfile (isfile trên \\máy\… đã mở kết nối SMB)
                if la_unc(f) or not (media_hop_le(f, goc_duoc_doc()) or (da_chon(f) and f.lower().endswith(DUOI_MEDIA))):
                    return self.loi(403, "file nằm ngoài vùng Studio được đọc")
                if not os.path.isfile(f):
                    return self.loi(404, "không thấy file")
                return self.tep(f, cache="v" in q)
        except KeyError:
            return self.loi(404, "không có")
        except ValueError as e:                       # 1.2.23 (T1-14): tham số sai (vd ?trang=abc) → 400, không đóng kết nối
            return self.loi(400, f"tham số không hợp lệ: {e}")
        if p.startswith("/api/"):
            return self.loi(404, "không có đường này")
        rel = p.lstrip("/") or "index.html"
        f = os.path.join(WEB, rel)
        if not trong(f, WEB) or not os.path.isfile(f):
            f = os.path.join(WEB, "index.html")
        return self.tep(f)

    def _post(self):
        if not self.host_ok():
            return self.loi(403, "chỉ mở được từ máy này")
        nguon = self.headers.get("Origin")
        if nguon and not self.nguon_ok(nguon):                       # 1.4.2 (L10-11): so cả cổng
            return self.loi(403, "nguồn gọi không hợp lệ")
        if not self.lien_trang_ok("/api/"):
            return self.loi(403, "nguồn gọi không hợp lệ")
        u = urllib.parse.urlparse(self.path)
        p = u.path
        if p == "/api/tai-len":
            return self.tai_len({k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()})
        if (self.headers.get("Content-Type") or "").split(";")[0].strip().lower() != "application/json":   # L10-11: đúng kiểu, không «chứa chuỗi»
            return self.loi(415, "cần JSON")
        try:
            b = self.body()
        except (ValueError, json.JSONDecodeError) as e:
            return self.loi(400, f"dữ liệu hỏng: {e}")
        if not isinstance(b, dict):                   # 1.2.23 (T1-14): "[]" / "5" → b.get nổ AttributeError
            return self.loi(400, "dữ liệu hỏng: cần một đối tượng JSON {…}")
        if p.startswith("/api/v4/"):                      # 1.3.0: trình chỉnh sửa
            return _v4api().post(self, p, b)
        try:
            return self.xu_ly_post(p, b)
        except KeyError:
            return self.loi(404, "không có")
        except (ValueError, RuntimeError) as e:
            return self.loi(400, str(e))

    def xu_ly_post(self, p, b):
        if p == "/api/ho-so":
            ten_kenh = str(b.get("kenh") or "").strip()
            if not ten_kenh:
                raise ValueError("cần tên kênh")
            if b.get("bo"):                       # 1.2.23 (C-26/C-27): bộ phong cách mẫu của người bán đã gỡ — hồ sơ luôn tạo trống
                raise ValueError("Studio không còn bộ phong cách mẫu — tạo hồ sơ trống rồi để Studio học từ video của chính kênh.")
            ma = D.tao_ho_so(ten_kenh, str(b.get("mau") or ""), ma=b.get("ma") or None,
                             gu=(b.get("gu") if isinstance(b.get("gu"), dict) else None))
            return self.json_({"ten": ma})
        m = re.fullmatch(r"/api/ho-so/([\w-]+)", p)
        if m:
            D.sua_ho_so(m.group(1), b.get("cau_hinh"), b.get("phong_cach"), b.get("anh_bia"), b.get("nguon_hoc"))
            return self.json_(D.chi_tiet_ho_so(m.group(1)))
        m = re.fullmatch(r"/api/ho-so/([\w-]+)/dao-dien/lich", p)
        if m:                                       # 1.4.2: sửa lịch / chạy ngay / bật chạy khi Studio tắt
            import lich_dao_dien as LDD
            return self.json_(LDD.cap_nhat(m.group(1), b))
        m = re.fullmatch(r"/api/ho-so/([\w-]+)/dao-dien", p)
        if m:                                       # 1.3.0: bấm «Bắt đầu» ở một thẻ Đạo diễn kênh → việc mới loai dao_dien
            return self.json_(dao_dien_kenh.bat_dau(sys.modules[__name__], m.group(1), b))
        m = re.fullmatch(r"/api/ho-so/([\w-]+)/hoc", p)
        if m:
            hs = m.group(1)
            links = [str(x).strip() for x in (b.get("links") or []) if re.match(r"https?://", str(x).strip())]
            tep = [os.path.normpath(str(x)) for x in (b.get("tep") or []) if str(x).lower().endswith(DUOI_VIDEO) and os.path.isfile(str(x))]
            if not links and not tep:
                raise ValueError("chưa có video nào — dán link TikTok/Facebook/YouTube hoặc chọn video trên máy")
            D.chi_tiet_ho_so(hs)
            # 1.2.15: mỗi lần học một thư mục riêng trong dữ liệu Studio; nguon.txt = link + đường dẫn video máy (bộ học tự tải/gắn)
            thu = os.path.join(D.DATA, "hoc", hs, time.strftime("%Y%m%d-%H%M%S"))
            os.makedirs(thu, exist_ok=True)
            D.ghi_chu(os.path.join(thu, "nguon.txt"), "\n".join(links + tep) + "\n")     # 1.2.23 (T1-06): ghi nguyên tử, đóng tệp
            nguon = links + [os.path.basename(x) for x in tep]
            v = D.tao_viec(hs, f"Học từ {len(nguon)} video", loai="hoc")
            D.them_tin(v["id"], "nguoi_dung", f"Học từ {len(nguon)} video cho hồ sơ này", links=links)
            loi_ = loi_hoc_v3(hs, links + tep, thu, str(b.get("ghi_chu") or ""))   # 1.3
            DONG_CO.gui(v["id"], loi_)
            return self.json_(v)
        m = re.fullmatch(r"/api/ho-so/([\w-]+)/hoc/([\w.-]+)", p)
        if m:                                       # 1.2.15: bật / tắt / xoá một bài trong thư viện học
            D.sua_bai_hoc(m.group(1), m.group(2), bat=b.get("bat"), xoa=bool(b.get("xoa")))
            return self.json_(D.chi_tiet_ho_so(m.group(1)))
        if p == "/api/viec":
            hs = str(b.get("ho_so") or "")
            D.chi_tiet_ho_so(hs)
            return self.json_(D.tao_viec(hs))
        m = re.fullmatch(r"/api/viec/([a-z0-9-]+)/sang-dung", p)
        if m:                                       # 1.4.2 (4.4): Đạo diễn → việc dựng mới (câu lệnh + clip)
            return self.json_(dao_dien_kenh.sang_dung(sys.modules[__name__], m.group(1), b))
        m = re.fullmatch(r"/api/viec/([a-z0-9-]+)/tim-lai", p)
        if m:                                       # 1.4.2 (5.3): «Chỉ chỗ mới» cho video đã dời
            tm = os.path.normpath(str(b.get("thu_muc") or ""))
            if la_unc(tm):
                raise ValueError("không dùng đường mạng")
            n = dien_hoa.chi_cho_moi(m.group(1), tm)
            them_da_chon([tm])
            return self.json_({"ok": True, "so": n, "viec": D.doc_viec(m.group(1))})
        m = re.fullmatch(r"/api/viec/([a-z0-9-]+)/(gui|dung|xoa|doi-ten)", p)
        if m:
            vid, lenh = m.groups()
            if lenh == "gui":
                # 1.2.23 (T1-10): mỗi tin một lần — cùng ma_tin (tab thứ hai, gửi lại sau khi quá hạn) không ghi tin / xếp lượt Claude mới
                return self.json_(gui_mot_lan(vid, _ma_tin(b), lambda: gui_tin(vid, b, _ma_tin(b))))
            if lenh == "dung":
                return self.json_({"ok": DONG_CO.dung(vid)})
            if lenh == "xoa":
                DONG_CO.dung(vid)
                da_xoa = None
                if b.get("xoa_du_an"):                                    # 1.2.21: ô "xoá cả thư mục dự án và bản tải lên"
                    da_xoa = don_rac.xoa_cua_viec(vid, dong_co._du_an_cua(vid))
                D.xoa_viec(vid)
                try:
                    don_rac.xoa_dao_dien(vid)                             # 1.4.0: tệp Đạo diễn kênh của việc (ảnh thẻ, .ics…)
                except Exception as e:
                    print(f"xoá việc {vid}: chưa dọn được tệp Đạo diễn: {type(e).__name__}: {e}", flush=True)
                return self.json_({"ok": True, "da_xoa": da_xoa})
            ten = str(b.get("ten") or "").strip()[:80]
            D.sua_viec(vid, lambda v: v.__setitem__("ten", ten or v["ten"]))
            return self.json_({"ok": True})
        if p == "/api/bac-si/kiem":
            bs_kiem(ep=True)
            return self.json_({"ok": True})
        if p == "/api/bac-si/sua":
            muc = [str(x) for x in (b.get("muc") or []) if re.fullmatch(r"[a-z0-9_]{1,30}", str(x))] or None
            if muc:
                # 1.2.23 (B-19): khi chọn rõ mục, bac_si.sua(chi) SỬA cả mục tuỳ chọn (kiểm trả None) — trên macOS k_git trả None
                # («không cần») nên sua(["git"]) sẽ đi tải Git for Windows (.exe). Chỉ Windows mới được sửa mục git.
                bo = [m for m in muc if m in BS_CHI_WINDOWS and not D.WIN]
                muc = [m for m in muc if m not in bo]
                if not muc:
                    return self.json_({"ok": False, "loi": f"Mục {', '.join(bo)} chỉ dùng trên Windows — máy này không cần sửa."})
            bs_sua(muc)
            return self.json_({"ok": True, "tran_giay": BS.get("tran") or 0})
        if p == "/api/bac-si/huy":                       # 1.2.23 (T1-07): dừng lượt sửa đang chạy
            return self.json_({"ok": bs_huy()})
        if p == "/api/tai-mau":
            return self.json_(tai_video_mau(b.get("url")))
        if p == "/api/chon-tep":
            ds = chon_tep(b.get("loai") or "video")
            them_da_chon(ds)                              # 1.4.2: khách tự chọn → ảnh thu nhỏ / phát được dù ngoài vùng mặc định
            return self.json_({"tep": ds, "chi_tiet": [{"duong_dan": x, "ten": os.path.basename(x.rstrip("\\/")) or x,
                                                        "loai": "thu_muc" if os.path.isdir(x) else loai_tep(x)} for x in ds]})
        if p == "/api/chon-tep/huy":                      # 1.2.23 (T1-19): đóng hộp chọn đang mở (khách không thấy nó)
            return self.json_({"ok": chon_huy()})
        if p == "/api/cai-dat":                           # 1.2.21 (1a): mọi khoá kiểm ở D.kiem_cai_dat — sai → 400
            cd = D.luu_cai_dat(D.kiem_cai_dat(b))
            D._CACHE.pop("o_dia", None)
            cd = dict(cd); cd["co_khoa_api"] = bool(cd.pop("khoa_api", ""))      # 1.3.0 (L4): không trả khoá API thật về trình duyệt
            return self.json_({**cd, "ten_model": D.TEN_MODEL, "toi_da_nang": DONG_CO.tai.toi_da_nang()})
        if p == "/api/bao-loi":                           # 1.2.23 (BAO-LOI): {bat: true|false} bật/tắt · {gui: true} gửi ngay
            return self.json_(bl_dat(b))
        if p == "/api/so-do":                             # 1.2.25 (SỐ ĐO): {bat: true|false} · {gui: true}
            return self.json_(sd_dat(b))
        if p == "/api/cau-hinh-kho":                      # 1.2.21 (A6): ghi v3.kho vào cau-hinh.json (đọc-sửa-ghi); kho server đọc lúc bật → đổi xong mở lại Studio
            return self.json_(luu_cau_hinh_kho(b))
        if p == "/api/may/do-lai":                        # 1.2.21 (1b): nút "Đo lại máy" / "Thử lại GPU" (~55 s)
            return self.json_(do_lai_may())
        if p in ("/api/ky-thuat-vien/chay", "/api/ky-thuat-vien/hoan-tac"):
            import ky_thuat_vien
            if p.endswith("hoan-tac"):
                return self.json_({"ok": ky_thuat_vien.hoan_tac()})
            return self.json_(ky_thuat_vien.chay("khách bấm chạy"))
        m = re.fullmatch(r"/api/ho-so/([\w-]+)/bo-nao/(sua|dan|xuat|nhap|phan-loai)", p)
        if m:                                             # 1.3.0 (A6): sửa / gỡ / xác nhận thẻ · dặn thêm · xuất / nhập · phân loại ngay
            return self.json_(bo_nao_lam(m.group(1), m.group(2), b))
        m = re.fullmatch(r"/api/ho-so/([\w-]+)/gop-y", p)
        if m:                                             # 1.2.21 (A4): góp ý kênh → v3/hoc/gop_y.gop_y → quyết định kênh (AI chuyển; không AI → "Cần AI…", không phải lỗi)
            cau = str(b.get("cau") or "").strip()[:600]
            if not cau:
                raise ValueError("chưa ghi góp ý")
            D.chi_tiet_ho_so(m.group(1))
            return self.json_(gop_y_kenh(m.group(1), cau, dung_ai=b.get("dung_ai", True) is not False))
        if p == "/api/don-rac":                           # 1.2.21 (1h): dọn — {nhom: "a"|["a","b"], ngay?, duong?: [...], xac_nhan?}
            nhom = b.get("nhom") or []
            nhom = list(nhom) if isinstance(nhom, (list, tuple)) else [c for c in str(nhom) if c in "abc"]
            if any(n not in ("a", "b", "c") for n in nhom):
                raise ValueError("nhóm phải là a, b hoặc c")
            duong = [str(x) for x in (b.get("duong") or [])][:500]
            if not nhom and not duong:
                raise ValueError("cần nhóm cần dọn (a/b/c) hoặc danh sách đường dẫn")
            ngay = b.get("ngay")
            if ngay is not None:
                try:
                    ngay = float(ngay)
                except (TypeError, ValueError):
                    raise ValueError("ngay phải là số")
                if ngay < 0:
                    raise ValueError("ngay phải ≥ 0")
            kq = don_rac.don(nhom, ngay=ngay, duong_ds=duong or None, xac_nhan=bool(b.get("xac_nhan")))
            D._CACHE.pop("o_dia", None)
            kq["o"] = don_rac.o_dia()
            return self.json_(kq)
        if p == "/api/giong/khoa":
            khoa = str(b.get("khoa") or "").strip()
            if not (20 <= len(khoa) <= 120):
                raise ValueError("khoá không hợp lệ")
            rc, out = _chay_giong("luu-khoa", toi_da=60, nhap=khoa + "\n", viec="kiểm và lưu khoá giọng nói")
            return self.json_(_giong_json(out, {"ok": rc == 0}))
        if p == "/api/giong/nghe-thu":
            # 1.2.11: nghe thử giọng — ưu tiên mẫu đóng kèm gói (không tốn lượt); giọng mới thì tạo 1 lần rồi lưu trên máy
            idx = str(b.get("voice") or "0")
            if not re.fullmatch(r"\d{1,4}", idx):
                raise ValueError("giọng không hợp lệ")
            ten = str(b.get("ten") or "")
            goc = os.path.join(D.SKILL, "v2", "giong-thu")
            ds = D.doc_json(os.path.join(goc, "danh-sach.json"), {}) or {}
            x = ds.get(idx) or {}
            if x.get("tep") and (not ten or x.get("ten") == ten) and os.path.isfile(os.path.join(goc, x["tep"])):
                return self.json_({"ok": True, "tep": os.path.join(goc, x["tep"]), "mat_luot": False})
            nho = os.path.join(D.DATA, "giong-thu"); os.makedirs(nho, exist_ok=True)
            ra = _tep_nghe_thu(nho, idx, ten)
            if os.path.isfile(ra) and os.path.getsize(ra) > 2000:
                return self.json_({"ok": True, "tep": ra, "mat_luot": False})
            # 1.2.23 (A-07): trần > trần nội bộ của giong_noi cho một đoạn ngắn (gửi 30 s + chờ ≥ 180 s + hỏi 20 s + tải 240 s) —
            # bản cũ 180 s giết giong_noi khi nó còn đang chờ máy chủ (lượt đã trừ, không có tệp, request nổ TimeoutExpired)
            cau = "Xin chào, đây là giọng đọc thử. Bạn nghe xem giọng này có hợp với video của mình không nhé."
            try:
                rc, out = _chay_giong("tao", cau, "--voice", idx, "--ra", ra, toi_da=_giong_gioi_han([cau]), viec="tạo mẫu nghe thử")
            except LoiTraVe as e:
                return self.json_({**e.them, "ok": False, "loi": e.chu})
            kq = _giong_json(out, {"ok": False, "loi": "không tạo được mẫu nghe thử: " + ((out or "").strip().splitlines() or ["không rõ"])[-1][:200]})
            if not isinstance(kq, dict):
                kq = {"ok": False, "loi": "không tạo được mẫu nghe thử: giọng nói trả kết quả lạ"}
            if os.path.isfile(ra):
                kq.update(ok=True, tep=ra, mat_luot=True)
            return self.json_(_giong_ket_qua_loi(kq))          # 1.2.23 (T2-09): hết lượt / khoá sai / bận — đúng loại, có giờ mở lại
        if p == "/api/giong/tao":
            return self.json_(tao_giong(b))
        if p == "/api/giong/lay-lai":                     # 1.2.23 (C-14): lấy về theo mã việc, không gửi mới, không trừ lượt
            return self.json_(giong_lay_lai(b))
        m = re.fullmatch(r"/api/ho-so/([\w-]+)/xoa", p)
        if m:                                       # 1.2.15: xoá hẳn — phải gửi đúng tên hồ sơ để xác nhận
            if str(b.get("xac_nhan") or "") != m.group(1):
                raise ValueError("gõ đúng tên hồ sơ để xác nhận xoá")
            DONG_CO.dung_ho_so(m.group(1))
            return self.json_({"ok": D.xoa_ho_so(m.group(1))})
        m = re.fullmatch(r"/api/ho-so/([\w-]+)/luu-tru", p)
        if m:
            DONG_CO.dung_ho_so(m.group(1))
            return self.json_({"noi": D.luu_tru_ho_so(m.group(1))})
        if p == "/api/kich-hoat":
            ma = str(b.get("ma") or "").strip()
            if not re.fullmatch(r"[A-Za-z0-9-]{8,64}", ma):
                raise ValueError("mã bản quyền không đúng dạng (ví dụ EV123456-XXXX-XXXX-XXXX)")
            if b.get("dong_y") is not True:                # 1.2.22: phải đọc và đồng ý Điều khoản trước khi kích hoạt
                raise ValueError("cần đọc và bấm “Tôi đồng ý” Điều khoản sử dụng trước khi kích hoạt")
            ok_dk, tb_dk = D.dong_y_dieu_khoan(ma, can_may_chu=True)
            if not ok_dk:
                return self.json_({"ok": False, "chu": tb_dk})
            rc, out = D.chay_script("ban_quyen.py", "kich-hoat", ma, toi_da=60)
            D.ban_quyen(lam_moi=True)
            return self.json_({"ok": rc == 0, "chu": out})
        if p == "/api/dong-y-dieu-khoan":                 # 1.2.22: khách đã kích hoạt từ bản cũ → đồng ý điều khoản lần đầu / phiên bản mới
            if b.get("dong_y") is not True:
                raise ValueError("cần bấm “Tôi đồng ý”")
            ok_dk, tb_dk = D.dong_y_dieu_khoan()
            D.ban_quyen(lam_moi=True)
            return self.json_({"ok": ok_dk, "chu": tb_dk})
        if p == "/api/nhip":
            D.nhip_dinh_ky(ep=True)                      # gói tháng: gọi về gia hạn ngay (nút "đã gia hạn")
            bq = D.ban_quyen(lam_moi=True)
            return self.json_({"ok": bool(bq.get("hop_le")), "chu": bq.get("chu", "")})
        if p == "/api/cap-nhat/cai":
            if DONG_CO.trang_thai()["viec_chay"]:
                raise ValueError("Claude đang làm việc — đợi xong (hoặc bấm Dừng) rồi cập nhật")
            if BS.get("dang_sua"):                                       # 1.2.21: bác sĩ đang `uv pip install` → không cài đè
                raise ValueError(f"Studio đang cài/sửa thư viện cho máy ({bs_dang_sua_chu()}) — đợi xong rồi bấm cập nhật lại")
            # 1.2.23 (T2-06/T2-07): một lượt mỗi lúc (tab khác bấm → nhập vào lượt đang chạy), tải nền có tiến độ, cài khi rảnh;
            # chỉ CÀI hỏng mới đếm cn_hong (xem _cn_chay). Khởi động lại do luồng cập nhật làm sau khi câu trả lời này đã gửi.
            return self.json_(cn_cai())
        if p == "/api/capcut":                # 1.3: nút "Xuất sang CapCut" trên thẻ video đã giao
            tm = os.path.normpath(str(b.get("thu_muc") or ""))
            if la_unc(tm) or not any(trong(tm, g) for g in goc_duoc_doc()):      # 1.4.2 (L06-11): như /api/ban/dung — chỉ thư mục trong vùng
                raise ValueError("thư mục này nằm ngoài các thư mục Studio được đọc")
            f = os.path.join(tm, ".du-an")
            if not os.path.isfile(f):
                raise ValueError("không tìm thấy dự án của video này (thiếu .du-an trong thư mục giao)")
            du = open(f, encoding="utf-8").read().strip()
            if not os.path.isdir(du):
                raise ValueError("thư mục dự án của video này đã bị xoá — không xuất CapCut được")
            threading.Thread(target=xuat_capcut_nen, args=(str(b.get("viec") or ""), du, os.path.basename(tm)), daemon=True).start()
            return self.json_({"ok": True})
        if p == "/api/gop-ho-so":                        # GenOS: gộp hồ sơ trùng — việc của hồ sơ `tu` chuyển sang `vao`, `tu` được cất (không xoá)
            return self.json_(gop_ho_so(str(b.get("tu") or ""), str(b.get("vao") or "")))
        if p == "/api/ban/dung":                         # GenOS: lấy lại một bản đã giữ làm bản giao chính
            return self.json_(dung_ban_cu(str(b.get("viec") or ""), str(b.get("tep") or "")))
        if p == "/api/mo-thu-muc":
            f = str(b.get("p") or "")
            f = f if os.path.isdir(f) else os.path.dirname(f)
            if not os.path.isdir(f) or not any(trong(f, g) for g in goc_duoc_doc()):
                raise ValueError("không mở được thư mục này")
            if D.WIN:
                os.startfile(f)
            else:
                subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", f])
            return self.json_({"ok": True})
        if p == "/api/claude/dang-nhap":
            return self.json_(mo_dang_nhap_claude())
        if p == "/api/chan-doan":                       # 1.2.19 (F6): gói chẩn đoán gửi người bán (log + việc gần nhất + máy), không chứa khoá
            return self.json_(goi_chan_doan())
        if p == "/api/tat":
            self.json_({"ok": True})

            def tat():
                tat_sach("/api/tat")                      # 1.2.21: giết cây tiến trình việc, kho, daemon lời, trình duyệt lớp web
                self.server.shutdown()
            threading.Thread(target=tat, daemon=True).start()
            return
        return self.loi(404, "không có đường này")

    def _bo_than(self, n, han=120.0):
        """đọc bỏ thân request (n byte, tối đa han giây) để trình duyệt nhận được câu trả lời lỗi thay vì «kết nối bị ngắt»"""
        het, con = time.time() + han, n
        try:
            while con > 0 and time.time() < het:
                k = self.rfile.read(min(1 << 20, con))
                if not k:
                    break
                con -= len(k)
        except OSError:
            pass
        if con > 0:
            self.close_connection = True

    def tai_len(self, q):
        # 1.4.2 (L02-6): os.path.basename coi «a:b.mp4» là ổ đĩa «a:» → lưu thành «b.mp4». Lấy phần sau dấu / \ cuối, rồi thay ký tự
        # Windows cấm (: * ? " < > |) bằng «-» — tên tệp từ macOS giữ đủ chữ.
        ten = re.sub(r'[:*?"<>|\x00-\x1f]', "-", re.split(r"[\\/]", unicodedata.normalize("NFC", q.get("ten", "")))[-1]).strip().strip(".")
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            n = 0
        if not ten.lower().endswith(DUOI_NHAN):
            self._bo_than(n)
            return self.loi(400, "chỉ nhận video, ảnh, âm thanh hoặc file kịch bản (xlsx, docx, csv, txt, pdf…)")
        nguon = q.get("nguon") or ""                      # 1.2.21: khách đưa được ĐƯỜNG DẪN THẬT → hardlink cùng ổ / chép, không nhận thân
        if nguon:
            # 1.4.2 (L02-5): so tên dạng NFC (macOS/ổ mạng trả NFD); tệp không còn → nói đúng lý do, không «file rỗng»
            # 1.4.2 (L10-12): chỉ nhận đường nằm trong vùng đọc được hoặc tệp/thư mục khách đã chọn (không chép tệp ẩn / ngoài vùng)
            tg = re.sub(r'[:*?"<>|]', "-", unicodedata.normalize("NFC", os.path.basename(nguon)))
            if os.path.isfile(nguon) and tg == ten:
                if la_unc(nguon) or not (media_hop_le(nguon, goc_duoc_doc()) or da_chon(nguon)):
                    self._bo_than(n)
                    return self.loi(403, "tệp nằm ngoài các thư mục bạn đã chọn — chọn tệp bằng nút «+» hoặc kéo thả lại")
                return self._tai_len_tu_duong(nguon, ten, n)
            if n <= 0:
                return self.loi(400, "không thấy tệp ở đường dẫn đã chọn (tệp đã dời, đổi tên hoặc xoá?) — chọn lại tệp")
        if n <= 0:
            return self.loi(400, "tệp rỗng (0 byte) — tệp tải chưa xong hoặc chép bị lỗi")
        thu = os.path.join(D.TAI_LEN, time.strftime("%Y-%m-%d"))
        os.makedirs(thu, exist_ok=True)
        chu = _thieu_cho(thu, n)                          # 1.2.23 (T1-18): kiểm chỗ trống TRƯỚC khi nhận — không ghi tới khi ổ đầy
        if chu:
            self._bo_than(n)
            return self.loi(507, chu)
        goc_, duoi = os.path.splitext(ten)
        f, i = os.path.join(thu, ten), 1
        while os.path.exists(f):
            i += 1
            f = os.path.join(thu, f"{goc_}-{i}{duoi}")
        tam = f + ".dang-tai"
        try:
            with open(tam, "wb") as o:
                con = n
                while con > 0:
                    k = self.rfile.read(min(1 << 20, con))
                    if not k:
                        break
                    o.write(k); con -= len(k)
            if con:
                raise IOError("tải lên bị ngắt giữa chừng")
            os.replace(tam, f)
        except Exception as e:
            try:
                os.remove(tam)
            except OSError:
                pass
            ma, chu = _mo_ta_loi(e, "nhận tệp tải lên") if _la_o_day(e) else (500, f"không lưu được file: {e}")
            return self.loi(ma, chu)
        them_da_chon([f])
        return self.json_({"duong_dan": f, "ten": os.path.basename(f), "mb": round(n / 1e6, 1), "loai": loai_tep(f)})

    def _tai_len_tu_duong(self, nguon, ten, n):
        """1.2.21 (1h): nguồn là đường dẫn thật trên máy → cùng ổ với tai-len thì HARDLINK (0 byte thêm), khác ổ thì chép; thân request bỏ.
        1.2.23 (T1-18): chép qua tệp tạm rồi đổi tên (lỗi giữa chừng không để lại tệp dở mang tên thật); thiếu chỗ → 507 trước khi chép."""
        self._bo_than(n)
        thu = os.path.join(D.TAI_LEN, time.strftime("%Y-%m-%d"))
        os.makedirs(thu, exist_ok=True)
        goc_, duoi = os.path.splitext(ten)
        f, i = os.path.join(thu, ten), 1
        while os.path.exists(f):
            i += 1
            f = os.path.join(thu, f"{goc_}-{i}{duoi}")
        cach = "chép"
        tam = f + ".dang-chep"

        def chep():
            chu = _thieu_cho(thu, os.path.getsize(nguon))
            if chu:
                raise LoiTraVe(507, chu)
            try:
                shutil.copy2(nguon, tam)
                os.replace(tam, f)
            except BaseException:
                try:
                    os.remove(tam)
                except OSError:
                    pass
                raise
        try:
            cung_o = (os.path.splitdrive(os.path.abspath(nguon))[0].lower() == os.path.splitdrive(os.path.abspath(thu))[0].lower()) if D.WIN \
                else os.stat(nguon).st_dev == os.stat(thu).st_dev
            if cung_o:
                try:
                    os.link(nguon, f); cach = "hardlink"
                except OSError:
                    chep()
            else:
                chep()
        except LoiTraVe:
            raise
        except OSError as e:
            if _la_o_day(e):
                raise
            return self.loi(500, f"không lấy được file: {e}")
        return self.json_({"duong_dan": f, "ten": os.path.basename(f), "mb": round(os.path.getsize(f) / 1e6, 1), "loai": loai_tep(f), "cach": cach})


def _tu_sua_sau_mo():
    """1.2.19 (F5): mở Studio (nhất là ngay sau cập nhật) mà thiếu thư viện/ffmpeg bắt buộc và sửa được → tự chạy Bác sĩ sửa,
    không chờ người dùng bấm; trong lúc sửa, gửi việc bị chặn với lời rõ (xem route gui)."""
    for _ in range(60):
        time.sleep(5)
        kq = BS.get("kq")
        if kq:
            break
    else:
        return
    # 1.2.21: bỏ `nhan_giong` khỏi danh sách tự sửa lúc mở (Mac kiểm mlx_whisper trong khi lõi dùng faster-whisper → mỗi lần mở lại
    # `uv pip install` và chặn gửi việc) — mục đó chỉ sửa khi người dùng bấm "Tự sửa máy"
    # 1.2.23 (K-07): bỏ `kho_v3` khỏi tự sửa lúc mở — lập chỉ mục kho lớn chạy tới cả giờ, chiếm lượt Bác sĩ (cập nhật / Tự sửa máy bị
    # chặn suốt lúc đó) và bản cũ còn chặn gửi việc. Nay chỉ mục kho thiếu/dở → lập NỀN (lap_kho_nen): không đặt BS dang_sua, không chặn
    # gì; lap.py ghi theo lô nên lần sau làm tiếp phần còn lại.
    can = [x for x in kq if x.get("ok") is False and x.get("sua_duoc") and x.get("bat_buoc") and x.get("ma") in ("ffmpeg", "uv", "venv", "goi")]
    if can and not DONG_CO.trang_thai()["viec_chay"]:
        print("Bác sĩ: thiếu " + ", ".join(x["ten"] for x in can) + " → tự sửa", flush=True)
        bs_sua([x["ma"] for x in can], tu_dong=True)     # 1.2.23 (T1-07): CHỈ sửa đúng mục bắt buộc đang hỏng (bản cũ chạy --sua mọi mục)
    kv = next((x for x in kq if x.get("ma") == "kho_v3"), None)
    if kv and kv.get("ok") is False:
        if can:                                          # môi trường Python đang được sửa → lập kho sau khi sửa xong (cần .venv lành)
            for _ in range(int(sum(BS_TRAN_MUC.get(x["ma"], BS_TRAN_MUC_MAC) for x in can) // 10) + 1):
                if not BS.get("dang_sua"):
                    break
                time.sleep(10)
        lap_kho_nen(lap=True, ly_do=f"chỉ mục kho chưa đủ ({kv.get('chi_tiet') or 'chưa lập'})")


# 1.2.23 (K-07): MỘT chủ duy nhất cho tiến trình lập chỉ mục kho nền (lap.py không có khoá liên tiến trình — hai tiến trình cùng ghi
# kho.sqlite là hỏng). Chạy ưu tiên thấp, nhật ký vào <DATA>/lap-kho-nen.log (bản cũ DEVNULL), có trần, tắt theo Studio, nhường cho
# Bác sĩ khi người dùng bấm Tự sửa mục kho. Không đặt BS dang_sua → không chặn gửi việc / cập nhật.
LAP_KHO = {"proc": None, "luc": 0.0, "ly_do": "", "lap": False, "cho_lap": False, "ket_qua": ""}
_KHOA_LAP_KHO = threading.Lock()
LAP_KHO_TOI_DA = 6 * 3600
LAP_KHO_MUC = ("kho_v3", "kho", "bo_qua")              # mục Bác sĩ cũng chạy lap.py → dừng lập nền trước khi sửa
# lap=1 (env STUDIO_LAP_KHO) → luôn chạy lap.py (làm tiếp phần dở); 0 → chỉ khi chưa có chỉ mục. Sau đó vẽ bảng mẫu (như bản cũ).
_MA_LAP_KHO = ("import sys,os;sys.path.insert(0,'v3');import chung;d=chung.duong('kho_chi_muc');"
               "co=any(os.path.isfile(os.path.join(d,f)) for f in ('kho.sqlite','danh-muc.jsonl'));"
               "(os.environ.get('STUDIO_LAP_KHO')=='1' or not co) and __import__('runpy').run_path('v3/kho/lap.py',run_name='__main__');"
               "from dung.mau import bang;bang.dam_bao()")


def lap_kho_dang_chay():
    p = LAP_KHO.get("proc")
    return p is not None and p.poll() is None


def lap_kho_nen(lap=False, ly_do=""):
    """bật lập chỉ mục kho nền (nếu chưa chạy). Đang chạy lượt 'chỉ khi chưa có' mà cần lập tiếp → xếp một lượt lap=True sau nó.
    → True khi vừa bật / đã xếp lượt."""
    with _KHOA_LAP_KHO:
        if lap_kho_dang_chay():
            if lap and not LAP_KHO.get("lap"):
                LAP_KHO["cho_lap"] = True
                return True
            return False
        if BS.get("dang_sua") and any(m in LAP_KHO_MUC for m in (BS.get("muc") or LAP_KHO_MUC)):
            return False                                  # Bác sĩ đang tự lập kho — không chạy hai lap.py song song
        try:
            p_log = os.path.join(D.DATA, "lap-kho-nen.log")
            try:
                if os.path.getsize(p_log) > 2_000_000:
                    os.replace(p_log, p_log + ".1")
            except OSError:
                pass
            env = dict(D.env_con(), STUDIO_LAP_KHO="1" if lap else "0")
            lenh = [D.py_skill(), "-c", _MA_LAP_KHO]
            if not D.WIN and shutil.which("nice"):
                lenh = ["nice", "-n", "10"] + lenh
            f_log = open(p_log, "a", encoding="utf-8")
            try:
                f_log.write(time.strftime("\n=== %Y-%m-%d %H:%M:%S ") + f"lập chỉ mục kho nền ({ly_do or 'lúc mở Studio'})\n")
                f_log.flush()
                p = subprocess.Popen(lenh, cwd=D.SKILL, stdout=f_log, stderr=subprocess.STDOUT, env=env,
                                     creationflags=(D.KHONG_CUA_SO | 0x00004000) if D.WIN else 0, start_new_session=not D.WIN)
            finally:
                f_log.close()                              # tiến trình con giữ bản sao handle riêng
        except Exception as e:
            _nk(f"lập chỉ mục kho nền: không bật được ({type(e).__name__}: {e})")
            LAP_KHO["ket_qua"] = f"không bật được: {type(e).__name__}"
            return False
        LAP_KHO.update(proc=p, luc=time.time(), ly_do=ly_do, lap=bool(lap), cho_lap=False, ket_qua="")
        print(f"lập chỉ mục kho nền ({ly_do or 'lúc mở'}) — pid {p.pid}", flush=True)
    threading.Thread(target=_canh_lap_kho, args=(p,), daemon=True, name="canh-lap-kho").start()
    return True


def _canh_lap_kho(p):
    try:
        try:
            rc = p.wait(timeout=LAP_KHO_TOI_DA)
            if getattr(p, "_studio_dung", False):            # dung_lap_kho_nen đã dừng có chủ đích — giữ lý do của nó
                pass
            elif rc == 0:
                LAP_KHO["ket_qua"] = "xong"
            else:
                LAP_KHO["ket_qua"] = f"lỗi (mã {rc}) — xem {os.path.join(D.DATA, 'lap-kho-nen.log')}"
                _nk(f"lập chỉ mục kho nền kết thúc mã {rc} — chi tiết ở lap-kho-nen.log")
        except subprocess.TimeoutExpired:
            _giet(p.pid)
            LAP_KHO["ket_qua"] = f"dừng sau {_thoi_luong(LAP_KHO_TOI_DA)} — lần mở sau làm tiếp"
            _nk(f"lập chỉ mục kho nền quá {_thoi_luong(LAP_KHO_TOI_DA)} — đã dừng (phần đã lập được giữ, lần sau làm tiếp)")
        if LAP_KHO.get("cho_lap") and LAP_KHO.get("proc") is p and not _DA_TAT_SACH["roi"]:
            LAP_KHO["cho_lap"] = False
            lap_kho_nen(lap=True, ly_do="lập tiếp chỉ mục kho chưa đủ")
    except Exception as e:
        _nk(f"canh lập chỉ mục kho nền lỗi: {type(e).__name__}: {e}")


def dung_lap_kho_nen(ly_do):
    """dừng lập nền (giết cả cây) — Bác sĩ sắp chạy lap.py cho mục kho; phần đã ghi theo lô được giữ"""
    with _KHOA_LAP_KHO:
        p = LAP_KHO.get("proc")
        LAP_KHO["cho_lap"] = False
        if p is not None and p.poll() is None:
            p._studio_dung = True
            LAP_KHO["ket_qua"] = f"dừng: {ly_do}"
            _giet(p.pid)
            try:
                p.wait(timeout=30)
            except Exception:
                pass
            print(f"đã dừng lập chỉ mục kho nền: {ly_do}", flush=True)
            return True
    return False


def _tu_chua_moi_truong():
    """1.2.12: chốt gốc .venv vào thư mục Python 3.12 cố định của uv + đổi lối tắt Desktop cũ sang bộ mở tự chữa.
    1.3: lập CHỈ MỤC KHO lõi mới (v3/kho) ngầm nếu máy chưa có (bản cập nhật có hiệu ứng mới) — không bắt video đầu tiên chờ 5–15 phút.
    1.2.23 (K-07): qua lap_kho_nen (một chủ, có nhật ký + trần, tắt theo Studio) thay cho Popen mồ côi DEVNULL."""
    lap_kho_nen(lap=False, ly_do="lúc mở Studio")
    try:
        import sua_venv
        sua_venv.chua(cai_neu_thieu=False)
    except Exception:
        pass
    try:
        import mo
        mo.doi_loi_tat_cu()
    except Exception:
        pass
    try:                                    # 1.4.1: lối tắt cũ «Studio dựng video» → tên mới GENoS + làm mới biểu tượng (một lần)
        import mo
        mo.doi_ten_loi_tat_genos()
    except Exception:
        pass


# 1.2.23 (K-17): bac_it_dung mặc định 0 = TẮT chính sách «ít dùng trước» (khớp v3/kho/tim.py BAC_IT_DUNG = 0 — Studio trắng: máy
# không tự xếp lặp/tránh lặp; AI thấy da_dung và tự quyết theo kênh). Bản cũ 0.08: màn cấu hình kho hiện 0,08 trong khi máy dùng 0,
# và bấm Lưu sẽ ghi 0,08 vào cau-hinh.json → bật lại chính sách của người bán.
MAC_DINH_KHO = {"bac_it_dung": 0, "so_ung_vien": 8, "n_lich_su": 30, "thang_dem": 12, "lam_nong": True}
MAC_DINH_AI_TOI_DA_LUOT = 2     # v3.ai.toi_da_luot — số lần nhắc AI khi JSON hỏng (chung.MAC_DINH)
P_CAU_HINH = os.path.join(D.SKILL, "cau-hinh.json")


def _dict(x):
    return x if isinstance(x, dict) else {}


def cau_hinh_kho():
    """cau-hinh.json → v3.kho (A6: bac_it_dung, so_ung_vien, n_lich_su, thang_dem, lam_nong) + mặc định.
    1.2.23: cau-hinh.json sai dạng (mảng / v3.kho không phải đối tượng) → mặc định, không nổ 500."""
    c = _dict(D.doc_json(P_CAU_HINH))
    v3 = _dict(c.get("v3"))
    k = _dict(v3.get("kho"))
    ra = dict(MAC_DINH_KHO)
    ra.update({x: y for x, y in k.items() if x in MAC_DINH_KHO})
    ai = _dict(v3.get("ai"))
    try:
        ra["toi_da_luot"] = max(1, int(ai.get("toi_da_luot") or MAC_DINH_AI_TOI_DA_LUOT))
    except (TypeError, ValueError):
        ra["toi_da_luot"] = MAC_DINH_AI_TOI_DA_LUOT
    return ra


def luu_cau_hinh_kho(b):
    moi = {}
    if "bac_it_dung" in b:
        try:
            v = float(b["bac_it_dung"])
        except (TypeError, ValueError):
            raise ValueError("bac_it_dung phải là số 0–1")
        if not (0 <= v <= 1):
            raise ValueError("bac_it_dung phải trong 0–1")
        moi["bac_it_dung"] = v
    for k, lo, cao in (("so_ung_vien", 1, 50), ("n_lich_su", 1, 500), ("thang_dem", 1, 120)):
        if k in b:
            try:
                v = int(b[k])
            except (TypeError, ValueError):
                raise ValueError(f"{k} phải là số nguyên")
            if not (lo <= v <= cao):
                raise ValueError(f"{k} phải trong {lo}–{cao}")
            moi[k] = v
    if "lam_nong" in b:
        moi["lam_nong"] = bool(b["lam_nong"])
    luot = None
    if "toi_da_luot" in b:
        try:
            luot = int(b["toi_da_luot"])
        except (TypeError, ValueError):
            raise ValueError("toi_da_luot phải là số nguyên")
        if not (1 <= luot <= 10):
            raise ValueError("toi_da_luot phải trong 1–10")
    c = D.doc_json(P_CAU_HINH) or {}
    if not isinstance(c, dict):                     # 1.2.23: ghi đè sẽ xoá mất cấu hình người dùng → từ chối, nói rõ
        raise ValueError("cau-hinh.json không phải đối tượng JSON — Studio không ghi đè; sửa tệp hoặc «Tự sửa máy»")
    v3 = c.setdefault("v3", {}) if isinstance(c.get("v3"), dict) or "v3" not in c else c["v3"]
    if not isinstance(v3, dict):
        raise ValueError("cau-hinh.json mục v3 không phải đối tượng")
    kho = v3.setdefault("kho", {})
    if not isinstance(kho, dict):
        kho = v3["kho"] = {}
    kho.update(moi)
    if luot is not None:
        ai = v3.setdefault("ai", {})
        if not isinstance(ai, dict):
            ai = v3["ai"] = {}
        ai["toi_da_luot"] = luot
    D.ghi_json(P_CAU_HINH, c)
    return cau_hinh_kho()


_KHO_CONG_THAT = {}      # 1.4.2 (V13): cổng kho thật của Studio NÀY khi cổng cài đặt đang bị kho của Studio khác giữ


def cong_kho():
    """cổng máy chủ kho v3 — cai_dat.cong_kho (mặc định 4789); app.js nhận qua /api/khoi-dau.
    1.4.2: cổng đó đang là kho của Studio khác (khác thư mục dữ liệu) → cổng riêng đã chọn lúc bật (_KHO_CONG_THAT)."""
    if _KHO_CONG_THAT.get("c"):
        return _KHO_CONG_THAT["c"]
    try:
        c = int(D.cai_dat().get("cong_kho") or 4789)
        return c if 1024 <= c <= 65535 else 4789
    except (TypeError, ValueError):
        return 4789


def _tat_kho_ban_cu(c):
    """Bản 1.2.20 không tắt máy chủ kho khi cập nhật, nên nó còn giữ cổng và chạy mã cũ. Bản mới luôn ghi server_thu-<cổng>.pid:
    có tiến trình server_thu.py đúng cổng mà không có pid sống trong tệp đó → bản cũ, tắt để bật bản mới."""
    try:
        pf = os.path.join(don_rac.du_lieu_v3(), "kho-chi-muc", f"server_thu-{c}.pid")
        try:
            with open(pf, encoding="utf-8") as f:
                pid = int((f.readline() or "0").strip() or 0)
        except (OSError, ValueError):
            pid = 0
        if pid and dong_co._pid_song(pid):
            return
        for p_, _, cmd in _pid_theo_lenh("server_thu.py", str(c)):
            if re.search(r"server_thu\.py\"?\s+" + str(c) + r"\b", cmd):
                _giet(p_)
    except Exception as e:
        print("không kiểm được máy chủ kho cũ:", e, flush=True)


_KHOA_THUMB = threading.BoundedSemaphore(3)
DUOI_ANH_THUMB = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".heic")


def anh_thu_nho(f):
    """1.2.21: ảnh thu nhỏ cho tệp vừa đưa vào form/ô chat (video lấy một khung, ảnh thu lại). Cache trong thư mục tạm (dọn rác nhóm a). Không tạo được → None."""
    import hashlib, tempfile
    d_ = f.lower()
    if not os.path.isfile(f) or not d_.endswith(DUOI_VIDEO + DUOI_ANH_THUMB):
        return None
    st = os.stat(f)
    thu = os.path.join(tempfile.gettempdir(), "tro-ly-edit-video", "thumb")
    os.makedirs(thu, exist_ok=True)
    ra = os.path.join(thu, hashlib.md5(f"{f}|{st.st_mtime_ns}|{st.st_size}".encode("utf-8", "replace")).hexdigest() + ".jpg")
    if os.path.isfile(ra) and os.path.getsize(ra) > 0:
        return ra
    ff = shutil.which("ffmpeg") or os.path.join(D.DATA, "ffmpeg", "ffmpeg.exe" if os.name == "nt" else "ffmpeg")
    tam = f"{ra}.{os.getpid()}.{threading.get_ident()}.tmp.jpg"
    with _KHOA_THUMB:
        for ss in (("1", "0") if d_.endswith(DUOI_VIDEO) else ("0",)):
            try:
                tua = ["-ss", ss] if d_.endswith(DUOI_VIDEO) else []      # 1.4.2 (L10-4): ảnh tĩnh không tua (-ss 0 với .jpg → ffmpeg 8 không ra khung)
                r = subprocess.run([ff, "-v", "error", "-y", "-nostdin", *tua, "-i", f, "-frames:v", "1", "-vf", "scale=320:-2", "-q:v", "5", tam],
                                   capture_output=True, timeout=25, creationflags=0x08000000 if os.name == "nt" else 0)
            except (OSError, subprocess.TimeoutExpired):
                continue
            if r.returncode == 0 and os.path.isfile(tam) and os.path.getsize(tam) > 0:
                os.replace(tam, ra)
                return ra
    try:
        os.remove(tam)
    except OSError:
        pass
    return None


def _tim_tai_video():
    """công cụ tải video đi kèm gói (tai-video-kenh nằm cạnh thư mục skill)"""
    for g in (os.path.join(os.path.dirname(D.SKILL), "tai-video-kenh"), os.path.expanduser("~/.claude/skills/tai-video-kenh")):
        p = os.path.join(g, "scripts", "taivideo.py")
        if os.path.isfile(p):
            return p
    return ""


def tai_video_mau(url):
    """1.2.21: link video mẫu (TikTok, Facebook, YouTube) → tải về thư mục tải lên, trả đường dẫn như tệp người dùng chọn"""
    url = str(url or "").strip()
    if not re.fullmatch(r"https?://\S{4,2000}", url):
        raise ValueError("Link phải bắt đầu bằng http:// hoặc https://")
    tool = _tim_tai_video()
    if not tool:
        raise ValueError("Bộ cài thiếu công cụ tải video. Tải video về máy rồi bấm Thêm video mẫu.")
    thu = os.path.join(D.TAI_LEN, time.strftime("%Y-%m-%d"), "mau-" + time.strftime("%H%M%S") + "-" + os.urandom(2).hex())
    os.makedirs(thu, exist_ok=True)
    try:
        r = subprocess.run([D.py_skill(), tool, url, "--out", thu], capture_output=True, timeout=600, env=D.env_con(),
                           creationflags=0x08000000 if os.name == "nt" else 0)
        chi_tiet = (r.stderr or r.stdout or b"").decode("utf-8", "replace").strip()[-160:]
    except subprocess.TimeoutExpired:
        shutil.rmtree(thu, ignore_errors=True)
        raise ValueError("Tải link quá 10 phút. Tải video về máy rồi bấm Thêm video mẫu.")
    vs = [os.path.join(g, f) for g, _, fs in os.walk(thu) for f in fs if f.lower().endswith(DUOI_VIDEO)]
    if not vs:
        shutil.rmtree(thu, ignore_errors=True)
        raise ValueError("Không tải được video từ link này. Tải video về máy rồi bấm Thêm video mẫu." + (f" ({chi_tiet})" if chi_tiet else ""))
    f = max(vs, key=os.path.getsize)
    return {"duong_dan": os.path.normpath(f), "ten": os.path.basename(f), "mb": round(os.path.getsize(f) / 1e6, 1)}


def _bat_kho_moi():
    """1.3: máy chủ KHO mới (v3/kho/server_thu.py, cổng cai_dat.cong_kho) — giao diện xem/nghe tài nguyên nhúng trong khung Kho.
    1.2.21: nhớ tiến trình (KHO_PROC) để tắt sạch / khởi động lại."""
    c = cong_kho()
    _tat_kho_ban_cu(c)
    cua_minh = os.path.normcase(os.path.normpath(os.path.join(don_rac.du_lieu_v3(), "kho-chi-muc")))

    def _hoi(cong):
        """None = cổng trống / không phải kho; True = kho của Studio này; False = kho của Studio KHÁC (thư mục dữ liệu khác)"""
        try:
            with _mo_cuc_bo(f"http://127.0.0.1:{cong}/api/kho/thong-ke", 2) as r:   # 1.2.23 (I-12): không qua proxy hệ thống
                tk = json.loads(r.read() or b"{}")
        except Exception:
            return None
        p = ((tk.get("csdl") or {}).get("duong") or "") if isinstance(tk, dict) else ""
        return (os.path.normcase(os.path.normpath(os.path.dirname(p))) == cua_minh) if p else True

    def _trong(cong):
        import socket
        s = socket.socket()
        try:
            s.bind(("127.0.0.1", cong))
            return True
        except OSError:
            return False
        finally:
            s.close()

    ai = _hoi(c)
    for _ in range(6):                            # cổng bận mà chưa trả lời (kho của mình đang khởi động?) → chờ thêm chút rồi hỏi lại
        if ai is not None or _trong(c):
            break
        time.sleep(1)
        ai = _hoi(c)
    if ai:
        return                                    # kho của chính Studio này đã chạy
    if ai is False or not _trong(c):              # 1.4.2 (V13): kho của Studio khác (bản thử / bản cài thứ hai) giữ cổng → cổng riêng
        for c2 in range(4900, 4960):
            if c2 == CONG:
                continue
            a2 = _hoi(c2)
            if a2:
                c = c2
                _KHO_CONG_THAT["c"] = c
                print(f"kho: cổng cài đặt đang là kho của Studio khác → dùng kho của mình ở cổng {c}", flush=True)
                return
            if a2 is None and _trong(c2):
                c = c2
                _KHO_CONG_THAT["c"] = c
                print(f"kho: cổng cài đặt đang là kho của Studio khác → bật kho riêng ở cổng {c}", flush=True)
                break
    try:
        KHO_PROC["proc"] = subprocess.Popen([D.py_skill(), os.path.join(D.SKILL, "v3", "kho", "server_thu.py"), str(c), "-q"], cwd=D.SKILL,
                                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=D.env_con(),
                                            creationflags=0x08000000 if os.name == "nt" else 0)
    except Exception as e:
        print("không bật được máy chủ kho:", e, flush=True)


CLAP_PROC = {}
CLAP_CHO_TOI_DA = 24 * 3600          # khớp trần lùi của clap_chi_muc (30 phút × 2^(n−1), tối đa 24 giờ)
CLAP_CHAY_TOI_DA = 4 * 3600          # một lần tải + nghe kho chạy quá mức này → dừng cả cây (lần mở sau làm tiếp)


def _clap_cho_giay():
    """1.2.23 (K-03): giây còn phải chờ tới lượt TẢI mô hình kế tiếp. clap_chi_muc ghi <du_lieu v3>/kho-chi-muc/clap-trang-thai.json
    (lỗi tải → `lan_sau` lùi dần); tiến trình con tự bỏ qua khi chưa tới lượt, nhưng bật nó sớm chỉ tốn một lần nạp Python vô ích.
    Đã có mô hình / không có lỗi / tệp hỏng → 0 (chạy như thường)."""
    t = D.doc_json(os.path.join(don_rac.du_lieu_v3(), "kho-chi-muc", "clap-trang-thai.json"), {})
    if not isinstance(t, dict) or t.get("giai_doan") == "co_mo_hinh" or not t.get("loi"):
        return 0.0
    return max(0.0, min(float(CLAP_CHO_TOI_DA), _so(t.get("lan_sau")) - time.time()))


def _nghe_kho_nen():
    """1.2.22: "tai" cho kho (CLAP) — máy chưa có mô hình thì tải (~163 MB), rồi nghe các tệp kho chưa nghe. Chạy NỀN, ưu tiên thấp,
    chỉ khi không có việc dựng; mỗi lần mở Studio thử một lần (đã đủ thì xong trong vài giây).
    1.2.23 (K-03): lần tải trước lỗi và đã hẹn giờ thử lại (clap-trang-thai.json `lan_sau`) → chờ tới giờ đó mới bật (Studio còn mở);
    tiến trình con ghi trạng thái/nhật ký riêng (clap-nhat-ky.log) nên stdout/stderr vẫn DEVNULL; quá CLAP_CHAY_TOI_DA → dừng cả cây."""
    time.sleep(180)
    try:
        cho = _clap_cho_giay()
    except Exception as e:
        cho = 0.0
        _nk(f"nghe kho (CLAP): không đọc được trạng thái tải ({type(e).__name__}: {e})")
    if cho > 0:
        _nk(f"nghe kho (CLAP): lần tải mô hình trước lỗi — chờ tới lượt thử lại sau {_thoi_luong(cho)}")
        time.sleep(cho)
    for _ in range(40):                                                  # chờ máy rảnh tối đa ~2 giờ
        try:
            if not DONG_CO.trang_thai().get("dang_chay"):
                break
        except Exception:
            pass
        time.sleep(180)
    try:
        if shutil.disk_usage(os.path.expanduser("~")).free < 2e9:           # ổ gần đầy → không tải mô hình (~163 MB) lúc này
            return
        lenh = [D.py_skill(), os.path.join(D.SKILL, "v3", "kho", "clap_chi_muc.py"), "--tai"]
        if os.name != "nt" and shutil.which("nice"):
            lenh = ["nice", "-n", "10"] + lenh                                 # POSIX: ưu tiên thấp như BELOW_NORMAL của Windows
        p = subprocess.Popen(lenh, cwd=D.SKILL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=D.env_con(),
                             creationflags=(0x08000000 | 0x00004000) if os.name == "nt" else 0, start_new_session=(os.name != "nt"))
        CLAP_PROC["proc"] = p                                                 # tat_sach() tắt theo Studio
        try:
            p.wait(timeout=CLAP_CHAY_TOI_DA)
        except subprocess.TimeoutExpired:                                     # không để tiến trình chạy mãi không ai canh
            _giet(p.pid)
            _nk(f"nghe kho (CLAP): quá {_thoi_luong(CLAP_CHAY_TOI_DA)} — đã dừng; lần mở Studio sau làm tiếp phần chưa nghe")
    except Exception as e:
        _nk(f"nghe kho (CLAP) lỗi: {type(e).__name__}: {e}")


class MayChuStudio(ThreadingHTTPServer):
    """1.2.23 (T1-15): HTTPServer mặc định bật SO_REUSEADDR — trên Windows cờ đó cho bind CHỒNG lên cổng một chương trình khác đang nghe
    (hai máy chủ cùng cổng, trình duyệt gặp ngẫu nhiên một trong hai). Windows: SO_EXCLUSIVEADDRUSE, không SO_REUSEADDR (cổng TIME_WAIT
    của Studio vừa tắt vẫn bind được — mo.cong_trong thử y như vậy); macOS: SO_REUSEADDR như cũ (TIME_WAIT), cổng đang nghe thì vẫn lỗi."""
    allow_reuse_address = not D.WIN
    daemon_threads = True
    TRAN_LUONG = 256       # 1.4.2 (L10-8): trần số kết nối xử lý cùng lúc — quá trần thì đóng ngay kết nối mới (không sinh luồng vô hạn)
    _sem = threading.BoundedSemaphore(TRAN_LUONG)

    def process_request(self, request, client_address):
        if not self._sem.acquire(blocking=False):
            try:
                self.shutdown_request(request)
            except OSError:
                pass
            return
        try:
            super().process_request(request, client_address)
        except Exception:
            self._sem.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._sem.release()

    def server_bind(self):
        if D.WIN and hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


MA_CONG_BAN = 98          # mã thoát khi cổng bận (mo.py đọc server.log của lần chạy này để báo hộp thoại)


def _cong_ban(e):
    """OSError của bind là «cổng đang bị chiếm» (Windows 10048 / 10013 khi chương trình kia giữ độc quyền; POSIX EADDRINUSE)"""
    import errno
    return getattr(e, "winerror", None) in (10048, 10013) or e.errno == errno.EADDRINUSE


def _tao_may_chu(cong):
    """bind 127.0.0.1:cong. Hỏng → in MỘT dòng tiếng Việt rõ (kèm lỗi gốc để mo.py phân loại) rồi SystemExit — KHÔNG để traceback trần
    và KHÔNG bật các luồng nền (bác sĩ, kho, nghe kho…) cho một Studio không phục vụ được ai."""
    try:
        return MayChuStudio(("127.0.0.1", cong), XuLy)
    except OSError as e:
        if _cong_ban(e):
            print(f"LỖI KHỞI ĐỘNG: cổng {cong} đang bận (Address already in use) — một chương trình khác (hoặc một Studio khác) đang dùng "
                  f"cổng này. Studio không mở chồng lên. Lỗi gốc: {type(e).__name__}: {e}", flush=True)
            raise SystemExit(MA_CONG_BAN)
        print(f"LỖI KHỞI ĐỘNG: không mở được cổng {cong} trên 127.0.0.1 ({type(e).__name__}: {e}) — tường lửa / phần mềm diệt virus có "
              "thể đang chặn Python.", flush=True)
        raise SystemExit(1)


def _phuc_hoi_luc_mo(srv):
    """C-18: server được bật không qua mo.py (mo.py đã gỡ trước khi bật) mà còn cờ cập nhật dở → `cap_nhat.py phuc-hoi` ngay sau bind,
    trước khi bật bất cứ thứ gì. Đã quay về bản trước → mã đang nạp trong tiến trình này là bộ tệp nửa mới nửa cũ: đóng cổng, hẹn
    mo.py mở lại (nạp đúng mã bản trước) → True (main dừng). Không có cờ / gỡ hỏng → False (mở tiếp; lỗi đã ghi nhật ký +
    he_thong.cap_nhat.phuc_hoi, toàn vẹn sẽ báo nếu gói còn lệch)."""
    try:
        ph = cn_phuc_hoi("mở Studio")
    except Exception as e:                                           # cn_phuc_hoi không ném — lưới an toàn: không chặn việc mở Studio
        _nk(f"cập nhật: gỡ lần cập nhật dở lúc mở lỗi {type(e).__name__}: {e}")
        return False
    if not ph.get("khoi_phuc"):
        return False
    _nk("cập nhật: đã quay về bản trước — đóng cổng, mở lại Studio để nạp đúng mã bản trước")
    print("Studio: lần cập nhật trước bị ngắt giữa chừng — đã tự quay về bản trước, đang mở lại…", flush=True)
    try:
        srv.server_close()
    finally:
        _hen_mo_lai()
    return True


def main():
    global DONG_CO
    _bat_nhat_ky_an_toan()                                               # T1-14 vòng 2: ổ đầy không làm chết luồng / mất phản hồi
    _bat_bao_loi_ngoai_le()                                              # 1.2.23 (BAO-LOI): ngoại lệ chưa bắt → hàng chờ báo lỗi
    srv = _tao_may_chu(CONG)                                             # 1.2.23 (T1-15): bind TRƯỚC — cổng bận thì dừng rõ, chưa bật gì
    if _phuc_hoi_luc_mo(srv):                                            # 1.2.23 (C-18): gỡ lần cập nhật dở TRƯỚC Bác sĩ / bản quyền / Claude
        return
    SRV["srv"] = srv
    threading.Thread(target=_gui_bao_loi_nen, daemon=True, name="bao-loi-nen").start()
    DONG_CO = dong_co.DongCo()
    nao_noi.khoi_dong_nen()                                              # 1.3.0: nhập dữ liệu bản cũ vào bộ não + thủ thư nền (một lần mỗi hồ sơ)
    try:
        import ky_thuat_vien
        try:
            ky_thuat_vien.don_ep_cu()                                        # 1.4.2: bỏ ép hạng / tắt-card-nhầm của bản cũ (mọi máy)
        except Exception as e:
            print(f"dọn ép hạng cũ lỗi: {type(e).__name__}: {e}", flush=True)

        def _don_nhiem_nen():                                                # 1.4.2 (V7-1): hồ sơ đã nhiễm tin Đạo diễn / tệp mẫu
            for h_ in D.ds_ho_so():
                try:
                    n_ = nao_noi.don_nhiem(h_.get("ten") if isinstance(h_, dict) else h_)
                    if n_:
                        print(f"bộ não {h_}: dọn {n_} tin chờ nhiễm (Đạo diễn / tệp mẫu)", flush=True)
                except Exception as e:
                    print(f"dọn nhiễm bộ não lỗi: {type(e).__name__}: {e}", flush=True)
        threading.Thread(target=_don_nhiem_nen, daemon=True, name="don-nhiem-bo-nao").start()
        ky_thuat_vien.nen()
        try:
            import lich_dao_dien
            lich_dao_dien.vong(sys.modules[__name__])                      # 1.4.2: lịch tự động Đạo diễn (ý tưởng 7:00, số liệu thứ 2 8:00)
        except Exception as e:
            print(f"bật lịch Đạo diễn lỗi: {type(e).__name__}: {e}", flush=True)                                              # 1.3.0: kỹ thuật viên AI cho máy yếu / lỗi máy lặp lại (chỉ đổi cấu hình)
    except Exception as e:
        print(f"không bật được kỹ thuật viên AI: {e}", flush=True)
    don_rac.DANG_CHAY = lambda: set(DONG_CO.chay)                        # 1.2.21 (1h): dọn rác biết việc nào đang chạy
    don_rac.DU_AN_CUA = dong_co._du_an_cua
    threading.Thread(target=_don_rac_dinh_ky, daemon=True).start()       # thay don_tai_len/don_du_lieu
    bs_kiem(ep=True)
    threading.Thread(target=tu_kiem_ban_moi, daemon=True).start()
    threading.Thread(target=_nghe_kho_nen, daemon=True).start()          # 1.2.22
    threading.Thread(target=_tu_chua_moi_truong, daemon=True).start()
    threading.Thread(target=_tu_sua_sau_mo, daemon=True).start()         # 1.2.19 (F5)
    threading.Thread(target=_bat_kho_moi, daemon=True).start()
    print(f"Studio: http://127.0.0.1:{CONG}", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:                                                             # 1.2.21: tắt bằng cách nào cũng không để tiến trình con mồ côi
        try:
            tat_sach("server dừng")
        except Exception:
            pass
        try:
            srv.server_close()
        except Exception:
            pass


if __name__ == "__main__":
    main()
