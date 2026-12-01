#!/usr/bin/env python3
# © 2026 Studio dựng video. STUDIO-DUNG-VIDEO · BAN QUYEN.
# Phần mềm có bản quyền. CẤM sao chép, sửa đổi, dịch ngược, phân phối lại dưới mọi hình thức.
# Mọi hành vi dùng/chia sẻ trái phép đều bị truy vết theo mã bản quyền gắn trong bản giao.
"""Lớp NỀN TẢNG — mọi chỗ khác nhau giữa Mac và Windows gom về đây. Script khác không tự hỏi hệ điều hành.

    python3 nen_tang.py        # in: hệ điều hành, bộ mã hoá, bộ nhận dạng giọng, bộ tách người đang dùng

| Việc            | Mac (Apple Silicon / Intel)    | Windows                                          |
|-----------------|--------------------------------|--------------------------------------------------|
| Mã hoá nhanh    | h264_videotoolbox              | h264_nvenc → h264_qsv → h264_amf → libx264       |
| Nhận giọng      | faster-whisper CPU (lõi 1.3)   | faster-whisper CPU, CUDA khi đủ cuBLAS 12 (F-17) |
| Kho mặc định    | ~/Movies/VideoKit-Free         | ~/Videos/VideoKit-Free                           |
1.2.23 (D-08, D-09): gỡ giai_ma / hdr_sdr (tonemap hable) / nhan_dang / tach_nguoi — không còn đường chạy thật; chuyển màu HDR và
tách người là việc của lõi 1.3 (v3/chung.loc_mau_vao, v3/doc/alpha.py). whisper_thiet_bi không nạp mô hình lên GPU nữa;
đợt 2: báo thiết bị THẬT theo chính v3/doc/loi._thiet_bi (tiến trình con có hạn).
"""
import functools, os, platform, shutil, subprocess, sys, tempfile

HE = {"Darwin": "mac", "Windows": "win"}.get(platform.system(), "linux")
APPLE_SILICON = HE == "mac" and platform.machine() == "arm64"
DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(DIR), "studio"))
from moi_truong import python_da_chon


def kho_mac_dinh():
    return os.path.expanduser("~/Movies/VideoKit-Free" if HE == "mac" else "~/Videos/VideoKit-Free")


def tam(ten=""):
    """thư mục tạm hợp lệ trên mọi máy (Windows không có /tmp)"""
    d = os.path.join(tempfile.gettempdir(), "tro-ly-edit-video")
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, ten) if ten else d


def python_venv():
    """đường dẫn python trong .venv của skill (Windows: Scripts\\python.exe)"""
    selected = python_da_chon()
    if selected:
        return selected
    goc = os.path.join(os.path.dirname(DIR), ".venv")
    return os.path.join(goc, "Scripts", "python.exe") if HE == "win" else os.path.join(goc, "bin", "python")


# ───────────────────────────── ffmpeg: giải mã / mã hoá
def lien_ket(nguon, dich):
    """Đặt `dich` trỏ tới file `nguon`: liên kết mềm → liên kết cứng → chép.
    Windows thường cấm liên kết mềm khi chưa bật Developer Mode; chép là đường cuối nhưng luôn chạy được."""
    if os.path.lexists(dich):
        return dich
    for lam in (os.symlink, os.link):
        try:
            lam(nguon, dich)
            return dich
        except (OSError, NotImplementedError):
            pass
    shutil.copy2(nguon, dich)
    return dich


def loc(p):
    """đường dẫn đặt trong filter ffmpeg (subtitles='…', fontfile='…', fontsdir='…').
    Windows: đổi \\ thành / và thoát dấu : của ổ đĩa (C\\:/…), không thì ffmpeg hiểu nhầm là dấu tách tham số."""
    p = str(p)
    if "'" in p and os.path.exists(p):               # 1.2.13: dấu ' trong đường dẫn không thoát được ổn định trong filter ffmpeg
        import hashlib, shutil                       # → chép sang thư mục tạm với tên an toàn (file hoặc thư mục font)
        dich = os.path.join(tam(), "loc_" + hashlib.sha1(p.encode("utf-8")).hexdigest()[:12] + os.path.splitext(p)[1])
        if not os.path.exists(dich):
            (shutil.copytree if os.path.isdir(p) else shutil.copy2)(p, dich)
        p = dich
    if HE != "win":
        return p
    return p.replace("\\", "/").replace(":", "\\:")



