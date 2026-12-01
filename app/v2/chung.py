# -*- coding: utf-8 -*-
# © 2026 Studio dựng video. STUDIO-DUNG-VIDEO · BAN QUYEN.
# Phần mềm có bản quyền. CẤM sao chép, sửa đổi, dịch ngược, phân phối lại dưới mọi hình thức.
# Mọi hành vi dùng/chia sẻ trái phép đều bị truy vết theo mã bản quyền gắn trong bản giao.
"""Tiện ích chung Studio 2.0: đường dẫn, lệnh ngoài, json, băm, thư mục dự án, ffprobe.
Không ghi cứng đường dẫn máy — mọi thứ đi qua đây. Không mang màu / font / cỡ / nhịp nào: 1.2.23 (D-15) đã gỡ TOKEN_MAC_DINH, BANG_NHAN,
token(), token_video(), font_path(), dai_muc_tieu() và các hàm phụ chỉ chúng dùng (không còn nơi gọi; phong cách do AI / kênh quyết)."""
import os, sys, json, hashlib, subprocess, time, unicodedata

V2 = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(V2)
sys.path.insert(0, os.path.join(SKILL, "studio"))
from moi_truong import python_da_chon
SCRIPTS = os.path.join(SKILL, "scripts")
NAO = os.path.join(SKILL, "nao")
CA_NHAN = os.path.join(NAO, "ca-nhan")
if V2 in sys.path:
    sys.path.remove(V2)
sys.path.insert(0, V2)                 # gói 2.0 (nao/, kho/, dung/…) đứng trước
if SCRIPTS not in sys.path:
    sys.path.append(SCRIPTS)           # công cụ 1.x (kit, config, nen_tang, soi_tu_dai…) đứng sau — scripts/nao.py không được đè v2/nao

if os.name == "nt":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace"); sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def python_skill():
    selected = python_da_chon()
    if selected:
        return selected
    p = os.path.join(SKILL, ".venv", "Scripts", "python.exe") if os.name == "nt" else os.path.join(SKILL, ".venv", "bin", "python")
    return p if os.path.exists(p) else sys.executable


def sh(cmd, kiem=True, timeout=None, **kw):
    """chạy lệnh ngoài → CompletedProcess. 1.2.23 (T2-13): `timeout` (giây) — quá hạn thì tiến trình bị tắt và trả returncode 124
    (stderr "TIMEOUT <giây>", cùng quy ước v3/chung.sh), không treo vô hạn; kiem=True thì mã ≠ 0 (kể cả 124) → RuntimeError tiếng Việt.
    Lệnh không có (FileNotFoundError) → returncode 127."""
    if os.name == "nt":
        kw.setdefault("creationflags", 0x08000000)          # không bật cửa sổ console
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, **kw)
    except subprocess.TimeoutExpired as ex:
        r = subprocess.CompletedProcess(cmd, 124, ex.stdout if isinstance(ex.stdout, str) else "", f"TIMEOUT {timeout}")
    except FileNotFoundError as ex:
        r = subprocess.CompletedProcess(cmd, 127, "", f"không có lệnh {cmd[0]!r}: {ex}")
    if kiem and r.returncode:
        if r.returncode == 124:
            raise RuntimeError(f"Lệnh quá hạn {timeout} s: {' '.join(map(str, cmd[:6]))} …")
        raise RuntimeError(f"Lệnh lỗi: {' '.join(map(str, cmd[:6]))} …\n{(r.stderr or '')[-1500:]}")
    return r


def doc(p, mac_dinh=None):
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return mac_dinh


def ghi(p, obj):
    os.makedirs(os.path.dirname(os.path.abspath(p)), exist_ok=True)
    tmp = f"{p}.{os.getpid()}.tmp"                     # 1.2.13: tmp riêng từng tiến trình
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
    for i in range(40):                                 # Windows: file đang mở ở tiến trình khác → WinError 5, thử lại
        try:
            os.replace(tmp, p)
            break
        except PermissionError:
            if i == 39:
                raise
            time.sleep(0.05 * (i + 1))
    return p


