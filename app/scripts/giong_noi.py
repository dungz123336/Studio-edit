#!/usr/bin/env python3
# © 2026 Studio dựng video. STUDIO-DUNG-VIDEO · BAN QUYEN.
# Phần mềm có bản quyền. CẤM sao chép, sửa đổi, dịch ngược, phân phối lại dưới mọi hình thức.
# Mọi hành vi dùng/chia sẻ trái phép đều bị truy vết theo mã bản quyền gắn trong bản giao.
"""GIỌNG NÓI AI — gọi dịch vụ TTS/nhân bản giọng của aizening.com.

Mỗi người dùng nhập KHOÁ riêng (lưu ở STUDIO_DATA/giong-noi.json). Không nhúng khoá của ai vào gói.

    python giong_noi.py trang-thai             # còn khoá chưa + còn bao nhiêu lượt
    python giong_noi.py voices                 # danh sách giọng mẫu (JSON)
    python giong_noi.py tao "lời đọc" --voice 0 --ra out.mp3
    python giong_noi.py clone "lời đọc" --mau mau.mp3 --ra out.mp3
    python giong_noi.py luu-khoa               # đọc khoá từ bàn phím (stdin) rồi lưu
    python giong_noi.py clone --tep-loi loi.txt --mau mau.mp3   # 1.2.23: lời đọc lấy từ tệp UTF-8 (AI dùng đường này)
    python giong_noi.py tai <mã việc> [--ra out.mp3]            # 1.2.23: lấy về giọng của một việc đã gửi (không trừ lượt mới)
    python giong_noi.py lay --job <mã việc> [--ra out.mp3]     # A-07: như `tai` — mã việc lấy từ "ma_viec" trong JSON lỗi
    python giong_noi.py viec-cho               # 1.2.23: các việc đã gửi/đã trừ lượt mà chưa lấy về (JSON)

Lời dài hơn GIOI_HAN ký tự tự chia theo câu, mỗi đoạn một lượt, rồi ghép thành một tệp.
Bỏ --ra → lưu vào <STUDIO_DATA>/giong/ (cùng chỗ hộp Giọng nói AI lưu).

Khoá lấy theo thứ tự: --khoa > biến môi trường GIONG_KHOA > tệp giong-noi.json.

1.2.23 — KHÔNG TRỪ LƯỢT OAN (C-13, C-14, T2-08):
- Mỗi đoạn lời có một BẢN GHI VIỆC ở STUDIO_DATA/giong-viec/<khoá việc>.json (khoá việc = băm khoá API + loại + giọng/mẫu + lời),
  ghi TRƯỚC khi gửi (mã yêu cầu, gửi kèm header Idempotency-Key) và ghi mã việc ngay khi máy chủ trả. Chạy lại ĐÚNG lời + giọng:
  đoạn đã có mã việc chỉ hỏi /jobs/<mã>, đoạn đã tải về dùng luôn — không POST mới, không trừ lượt lần hai. Ghép xong mới xoá bản ghi.
- Hai lượt cùng lời + giọng chạy cùng lúc → lượt sau dừng ngay (khoá tệp), không gửi lần hai.
- Lỗi in MỘT dòng JSON: {"ok": false, "loi", "loai", "ma_http", "mo_lai", "mo_lai_luc", "ma_viec"} — loai: het_luot | khoa_sai | ban |
  mang | cho | viec_hong | dang_chay | dau_vao | loi_may (T2-09). Hết lượt thì báo giờ mở lại nếu máy chủ cho biết; trước khi gửi
  đoạn mới, hỏi /quota: không đủ lượt thì dừng, chưa gửi gì.
- Mẫu giọng (C-16): phải có luồng âm thanh, dài ≥ MAU_TOI_THIEU_GIAY giây, không im lặng; không đọc được thì báo, không gửi.
"""
import hashlib
import json
import os
import re
import sys
import time
import traceback
import urllib.error
import urllib.request
import uuid

BASE = os.environ.get("GIONG_BASE", "https://aizening.com/api/v1/voice").rstrip("/")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0.0.0 Safari/537.36"
POST_TOI_DA = 60            # giây chờ máy chủ nhận lời (T2-08: 30 s cũ hết giờ khi máy chủ đã tạo việc + trừ lượt)
TAI_TOI_DA = 240            # giây tổng cho việc tải mp3 một đoạn (mọi lần thử)
MAU_TOI_THIEU_GIAY = 5.0    # mẫu giọng ngắn hơn → dịch vụ không nhân bản được (giới hạn kỹ thuật, giả định — sửa theo tài liệu dịch vụ)
MAU_IM_LANG_DB = -60.0      # đỉnh âm lượng mẫu ≤ mức này = không có tiếng nói (đo vật lý)


def _data():
    return os.environ.get("STUDIO_DATA") or os.path.join(os.path.expanduser("~"), ".studio-edit-video")


def _tep_khoa():
    return os.path.join(_data(), "giong-noi.json")


def doc_khoa():
    try:
        return (json.load(open(_tep_khoa(), encoding="utf-8")).get("khoa") or "").strip()
    except Exception:
        return ""


def luu_khoa(khoa):
    os.makedirs(_data(), exist_ok=True)
    p = _tep_khoa()
    tam = p + f".{os.getpid()}.tmp"
    with open(tam, "w", encoding="utf-8") as f:
        json.dump({"khoa": khoa.strip()}, f)
    os.replace(tam, p)
    if os.name != "nt":                                   # 1.2.21: khoá API chỉ chủ tệp đọc được (Mac/Linux; Windows bỏ qua — ACL riêng)
        try:
            os.chmod(p, 0o600)
        except OSError:
            pass


def khoa_hien(cli=None):
    return (cli or os.environ.get("GIONG_KHOA") or doc_khoa() or "").strip()