# ───────────────────────────── PHẦN CỨNG (1.2.12): dò THẬT từng máy, nhớ kết quả, lỗi thì lùi CPU
# Bài học thực tế: máy có card NVIDIA đời mới hay "lỗi CUDA" vì faster-whisper/ctranslate2 thấy GPU nhưng thiếu cuBLAS/cuDNN
# (lỗi nổ ra GIỮA lúc nhận giọng, có khi làm sập tiến trình); NVENC đòi driver đủ mới; d3d11va có máy còn chậm hơn CPU.
# → mọi thứ được THỬ trong tiến trình riêng, chọn cách nhanh nhất chạy được, ghi ~/.studio-edit-video/phan-cung.json
#   (khoá theo phiên bản ffmpeg / driver / thư viện — đổi là tự dò lại).
import json as _json, re as _re, time as _time

PHAN_CUNG = os.path.join(os.path.expanduser(os.environ.get("STUDIO_DATA") or "~/.studio-edit-video"), "phan-cung.json")
_AN = 0x08000000 if HE == "win" else 0          # không bật cửa sổ console


def _pc_doc():
    try:
        return _json.load(open(PHAN_CUNG, encoding="utf-8"))
    except Exception:
        return {}


def _pc_ghi(k, v):
    """1.2.13: ghi NGUYÊN TỬ (tmp riêng tiến trình + replace) — nhiều tiến trình thử phần cứng cùng lúc không còn xoá mất kết quả nhau"""
    try:
        os.makedirs(os.path.dirname(PHAN_CUNG), exist_ok=True)
        d = _pc_doc(); d[k] = v
        tmp = f"{PHAN_CUNG}.{os.getpid()}.tmp"
        _json.dump(d, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        for _ in range(20):
            try:
                os.replace(tmp, PHAN_CUNG)
                break
            except PermissionError:                   # Windows: file đang được tiến trình khác đọc
                _time.sleep(0.1)
    except OSError:
        pass


@functools.lru_cache(maxsize=1)
def _ffver():
    try:
        return subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True, creationflags=_AN).stdout.split("\n")[0][:60]
    except Exception:
        return "?"


@functools.lru_cache(maxsize=1)
def nvidia():
    """→ {"ten", "driver"} nếu máy có card NVIDIA (nvidia-smi), không thì {}"""
    if HE == "mac" or not shutil.which("nvidia-smi"):
        return {}
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=name,driver_version", "--format=csv,noheader"],
                           capture_output=True, text=True, timeout=15, creationflags=_AN)
        ten, drv = [x.strip() for x in r.stdout.strip().splitlines()[0].split(",")[:2]]
        return {"ten": ten, "driver": drv}
    except Exception:
        return {}


def _ffthu(lenh, toi_da=60):
    try:
        t = _time.time()
        r = subprocess.run(["ffmpeg", "-y", "-v", "error", *lenh], capture_output=True, text=True, errors="replace",
                           timeout=toi_da, creationflags=_AN)
        dong = [l for l in r.stderr.strip().splitlines() if l.strip()]
        loi = next((l for l in dong if _re.search(r"(?i)driver|not support|cannot|failed|no device|error", l)), dong[-1] if dong else "")
        return r.returncode == 0, _time.time() - t, loi[:160]
    except Exception as e:
        return False, 0, str(e)[:160]


# ── mã hoá
CHAT_MA_HOA = {
    "h264_nvenc": ["-c:v", "h264_nvenc", "-preset", "p5", "-rc", "vbr", "-cq", "19", "-b:v", "0", "-bf", "0"],   # card đời cũ không có khung B
    "h264_qsv": ["-c:v", "h264_qsv", "-global_quality", "20", "-preset", "veryfast"],
    "h264_amf": ["-c:v", "h264_amf", "-quality", "balanced", "-rc", "cqp", "-qp_i", "18", "-qp_p", "20"],
    "h264_videotoolbox": ["-c:v", "h264_videotoolbox", "-q:v", "65"],
    "libx264": ["-c:v", "libx264", "-preset", "veryfast", "-crf", "18"],
}


@functools.lru_cache(maxsize=1)
def _bo_ma_hoa():
    if HE == "mac":
        return "h264_videotoolbox"
    if os.environ.get("STUDIO_CPU_ONLY"):
        return "libx264"
    khoa = f"{_ffver()}|{nvidia().get('driver', '')}"
    c = _pc_doc().get("ma_hoa") or {}
    if c.get("khoa") == khoa and c.get("enc") in CHAT_MA_HOA and _time.time() < c.get("het_han", 9e12):
        return c["enc"]
    ket, thu = "libx264", {}
    tam_ra = os.path.join(tam(), f"_thu_ma_hoa_{os.getpid()}.mp4")
    for enc in ("h264_nvenc", "h264_qsv", "h264_amf"):
        # mã hoá THẬT 1080x1920 (khổ dọc, đúng chất lượng sẽ dùng) — có tên trong danh sách chưa chắc chạy (driver, phần cứng)
        ok, s, loi = _ffthu(["-f", "lavfi", "-i", "testsrc2=s=1080x1920:r=30:d=1", "-pix_fmt", "yuv420p",
                             *CHAT_MA_HOA[enc], tam_ra], 40)
        ok = ok and os.path.isfile(tam_ra) and os.path.getsize(tam_ra) > 1000
        thu[enc] = "ok" if ok else (loi or "lỗi")
        if ok:
            ket = enc
            break
    ghi = {"khoa": khoa, "enc": ket, "thu": thu, "luc": _time.strftime("%Y-%m-%d %H:%M")}
    if ket == "libx264" and any(_qua_gio(v) for v in thu.values()):
        ghi["het_han"] = _time.time() + 6 * 3600          # 1.2.13: GPU bận lúc thử ≠ không có GPU
    _pc_ghi("ma_hoa", ghi)
    try:
        os.remove(tam_ra)
    except OSError:
        pass
    return ket