def bam(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()[:16]


def bay_gio():
    return time.strftime("%Y-%m-%d %H:%M:%S")


# ───────── dự án
def goc_du_an():
    """thư mục chứa mọi dự án — CÙNG nguồn với lõi 1.3 (v3/chung.duong("du_an"), studio/don_rac, server._thu_muc_du_an):
    STUDIO_DU_AN (chạy thử) → cau-hinh.json {"v3": {"du_an": …}} → mặc định theo hệ: Mac ~/Movies/studio-du-an (CapCut Mac chỉ
    đọc media trong ~/Movies), Windows ~/Videos/studio-du-an. 1.2.23 (D-14): trước đây cứng ~/Videos → dự án Mac nằm ngoài chỗ
    CapCut đọc, dọn rác/gói chẩn đoán quét sai thư mục, ai đặt du_an sang ổ khác vẫn bị ghi vào ổ C:.
    Đọc thẳng cau-hinh.json vì v2 không import được `chung` của v3 (trùng tên mô-đun)."""
    p = (os.environ.get("STUDIO_DU_AN") or "").strip()
    if p:
        return os.path.expanduser(p)
    tep = os.path.join(SKILL, "cau-hinh.json")
    v = None
    try:
        with open(tep, encoding="utf-8-sig") as f:      # 1.2.23: nhận cả tệp có BOM (Notepad) — cùng cách đọc với v3/chung
            cfg = json.load(f)
        v3 = cfg.get("v3") if isinstance(cfg, dict) else None
        v = v3.get("du_an") if isinstance(v3, dict) else None
    except FileNotFoundError:
        pass
    except (OSError, ValueError) as ex:          # tệp hỏng/đang bị khoá → vẫn chạy bằng mặc định (giống v3), nhưng BÁO ra
        print(f"⚠ Không đọc được {tep} ({type(ex).__name__}: {ex}) — dự án tạo ở thư mục mặc định của máy.", file=sys.stderr, flush=True)
    if isinstance(v, str) and v.strip():
        return os.path.expanduser(v.strip())
    return os.path.expanduser("~/Movies/studio-du-an" if sys.platform == "darwin" else "~/Videos/studio-du-an")


# T2-13 (1.2.23): tệp "chỉ trên mây" (OneDrive / iCloud Drive / Google Drive cho máy tính) — mở ra là tải cả tệp, ffprobe chặn lâu / vô hạn.
# Cùng cờ với v3/chung.tep_tren_may (v2 không import được chung của v3: trùng tên mô-đun).
_THUOC_TINH_MAY = 0x00400000 | 0x00040000 | 0x00001000       # Windows RECALL_ON_DATA_ACCESS | RECALL_ON_OPEN | OFFLINE
_SF_DATALESS = 0x40000000                                     # macOS
LOI_FFPROBE = {}                                              # đường → lý do tiếng Việt lần ffprobe hỏng gần nhất

def duong_co_that(p):
    """1.4.0: đường dẫn người dùng / AI đưa → đường CÓ THẬT trên đĩa | None. Thử nguyên dạng, NFC, NFD, rồi dò TỪNG thư mục một so theo
    NFC — tên lưu bằng dấu tổ hợp (NFD: chép từ macOS, một số ổ ngoài / phần mềm) mà chuỗi nhận vào đã thành dấu liền (NFC), hoặc đường
    trộn hai dạng (vd «Video thô» NFC nhưng «MÁY TÍNH 2» NFD). NTFS / APFS phân biệt hai dạng nên os.path.exists(bản NFC) = False."""
    if not isinstance(p, str) or not p:
        return None
    for x in dict.fromkeys((p, unicodedata.normalize("NFC", p), unicodedata.normalize("NFD", p))):
        if os.path.exists(x):
            return x
    try:
        a = os.path.abspath(p)
    except (TypeError, ValueError):
        return None
    goc, phan = a, []
    while True:
        cha, ten = os.path.split(goc)
        if not ten:
            break
        phan.append(ten)
        goc = cha
    cur = goc
    for ten in reversed(phan):
        thu = os.path.join(cur, ten)
        if os.path.exists(thu):
            cur = thu
            continue
        k = unicodedata.normalize("NFC", ten).casefold()
        try:
            ds = os.listdir(cur)
        except OSError:
            return None
        khop = [x for x in ds if unicodedata.normalize("NFC", x) == unicodedata.normalize("NFC", ten)] or \
               [x for x in ds if unicodedata.normalize("NFC", x).casefold() == k]
        if not khop:
            return None
        cur = os.path.join(cur, khop[0])
    return cur if os.path.exists(cur) else None


def tep_tren_may(p):
    """→ (True, "") khi tệp có sẵn trên ổ máy; (False, lời tiếng Việt) khi không mở được hoặc là tệp CHỈ TRÊN MÂY chưa tải về."""
    try:
        st = os.stat(p)
    except OSError as ex:
        return False, f"không mở được tệp ({type(ex).__name__})"
    if os.name == "nt" and getattr(st, "st_file_attributes", 0) & _THUOC_TINH_MAY:
        return False, ("tệp đang ở OneDrive / ổ đám mây, CHƯA có trên máy — bấm chuột phải vào tệp → «Luôn giữ trên thiết bị này» "
                       "rồi chờ tải xong, hoặc chép tệp vào một thư mục trên ổ máy")
    if sys.platform == "darwin" and getattr(st, "st_flags", 0) & _SF_DATALESS:
        return False, "tệp đang ở iCloud Drive, CHƯA tải về máy — bấm biểu tượng tải xuống trong Finder hoặc chép tệp vào ổ máy"
    return True, ""


def ly_do_ffprobe(p):
    """lý do (tiếng Việt) lần ffprobe(p) gần nhất trả None trong tiến trình này | None"""
    return LOI_FFPROBE.get(str(p))


def ffprobe(p, timeout=None):
    """→ {"duong","dai","w","h","fps","co_am"} | None khi không đọc được (lý do: ly_do_ffprobe(p)).
    1.2.23 (T2-13): KHÔNG ném lỗi nữa (người gọi vẫn viết `C.ffprobe(x) or {}`) và có HẠN (mặc định 60 s; tệp > 1 GB: 120 s) — tệp chỉ trên
    mây / ổ mạng / USB rút giữa chừng không còn treo lệnh hay làm sập cả lượt xuất CapCut."""
    k = str(p or "")
    try:
        co = os.path.getsize(k)
    except OSError as ex:
        LOI_FFPROBE[k] = f"không đọc được tệp {os.path.basename(k) or k!r} ({type(ex).__name__})"
        return None
    co_san, ly_may = tep_tren_may(k)
    han = float(timeout or (120 if co > (1 << 30) else 60))
    r = sh(["ffprobe", "-v", "error", "-show_entries",
            "format=duration:stream=codec_type,width,height,r_frame_rate,avg_frame_rate:stream_side_data=rotation:stream_tags=rotate",
            "-of", "json", k], kiem=False, timeout=han)
    if r.returncode:
        if r.returncode == 124:
            ly = f"ffprobe đọc {os.path.basename(k)} quá {int(han)} s mà chưa xong" + (f" — {ly_may}" if not co_san else
                 " (ổ mạng / USB chậm hoặc vừa bị rút?) — chép tệp vào ổ máy rồi thử lại")
        elif r.returncode == 127:
            ly = "không chạy được ffprobe — cài lại ffmpeg (Bác sĩ Studio)"
        else:
            ly = (f"tệp {os.path.basename(k)} không đọc được như video (ffprobe mã {r.returncode}: {' '.join((r.stderr or '').split())[-200:]})"
                  + (f" — {ly_may}" if not co_san else ""))
        LOI_FFPROBE[k] = ly
        return None
    try:
        j = json.loads(r.stdout or "")
    except ValueError as ex:
        LOI_FFPROBE[k] = f"ffprobe trả dữ liệu hỏng cho {os.path.basename(k)} ({type(ex).__name__})"
        return None
    LOI_FFPROBE.pop(k, None)
    v = next((s for s in j.get("streams", []) if s.get("codec_type") == "video"), {})

    def _fps(x):
        try:
            a, b = (x or "0/0").split("/")
            return float(a) / float(b) if float(b) else 0.0
        except (ValueError, ZeroDivisionError):
            return 0.0
    fps = _fps(v.get("avg_frame_rate")) or _fps(v.get("r_frame_rate")) or 30.0     # 1.2.13: VFR điện thoại → khung TRUNG BÌNH
    w, h = v.get("width"), v.get("height")
    xoay = [abs(int(float(d.get("rotation", 0) or 0))) for d in (v.get("side_data_list") or [])]
    xoay.append(abs(int(float((v.get("tags") or {}).get("rotate", 0) or 0))))
    if any(x % 180 == 90 for x in xoay):                                             # 1.2.13: video xoay → khổ HIỂN THỊ
        w, h = h, w
    try:
        dai = float((j.get("format") or {}).get("duration") or 0)
    except (TypeError, ValueError):
        dai = 0.0
    return {"duong": p, "dai": dai, "w": w, "h": h,
            "fps": round(min(fps, 120.0), 3), "co_am": any(s.get("codec_type") == "audio" for s in j.get("streams", []))}