def _nhat_ky(chu):
    """một dòng vào STUDIO_DATA/giong-noi.log (KHÔNG in stderr: server đọc dòng cuối của stdout+stderr làm kết quả JSON)"""
    try:
        os.makedirs(_data(), exist_ok=True)
        with open(os.path.join(_data(), "giong-noi.log"), "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + chu.rstrip() + "\n")
    except OSError:
        pass


# ---------------------------------------------------------------- lỗi có phân loại (T2-09)
# T2-09 vòng 2: chỉ chữ HẠN MỨC thật (không còn "limit"/"exceed" chung chung — "Rate limit exceeded" là giới hạn tốc độ tạm thời)
_CHU_HET_LUOT = re.compile(r"quota|credit|lượt|het.?luot|insufficient|balance|daily|per[ _]day|/day|hôm nay|out of", re.I)
_CHU_TOC_DO = re.compile(r"rate.?limit|too many requests|slow down|retry in|try again in|per[ _](second|minute|min)\b|thử lại sau", re.I)
CHO_NGAN = 900                                          # giây: máy chủ bảo thử lại trong ≤ 15 phút → bận tạm thời, không phải hết lượt ngày


def _phan_loai(ma, tin, cho=None):
    """`cho` = số giây tới lúc máy chủ cho dùng lại (Retry-After / reset_at), None nếu máy chủ không nói.
    429: Retry-After ngắn hoặc chữ giới hạn tốc độ → 'ban' (thử lại sau ít phút); chữ hạn mức (quota/credit/daily…) hoặc giờ mở lại
    xa → 'het_luot'; không rõ → 'ban'."""
    if ma in (401, 403):
        return "khoa_sai"
    if ma == 402:
        return "het_luot"
    if ma == 429:
        han_muc, toc_do = bool(_CHU_HET_LUOT.search(tin or "")), bool(_CHU_TOC_DO.search(tin or ""))
        if cho is not None and cho <= CHO_NGAN:
            return "ban"
        if toc_do and not han_muc:
            return "ban"
        if han_muc or cho is not None:
            return "het_luot"
        return "ban"
    if ma is not None and (int(ma) >= 500 or int(ma) in (408, 409, 425)):
        return "ban"                                       # T2-08: 408/409 (cùng mã chống trùng đang xử lý)/425 = bận tạm, thử lại — không phải đầu vào sai
    if ma is not None:
        return "dau_vao"                                   # 400/404/413/422: máy chủ từ chối yêu cầu
    return "ban"


def _gio(ts):
    try:
        return time.strftime("%H:%M %d/%m", time.localtime(float(ts)))
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def _doc_moc(v):
    """giá trị giờ mở lại của máy chủ (epoch giây/ms, số giây nữa, ISO 8601, HTTP-date) → epoch giây, hoặc None"""
    if v is None or v == "":
        return None
    try:
        x = float(v)
        if x > 1e12:
            return x / 1000.0
        if x > 1e9:
            return x
        if x >= 0:
            return time.time() + x                        # Retry-After: số giây nữa
    except (TypeError, ValueError):
        pass
    s = str(v).strip()
    try:
        from datetime import datetime
        d = datetime.fromisoformat(s.replace("Z", "+00:00"))
        return d.timestamp()
    except ValueError:
        pass
    try:
        from email.utils import parsedate_to_datetime
        return parsedate_to_datetime(s).timestamp()
    except (TypeError, ValueError, IndexError):
        return None


def _tim_moc(j):
    """tìm trường giờ đặt lại lượt trong JSON của máy chủ (tên trường thường gặp, cả trong error/quota)"""
    if not isinstance(j, dict):
        return None
    for d in (j, j.get("error") if isinstance(j.get("error"), dict) else None, j.get("quota") if isinstance(j.get("quota"), dict) else None):
        if not isinstance(d, dict):
            continue
        for k in ("reset_at", "resets_at", "reset_time", "reset", "retry_after", "next_reset"):
            m = _doc_moc(d.get(k))
            if m:
                return m
    return None


class LoiGiong(Exception):
    def __init__(self, tin, ma=None, loai=None, mo_lai=None, jid=None):
        super().__init__(tin)
        self.ma = ma            # mã HTTP (nếu có) — 401/403 = khoá sai; 402/429 hết lượt = het_luot; 5xx/429 = máy chủ bận
        self.loai = loai or _phan_loai(ma, tin)
        self.mo_lai = mo_lai    # epoch giây máy chủ cho dùng lại (Retry-After / reset_at) — None nếu không rõ
        self.jid = jid          # mã việc trên máy chủ (đã trừ lượt) — để lấy lại, không gửi mới

    def json(self):
        return {"ok": False, "loi": str(self), "loai": self.loai, "ma_http": self.ma,
                "mo_lai": _gio(self.mo_lai) if self.mo_lai else None, "mo_lai_luc": int(self.mo_lai) if self.mo_lai else None,
                "ma_viec": self.jid}


def _loi_http(e):
    """HTTPError → LoiGiong có mã, loại, giờ mở lại (Retry-After hoặc trường reset trong thân)"""
    j = None
    try:
        j = json.loads(e.read().decode("utf-8", "replace"))
        tin = (j.get("error") or {}).get("message") if isinstance(j.get("error"), dict) else j.get("error")
        tin = tin or j.get("message") or f"máy chủ trả {e.code}"
    except Exception:
        tin = f"máy chủ trả {e.code}"
    mo = None
    try:
        mo = _doc_moc(e.headers.get("Retry-After")) if e.headers else None
    except Exception:
        mo = None
    mo = _tim_moc(j) or mo
    loai = _phan_loai(e.code, str(tin), cho=(mo - time.time()) if mo else None)
    if loai == "het_luot":
        tin = f"hết lượt giọng nói ({tin})" + (f" — mở lại lúc {_gio(mo)}" if mo else "")
    elif e.code == 429:                                    # giới hạn tốc độ tạm thời — KHÔNG phải hết lượt
        con = int(max(0, mo - time.time())) if mo else None
        tin = (f"máy chủ giọng nói đang giới hạn tốc độ ({tin}) — "
               + (f"thử lại sau {con} giây" if con is not None and con < 120 else f"thử lại lúc {_gio(mo)}" if mo else "thử lại sau ít phút"))
    elif loai == "khoa_sai":
        tin = f"khoá giọng nói không được chấp nhận ({tin}) — kiểm lại khoá trong mục Giọng nói AI"
    return LoiGiong(str(tin), ma=e.code, loai=loai, mo_lai=mo)


def _goi(duong, khoa, method="GET", body=None, raw=False, toi_da=60, them_header=None):
    if not khoa:
        raise LoiGiong("chưa có khoá giọng nói — nhập khoá trong Studio (mục Giọng nói AI)", loai="khoa_sai")
    url = BASE + duong
    headers = {"Authorization": "Bearer " + khoa, "user-agent": UA, "accept": "application/json"}
    headers.update(them_header or {})
    data = None
    if body is not None:
        headers["content-type"] = "application/json"
        data = json.dumps(body).encode()
    rq = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(rq, timeout=toi_da) as r:
            b = r.read()
            return (b if raw else json.loads(b.decode("utf-8", "replace") or "{}"))
    except urllib.error.HTTPError as e:
        raise _loi_http(e)
    except LoiGiong:
        raise
    except Exception as e:
        raise LoiGiong(f"không gọi được máy chủ giọng nói ({type(e).__name__}) — mạng chậm, proxy/tường lửa chặn hoặc máy chủ không trả lời",
                       loai="mang")


def voices(khoa):
    j = _goi("/voices", khoa, toi_da=20)
    ds = j.get("voices") or j.get("data") or (j if isinstance(j, list) else [])
    ra = []
    for v in ds:
        if isinstance(v, dict):
            ra.append({"index": v.get("index", v.get("voice_index", len(ra))),
                       "ten": v.get("name") or v.get("ten") or f"Giọng {len(ra)}",
                       "nghe": v.get("preview") or v.get("sample_url") or v.get("audio_url") or ""})
        else:
            ra.append({"index": len(ra), "ten": str(v), "nghe": ""})
    return ra


def _doc_quota(j):
    con = j.get("remaining")
    if con is None:
        con = (j.get("quota") or {}).get("remaining")
    q = {"con": con, "tong": j.get("limit") or j.get("total") or (j.get("quota") or {}).get("limit")}
    mo = _tim_moc(j)
    if mo:
        q.update(mo_lai=_gio(mo), mo_lai_luc=int(mo))
    return q


def quota(khoa):
    """→ {con, tong[, mo_lai, mo_lai_luc]}; hỏi không được → con/tong None kèm loi, loai, ma_http (T2-09: không nuốt lỗi im lặng)"""
    try:
        return _doc_quota(_goi("/quota", khoa, toi_da=15))
    except LoiGiong as e:
        d = e.json()
        return {"con": None, "tong": None, "loi": d["loi"], "loai": d["loai"], "ma_http": d["ma_http"],
                "mo_lai": d["mo_lai"], "mo_lai_luc": d["mo_lai_luc"]}


def _job_id(j):
    return (j.get("job") or {}).get("id") or j.get("job_id") or j.get("id")


def _cho_xong(khoa, jid, lan=60, text=""):
    """1.2.19: chờ theo độ dài văn bản (≈ 3 s + 1 s / 40 ký tự, tối thiểu 3 phút, tối đa 15 phút); lỗi mạng tạm thời không bỏ cuộc"""
    gioi_han = max(180.0, min(900.0, 120.0 + len(text or "") / 40.0 * 3.0)) if text else lan * 3.0
    t0, loi_lien = time.time(), 0
    while time.time() - t0 < gioi_han:
        time.sleep(3)
        try:
            j = _goi(f"/jobs/{jid}", khoa, toi_da=20)
            loi_lien = 0
        except LoiGiong as e:
            if e.loai in ("khoa_sai",) or e.ma in (404, 410):
                e.jid = jid
                if e.ma in (404, 410):
                    e.loai = "viec_hong"
                raise
            loi_lien += 1
            if loi_lien >= 5:
                e.jid = jid
                raise
            continue
        job = j.get("job") or j
        st = job.get("status", "")
        if st == "done":
            return job.get("audio_url") or ""
        if st in ("failed", "expired"):
            raise LoiGiong(f"máy chủ báo việc {jid} {st}: {job.get('error') or ''}".rstrip(": "), loai="viec_hong", jid=jid)
    raise LoiGiong(f"máy chủ giọng nói đang chậm (chưa xong sau {int(gioi_han // 60)} phút, mã việc {jid}) — lượt đã trừ KHÔNG mất: "
                   f"tạo lại đúng lời + giọng này, Studio sẽ lấy lại việc cũ thay vì gửi mới (hoặc chạy `giong_noi.py tai {jid}`)",
                   loai="cho", jid=jid)


def _ffmpeg():
    """1.2.21: tìm ffmpeg theo thứ tự FFMPEG_EXE → PATH → thư mục ffmpeg của Studio (có/không đuôi .exe) → Homebrew (Mac) → /usr/local"""
    import shutil
    dl = _data()
    for c in (os.environ.get("FFMPEG_EXE"), shutil.which("ffmpeg"),
              os.path.join(dl, "ffmpeg", "ffmpeg.exe"), os.path.join(dl, "ffmpeg", "ffmpeg"),
              os.path.join(os.path.expanduser("~"), ".studio-edit-video", "ffmpeg", "ffmpeg.exe"),
              os.path.join(os.path.expanduser("~"), ".studio-edit-video", "ffmpeg", "ffmpeg"),
              "/opt/homebrew/bin/ffmpeg", "/usr/local/bin/ffmpeg", "/usr/bin/ffmpeg"):
        if c and os.path.isfile(c):
            return c
    try:
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "v3"))
        import chung
        return chung.duong("ffmpeg")
    except Exception:
        return None