def ma_hoa(bitrate=None):
    """tham số mã hoá H.264 nhanh nhất máy có (đã thử thật); không truyền bitrate = chế độ chất lượng cố định"""
    enc = _bo_ma_hoa()
    if enc == "h264_videotoolbox" and not APPLE_SILICON:  # 1.2.13: Mac Intel — videotoolbox không có -q:v
        return ["-c:v", enc, "-b:v", bitrate or "14M"]
    if bitrate and enc != "libx264":
        return ["-c:v", enc, "-b:v", bitrate]
    return list(CHAT_MA_HOA[enc])


# ── giải mã
def _qua_gio(loi):
    """lỗi do hết giờ / tiến trình bị dừng (máy bận) — không phải phần cứng không hỗ trợ"""
    return bool(_re.search(r"timeout|timed out|quá lâu|quá giờ|bị dừng|TimeoutExpired", str(loi or ""), _re.I))


# ── nhận giọng: lõi 1.3 (v3/doc/loi.py) chạy faster-whisper — CPU, hoặc CUDA trên Windows khi đủ điều kiện (F-17, loi._thiet_bi)
# D-08 đợt 2 (giả định, sửa lại: theo chính sách F-17 đang có trong lõi — anh đổi chính sách thì chỉ cần đổi loi._thiet_bi, tệp này
# tự theo): báo thiết bị THẬT bằng CHÍNH hàm chọn thiết bị của lõi, chạy trong tiến trình con có hạn, KHÔNG nạp mô hình.
WHISPER_TOI_DA = 60          # giây — tiến trình con chỉ import ctranslate2 + đếm card, không nạp mô hình
_THU_THIET_BI = r'''
import json, sys
sys.path.insert(0, sys.argv[1])
import chung
from doc import loi
cfg = chung.cau_hinh().get("whisper") or {}
tb, ly = loi._thiet_bi(cfg)
kieu = cfg.get("compute_cuda", "int8_float16") if tb == "cuda" else cfg.get("compute", "int8")
print("TB " + json.dumps({"thiet_bi": tb, "kieu": kieu, "ly_do": ly}, ensure_ascii=False), flush=True)
'''


def _kieu_whisper_v3():
    """compute_type lõi 1.3 dùng: cau-hinh.json {"v3": {"whisper": {"compute": …}}}, không ghi thì "int8" (như v3/chung.MAC_DINH)"""
    p = os.path.join(os.path.dirname(DIR), "cau-hinh.json")
    try:
        with open(p, encoding="utf-8") as f:
            c = _json.load(f)
        k = ((c.get("v3") or {}).get("whisper") or {}).get("compute") if isinstance(c, dict) else None
        return k if isinstance(k, str) and k.strip() else "int8"
    except FileNotFoundError:
        return "int8"
    except (OSError, ValueError, AttributeError) as e:
        print(f"⚠ Không đọc được {p} ({type(e).__name__}: {e}) — báo kiểu nhận giọng mặc định int8.", file=sys.stderr, flush=True)
        return "int8"


