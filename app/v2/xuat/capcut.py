# -*- coding: utf-8 -*-
"""XUẤT PROJECT CAPCUT — GENoS Studio.

Từ một dự án đã dựng xong (4-dung/nhat-ky-dung.json), sinh một project CapCut (bản quốc tế, PC) mở được và SỬA được:
  - Track video chính : clip GỐC cắt đúng từng đoạn kịch bản + keyframe camera (zoom/lia) — sửa nhịp cắt thoải mái.
  - Track "Khung"     : các đoạn lớp khung (cảnh trám, màn hình lồng, chuyển cảnh) dựng sẵn — clip đặc, xoá/dời được.
  - Track "Đồ hoạ"    : MỖI hiệu ứng chữ / thẻ / đồ hoạ = một clip TRONG SUỐT riêng (ProRes 4444), giữ đúng hình bản Studio.
  - Track chữ ẩn      : bản CHỮ CAPCUT THẬT của từng hiệu ứng chữ (đang ẩn) — bật lên để thay chữ / đổi font.
  - Track phụ đề      : chữ CapCut thật theo lời, đúng font / màu / vị trí — sửa chính tả trực tiếp.
  - Track nhạc + SFX  : file thật trong kho, đúng thời điểm và mức âm.
  - Track tham chiếu  : bản Studio đã dựng (ẩn, tắt tiếng) để so.

CapCut 9.x chỉ nhận project "gieo" từ một project THẬT do chính app tạo → dùng mẫu ở <STUDIO_DATA>/capcut-mau
(tự chép từ project mới nhất trong thư mục project của CapCut nếu chưa có). CapCut 10.x hiện từ chối project do tool ghi.

1.2.21 (rà soát #18): mẫu gieo CHỈ chép tệp json/cấu hình (không Resources/, vật liệu, ảnh bìa của khách); draft_root_path cũng
posix; keyframes/relationships/extra_info/draft_materials của mẫu được rỗng hoá (không còn id treo); clip .mov đặt tên theo
BĂM NỘI DUNG concat (sửa khung → tên mới, không còn cache theo mtime), .mov cũ không dùng bị xoá, danh sách ghi vào
7-capcut/.da-xuat để dọn rác (studio/don_rac.py) xoá do-hoa/ sau khi khách xác nhận; lớp Preset (hoạt ảnh chữ CapCut do AI
chọn trong ke-hoach.capcut) được gọi cho phụ đề; viền phụ đề lấy từ lớp / quyết định kênh, không còn hằng #000000 0.08;
Linux: CapCut không có bản Linux → chỉ ra gói tách lớp; ffmpeg dài đi qua v3/chung.chay_ffmpeg (tiến độ + watchdog) nếu có.
1.2.21 (B2) lớp SAU NGƯỜI: sprite không còn nướng mặt nạ (B1) → thêm clip "nguoi-<băm>.mov" = người cắt từ base bằng alpha-tl
(alphamerge, ProRes 4444, chỉ khoảng hợp của các lớp sau người), track "Người (cắt từ base)" nằm TRÊN các track "Sau người n"
và DƯỚI "Đồ hoạ n" + phụ đề; capcut.json["nguoi"] = {mov, tu, den, mb}; không có alpha-tl → xếp như lớp thường + loi_xuat.sau_nguoi.
ĐỀ XUẤT (chưa đổi, giữ an toàn): .mov ProRes 4444 0,5–1,5 GB/dự án — bản sau cân nhắc qtrle/png-alpha hoặc ProRes 4444 ở 540p
khi khung ≤ 1080 (CapCut tự phóng), giảm ~60–70 %.

1.2.23 (T2-01): mọi đầu ra ffmpeg (.mov đồ hoạ / người, am-thanh.wav) ghi vào <đích>.<pid>.tmp.<đuôi> rồi os.replace khi mã 0 và
ffprobe đọc được thời lượng khớp; bộ đệm chỉ hợp lệ khi ffprobe đọc ra thời lượng khớp (±1 khung) — tệp ghi dở của lần bị ngắt bị xoá,
dựng lại, không bao giờ thành cache hỏng vĩnh viễn; đầu mỗi lần xuất dọn tệp tạm cũ.
1.2.23 (D-17): khoá chống hai lần xuất chồng nhau (7-capcut/.dang-xuat.json, kiêm nhịp tim: bước + lúc), kiểm ổ trống trước mỗi clip
ProRes (theo tỉ lệ byte đo thật), vẽ lại sprite theo dõi bằng nhịp (không trần giờ cứng) và khi treo thì giết CẢ CÂY tiến trình;
Windows: st.py capcut gắn tiến trình vào Job Object KILL_ON_JOB_CLOSE — bị giết thì python vẽ sprite + ffmpeg con chết theo.
1.2.23 (T2-17): project dựng trong <thư mục CapCut>/.studio-tam-<uuid> (ẩn), JSON đọc lại được mới đổi tên sang tên cuối; bản tạm dở của
lần trước (tiến trình đã chết) bị dọn. 1.2.23 (D-19): phụ đề không có cỡ/màu từ lớp / quyết định kênh → xuất thành clip đồ hoạ đúng
từng điểm ảnh (không tự gắn 58 px / #FFFFFF) + loi_xuat; AI không chọn hoạt ảnh phụ đề → không gắn (bỏ "Aparición" mặc định).
1.2.23 (D-18): gỡ tu_xuat() (không nơi gọi — Studio không tự xuất CapCut lúc dựng).
1.4.2: (L06-7) xuất CapCut KHÔNG thay dung/thanh-pham.mp4 — vẽ lại sprite chạy dung.dung (luôn nối lại thành phẩm); bản dựng lại
được dời sang 7-capcut/thanh-pham-capcut.mp4 (project CapCut lấy âm thanh từ đó), bản đã dựng/đã giao trả về chỗ cũ.
(L06-9) tên project mặc định «GENoS Studio <tên>», HUONG-DAN ghi GENoS Studio; bìa project = bìa chính khách chọn khi giao
(giao/bia-chon.json). (L06-10) nguồn fps lẻ (23,976 / 29,97 / 59,94): clip ffmpeg giữ fps lẻ khớp video nền; riêng trường "fps"
của draft CapCut vẫn ghi số nguyên (mọi draft CapCut thật trên máy thử đều 30.0 — chưa kiểm được CapCut nhận fps lẻ) + ghi chú trong
capcut.json; vị trí clip tính theo micro-giây nên không lệch thời gian.

    python v2/xuat/capcut.py <thư mục dự án> [--ten "Tên project"] [--khong-do-hoa]
"""
import copy, glob, hashlib, json, math, os, platform, re, shutil, signal, subprocess, sys, threading, time, uuid

V2 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if V2 not in sys.path:
    sys.path.insert(0, V2)
import chung as C  # noqa: E402

WIN = os.name == "nt"
MAC = platform.system() == "Darwin"
LINUX = not WIN and not MAC                       # 1.2.21: CapCut không có bản Linux
HERE = os.path.dirname(os.path.abspath(__file__))
_C3 = None


def _c3():
    """v3/chung nạp dưới tên riêng (v2/chung đã chiếm tên `chung`) — lấy chay_ffmpeg (A1 1.2.21) + duong('ffmpeg'); thiếu → None"""
    global _C3
    if _C3 is None:
        try:
            import importlib.util
            p = os.path.join(os.path.dirname(V2), "v3", "chung.py")
            spec = importlib.util.spec_from_file_location("v3_chung_capcut", p)
            m = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(m)
            _C3 = m
        except Exception:
            _C3 = False
    return _C3 or None


def _ffmpeg_exe():
    c3 = _c3()
    try:
        return c3.duong("ffmpeg") if c3 else (shutil.which("ffmpeg") or "ffmpeg")
    except Exception:
        return shutil.which("ffmpeg") or "ffmpeg"


def _chay_ffmpeg(args, du_an, buoc, dai=None):
    """ffmpeg dài → v3/chung.chay_ffmpeg (tiến độ, watchdog treo, nhớ lỗi hwaccel) nếu A1 đã có; dự phòng chung.sh / subprocess.
    → (mã, stderr)"""
    cmd = [_ffmpeg_exe(), "-y", "-v", "error", *args]
    c3 = _c3()
    ham = getattr(c3, "chay_ffmpeg", None) if c3 else None
    if ham:
        try:
            kq = ham(cmd, du_an, buoc, dur=dai)
            ma, err = (kq if isinstance(kq, (tuple, list)) and len(kq) >= 2 else (kq, ""))
            return int(ma or 0), str(err or "")
        except TypeError:
            pass                                                 # chữ ký khác → dự phòng
    sh = getattr(c3, "sh", None) if c3 else None
    if sh:
        try:
            ma, _, err = sh(cmd, timeout=3600)
            return int(ma), err
        except Exception:
            pass
    r = subprocess.run(cmd, capture_output=True, creationflags=0x08000000 if WIN else 0)
    return r.returncode, r.stderr.decode("utf-8", "replace")


def _bam_tep(p, n=10):
    """sha256[:n] NỘI DUNG tệp — khung đổi → tên .mov đổi. 1.2.21 (B2): tệp .ffconcat băm thêm size+mtime của TỪNG PNG nó liệt kê
    (lop.ffconcat chỉ ghi k0000N.png + thời lượng → hai lớp chữ khác nhau cùng số khung từng trùng băm, đổi chữ trúng cache cũ)."""
    h = hashlib.sha256()
    try:
        with open(p, "rb") as f:
            for khoi in iter(lambda: f.read(1 << 20), b""):
                h.update(khoi)
        if str(p).lower().endswith(".ffconcat"):
            goc = os.path.dirname(os.path.abspath(p))
            for dong in open(p, encoding="utf-8", errors="replace"):
                m = re.match(r"\s*file\s+'(.+?)'\s*$", dong) or re.match(r"\s*file\s+(\S+)\s*$", dong)
                if m:
                    try:
                        st = os.stat(os.path.join(goc, m.group(1)))
                        h.update(f"|{st.st_size}|{int(st.st_mtime)}".encode("utf-8"))
                    except OSError:
                        h.update(b"|?")
    except OSError:
        h.update(str(p).encode("utf-8"))
    return h.hexdigest()[:n]


# ───────────────────────── 1.2.23 (T2-01): ghi ffmpeg an toàn + bộ đệm kiểm bằng ffprobe
def _do_dai(p, luong=None):
    """thời lượng (giây) ffprobe đọc được của tệp p — luong="a:0" đọc thời lượng luồng tiếng (lùi về thời lượng tệp).
    Tệp ghi dở (thiếu moov), hỏng, không có → None. KHÔNG ném lỗi (khác v2/chung.ffprobe)."""
    if not p or not os.path.isfile(p):
        return None
    exe = _ffmpeg_exe()
    d, b = os.path.split(exe)
    fp = os.path.join(d, b.replace("ffmpeg", "ffprobe")) if d and "ffmpeg" in b else (shutil.which("ffprobe") or "ffprobe")
    if not os.path.isfile(fp):
        fp = shutil.which("ffprobe") or "ffprobe"
    cmd = [fp, "-v", "error"] + (["-select_streams", luong, "-show_entries", "stream=duration:format=duration"] if luong
                                 else ["-show_entries", "format=duration"]) + ["-of", "json", p]
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=120, creationflags=0x08000000 if WIN else 0)
        if r.returncode:
            return None
        j = json.loads(r.stdout.decode("utf-8", "replace") or "{}")
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return None
    for s in (j.get("streams") or []):
        try:
            v = float(s.get("duration"))
            if v > 0:
                return v
        except (TypeError, ValueError):
            pass
    try:
        v = float((j.get("format") or {}).get("duration"))
        return v if v > 0 else None
    except (TypeError, ValueError):
        return None


def _khop_dai(that, dai, fps, sai=None):
    """thời lượng đo được khớp thời lượng cần (±1 khung + sai số làm tròn của container; `sai` = sai số giây riêng, vd tiếng AAC)"""
    if that is None:
        return False
    if not dai or dai <= 0:
        return that > 0
    return abs(float(that) - float(dai)) <= (sai if sai is not None else 1.0 / max(float(fps or 30), 1.0) + 0.02)


def _cache_dung(dich, dai, fps):
    """bộ đệm .mov chỉ dùng lại khi ffprobe đọc được và thời lượng khớp. Không khớp / ghi dở → xoá (để dựng lại), trả False."""
    if not os.path.exists(dich):
        return False
    if _khop_dai(_do_dai(dich), dai, fps):
        return True
    print(f"  · bộ đệm {os.path.basename(dich)} hỏng / ghi dở (lần trước bị ngắt) → xoá, dựng lại")
    try:
        os.remove(dich)
    except OSError as e:
        print(f"  ! không xoá được bộ đệm hỏng {dich}: {e}")
    return False


def _ten_tam(dich):
    """<đích>.<pid>.tmp<đuôi> — giữ đuôi để ffmpeg chọn đúng định dạng; dọn bằng _don_tam"""
    return f"{dich}.{os.getpid()}.tmp{os.path.splitext(dich)[1]}"


_MAU_TAM = re.compile(r"\.\d+\.tmp\.(mov|wav)$", re.I)


def _don_tam(thu, tuoi_giay=120):
    """xoá tệp tạm ffmpeg của lần xuất bị ngắt (<tên>.<pid>.tmp.mov|wav) đã không được chạm quá tuoi_giay giây
    (tệp của lần xuất khác đang ghi có mtime mới → giữ). → số tệp đã xoá"""
    n = 0
    try:
        ds = os.listdir(thu)
    except OSError:
        return 0
    for t in ds:
        if not _MAU_TAM.search(t):
            continue
        p = os.path.join(thu, t)
        try:
            if os.path.isfile(p) and time.time() - os.path.getmtime(p) > tuoi_giay:
                os.remove(p); n += 1
        except OSError as e:
            print(f"  ! không dọn được tệp tạm {p}: {e}")
    return n


def _thoat_loc(p):
    """1.2.24: đường tệp → giá trị tùy chọn filter ffmpeg đặt trong nháy đơn (Windows: thoát dấu hai chấm của ổ đĩa; nháy đơn trong tên cũng thoát)"""
    return p.replace(chr(92), "/").replace(":", chr(92) + ":").replace("'", "'" + chr(92) + "''")


def _ghi_ffmpeg(args, dich, du_an, buoc, dai, fps=None, kiem_dai=True, sai=None):
    """chạy ffmpeg với `args` (chưa có tệp ra) → ghi <dich>.<pid>.tmp.* rồi os.replace sang `dich` CHỈ khi mã 0 và ffprobe đọc được
    thời lượng (khớp `dai` nếu kiem_dai). Hỏng → xoá tệp tạm, `dich` cũ không bị đụng. → (True, "") | (False, lỗi)"""
    tam = _ten_tam(dich)
    try:
        ma, err = _chay_ffmpeg([*args, tam], du_an, buoc, dai)
        that = _do_dai(tam, "a:0" if dich.lower().endswith(".wav") else None) if not ma else None
        if ma:
            return False, (err or f"ffmpeg mã {ma}").strip()[-300:]
        if that is None:
            return False, "ffmpeg xong nhưng ffprobe không đọc được tệp ra (ghi dở / ổ đầy?)"
        if kiem_dai and not _khop_dai(that, dai, fps, sai):
            return False, f"tệp ra dài {that:.3f}s, cần {float(dai):.3f}s"
        for i in range(10):                               # Windows: tệp đích đang bị đọc (CapCut / quét virus) → thử lại
            try:
                os.replace(tam, dich)
                break
            except PermissionError:
                if i == 9:
                    raise
                time.sleep(0.2 * (i + 1))
        return True, ""
    finally:
        if os.path.exists(tam):
            try:
                os.remove(tam)
            except OSError as e:
                print(f"  ! không xoá được tệp tạm {tam}: {e}")