_KHONG_CUA_SO = 0x08000000 if os.name == "nt" else 0
_KIEU_AM = {".mp3": "audio/mpeg", ".wav": "audio/wav", ".m4a": "audio/mp4", ".aac": "audio/aac", ".ogg": "audio/ogg", ".flac": "audio/flac"}


def _do_mau(ff, p):
    """đo tệp âm thanh: → (giây giải mã được, đỉnh dB hoặc None)"""
    import subprocess
    r = subprocess.run([ff, "-hide_banner", "-i", p, "-af", "volumedetect", "-f", "null", "-"],
                       capture_output=True, timeout=120, creationflags=_KHONG_CUA_SO)
    err = r.stderr.decode("utf-8", "replace")
    giay = 0.0
    m = re.findall(r"time=(\d+):(\d+):(\d+(?:\.\d+)?)", err)
    if m:
        h, mi, s = m[-1]
        giay = int(h) * 3600 + int(mi) * 60 + float(s)
    else:
        m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", err)
        if m:
            giay = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    m = re.search(r"max_volume:\s*(-?\d+(?:\.\d+)?|-inf)\s*dB", err)
    dinh = None if not m else (-999.0 if m.group(1) == "-inf" else float(m.group(1)))
    return giay, dinh


def _chuan_mau(mau):
    """1.2.19: mẫu giọng (mp3/wav/m4a/video…, tên có dấu, dài) → mp3 mono 44,1 kHz ≤ 60 s tên ASCII trong thư mục tạm.
    1.2.23 (C-16): mẫu không có luồng âm thanh / không đọc được / quá ngắn / im lặng → LoiGiong (loai dau_vao), KHÔNG gửi.
    Không có ffmpeg → chỉ nhận tệp âm thanh theo đuôi (gửi nguyên, nhãn đúng loại). → đường dẫn tệp sẽ gửi"""
    ten = os.path.basename(mau)
    ff = _ffmpeg()
    if not ff:
        if os.path.splitext(mau)[1].lower() not in _KIEU_AM:
            raise LoiGiong(f"máy chưa có ffmpeg để đọc tệp giọng mẫu «{ten}» — chọn tệp .mp3 hoặc .wav có giọng nói rõ 10–60 giây "
                           "(hoặc mở Studio để bác sĩ máy cài ffmpeg)", loai="dau_vao")
        return mau
    import subprocess, tempfile
    r = subprocess.run([ff, "-hide_banner", "-i", mau], capture_output=True, timeout=60, creationflags=_KHONG_CUA_SO)
    thong_tin = r.stderr.decode("utf-8", "replace")
    if not re.search(r"Stream #\S+.*Audio:", thong_tin):
        raise LoiGiong(f"tệp giọng mẫu «{ten}» không có tiếng (không có luồng âm thanh, hoặc tệp hỏng) — chọn tệp có giọng nói rõ 10–60 giây",
                       loai="dau_vao")
    ra = os.path.join(tempfile.gettempdir(), f"studio-giong-mau-{os.getpid()}-{int(time.time() * 1000)}.mp3")
    try:
        r = subprocess.run([ff, "-v", "error", "-y", "-i", mau, "-vn", "-t", "60", "-ac", "1", "-ar", "44100", "-b:a", "128k", "-f", "mp3", ra],
                           capture_output=True, timeout=120, creationflags=_KHONG_CUA_SO)
        if r.returncode != 0 or not os.path.isfile(ra) or os.path.getsize(ra) < 1000:
            dong = (r.stderr.decode("utf-8", "replace").strip().splitlines() or ["không rõ"])[-1][:160]
            raise LoiGiong(f"tệp giọng mẫu «{ten}» không đọc được (ffmpeg: {dong}) — chọn tệp âm thanh khác", loai="dau_vao")
        giay, dinh = _do_mau(ff, ra)
        if giay < MAU_TOI_THIEU_GIAY:
            raise LoiGiong(f"tệp giọng mẫu «{ten}» chỉ có {giay:.1f} giây âm thanh — cần ít nhất {MAU_TOI_THIEU_GIAY:.0f} giây giọng nói rõ "
                           "(nên 10–60 giây)", loai="dau_vao")
        if dinh is not None and dinh <= MAU_IM_LANG_DB:
            raise LoiGiong(f"tệp giọng mẫu «{ten}» gần như im lặng (đỉnh {dinh:.0f} dB) — chọn đoạn có giọng nói rõ", loai="dau_vao")
        return ra
    except BaseException:
        try:
            os.remove(ra)
        except OSError:
            pass
        raise


