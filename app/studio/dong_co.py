# © 2026 Studio dựng video. STUDIO-DUNG-VIDEO · BAN QUYEN.
# Phần mềm có bản quyền. CẤM sao chép, sửa đổi, dịch ngược, phân phối lại dưới mọi hình thức.
# Mọi hành vi dùng/chia sẻ trái phép đều bị truy vết theo mã bản quyền gắn trong bản giao.
"""Động cơ Claude của Studio — mỗi VIỆC là một cuộc trò chuyện Claude Code riêng (claude -p --resume),
gắn với một HỒ SƠ. Studio chỉ chuyển lời; mọi quyết định dựng do Claude làm theo skill + phiếu 12 bước.

Cần Claude Code đã đăng nhập. Chưa có thì Studio có nút "Đăng nhập Claude" (tự cài Claude Code nếu thiếu).
"""
import json, os, re, shutil, ssl, subprocess, sys, threading, time, traceback, unicodedata
import datetime as _dt

import bac_si
import du_lieu as D
import phien as _phien                       # 1.2.25: vòng đời phiên Claude (làm mới phiên dài + bàn giao, ghi nhớ theo kênh)
import mot_lan as _mot_lan                  # 1.2.24: luồng một lần (ĐỌC máy → TƯ DUY AI → DỰNG máy → NHÌN AI → GIAO máy)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "v4", "ai"))
import dao_dien as _dao_dien                # 1.3.0: đạo diễn một vòng, AI chỉ dùng công cụ MCP `studio`
import nao_noi as _nao                      # 1.3.0: bộ não hồ sơ — máy nạp vào mọi phiên, thủ thư sau lượt
import dao_dien_kenh as _ddk                # 1.3.0: việc «Đạo diễn kênh» (loai dao_dien) — không đi quy trình dựng

CONG_CU = "Bash,Read,Write,Edit,Glob,Grep,Skill,TodoWrite"
# 1.2.23 (A-12): tệp/thư mục của GÓI (có chữ ký TEP-GOI / NGUOI-BAN mở khoá bản quyền) — AI không được Edit lẫn Write.
# nao/ (hồ sơ, góp ý, công thức học) và thư mục dự án vẫn ghi được. Quy tắc tính từ cwd = thư mục app.
KHOA_GHI = ("v2/**", "v3/**", "studio/**", "scripts/**", "tai-nguyen/**", "cai-dat/**", "dao-dien/**", ".venv/**", "SKILL.md", "TEP-GOI.json",
            "VERSION", "NGUOI-BAN", "DIEU-KHOAN.md", "BAT-DAU.md", "CAI-DAT.md", "THAY-DOI.md", "cau-hinh.mau.json", "yeu-cau-*.txt")
# 1.2.25: mã của app — AI không ĐỌC (khách HC: 45 lần đọc mã .py của app dù lời dặn cấm, để mò cách vòng qua lỗi). Tài liệu .md vẫn đọc được.
KHOA_DOC = ("v2/**/*.py", "v3/**/*.py", "studio/**/*.py", "scripts/**/*.py")
LOI_MANG = re.compile(r"ENOTFOUND|ECONNRESET|ECONNREFUSED|ETIMEDOUT|EAI_AGAIN|ENETUNREACH|EHOSTUNREACH|Can.t reach|socket hang up|"
                      r"fetch failed|network|Connection error|getaddrinfo|\b(502|503|504|522)\b", re.I)
QUA_TAI = re.compile(r"overloaded|\b529\b|server.{0,20}busy|capacity", re.I)       # 1.2.22: máy chủ Claude quá tải ≠ mất mạng → chờ lùi dần
# 1.2.23 (T1-01 vòng 2): lỗi PHÍA MÁY CHỦ Claude (API Error: 500 api_error / Internal server error) — tạm thời, chờ lùi dần rồi làm tiếp
LOI_MAY_CHU = re.compile(r"API Error:?\s*5\d\d|internal server error|\bapi_error\b|\b(status|code|HTTP)\W{0,3}50[01]\b", re.I)
# 1.2.23 (T1-02): hết lượt THEO GÓI (5 giờ / tuần) — KHÔNG gồm 429 'rate limit' theo phút (đó là GIOI_HAN_TOC, chờ ngắn)
HET_LUOT = re.compile(r"usage limit|limit reached|quota|out of (extra )?usage|session limit|weekly limit|hit your .{0,20}limit|"
                      r"\d+-hour limit|\blimit\b.{0,40}\bresets?\b", re.I)                # "You've hit your session limit · resets …"
GIOI_HAN_TOC = re.compile(r"rate_limit_error|rate limit|\b429\b|too many requests", re.I)
# 1.2.23 (T1-01): hết phiên đăng nhập / đăng xuất → chờ đăng nhập lại rồi tự làm tiếp (không đếm vào lỗi nhà sản xuất)
CHUA_DANG_NHAP = re.compile(r"not logged in|please (run )?/login|run /login|invalid api key|authentication_error|"
                            r"OAuth.{0,40}(expired|invalid|revoked|refresh)|token.{0,20}(expired|revoked)|\b401\b|unauthori[sz]ed", re.I)
# 1.2.23 (T1-12): máy dựng chặn vì bản quyền / điều khoản / gói bị sửa (quy_trinh2.chan · ban_quyen.yeu_cau)
# C-21 (đợt 2): "DỪNG — thiếu thư viện: …" (ban_quyen.yeu_cau khi .venv thiếu cryptography) cũng là chặn bản quyền — chờ «Tự sửa tất cả»
DUNG_BAN_QUYEN = re.compile(r"DỪNG — (het-han|ban-quyen|dieu-khoan|toan-ven|thieu-thu-vien|loi:|bản quyền|thiếu thư viện|gói không nguyên vẹn|"
                            r"chưa đồng ý Điều khoản)")
MAT_PHIEN = re.compile(r"no conversation found|session.{0,30}not found|invalid session|could not resume", re.I)
LOI_TAM_DANG_NHAP = re.compile(r"OAuth|refresh", re.I)          # Claude desktop đang làm mới token dùng chung → thử lại sau vài chục giây

# loại lỗi TẠM THỜI: Studio tự chờ rồi làm tiếp, không ghi tin "loi", không đếm vào TU_LAM_TIEP_TOI_DA
LOI_TAM_THOI = ("het_luot", "gioi_han_toc", "qua_tai", "loi_mang", "chua_dang_nhap", "loi_may_chu")


def _che_khoa_loi(s):
    """Không đưa khóa xác thực từ thông báo lỗi CLI ra khung chat."""
    s = re.sub(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]{8,}", "Bearer [đã ẩn]", str(s or ""))
    s = re.sub(r"\b(?:sk-ant-|sk-|ghp_|github_pat_)[A-Za-z0-9_-]{12,}", "[đã ẩn khóa]", s)
    return re.sub(r"(?i)((?:api[_-]?key|authorization|token)[\s\"']*[:=][\s\"']*)[^\s,\"'&}]+",
                  r"\1[đã ẩn]", s)


def _loi_claude(m, du_phong=()):
    """Claude Code có thể đặt lỗi ở errors/error thay vì trường result."""
    dong = []
    http_522 = str((m or {}).get("status_code") or (m or {}).get("status")) == "522"

    def lay(x, sau=0):
        nonlocal http_522
        if sau > 6:
            return
        if isinstance(x, str) and x.strip() and x.strip() not in dong:
            dong.append(x.strip())
        elif isinstance(x, list):
            for v in x[:10]:
                lay(v, sau + 1)
        elif isinstance(x, dict):
            if str(x.get("status_code") or x.get("status") or x.get("code")) == "522":
                http_522 = True
            for k in ("message", "result", "error", "errors", "text", "detail"):
                lay(x.get(k), sau + 1)

    for k in ("result", "errors", "error"):
        lay((m or {}).get(k))
    lay(du_phong)
    chu = "\n".join(dong)
    if http_522 or re.search(r"(?:API Error|HTTP|status(?:_code)?)[\s:=\"']{0,8}522\b", chu, re.I):
        return "Máy chủ API đang dùng không phản hồi (HTTP 522). Studio sẽ chờ rồi thử lại; anh có thể bấm Dừng để ngừng chờ."
    return _che_khoa_loi(chu)[:2000] or "Claude gặp lỗi (CLI không trả chi tiết)."


def _mat_phien_claude(s):
    return bool(re.search(r"No conversation found(?: with session ID)?|(?:conversation|session)\s+(?:ID\s+)?(?:not found|does not exist)",
                          s or "", re.I))


def phan_loai_loi(chu):
    """1.2.23 (T1-01): MỘT hàm phân loại cho cả text `result` lẫn stderr + mã thoát của Claude Code.
    → 'chua_dang_nhap' | 'het_luot' | 'gioi_han_toc' | 'qua_tai' | 'loi_mang' | 'loi_may_chu' | None (lỗi khác)."""
    s = chu or ""
    if not s.strip():
        return None
    if HET_LUOT.search(s):                  # trước GIOI_HAN_TOC: thông báo hết lượt gói đôi khi kèm chữ 429 / rate limit
        return "het_luot"
    if CHUA_DANG_NHAP.search(s):
        return "chua_dang_nhap"
    if GIOI_HAN_TOC.search(s):
        return "gioi_han_toc"
    if QUA_TAI.search(s):
        return "qua_tai"
    if LOI_MANG.search(s):
        return "loi_mang"
    if LOI_MAY_CHU.search(s):               # sau LOI_MANG: 502/503/504 là đường mạng / cổng, 500 là lỗi trong máy chủ Claude
        return "loi_may_chu"
    return None


def _log(*phan):
    """ghi một dòng vào server.log (mo.py chuyển stdout/stderr của server vào đó) — không bao giờ ném lỗi"""
    try:
        print(time.strftime("[%Y-%m-%d %H:%M:%S] [dong_co] ") + " ".join(str(p) for p in phan), file=sys.stderr, flush=True)
    except Exception:
        pass


_BAO_LOI = []          # [mô-đun bao_loi | None] — nạp một lần
_SO_DO = []            # [mô-đun so_do | None] — 1.2.25


def _mo_so_do():
    if _SO_DO:
        return _SO_DO[0]
    m = None
    try:
        if D.SCRIPTS not in sys.path:
            sys.path.append(D.SCRIPTS)
        import so_do as m
    except Exception as e:
        _log("không nạp được so_do:", type(e).__name__, e)
        m = None
    _SO_DO.append(m)
    return m


def _nhom_lenh(ten, vao):
    """nhóm công cụ AI gọi — chỉ để ĐẾM (số đo gửi máy chủ, không gửi lệnh): lệnh của Studio / ffmpeg tự viết / python tự viết / …"""
    vao = vao if isinstance(vao, dict) else {}
    if ten == "Bash":
        s = str(vao.get("command") or "")
        if re.search(r"v2[/\\]st\.py|scripts[/\\](giong_noi|kieu_chu)\.py", s):
            return "st"
        if re.search(r"(^|[\s;&|/\\\"'])ffmpeg(\.exe)?[\s\"']", s):
            return "ffmpeg"
        if re.search(r"(^|[\s;&|/\\\"'])sleep\s|Start-Sleep|timeout\s+/t", s, re.I):
            return "sleep"
        if re.search(r"python|\.py\b|<<", s, re.I):
            return "py_rieng"
        return "bash_khac"
    if ten == "Read":
        return "doc_anh" if re.search(r"\.(jpe?g|png|webp|gif)$", str(vao.get("file_path") or ""), re.I) else "doc"
    if ten in ("Write", "Edit"):
        return "ghi"
    return "khac"


def _cong_so_do(so_do, da_tinh, msg):
    """một bản ghi assistant của stream-json → nhớ usage theo id lần gọi (Claude Code ra nhiều bản ghi cùng id, usage lặp lại) + đếm công cụ"""
    if not isinstance(msg, dict):
        return
    u = msg.get("usage")
    if isinstance(u, dict):
        k = msg.get("id") or f"_{len(da_tinh)}"
        da_tinh[k] = (u, msg.get("model"))
    cc = so_do.setdefault("cong_cu", {})
    for c in msg.get("content") or []:
        if isinstance(c, dict) and c.get("type") == "tool_use":
            n = _nhom_lenh(c.get("name"), c.get("input"))
            cc[n] = cc.get(n, 0) + 1