def _thiet_bi_loi_v3():
    """→ {"thiet_bi": "cpu"|"cuda"|"chua_ro", "kieu", "ly_do"} theo v3/doc/loi._thiet_bi (tiến trình con, trần WHISPER_TOI_DA giây)"""
    v3 = os.path.join(os.path.dirname(DIR), "v3")
    kieu_cpu = _kieu_whisper_v3()
    if HE != "win":                                        # loi._thiet_bi: macOS không có CUDA, Linux chưa hỗ trợ → CPU (không cần hỏi)
        return {"thiet_bi": "cpu", "kieu": kieu_cpu,
                "ly_do": "nhận giọng bằng faster-whisper trên CPU (" + ("macOS không có CUDA" if HE == "mac" else "Linux chưa hỗ trợ") + ")"}
    if not os.path.isfile(os.path.join(v3, "doc", "loi.py")):
        return {"thiet_bi": "cpu", "kieu": kieu_cpu, "ly_do": "không thấy lõi 1.3 (v3/doc/loi.py) — báo CPU"}
    py = python_venv() if os.path.isfile(python_venv()) else sys.executable
    try:
        r = subprocess.run([py, "-c", _THU_THIET_BI, v3], capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=WHISPER_TOI_DA, creationflags=_AN, env=dict(os.environ, PYTHONIOENCODING="utf-8"))
        dong = [d for d in (r.stdout or "").splitlines() if d.startswith("TB ")]
        if not dong:
            loi = ((r.stderr or "").strip().splitlines() or [f"mã thoát {r.returncode}"])[-1]
            raise RuntimeError(loi[:160])
        j = _json.loads(dong[-1][3:])
        tb = j.get("thiet_bi") if j.get("thiet_bi") in ("cpu", "cuda") else "cpu"
        ly = j.get("ly_do") or ("nhận giọng trên card NVIDIA (CUDA)" if tb == "cuda" else
                                "nhận giọng bằng faster-whisper trên CPU (máy không có card NVIDIA dùng được, hoặc đã chọn «chỉ CPU»)")
        return {"thiet_bi": tb, "kieu": str(j.get("kieu") or kieu_cpu), "ly_do": ly}
    except subprocess.TimeoutExpired:
        ly = f"không kiểm được thiết bị nhận giọng (quá {WHISPER_TOI_DA} s) — lõi tự chọn CPU/CUDA lúc nhận giọng"
    except Exception as e:
        ly = f"không kiểm được thiết bị nhận giọng ({type(e).__name__}: {str(e)[:160]}) — lõi tự chọn CPU/CUDA lúc nhận giọng"
    return {"thiet_bi": "chua_ro", "kieu": kieu_cpu, "ly_do": ly}


def whisper_thiet_bi(model="large-v3-turbo"):
    """→ (thiết bị, kiểu) — thiết bị nhận giọng THẬT của lõi 1.3: "cpu" | "cuda" | "chua_ro" (kiểm không được) — tham số `model` giữ
    cho tương thích, không còn dùng.
    1.2.23 (D-08): bỏ việc thử NẠP large-v3-turbo lên CUDA (tới 240 s). Đợt 2: không còn khẳng định cứng "luôn CPU" (sai từ khi lõi có
    F-17 — loi._thiet_bi chọn CUDA trên Windows khi đủ cuBLAS 12 + ctranslate2 thấy card): hỏi CHÍNH loi._thiet_bi trong tiến trình
    con có hạn (không nạp mô hình), ghi phan-cung.json mục "whisper" {thiet_bi, kieu, ly_do, luc, nguon} cho Bác sĩ / bộ cài đọc."""
    kq = _thiet_bi_loi_v3()
    c = _pc_doc().get("whisper") or {}
    if any(c.get(k) != kq[k] for k in ("thiet_bi", "kieu", "ly_do")) or c.get("nguon") != "v3/doc/loi._thiet_bi":
        _pc_ghi("whisper", dict(kq, luc=_time.strftime("%Y-%m-%d %H:%M"), nguon="v3/doc/loi._thiet_bi"))
    return kq["thiet_bi"], kq["kieu"]


def bo_nhan_dang():
    """bộ nhận dạng giọng lõi 1.3 dùng (mọi hệ, kể cả Mac Apple Silicon — không còn mlx-whisper)"""
    return "faster-whisper"


def thieu():
    """liệt kê thứ còn thiếu trên máy này (cai_dat.py in qua `python nen_tang.py`).
    1.2.23: lõi 1.3 chỉ cần faster-whisper trên mọi hệ (không còn mlx-whisper / mediapipe — xem C-10, C-11)."""
    l = []
    for b in ("ffmpeg", "ffprobe"):
        if not shutil.which(b):
            l.append(f"{b} (Mac: brew install ffmpeg · Windows: winget install Gyan.FFmpeg)")
    for g in ("faster_whisper",):
        try:
            __import__(g)
        except Exception:
            l.append(f"gói Python {g.replace('_', '-')} (cài vào .venv của skill)")
    return l


if __name__ == "__main__":
    print(f"Hệ điều hành : {HE}{' (Apple Silicon)' if APPLE_SILICON else ''}")
    print(f"GPU NVIDIA   : {nvidia() or 'không có'}")
    print(f"Mã hoá       : {_bo_ma_hoa()}")
    print(f"Nhận giọng   : {bo_nhan_dang()} · {'/'.join(whisper_thiet_bi())}")
    print(f"Kho mặc định : {kho_mac_dinh()}")
    print(f"Thư mục tạm  : {tam()}")
    t = thieu()
    print("Thiếu        : " + ("không" if not t else "\n  - " + "\n  - ".join(t)))