def _sua_dinh_dang(ra):
    """1.2.19: máy chủ trả WAV đội lốt .mp3 → chuyển thành mp3 thật (có ffmpeg); không có thì giữ nguyên (trình duyệt/ffmpeg vẫn phát được)"""
    try:
        with open(ra, "rb") as f:
            dau = f.read(4)
    except OSError:
        return ra
    if dau != b"RIFF" or not ra.lower().endswith(".mp3"):
        return ra
    ff = _ffmpeg()
    if not ff:
        return ra
    import subprocess
    tam = ra + ".tmp.mp3"
    try:
        r = subprocess.run([ff, "-v", "error", "-y", "-i", ra, "-b:a", "160k", "-f", "mp3", tam], capture_output=True, timeout=120,
                           creationflags=_KHONG_CUA_SO)
        if r.returncode == 0 and os.path.getsize(tam) > 1000:
            os.replace(tam, ra)
        else:
            _nhat_ky(f"không chuyển được WAV→mp3 cho {ra} (ffmpeg mã {r.returncode}) — giữ tệp WAV đội lốt .mp3")
    except Exception as e:
        _nhat_ky(f"không chuyển được WAV→mp3 cho {ra}: {type(e).__name__}: {e}")
        try:
            os.remove(tam)
        except OSError:
            pass
    return ra


def _ghi_nguyen_tu(p, b):
    os.makedirs(os.path.dirname(os.path.abspath(p)), exist_ok=True)
    tam = f"{p}.{os.getpid()}.tmp"
    with open(tam, "wb") as f:
        f.write(b)
    os.replace(tam, p)


def _tai_mp3(khoa, jid, audio_url, ra, han=TAI_TOI_DA):
    """1.2.23 (C-13): tải mp3 của việc `jid` — /jobs/<jid>/audio rồi audio_url, thử lại 3 vòng có lùi trong tổng `han` giây.
    Mọi lỗi → LoiGiong có mã việc (lượt đã trừ không mất: chạy lại cùng lời/giọng hoặc `tai <jid>` lấy lại)."""
    het = time.time() + han
    b, loi_cuoi = None, None
    for lan in range(3):
        con = het - time.time()
        if con <= 3:
            break
        try:
            b = _goi(f"/jobs/{jid}/audio", khoa, raw=True, toi_da=max(5, min(120, con)))
            if b and len(b) >= 1000:
                break
        except LoiGiong as e:
            if e.loai == "khoa_sai":
                e.jid = jid
                raise
            loi_cuoi = f"{e} (/audio)"
        con = het - time.time()
        if audio_url and con > 3:
            try:
                rq = urllib.request.Request(audio_url, headers={"user-agent": UA})
                with urllib.request.urlopen(rq, timeout=max(5, min(120, con))) as r:
                    b = r.read()
                if b and len(b) >= 1000:
                    break
            except urllib.error.HTTPError as e:
                loi_cuoi = f"tải audio_url bị máy chủ trả {e.code}"
            except Exception as e:
                loi_cuoi = f"tải audio_url lỗi {type(e).__name__}"
        if b is not None and len(b) < 1000:
            loi_cuoi = f"máy chủ trả tệp quá nhỏ ({len(b)} byte)"
        b = None
        time.sleep(min(10, 2 * (lan + 1), max(0, het - time.time())))
    if not b:
        raise LoiGiong(f"tải giọng đã tạo không được (mã việc {jid}; {loi_cuoi or 'hết giờ'}) — lượt đã trừ KHÔNG mất: tạo lại đúng lời + giọng "
                       f"này (Studio lấy lại việc cũ, không trừ lượt mới) hoặc chạy `giong_noi.py tai {jid}`", loai="mang", jid=jid)
    _ghi_nguyen_tu(ra, b)
    return _sua_dinh_dang(ra)


GIOI_HAN = 4000          # ký tự mỗi lượt gửi máy chủ — cùng giới hạn hộp Giọng nói AI (server.py /api/giong/tao)


def chia_loi(text, toi_da=GIOI_HAN):
    """1.2.23: lời dài → các đoạn ≤ toi_da ký tự, cắt ở ranh giới câu (câu quá dài thì cắt ở dấu phẩy / khoảng trắng)"""
    text = (text or "").strip()
    if len(text) <= toi_da:
        return [text] if text else []
    ra, cur = [], ""
    for c in re.split(r"(?<=[.!?…])\s+|\n+", text):
        c = c.strip()
        while len(c) > toi_da:
            k = max(c.rfind(",", 0, toi_da), c.rfind(" ", 0, toi_da))
            k = k if k > toi_da // 2 else toi_da - 1
            if cur:
                ra.append(cur)
                cur = ""
            ra.append(c[:k + 1].strip())
            c = c[k + 1:].strip()
        if not c:
            continue
        if cur and len(cur) + 1 + len(c) > toi_da:
            ra.append(cur)
            cur = c
        else:
            cur = (cur + " " + c).strip()
    if cur:
        ra.append(cur)
    return ra