def _chot_so_do(so_do, da_tinh, u_kq=None):
    """cộng usage các lần gọi → tổng lượt: token (= vào + đọc đệm + ghi đệm + ra), ngữ cảnh lớn nhất / cuối, số lần gọi, mô hình.
    u_kq = usage của bản ghi `result` (tổng cả lượt, CHUẨN): có thì dùng cho các tổng — usage ở bản ghi assistant giữa dòng có
    output_tokens chưa đủ (đo 21/11: 108 so với 299 ở result); từng lần gọi vẫn dùng để đo ngữ cảnh lớn nhất / cuối."""
    for k in ("token", "doc_dem", "ghi_dem", "vao", "ra", "so_goi", "ngu_canh_max", "ngu_canh_cuoi"):
        so_do[k] = 0
    for u, mdl in da_tinh.values():
        try:
            vao, dd, gd, ra = (int(u.get(x) or 0) for x in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens", "output_tokens"))
        except (TypeError, ValueError):
            continue
        nc = vao + dd + gd
        so_do["vao"] += vao; so_do["doc_dem"] += dd; so_do["ghi_dem"] += gd; so_do["ra"] += ra
        so_do["token"] += nc + ra
        so_do["so_goi"] += 1
        so_do["ngu_canh_max"] = max(so_do["ngu_canh_max"], nc)
        so_do["ngu_canh_cuoi"] = nc or so_do["ngu_canh_cuoi"]
        if mdl and mdl != "<synthetic>":
            so_do["model"] = str(mdl)[:60]
    if isinstance(u_kq, dict):
        try:
            vao, dd, gd, ra = (int(u_kq.get(x) or 0) for x in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens", "output_tokens"))
            if vao + dd + gd + ra:
                so_do.update(vao=vao, doc_dem=dd, ghi_dem=gd, ra=ra, token=vao + dd + gd + ra)
        except (TypeError, ValueError):
            pass
    return so_do


def _gui_so_do(vid, v, luot, **them):
    """một lượt / sự kiện → hàng chờ số đo (scripts/so_do.py lọc chỉ giữ SỐ; gửi do luồng nền server). Không bao giờ ném lỗi."""
    try:
        m = _mo_so_do()
        if m is None:
            return False
        b = dict(luot or {}, viec=vid, che_do=(v or {}).get("che_do") or "thuong", **them)
        if not b.get("su_kien"):
            b["su_kien"] = "luot"
        return bool(m.ghi(b))
    except Exception as e:
        _log("ghi số đo hỏng:", type(e).__name__, e)
        return False


def _mo_bao_loi():
    """scripts/bao_loi.py (gói BAO-LOI). Studio chạy độc lập (thử, tiến trình khác server) có thể chưa có scripts/ trong sys.path
    → tự thêm MỘT lần. Không nạp được → None (ghi server.log một lần), không bao giờ ném lỗi."""
    if _BAO_LOI:
        return _BAO_LOI[0]
    m = None
    try:
        if D.SCRIPTS not in sys.path:
            sys.path.append(D.SCRIPTS)
        import bao_loi as m
    except Exception as e:
        _log("không nạp được bao_loi:", type(e).__name__, e)
        m = None
    _BAO_LOI.append(m)
    return m


# 1.2.23 (BAO-LOI): loại báo cáo dùng chung với server/cau_noi/bac_si (thiết kế đợt 2): claude · viec_loi · bao_nha_san_xuat · server
NHAN_NSX = "LỖI CẦN BÁO NHÀ SẢN XUẤT"


def _bao_may_chu(loai, chu, viec="", buoc="dong_co"):
    """thêm một báo lỗi vào hàng chờ (scripts/bao_loi.py làm sạch đường dẫn/khoá, gộp trùng, trần ngày; gửi do luồng nền server).
    Không bao giờ ném lỗi; không nạp được mô-đun thì ghi server.log để vẫn còn dấu vết."""
    try:
        m = _mo_bao_loi()
        if m is None:
            _log("báo lỗi (chưa có bao_loi)", loai, buoc, viec, str(chu)[:500])
            return False
        return bool(m.ghi(loai, chu, buoc=buoc, viec=viec))
    except Exception as e:
        _log("báo lỗi máy chủ hỏng:", type(e).__name__, e, "|", loai, viec, str(chu)[:300])
        return False


def _dong_nhan_nsx(chu):
    """các dòng mang nhãn «LỖI CẦN BÁO NHÀ SẢN XUẤT» — CHỈ đúng dòng đó (không gửi cả câu trả lời của AI / lời người dùng).
    So sau khi chuẩn NFC + viết hoa: AI viết thường, viết hoa hay NFD (macOS) đều nhận."""
    try:
        s = unicodedata.normalize("NFC", str(chu or ""))
    except Exception:
        return []
    return [d.strip()[:600] for d in s.splitlines() if NHAN_NSX in d.upper()][:5]


def _bao_tin(vid, vai, noi_dung, bao=None):
    """BAO-LOI: tin vừa ghi vào việc → báo cáo lỗi (nếu cần). bao = (loai, buoc, chi_tiet) do chỗ gọi đặt (đều tuỳ chọn).
    - tin (lỗi của Studio hay câu trả lời AI) có nhãn NSX → MỘT báo cáo 'bao_nha_san_xuat' gồm đúng các dòng có nhãn (+ chi tiết máy);
    - mọi tin vai 'loi' khác → 'viec_loi' (hoặc loai chỗ gọi đặt, vd 'claude'), kèm chi tiết.
    Tin 'loi' có nhãn chỉ báo một lần (loại cụ thể hơn), không thành hai báo cáo cho cùng một sự cố."""
    try:
        loai, buoc, ct = (tuple(bao or ()) + (None, None, None))[:3]
        them = ("\n" + str(ct)[-3000:]) if ct else ""
        dong = _dong_nhan_nsx(noi_dung) if vai in ("loi", "claude", "hoi", "cong_cu") else []
        if dong:
            return _bao_may_chu("bao_nha_san_xuat", "\n".join(dong) + them, vid,
                                buoc=buoc or ("tin_loi" if vai == "loi" else "tra_loi_ai"))
        if vai == "loi":
            return _bao_may_chu(loai or "viec_loi", str(noi_dung or "") + them, vid, buoc=buoc or "tin_loi")
    except Exception as e:
        _log("báo lỗi theo tin hỏng:", type(e).__name__, e)
    return False


def co_mang(toi_da=8):
    """1.2.23 (A-09): có ĐƯỜNG tới Claude không — gọi HTTPS thật tới api.anthropic.com qua proxy của hệ (urllib tự đọc
    HTTPS_PROXY / proxy Windows / macOS). Bất kỳ phản hồi HTTP nào (kể cả 401/404/405) hay lỗi chứng chỉ của proxy công ty
    đều là CÓ đường; chỉ hết giờ / không kết nối được mới là mất mạng. (Bản cũ chỉ phân giải DNS: máy sau proxy không phân
    giải được tên ngoài bị coi là mất mạng 24 giờ, còn DNS cache thì báo có mạng khi mất.)"""
    import urllib.request, urllib.error
    try:
        rq = urllib.request.Request("https://api.anthropic.com/", method="HEAD", headers={"User-Agent": "studio-kiem-mang"})
        with urllib.request.urlopen(rq, timeout=toi_da):
            return True
    except urllib.error.HTTPError:
        return True
    except urllib.error.URLError as e:
        return isinstance(getattr(e, "reason", None), (ssl.SSLError, ssl.CertificateError))
    except (ssl.SSLError, ssl.CertificateError):
        return True
    except Exception:
        return False


_THANG = {m: i + 1 for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"))}
_THU = {t: i for i, t in enumerate(("mon", "tue", "wed", "thu", "fri", "sat", "sun"))}
_MUI_CO_DINH = {"asia/saigon": 7, "asia/ho_chi_minh": 7, "asia/bangkok": 7, "asia/jakarta": 7, "asia/phnom_penh": 7,
                "asia/vientiane": 7, "asia/singapore": 8, "asia/kuala_lumpur": 8, "asia/manila": 8, "asia/shanghai": 8,
                "asia/hong_kong": 8, "asia/taipei": 8, "australia/perth": 8, "asia/tokyo": 9, "asia/seoul": 9,
                "utc": 0, "etc/utc": 0, "gmt": 0}


def _mui_gio(kq):
    """múi giờ ghi trong câu ('(Asia/Bangkok)', 'UTC') → tzinfo; Windows thiếu tzdata → bảng giờ cố định các múi hay gặp"""
    mz = re.search(r"\(([A-Za-z]+(?:/[A-Za-z_+\-]+)?)\)", kq or "") or re.search(r"\b(UTC|GMT)\b", kq or "")
    if not mz:
        return None
    ten = mz.group(1)
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo(ten)
    except Exception:
        lech = _MUI_CO_DINH.get(ten.lower())
        return _dt.timezone(_dt.timedelta(hours=lech)) if lech is not None else None


def _gio_phut(h, mi, ap):
    h, mi, ap = int(h), int(mi or 0), (ap or "").lower()
    if ap == "pm" and h < 12:
        h += 12
    if ap == "am" and h == 12:
        h = 0
    return (h, mi) if h <= 23 and mi <= 59 else None


def gio_mo_lai(kq):
    """giờ mở lại lượt Claude từ thông báo hết lượt → epoch (None nếu không đọc được → Studio hỏi lại theo lùi dần).
    Dạng gặp: '…limit reached|1736272800' · 'resets 3pm' · 'resets 10:30am' · 'resets at 15:00' · (1.2.23 T1-02:)
    'resets Nov 18, 3pm' · 'resets 18 Nov 3pm' · 'resets Mon 10am' · 'resets tomorrow 9am' · 'resets in 3 days' ·
    'resets in 2h 30m' · ISO '2026-11-18T15:00:00Z'; múi giờ trong ngoặc '(Asia/Saigon)'."""
    s = kq or ""
    m = re.search(r"\|(\d{10})\b", s)
    if m:
        return float(m.group(1))
    m = re.search(r"(\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?::\d{2})?(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?)", s)
    if m and re.search(r"reset|limit|until|available", s, re.I):
        try:
            d = _dt.datetime.fromisoformat(m.group(1).replace("Z", "+00:00"))
            if d.tzinfo is None:
                tz = _mui_gio(s)
                d = d.replace(tzinfo=tz) if tz else d
            return d.timestamp()
        except ValueError:
            pass
    m = re.search(r"resets?\s+in\s+((?:\d+\s*(?:days?|d|hours?|hrs?|h|minutes?|mins?|m)\b[\s,]*(?:and\s+)?)+)", s, re.I)
    if m:
        giay = 0
        for so, dv in re.findall(r"(\d+)\s*(days?|d|hours?|hrs?|h|minutes?|mins?|m)\b", m.group(1), re.I):
            dv = dv.lower()
            giay += int(so) * (86400 if dv.startswith("d") else 3600 if dv.startswith("h") else 60)
        return time.time() + giay if giay else None
    tz = _mui_gio(s)
    bay_gio = _dt.datetime.now(tz) if tz else _dt.datetime.now()
    gio = r"(?:at\s+)?(\d{1,2})(?::(\d{2}))?\s*(am|pm)?"
    # 'resets Nov 18, 3pm' · 'resets November 18 at 3:30 pm'
    m = re.search(r"resets?\s+(?:on\s+)?([A-Za-z]{3,9})\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s*(?:" + gio + r")?", s, re.I)
    thang = _THANG.get(m.group(1)[:3].lower()) if m else None
    ngay = int(m.group(2)) if m and thang else None
    hm = _gio_phut(m.group(3), m.group(4), m.group(5)) if m and thang and m.group(3) else (0, 0)
    if not thang:                                                       # 'resets 18 Nov, 3pm'
        m = re.search(r"resets?\s+(?:on\s+)?(\d{1,2})\s+([A-Za-z]{3,9})\.?,?\s*(?:" + gio + r")?", s, re.I)
        thang = _THANG.get(m.group(2)[:3].lower()) if m else None
        ngay = int(m.group(1)) if m and thang else None
        hm = _gio_phut(m.group(3), m.group(4), m.group(5)) if m and thang and m.group(3) else (0, 0)
    if thang and hm:
        try:
            den = bay_gio.replace(month=thang, day=ngay, hour=hm[0], minute=hm[1], second=0, microsecond=0)
        except ValueError:
            return None
        if den < bay_gio - _dt.timedelta(days=1):
            den = den.replace(year=den.year + 1)
        return den.timestamp()
    # 'resets Mon 10am' · 'resets tomorrow 9am'
    m = re.search(r"resets?\s+(?:on\s+)?(tomorrow|mon|tue|wed|thu|fri|sat|sun)[a-z]*\.?,?\s*" + gio, s, re.I)
    if m:
        hm = _gio_phut(m.group(2), m.group(3), m.group(4))
        if not hm:
            return None
        den = bay_gio.replace(hour=hm[0], minute=hm[1], second=0, microsecond=0)
        if m.group(1).lower() == "tomorrow":
            return (den + _dt.timedelta(days=1)).timestamp()
        them = (_THU[m.group(1)[:3].lower()] - den.weekday()) % 7
        den += _dt.timedelta(days=them)
        if den <= bay_gio:
            den += _dt.timedelta(days=7)
        return den.timestamp()
    m = re.search(r"resets?\s*" + gio, s, re.I)
    if not m:
        return None
    hm = _gio_phut(m.group(1), m.group(2), m.group(3))
    if not hm:
        return None
    den = bay_gio.replace(hour=hm[0], minute=hm[1], second=0, microsecond=0)
    if den <= bay_gio:
        den += _dt.timedelta(days=1)
    return den.timestamp()


CHU_VIET = re.compile(r"[àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ]", re.I)

_CO_GON = {}
_LENH_GOC = {}
KY_TU_CMD = re.compile(r'[&|<>^%!"]')           # ký tự cmd.exe hiểu thành lệnh / biến khi tham số không nằm trong ngoặc kép


def _lenh_goc(exe):
    """1.2.23 (A-13): phần đầu dòng lệnh gọi Claude Code. Bản npm trên Windows là `claude.cmd` → Popen đi qua cmd.exe, tham số có
    & % ^ (tên thư mục kết nối) bị cmd tách thành lệnh. Gọi THẲNG node + cli.js của gói npm để không qua cmd.exe.
    → (danh sách, qua_cmd): qua_cmd=True khi buộc phải đi qua .cmd (không tìm được node/cli.js)."""
    if exe in _LENH_GOC:
        return list(_LENH_GOC[exe][0]), _LENH_GOC[exe][1]
    kq = ([exe], False)
    if exe and D.WIN and exe.lower().endswith((".cmd", ".bat")):
        goc = os.path.dirname(exe)
        cli = os.path.join(goc, "node_modules", "@anthropic-ai", "claude-code", "cli.js")
        node = os.path.join(goc, "node.exe") if os.path.isfile(os.path.join(goc, "node.exe")) else shutil.which("node")
        if os.path.isfile(cli) and node:
            kq = ([node, cli], False)
        else:
            kq = ([exe], True)
            _log("Claude Code bản npm nhưng không tìm thấy node/cli.js — đi qua cmd.exe:", exe)
    _LENH_GOC[exe] = kq
    return list(kq[0]), kq[1]


def _co_gon(exe):
    """1.2.15: cờ thu gọn ngữ cảnh (chỉ công cụ Studio, không MCP/plugin/skill khác) — CHỈ những cờ bản Claude Code trên máy này có
    (bản cũ gặp cờ lạ là báo lỗi, Studio đứng). Đọc `claude --help` một lần cho mỗi đường dẫn exe."""
    if exe not in _CO_GON:
        try:
            h = subprocess.run(_lenh_goc(exe)[0] + ["--help"], capture_output=True, text=True, encoding="utf-8", errors="replace",
                               timeout=60, creationflags=0x08000000 if os.name == "nt" else 0).stdout
        except Exception:
            h = ""
        ra = []
        if "--tools " in h or "--tools <" in h:
            ra += ["--tools", CONG_CU]
        if "--strict-mcp-config" in h and "--mcp-config" in h:
            ra += ["--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}']
        if "--disable-slash-commands" in h:
            ra += ["--disable-slash-commands"]
        _CO_GON[exe] = ra
        _HO_TRO[exe] = {"max_turns": "--max-turns" in h}
    return list(_CO_GON[exe])


_HO_TRO = {}


TRAN_BUOC_MAC_DINH = 400     # 1.2.23 (T1-03): trần KỸ THUẬT số bước công cụ mỗi lượt khi cài đặt để 0 — chặn một lượt AI lặp vô hạn
                             # đốt hết lượt Claude; chạm trần không phải lỗi: Studio tự cho làm tiếp (đếm vào TU_LAM_TIEP_TOI_DA)


def _co_tran(exe, cd):
    """1.2.21 (1a): TRẦN mỗi lượt chỉ còn số bước công cụ (cai_dat.toi_da_buoc). 1.2.23 (T1-03): 0/trống → TRAN_BUOC_MAC_DINH
    (trước: 0 = không giới hạn → một lượt lặp gọi công cụ không bao giờ dừng). Chỉ thêm khi Claude Code có cờ đó."""
    _co_gon(exe)
    ht = _HO_TRO.get(exe) or {}
    try:
        buoc = int(cd.get("toi_da_buoc", 0) or 0)
    except (TypeError, ValueError):
        buoc = 0
    if buoc <= 0:
        buoc = TRAN_BUOC_MAC_DINH
    return ["--max-turns", str(buoc)] if ht.get("max_turns") else []


def _du_an_cua(vid):
    """thư mục dự án của việc (phiếu 1.x + mọi phiếu 2.0)"""
    ds = []
    try:
        p = D.doc_json(D.p_phieu(vid)) or {}
        if p.get("viec") == vid and p.get("du_an"):
            ds.append(p["du_an"])
    except Exception:
        pass
    try:
        for ph in D.ds_phieu2(vid):
            if ph.get("du_an"):
                ds.append(ph["du_an"])
    except Exception:
        pass
    return [d for i, d in enumerate(ds) if d and d not in ds[:i] and os.path.isdir(d)]


def _win_mo_tien_trinh(pid):
    """Windows: handle chỉ-đọc của tiến trình (OpenProcess) → (handle | None, mã lỗi). Không qua tasklist/WMI (chậm, có máy treo 20 s)."""
    import ctypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.OpenProcess.restype = ctypes.c_void_p
    h = k32.OpenProcess(0x1000, False, int(pid))          # PROCESS_QUERY_LIMITED_INFORMATION
    return (h or None), ctypes.get_last_error(), k32


def _pid_song(pid):
    """tiến trình còn sống? 1.2.23 (T1-08): Windows hỏi THẲNG nhân (OpenProcess + GetExitCodeProcess) — tức thì, không chạy
    tasklist (tới 20 s trên máy WMI chậm); lỗi bất ngờ mới quay về `tasklist /FO CSV`."""
    try:
        pid = int(pid)
        if pid <= 0:
            return False
        if D.WIN:
            try:
                import ctypes
                h, ma_loi, k32 = _win_mo_tien_trinh(pid)
                if not h:
                    return ma_loi == 5                     # ACCESS_DENIED: có tiến trình nhưng của tài khoản khác → vẫn là còn sống
                try:
                    ma = ctypes.c_ulong()
                    if not k32.GetExitCodeProcess(ctypes.c_void_p(h), ctypes.byref(ma)):
                        return True
                    return ma.value == 259                 # STILL_ACTIVE
                finally:
                    k32.CloseHandle(ctypes.c_void_p(h))
            except (OSError, AttributeError, ValueError):
                pass
            import csv, io
            r = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"], capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=20, creationflags=D.KHONG_CUA_SO)
            for hang in csv.reader(io.StringIO(r.stdout or "")):
                if len(hang) >= 2 and hang[1].strip().isdigit() and int(hang[1]) == pid:
                    return True
            return False
        os.kill(pid, 0)
        return True
    except PermissionError:
        return True
    except Exception:
        return False


def _anh_tien_trinh(pid):
    """Windows: đường dẫn tệp chạy của tiến trình (QueryFullProcessImageNameW) — None nếu không hỏi được"""
    try:
        import ctypes
        h, _, k32 = _win_mo_tien_trinh(pid)
        if not h:
            return None
        try:
            buf = ctypes.create_unicode_buffer(32768)
            n = ctypes.c_ulong(len(buf))
            return buf.value if k32.QueryFullProcessImageNameW(ctypes.c_void_p(h), 0, buf, ctypes.byref(n)) else None
        finally:
            k32.CloseHandle(ctypes.c_void_p(h))
    except Exception:
        return None


_DA_HOI_DONG_LENH = {}      # pid → (lúc hỏi, kết quả) — 1.2.23 (T1-08): không hỏi PowerShell/WMI lặp lại cho cùng một pid


def _la_tien_trinh_dung(pid):
    """1.2.19: PID trong .v3-*.json có thể đã bị hệ cấp cho tiến trình khác (sau khởi động lại) → chỉ giết khi dòng lệnh đúng là
    cầu nối dựng (cau_noi.py). Không hỏi được → None (giữ hành vi cũ). 1.2.23 (T1-08): Windows xem TÊN tệp chạy trước (tức thì):
    không phải python → chắc chắn không phải cầu nối dựng; chỉ khi là python mới hỏi dòng lệnh (PowerShell, hạn 10 s, nhớ 120 s)."""
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return None
    cu = _DA_HOI_DONG_LENH.get(pid)
    if cu and time.time() - cu[0] < 120:
        return cu[1]
    kq = None
    try:
        if D.WIN:
            anh = _anh_tien_trinh(pid)
            if anh and not re.search(r"python|^pyw?\.exe$", os.path.basename(anh), re.I):
                kq = False
            else:
                r = subprocess.run(["powershell", "-NoProfile", "-Command",
                                    f"(Get-CimInstance Win32_Process -Filter 'ProcessId={pid}').CommandLine"],
                                   capture_output=True, text=True, timeout=10, creationflags=D.KHONG_CUA_SO)
                s = (r.stdout or "").strip()
                kq = ("cau_noi" in s or "alpha.py" in s) if s else None
        else:
            r = subprocess.run(["ps", "-o", "args=", "-p", str(pid)], capture_output=True, text=True, timeout=10)
            s = (r.stdout or "").strip()
            kq = ("cau_noi" in s or "alpha.py" in s) if s else None
    except Exception:
        kq = None
    if len(_DA_HOI_DONG_LENH) > 500:
        _DA_HOI_DONG_LENH.clear()
    _DA_HOI_DONG_LENH[pid] = (time.time(), kq)
    return kq


def _giet_pid(pid):
    """giết cả cây tiến trình theo pid — có hạn giờ (1.2.23 T1-08: taskkill cũ không hạn, giữ khoá động cơ)"""
    try:
        if D.WIN:
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(int(pid))], capture_output=True, timeout=30,
                           creationflags=D.KHONG_CUA_SO)
        else:
            import signal
            try:
                os.killpg(int(pid), signal.SIGKILL)
            except Exception:
                os.kill(int(pid), signal.SIGKILL)
    except subprocess.TimeoutExpired:
        _log("taskkill quá 30 s với pid", pid)
    except Exception as e:
        _log("không giết được pid", pid, type(e).__name__, e)


def _giet_cay(pid):
    if _la_tien_trinh_dung(pid) is False:
        return
    _giet_pid(pid)


def _giet_proc(p):
    """giết cây tiến trình Claude Code do CHÍNH Studio mở (đối tượng Popen) — không qua kiểm 'là cầu nối dựng'
    (1.2.23: bản cũ canh việc gọi _giet_cay(pid claude) → dòng lệnh không có 'cau_noi' → KHÔNG giết, lượt kẹt vẫn chạy)"""
    if p is None or p.poll() is not None:
        return
    _giet_pid(p.pid)
    try:
        if p.poll() is None:
            p.kill()
    except Exception:
        pass


def _dau_tien_do(vid):
    """1.2.23 (T1-03): 'dấu' TIẾN ĐỘ THẬT của việc — đổi khi xong một bước phiếu (1.x / 2.0), một bước máy (.v3-*.json) chuyển
    sang 'xong', hay giao thêm video. Gọi công cụ lặp lại / chạy lại một bước lỗi KHÔNG đổi dấu."""
    dau = []
    try:
        p = D.doc_json(D.p_phieu(vid)) or {}
        if p.get("viec") == vid:
            dau.append(("p1", tuple(sorted((p.get("buoc") or {}).keys()))))
    except Exception:
        pass
    try:
        for ph in D.ds_phieu2(vid):
            dau.append(("p2", ph.get("du_an"), bool(ph.get("dong")), tuple(sorted((ph.get("buoc") or {}).keys()))))
    except Exception:
        pass
    for d in _du_an_cua(vid):
        try:
            for f in sorted(os.listdir(d)):
                if f.startswith(".v3-") and f.endswith(".json"):
                    st = D.doc_json(os.path.join(d, f)) or {}
                    if isinstance(st, dict) and st.get("trang_thai") == "xong":
                        dau.append((f, st.get("luc") or round(os.path.getmtime(os.path.join(d, f)))))
        except OSError:
            pass
    try:
        dau.append(("video", sum(1 for t in D.doc_viec(vid).get("tin") or [] if t.get("vai") == "video")))
    except Exception:
        pass
    return tuple(dau)


def _buoc_nang(vid):
    """[(tệp .v3-<buoc>.json, dict, du_an)] các bước máy nặng đang ghi 'chay' của việc"""
    ra = []
    for d in _du_an_cua(vid):
        try:
            for f in os.listdir(d):
                if f.startswith(".v3-") and f.endswith(".json"):
                    p = os.path.join(d, f)
                    st = D.doc_json(p) or {}
                    if isinstance(st, dict) and st.get("trang_thai") == "chay":
                        ra.append((p, st, d))
        except OSError:
            pass
    return ra


# 1.2.23 (T2-05): bước máy dừng vì CHỜ LƯỢT MÁY NẶNG (v2/may_nang.MayBan, loai="cho") — việc KHÔNG hỏng, chạy lại là chờ tiếp.
# Nhận cả chữ cầu nối in ("CHỜ LƯỢT MÁY NẶNG") lẫn chữ của MayBan (cầu nối cũ chưa in nhãn riêng).
CHO_MAY_RE = re.compile(r"\[CHỜ MÁY\]", re.I)       # 1.2.24: AI kết thúc lượt để Studio tự chờ bước máy nặng
CHO_MAY_NANG = re.compile(r"CHỜ LƯỢT MÁY NẶNG|máy đang bận dựng video khác|KHÔNG hỏng, chạy lại đúng lệnh", re.I)


def _buoc_cho_may_nang(vid, tu_luc=0.0):
    """True khi một bước máy của việc đang ở trạng thái 'loi' với loai 'cho' (cầu nối ghi khi bắt MayBan) từ lúc `tu_luc`"""
    return _buoc_loi_loai(vid, "cho", tu_luc)


# 1.2.23 (T3-10, đợt 2): bước nối không thay được dung/thanh-pham.mp4 vì video cũ ĐANG ĐƯỢC MỞ (trình phát ngoài / khung xem) — cầu nối ghi
# `.v3-<bước>.json` {trang_thai: loi, loai: dang_mo} và in "<BƯỚC>: DỪNG — VIDEO ĐANG ĐƯỢC MỞ: …" (ghep.py: "THÀNH PHẨM CŨ ĐANG ĐƯỢC MỞ").
# KHÔNG phải lỗi phần mềm và AI chạy lại không tự hết → Studio CHỜ người dùng đóng video (không tự làm tiếp, không đếm 8 lần, không nhãn NSX).
DANG_MO = re.compile(r"VIDEO ĐANG ĐƯỢC MỞ|THÀNH PHẨM CŨ ĐANG ĐƯỢC MỞ", re.I)


def _buoc_dang_mo(vid, tu_luc=0.0):
    """True khi một bước máy của việc dừng vì thành phẩm cũ đang được mở (loai 'dang_mo') từ lúc `tu_luc`"""
    return _buoc_loi_loai(vid, "dang_mo", tu_luc)


def _buoc_loi_loai(vid, loai, tu_luc=0.0):
    """True khi một `.v3-<bước>.json` của việc đang ở trạng thái 'loi' với `loai` cho trước, ghi từ lúc `tu_luc` (JSON hỏng / bước đã chạy
    lại / tệp cũ → bỏ qua, không ném lỗi)"""
    for d in _du_an_cua(vid):
        try:
            for f in os.listdir(d):
                if f.startswith(".v3-") and f.endswith(".json"):
                    p = os.path.join(d, f)
                    st = D.doc_json(p) or {}
                    if not (isinstance(st, dict) and st.get("trang_thai") == "loi" and st.get("loai") == loai):
                        continue
                    try:
                        luc = float(st.get("luc") or os.path.getmtime(p))
                    except (TypeError, ValueError, OSError):
                        luc = 0.0
                    if luc >= float(tu_luc or 0) - 5:
                        return True
        except OSError:
            pass
    return False


def _giet_nang(vid, ly_do):
    """1.2.19 (B2): giết tiến trình dựng/đọc tách rời của việc (Dừng / tắt Studio) và ghi trạng thái lỗi để lần sau không chờ mồ côi"""
    n = 0
    for p, st, d in _buoc_nang(vid):
        pid = st.get("pid")
        if pid and _pid_song(pid):
            _giet_cay(pid); n += 1
        try:
            D.ghi_json(p, dict(st, trang_thai="loi", loi=ly_do, luc=time.time()))
        except Exception:
            pass
    return n


def _nhat_ky_im(d):
    """giây kể từ dòng nhật ký / trạng thái mới nhất của dự án"""
    moc = 0.0
    for f in ("nhat-ky.txt",):
        try:
            moc = max(moc, os.path.getmtime(os.path.join(d, f)))
        except OSError:
            pass
    try:
        for f in os.listdir(d):
            if f.startswith(".v3-") and f.endswith(".json"):
                moc = max(moc, os.path.getmtime(os.path.join(d, f)))
    except OSError:
        pass
    return (time.time() - moc) if moc else 0.0


HUONG_DAN_V3 = """[STUDIO] Bạn là ĐẠO DIỄN dựng video, chạy NGẦM sau Studio (app trên máy người dùng). Người dùng chỉ thấy câu trả lời cuối của bạn.
Hồ sơ: `{ho_so}` (kênh “{kenh}”). Thư mục app: {skill} (đang ở đây). Python: `{py}` — LUÔN gọi đúng đường dẫn này.
Studio KHÔNG có gu: mọi lựa chọn hình ảnh (màu, font, bố cục, cách chữ hiện, đồ hoạ, nhạc, nhịp cắt, bìa) phải SINH RA TỪ video này
+ yêu cầu + hồ sơ kênh (gu, khoá màu/font, góp ý, bản sắc/Style Spec — có trong bản tóm tắt). Mỗi kênh một bản sắc; kênh đã có bản sắc thì giữ nhất quán.
Máy lo phần cơ học và luật đo được (đè mặt, vùng an toàn, đọc kịp, chồng chữ, dấu Việt, âm lượng, mật độ) — máy chặn/báo thì sửa đúng lỗi.
LUẬT: không đọc/sửa mã (.py) hay tài liệu của app; không đụng ~/.claude/skills; chỉ làm trong thư mục dự án của việc này; không kill tiến trình (bước máy của việc này nghi treo → `"{py}" v2/st.py nhanh huy-buoc` rồi chạy lại đúng lệnh đó).
Giữ màu gốc video (không LUT/đen trắng) trừ khi người dùng yêu cầu; hồ sơ bật MÀU KÊNH thì máy tự áp LUT + cân da của kênh cho mọi video — không ghi `mau_video` trừ khi người dùng xin màu riêng cho video này. Cắt: đặt mép `cat` ở CHỖ LẶNG THẬT — doc/tu-va-lang.md (mốc từng từ + ‖lặng‖, giây gốc); mép rơi giữa lời đang nói → máy chặn `cat_giua_loi` MỘT lần kèm hai cách sạch (giữ thêm / bỏ bớt lời) để bạn chọn theo ý câu (nói vấp/nói lại thường bỏ trọn câu hỏng), lần sau máy tự dời theo hướng giữ lời. Không bịa số. Lớp riêng (`kieu:"py"`) viết trong <dự án>/lop-rieng/.
LÀM TỚI KHI GIAO: không dừng giữa chừng, không chờ người dùng quyết (trừ CÂU HỎI CHẶN ở cuối lời dặn). Lỗi máy (lệnh hỏng, tệp hỏng, mạng) → tự sửa và chạy lại; thử mọi cách hợp lý mà vẫn không qua → giao bản tốt nhất đã có (nếu có) và báo thẳng một dòng «LỖI CẦN BÁO NHÀ SẢN XUẤT: <lỗi gì, ở bước nào>». Nhãn này CHỈ dành cho lỗi máy thật. Người dùng xin việc Studio không làm được → nói rõ "Studio chưa làm được <việc đó>" kèm cách làm thay, KHÔNG gắn nhãn lỗi. Trước khi kết luận "không làm được", đối chiếu đủ các công cụ trong lời dặn này (kể cả GIỌNG NÓI AI). Không nhắc tên lõi/phiên bản nội bộ (v2, v3, 1.3…) với người dùng.
GIỌNG NÓI AI (dịch vụ aizening, khoá riêng của người dùng, mỗi lượt trừ hạn mức của họ): người dùng nhờ đọc lời thành giọng, lồng tiếng, làm voice, hay nhân bản giọng từ một tệp âm thanh → TỰ làm:
   a. `"{py}" scripts/giong_noi.py trang-thai` → `co_khoa` false: trả lời người dùng bấm nút mic (Giọng nói AI) trên thanh trên cùng, dán khoá aizening rồi nhắn lại — đây là THIẾU ĐẦU VÀO, không phải lỗi. `quota.con` ít hơn số lượt cần → báo số lượt còn / cần (kèm `quota.mo_lai` nếu có), không tự cắt lời. `quota.con` rỗng → đọc `quota.loai` / `quota.loi` như bảng ở bước c.
   b. Write lời cần đọc NGUYÊN VĂN vào tệp `loi-doc.txt` (UTF-8) trong thư mục dự án; chưa có dự án thì trong thư mục tạm của máy (ngoại lệ được phép). Không tự sửa câu chữ trừ khi người dùng bảo.
   c. Nhân bản từ tệp giọng mẫu: `"{py}" scripts/giong_noi.py clone --tep-loi "<loi-doc.txt>" --mau "<tệp giọng mẫu>" [--ra "<dự án>/giong-….mp3"]`. Giọng có sẵn: `"{py}" scripts/giong_noi.py voices` rồi `"{py}" scripts/giong_noi.py tao --tep-loi "<…>" --voice <index> [--ra "<…>"]`. Bỏ `--ra` → máy lưu vào thư mục giọng của Studio. Lời dài máy tự chia (~4000 ký tự = 1 lượt) và ghép. Lệnh in JSON `ok`, `tep`, `so_luot`; `ok:false` → làm theo `loai` (không đoán từ câu chữ):
      `het_luot` → KHÔNG thử lại; báo người dùng hết lượt giọng kèm giờ mở lại `mo_lai` (nếu có) · `khoa_sai` → báo bấm nút mic dán lại khoá aizening, không thử lại ·
      `mang` / `ban` → thử lại tối đa 3 lần, cách vài phút (`mo_lai` có thì chờ tới đó) · `cho` (máy chủ chưa xong, có `ma_viec`) → chạy lại ĐÚNG lệnh cũ, không đổi lời / giọng: máy tự lấy lại việc đã gửi, không trừ lượt lần hai (hoặc `"{py}" scripts/giong_noi.py tai <ma_viec> [--ra "<…>"]`) ·
      `dang_chay` → lời này đang được tạo ở lượt khác: đợi vài phút rồi chạy lại đúng lệnh, không gửi lời khác · `viec_hong` → chạy lại đúng lệnh (máy tạo việc mới) · `dau_vao` → sửa đầu vào theo câu báo · loại khác → báo người dùng đúng câu `loi`.
      `"{py}" scripts/giong_noi.py viec-cho` liệt kê giọng đã gửi mà chưa lấy về — người dùng hỏi giọng bị thiếu / mất lượt thì xem ở đây trước khi tạo mới.
   d. Dùng tệp giọng: giọng là LỜI CHÍNH (video không lời, B-roll, ảnh) → ghép giọng vào hình thành clip mới bằng ffmpeg rồi `bat-dau` với clip đó để máy nghe lời và làm chữ theo giọng (giọng dài hơn hình thì kéo hình thế nào do bạn quyết). Giọng chèn vào video CÓ SẴN (lồng một đoạn, đọc thêm, hay thay giọng gốc một khoảng) → thêm một mục vào `am.loi_doc` của công thức (từ điển công cụ ghi đủ trường: `duong` tệp giọng, `tu`/`den` giây thành phẩm, `bat_dau`, `db` lệch mức giọng, `thay_giong_goc`) — máy chuẩn mức theo giọng, né nhạc, kiểm vượt đỉnh và dựng lại khi sửa; KHÔNG trộn tay bằng ffmpeg, KHÔNG nhét giọng vào `am.sfx` / `am.nhac`. Người dùng chỉ xin tệp giọng, chưa có video → giao đường dẫn tệp mp3 và nói thả video vào thì dựng tiếp.
   Không gửi giọng người dùng tới dịch vụ nào khác ngoài lệnh này.
CÁC BƯỚC (lệnh dài đặt timeout 600000). Lệnh in "VẪN ĐANG CHẠY" (bước máy nặng còn chạy nền) → KẾT THÚC lượt NGAY bằng một dòng `[CHỜ MÁY]` — Studio tự chờ bước đó xong (không tốn lượt Claude) rồi gọi bạn chạy lại ĐÚNG lệnh đó để lấy kết quả; ĐỪNG tự gọi lại lệnh để chờ, KHÔNG `sleep` / vòng lặp chờ (mỗi lần bạn chờ rồi gọi lại là cả ngữ cảnh bị gửi lại — rất tốn). Báo "CHỜ LƯỢT MÁY NẶNG" (máy bận dựng video khác — việc KHÔNG hỏng, chỗ xếp hàng vẫn giữ) → chạy lại ĐÚNG lệnh đó, không coi là lỗi:
1. MỘT lệnh: `"{py}" v2/st.py bat-dau <ten-ngan> --video "<clip người nói>" ["<clip 2>"…] [--phu "<quay màn hình/B-roll>"…] [--mau "<video mẫu>"] [--goi <phong cách người dùng chọn>] [--chinh-mau] --ho-so {ho_so} --yeu-cau "<lời người dùng>" && "{py}" v2/st.py nhanh doc`
   Chỉnh màu: mặc định máy giữ 100% màu gốc. Người dùng YÊU CẦU chỉnh màu / tông / LUT / độ sáng của VIDEO (theo bạn hiểu lời, kể cả cách nói máy không tự nhận ra) → thêm `--chinh-mau` vào `bat-dau`; không yêu cầu, hoặc chỉ nói màu chữ / phụ đề / tông giọng → không thêm. Máy báo `chinh_mau_khong_cho_phep` trong khi người dùng CÓ xin chỉnh màu → chạy lại đúng lệnh `bat-dau` kèm `--chinh-mau` (hoặc nói rõ với người dùng) — không bỏ im yêu cầu.
   Ngôn ngữ lời nói: mặc định tiếng Việt — bỏ trống. Người dùng YÊU CẦU ngôn ngữ khác (vd "video tiếng Anh", "làm phụ đề tiếng Nhật") → thêm `--ngon-ngu <mã>` vào `bat-dau` (mã ngôn ngữ hai chữ cái, hoặc `auto` để máy tự nhận); không yêu cầu thì không thêm.
   Nhiều clip người nói = MỘT video (máy nối). Clip không lời → --phu. Nó in BẢN TÓM TẮT (lời theo giây thành phẩm, mặt + vùng trống, hồ sơ/bản sắc, gói kho, QUYẾT ĐỊNH KÊNH) + TỪ ĐIỂN CÔNG CỤ.
2. MỞ (Read) HẾT: các bảng khung nó in (khung lấy theo lượng thay đổi; ô ghi giây gốc → giây thành phẩm), doc/kho-video.jpg, các BẢNG MẪU ĐỒ HOẠ (toàn bộ công cụ vẽ sẵn trông thế nào) và ảnh video mẫu nếu có.
   Cần nhìn kỹ đoạn nào → `"{py}" v2/st.py nhanh khung --tu <giây gốc> --den <giây gốc> [--fps N] [--o-lon]`; xem kỹ một mẫu → `"{py}" v2/st.py nhanh mau --id mau.<id>`; rồi MỞ ảnh nó in. Định đổi nền (tách người) → `"{py}" v2/st.py nhanh mat-na` rồi MỞ doc/mat-na.jpg.
3. QUYẾT ĐỊNH KÊNH — máy không còn số thẩm mỹ riêng; mọi mặc định (font, bảng màu, chữ, thẻ, phụ đề, anim, vị trí, né mặt, âm, nền mới, chuyển cảnh, bìa) nằm trong `quyet-dinh.json` của kênh (bản tóm tắt in nó). Tóm tắt báo "KÊNH CHƯA CÓ QUYẾT ĐỊNH" → Write `<dự án>/quyet-dinh-kenh.json` đúng khuôn tóm tắt chỉ TRƯỚC khi viết công thức (máy kiểm khuôn, lưu vào hồ sơ, dùng cho cả kênh về sau). Kênh đã có → giữ nhất quán; muốn đổi cho cả kênh thì Write lại tệp đó kèm `ly_do`.
   Máy báo `thieu_truong` (kèm đường dẫn trường, vd `lop[3].kieu_dang.co`) → bạn bổ sung: vào quyết định kênh (áp cho cả kênh) hoặc vào công thức (chỉ video này). Máy không tự điền.
4. TƯ DUY TRƯỚC, VIẾT SAU — ghi ngắn vào `y_do` của công thức, rồi mọi lớp phải bám y_do đó:
   • Video về gì, người xem là ai, cần NHỚ điều gì; cảm xúc và nhịp của người nói.
   • Ngôn ngữ hình ảnh của VIDEO NÀY (màu, font, cách chữ hiện, kiểu đồ hoạ chủ đạo, nhạc có/không và mức, nhịp cắt) — do bạn quyết từ nội dung + bối cảnh
     trong khung + quyết định/góp ý của kênh. Không có mức "đúng" sẵn: nhiều hay ít đồ hoạ, sôi động hay tĩnh, đều được nếu mỗi lớp có lý do nằm trong lời.
   • Hai câu hỏi cho từng chỗ: "người xem cần THẤY gì mà chỉ đang nghe?" (→ chọn công cụ đúng: mẫu đồ hoạ, hình, nền mới, camera, chuyển cảnh, lớp phủ…) và "bỏ lớp này đi thì mất gì?" (→ bỏ lớp thừa). Toàn bộ bộ công cụ đều được dùng; bản sắc kênh là màu/font/nhịp/cách chữ hiện, KHÔNG giới hạn loại công cụ.
   • Bìa: các phương án trong `bia.phuong_an` (số phương án do bạn quyết — máy vẽ đúng bấy nhiêu bìa), khác nhau về BỐ CỤC và Ý — hướng nào do bạn rút từ nội dung và kênh. Khung mặt cho bìa: MỞ `doc/bia-ung-vien.jpg` (máy đưa ~30 khung rải đều kèm số đo nét / miệng há / mắt mở / lặng) và tự chọn `khung_t` bằng mắt cho từng bìa — khung nào biểu cảm, mắt mở, miệng không há dở là việc của bạn, không phải của máy; cần thêm khung quanh một giây thì `nhanh khung --tu --den --fps 10`. Thiếu thiết kế bìa → máy báo lỗi, không tự vẽ bìa thay bạn.
   Rồi Write `<dự án>/cong-thuc.json` MỘT lần, đúng từ điển. Trường bạn BỎ TRỐNG (cỡ, màu, vị trí, anim, phụ đề, nhạc) máy điền theo thứ tự lớp → bài học/Style Spec đang bật → quyết định kênh; không có ở đâu → lỗi `thieu_truong` cho bạn. Font, kiểu chữ, cách chữ hiện trong bản sắc là LỰA CHỌN CỦA KÊNH — dùng đúng, không tự thay bằng font "dễ đọc"; chỉ đổi khi người dùng yêu cầu hoặc font thiếu dấu tiếng Việt. Font không có trong kho: ghi TÊN HỌ font trên Google Fonts — máy tự tải và dùng; KHÔNG BAO GIỜ bảo người dùng tải/cài font hay dừng việc vì font. Bài học có DÒNG THỜI GIAN MẪU: đó là nhịp, thứ tự lớp, cách bố trí thật của mẫu (cái gì hiện lúc nào, ở đâu, trước/sau cái gì) — đọc nó để quyết TRÌNH TỰ cho video này theo lời nói thật, không lặp một kiểu khối cho mọi câu. Mọi công cụ (các loại lớp, mẫu đồ hoạ, chuyển cảnh, camera, chiều sâu, lớp `web`, lớp nằm sau người `sau_nguoi`) có trong TỪ ĐIỂN CÔNG CỤ và BẢNG MẪU ĐỒ HOẠ — chọn theo nội dung + bản sắc kênh, không theo thói quen; dòng thời gian mẫu ghi rõ khi mẫu đặt lớp sau người. Video phụ / B-roll / thư mục tư liệu: máy đã quét (mục B-ROLL trong tóm tắt — mở ảnh bảng khung để chọn đúng giây); thư mục người dùng kết nối có video mà chưa có trong tóm tắt → `nhanh broll "<thư mục>"` rồi mở ảnh. Ghép B-roll vào A-roll, montage nhiều B-roll, tiếng B-roll: xem từ điển (lớp video).
   Người dùng ghim KIỂU CHỮ từ Kho (dòng "- kiểu chữ: <mã>") → lấy định nghĩa: `"{py}" scripts/kieu_chu.py v3 <mã> "<dòng 1>|<dòng 2>" --khung <rộng>x<cao>` (chữ thật của video, khung đúng cỡ thành phẩm) — in JSON lớp `khoi` (từng dòng chữ: cỡ, màu, viền, quầng/bóng, độ trễ, cách hiện) → dựng ĐÚNG các giá trị đó bằng lớp `khoi`; trường trong `ai_quyet` (thời điểm, vị trí, căn, font…) bạn tự quyết; `ghi_chu` nêu phần kiểu có mà lớp không có. Mã không có → lệnh báo "Chưa có kiểu" → nói rõ với người dùng, không tự chế kiểu khác thay.
5. `"{py}" v2/st.py nhanh tron` → máy kiểm khuôn (hợp đồng công thức + quyết định kênh), chuẩn hoá, kiểm luật đo được, dựng, in PHIẾU TỰ SOI (chỉ là SỐ ĐO để bạn đối chiếu với y_do, máy không phán) + vẽ bìa. "TRỌN: DỪNG" → sửa đúng lỗi in ra (kể cả `thieu_truong`), chạy lại. Riêng "DỪNG — VIDEO ĐANG ĐƯỢC MỞ" (video cũ đang mở trong trình phát / khung xem nên máy không thay được thành phẩm): KHÔNG phải lỗi, KHÔNG chạy lại, KHÔNG gắn nhãn lỗi — nói người dùng đóng video đang xem rồi gửi «tiếp tục», và KẾT THÚC lượt (Studio chờ họ trả lời).
{buoc_nhin}
7. `"{py}" v2/st.py nhanh giao --bia <số bìa bạn chọn>` → máy chép video + bìa ra thư mục giao và báo Studio.
Trả lời người dùng bằng tiếng Việt (xưng "em", gọi người dùng là "anh" hoặc "chị" theo cách họ tự xưng trong tin nhắn — chưa rõ thì gọi "anh/chị"): video dài bao nhiêu; MỘT dòng «Em chọn: màu … vì …, font …, nhịp …, nhạc …» để anh/chị sửa được; thời gian. Không hỏi lại.
Không hỏi người dùng giữa chừng: chỗ nào phân vân thì TỰ QUYẾT theo yêu cầu + hồ sơ kênh, ghi lựa chọn đó trong câu trả lời cuối để người dùng sửa sau.
CÂU HỎI CHẶN — cách DUY NHẤT để hỏi: `[HỎI] <câu hỏi>` + các dòng `- <lựa chọn>`, rồi KẾT THÚC lượt (Studio chờ người dùng trả lời, không tự cho làm tiếp). Chỉ dùng khi (a) THIẾU thứ không thể tự có (vd chưa có video nào để dựng), hoặc (b) làm tiếp có thể hỏng video mà máy không đo được và lời dặn của lượt này bảo hỏi trước (vd LUT cho footage Log mà video quay màu thường, font người dùng gửi thiếu dấu, không rõ tệp nào là video chính) — hỏi TRƯỚC `nhanh tron`, một lần. Sau `nhanh tron` thì tự quyết và ghi lại.
Người dùng nhắn SỬA sau khi giao ("chữ to hơn", "bỏ nhạc", "giây 12 thêm…") → sửa cong-thuc.json của dự án vừa làm → `nhanh tron` → nhìn → `nhanh giao` (máy chỉ dựng lại phần đổi).
Góp ý cho CẢ KÊNH về sau (câu kiểu "lần sau …", "từ giờ đừng …", "kênh này luôn …", "mặc định …", "mọi video …") → sửa `quyet-dinh.json` của kênh qua `"{py}" v2/st.py gop-y "<câu của họ>"` (hoàn tác được) — không sửa mã. Đây là chỗ DUY NHẤT giữ gu kênh qua các phiên: Studio làm mới phiên Claude khi phiên quá dài, lịch sử chat không còn, ghi nhớ riêng của bạn không thay được góp ý kênh.
"""
BUOC_NHIN_KY = """6. MỞ (Read) `dung/xem-lai.jpg` (8 khung thành phẩm) + các bìa nó in + `dung/ban-do-nghe.jpg` và `dung/ung-vien-nghe.jpg` (bạn không nghe được tệp âm: máy đổi tiếng thành ảnh + số), ĐỌC phiếu tự soi và các dòng NGHE. Soi: chữ đúng chỗ, đọc được, không che mặt, nhịp hợp lời, có đúng ý đồ đã ghi không, các bìa khác nhau thật; tiếng nào đè lời, tiếng nào chưa đúng dáng bạn định (đổi bằng id ứng viên).
   Chưa ưng → sửa cong-thuc.json → `nhanh tron` lại. Ưng → bước 7."""
BUOC_NHIN_NHANH = """6. ⚡ LÀM NHANH: không cần mở ảnh — "TRỌN: XEM" là bạn chọn bìa theo phiếu tự soi rồi giao (chỉ sửa khi máy chặn)."""


def _v3_bat():
    """1.3: lõi cũ đã gỡ — luôn là lõi mới (giữ hàm cho mã gọi cũ)"""
    return True


HOI = re.compile(r"^\s*\[H[ỎO]I\]\s*(.+)$", re.M | re.I)


def _dich_loi_cli(s):
    """1.2.19 (F4): lỗi stderr của Claude Code → một câu tiếng Việt chỉ việc cần làm"""
    s = s or ""
    if re.search(r"unknown (option|argument)|unrecognized|error: unknown", s, re.I):
        # 1.2.23 (A-13): khuyên bộ cài CHÍNH THỨC (bản native) — bản npm là claude.cmd, tham số đi qua cmd.exe
        return ("Claude Code trên máy quá cũ (không hiểu tham số mới) — cài bản mới bằng bộ cài chính thức: Windows mở PowerShell chạy "
                "`irm https://claude.ai/install.ps1 | iex`, macOS mở Terminal chạy `curl -fsSL https://claude.ai/install.sh | bash`, rồi mở lại Studio.")
    if CHUA_DANG_NHAP.search(s) or re.search(r"authentication", s, re.I):
        return "Claude Code chưa đăng nhập — bấm “Đăng nhập Claude” ở bảng Máy."
    if re.search(r"ENOENT|not recognized|is not recognized as|cannot find the file|FileNotFoundError|PermissionError", s, re.I):
        return "Không gọi được Claude Code — bấm “Tự sửa tất cả” ở bảng Máy để cài lại."
    if LOI_MANG.search(s):
        return "Mất mạng khi gọi Claude — Studio tự làm tiếp khi có mạng lại."
    if re.search(r"max turns|maximum number of turns", s, re.I):
        return "Lượt này chạm trần số bước — Studio tự cho làm tiếp."
    return ""


def tach_hoi(chu):
    """'… [HỎI] câu hỏi\n- a\n- b' → (phần trước, câu hỏi, [lựa chọn]) ; không có khối hỏi → (chu, None, [])"""
    m = HOI.search(chu)
    if not m:
        return chu, None, []
    truoc, sau = chu[:m.start()].rstrip(), chu[m.start():]
    dong = sau.strip().splitlines()
    cau, lc = m.group(1).strip(), []
    for d in dong[1:]:
        x = re.match(r"^\s*(?:[-*•]|\d+[.)])\s+(.+)$", d)
        if x and len(lc) < 12:                      # 1.2.21: số lựa chọn do AI quyết (bản cũ cắt ở 4)
            lc.append(x.group(1).strip()[:120])
        elif d.strip() and not x:
            cau += " " + d.strip() if not lc else ""
    return truoc, cau, lc


def _goc_du_an():
    """1.3.0: thư mục chứa các dự án (cùng nguồn với dọn rác) — Claude được Read ảnh trong đó"""
    try:
        import don_rac
        return don_rac.thu_muc_du_an()
    except Exception:
        return None


TEN_CONG_CU_V4 = {"mo_du_an": "Máy đọc video", "tiep_du_an": "Mở lại dự án", "danh_sach_du_an": "Xem các dự án", "doc_du_an": "Đọc dự án",
                  "ap_dung_thao_tac": "Sửa dòng thời gian", "dung": "Máy dựng bản xem", "giao": "Giao video", "xem_anh": "Xem ảnh",
                  "xem_khung": "Soi khung", "xem_ban_dung": "Soi thành phẩm", "xem_mau": "Xem mẫu", "mat_na": "Xem tách người", "quet_broll": "Quét B-roll", "tra_kho": "Tra kho",
                  "kieu_chu": "Lấy kiểu chữ", "giong_noi": "Giọng nói AI", "so_kenh_doc": "Đọc bộ não kênh", "so_kenh_ghi": "Ghi bộ não kênh",
                  "bo_nao_doc": "Đọc bộ não kênh", "bo_nao_ghi": "Ghi nhớ cho kênh", "bo_nao_tim": "Tra bộ não kênh",
                  "yeu_cau_ghi": "Lập phiếu yêu cầu", "nghiem_thu": "Nghiệm thu từng yêu cầu",
                  "dat_quyet_dinh_kenh": "Ghi mặc định kênh", "bao_thieu_kha_nang": "Ghi nhận việc chưa làm được", "huy_buoc": "Dừng bước treo"}


def _tom_tat(ten, vao):
    vao = vao or {}
    if str(ten or "").startswith("mcp__studio__"):    # 1.3.0
        t = ten[len("mcp__studio__"):]
        tt = TEN_CONG_CU_V4.get(t, t)
        if t == "ap_dung_thao_tac" and vao.get("ghi_chu"):
            tt += ": " + str(vao["ghi_chu"])[:120]
        return tt
    if ten == "Bash":
        return vao.get("description") or (vao.get("command") or "")[:100]
    if ten in ("Read", "Write", "Edit"):
        return {"Read": "Đọc", "Write": "Ghi", "Edit": "Sửa"}[ten] + " " + os.path.basename(vao.get("file_path") or "")
    if ten == "Skill":
        return "Dùng skill " + str(vao.get("skill") or vao.get("name") or "")
    if ten in ("Glob", "Grep"):
        return "Tìm " + str(vao.get("pattern", ""))
    if ten == "TodoWrite":
        return None
    return ten


NANG = re.compile(r"File video người dùng vừa thả|PHONG CÁCH NHANH|Học từ các video sau|File GIỌNG NÓI|"
                  r"\b(dựng|edit|cắt|render|xuất video|làm video|ảnh bìa|thumbnail|học kênh|học video|làm tiếp)\b", re.I)


# ---------------------------------------------------------------- đo tải máy (không cần thư viện ngoài)
class TaiMay:
    def __init__(self):
        self._cpu_truoc = None

    def cpu(self):
        """% CPU đang dùng (0–100), None nếu không đo được"""
        try:
            if D.WIN:
                import ctypes
                from ctypes import wintypes
                ft = [wintypes.FILETIME() for _ in range(3)]
                ctypes.windll.kernel32.GetSystemTimes(*[ctypes.byref(f) for f in ft])
                v = [(f.dwHighDateTime << 32) | f.dwLowDateTime for f in ft]          # rảnh, nhân, người dùng
                if self._cpu_truoc is None:
                    self._cpu_truoc = v
                    time.sleep(0.4)
                    return self.cpu()
                r, k, u = (a - b for a, b in zip(v, self._cpu_truoc))
                self._cpu_truoc = v
                tong = k + u
                return max(0.0, min(100.0, 100.0 * (tong - r) / tong)) if tong else None
            return min(100.0, 100.0 * os.getloadavg()[0] / (os.cpu_count() or 1))
        except Exception:
            return None

    def ram_trong_gb(self):
        try:
            if D.WIN:
                import ctypes

                class MS(ctypes.Structure):
                    _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong), ("ullTotalPhys", ctypes.c_ulonglong),
                                ("ullAvailPhys", ctypes.c_ulonglong), ("ullTotalPageFile", ctypes.c_ulonglong),
                                ("ullAvailPageFile", ctypes.c_ulonglong), ("ullTotalVirtual", ctypes.c_ulonglong),
                                ("ullAvailVirtual", ctypes.c_ulonglong), ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
                m = MS(); m.dwLength = ctypes.sizeof(MS)
                ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
                return m.ullAvailPhys / 1e9, m.ullTotalPhys / 1e9
            if sys.platform.startswith("linux"):            # 1.2.22: Linux không có vm_stat → đọc /proc/meminfo
                mi = open("/proc/meminfo", encoding="utf-8").read()
                lay = lambda k: int((re.search(rf"^{k}:\s+(\d+)", mi, re.M) or [0, 0])[1]) * 1024
                return lay("MemAvailable") / 1e9, lay("MemTotal") / 1e9
            out = subprocess.run(["vm_stat"], capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
            m_ = re.search(r"page size of (\d+) bytes", out)    # 1.2.13: Apple Silicon = 16384
            trang = int(m_.group(1)) if m_ else 4096
            free = sum(int(x) for x in re.findall(r"Pages (?:free|inactive|speculative):\s+(\d+)", out)) * trang
            tong = int(subprocess.run(["sysctl", "-n", "hw.memsize"], capture_output=True, text=True, encoding="utf-8", errors="replace").stdout.strip() or 0)
            return free / 1e9, tong / 1e9
        except Exception:
            return None, None

    def toi_da_nang(self):
        """số việc NẶNG (dựng/học video) được chạy cùng lúc theo sức máy — cài đặt 'song_song' đè được"""
        cd = D.cai_dat()
        if str(cd.get("song_song", "")).isdigit() and int(cd["song_song"]) > 0:
            return int(cd["song_song"])                 # 1.2.21: số bất kỳ ≥ 1, không còn trần 4
        _, tong = self.ram_trong_gb()
        luong = os.cpu_count() or 2
        # 1.2.21 (1a): tự động = max(1, min(luồng // 2, RAM GB // 6)) — phần máy nặng đã xếp lượt qua v2/may_nang, mỗi việc
        # thêm chủ yếu là một phiên AI nghĩ (~0,3 GB) + một chỗ dựng khi máy đủ sức
        return max(1, min(luong // 2, int((tong or 8) // 6)))

    def qua_tai(self):
        """True khi KHÔNG nên mở thêm việc nặng: RAM trống < 2,5 GB. (CPU bận không chặn nữa — phần nặng đã xếp lượt
        qua chỗ nặng của máy, việc mới vẫn được bắt đầu phần AI nghĩ.)"""
        trong, _ = self.ram_trong_gb()
        if trong is None:
            return False
        # 1.3: máy chỉ có 1 CHỖ NẶNG (≤8 luồng / <16 GB) → phần dựng vẫn chạy từng cái một; mở thêm việc chỉ thêm một phiên AI
        # NGHĨ (~0,3 GB) chờ lượt dựng → chỉ cần 0,5 GB trống. Máy nhiều chỗ nặng (dựng chồng nhau thật) mới cần 2,5 GB.
        try:
            v2 = os.path.join(D.SKILL, "v2")
            if v2 not in sys.path:                      # 1.2.23 (A-25): chỉ chèn một lần (bản cũ chèn mỗi 3 s → sys.path phình)
                sys.path.insert(0, v2)
            import may_nang
            cho = may_nang.so_cho()
        except Exception:
            cho = 2
        return trong < (0.5 if cho <= 1 else 2.5)


def _chu_tiep(ly_do, dd=False):
    """lời Studio gửi Claude để làm tiếp sau một lần chờ (lượt / mạng / quá tải / đăng nhập / bản quyền).
    1.4.0: dd = việc Đạo diễn kênh → lời của Đạo diễn (không có phiếu / file đầu ra / «giao»)."""
    if dd:
        return ("[STUDIO] " + ly_do + " Đây là đoạn chat Đạo diễn kênh (không dựng video): trả lời tiếp đúng tin gần nhất của người dùng "
                "từ chỗ đang dở, giữ đúng vai và hướng của tab. Không lặp lại phần đã trả lời.")
    return ("[STUDIO] " + ly_do + " Kiểm tra việc đang dở (file đầu ra, phiếu) rồi làm tiếp từ đúng chỗ đó tới khi giao. "
            "Không làm lại phần đã xong.")


def _sau_cho_chu(st):
    """1.4.0: đuôi câu trạng thái sau khi chờ xong — việc dựng «làm tiếp», việc Đạo diễn kênh «Đạo diễn trả lời tiếp»"""
    return "Đạo diễn trả lời tiếp" if st.get("dd") else "làm tiếp"


def _con_giu(st):
    return "phần đã trả lời vẫn giữ" if st.get("dd") else "việc dở vẫn giữ"


CHU_KHOI_PHUC = ("[STUDIO] Studio vừa mở lại sau khi bị tắt giữa chừng. Kiểm tra việc đang dở (phiếu, thư mục dự án, "
                 "file đầu ra) rồi làm tiếp từ đúng chỗ đó tới khi giao. Không làm lại phần đã xong.")
CHU_TU_LAM_TIEP = ("[STUDIO] Lượt trước của bạn đã KẾT THÚC khi video chưa giao — mọi lệnh chạy nền của lượt đó đã bị tắt theo. "
                   "Kiểm tra file đầu ra; chưa có hoặc dở dang thì chạy lại lệnh THẲNG (timeout Bash 600000 ms, hoặc chạy nền "
                   "và tự chờ trong cùng lượt), rồi làm tiếp các bước còn lại tới khi giao. Có chỗ phân vân thì TỰ QUYẾT theo yêu cầu + "
                   "hồ sơ kênh (ghi lại lựa chọn); chỉ dùng [HỎI] cho CÂU HỎI CHẶN trước `nhanh tron` đúng như lời dặn. Lỗi lặp lại không "
                   "sửa được → giao bản tốt nhất đã có và báo một dòng «LỖI CẦN BÁO NHÀ SẢN XUẤT: …».")


# 1.2.23 (T3-10, đợt 2): câu hỏi Studio hiện khi bước nối dừng vì thành phẩm cũ đang được mở (xem DongCo._cho_dong_video)
CAU_DANG_MO = ("Video thành phẩm cũ đang được mở (trình phát video trên máy hoặc khung xem trong Studio) nên Studio chưa thay được bản "
               "mới — đây KHÔNG phải lỗi. Bạn đóng video đang xem rồi gửi «tiếp tục»: Studio chỉ nối lại vài giây, các đoạn đã dựng vẫn "
               "giữ. Video còn mở thì Studio không tự chạy lại.")
CHON_DANG_MO = "Đã đóng video — tiếp tục"

# 1.2.23 (C-21, đợt 2): .venv thiếu thư viện cryptography (lần cài gói chưa trọn) → ban_quyen.gac() trả loai "thieu-thu-vien" (bản ban_quyen
# cũ: "toan-ven" kèm lời "thiếu thư viện…"). KHÔNG phải gói bị sửa, không cần nhập mã / tải lại gói — bấm «Tự sửa tất cả» (bác sĩ cài lại).
CAU_THIEU_THU_VIEN = ("Studio thiếu thư viện kiểm bản quyền (cryptography — lần cài chưa trọn): mở bảng “Máy, bản quyền” (góc dưới bên "
                      "trái) bấm «Tự sửa tất cả» để cài lại. Mã bản quyền vẫn giữ, không cần tải lại Studio; hồ sơ kênh giữ nguyên.")
_THIEU_THU_VIEN_RE = re.compile(r"thiếu thư viện|\bcryptography\b", re.I)


def _chuan_loai_bq(ok, loai, tb):
    """loai của ban_quyen.gac() sau khi chuẩn: lời báo là thiếu thư viện kiểm chữ ký → "thieu-thu-vien" (kể cả ban_quyen cũ trả
    "toan-ven" / lỗi kiểm "loi" / thẻ "ban-quyen"); còn lại giữ nguyên."""
    if not ok and loai in ("toan-ven", "loi", "ban-quyen") and _THIEU_THU_VIEN_RE.search(unicodedata.normalize("NFC", str(tb or ""))):
        return "thieu-thu-vien"
    return loai


def _loai_bq_loi(e):
    """ngoại lệ khi gọi ban_quyen.gac(): thiếu thư viện kiểm chữ ký (ky_so.ThieuThuVien / ImportError cryptography) → "thieu-thu-vien",
    còn lại "loi" (không kiểm được — KHÔNG phải chưa kích hoạt)"""
    if type(e).__name__ == "ThieuThuVien" or (isinstance(e, ImportError) and "cryptography" in f"{getattr(e, 'name', '') or ''} {e}"):
        return "thieu-thu-vien"
    return "loi"


def _kieu_tb_ban_quyen(tb):
    """1.2.23 (T2-10, đợt 2): đọc lời ban_quyen (loai 'ban-quyen') → cách nói với khách:
    'tu_gia_han' (thẻ ngắn hạn hết hạn / tệp thẻ hỏng còn mã — Studio tự gia hạn, KHÔNG nhập lại mã) · 'the_moi' (thẻ ngoại tuyến hết hạn —
    xin người bán thẻ mới) · 'chua_kich_hoat' (máy chưa từng kích hoạt) · 'khac' (thẻ sai / không thuộc máy / tệp hỏng không còn mã…)"""
    s = unicodedata.normalize("NFC", str(tb or "")).lower()
    if re.search(r"tự gia hạn|tự kích hoạt lại|không cần nhập lại mã", s) and "không tự gia hạn" not in s:
        return "tu_gia_han"
    if re.search(r"xin người bán|không tự gia hạn|thẻ ngoại tuyến", s):
        return "the_moi"
    if "chưa kích hoạt" in s:
        return "chua_kich_hoat"
    return "khac"


def _gio(den):
    """epoch → 'HH:MM' (cùng ngày) hoặc 'HH:MM dd/mm'"""
    lt = time.localtime(den)
    return time.strftime("%H:%M" if time.strftime("%d%m", lt) == time.strftime("%d%m") else "%H:%M %d/%m", lt)


class DongCo:
    """Nhiều VIỆC chạy SONG SONG — mỗi việc một phiên Claude Code riêng.
    - Câu hỏi / trò chuyện (việc nhẹ): chạy ngay, không chờ ai.
    - Dựng / học video (việc nặng): chạy song song tới sức máy (toi_da_nang); máy quá tải thì chờ chỗ trống.
    - Trong CÙNG một việc: tin nhắn chạy nối tiếp (một phiên Claude không chạy hai lượt cùng lúc).
    1.2.23: self.khoa chỉ giữ cho thao tác trong RAM (không ghi đĩa, không chạy lệnh ngoài trong khoá); hàng chờ + tin gửi thêm
    + trạng thái chờ đều ghi xuống viec.json (cho_chu / cho_tiep / cho_trang) để Studio tắt/mở lại không mất việc.
    Trạng thái mỗi việc (st["trang"]): dang_lam | cho_luot | gioi_han_toc | qua_tai | loi_may_chu | cho_mang | cho_dang_nhap | cho_ban_quyen |
    cho_lai (lùi dần sau lượt hỏng) | cho_cho (đợi máy có chỗ). Mọi trạng thái chờ đặt cho_luot=True → nhả chỗ nặng."""

    def __init__(self):
        self.khoa = threading.RLock()
        self._khoa_dia = threading.Lock()          # ghi hàng chờ xuống đĩa tuần tự — NGOÀI self.khoa
        self._khoa_luong = threading.Lock()
        self.chay = {}            # vid → trạng thái lượt (proc, bat_dau, bi_dung, nang, cho_luot, trang, den, …)
        self.cho_viec = {}        # vid → [job…] tin nhắn đến khi việc đó đang chạy (bản sao trên đĩa: viec.cho_tiep)
        self.cho_nang = []        # job nặng chờ máy rảnh (bản sao trên đĩa: viec.cho_chu)
        self.tai = TaiMay()
        self.exe = None
        self.da_kiem = False
        self.ly_do = "đang kiểm tra Claude Code…"
        self._dn_luc = 0.0                         # lần gần nhất `claude auth status` báo loggedIn=true
        self._kiem_ngay = threading.Event()
        self._bq = None                            # (lúc, (ok, loai, tb)) — cổng bản quyền nhớ 60 s
        self._tin_hong = []                        # tin ghi hỏng (khoá dữ liệu bận / tệp bị giữ) → ghi lại ở _dieu_phoi
        self._sua_hong = []                        # 1.2.25: SỬA TRẠNG THÁI việc ghi hỏng (ổ đầy…) → ghi lại ĐÚNG THỨ TỰ ở _dieu_phoi
        self._da_khoi_phuc = False
        self.nhip = {}                             # nhịp tim từng luồng nền (epoch) — trang_thai trả 'nhip' (giây trước)
        self._luong = {}
        self._dam_bao_luong()

    # ── 1.3: CANH VIỆC — báo ngay trong khung chat, không cần ai ngồi canh
    DUNG_IM_PHUT = 15
    TREO_PHUT = 45            # 1.2.19: bước máy nặng không có tiến độ lâu hơn → coi là treo (ffmpeg 4K máy yếu có thể im 20-30 phút)
    CLAUDE_IM_PHUT = 25       # 1.2.22: Claude im (không máy nặng) lâu hơn → ngắt lượt và TỰ làm tiếp (lệnh Bash dài nhất 10 phút)
    TU_LAM_TIEP_TOI_DA = 8    # 1.2.22: số lần Studio tự cho Claude làm tiếp trong một yêu cầu; quá → báo lỗi thẳng, không treo
    # 1.2.23 (T1-03): canh theo TIẾN ĐỘ, không theo "có chữ" — thời gian AI chạy (không tính lúc máy dựng nặng / lúc chờ)
    KHONG_TIEN_DO_PHUT = 60   # AI chạy chừng này phút mà không xong thêm bước nào → ngắt lượt, bảo đổi cách; lần 2 → dừng + báo
    TRAN_AI_GIO = 4           # tổng giờ AI chạy cho MỘT yêu cầu (không tính máy dựng nặng / chờ) → dừng + báo
    CHU_KY_KHONG_TIEN_TOI_DA = 2   # số khung lượt Claude bị đốt hết mà không có tiến độ → dừng, không tự chờ để đốt tiếp
    # 1.2.23 (T1-01/T1-02/A-08): mọi lần tự chờ đều có lùi dần + trần THỜI GIAN (không còn trần số lần)
    LUI_LOI = (30, 120, 300)                   # lượt chạy thật rồi dừng giữa chừng (lỗi khác) → tự làm tiếp sau
    LUI_KHOI_CHAY = (10, 60, 300)              # Claude Code không khởi động được → thử lại 3 lần
    LUI_MANG = (30, 60, 120, 300, 900)         # mất mạng: chờ tối thiểu rồi thử khi có đường (hoặc mỗi 15 phút)
    MANG_TOI_DA_GIAY = 24 * 3600
    LUI_QUA_TAI = (60, 120, 240, 480, 900)     # 529 / overloaded
    QUA_TAI_TOI_DA_GIAY = 6 * 3600
    MAY_CHU_TOI_DA_GIAY = 2 * 3600             # 500 api_error liên tục quá lâu → không còn là trục trặc tạm thời → báo rõ
    LUI_TOC = (60, 120, 240, 300)              # 429 rate_limit_error (giới hạn theo phút, KHÔNG phải hết lượt gói)
    TOC_TOI_DA_GIAY = 6 * 3600
    LUOT_KHONG_RO = 20 * 60                    # hết lượt mà không đọc được giờ mở lại → 20 → 40 → 80 … phút
    LUOT_KHONG_RO_TRAN = 6 * 3600
    LUOT_TOI_DA_GIAY = 8 * 86400               # giới hạn tuần mở lại tối đa sau 7 ngày
    LUI_DANG_NHAP = (60, 300, 900, 1800)
    DANG_NHAP_TOI_DA_GIAY = 7 * 86400
    BAN_QUYEN_TOI_DA_GIAY = 7 * 86400
    BAN_QUYEN_KIEM_GIAY = 120                  # đang chờ gia hạn: hỏi lại cổng bản quyền mỗi 2 phút
    # 1.2.23 (T2-05): bước máy chờ lượt máy nặng (máy bận dựng video khác) → tự cho chạy lại, KHÔNG đếm vào TU_LAM_TIEP_TOI_DA.
    # Lùi < 240 s (VE_SONG của may_nang) để vé xếp hàng của việc này không bị bỏ; trần tổng khi hàng không có tiến độ của chính việc này.
    LUI_MAY_NANG = (30, 90, 180)
    CHO_MAY_NANG_TOI_DA_GIAY = 24 * 3600
    BAO_KEO_DAI_GIAY = 2 * 3600                # BAO-LOI: quá tải / lỗi máy chủ / giới hạn tốc độ kéo dài hơn → báo nhà sản xuất một lần

    # ── tiện ích: ghi tin / sửa việc không bao giờ làm chết luồng (1.2.23 T1-05)
    def _tin(self, vid, vai, noi_dung="", _bao=None, **kv):
        """D.them_tin nhưng KHÔNG ném lỗi: ghi hỏng (khoá dữ liệu 60 s, tệp bị diệt virus giữ) → ghi server.log + xếp hàng ghi lại.
        1.2.23 (BAO-LOI): tin 'loi' / tin có nhãn «LỖI CẦN BÁO NHÀ SẢN XUẤT» → báo cáo lỗi (_bao = (loai, buoc, chi_tiet) tuỳ chọn).
        Báo trước khi ghi, đúng MỘT lần (ghi lại ở _ghi_lai_tin không báo lần hai)."""
        if vai in ("loi", "claude", "hoi", "cong_cu"):
            _bao_tin(vid, vai, noi_dung, _bao)
        try:
            D.them_tin(vid, vai, noi_dung, **kv)
            return True
        except Exception as e:
            _log(f"ghi tin vào việc {vid} hỏng ({type(e).__name__}: {e}) — xếp hàng ghi lại")
            with self.khoa:
                if len(self._tin_hong) < 500:
                    self._tin_hong.append((vid, vai, noi_dung, kv, time.time()))
            return False

    def _ghi_lai_tin(self):
        with self.khoa:
            ds, self._tin_hong = self._tin_hong, []
        con = []
        for vid, vai, nd, kv, luc in ds:
            try:
                D.them_tin(vid, vai, nd, **kv)
            except Exception as e:
                if time.time() - luc < 3600:
                    con.append((vid, vai, nd, kv, luc))
                else:
                    _log(f"bỏ tin của việc {vid} sau 1 giờ ghi không được ({type(e).__name__}): {str(nd)[:200]}")
        if con:
            with self.khoa:
                self._tin_hong[:0] = con

    SUA_HONG_GIU_GIAY = 12 * 3600              # 1.2.25: giữ lần sửa trạng thái ghi hỏng tối đa chừng này để ghi lại

    def _sua(self, vid, fn):
        """D.sua_viec không ném lỗi — việc đã xoá thì bỏ qua. → kết quả fn hoặc None.
        1.2.25: ghi hỏng (ổ ĐẦY, tệp bị giữ…) → XẾP HÀNG ghi lại khi có chỗ. Trước đây bị bỏ: E2E 21/11 ổ C còn 0 MB lúc dựng →
        lần ghi «dang_lam = False» cuối việc mất → việc kẹt «đang làm» mãi (2 giờ, tới khi mở lại Studio). Việc còn lần sửa đang
        chờ thì lần sửa mới cũng vào hàng sau nó (giữ thứ tự — không để lần sửa cũ ghi đè trạng thái mới)."""
        with self.khoa:
            cho = any(x[0] == vid for x in self._sua_hong)
        if cho and not self._ghi_lai_sua(vid):
            with self.khoa:
                self._sua_hong.append((vid, fn, time.time()))
            return None
        try:
            return D.sua_viec(vid, fn)
        except KeyError:
            return None
        except Exception as e:
            _log(f"sửa việc {vid} hỏng: {type(e).__name__}: {e} — xếp hàng ghi lại")
            with self.khoa:
                if len(self._sua_hong) < 2000:
                    self._sua_hong.append((vid, fn, time.time()))
            return None

    def _ghi_lai_sua(self, chi_vid=None):
        """ghi lại các lần sửa trạng thái việc đã hỏng, ĐÚNG THỨ TỰ từng việc; một việc hỏng tiếp thì dừng việc đó (giữ thứ tự).
        → True khi không còn lần sửa nào chờ của chi_vid (hoặc của mọi việc khi chi_vid=None)"""
        with self.khoa:
            ds = [x for x in self._sua_hong if chi_vid is None or x[0] == chi_vid]
        hong, xong = set(), []
        for x in ds:
            vid, fn, luc = x
            if vid in hong:
                continue
            try:
                D.sua_viec(vid, fn)
                xong.append(x)
            except KeyError:
                xong.append(x)                                 # việc đã xoá
            except Exception as e:
                if time.time() - luc > self.SUA_HONG_GIU_GIAY:
                    _log(f"bỏ lần sửa việc {vid} sau {self.SUA_HONG_GIU_GIAY // 3600} giờ ghi không được ({type(e).__name__})")
                    xong.append(x)
                else:
                    hong.add(vid)
        if xong:
            with self.khoa:
                self._sua_hong = [x for x in self._sua_hong if not any(x is y for y in xong)]
        with self.khoa:
            return not any(x[0] == chi_vid or chi_vid is None for x in self._sua_hong)

    def _bao_trang(self, vid, noi_dung):
        """1.2.23 (T1-02/A-08): MỘT tin trạng thái chờ, cập nhật TẠI CHỖ (không thêm tin mới mỗi lần thử lại → không spam chat)"""
        def f(v):
            tin = v.setdefault("tin", [])
            if tin and tin[-1].get("ma") == "trang_cho" and tin[-1].get("vai") == "he_thong":
                tin[-1]["noi_dung"], tin[-1]["luc"] = noi_dung, time.time()
            else:
                tin.append({"vai": "he_thong", "noi_dung": noi_dung, "luc": time.time(), "ma": "trang_cho"})
                v["tin"] = tin[-1500:]
        try:
            D.sua_viec(vid, f)
        except KeyError:
            pass
        except Exception as e:
            _log(f"cập nhật tin trạng thái việc {vid} hỏng: {type(e).__name__}: {e}")
            self._tin(vid, "he_thong", noi_dung, ma="trang_cho")

    def _vao_cho(self, vid, st, trang, den=0, so_lan=0, ly_do=""):
        """đặt trạng thái CHỜ (nhả chỗ nặng, canh việc không coi là treo) + ghi đĩa để Studio mở lại biết đang chờ tới đâu"""
        cu = (st.get("trang"), st.get("den"), st.get("ly_do"))
        st.update(cho_luot=True, trang=trang, den=float(den or 0), so_lan=so_lan, ly_do=ly_do)
        if cu != (trang, float(den or 0), ly_do):
            self._sua(vid, lambda x: x.__setitem__("cho_trang", {"trang": trang, "den": float(den or 0), "ly_do": ly_do, "luc": time.time()}))

    def _ra_cho(self, vid, st):
        st.update(cho_luot=False, trang="dang_lam", den=0.0, ly_do="")
        if not st.get("tat_studio"):           # tắt Studio giữa lúc chờ → GIỮ giờ chờ trên đĩa, mở lại chờ tiếp đúng giờ
            self._sua(vid, lambda x: x.pop("cho_trang", None))

    @staticmethod
    def _ngu(st, giay, kiem=None, buoc=5):
        """ngủ tối đa `giay` giây, tỉnh mỗi `buoc` giây để thấy nút Dừng; kiem() trả True → thôi chờ sớm. → False nếu bị Dừng"""
        het = time.time() + max(0.0, giay)
        while not st["bi_dung"]:
            if kiem is not None:
                try:
                    if kiem():
                        return True
                except Exception as e:
                    _log("hàm kiểm khi chờ lỗi:", type(e).__name__, e)
            con = het - time.time()
            if con <= 0:
                return True
            time.sleep(min(buoc, con))
        return False

    def _sau_cho(self, vid, st):
        """hết chờ → việc NẶNG đợi máy có chỗ (báo một tin, cập nhật mỗi giờ) → ra khỏi trạng thái chờ. False nếu bị Dừng."""
        if st.get("nang"):
            t_bao = None
            while not st["bi_dung"]:
                with self.khoa:
                    co = self._con_cho_nang()
                if co:
                    break
                if t_bao is None or time.time() - t_bao > 3600:
                    cau = "Đã sẵn sàng làm tiếp nhưng máy đang đầy (RAM / việc khác đang dựng) — Studio chờ chỗ trống rồi tự chạy; bấm Dừng nếu muốn huỷ."
                    self._vao_cho(vid, st, "cho_cho", ly_do=cau)
                    self._bao_trang(vid, cau)
                    t_bao = time.time()
                time.sleep(10)
        self._ra_cho(vid, st)
        return not st["bi_dung"]

    @staticmethod
    def _tho(st):
        t = (st.get("loi_tho") or "").strip()
        return (" Chi tiết: " + t[-200:]) if t else ""

    # ── luồng nền: tự dựng lại nếu chết (1.2.23 T1-05)
    def _dam_bao_luong(self):
        with self._khoa_luong:
            for ten, ham in (("kiem", self._kiem_dinh_ky), ("dieu_phoi", self._dieu_phoi), ("canh_viec", self._canh_viec)):
                t = self._luong.get(ten)
                if t is not None and t.is_alive():
                    continue
                if t is not None:
                    _log(f"luồng nền {ten} đã dừng — khởi động lại")
                    _bao_may_chu("server", f"luồng {ten} của động cơ đã dừng, đã khởi động lại", buoc="dong_co.luong_nen")
                try:
                    t = threading.Thread(target=ham, daemon=True, name=f"dong_co_{ten}")
                    t.start()
                    self._luong[ten] = t
                except Exception as e:
                    _log(f"không mở được luồng {ten}: {type(e).__name__}: {e}")

    def _canh_viec(self):
        """(1) lúc Studio bật: việc đang làm dở / còn xếp hàng / còn tin gửi thêm → TỰ làm tiếp (đã ghi đĩa trước khi báo);
        (2) mỗi phút: canh tiến độ thật (T1-03), bước máy treo, Claude đứng im."""
        if not self._da_khoi_phuc:
            self._da_khoi_phuc = True
            time.sleep(5)
            self._khoi_phuc()
        da_bao = {}
        while True:
            self.nhip["canh_viec"] = time.time()
            time.sleep(60)
            self.nhip["canh_viec"] = time.time()
            try:
                with self.khoa:
                    ds = list(self.chay.items())
                for vid, s in ds:
                    try:
                        self._canh_mot(vid, s, da_bao)
                    except KeyError:
                        continue
                    except Exception:
                        _log(f"canh việc {vid} lỗi:\n" + traceback.format_exc())
            except Exception:
                _log("vòng canh việc lỗi:\n" + traceback.format_exc())

    def _khoi_phuc(self):
        try:
            ds = D.ds_viec()
        except Exception:
            _log("không đọc được danh sách việc lúc mở Studio:\n" + traceback.format_exc())
            return
        for tom in ds:
            vid = tom.get("id")
            try:
                with self.khoa:
                    if vid in self.chay or any(j["viec"] == vid for j in self.cho_nang):
                        continue
                self._khoi_phuc_viec(D.doc_viec(vid))
            except KeyError:
                continue
            except Exception:
                _log(f"khôi phục việc {vid} lỗi:\n" + traceback.format_exc())
                _bao_may_chu("server", traceback.format_exc(), vid, buoc="dong_co.khoi_phuc")

    def _khoi_phuc_viec(self, v):
        """1.2.23 (T1-04): hàng chờ nằm trên ĐĨA trước khi báo — ghi cho_chu (lời làm tiếp, kèm giờ đang chờ lượt nếu có) rồi
        mới hứa 'TỰ làm tiếp'. Studio tắt lần nữa trước khi việc chạy → lần mở sau vẫn thấy cho_chu, vẫn làm tiếp."""
        vid = v["id"]
        bay_gio = time.time()
        cc = v.get("cho_chu") if isinstance(v.get("cho_chu"), dict) and v["cho_chu"].get("chu") else None
        tiep = [t for t in (v.get("cho_tiep") or []) if isinstance(t, dict) and t.get("chu")]
        ct = v.get("cho_trang") if isinstance(v.get("cho_trang"), dict) else {}
        if v.get("dang_lam") and _ddk.la_viec(v):                    # Đạo diễn kênh: không có «video dở» để tự làm tiếp — gỡ dấu đang làm, mời gửi lại
            def g(x):
                x["dang_lam"] = False
                x.pop("cho_chu", None)
            D.sua_viec(vid, g)
            D.them_tin(vid, "he_thong", "Studio bị tắt giữa lúc Đạo diễn đang trả lời. Anh chị gửi lại tin vừa rồi để làm tiếp.")
            return
        if v.get("dang_lam"):
            n_giet = _giet_nang(vid, "ngắt khi Studio tắt")           # 1.2.19 (B2): tiến trình dựng mồ côi → dọn + ghi lỗi
            luc = time.strftime("%H:%M %d/%m", time.localtime(float(v.get("cap_nhat") or 0)))
            if cc and not cc.get("khoi_phuc"):
                tiep.insert(0, cc)                                       # yêu cầu đang xếp hàng (hiếm) → giữ, làm sau
            moi = {"chu": CHU_KHOI_PHUC + (f"\n\n[STUDIO] Còn {len(tiep)} tin của người dùng đang XẾP HÀNG — Studio gửi riêng ngay sau lượt này. "
                                          "Chỉ làm tiếp phần đang dở, KHÔNG làm trước nội dung các tin xếp hàng (tránh làm hai lần)." if tiep else ""),
                   "nang": True, "luc": bay_gio, "khoi_phuc": True}                     # 1.4.2 (L07-3)
            den = float(ct.get("den") or 0)
            if den > bay_gio and ct.get("trang") in ("cho_luot", "qua_tai", "gioi_han_toc", "cho_lai"):
                moi.update(den=den, trang=ct["trang"])

            def f(x):
                x["cho_chu"], x["dang_lam"] = moi, False
                if tiep:
                    x["cho_tiep"] = tiep
            D.sua_viec(vid, f)                                           # ghi hỏng → ngoại lệ, KHÔNG báo lời hứa suông
            cc = moi
            if moi.get("den"):
                cau = (f"Studio vừa mở lại — việc này đang chờ lượt Claude tới {_gio(moi['den'])}; tới giờ Studio TỰ làm tiếp "
                       "(phần đã làm vẫn giữ, không cần gõ gì).")
            else:
                cau = (f"Việc này bị ngắt giữa chừng (Studio tắt lúc {luc}) — Studio TỰ làm tiếp khi máy có chỗ, phần đã làm vẫn giữ, "
                       "không cần gõ gì." + (f" (đã dọn {n_giet} tiến trình dựng dở)" if n_giet else ""))
        elif cc:
            cau = ("Studio vừa mở lại — việc này vẫn trong hàng chờ, tự chạy khi máy có chỗ (yêu cầu và tệp đã lưu)."
                   if not (cc.get("den") and float(cc["den"]) > bay_gio) else
                   f"Studio vừa mở lại — việc này đang chờ lượt Claude tới {_gio(float(cc['den']))}; tới giờ Studio TỰ làm tiếp.")
        elif tiep:
            cc = dict(tiep[0])
            con = tiep[1:]

            def f(x):
                x["cho_chu"] = cc
                if con:
                    x["cho_tiep"] = con
                else:
                    x.pop("cho_tiep", None)
            D.sua_viec(vid, f)
            cau = "Studio vừa mở lại — tin bạn gửi thêm vẫn còn, Studio tự làm tiếp (không cần gửi lại)."
        else:
            return
        job = {"viec": vid, "chu": cc["chu"], "nang": bool(cc.get("nang", True)), "luc": cc.get("luc") or bay_gio}
        if cc.get("den") and float(cc["den"]) > bay_gio:
            job.update(den=float(cc["den"]), trang=cc.get("trang") or "cho_luot")
        with self.khoa:
            if vid in self.chay:
                return
            if job.get("den") or not job["nang"]:
                self._bat(job)                    # đang chờ lượt: không giữ chỗ nặng · việc nhẹ: không phải đợi chỗ nặng
            else:
                self.cho_nang.append(job)
        self._tin(vid, "he_thong", cau)

    def _canh_mot(self, vid, s, da_bao):
        if s.get("cho_luot"):
            return                                              # đang chờ mạng / lượt / chỗ: không phải treo
        p = s.get("proc")
        song = p is not None and p.poll() is None
        nang = _buoc_nang(vid)
        if song:
            # 1.2.23 (T1-03): canh theo TIẾN ĐỘ THẬT — đếm phút AI chạy (không tính lúc máy dựng nặng) mà dấu tiến độ không đổi
            dau = _dau_tien_do(vid)
            if dau != s.get("dau_tien_do"):
                s["dau_tien_do"], s["ai_khong_tien"] = dau, 0.0
            elif not nang:
                s["ai_khong_tien"] = float(s.get("ai_khong_tien") or 0) + 60
            if not nang:
                s["ai_giay"] = float(s.get("ai_giay") or 0) + 60
            if s["ai_giay"] >= self.TRAN_AI_GIO * 3600:
                s["vuot_tran_ai"] = True
                _giet_proc(p)
                s["hoat_dong"] = time.time()
                self._tin(vid, "he_thong", (f"Đạo diễn đã chạy {self.TRAN_AI_GIO} giờ cho tin này mà chưa trả lời xong — Studio dừng lượt để không "
                                            "đốt thêm lượt Claude.") if s.get("dd") else
                          f"Claude đã chạy {self.TRAN_AI_GIO} giờ cho yêu cầu này mà chưa giao — Studio dừng lượt để không đốt thêm lượt Claude.")
                return
            if float(s.get("ai_khong_tien") or 0) >= self.KHONG_TIEN_DO_PHUT * 60:
                s["bi_ngat_tien_do"], s["ai_khong_tien"] = True, 0.0
                _giet_proc(p)
                s["hoat_dong"] = time.time()
                self._tin(vid, "he_thong", (f"Đạo diễn chạy {self.KHONG_TIEN_DO_PHUT} phút mà chưa trả lời xong (có thể đang lặp một lỗi) — "
                                            "Studio ngắt lượt và nhờ Đạo diễn trả lời gọn phần đã có.") if s.get("dd") else
                          (f"Claude chạy {self.KHONG_TIEN_DO_PHUT} phút mà video không xong thêm bước nào (có thể đang lặp "
                           "một lỗi) — Studio ngắt lượt và cho làm tiếp theo cách khác."))
                return
        moc = max(float(s.get("hoat_dong") or 0), float(s.get("bat_dau") or 0))
        im = (time.time() - moc) / 60
        if im < self.DUNG_IM_PHUT:
            return
        # 1.2.19 (B3): WATCHDOG — bước máy nặng (dựng/đọc/tách người) còn 'chay' nhưng nhật ký im > TREO_PHUT → giết, ghi lỗi;
        # Claude (đang chờ lệnh đó) sẽ thấy LỖI và chạy lại / Studio tự nhắc. Chỉ tin khi không ai còn hoạt động.
        treo = [(pp, stt, d) for pp, stt, d in nang if _nhat_ky_im(d) > self.TREO_PHUT * 60]
        if treo:
            for pp, stt, d in treo:
                if stt.get("pid") and _pid_song(stt["pid"]):
                    _giet_cay(stt["pid"])
                D.ghi_json(pp, dict(stt, trang_thai="loi", loi=f"treo: không có tiến độ {self.TREO_PHUT} phút — Studio đã tắt tiến trình này", luc=time.time()))
            s["hoat_dong"] = time.time()
            self._tin(vid, "he_thong", f"⚠ Một bước dựng bị TREO (không có tiến độ {self.TREO_PHUT} phút) — Studio đã tắt tiến trình đó. "
                                       "Claude sẽ chạy lại bước này (phần đã làm vẫn giữ, không làm lại từ đầu).")
            return
        if nang:
            return                                              # máy đang dựng và còn tiến độ → không phải treo
        if im >= self.CLAUDE_IM_PHUT and song:
            # Claude không trả lời gì lâu và máy không dựng → coi là kẹt → tắt lượt; _chay_viec tự nhắc làm tiếp
            s["bi_ngat_canh"] = True                            # 1.2.22: _chay_viec thấy cờ này → tự làm tiếp (không ghi lỗi, không chờ khách)
            _giet_proc(p)                                       # 1.2.23: giết đúng tiến trình Claude của Studio (bản cũ _giet_cay → không giết)
            s["hoat_dong"] = time.time()
            self._tin(vid, "he_thong", f"Claude không có hoạt động {int(im)} phút — Studio tự ngắt lượt kẹt và cho làm tiếp ngay (phần đã làm vẫn giữ).")
            return
        if da_bao.get(vid) != int(moc):
            da_bao[vid] = int(moc)
            self._tin(vid, "he_thong", f"Chưa có bước mới {int(im)} phút — Studio đang canh: quá {self.CLAUDE_IM_PHUT} phút sẽ tự ngắt lượt kẹt "
                                       "và cho làm tiếp, bước máy treo quá {} phút sẽ tự tắt và chạy lại. Không cần làm gì.".format(self.TREO_PHUT))

    # ── tương thích chỗ cũ dùng 1 việc
    @property
    def viec_chay(self):
        with self.khoa:
            return next(iter(self.chay), None)

    def _kiem(self):
        exe = bac_si.tim_claude()
        if not exe:
            self.exe, self.ly_do, self.da_kiem = None, "máy chưa có Claude Code", True
            return
        # 1.2.22: CHỈ coi là chưa đăng nhập khi Claude Code trả RÕ loggedIn=false 3 lần liên tiếp. Hết giờ (máy đang dựng nặng), stdout
        # lẫn dòng cảnh báo, lỗi đọc keychain… → giữ trạng thái cũ (trước: 1 lần kiểm hỏng là báo "chưa đăng nhập" → khách thấy "Claude out")
        dn = None
        try:
            r = subprocess.run(_lenh_goc(exe)[0] + ["auth", "status"], capture_output=True, timeout=60, creationflags=D.KHONG_CUA_SO,
                               stdin=subprocess.DEVNULL)
            ra = r.stdout.decode("utf-8", "replace")
            m = re.search(r"\{.*\}", ra, re.S)
            if m:
                dn = json.loads(m.group(0)).get("loggedIn")
        except Exception:
            dn = None
        if dn is True:
            self._hong = 0
            self.exe, self.ly_do = exe, ""
            self._dn_luc = time.time()                 # 1.2.23 (T1-01): việc đang 'chờ đăng nhập' thấy mốc này → tự làm tiếp
        elif dn is False:
            self._hong = getattr(self, "_hong", 0) + 1
            if self._hong >= 3 or not self.da_kiem:
                self.exe, self.ly_do = None, "Claude Code chưa đăng nhập"
        elif not self.da_kiem:                       # lần đầu mà chưa đọc được → coi như có (lượt chạy thật sẽ báo nếu thật sự chưa đăng nhập)
            self.exe, self.ly_do = exe, ""
        self.da_kiem = True

    def _kiem_dinh_ky(self):
        while True:
            self.nhip["kiem"] = time.time()
            try:
                self._kiem()
            except Exception:
                _log("kiểm Claude Code lỗi:\n" + traceback.format_exc())
            with self.khoa:
                cho_dn = any(s.get("trang") == "cho_dang_nhap" for s in self.chay.values())
            self._kiem_ngay.wait(15 if (not self.exe or cho_dn) else 120)
            self._kiem_ngay.clear()

    def trang_thai(self):
        """1.2.23 (T1-09): thêm 'dang_cho' {vid: {trang, den, so_lan, ly_do, bat_dau, nang}} — việc đang CHỜ (lượt Claude, mạng, quá tải,
        đăng nhập, bản quyền, chỗ trống), không còn tiến trình nhưng vẫn là việc sống, Dừng được; 'nhip' {luồng: giây từ nhịp cuối}.
        'dang_chay' / 'viec_chay' giữ nghĩa cũ (chỉ việc có tiến trình Claude thật) để Cập nhật / Đo máy không bị chặn oan."""
        self._dam_bao_luong()
        bay_gio = time.time()
        with self.khoa:
            dang, cho_ = {}, {}
            for v, s in self.chay.items():
                p = s.get("proc")
                if s.get("cho_luot"):
                    cho_[v] = {"trang": s.get("trang") or "cho", "den": s.get("den") or 0, "so_lan": s.get("so_lan") or 0,
                               "ly_do": s.get("ly_do") or "", "bat_dau": s["bat_dau"], "nang": s["nang"]}
                elif p is None or p.poll() is None:
                    dang[v] = {"bat_dau": s["bat_dau"], "nang": s["nang"], "trang": "dang_lam"}
            cho = [j["viec"] for j in self.cho_nang] + [v for v, ds in self.cho_viec.items() if ds]
            nhip = {k: round(bay_gio - t, 1) for k, t in self.nhip.items()}
        dau = next(iter(dang), None)
        return {"san_sang": bool(self.exe), "da_kiem": self.da_kiem, "ly_do": self.ly_do,
                "viec_chay": dau, "bat_dau": dang[dau]["bat_dau"] if dau else 0,
                "dang_chay": dang, "dang_cho": cho_, "hang_doi": cho, "toi_da_nang": self.tai.toi_da_nang(), "nhip": nhip}

    def gui(self, vid, chu, nang=None):
        # CỔNG GÁC: gói nguyên vẹn + bản quyền hợp lệ mới cho chạy Claude (chặn ngay ở chat, không chỉ ở bước dựng)
        try:
            import ban_quyen
            ok, loai, tb = ban_quyen.gac()
        except Exception as e:
            ok, loai, tb = False, _loai_bq_loi(e), f"không kiểm được bản quyền ({type(e).__name__})"
        loai = _chuan_loai_bq(ok, loai, tb)
        self._bq = (time.time(), (ok, loai, tb))
        if not ok:
            raise RuntimeError(self._cau_gui_ban_quyen(loai, tb))
        if not self.exe:
            raise RuntimeError(self.ly_do or "Claude Code chưa sẵn sàng")
        job = {"viec": vid, "chu": chu, "nang": bool(NANG.search(chu)) if nang is None else nang, "luc": time.time()}
        with self.khoa:
            dang = vid in self.chay
        if job["nang"]:
            luu = {"chu": chu, "nang": True, "luc": job["luc"]}

            def f(x):                           # 1.2.19 (B1): LỜI GỐC đầy đủ (kèm đường dẫn tệp) → "tiếp tục" sau khi Studio tắt/mở lại vẫn biết việc
                x["loi_goc"] = chu
                if not dang:
                    x["cho_chu"] = luu           # 1.2.23 (T1-04): hàng chờ ghi ĐĨA TRƯỚC khi xếp / bắt đầu (đầu _chay_viec gỡ)
            self._sua(vid, f)
        with self.khoa:
            if vid in self.chay:
                # T1-16 vòng 2: lượt cũ đang dừng (vừa bấm Dừng, luồng chưa thoát) → tin này là yêu cầu MỚI; dung() đã xoá hàng cũ nên
                # mọi tin còn trong cho_viec lúc luồng thoát đều gửi SAU Dừng → _chay_viec chạy chúng bằng lượt mới (không bỏ)
                kieu = "sau_dung" if self.chay[vid].get("bi_dung") and not self.chay[vid].get("tat_studio") else "tiep"
                self.cho_viec.setdefault(vid, []).append(job)
            elif job["nang"] and not self._con_cho_nang():
                self.cho_nang.append(job)
                kieu = "xep"
            else:
                self._bat(job)
                kieu = "bat"
        if kieu == "tiep":
            self._luu_cho_tiep(vid)             # 1.2.23 (T1-04): tin gửi thêm cũng nằm trên đĩa (viec.cho_tiep)
            self._tin(vid, "he_thong", "Đã nhận — Claude làm xong lượt đang chạy của việc này sẽ đọc tin này ngay.")
        elif kieu == "sau_dung":
            self._luu_cho_tiep(vid)
            self._tin(vid, "he_thong", "Đã nhận — Studio đang dừng lượt trước của việc này; dừng xong (vài giây) sẽ làm yêu cầu này ngay.")
        elif kieu == "xep":
            with self.khoa:
                so = self._so_nang()
            self._tin(vid, "he_thong", f"Máy đang dựng {so} video (tối đa {self.tai.toi_da_nang()} cùng lúc với máy này)"
                                       " — việc này tự chạy khi có chỗ trống. Câu hỏi ở việc khác vẫn trả lời bình thường.")

    def _luu_cho_tiep(self, vid):
        """ghi danh sách tin gửi thêm (RAM cho_viec) xuống viec.cho_tiep — tuần tự qua _khoa_dia, không giữ self.khoa khi ghi"""
        with self._khoa_dia:
            with self.khoa:
                ds = [{"chu": j["chu"], "nang": bool(j["nang"]), "luc": j.get("luc") or time.time()} for j in self.cho_viec.get(vid) or []]
                dang = vid in self.chay

            def f(x):
                if ds:
                    x["cho_tiep"] = ds
                else:
                    x.pop("cho_tiep", None)
                if dang:
                    x.pop("cho_chu", None)       # việc đang chạy không còn lời xếp hàng (đã chuyển thành tin gửi thêm)
            self._sua(vid, f)

    def _so_nang(self):
        return sum(1 for s in list(self.chay.values()) if s["nang"] and not s.get("cho_luot"))   # 1.2.19: đang chờ lượt/mạng → nhả chỗ

    def _con_cho_nang(self):
        return self._so_nang() < self.tai.toi_da_nang() and not (self._so_nang() and self.tai.qua_tai())

    def _bat(self, job):
        """GỌI KHI ĐANG GIỮ self.khoa — chỉ đổi RAM + mở luồng. Ghi đĩa (dang_lam, gỡ cho_chu) làm ở đầu _chay_viec, ngoài khoá
        (1.2.23 T1-08: bản cũ ghi đĩa trong khoá → khoá dữ liệu bận 60 s là cả giao diện treo)."""
        den = float(job.get("den") or 0)
        st = {"proc": None, "bat_dau": time.time(), "bi_dung": False, "loi_mang": False, "nang": job["nang"], "hoat_dong": time.time(),
              "cho_luot": den > time.time(), "trang": job.get("trang") or "cho_luot" if den > time.time() else "dang_lam",
              "den": den if den > time.time() else 0.0, "so_lan": 0, "ly_do": "", "ai_giay": 0.0, "so_ngat_tien_do": 0}
        self.chay[job["viec"]] = st
        try:
            threading.Thread(target=self._chay_viec, args=(job, st), daemon=True, name="viec_" + job["viec"]).start()
        except Exception:
            self.chay.pop(job["viec"], None)
            raise

    def _dieu_phoi(self):
        """mỗi 3 giây: việc nặng đang chờ → chạy khi máy có chỗ. 1.2.23 (T1-05): lỗi trong thân vòng KHÔNG làm chết luồng;
        job chỉ rời hàng chờ khi _bat thành công; tin ghi hỏng được ghi lại ở đây."""
        while True:
            self.nhip["dieu_phoi"] = time.time()
            time.sleep(3)
            try:
                self._ghi_lai_tin()
                if self._sua_hong:
                    self._ghi_lai_sua()                # 1.2.25: trạng thái việc ghi hỏng lúc ổ đầy → ghi lại khi có chỗ
                bao = []
                with self.khoa:
                    while self.cho_nang and self.exe and self._con_cho_nang():
                        job = self.cho_nang[0]
                        if job["viec"] in self.chay:
                            self.cho_nang.pop(0)
                            self.cho_viec.setdefault(job["viec"], []).append(job)
                            bao.append(("tiep", job["viec"], ""))
                            continue
                        try:
                            self._bat(job)
                        except Exception as e:
                            # T1-05 vòng 2: KHÔNG ném lại (trước: raise nhảy qua vòng báo tin → job rời hàng mà không một lời);
                            # ghi log + thôi vòng này; tin trong `bao` (kể cả job đã bắt đầu trước đó trong vòng) vẫn được ghi ở dưới
                            job["_hong"] = job.get("_hong", 0) + 1
                            _log(f"điều phối: không bắt đầu được việc {job['viec']} (lần {job['_hong']}):\n" + traceback.format_exc())
                            if job["_hong"] >= 5:          # lỗi lặp → rời hàng RAM (lời chờ vẫn trên đĩa: mở lại Studio là chạy)
                                self.cho_nang.pop(0)
                                bao.append(("hong", job["viec"], f"{type(e).__name__}: {e}"))
                            break
                        self.cho_nang.pop(0)
                        bao.append(("bat", job["viec"], ""))
                for kieu, v, loi in bao:
                    try:
                        if kieu == "bat":
                            self._tin(v, "he_thong", "Máy đã có chỗ — bắt đầu làm việc này.")
                        elif kieu == "tiep":
                            self._luu_cho_tiep(v)
                        else:
                            self._tin(v, "loi", f"Studio không bắt đầu được việc này sau 5 lần thử ({loi}) — yêu cầu vẫn được lưu: "
                                                "tắt rồi mở lại Studio để tự chạy, hoặc gửi “tiếp tục”.",
                                      _bao=("viec_loi", "dong_co.dieu_phoi"))
                    except Exception:
                        _log(f"điều phối: báo việc {v} lỗi:\n" + traceback.format_exc())
            except Exception:
                _log("điều phối hàng chờ lỗi (vòng vẫn chạy tiếp):\n" + traceback.format_exc())
                _bao_may_chu("server", traceback.format_exc(), buoc="dong_co.dieu_phoi")
                time.sleep(5)

    def dung(self, vid=None):
        """Dừng một việc (vid) hoặc tất cả (vid=None — lúc tắt Studio). 1.2.23 (T1-08/T1-16): trong khoá chỉ đổi trạng thái; giết
        tiến trình NGOÀI khoá (Dừng một việc: ở luồng riêng). Việc đang chờ (không có tiến trình) / đang xếp hàng cũng dừng được và
        luôn có tin 'Đã dừng'; trả True khi việc có trong máy. Tắt Studio (vid=None) KHÔNG xoá dấu đang làm / hàng chờ trên đĩa →
        mở lại Studio tự làm tiếp."""
        giet, bo = [], []
        with self.khoa:
            bo = [j for j in self.cho_nang if not vid or j["viec"] == vid]
            self.cho_nang = [j for j in self.cho_nang if vid and j["viec"] != vid]
            if vid:
                self.cho_viec.pop(vid, None)
            else:
                self.cho_viec.clear()
            for v in ([vid] if vid else list(self.chay)):
                s = self.chay.get(v)
                if not s:
                    continue
                s["bi_dung"] = True                 # 1.2.19: cả việc đang chờ lượt / chờ mạng / chờ chỗ (chưa có proc) cũng dừng được
                if not vid:
                    s["tat_studio"] = True
                p = s.get("proc")
                giet.append((v, p if (p is not None and p.poll() is None) else None, bool(s.get("cho_luot"))))
            da = bool(giet) or bool(vid and bo)
        if vid:
            # huỷ thật → xoá lời chờ / tin gửi thêm / trạng thái chờ trên đĩa (không tự sống lại khi mở Studio)
            # T1-16 vòng 2: cho_tiep ghi lại THEO RAM (qua _khoa_dia, tuần tự với gui) — tin gửi ngay SAU Dừng không bị xoá oan trên đĩa
            self._sua(vid, lambda x: [x.pop(k, None) for k in ("cho_chu", "cho_trang")])
            self._luu_cho_tiep(vid)

        def _giet_het():
            for v, p, dang_cho in giet:
                try:
                    _giet_proc(p)
                    n_giet = _giet_nang(v, "người dùng bấm Dừng" if vid else "ngắt khi Studio tắt")   # 1.2.19 (B2)
                    if vid:
                        cau = "Đã dừng Claude." if (p or not dang_cho) else "Đã dừng — huỷ việc đang chờ (lượt Claude / mạng / chỗ trống)."
                        self._tin(v, "he_thong", cau + (f" Đã tắt {n_giet} tiến trình dựng đang chạy." if n_giet else ""))
                except Exception:
                    _log(f"dừng việc {v} lỗi:\n" + traceback.format_exc())
            for j in bo:
                try:
                    if vid:
                        self._tin(j["viec"], "he_thong", "Đã huỷ việc này khỏi hàng chờ.")
                    else:
                        _giet_nang(j["viec"], "ngắt khi Studio tắt")       # tắt Studio: dọn tiến trình nặng của việc đang chờ chỗ
                except Exception:
                    _log(f"dọn việc chờ {j.get('viec')} lỗi:\n" + traceback.format_exc())
        if vid:
            threading.Thread(target=_giet_het, daemon=True, name="dung_" + vid).start()
        else:
            _giet_het()                             # tắt Studio: giết xong mới trả (tiến trình sắp thoát)
        return da

    def dung_ho_so(self, ho_so):
        """lưu trữ hồ sơ → bỏ việc đang chờ và dừng việc đang chạy của hồ sơ đó"""
        cua = {v["id"] for v in D.ds_viec(ho_so)}
        with self.khoa:
            ds = list(self.chay) + [j["viec"] for j in self.cho_nang]
        for v in ds:
            if v in cua:
                self.dung(v)

    def _con_do(self, vid, st):
        """Lượt vừa kết thúc mà việc dựng CHƯA xong (Claude dừng giữa chừng, không hỏi gì) → nên tự nhắc làm tiếp."""
        if st["bi_dung"]:
            return False
        try:
            v = D.doc_viec(vid)
        except Exception:
            return False
        if _ddk.la_viec(v):                               # Đạo diễn kênh: không có «video dở» — không tự nhắc làm tiếp tới khi giao
            return False
        p = D.doc_json(D.p_phieu(vid)) or {}
        do_dang = p.get("loai") == "dung" and p.get("viec") == vid and "11" not in (p.get("buoc") or {})
        ds2 = D.ds_phieu2(vid)
        if ds2 and not ds2[-1].get("dong") and "7.1" not in (ds2[-1].get("buoc") or {}):
            do_dang = True
        if ds2 and ds2[-1].get("dong"):
            return False                                  # 1.2.19: video đã GIAO → không nhắc nữa (trước: câu "xong mình…" bị coi là dở)
        ngat = st.pop("bi_ngat_canh", False) | st.pop("dung_giua", False) | st.pop("cham_tran", False)
        cuoi = next((t for t in reversed(v["tin"]) if t["vai"] in ("claude", "hoi", "nguoi_dung", "video", "loi")), None)
        if do_dang:
            # 1.2.23 (A-26): CÂU HỎI CHẶN ([HỎI] / AskUserQuestion) của chính lượt này → CHỜ người dùng trả lời, không tự làm tiếp
            # (trước: xoá cờ chờ trả lời và cho AI tự quyết → câu hỏi LUT/font hiện trên chat mà không còn tác dụng)
            if cuoi and cuoi["vai"] == "hoi" and float(cuoi.get("luc") or 0) >= float(st.get("bat_dau") or 0):
                return False
            # 1.2.22: video ĐANG DỰNG DỞ → luôn làm tiếp tới khi giao (lượt bị ngắt, dừng vì lỗi, hay kết bằng câu hỏi thường)
            if v.get("cho_tra_loi"):
                self._sua(vid, lambda x: x.__setitem__("cho_tra_loi", False))
            return True
        if ngat:
            return True                                   # lượt bị ngắt/chết khi chưa có phiếu (vd đang đọc video) → làm tiếp
        if v.get("cho_tra_loi"):
            return False
        if not cuoi or cuoi["vai"] != "claude" or cuoi["noi_dung"].rstrip().endswith("?"):
            return False
        hen = re.search(r"đang (dựng|cắt|chạy|render|xuất)|chờ .{0,40}xong|mình sẽ (tự )?(chấm|giao|làm tiếp)|chạy nền",
                        cuoi["noi_dung"], re.I)
        return bool(hen)

    # ── xử lý từng loại dừng: tự chờ có lùi dần + trần thời gian, MỘT tin trạng thái cập nhật tại chỗ (1.2.23)
    def _xu_ly_het_luot(self, vid, st, dem):
        """T1-02: hết lượt GÓI (5 giờ / tuần). Đọc được giờ mở lại → chờ tới đó + 1 phút (không còn trần 6 giờ / 18 lần);
        không đọc được → hỏi lại theo lùi dần 20 → 40 → 80 … phút (trần 6 giờ); trần tổng 8 ngày. T1-03: lượt đã làm việc thật
        rồi mới hết lượt mà dấu tiến độ không đổi so với chu kỳ trước → không tự chờ để đốt tiếp quá CHU_KY_KHONG_TIEN_TOI_DA lần."""
        bay_gio = time.time()
        den_doc = st.pop("het_luot_den", None)
        dem.setdefault("luot_t0", bay_gio)
        if st.get("so_cong_cu", 0) > 0:
            dau = _dau_tien_do(vid)
            dem["chu_ky_khong_tien"] = (dem.get("chu_ky_khong_tien", 0) + 1) if dem.get("dau_chu_ky") == dau else 0
            dem["dau_chu_ky"] = dau
            if dem["chu_ky_khong_tien"] >= self.CHU_KY_KHONG_TIEN_TOI_DA:
                self._tin(vid, "loi", f"LỖI CẦN BÁO NHÀ SẢN XUẤT: Claude đã dùng hết {dem['chu_ky_khong_tien'] + 1} khung lượt mà video không xong thêm "
                                      f"bước nào (mã việc {vid}) — Studio dừng để không đốt thêm lượt Claude. Phần đã làm vẫn giữ — gửi mã việc này cho người bán.",
                          _bao=(None, "dong_co.het_luot_khong_tien_do"))
                return False
        if den_doc and bay_gio < den_doc <= bay_gio + self.LUOT_TOI_DA_GIAY:
            den, ro = den_doc + 60, True
        else:
            n = dem["luot_khong_ro"] = dem.get("luot_khong_ro", 0) + 1
            den, ro = bay_gio + min(self.LUOT_KHONG_RO_TRAN, self.LUOT_KHONG_RO * 2 ** (n - 1)), False
        if den - dem["luot_t0"] > self.LUOT_TOI_DA_GIAY:
            self._tin(vid, "loi", f"Tài khoản Claude hết lượt liên tục hơn 8 ngày — Studio dừng chờ việc này (mã việc {vid}). Phần đã làm "
                                  "vẫn giữ; kiểm tra gói Claude rồi gửi “tiếp tục”.", _bao=("claude", "dong_co.het_luot_qua_lau", self._tho(st)))
            return False
        dem["so_luot"] = dem.get("so_luot", 0) + 1
        cau = ("Tài khoản Claude tạm hết lượt (giới hạn theo gói) — Studio tự chờ tới " + _gio(den) + " rồi " + _sau_cho_chu(st)
               + ", không cần gõ gì; " + _con_giu(st) + " nguyên." + ("" if ro else " (Claude không báo giờ mở lại — tới giờ đó Studio hỏi lại.)")
               + self._tho(st))
        self._vao_cho(vid, st, "cho_luot", den, dem["so_luot"], cau)
        self._bao_trang(vid, cau)
        if not self._ngu(st, den - time.time(), buoc=5):
            self._ra_cho(vid, st)
            return False
        return self._sau_cho(vid, st)

    def _xu_ly_lui(self, vid, st, dem, loai):
        """529 quá tải / 500 lỗi máy chủ / 429 giới hạn tốc độ → chờ lùi dần rồi làm tiếp; liên tục quá trần giờ → báo rõ
        (không gắn nhãn nhà sản xuất)"""
        if loai == "qua_tai":
            bac, tran, ten = self.LUI_QUA_TAI, self.QUA_TAI_TOI_DA_GIAY, "Máy chủ Claude đang quá tải"
        elif loai == "loi_may_chu":
            bac, tran, ten = self.LUI_QUA_TAI, self.MAY_CHU_TOI_DA_GIAY, "Máy chủ Claude đang gặp lỗi tạm thời (lỗi 5xx phía Claude)"
        else:
            bac, tran, ten = self.LUI_TOC, self.TOC_TOI_DA_GIAY, "Claude đang giới hạn tốc độ (quá nhiều yêu cầu trong ít phút)"
        bay_gio = time.time()
        n = dem[loai + "_n"] = dem.get(loai + "_n", 0) + 1
        t0 = dem.setdefault(loai + "_t0", bay_gio)
        if bay_gio - t0 > tran:
            self._tin(vid, "loi", f"{ten} liên tục hơn {tran // 3600} giờ — Studio tạm dừng việc này (mã việc {vid}). Phần đã làm vẫn giữ — "
                                  "gửi “tiếp tục” khi muốn thử lại.", _bao=("claude", "dong_co." + loai + "_qua_lau", self._tho(st)))
            return False
        if bay_gio - t0 > self.BAO_KEO_DAI_GIAY and not dem.get(loai + "_da_bao"):
            # BAO-LOI: quá tải / lỗi máy chủ / giới hạn tốc độ KÉO DÀI (> 2 giờ) — báo một lần cho nhà sản xuất biết, việc vẫn tự chờ tiếp
            dem[loai + "_da_bao"] = True
            _bao_may_chu("claude", f"{ten} liên tục hơn {self.BAO_KEO_DAI_GIAY // 3600} giờ (lần {n}).{self._tho(st)}", vid,
                         buoc="dong_co." + loai + "_keo_dai")
        cho = bac[min(n - 1, len(bac) - 1)]
        den = bay_gio + cho
        cau = f"{ten} — Studio tự chờ tới {_gio(den)} rồi {_sau_cho_chu(st)} (lần {n}), không cần gõ gì." + self._tho(st)
        self._vao_cho(vid, st, loai, den, n, cau)
        self._bao_trang(vid, cau)
        if not self._ngu(st, cho, buoc=10):
            self._ra_cho(vid, st)
            return False
        return self._sau_cho(vid, st)

    def _xu_ly_mang(self, vid, st, dem):
        """A-08/A-09: mất mạng → chờ tối thiểu theo lùi dần 30 s → 1 → 2 → 5 → 15 phút, rồi thử khi có đường HTTPS tới Claude
        (hoặc sau 15 phút dù kiểm mạng nói không — đường kiểm có thể sai sau proxy); trần 24 giờ. Một tin cập nhật tại chỗ."""
        bay_gio = time.time()
        n = dem["mang_n"] = dem.get("mang_n", 0) + 1
        t0 = dem.setdefault("mang_t0", bay_gio)
        if bay_gio - t0 > self.MANG_TOI_DA_GIAY:
            self._tin(vid, "loi", f"Máy mất kết nối tới Claude hơn 24 giờ — Studio dừng chờ (mã việc {vid}). Phần đã làm vẫn giữ; có mạng thì gửi “tiếp tục”.")
            return False
        loi_522 = st.get("loi_mang_cho") == 120
        toi_thieu = 120 if loi_522 else self.LUI_MANG[min(n - 1, len(self.LUI_MANG) - 1)]
        if loi_522:
            cau = ("Máy chủ API đang dùng chưa phản hồi (HTTP 522). Studio thử lại sau 2 phút; "
                   "bạn có thể bấm Dừng để ngừng chờ.")
            self._vao_cho(vid, st, "cho_mang", bay_gio + toi_thieu, n, cau)
            self._bao_trang(vid, cau)
            if not self._ngu(st, toi_thieu, buoc=1):
                self._ra_cho(vid, st)
                return False
            return self._sau_cho(vid, st)
        cau = ((f"Mất kết nối tới Claude (lần {n}) — có mạng lại là Đạo diễn tự trả lời tiếp (thử lại sớm nhất lúc {_gio(bay_gio + toi_thieu)}), "
                "không cần gõ gì; phần đã trả lời vẫn giữ.") if st.get("dd") else
               (f"Mất kết nối tới Claude (lần {n}) — Studio tự làm tiếp khi có mạng lại (thử lại sớm nhất lúc {_gio(bay_gio + toi_thieu)}), "
                "không cần gõ gì; việc dở vẫn giữ.")) + self._tho(st)
        self._vao_cho(vid, st, "cho_mang", bay_gio + toi_thieu, n, cau)
        self._bao_trang(vid, cau)
        if not self._ngu(st, toi_thieu, buoc=5) or not self._ngu(st, 900, kiem=co_mang, buoc=15):
            self._ra_cho(vid, st)
            return False
        return self._sau_cho(vid, st)

    def _xu_ly_dang_nhap(self, vid, st, dem):
        """T1-01: Claude Code mất đăng nhập (token hết hạn / đăng xuất) → trạng thái chờ đăng nhập: nhả chỗ, báo bấm Đăng nhập,
        kiểm đăng nhập mỗi 15 s; thấy loggedIn=true (sau khi bắt đầu chờ) → tự làm tiếp; không thấy thì vẫn thử lại theo lùi dần."""
        bay_gio = time.time()
        n = dem["dn_n"] = dem.get("dn_n", 0) + 1
        t0 = dem.setdefault("dn_t0", bay_gio)
        if bay_gio - t0 > self.DANG_NHAP_TOI_DA_GIAY:
            self._tin(vid, "loi", f"Claude Code chưa đăng nhập lại sau 7 ngày — Studio dừng chờ việc này (mã việc {vid}). Đăng nhập rồi gửi “tiếp tục”.",
                      _bao=("claude", "dong_co.dang_nhap_qua_lau", self._tho(st)))
            return False
        if n == 1:                  # BAO-LOI: đăng nhập Claude hỏng — báo một lần mỗi đợt chờ (gộp trùng 6 giờ ở bao_loi)
            _bao_may_chu("claude", "Claude Code mất đăng nhập giữa việc." + self._tho(st), vid, buoc="dong_co.dang_nhap")
        cau = ("Claude Code đã đăng xuất hoặc hết phiên đăng nhập — bấm “Đăng nhập Claude” ở bảng Máy. Đăng nhập xong "
               + ("Đạo diễn TỰ trả lời tiếp (phần đã trả lời vẫn giữ, không cần gõ gì)." if st.get("dd") else
                  "Studio TỰ làm tiếp việc này (phần đã làm vẫn giữ, không cần gõ gì).") + self._tho(st))
        self._vao_cho(vid, st, "cho_dang_nhap", 0, n, cau)
        self._bao_trang(vid, cau)
        bat = time.time()
        self._kiem_ngay.set()
        som = 20 if n == 1 else 60 * n
        if not self._ngu(st, self.LUI_DANG_NHAP[min(n - 1, len(self.LUI_DANG_NHAP) - 1)],
                         kiem=lambda: self._dn_luc > bat and time.time() - bat >= som, buoc=5):
            self._ra_cho(vid, st)
            return False
        return self._sau_cho(vid, st)

    def _xu_ly_khoi_chay(self, vid, st, dem):
        """T1-01: Claude Code không khởi động được (Popen lỗi / thoát trước khi mở phiên) → thử lại lùi dần 3 lần rồi báo rõ cách sửa"""
        n = dem["khoi"] = dem.get("khoi", 0) + 1
        dich = _dich_loi_cli(st.get("loi_tho") or "")
        if n > len(self.LUI_KHOI_CHAY):
            self._tin(vid, "loi", f"Claude Code trên máy không chạy được (đã thử {n} lần, mã việc {vid}). "
                                  + (dich or "Mở Studio → Máy → “Tự sửa tất cả” rồi gửi “tiếp tục”.") + self._tho(st),
                      _bao=("claude", "dong_co.khoi_chay", st.get("loi_tho") or ""))
            return False
        cho = self.LUI_KHOI_CHAY[n - 1]
        cau = f"Claude Code chưa khởi động được — Studio tự thử lại sau {cho} giây (lần {n}/{len(self.LUI_KHOI_CHAY)}). {dich}{self._tho(st)}"
        self._vao_cho(vid, st, "cho_lai", time.time() + cho, n, cau)
        self._bao_trang(vid, cau)
        if not self._ngu(st, cho):
            self._ra_cho(vid, st)
            return False
        return self._sau_cho(vid, st)

    def _xu_ly_cho_may_nang(self, vid, st, dem):
        """T2-05: bước máy dừng vì máy nặng bận (MayBan loai='cho') → chờ lùi 30 s → 90 s → 3 phút (dưới hạn giữ vé xếp hàng 4 phút) rồi
        cho làm tiếp; KHÔNG đếm vào TU_LAM_TIEP_TOI_DA. Bộ đếm về 0 khi việc này có tiến độ thật. Trần CHO_MAY_NANG_TOI_DA_GIAY không có
        tiến độ → báo rõ + dừng (không chờ vô hạn). → False nếu bị Dừng / quá trần."""
        bay_gio = time.time()
        dau = _dau_tien_do(vid)
        if dem.get("mn_dau") != dau:
            dem.update(mn_dau=dau, mn_n=0, mn_t0=bay_gio)
        n = dem["mn_n"] = dem.get("mn_n", 0) + 1
        t0 = dem.setdefault("mn_t0", bay_gio)
        if bay_gio - t0 > self.CHO_MAY_NANG_TOI_DA_GIAY:
            self._tin(vid, "loi", f"Việc này đã chờ lượt máy dựng hơn {self.CHO_MAY_NANG_TOI_DA_GIAY // 3600} giờ mà hàng máy nặng không nhúc nhích "
                                  f"(mã việc {vid}) — Studio dừng chờ. Phần đã làm vẫn giữ; xem các việc đang dựng (Dừng việc bị kẹt) rồi gửi “tiếp tục”.",
                      _bao=("viec_loi", "dong_co.cho_may_nang_qua_lau", self._tho(st)))
            return False
        cho = self.LUI_MAY_NANG[min(n - 1, len(self.LUI_MAY_NANG) - 1)]
        cau = (f"Máy đang bận dựng video khác — việc này đang xếp hàng chờ lượt dựng (KHÔNG hỏng). Studio tự cho làm tiếp lúc {_gio(bay_gio + cho)} "
               f"(lần {n}), không cần gõ gì; chỗ xếp hàng vẫn được giữ.")
        self._vao_cho(vid, st, "cho_cho", bay_gio + cho, n, cau)
        self._bao_trang(vid, cau)
        if not self._ngu(st, cho, buoc=5):
            self._ra_cho(vid, st)
            return False
        self._ra_cho(vid, st)                   # không qua _sau_cho: việc đang giữ vé ở hàng máy nặng, chờ chỗ AI nữa là mất vé
        return not st["bi_dung"]

    def _cho_dong_video(self, vid, st):
        """T3-10 (đợt 2): lượt kết thúc khi bước nối không thay được thành phẩm vì video cũ đang được mở → hỏi người dùng (vai 'hoi', nút
        trả lời), đặt cho_tra_loi = True; KHÔNG tự cho làm tiếp. AI đã tự hỏi bằng [HỎI] trong lượt này → không hỏi lần hai."""
        try:
            tin_ = D.doc_viec(vid).get("tin") or []
        except Exception:
            tin_ = []
        cuoi = next((t for t in reversed(tin_) if t.get("vai") in ("claude", "hoi", "nguoi_dung", "video", "loi")), None)
        try:
            da_hoi = bool(cuoi and cuoi.get("vai") == "hoi" and float(cuoi.get("luc") or 0) >= float(st.get("bat_dau") or 0))
        except (TypeError, ValueError):
            da_hoi = False
        if not da_hoi:
            self._tin(vid, "hoi", CAU_DANG_MO, lua_chon=[CHON_DANG_MO])
        self._sua(vid, lambda x: x.__setitem__("cho_tra_loi", True))
        _log(f"việc {vid}: thành phẩm cũ đang được mở — chờ người dùng đóng video (không tự làm tiếp)")

    def _gac_bq(self, lam_moi=False):
        """cổng bản quyền (ban_quyen.gac) nhớ 60 s → (ok, loai, tb)"""
        cu = self._bq
        if not lam_moi and cu and time.time() - cu[0] < 60:
            return cu[1]
        try:
            import ban_quyen
            kq = tuple(ban_quyen.gac())
        except Exception as e:
            kq = (False, _loai_bq_loi(e), f"không kiểm được bản quyền ({type(e).__name__}: {e})")
        if len(kq) == 3:
            kq = (kq[0], _chuan_loai_bq(*kq), kq[2])
        self._bq = (time.time(), kq)
        return kq

    @staticmethod
    def _cau_ban_quyen(loai, tb):
        """câu trạng thái khi việc đang CHỜ cổng bản quyền (_cong_ban_quyen, kiểm lại mỗi 2 phút, hợp lệ là TỰ làm tiếp)"""
        tb = str(tb or "").strip()
        if loai == "het-han":
            return (f"Gói Studio đã hết hạn — gia hạn tại {tb} . Gia hạn xong Studio TỰ làm tiếp việc này (phần đã làm vẫn giữ, "
                    "không cần gõ gì).")
        if loai == "dieu-khoan":
            return ("Cần đọc và bấm “Tôi đồng ý” Điều khoản sử dụng (bảng “Máy, bản quyền”) — xong Studio TỰ làm tiếp việc này.")
        if loai == "thieu-thu-vien":            # C-21 (đợt 2): lỗi môi trường Python, KHÔNG phải gói/thẻ bị sửa, không cần nhập mã
            return CAU_THIEU_THU_VIEN + " Sửa xong Studio TỰ làm tiếp việc này (kiểm lại mỗi 2 phút, phần đã làm vẫn giữ)."
        if loai == "loi":
            return f"Chưa kiểm được bản quyền ({tb}) — Studio thử lại mỗi 2 phút rồi tự làm tiếp."
        kieu = _kieu_tb_ban_quyen(tb)
        if kieu == "tu_gia_han":                # T2-10 (đợt 2): thẻ ngắn hạn hết hạn khi mất mạng — KHÔNG bảo nhập / gia hạn mã
            return (f"Bản quyền tạm chưa hợp lệ ({tb}). Không cần nhập lại mã — Studio kiểm lại mỗi 2 phút, có mạng là tự gia hạn rồi TỰ "
                    "làm tiếp việc này (phần đã làm vẫn giữ).")
        if kieu == "the_moi":                   # thẻ ngoại tuyến hết hạn — chỉ người bán cấp thẻ mới được
            return f"Bản quyền chưa hợp lệ ({tb}). Có thẻ mới Studio TỰ làm tiếp việc này (phần đã làm vẫn giữ)."
        return (f"Bản quyền chưa hợp lệ ({tb}) — nhập hoặc gia hạn mã ở bảng “Máy, bản quyền” (góc dưới bên trái); xong Studio TỰ "
                "làm tiếp việc này.")

    @staticmethod
    def _cau_gui_ban_quyen(loai, tb):
        """1.2.23 (C-05): câu báo khi cổng bản quyền CHẶN TIN MỚI ở gui() — đúng theo loai (tin chưa gửi, người dùng gửi lại sau khi xong).
        Bản cũ gộp 'dieu-khoan' / 'het-han' vào câu 'Chưa kích hoạt bản quyền — nhập mã…' → khách đã kích hoạt bị bảo nhập mã lại.
        Đợt 2: 'thieu-thu-vien' (C-21) → «Tự sửa tất cả»; 'ban-quyen' (T2-10) chỉ bảo nhập mã khi máy CHƯA kích hoạt / thẻ cần mã lại —
        thẻ ngắn hạn hết hạn vì mất mạng (Studio tự gia hạn) hay thẻ ngoại tuyến hết hạn (xin người bán) không bị bảo «nhập mã»."""
        tb = str(tb or "").strip()
        if loai == "toan-ven":
            return "Bộ cài đã bị thay đổi — cài lại Studio từ link chính chủ trong thư giao hàng. " + tb
        if loai == "thieu-thu-vien":
            return CAU_THIEU_THU_VIEN + " Xong thì gửi lại tin này."
        if loai == "dieu-khoan":
            return ("Bản quyền đã kích hoạt — chỉ còn bước đọc và bấm “Tôi đồng ý” Điều khoản sử dụng ở bảng “Máy, bản quyền” "
                    "(góc dưới bên trái), rồi gửi lại tin này.")
        if loai == "het-han":
            return ("Gói Studio đã hết hạn — gia hạn" + (f" tại {tb} " if tb else " ") + "rồi gửi lại tin này "
                    "(các việc và phần đã làm vẫn giữ nguyên).")
        if loai == "loi":
            return (f"Chưa kiểm được bản quyền ({tb}) — thử gửi lại sau ít phút; vẫn lỗi thì mở bảng “Máy, bản quyền” → “Tự sửa tất cả”."
                    if tb else "Chưa kiểm được bản quyền — thử gửi lại sau ít phút; vẫn lỗi thì mở bảng “Máy, bản quyền” → “Tự sửa tất cả”.")
        kieu = _kieu_tb_ban_quyen(tb)
        if kieu == "tu_gia_han":
            return (f"Bản quyền tạm chưa hợp lệ: {tb}. Không cần nhập lại mã — có mạng là Studio tự gia hạn; gửi lại tin này sau ít phút "
                    "(các việc và phần đã làm vẫn giữ nguyên).")
        if kieu == "the_moi":
            return f"Bản quyền chưa hợp lệ: {tb}. Có thẻ mới thì gửi lại tin này (các việc và phần đã làm vẫn giữ nguyên)."
        if kieu == "chua_kich_hoat":
            return ("Chưa kích hoạt bản quyền — nhập mã trong thư giao hàng ở bảng “Máy, bản quyền” (góc dưới bên trái) rồi gửi lại."
                    + (" " + tb if tb and "scripts/" not in tb else ""))      # lời CLI ("chạy: scripts/ban_quyen.py …") vô ích với khách
        return ("Bản quyền chưa hợp lệ: " + (tb or "không rõ lý do") + ". Nhập lại mã trong thư giao hàng ở bảng “Máy, bản quyền” "
                "(góc dưới bên trái) rồi gửi lại tin này.")

    def _cong_ban_quyen(self, vid, st):
        """T1-12: cổng bản quyền trước MỖI lượt (kể cả lượt tự làm tiếp / khôi phục). Hết hạn / chưa đồng ý điều khoản → chờ
        'cho_ban_quyen' (nhả chỗ, tin có link gia hạn), kiểm lại mỗi 2 phút, hợp lệ là tự chạy; gói bị sửa → báo rõ và dừng."""
        ok, loai, tb = self._gac_bq()
        if ok:
            return True
        t0 = time.time()
        while not ok and not st["bi_dung"]:
            if loai == "toan-ven":
                self._ra_cho(vid, st)
                self._tin(vid, "loi", "Bộ cài đã bị thay đổi — Studio dừng việc này. Cài lại Studio từ link chính chủ trong thư giao hàng "
                                      "(phần đã làm vẫn giữ). " + str(tb), _bao=("viec_loi", "dong_co.toan_ven"))
                return False
            if time.time() - t0 > self.BAN_QUYEN_TOI_DA_GIAY:
                self._ra_cho(vid, st)
                self._tin(vid, "loi", "Đã chờ gia hạn / kích hoạt bản quyền 7 ngày — Studio dừng chờ việc này (phần đã làm vẫn giữ). "
                                      "Xong thủ tục thì gửi “tiếp tục”.")
                return False
            cau = self._cau_ban_quyen(loai, tb)
            self._vao_cho(vid, st, "cho_ban_quyen", 0, 0, cau)
            self._bao_trang(vid, cau)
            if not self._ngu(st, self.BAN_QUYEN_KIEM_GIAY, buoc=5):
                break
            ok, loai, tb = self._gac_bq(lam_moi=True)
        if st["bi_dung"]:
            self._ra_cho(vid, st)
            return False
        self._bao_trang(vid, "Bản quyền đã hợp lệ — Studio làm tiếp việc này.")
        return self._sau_cho(vid, st)

    def _mo_dau_viec(self, vid, job=None):
        """đầu _chay_viec (ngoài khoá): dấu 'đang làm' + gỡ lời xếp hàng trên đĩa; nạp tin gửi thêm còn trên đĩa vào RAM.
        T1-16 vòng 2: `job` lấy từ tin gửi thêm (tin gửi sau Dừng) → gỡ chính nó khỏi cho_tiep trên đĩa, không chạy hai lần."""
        def f(x):
            x["dang_lam"] = True                 # 1.3: dấu "đang làm" — Studio tắt giữa chừng thì còn dấu
            x.pop("cho_chu", None)
            ds = [t for t in (x.get("cho_tiep") or []) if isinstance(t, dict) and t.get("chu")]
            if job is not None:
                bo = [t for t in ds if t.get("chu") == job.get("chu") and t.get("luc") == job.get("luc")][:1]
                if bo:
                    ds.remove(bo[0])
                    if ds:
                        x["cho_tiep"] = ds
                    else:
                        x.pop("cho_tiep", None)
            return ds
        tiep = self._sua(vid, f) or []
        if tiep:
            with self.khoa:
                if not self.cho_viec.get(vid):
                    self.cho_viec[vid] = [{"viec": vid, "chu": t["chu"], "nang": bool(t.get("nang")), "luc": t.get("luc")} for t in tiep]

    def _chay_viec(self, job, st=None):
        vid = job["viec"]
        st = st or self.chay[vid]
        try:
            self._mo_dau_viec(vid, job)
            den = float(job.get("den") or 0)
            if den > time.time():                # khôi phục việc đang chờ lượt lúc Studio tắt → chờ tiếp tới giờ đó, không gọi Claude sớm
                cau = f"Đang chờ lượt Claude tới {_gio(den)} — tới giờ Studio TỰ làm tiếp (không cần gõ gì)."
                self._vao_cho(vid, st, job.get("trang") or "cho_luot", den, 0, cau)
                if self._ngu(st, den - time.time(), buoc=5):
                    self._sau_cho(vid, st)
                else:
                    self._ra_cho(vid, st)
            while not st["bi_dung"]:
                chu, nhac, dem = job["chu"], 0, {}
                dd = _ddk.la_viec(D.doc_viec(vid))    # việc Đạo diễn kênh: phiên Claude thường + lời dặn riêng, không dựng
                v4 = _dao_dien.bat(D.cai_dat()) and not dd
                st["v4"], st["dd"] = v4, dd           # 1.4.0: st["dd"] → câu chữ chờ / chạm trần của Đạo diễn, không của luồng dựng
                if v4:                                # 1.3.0: phiên theo VIDEO — video mới → phiên mới; chỉ lời → resume video gần nhất
                    st["phien_ep"] = None if (_dao_dien.co_video_moi(chu) and not job.get("v4_da_mo")) else D.doc_viec(vid).get("phien_v4")
                    job["v4_da_mo"] = True
                elif not dd:
                    self._lam_moi_phien(vid, chu, st)     # 1.2.25: phiên quá dài / video mới → nén hoặc phiên mới + bàn giao
                if st["bi_dung"]:
                    break
                mot = None
                if not v4 and not dd and not job.get("da_thu_mot_lan"):         # 1.2.24: việc mới một video → luồng một lần (máy chờ, AI chỉ quyết)
                    job["da_thu_mot_lan"] = True
                    try:
                        mot = _mot_lan.thu(self, vid, chu, st)
                    except Exception as e:
                        _log(f"luồng một lần lỗi ở việc {vid}: {type(e).__name__}: {e}\n" + traceback.format_exc())
                        mot = ("tiep", _chu_tiep(f"[STUDIO] Luồng một lần gặp lỗi ({type(e).__name__}) — làm tiếp theo lời dặn từ chỗ đang dở, "
                                                 "không làm lại phần đã xong.\n\nYÊU CẦU GỐC:\n" + job["chu"]))
                    if mot and mot[0] == "tiep":
                        chu = mot[1]
                while not st["bi_dung"] and not (mot and mot[0] == "xong"):
                    if not self._cong_ban_quyen(vid, st):
                        break
                    for lan in range(3):   # lỗi làm mới đăng nhập là tạm thời (app Claude desktop dùng chung token)
                        if not self._lam(vid, chu, st, im_loi_tam=lan < 2):
                            break
                        self._bao_trang(vid, "Claude Code đang làm mới đăng nhập — tự thử lại sau 20 giây…")
                        if not self._ngu(st, 20 + 7 * lan):           # 1.2.23 (T1-16): bấm Dừng lúc đang ngủ → không mở lượt mới
                            break
                    if st["bi_dung"]:
                        break
                    loai = st.get("loai_loi")
                    if st.get("luot_ok"):           # lượt có kết quả không lỗi → mọi bộ đếm chờ về 0 (T1-02)
                        # (T2-05: bộ đếm chờ máy nặng chỉ về 0 khi việc CÓ TIẾN ĐỘ — lượt chờ lượt vẫn là lượt 'ok')
                        for k in [k for k in dem if k not in ("chu_ky_khong_tien", "dau_chu_ky", "mn_n", "mn_t0", "mn_dau")]:
                            dem.pop(k, None)
                    chay_that = st.get("chay_that")

                    def tiep(ly_do):                # lượt chưa mở được phiên → gửi lại NGUYÊN lời cũ (không thay bằng lời làm tiếp)
                        return _chu_tiep(ly_do, dd) if chay_that else chu
                    if loai == "ban_quyen":
                        self._bq = None
                        if not self._gac_bq(lam_moi=True)[0]:
                            chu = tiep("Lượt trước dừng vì bản quyền / gói cần gia hạn; giờ bản quyền đã hợp lệ lại.")
                            continue                # cổng bản quyền đầu vòng sẽ chờ gia hạn
                        loai = None                 # cổng nói hợp lệ mà máy dựng chặn → xử lý như lượt dừng thường bên dưới
                    if loai == "het_luot":
                        if not self._xu_ly_het_luot(vid, st, dem):
                            break
                        chu = tiep("Lượt trước dừng vì tài khoản Claude tạm hết lượt; giờ đã có lượt lại.")
                        continue
                    if loai in ("qua_tai", "gioi_han_toc", "loi_may_chu"):
                        if not self._xu_ly_lui(vid, st, dem, loai):
                            break
                        chu = tiep("Máy chủ Claude vừa quá tải / lỗi tạm thời / giới hạn tốc độ nên lượt trước dừng.")
                        continue
                    if loai == "loi_mang":
                        if not self._xu_ly_mang(vid, st, dem):
                            break
                        chu = tiep("Mạng vừa bị ngắt giữa chừng nên lượt trước dừng; giờ đã có mạng lại.")
                        continue
                    if loai == "chua_dang_nhap":
                        if not self._xu_ly_dang_nhap(vid, st, dem):
                            break
                        chu = tiep("Lượt trước dừng vì Claude Code mất đăng nhập; giờ đã đăng nhập lại.")
                        continue
                    if loai == "loi_khoi_chay":
                        if not self._xu_ly_khoi_chay(vid, st, dem):
                            break
                        continue                    # lượt chưa chạy → gửi lại đúng lời cũ
                    if st.pop("vuot_tran_ai", False):
                        self._tin(vid, "loi", f"LỖI CẦN BÁO NHÀ SẢN XUẤT: Claude đã chạy {self.TRAN_AI_GIO} giờ cho yêu cầu này mà chưa "
                                              + ("trả lời xong" if dd else "giao") + f" (mã việc {vid}). Studio dừng để không đốt thêm lượt Claude. "
                                              + ("Phần đã trả lời" if dd else "Phần đã làm") + " vẫn giữ — gửi mã việc này cho người bán.",
                                  _bao=(None, "dong_co.vuot_tran_ai"))
                        break
                    if st.pop("bi_ngat_tien_do", False):
                        st["so_ngat_tien_do"] = st.get("so_ngat_tien_do", 0) + 1
                        if st["so_ngat_tien_do"] >= 2:
                            self._tin(vid, "loi", f"LỖI CẦN BÁO NHÀ SẢN XUẤT: Claude chạy {self.KHONG_TIEN_DO_PHUT} phút hai lần liền mà "
                                                  + ("Đạo diễn chưa trả lời xong" if dd else "video không xong thêm bước nào")
                                                  + f" (mã việc {vid}) — Studio dừng để không đốt lượt Claude. Phần đã làm vẫn giữ — "
                                                  "gửi mã việc này cho người bán.", _bao=(None, "dong_co.khong_tien_do"))
                            break
                        if dd:                      # 1.4.0: Đạo diễn kênh — không có «giao bản tốt nhất»
                            chu = ("[STUDIO] Lượt trước chạy " + str(self.KHONG_TIEN_DO_PHUT) + " phút mà chưa trả lời xong nên Studio đã ngắt. "
                                   "Đây là đoạn chat Đạo diễn kênh (không dựng video). ĐỪNG lặp lại cách cũ: trả lời gọn tin gần nhất của người "
                                   "dùng bằng phần đã có, nói rõ phần chưa làm được và bước tiếp theo.")
                            continue
                        chu = ("[STUDIO] Lượt trước chạy " + str(self.KHONG_TIEN_DO_PHUT) + " phút mà không xong thêm bước nào (có thể đang lặp lại "
                               "cùng một lỗi) nên Studio đã ngắt. ĐỪNG lặp lại cách cũ: đọc lại lỗi cuối, đổi cách làm (công thức khác, bỏ lớp gây "
                               "lỗi, lệnh khác) rồi làm tiếp tới khi giao. Không sửa được → giao bản tốt nhất đã có và báo một dòng «LỖI CẦN BÁO "
                               "NHÀ SẢN XUẤT: …».")
                        continue
                    dung_giua = bool(st.get("dung_giua"))
                    loi_khac = bool(st.get("loi_khac"))      # T1-01 vòng 2: result is_error không phân loại được (đã hiện tin 'loi')
                    with self.khoa:
                        co_tin_moi = bool(self.cho_viec.get(vid))
                    dang_mo = st.pop("dang_mo", False)
                    if not co_tin_moi and dang_mo:
                        # 1.2.23 (T3-10, đợt 2): thành phẩm cũ ĐANG ĐƯỢC MỞ (trình phát / khung xem) → CHỜ người dùng đóng video rồi
                        # gửi «tiếp tục». Không tự làm tiếp (chạy lại khi video còn mở = hỏng tiếp + thêm một bản dự phòng cỡ cả video),
                        # không đếm vào TU_LAM_TIEP_TOI_DA, không nhãn «LỖI CẦN BÁO NHÀ SẢN XUẤT» (không phải lỗi phần mềm).
                        self._cho_dong_video(vid, st)
                        break
                    if (not co_tin_moi and not (dung_giua or loi_khac) and CHO_MAY_RE.search(st.get("loi_cuoi_ai") or "")
                            and _buoc_nang(vid)):
                        # 1.2.24: AI kết thúc lượt bằng [CHỜ MÁY] khi bước máy nặng còn chạy → STUDIO chờ (không tốn token),
                        # xong mới gọi AI lại một lần (trước: AI tự gọi lại st.py ~9 phút/lần, mỗi lần gửi lại cả ngữ cảnh)
                        if not self._cho_may_xong(vid, st):
                            break
                        chu = ("[STUDIO] Bước máy bạn chờ đã XONG (Studio tự chờ, không tốn lượt). Chạy lại ĐÚNG lệnh đó để lấy kết quả "
                               "(trả ngay) rồi làm tiếp tới khi giao.")
                        continue
                    if co_tin_moi or not self._con_do(vid, st):
                        break
                    if st.pop("cho_may_nang", False) and not (dung_giua or loi_khac):
                        # T2-05: lượt kết thúc khi bước máy đang CHỜ LƯỢT MÁY NẶNG — không phải lỗi, không đếm vào 8 lần tự làm tiếp
                        if not self._xu_ly_cho_may_nang(vid, st, dem):
                            break
                        chu = _chu_tiep("Lượt trước kết thúc khi bước máy đang CHỜ LƯỢT MÁY NẶNG (máy bận dựng video khác) — việc này KHÔNG "
                                        "hỏng. Chạy lại ĐÚNG lệnh vừa báo chờ lượt (máy giữ chỗ xếp hàng) rồi làm tiếp.")
                        continue
                    if nhac >= self.TU_LAM_TIEP_TOI_DA:
                        # 1.2.22: đã tự cho làm tiếp đủ số lần mà vẫn chưa giao → BÁO THẲNG để khách gửi nhà sản xuất (không treo, không im)
                        try:
                            tin_ = D.doc_viec(vid).get("tin") or []
                        except Exception:
                            tin_ = []
                        loi_ = next((t["noi_dung"] for t in reversed(tin_) if t["vai"] in ("loi", "cong_cu")), "")
                        self._tin(vid, "loi", f"LỖI CẦN BÁO NHÀ SẢN XUẤT: Studio đã tự cho Claude làm tiếp {nhac} lần mà video vẫn chưa xong "
                                              f"(mã việc {vid}). Lỗi gần nhất: {str(loi_)[:300]}. Phần đã làm vẫn giữ — gửi mã việc này cho người bán.",
                                  _bao=(None, "dong_co.tu_lam_tiep_het", "Lỗi gần nhất: " + str(loi_)[:1000]))
                        break
                    nhac += 1
                    if dung_giua or loi_khac:
                        # 1.2.23 (T1-01): MỌI lượt hỏng đã chạy thật (dừng giữa chừng vì lỗi lạ, hoặc result is_error lạ) → lùi dần
                        # 30 s → 2 → 5 phút (không làm tiếp ngay 8 lần liền trong 1 giây)
                        dem["lien_hong"] = dem.get("lien_hong", 0) + 1
                        cho = self.LUI_LOI[min(dem["lien_hong"] - 1, len(self.LUI_LOI) - 1)]
                        dich = _dich_loi_cli(st.get("loi_tho") or "")
                        cau = ((f"Claude báo lỗi ở lượt này" if loi_khac and not dung_giua else "Claude dừng giữa chừng")
                               + f" — Studio tự làm tiếp sau {cho} giây (lần {nhac}/{self.TU_LAM_TIEP_TOI_DA}), không cần gõ gì."
                               + (" " + dich if dich else "") + ("" if loi_khac and not dung_giua else self._tho(st)))
                        self._tin(vid, "he_thong", cau)
                        self._vao_cho(vid, st, "cho_lai", time.time() + cho, nhac, cau)
                        if not self._ngu(st, cho) or not self._sau_cho(vid, st):
                            self._ra_cho(vid, st)
                            break
                    else:
                        self._tin(vid, "he_thong", f"Video chưa xong — Studio tự cho Claude làm tiếp (lần {nhac}/{self.TU_LAM_TIEP_TOI_DA}), không cần gõ gì.")
                    chu = CHU_TU_LAM_TIEP
                with self.khoa:                     # tin nhắn đến trong lúc chạy → làm tiếp ngay trong cùng việc
                    ds = self.cho_viec.get(vid) or []
                    if st["bi_dung"]:
                        # T1-16 vòng 2: dung() đã xoá hàng cũ → tin còn lại là tin gửi SAU Dừng: GIỮ, finally chạy bằng lượt mới
                        job = None
                    elif not ds:
                        self.cho_viec.pop(vid, None)
                        job = None
                    else:
                        job = ds.pop(0)
                        st["nang"] = st["nang"] or job["nang"]
                        st["ai_giay"], st["so_ngat_tien_do"] = 0.0, 0     # yêu cầu MỚI → trần thời gian AI tính lại
                if not st.get("tat_studio"):
                    self._luu_cho_tiep(vid)
                if job is None:
                    break
        except Exception as e:
            vet = traceback.format_exc()
            _log(f"động cơ lỗi ở việc {vid}:\n" + vet)
            try:
                _giet_proc(st.get("proc"))           # không để tiến trình Claude mồ côi khi luồng việc chết
            except Exception:
                pass
            self._tin(vid, "loi", f"Động cơ Claude lỗi: {type(e).__name__}: {e} (mã việc {vid}) — phần đã làm vẫn giữ; gửi “tiếp tục” để làm tiếp.",
                      _bao=("viec_loi", "dong_co.luong_viec", "\n".join(vet.strip().splitlines()[-40:])))
        finally:
            with self.khoa:
                if self.chay.get(vid) is st:
                    self.chay.pop(vid, None)
                # T1-16 vòng 2: bị Dừng vẫn lấy tin còn trong hàng (đều gửi SAU Dừng); chỉ tắt Studio mới để lại trên đĩa
                con = [] if st.get("tat_studio") else (self.cho_viec.pop(vid, None) or [])
            if not st.get("tat_studio"):             # tắt Studio: GIỮ dấu đang làm + hàng chờ → mở lại tự làm tiếp
                self._sua(vid, lambda x: (x.__setitem__("dang_lam", False), x.pop("cho_trang", None)))
                if con:                              # tin gửi sau Dừng / luồng việc chết giữa chừng mà còn tin → chạy lượt mới
                    self._chay_lai(vid, con)

    def _lam_moi_phien(self, vid, chu, st):
        """1.2.25 (khách HC: phiên bám 1–2 tuần, ngữ cảnh 300–700 nghìn → mỗi yêu cầu 6–10 triệu token). Đầu MỖI yêu cầu mới của người dùng:
        - tin có video mới không nhắc tới việc cũ → phiên MỚI + bàn giao do máy dựng (để đi luồng một lần);
        - ngữ cảnh ≥ ngưỡng (150 nghìn) → thử /compact phiên cũ (giữ ngữ cảnh video đang sửa); nén không được → phiên mới + bàn giao.
        Phiên cũ không xoá (phien_cu[]). Không bao giờ ném lỗi — hỏng thì giữ phiên như bản cũ."""
        try:
            v = D.doc_viec(vid)
            can = _phien.can_lam_moi(v, chu)
        except Exception as e:
            _log(f"kiểm phiên việc {vid} hỏng: {type(e).__name__}: {e}")
            return
        if not can:
            return
        ly_do, nc = can
        try:
            if ly_do == "ngu_canh" and _phien.thu_nen():
                if not self._cong_ban_quyen(vid, st):
                    return
                self._bao_trang(vid, f"Phiên Claude của chat này đã dài (~{nc // 1000} nghìn token mỗi lần gọi) — Studio nén gọn trước khi làm…")
                sid, t0 = v.get("phien"), time.time()
                st["vai_trung_gian"], st["loai_luot"] = True, "nen"
                try:
                    self._lam(vid, _phien.NEN_LENH, st)
                finally:
                    st.pop("vai_trung_gian", None)
                    st.pop("loai_luot", None)
                if st["bi_dung"]:
                    return
                sid2 = D.doc_viec(vid).get("phien") or sid
                if st.get("luot_ok") and _phien.co_moc_nen(sid2, t0):
                    moi = int(_phien.ngu_canh_phien(sid2) or 0)
                    self._sua(vid, lambda x: x.update(ngu_canh=moi, ngu_canh_phien=x.get("phien")))
                    _gui_so_do(vid, v, {"luc": time.time()}, su_kien="nen", ly_do="ok", ngu_canh=nc)
                    self._tin(vid, "he_thong", f"Studio đã nén phiên Claude của chat này (~{nc // 1000} nghìn token mỗi lần gọi) cho gọn — "
                                               "nội dung chat và video đang làm vẫn giữ.")
                    return
                _gui_so_do(vid, v, {"luc": time.time()}, su_kien="nen", ly_do="hong", ngu_canh=nc,
                           loai_loi=st.get("loai_loi") or "")
            self._sua(vid, lambda x: _phien.ghi_xoay(x, ly_do, nc))
            _gui_so_do(vid, v, {"luc": time.time()}, su_kien="xoay", ly_do=ly_do, ngu_canh=nc)
            if ly_do == "video_moi":
                # 1.2.25: video mới luôn đổi phiên (kể cả phiên ngắn) → không nói «phiên đã dài» khi không dài; dặn cách giữ phiên
                # khi khách muốn GHÉP clip vào video đã làm (bộ nhận chỉ hiểu khi tin nói rõ — nói không rõ sẽ dựng thành video riêng)
                cau = ("Studio làm video mới này ở một phiên Claude MỚI cho nhanh và ít tốn lượt"
                       + (f" (phiên cũ đã dài ~{nc // 1000} nghìn token)" if nc >= 50_000 else "")
                       + ". Máy bàn giao các dự án đã có và những điều bạn đã dặn — không cần gửi lại.\n"
                       "Nếu clip này là để GHÉP / CHÈN vào video đã làm, bấm Dừng rồi gửi lại kèm câu nói rõ, ví dụ "
                       "«ghép vào video trước» hoặc «làm b-roll cho video lúc nãy» — Studio sẽ làm tiếp trên video đó.")
            else:
                cau = ("Studio mở phiên Claude MỚI cho yêu cầu này"
                       + (f" (phiên cũ đã dài ~{nc // 1000} nghìn token — mỗi lần gọi đều gửi lại cả phiên)" if nc else "")
                       + ". Máy bàn giao các dự án đã có và những điều bạn đã dặn — không cần gửi lại.")
            self._tin(vid, "he_thong", cau)
        except Exception as e:
            _log(f"làm mới phiên việc {vid} hỏng: {type(e).__name__}: {e}\n" + traceback.format_exc())

    def _cho_may_xong(self, vid, st, toi_da_gio=4.0):
        """1.2.24: chờ mọi bước máy nặng của việc hết 'chay' (watchdog vẫn canh treo như cũ). → True khi xong, False khi bị Dừng / quá hạn."""
        het = time.time() + toi_da_gio * 3600
        bao = 0.0
        while not st["bi_dung"] and time.time() < het:
            if not _buoc_nang(vid):
                return True
            if time.time() - bao > 60:
                bao = time.time()
                self._bao_trang(vid, "Máy đang chạy bước nặng — Studio tự chờ, xong sẽ gọi Claude làm tiếp (không tốn lượt lúc chờ).")
            if not self._ngu(st, 5):
                return False
        return not st["bi_dung"] and not _buoc_nang(vid)

    def _chay_lai(self, vid, con):
        """T1-16 vòng 2: luồng việc vừa thoát mà còn tin chưa làm (gửi sau Dừng, hoặc luồng chết giữa chừng) → chạy bằng lượt MỚI
        (st mới, bi_dung=False). Đã có lượt khác của việc này → nối vào hàng của lượt đó. Việc nặng mà máy hết chỗ → xếp hàng nặng.
        Không bắt đầu được → giữ tin trên đĩa + báo rõ (không bỏ im lặng)."""
        loi, xep = None, False
        with self.khoa:
            if vid in self.chay:
                self.cho_viec[vid] = list(con) + (self.cho_viec.get(vid) or [])
            else:
                job = con[0]
                self.cho_viec[vid] = list(con[1:])
                if job["nang"] and not self._con_cho_nang():
                    self.cho_nang.append(job)
                    xep = True
                else:
                    try:
                        self._bat(job)
                    except Exception as e:
                        self.cho_viec[vid] = list(con)
                        loi = e
                if not self.cho_viec.get(vid):
                    self.cho_viec.pop(vid, None)
        if xep:                                  # lời đang xếp hàng nặng → đĩa (cho_chu) trước, như gui()
            luu = {"chu": job["chu"], "nang": True, "luc": job.get("luc") or time.time()}
            self._sua(vid, lambda x: x.__setitem__("cho_chu", luu))
        self._luu_cho_tiep(vid)
        if xep:
            self._tin(vid, "he_thong", f"Máy đang dựng {self._so_nang()} video (tối đa {self.tai.toi_da_nang()} cùng lúc với máy này)"
                                       " — yêu cầu mới của việc này tự chạy khi có chỗ trống.")
        if loi is not None:
            _log(f"không chạy lại được việc {vid}:\n" + "".join(traceback.format_exception(type(loi), loi, loi.__traceback__)))
            self._tin(vid, "loi", f"Studio chưa bắt đầu được yêu cầu bạn vừa gửi ({type(loi).__name__}: {loi}) — yêu cầu vẫn được lưu: "
                                  "gửi “tiếp tục” hoặc tắt rồi mở lại Studio để tự chạy.", _bao=("viec_loi", "dong_co.chay_lai"))

    def _lam(self, vid, chu, st, im_loi_tam=False, _da_thu_phien_moi=False):
        """Chạy MỘT lượt Claude. Trả True nếu gặp lỗi đăng nhập tạm thời (nên thử lại). Kết quả lượt ghi vào st:
        loai_loi (LOI_TAM_THOI | 'loi_khoi_chay' | 'ban_quyen' | None), loi_tho, chay_that (đã mở phiên), luot_ok, dung_giua, loi_khac,
        cham_tran, het_luot_den, so_cong_cu. 1.2.23 (T1-16): KHÔNG xoá bi_dung; kiểm bi_dung ngay trước khi mở tiến trình."""
        chu_goc = chu
        thu_phien_moi = False
        st.pop("loi_mang_cho", None)
        st.update(loai_loi=None, loi_tho="", chay_that=False, luot_ok=False, so_cong_cu=0, loi_khac=False, cho_may_nang=False, dang_mo=False,
                  dung_giua=False, loi_cuoi_ai="")
        st.pop("dau_may_ban", None)
        st.pop("dau_dang_mo", None)
        st.pop("so_do_cuoi", None)
        if st["bi_dung"]:
            return False
        v = D.doc_viec(vid)
        # 1.2.24 (B3): lượt PHIÊN RIÊNG của luồng một lần (sửa lỗi máy / nhìn lại) — phiên Claude mới, ngữ cảnh gọn (lời tự đủ), KHÔNG
        # resume phiên chính (ngữ cảnh ~180 nghìn token mỗi lần gọi) và KHÔNG ghi đè `phien` của việc (người dùng nhắn sửa về sau vẫn
        # resume đúng phiên chính có đủ hồ sơ)
        rieng = bool(st.get("phien_rieng"))
        v4 = bool(st.get("v4"))
        dd = _ddk.la_viec(v) and not v4
        phien = st.get("phien_ep") if v4 else (None if rieng else v.get("phien"))
        if (not v4 and not dd and not phien and not st.get("vai_trung_gian") and not v.get("ban_giao") and v.get("loi_goc") and v.get("loi_goc") != chu
                and (v.get("luot") or v.get("dang_lam") is not None)):
            # 1.2.24: lượt của LUỒNG MỘT LẦN (vai_trung_gian) không phải "mất phiên" — lời của nó là hồ sơ video đầy đủ (~45 nghìn ký tự),
            # nhánh tiếp nối dưới cắt còn 2 000 ký tự → AI thiếu từ điển công cụ (đo E2E 18/11: phải tự dò lại 37 bước)
            # 1.2.19 (B1) · 1.2.23 (A-11): mất phiên (Studio tắt/mở lại, phiên hết hạn giữa lúc dựng) → LUÔN ghép LỜI GỐC (có đường dẫn
            # tệp) + thư mục dự án đã có, đánh dấu TIẾP NỐI (bỏ điều kiện lời < 400 ký tự: lời tự làm tiếp dài hơn → phiên mới mất yêu cầu)
            du_an = _du_an_cua(vid)
            chu = (v["loi_goc"] + "\n\n[STUDIO] TIẾP NỐI — phiên Claude trước đã mất (Studio khởi động lại hoặc phiên hết hạn); yêu cầu GỐC ở trên. "
                   + ("Thư mục dự án đã có: " + "; ".join(f"`{d}`" for d in du_an) + ". " if du_an else "")
                   + "Mở phiếu / thư mục dự án của việc này để xem đã làm tới đâu rồi làm tiếp — KHÔNG làm lại phần đã xong. "
                   "Tin mới nhất: “" + chu.strip()[:2000] + "”")
        if v4 and not phien:                      # 1.3.0: lời dặn ngắn + BỘ NÃO KÊNH (máy nạp, không cắt) + tin người dùng
            c = D.doc_json(os.path.join(D.CN, v["ho_so"], "cau-hinh.json"), {})
            chu = (_dao_dien.loi_dau(v["ho_so"], (c.get("kenh") or {}).get("ten") or v["ho_so"]) + "\n---\n"
                   + (_nao.dau_phien(v["ho_so"], vid) or "") + "\n---\n" + chu)
        elif v4:                                  # nối lại phiên: bộ não đổi / phiên vừa nén / tin mới → máy chèn lại phần cần
            chu = (_nao.nhac_luot(v["ho_so"], vid, chu) or "") + chu
        elif dd:                                  # Đạo diễn kênh: phiên mới → lời dặn riêng (đọc gói dao-dien/ + Bộ não Đạo diễn), không lời dặn dựng
            if not phien:
                chu = _ddk.loi_dau(v) + "\n---\n" + chu
        elif not v4 and not phien and not rieng:
            c = D.doc_json(os.path.join(D.CN, v["ho_so"], "cau-hinh.json"), {})
            kenh = (c.get("kenh") or {}).get("ten") or v["ho_so"]
            if v.get("ban_giao"):                 # 1.2.25: phiên vừa được làm mới (phiên cũ quá dài) → bàn giao do máy dựng, không chép chat
                try:
                    chu = _phien.ban_giao(v, _du_an_cua(vid)) + "\n---\n" + chu
                except Exception as e:
                    _log(f"bàn giao việc {vid} hỏng: {type(e).__name__}: {e}")
            chu = HUONG_DAN_V3.format(ho_so=v["ho_so"], kenh=kenh, skill=D.SKILL.replace("\\", "/"), py=D.py_skill(),
                                      buoc_nhin=BUOC_NHIN_NHANH if v.get("che_do") == "nhanh" else BUOC_NHIN_KY) + "\n---\n" + chu
        exe = self.exe or bac_si.tim_claude()            # 1.2.22: một lần kiểm đăng nhập chập chờn không làm việc đang chạy chết (Popen([None]))
        if not exe:
            st["loai_loi"], st["loi_tho"] = "loi_khoi_chay", "máy không tìm thấy Claude Code (ENOENT)"
            return False
        goc, qua_cmd = _lenh_goc(exe)
        # 1.2.24 (A1): luồng một lần truyền danh sách quyền riêng (công cụ đọc/ghi + Bash CHỈ cho lệnh soi `nhanh khung|mau|mat-na`,
        # `kieu_chu.py`) — lệnh khác bị từ chối (chạy -p không hỏi được), nên AI soi được khung bất kỳ mà không tự chạy tron/giao
        cho_phep = ["Read", "mcp__studio"] if v4 else (st.get("mot_lan_cho_phep") or [st.get("mot_lan_cong_cu") or CONG_CU])
        cam_dd = []
        if dd:
            # Đạo diễn kênh: CÓ thêm tìm kiếm / đọc web (tìm kênh mẫu, tin ngành, khám kênh). 1.4.0 (rà soát C1): quyền DÙNG siết theo mẫu —
            # Bash chỉ đúng script của gói dao-dien/, Write/Edit chỉ Bộ não Đạo diễn của hồ sơ này + thư mục kết quả của việc này, không
            # đọc tệp khoá (cau-hinh.json, thẻ, cai-dat.json). Chế độ -p từ chối mọi thứ ngoài danh sách (đã thử thật Claude Code 2.1.287).
            cho_phep, cam_dd = _ddk.quyen_cong_cu(v["ho_so"], vid)
        lenh = goc + ["-p", "--output-format", "stream-json", "--verbose", "--allowedTools", *cho_phep]
        # 1.3: chỉ nạp đúng công cụ Studio dùng — không nạp MCP/plugin/skill người dùng cài cho việc khác: ngữ cảnh nền mỗi lượt
        # ~43k → ~7k token (đo 19/10), rẻ ~6× mà không mất khả năng nào của Studio
        gon = _co_gon(exe)
        if dd and "--tools" in gon:
            gon[gon.index("--tools") + 1] = _ddk.CONG_CU_DD
        if st.get("mot_lan_cong_cu") and "--tools" in gon:
            # 1.2.24: `--tools` mới là danh sách công cụ AI CÓ (`--allowedTools` chỉ là danh sách khỏi hỏi) — lượt trung gian
            # của luồng một lần phải dùng đúng bộ đọc/ghi, không có Bash (đo 18/11: lượt tư duy vẫn gọi được Bash)
            gon[gon.index("--tools") + 1] = st["mot_lan_cong_cu"]
        if v4:                                         # 1.3.0: chỉ Read + máy chủ công cụ `studio` (MCP) — không Bash, không Write/Edit
            if "--tools" in gon:
                gon[gon.index("--tools") + 1] = "Read"
            if "--mcp-config" in gon:
                gon[gon.index("--mcp-config") + 1] = _dao_dien.tep_mcp(D.py_skill())
            else:
                gon += ["--strict-mcp-config", "--mcp-config", _dao_dien.tep_mcp(D.py_skill())]
        if st.get("loai_luot") == "nen":
            # 1.2.25: lượt NÉN do máy soạn (chỉ "/compact …", không chữ khách) — `--disable-slash-commands` làm /compact báo
            # "isn't available in this environment" (unavailable_headless, đo E2E 21/11) → riêng lượt này bỏ cờ đó
            gon = [x for x in gon if x != "--disable-slash-commands"]
        lenh += gon
        # 1.3: KHOÁ mã máy dựng — AI không được sửa/ghi đè mã + tệp gói (bản khách có chữ ký TEP-GOI: sửa là gói hỏng, Studio tự chặn
        # "bộ cài bị thay đổi"); thư mục nao/ (hồ sơ, góp ý, công thức học) vẫn ghi được. Quy tắc tính từ cwd = thư mục app.
        # 1.2.23 (A-12): chặn CẢ Write (bản cũ chỉ chặn Edit cho v2/studio/scripts → Write ghi đè được cả tệp).
        lenh += ["--disallowedTools", "Skill"] + [f"{cc}({p})" for p in KHOA_GHI for cc in ("Edit", "Write")]
        # 1.2.25: lời dặn cấm đọc mã app nhưng khách HC: AI đọc mã .py của app 45 lần (mò cách vòng qua lỗi) → chặn hẳn Read mã
        lenh += [f"Read({p})" for p in KHOA_DOC]
        lenh += cam_dd                                 # 1.4.0 (C1): tệp khoá việc Đạo diễn không được đọc / ghi
        if v4:                                         # bản Claude Code không có `--tools` → chặn hẳn công cụ ngoài bộ 1.3
            lenh += [c for c in CONG_CU.split(",") if c != "Read"]
        elif st.get("mot_lan_cong_cu"):                 # 1.2.24: bản Claude Code không có `--tools` → vẫn chặn được công cụ ngoài bộ một lần
            lenh += [c for c in CONG_CU.split(",") if c not in st["mot_lan_cong_cu"].split(",")]
        cd = D.cai_dat()
        # 1.2.19 (F3): ⚡Làm nhanh mặc định Sonnet (rẻ ~5×, đủ cho dựng nhanh); vẫn đè được bằng cài đặt model_nhanh
        mdl = (cd.get("model_nhanh") or "sonnet") if v.get("che_do") == "nhanh" else cd.get("model")
        if st.get("model_rieng"):                     # 1.2.25: lượt phụ (sửa lỗi máy chặn, phiên riêng) — mô hình rẻ (cài đặt model_phu)
            mdl = st["model_rieng"]
        if mdl:
            lenh += ["--model", mdl]                  # khoá model — không để Claude Code tự chọn
        if cd.get("effort"):
            lenh += ["--effort", cd["effort"]]
        lenh += _co_tran(exe, cd)                     # 1.2.19 (F1) · 1.2.23 (T1-03): trần bước mỗi lượt
        if phien:
            lenh += ["--resume", phien]
        # 1.2.25: ghi nhớ tự động của Claude Code TÁCH THEO KÊNH (trước: một MEMORY.md chung cho mọi kênh, nạp vào mọi phiên)
        if v4:                                         # 1.3.0: Studio đọc được ảnh dự án + tệp tải lên bằng Read
            for d_ in (_goc_du_an(), D.TAI_LEN):
                if d_ and os.path.isdir(d_) and not (qua_cmd and KY_TU_CMD.search(d_)):
                    lenh += ["--add-dir", d_]
        # 1.4.0 (rà soát N6): việc Đạo diễn KHÔNG dùng ghi nhớ tự động của kênh (nao/ca-nhan/<hs>/ghi-nho-ai/ — luồng dựng nạp lại) —
        # Đạo diễn nhớ qua Bộ não Đạo diễn của nó; ghi nhớ tự động tắt hẳn bằng biến môi trường bên dưới
        if not v4 and not dd and not _phien.tat_ghi_nho() and not (qua_cmd and KY_TU_CMD.search(D.DATA)):
            tep_cd = _phien.tep_cai_dat(v.get("ho_so"))
            if tep_cd:
                lenh += ["--settings", tep_cd]
        bo_dir = []
        for d in (v.get("thu_muc_doc") or [])[-30:]:     # 1.2.11: thư mục tư liệu / thư mục người dùng kết nối → Claude đọc được
            if os.path.isdir(d):
                if qua_cmd and KY_TU_CMD.search(d):        # 1.2.23 (A-13): qua cmd.exe, ký tự & % ^ … thành lệnh → không truyền
                    bo_dir.append(d)
                    continue
                lenh += ["--add-dir", d]
        if bo_dir and not st.get("da_bao_dir"):
            st["da_bao_dir"] = True
            self._tin(vid, "he_thong", "Claude Code trên máy là bản npm (claude.cmd) nên Studio không mở được thư mục có ký tự & % ^ | < > ! cho Claude: "
                                       + "; ".join(bo_dir[:5]) + " — đổi tên thư mục, hoặc cài Claude Code bản chính thức (bảng Máy → “Tự sửa tất cả”).")
        bac_si.them_path()          # ffmpeg / uv mới cài bằng winget chưa có trong PATH của tiến trình này
        env = D.env_con(STUDIO_VIEC=vid, HO_SO=v["ho_so"], QUY_TRINH_PHIEU=D.p_phieu(vid), QUY_TRINH_PHIEU2=D.p_phieu2(vid),
                        DISABLE_AUTOUPDATER="1")            # 1.2.19 (F4): Claude Code không tự cập nhật giữa lượt · 1.2.21: STUDIO_CPU_ONLY theo tang_toc
        if v.get("che_do") == "nhanh":                      # 1.3: CHẾ ĐỘ LÀM NHANH — mọi lệnh st.py của việc này đi đường nhanh
            env.update(STUDIO_CHE_DO="nhanh", STUDIO_NHANH="1")
        # 1.2.25 (khách HC: 41 % token là lượt «tác vụ nền xong» đánh thức AI mang cả ngữ cảnh) → không cho Bash chạy nền; bước máy nặng
        # đã tự chạy nền ở cau_noi.py + [CHỜ MÁY]. Claude Code tự nén ở ~200 nghìn thay vì ~967 nghìn (mô hình cửa sổ 1 triệu).
        env.update(CLAUDE_CODE_DISABLE_BACKGROUND_TASKS="1", CLAUDE_CODE_AUTO_COMPACT_WINDOW=_phien.CUA_SO_NEN)
        if _phien.tat_ghi_nho() or dd:                   # 1.4.0 (N6): Đạo diễn không bật ghi nhớ tự động
            env["CLAUDE_CODE_DISABLE_AUTO_MEMORY"] = "1"
        if cd.get("cong_ai") == "api_key" and cd.get("khoa_api"):   # 1.3.0 CỔNG AI: khoá API của khách (tính tiền theo API, không dùng gói)
            env["ANTHROPIC_API_KEY"] = cd["khoa_api"]
        else:
            env.pop("ANTHROPIC_API_KEY", None)
        if v4:                                         # 1.3.0: gu kênh ở SỔ KÊNH, không ở ghi nhớ riêng của Claude; bước máy dài trong công cụ
            env["STUDIO_PHIEN_SOAT"] = "1" if cd.get("phien_soat", False) else "0"     # 1.3.0 (C4.4)
            env.update(STUDIO_V4="1", CLAUDE_CODE_DISABLE_AUTO_MEMORY="1", MCP_TOOL_TIMEOUT=_dao_dien.MCP_TOOL_TIMEOUT_MS,
                       CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT=_dao_dien.MCP_TOOL_TIMEOUT_MS,
                       CLAUDE_CODE_AUTO_COMPACT_WINDOW="150000", STUDIO_DU_AN=str(_goc_du_an() or ""))
        with self.khoa:                                     # cùng khoá với dung(): Dừng không thể lọt giữa lúc kiểm và lúc mở
            if st["bi_dung"]:
                return False
            st["bat_dau"] = time.time()
            try:
                st["proc"] = subprocess.Popen(lenh, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                              cwd=D.SKILL, env=env, creationflags=D.KHONG_CUA_SO,
                                              **({} if D.WIN else {"start_new_session": True}))   # 1.2.13: nhóm riêng → Dừng giết được cả cây
                _nao.DANG_CHAY.add(vid)               # thủ thư nền không phân loại tin của việc đang có lượt AI
            except OSError as e:                            # 1.2.23 (T1-01): claude.exe đang bị thay / thiếu quyền → thử lại lùi dần
                st["loai_loi"], st["loi_tho"] = "loi_khoi_chay", f"{type(e).__name__}: {e}"
                _LENH_GOC.pop(exe, None)
                return False
        try:
            st["proc"].stdin.write(chu.encode("utf-8"))
            st["proc"].stdin.close()
        except OSError as e:
            _log(f"gửi lời cho Claude (việc {vid}) hỏng: {type(e).__name__}: {e}")
        loi_cuoi, co_kq, tam = [], False, False
        loi_kq, loi_tong_hop = [], []
        st["hoat_dong"] = time.time()
        # 1.2.25: SỐ ĐO TOKEN của lượt — cộng `usage` mỗi lần gọi mô hình (một lần gọi ra nhiều bản ghi assistant cùng id → tính một lần)
        so_do = {"token": 0, "doc_dem": 0, "ghi_dem": 0, "vao": 0, "ra": 0, "so_goi": 0, "ngu_canh_max": 0, "ngu_canh_cuoi": 0,
                 "loai": st.get("loai_luot") or ("phu" if rieng else "mot_lan" if st.get("vai_trung_gian") else "chinh"),
                 "phien_moi": not phien, "phien_rieng": rieng}
        da_tinh = {}

        def _doc_stderr():                               # 1.2.19 (F6): stderr của Claude Code lưu lại để chẩn đoán
            du = st["proc"].stderr.read().decode("utf-8", "replace")
            loi_cuoi.extend(du.splitlines()[-6:])
            if du.strip():
                try:
                    with open(os.path.join(D.DATA, f"claude-{vid}.log"), "a", encoding="utf-8") as f:
                        f.write(time.strftime("\n===== %Y-%m-%d %H:%M:%S =====\n") + _che_khoa_loi(du[-20000:]))
                except Exception:
                    pass
        t_err = threading.Thread(target=_doc_stderr, daemon=True); t_err.start()
        cho_ghi = []                                     # 1.2.23 (A-14): khối text CHƯA ghi — biết là lời cuối thì luôn là 'claude'

        def _xa(cuoi=False):
            for chu_, cau, lc in cho_ghi:
                if chu_:
                    # câu tự nhủ bằng tiếng Anh khi gỡ lỗi công cụ → nhóm thao tác; lời CUỐI của lượt luôn là câu trả lời cho người dùng
                    vai_ = "claude" if (cuoi or CHU_VIET.search(chu_) or len(chu_) > 300) else "cong_cu"
                    if st.get("vai_trung_gian") or CHO_MAY_RE.search(chu_):   # 1.2.24: lượt giữa luồng một lần / lượt dừng để chờ máy
                        vai_ = "cong_cu"
                    self._tin(vid, vai_, chu_)
                if cau:
                    self._tin(vid, "hoi", cau, lua_chon=lc)
            cho_ghi.clear()
        for dong in st["proc"].stdout:
            st["hoat_dong"] = time.time()
            try:
                m = json.loads(dong.decode("utf-8", "replace"))
            except json.JSONDecodeError:
                continue
            if not isinstance(m, dict):
                continue
            t = m.get("type")
            if t == "system" and m.get("subtype") == "compact_boundary" and v4:
                _nao.da_nen(vid)                         # 1.3.0: phiên vừa nén ngữ cảnh → lượt sau máy chèn lại bộ não đầy đủ
            if t == "system" and m.get("subtype") == "init" and m.get("session_id"):
                st["chay_that"] = True
                sid, mdl = m["session_id"], m.get("model")
                if v4:
                    st["phien_ep"] = sid                 # lượt tự làm tiếp trong cùng yêu cầu → resume đúng phiên video này
                    self._sua(vid, lambda x: (x.__setitem__("phien_v4", sid), x.__setitem__("model", mdl)))
                elif rieng:
                    st["phien_rieng_id"] = sid
                else:
                    self._sua(vid, lambda x: (x.__setitem__("phien", sid), x.__setitem__("model", mdl), x.pop("ban_giao", None)))
                if mdl:
                    so_do["model"] = str(mdl)[:60]
                st["cc_ban"] = str(m.get("claude_code_version") or m.get("version") or "")[:20]
            elif t == "assistant":
                if (m.get("message") or {}).get("model") == "<synthetic>":
                    loi_tong_hop.extend(c.get("text", "") for c in (m.get("message") or {}).get("content") or []
                                        if isinstance(c, dict) and c.get("type") == "text")
                    continue          # giữ lỗi tổng hợp nếu result không trả chi tiết
                _cong_so_do(so_do, da_tinh, m.get("message") or {})
                for c in (m.get("message") or {}).get("content") or []:
                    if c.get("type") == "text" and c.get("text", "").strip():
                        _xa()
                        cho_ghi.append(tach_hoi(c["text"].strip()))
                    elif c.get("type") == "tool_use" and c.get("name") == "AskUserQuestion":
                        _xa()
                        for q in ((c.get("input") or {}).get("questions") or [])[:2]:
                            self._tin(vid, "hoi", str(q.get("question") or ""),
                                      lua_chon=[str(o.get("label") or "")[:80] for o in (q.get("options") or [])][:4])
                    elif c.get("type") == "tool_use":
                        _xa()
                        st["so_cong_cu"] = st.get("so_cong_cu", 0) + 1
                        tt = _tom_tat(c.get("name"), c.get("input"))
                        if tt:
                            self._tin(vid, "cong_cu", tt)
            elif t == "user":
                # 1.2.23 (T1-12): máy dựng chặn vì bản quyền ("⛔ DỪNG — het-han: …") → không phải lỗi máy, chờ gia hạn rồi làm tiếp
                for c in (m.get("message") or {}).get("content") or []:
                    if isinstance(c, dict) and c.get("type") == "tool_result":
                        nd = c.get("content")
                        s_ = nd if isinstance(nd, str) else " ".join(str(x.get("text", "")) for x in nd if isinstance(x, dict)) if isinstance(nd, list) else ""
                        if DUNG_BAN_QUYEN.search(s_):
                            st["dung_ban_quyen"] = True
                        cc_ = so_do.setdefault("cong_cu", {})       # 1.2.25: đếm máy chặn / bước còn chạy (số đo, không gửi nội dung)
                        if "VẪN ĐANG CHẠY" in s_:
                            cc_["van_chay"] = cc_.get("van_chay", 0) + 1
                        if re.search(r"[A-ZỌ]+: DỪNG", s_):
                            cc_["may_chan"] = cc_.get("may_chan", 0) + 1
                        if c.get("is_error"):
                            cc_["lenh_loi"] = cc_.get("lenh_loi", 0) + 1
                        if CHO_MAY_NANG.search(s_):         # T2-05: nhớ DẤU TIẾN ĐỘ lúc thấy — sau đó có tiến độ thì không còn là đang chờ
                            st["dau_may_ban"] = _dau_tien_do(vid)
                        if DANG_MO.search(unicodedata.normalize("NFC", s_)):   # T3-10: thành phẩm cũ đang được mở → chờ người dùng đóng
                            st["dau_dang_mo"] = _dau_tien_do(vid)
            elif t == "result":
                co_kq = True
                st["loi_cuoi_ai"] = str(m.get("result") or "")          # 1.2.24: luồng một lần đọc nhãn [GIAO]/[SỬA] ở lời cuối
                try:
                    sd_ = _chot_so_do(so_do, da_tinh, m.get("usage"))
                    if st.get("loai_luot") == "nen" and not sd_.get("token"):
                        # 1.2.25: /compact báo usage 0 → ước tính từ preTokens của mốc nén (không thì số đo báo thiếu chi phí nén)
                        sd_.update(_phien.so_do_nen(m.get("session_id") or phien, st.get("bat_dau") or 0))
                    st["so_do_cuoi"] = D.ghi_luot(vid, m, sd_)
                except Exception as e:
                    _log(f"ghi lượt việc {vid} hỏng: {e}")
                _xa(cuoi=True)
                if m.get("subtype") == "error_max_turns":   # 1.2.23 (T1-03): chạm trần bước → tự làm tiếp (đếm vào TU_LAM_TIEP_TOI_DA)
                    st["cham_tran"] = True
                    if st.get("dd"):                        # 1.4.0: Đạo diễn không tự nhắc làm tiếp (_con_do) → nói đúng việc người dùng cần làm
                        self._tin(vid, "he_thong", "Đạo diễn đã dùng hết số bước cho một lượt trả lời nên dừng ở đây (phần đã trả lời vẫn giữ). "
                                                   "Gõ «tiếp tục» để Đạo diễn làm nốt.")
                    else:
                        self._tin(vid, "he_thong", "Lượt này chạm trần số bước công cụ — Studio tự cho Claude làm tiếp (phần đã làm vẫn giữ).")
                    continue
                if m.get("is_error"):
                    loi_kq.append(m)
                else:
                    st["luot_ok"] = True
            elif t == "error":
                loi_kq.append(m)
        ma = st["proc"].wait()
        try:
            t_err.join(5)
        except Exception:
            pass
        _xa()
        # lượt kết thúc bằng một câu hỏi thường (không theo mẫu) → vẫn báo Studio là Claude đang chờ trả lời
        try:
            cuoi = next((t for t in reversed(D.doc_viec(vid)["tin"]) if t["vai"] in ("claude", "hoi", "nguoi_dung", "video")), None)
            if cuoi and cuoi["vai"] == "claude" and cuoi["noi_dung"].rstrip().endswith("?"):
                self._sua(vid, lambda x: x.__setitem__("cho_tra_loi", True))
        except Exception:
            pass
        self._sua(vid, lambda x: x["luot"][-1].__setitem__("ma", ma) if x.get("luot") else None)   # 1.2.19 (F6): mã thoát vào lượt gần nhất
        # Đợi stderr trước khi phân loại: lỗi resume thường không nằm trong result.
        bi_ngat = any(st.get(k) for k in ("bi_ngat_canh", "bi_ngat_tien_do", "vuot_tran_ai"))
        if not st["bi_dung"] and not bi_ngat and (loi_kq or (ma and not co_kq)):
            kq = _loi_claude({"errors": loi_kq}, loi_tong_hop + loi_cuoi)
            if phien and _mat_phien_claude(kq):
                if v4:
                    st.pop("phien_ep", None)
                    self._sua(vid, lambda x: x.__setitem__("phien_v4", None))
                else:
                    self._sua(vid, lambda x: x.__setitem__("phien", None))
                if not _da_thu_phien_moi:
                    thu_phien_moi = True
                    self._tin(vid, "he_thong", "Phiên Claude cũ không còn ở thư mục này — Studio mở phiên mới và gửi lại yêu cầu vừa rồi một lần.")
            if not thu_phien_moi:
                if im_loi_tam and LOI_TAM_DANG_NHAP.search(kq):
                    tam = True
                else:
                    loai = phan_loai_loi(kq)
                    if loai:
                        st["loai_loi"], st["loi_tho"] = loai, kq
                        if loai == "loi_mang" and "HTTP 522" in kq:
                            st["loi_mang_cho"] = 120
                        if loai == "het_luot":
                            st["het_luot_den"] = gio_mo_lai(kq)
                    elif loi_kq:
                        self._tin(vid, "loi", kq, _bao=("claude", "dong_co.ket_qua_loi"))
                        st["loi_khac"], st["loi_tho"] = True, kq[-300:]
                    elif not st.get("chay_that"):
                        st["loai_loi"], st["loi_tho"] = "loi_khoi_chay", kq[-400:]
                    else:
                        st["dung_giua"], st["loi_tho"] = True, kq[-300:]
                        _bao_may_chu("claude", f"Claude Code thoát mã {ma} giữa lượt: " + kq[-1500:], vid,
                                     buoc="dong_co.thoat_giua_luot")
        if st.pop("dung_ban_quyen", False) and not st.get("loai_loi"):
            st["loai_loi"] = "ban_quyen"
        if st.get("chay_that"):                    # 1.2.25: số đo lượt (kể cả lượt chết giữa chừng không có result) → hàng chờ số đo
            luot_ = st.pop("so_do_cuoi", None) or dict(_chot_so_do(so_do, da_tinh), luc=time.time(), loi=True,
                                                         giay=round(time.time() - (st.get("bat_dau") or time.time()), 1))
            _gui_so_do(vid, v, luot_, ma=ma, loai_loi=st.get("loai_loi") or ("dung_giua" if st.get("dung_giua") else
                                                                               "loi_khac" if st.get("loi_khac") else ""),
                       cc=st.get("cc_ban") or "", luong="v4" if st.get("v4") else "nen" if st.get("loai_luot") == "nen" else
                       "mot_lan" if st.get("vai_trung_gian") else "nhieu_luot",
                       cong_cu=dict(so_do.get("cong_cu") or {}), phien_rieng=bool(so_do.get("phien_rieng")))  # ghi_luot chỉ giữ trường tổng → nhóm lệnh đưa riêng
        if not st["bi_dung"]:
            # 1.2.23 (T2-05): bước máy vừa dừng vì CHỜ LƯỢT MÁY NẶNG (may_nang.MayBan loai="cho") mà sau đó không có tiến độ →
            # lượt này KHÔNG hỏng: _chay_viec tự chờ rồi cho chạy lại, không đếm vào TU_LAM_TIEP_TOI_DA
            dau_mb = st.pop("dau_may_ban", None)
            st["cho_may_nang"] = bool(_buoc_cho_may_nang(vid, st.get("bat_dau") or 0)
                                      or (dau_mb is not None and _dau_tien_do(vid) == dau_mb))
            # 1.2.23 (T3-10, đợt 2): bước nối dừng vì thành phẩm cũ ĐANG ĐƯỢC MỞ mà sau đó không có tiến độ → _chay_viec CHỜ người dùng
            # đóng video (không tự làm tiếp: chạy lại khi video còn mở chỉ hỏng tiếp + đẻ thêm bản dự phòng cỡ cả video)
            dau_dm = st.pop("dau_dang_mo", None)
            st["dang_mo"] = bool(_buoc_dang_mo(vid, st.get("bat_dau") or 0)
                                 or (dau_dm is not None and _dau_tien_do(vid) == dau_dm))
        _nao.DANG_CHAY.discard(vid)
        if v4 and st.get("chay_that"):                 # 1.3.0: còn tin của việc này chưa phân loại → thủ thư nền (ngữ cảnh sạch)
            _nao.sau_luot(v.get("ho_so"), vid)
        if thu_phien_moi and not st["bi_dung"]:
            return self._lam(vid, chu_goc, st, im_loi_tam=im_loi_tam, _da_thu_phien_moi=True)
        return tam