def _probe(p):
    """v2/chung.ffprobe (1.2.23 T2-13: có hạn, không ném lỗi): tệp hỏng / quá hạn / chỉ trên mây → None + in lý do (bên gọi báo rõ)"""
    try:
        info = C.ffprobe(p)
    except Exception as e:                                  # phòng thủ: chung cũ còn ném
        print(f"  ! ffprobe không đọc được {p}: {str(e).strip().splitlines()[-1][:200] if str(e).strip() else type(e).__name__}")
        return None
    if not info:
        ly = getattr(C, "ly_do_ffprobe", lambda _p: None)(p)
        print(f"  ! ffprobe không đọc được {p}: {ly or 'không rõ lý do'}")
    return info


# ───────────────────────── 1.2.23 (D-17): ổ trống, khoá chống chạy chồng, nhịp tim, giết cả cây tiến trình
_TI_LE_PRORES = [0.66]          # byte / (điểm ảnh × khung) — khởi đầu = cận trên ProRes 4444 (~5,3 bit/điểm); sau mỗi clip thay bằng số đo thật


def _o_trong_gb(p):
    try:
        d = p if os.path.isdir(p) else os.path.dirname(os.path.abspath(p))
        while d and not os.path.exists(d):
            d = os.path.dirname(d)
        return shutil.disk_usage(d).free / 1e9
    except OSError:
        return None


def _kiem_o(thu, w, h, fps, dai, ten):
    """trước khi ghi một clip ProRes: ổ phải còn ≥ cỡ ước (theo tỉ lệ đo thật) + 2 GB (cùng sàn với kiểm ổ lúc dựng). Thiếu → dừng, báo rõ."""
    trong = _o_trong_gb(thu)
    if trong is None:
        return
    uoc = max(1, int(w)) * max(1, int(h)) * max(1.0, float(fps)) * max(0.0, float(dai)) * _TI_LE_PRORES[0] / 1e9
    if trong < uoc + 2.0:
        raise SystemExit(f"Ổ chứa dự án sắp đầy: còn {trong:.1f} GB, clip {ten} cần khoảng {uoc:.1f} GB (+2 GB chừa cho máy). "
                         f"Giải phóng ổ ({thu}) rồi xuất CapCut lại — phần đã xuất được giữ, không làm lại.")


def _ghi_ti_le(p, w, h, fps, dai):
    """sau mỗi clip ProRes: tỉ lệ byte/(điểm ảnh × khung) đo thật — lần đầu thay cận trên, sau đó lấy lớn nhất đã đo"""
    try:
        r = os.path.getsize(p) / (max(1.0, float(fps) * float(dai)) * max(1, int(w)) * max(1, int(h)))
    except (OSError, ValueError, ZeroDivisionError):
        return
    _TI_LE_PRORES[0] = r if not _TI_LE_PRORES[1:] else max(_TI_LE_PRORES[0], r)
    if not _TI_LE_PRORES[1:]:
        _TI_LE_PRORES.append(True)                         # đã có số đo thật


def _pid_song(pid):
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return False
    if pid <= 0:
        return False
    if WIN:
        import ctypes
        k32 = ctypes.windll.kernel32
        h = k32.OpenProcess(0x1000, False, pid)          # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        try:
            ma = ctypes.c_ulong()
            return bool(k32.GetExitCodeProcess(h, ctypes.byref(ma))) and ma.value == 259      # STILL_ACTIVE
        finally:
            k32.CloseHandle(h)
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False


def _tg_tao(pid):
    """thời điểm (epoch giây) tiến trình `pid` được TẠO — để nhận ra PID đã bị hệ điều hành cấp lại cho tiến trình khác
    (Windows tái dùng PID rất nhanh; máy tắt/sập để lại khoá cũ). Không đọc được → None (bên gọi dựa vào nhịp tim)."""
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return None
    if pid <= 0:
        return None
    if WIN:
        try:
            import ctypes
            from ctypes import wintypes
            k32 = ctypes.WinDLL("kernel32", use_last_error=True)
            k32.OpenProcess.restype = wintypes.HANDLE
            k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
            k32.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(wintypes.FILETIME)] * 4
            k32.GetProcessTimes.restype = wintypes.BOOL
            k32.CloseHandle.argtypes = [wintypes.HANDLE]
            h = k32.OpenProcess(0x1000, False, pid)              # PROCESS_QUERY_LIMITED_INFORMATION
            if not h:
                return None
            try:
                ft = [wintypes.FILETIME() for _ in range(4)]
                if not k32.GetProcessTimes(h, *[ctypes.byref(f) for f in ft]):
                    return None
                v = (ft[0].dwHighDateTime << 32) | ft[0].dwLowDateTime     # 100 ns kể từ 1601-01-01 UTC
                return v / 1e7 - 11644473600.0 if v else None
            finally:
                k32.CloseHandle(h)
        except (OSError, AttributeError, ValueError) as e:
            print(f"  ! không đọc được thời điểm tạo tiến trình {pid}: {e}")
            return None
    try:                                                         # macOS: etime = [[dd-]hh:]mm:ss đã chạy (không phụ thuộc ngôn ngữ máy)
        r = subprocess.run(["ps", "-o", "etime=", "-p", str(pid)], capture_output=True, timeout=10,
                           env=dict(os.environ, LC_ALL="C"))
        t = r.stdout.decode("ascii", "replace").strip()
        if r.returncode or not t:
            return None
        ngay, _, hms = t.rpartition("-")
        so = [int(x) for x in hms.split(":")]
        giay = sum(v * m for v, m in zip(reversed(so), (1, 60, 3600))) + (int(ngay) * 86400 if ngay else 0)
        return time.time() - giay
    except (OSError, ValueError, subprocess.TimeoutExpired) as e:
        print(f"  ! không đọc được thời điểm tạo tiến trình {pid}: {e}")
        return None


class _Khoa:
    """7-capcut/.dang-xuat.json = khoá chống hai lần xuất chồng nhau + NHỊP TIM cho Studio đọc:
    {pid, tao (thời điểm tạo tiến trình giữ khoá), bat_dau, luc (lần cuối CÓ TIẾN ĐỘ), song (lần cuối tiến trình còn sống báo về),
     buoc, xong, tong}.
    1.2.23 (D-17 vòng 2): khoá CŨ được lấy lại khi: pid đã chết · pid còn sống nhưng là tiến trình KHÁC (tạo sau lúc khoá được ghi —
    máy sập/tắt, Windows cấp lại PID) · không đọc được thời điểm tạo và nhịp `song` đã im quá KHOA_CU_GIAY. Chỉ khi chắc là lần xuất
    cũ VẪN đang chạy mới dừng, báo rõ.
    Trong lúc một lệnh dài chạy (ffmpeg clip người / am-thanh.wav video 60 phút, vẽ lại sprite) một luồng nền mỗi NHIP_GIAY giây:
    luôn ghi `song`; ghi `luc` khi nhat-ky.txt của dự án hoặc tệp tạm ffmpeg (*.tmp.*) trong 7-capcut ĐỔI (= có tiến độ thật)."""
    NHIP_GIAY = 10.0
    KHOA_CU_GIAY = 180.0
    LECH_TAO_GIAY = 2.0

    def __init__(self, ra_dir, du_an=None):
        self.p = os.path.join(ra_dir, ".dang-xuat.json")
        self.ra_dir = ra_dir
        self.du_an = du_an or os.path.dirname(os.path.abspath(ra_dir))
        self.bd = time.time()
        self.tao = None
        self._k = threading.Lock()
        self._dung = threading.Event()
        self._luong = None
        self._tt = {"buoc": None, "xong": None, "tong": None, "luc": self.bd, "con_pid": None, "con_pgid": None}

    def _cu_con_chay(self, cu):
        """khoá `cu` của tiến trình khác — lần xuất đó CÒN chạy thật không? → (True|False, lý do lấy lại khi False)"""
        pid = cu.get("pid")
        if not _pid_song(pid):
            return False, f"tiến trình {pid} đã dừng"
        moc_tao = cu.get("tao")
        moc_khoa = cu.get("bat_dau") or cu.get("luc")
        tao = _tg_tao(pid)
        if tao is not None:
            try:
                if moc_tao is not None and abs(tao - float(moc_tao)) > self.LECH_TAO_GIAY:
                    return False, f"PID {pid} giờ là một tiến trình khác (máy đã tắt/khởi động lại)"
                if moc_tao is None and moc_khoa is not None and tao > float(moc_khoa) + self.LECH_TAO_GIAY:
                    return False, f"PID {pid} giờ là một tiến trình khác, tạo sau lúc khoá được ghi (máy đã tắt/khởi động lại)"
            except (TypeError, ValueError):
                pass
            return True, ""
        try:
            im = time.time() - float(cu.get("song") or cu.get("luc") or 0)
        except (TypeError, ValueError):
            im = float("inf")
        if im > self.KHOA_CU_GIAY:
            return False, f"không xác minh được tiến trình {pid} và khoá đã im {int(im)} giây"
        return True, ""

    CHAN_CU_GIAY = 30.0          # tệp chắn (đọc–xét–ghi khoá) cũ hơn ngần này = tiến trình giữ chắn đã chết giữa chừng → gỡ
    CHAN_CHO_GIAY = 20.0         # chờ tối đa tiến trình khác đang xét khoá

    def _lay_chan(self):
        """1.2.23 (D-17 vòng 3): vùng ĐỌC–XÉT–GHI khoá chạy NGUYÊN TỬ giữa các tiến trình — tệp chắn `.dang-xuat.chan` tạo bằng
        O_CREAT|O_EXCL (hai lần xuất bắt đầu cùng lúc: chỉ một bên vào xét, bên kia chờ rồi đọc khoá MỚI ghi → bị chặn).
        Trước: đọc rồi ghi không nguyên tử → hai tiến trình cùng thấy 'không có khoá' và cùng chạy chồng."""
        q = self.p[:-len(".json")] + ".chan"
        het = time.time() + self.CHAN_CHO_GIAY
        while True:
            try:
                fd = os.open(q, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(fd, str(os.getpid()).encode("ascii"))
                os.close(fd)
                return q
            except FileExistsError:
                try:
                    if time.time() - os.path.getmtime(q) > self.CHAN_CU_GIAY:
                        os.remove(q)                             # tiến trình giữ chắn chết giữa lúc xét (máy sập) → gỡ, thử lại
                        continue
                except OSError:
                    continue
                if time.time() > het:
                    raise SystemExit(f"Không vào được khoá xuất CapCut ({q} bị giữ quá {int(self.CHAN_CHO_GIAY)} giây) — "
                                     "có lần xuất khác đang bắt đầu; chờ một lát rồi xuất lại.")
                time.sleep(0.2)

    def __enter__(self):
        os.makedirs(self.ra_dir, exist_ok=True)
        chan = self._lay_chan()
        try:
            try:
                with open(self.p, encoding="utf-8") as f:
                    cu = json.load(f)
            except FileNotFoundError:
                cu = None
            except (OSError, ValueError) as e:                       # tệp hỏng (máy sập giữa lúc ghi, ổ lỗi) → không chặn, ghi lại
                print(f"  · khoá xuất CapCut hỏng ({self.p}: {type(e).__name__}) — ghi lại")
                cu = None
            if isinstance(cu, dict) and cu.get("pid") and cu.get("pid") != os.getpid():
                con, ly_do = self._cu_con_chay(cu)
                if con:
                    try:
                        im = int(time.time() - float(cu.get("luc") or time.time()))
                    except (TypeError, ValueError):
                        im = 0
                    raise SystemExit(f"Đang có một lần xuất CapCut khác cho dự án này (tiến trình {cu.get('pid')}, bước «{cu.get('buoc') or '?'}», "
                                     f"tiến độ cập nhật {im} giây trước) — chờ lần đó xong rồi mới xuất lại.")
                print(f"  · lần xuất CapCut trước bị ngắt ở bước «{cu.get('buoc') or '?'}» ({ly_do}) — lấy lại khoá, làm tiếp, phần đã xong được dùng lại")
            elif cu is not None and not isinstance(cu, dict):
                print(f"  · khoá xuất CapCut sai dạng ({self.p}) — ghi lại")
            self.tao = _tg_tao(os.getpid())
            self.nhip("bắt đầu")
        finally:
            try:
                os.remove(chan)
            except OSError as e:
                print(f"  ! không gỡ được tệp chắn khoá CapCut {chan}: {e}")
        self._luong = threading.Thread(target=self._chay_nen, name="nhip-tim-capcut", daemon=True)
        self._luong.start()
        return self

    def con(self, pid):
        """1.2.23 (D-17 vòng 3): ghi pid tiến trình con đang chạy (vẽ sprite) vào khoá — macOS con ở nhóm tiến trình riêng (pgid = pid),
        Studio cần dừng thì killpg được nhóm đó; None = con đã xong."""
        self._ghi(con_pid=pid, con_pgid=(pid if (pid and not WIN) else None))

    def _dau_tien_do(self):
        """dấu hiệu tiến độ thật trên đĩa: mtime nhat-ky.txt + cỡ/mtime các tệp tạm ffmpeg đang ghi"""
        g = glob.escape(self.ra_dir)
        dau = []
        for q in [os.path.join(self.du_an, "nhat-ky.txt"), *glob.glob(os.path.join(g, "*.tmp.*")), *glob.glob(os.path.join(g, "*", "*.tmp.*"))]:
            try:
                st = os.stat(q)
                dau.append((q, st.st_size, st.st_mtime))
            except OSError:
                pass
        return tuple(sorted(dau))

    def _chay_nen(self):
        cu = self._dau_tien_do()
        while not self._dung.wait(self.NHIP_GIAY):
            moi = self._dau_tien_do()
            self._ghi(tien=moi != cu)
            cu = moi

    def _ghi(self, tien=False, **doi):
        with self._k:
            if self._dung.is_set() and not doi:
                return
            self._tt.update(doi)
            now = time.time()
            if tien or doi:
                self._tt["luc"] = now
            try:
                C.ghi(self.p, {"pid": os.getpid(), "tao": self.tao, "bat_dau": int(self.bd), "luc": self._tt["luc"], "song": now,
                               "buoc": self._tt["buoc"], "xong": self._tt["xong"], "tong": self._tt["tong"],
                               "con_pid": self._tt["con_pid"], "con_pgid": self._tt["con_pgid"]})
            except OSError as e:
                print(f"  ! không ghi được nhịp tim xuất CapCut ({self.p}): {e}")

    def nhip(self, buoc, xong=None, tong=None):
        self._ghi(buoc=buoc, xong=xong, tong=tong)

    def __exit__(self, *a):
        self._dung.set()
        if self._luong:
            self._luong.join(timeout=self.NHIP_GIAY + 5)
        with self._k:
            try:
                if os.path.exists(self.p) and (C.doc(self.p, {}) or {}).get("pid") == os.getpid():
                    os.remove(self.p)
            except OSError as e:
                print(f"  ! không gỡ được khoá xuất CapCut {self.p}: {e}")
        return False


_JOB = [None]


def gan_job_tien_trinh():
    """Windows: gắn tiến trình HIỆN TẠI vào Job Object KILL_ON_JOB_CLOSE — mọi tiến trình con/cháu (python vẽ sprite, ffmpeg) nằm trong job;
    tiến trình này bị giết (Studio hết giờ, tắt Studio) → job đóng → cả cây chết theo, không còn ffmpeg mồ côi ghi ổ.
    macOS: không có Job Object — con vẽ sprite chạy nhóm tiến trình riêng và bị giết cả nhóm khi treo (_chay_theo_doi). → True|False"""
    if not WIN or _JOB[0]:
        return bool(_JOB[0])
    try:
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CreateJobObjectW.restype = wintypes.HANDLE
        k32.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
        k32.GetCurrentProcess.restype = wintypes.HANDLE            # giả handle -1: phải khai argtypes HANDLE, không thì tràn số int
        k32.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
        k32.SetInformationJobObject.restype = wintypes.BOOL
        k32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
        k32.AssignProcessToJobObject.restype = wintypes.BOOL

        class _BASIC(ctypes.Structure):
            _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64), ("LimitFlags", wintypes.DWORD),
                        ("MinimumWorkingSetSize", ctypes.c_size_t), ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                        ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD), ("SchedulingClass", wintypes.DWORD)]

        class _IO(ctypes.Structure):
            _fields_ = [(t, ctypes.c_uint64) for t in ("R", "W", "O", "RB", "WB", "OB")]

        class _EXT(ctypes.Structure):
            _fields_ = [("Basic", _BASIC), ("Io", _IO), ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                        ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]
        job = k32.CreateJobObjectW(None, None)
        if not job:
            raise OSError(ctypes.get_last_error(), "CreateJobObject")
        info = _EXT()
        info.Basic.LimitFlags = 0x2000 | 0x800            # KILL_ON_JOB_CLOSE | BREAKAWAY_OK (tiến trình con tự xin tách thì vẫn được)
        if not k32.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info)):
            raise OSError(ctypes.get_last_error(), "SetInformationJobObject")
        if not k32.AssignProcessToJobObject(job, k32.GetCurrentProcess()):
            raise OSError(ctypes.get_last_error(), "AssignProcessToJobObject")
        _JOB[0] = job                                      # giữ handle tới khi tiến trình kết thúc
        return True
    except Exception as e:
        print(f"  ! không gắn được Job Object (tiến trình con có thể còn chạy nếu xuất bị giết giữa chừng): {e}")
        return False