def _ghep(cac, ra):
    """nối các đoạn mp3 theo thứ tự thành một tệp (ffmpeg mã hoá lại; không có ffmpeg thì nối byte — mp3 vẫn phát được)"""
    os.makedirs(os.path.dirname(os.path.abspath(ra)), exist_ok=True)
    ff = _ffmpeg()
    if ff:
        import subprocess
        import tempfile
        fd, ds = tempfile.mkstemp(prefix="studio-giong-ghep-", suffix=".txt")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                for c in cac:
                    f.write("file '" + c.replace("\\", "/").replace("'", "'\\''") + "'\n")
            r = subprocess.run([ff, "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", ds, "-ac", "1", "-b:a", "160k", "-f", "mp3", ra],
                               capture_output=True, timeout=600, creationflags=_KHONG_CUA_SO)
            if r.returncode == 0 and os.path.isfile(ra) and os.path.getsize(ra) > 1000:
                return ra
            _nhat_ky(f"ghép mp3 bằng ffmpeg lỗi (mã {r.returncode}): {r.stderr.decode('utf-8', 'replace')[-300:]} — nối byte thay thế")
        finally:
            try:
                os.remove(ds)
            except OSError:
                pass
    with open(ra, "wb") as o:
        for c in cac:
            with open(c, "rb") as f:
                o.write(f.read())
    return ra


# ---------------------------------------------------------------- bản ghi việc — chống trừ lượt hai lần (C-14, T2-08)


def _thu_muc_viec():
    d = os.path.join(_data(), "giong-viec")
    os.makedirs(d, exist_ok=True)
    return d


def _khoa_viec(khoa, loai, dau, text):
    """cùng khoá API + loại + giọng (hoặc băm mẫu) + lời → cùng khoá việc"""
    nd = json.dumps([hashlib.sha256((khoa or "").encode()).hexdigest()[:16], loai, str(dau), text], ensure_ascii=False)
    return hashlib.sha256(nd.encode("utf-8")).hexdigest()[:32]


def _p_viec(k, duoi=".json"):
    return os.path.join(_thu_muc_viec(), k + duoi)


def _doc_viec(k):
    p = _p_viec(k)
    try:
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
        if isinstance(d, dict):
            return d
        raise ValueError("không phải đối tượng JSON")
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as e:
        try:
            os.replace(p, p + ".hong")
        except OSError:
            pass
        _nhat_ky(f"bản ghi việc giọng {p} hỏng ({type(e).__name__}: {e}) — đã đổi tên .hong, coi như chưa có")
        return None


def _ghi_viec(k, d):
    tam = _p_viec(k, f".{os.getpid()}.tmp")
    with open(tam, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tam, _p_viec(k))


def _xoa_viec(k):
    for duoi in (".json", ".mp3"):
        try:
            os.remove(_p_viec(k, duoi))
        except OSError:
            pass


def _giu_viec(k):
    """khoá tệp không chờ cho một khoá việc (tự nhả khi tiến trình chết) — hai lượt cùng lời + giọng không bao giờ cùng gửi. → tệp khoá"""
    f = open(_p_viec(k, ".lock"), "a+")
    try:
        f.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        f.close()
        raise LoiGiong("lời này đang được tạo ở một lượt khác — đợi lượt đó xong (không gửi lần hai để khỏi trừ lượt hai lần)", loai="dang_chay")
    return f


def _nha_viec(f):
    try:
        f.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(f.fileno(), fcntl.LOCK_UN)
    except OSError:
        pass
    f.close()


def _don_viec_cu(ngay=14):
    """bản ghi việc / mp3 tạm cũ hơn `ngay` ngày (lượt bị bỏ dở từ lâu) → xoá"""
    het = time.time() - ngay * 86400
    try:
        ds = os.listdir(_thu_muc_viec())
    except OSError:
        return
    for t in ds:
        p = os.path.join(_thu_muc_viec(), t)
        try:
            if t.endswith((".json", ".mp3", ".hong", ".tmp", ".lock")) and os.path.getmtime(p) < het:
                os.remove(p)                               # .lock đang bị lượt khác giữ thì Windows không cho xoá → bỏ qua tệp đó
        except OSError:
            continue


def _trang_thai_doan(k):
    """→ 'xong' (đã có mp3) | 'co_viec' (đã có mã việc) | 'treo' (đã POST, có mã yêu cầu, chưa nhận được mã việc — máy chủ có thể
    đã tạo việc + trừ lượt) | 'moi' (chưa gửi bao giờ)"""
    d = _doc_viec(k)
    if not d:
        return "moi"
    if d.get("xong") and os.path.isfile(_p_viec(k, ".mp3")):
        return "xong"
    if d.get("jid"):
        return "co_viec"
    return "treo" if d.get("ma_yeu_cau") else "moi"


def _mot_doan(khoa, text, loai, dau, gui):
    """một đoạn lời → đường dẫn mp3 trong giong-viec/ (đã tải). Có bản ghi thì dùng lại, KHÔNG POST mới."""
    k = _khoa_viec(khoa, loai, dau, text)
    f_khoa = _giu_viec(k)
    try:
        return _mot_doan_giu(khoa, text, loai, k, gui)
    finally:
        _nha_viec(f_khoa)


# T2-08 (vòng 3): mã HTTP mà máy chủ CHẮC CHẮN chưa tạo việc (từ chối ở cửa: khoá sai, hết lượt, đầu vào sai, giới hạn tốc độ) → bỏ bản
# ghi việc. Mọi mã khác (5xx, 408, 409, 425, 524…) có thể đến SAU khi máy chủ đã tạo việc + trừ lượt → giữ mã chống trùng như lỗi mạng.
_MA_CHUA_TAO = frozenset({400, 401, 402, 403, 404, 405, 406, 410, 411, 413, 414, 415, 416, 422, 429, 431})


def _chac_chua_tao_viec(ma):
    try:
        return int(ma) in _MA_CHUA_TAO
    except (TypeError, ValueError):
        return False


def _mot_doan_giu(khoa, text, loai, k, gui):
    mp3 = _p_viec(k, ".mp3")
    d = _doc_viec(k) or {}
    if d.get("xong") and os.path.isfile(mp3) and os.path.getsize(mp3) >= 1000:
        return mp3
    jid = d.get("jid")
    if not jid:
        d = {"ma_yeu_cau": d.get("ma_yeu_cau") or uuid.uuid4().hex, "loai": loai, "so_ky_tu": len(text), "dau_loi": text[:80],
             "luc": time.time(), "jid": None}
        _ghi_viec(k, d)                                    # TRƯỚC khi gửi: hết giờ đọc phản hồi vẫn còn mã yêu cầu để gửi lại không trùng
        try:
            jid = gui(text, d["ma_yeu_cau"])
        except LoiGiong as e:
            if e.ma is not None and _chac_chua_tao_viec(e.ma):   # máy chủ từ chối rõ (4xx) → không có việc nào được tạo → bỏ bản ghi
                _xoa_viec(k)
            elif e.loai == "mang" or e.ma is not None:
                # T2-08 (vòng 3): mất trả lời, hoặc 5xx / 408 / 409 / 524 — cổng proxy (nginx, Cloudflare) trả 502/504/524 khi máy chủ
                # phía sau CHẬM, trong lúc máy chủ đó vẫn tạo việc + trừ lượt; 409 = yêu cầu cùng mã đang xử lý. GIỮ mã yêu cầu.
                e.args = (f"{e} — máy chủ có thể ĐÃ nhận lời và trừ lượt; Studio đã ghi mã yêu cầu {d['ma_yeu_cau'][:8]}: tạo lại đúng lời + "
                          "giọng này sẽ gửi kèm cùng mã chống trùng (Idempotency-Key) thay vì một yêu cầu mới",)
            raise
        d.update(jid=jid, luc_jid=time.time())
        _ghi_viec(k, d)
    try:
        audio_url = _cho_xong(khoa, jid, text=text)
    except LoiGiong as e:
        if e.loai == "viec_hong":                          # việc hỏng / hết hạn / không còn trên máy chủ → lần sau tạo việc mới
            _xoa_viec(k)
            e.args = (f"{e} — đã bỏ việc này; tạo lại để gửi việc mới",)
        raise
    _tai_mp3(khoa, jid, audio_url, mp3)
    d.update(xong=True)
    _ghi_viec(k, d)
    return mp3


def _kiem_luot(khoa, can, treo=0):
    """T2-09: trước khi gửi `can` đoạn MỚI → hỏi /quota; không đủ lượt / khoá sai → dừng ngay, chưa gửi gì. Hỏi không được → cứ gửi.
    T2-08 (vòng 2): `treo` = số đoạn đã POST lần trước mà mất trả lời (có mã yêu cầu, chưa có mã việc) — KHÔNG tính vào lượt cần:
    máy chủ có thể đã trừ lượt cho chúng (lượt còn có thể đã về 0), gửi lại với cùng Idempotency-Key để máy chủ trả lại việc cũ.
    Chỉ có đoạn treo → không hỏi /quota, luôn gửi lại."""
    if can <= 0:
        return
    q = quota(khoa)
    if q.get("loai") == "khoa_sai":
        raise LoiGiong(q.get("loi") or "khoá giọng nói không được chấp nhận", ma=q.get("ma_http"), loai="khoa_sai")
    try:
        con = int(q.get("con")) if q.get("con") is not None else None
    except (TypeError, ValueError):
        con = None
    if con is not None and con < can:
        mo = q.get("mo_lai_luc")
        if treo:                                           # lượt trước đã gửi vài đoạn mà mất trả lời → không nói "chưa trừ lượt"
            chu = (f"hết lượt giọng nói: còn {con} lượt, cần {can} cho các đoạn chưa gửi — lần này Studio chưa gửi gì. {treo} đoạn đã "
                   "gửi ở lần trước (mạng đứt lúc nhận trả lời, máy chủ có thể đã trừ lượt) vẫn được giữ mã chống trùng, sẽ gửi lại "
                   "cùng mã khi tạo lại")
        else:
            chu = f"hết lượt giọng nói: còn {con} lượt, cần {can} — chưa gửi gì, chưa trừ lượt"
        raise LoiGiong(chu + (f"; mở lại lúc {q.get('mo_lai')}" if q.get("mo_lai") else ""), loai="het_luot", mo_lai=mo)


def _nhieu_doan(khoa, text, ra, gui, loai, dau):
    """chia lời, mỗi đoạn qua _mot_doan (dùng lại việc đã gửi), rồi chép/ghép ra `ra`. Xong hết mới xoá bản ghi việc."""
    doan = chia_loi(text)
    if not doan:
        raise LoiGiong("chưa có lời cần đọc", loai="dau_vao")
    _don_viec_cu()
    tt = [_trang_thai_doan(_khoa_viec(khoa, loai, dau, d)) for d in doan]
    _kiem_luot(khoa, tt.count("moi"), treo=tt.count("treo"))
    cac = [_mot_doan(khoa, d, loai, dau, gui) for d in doan]
    if len(cac) == 1:
        import shutil
        tam = f"{ra}.{os.getpid()}.tmp"
        os.makedirs(os.path.dirname(os.path.abspath(ra)), exist_ok=True)
        shutil.copyfile(cac[0], tam)
        os.replace(tam, ra)
    else:
        _ghep(cac, ra)
    for d in doan:
        _xoa_viec(_khoa_viec(khoa, loai, dau, d))
    return ra


def _tts_mot(khoa, text, voice_index, ma_yeu_cau=None):
    j = _goi("/tts", khoa, "POST", {"text": text, "voice_index": int(voice_index)}, toi_da=POST_TOI_DA,
             them_header={"Idempotency-Key": ma_yeu_cau} if ma_yeu_cau else None)
    jid = _job_id(j)
    if not jid:
        raise LoiGiong("máy chủ không trả mã việc (job id)", loai="ban")
    return jid


def tao(khoa, text, voice_index, ra):
    return _nhieu_doan(khoa, text, ra, lambda t, rid: _tts_mot(khoa, t, voice_index, rid), "tao", int(voice_index))


def _mau_goi(mau_mp3):
    """1.2.23: mẫu giọng → (bytes, tên tệp, Content-Type) — chuẩn hoá + kiểm MỘT lần cho mọi đoạn (C-16)"""
    if not mau_mp3 or not os.path.isfile(mau_mp3):
        raise LoiGiong("không thấy tệp giọng mẫu: " + str(mau_mp3), loai="dau_vao")
    p = _chuan_mau(mau_mp3)                         # 1.2.19: mp3 mono ≤ 60 s, tên ASCII (wav/m4a/tên có dấu đều được)
    try:
        with open(p, "rb") as f:
            noi = f.read()
    finally:
        if p != mau_mp3 and os.path.basename(p).startswith("studio-giong-mau-"):   # 1.2.21: tệp tạm xoá ngay sau khi đọc để gửi
            try:
                os.remove(p)
            except OSError:
                pass
    if len(noi) > 25 * 1024 * 1024:
        raise LoiGiong("tệp giọng mẫu quá lớn (> 25 MB) — chọn đoạn 10–60 giây", loai="dau_vao")
    duoi = os.path.splitext(p)[1].lower()
    return noi, "sample" + (duoi if duoi in _KIEU_AM else ".mp3"), _KIEU_AM.get(duoi, "audio/mpeg")