def _giet_cay(p):
    """giết tiến trình p và MỌI tiến trình con/cháu của nó"""
    try:
        if WIN:
            subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True, timeout=60, creationflags=0x08000000)
        else:
            os.killpg(os.getpgid(p.pid), signal.SIGKILL)
    except (OSError, subprocess.TimeoutExpired) as e:
        print(f"  ! taskkill/killpg lỗi ({e}) — giết tiến trình chính")
    try:
        p.kill()
    except OSError:
        pass


# 1.2.23 (D-17 vòng 3): macOS không có Job Object, con vẽ sprite chạy PHIÊN riêng (để killpg cả cây khi treo) nên st.py bị giết thì con +
# ffmpeg cháu KHÔNG chết theo. Con `python -c` tự canh cha: cha đổi (bị giết → con mồ côi, getppid đổi) → giết cả nhóm của chính nó.
_CANH_CHA_PY = ("import os as _o_, threading as _t_, time as _tm_, signal as _s_\n"
                "_cha_ = _o_.getppid()\n"
                "def _canh_cha_():\n"
                "    while True:\n"
                "        _tm_.sleep(2)\n"
                "        if _o_.getppid() != _cha_:\n"
                "            try:\n"
                "                _o_.killpg(_o_.getpgid(0), _s_.SIGKILL)\n"
                "            except Exception:\n"
                "                _o_._exit(1)\n"
                "_t_.Thread(target=_canh_cha_, daemon=True).start()\n")


def _chay_theo_doi(cmd, du_an, im_toi_da, cwd=None, env=None, nhip=None, khi_mo=None):
    """chạy cmd (tiến trình con có thể sinh cháu) — KHÔNG trần giờ cứng: chỉ coi là TREO khi không có dòng ra nào VÀ du_an/nhat-ky.txt
    không đổi trong im_toi_da giây → giết CẢ CÂY. nhip(): gọi mỗi khi có tiến độ (nhịp tim). khi_mo(pid): báo pid con (ghi vào khoá).
    macOS: con `python -c …` được gắn đoạn tự canh cha (_CANH_CHA_PY) — cha chết thì cả nhóm con + cháu tự chết.
    → (mã | None khi treo, stdout, stderr)"""
    kw = {"creationflags": (0x08000000 | 0x00000200)} if WIN else {"start_new_session": True}     # NO_WINDOW | NEW_PROCESS_GROUP
    if not WIN and len(cmd) >= 3 and cmd[1] == "-c":
        cmd = [cmd[0], "-c", _CANH_CHA_PY + cmd[2], *cmd[3:]]
    p = subprocess.Popen(cmd, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, **kw)
    if khi_mo:
        try:
            khi_mo(p.pid)
        except Exception as e:
            print(f"  ! không ghi được pid tiến trình con vào khoá: {e}")
    ra, loi, moc = [], [], [time.time()]
    nk = os.path.join(du_an, "nhat-ky.txt") if du_an else None

    def _doc(f, buf):
        try:
            for d in iter(f.readline, b""):
                buf.append(d.decode("utf-8", "replace"))
                if len(buf) > 2000:
                    del buf[:1000]
                moc[0] = time.time()
        except (OSError, ValueError):
            pass
    ts = [threading.Thread(target=_doc, args=(p.stdout, ra), daemon=True), threading.Thread(target=_doc, args=(p.stderr, loi), daemon=True)]
    for t in ts:
        t.start()
    mt_nk, lan_nhip = None, 0.0
    treo = False
    while True:
        try:
            p.wait(timeout=1.0)
            break
        except subprocess.TimeoutExpired:
            pass
        try:
            m = os.path.getmtime(nk) if nk and os.path.exists(nk) else None
        except OSError:
            m = None
        if m is not None and m != mt_nk:
            mt_nk = m; moc[0] = max(moc[0], time.time())
        if nhip and moc[0] > lan_nhip and time.time() - lan_nhip >= 15:
            lan_nhip = time.time(); nhip()
        if time.time() - moc[0] > im_toi_da:
            treo = True
            _giet_cay(p)
            try:
                p.wait(timeout=30)
            except subprocess.TimeoutExpired:
                pass
            break
    for t in ts:
        t.join(timeout=5)
    for f in (p.stdout, p.stderr):
        try:
            f.close()
        except OSError:
            pass
    return (None if treo else p.returncode), "".join(ra), "".join(loi)


MAU = json.load(open(os.path.join(HERE, "capcut_mau.json"), encoding="utf-8"))
DATA = os.path.expanduser(os.environ.get("STUDIO_DATA") or "~/.studio-edit-video")
FPS_DO_HOA = 30                   # clip đồ hoạ trong suốt: 30 khung/giây là đủ (CapCut tự khớp fps dự án)
CANH_DAI_DO_HOA = 1080            # cạnh ngắn tối đa của clip đồ hoạ (CapCut tự phóng theo khung)
TRAN_AM = 3.98                    # CapCut: âm lượng tối đa ~ +12 dB


# ───────────────────────── tiện ích
def _id():
    p = str(uuid.uuid4()).upper().split("-")
    p[2] = p[2].lower()
    return "-".join(p)


def US(t):
    return int(round(float(t) * 1_000_000))


def _posix(p):
    return os.path.abspath(p).replace("\\", "/")


def _db(g):
    return max(0.0, min(TRAN_AM, 10 ** (g / 20.0)))


def _ghi_json(p, o):
    tam = p + ".tam"
    with open(tam, "w", encoding="utf-8") as f:
        json.dump(o, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tam, p)


def _cau_hinh(*duong, mac_dinh=None):
    try:
        sys.path.insert(0, os.path.join(os.path.dirname(V2), "scripts"))
        import config
        return config.lay(*duong, mac_dinh=mac_dinh)
    except Exception:
        return mac_dinh


def goc_capcut():
    """thư mục chứa project của CapCut (com.lveditor.draft)"""
    d = os.environ.get("CAPCUT_DU_AN")
    if not d:
        try:
            sys.path.insert(0, os.path.join(os.path.dirname(V2), "scripts"))
            import config
            d = config.lay("capcut", "thu_muc_du_an", mac_dinh="") or ""
        except Exception:
            d = ""
    if not d:
        d = (os.path.join(os.environ.get("LOCALAPPDATA", ""), "CapCut", "User Data", "Projects", "com.lveditor.draft") if WIN
             else os.path.expanduser("~/Movies/CapCut/User Data/Projects/com.lveditor.draft"))
        try:
            r = json.load(open(os.path.join(d, "root_meta_info.json"), encoding="utf-8")).get("root_path")
            if r and os.path.isdir(r):
                d = r
        except Exception:
            pass
    return os.path.expanduser(d)


def capcut_dang_mo():
    try:
        if WIN:
            o = subprocess.run(["tasklist", "/FI", "IMAGENAME eq CapCut.exe", "/NH"], capture_output=True, text=True,
                               creationflags=0x08000000).stdout
            return "CapCut.exe" in o
        return subprocess.run(["pgrep", "-x", "CapCut"], capture_output=True).returncode == 0
    except Exception:
        return False


def _noi_dung_mau(d):
    for p in [os.path.join(d, "draft_content.json")] + glob.glob(os.path.join(d, "Timelines", "*", "draft_content.json")):
        try:
            j = json.load(open(p, encoding="utf-8"))
            if isinstance(j, dict) and "tracks" in j and "materials" in j:
                return j
        except Exception:
            continue
    return None


def phien_ban_capcut():
    """1.2.19: bản CapCut đang cài (Windows: Apps/ProductInfo.xml <full_appver>; dự phòng tên thư mục Apps/<ver>) → "9.7.0" | "" """
    try:
        if WIN:
            goc = os.path.join(os.environ.get("LOCALAPPDATA", ""), "CapCut", "Apps")
            p = os.path.join(goc, "ProductInfo.xml")
            if os.path.isfile(p):
                m = re.search(r'<(?:full_)?appver value="([\d.]+)"', open(p, encoding="utf-8", errors="replace").read())
                if m:
                    return m.group(1)
            ds = sorted((b for b in os.listdir(goc) if re.fullmatch(r"\d+(\.\d+)+", b)),
                        key=lambda v: tuple(int(x) for x in v.split("."))) if os.path.isdir(goc) else []      # 10.0 > 9.7 (không so chuỗi)
            return ds[-1] if ds else ""
        p = "/Applications/CapCut.app/Contents/Info.plist"
        if os.path.isfile(p):
            m = re.search(r"CFBundleShortVersionString</key>\s*<string>([\d.]+)", open(p, encoding="utf-8", errors="replace").read())
            return m.group(1) if m else ""
    except Exception:
        pass
    return ""


def _ban_cua_project(d):
    """bản CapCut đã tạo project d: platform.app_version (hoặc new_version) trong draft_content"""
    j = _noi_dung_mau(d)
    if not j:
        return ""
    return str((j.get("platform") or {}).get("app_version") or "")      # new_version là bản ĐỊNH DẠNG draft, không phải bản app → không dùng


def _cung_dong(a, b):
    """cùng dòng bản (so 2 số đầu: 9.7 == 9.7.0.4153)"""
    aa, bb = (a or "").split("."), (b or "").split(".")
    return bool(aa and bb) and aa[:2] == bb[:2]


def tim_mau():
    """project mẫu (gieo) của CapCut đang cài → thư mục. 1.2.19: mẫu phải CÙNG BẢN với CapCut đang cài (9.7 bỏ thư mục Timelines/,
    đổi new_version…) — khách cập nhật CapCut thì mẫu cũ bị CapCut từ chối ("unconventional path"); lệch bản → gieo lại từ project
    mới nhất do chính bản đang cài tạo. Không có project nào của bản mới → vẫn dùng mẫu cũ và báo rõ."""
    dich = os.path.join(DATA, "capcut-mau")
    ban_cai = phien_ban_capcut()
    co_mau = _noi_dung_mau(dich) is not None
    if co_mau and (not ban_cai or not _ban_cua_project(dich) or _cung_dong(_ban_cua_project(dich), ban_cai)):   # không rõ bản → chấp nhận (như 1.2.18)
        return dich
    goc = goc_capcut()
    ung = []
    for d in glob.glob(os.path.join(goc, "*")):
        b = os.path.basename(d)
        if b.startswith(".") or not os.path.isdir(d) or os.path.exists(os.path.join(d, "_studio_xuat")):
            continue
        if _noi_dung_mau(d) is not None and (not ban_cai or not _ban_cua_project(d) or _cung_dong(_ban_cua_project(d), ban_cai)):
            ung.append((os.path.getmtime(d), d))
    if not ung:
        if co_mau:
            print(f"  ! mẫu gieo là bản CapCut {_ban_cua_project(dich)}, máy đang cài {ban_cai}: chưa có project nào của bản mới để gieo lại "
                  "— mở CapCut, bấm \"Tạo dự án\" (để trống cũng được), thoát CapCut rồi xuất lại. Tạm dùng mẫu cũ.")
            return dich
        raise SystemExit("CHƯA CÓ PROJECT MẪU CAPCUT — mở CapCut, bấm \"Tạo dự án\", thoát CapCut rồi xuất lại "
                         "(CapCut chỉ mở project gieo từ project thật của chính bản đang cài).")
    src = max(ung)[1]
    if os.path.isdir(dich):
        shutil.rmtree(dich, ignore_errors=True)
    shutil.copytree(src, dich, dirs_exist_ok=True, ignore=_chi_cau_hinh)      # 1.2.21: chỉ json/cấu hình, giữ cây thư mục rỗng
    print(f"  mẫu CapCut: chép từ {src} (bản {_ban_cua_project(src) or '?'}, máy cài {ban_cai or '?'}) — chỉ tệp cấu hình")
    return dich


DUOI_CAU_HINH = (".json", ".tmp", ".bak", "draft_settings", ".xml", ".ini", ".txt")


def _chi_cau_hinh(d, ten):
    """ignore cho copytree: bỏ MỌI tệp không phải cấu hình (video/ảnh/âm thanh/vật liệu của project khách, ảnh bìa, tệp > 8 MB)
    và nội dung Resources/ — thư mục vẫn được tạo (rỗng) để CapCut thấy đúng bố cục project."""
    bo = []
    goc_res = os.path.basename(d) == "Resources" or f"{os.sep}Resources{os.sep}" in d + os.sep
    for t in ten:
        p = os.path.join(d, t)
        if os.path.isdir(p):
            continue                                              # thư mục: giữ (rỗng nếu bên trong bị bỏ hết)
        if goc_res or t == "draft_cover.jpg" or not t.endswith(DUOI_CAU_HINH):
            bo.append(t); continue
        try:
            if os.path.isfile(p) and os.path.getsize(p) > 8_000_000:
                bo.append(t)
        except OSError:
            pass
    return set(bo)


def _srt_time(t):
    t = max(0.0, float(t)); h = int(t // 3600); m = int(t % 3600 // 60); s = t % 60
    return f"{h:02d}:{m:02d}:{s:06.3f}".replace(".", ",")


def goi_tach_lop(ra_dir, kq, vi, W, H, fps, dur, nguoi=None):
    """1.2.19: GÓI TÁCH LỚP dùng cho MỌI bản CapCut (kể cả 10.x chặn project ngoài) và Premiere/Resolve:
    7-capcut/ phu-de.srt (nhập Subtitles) · lop.json + HUONG-DAN.txt (từng lớp: tệp .mov trong suốt, giây vào/ra, vị trí/cỡ) ·
    am-thanh.wav · nền = dung/base… Khách kéo từng .mov vào CapCut, đặt theo bảng.
    1.2.21 (B2): lớp có "sau_nguoi" + `nguoi` {mov, tu, den} (người cắt từ base) → lop.json ghi cờ + mục "nguoi", HUONG-DAN có bước xếp track."""
    srt = []
    ds_pd = sorted((l for l in (kq.get("lop") or []) if l.get("phu_de") and l.get("text")), key=lambda l: float((l.get("meta") or {}).get("t0") or 0))
    for i, L in enumerate(ds_pd):
        m = L.get("meta") or {}
        srt.append(f"{i + 1}\n{_srt_time(m.get('t0', 0))} --> {_srt_time(m.get('t1', 0))}\n{str(L['text']).strip()}\n")
    p_srt = os.path.join(ra_dir, "phu-de.srt")
    open(p_srt, "w", encoding="utf-8").write("\n".join(srt))
    lop = []
    for t0, t1, v in vi:
        x0, y0, x1, y1 = v["hop"]
        lop.append({"id": v.get("id"), "tep": os.path.basename(v["file"]), "vao": round(t0, 3), "ra": round(t1, 3),
                    "hop_px": [int(x0), int(y0), int(x1), int(y1)], "rong_pct": round((x1 - x0) / W * 100, 1), "cao_pct": round((y1 - y0) / H * 100, 1),
                    "tam_pct": [round((x0 + x1) / 2 / W * 100, 1), round((y0 + y1) / 2 / H * 100, 1)], "do_trong": v.get("alpha", 1.0),
                    "sau_nguoi": bool(v.get("sn"))})
    ng = None
    if nguoi and nguoi.get("mov"):
        hx0, hy0, hx1, hy1 = nguoi.get("hop") or [0, 0, W, H]
        ng = {"tep": os.path.basename(nguoi["mov"]), "vao": round(float(nguoi["tu"]), 3), "ra": round(float(nguoi["den"]), 3), "mb": nguoi.get("mb"),
              "hop_px": [int(hx0), int(hy0), int(hx1), int(hy1)], "rong_pct": round((hx1 - hx0) / W * 100, 1), "cao_pct": round((hy1 - hy0) / H * 100, 1),
              "tam_pct": [round((hx0 + hx1) / 2 / W * 100, 1), round((hy0 + hy1) / 2 / H * 100, 1)]}
    C.ghi(os.path.join(ra_dir, "lop.json"), {"khung": [W, H], "fps": fps, "dur": round(dur, 3), "lop": lop, "phu_de": len(srt), "nguoi": ng})
    hd = [f"GÓI TÁCH LỚP — GENoS Studio (khung {W}×{H}, {fps} fps, dài {dur:.1f} s)", "",
          "Dùng khi CapCut không mở được project tự tạo (CapCut 10.x) hoặc dựng tiếp ở Premiere / DaVinci:",
          "1. Kéo video nền (dung/base… trong thư mục dự án, hoặc thanh-pham.mp4 nếu muốn giữ cả chữ) vào track dưới cùng.",
          "2. Kéo am-thanh.wav vào track âm thanh (giọng + nhạc + SFX đã trộn).",
          "3. Nhập phu-de.srt: CapCut → Văn bản → Phụ đề → Nhập (Import SRT). Chữ sửa được trực tiếp.",
          "4. Mỗi lớp đồ hoạ là một tệp .mov TRONG SUỐT trong do-hoa/: kéo vào track trên, đặt đúng giây vào/ra và vị trí theo bảng dưới",
          "   (tâm % = vị trí tâm so với khung; rộng % = cỡ so với bề ngang khung — CapCut: Scale theo rộng %, Position theo tâm %)."]
    if ng:
        hd += [f"5. LỚP SAU NGƯỜI: các lớp ghi 'SAU NGƯỜI' bên dưới phải nằm DƯỚI tệp {ng['tep']} (người cắt từ nền, trong suốt phần còn lại):",
               f"   kéo do-hoa/{ng['tep']} vào track ngay TRÊN các lớp sau người và DƯỚI lớp thường / phụ đề, đặt {ng['vao']:.2f}s → {ng['ra']:.2f}s,",
               f"   tâm ({ng['tam_pct'][0]}%, {ng['tam_pct'][1]}%) · rộng {ng['rong_pct']}% · cao {ng['cao_pct']}%. Thứ tự từ dưới lên: nền → lớp sau người → người → lớp thường → phụ đề.",
               "   Clip người CHỈ phủ vùng quanh chữ sau người (hộp hợp + lề 15 %) — kéo chữ ra ngoài vùng này thì chữ sẽ đè người."]
    hd.append("")
    for l in lop:
        hd.append(f"- {l['tep']}: {l['vao']:.2f}s → {l['ra']:.2f}s · tâm ({l['tam_pct'][0]}%, {l['tam_pct'][1]}%) · rộng {l['rong_pct']}% · cao {l['cao_pct']}%"
                  + (f" · độ trong {l['do_trong']}" if l.get("do_trong", 1.0) != 1.0 else "")
                  + (f" · SAU NGƯỜI (dưới {ng['tep']})" if (l.get("sau_nguoi") and ng) else ""))
    open(os.path.join(ra_dir, "HUONG-DAN.txt"), "w", encoding="utf-8").write("\n".join(hd) + "\n")
    return {"srt": p_srt, "lop": len(lop)}


# ───────────────────────── vật liệu (bám đúng khuôn project thật của CapCut)
def _aux(loai, **sua):
    m = copy.deepcopy(MAU["mat"][loai])
    m["id"] = _id()
    if loai == "material_animations":
        m["animations"] = []
    if loai == "beats":
        m["ai_beats"] = {k: ("" if isinstance(v, str) else v) for k, v in (m.get("ai_beats") or {}).items()}
        m["user_beats"] = []
    m.update(sua)
    return m


class Bo:
    """bộ gom vật liệu + track của một project"""
    def __init__(self):
        self.mat = {}
        self.tracks = []

    def them(self, loai, m):
        self.mat.setdefault(loai, []).append(m)
        return m["id"]

    def video_mat(self, p, info, loai="video"):
        m = copy.deepcopy(MAU["mat"]["video"])
        m.update({"id": _id(), "path": _posix(p), "media_path": "", "type": loai, "material_name": os.path.basename(p),
                  "duration": 10800000000 if loai == "photo" else US(info["dai"]), "width": int(info["w"] or 0),
                  "height": int(info["h"] or 0), "has_audio": bool(info.get("co_am")), "local_material_id": "",
                  "local_id": "", "material_id": "", "unique_id": ""})
        return self.them("videos", m)

    def audio_mat(self, p, dai):
        m = copy.deepcopy(MAU["mat"]["audio"])
        m.update({"id": _id(), "path": _posix(p), "name": os.path.splitext(os.path.basename(p))[0], "duration": US(dai),
                  "type": "extract_music", "music_id": "", "category_name": "local", "category_id": "", "app_id": 0,
                  "wave_points": [], "local_material_id": "", "check_flag": 1, "source_platform": 0, "resource_id": ""})
        return self.them("audios", m)

    def refs_video(self, toc=1.0):
        return [self.them("speeds", _aux("speeds", speed=float(toc))), self.them("placeholder_infos", _aux("placeholder_infos")),
                self.them("canvases", _aux("canvases")), self.them("sound_channel_mappings", _aux("sound_channel_mappings")),
                self.them("material_colors", _aux("material_colors")), self.them("vocal_separations", _aux("vocal_separations"))]

    def refs_audio(self, mo_vao=0.0, mo_ra=0.0):
        r = [self.them("speeds", _aux("speeds")), self.them("placeholder_infos", _aux("placeholder_infos")),
             self.them("beats", _aux("beats")), self.them("sound_channel_mappings", _aux("sound_channel_mappings")),
             self.them("vocal_separations", _aux("vocal_separations"))]
        if mo_vao or mo_ra:
            r.append(self.them("audio_fades", {"id": _id(), "fade_in_duration": US(mo_vao), "fade_out_duration": US(mo_ra),
                                               "fade_type": 0, "type": "audio_fade"}))
        return r

    def track(self, loai, ten, segs):
        if not segs:
            return None
        t = {"attribute": 0, "flag": 0, "id": _id(), "is_default_name": not ten, "name": ten or "", "segments": segs,
             "type": loai}
        self.tracks.append(t)
        return t


def _seg(loai, mat_id, refs, t0, dai, src0=None, src_dai=None, toc=1.0, am=1.0, clip=None, hien=True, kf=None,
         render=0, track_render=0):
    s = copy.deepcopy(MAU["seg"][loai])
    s.update({"id": _id(), "material_id": mat_id, "extra_material_refs": refs,
              "target_timerange": {"start": US(t0), "duration": max(1, US(dai))},
              "source_timerange": None if src0 is None else {"start": US(src0), "duration": max(1, US(src_dai))},
              "speed": float(toc), "volume": float(am), "last_nonzero_volume": float(am) if am > 0 else 1.0,
              "visible": bool(hien), "common_keyframes": kf or [], "keyframe_refs": [],
              "render_index": render, "track_render_index": track_render})
    if loai == "video":
        s["hdr_settings"] = {"mode": 1, "intensity": 1.0, "nits": 1000}
        s["enable_lut"] = s["enable_adjust"] = False
    if clip is not None and s.get("clip") is not None:
        s["clip"] = clip
    return s


def _clip(scale=1.0, x=0.0, y=0.0, alpha=1.0):
    return {"scale": {"x": float(scale), "y": float(scale)}, "rotation": 0.0, "transform": {"x": float(x), "y": float(y)},
            "flip": {"vertical": False, "horizontal": False}, "alpha": float(alpha)}


def _kf(loai, diem):
    """diem: [(giây trong đoạn, giá trị)]"""
    return {"id": _id(), "material_id": "", "property_type": loai,
            "keyframe_list": [{"id": _id(), "curveType": "Line", "time_offset": US(t), "left_control": {"x": 0.0, "y": 0.0},
                               "right_control": {"x": 0.0, "y": 0.0}, "values": [float(v)], "string_value": "", "graphID": ""}
                              for t, v in diem]}


def _chia_track(viec):
    """viec: [(t0, t1, ...)] → danh sách track, mỗi track không chồng đoạn"""
    tracks = []
    for v in sorted(viec, key=lambda x: x[0]):
        for tr in tracks:
            if tr[-1][1] <= v[0] + 1e-3:
                tr.append(v); break
        else:
            tracks.append([v])
    return tracks


# ───────────────────────── preset CapCut thật (danh mục lập từ project CapCut có sẵn — v2/xuat/lap_preset.py)
P_PRESET = os.path.join(HERE, "capcut_preset.json")
NHE = ("Aparición", "Mini zoom", "Entrada borrosa", "Deslizar hacia arriba", "Pegado hacia arriba", "Aparición con onda",
       "Alejar con desenfoque", "Desenfoque a la izquierda", "Deslizar hacia abajo")      # vào nhẹ — hợp phụ đề


class Preset:
    """1.2.16: hoạt ảnh chữ CapCut do AI chọn (ke-hoach.capcut: {"phu_de_vao": tên, "chu_vao": tên|[tên…], "chu_ra": tên|[tên…]|"khong"},
    tên lấy từ danh mục `capcut_preset.json`). 1.2.23 (D-19): AI không ghi → KHÔNG gắn hoạt ảnh (trước tự gắn "Aparición"); máy không bốc.
    1.2.21: lõi 1.3 xuất đồ hoạ chữ thành clip .mov (không còn track chữ ẩn) nên chỉ `phu_de_vao` được áp (track phụ đề = chữ CapCut
    thật); `chu_vao`/`chu_ra` giữ cho bản có track chữ ẩn sau này. Chỉ tạo khi ke-hoach.capcut là dict (xuat_v3 gọi)."""

    def __init__(self, du_an, kh=None):
        self.ds = C.doc(P_PRESET, {}) if os.path.exists(P_PRESET) else {}
        try:                                       # đường bộ nhớ đệm CapCut quy về MÁY ĐANG CHẠY (danh mục lập trên máy khác)
            from xuat.lap_preset import cache_may
        except Exception:
            sys.path.insert(0, HERE)
            from lap_preset import cache_may
        for ds in self.ds.values():
            for x in (ds if isinstance(ds, list) else []):
                if isinstance(x, dict) and x.get("path"):
                    x["path"] = cache_may(x["path"])
                    x["_co_san"] = os.path.exists(x["path"])
        self.ai = (kh or {}).get("capcut") if isinstance((kh or {}).get("capcut"), dict) else {}
        self.p_lich = os.path.join(DATA, "capcut-preset-gan-day.json")
        self.dung, self._luot = [], {}

    def _ten(self, khoa, mac_dinh):
        v = self.ai.get(khoa)
        if isinstance(v, list) and v:                  # AI ghi danh sách → xoay vòng theo thứ tự chữ xuất hiện
            i = self._luot.get(khoa, 0); self._luot[khoa] = i + 1
            return v[i % len(v)]
        return v if isinstance(v, str) and v else mac_dinh

    def _chon(self, nhom, ten):
        if not ten or str(ten).lower() in ("khong", "không", "none"):
            return None
        x = next((x for x in self.ds.get(nhom, []) if x.get("_co_san") and x.get("name") == ten), None)
        if x is not None:
            self.dung.append(x.get("resource_id"))
        return x

    def ten_co(self):
        return {k: sorted({x.get("name") for x in v if isinstance(x, dict) and x.get("_co_san") and x.get("name")})
                for k, v in self.ds.items() if isinstance(v, list)}

    def bo_phu_de(self):
        return self._chon("chu_vao", self._ten("phu_de_vao", None))

    def bo_chu(self):
        return self._chon("chu_vao", self._ten("chu_vao", None)), self._chon("chu_ra", self._ten("chu_ra", None))

    def ghi(self, du_an):
        if not self.dung:
            return
        lich = (C.doc(self.p_lich, []) or [])[-30:]
        lich.append({"du_an": os.path.basename(du_an), "ho_so": os.environ.get("HO_SO", ""), "dung": self.dung})
        C.ghi(self.p_lich, lich)


def anim_mat(bo, dai, vao=None, ra=None, d_vao=0.35, d_ra=0.3):
    """vật liệu hoạt ảnh chữ CapCut (vào ở đầu đoạn, ra ở cuối đoạn) — đúng khuôn project thật"""
    m = _aux("material_animations")
    an = []
    if vao:
        a = {k: v for k, v in vao.items() if not k.startswith("_")}
        dv = min(d_vao, dai * 0.4)
        a.update({"start": 0, "duration": US(dv)}); an.append(a)
    if ra:
        a = {k: v for k, v in ra.items() if not k.startswith("_")}
        dr = min(d_ra, dai * 0.3)
        a.update({"start": US(max(0.0, dai - dr)), "duration": US(dr)}); an.append(a)
    m["animations"] = an
    return bo.them("material_animations", m)


# ───────────────────────── chữ CapCut
def _hex(c):
    if isinstance(c, (list, tuple)):
        return "#%02X%02X%02X" % tuple(int(x) for x in c[:3])
    return c if isinstance(c, str) and c.startswith("#") else "#FFFFFF"


def _rgb01(h):
    h = _hex(h).lstrip("#")
    return [round(int(h[i:i + 2], 16) / 255, 4) for i in (0, 2, 4)]


def _co_capcut(px, W, H):
    """cỡ chữ CapCut từ chiều cao chữ (px ở khung W×H). Đo trên CapCut PC: 1 đơn vị ≈ 7 px ở cạnh ngắn 1080."""
    return max(4.0, round(px / (7.0 * min(W, H) / 1080.0), 2))


def _vien_phu_de(k2, kd, qd_pd, co_px):
    """1.2.21: viền phụ đề → (màu, bề rộng CapCut = px viền / cỡ chữ px). Thứ tự: lớp → ke-hoach.phu_de → quyết định kênh
    (ke-hoach.quyet_dinh.phu_de, A4 ghi). Không chỗ nào ghi viền → không viền (máy không tự thêm #000000 0.08 như trước)."""
    for nguon in (k2, kd, (qd_pd.get("kieu_dang") or {}), qd_pd):
        v = (nguon or {}).get("vien")
        if v is None:
            continue
        v0 = v[0] if isinstance(v, list) and v else (v if isinstance(v, dict) else None)
        if not v0 or not v0.get("mau") or float(v0.get("w") or 0) <= 0:
            return None, 0.0                                      # ghi rõ "không viền" ([] / {}) → tôn trọng
        return v0["mau"], round(max(0.01, min(0.5, float(v0["w"]) / max(co_px, 1.0))), 3)
    return None, 0.0


def text_mat(bo, chu, font, co, mau, vien=None, vien_rong=0.08, loai="text"):
    chu = chu.strip()
    n = len(chu.encode("utf-16-le")) // 2
    st = {"fill": {"content": {"render_type": "solid", "solid": {"color": _rgb01(mau)}}},
          "font": {"path": _posix(font) if font else "", "id": ""}, "size": float(co), "useLetterColor": True, "range": [0, n]}
    if vien:
        st["strokes"] = [{"content": {"render_type": "solid", "solid": {"color": _rgb01(vien)}}, "width": float(vien_rong)}]
    m = copy.deepcopy(MAU["mat"]["texts"])
    m.update({"id": _id(), "type": loai, "content": json.dumps({"text": chu, "styles": [st]}, ensure_ascii=False),
              "font_path": _posix(font) if font else "", "font_size": float(co), "text_color": _hex(mau),
              "border_color": _hex(vien) if vien else "", "border_width": float(vien_rong) if vien else 0.0,
              "font_id": "", "font_resource_id": "", "font_title": "none", "font_name": "", "fonts": [],
              "recognize_text": "", "base_content": "", "words": {"start_time": [], "end_time": [], "text": []},
              "current_words": {"start_time": [], "end_time": [], "text": []}, "alignment": 1, "typesetting": 0,
              "text_to_audio_ids": [], "check_flag": 7, "add_type": 0, "preset_id": "", "text_preset_resource_id": ""})
    return bo.them("texts", m)


# ───────────────────────── dựng lại bối cảnh máy dựng (KHÔNG sửa loi.py — chép phần chuẩn bị)
def _dat_hop(bx0, by0, bx1, by1, W, H):
    """clip media đúng tỉ lệ hộp (bx…) → (scale, x, y) CapCut để hiện đúng hộp đó trên khung W×H"""
    bw, bh = bx1 - bx0, by1 - by0
    rong1 = W if bw / bh > W / H else H * bw / bh
    return bw / rong1, ((bx0 + bx1) / 2 - W / 2) / (W / 2), -((by0 + by1) / 2 - H / 2) / (H / 2)


# ───────────────────────── dựng clip đồ hoạ (trong suốt) + khung (đặc)
def _im_toi_da_sprite():
    """giây không tiến độ trước khi coi vẽ lại sprite là TREO: cau-hinh v3 `capcut_im_toi_da_giay` → 45 phút
    (bằng ngưỡng treo bước máy nặng của Studio, dong_co.TREO_PHUT). Không trần giờ cứng: video 60 phút vẽ lâu vẫn chạy tới xong."""
    c3 = _c3()
    try:
        v = (c3.cau_hinh() or {}).get("capcut_im_toi_da_giay") if c3 else None
        return max(120.0, float(v)) if v else 45 * 60.0
    except (TypeError, ValueError, AttributeError):
        return 45 * 60.0


_KHOA_DANG = [None]          # khoá (_Khoa) của lần xuất đang chạy trong tiến trình này
TEN_GIU_TP = ".thanh-pham-truoc-capcut.mp4"     # L06-7: bản thành phẩm giữ lại trong lúc vẽ lại sprite (ẩn, cùng thư mục dung/)
TEN_TP_CAPCUT = "thanh-pham-capcut.mp4"          # L06-7: bản dung.dung nối lại khi xuất CapCut (7-capcut/) — KHÔNG thay bản đã dựng


def _sig_tep(p):
    try:
        st = os.stat(p)
        return (st.st_size, st.st_mtime_ns)
    except OSError:
        return None


def _giu_thanh_pham(du_an):
    """1.4.2 (L06-7): trước khi vẽ lại sprite (dung.dung LUÔN nối lại dung/thanh-pham.mp4; bộ đệm khúc không còn hợp lệ thì dựng lại
    cả khúc → video khác bản đã giao), giữ bản hiện tại: liên kết cứng (không tốn chỗ; dung ghi bản mới bằng tệp tạm + os.replace nên
    liên kết giữ nguyên nội dung cũ), ổ không hỗ trợ thì chép. → dấu (cỡ, mtime) của bản gốc, hoặc None khi không giữ được / không có."""
    tp = os.path.join(du_an, "dung", "thanh-pham.mp4")
    giu = os.path.join(du_an, "dung", TEN_GIU_TP)
    if not os.path.isfile(tp):
        return None
    try:
        if os.path.exists(giu):
            os.remove(giu)
        try:
            os.link(tp, giu)
        except (OSError, AttributeError, NotImplementedError):
            shutil.copy2(tp, giu)
        return _sig_tep(tp)
    except OSError as e:
        print(f"  ! không giữ được bản thành phẩm trước khi vẽ lại sprite ({type(e).__name__}: {e}) — dung/thanh-pham.mp4 có thể bị thay")
        try:
            if os.path.exists(giu):
                os.remove(giu)
        except OSError:
            pass
        return None


def _tra_thanh_pham(du_an, ra_dir, sig=None):
    """1.4.2 (L06-7): sau khi vẽ lại sprite — thành phẩm bị nối lại thì dời bản mới sang 7-capcut/thanh-pham-capcut.mp4 và trả bản cũ về
    dung/thanh-pham.mp4. Cũng gọi ĐẦU mỗi lần xuất (lần trước bị ngắt giữa chừng còn bản giữ). → đường bản mới (cho âm thanh project)
    hoặc None khi thành phẩm không đổi. Không bao giờ ném lỗi."""
    tp = os.path.join(du_an, "dung", "thanh-pham.mp4")
    giu = os.path.join(du_an, "dung", TEN_GIU_TP)
    if not os.path.isfile(giu):
        return None
    moi = None
    try:
        doi = True
        if os.path.isfile(tp):
            try:
                doi = not os.path.samefile(tp, giu) and (sig is None or _sig_tep(tp) != sig)
            except OSError:
                doi = sig is None or _sig_tep(tp) != sig
        if doi and os.path.isfile(tp):
            moi = os.path.join(ra_dir, TEN_TP_CAPCUT)
            os.makedirs(ra_dir, exist_ok=True)
            os.replace(tp, moi)
            print(f"  xuất CapCut đã dựng lại video → {moi} (bản đã dựng dung/thanh-pham.mp4 giữ nguyên)")
        if doi:
            os.replace(giu, tp)
        else:
            os.remove(giu)
    except OSError as e:
        print(f"  ! chưa trả được bản thành phẩm cũ ({type(e).__name__}: {e}) — bản cũ còn ở {giu}")
    return moi


def _ve_lai_sprite(du_an, nhip=None, khi_mo=None):
    """A1 1.2.21: dung.dung(du_an, ke_hoach, giu_sprite=True) — vẽ lại PNG sprite đã dọn, KHÔNG dựng lại khúc; chạy ở tiến trình riêng
    (lõi v3 import `chung` của v3 — không nạp chung tiến trình với v2/chung). Lỗi → báo, vẫn xuất (lớp thiếu concat bị bỏ qua).
    1.2.23 (D-17): bỏ trần cứng 3600 s (hết giờ chỉ giết con, cháu ffmpeg vẫn chạy) → theo dõi nhịp (dòng ra / nhat-ky.txt);
    treo im_toi_da giây → giết CẢ CÂY, báo rõ."""
    ma = ("import sys, os, json; sys.path.insert(0, os.path.join(sys.argv[1], 'v3')); import chung; from dung import dung as D; "
          "da = sys.argv[2]; kh = chung.doc_json(os.path.join(da, 'ke-hoach.json'), {}) or {}; "
          "D.dung(da, kh, giu_sprite=True); print('SPRITE OK')")
    im = _im_toi_da_sprite()
    try:
        ma_ra, out, err = _chay_theo_doi([C.python_skill(), "-c", ma, os.path.dirname(V2), du_an], du_an, im, cwd=os.path.dirname(V2),
                                         env=dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8", STUDIO_KHONG_CAPCUT="1"), nhip=nhip,
                                         khi_mo=khi_mo or (_KHOA_DANG[0].con if _KHOA_DANG[0] else None))
    except OSError as e:
        print("  ! vẽ lại sprite cho CapCut không chạy được:", e)
        return f"{type(e).__name__}: {e}"[:300]
    if ma_ra is None:
        loi = f"vẽ lại sprite TREO {int(im)} s không tiến độ → đã dừng cả cây tiến trình"
        print("  !", loi)
        return loi
    if "SPRITE OK" not in (out or ""):
        dong = ((err or out) or "").strip().splitlines()
        loi = (dong[-1] if dong else f"không rõ (mã {ma_ra})")[:300]
        print("  ! vẽ lại sprite cho CapCut lỗi:", loi)
        return loi
    return None


def _hop_nguoi(vi_sn, W, H, le=0.15):
    """1.2.21 (B2): HỘP HỢP của các lớp sau người + lề `le` mỗi phía (theo rộng/cao hộp), kẹp trong khung, chẵn 2 px → [x0, y0, x1, y1]"""
    x0 = min(v[2]["hop"][0] for v in vi_sn); y0 = min(v[2]["hop"][1] for v in vi_sn)
    x1 = max(v[2]["hop"][2] for v in vi_sn); y1 = max(v[2]["hop"][3] for v in vi_sn)
    lx, ly = (x1 - x0) * le, (y1 - y0) * le
    x0 = max(0, int(x0 - lx) // 2 * 2); y0 = max(0, int(y0 - ly) // 2 * 2)
    x1 = min(int(W) // 2 * 2, int(math.ceil(x1 + lx)) // 2 * 2 + 2); y1 = min(int(H) // 2 * 2, int(math.ceil(y1 + ly)) // 2 * 2 + 2)
    return [x0, y0, max(x1, x0 + 2), max(y1, y0 + 2)]


def _clip_nguoi(du_an, thu, base, alpha_tl, tu, den, fps, hop=None):
    """1.2.21 (B2): NGƯỜI cắt từ base bằng mặt nạ alpha-tl (xám W×H, cùng dòng thời gian base) → <thu>/nguoi-<băm>.mov ProRes 4444
    (trong suốt ngoài người), CHỈ khoảng [tu, den] hợp của các lớp sau người (-ss/-t ở cả hai input, setpts về 0 → khớp khung như
    ghep.dung_khuc) và CHỈ trong hộp `hop` [x0, y0, x1, y1] (hộp hợp lớp sau người + lề — ngoài hộp đã là base nên không cần; ~−90 % MB
    so với toàn khung). Tên theo băm NỘI DUNG base + alpha-tl + khoảng + hộp + fps (cache). → (đường|None, tu, den, lỗi|None)"""
    ib, ia = (_probe(base) or {}), (_probe(alpha_tl) or {})
    if not ib or not ia:
        return None, tu, den, f"không đọc được {'base' if not ib else 'mặt nạ người (alpha-tl)'} — dựng lại (nhanh tron) rồi xuất lại"
    het = min(float(ib.get("dai") or 0), float(ia.get("dai") or 0))
    tu = max(0.0, float(tu))
    den = min(float(den), het) if het > 0 else float(den)
    dai = den - tu
    if dai <= 1.0 / max(float(fps), 1.0):
        return None, tu, den, "khoảng lớp sau người nằm ngoài base / alpha-tl"
    W, H = int(ib.get("w") or 0), int(ib.get("h") or 0)
    hop = [int(v) for v in hop] if hop else None
    cw, ch = (hop[2] - hop[0], hop[3] - hop[1]) if hop else (0, 0)
    if hop and (cw < 2 or ch < 2):
        return None, tu, den, f"hộp người không hợp lệ {hop}"
    bam = hashlib.sha256(f"{_bam_tep(base)}|{_bam_tep(alpha_tl)}|{tu:.3f}|{den:.3f}|{hop}|{fps}|v2".encode("utf-8")).hexdigest()[:10]
    dich = os.path.join(thu, f"nguoi-{bam}.mov")
    if not _cache_dung(dich, dai, fps):                  # 1.2.23 (T2-01): bộ đệm kiểm bằng ffprobe, không theo cỡ > 1000 byte
        cat = f",crop={cw}:{ch}:{hop[0]}:{hop[1]}" if hop else ""
        fc = (f"[0:v]setpts=PTS-STARTPTS,fps={fps}{cat},format=rgba[b];"
              f"[1:v]setpts=PTS-STARTPTS,fps={fps},format=gray" + (f",scale={W}:{H}:flags=neighbor" if W and H else "") + f"{cat}[a];"
              "[b][a]alphamerge,format=yuva444p10le[v]")
        _kiem_o(thu, cw or W, ch or H, fps, dai, os.path.basename(dich))
        ok, err = _ghi_ffmpeg(["-ss", f"{tu:.3f}", "-t", f"{dai:.3f}", "-i", base, "-ss", f"{tu:.3f}", "-t", f"{dai:.3f}", "-i", alpha_tl,
                               "-filter_complex", fc, "-map", "[v]", "-an", "-t", f"{dai:.3f}",
                               "-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le", "-vendor", "apl0", "-alpha_bits", "8"],
                              dich, du_an, "capcut-nguoi", dai, fps)
        if not ok:
            return None, tu, den, err or "ffmpeg lỗi"
        _ghi_ti_le(dich, cw or W, ch or H, fps, dai)
    return dich, tu, den, None


def _kieu_phu_de(L, kd, qd_pd):
    """1.2.23 (D-19): cỡ (px) + màu của một lớp phụ đề — CHỈ từ lớp / ke-hoach.phu_de.kieu_dang / quyết định kênh (không còn lùi 58 px,
    #FFFFFF). → (co_px | None, mau | None, [tên trường thiếu])"""
    k2 = L.get("kieu_dang") if isinstance(L.get("kieu_dang"), dict) else kd
    kq_ = (qd_pd.get("kieu_dang") or {}) if isinstance(qd_pd.get("kieu_dang"), dict) else {}
    co = next((v for v in (k2.get("co"), kd.get("co"), kq_.get("co")) if v not in (None, "", 0)), None)
    try:
        co = float(co) if co is not None else None
    except (TypeError, ValueError):
        co = None
    mau = next((v for v in (k2.get("mau"), kd.get("mau"), kq_.get("mau")) if (isinstance(v, str) and v.startswith("#"))
                or (isinstance(v, (list, tuple)) and len(v) >= 3)), None)
    return co, mau, [t for t, v in (("co", co), ("mau", mau)) if v is None]


def xuat_v3(du_an, ten=None, do_hoa=True):
    """1.3: dự án dựng bằng lõi mới (v3) → project CapCut: video nền (đã cắt + camera + nền mới) · mỗi lớp chữ/thẻ/hình một clip
    TRONG SUỐT đúng hộp (khớp từng điểm ảnh bản MP4) · phụ đề = CHỮ CAPCUT THẬT (sửa trực tiếp) · âm thanh đã trộn.
    1.2.23 (D-17): cả lần xuất nằm trong khoá 7-capcut/.dang-xuat.json (chống chạy chồng + nhịp tim)."""
    p_kq = os.path.join(du_an, "dung", "ket-qua-dung.json")
    if not os.path.isfile(p_kq):
        raise SystemExit("dự án lõi 1.3 chưa có kết quả dựng (dung/ket-qua-dung.json) — dựng xong (nhanh tron) mới xuất CapCut")
    ra_dir = os.path.join(du_an, "7-capcut"); os.makedirs(ra_dir, exist_ok=True)
    with _Khoa(ra_dir) as khoa:
        return _xuat_v3(du_an, ten, do_hoa, ra_dir, khoa)


def _xuat_v3(du_an, ten, do_hoa, ra_dir, khoa):
    t_bd = time.time()
    p_kq = os.path.join(du_an, "dung", "ket-qua-dung.json")
    thu = os.path.join(ra_dir, "do-hoa"); os.makedirs(thu, exist_ok=True)
    n_tam = _don_tam(thu) + _don_tam(ra_dir)               # 1.2.23 (T2-01): tệp tạm ffmpeg của lần bị ngắt
    if n_tam:
        print(f"  dọn {n_tam} tệp tạm của lần xuất CapCut bị ngắt trước")
    loi_sprite = None
    _tra_thanh_pham(du_an, ra_dir)                         # L06-7: lần xuất trước bị ngắt khi đang giữ bản thành phẩm → trả về trước
    tp_moi = None
    if do_hoa:
        khoa.nhip("vẽ lại sprite")
        _KHOA_DANG[0] = khoa                      # D-17 vòng 3: _ve_lai_sprite ghi pid con vẽ sprite vào khoá (Studio killpg được trên macOS)
        sig_tp = _giu_thanh_pham(du_an)               # L06-7: dung.dung nối lại thành phẩm → giữ bản đã dựng/đã giao
        try:
            loi_sprite = _ve_lai_sprite(du_an, nhip=lambda: khoa.nhip("vẽ lại sprite"))
        finally:
            _KHOA_DANG[0] = None
            khoa.con(None)   # A1 1.2.21: sprite PNG bị dọn ngay sau khúc → vẽ lại (không dựng lại khúc); R3: gọi TRƯỚC khi đọc ket-qua-dung.json (dung.dung ghi lại tệp này)
            tp_moi = _tra_thanh_pham(du_an, ra_dir, sig_tp)
    kq = C.doc(p_kq, {}) or {}
    if not kq.get("lop") and not kq.get("base"):
        raise SystemExit("dự án lõi 1.3 chưa có kết quả dựng (dung/ket-qua-dung.json) — dựng xong (nhanh tron) mới xuất CapCut")
    kh = C.doc(os.path.join(du_an, "ke-hoach.json"), {}) or {}
    W, H = int(kq.get("W") or 1080), int(kq.get("H") or 1920)
    fps_goc = float(kq.get("fps") or 30)
    # L06-10: fps lẻ (23,976 / 29,97 / 59,94) giữ nguyên cho clip ffmpeg (khớp video nền); fps nguyên giữ dạng số nguyên như cũ (bộ đệm không đổi)
    fps = int(round(fps_goc)) if abs(fps_goc - round(fps_goc)) < 0.01 else round(fps_goc, 3)
    ban = tp_moi if (tp_moi and os.path.isfile(tp_moi)) else os.path.join(du_an, "dung", "thanh-pham.mp4")   # L06-7: âm khớp lần dựng này
    dur = float(kq.get("dur") or (_probe(ban) or {}).get("dai") or 0)
    mau = None if LINUX else tim_mau()                       # 1.2.21: Linux không có CapCut → chỉ gói tách lớp
    if LINUX:
        print("  ! CapCut không có bản Linux — không ghi project, chỉ ra gói tách lớp (7-capcut/HUONG-DAN.txt) cho Kdenlive/Resolve.")
    bo = Bo()
    bao = {"du_an": du_an, "khung": [W, H], "fps": fps, "dur": round(dur, 3), "track": {}, "loi": "1.3"}
    if tp_moi:
        bao["thanh_pham_capcut"] = tp_moi
        bao.setdefault("ghi_chu", []).append("bộ đệm dựng không còn hợp lệ nên máy dựng lại video cho CapCut → 7-capcut/" + TEN_TP_CAPCUT
                                             + "; bản đã dựng dung/thanh-pham.mp4 không đổi")
    if isinstance(fps, float):
        bao.setdefault("ghi_chu", []).append(f"nguồn {fps} fps: clip đồ hoạ giữ {fps} fps, project CapCut đặt {int(round(fps))} fps "
                                             "(chưa kiểm CapCut nhận fps lẻ) — vị trí clip theo micro-giây, không lệch thời gian")
    preset = Preset(du_an, kh) if isinstance(kh.get("capcut"), dict) else None    # 1.2.21: hoạt ảnh chữ CapCut do AI chọn (nếu có)
    qd_pd = ((kh.get("quyet_dinh") or {}).get("phu_de") or {})                    # 1.2.21: quyết định kênh (A4 ghi) — viền phụ đề
    pd = kh.get("phu_de") or {}
    kd = pd.get("kieu_dang") or {}
    dung_mov = set()
    # 1) video nền
    khoa.nhip("video nền")
    base = kq.get("base")
    if base and os.path.exists(base):
        info = _probe(base)
        if not info or not info.get("dai"):
            raise SystemExit(f"không đọc được video nền đã dựng ({base}) — tệp hỏng/ghi dở: dựng lại (nhanh tron) rồi xuất CapCut lại")
        mid = bo.video_mat(base, dict(info, co_am=False))
        bo.track("video", "Video (đã cắt + camera + nền)", [_seg("video", mid, bo.refs_video(), 0, min(dur, info["dai"]), src0=0,
                                                                   src_dai=min(dur, info["dai"]), am=0.0, clip=_clip())])
    # 2) lớp đồ hoạ — clip trong suốt
    vi = []
    thieu_sprite = []                                         # R3 1.2.21: lớp đồ hoạ không có concat/sprite → ĐẾM + báo, không bỏ lặng lẽ
    lop_loi = []                                              # 1.2.23: lớp đóng gói .mov lỗi → ghi loi_xuat (trước chỉ in rồi bỏ)
    pd_do_hoa = []                                            # 1.2.23 (D-19): phụ đề thiếu cỡ/màu → clip đồ hoạ đúng điểm ảnh
    ds_lop = (kq.get("lop") or []) if do_hoa else []
    mv_cc = kh.get("mau_video") if isinstance(kh.get("mau_video"), dict) else {}      # 1.2.24: LUT màu kênh cho lớp video phủ
    lut_cc = mv_cc.get("duong") if (mv_cc.get("duong") and os.path.isfile(str(mv_cc.get("duong")))) else None
    for i_l, L in enumerate(ds_lop):                         # 1.2.21: --khong-do-hoa thật sự bỏ clip đồ hoạ (trước bị bỏ qua)
        m = L.get("meta") or {}
        khoa.nhip("đóng gói lớp đồ hoạ", i_l, len(ds_lop))
        if L.get("truc_tiep") and m.get("duong") and os.path.exists(m["duong"]):
            # 1.3: video/ảnh phủ trực tiếp (B-roll, nền động, ánh sáng) → clip đúng hộp, độ trong suốt giữ ở CapCut
            dai = float(m["t1"]) - float(m["t0"]); w2, h2 = int(m["w"]) // 2 * 2, int(m["h"]) // 2 * 2
            try:                                                  # 1.2.21: tên theo băm nguồn + tham số (không theo mtime)
                st_ = os.stat(m["duong"]); khoa_n = f"{st_.st_size}|{int(st_.st_mtime)}"
            except OSError:
                khoa_n = "?"
            bam_tt = hashlib.sha256(json.dumps([m["duong"], khoa_n, m.get("a"), m.get("toc_do"), m.get("fit"), m.get("lap"), w2, h2, round(dai, 3), fps],
                                               sort_keys=True).encode("utf-8")).hexdigest()[:10]
            ap_ = m.get("ap_mau")                                  # 1.2.24: lớp video nhận LUT màu kênh
            anh0 = (m.get("loai_nguon") == "anh") or m["duong"].lower().endswith((".png", ".jpg", ".jpeg", ".webp"))
            f_lut, cd_ = None, 1.0
            if lut_cc and not anh0 and (ap_ is True or (ap_ is None and mv_cc.get("ap_lop_video"))):
                cd_ = max(0.0, min(1.0, float(mv_cc.get("cuong_do", 1.0) if mv_cc.get("cuong_do") is not None else 1.0)))
                if cd_ > 0.001:
                    f_lut = "lut3d=file='" + _thoat_loc(os.path.abspath(lut_cc)) + "':interp=tetrahedral"
                    bam_tt = hashlib.sha256((bam_tt + "|" + _bam_tep(lut_cc) + f"|{cd_:.3f}").encode("utf-8")).hexdigest()[:10]
            dich = os.path.join(thu, f"{re.sub(r'[^A-Za-z0-9_-]+', '-', str(m.get('id')))}-{int(float(m['t0']) * 1000)}-{bam_tt}-tt.mov")
            if not _cache_dung(dich, dai, fps):                   # 1.2.23 (T2-01)
                anh = (m.get("loai_nguon") == "anh") or m["duong"].lower().endswith((".png", ".jpg", ".jpeg", ".webp"))
                toc = float(m.get("toc_do") or 1.0)
                vao = (["-loop", "1"] if anh else (["-stream_loop", "-1"] if m.get("lap") else []) + ["-ss", f"{float(m.get('a') or 0):.3f}"])
                if m.get("fit") == "contain":
                    vf = f"scale={w2}:{h2}:force_original_aspect_ratio=decrease,format=yuva444p10le,pad={w2}:{h2}:(ow-iw)/2:(oh-ih)/2:color=black@0"
                else:
                    vf = f"scale={w2}:{h2}:force_original_aspect_ratio=increase,crop={w2}:{h2},format=yuva444p10le"
                vf = (f"setpts=PTS/{toc}," if (not anh and abs(toc - 1) > 1e-3) else "") + vf + f",fps={fps}"
                if f_lut:
                    vf = (f_lut + "," + vf) if cd_ >= 0.999 else (f"split=2[g0][g1];[g1]{f_lut}[g2];[g0][g2]blend=all_mode=normal:all_opacity={cd_:.3f}," + vf)
                _kiem_o(thu, w2, h2, fps, dai, os.path.basename(dich))
                ok, err = _ghi_ffmpeg([*vao, "-i", m["duong"], "-an", "-vf", vf, "-t", f"{dai:.3f}",
                                       "-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le", "-vendor", "apl0", "-alpha_bits", "8"],
                                      dich, du_an, f"capcut-phu-{m.get('id')}", dai, fps)      # 1.2.21: đồng bộ -alpha_bits 8 với lớp concat
                if not ok:
                    print(f"  ! đóng gói lớp phủ {m.get('id')} lỗi: {err[-200:]}")
                    lop_loi.append({"lop": str(m.get("id")), "loi": err[-300:]}); continue
                _ghi_ti_le(dich, w2, h2, fps, dai)
            dung_mov.add(os.path.basename(dich))
            x0, y0 = float(m["x"]), float(m["y"])
            ht = m.get("hoa_tron") or "normal"
            if ht != "normal":
                bao.setdefault("ghi_chu", []).append(f"lớp {m.get('id')}: hoà trộn `{ht}` — đặt lại Blend trong CapCut nếu cần (project để Normal)")
            vi.append((float(m["t0"]), float(m["t1"]), {"file": dich, "hop": [x0, y0, x0 + w2, y0 + h2], "id": m.get("id"),
                                                        "alpha": float(m.get("do_trong") if m.get("do_trong") is not None else 1.0)}))
            continue
        if L.get("phu_de"):
            if not L.get("text") or not _kieu_phu_de(L, kd, qd_pd)[2]:
                continue                                      # đủ cỡ + màu → chữ CapCut thật (mục 3)
            pd_do_hoa.append(str(m.get("id") or L.get("id") or "?"))     # 1.2.23 (D-19): thiếu → đóng gói như lớp đồ hoạ
        if not m.get("concat") or not os.path.exists(m["concat"]):
            thieu_sprite.append(str(m.get("id") or L.get("id") or "?")); continue
        # 1.2.21: tên .mov theo BĂM NỘI DUNG concat (danh sách khung sprite) — sửa khung là tên mới, không còn cache sai theo mtime
        dich = os.path.join(thu, f"{re.sub(r'[^A-Za-z0-9_-]+', '-', str(m.get('id')))}-{int(float(m['t0']) * 1000)}-{_bam_tep(m['concat'])}.mov")
        w2, h2 = int(m["w"]) // 2 * 2, int(m["h"]) // 2 * 2
        dai_l = float(m["t1"]) - float(m["t0"])
        if not _cache_dung(dich, dai_l, fps):                     # 1.2.23 (T2-01)
            _kiem_o(thu, w2, h2, fps, dai_l, os.path.basename(dich))
            ok, err = _ghi_ffmpeg(["-f", "concat", "-safe", "0", "-i", m["concat"], "-vf", f"fps={fps},crop={w2}:{h2}:0:0",
                                   "-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le", "-vendor", "apl0", "-alpha_bits", "8",
                                   "-t", f"{dai_l:.3f}"], dich, du_an, f"capcut-lop-{m.get('id')}", dai_l, fps)
            if not ok:
                print(f"  ! đóng gói lớp {m.get('id')} lỗi: {err[-200:]}")
                lop_loi.append({"lop": str(m.get("id")), "loi": err[-300:]}); continue
            _ghi_ti_le(dich, w2, h2, fps, dai_l)
        dung_mov.add(os.path.basename(dich))
        x0, y0 = float(m["x"]), float(m["y"])
        vi.append((float(m["t0"]), float(m["t1"]), {"file": dich, "hop": [x0, y0, x0 + int(m["w"]) // 2 * 2, y0 + int(m["h"]) // 2 * 2], "id": m.get("id"),
                                                    "sn": bool(L.get("sau_nguoi"))}))      # 1.2.21 (B2): lớp sau người → track dưới clip người
    if thieu_sprite or loi_sprite:                            # R3 1.2.21: báo rõ, ghi capcut.json, vẫn xuất phần có
        ly_do = ("dự án dựng bằng bản cũ (chưa có quyết định kênh / sprite đã bị dọn) — chạy `nhanh tron` lại trước khi xuất CapCut"
                 if (loi_sprite and "thieu_truong" in loi_sprite.lower()) or thieu_sprite else "vẽ lại sprite lỗi")
        bao["loi_xuat"] = {"lop_thieu_sprite": thieu_sprite, "so_lop_thieu": len(thieu_sprite), "ve_lai_sprite": loi_sprite, "ly_do": ly_do}
        if thieu_sprite:
            print(f"  ! THIẾU {len(thieu_sprite)} lớp đồ hoạ trong project CapCut (không có sprite): {', '.join(thieu_sprite[:8])}"
                  + (" …" if len(thieu_sprite) > 8 else "") + f" — {ly_do}")
        else:
            print(f"  ! vẽ lại sprite lỗi nhưng mọi lớp còn sprite cũ — {ly_do}")
    if lop_loi:
        bao.setdefault("loi_xuat", {})["lop_dong_goi_loi"] = lop_loi
        print(f"  ! {len(lop_loi)} lớp đóng gói .mov lỗi (thiếu trong project CapCut): {', '.join(x['lop'] for x in lop_loi[:8])}")
    # 1.2.21 (B2): lớp SAU NGƯỜI — sprite không nướng mặt nạ (B1) → project CapCut cần clip "người cắt từ base" (base × alpha-tl) nằm TRÊN
    # các lớp sau người và DƯỚI lớp thường + phụ đề. Không có alpha-tl → lớp sau người xếp như lớp thường + cảnh báo loi_xuat.sau_nguoi.
    vi_sn = [v for v in vi if v[2].get("sn")]
    nguoi = None
    if vi_sn:
        khoa.nhip("clip người (cắt từ base)")
        alpha_tl = kq.get("alpha_tl")
        ids_sn = [str(v[2].get("id")) for v in vi_sn]
        if alpha_tl and os.path.isfile(alpha_tl) and base and os.path.exists(base):
            hop_ng = _hop_nguoi(vi_sn, W, H)                      # hộp hợp lớp sau người + lề 15 % (như ghep.dung_khuc, thêm lề)
            p_ng, tu_ng, den_ng, loi_ng = _clip_nguoi(du_an, thu, base, alpha_tl, min(v[0] for v in vi_sn), max(v[1] for v in vi_sn), fps, hop=hop_ng)
            if p_ng:
                nguoi = {"mov": p_ng, "tu": round(tu_ng, 3), "den": round(den_ng, 3), "mb": round(os.path.getsize(p_ng) / 1e6, 1), "hop": hop_ng}
                dung_mov.add(os.path.basename(p_ng))
                print(f"  người (cắt từ base) cho {len(vi_sn)} lớp sau người: {os.path.basename(p_ng)} {nguoi['tu']:.2f}→{nguoi['den']:.2f}s"
                      f" · hộp {hop_ng} · {nguoi['mb']} MB")
        else:
            loi_ng = "dự án không có mặt nạ người (ket-qua-dung.json thiếu alpha_tl hoặc tệp đã bị dọn)"
        if not nguoi:
            bao.setdefault("loi_xuat", {})["sau_nguoi"] = {
                "lop": ids_sn, "ly_do": loi_ng,
                "hau_qua": "chữ sau người sẽ ĐÈ lên người trong project CapCut (xếp như lớp thường) — dựng lại (nhanh tron) để có alpha-tl rồi xuất lại"}
            print(f"  ! {len(vi_sn)} lớp sau người KHÔNG có clip người ({loi_ng}) → xếp như lớp thường, chữ sẽ đè lên người: {', '.join(ids_sn[:8])}")
            for _, _, v in vi_sn:
                v["sn"] = False
            vi_sn = []
    k = 0                                                     # chỉ số render chung: cao hơn = nằm trên
    khong_doc = []

    def _track_do_hoa(ds, ten_goc):
        nonlocal k
        for i, tr in enumerate(_chia_track(ds)):
            segs = []
            for t0, t1, v in tr:
                info = _probe(v["file"])                          # 1.2.23 (T2-01): tệp hỏng → bỏ lớp + báo, không chết cả lần xuất
                if not info or not info.get("dai"):
                    khong_doc.append(str(v.get("id"))); continue
                mid = bo.video_mat(v["file"], dict(info, co_am=False))
                sc, x, y = _dat_hop(*v["hop"], W, H)
                sg = _seg("video", mid, bo.refs_video(), t0, t1 - t0, src0=0, src_dai=t1 - t0, am=0.0, clip=_clip(sc, x, y, v.get("alpha", 1.0)), render=2 + k, track_render=2 + k)
                sg["desc"] = str(v["id"]); segs.append(sg)
            if segs:
                bo.track("video", f"{ten_goc} {i + 1}", segs); k += 1
    _track_do_hoa(vi_sn, "Sau người")
    if nguoi:
        info = _probe(nguoi["mov"]) or {}
        dai_ng = nguoi["den"] - nguoi["tu"]
        if float(info.get("dai") or 0) > 0:
            dai_ng = min(dai_ng, float(info["dai"]))
            mid = bo.video_mat(nguoi["mov"], dict(info, co_am=False))
            sc, x, y = _dat_hop(*nguoi["hop"], W, H)              # clip chỉ là vùng hộp → đặt đúng chỗ như lớp đồ hoạ
            sg = _seg("video", mid, bo.refs_video(), nguoi["tu"], dai_ng, src0=0, src_dai=dai_ng, am=0.0, clip=_clip(sc, x, y), render=2 + k, track_render=2 + k)
            sg["desc"] = "nguoi"
            bo.track("video", "Người (cắt từ base)", [sg]); k += 1
            bao["nguoi"] = dict(nguoi)
        else:
            khong_doc.append("nguoi")
            nguoi = None
    _track_do_hoa([v for v in vi if not v[2].get("sn")], "Đồ hoạ")
    if khong_doc:
        bao.setdefault("loi_xuat", {})["clip_khong_doc_duoc"] = khong_doc
        print(f"  ! {len(khong_doc)} clip đồ hoạ ffprobe không đọc được → bỏ khỏi project: {', '.join(khong_doc[:8])}")
    bao["track"]["do_hoa"] = len(vi) - len([x for x in khong_doc if x != "nguoi"])
    bao["track"]["sau_nguoi"] = len(vi_sn)
    bao["track"]["nguoi"] = 1 if nguoi else 0
    # 3) phụ đề — chữ CapCut thật (cỡ / màu / viền / hoạt ảnh chỉ lấy từ lớp, ke-hoach, quyết định kênh, lựa chọn của AI)
    khoa.nhip("phụ đề")
    font_pd = kd.get("font_duong")
    segs, pd_bo = [], []
    for L in kq.get("lop") or []:
        m = L.get("meta") or {}
        if not L.get("phu_de") or not L.get("text"):
            continue
        co_px, mau_pd, thieu = _kieu_phu_de(L, kd, qd_pd)
        if thieu:
            if not do_hoa:
                pd_bo.append(str(m.get("id") or "?"))
            continue                                          # đã thành clip đồ hoạ (mục 2) hoặc bỏ khi --khong-do-hoa
        k2 = L.get("kieu_dang") or kd
        chu = str(L["text"]).upper() if k2.get("hoa") else str(L["text"])
        vien_mau, vien_rong = _vien_phu_de(k2, kd, qd_pd, co_px)           # 1.2.21: viền từ lớp / quyết định kênh, không hằng
        mid = text_mat(bo, chu, k2.get("font_duong") or font_pd, _co_capcut(co_px, W, H), mau_pd,
                       vien=vien_mau, vien_rong=vien_rong, loai="subtitle")
        yc = float(m["y"]) + float(m["h"]) / 2
        dai_pd = float(m["t1"]) - float(m["t0"])
        vao_pd = preset.bo_phu_de() if preset else None                      # 1.2.21: hoạt ảnh phụ đề AI chọn (ke-hoach.capcut.phu_de_vao)
        segs.append(_seg("text", mid, [anim_mat(bo, dai_pd, vao_pd, None)], float(m["t0"]), dai_pd,
                         clip=_clip(1.0, 0.0, -(yc - H / 2) / (H / 2)), render=14000, track_render=0))
    bo.track("text", "Phụ đề (sửa chữ trực tiếp)", segs)
    bao["track"]["phu_de"] = len(segs)
    if pd_do_hoa or pd_bo:
        bao.setdefault("loi_xuat", {})["phu_de_thieu_kieu"] = {
            "lop_thanh_do_hoa": pd_do_hoa, "lop_bo": pd_bo,
            "ly_do": "lớp phụ đề / ke-hoach.phu_de.kieu_dang / quyết định kênh không có cỡ chữ hoặc màu — máy không tự chọn",
            "hau_qua": ("phụ đề này là clip đồ hoạ (đúng điểm ảnh bản MP4, không sửa chữ trực tiếp được)" if pd_do_hoa else "")
                       + (" · --khong-do-hoa: phụ đề thiếu kiểu bị bỏ khỏi project" if pd_bo else "")}
        print(f"  ! {len(pd_do_hoa) + len(pd_bo)} phụ đề thiếu cỡ/màu trong quyết định → "
              + ("clip đồ hoạ" if pd_do_hoa else "") + (" · bỏ (không vẽ đồ hoạ)" if pd_bo else ""))
    if segs and not (preset and preset.ai.get("phu_de_vao")):
        bao.setdefault("ghi_chu", []).append("phụ đề CapCut không gắn hoạt ảnh vào — AI chưa chọn ke-hoach.capcut.phu_de_vao (máy không tự chọn)")
    if preset:
        bao["preset"] = {"phu_de_vao": preset.ai.get("phu_de_vao"), "dung": preset.dung[:1], "co": preset.ten_co().get("chu_vao", [])[:30]}
        preset.ghi(du_an)
    # 4) âm thanh đã trộn (giọng + nhạc + SFX) — 1.2.23 (T2-01): ghi tạm + replace; bộ đệm kiểm bằng thời lượng tiếng (không theo mtime)
    if os.path.exists(ban):
        khoa.nhip("âm thanh")
        wav = os.path.join(ra_dir, "am-thanh.wav")
        dai_am = _do_dai(ban, "a:0")
        if not (os.path.exists(wav) and os.path.getmtime(wav) >= os.path.getmtime(ban) and _khop_dai(_do_dai(wav, "a:0"), dai_am, fps, sai=0.1)):
            if os.path.exists(wav):
                try:
                    os.remove(wav)                            # cũ / ghi dở → bỏ, không dùng lại
                except OSError as e:
                    print(f"  ! không xoá được am-thanh.wav cũ: {e}")
            ok, err = _ghi_ffmpeg(["-i", ban, "-vn", "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le"], wav, du_an, "capcut-am", dai_am or dur,
                                  kiem_dai=bool(dai_am), sai=0.1)
            if not ok:
                bao.setdefault("loi_xuat", {})["am_thanh"] = err
                print(f"  ! tách âm thanh cho CapCut lỗi — project KHÔNG có track âm thanh: {err[-200:]}")
        if os.path.exists(wav):
            mid = bo.audio_mat(wav, dur)
            bo.track("audio", "Âm thanh (giọng + nhạc + SFX đã trộn)", [_seg("audio", mid, bo.refs_audio(), 0, dur, src0=0, src_dai=dur, am=1.0)])
    ten = ten or os.path.basename(du_an)
    try:                                                     # 1.2.19: gói tách lớp luôn kèm (đường lùi cho CapCut 10.x / phần mềm khác)
        bao["tach_lop"] = goi_tach_lop(ra_dir, kq, vi, W, H, fps, dur, nguoi=nguoi)      # 1.2.21 (B2): kèm nguoi-*.mov (Linux cũng có)
    except Exception as e:
        print("  ! gói tách lớp lỗi:", e)
        bao.setdefault("loi_xuat", {})["goi_tach_lop"] = f"{type(e).__name__}: {e}"[:300]
    # 1.2.21: .mov không còn dùng (khung đổi → băm đổi) xoá ngay; ghi .da-xuat để studio/don_rac.py (A2) dọn do-hoa/ sau khi khách xác nhận
    xoa_mb = 0.0
    for f in (os.listdir(thu) if do_hoa else []):            # --khong-do-hoa: không đụng .mov đã có
        if f.lower().endswith(".mov") and f not in dung_mov and not _MAU_TAM.search(f):
            try:
                xoa_mb += os.path.getsize(os.path.join(thu, f)) / 1e6; os.remove(os.path.join(thu, f))
            except OSError as e:
                print(f"  ! không xoá được clip cũ {f}: {e}")
    if xoa_mb:
        print(f"  xoá {xoa_mb:.0f} MB clip đồ hoạ cũ không còn dùng")
    khoa.nhip("ghi project CapCut")
    if LINUX:
        ra = None
    else:
        ra = ghi_project(mau, bo, ten, W, H, fps, dur, du_an)
    try:
        C.ghi(os.path.join(ra_dir, ".da-xuat"), {"luc": int(time.time()), "project": ra, "do_hoa": sorted(dung_mov),
                                                 "mb": round(sum(os.path.getsize(os.path.join(thu, f)) for f in dung_mov if os.path.exists(os.path.join(thu, f))) / 1e6, 1),
                                                 "ghi_chu": "do-hoa/*.mov tái tạo được bằng `st.py capcut` — dọn rác được xoá sau khi khách xác nhận project mở tốt"})
    except OSError as e:
        print(f"  ! không ghi được 7-capcut/.da-xuat (dọn rác sẽ không biết clip nào đang dùng): {e}")
    bao.update({"project": ra, "ten": os.path.basename(ra) if ra else None, "giay": round(time.time() - t_bd), "capcut_dang_mo": capcut_dang_mo(),
                "ban_capcut": phien_ban_capcut(), "ban_mau": _ban_cua_project(mau) if mau else "", "goi_tach_lop": ra_dir})
    C.ghi(os.path.join(ra_dir, "capcut.json"), bao)
    if LINUX:
        print(f"XONG GÓI TÁCH LỚP {ra_dir} (CapCut không hỗ trợ Linux — không có project)")
        return bao
    print(f"XONG CAPCUT {ra}")
    print("  track: " + ", ".join(f"{k} {v}" for k, v in bao["track"].items()) + f" · {bao['giay']}s")
    print(f"  CapCut đang cài: {bao['ban_capcut'] or '?'} · mẫu gieo: {bao['ban_mau'] or '?'} · gói tách lớp: {ra_dir}")
    if bao["ban_capcut"] and not _cung_dong(bao["ban_capcut"], bao["ban_mau"]):
        print("  ! LỆCH BẢN: mẫu gieo khác bản CapCut đang cài — nếu CapCut từ chối mở, tạo một dự án trống trong CapCut, thoát, xuất lại; hoặc dùng gói tách lớp (HUONG-DAN.txt).")
    for g in bao.get("ghi_chu") or []:
        print("  ·", g)
    if bao["capcut_dang_mo"]:
        print("  CapCut đang mở → THOÁT hẳn CapCut rồi mở lại để thấy project mới.")
    return bao


def xuat(du_an, ten=None, do_hoa=True):
    """1.3: chỉ còn dự án dựng bằng lõi mới (dung/ket-qua-dung.json)"""
    return xuat_v3(os.path.abspath(du_an), ten, do_hoa)


def _bia(du_an):
    """ảnh bìa project. 1.4.2 (L06-9): ưu tiên bìa chính khách chọn khi giao (giao/bia-chon.json {"bia": N} — cùng cách đếm với
    v3/cau_noi giao: N là thứ tự trong sorted(dung/bia-*.png)), rồi chọn của lõi cũ (6-bia/chon.json), rồi bìa đầu tiên."""
    ds_dung = sorted(glob.glob(os.path.join(glob.escape(os.path.join(du_an, "dung")), "bia-*.png")))
    chon = None
    try:
        so = int((C.doc(os.path.join(du_an, "giao", "bia-chon.json"), {}) or {}).get("bia") or 0)
        if 1 <= so <= len(ds_dung):
            chon = ds_dung[so - 1]
    except (TypeError, ValueError, AttributeError):
        pass
    c = C.doc(os.path.join(du_an, "6-bia", "chon.json"), {}) or {}
    for p in [chon, c.get("file") and os.path.join(du_an, "6-bia", os.path.basename(c["file"]))] + sorted(
            glob.glob(os.path.join(du_an, "6-bia", "bia-*.png"))) + ds_dung:
        if p and os.path.exists(p):
            return p
    return None


TIEN_TO_TAM = ".studio-tam-"                 # 1.2.23 (T2-17): thư mục dựng project tạm (ẩn) trong thư mục project CapCut
DANH_DAU = "_studio_xuat"                   # tệp đánh dấu project do Studio xuất (tim_mau bỏ qua) — dòng cuối là JSON {pid, trang_thai, luc}


def _danh_dau(d, trang_thai):
    with open(os.path.join(d, DANH_DAU), "w", encoding="utf-8") as f:
        f.write("project do Studio xuất — không dùng làm mẫu gieo\n"
                + json.dumps({"pid": os.getpid(), "trang_thai": trang_thai, "luc": int(time.time())}, ensure_ascii=False))


def _doc_danh_dau(d):
    try:
        dong = open(os.path.join(d, DANH_DAU), encoding="utf-8", errors="replace").read().strip().splitlines()
        j = json.loads(dong[-1]) if dong and dong[-1].startswith("{") else {}
        return j if isinstance(j, dict) else {}
    except (OSError, ValueError):
        return {}


def _an_thu_muc(d, an):
    """Windows: bật/tắt thuộc tính ẩn của thư mục (thư mục tạm có dấu chấm đầu + ẩn để CapCut không quét). macOS: dấu chấm đầu đã là ẩn."""
    if not WIN:
        return
    try:
        import ctypes
        k32 = ctypes.windll.kernel32
        a = k32.GetFileAttributesW(str(d))
        if a == 0xFFFFFFFF:
            return
        a2 = (a | 0x2) if an else (a & ~0x2)
        if a2 != a and not k32.SetFileAttributesW(str(d), a2):
            print(f"  ! không đổi được thuộc tính ẩn của {d}")
    except (OSError, AttributeError) as e:
        print(f"  ! không đổi được thuộc tính ẩn của {d}: {e}")


def _don_ban_tam(goc, tuoi_giay=3600):
    """dọn <goc>/.studio-tam-* của lần ghi project bị ngắt: tiến trình ghi (pid trong _studio_xuat) đã chết, hoặc không đọc được pid
    và thư mục cũ hơn tuoi_giay. Bản tạm của lần xuất khác ĐANG chạy (pid sống) giữ nguyên. → số thư mục đã dọn"""
    n = 0
    for d in glob.glob(os.path.join(glob.escape(goc), TIEN_TO_TAM + "*")):
        if not os.path.isdir(d):
            continue
        pid = _doc_danh_dau(d).get("pid")
        try:
            cu = time.time() - os.path.getmtime(d) > tuoi_giay
        except OSError:
            cu = False
        if (pid and pid != os.getpid() and not _pid_song(pid)) or (not pid and cu):
            shutil.rmtree(d, ignore_errors=True)
            if os.path.exists(d):
                print(f"  ! không dọn hết được bản project tạm dở {d} (tệp đang bị mở?) — sẽ thử lại lần xuất sau")
            else:
                n += 1
    if n:
        print(f"  dọn {n} bản project CapCut tạm dở của lần xuất bị ngắt trước")
    return n


def _kiem_json_project(d):
    """mọi draft_content*.json / *.tmp / draft_meta_info.json trong d phải đọc lại được — chưa đọc được thì KHÔNG đưa ra tên cuối"""
    for r, _, fs in os.walk(d):
        for f in fs:
            if f.startswith(("draft_content", "draft_meta_info", "template")) and f.endswith((".json", ".tmp", ".bak")):
                p = os.path.join(r, f)
                try:
                    if os.path.getsize(p) > 0:
                        json.load(open(p, encoding="utf-8"))
                except (OSError, ValueError) as e:
                    raise RuntimeError(f"project CapCut ghi ra không đọc lại được ({os.path.relpath(p, d)}): {e}")


def ghi_project(mau, bo, ten, W, H, fps, dur, du_an):
    """1.2.23 (T2-17): dựng trọn project trong <goc>/.studio-tam-<uuid> (ẩn — CapCut không quét), kiểm JSON đọc lại được, rồi mới
    os.rename sang tên cuối (cùng ổ → nguyên tử). Bị ngắt giữa chừng → không có project dở trong danh sách CapCut; lần sau dọn bản tạm."""
    goc = goc_capcut()
    os.makedirs(goc, exist_ok=True)
    _don_ban_tam(goc)
    tien_to = _cau_hinh("capcut", "tien_to", mac_dinh="GENoS Studio") or "GENoS Studio"     # L06-9: tên sản phẩm mới
    sach = re.sub(r'[\\/:*?"<>|]+', " ", f"{tien_to} {ten}").strip()[:80].rstrip(". ") or "GENoS Studio"
    tam = os.path.join(goc, f"{TIEN_TO_TAM}{uuid.uuid4().hex[:12]}")
    try:
        shutil.copytree(mau, tam, ignore=_chi_cau_hinh)          # 1.2.21: mẫu cũ (chép trọn project khách) cũng chỉ lấy phần cấu hình
        _an_thu_muc(tam, True)
        _danh_dau(tam, "dang_ghi")
        dich = _ghi_vao(tam, goc, sach, mau, bo, W, H, fps, dur, du_an)
    except BaseException:
        shutil.rmtree(tam, ignore_errors=True)
        if os.path.exists(tam):
            print(f"  ! ghi project lỗi và chưa xoá được bản tạm {tam} — lần xuất sau sẽ dọn")
        raise
    _an_thu_muc(dich, False)
    meta = C.doc(os.path.join(dich, "draft_meta_info.json"), {}) or {}
    dr, ten_tm, bay = meta.get("draft_id"), os.path.basename(dich), meta.get("tm_draft_create")
    # đăng ký vào danh sách project của CapCut (CapCut đang mở sẽ ghi đè file này khi thoát → khi đó chỉ cần mở lại CapCut)
    if not capcut_dang_mo():
        try:
            p = os.path.join(goc, "root_meta_info.json")
            r = C.doc(p, {}) or {"all_draft_store": [], "draft_ids": 0, "root_path": goc}
            r.setdefault("all_draft_store", [])
            mau_e = copy.deepcopy(r["all_draft_store"][0]) if r["all_draft_store"] else {}
            mau_e.update({"draft_cover": _posix(os.path.join(dich, "draft_cover.jpg")), "draft_fold_path": _posix(dich),
                          "draft_id": dr, "draft_json_file": _posix(os.path.join(dich, "draft_content.json")),
                          "draft_name": ten_tm, "draft_root_path": _posix(goc), "tm_draft_create": bay, "tm_draft_modified": bay,
                          "tm_duration": US(dur), "draft_is_invisible": False, "cloud_draft_sync": False,
                          "draft_timeline_materials_size": meta.get("draft_timeline_materials_size_")})
            r["all_draft_store"].insert(0, mau_e)
            r["draft_ids"] = int(r.get("draft_ids", 0)) + 1
            _ghi_json(p, r)
        except Exception as e:
            print("  ! chưa đăng ký được vào danh sách CapCut (mở CapCut vẫn tự quét):", e)
    return dich


def _ghi_vao(tam, goc, sach, mau, bo, W, H, fps, dur, du_an):
    """ghi nội dung + meta vào thư mục tạm `tam`, kiểm, rồi đổi tên sang tên cuối còn trống "<sach>" / "<sach> (n)". → đường cuối"""
    # id mới (project, timeline, draft) — không trùng project mẫu
    nd_mau = _noi_dung_mau(mau)
    tl_cu = nd_mau["id"]
    pj = C.doc(os.path.join(tam, "Timelines", "project.json"), {}) or {}
    pj_cu = pj.get("id")
    meta = C.doc(os.path.join(tam, "draft_meta_info.json"), {}) or {}
    dr_cu = meta.get("draft_id")
    tl, pj_moi, dr = _id(), _id(), _id()
    thay = {k: v for k, v in ((tl_cu, tl), (pj_cu, pj_moi), (dr_cu, dr)) if k}
    if os.path.isdir(os.path.join(tam, "Timelines", tl_cu)):
        os.rename(os.path.join(tam, "Timelines", tl_cu), os.path.join(tam, "Timelines", tl))
    for r, _, fs in os.walk(tam):
        for f in fs:
            p = os.path.join(r, f)
            if os.path.getsize(p) > 8_000_000 or not f.endswith((".json", ".tmp", ".bak", "draft_settings")):
                continue
            try:
                s = open(p, encoding="utf-8").read()
            except (OSError, UnicodeDecodeError):
                continue
            s2 = s
            for a, b in thay.items():
                s2 = s2.replace(a, b)
            if s2 != s:
                with open(p, "w", encoding="utf-8") as fo:
                    fo.write(s2)
    # nội dung
    nd = copy.deepcopy(nd_mau)
    nd["id"] = tl
    nd["tracks"] = bo.tracks
    nd["materials"] = {k: ([] if isinstance(v, list) else v) for k, v in nd["materials"].items()}
    for k, v in bo.mat.items():
        nd["materials"][k] = v
    nd["duration"] = US(dur)
    nd["fps"] = float(round(float(fps)))        # L06-10: draft CapCut chỉ thấy fps nguyên (30.0) — fps lẻ ghi chú ở capcut.json
    # 1.2.21: mọi tham chiếu id của project mẫu phải rỗng — keyframes/relationships/extra_info trỏ id vật liệu đã bị thay → CapCut treo/từ chối
    kf = nd.get("keyframes")
    nd["keyframes"] = {k: [] for k in kf} if isinstance(kf, dict) else []
    nd["relationships"] = []
    nd["extra_info"] = None
    nd["canvas_config"] = {**(nd.get("canvas_config") or {}), "width": int(W), "height": int(H),
                           "ratio": "9:16" if abs(W / H - 9 / 16) < 0.01 else ("16:9" if abs(W / H - 16 / 9) < 0.01 else "original")}
    nd["create_time"] = nd["update_time"] = int(time.time())
    co_tl = os.path.isdir(os.path.join(mau, "Timelines"))        # 1.2.19: CapCut 9.7 bố cục phẳng (không Timelines/) → không tạo thêm thư mục lạ
    for p in [os.path.join(tam, "draft_content.json"), os.path.join(tam, "template-2.tmp"), os.path.join(tam, "template.tmp")] + ([
              os.path.join(tam, "Timelines", tl, "draft_content.json"), os.path.join(tam, "Timelines", tl, "template-2.tmp"),
              os.path.join(tam, "Timelines", tl, "template.tmp")] if co_tl else []):
        if os.path.exists(p) or p.endswith("draft_content.json"):
            os.makedirs(os.path.dirname(p), exist_ok=True)
            _ghi_json(p, nd)
    for p in glob.glob(os.path.join(glob.escape(tam), "**", "*.bak"), recursive=True):
        if os.path.basename(p).startswith("draft_content"):
            _ghi_json(p, nd)
    # ảnh bìa
    b = _bia(du_an)
    if b:
        try:
            from PIL import Image
            im = Image.open(b).convert("RGB"); im.thumbnail((720, 1280))
            for p in [os.path.join(tam, "draft_cover.jpg")] + ([os.path.join(tam, "Timelines", tl, "draft_cover.jpg")] if co_tl else []):
                im.save(p, quality=88)
        except Exception as e:
            print("  ! không gắn được ảnh bìa:", e)
    # meta — 1.2.21: draft_root_path cũng posix; draft_materials của project mẫu (vật liệu khách đã nhập) rỗng hoá — chỉ còn khung {type, value: []}
    bay = int(time.time() * 1_000_000)
    dm = meta.get("draft_materials")
    meta["draft_materials"] = ([{"type": x.get("type", i), "value": []} for i, x in enumerate(dm) if isinstance(x, dict)]
                               if isinstance(dm, list) else [{"type": t, "value": []} for t in (0, 1, 2, 3, 6, 7, 8)])
    meta["draft_materials_copied_info"] = []
    meta.update({"draft_id": dr, "draft_root_path": _posix(goc), "tm_duration": US(dur), "tm_draft_create": bay, "tm_draft_modified": bay,
                 "draft_cover": "draft_cover.jpg",
                 "draft_timeline_materials_size_": sum(os.path.getsize(m["path"]) for m in bo.mat.get("videos", []) + bo.mat.get("audios", [])
                                                       if os.path.exists(m["path"]))})
    # tên cuối: meta phải mang ĐÚNG đường cuối trước khi đổi tên → chọn tên trống, ghi meta, kiểm, đổi tên; bị chiếm giữa chừng → tên kế
    n = 1
    while True:
        dich = os.path.join(goc, sach if n == 1 else f"{sach} ({n})")
        n += 1
        if os.path.exists(dich):
            if n > 500:
                raise RuntimeError(f"không tìm được tên project trống cho «{sach}» trong {goc}")
            continue
        meta.update({"draft_name": os.path.basename(dich), "draft_fold_path": _posix(dich)})
        _ghi_json(os.path.join(tam, "draft_meta_info.json"), meta)
        _kiem_json_project(tam)
        _danh_dau(tam, "xong")
        for i in range(10):                                   # Windows: quét virus / chỉ mục đang giữ tệp trong tam → thử lại
            try:
                if os.path.exists(dich):
                    break
                os.rename(tam, dich)
                return dich
            except FileExistsError:
                break
            except PermissionError:
                if i == 9:
                    raise
                time.sleep(0.3 * (i + 1))
        if n > 500:
            raise RuntimeError(f"không đổi được tên project tạm sang «{sach}» trong {goc}")


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("du_an")
    ap.add_argument("--ten")
    ap.add_argument("--khong-do-hoa", action="store_true")
    a = ap.parse_args()
    gan_job_tien_trinh()                                       # 1.2.23 (D-17): bị giết → con/cháu (vẽ sprite, ffmpeg) chết theo
    xuat(a.du_an, a.ten, do_hoa=not a.khong_do_hoa)


if __name__ == "__main__":
    main()