def _clone_mot(khoa, text, noi, ma_yeu_cau=None, ten="sample.mp3", kieu="audio/mpeg"):
    # /clone là multipart (text + sample). Tự gói multipart, không cần thư viện ngoài.
    if not khoa:
        raise LoiGiong("chưa có khoá giọng nói — nhập khoá trong Studio (mục Giọng nói AI)", loai="khoa_sai")
    ranh = "----studio" + os.urandom(8).hex()
    phan = [f'--{ranh}\r\nContent-Disposition: form-data; name="text"\r\n\r\n{text}\r\n'.encode("utf-8"),
            f'--{ranh}\r\nContent-Disposition: form-data; name="sample"; filename="{ten}"\r\n'
            f'Content-Type: {kieu}\r\n\r\n'.encode("utf-8") + noi + b"\r\n",
            f'--{ranh}--\r\n'.encode()]
    headers = {"Authorization": "Bearer " + khoa, "user-agent": UA, "content-type": f"multipart/form-data; boundary={ranh}"}
    if ma_yeu_cau:
        headers["Idempotency-Key"] = ma_yeu_cau
    rq = urllib.request.Request(BASE + "/clone", data=b"".join(phan), method="POST", headers=headers)
    try:
        with urllib.request.urlopen(rq, timeout=POST_TOI_DA + len(noi) // 100000) as r:
            j = json.loads(r.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        raise _loi_http(e)
    except Exception as e:
        raise LoiGiong(f"gửi giọng mẫu lỗi ({type(e).__name__}) — mạng chậm, proxy/tường lửa chặn hoặc máy chủ không trả lời", loai="mang")
    jid = _job_id(j)
    if not jid:
        raise LoiGiong("máy chủ không trả mã việc (job id)", loai="ban")
    return jid


def clone(khoa, text, mau_mp3, ra):
    noi, ten, kieu = _mau_goi(mau_mp3)              # 1.2.23: chuẩn hoá + kiểm mẫu MỘT lần cho mọi đoạn
    dau = hashlib.sha256(noi).hexdigest()[:24]      # cùng mẫu (sau chuẩn hoá) + cùng lời → cùng việc
    return _nhieu_doan(khoa, text, ra, lambda t, rid: _clone_mot(khoa, t, noi, rid, ten, kieu), "clone", dau)


def _tim_viec_theo_jid(jid):
    """→ khoá việc của bản ghi có mã việc `jid` (None nếu máy này không có bản ghi nào cho mã đó)"""
    try:
        ds = sorted(os.listdir(_thu_muc_viec()))
    except OSError:
        return None
    for t in ds:
        if t.endswith(".json"):
            d = _doc_viec(t[:-5])
            if d and d.get("jid") == jid:
                return t[:-5]
    return None


def _chep_ra(nguon, ra):
    import shutil
    os.makedirs(os.path.dirname(os.path.abspath(ra)), exist_ok=True)
    tam = f"{ra}.{os.getpid()}.tmp"
    shutil.copyfile(nguon, tam)
    os.replace(tam, ra)
    return ra


def tai_lai(khoa, jid, ra):
    """C-14: lấy về giọng của việc `jid` đã gửi (không POST, không trừ lượt mới).
    Đợt 2 (kiểm đối nghịch): KHÔNG bỏ bản ghi việc. Bản ghi có mã `jid` → tải vào mp3 của chính bản ghi, đánh dấu `xong`, rồi chép ra
    `ra`. Vì vậy với lời nhiều đoạn, bấm «Lấy lại» đoạn 2 rồi «Tạo giọng» cả lời thì đoạn 2 vẫn được dùng lại (0 POST mới, không trừ
    lượt lần hai). Bản ghi được `_nhieu_doan` xoá khi ghép trọn lời, hoặc `_don_viec_cu` xoá sau 14 ngày; `viec_cho` trả `da_tai`.
    Máy này không có bản ghi cho mã đó (mã từ máy khác / bản ghi đã dọn) → tải thẳng ra `ra` như trước."""
    k = _tim_viec_theo_jid(jid)
    if not k:
        audio_url = _cho_xong(khoa, jid)
        return _tai_mp3(khoa, jid, audio_url, ra)
    f_khoa = _giu_viec(k)                                  # lượt «Tạo giọng» cùng lời đang chạy → báo dang_chay, không tải chồng
    try:
        d = _doc_viec(k) or {}
        mp3 = _p_viec(k, ".mp3")
        if not (d.get("xong") and os.path.isfile(mp3) and os.path.getsize(mp3) >= 1000):
            try:
                audio_url = _cho_xong(khoa, jid)
            except LoiGiong as e:
                if e.loai == "viec_hong":                  # việc hỏng / hết hạn trên máy chủ → bỏ bản ghi như _mot_doan_giu
                    _xoa_viec(k)
                    e.args = (f"{e} — đã bỏ việc này; tạo lại để gửi việc mới",)
                raise
            _tai_mp3(khoa, jid, audio_url, mp3)
            d.update(jid=jid, xong=True, luc_tai=time.time())
            _ghi_viec(k, d)
        return _chep_ra(mp3, ra)
    finally:
        _nha_viec(f_khoa)


def viec_cho():
    """các việc đã gửi (có thể đã trừ lượt) mà chưa lấy về / chưa ghép xong"""
    ra = []
    for t in sorted(os.listdir(_thu_muc_viec())):
        if t.endswith(".json"):
            d = _doc_viec(t[:-5])
            if d:
                ra.append({"ma_viec": d.get("jid"), "ma_yeu_cau": d.get("ma_yeu_cau"), "loai": d.get("loai"), "so_ky_tu": d.get("so_ky_tu"),
                           "dau_loi": d.get("dau_loi"), "luc": _gio(d.get("luc")), "da_tai": bool(d.get("xong"))})
    return ra


def kiem_khoa(khoa):
    """1.2.19: xác thực khoá ONLINE trước khi lưu → {"ok", "loi", "quota"}: khoá sai (401) / mạng hỏng phân biệt rõ"""
    try:
        q = _goi("/quota", khoa, toi_da=15)
        return {"ok": True, "quota": _doc_quota(q)}
    except LoiGiong as e:
        s = str(e)
        if e.loai == "khoa_sai":
            return {"ok": False, "loi": "khoá không được máy chủ chấp nhận: " + s, "loai": e.loai}
        if e.loai in ("mang", "ban") or e.ma is None:
            return {"ok": False, "loi": "không nối được / máy chủ giọng nói đang bận (mạng, tường lửa, proxy hoặc máy chủ) — khoá chưa kiểm được: " + s,
                    "mang": True, "loai": e.loai}
        if e.loai == "het_luot":                    # khoá đúng nhưng hết lượt → vẫn là khoá hợp lệ
            return {"ok": True, "quota": {"con": 0, "tong": None, "mo_lai": _gio(e.mo_lai) if e.mo_lai else None}, "loi": s}
        return {"ok": False, "loi": "khoá không được máy chủ chấp nhận: " + s, "loai": e.loai}


# ─────────────────────── báo lỗi tự động (BAO-LOI, 1.2.23) ───────────────────────
# Chỉ lỗi phía MÁY CHỦ giọng nói / lỗi trong máy: máy chủ bận/lỗi 5xx (ban), việc hỏng (viec_hong), chờ quá hạn (cho), máy chủ từ chối
# yêu cầu có mã HTTP (dau_vao kèm ma_http), lỗi lạ trong mã (loi_may). KHÔNG báo: khoá sai, hết lượt, mạng của người dùng, đang chạy,
# đầu vào của người dùng. KHÔNG BAO GIỜ gửi lời đọc / tên tệp mẫu: chỉ mã lỗi + tin máy chủ (bao_loi còn làm sạch đường dẫn, khoá).
_LOAI_BAO = ("ban", "viec_hong", "cho", "loi_may")


def _bao_loi_may_chu(e, lenh):
    """LoiGiong → một báo lỗi `giong_noi` (không bao giờ ném lỗi)"""
    try:
        if not (e.loai in _LOAI_BAO or (e.loai == "dau_vao" and e.ma is not None)):
            return False
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import bao_loi
        return bao_loi.ghi("giong_noi", f"giọng nói `{lenh}`: loại {e.loai} · mã HTTP {e.ma} · máy chủ: {str(e)[:600]}",
                           buoc=f"giong_noi {lenh}", them={"ma_viec": e.jid} if e.jid else None)
    except Exception:
        return False


def _bao_loi_trong_may(ex, lenh):
    """lỗi lạ trong mã (loi_may) → báo kiểu lỗi + các dòng MÃ của traceback (không kèm thông điệp: có thể chứa lời đọc)"""
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import bao_loi
        khung = traceback.extract_tb(ex.__traceback__)[-8:]
        dong = [f"{os.path.basename(k.filename)}:{k.lineno} {k.name}: {(k.line or '').strip()[:160]}" for k in khung]
        return bao_loi.ghi("giong_noi", f"giọng nói `{lenh}`: lỗi trong máy {type(ex).__name__}\n" + "\n".join(dong),
                           buoc=f"giong_noi {lenh}")
    except Exception:
        return False


# ─────────────────────── CLI ───────────────────────
def _arg(ten, mac=None):
    return sys.argv[sys.argv.index(ten) + 1] if ten in sys.argv and sys.argv.index(ten) + 1 < len(sys.argv) else mac


def _doc_loi(a):
    """1.2.23: lời đọc lấy từ --tep-loi <tệp UTF-8> (an toàn cho lời dài, có dấu ngoặc kép, nhiều dòng) hoặc đối số thứ hai"""
    t = _arg("--tep-loi")
    if t:
        try:
            with open(t, encoding="utf-8-sig") as f:
                loi = f.read()
        except OSError as e:
            raise LoiGiong(f"không đọc được tệp lời: {t} ({type(e).__name__})", loai="dau_vao")
    else:
        loi = a[1] if len(a) > 1 and not a[1].startswith("--") else ""
    loi = loi.strip()
    if not loi:
        raise LoiGiong("chưa có lời cần đọc (đối số hoặc --tep-loi)", loai="dau_vao")
    return loi


def _ra_mac_dinh():
    return _arg("--ra") or os.path.join(_data(), "giong", f"giong-{time.strftime('%Y%m%d-%H%M%S')}.mp3")


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    a = sys.argv[1:]
    K = khoa_hien(_arg("--khoa"))
    try:
        if not a or a[0] == "trang-thai":
            print(json.dumps({"co_khoa": bool(K), "quota": quota(K) if K else {"con": None}}, ensure_ascii=False))
        elif a[0] == "luu-khoa":
            k = (_arg("--khoa") or sys.stdin.readline()).strip()
            if not k:
                sys.exit("chưa nhập khoá")
            kk = kiem_khoa(k)                       # 1.2.19: dán nhầm mã bản quyền / khoá sai → báo ngay, không lưu
            if not kk.get("ok") and not kk.get("mang"):
                print(json.dumps({"ok": False, "co_khoa": False, "loi": kk["loi"], "loai": kk.get("loai")}, ensure_ascii=False)); sys.exit(1)
            luu_khoa(k)
            print(json.dumps({"ok": True, "co_khoa": True, "quota": kk.get("quota"), "canh_bao": kk.get("loi")}, ensure_ascii=False))
        elif a[0] == "kiem-khoa":
            print(json.dumps(kiem_khoa(K), ensure_ascii=False))
        elif a[0] == "voices":
            print(json.dumps(voices(K), ensure_ascii=False))
        elif a[0] in ("tao", "clone"):
            loi = _doc_loi(a)
            ra = _ra_mac_dinh()
            if a[0] == "clone":
                if not _arg("--mau"):
                    raise LoiGiong("thiếu --mau <tệp giọng mẫu>", loai="dau_vao")
                p = clone(K, loi, _arg("--mau"), ra)
            else:
                v = _arg("--voice", "0")
                if not re.fullmatch(r"\d{1,4}", str(v)):
                    raise LoiGiong(f"--voice phải là số thứ tự giọng (nhận được «{v}»)", loai="dau_vao")
                p = tao(K, loi, v, ra)
            print(json.dumps({"ok": True, "tep": os.path.abspath(p), "so_luot": len(chia_loi(loi)), "so_ky_tu": len(loi)},
                             ensure_ascii=False))
        elif a[0] in ("tai", "lay"):
            # A-07 (1.2.23): `lay --job <mã việc> [--ra tệp.mp3]` = tên khác của `tai <mã việc>` — lấy lại tệp của việc máy chủ ĐÃ nhận
            # (lượt đã trừ) mà không gửi /tts mới; mã việc có trong JSON lỗi ("ma_viec") khi chờ / tải hết giờ.
            jid = _arg("--job") if a[0] == "lay" else (a[1] if len(a) > 1 and not a[1].startswith("--") else None)
            if not jid or not re.fullmatch(r"[\w.:-]{1,128}", str(jid)):
                raise LoiGiong("thiếu / sai mã việc: giong_noi.py lay --job <mã việc> [--ra tệp.mp3]  (hoặc: tai <mã việc>)", loai="dau_vao")
            p = tai_lai(K, jid, _ra_mac_dinh())
            print(json.dumps({"ok": True, "tep": os.path.abspath(p), "ma_viec": jid, "so_luot": 0}, ensure_ascii=False))
        elif a[0] == "viec-cho":
            print(json.dumps(viec_cho(), ensure_ascii=False))
        elif a[0] == "quota":
            print(json.dumps(quota(K), ensure_ascii=False))
        else:
            sys.exit(__doc__)
    except LoiGiong as e:
        _bao_loi_may_chu(e, a[0] if a else "trang-thai")          # BAO-LOI: chỉ lỗi máy chủ / trong máy, không gửi lời đọc
        print(json.dumps(e.json(), ensure_ascii=False))
        sys.exit(1)
    except Exception as e:                          # C-13: lỗi lạ vẫn ra MỘT dòng JSON (server đọc dòng cuối), chi tiết vào nhật ký
        _nhat_ky("lệnh " + " ".join(a[:1]) + " lỗi:\n" + traceback.format_exc())
        _bao_loi_trong_may(e, a[0] if a else "trang-thai")
        print(json.dumps({"ok": False, "loi": f"lỗi trong máy khi chạy giọng nói ({type(e).__name__}: {str(e)[:200]}) — "
                                              f"chi tiết ở {os.path.join(_data(), 'giong-noi.log')}",
                          "loai": "loi_may", "ma_http": None, "mo_lai": None, "mo_lai_luc": None, "ma_viec": None}, ensure_ascii=False))
        sys.exit(1)
